from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas, services
from .config import settings
from .database import Base, engine, get_db
from .rate_limiter import rate_limit


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="URL Shortener and Analytics API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(rate_limit)],
)


def _to_out(db: Session, url: models.Url) -> schemas.UrlOut:
    return schemas.UrlOut(
        code=url.code,
        short_url=f"{settings.base_url}/{url.code}",
        target_url=url.target_url,
        created_at=url.created_at,
        total_clicks=services.total_clicks(db, url.id),
    )


STATIC_DIR = Path(__file__).parent / "static"


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/urls", response_model=schemas.UrlOut, status_code=201)
def create_short_url(payload: schemas.UrlCreate, db: Session = Depends(get_db)):
    if payload.custom_code and services.get_url(db, payload.custom_code):
        raise HTTPException(409, "Custom code already in use")
    try:
        url = services.create_url(db, str(payload.target_url), payload.custom_code)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Custom code already in use")
    return _to_out(db, url)


@app.get("/api/urls", response_model=list[schemas.UrlOut])
def list_short_urls(limit: int = 20, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    return [
        schemas.UrlOut(
            code=u.code,
            short_url=f"{settings.base_url}/{u.code}",
            target_url=u.target_url,
            created_at=u.created_at,
            total_clicks=n,
        )
        for u, n in services.list_urls(db, limit)
    ]


@app.get("/api/urls/{code}", response_model=schemas.UrlOut)
def get_short_url(code: str, db: Session = Depends(get_db)):
    url = services.get_url(db, code)
    if not url:
        raise HTTPException(404, "Short URL not found")
    return _to_out(db, url)


@app.get("/api/urls/{code}/stats", response_model=schemas.UrlStats)
def get_stats(code: str, db: Session = Depends(get_db)):
    url = services.get_url(db, code)
    if not url:
        raise HTTPException(404, "Short URL not found")
    return schemas.UrlStats(
        code=url.code,
        target_url=url.target_url,
        total_clicks=services.total_clicks(db, url.id),
        clicks_by_day=[
            schemas.DailyClicks(
                date=d if isinstance(d, date) else date.fromisoformat(str(d)), clicks=n
            )
            for d, n in services.clicks_by_day(db, url.id)
        ],
        top_referrers=[
            schemas.ReferrerCount(referrer=r, clicks=n)
            for r, n in services.top_referrers(db, url.id)
        ],
    )


@app.delete("/api/urls/{code}", status_code=204)
def delete_short_url(code: str, db: Session = Depends(get_db)):
    url = services.get_url(db, code)
    if not url:
        raise HTTPException(404, "Short URL not found")
    db.delete(url)
    db.commit()


# Registered last so it doesn't shadow /health or /api routes.
@app.get("/{code}")
def redirect(code: str, request: Request, db: Session = Depends(get_db)):
    url = services.get_url(db, code)
    if not url:
        raise HTTPException(404, "Short URL not found")
    services.record_click(
        db, url, request.headers.get("referer"), request.headers.get("user-agent")
    )
    return RedirectResponse(url.target_url, status_code=307)
