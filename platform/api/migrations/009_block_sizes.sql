-- Breitere Startdarstellung für Tabellen, Diagramme und gesamte Modulgruppen.
UPDATE dashboard_blocks b SET width=2
FROM modules m
WHERE b.module_id=m.id AND m.value_type IN ('table','series','distribution','schematic','reports');
UPDATE dashboard_blocks SET width=2 WHERE group_id IS NOT NULL;
