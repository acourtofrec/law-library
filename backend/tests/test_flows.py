"""End-to-end checks of the decisions recorded in the Website protocol."""
import base64
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select, text

from tests.conftest import AGENT, last_code, make_user, publish_agreement

API = "/api/v1"


async def add_doc(client, title, jur="CT", citation=None, kind="opinion"):
    r = await client.post("/api/internal/agent/library/documents", headers=AGENT, json={
        "catalog_id": f"T-{uuid.uuid4().hex[:10]}", "kind": kind, "title": title, "jurisdiction_code": jur,
        "decision_date": "1990-05-01", "standard_citation": citation or f"{uuid.uuid4().int % 900} Conn. 1",
        "summary": f"{title} summary written from the opinion text.", "full_text": f"Full text of {title}.",
        "status": "good_law"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


async def test_free_account_signin_needs_no_second_factor(client):
    u = await make_user(client)
    assert u["factor"] == "none"
    r = await client.get(f"{API}/account/me", headers=u["h"])
    assert r.status_code == 200 and r.json()["entitlements"]["tier_codes"] == ["free"]


async def test_unverified_email_cannot_sign_in(client):
    ag1 = await publish_agreement("AG1")
    r = await client.post(f"{API}/auth/register", json={"email": "nv@example.com", "password": "correct horse battery",
                          "username": "not_verified", "age_confirmed": True, "agreement_version_id": ag1})
    assert r.status_code == 201
    r = await client.post(f"{API}/auth/login", json={"email": "nv@example.com", "password": "correct horse battery"})
    assert r.status_code == 403


async def test_under_18_refused(client):
    ag1 = await publish_agreement("AG1")
    r = await client.post(f"{API}/auth/register", json={"email": "kid@example.com", "password": "correct horse battery",
                          "username": "kid_user", "age_confirmed": False, "agreement_version_id": ag1})
    assert r.status_code == 400


async def test_search_cited_by_and_free_limit_p1(client):
    a = await add_doc(client, "Marbury Test v. Madison", citation="5 U.S. 137")
    b = await client.post("/api/internal/agent/library/documents", headers=AGENT, json={
        "catalog_id": "CITER-1", "kind": "opinion", "title": "Citing Case", "jurisdiction_code": "CT",
        "standard_citation": "300 Conn. 1", "full_text": "relies on Marbury", "cites": ["5 U.S. 137"]})
    assert b.status_code == 200
    r = await client.get(f"{API}/library/search", params={"q": "Marbury"})
    assert r.json()["total"] >= 1
    u = await make_user(client)
    ids = [a] + [await add_doc(client, f"Case {i}") for i in range(3)]
    r = await client.get(f"{API}/library/documents/{a}", headers=u["h"])
    assert r.status_code == 200
    body = r.json()
    assert body["cited_by"][0]["citation"] == "300 Conn. 1" and body["free_cases_today"]["used"] == 1
    for i in ids[1:3]:
        assert (await client.get(f"{API}/library/documents/{i}", headers=u["h"])).status_code == 200
    r = await client.get(f"{API}/library/documents/{ids[3]}", headers=u["h"])
    assert r.status_code == 402 and r.json()["detail"]["paywall"] == "P1"


async def test_paid_state_tier_needs_agreement_text_code_then_unlimited(client):
    u = await make_user(client)
    r = await client.post(f"{API}/billing/checkout", headers=u["h"], json={"tier_code": "state", "state_code": "CT"})
    assert r.status_code == 409 and r.json()["detail"]["agreement"] == "AG2"
    ag2 = await publish_agreement("AG2")
    await client.post(f"{API}/account/agreements/{ag2}/accept", headers=u["h"])
    r = await client.post(f"{API}/billing/checkout", headers=u["h"], json={"tier_code": "state", "state_code": "CT"})
    assert r.status_code == 200 and r.json()["test_mode"]
    await client.post(f"{API}/billing/test-confirm/{r.json()['reference']}", headers=u["h"])
    # Next sign-in: paid tier requires a text code; no phone yet -> set it up
    r = await client.post(f"{API}/auth/login", json={"email": u["email"], "password": u["password"]})
    assert r.json()["second_factor"] == "sms_setup"
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    client.cookies.clear()
    assert (await client.get(f"{API}/library/documents/{uuid.uuid4()}", headers=h)).status_code == 403
    await client.post(f"{API}/account/phone", headers=h, json={"phone": "+18605550100"})
    r = await client.post(f"{API}/account/phone/verify", headers=h, json={"code": last_code("+18605550100")})
    assert r.status_code == 200
    ids = [await add_doc(client, f"Paid {i}") for i in range(5)]
    for i in ids:
        assert (await client.get(f"{API}/library/documents/{i}", headers=h)).status_code == 200
    fed = await add_doc(client, "Federal case", jur="US")
    r = await client.get(f"{API}/library/documents/{fed}", headers=h)
    assert r.status_code == 402 and r.json()["detail"]["paywall"] == "P2"
    # Later sign-ins send a text code
    r = await client.post(f"{API}/auth/login", json={"email": u["email"], "password": u["password"]})
    assert r.json()["second_factor"] == "sms"
    h2 = {"Authorization": f"Bearer {r.json()['token']}"}
    client.cookies.clear()
    r = await client.post(f"{API}/auth/mfa", headers=h2, json={"method": "sms", "code": last_code("+18605550100")})
    assert r.status_code == 200


async def test_matter_flow_options_paywall_and_agent_folder_access(client):
    u = await make_user(client)
    r = await client.post(f"{API}/matters", headers=u["h"], json={
        "title": "Small claims", "jurisdiction_code": "CT", "answers": {"court": "Superior", "issue": "contract"}})
    mid = r.json()["id"]
    # chunked upload, resumable
    content = b"%PDF-1.4 test document " * 1000
    r = await client.post(f"{API}/documents/upload", headers=u["h"],
                          json={"matter_id": mid, "filename": "lease.pdf", "total_bytes": len(content)})
    up = r.json()["upload_id"]
    half = len(content) // 2
    assert (await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=content[:half])).status_code == 200
    assert (await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=content[half:])).status_code == 409
    await client.put(f"{API}/documents/upload/{up}?offset={half}", headers=u["h"], content=content[half:])
    r = await client.post(f"{API}/documents/upload/{up}/complete", headers=u["h"])
    doc_id = r.json()["document_id"]
    assert (await client.get(f"{API}/documents/{doc_id}/download", headers=u["h"])).content == content
    # agent unlocks the folder, reads the file, delivers options
    r = await client.post(f"/api/internal/agent/matters/{mid}/unlock", headers=AGENT,
                          json={"agent": "intake", "purpose": "evaluate"})
    assert r.status_code == 200 and r.json()["intake"]["issue"] == "contract"
    unlock = r.json()["unlock_id"]
    r = await client.get(f"/api/internal/agent/matters/{mid}/documents/{doc_id}", headers=AGENT,
                         params={"unlock_id": unlock})
    assert r.content == content
    r = await client.post(f"/api/internal/agent/matters/{mid}/fulfill", headers=AGENT, json={
        "unlock_id": unlock, "options": [
            {"group": "Motions", "code": "M1", "title": "Motion to dismiss"},
            {"group": "Affidavits", "code": "A1", "title": "Affidavit of facts", "recommended": True}]})
    assert r.json()["status"] == "options_ready"
    opts = (await client.get(f"{API}/matters/{mid}/options", headers=u["h"])).json()
    assert opts[0]["group"] == "Affidavits"   # affidavits first
    r = await client.post(f"{API}/matters/{mid}/options/{opts[0]['id']}/select", headers=u["h"])
    assert r.status_code == 402 and r.json()["detail"]["paywall"] == "P3"
    # wrong agent cannot unlock while another holds the matter; hand-off passes the key
    r = await client.post(f"/api/internal/agent/matters/{mid}/unlock", headers=AGENT,
                          json={"agent": "drafting", "purpose": "draft"})
    assert r.status_code == 409
    r = await client.post(f"/api/internal/agent/matters/{mid}/handoff", headers=AGENT,
                          json={"unlock_id": unlock, "to_agent": "drafting", "reason": "rework"})
    assert r.json()["held_by"] == "drafting"
    r = await client.post(f"/api/internal/agent/matters/{mid}/unlock", headers=AGENT,
                          json={"agent": "drafting", "purpose": "draft"})
    assert r.status_code == 200
    # previous requests: title and date only
    reqs = (await client.get(f"{API}/account/requests", headers=u["h"])).json()
    assert reqs[0]["title"] == "Small claims" and set(reqs[0]) == {"title", "date"}


