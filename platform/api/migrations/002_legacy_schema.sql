-- Bestehende Testidentitäten auf verständliche Kennungen überführen.
-- Auf einer frischen Datenbank wurden sie bereits durch 001 angelegt.
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'portal.admin',password_hash,'admin','demo',true FROM users WHERE id='demo.admin'
ON CONFLICT (id) DO NOTHING;
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'bereich.verkehrstechnik',password_hash,'staff','demo',false FROM users WHERE id='demo.fach'
ON CONFLICT (id) DO NOTHING;
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'portal.lesend',password_hash,'viewer','demo',false FROM users WHERE id='demo.lesen'
ON CONFLICT (id) DO NOTHING;
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'besprechungsraum',password_hash,'wallboard','demo',false FROM users WHERE id='demo.wallboard'
ON CONFLICT (id) DO NOTHING;

CREATE TABLE legacy_reports (
  id text PRIMARY KEY,
  description text NOT NULL,
  location text NOT NULL,
  reported_on date NOT NULL,
  category text NOT NULL,
  status text NOT NULL CHECK (status IN ('Gelöst','In Bearbeitung','Offen')),
  detail_url text,
  source_at timestamptz NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX legacy_reports_date ON legacy_reports(reported_on);
CREATE INDEX legacy_reports_category_status_date ON legacy_reports(category,status,reported_on DESC);
CREATE TABLE legacy_import_status (
  id text PRIMARY KEY,
  source_created_at timestamptz NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  row_count integer NOT NULL,
  portal_reported_count integer,
  source_claimed_complete boolean NOT NULL,
  quality_note text NOT NULL
);
ALTER TABLE map_objects ADD COLUMN category text NOT NULL DEFAULT 'sonstige';
ALTER TABLE map_objects ADD COLUMN status text NOT NULL DEFAULT 'Beispieldaten';
ALTER TABLE map_objects ADD COLUMN source_id text NOT NULL DEFAULT 'synthetic-map-reference';
ALTER TABLE map_objects ADD COLUMN source_at timestamptz;

-- Nur die vom vorigen Prototyp automatisch erzeugten Testartefakte entfernen.
DELETE FROM dashboards WHERE id IN ('demo-overview','demo-department','demo-wallboard') OR title='Persistenztest · synthetisch';
DELETE FROM map_objects WHERE id IN ('demo-a','demo-b');
DELETE FROM grants WHERE module_id LIKE 'demo.assets.%';
DELETE FROM module_values WHERE module_id LIKE 'demo.assets.%';
DELETE FROM modules WHERE id LIKE 'demo.assets.%';
DELETE FROM sessions WHERE user_id IN ('demo.admin','demo.fach','demo.lesen','demo.wallboard','demo.smoke');
UPDATE users SET active=false WHERE id IN ('demo.admin','demo.fach','demo.lesen','demo.wallboard','demo.smoke');
