from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Float
from sqlalchemy.orm import relationship
from datetime import datetime

from database import Base


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)

    # identity / contact
    name = Column(String(100), nullable=True)
    phone_number = Column(String(20), unique=True, index=True, nullable=False)
    language = Column(String(10), nullable=True)

    # location & land
    village = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    pincode = Column(String(10), nullable=True)
    land_size_hectares = Column(Float, nullable=True)

    # registration meta
    registered_via = Column(String(50), default="Voice Call")  # Voice Call / Web Form / Manual Entry
    registration_ts = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="Pending")             # Pending / Approved / Rejected
    eligibility_score = Column(Integer, nullable=True)         # 0–100

    # ID & loan
    aadhaar_number = Column(String(20), nullable=True)
    loan_account_number = Column(String(50), nullable=True)
    loan_amount = Column(Float, nullable=True)
    loan_status = Column(String(50), nullable=True)
    loan_bank_name = Column(String(100), nullable=True)
    loan_scheme_name = Column(String(100), nullable=True)

    # relationships
    calls = relationship("FarmerCall", back_populates="farmer")
    queries = relationship("FarmerQuery", back_populates="farmer")


class FarmerCall(Base):
    __tablename__ = "farmer_calls"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id"), nullable=True)
    phone_number = Column(String(20), index=True, nullable=False)
    exotel_call_id = Column(String(100), index=True, nullable=True)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    status = Column(String(50), default="in_progress")

    farmer = relationship("Farmer", back_populates="calls")
    queries = relationship("FarmerQuery", back_populates="call")


class FarmerQuery(Base):
    __tablename__ = "farmer_queries"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id"), nullable=True)
    call_id = Column(Integer, ForeignKey("farmer_calls.id"), nullable=True)
    question_text = Column(Text, nullable=True)
    answer_text = Column(Text, nullable=True)
    intent = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    farmer = relationship("Farmer", back_populates="queries")
    call = relationship("FarmerCall", back_populates="queries")
