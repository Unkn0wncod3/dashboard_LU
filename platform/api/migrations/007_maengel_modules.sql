-- Alle bisherigen Übersichtskennzahlen im Mängelmelder-Dashboard selbst halten.
INSERT INTO dashboard_items(dashboard_id,module_id,position,visual)
SELECT 'legacy-maengel',i.module_id,
       9 + row_number() OVER (ORDER BY i.position),'metric'
FROM dashboard_items i
WHERE i.dashboard_id='legacy-overview'
  AND NOT EXISTS (
    SELECT 1 FROM dashboard_items existing
    WHERE existing.dashboard_id='legacy-maengel' AND existing.module_id=i.module_id
  );
