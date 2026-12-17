ALTER TABLE users ADD COLUMN email text;
ALTER TABLE users ADD COLUMN display_name text NOT NULL DEFAULT '';
UPDATE users SET display_name=id WHERE display_name='';
UPDATE users SET email=id || '@localhost.invalid' WHERE email IS NULL;
CREATE UNIQUE INDEX users_email_unique ON users (lower(email)) WHERE email IS NOT NULL;

CREATE TABLE user_departments (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  department_id text NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, department_id)
);
CREATE TABLE dashboard_departments (
  dashboard_id text NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
  department_id text NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
  PRIMARY KEY (dashboard_id, department_id)
);
INSERT INTO dashboard_departments(dashboard_id,department_id)
SELECT id,department_id FROM dashboards;
CREATE INDEX dashboard_departments_department_idx ON dashboard_departments(department_id);
CREATE TABLE user_capabilities (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  capability text NOT NULL CHECK (capability IN ('dashboard_create','dashboard_edit','dashboard_rename','dashboard_assign','dashboard_delete')),
  PRIMARY KEY (user_id, capability)
);
-- New dashboard administration starts closed for non-admin accounts.
UPDATE role_capabilities SET enabled=false WHERE capability IN ('dashboard_edit','dashboard_rename');
