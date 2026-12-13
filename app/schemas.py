"""Dışarıdan gelen verinin şekli. Kurala uymayan istek daha içeri girmeden reddedilir."""
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Setup(Base):
    code: str = Field(min_length=1, max_length=100)
    shop_name: str = Field(min_length=2, max_length=60)
    area: str = Field(default="", max_length=60)
    barber_name: str = Field(min_length=2, max_length=40)
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=10, max_length=128)


class Login(Base):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class PasswordChange(Base):
    current: str = Field(min_length=1, max_length=128)
    new: str = Field(min_length=10, max_length=128)


class Booking(Base):
    service_id: int
    barber_id: int
    day: date
    start_min: int = Field(ge=0, lt=1440)
    name: str = Field(min_length=2, max_length=60)
    phone: str = Field(max_length=25)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        digits = re.sub(r"[\s()\-.]", "", value)
        if not re.fullmatch(r"\+?\d{10,14}", digits):
            raise ValueError("Telefon numarasını kontrol edin.")
        # 0533..., +90533..., 90533... aynı numara sayılsın
        digits = digits.lstrip("+")
        if digits.startswith("90") and len(digits) == 12:
            digits = "0" + digits[2:]
        elif len(digits) == 10 and not digits.startswith("0"):
            digits = "0" + digits
        return digits


class Token(Base):
    token: str = Field(min_length=10, max_length=100)


class StatusChange(Base):
    status: Literal["geldi", "gelmedi", "iptal"]


class ShopInfo(Base):
    name: str = Field(min_length=2, max_length=60)
    area: str = Field(default="", max_length=60)
    phone: str = Field(max_length=25, pattern=r"^[0-9+()\s\-]*$")


class Service(Base):
    name: str = Field(min_length=2, max_length=60)
    minutes: int = Field(ge=5, le=240)
    price: int = Field(ge=0, le=100000)


class Barber(Base):
    name: str = Field(min_length=2, max_length=40)


class DayHours(Base):
    weekday: int = Field(ge=0, le=6)
    is_open: bool
    open_min: int = Field(ge=0, le=1439)
    close_min: int = Field(ge=1, le=1440)


class Hours(Base):
    days: list[DayHours] = Field(min_length=7, max_length=7)
