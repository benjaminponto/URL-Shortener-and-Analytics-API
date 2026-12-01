import secrets
import string
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Click, Url

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7


def generate_code(db: Session) -> str:
    for _ in range(10):
        code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
        if not get_url(db, code):
            return code
    raise RuntimeError("Could not generate a unique code")


def get_url(db: Session, code: str) -> Url | None:
    return db.scalar(select(Url).where(Url.code == code))


def create_url(db: Session, target_url: str, custom_code: str | None) -> Url:
    code = custom_code or generate_code(db)
    url = Url(code=code, target_url=target_url)
    db.add(url)
    db.commit()
    return url


def record_click(db: Session, url: Url, referrer: str | None, user_agent: str | None) -> None:
    db.add(
        Click(
            url_id=url.id,
            referrer=referrer[:2048] if referrer else None,
            user_agent=user_agent[:512] if user_agent else None,
        )
    )
    db.commit()


def total_clicks(db: Session, url_id: int) -> int:
    return db.scalar(select(func.count(Click.id)).where(Click.url_id == url_id)) or 0


def clicks_by_day(db: Session, url_id: int, days: int = 30) -> list[tuple]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    day = func.date(Click.clicked_at)
    rows = db.execute(
        select(day, func.count(Click.id))
        .where(Click.url_id == url_id, Click.clicked_at >= since)
        .group_by(day)
        .order_by(day)
    ).all()
    return [(r[0], r[1]) for r in rows]


def top_referrers(db: Session, url_id: int, limit: int = 5) -> list[tuple]:
    rows = db.execute(
        select(Click.referrer, func.count(Click.id).label("n"))
        .where(Click.url_id == url_id, Click.referrer.is_not(None))
        .group_by(Click.referrer)
        .order_by(func.count(Click.id).desc())
        .limit(limit)
    ).all()
    return [(r[0], r[1]) for r in rows]


def list_urls(db: Session, limit: int = 20) -> list[tuple[Url, int]]:
    rows = db.execute(
        select(Url, func.count(Click.id))
        .outerjoin(Click, Click.url_id == Url.id)
        .group_by(Url.id)
        .order_by(Url.created_at.desc(), Url.id.desc())
        .limit(limit)
    ).all()
    return [(r[0], r[1]) for r in rows]
