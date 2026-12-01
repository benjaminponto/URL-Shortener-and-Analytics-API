from datetime import date, datetime

from pydantic import BaseModel, Field, HttpUrl


class UrlCreate(BaseModel):
    target_url: HttpUrl
    custom_code: str | None = Field(
        default=None, min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$"
    )


class UrlOut(BaseModel):
    code: str
    short_url: str
    target_url: str
    created_at: datetime
    total_clicks: int = 0


class DailyClicks(BaseModel):
    date: date
    clicks: int


class ReferrerCount(BaseModel):
    referrer: str
    clicks: int


class UrlStats(BaseModel):
    code: str
    target_url: str
    total_clicks: int
    clicks_by_day: list[DailyClicks]
    top_referrers: list[ReferrerCount]
