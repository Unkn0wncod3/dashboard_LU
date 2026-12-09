# Dashboard Ludwigshafen · lokaler Plattformprototyp

Dieser Stand setzt einen **synthetischen, lokal begrenzten Prototyp** nach
[`README_ZIELPLATTFORM.md`](README_ZIELPLATTFORM.md) um. Er stellt keine
freigegebene städtische Produktivumgebung dar. Fachquellen, echte Rollen, SSO,
Kartenbasis, Wallboard-Inhalte und Netzbetrieb bleiben fachlich und technisch
zu bestätigen.

## Lokal starten

Voraussetzung ist Docker Desktop mit Compose. `.env` enthält lokale, zufällig
erzeugte Testpasswörter und wird nicht versioniert. Falls die Datei fehlt,
`.env.example` kopieren und alle Platzhalter durch eigene starke Werte
ersetzen. Danach:

```powershell
docker compose up -d --build
docker compose ps
```

Die Oberfläche läuft unter [http://localhost:8080](http://localhost:8080).
Nur der Webport ist an `127.0.0.1` gebunden. Datenbank und API veröffentlichen
keine Hostports. Die synthetische Datenbank liegt im persistenten Docker-Volume
`dashboard_db`.

Testkonten: `demo.admin`, `demo.fach`, `demo.lesen`, `demo.wallboard`.
Die lokalen Passwörter stehen in `.local/credentials.txt`, falls die Umgebung
hier eingerichtet wurde. Andernfalls entsprechen sie den Werten in `.env`.
Das Wallboard-Konto kann ausschließlich die gesondert zugelassene Wallboard-
Ansicht laden. `demo.lesen` hat eine individuelle Einzelwertfreigabe.

Stoppen ohne Datenverlust:

```powershell
docker compose down
```

## Aufbau

- `platform/api/app.py`: Anmeldung, serverseitige Modulrechte, Dashboard-API,
  begrenzte Kartenabfragen, eingeschränkte Delegation und Auditereignisse.
- `platform/api/migrations/001_initial.sql`: versioniertes Grundschema und
  persistente Modul-, Rechte-, Sitzungs- und Dashboardtabellen.
- `platform/web/`: statische, lokale Oberfläche ohne externe Assets.
- `platform/nginx.conf`: Webserver und API-Proxy mit Sicherheitsheadern.
- `compose.yaml`: Web, API und PostgreSQL mit Healthchecks.

Neue atomare Werte benötigen eine eindeutige Modul-ID, fachliche Definition,
Einheit, Verantwortlichkeit, Quelle, erlaubte Ansichten, Klassifikation und
explizite Freigaben. Beispielwerte entstehen derzeit nur beim ersten Start aus
dem synthetischen Seed. Es läuft **kein externer Import, Crawl oder Polling**.
Die alte Mängelmelder-Anbindung ist bewusst nicht angeschlossen.

## Sicherheit und Grenzen

Die Testrollen `admin`, `staff`, `viewer` und `wallboard` sind keine bestätigte
städtische Rollenstruktur. Der lokale Login dient nur dem Prototyp; für den
internen Dauerbetrieb sind SSO, TLS, Schutzbedarfsprüfung, Genehmigungsprozess,
Monitoring, Backupplan und Freigabe durch die IT erforderlich. Ein technischer
Administrator erhält im Schema keine Datenrechte automatisch. Delegation setzt
eine eigene explizite Leseberechtigung mit Delegationsrecht sowie denselben
Geltungsbereich voraus. Dashboarddefinitionen speichern nur Modulreferenzen;
beim Laden werden Rechte erneut geprüft. Es gibt keine Exportschnittstelle und
keinen Uploadpfad. Die Karte nutzt eine schematische lokale Fläche statt
externer Kartendienste.

`source_at` und `synced_at` bezeichnen Datenstand und letzte erfolgreiche
Übernahme des synthetischen Seeds. Nach einem Tag werden Werte als veraltet
ausgegeben. Ein Seitenaufruf aktualisiert diese Zeitpunkte nicht.

## Prüfung und Datenübernahme

```powershell
python -m compileall -q platform/api
python test/platform_smoke.py
docker compose ps
```

`test/platform_smoke.py` erwartet den gestarteten lokalen Stack und liest die
Testkennwörter aus `.env`, ohne sie auszugeben. Der Test legt einmalig ein
synthetisches Dashboard an und prüft es bei weiteren Läufen nach Neustart.
Ein lokaler Backup/Restore-Test mit `pg_dump -Fc` und `pg_restore` in die
separate Datenbank `dashboard_restore_check` wurde durchgeführt: vier Module,
vier Dashboards und eine Schemaversion waren nach der Wiederherstellung
vorhanden. Vor einem Umzug muss dieses Verfahren mit dem vorgesehenen
Zielrechner und den tatsächlichen Betriebsregeln erneut geprüft werden.
Ein Containerimage enthält keine Volume-Daten.

## Noch offene Entscheidungen

Echte Quellen und Objektidentitäten, Fachdefinitionen, Berechtigungs- und
Delegationsmatrix, Wallboard-Freigaben, Datenschutz, Karteninfrastruktur,
SSO, TLS, produktiver Host, Migrationen und Backupbetrieb müssen mit den
zuständigen Stellen festgelegt werden. Die hier gewählte Technik ist ein
prüfbarer Implementierungsvorschlag, keine städtische Freigabe.