async def test_agent_api_requires_key(client):
    assert (await client.get("/api/internal/agent/healthz")).status_code == 401
    assert (await client.get("/api/internal/agent/healthz", headers={"Authorization": "Bearer wrong"})).status_code == 401
    assert (await client.get("/api/internal/agent/healthz", headers=AGENT)).status_code == 200


async def test_publish_split_rule(client):
    r = await client.post("/api/internal/agent/publish", headers=AGENT, json={
        "kind": "case_counter", "slug": "counter-ct", "title": "CT cases", "body": "1,000",
        "source_citation": "Connecticut Judicial Branch"})
    assert r.json()["status"] == "published"
    r = await client.post("/api/internal/agent/publish", headers=AGENT, json={
        "kind": "notice", "slug": "notice-1", "title": "Rule change", "body": "Practice Book amended"})
    assert r.json()["status"] == "pending_approval"
    r = await client.post("/api/internal/agent/publish", headers=AGENT, json={
        "kind": "new_case_banner", "slug": "banner-x", "title": "New case", "body": "x"})
    assert r.json()["status"] == "pending_approval"   # no official source given -> held


async def test_deadline_conflict_warning(client):
    from app.db import session as s
    from app.models.library import DeadlineRule, Jurisdiction
    async with s._sessionmaker() as db:
        ct = (await db.execute(select(Jurisdiction).where(Jurisdiction.code == "CT"))).scalar_one()
        rule = DeadlineRule(jurisdiction_id=ct.id, rule_citation="Practice Book § 63-1", trigger_event="notice of decision",
                            days=20, day_type="calendar")
        db.add(rule)
        await db.commit()
        rid = str(rule.id)
    u = await make_user(client)
    r = await client.post(f"{API}/deadlines", headers=u["h"], json={
        "title": "Appeal", "due_on": str(date(2027, 1, 30)), "trigger_date": "2027-01-01", "deadline_rule_id": rid})
    assert r.json()["conflict"] is True and "2027-01-21" in r.json()["note"]


