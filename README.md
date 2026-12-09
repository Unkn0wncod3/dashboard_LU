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
| `admin` | `admin` | Dashboard-Erstellung und Benutzerverwaltung |
| `staff` | `staff` | Fachansichten mit expliziten Modulfreigaben |
| `viewer` | `viewer` | Begrenzter Lesezugang |
| `wallboard` | `wallboard` | Nur gesondert zugelassene Wallboard-Inhalte |

Migration `005_role_accounts.sql` benennt die vier vorhandenen Testkonten nach ihren Rollen um und setzt ein gemeinsames, einfach eintippbares **lokales Startpasswort**. Der Klartext steht nicht im Repository; die vier gesalzenen Passwort-Hashes liegen in PostgreSQL. Die Zugangsdaten sind für diesen auf `127.0.0.1` begrenzten Testbetrieb gedacht und müssen vor jeder weitergehenden Nutzung geändert werden. Das Startpasswort wird bei der Übergabe mitgeteilt. Ein eigenes Admin-Passwort setzen:

```powershell
docker compose exec -it api python manage_users.py set-password admin
```

Der Befehl fragt das Passwort interaktiv ab. Es muss 12–200 Zeichen lang sein; ein langer zufälliger Passwortmanager-Wert ist sinnvoll. `manage_users.py` berechnet einen individuellen, gesalzenen PBKDF2-HMAC-SHA256-Hash und führt `migrations/bootstrap_password.sql` mit gebundenen Parametern aus. Nur der Hash liegt in PostgreSQL. Passwörter werden **gehasht, nicht reversibel verschlüsselt**. Auch bestehende Sitzungen des Kontos werden beim Zurücksetzen gelöscht. Weitere Testkonten und Passwortänderungen sind nach der Anmeldung unter **Benutzerverwaltung** möglich. Für die eigenen Zugangsdaten gibt es **Mein Konto**.

Bei einem bereits vorhandenen Volume übernimmt Migration `002` die alten Testkonten und deaktiviert `demo.*`. Migration `005` stellt dann die vier Rollennamen und ihre lokalen Startpasswörter her.

## Wiederhergestellte Ansichten

| Ansicht | Inhalt |
| --- | --- |
| Dashboards | Die vorhandenen Fachbereiche und der Mängelmelder als gleichwertige Einträge. |
| Mängelmelder | Die früheren zwölf Kennzahlen, Zeitreihe, Statusverteilung, Kategorien, Wochentage sowie durchsuchbare, nach Status gefilterte und paginierte Meldungen. Kategorien lassen sich einzeln öffnen. |
| Fachbereiche | Die fünf früheren Bereichskarten; die Verkehrstechnik enthält wieder die fünf Themen Markierung/Beschilderung, umweltsensitives Verkehrsmanagement, Beleuchtung, Parkscheinautomaten und Lichtsignalanlagen mit Kennzahlen, Tabellen, Zeitreihen und schematischen Beispielkarten. |
| Stadtkarte | Fünf einzeln schaltbare synthetische Ebenen und 30 anklickbare Beispielmarker aus der früheren Referenz, mit Detailansicht, Zoom und Verschieben. Sie verwendet keine externen Kartenkacheln. |
| Besprechungsraum | Eigenständige, explizit freigegebene synthetische Wallboard-Ansicht. |
| Modulkatalog | Jedes freigegebene Modul ist einzeln zu öffnen; Inhalt, technische ID, Datentyp, Herkunft, Regel und Zeitpunkte sind sichtbar. |

Die früheren Dashboards bestehen aus einzelnen Modulen mit stabilen IDs. Die serverseitige API prüft beim Auflisten, Laden eines Dashboards und Laden eines Einzelmoduls jeweils die aktuelle Rollenfreigabe. **Nur `admin` kann Dashboards erstellen**. Neu erstellte Dashboards erscheinen in derselben Auswahl. Der Admin kann bei der Erstellung und später in jedem Dashboard festlegen, welche Rollen es sehen dürfen. Für `staff`, `viewer` und `wallboard` sind Modulrechte und Dashboard-Sichtbarkeit zusätzlich unter **Berechtigungen** einzeln einstellbar. Ein sichtbares Dashboard zeigt einer Rolle nur ihre freigegebenen Module. Admin sieht und verwaltet alle Module und Dashboards.

