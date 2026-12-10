-- Persistierter Status für manuell gestartete Quellenabgleiche.
CREATE TABLE source_refresh_runs (
  source_id text PRIMARY KEY,
  state text NOT NULL CHECK (state IN ('queued','running','succeeded','failed','blocked')),
  requested_by text NOT NULL,
  requested_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  summary jsonb,
  message text NOT NULL DEFAULT ''
);
