"""Seed approved texts: AG1 (GRAM 2026-12-01), Community Board Rules v1 (GRAM 2026-11-28),
and starter board categories.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-01
"""
import hashlib
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)

AG1_TITLE = "AG1 — Pro Se Acknowledgment, Tools Disclaimer and Ecclesiastical Advocacy"
AG1_BODY = """## 1. What this site is

A Court of Record Administrative Services supplies tools: an organized library of state and federal law, a research assistant, and document creation, in one package. You pay for monthly access to those tools.

This site is the ecclesiastical court of record of the Church of the Living God. It is **not a court of the State of Connecticut, of any other state, or of the United States.** It is not a law firm, and no one on this site acts as your lawyer. Nothing on this site is a substitute for an attorney licensed to practice law.

## 2. Your choice to represent yourself

You have the right to plead and conduct your own case personally (28 U.S.C. § 1654; *Faretta v. California*, 422 U.S. 806 (1975); Connecticut General Statutes § 51-88(d)(2)).

Choosing to represent yourself comes with responsibilities: doing your own due diligence, understanding every document you file, and accepting the consequences of your choices. The courts hold self-represented parties to the rules of procedure, and you agree that you understand this.

## 3. Tool-created documents

Every document, brief, citation and option this site produces is **tool-created**. The tool works only from the facts you supply and the public law in this site's database. You decide what to use, what to change, and whether to file anything at all.

Before filing any tool-created document, you agree to:
- **personally read and research every citation**, and confirm that it says what the document says it does;
- **confirm that each authority applies to your facts**;
- **understand and be able to explain every statement** in the document.

The United States District Court for the District of Connecticut has warned attorneys and self-represented parties alike that using AI without verifying its output implicates Federal Rule of Civil Procedure 11, and that Rule 11 applies fully to self-represented parties. You are the filer, and you are responsible for what you file.

What a document achieves depends on the facts you provide, how you use the tools, your diligence and your own understanding of the law. It does not depend on the quality of the tools.

## 4. When you need help

If you do not understand a document, or cannot explain it, this site recommends that you get help before filing. You may request a special master, who will first determine with you whether your matter is a **church** matter or a **state** matter.

- **State matters** (civil or criminal law) are referred to a licensed civil rights or constitutional attorney. On your request, the site will help you identify and search for one, and will prepare your briefing and documentation for that attorney's use instead of a court filing.
- **Church matters** are handled through ecclesiastical advocacy, described in Section 5.

The choice is always yours.

## 5. Ecclesiastical advocacy

**Ecclesiastical advocacy** means advocacy by the Church of the Living God, through its special masters, for the rights of its members under God and under the First Amendment. It covers three things: identifying where a civil authority has crossed the boundary between church and state; recording that trespass in the Church's ecclesiastical court of record; and speaking for the member in matters of faith and church governance.

Ecclesiastical advocacy does not include advice on civil or criminal law, or representation in any court of the State of Connecticut or of the United States. Those matters are referred to a licensed civil rights or constitutional attorney.

The one exception is a **conflict of laws** between ecclesiastical law and civil law. In that case:
1. The special master advocates within the Church's court of record and issues a written ecclesiastical determination.
2. You present that determination to the civil court yourself.
3. If the civil court does not divest itself of jurisdiction, ecclesiastical law then dictates special master advocacy.

## 6. Separation of church and state: why this Church keeps a court of record
*(Presented by the Deacon)*

At creation, God set bounds that the waters may not pass. He "gave to the sea his decree, that the waters should not pass his commandment" (Proverbs 8:29). He "placed the sand for the bound of the sea by a perpetual decree, that it cannot pass it" (Jeremiah 5:22). To the proud waves He said, "Hitherto shalt thou come, but no further" (Job 38:11).

Scripture tells us what the waters are: "The waters … are peoples, and multitudes, and nations, and tongues" (Revelation 17:15). The waters are the civil realm, the realm of the social contract, of kingdoms and states. They have their place, and Christ affirmed it: "Render therefore unto Caesar the things which are Caesar's; and unto God the things that are God's" (Matthew 22:21). That command is itself a boundary. There are things that are Caesar's, and things that are not.

Before any social contract existed, every natural person was endowed by the Creator with rights no civil government grants and none may take away. "The earth is the LORD's, and the fulness thereof" (Psalm 24:1). His law is written in the heart (Romans 2:15). His people are His own: "ye are not your own … ye are bought with a price" (1 Corinthians 6:19–20). Natural law, the private rights of the natural person, and the Church itself are ecclesiastical property. They belong to God and lie outside Caesar's waters.

Scripture also shows what happens when the civil realm overflows its banks. The dragon is the serpent, the Devil, the adversary (Revelation 12:9; 1 Peter 5:8). He is the same figure as "leviathan the piercing serpent … the dragon that is in the sea" (Isaiah 27:1). God called an unjust kingdom by that name: "Pharaoh king of Egypt, the great dragon that lieth in the midst of his rivers, which hath said, My river is mine own" (Ezekiel 29:3). That is the voice of a state that claims the waters as its own and forgets who set their bounds.

The woman is the Church, the bride Christ loves and gave Himself for (Ephesians 5:25–27). When the dragon could not have her, "the serpent cast out of his mouth water as a flood after the woman," and "the earth helped the woman, and the earth opened her mouth, and swallowed up the flood" (Revelation 12:15–16). A civil law that floods past its bounds onto natural law and the private rights of God's people is that flood. It is the civil realm trespassing on what God reserved to Himself.

Where the waters have broken through, God calls His people to rebuild: "thou shalt raise up the foundations of many generations; and thou shalt be called, The repairer of the breach, The restorer of paths to dwell in" (Isaiah 58:12). Paul instructed the Church to judge matters among the saints rather than carry them before the unjust (1 Corinthians 6:1–5). This Church keeps its court of record for that purpose: to mark the boundary again, to record where it was crossed, and to stand for its members.

Christ said, "I go to prepare a place for you" (John 14:2–3). He comes for a bride who "hath made herself ready" (Revelation 19:7), "the bride, the Lamb's wife" (Revelation 21:9), and He protects her from the dragon. He knows His own: "My sheep hear my voice, and I know them, and they follow me" (John 10:27). The special master's charge is to identify and protect the sheep that belong to God, and to repair the breach where the state has trespassed.

## 7. Acknowledgment

By checking the box, I confirm that I have read this agreement and understand that: this site supplies tools and is not a government court or a law firm; I am representing myself and am responsible for every document I file; every citation must be personally verified by me; civil and criminal law matters are referred to a licensed attorney; and ecclesiastical advocacy is limited as described in Section 5. I agree to these terms. This acknowledgment, with its date and time, is kept as a permanent record and is never deleted.
"""