Der alte Mängelmelder-Bestand enthält 10.592 eindeutige Meldungen. Der frühere Abruf war inkrementell und dokumentiert drei fehlende Ortsangaben. Diese Zahlen sind daher **kein Beleg für einen vollständigen aktuellen Bestand**. Quellzeitpunkt und lokale Übernahmezeit werden getrennt angezeigt. Die alte automatische Aktualisierung und ein pauschaler CSV-Export sind nicht angeschlossen, weil dafür Quellzugang, Freigabe, Datenklassifikation und Exportberechtigungen zu klären sind. Die historischen Originaleinträge können über ihre bekannten Portal-Links einzeln geöffnet werden.

## Reproduzierbare Datenbank und Import

`platform/api/app.py` führt beim API-Start nummerierte SQL-Migrationen genau einmal in einer Transaktion aus. `001` enthält das Grundschema und die ersten Identitäten, `002` das Schema für den Altbestand und die frühere Kontoumstellung, `003` die synthetischen Fach-/Kartenmodule und Dashboarddefinitionen, `004` die Mängelmelder-Anordnung, `005` die Rollenkonten samt Passwort-Hashes, `006` die Rollen- und Dashboardrechte und `007` die vollständigen Mängelmelder-Module. `scripts/generate_legacy_catalog.py` erzeugt `003` aus den versionierten, synthetischen Dateien unter `platform/seed/`. Die Migrationen sind versioniert; bestehende Volumes werden nicht beim Start zurückgesetzt.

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

Die Rollen `admin`, `staff`, `viewer` und `wallboard`, ihre Freigaben und die Fachbeispiele sind **Prototypannahmen**, keine bestätigte städtische Berechtigungsmatrix. Admin hat vollständigen Zugriff und kann Nutzer anlegen, Rollen ändern, Passwörter zurücksetzen und Nutzer löschen. Beim Löschen werden Sitzungen und alte Einzelgrants entfernt; vom Nutzer erstellte Dashboards gehen an den löschenden Admin über. Das eigene Admin-Konto kann nicht gelöscht oder herabgestuft werden. Das Wallboard sieht nur explizit für diese Ansicht geeignete Module. Meldungslisten sind serverseitig paginiert und die Karte fragt nur einen begrenzten Ausschnitt ab. Die Karte ist eine lokale schematische Darstellung, da für externe Kacheldienste keine Freigabe vorliegt. Datenstatus, Herkunft und Zeitpunkte erscheinen in der Einzelansicht eines Moduls statt auf jeder Dashboard-Karte.

## Prüfen und sichern

```powershell
python -m compileall -q platform/api
docker compose ps
python test/platform_smoke.py
```

Der Smoke-Test fragt das gemeinsame lokale Startpasswort interaktiv ab oder liest es vorübergehend aus `DASHBOARD_TEST_ADMIN_PASSWORD`. Er prüft Anmeldung, Altansichten, Einzelmodule, 10.592 Meldungen, Kategorien, Karte, Rollen-/Dashboardgrenzen und CSRF. Zum Test einer leeren Datenbank ein separates Test-Volume oder eine separate Testdatenbank verwenden.

Ein Backup umfasst das PostgreSQL-Volume, nicht nur die Containerimages. Für einen lokalen logischen Export eignet sich `pg_dump -Fc`; die Wiederherstellung erfolgt in eine separate Datenbank mit `pg_restore`. Vor Produktivbetrieb müssen Backup/Restore, TLS, SSO, Monitoring, Datenklassifikation, Aufbewahrung, Quellrechte und städtische IT-Freigaben konkret festgelegt und geprüft werden.
