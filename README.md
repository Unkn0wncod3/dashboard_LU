# Dashboard Ludwigshafen · lokaler Plattformprototyp

Diese lokale Umsetzung folgt [`README_ZIELPLATTFORM.md`](README_ZIELPLATTFORM.md) und stellt die Ansichten des früheren Projekts wieder her. Sie ist keine freigegebene städtische Produktivumgebung. Die Fachbereichs- und Kartenbeispiele sind **synthetisch**. Der Mängelmelder zeigt einen mit ausdrücklicher Freigabe aus dem früheren Repository lokal nach PostgreSQL übernommenen **historischen Bestand**; dessen Vollständigkeit ist nicht bestätigt.

## Start und Anmeldung

Voraussetzung ist Docker Desktop mit Compose. `.env.example` als `.env` kopieren und `DB_PASSWORD` durch ein eigenes starkes lokales Datenbankpasswort ersetzen. `.env` wird nicht versioniert. Dann im Projektordner:

```powershell
docker compose up -d --build --wait
docker compose ps
```

Die Oberfläche ist unter [http://localhost:8080](http://localhost:8080) erreichbar. Nur Nginx ist an `127.0.0.1:8080` gebunden; API und PostgreSQL haben keine Hostports. Das benannte Docker-Volume `dashboard_db` hält die Daten über Containerneustarts hinweg. `docker compose down` stoppt die Dienste ohne Löschung des Volumes.

Die SQL-Migration `platform/api/migrations/001_initial.sql` erzeugt diese reproduzierbaren lokalen Testidentitäten:

| Benutzername | Rolle | Zweck |
| --- | --- | --- |
| `portal.admin` | `admin` | Dashboard-Erstellung und Benutzerverwaltung |
| `bereich.verkehrstechnik` | `staff` | Fachansichten mit expliziten Modulfreigaben |
| `portal.lesend` | `viewer` | Begrenzter Lesezugang |
| `besprechungsraum` | `wallboard` | Nur gesondert zugelassene Wallboard-Inhalte |

Die SQL-Datei erzeugt absichtlich **kein allgemein bekanntes Standardpasswort**. Bei einer frischen Datenbank zuerst ein eigenes Admin-Passwort setzen:

```powershell
docker compose exec -it api python manage_users.py set-password portal.admin
```

Der Befehl fragt das Passwort interaktiv ab. Es muss 12–200 Zeichen lang sein; ein langer zufälliger Passwortmanager-Wert ist sinnvoll. `manage_users.py` berechnet einen individuellen, gesalzenen PBKDF2-HMAC-SHA256-Hash und führt `migrations/bootstrap_password.sql` mit gebundenen Parametern aus. Nur der Hash liegt in PostgreSQL. Passwörter werden **gehasht, nicht reversibel verschlüsselt**. Auch bestehende Sitzungen des Kontos werden beim Zurücksetzen gelöscht. Weitere Testkonten und Passwortänderungen sind nach der Anmeldung unter **Benutzerverwaltung** möglich. Für die eigenen Zugangsdaten gibt es **Mein Konto**.

Bei einem bereits vorhandenen Volume übernimmt Migration `002` die alten Testpasswort-Hashes auf die neuen Benutzernamen und deaktiviert die alten `demo.*`-Konten. Falls das frühere Admin-Passwort unbekannt ist, setzt der obige Befehl ein neues.

## Wiederhergestellte Ansichten

| Ansicht | Inhalt |
| --- | --- |
| Gesamtübersicht | Die zwölf früheren Mängelmelder-Kennzahlen, zunächst acht mit „Mehr Daten anzeigen“, und sichtbarer Quellenstatus. |
| Mängelmelder | Die früheren Kennzahlen, Zeitreihe, Statusverteilung, Kategorien, Wochentage sowie durchsuchbare, nach Status gefilterte und paginierte Meldungen. Kategorien lassen sich einzeln öffnen. |
| Fachbereiche | Die fünf früheren Bereichskarten; die Verkehrstechnik enthält wieder die fünf Themen Markierung/Beschilderung, umweltsensitives Verkehrsmanagement, Beleuchtung, Parkscheinautomaten und Lichtsignalanlagen mit Kennzahlen, Tabellen, Zeitreihen und schematischen Beispielkarten. |
| Stadtkarte | Fünf einzeln schaltbare synthetische Ebenen und 30 anklickbare Beispielmarker aus der früheren Referenz, mit Detailansicht, Zoom und Verschieben. Sie verwendet keine externen Kartenkacheln. |
| Besprechungsraum | Eigenständige, explizit freigegebene synthetische Wallboard-Ansicht. |
| Modulkatalog | Jedes freigegebene Modul ist einzeln zu öffnen; Inhalt, technische ID, Datentyp, Herkunft, Regel und Zeitpunkte sind sichtbar. |

Die früheren Dashboards bestehen aus einzelnen Modulen mit stabilen IDs. Die serverseitige API prüft beim Auflisten, Laden eines Dashboards und Laden eines Einzelmoduls jeweils die aktuelle Freigabe. **Nur die Rolle `admin` kann Dashboards erstellen**; die API lehnt den Versuch anderer Rollen mit HTTP 403 ab. Die Schaltfläche wird für andere Rollen nicht angezeigt. Eine Dashboarddefinition speichert Modulreferenzen, keine Kopien der Werte.

Der alte Mängelmelder-Bestand enthält 10.592 eindeutige Meldungen. Der frühere Abruf war inkrementell und dokumentiert drei fehlende Ortsangaben. Diese Zahlen sind daher **kein Beleg für einen vollständigen aktuellen Bestand**. Quellzeitpunkt und lokale Übernahmezeit werden getrennt angezeigt. Die alte automatische Aktualisierung und ein pauschaler CSV-Export sind nicht angeschlossen, weil dafür Quellzugang, Freigabe, Datenklassifikation und Exportberechtigungen zu klären sind. Die historischen Originaleinträge können über ihre bekannten Portal-Links einzeln geöffnet werden.

## Reproduzierbare Datenbank und Import

`platform/api/app.py` führt beim API-Start nummerierte SQL-Migrationen genau einmal in einer Transaktion aus. `001` enthält das Grundschema und die Identitäten, `002` das Schema für den Altbestand und die Kontoumstellung, `003` die früheren synthetischen Fach-/Kartenmodule und Dashboarddefinitionen, `004` die frühere Mängelmelder-Anordnung. `scripts/generate_legacy_catalog.py` erzeugt `003` aus den versionierten, synthetischen Dateien unter `platform/seed/`. Die Migrationen sind versioniert; bestehende Volumes werden nicht beim Start zurückgesetzt.

Der historische Mängelmelder-Datensatz selbst wird **nicht im neuen Quellbaum mitgeliefert**. Bei einem frischen Volume lässt sich der bereits im Git-Verlauf dieses Repositories vorhandene Stand lokal und ohne neuen Netzwerkabruf erneut importieren:

```powershell
@'
import subprocess
source = subprocess.check_output(['git', 'show', 'e683184380985550ff7ae1770593bfebd51a6210:maengelmelder_daten/maengel.json'])
subprocess.run(['docker', 'compose', 'exec', '-T', 'api', 'python', 'import_legacy.py'], input=source, check=True)
'@ | python -
```

Der Import validiert Format, Größe, IDs, Feldlängen, Datumswerte und erlaubte Original-Links vor dem Schreiben. Er ersetzt den lokalen Altbestand atomar, berechnet die alten Kennzahlen und die 17 Kategoriemodule und markiert die Daten als historisch. Er ruft keine externe Quelle ab. Der Befehl setzt voraus, dass der angegebene frühere Git-Commit mit dem Datensatz lokal verfügbar bleibt; ohne ihn bleibt die Mängelmelder-Ansicht leer, bis ein freigegebener lokaler Import vorliegt.

## Aufbau und Berechtigungen

- `compose.yaml`: Nginx, FastAPI und PostgreSQL mit Healthchecks.
- `platform/web/`: lokale Oberfläche ohne externe JavaScript-, CSS- oder Kartenanbieter.
- `platform/api/app.py`: Anmeldung, Sessions, CSRF, Modul-/Dashboardrechte, Karten-Bounding-Box, Meldungsfilter, Benutzerverwaltung und Auditereignisse.
- `platform/api/migrations/`: versioniertes SQL-Schema, Referenzkatalog und Passwort-Bootstrap.
- `platform/api/import_legacy.py`: validierter, lokaler Altbestandsimport.
- `test/platform_smoke.py`: API- und Rechteprüfung des gestarteten Stacks.

Die Rollen `admin`, `staff`, `viewer` und `wallboard`, ihre Freigaben und die Fachbeispiele sind **Prototypannahmen**, keine bestätigte städtische Berechtigungsmatrix. Auch ein Admin liest Module nur über explizite Grants. Das Wallboard erhält keine Mängelmelder-Einzelmeldungen. Meldungslisten sind serverseitig paginiert und die Karte fragt nur einen begrenzten Ausschnitt ab. Die Karte ist eine lokale schematische Darstellung, da für externe Kacheldienste keine Freigabe vorliegt.

## Prüfen und sichern

```powershell
python -m compileall -q platform/api
docker compose ps
python test/platform_smoke.py
```

Der Smoke-Test fragt das Admin-Passwort interaktiv ab oder liest es vorübergehend aus `DASHBOARD_TEST_ADMIN_PASSWORD`. Er setzt die Passwörter der drei weiteren **lokalen Testkonten** auf zufällige Werte zurück, prüft Anmeldung, Altansichten, Einzelmodule, 10.592 Meldungen, Kategorien, Karte, Rollen-/Dashboardgrenzen und CSRF. Er ist deshalb nur für die lokale Testumgebung gedacht. Zum Test einer leeren Datenbank ein separates Test-Volume oder eine separate Testdatenbank verwenden.

Ein Backup umfasst das PostgreSQL-Volume, nicht nur die Containerimages. Für einen lokalen logischen Export eignet sich `pg_dump -Fc`; die Wiederherstellung erfolgt in eine separate Datenbank mit `pg_restore`. Vor Produktivbetrieb müssen Backup/Restore, TLS, SSO, Monitoring, Datenklassifikation, Aufbewahrung, Quellrechte und städtische IT-Freigaben konkret festgelegt und geprüft werden.
