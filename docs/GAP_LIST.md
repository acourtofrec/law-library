# Gap list: what each service has that Court of Record did not (2026-12-01)

GRAM's direction, 2026-12-01: "If we don't have it, I want it. And we are going to get it."
Status: **Built** = coded into the site now (commit 58d820a); **Roz** = content to procure (task id);
**Own version** = the competitor's product is copyrighted, so the site builds its own equivalent;
**Excluded** = not done, with the reason.

## Westlaw (Thomson Reuters)
| Westlaw has | Court of Record | Status |
|---|---|---|
| KeyCite flags and overruling risk | Citation status with source on every case | Own version; status data from WS-003 |
| West headnotes and Key Number System | Original summaries (WS-005) and the topic index with a point of law per case | Own version; Built (topic index), Roz WS-018 |
| Quick Check / Litigation Document Analyzer (brief checking) | Citation checker: status, quote check, table of authorities | Built |
| Statutes annotated (notes of decisions) | "Cited by" on every statute plus topic points | Built; Roz WS-025 normalizes statute citations |
| Compare statute and regulation versions | Editions list and line-by-line compare | Built; Roz WS-012 (current + 2 prior editions) |
| Litigation Analytics (judges, courts) | Judges directory with opinions, status mix and opinions by year | Built (basic); Roz WS-016, WS-017 |
| AI Jurisdictional Surveys | 50-state survey | Built |
| Briefs, pleadings, trial-court documents | Document kind "brief" | Built; Roz WS-015 |
| Dockets and docket alerts | Dockets, follow a docket, alerts | Built; Roz WS-017 |
| KeyCite alerts / WestClip | Citation alerts and saved-search alerts | Built |
| Folders, notes, highlights | My notes with folders and highlights | Built |
| Copy with reference | Copy citation | Built |
| Practical Law (how-to guides, checklists, templates) | Step-by-step guides; matters checklists | Built; Roz WS-019 writes, GRAM approves |
| Secondary sources (AmJur, ALR, treatises) | Public-domain treatises and encyclopedias | Roz WS-006; current AmJur/ALR Excluded (Thomson Reuters property) |
| Legislative history | Document kind "legislative_history" | Built; Roz WS-020 |
| Administrative decisions | Document kind "admin_decision" | Built; Roz WS-022 |
| Jury verdicts and settlements | Document kind "verdict" | Built; Roz WS-024 (public sources only) |
| CoCounsel AI research and drafting | Chat Now, GRAM's administrator drafter | Built (Chat Now); drafting runs through GRAM |
| Public records (PeopleMap) | — | Excluded: searching private people's records is a privacy and consumer-reporting risk |

## Lexis+ (LexisNexis)
| Lexis has | Court of Record | Status |
|---|---|---|
| Shepard's Citations and Shepard's Verify (status, quotations, support) | Citation checker with quote check | Own version; Built |
| Brief Analysis / Document Analysis | Citation checker | Built |
| Practical Guidance (practice notes, annotated forms) | Guides; court forms | Built; Roz WS-011, WS-019 |
| Matthew Bender treatises | Public-domain treatises | Roz WS-006; Bender titles Excluded (LexisNexis property) |
| Lex Machina analytics | Judges directory statistics | Built (basic); grows with WS-017 |
| CourtLink dockets | Dockets | Built; Roz WS-017 |
| Law360 news | News category in Resources (links to free official news) | Built; Roz WS-026 |
| Protégé AI assistant | Chat Now | Built |
| Search alerts with summaries | Alerts list each new item | Built |

## vLex / Fastcase (Clio)
| vLex has | Court of Record | Status |
|---|---|---|
| Authority Check, Bad Law Bot, Cert citator | Citation status, Cited by, citation checker | Built |
| Interactive Timeline | "Cited over time" on every case | Built |
| Forecite (on-point cases without your words) | Related cases (shared authorities) | Built; semantic search later |
| Docket Alarm (dockets, analytics, alerts) | Dockets, follow, alerts | Built; Roz WS-017 |
| Vincent AI (brief analysis, comparisons) | Citation checker; Chat Now | Built |
| International and foreign law (100+ countries) | Document kind "international" | Built; Roz WS-027 (lowest priority) |
| Bar publications, deskbooks | Guides; public-domain secondary sources | Roz WS-006, WS-019 |

## CourtListener (Free Law Project)
| CourtListener has | Court of Record | Status |
|---|---|---|
| 10+ million opinions | Library (loading) | Roz WS-007, WS-012; bulk data from CourtListener (VERIFY terms) |
| RECAP archive of PACER filings | Dockets and briefs | Built; Roz WS-015, WS-017 |
| Judges database and financial disclosures | Judges directory with disclosure links | Built; Roz WS-016 |
| Oral argument recordings | "Listen to oral argument" | Built; Roz WS-009 |
| Citation, search and docket alerts | Alerts | Built |
| Citation lookup and verification | Citation checker | Built |
| Public API and bulk data | — | Later: decide after launch |

## Free Law Project Litigant Portal (court-deployed, early stage)
| Portal has | Court of Record | Status |
|---|---|---|
| Plain-language procedure explanations | Guides | Built; Roz WS-019 |
| Court-date reminders by text or email | Deadline tracker with reminders | Built (existing) |
| AI-assisted form completion | Matters and GRAM drafting | Built (existing) |
| eFiling | E-filing links per court | Links Built; in-app filing Excluded for now (each court certifies e-filing providers; VERIFY per court) |

## Courtroom5
| Courtroom5 has | Court of Record | Status |
|---|---|---|
| Step-by-step curriculum | Guides with checkable steps; Learn page courses | Built; Roz WS-019 |
| Peer community | Community board | Built (existing) |
| AI litigation tools | Citation checker, Chat Now, GRAM drafting | Built |
| Unbundled attorney help | Special master and attorney referral | Built (existing) |

## Not yet decided
- Public API and bulk data for outside developers.
- Expert witness directories (no reliable free source found).
- Word add-in for drafting.
