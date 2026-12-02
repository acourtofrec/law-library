"""Push alerts through Firebase Cloud Messaging (HTTP v1), which delivers to both Android and
iPhone (Apple's push key is uploaded once in the Firebase console). Off until configured:
FCM_PROJECT_ID and FCM_SERVICE_ACCOUNT_FILE (the service-account JSON from Firebase)."""
import json
import logging
import time

import httpx
import jwt

from app.core.config import get_settings

log = logging.getLogger("push")
_token: dict = {"value": None, "exp": 0}


def enabled() -> bool:
    s = get_settings()
    return bool(s.fcm_project_id and s.fcm_service_account_file)


async def _access_token(client: httpx.AsyncClient) -> str:
    if _token["value"] and _token["exp"] > time.time() + 60:
        return _token["value"]
    sa = json.load(open(get_settings().fcm_service_account_file))
    now = int(time.time())
    assertion = jwt.encode({
        "iss": sa["client_email"], "scope": "https://www.googleapis.com/auth/firebase.messaging",
        "aud": sa["token_uri"], "iat": now, "exp": now + 3600,
    }, sa["private_key"], algorithm="RS256")
    r = await client.post(sa["token_uri"], data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion})
    r.raise_for_status()
    _token.update(value=r.json()["access_token"], exp=now + int(r.json().get("expires_in", 3600)))
    return _token["value"]


async def send(tokens: list[str], title: str, body: str | None, link: str | None) -> list[str]:
    """Sends to each phone; returns the tokens the push service says are no longer valid."""
    if not enabled() or not tokens:
        return []
    dead = []
    url = f"https://fcm.googleapis.com/v1/projects/{get_settings().fcm_project_id}/messages:send"
    async with httpx.AsyncClient(timeout=15) as client:
        access = await _access_token(client)
        for t in tokens:
            msg = {"message": {"token": t, "notification": {"title": title[:120], "body": (body or "")[:240]},
                               "data": {"link": link or "/"}}}
            r = await client.post(url, json=msg, headers={"Authorization": f"Bearer {access}"})
            if r.status_code in (400, 404) and ("UNREGISTERED" in r.text or "INVALID_ARGUMENT" in r.text):
                dead.append(t)
            elif r.status_code >= 300:
                log.warning("push failed %s: %s", r.status_code, r.text[:200])
    return dead