async def test_board_rules_checkbox_and_year_reset(client):
    from app.db import session as s
    from app.models.community import BoardCategory, BoardThread
    async with s._sessionmaker() as db:
        cat = BoardCategory(kind="subject", code=f"c{uuid.uuid4().hex[:6]}", name_key="board.general")
        db.add(cat)
        await db.commit()
        cid = str(cat.id)
    u = await make_user(client)
    r = await client.post(f"{API}/board/threads", headers=u["h"], json={"category_id": cid, "title": "Hello", "body": "First"})
    assert r.status_code == 409 and r.json()["detail"]["agreement"] == "BRD"
    brd = await publish_agreement("BRD")
    await client.post(f"{API}/account/agreements/{brd}/accept", headers=u["h"])
    r = await client.post(f"{API}/board/threads", headers=u["h"], json={"category_id": cid, "title": "Hello", "body": "First"})
    tid = r.json()["id"]
    async with s._sessionmaker() as db:
        await db.execute(text("UPDATE board_threads SET purge_after = now() + interval '1 day' WHERE id = :i"), {"i": tid})
        await db.commit()
    await client.post(f"{API}/board/threads/{tid}/posts", headers=u["h"], json={"body": "Reply"})
    async with s._sessionmaker() as db:
        t = await db.get(BoardThread, uuid.UUID(tid))
        assert (t.purge_after - t.last_post_at).days >= 364


async def test_signed_agreements_are_permanent(client):
    u = await make_user(client)
    from app.db import session as s
    async with s._sessionmaker() as db:
        with pytest.raises(Exception, match="permanent record"):
            await db.execute(text("DELETE FROM agreement_acceptances"))
        await db.rollback()


async def test_special_master_requires_tier_popup_and_payment(client):
    u = await make_user(client)
    r = await client.get(f"{API}/special-master/slots", headers=u["h"])
    assert r.status_code == 402 and r.json()["detail"]["paywall"] == "P4"


async def test_prices_match_gram_decisions(client):
    tiers = {t["code"]: t["price_cents"] for t in (await client.get(f"{API}/billing/tiers")).json()["tiers"]}
    assert tiers == {"free": 0, "state": 3999, "federal": 5999, "federal_state": 7999, "full_admin": 13999,
                     "member_gram": 2999, "special_master": 20999, "session_extra": 8999, "session_member": 4999}


