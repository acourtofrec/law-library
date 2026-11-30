"""Seed tiers, prices (GRAM, 2026-11-30) and U.S. jurisdictions.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

EFFECTIVE = datetime(2026, 11, 30, tzinfo=timezone.utc)

# code, i18n name key, rank, members_only, one_time, agreement, price_cents, features
TIERS = [
    ("free", "tier.free", 0, False, False, "AG1", 0,
     {"full_cases_per_day": 3, "search": True, "deadlines": True, "community_board": True, "education": True}),
    ("state", "tier.state", 10, False, False, "AG2", 3999,
     {"library": ["one_state"], "full_cases_per_day": None}),
    ("federal", "tier.federal", 20, False, False, "AG2", 5999,
     {"library": ["federal"], "full_cases_per_day": None}),
    ("federal_state", "tier.federal_state", 30, False, False, "AG2", 7999,
     {"library": ["federal", "one_state"], "full_cases_per_day": None}),
    ("full_admin", "tier.full_admin", 40, False, False, "AG3", 13999,
     {"library": ["federal", "all_states"], "administrative_services": True, "gram": True}),
    ("special_master", "tier.special_master", 50, False, False, "AG4", 20999,
     {"library": ["federal", "all_states"], "administrative_services": True, "gram": True,
      "special_master_sessions_included_per_month": 2}),
    ("session_extra", "tier.session_extra", 55, False, True, "AG4", 8999,
     {"special_master_session": 1, "emergency_allowed_after_initial": True}),
    ("member_gram", "tier.member_gram", 45, True, False, "AG3", 2999,
     {"library": ["federal", "all_states"], "administrative_services": True, "gram": True}),
    ("session_member", "tier.session_member", 56, True, True, "AG4", 4999,
     {"special_master_session": 1, "emergency_allowed_after_initial": True}),
]

STATES = [
    ("AL", "Alabama"), ("AK", "Alaska"), ("AZ", "Arizona"), ("AR", "Arkansas"), ("CA", "California"),
    ("CO", "Colorado"), ("CT", "Connecticut"), ("DE", "Delaware"), ("FL", "Florida"), ("GA", "Georgia"),
    ("HI", "Hawaii"), ("ID", "Idaho"), ("IL", "Illinois"), ("IN", "Indiana"), ("IA", "Iowa"),
    ("KS", "Kansas"), ("KY", "Kentucky"), ("LA", "Louisiana"), ("ME", "Maine"), ("MD", "Maryland"),
    ("MA", "Massachusetts"), ("MI", "Michigan"), ("MN", "Minnesota"), ("MS", "Mississippi"),
    ("MO", "Missouri"), ("MT", "Montana"), ("NE", "Nebraska"), ("NV", "Nevada"), ("NH", "New Hampshire"),
    ("NJ", "New Jersey"), ("NM", "New Mexico"), ("NY", "New York"), ("NC", "North Carolina"),
    ("ND", "North Dakota"), ("OH", "Ohio"), ("OK", "Oklahoma"), ("OR", "Oregon"), ("PA", "Pennsylvania"),
    ("RI", "Rhode Island"), ("SC", "South Carolina"), ("SD", "South Dakota"), ("TN", "Tennessee"),
    ("TX", "Texas"), ("UT", "Utah"), ("VT", "Vermont"), ("VA", "Virginia"), ("WA", "Washington"),
    ("WV", "West Virginia"), ("WI", "Wisconsin"), ("WY", "Wyoming"), ("DC", "District of Columbia"),
]
TERRITORIES = [
    ("PR", "Puerto Rico"), ("GU", "Guam"), ("VI", "U.S. Virgin Islands"),
    ("AS", "American Samoa"), ("MP", "Northern Mariana Islands"),
]
CIRCUITS = [(f"US-CA{n}", f"Court of Appeals, {o} Circuit") for n, o in [
    (1, "First"), (2, "Second"), (3, "Third"), (4, "Fourth"), (5, "Fifth"), (6, "Sixth"),
    (7, "Seventh"), (8, "Eighth"), (9, "Ninth"), (10, "Tenth"), (11, "Eleventh")]] + [
    ("US-CADC", "Court of Appeals, D.C. Circuit"), ("US-CAFC", "Court of Appeals, Federal Circuit")]


def upgrade() -> None:
    tiers = sa.table(
        "tiers",
        sa.column("id", sa.Uuid), sa.column("code", sa.String), sa.column("name_key", sa.String),
        sa.column("rank", sa.Integer), sa.column("members_only", sa.Boolean),
        sa.column("is_one_time", sa.Boolean), sa.column("features", JSONB),
        sa.column("agreement_code", sa.String), sa.column("active", sa.Boolean),
    )
    prices = sa.table(
        "tier_prices",
        sa.column("id", sa.Uuid), sa.column("tier_id", sa.Uuid), sa.column("amount_cents", sa.Integer),
        sa.column("currency", sa.String), sa.column("effective_from", sa.DateTime(timezone=True)),
        sa.column("note", sa.String),
    )
    tier_rows, price_rows = [], []
    for code, key, rank, members, one_time, ag, cents, features in TIERS:
        tid = uuid.uuid4()
        tier_rows.append(dict(id=tid, code=code, name_key=key, rank=rank, members_only=members,
                              is_one_time=one_time, features=features, agreement_code=ag, active=True))
        price_rows.append(dict(id=uuid.uuid4(), tier_id=tid, amount_cents=cents, currency="USD",
                               effective_from=EFFECTIVE, note="Launch price, GRAM 2026-11-30"))
    op.bulk_insert(tiers, tier_rows)
    op.bulk_insert(prices, price_rows)

    juris = sa.table(
        "jurisdictions",
        sa.column("id", sa.Uuid), sa.column("code", sa.String), sa.column("name", sa.String),
        sa.column("kind", sa.String), sa.column("parent_id", sa.Uuid), sa.column("loaded", sa.Boolean),
    )
    us_id = uuid.uuid4()
    rows = [dict(id=us_id, code="US", name="United States (federal)", kind="federal", parent_id=None, loaded=False)]
    rows += [dict(id=uuid.uuid4(), code=c, name=n, kind="federal", parent_id=us_id, loaded=False) for c, n in CIRCUITS]
    rows += [dict(id=uuid.uuid4(), code=c, name=n, kind="state", parent_id=None, loaded=False) for c, n in STATES]
    rows += [dict(id=uuid.uuid4(), code=c, name=n, kind="territory", parent_id=None, loaded=False) for c, n in TERRITORIES]
    op.bulk_insert(juris, rows)


def downgrade() -> None:
    op.execute("DELETE FROM tier_prices")
    op.execute("DELETE FROM tiers")
    op.execute("DELETE FROM jurisdictions")
