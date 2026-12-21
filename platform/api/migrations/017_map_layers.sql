ALTER TABLE map_objects ADD COLUMN icon_key text CHECK (icon_key IS NULL OR icon_key ~ '^[a-z_]{1,40}$');
CREATE INDEX map_objects_module_bbox ON map_objects(module_id,longitude,latitude);

-- The original synthetic map submodules become coordinate lists.
UPDATE module_values v SET value=jsonb_build_object(
  'columns',jsonb_build_array('Standort','Breitengrad','Längengrad','Status','Beschreibung'),
  'rows',COALESCE((SELECT jsonb_agg(jsonb_build_array(o.label,o.latitude,o.longitude,o.status,o.detail) ORDER BY o.id)
                   FROM map_objects o WHERE o.module_id=v.module_id),'[]'::jsonb)),
  rule='Synthetische Standortliste mit geografischen Beispielkoordinaten'
WHERE v.module_id IN ('legacy.map.abfall','legacy.map.beleuchtung','legacy.map.verkehr',
                      'legacy.map.gruen','legacy.map.haltestelle');
