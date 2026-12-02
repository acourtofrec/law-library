"""Reference directory, oral-argument audio, and the balanced podcast and course list

GRAM, 2026-11-28 (protocol): six podcasts, two left, two right, two middle, each labeled;
four courses shown in pairs by subject. GRAM, 2026-12-01: permanent links to each
podcast's main page; reference directory; oral-argument audio on case pages.
Links checked 2026-12-01; Roz re-checks every link under WS-009 / WS-010.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01 20:30:00
"""
import uuid

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

PODCASTS = [
    # title, provider, url, approach
    ("Strict Scrutiny", "Crooked Media", "https://podcasts.apple.com/us/podcast/strict-scrutiny/id1469168641", "Left"),
    ("Let the Record Show", "ACLU", "https://www.aclu.org/podcast", "Left"),
    ("Advisory Opinions", "The Dispatch", "https://podcasts.apple.com/us/podcast/advisory-opinions/id1490993194", "Right"),
    ("SCOTUScast", "The Federalist Society", "https://fedsoc.org/scotuscast", "Right"),
    ("We the People", "National Constitution Center", "https://constitutioncenter.org/news-debate/podcasts", "Middle ground"),
    ("Divided Argument", "Will Baude and Dan Epps, with SCOTUSblog", "https://dividedargument.com", "Middle ground"),
]

COURSES = [
    ("Constitution 101", "Hillsdale College", "https://online.hillsdale.edu/courses/constitution-101",
     "Founding-era meaning and history", "constitution"),
    ("American Government: Constitutional Foundations", "Harvard University (HarvardX)",
     "https://www.edx.org/learn/american-government/harvard-university-american-government-constitutional-foundations",
     "Political-science survey", "constitution"),
    ("The Genesis Story: Reading Biblical Narratives", "Hillsdale College", "https://online.hillsdale.edu/courses/genesis",
     "Literary and theological reading", "bible"),
    ("Introduction to the Old Testament (Hebrew Bible)", "Yale University (Open Yale Courses)",
     "https://oyc.yale.edu/religious-studies/rlst-145", "Academic historical-critical study", "bible"),
]

RESOURCES = [
    # category, title, url, notes, sort
    ("statutes", "United States Code", "https://uscode.house.gov", "Official text of federal statutes (House Office of the Law Revision Counsel).", 10),
    ("statutes", "Code of Federal Regulations (eCFR)", "https://www.ecfr.gov", "Current federal regulations, updated daily.", 20),
    ("statutes", "Federal Register", "https://www.federalregister.gov", "New and proposed federal rules and notices.", 30),
    ("rules", "Rules of the Supreme Court of the United States", "https://www.supremecourt.gov/ctrules/ctrules.aspx", None, 10),
    ("rules", "Federal Rules of Practice and Procedure", "https://www.uscourts.gov/rules-policies/current-rules-practice-procedure", "Civil, criminal, appellate, bankruptcy and evidence rules.", 20),
    ("efiling", "PACER (federal court records and e-filing)", "https://pacer.uscourts.gov", "Federal dockets and filings. Fee waivers are possible for some users.", 10),
    ("courts", "Federal Court Finder", "https://www.uscourts.gov/federal-court-finder/search", "Find any federal courthouse, its address and clerk's office.", 10),
    ("fee_waiver", "Federal forms, including applications to proceed without prepaying fees (in forma pauperis)", "https://www.uscourts.gov/forms-rules/forms", "Look for AO 239 (long form) and AO 240 (short form). Each district may also have its own form; check its local rules.", 10),
    ("oral_argument", "Supreme Court oral-argument audio", "https://www.supremecourt.gov/oral_arguments/argument_audio.aspx", "Official recordings published by the Court.", 10),
    ("oral_argument", "Oyez (audio with synced transcripts)", "https://www.oyez.org", "Free; check its terms before reusing audio.", 20),
    ("jury_instructions", "Ninth Circuit Model Jury Instructions", "https://www.ce9.uscourts.gov/jury-instructions", "Other circuits' pattern instructions are being added.", 10),
    ("founding", "America's Founding Documents (National Archives)", "https://www.archives.gov/founding-docs", "Declaration of Independence, Constitution, Bill of Rights.", 10),
    ("founding", "The Avalon Project (Yale Law School)", "https://avalon.law.yale.edu", "Articles of Confederation, Federalist Papers, Northwest Ordinance, Magna Carta and more.", 20),
    ("founding", "Farrand's Records of the Federal Convention (Library of Congress)", "https://memory.loc.gov/ammem/amlaw/lwfr.html", "Notes of the 1787 Constitutional Convention.", 30),
    ("foia", "FOIA.gov (federal records requests)", "https://www.foia.gov", "How to request records from any federal agency.", 10),
]


def upgrade() -> None:
    op.add_column("library_documents", sa.Column("audio_url", sa.String(length=1000), nullable=True))
    op.create_table(
        "resource_links",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("jurisdiction_code", sa.String(length=10), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sort", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resource_links")),
    )
    op.create_index(op.f("ix_resource_links_category"), "resource_links", ["category"])
    op.create_index(op.f("ix_resource_links_jurisdiction_code"), "resource_links", ["jurisdiction_code"])

    edu = sa.table("education_items", sa.column("id", sa.UUID()), sa.column("kind", sa.String()),
                   sa.column("title", sa.String()), sa.column("provider", sa.String()), sa.column("url", sa.String()),
                   sa.column("embed_allowed", sa.Boolean()), sa.column("approach_label", sa.String()),
                   sa.column("language", sa.String()), sa.column("tags", sa.ARRAY(sa.String())),
                   sa.column("active", sa.Boolean()))
    rows = [dict(id=uuid.uuid4(), kind="podcast", title=t, provider=p, url=u, embed_allowed=False,
                 approach_label=a, language="en", tags=["pinned"], active=True) for t, p, u, a in PODCASTS]
    rows += [dict(id=uuid.uuid4(), kind="course", title=t, provider=p, url=u, embed_allowed=False,
                  approach_label=a, language="en", tags=[subject], active=True) for t, p, u, a, subject in COURSES]
    op.bulk_insert(edu, rows)

    res = sa.table("resource_links", sa.column("id", sa.UUID()), sa.column("category", sa.String()),
                   sa.column("title", sa.String()), sa.column("url", sa.String()), sa.column("notes", sa.Text()),
                   sa.column("sort", sa.Integer()), sa.column("verified_at", sa.DateTime(timezone=True)))
    op.bulk_insert(res, [dict(id=uuid.uuid4(), category=c, title=t, url=u, notes=n, sort=s, verified_at=None)
                         for c, t, u, n, s in RESOURCES])


def downgrade() -> None:
    op.execute("DELETE FROM education_items WHERE kind IN ('podcast','course')")
    op.drop_index(op.f("ix_resource_links_jurisdiction_code"), table_name="resource_links")
    op.drop_index(op.f("ix_resource_links_category"), table_name="resource_links")
    op.drop_table("resource_links")
    op.drop_column("library_documents", "audio_url")
