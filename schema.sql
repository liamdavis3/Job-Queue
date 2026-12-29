CREATE TABLE IF NOT EXISTS jobs (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       TEXT NOT NULL,
    number     BIGINT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Added for job claiming. ADD COLUMN IF NOT EXISTS keeps this safe on databases
-- created before these columns existed.
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMPTZ;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ;

-- Lets a worker find the oldest pending job without scanning finished rows.
CREATE INDEX IF NOT EXISTS jobs_pending_created_at_idx
    ON jobs (created_at) WHERE status = 'pending';
