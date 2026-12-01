"""What a user may see and do, from role, church membership and subscriptions.

Tier rules (Website protocol §2):
- Free account: search and result lists; 3 full cases a day (P1 on the 4th);
  deadlines; community board; education.
- State / Federal / Federal + State: library scope, unlimited full cases.
- Full administrative services: whole library + GRAM evaluation/options (P3).
- Special master tier: everything + 2 sessions a month.
- Members (church list): whole library free; GRAM $29.99 (member_gram);
  sessions $49.99 each.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.accounts import Role, User
from app.models.billing import Subscription, SubscriptionStatus, Tier


@dataclass
class Entitlements:
    tier_codes: set[str] = field(default_factory=set)
    member: bool = False
    staff: bool = False
    library_federal: bool = False
    library_states: set[str] = field(default_factory=set)
    library_all_states: bool = False
    unlimited_cases: bool = False
    admin_services: bool = False
    special_master: bool = False
    sessions_included: int = 0

    def can_read(self, jurisdiction_code: str | None, federal: bool) -> bool:
        """Full text of a library document (results lists are open to every account)."""
        if self.staff or self.member:
            return True
        if federal:
            return self.library_federal
        return self.library_all_states or (jurisdiction_code or "").upper() in self.library_states

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["tier_codes"] = sorted(self.tier_codes)
        d["library_states"] = sorted(self.library_states)
        return d


async def get_entitlements(db: AsyncSession, user: User) -> Entitlements:
    e = Entitlements(tier_codes={"free"})
    if user.role in (Role.ADMIN, Role.SPECIAL_MASTER, Role.MODERATOR, Role.DEACON):
        e.staff = True
    if user.role == Role.MEMBER:
        e.member = True
    if e.member or e.staff:
        e.library_federal = e.library_all_states = e.unlimited_cases = True
    if e.staff:
        e.admin_services = e.special_master = True

    now = datetime.now(timezone.utc)
    rows = (await db.execute(
        select(Subscription, Tier).join(Tier, Tier.id == Subscription.tier_id).where(
            Subscription.user_id == user.id,
            Subscription.status == SubscriptionStatus.ACTIVE,
        )
    )).all()
    for sub, tier in rows:
        if sub.current_period_end and sub.current_period_end < now:
            continue
        e.tier_codes.add(tier.code)
        lib = tier.features.get("library", [])
        if lib:
            e.unlimited_cases = True
        if "federal" in lib:
            e.library_federal = True
        if "all_states" in lib:
            e.library_all_states = True
        if "one_state" in lib and sub.state_code:
            e.library_states.add(sub.state_code.upper())
        if tier.features.get("administrative_services"):
            e.admin_services = True
        n = tier.features.get("special_master_sessions_included_per_month")
        if n:
            e.special_master = True
            e.sessions_included = max(e.sessions_included, int(n))
    if e.member:
        e.special_master = True  # members may book (paid per session, $49.99)
    return e
