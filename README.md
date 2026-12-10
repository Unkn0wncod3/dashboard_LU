# Dashboard Ludwigshafen · lokaler Prototyp

Diese lokale Umsetzung folgt [`README_ZIELPLATTFORM.md`](README_ZIELPLATTFORM.md), [`ANFORDERUNGEN.md`](ANFORDERUNGEN.md) und [`AGENTS.md`](AGENTS.md). Fachthemen und Kartenobjekte sind synthetische Beispiele. Der Mängelmelder enthält einen ausdrücklich für die lokale Übernahme freigegebenen historischen Bestand; dessen Vollständigkeit und Aktualität sind nicht bestätigt.

## Start und Anmeldung

Docker Desktop mit Docker Compose muss bereitstehen. `.env.example` nach `.env` kopieren und `DB_PASSWORD` für die lokale Datenbank setzen. Danach im Projektordner:

```powershell
docker compose up -d --build --wait
docker compose ps
```

Die Oberfläche läuft unter [http://localhost:8080](http://localhost:8080). Nur Nginx ist an `127.0.0.1:8080` gebunden. API und PostgreSQL haben keine Hostports. Das benannte Volume `dashboard_db` bewahrt Daten über Containerneustarts. `docker compose down` stoppt nur die Dienste.

Die SQL-Migrationen erzeugen diese lokalen Testkonten. Die Kennung entspricht der Rolle (Umlaute werden in der Kennung ausgeschrieben):

| Kennung | Rolle |
| --- | --- |
| `admin` | Admin |
| `oberbuergermeister` | Oberbürgermeister |
| `bereichsleitung` | Bereichsleitung |
| `abteilungsleitung` | Abteilungsleitung |
| `mitarbeiter` | Mitarbeiter |

Das gemeinsame einfache **lokale Startpasswort** lautet `dashboard1234`. In der Datenbank stehen ausschließlich individuell gesalzene PBKDF2-HMAC-SHA256-Hashes, nie Klartextpasswörter. Diese Testzugänge sind nur für den lokalen, nicht öffentlich erreichbaren Prototyp gedacht. Für andere Umgebungen zuerst alle Passwörter ändern. Admin kann sie in der Benutzerverwaltung neu setzen; jeder Nutzer kann sein eigenes Passwort unter „Mein Konto“ ändern. Auf der Kommandozeile geht das interaktiv mit `docker compose exec -it api python manage_users.py set-password admin`.

## Bedienung und vorhandene Ansichten

„Übersicht“ zeigt Abteilungen. Admin kann weitere Abteilungen anlegen. In einer Abteilung stehen ihre Dashboards; ein Dashboard zeigt seine gewählten Module oder Teilmodule. Die alten Auswertungen bleiben erhalten: Gesamtübersicht, Mängelmelder mit Kennzahlen, Zeitreihe, Kategorien und paginierter Meldungsliste sowie die fünf Verkehrstechnik-Themen Markierung/Beschilderung, umweltsensitives Verkehrsmanagement, Beleuchtung, Parkscheinautomaten und Lichtsignalanlagen. Weitere alte Fachbereichskarten sind als leere Abteilungen vorhanden, da ihr früherer „Stand der Fachansicht“ nur ein Platzhalter war. Die lokale Stadtkarte zeigt fünf synthetische Ebenen und 30 anklickbare Beispielmarker; sie lädt keine externen Kartenkacheln.

Im Modulkatalog lässt sich jede Modulgruppe aufklappen und öffnen. Jeder Wert ist ein eigenes Teilmodul mit Detailseite für Herkunft, Datenqualität und Zeitpunkte. Katalog und Dashboard-Editor haben Suchfelder. Beim Erstellen kann Admin ganze Module oder einzelne Teilmodule auswählen. Auch bei Auswahl eines ganzen Moduls werden alle enthaltenen Teilmodule als eigenständige Felder dargestellt. Nur Admin erstellt Dashboards und ordnet sie Abteilungen zu. Admin kann Abteilungen umbenennen und leere Abteilungen löschen sowie Dashboards verschieben und löschen. Ein Dashboard kann außerdem pro Rolle freigegeben werden. Die Auswahl der Inhalte können Admin und entsprechend berechtigte Rollen bearbeiten. Nutzer mit Layoutrecht bewegen einzelne Felder am Griff oben rechts und ändern Breite sowie Höhe am Griff unten rechts direkt im Raster. Für die Tastatur lassen sich die Griffe mit den Pfeiltasten bedienen. Das Layout wird pro Nutzer und Teilmodul gespeichert.

Direkt aufrufbare Pfade sind `/uebersicht`, `/abteilungen/<id>`, `/dashboards/<id>`, `/module`, `/module/<id>`, `/teilmodule/<id>`, `/karte`, `/dashboard-erstellen`, `/benutzer`, `/rechte` und `/konto`. Die serverseitige API prüft Sichtbarkeit und Modulrechte auch bei direktem Aufruf. Ein sichtbares Dashboard zeigt nur freigegebene Teilmodule. Die Namen der früheren Fachansichten werden als reine Dashboardtitel angezeigt.

Die Rollen `oberbuergermeister`, `bereichsleitung`, `abteilungsleitung` und `mitarbeiter` sind lokale Prototypannahmen. Datenfreigaben vererben sich nicht automatisch. Admin verwaltet pro Rolle die Bedienrechte für persönliches Layout, Umbenennen und Inhaltsänderungen sowie Modul- und Dashboardrechte. Er kann zusätzlich einzelnen Nutzern ganze Module oder Teilmodule freigeben, Nutzer suchen, anlegen, ändern und löschen. Eine zusätzlich vergebene Nutzerfreigabe erweitert dessen Rollenrecht; sie ist keine Sperre. Nur Admin verwaltet Nutzer und Berechtigungen. Das eigene Admin-Konto kann über die Oberfläche weder gelöscht noch herabgestuft werden.

## Datenbank, Altbestand und Reset

`platform/api/app.py` führt nummerierte SQL-Migrationen beim API-Start genau einmal in einer Transaktion aus. `008_hierarchy.sql` stellt Modulgruppen, Abteilungen, Dashboardblöcke, persönliche Layouts, die neuen Rollen und Rechte her. `009_block_sizes.sql` gibt größeren Tabellen und Diagrammen passende Startbreiten. `010_remove_wallboard_and_submodule_layout.sql` entfernt Besprechungsraum und Wallboard-Rolle aus der aktiven Datenbank und übernimmt bestehende persönliche Layouts in die Speicherung je Teilmodul. `011_layout_minimums.sql` hebt frühere einzeilige Layouts auf lesbare Höhen an. Diese SQL-Dateien sind die unveränderliche Migrationshistorie. Die aktiven Moduldefinitionen liegen je Modul in `platform/api/modules/` und werden nach den Migrationen mit der Datenbank abgeglichen. `platform/api/import_maengelmelder.py` validiert und importiert den historischen Mängelmelder-Bestand atomar. Der Datensatz wird nicht im aktuellen Quellbaum mitgeliefert; der bereits lokal vorhandene frühere Git-Stand kann ohne Netzwerkabruf erneut übernommen werden:

```powershell
@'
import subprocess
source = subprocess.check_output(['git', 'show', 'e683184380985550ff7ae1770593bfebd51a6210:maengelmelder_daten/maengel.json'])
subprocess.run(['docker', 'compose', 'exec', '-T', 'api', 'python', 'import_maengelmelder.py'], input=source, check=True)
'@ | python -
```

Der frühere Abruf lieferte 10.592 eindeutige Meldungen und dokumentierte drei fehlende Ortsangaben. Diese Zahlen sind kein Beleg für einen vollständigen aktuellen Bestand. Quelle und lokale Übernahmezeit werden getrennt geführt. Es gibt keinen automatischen Abruf der Altquelle.

### Datenherkunft

Alle aktiven Quellenkennungen sind in `platform/api/sources/registry.py` beschrieben. Jedes Teilmodul nennt seine `source_id`; in seiner Detailansicht erscheinen ein verständlicher Quellenname, die Herkunft, Importart, Aktualisierungsweise, der Quellzeitpunkt und die letzte Synchronisation. Die Quellzeit ist der Stand der gelieferten Daten, die Synchronisationszeit der Zeitpunkt der lokalen Übernahme.

| Quelle | Ursprung | Weg in die Datenbank | Aktualisierung |
| --- | --- | --- | --- |
| `legacy-local-import` | Historische lokale JSON-Kopie des Mängelmelder-Bestands aus `e683184:maengelmelder_daten/maengel.json` | Manueller Aufruf von `import_maengelmelder.py`: JSON validieren, Meldungen in `legacy_reports` speichern, Kennzahlen und Kategorien berechnen, Werte atomar in `module_values` schreiben | Nur bei manuellem Import; kein Webabruf |
| `legacy-synthetic-reference` | `synthetic_departments_and_topics.json` und `synthetic_map_markers.json` unter `platform/api/reference_data/` | Synthetische Referenzwerte aus den Moduldefinitionen; frühe SQL-Seeds bleiben als Migrationshistorie bestehen | Keine automatische Aktualisierung |

Der Mängelmelder-Importer liest die JSON-Daten über **Standardeingabe**. Die Datei wird nicht beim Containerstart geladen; ohne den oben gezeigten manuellen Import bleiben die Mängelmelder-Werte leer. Die Herkunftsbeschreibung im Code enthält weder den Datenbestand noch Zugangsdaten.

**Ein lokaler Reset löscht alle Daten im Projektvolume**, auch selbst angelegte Konten, Dashboards und Layouts. Vorher bei Bedarf ein Backup erstellen. Der Reset ist nicht Teil des normalen Starts:

```powershell
docker compose down -v
docker compose up -d --build --wait
```

Anschließend den obigen Importbefehl ausführen. Für Backups eignet sich `pg_dump -Fc`; mit `pg_restore` in eine getrennte Datenbank wiederherstellen. Vor Produktivbetrieb sind TLS, SSO, Monitoring, Backup/Restore, Datenklassifikation und städtische Freigaben festzulegen.

## Aufbau und Prüfen

### Module und Datenquellen erweitern

Jedes Modul hat eine eigene Datei in `platform/api/modules/`, in der seine Teilmodule einzeln aufgeführt sind. `definitions.py` enthält die gemeinsamen Typen `Module` und `Submodule`; `catalog.py` registriert die Moduldateien. Ein Teilmodul hat eine stabile ID, Titel, Beschreibung, Datentyp und eine **eigene** `source_id`. Mehrere Teilmodule dürfen dieselbe `source_id` haben, auch über Modulgrenzen hinweg. Die Beispielwerte für die vorhandenen Fachthemen stehen in `platform/api/reference_data/`; sie sind ausdrücklich synthetisch. `TopicReference` liest diese alten Beispiele; in den fünf Verkehrstechnik-Dateien wird jedes Teilmodul ausdrücklich mit `topic.metric(...)`, `topic.table(...)` usw. eingetragen. Eine andere Quelle kann als `source_id` direkt an diesem Aufruf stehen. Beim Start ergänzt oder aktualisiert die API die Definitionen in PostgreSQL. Vorhandene Werte, Rollenrechte, Dashboard-Zuordnungen und persönliche Layouts bleiben erhalten. Wird die `source_id` eines bestehenden Teilmoduls bewusst geändert, wird dessen alter Wert geleert, bis ein geprüfter Stand der neuen Quelle importiert ist. Die SQL-Seeds der frühen Migrationen werden nicht nachträglich bearbeitet.

Für eine weitere Quelle zuerst einen Quellensteckbrief in `sources/registry.py` mit stabiler ID, Herkunft, Importart, Aktualisierung und Adapterpfad anlegen. Dann wird ein eigener Adapter benötigt: Er prüft Datei oder API-Antwort, bildet die bestätigten Felder auf stabile Teilmodul-IDs ab und ruft `write_source_batch(...)` aus `platform/api/sources/batch.py` auf. Ein `SourceBatch` enthält genau einen Quellenstand mit beliebig vielen Teilmodulwerten derselben `source_id`. Der Schreibweg prüft Quellenbindung, Datentyp, JSON-Größe, Zeitzone und Vorhandensein aller IDs **vor** dem Schreiben und aktualisiert alle Werte in einer Transaktion. So kann eine Excel-Datei zehn Werte für zehn Teilmodule liefern; ebenso können zwei Quellen verschiedene Teilmodule desselben Moduls befüllen. `source_at`, `synced_at`, `status` und Transformationsregel bleiben je Wert nachvollziehbar. Ein allgemeiner Excel-Leser ist derzeit nicht implementiert. Für neue Teilmodule sind Leserechte zunächst nicht automatisch vergeben. Admin vergibt sie in der Rechteverwaltung. Bestehende Teilmodul-IDs dürfen nicht umbenannt werden, weil Dashboards und Rechte darauf verweisen.

**Neues Teilmodul:** In der betreffenden Moduldatei das bestehende `Module` um ein `Submodule` mit neuer, dauerhaft stabiler ID ergänzen. Titel, Beschreibung, `value_type` (`number`, `text`, `table`, `series`, `distribution`, `schematic` oder `reports`), `source_id`, Klassifikation und Ansichten festlegen. Danach API neu bauen/starten. Der Eintrag erscheint zunächst ohne Daten; Admin vergibt Leserechte und kann ihn einem Dashboard hinzufügen.

**Neues Modul:** Eine neue Datei in `platform/api/modules/` mit einem `MODULE` und mindestens einem `Submodule` anlegen und sie in `modules/catalog.py` registrieren. Beispiel mit zwei Teilmodulen aus unterschiedlichen Quellen:

```python
MODULE = Module("beispiel", "Beispiel", (
    Submodule("beispiel.anzahl", "Anzahl", "Anzahl aus einer Excel-Datei",
              "number", "beispiel-excel", classification="pending-review"),
    Submodule("beispiel.status", "Status", "Status aus einem Fachverfahren",
              "text", "beispiel-api", classification="pending-review"),
))
```

Ein Adapter für `beispiel-excel` kann dann in **einem** `SourceBatch` alle aus der Datei berechneten Teilmodulwerte übergeben, zum Beispiel `{"beispiel.anzahl": SourceValue(10, "Zeilen nach Prüfung gezählt")}`. Ein zweiter Adapter schreibt `beispiel.status` unter `beispiel-api`. Beide brauchen einen Zeitzonen-behafteten Quellzeitpunkt. Eingaben vor dem Batch fachlich validieren und mit synthetischen Testdateien prüfen. Der Katalogeintrag allein verbindet noch keine Excel-Datei oder Fremdsoftware. Bestehende SQL-Migrationen und Modul-IDs nicht ändern.

**Editor-Importe:** Die API-Abhängigkeiten stehen in `platform/api/requirements.txt` und laufen im Container. Für VS Code auf Windows ist `.vscode/settings.json` auf die lokale `.venv` eingestellt. Einmalig `python -m venv .venv` und `.venv\Scripts\python.exe -m pip install -r platform/api/requirements.txt` ausführen; danach gegebenenfalls den Interpreter im Editor neu auswählen. `.venv` wird nicht eingecheckt.

| Pfad | Aufgabe |
| --- | --- |
| `compose.yaml` | Nginx, FastAPI und PostgreSQL mit Healthchecks |
| `platform/web/ui-core.js` und `dashboard-ui.js` | Gemeinsame Anzeigehelfer und Dashboard-Oberfläche ohne externe JavaScript-Anbieter |
| `platform/api/app.py` | Anmeldung, Sessions, CSRF, Rechte, Dashboards und Karten-API |
| `platform/api/modules/` | Je Modul eine Datei mit Teilmoduldefinitionen, zentraler Katalog und gemeinsame Typen |
| `platform/api/sources/batch.py` | Geprüfte Zuordnung eines Quellenstands zu mehreren Teilmodulen |
| `platform/api/sources/registry.py` | Quellensteckbriefe und lesbare Herkunft für die Detailansicht |
| `platform/api/reference_data/` | Synthetische Fach- und Kartenbeispiele |
| `platform/api/migrations/` | SQL-Schema, historische Seeds und Konten |
| `platform/api/import_maengelmelder.py` | Validierter lokaler Mängelmelder-Import |
| `test/platform_smoke.py` | API- und Rechteprüfung des gestarteten Stacks |

```powershell
python -m compileall -q platform/api
python -m unittest discover -s test -p '*_test.py'
node --check platform/web/ui-core.js
node --check platform/web/dashboard-ui.js
$env:DASHBOARD_TEST_ADMIN_PASSWORD='dashboard1234'; python test/platform_smoke.py
```

Der Smoke-Test schreibt kurzlebige Testdaten. Die vollständige Testfreigabe erfordert darüber hinaus eine städtisch geprüfte Datenschutz- und Betriebskonfiguration.

## Mindestvoraussetzungen auf einem Firmenrechner

- Ein aktueller Browser.
- Docker Desktop samt Docker Compose, durch die IT installiert und gestartet. Dafür müssen die IT-seitigen Voraussetzungen für Virtualisierung/WSL und der lokale Port 8080 verfügbar sein. Ohne Installationsrechte kann der Nutzer Docker Desktop nicht selbst einrichten.
- Zugriff auf die lokalen Containerimages oder eine von der IT bereitgestellte Image-Registry. Der erste Build braucht die Images und Python-Pakete; Docker lädt sie, falls sie nicht vorhanden sind.
- Für den **historischen Import** zusätzlich Git mit dem genannten Commit und Python 3 auf dem Host. Für den normalen Betrieb werden Python und Node.js **nicht** auf dem Host gebraucht: Python läuft im API-Container, die Oberfläche im Browser. Node.js ist nur für die optionale JavaScript-Syntaxprüfung nötig.

Es gibt keine separate lokale Installation von JavaScript-Bibliotheken. Die Python-Abhängigkeiten werden gemäß `platform/api/requirements.txt` im Docker-Build installiert.
