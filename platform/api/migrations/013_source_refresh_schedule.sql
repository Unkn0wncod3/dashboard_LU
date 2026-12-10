-- Admin-controlled local schedule; disabled until an approved source is available.
CREATE TABLE source_refresh_schedule (
  source_id text PRIMARY KEY,
  enabled boolean NOT NULL DEFAULT false,
  interval_minutes integer NOT NULL DEFAULT 30 CHECK (interval_minutes = 30),
  next_run_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now(),
  updated_by text
);
INSERT INTO source_refresh_schedule(source_id) VALUES ('legacy-local-import');
