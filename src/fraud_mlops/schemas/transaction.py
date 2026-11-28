from datetime import UTC
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, StringConstraints

CountryCode = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]{2}$")]


def to_utc(dt: AwareDatetime) -> AwareDatetime:
    return dt.astimezone(UTC)


DatetimeUTC = Annotated[AwareDatetime, AfterValidator(to_utc)]


class RawTransaction(BaseModel):
    transaction_id: str
    amount: float = Field(..., gt=0, description="Valor em BRL")
    card_id: str
    user_id: str
    merchant_id: str
    timestamp: DatetimeUTC
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    country: CountryCode
    card_country: CountryCode
    mcc: str = Field(..., min_length=4, max_length=4)


class LabeledTransaction(RawTransaction):
    is_fraud: int = Field(ge=0, le=1)
    fraud_type: str | None = None
