# ai_logic.py
from typing import Tuple


def transcribe_audio(audio_url: str, language_code: str = "en") -> str:
    """
    TODO: Download audio from audio_url and run STT.
    For now, just return a placeholder text.
    """
    # In real implementation:
    # 1. Download audio file from audio_url
    # 2. Run STT (Whisper, Vosk, cloud STT)
    # 3. Return transcript
    return "dummy transcript from farmer"


def generate_ai_reply(
    transcript: str,
    farmer_profile: dict | None = None,
    language_code: str = "en",
) -> Tuple[str, str]:
    """
    AI logic: understand question or registration info and generate reply.
    Returns (intent, answer_text).
    For now, just dummy values.
    """
    # Example basic heuristic
    if "loan" in transcript.lower():
        intent = "loan_status"
        answer = "Your loan application is under review. You will be updated by SMS."
    else:
        intent = "general_query"
        answer = "We have received your question. Our officer will contact you."

    # In real version: call an LLM with system + user messages.
    # Also handle language: instruct model to reply in language_code.

    return intent, answer


def synthesize_speech(text: str, language_code: str = "en") -> str:
    """
    Turn text into an audio file and return the public URL/path of that audio.
    For Exotel, you can also sometimes send plain text for TTS, depending on flow.
    For now, just return dummy URL.
    """
    # TODO: Use gTTS / cloud TTS / etc. and upload the file somewhere.
    return "https://example.com/dummy_audio_file.wav"
