# A Court of Record Administrative Services

Law library, research assistant and document tools for self-represented people.
Self-hosted on the church's own server; reached through a Cloudflare Tunnel.

**Build status:** Stage 1 of 3 — file layout, settings template, Docker setup and the full database.
Stage 2 (backend API) and Stage 3 (website and installable phone app) follow after review.

The design decisions behind this code are recorded in the Drive document
*Website and App Understanding – Working Protocol* (§2 Decisions, §14 Site map).

---

## What is in this repository

```
law-library/
├── .env.example            Settings template (copy to .env on the server; never commit .env)
├── docker-compose.yml      The whole stack: database, cache, backend, worker, website, tunnel, video
├── postgres/init/          Database extensions created on first start
├── backend/                Python (FastAPI) — server code, database models, migrations
│   ├── app/core/           Settings and encryption helpers
│   ├── app/db/             Database connection
│   ├── app/models/         The database tables (see below)
│   └── alembic/versions/   Migrations: 0001 schema, 0002 prices and jurisdictions
└── frontend/               Next.js website (placeholder page until Stage 3)
```

## The database (57 tables)

| Area | Tables |
|---|---|
| Accounts and sign-in | users, mfa_credentials, verification_codes, auth_sessions, church_members, request_log, notifications, notification_preferences, sms_subscriptions |
| Agreements (permanent) | agreement_versions, agreement_acceptances |
| Tiers and payments | tiers, tier_prices, subscriptions, payments, daily_case_counters, paywall_events |
| Law library | jurisdictions, courts, library_documents, document_chunks, citations, subjects, document_subjects, saved_documents, education_items, checklist_templates, deadline_rules |
| Matters (user case work) | matters, intakes, checklist_items, user_documents, upload_sessions, matter_options, folder_keys, key_unlock_events, deadlines, attorney_referrals, agent_jobs |
| Messages | message_threads, messages |
| Community board | board_categories, board_threads, board_posts, board_likes, board_mentions, board_reports, moderation_actions, board_rules |
| Special masters | special_masters, availability_slots, special_master_sessions, session_credits, ecclesiastical_records |
| Publishing and audit | published_records, audit_events, webhook_deliveries |

Built-in protections:
- **Permanent records cannot be changed or deleted, even by the database owner.** Signed agreements,
  agreement texts, the audit trail and ecclesiastical records are protected by database triggers.
  Key-unlock logs can only be closed (relocked or handed off).
- **Personal data is encrypted by the application** (AES-256-GCM): emails, phone numbers, intake
  answers and messages. Emails and phones are found by a one-way hash, never stored in clear.
- **Each user's folder has its own key**, wrapped by a master key and unlocked only for the agent
  working that matter. Every unlock is logged.
- **No Social Security numbers are collected.** There is no column for one.
- **Prices are data, not code.** The launch prices (GRAM, 2026-11-30) are loaded by migration 0002
  and can be changed without reprogramming.

## Installing on the server (gram-headless, 10.10.0.12)

Run these as the normal user (UID 1000) — Docker is rootless. Leave `CONTAINER_USER=0:0`:
under rootless Docker the container's root user is your own user 1000, not the real root.

1. **Get the code**
   ```bash
   git clone https://github.com/acourtofrec/law-library.git
   cd law-library
   ```
2. **Create the settings file and fill in every `CHANGE_ME`**
   ```bash
   cp .env.example .env
   openssl rand -hex 32     # run once for each secret/key; paste into .env
   nano .env
   ```
   Back up `PII_ENCRYPTION_KEY` and `FOLDER_MASTER_KEY` offline. If they are lost, encrypted data
   cannot be recovered. Put the same database password in `POSTGRES_PASSWORD` and inside `DATABASE_URL`.
3. **Create the data folders**
   ```bash
   mkdir -p data/postgres data/redis data/jitsi/{web,prosody,jicofo,jvb}
   mkdir -p /mnt/bulk_vault/court_of_record/library_source
   ```
4. **Start the site** (without video)
   ```bash
   docker compose up -d --build
   docker compose ps                 # every service should be "healthy"; migrate "exited (0)"
   docker compose logs migrate       # should end with "Running upgrade 0001 -> 0002"
   ```
5. **Point the Cloudflare Tunnel at the website**: in the Cloudflare dashboard, add a public
   hostname for the domain → service `http://frontend:3000`.

If anything fails, copy the output of `docker compose ps` and `docker compose logs <service>`
and send it back for troubleshooting.

### Video for special master sessions (later)

Jitsi's web page goes through the tunnel, but the video itself travels over UDP, which a Cloudflare
Tunnel cannot carry. Before turning video on:
1. Forward **UDP port 10000** on the router to `10.10.0.12`.
2. Add a tunnel hostname such as `meet.<domain>` → `http://jitsi-web:80`, and set `JITSI_PUBLIC_URL`.
3. Start it: `docker compose --profile video up -d`

### Power loss

The UPS script (NUT) runs `docker compose stop -t 15` at 35% battery. Every service is set to finish
its work and stop within 15 seconds.

## Development notes

- Database migrations: `docker compose run --rm migrate alembic upgrade head`
- New migration after changing models: `alembic revision --autogenerate -m "describe change"`
- The embedding size (`EMBEDDING_DIMENSIONS`, default 1024) must match the embedding model chosen;
  changing it later needs a migration.
