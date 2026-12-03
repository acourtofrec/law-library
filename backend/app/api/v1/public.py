"""Public information: site settings and the current text of each agreement."""
from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB
from app.core.config import get_settings
from app.models.agreements import AgreementVersion

router = APIRouter(tags=["public"])


@router.get("/site")
async def site():
    s = get_settings()
    return {"name": s.app_site_name, "languages": s.app_languages, "default_language": s.app_default_language,
            "price_label": s.price_label, "price_note": s.price_note,
            "free_full_cases_per_day": s.free_full_cases_per_day,
            "app_store_url": s.app_store_url or None, "play_store_url": s.play_store_url or None,
            "social": [{"name": n.strip(), "url": u.strip()} for n, _, u in
                       (p.partition("=") for p in s.social_links.split(",")) if n.strip() and u.strip().startswith("https://")]}


@router.get("/agreements/{code}")
async def current_agreement(code: str, language: str = "en", db: AsyncSession = DB):
    v = (await db.execute(select(AgreementVersion).where(
        AgreementVersion.code == code.upper(), AgreementVersion.language == language)
        .order_by(AgreementVersion.version.desc()).limit(1))).scalar_one_or_none()
    if v is None and language != "en":
        v = (await db.execute(select(AgreementVersion).where(AgreementVersion.code == code.upper(),
             AgreementVersion.language == "en").order_by(AgreementVersion.version.desc()).limit(1))).scalar_one_or_none()
    if v is None:
        raise HTTPException(404, "Not published yet")
    return {"id": str(v.id), "code": v.code, "version": v.version, "language": v.language,
            "title": v.title, "body": v.body}
