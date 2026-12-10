# Bestätigte Anforderungen und Arbeitsannahmen

Stand: 09.12.2026. Diese Datei hält die Aufträge aus diesem Chat fest. Für Sicherheit und Betrieb gilt weiterhin `AGENTS.md`; `Future_Changes.md` enthält den jüngsten Ausbauwunsch.

## Bestätigte Anforderungen

- Lokal mit Docker Compose, API und PostgreSQL betreiben; die Container starten. Der historische, zuvor im Repository vorhandene Mängelmelder-Bestand darf ausdrücklich **lokal** in PostgreSQL übernommen werden. Seine Vollständigkeit und Aktualität sind nicht bestätigt.
- Anmeldung funktioniert mit Datenbankkonten. Passwörter werden nur als gesalzene Hashes gespeichert. Die lokalen Startkonten sind einfach zu bedienen; die SQL-Initialisierung ist reproduzierbar.
- Die früheren Dashboards, Fachthemen, Mängelmelder-Auswertungen und Karte bleiben erhalten. Die Besprechungsraumansicht und die Wallboard-Rolle sind auf ausdrücklichen jüngeren Wunsch vollständig entfernt. Mängelmelder ist ein normales Modul bzw. Dashboard, kein besonderer Navigationspunkt.
- Moderne, ruhige Oberfläche mit gut lesbaren Zahlen und sinnvoll gruppierten Kennzahlen. Kein LU-Quadrat im Header. Keine wiederholten Prototyp-Texte. Herkunft, Datenqualität und Zeitpunkte sind in der Detailansicht eines Teilmoduls sichtbar, nicht auf jeder Dashboard-Karte.
- Module bestehen im Datenmodell und im Code aus Teilmodulen. Der Katalog zeigt Modulgruppen, die sich aufklappen lassen. Einzelne Werte sind separat aufrufbar. Dashboardbau kann eine ganze Modulgruppe oder einzelne Teilmodule verwenden. Fachansicht-Stand und Dashboarddefinitionen sind keine Katalogmodule.
- Modul- und Teilmoduldefinitionen liegen als Code vor; die Datenbank hält Werte, Herkunftszeitpunkte, Rechte und Dashboard-Zuordnungen. Spätere Excel-, Software- und API-Quellen benötigen jeweils validierende Adapter für stabile Teilmodul-IDs. Historische SQL-Migrationen bleiben unveränderlich.
- Jedes Modul liegt in einer eigenen Code-Datei. Jedes Teilmodul hat eine eigene Quellenkennung; mehrere Teilmodule dürfen dieselbe Quelle nutzen. Ein validierter Quellenstand kann mehrere Teilmodulwerte gemeinsam und atomar aktualisieren.
- Jede aktive Quelle hat einen zentralen, lesbaren Quellensteckbrief. Die Teilmodul-Detailansicht zeigt Herkunft und Importart neben Quell- und Synchronisationszeitpunkt.
- Der Mängelmelder kann bei zulässigem Zugriff begrenzt aus der öffentlichen Liste aktualisiert werden. PostgreSQL hält den dauerhaften Bestand; Dashboard-Aufrufe lesen nur daraus und benötigen keine Gesamt-JSON. Synthetische Referenzen liegen in einem eigenen Ordner und lassen sich per Datenmodus ausblenden.
- Der Webcrawler ist standardmäßig deaktiviert. Eine eigene, nur lokal zu setzende Umgebungsvariable kann die `robots.txt`-Prüfung ausdrücklich überspringen; das ändert nichts an der Prüfung von Zugriffsbedingungen und Datenrechten vor einem regulären Betrieb.
- Admin sieht im Mängelmelder-Dashboard den Refresh-Knopf samt Freigabe- oder Laufstatus. Ein zulässiger Abruf läuft im Hintergrund; Nichtadmins können ihn nicht starten.
- Die Mängelmelder-Automatik wird per `.env` ein- oder ausgeschaltet und ihr Intervall in Minuten konfiguriert (Standard: aus, 30 Minuten). Manuelle und automatische Läufe verwenden denselben begrenzten DB-Import und verhindern Überlappungen.
- Suche für Modulkatalog und Dashboardbau; skalierbare Auswahllisten statt großer Checkboxfelder.
- Die linke Navigation heißt **Übersicht** statt Dashboards; dort erscheinen Abteilungen/Gruppen. Admin kann Abteilungen anlegen. Eine Abteilung enthält Dashboards; ein Dashboard zeigt seine gewählten Module/Teilmodule.
- Jede Ansicht hat einen direkt aufrufbaren Browserpfad. Jedes Teilmodul ist im Dashboard auch bei Auswahl des ganzen Moduls ein eigenständiges Rasterfeld. Felder lassen sich verschieben und per Ziehgriff in Breite und Höhe verändern. Layoutänderungen werden je Nutzer und Teilmodul gespeichert.
- Admin hat uneingeschränkten fachlichen Lese- und Verwaltungszugriff, kann Nutzer anlegen, ändern und löschen, Abteilungen und Dashboards verwalten sowie Rechte vergeben. Das eigene letzte Admin-Konto wird vor unbeabsichtigter Sperrung geschützt.
- Nichtadministrative Rollen: Oberbürgermeister, Bereichsleitung, Abteilungsleitung und Mitarbeiter. Verwaltungsfähigkeiten wie Dashboardlayout und Umbenennen sind pro Rolle konfigurierbar; Benutzer-/Rechteverwaltung bleibt Admin vorbehalten. Modul-/Teilmodulzugriff kann rollenbezogen und einzelnen Nutzern explizit vergeben werden. Dashboard-Sichtbarkeit ist separat festlegbar.
- Vor Übergabe lokale Datenbank zurücksetzen, SQL-Stand neu aufbauen, freigegebenen historischen Mängelmelder-Bestand wieder lokal importieren und Fehler-/Rechteprüfungen durchführen.
- README erklärt Betrieb und benötigte Software auch für einen Firmenrechner ohne lokale Installationsrechte.

## Präzisierungen für die Umsetzung

- Die Rollen bilden eine Hierarchie für **voreingestellte Bedienfähigkeiten**. Datenfreigaben vererben sich aus Datenschutzgründen nicht automatisch zwischen Rollen; Admin legt sie explizit fest.
- Bestehende Fachbezeichnungen, Kartenmarker und Dashboards sind synthetische Referenzen. Sie werden nicht als bestätigte städtische Daten oder Zuständigkeiten dargestellt.
- Alle Kartenansichten nutzen OpenStreetMap als Hintergrund. Georeferenzierte synthetische Marker bleiben als Beispiele gekennzeichnet; Fachbeispiele ohne Geokoordinaten werden nicht als reale Kartenpositionen ausgegeben. Attribution und externe Kachelanfragen sind transparent dokumentiert.
- Die spätere Entscheidung, den Besprechungsraum vollständig zu entfernen, ersetzt die frühere Vorgabe zu dessen Direktpfad.
- Der lokale Reset betrifft nur das Docker-Volume dieses Projekts. Keine Produktionsdatenbank oder externe Quelle wird verändert.
