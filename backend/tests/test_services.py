"""Remote notarization (Connecticut) and print-and-mail orders."""
from datetime import datetime, timezone

from tests.conftest import make_user

API = "/api/v1"


async def _doc(client, u, pages=3):
    import io
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(612, 792)
    buf = io.BytesIO(); w.write(buf); data = buf.getvalue()
    mid = (await client.post(f"{API}/matters", headers=u["h"], json={"title": "Motion", "jurisdiction_code": "CT", "answers": {}})).json()["id"]
    up = (await client.post(f"{API}/documents/upload", headers=u["h"], json={"matter_id": mid, "filename": "motion.pdf", "total_bytes": len(data)})).json()["upload_id"]
    await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=data)
    return (await client.post(f"{API}/documents/upload/{up}/complete", headers=u["h"])).json()["document_id"]


async def _make_staff(user_id_username, role="notary"):
    from sqlalchemy import select
    from app.db import session as s
    from app.models.accounts import Role, User
    async with s._sessionmaker() as db:
        u = (await db.execute(select(User).where(User.username == user_id_username))).scalar_one()
        u.role = Role(role)
        await db.commit()


async def test_notary_connecticut_flow(client):
    rules = (await client.get(f"{API}/services/notary/rules")).json()
    assert rules["fee_cents_per_act"] == 1000 and {"code": "CT", "available": True} in rules["states"]
    popup = (await client.get(f"{API}/services/notary/rules/CT")).json()
    assert "3-95b" in popup["popup"] and "trust" in popup["popup"]
    assert (await client.get(f"{API}/services/notary/rules/NY")).status_code == 404
    u, notary = await make_user(client), await make_user(client)
    doc = await _doc(client, u)
    bad = await client.post(f"{API}/services/notary", headers=u["h"], json={
        "document_ids": [doc], "signer_state": "CT", "acts": 2, "rules_confirmed": False, "not_excluded_confirmed": True})
    assert bad.status_code == 400
    r = (await client.post(f"{API}/services/notary", headers=u["h"], json={
        "document_ids": [doc], "signer_state": "ct", "acts": 2, "rules_confirmed": True, "not_excluded_confirmed": True})).json()
    assert r["fee_cents"] == 2000
    await client.post(f"{API}/billing/test-confirm/{r['reference']}", headers=u["h"])
    assert (await client.get(f"{API}/services/mine", headers=u["h"])).json()["notary"][0]["status"] == "requested"
    assert (await client.get(f"{API}/services/staff/queue", headers=notary["h"])).status_code == 403
    await _make_staff(notary["username"])
    q = (await client.get(f"{API}/services/staff/queue", headers=notary["h"])).json()
    rid = next(x["id"] for x in q["notary"] if x["id"] == r["id"])
    assert (await client.get(f"{API}/services/staff/notary/{rid}/documents/{doc}", headers=notary["h"])).status_code == 200
    await client.post(f"{API}/services/staff/notary/{rid}", headers=notary["h"], json={
        "action": "schedule", "scheduled_at": datetime(2026, 12, 4, 15, tzinfo=timezone.utc).isoformat()})
    assert "url" in (await client.get(f"{API}/services/notary/{rid}/video", headers=u["h"])).json()
    for a in ("call_done", "original_received", "complete"):
        assert (await client.post(f"{API}/services/staff/notary/{rid}", headers=notary["h"], json={"action": a})).status_code == 200
    assert (await client.get(f"{API}/services/mine", headers=u["h"])).json()["notary"][0]["status"] == "completed"


async def test_print_quote_and_order(client):
    from app.api.v1.services import mail_date
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    assert str(mail_date(datetime(2026, 12, 2, 10, tzinfo=ny))) == "2026-12-02"      # Wednesday morning: same day
    assert str(mail_date(datetime(2026, 12, 2, 15, tzinfo=ny))) == "2026-12-03"      # after 2 pm: next day
    assert str(mail_date(datetime(2026, 12, 4, 16, tzinfo=ny))) == "2026-12-07"      # Friday afternoon: Monday
    u = await make_user(client)
    doc = await _doc(client, u, pages=5)
    body = {"document_ids": [doc], "recipients": [
        {"name": "Clerk, Superior Court", "address": "95 Washington St, Hartford, CT 06106", "role": "court", "copies": 2},
        {"name": "Opposing party", "address": "1 Main St, Hartford, CT 06103", "role": "party", "copies": 1}]}
    q = (await client.post(f"{API}/services/print/quote", headers=u["h"], json=body)).json()
    assert q["printed_pages"] == 15 and q["print_cents"] == 1500 and q["handling_cents"] == 1000
    assert q["total_cents"] == 1500 + 1000 + 2 * 1390
    o = (await client.post(f"{API}/services/print", headers=u["h"], json=body)).json()
    await client.post(f"{API}/billing/test-confirm/{o['reference']}", headers=u["h"])
    assert (await client.get(f"{API}/services/mine", headers=u["h"])).json()["print"][0]["status"] == "paid"
