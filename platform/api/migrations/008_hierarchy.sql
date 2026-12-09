-- Die bisherigen atomaren Werte werden Teilmodule in einem Modulbaum.
-- Vorhandene historische und synthetische Fachwerte bleiben erhalten.
ALTER TABLE role_module_permissions DROP CONSTRAINT role_module_permissions_role_check;
ALTER TABLE dashboard_visibility DROP CONSTRAINT dashboard_visibility_role_check;
UPDATE role_module_permissions SET role='mitarbeiter' WHERE role='staff';
UPDATE role_module_permissions SET role='oberbuergermeister' WHERE role='viewer';
UPDATE dashboard_visibility SET role='mitarbeiter' WHERE role='staff';
UPDATE dashboard_visibility SET role='oberbuergermeister' WHERE role='viewer';
INSERT INTO role_module_permissions(role,module_id,can_read)
SELECT 'bereichsleitung',module_id,can_read FROM role_module_permissions WHERE role='mitarbeiter'
ON CONFLICT DO NOTHING;
INSERT INTO role_module_permissions(role,module_id,can_read)
SELECT 'abteilungsleitung',module_id,can_read FROM role_module_permissions WHERE role='mitarbeiter'
ON CONFLICT DO NOTHING;
INSERT INTO role_module_permissions(role,module_id,can_read)
SELECT 'oberbuergermeister',module_id,can_read FROM role_module_permissions WHERE role='mitarbeiter'
ON CONFLICT (role,module_id) DO UPDATE SET can_read=EXCLUDED.can_read;
INSERT INTO dashboard_visibility(dashboard_id,role,can_view)
SELECT dashboard_id,'bereichsleitung',can_view FROM dashboard_visibility WHERE role='mitarbeiter'
ON CONFLICT DO NOTHING;
INSERT INTO dashboard_visibility(dashboard_id,role,can_view)
SELECT dashboard_id,'abteilungsleitung',can_view FROM dashboard_visibility WHERE role='mitarbeiter'
ON CONFLICT DO NOTHING;
INSERT INTO dashboard_visibility(dashboard_id,role,can_view)
SELECT dashboard_id,'oberbuergermeister',can_view FROM dashboard_visibility WHERE role='mitarbeiter'
ON CONFLICT (dashboard_id,role) DO UPDATE SET can_view=EXCLUDED.can_view;
ALTER TABLE role_module_permissions ADD CONSTRAINT role_module_permissions_role_check
  CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter','wallboard'));
ALTER TABLE dashboard_visibility ADD CONSTRAINT dashboard_visibility_role_check
  CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter','wallboard'));

-- Die vorhandenen Basis-Testkonten erhalten deutsche Rollennamen.
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'mitarbeiter',password_hash,'mitarbeiter',scope,false FROM users WHERE id='staff' ON CONFLICT(id) DO NOTHING;
INSERT INTO users(id,password_hash,role,scope,can_manage)
SELECT 'oberbuergermeister',password_hash,'oberbuergermeister',scope,false FROM users WHERE id='viewer' ON CONFLICT(id) DO NOTHING;
INSERT INTO users(id,password_hash,role,scope,can_manage) VALUES
('bereichsleitung','13d5641e9fc25648698841c324188099:e593d04a323dbeb8402e6897fb8a6b5808065ffc39df0fa46050ca6d540801ba','bereichsleitung','demo',false),
('abteilungsleitung','a6d6ee22bc3f21f8cda78f919b8fe4ec:62d8f70e140523b9d978571674b8b27055562997e329e6b10b43bbd97b1acc8d','abteilungsleitung','demo',false)
ON CONFLICT(id) DO NOTHING;
UPDATE users SET role='mitarbeiter',can_manage=false WHERE role='staff';
UPDATE users SET role='oberbuergermeister',can_manage=false WHERE role='viewer';
UPDATE dashboards SET owner_id='admin' WHERE owner_id IN ('staff','viewer');
DELETE FROM sessions WHERE user_id IN ('staff','viewer') OR user_id IN (SELECT id FROM users WHERE NOT active);
DROP TABLE grants;
DELETE FROM users WHERE id IN ('staff','viewer') OR (id LIKE 'demo.%' AND NOT active);

CREATE TABLE role_capabilities (
  role text NOT NULL CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter','wallboard')),
  capability text NOT NULL CHECK (capability IN ('dashboard_layout','dashboard_edit','dashboard_rename')),
  enabled boolean NOT NULL DEFAULT false,
  PRIMARY KEY(role,capability)
);
INSERT INTO role_capabilities(role,capability,enabled)
SELECT r.role,c.capability,
       CASE WHEN c.capability='dashboard_layout' THEN r.role<>'wallboard'
            WHEN c.capability='dashboard_rename' THEN r.role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung')
            WHEN c.capability='dashboard_edit' THEN r.role IN ('bereichsleitung','abteilungsleitung')
            ELSE false END
