"""Member services: remote notarization (Connecticut first), print and mail, notary staff role,
and the board category for site suggestions

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-02 22:30:00
"""
import uuid
from datetime import date

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

CT_POPUP = """**Remote notarization: Connecticut rules (read before you ask)**

A Court of Record's notary holds a **Connecticut** commission, so Connecticut law governs the act
(C.G.S. § 3-95b).

1. **Live video, the whole time.** You and the notary must see and hear each other in real time
   on the site's video call, from start to finish. Have the unsigned paper document in front of you.
2. **Proof of who you are.** The notary identifies you by personal knowledge, a current
   government-issued photo ID shown on camera, two separate identity-proofing checks, or a credible
   witness. Have your photo ID ready.
3. **You sign on camera, then mail the paper original.** After you sign during the call, mail the
   signed paper original to the notary. The notary completes the certificate on that paper and
   mails it back. Connecticut's law does not allow an electronic seal in place of this step.
4. **The date of the act** is the date and time the notary watched you sign.
5. **These documents may NOT be done remotely** under § 3-95b and are "ineffective for any
   purpose" if they are: wills and codicils; trusts and trust instruments; health-care instructions
   and living wills; standby guardian designations; certain powers of attorney and decision-making
   designations; several probate and estate agreements and disclaimers; and real-estate closings.
   Use an in-person notary for these.
6. **If you will be outside Connecticut during the call,** the document must be meant for a
   Connecticut court, filing or proceeding; or involve Connecticut property or a transaction
   substantially connected to Connecticut; or otherwise not be prohibited by Connecticut law from
   being notarized outside the state (§ 3-95b(c)).
7. **The notary may refuse** if any requirement is not met, gives no legal advice, and cannot
   notarize a document in which the notary has an interest.
8. **Fee:** $10 per notarial act (one act for each signature notarized), the most Connecticut
   allows (C.G.S. § 3-95, as amended by Public Act 26-81, effective July 1, 2026).

**Federal court tip:** many federal filings accept an unsworn declaration signed "under penalty of
perjury" in place of a notarized affidavit (28 U.S.C. § 1746). Check what your court requires.
"""
CT_SOURCES = [
    {"label": "C.G.S. § 3-95b (remote notarization)", "url": "https://codes.findlaw.com/ct/title-3-state-elective-officers/ct-gen-st-sect-3-95b/"},
    {"label": "Public Act 23-28 (2023)", "url": "https://www.cga.ct.gov/2023/act/pa/pdf/2023PA-00028-R00SB-01040-PA.pdf"},
    {"label": "Public Act 26-81 fee change (NNA summary)", "url": "https://www.nationalnotary.org/knowledge-center/news/law-updates/ct-senate-bill-294"},
    {"label": "28 U.S.C. § 1746", "url": "https://www.law.cornell.edu/uscode/text/28/1746"},
]


def upgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_role")
    op.execute("ALTER TABLE users ADD CONSTRAINT ck_users_role CHECK (role IN "
               "('user','member','admin','special_master','moderator','deacon','notary'))")
    op.create_table(
        "notary_rules",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("jurisdiction_code", sa.String(10), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("popup_md", sa.Text(), nullable=False),
        sa.Column("citations", ARRAY(sa.String()), nullable=True),
        sa.Column("sources", JSONB(), nullable=True),
        sa.Column("verified_on", sa.Date(), nullable=True),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notary_rules")),
        sa.UniqueConstraint("jurisdiction_code", name=op.f("uq_notary_rules_jurisdiction_code")),
    )
    op.create_table(
        "notary_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("document_ids", ARRAY(sa.String()), nullable=True),
        sa.Column("signer_state", sa.String(10), nullable=False),
        sa.Column("acts", sa.Integer(), nullable=False),
        sa.Column("fee_cents", sa.Integer(), nullable=False),
        sa.Column("rules_acknowledged_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("preferred_times", sa.String(500), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("jitsi_room", sa.String(80), nullable=True),
        sa.Column("notary_user_id", sa.UUID(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("original_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("staff_note", sa.Text(), nullable=True),
        sa.Column("payment_id", sa.UUID(), sa.ForeignKey("payments.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notary_requests")),
    )
    op.create_table(
        "print_orders",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("document_ids", ARRAY(sa.String()), nullable=True),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.Column("recipients", JSONB(), nullable=True),
        sa.Column("printed_pages", sa.Integer(), nullable=False),
        sa.Column("print_cents", sa.Integer(), nullable=False),
        sa.Column("handling_cents", sa.Integer(), nullable=False),
        sa.Column("postage_estimate_cents", sa.Integer(), nullable=False),
        sa.Column("postage_actual_cents", sa.Integer(), nullable=True),
        sa.Column("total_cents", sa.Integer(), nullable=False),
        sa.Column("mail_on", sa.Date(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("tracking", JSONB(), nullable=True),
        sa.Column("staff_note", sa.Text(), nullable=True),
        sa.Column("payment_id", sa.UUID(), sa.ForeignKey("payments.id"), nullable=True),
        sa.Column("mailed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_print_orders")),
    )
    rules = sa.table("notary_rules", sa.column("id", sa.UUID()), sa.column("jurisdiction_code", sa.String()),
                     sa.column("available", sa.Boolean()), sa.column("popup_md", sa.Text()),
                     sa.column("citations", ARRAY(sa.String())), sa.column("sources", JSONB()),
                     sa.column("verified_on", sa.Date()), sa.column("approved", sa.Boolean()))
    op.bulk_insert(rules, [dict(id=uuid.uuid4(), jurisdiction_code="CT", available=True, popup_md=CT_POPUP,
                                citations=["C.G.S. § 3-95b", "C.G.S. § 3-95", "P.A. 23-28", "P.A. 26-81", "28 U.S.C. § 1746"],
                                sources=CT_SOURCES, verified_on=date(2026, 12, 2), approved=True)])
    cats = sa.table("board_categories", sa.column("id", sa.UUID()), sa.column("kind", sa.String()),
                    sa.column("code", sa.String()), sa.column("name_key", sa.String()), sa.column("position", sa.Integer()))
    op.bulk_insert(cats, [dict(id=uuid.uuid4(), kind="site", code="site-suggestions",
                               name_key="board.cat.suggestions", position=-1)])


def downgrade() -> None:
    op.execute("DELETE FROM board_categories WHERE code = 'site-suggestions'")
    op.drop_table("print_orders")
    op.drop_table("notary_requests")
    op.drop_table("notary_rules")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_role")
    op.execute("ALTER TABLE users ADD CONSTRAINT ck_users_role CHECK (role IN "
               "('user','member','admin','special_master','moderator','deacon'))")
