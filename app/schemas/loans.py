from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoanCreate(BaseModel):
    member_id: int = Field(gt=0)
    book_id: int = Field(gt=0)


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    book_id: int
    borrowed_at: date
    due_date: date
    returned_at: date | None
    fine: int
    status: Literal["active", "returned"]


class ReservationCreate(BaseModel):
    member_id: int = Field(gt=0)
    book_id: int = Field(gt=0)


class ReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    book_id: int
    status: Literal["waiting", "ready", "fulfilled", "cancelled"]
    created_at: datetime
