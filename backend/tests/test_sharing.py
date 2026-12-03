"""Member-to-member sharing: allow once, allow always, deny, revoke, view-only, logged."""
from datetime import datetime, timedelta, timezone

from tests.conftest import make_user

API = "/api/v1"


async def _case_with_file(client, u):
    mid = (await client.post(f"{API}/matters", headers=u["h"], json={
        "title": "Probate appeal", "jurisdiction_code": "CT", "answers": {"issue": "trust"}})).json()["id"]
    content = b"%PDF-1.4 shared file " * 50
    up = (await client.post(f"{API}/documents/upload", headers=u["h"],
                            json={"matter_id": mid, "filename": "decree.pdf", "total_bytes": len(content)})).json()["upload_id"]
    await client.put(f"{API}/documents/upload/{up}?offset=0", headers=u["h"], content=content)
    doc = (await client.post(f"{API}/documents/upload/{up}/complete", headers=u["h"])).json()["document_id"]
    return mid, doc, content


async def test_request_allow_once_then_ends(client):
    owner, viewer = await make_user(client), await make_user(client)
    mid, doc, content = await _case_with_file(client, owner)
    # Nothing visible before permission
    sid = (await client.post(f"{API}/sharing/requests", headers=viewer["h"],
                             json={"owner_username": owner["username"], "note": "To help with the appeal"})).json()["id"]
    assert (await client.get(f"{API}/sharing/shared/{sid}", headers=viewer["h"])).status_code == 403
    ov = (await client.get(f"{API}/sharing", headers=owner["h"])).json()
    assert ov["requests_to_me"][0]["id"] == sid
    # Only the owner can decide
    assert (await client.post(f"{API}/sharing/{sid}/decide", headers=viewer["h"], json={"decision": "allow_always"})).status_code == 404
    assert (await client.post(f"{API}/sharing/{sid}/decide", headers=owner["h"], json={"decision": "allow_once"})).json()["mode"] == "one_time"
    folder = (await client.get(f"{API}/sharing/shared/{sid}", headers=viewer["h"])).json()
    assert folder["matters"][0]["documents"][0]["filename"] == "decree.pdf"
    assert (await client.get(f"{API}/sharing/shared/{sid}/documents/{doc}", headers=viewer["h"])).content == content
    # The viewer cannot use the owner's own routes
    assert (await client.get(f"{API}/documents/{doc}/download", headers=viewer["h"])).status_code == 404
    # The owner sees the log
    log = (await client.get(f"{API}/sharing", headers=owner["h"])).json()["my_shares"][0]["log"]
    assert {e["action"] for e in log} == {"list", "download"}
    # After the one-time window the share is closed
    from app.db import session as s
    from app.models.matters import FolderShare
    async with s._sessionmaker() as db:
        sh = await db.get(FolderShare, __import__("uuid").UUID(sid))
        sh.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db.commit()
    assert (await client.get(f"{API}/sharing/shared/{sid}", headers=viewer["h"])).status_code == 403


async def test_grant_always_one_case_and_revoke_and_deny(client):
    owner, viewer, other = await make_user(client), await make_user(client), await make_user(client)
    mid, doc, _ = await _case_with_file(client, owner)
    mid2, doc2, _ = await _case_with_file(client, owner)
    sid = (await client.post(f"{API}/sharing/grants", headers=owner["h"], json={
        "viewer_username": viewer["username"], "matter_id": mid, "mode": "permanent"})).json()["id"]
    f = (await client.get(f"{API}/sharing/shared/{sid}", headers=viewer["h"])).json()
    assert [m["id"] for m in f["matters"]] == [mid]
    assert (await client.get(f"{API}/sharing/shared/{sid}/documents/{doc2}", headers=viewer["h"])).status_code == 404
    assert (await client.get(f"{API}/sharing/shared/{sid}", headers=other["h"])).status_code == 404
    await client.post(f"{API}/sharing/{sid}/revoke", headers=owner["h"])
    assert (await client.get(f"{API}/sharing/shared/{sid}", headers=viewer["h"])).status_code == 403
    rid = (await client.post(f"{API}/sharing/requests", headers=other["h"], json={"owner_username": owner["username"]})).json()["id"]
    assert (await client.post(f"{API}/sharing/{rid}/decide", headers=owner["h"], json={"decision": "deny"})).json()["status"] == "denied"
    assert (await client.get(f"{API}/sharing/shared/{rid}", headers=other["h"])).status_code == 403
