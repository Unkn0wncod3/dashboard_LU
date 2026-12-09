CREATE TABLE role_module_permissions (
  role text NOT NULL CHECK (role IN ('staff','viewer','wallboard')),
  module_id text NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
  can_read boolean NOT NULL DEFAULT false,
  PRIMARY KEY (role,module_id)
);
CREATE TABLE dashboard_visibility (
  dashboard_id text NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('staff','viewer','wallboard')),
  can_view boolean NOT NULL DEFAULT false,
  PRIMARY KEY (dashboard_id,role)
);
-- Vorhandene Leserechte der Testkonten als Startwerte je Rolle übernehmen.
INSERT INTO role_module_permissions(role,module_id,can_read)
SELECT u.role,g.module_id,bool_or(g.can_read)
FROM grants g JOIN users u ON u.id=g.user_id
WHERE u.role IN ('staff','viewer','wallboard') AND u.active
GROUP BY u.role,g.module_id;
INSERT INTO dashboard_visibility(dashboard_id,role,can_view)
SELECT DISTINCT d.id,u.role,true
FROM dashboards d
JOIN dashboard_items i ON i.dashboard_id=d.id
JOIN modules m ON m.id=i.module_id AND d.view=ANY(m.allowed_views)
JOIN grants g ON g.module_id=i.module_id AND g.can_read
JOIN users u ON u.id=g.user_id AND u.active
WHERE u.role IN ('staff','viewer','wallboard')
  AND ((d.view='wallboard')=(u.role='wallboard'));
