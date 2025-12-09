# main.py
import re
from fastapi import FastAPI, Depends, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import Farmer, FarmerCall, FarmerQuery
from ai_logic import transcribe_audio, generate_ai_reply

app = FastAPI(title="AgriVoice Backend")

# create tables
Base.metadata.create_all(bind=engine)


# ---------- helpers ----------

def get_or_create_farmer(db: Session, phone_number: str) -> Farmer:
    farmer = db.query(Farmer).filter(Farmer.phone_number == phone_number).first()
    if farmer:
        return farmer

    farmer = Farmer(phone_number=phone_number, registered_via="Voice Call")
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return farmer


def extract_first_number(text: str) -> float | None:
    """Find first number in text (for land size)."""
    matches = re.findall(r"\d+(\.\d+)?", text)
    if not matches:
        return None
    num_str = matches[0][0] if isinstance(matches[0], tuple) else matches[0]
    try:
        return float(num_str)
    except ValueError:
        return None


# ---------- 1) Inbound call from Exotel ----------

@app.post("/exotel/inbound", response_class=PlainTextResponse)
async def exotel_inbound(request: Request, db: Session = Depends(get_db)):
    """
    Called by Exotel when farmer dials your number.
    Starts registration if farmer is new/incomplete,
    otherwise goes to question answering.
    """
    form = await request.form()
    phone_number = form.get("From") or form.get("CallerId")
    exotel_call_id = form.get("CallSid")

    if not phone_number:
        return PlainTextResponse(
            "<Response><Say>Missing phone number</Say></Response>",
            media_type="application/xml",
        )

    farmer = get_or_create_farmer(db, phone_number)

    # create call record
    call = FarmerCall(
        farmer_id=farmer.id,
        phone_number=phone_number,
        exotel_call_id=exotel_call_id,
        status="in_progress",
    )
    db.add(call)
    db.commit()
    db.refresh(call)

    needs_registration = not farmer.name or not farmer.village or not farmer.pincode

    if needs_registration:
        # STEP 1: ask name
        xml = f"""
<Response>
    <Say>Vanakkam. Welcome to AgriVoice. We will register your details now.</Say>
    <Say>Please say your full name after the beep.</Say>
    <Record action="/exotel/recording-callback?step=name&farmer_id={farmer.id}" method="POST" />
</Response>
        """.strip()
    else:
        # already registered -> question flow
        xml = f"""
<Response>
    <Say>Welcome back. Please ask your question after the beep.</Say>
    <Record action="/exotel/recording-callback?step=question&farmer_id={farmer.id}" method="POST" />
</Response>
        """.strip()

    return PlainTextResponse(xml, media_type="application/xml")


# ---------- 2) THIS is the exotel_recording_callback ----------

@app.post("/exotel/recording-callback", response_class=PlainTextResponse)
async def exotel_recording_callback(request: Request, db: Session = Depends(get_db)):
    """
    Exotel sends the recording here after each prompt.

    It uses:
      - ?step=name      -> save farmer.name
      - ?step=location  -> save farmer.village
      - ?step=pincode   -> save farmer.pincode
      - ?step=land      -> save farmer.land_size_hectares
      - ?step=question  -> normal Q&A

    Then it returns XML with the NEXT question / answer.
    """
    # 1) Read step + farmer_id from URL
    step = request.query_params.get("step", "question")
    farmer_id = request.query_params.get("farmer_id")

    if not farmer_id:
        return PlainTextResponse(
            "<Response><Say>Missing farmer information.</Say></Response>",
            media_type="application/xml",
        )

    farmer = db.query(Farmer).get(int(farmer_id))
    if not farmer:
        return PlainTextResponse(
            "<Response><Say>Farmer not found.</Say></Response>",
            media_type="application/xml",
        )

    # 2) Get recording URL from Exotel payload
    form = await request.form()
    recording_url = form.get("RecordingUrl") or form.get("recording_url")
    phone_number = form.get("From") or form.get("CallerId")

    if not recording_url:
        return PlainTextResponse(
            "<Response><Say>Could not find recording.</Say></Response>",
            media_type="application/xml",
        )

    # 3) STT: convert audio -> text
    transcript = transcribe_audio(
        recording_url, language_code=farmer.language or "en"
    ).strip()

    # 4) Handle each registration step

    # ---- STEP: name ----
    if step == "name":
        farmer.name = transcript
        db.commit()

        xml = f"""
<Response>
    <Say>Thank you {farmer.name}.</Say>
    <Say>Now please say your village and district. For example, Orathanadu, Thanjavur.</Say>
    <Record action="/exotel/recording-callback?step=location&farmer_id={farmer.id}" method="POST" />
</Response>
        """.strip()
        return PlainTextResponse(xml, media_type="application/xml")

    # ---- STEP: location ----
    elif step == "location":
        farmer.village = transcript
        db.commit()

        xml = f"""
<Response>
    <Say>Got it. Now please say your PIN code.</Say>
    <Record action="/exotel/recording-callback?step=pincode&farmer_id={farmer.id}" method="POST" />
</Response>
        """.strip()
        return PlainTextResponse(xml, media_type="application/xml")

    # ---- STEP: pincode ----
    elif step == "pincode":
        digits = re.findall(r"\d", transcript)
        if len(digits) >= 6:
            farmer.pincode = "".join(digits[:6])
        db.commit()

        xml = f"""
<Response>
    <Say>Thank you. Now please say your land size in hectares. For example, two point five hectares.</Say>
    <Record action="/exotel/recording-callback?step=land&farmer_id={farmer.id}" method="POST" />
</Response>
        """.strip()
        return PlainTextResponse(xml, media_type="application/xml")

    # ---- STEP: land ----
    elif step == "land":
        size = extract_first_number(transcript)
        if size is not None:
            farmer.land_size_hectares = size

        farmer.status = "Pending"
        if farmer.eligibility_score is None:
            farmer.eligibility_score = 80

        db.commit()

        xml = f"""
<Response>
    <Say>Registration completed. Thank you {farmer.name}.</Say>
    <Say>Your details will be verified by the post office. You will receive updates by SMS.</Say>
    <Hangup />
</Response>
        """.strip()
        return PlainTextResponse(xml, media_type="application/xml")

    # ---- STEP: question (normal AI reply) ----
    elif step == "question":
        call = (
            db.query(FarmerCall)
            .filter(FarmerCall.farmer_id == farmer.id)
            .order_by(FarmerCall.id.desc())
            .first()
        )

        farmer_profile = {
            "name": farmer.name,
            "village": farmer.village,
            "pincode": farmer.pincode,
            "land_size_hectares": farmer.land_size_hectares,
        }
        intent, answer_text = generate_ai_reply(
            transcript, farmer_profile, language_code=farmer.language or "en"
        )

        fq = FarmerQuery(
            farmer_id=farmer.id,
            call_id=call.id if call else None,
            question_text=transcript,
            answer_text=answer_text,
            intent=intent,
        )
        db.add(fq)
        db.commit()

        xml = f"""
<Response>
    <Say>{answer_text}</Say>
    <Say>Thank you for calling AgriVoice.</Say>
    <Hangup />
</Response>
        """.strip()
        return PlainTextResponse(xml, media_type="application/xml")

    # fallback
    xml = "<Response><Say>Unknown step.</Say><Hangup/></Response>"
    return PlainTextResponse(xml, media_type="application/xml")
