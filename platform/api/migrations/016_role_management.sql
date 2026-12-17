CREATE TABLE role_hierarchy (
  role text PRIMARY KEY CHECK (role IN ('oberbuergermeister','bereichsleitung','abteilungsleitung','mitarbeiter')),
  rank smallint NOT NULL UNIQUE CHECK (rank BETWEEN 1 AND 99)
);
INSERT INTO role_hierarchy(role,rank) VALUES
  ('oberbuergermeister',40),('bereichsleitung',30),('abteilungsleitung',20),('mitarbeiter',10);

ALTER TABLE role_capabilities DROP CONSTRAINT role_capabilities_capability_check;
ALTER TABLE role_capabilities ADD CONSTRAINT role_capabilities_capability_check CHECK
  (capability IN ('dashboard_layout','dashboard_create','dashboard_edit','dashboard_rename',
                  'dashboard_assign','dashboard_delete','department_create','department_rename',
                  'department_delete','user_create','user_department_assign','user_module_assign',
                  'user_profile_edit','user_password_reset','user_role_assign','user_rights_assign','user_delete'));
INSERT INTO role_capabilities(role,capability,enabled)
SELECT r.role,c.capability,false FROM role_hierarchy r CROSS JOIN
  (VALUES ('dashboard_create'),('dashboard_edit'),('dashboard_rename'),('dashboard_assign'),
          ('dashboard_delete'),('department_create'),('department_rename'),('department_delete'),
          ('user_create'),('user_department_assign'),('user_module_assign'),('user_profile_edit'),
          ('user_password_reset'),('user_role_assign'),('user_rights_assign'),('user_delete')) c(capability)
ON CONFLICT DO NOTHING;

-- Preserve current effective reads, then make module access individual.
INSERT INTO user_module_permissions(user_id,module_id)
SELECT u.id,p.module_id FROM users u JOIN role_module_permissions p ON p.role=u.role
WHERE u.role<>'admin' AND p.can_read
ON CONFLICT DO NOTHING;
DELETE FROM role_module_permissions;