BRD_TITLE = "Community Board Rules, version 1"
BRD_PRINCIPLE = ("OUR PRINCIPLE: This board is for free and open discussion. Speech is protected here. The moderator "
                 "bot removes a post only when it breaks one of the rules below. Disagreement, criticism of judges, "
                 "officials, courts and government, strong language, unpopular opinions and arguments about the law "
                 "all stay up, whether or not anyone agrees with them.")
RULES = [
    "Threats of violence: no post may threaten to kill, injure or physically harm any person, or call on others to do so. Criticism, anger and harsh language are not threats; a statement of intent or encouragement to cause physical harm is.",
    "Other people's private information: no post may publish another person's home address, personal phone number, Social Security number, bank or card numbers, or similar private details without that person's consent. Your own information is yours to share. Public officials' official contact information (court addresses, office phone numbers, published email addresses) is not private information.",
    "Spam and advertising: no repeated identical posts, automated posting, or advertising of products or paid services. Sharing a useful free resource, court form or public website is not advertising.",
    "Illegal content: no content that is illegal to post or possess, including sexual material involving minors, and no files containing viruses or malicious code.",
    "Impersonation: no posing as another user, as a moderator, as this site, or as a court, judge, clerk or government office.",
    "Targeted harassment of users: no repeated posts aimed at one user to drive them off the board after they have asked you to stop. A single insult or a heated argument is not harassment.",
]
BRD_TAIL = """
**What the moderator bot does:** removes a post that breaks a rule and tells the author by message which rule and why; never edits posts; first removal, a notice; second removal within 30 days, posting suspended 7 days; further removals, suspension up to 30 days and referral to the moderator; only the moderator permanently bans; every removal and suspension is logged (post, rule, date); court orders, subpoenas, legal demands and outside complaints go straight to the moderator, never answered by the bot.

**Appeals:** any removal or suspension can be appealed to the moderator from the Messages tab within 30 days, stating briefly why the post did not break the rule; the moderator's decision is final; a restored post returns to its original place.

**Notice to all users:** posts are the opinions of the users who write them; they are not legal advice and are not statements or advice from this site or its sponsors; check any legal information against the original source before relying on it; everything posted here is public; what you share about your own case is your decision.

**Agreement:** I have read and agree to the Community Board Rules (version 1, dated November 28, 2026). The agreement is kept on record; a changed version is agreed to again before the next post.
"""