FROM (VALUES ('oberbuergermeister'),('bereichsleitung'),('abteilungsleitung'),('mitarbeiter'),('wallboard')) r(role)
CROSS JOIN (VALUES ('dashboard_layout'),('dashboard_edit'),('dashboard_rename')) c(capability);

CREATE TABLE departments (
  id text PRIMARY KEY,
  title text NOT NULL UNIQUE,
  scope text NOT NULL,
  created_by text NOT NULL REFERENCES users(id)
);
INSERT INTO departments(id,title,scope,created_by) VALUES
('allgemein','Allgemein','demo','admin'),
('bauwerke','Bauwerke','demo','admin'),
('strassenbau','Straßenbau','demo','admin'),
('technische-verwaltung','Technische Verwaltung','demo','admin'),
('verkehrstechnik','Verkehrstechnik','demo','admin'),
('verwaltungssekretariat','Verwaltungssekretariat','demo','admin');
ALTER TABLE dashboards ADD COLUMN department_id text REFERENCES departments(id);
UPDATE dashboards SET department_id=CASE WHEN id LIKE 'legacy-topic-%' THEN 'verkehrstechnik' ELSE 'allgemein' END;
ALTER TABLE dashboards ALTER COLUMN department_id SET NOT NULL;

CREATE TABLE module_groups (
  id text PRIMARY KEY,
  title text NOT NULL,
  description text NOT NULL DEFAULT '',
  scope text NOT NULL
);
INSERT INTO module_groups(id,title,scope) VALUES
('maengelmelder','Mängelmelder','demo'),
('stadtkarte','Stadtkarte','demo'),
('lichtsignalanlagen','Lichtsignalanlagen','demo'),
('strassenbeleuchtung','Straßenbeleuchtung','demo'),
('markierung','Markierung und Beschilderung','demo'),
('parkscheinautomaten','Parkscheinautomaten','demo'),
('verkehrsmanagement','Umweltsensitives Verkehrsmanagement','demo'),
('wallboard','Besprechungsraum','demo');
ALTER TABLE modules ADD COLUMN group_id text REFERENCES module_groups(id);
ALTER TABLE modules ADD COLUMN catalog_visible boolean NOT NULL DEFAULT true;
UPDATE modules SET group_id=CASE
  WHEN id LIKE 'legacy.maengel.%' THEN 'maengelmelder'
  WHEN id LIKE 'legacy.map.%' THEN 'stadtkarte'
  WHEN id LIKE 'legacy.topic.lsa.%' THEN 'lichtsignalanlagen'
  WHEN id LIKE 'legacy.topic.beleuchtung.%' THEN 'strassenbeleuchtung'
  WHEN id LIKE 'legacy.topic.markierung.%' THEN 'markierung'
  WHEN id LIKE 'legacy.topic.parkschein.%' THEN 'parkscheinautomaten'
  WHEN id LIKE 'legacy.topic.uvm.%' THEN 'verkehrsmanagement'
  WHEN id LIKE 'legacy.wallboard.%' THEN 'wallboard'
  ELSE NULL END;
UPDATE modules SET catalog_visible=false WHERE id LIKE 'legacy.department.%';
ALTER TABLE modules ADD CONSTRAINT visible_module_has_group CHECK (NOT catalog_visible OR group_id IS NOT NULL);

-- Alte Status-Platzhalter sind weder Modul noch Dashboard.
DELETE FROM dashboards WHERE id LIKE 'legacy-dept-%';
DELETE FROM module_values WHERE module_id LIKE 'legacy.department.%';
DELETE FROM modules WHERE id LIKE 'legacy.department.%';

CREATE TABLE dashboard_blocks (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dashboard_id text NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
  position integer NOT NULL,
  group_id text REFERENCES module_groups(id),
  module_id text REFERENCES modules(id),
  width smallint NOT NULL DEFAULT 1 CHECK (width BETWEEN 1 AND 4),
  height smallint NOT NULL DEFAULT 1 CHECK (height BETWEEN 1 AND 4),
  CHECK ((group_id IS NULL) <> (module_id IS NULL)),
  UNIQUE(dashboard_id,position)
);
INSERT INTO dashboard_blocks(dashboard_id,position,module_id)
SELECT dashboard_id,position,module_id FROM dashboard_items;
DROP TABLE dashboard_items;
CREATE TABLE user_dashboard_layout (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  block_id bigint NOT NULL REFERENCES dashboard_blocks(id) ON DELETE CASCADE,
  position integer NOT NULL,
  width smallint NOT NULL CHECK (width BETWEEN 1 AND 4),
  height smallint NOT NULL CHECK (height BETWEEN 1 AND 4),
  PRIMARY KEY(user_id,block_id)
);
CREATE TABLE user_module_permissions (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  module_id text NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
  PRIMARY KEY(user_id,module_id)
);