async def test_phone_registers_for_push_alerts(client):
    u = await make_user(client)
    tok = "fcm-token-" + "x" * 40
    r = await client.post(f"{API}/account/devices", headers=u["h"], json={"token": tok, "platform": "ios"})
    assert r.status_code == 200
    assert (await client.post(f"{API}/account/devices", headers=u["h"], json={"token": tok, "platform": "windows"})).status_code == 400
    from app.db import session as s
    from app.models.devices import DeviceToken
    async with s._sessionmaker() as db:
        d = (await db.execute(select(DeviceToken).where(DeviceToken.token == tok))).scalar_one()
        assert d.platform == "ios" and d.disabled_at is None


async def test_board_block_hides_posts(client):
    from app.db import session as s
    from app.models.community import BoardCategory
    async with s._sessionmaker() as db:
        cat = BoardCategory(kind="subject", code=f"b{uuid.uuid4().hex[:6]}", name_key="board.general")
        db.add(cat)
        await db.commit()
        cid = str(cat.id)
    brd = await publish_agreement("BRD")
    a, b = await make_user(client), await make_user(client)
    for u in (a, b):
        await client.post(f"{API}/account/agreements/{brd}/accept", headers=u["h"])
    tid = (await client.post(f"{API}/board/threads", headers=a["h"], json={"category_id": cid, "title": "Topic", "body": "A says"})).json()["id"]
    await client.post(f"{API}/board/threads/{tid}/posts", headers=b["h"], json={"body": "B says"})
    assert len((await client.get(f"{API}/board/threads/{tid}", headers=a["h"])).json()["posts"]) == 2
    await client.post(f"{API}/board/users/{b['username']}/block", headers=a["h"])
    posts = (await client.get(f"{API}/board/threads/{tid}", headers=a["h"])).json()["posts"]
    assert [p["body"] for p in posts] == ["A says"]


async def test_podcasts_balanced_and_resources_directory(client):
    pods = (await client.get(f"{API}/library/education?kind=podcast")).json()
    labels = sorted(p["approach"] for p in pods)
    assert labels == ["Left", "Left", "Middle ground", "Middle ground", "Right", "Right"]
    assert len((await client.get(f"{API}/library/education?kind=course")).json()) == 4
    r = await client.post("/api/internal/agent/resources", headers=AGENT, json={
        "category": "efiling", "jurisdiction_code": "ct", "title": "Connecticut Judicial Branch e-services",
        "url": "https://www.jud.ct.gov"})
    assert r.status_code == 200, r.text
    ct = (await client.get(f"{API}/library/resources?category=efiling&jurisdiction=CT")).json()["items"]
    assert {i["title"] for i in ct} >= {"PACER (federal court records and e-filing)", "Connecticut Judicial Branch e-services"}
    ny = (await client.get(f"{API}/library/resources?category=efiling&jurisdiction=NY")).json()["items"]
    assert all(i["jurisdiction"] is None for i in ny)


async def test_case_audio_link(client):
    doc = await add_doc(client, "Audio v. Case", jur="US", citation="999 U.S. 1")
    await client.post("/api/internal/agent/library/documents", headers=AGENT, json={
        "catalog_id": "AUDIO-1", "kind": "opinion", "title": "Audio v. Case 2", "jurisdiction_code": "US",
        "audio_url": "https://www.oyez.org/cases/x"})
    u = await make_user(client)
    from app.db import session as s
    from app.models.library import LibraryDocument
    async with s._sessionmaker() as db:
        d = (await db.execute(select(LibraryDocument).where(LibraryDocument.catalog_id == "AUDIO-1"))).scalar_one()
    r = await client.get(f"{API}/library/documents/{d.id}", headers=u["h"])
    assert r.json()["audio_url"] == "https://www.oyez.org/cases/x"


async def test_chat_now_reply_from_gram(client):
    u = await make_user(client)
    tid = (await client.post(f"{API}/messages/threads", headers=u["h"], json={"kind": "chat_now", "body": "Where are fee waiver forms?"})).json()["id"]
    pend = (await client.get("/api/internal/agent/messages/pending", headers=AGENT)).json()
    assert any(p["thread_id"] == tid and "fee waiver" in p["message"] for p in pend)
    r = await client.post(f"/api/internal/agent/messages/{tid}/reply", headers=AGENT, json={"body": "See Resources, fee waivers."})
    assert r.status_code == 201
    msgs = (await client.get(f"{API}/messages/threads/{tid}", headers=u["h"])).json()["messages"]
    assert msgs[-1]["from"] == "gram"
    pend = (await client.get("/api/internal/agent/messages/pending", headers=AGENT)).json()
    assert not any(p["thread_id"] == tid for p in pend)
