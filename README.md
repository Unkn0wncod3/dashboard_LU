# Dashboard Ludwigshafen · lokaler Prototyp

Diese lokale Umsetzung folgt [`README_ZIELPLATTFORM.md`](README_ZIELPLATTFORM.md), [`ANFORDERUNGEN.md`](ANFORDERUNGEN.md) und [`AGENTS.md`](AGENTS.md). Fachthemen und Kartenobjekte sind synthetische Beispiele. Der Mängelmelder enthält einen ausdrücklich für die lokale Übernahme freigegebenen historischen Bestand; dessen Vollständigkeit und Aktualität sind nicht bestätigt.

## Rollen und Benutzer

Die Rollenverwaltung enthält Bedienrechte für Dashboards, Abteilungen und Benutzer. Admin kann die Ränge der übrigen Rollen festlegen und behält selbst uneingeschränkten Zugriff. Berechtigte Nichtadmins dürfen nur Konten mit niedrigerem Rang verwalten oder anlegen. Teilmodulfreigaben werden einzelnen Benutzern in der Benutzerverwaltung zugeteilt; Migration `016_role_management.sql` übernimmt dafür bestehende Rollenfreigaben einmalig. Die Benutzerverwaltung bietet eine Suchliste und eine eigene Detailseite für Profil, Abteilungen, Teilmodule, Einzelrechte und Sicherheit. Ein neuer Nutzer wird unter `/benutzer/neu` angelegt.

Eine Abteilungszuweisung gibt automatisch Leserechte für die Teilmodule aller dort zugeordneten Dashboards. Diese Rechte werden beim Lesen aus den aktuellen Zuordnungen berechnet und entfallen nach Entfernen aus der Abteilung. Persönliche Teilmodulfreigaben bleiben davon unabhängig bestehen. Nichtadmins können nur Abteilungen, Teilmodule und zusätzliche Rechte weitergeben, die sie selbst besitzen. Die Dashboardverwaltung führt Erstellung, Name, Abteilungen, Inhalte und Löschen in festen Bereichen zusammen.

## Start und Anmeldung

Docker Desktop mit Docker Compose muss bereitstehen. `.env.example` nach `.env` kopieren und `DB_PASSWORD` für die lokale Datenbank setzen. `DASHBOARD_DATA_MODE` wählt `mixed` (bisherige Kombination), `synthetic` (nur Beispieldaten) oder `real` (nur übernommene Bestandsdaten). Die Umschaltung ändert keine gespeicherten Werte; sie filtert die angezeigten Module und Kartenobjekte. Nach einer Änderung Container neu erstellen. Danach im Projektordner:

`.env.example` ist die versionierte Vorlage mit Platzhaltern. Die tatsächliche `.env` liegt nur auf diesem Rechner, wird von Git ignoriert und von Docker Compose automatisch eingelesen. Änderungen an `.env.example` wirken deshalb nicht auf laufende Container. In `compose.yaml` stehen Standardwerte für optionale Variablen; deshalb funktionierte der Stack bereits, als diese Zeilen in `.env` noch fehlten. Die lokalen Einstellungen sind nun auch in `.env` eingetragen, ohne das Datenbankpasswort auszugeben.

```powershell
docker compose up -d --build --wait
docker compose ps
```

