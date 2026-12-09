-- Besprechungsraum und Wallboard-Rolle vollständig aus dem aktiven Datenbestand entfernen.
DELETE FROM dashboards WHERE view='wallboard';
UPDATE dashboards SET owner_id='admin' WHERE owner_id IN (SELECT id FROM users WHERE role='wallboard');
UPDATE departments SET created_by='admin' WHERE created_by IN (SELECT id FROM users WHERE role='wallboard');
DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE role='wallboard');
DELETE FROM role_module_permissions WHERE role='wallboard';
DELETE FROM dashboard_visibility WHERE role='wallboard';
DELETE FROM role_capabilities WHERE role='wallboard';
DELETE FROM users WHERE role='wallboard';
DELETE FROM module_values WHERE module_id IN (SELECT id FROM modules WHERE 'wallboard'=ANY(allowed_views));
DELETE FROM modules WHERE 'wallboard'=ANY(allowed_views);
DELETE FROM module_groups WHERE id='wallboard';
ALTER TABLE dashboards DROP CONSTRAINT dashboards_view_check;
ALTER TABLE dashboards ADD CONSTRAINT dashboards_view_check CHECK (view IN ('overview','department'));
ALTER TABLE role_module_permissions DROP CONSTRAINT role_module_permissions_role_check;
ALTER TABLE role_module_permissions ADD CONSTRAINT role_module_permissions_role_check
  CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter'));
ALTER TABLE dashboard_visibility DROP CONSTRAINT dashboard_visibility_role_check;
ALTER TABLE dashboard_visibility ADD CONSTRAINT dashboard_visibility_role_check
  CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter'));
ALTER TABLE role_capabilities DROP CONSTRAINT role_capabilities_role_check;
ALTER TABLE role_capabilities ADD CONSTRAINT role_capabilities_role_check
  CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter'));

UPDATE dashboard_blocks b SET height=CASE WHEN m.value_type IN ('table','series','distribution','schematic','reports') THEN 3 ELSE 2 END
FROM modules m WHERE b.module_id=m.id AND b.height=1;

-- Ein Layout-Eintrag pro tatsächlich dargestelltem Teilmodul. Bestehende Einzelblöcke behalten ihre Größe.
CREATE TABLE user_submodule_layout (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  block_id bigint NOT NULL REFERENCES dashboard_blocks(id) ON DELETE CASCADE,
  module_id text NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
  position integer NOT NULL,
  width smallint NOT NULL CHECK (width BETWEEN 1 AND 4),
  height smallint NOT NULL CHECK (height BETWEEN 1 AND 4),
  PRIMARY KEY(user_id,block_id,module_id)
);
INSERT INTO user_submodule_layout(user_id,block_id,module_id,position,width,height)
SELECT l.user_id,l.block_id,b.module_id,l.position,l.width,l.height
FROM user_dashboard_layout l JOIN dashboard_blocks b ON b.id=l.block_id WHERE b.module_id IS NOT NULL;
INSERT INTO user_submodule_layout(user_id,block_id,module_id,position,width,height)
SELECT l.user_id,l.block_id,m.id,l.position*100+row_number() OVER (PARTITION BY l.user_id,l.block_id ORDER BY m.id)::integer-1,
       CASE WHEN m.value_type IN ('table','series','distribution','schematic','reports') THEN 2 ELSE 1 END,l.height
FROM user_dashboard_layout l JOIN dashboard_blocks b ON b.id=l.block_id
JOIN modules m ON m.group_id=b.group_id WHERE b.group_id IS NOT NULL;
DROP TABLE user_dashboard_layout;
ALTER TABLE user_submodule_layout RENAME TO user_dashboard_layout;
