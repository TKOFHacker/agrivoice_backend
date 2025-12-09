# schemas.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class FarmerBase(BaseModel):
    phone_number: str

    # Basic profile
    name: Optional[str] = None
    language: Optional[str] = None
    village: Optional[str] = None
    district: Optional[str] = None
    pincode: Optional[str] = None
    crop_type: Optional[str] = None

    # KYC / ID
    aadhaar_number: Optional[str] = None

    # Loan details
    loan_account_number: Optional[str] = None
    loan_amount: Optional[float] = None
    loan_status: Optional[str] = None
    loan_bank_name: Optional[str] = None
    loan_scheme_name: Optional[str] = None


class FarmerCreate(FarmerBase):
    # For now, same as base; you can later make some required
    pass


class Farmer(FarmerBase):
    id: int
    registration_ts: datetime

    class Config:
        orm_mode = True
