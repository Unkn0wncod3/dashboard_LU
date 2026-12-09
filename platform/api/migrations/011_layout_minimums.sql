-- Frühere persönliche Ein-Zeilen-Layouts auf lesbare Anfangshöhen anheben.
UPDATE user_dashboard_layout l
SET height=CASE WHEN m.value_type IN ('table','series','distribution','schematic','reports') THEN 3 ELSE 2 END
FROM modules m
WHERE l.module_id=m.id AND l.height=1;