CATEGORIES = [
    ("subject", "general", "board.cat.general"), ("subject", "procedure", "board.cat.procedure"),
    ("subject", "constitutional-rights", "board.cat.rights"), ("subject", "family", "board.cat.family"),
    ("subject", "criminal", "board.cat.criminal"), ("subject", "property", "board.cat.property"),
    ("court", "federal-courts", "board.cat.federal"), ("court", "state-courts", "board.cat.state"),
    ("court", "appeals", "board.cat.appeals"), ("subject", "site-help", "board.cat.help"),
]


def upgrade() -> None:
    ag = sa.table("agreement_versions", sa.column("id", sa.Uuid), sa.column("code", sa.String),
                  sa.column("version", sa.Integer), sa.column("language", sa.String), sa.column("title", sa.String),
                  sa.column("body", sa.Text), sa.column("body_sha256", sa.String),
                  sa.column("published_at", sa.DateTime(timezone=True)))
    brd_body = BRD_PRINCIPLE + "\n\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(RULES, 1)) + "\n" + BRD_TAIL
    op.bulk_insert(ag, [
        dict(id=uuid.uuid4(), code="AG1", version=1, language="en", title=AG1_TITLE, body=AG1_BODY,
             body_sha256=hashlib.sha256(AG1_BODY.encode()).hexdigest(), published_at=NOW),
        dict(id=uuid.uuid4(), code="BRD", version=1, language="en", title=BRD_TITLE, body=brd_body,
             body_sha256=hashlib.sha256(brd_body.encode()).hexdigest(), published_at=NOW),
    ])
    rules = sa.table("board_rules", sa.column("id", sa.Uuid), sa.column("version", sa.Integer),
                     sa.column("number", sa.Integer), sa.column("language", sa.String), sa.column("text", sa.Text))
    op.bulk_insert(rules, [dict(id=uuid.uuid4(), version=1, number=i, language="en", text=r)
                           for i, r in enumerate(RULES, 1)])
    cats = sa.table("board_categories", sa.column("id", sa.Uuid), sa.column("kind", sa.String),
                    sa.column("code", sa.String), sa.column("name_key", sa.String), sa.column("position", sa.Integer))
    op.bulk_insert(cats, [dict(id=uuid.uuid4(), kind=k, code=c, name_key=n, position=i)
                          for i, (k, c, n) in enumerate(CATEGORIES)])


def downgrade() -> None:
    # Agreement versions are permanent records (database trigger); they are not removed.
    op.execute("DELETE FROM board_categories")
    op.execute("DELETE FROM board_rules")
