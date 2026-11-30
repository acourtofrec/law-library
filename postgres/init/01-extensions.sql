-- Runs once, when the database volume is first created.
-- (The 30-second idle-in-transaction timeout is set on the server command
--  line in docker-compose.yml so it applies to every connection.)
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
