-- Lokale Testkonten mit Rollennamen und je einem gesalzenen PBKDF2-Hash.
-- Die gemeinsamen, nur für diese lokale Testumgebung gedachten Startdaten
-- werden nicht als Klartext in SQL oder Quellcode gespeichert.
CREATE TEMP TABLE account_rename (
  old_id text PRIMARY KEY,
  new_id text NOT NULL,
  verifier text NOT NULL
) ON COMMIT DROP;
INSERT INTO account_rename VALUES
  ('portal.admin','admin','022f391aa3642e041936745876db2a60:252735135cfc45f0b5b4f0bfc5c6d180b07e5e11ab2384324d74f94cf3a93740'),
  ('bereich.verkehrstechnik','staff','a0e4ea5de321dd51e385d9595acc92ae:0ffc7eeaccc85625638cffb9caa8678a7c0228d4bd96f3a9bd7ef860dac4d7a6'),
  ('portal.lesend','viewer','a05a67cd7a8c17ca93720093deba9375:92be1c0baa3e551f9d694218176acfe11c21b443ca78249da699bf9c83c58e6b'),
  ('besprechungsraum','wallboard','82f5241bee1a0b952ec239671bd1893d:73ebd178e4c4db8088bb4568b72a689a5470ad2c1851fbb63b199f0e344e7ea8');
INSERT INTO users(id,password_hash,role,scope,can_manage,active)
SELECT r.new_id,r.verifier,u.role,u.scope,u.can_manage,u.active
FROM users u JOIN account_rename r ON r.old_id=u.id
ON CONFLICT (id) DO UPDATE SET password_hash=EXCLUDED.password_hash;
INSERT INTO grants(user_id,module_id,can_read,can_delegate)
SELECT r.new_id,g.module_id,g.can_read,g.can_delegate
FROM grants g JOIN account_rename r ON r.old_id=g.user_id
ON CONFLICT (user_id,module_id) DO UPDATE
SET can_read=EXCLUDED.can_read,can_delegate=EXCLUDED.can_delegate;
UPDATE dashboards d SET owner_id=r.new_id FROM account_rename r WHERE d.owner_id=r.old_id;
UPDATE audit_events a SET actor_id=r.new_id FROM account_rename r WHERE a.actor_id=r.old_id;
DELETE FROM sessions WHERE user_id IN (SELECT old_id FROM account_rename);
DELETE FROM grants WHERE user_id IN (SELECT old_id FROM account_rename);
DELETE FROM users WHERE id IN (SELECT old_id FROM account_rename);