Die Oberfläche läuft unter [http://localhost:8080](http://localhost:8080). Nur Nginx ist an `127.0.0.1:8080` gebunden. API und PostgreSQL haben keine Hostports. Das benannte Volume `dashboard_db` bewahrt Daten über Containerneustarts. `docker compose down` stoppt nur die Dienste.

Die SQL-Migrationen erzeugen diese lokalen Testkonten. Die Anmeldung erfolgt mit E-Mail und Passwort. In der Benutzerverwaltung lassen sich Konten nach Name oder E-Mail suchen; die interne ID wird bei neuen Konten automatisch erzeugt. Die E-Mail-Adressen mit `localhost.invalid` sind ausschließlich lokale Platzhalter:

| E-Mail | Rolle |
| --- | --- |
| `admin@localhost.invalid` | Admin |
| `oberbuergermeister@localhost.invalid` | Oberbürgermeister |
| `bereichsleitung@localhost.invalid` | Bereichsleitung |
| `abteilungsleitung@localhost.invalid` | Abteilungsleitung |
| `mitarbeiter@localhost.invalid` | Mitarbeiter |

„Module“ ist das Handbuch der Module und Teilmodule. Die „Übersicht“ öffnet Abteilungen und deren Dashboards ohne Verwaltungsaktionen. Erstellung, Umbenennung, Inhaltsänderung, Zuordnung und Löschen liegen in der „Dashboardverwaltung“. Ein Dashboard kann mehreren Abteilungen zugeordnet werden. „Allgemein“ macht ein Dashboard unabhängig von der Abteilungszuweisung sichtbar, sofern die enthaltenen Teilmodule freigegeben sind. Benutzer erhalten feste Abteilungszuweisungen und können einzelne Dashboard-Verwaltungsrechte erhalten; standardmäßig hat nur Admin diese Rechte. E-Mail und Anzeigename werden als Profilangaben verwaltet. Bestehende Konten haben zunächst keine feste Fachabteilung und müssen in der Benutzerverwaltung zugeordnet werden.

Das gemeinsame einfache **lokale Startpasswort** lautet `dashboard1234`. In der Datenbank stehen ausschließlich individuell gesalzene PBKDF2-HMAC-SHA256-Hashes, nie Klartextpasswörter. Diese Testzugänge sind nur für den lokalen, nicht öffentlich erreichbaren Prototyp gedacht. Für andere Umgebungen zuerst alle Passwörter ändern. Admin kann sie in der Benutzerverwaltung neu setzen; jeder Nutzer kann sein eigenes Passwort unter „Mein Konto“ ändern. Auf der Kommandozeile geht das interaktiv mit `docker compose exec -it api python manage_users.py set-password admin`.

## Bedienung und vorhandene Ansichten

„Übersicht“ zeigt Abteilungen. Admin legt sie in der Dashboardverwaltung an. In einer Abteilung stehen ihre Dashboards; ein Dashboard zeigt seine gewählten Module oder Teilmodule. Die alten Auswertungen bleiben erhalten: Gesamtübersicht, Mängelmelder mit Kennzahlen, Zeitreihe, Kategorien und paginierter Meldungsliste sowie die fünf Verkehrstechnik-Themen Markierung/Beschilderung, umweltsensitives Verkehrsmanagement, Beleuchtung, Parkscheinautomaten und Lichtsignalanlagen. Weitere alte Fachbereichskarten sind als leere Abteilungen vorhanden, da ihr früherer „Stand der Fachansicht“ nur ein Platzhalter war. Die Stadtkarte ist ein Modul mit fünf synthetischen Standortlisten als Teilmodule; hinzu kommen eigene, ausdrücklich frei erfundene Standort-Teilmodule für Lichtsignalanlagen und Markierungen. Sie zeigt 36 anklickbare Beispielpunkte auf OpenStreetMap. Jedes Karten-Teilmodul lässt sich einzeln ein- und ausblenden; Mausrad und Knöpfe steuern den Zoom. Das Detailpanel zeigt Status, Beschreibung, Koordinaten und Quellzeitpunkt. Die älteren schematischen Fachteilmodule mit Prozentpositionen bleiben getrennt, weil sie keine geografischen Koordinaten enthalten.

Die Kartenbibliothek Leaflet 1.9.4 wird lokal mit Lizenzdatei ausgeliefert. Die Karte lädt ausschließlich die aktuell sichtbaren Kacheln über `https://tile.openstreetmap.org`; es gibt keinen Vorabruf. Browser-Cache und sichtbare OpenStreetMap-Nennung bleiben aktiv. Beim Laden gehen IP-Adresse, Referrer-Origin und angeforderter Kartenausschnitt an die OpenStreetMap Foundation, aber keine gespeicherten Marker- oder Moduldaten. Für einen internen oder produktiven Einsatz sind Datenschutzfreigabe, städtische Karteninfrastruktur und die [OSM-Kachelnutzungsregeln](https://operations.osmfoundation.org/policies/tiles/) zu prüfen. Ohne Internetverbindung fehlen die Hintergrundkacheln; die Anwendung und ihre Datenbank bleiben erreichbar.

Im Modulkatalog lässt sich jede Modulgruppe aufklappen und öffnen. Jeder Wert ist ein eigenes Teilmodul mit Detailseite für Herkunft, Datenqualität und Zeitpunkte. Katalog und Dashboard-Editor haben Suchfelder. Beim Erstellen kann Admin ganze Module oder einzelne Teilmodule auswählen. Auch bei Auswahl eines ganzen Moduls werden alle enthaltenen Teilmodule als eigenständige Felder dargestellt. Admin oder einzeln berechtigte Nutzer erstellen Dashboards und ordnen sie einer oder mehreren Abteilungen zu. Admin kann Abteilungen umbenennen und leere Abteilungen löschen. Die Dashboardverwaltung bündelt Umbenennen, Inhaltsänderungen, Zuordnen und Löschen. Nutzer mit Layoutrecht ziehen Felder auf freie Rasterzellen oder ändern Breite und Höhe; beim Vergrößern weichen betroffene Felder nach unten aus. Lücken bleiben erhalten und können später gefüllt werden. Beide Griffe lassen sich auch mit Pfeiltasten bedienen. Das Layout wird pro Nutzer und Teilmodul gespeichert. Jeder berechtigte Nutzer kann Felder unabhängig von Layoutrechten nur für sich ausblenden und wieder einblenden. Auf schmalen Bildschirmen fließen die Felder untereinander. Der Zeitraumfilter startet mit den letzten 30 Kalendertagen einschließlich heute, bietet eine Schaltfläche für die letzten 14 Tage und arbeitet inklusiv mit Von- und Bis-Datum. Er berechnet Mängelmelder-Kennzahlen, Zeitverlauf und Meldungsliste neu; Module ohne datierte Werte bleiben unverändert. Zeitverläufe erscheinen als kompakte Linie mit Datum, kurzem Wochentag und Anzahl beim Zeigen oder per Pfeiltaste.

Direkt aufrufbare Pfade sind `/uebersicht`, `/abteilungen/<id>`, `/dashboards/<id>`, `/module`, `/module/<id>`, `/teilmodule/<id>`, `/karte`, `/dashboardverwaltung`, `/dashboardverwaltung/<id>`, `/dashboard-erstellen`, `/benutzer`, `/benutzer/neu`, `/benutzer/<id>`, `/rechte` und `/konto`. Die serverseitige API prüft Sichtbarkeit und Modulrechte auch bei direktem Aufruf. Ein sichtbares Dashboard zeigt nur freigegebene Teilmodule. Die Namen der früheren Fachansichten werden als reine Dashboardtitel angezeigt.

Die Rollen `oberbuergermeister`, `bereichsleitung`, `abteilungsleitung` und `mitarbeiter` sind lokale Prototypannahmen. Admin legt ihre Ränge und Bedienrechte in der Rollenverwaltung fest. Teilmodulrechte und zusätzliche Dashboardrechte werden pro Benutzer vergeben. Einzelne Rollen können Benutzeraktionen ausführen; dabei dürfen sie nur Konten niedrigerer Rollen verwalten. Admin behält alle Rechte. Das eigene Admin-Konto kann über die Oberfläche weder gelöscht noch herabgestuft werden.

## Datenbank, Altbestand und Reset

`platform/api/app.py` führt nummerierte SQL-Migrationen beim API-Start genau einmal in einer Transaktion aus. `008_hierarchy.sql` stellt Modulgruppen, Abteilungen, Dashboardblöcke, persönliche Layouts, die neuen Rollen und Rechte her. `009_block_sizes.sql` gibt größeren Tabellen und Diagrammen passende Startbreiten. `010_remove_wallboard_and_submodule_layout.sql` entfernt Besprechungsraum und Wallboard-Rolle aus der aktiven Datenbank und übernimmt bestehende persönliche Layouts in die Speicherung je Teilmodul. `011_layout_minimums.sql` hebt frühere einzeilige Layouts auf lesbare Höhen an. Diese SQL-Dateien sind die unveränderliche Migrationshistorie. Die aktiven Moduldefinitionen liegen je Modul in `platform/api/modules/` und werden nach den Migrationen mit der Datenbank abgeglichen. `platform/api/import_maengelmelder.py` validiert und importiert den historischen Mängelmelder-Bestand atomar. Der Datensatz wird nicht im aktuellen Quellbaum mitgeliefert; der bereits lokal vorhandene frühere Git-Stand kann ohne Netzwerkabruf erneut übernommen werden:

```powershell
@'
import subprocess
source = subprocess.check_output(['git', 'show', 'e683184380985550ff7ae1770593bfebd51a6210:maengelmelder_daten/maengel.json'])
subprocess.run(['docker', 'compose', 'exec', '-T', 'api', 'python', 'import_maengelmelder.py'], input=source, check=True)
'@ | python -
```

Der frühere Abruf lieferte 10.592 eindeutige Meldungen und dokumentierte drei fehlende Ortsangaben. Diese Zahlen sind kein Beleg für einen vollständigen aktuellen Bestand. Quelle und lokale Übernahmezeit werden getrennt geführt. Ein berechtigter manueller Webabgleich wird im Mängelmelder-Dashboard mit „Webdaten aktualisieren“ angefordert und vom Worker ausgeführt.

Der Webadapter ist standardmäßig mit `MAENGELMELDER_WEB_CRAWL_ENABLED=0` gesperrt. `MAENGELMELDER_IGNORE_ROBOTS_TXT=0` aktiviert die Prüfung von `robots.txt`; mit dem ausdrücklich gesetzten Wert `1` wird nur diese Prüfung übersprungen. Der Betreiber schließt den Listenendpunkt derzeit für Crawler aus. Die technische Einstellung ersetzt keine Prüfung von Nutzungsbedingungen, Datenrechten oder internen Vorgaben. Nach zulässiger Freigabe ruft der Adapter alle Listenseiten mit Pause und Timeout ab, auch wenn bereits gespeicherte IDs vorkommen. Die vom Portal gemeldete Gesamtzahl muss am Ende mit der Zahl eindeutiger abgerufener Meldungen übereinstimmen. Bei fehlenden oder widersprüchlichen Seiten und bei Überschreiten der Schutzgrenzen von 1000 Seiten beziehungsweise 100.000 Meldungen wird der Lauf ohne Import als Fehler beendet. Erst nach vollständiger Prüfung speichert er die Meldungen und berechnet Kennzahlen aus dem Datenbankbestand. Früher gespeicherte, inzwischen nicht mehr sichtbare Einträge werden nicht automatisch gelöscht. Kein Abruf läuft bei einem Dashboard-Aufruf oder Containerstart.

Der Mängelmelder läuft als eigener Docker-Service `maengelmelder`. Die API liest für Ansichten nur den gespeicherten PostgreSQL-Bestand. Ein Klick auf „Webdaten aktualisieren“ legt einen Auftrag in der Datenbank ab; ausschließlich der Worker führt den Webabruf aus. Die Oberfläche zeigt währenddessen die bearbeitete Seite und die Anzahl erfasster Meldungen. Ein vollständiger Lauf kann bei vielen Seiten mehrere Minuten dauern; nach 30 Minuten wird er ohne Teilimport abgebrochen. Auch die Automatik läuft im Worker. Das Intervall wird in `.env` mit `MAENGELMELDER_AUTO_REFRESH_MINUTES=10` eingestellt (zulässig: 10 bis 1440 Minuten). Der Worker prüft alle fünf Sekunden auf Aufträge und fällige Läufe. Der nächste Termin steht in `source_refresh_schedule`, der Laufstatus in `source_refresh_runs`. Nach einem Lauf beginnt das Intervall erneut, damit lang dauernde Abrufe nicht unmittelbar den nächsten auslösen. Manuelle und automatische Läufe überlappen nicht. Nur Admin darf den Status lesen oder einen manuellen Abruf anfordern; der Start ist durch CSRF geschützt. Ein im Worker unterbrochener Abruf wird bei dessen Neustart als fehlgeschlagen markiert. Änderungen der `.env` erfordern `docker compose up -d --build --wait`.

**Aktueller Zugriffsstand (10.12.2026):** Der Listenendpunkt ist durch `robots.txt` für Crawler ausgeschlossen. Deshalb bleiben `MAENGELMELDER_WEB_CRAWL_ENABLED=0` und `MAENGELMELDER_AUTO_REFRESH_ENABLED=0` die Voreinstellungen. Das Zehn-Minuten-Intervall ist technisch vorbereitet; die Freigabe für vollständige und regelmäßige Abrufe ist gesondert zu klären. Die lokale historische Datenbank bleibt unabhängig vom Webabruf nutzbar.

### Datenherkunft

Alle aktiven Quellenkennungen sind in `platform/api/sources/registry.py` beschrieben. Jedes Teilmodul nennt seine `source_id`; in seiner Detailansicht erscheinen ein verständlicher Quellenname, die Herkunft, Importart, Aktualisierungsweise, der Quellzeitpunkt und die letzte Synchronisation. Die Quellzeit ist der Stand der gelieferten Daten, die Synchronisationszeit der Zeitpunkt der lokalen Übernahme.

| Quelle | Ursprung | Weg in die Datenbank | Aktualisierung |
| --- | --- | --- | --- |
| `legacy-local-import` | Historische lokale JSON-Kopie und vollständiger, geprüfter Abruf der Mängelmelder-Liste | `import_maengelmelder.py` oder der Worker `maengel_worker.py`: validieren, in `legacy_reports` speichern und aus dem DB-Bestand Kennzahlen und Kategorien in `module_values` schreiben | Manuell oder optional alle 10 Minuten, sobald der Zugriff zulässig ist |
| `legacy-synthetic-reference` | `synthetic_departments_and_topics.json` und `synthetic_map_markers.json` unter `platform/api/reference_data/synthetic/` | Synthetische Referenzwerte aus den Moduldefinitionen; frühe SQL-Seeds bleiben als Migrationshistorie bestehen | Keine automatische Aktualisierung |

Der historische Mängelmelder-Importer liest JSON über **Standardeingabe**. Der Webadapter verwendet den bereits gespeicherten Datenbankbestand und benötigt diese JSON-Datei nach dem Erstimport nicht mehr. Die Herkunftsbeschreibung im Code enthält weder den Datenbestand noch Zugangsdaten.

**Ein lokaler Reset löscht alle Daten im Projektvolume**, auch selbst angelegte Konten, Dashboards und Layouts. Vorher bei Bedarf ein Backup erstellen. Der Reset ist nicht Teil des normalen Starts:

```powershell
docker compose down -v
docker compose up -d --build --wait
```

Anschließend den obigen Importbefehl ausführen. Für Backups eignet sich `pg_dump -Fc`; mit `pg_restore` in eine getrennte Datenbank wiederherstellen. Vor Produktivbetrieb sind TLS, SSO, Monitoring, Backup/Restore, Datenklassifikation und städtische Freigaben festzulegen.

## Aufbau und Prüfen

### Module und Datenquellen erweitern

Jedes Modul hat eine eigene Datei in `platform/api/modules/`, in der seine Teilmodule einzeln aufgeführt sind. `definitions.py` enthält die gemeinsamen Typen `Module` und `Submodule`; `catalog.py` registriert die Moduldateien. Ein Teilmodul hat eine stabile ID, Titel, Beschreibung, Datentyp und eine **eigene** `source_id`. Mehrere Teilmodule dürfen dieselbe `source_id` haben, auch über Modulgrenzen hinweg. Alle aktiven synthetischen Beispieldateien stehen in `platform/api/reference_data/synthetic/`. `TopicReference` liest diese alten Beispiele; in den fünf Verkehrstechnik-Dateien wird jedes Teilmodul ausdrücklich mit `topic.metric(...)`, `topic.table(...)` usw. eingetragen. Eine andere Quelle kann als `source_id` direkt an diesem Aufruf stehen. Beim Start ergänzt oder aktualisiert die API die Definitionen in PostgreSQL. Vorhandene Werte, Rollenrechte, Dashboard-Zuordnungen und persönliche Layouts bleiben erhalten. Wird die `source_id` eines bestehenden Teilmoduls bewusst geändert, wird dessen alter Wert geleert, bis ein geprüfter Stand der neuen Quelle importiert ist. Die SQL-Seeds der frühen Migrationen werden nicht nachträglich bearbeitet.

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
| `platform/web/ui-core.js`, `dashboard-ui.js` und `map-ui.js` | Gemeinsame Anzeigehelfer, Dashboards und OpenStreetMap-Karten |
| `platform/web/vendor/leaflet/` | Lokal ausgelieferte Leaflet-Version 1.9.4 mit Lizenz |
| `platform/api/app.py` | Anmeldung, Sessions, CSRF, Rechte, Dashboards und Karten-API |
| `platform/api/modules/` | Je Modul eine Datei mit Teilmoduldefinitionen, zentraler Katalog und gemeinsame Typen |
| `platform/api/sources/batch.py` | Geprüfte Zuordnung eines Quellenstands zu mehreren Teilmodulen |
| `platform/api/sources/registry.py` | Quellensteckbriefe und lesbare Herkunft für die Detailansicht |
| `platform/api/reference_data/synthetic/` | Alle aktiven synthetischen Fach- und Kartenbeispiele |
| `platform/api/migrations/` | SQL-Schema, historische Seeds und Konten |
| `platform/api/migrations/012_source_refresh_runs.sql` | Persistierter Status für Admin-Quellenabgleiche |
| `platform/api/migrations/013_source_refresh_schedule.sql` | Persistierter Zeitpunkt für die Quellenplanung |
| `platform/api/migrations/014_configurable_source_schedule.sql` | Konfigurierbares Intervall für die Quellenplanung |
| `platform/api/migrations/018_ten_minute_source_schedule.sql` | Zehn-Minuten-Intervall für den separaten Worker |
| `platform/api/migrations/019_dashboard_grid_visibility.sql` | Persönliche Rasterkoordinaten und ausgeblendete Felder |
| `platform/api/import_maengelmelder.py` | Validierter lokaler Mängelmelder-Import |
| `platform/api/fetch_maengelmelder.py` | Begrenzter Webadapter für den DB-Bestand |
| `platform/api/maengel_worker.py` | Eigenständiger Timer und Auftragsverarbeitung |
| `test/platform_smoke.py` | API- und Rechteprüfung des gestarteten Stacks |

```powershell
python -m compileall -q platform/api
python -m unittest discover -s test -p '*_test.py'
node --check platform/web/ui-core.js
node --check platform/web/map-ui.js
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
