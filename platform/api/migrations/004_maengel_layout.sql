-- Die fünf früheren Kopfkennzahlen sowie Diagramme und Meldungsliste.
DELETE FROM dashboard_items WHERE dashboard_id='legacy-maengel';
INSERT INTO dashboard_items(dashboard_id,module_id,position,visual) VALUES
  ('legacy-maengel','legacy.maengel.total',0,'metric'),
  ('legacy-maengel','legacy.maengel.resolved',1,'metric'),
  ('legacy-maengel','legacy.maengel.open',2,'metric'),
  ('legacy-maengel','legacy.maengel.daily_average',3,'metric'),
  ('legacy-maengel','legacy.maengel.recent',4,'metric'),
  ('legacy-maengel','legacy.maengel.timeline',5,'metric'),
  ('legacy-maengel','legacy.maengel.status_distribution',6,'metric'),
  ('legacy-maengel','legacy.maengel.category_counts',7,'metric'),
  ('legacy-maengel','legacy.maengel.weekday_counts',8,'metric'),
  ('legacy-maengel','legacy.maengel.reports',9,'metric');
