CREATE TABLE IF NOT EXISTS schema_migrations (version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE users (id text PRIMARY KEY, password_hash text NOT NULL, role text NOT NULL, scope text NOT NULL, can_manage boolean NOT NULL DEFAULT false, active boolean NOT NULL DEFAULT true);
CREATE TABLE modules (id text PRIMARY KEY, title text NOT NULL, description text NOT NULL, unit text NOT NULL, value_type text NOT NULL, scope text NOT NULL, classification text NOT NULL, owner text NOT NULL, source_id text NOT NULL, allowed_views text[] NOT NULL, version integer NOT NULL DEFAULT 1);
CREATE TABLE module_values (module_id text PRIMARY KEY REFERENCES modules(id), value jsonb NOT NULL, source_at timestamptz, synced_at timestamptz, status text NOT NULL CHECK (status IN ('current','stale','error','empty')), rule text NOT NULL);
CREATE TABLE grants (user_id text NOT NULL REFERENCES users(id), module_id text NOT NULL REFERENCES modules(id), can_read boolean NOT NULL DEFAULT true, can_delegate boolean NOT NULL DEFAULT false, PRIMARY KEY(user_id,module_id));
CREATE TABLE dashboards (id text PRIMARY KEY, title text NOT NULL, view text NOT NULL CHECK (view IN ('overview','department','wallboard')), owner_id text NOT NULL REFERENCES users(id), scope text NOT NULL, version integer NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE dashboard_items (dashboard_id text NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE, module_id text NOT NULL REFERENCES modules(id), position integer NOT NULL, visual text NOT NULL CHECK (visual IN ('metric','status')), PRIMARY KEY(dashboard_id,module_id), UNIQUE(dashboard_id,position));
CREATE TABLE map_objects (id text PRIMARY KEY, label text NOT NULL, longitude double precision NOT NULL, latitude double precision NOT NULL, module_id text NOT NULL REFERENCES modules(id), detail text NOT NULL, synthetic boolean NOT NULL DEFAULT true);
CREATE INDEX map_objects_bbox ON map_objects(longitude,latitude);
CREATE TABLE sessions (token_hash text PRIMARY KEY, user_id text NOT NULL REFERENCES users(id), csrf_token text NOT NULL, expires_at timestamptz NOT NULL);
CREATE INDEX sessions_expiry ON sessions(expires_at);
CREATE TABLE audit_events (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, happened_at timestamptz NOT NULL DEFAULT now(), actor_id text NOT NULL, action text NOT NULL, resource_id text NOT NULL);
-- Reproduzierbare Testidentitäten. Initiale Verifier sind zufällig und nicht anmeldbar;
-- das erste nutzbare Passwort wird ohne Klartextdatei durch bootstrap_password.sql gesetzt.
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT id,
       replace(gen_random_uuid()::text,'-','') || ':' || replace(gen_random_uuid()::text,'-','') || replace(gen_random_uuid()::text,'-',''),
       role,'demo',can_manage
FROM (VALUES
  ('portal.admin','admin',true),
  ('bereich.verkehrstechnik','staff',false),
  ('portal.lesend','viewer',false),
  ('besprechungsraum','wallboard',false)
) AS initial_accounts(id,role,can_manage);
