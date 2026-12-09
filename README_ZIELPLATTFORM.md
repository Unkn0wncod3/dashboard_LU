# Zielplattform: modulares internes Dashboard der Stadtverwaltung Ludwigshafen

> **Status: Zielbild und Planungsgrundlage, keine Beschreibung einer bereits fertigen oder freigegebenen Anwendung.** Diese Datei beschreibt die geplante Weiterentwicklung des vorhandenen Proof of Concept zu einer neuen, zentralen Dashboard-Plattform. Vor jeder Umsetzung gelten `AGENTS.md`, der dokumentierte Projektkontext, bestätigte fachliche Anforderungen und die Vorgaben der städtischen IT. Datenquellen, Rollen, Organisationseinheiten, Freigaben und der konkrete Technologiestack sind in weiten Teilen noch verbindlich festzulegen.

## 1. Ziel und Nutzerkreis

Für die Stadtverwaltung Ludwigshafen am Rhein soll eine moderne, sichere und dauerhaft erweiterbare Dashboard-Plattform entstehen. Sie richtet sich ausschließlich an angemeldete und berechtigte interne Benutzerinnen und Benutzer; ein anonymer öffentlicher Zugriff ist nicht vorgesehen.

Die Plattform soll Informationen aus freigegebenen Fachverfahren, APIs, Webseiten sowie Excel- und CSV-Dateien in einer gemeinsamen Oberfläche bereitstellen. Sie soll nicht lediglich vorhandene Oberflächen nebeneinander anzeigen. Daten zum selben realen Objekt oder Sachverhalt sollen nach fachlich bestätigten Regeln zusammengeführt werden können, ohne Herkunft, Aktualität, Konflikte oder Berechtigungsgrenzen zu verlieren.

Der vorhandene Proof of Concept und seine fachlichen Erkenntnisse sollen als Ausgangspunkt dienen. Die Zielplattform wird jedoch als modular aufgebaute, datenbankgestützte Anwendung neu strukturiert. Bestehende Funktionen werden nur übernommen, wenn sie fachlich weiterhin benötigt werden, sicher in die neue Architektur passen und mit synthetischen oder ausdrücklich freigegebenen Daten geprüft wurden.

**Betriebsziel in zwei Stufen:** Zunächst läuft die gesamte Plattform lokal auf dem Rechner des Projektverantwortlichen. Später soll dieselbe containerisierte Anwendung dauerhaft auf einem dafür vorgesehenen Rechner im internen Netz laufen und für berechtigte Personen dort jederzeit erreichbar sein. Dieser Wechsel soll durch Konfiguration und ein dokumentiertes Übernahmeverfahren möglich sein, ohne die Anwendung neu entwickeln zu müssen. Ein öffentlich erreichbarer Internetdienst ist nicht vorgesehen.

Das System soll nach Möglichkeit ausschließlich etablierte, quelloffene und ohne nutzerabhängige Lizenzkosten einsetzbare Komponenten verwenden. „Kostenlos“ bezieht sich dabei auf Softwarelizenzen; Betrieb, Infrastruktur, Wartung, Schulung, Support und Weiterentwicklung verursachen weiterhin Aufwand. Jede Komponente muss zusätzlich auf Lizenzkompatibilität, Wartungszustand, IT-Sicherheit und Eignung für den städtischen Betrieb geprüft werden.

## 2. Leitbild: Dashboards aus kleinsten wiederverwendbaren Modulen

Die Zielplattform folgt dem Grundsatz **„Konfiguration und Komposition statt fest programmierter Dashboards“**. Eine Dashboard-Seite soll im Wesentlichen aus einer gespeicherten Zusammenstellung freigegebener Module bestehen. Berechtigte Personen wählen die benötigten Bausteine aus einem zentralen Modulkatalog aus, ordnen sie an und konfigurieren nur die dafür freigegebenen Optionen.

Die Module werden so klein wie fachlich sinnvoll geschnitten. **Jeder eigenständig angezeigte Wert erhält einen eigenen atomaren Datenbaustein mit stabiler ID und eigener Berechtigungsprüfung.** Dadurch kann beispielsweise die Anzahl von Lichtsignalanlagen unabhängig von Störungszahlen, Wartungsinformationen oder einzelnen Anlagenstandorten freigegeben werden.

Die fachliche Hierarchie kann beispielsweise so aussehen:

```text
Modulkatalog
└── Fachmodul „Lichtsignalanlagen“
    ├── Unterbereich „Bestand“
    │   ├── Einzelwert „Anzahl Lichtsignalanlagen“
    │   └── Einzelwert „Anzahl außer Betrieb“
    ├── Unterbereich „Störungen“
    │   ├── Einzelwert „Offene Störungen“
    │   └── Einzelwert „Durchschnittliche Störungsdauer“
    └── Unterbereich „Karte“
        └── Kartenlayer „Standorte Lichtsignalanlagen“
```

Dieses Beispiel beschreibt nur die gewünschte Struktur. Es ist kein Beleg dafür, dass entsprechende Daten bereits vorhanden, anschließbar oder zur Anzeige freigegeben sind.

### 2.1 Modularten

Die Plattform unterscheidet mindestens:

- **atomare Datenmodule:** genau ein fachlich definierter Wert oder Status, beispielsweise eine Anzahl, Quote, Dauer oder ein Zeitstempel;
- **Visualisierungsmodule:** Darstellung eines oder mehrerer ausdrücklich freigegebener Datenmodule, beispielsweise als Kennzahl, ECharts-Diagramm, Tabelle oder Statusanzeige;
- **Kartenmodule:** freigegebene MapLibre-Layer, Objektmarker, räumliche Aggregate oder Detailinformationen;
- **Kompositionsmodule:** fachlich zusammengehörige Gruppe kleiner Module, ohne deren Einzelberechtigungen aufzuheben;
- **Systemmodule:** beispielsweise Quellenstatus, letzte erfolgreiche Synchronisation oder Datenqualitätswarnungen;
- **Dashboarddefinitionen:** gespeicherte Anordnung von Modulreferenzen, Größen, Positionen, Filtern und Anzeigeoptionen.

Ein zusammengesetztes Modul darf niemals Rechte auf darunterliegende Werte erweitern. Kann eine Person nur einen Teil der enthaltenen Werte sehen, liefert das Backend ausschließlich diesen Teil oder lehnt die Komposition ab. Es entstehen keine Ersatzwerte, aus denen gesperrte Informationen abgeleitet werden können.

### 2.2 Vertrag eines atomaren Moduls

Jedes atomare Datenmodul besitzt mindestens:

- eine unveränderliche technische ID und einen verständlichen Titel;
- fachliche Beschreibung, Einheit, Datentyp und zulässige Werte;
- verantwortliche Stelle und fachlichen Geltungsbereich;
- Quelle, Quellzeitpunkt, letzte erfolgreiche Synchronisation und Aktualitätsstatus;
- Aggregations-, Filter- und Transformationsregeln;
- Datenklassifikation und Berechtigungsanforderungen;
- erlaubte Zielansichten, beispielsweise Fachansicht oder gesondert freigegebenes Wallboard;
- Version und nachvollziehbare Änderungshistorie;
- einen definierten Lade-, Leer-, Fehler- und Veraltungszustand.

Die Moduldefinition beschreibt, **was** ein Wert fachlich bedeutet. Die Visualisierung beschreibt, **wie** er dargestellt wird. Datenbeschaffung, Berechtigungsprüfung und Darstellung bleiben getrennt, damit ein Wert sicher in mehreren Ansichten wiederverwendet werden kann.

## 3. Zentrale Ansichten

Die vier Kernansichten bleiben gleichberechtigt:

1. **Gesamtübersicht:** Abteilungsübergreifende Kennzahlen, Zustände, Trends und Ereignisse mit Drill-down. Die Auswahl erfolgt aus dem Modulkatalog und zeigt nur die für die jeweilige Person freigegebenen Inhalte.
2. **Fachbereichs- und Quellansichten:** Konfigurierbare Dashboards für Organisationseinheiten, Fachthemen oder Quellen mit Filtern, Tabellen, Diagrammen und Detailinformationen.
3. **Interaktive Stadtkarte:** Berechtigungsgesteuerte Kartenlayer und anklickbare Objekte. Kartenbasis, Geodienste und Fachdaten benötigen jeweils eine bestätigte Freigabe.
4. **Wallboard/Besprechungsraum:** Für große 16:9-Bildschirme optimierte, aus Entfernung lesbare Ansicht. Sie darf nur Module und Daten verwenden, die ausdrücklich für einen gemeinschaftlich sichtbaren Raum freigegeben wurden.

Der Mängelmelder kann als eigenständiger Fachbereich erhalten und später über einen kontrollierten Adapter in die Zielplattform eingebunden werden. Der derzeitige Proof of Concept ist keine bestätigte Produktivanbindung. Ein regelmäßiger Abruf, die erlaubten Datenfelder, der Aktualisierungstakt und die weitere Speicherung müssen vorab freigegeben werden.

## 4. Rollen- und Berechtigungssystem (RBAC)

Die Plattform benötigt ein serverseitig durchgesetztes, hierarchisches Rollen- und Berechtigungssystem. Die tatsächliche Organisations- und Rollenstruktur wird mit den zuständigen Stellen abgestimmt. Bezeichnungen wie Administrator oder Oberbürgermeister beschreiben zunächst nur gewünschte Ebenen und dürfen nicht ohne Bestätigung als endgültige städtische Rollen fest eingebaut werden.

### 4.1 Grundmodell

Berechtigungen können grundsätzlich vergeben werden an:

- Rollen;
- Organisationseinheiten oder berechtigte Gruppen;
- einzelne Benutzerinnen und Benutzer;
- technische Konten mit eng begrenztem Zweck;
- gesonderte Wallboard-Identitäten oder Wallboard-Profile.

Die kleinste berechtigbare Ressource ist ein atomarer Datenwert beziehungsweise das zugehörige atomare Modul. Zusätzlich können Rechte für Fachmodule, Dashboarddefinitionen, Datenquellen, Kartenlayer, Exporte, Filterdimensionen und Verwaltungsfunktionen vergeben werden. Vererbte Rechte reduzieren den Pflegeaufwand; gezielte Einzelzuweisungen oder Einschränkungen ermöglichen begründete Sonderfälle.

### 4.2 Hierarchie und delegierte Verwaltung

Die Rollenverwaltung soll hierarchisch und einfach bedienbar sein. Eine übergeordnete Verwaltungsrolle darf Rollen, Benutzer und Freigaben innerhalb ihres ausdrücklich zugewiesenen Zuständigkeitsbereichs verwalten. Sie darf dabei weder den eigenen Verwaltungsbereich erweitern noch Rechte vergeben, die sie nicht delegieren darf.

Eine mögliche, noch fachlich zu bestätigende Hierarchie ist:

```text
Systemadministration
└── Verwaltungsleitung, beispielsweise Oberbürgermeisterebene
    └── Dezernatsleitung
        └── Bereichsleitung
            └── Abteilungsleitung
                └── Fachrolle / Mitarbeitende
```

Wichtig ist die Trennung zweier Arten von Befugnissen:

- **Verwaltungsrechte:** Benutzer, Rollen, Dashboardkonfigurationen oder Freigaben innerhalb eines definierten Bereichs pflegen;
- **Datensichtrechte:** konkrete fachliche Werte, Datensätze, Kartenlayer oder Exporte lesen.

Ein technischer Administrator erhält daher nicht automatisch Zugriff auf alle fachlichen Inhalte. Ebenso darf eine hohe organisatorische Position nur die Daten sehen oder weiterdelegieren, die ihr nach bestätigtem Berechtigungskonzept zugeordnet wurden. Die genaue Wirkung von Vererbung, ausdrücklichen Erlaubnissen und Einschränkungen muss vor der Implementierung eindeutig festgelegt und mit negativen Zugriffstests abgesichert werden.

### 4.3 Berechtigungsprüfung und Nachvollziehbarkeit

- Jede API-Antwort wird serverseitig gegen Identität, Rolle, Geltungsbereich, Ressource und Aktion geprüft.
- Frontend-Ausblendungen dienen nur der Bedienbarkeit und ersetzen keine Zugriffskontrolle.
- Direktaufrufe, geänderte URLs, Dashboardkonfigurationen, Filter, Kartenabfragen, Exporte und Detailansichten unterliegen denselben Regeln.
- Änderungen an Rollen, Benutzerzuordnungen, Modulfreigaben und delegierten Rechten werden manipulationsgeschützt und datensparsam protokolliert.
- Berechtigungsänderungen sollen nach einem klaren Freigabeprozess wirksam werden und bei Bedarf zeitlich begrenzt werden können.
- Tests müssen sowohl erlaubte Zugriffe als auch verweigerte Zugriffe, Vererbung, Einzelzuweisungen und Delegationsgrenzen abdecken.

Eine spätere Anbindung an ein städtisch freigegebenes SSO, Active Directory, LDAP oder einen OIDC-Anbieter ist zu prüfen. Für frühe lokale Prototypen sind ausschließlich klar gekennzeichnete Testkonten und synthetische Daten zulässig.

## 5. Zentrale Datenhaltung

Alle für den Betrieb benötigten Anwendungsdaten sollen nachvollziehbar und persistent in einer zentralen Datenbank gespeichert werden. Dazu gehören – soweit fachlich und datenschutzrechtlich zulässig – insbesondere:

- validierte und normalisierte Fachdaten sowie erforderliche Herkunftsmetadaten;
- Quellzeitpunkte, Synchronisationsläufe, Datenqualitäts- und Fehlerstatus;
- Modul-, Visualisierungs- und Dashboarddefinitionen;
- Benutzerreferenzen, Rollen, Gruppen und Berechtigungszuweisungen;
- Organisations- und Delegationsstrukturen;
- freigegebene Konfigurationen, Versionen und relevante Auditereignisse.

Rohdaten werden nur gespeichert, wenn dies für Nachvollziehbarkeit, Fehleranalyse oder erneute Verarbeitung erforderlich und zulässig ist. Secrets gehören nicht in Fachtabellen oder Quellcode, sondern in eine freigegebene Secret-Verwaltung. Besonders sensible Inhalte, personenbezogene Daten, Speicherfristen, Löschregeln und Auditdaten benötigen eine bestätigte Schutzbedarfs- und Datenschutzbewertung.

PostgreSQL mit PostGIS ist für strukturierte Daten und Geodaten eine naheliegende Open-Source-Option, aber bis zur Abstimmung mit der städtischen IT keine endgültige Festlegung.

### 5.1 Kompakter Betrieb mit Docker

Frontend, Backend, Datenbank und erforderliche Hintergrundverarbeitung sollen als kleine, klar getrennte Container über eine gemeinsame Docker-Compose-Konfiguration betrieben werden. Auf dem Zielrechner sollen dafür möglichst nur Docker mit Compose-Unterstützung, die bereitgestellten Images und die freigegebene Konfiguration nötig sein; Entwicklungswerkzeuge und Laufzeitpakete werden nicht einzeln auf dem Host installiert. Zusätzliche Container werden nur vorgesehen, wenn eine konkrete Funktion sie benötigt.

In der ersten Stufe ist der Zugriff auf den lokalen Rechner begrenzt, beispielsweise über `localhost`. In der zweiten Stufe läuft derselbe Stack dauerhaft auf einem vorgesehenen internen Rechner. Dann wird nur der notwendige Web-Zugang über einen freigegebenen Hostnamen und eine abgesicherte Verbindung im internen Netz bereitgestellt; Datenbank und interne Dienste bleiben im Docker-Netz ohne direkte Freigabe für Benutzergeräte. Der Rechner und Docker-Dienst müssen für den Dauerbetrieb laufen und nach einem Neustart kontrolliert wieder hochfahren.

Die Datenbank läuft als eigener Container mit persistentem Speicher. Docker-Volumes oder ausdrücklich konfigurierte Host-Verzeichnisse erhalten die Daten über Neustarts und Container-Updates hinweg. Für den Umzug vom lokalen Rechner auf den Dauerbetriebsrechner ist ein geprüftes Verfahren für Datenbank-Backup, Wiederherstellung, Konfigurationsübernahme und Schema-Migration erforderlich. Das Kopieren eines Containers oder Images allein überträgt keine gespeicherten Daten.

Für einen späteren Betrieb sind mindestens zu klären:

- getrennte Konfigurationen für Entwicklung, Test und Produktion;
- internes Netzwerk ohne standardmäßig veröffentlichten Datenbankport;
- Non-Root-Ausführung, gepinnte Images, Healthchecks und Ressourcenlimits;
- Schemaänderungen über kontrollierte, versionierte Migrationen;
- verschlüsselte Verbindungen und sichere Secret-Bereitstellung;
- regelmäßige Backups, Aufbewahrung, Wiederherstellungstests und Notfallverfahren;
- Monitoring, Patch- und Updateverfahren sowie definierte Verantwortlichkeiten.

Die kompakte Docker-Installation einschließlich Datenbank ist das gewünschte Zielmodell für beide Stufen. Die konkrete Freigabe des dauerhaft laufenden Rechners, seines Netzwerkzugangs und der Datenbankbetriebsform erfolgt mit der städtischen IT. Docker Compose ist keine automatische Produktionsfreigabe.

## 6. Vorgesehene Systemarchitektur

```text
Fachverfahren / freigegebene APIs / Webseiten / Excel- und CSV-Dateien / Geodienste
                                  ↓
                         Quellspezifische Adapter
                                  ↓
           Validierung → Normalisierung → Identitätszuordnung
                                  ↓
     Zentrale Datenbank + Provenienz + Aktualitäts- und Qualitätsstatus
                                  ↓
       Backend-API + Aggregationen + serverseitige Berechtigungsprüfung
                                  ↓
              Atomare Module und wiederverwendbare Visualisierungen
                                  ↓
        Gesamtübersicht | Fachansichten | Stadtkarte | Wallboard
```

Jede externe Quelle erhält einen eigenen Adapter mit klar definiertem Vertrag, Größen- und Zeitlimits, Fehlerbehandlung und Tests. Teure Importe und Aggregationen laufen im Hintergrund und nicht innerhalb normaler UI-Anfragen. Der Ausfall einer Quelle darf andere Module nicht blockieren. Ein letzter gültiger Datenstand darf nur mit sichtbarer Kennzeichnung als möglicherweise veraltet angezeigt werden.

Das Backend ist die einzige vertrauenswürdige Schnittstelle für das Frontend. Es liefert nur die Datenfelder, Aggregate und Metadaten, die für das angeforderte und freigegebene Modul notwendig sind. Berechtigungen werden bereits vor Abfrage beziehungsweise Aggregation berücksichtigt, damit keine gesperrten Werte über Summen, Filteroptionen, Fehlermeldungen oder Antwortgrößen offengelegt werden.

### 6.1 Modularer, verständlicher und effizienter Code

Die fachlich kleinen Module des Katalogs sollen sich auch in einer klar gegliederten Codebasis wiederfinden. Quelladapter, Datenmodell, Berechtigungsprüfung, Moduldefinitionen, API und Darstellung erhalten eindeutige Zuständigkeiten und beschriebene Schnittstellen. Eine neue Kennzahl oder Datenquelle soll möglichst durch ein eigenständiges Modul und dessen Konfiguration ergänzt werden können, ohne bestehende Dashboards oder zentrale Sicherheitslogik zu kopieren.

- Code, Namen, Typen und Datenflüsse sollen für Menschen verständlich sein. Kurze Funktionen mit einer klaren Aufgabe, aussagekräftige Bezeichner und gezielte Kommentare für fachliche Regeln erleichtern spätere Änderungen.
- Gemeinsame Logik wird an einer passenden Stelle wiederverwendet. Fachliche Sonderfälle bleiben ausdrücklich benannt und getestet; unnötige Abstraktionen und versteckte Abhängigkeiten werden vermieden.
- Modulverträge und Schnittstellen werden dokumentiert und versioniert. Änderungen an einem Adapter oder einer Visualisierung sollen andere Module möglichst nicht beeinflussen.
- Relevante Geschäftsregeln, Berechtigungen, Datenvalidierung und Fehlerfälle erhalten aussagekräftige Tests. Formatierung, Typprüfung und statische Analyse unterstützen eine einheitliche Codequalität.
- Effizienz wird anhand realistischer Datenmengen und gemessener Engpässe beurteilt. Datenbankabfragen nutzen passende Indizes und Begrenzungen; APIs liefern nur benötigte Felder und paginieren große Ergebnisse.
- Importe und aufwendige Berechnungen laufen im Hintergrund. Aggregationen und Caches werden nur dort eingesetzt, wo sie einen belegbaren Nutzen haben und Aktualität sowie Berechtigungen korrekt berücksichtigen.
- Karten laden Objekte nach räumlichem Ausschnitt; Wallboards aktualisieren gezielt und in angemessenen Intervallen. Ein einzelnes Modul darf durch übermäßige Abfragen nicht das ganze System belasten.

Lesbarkeit, fachliche Korrektheit und Sicherheit haben Vorrang vor Mikrooptimierungen. Zugleich werden vermeidbare Mehrfachabfragen, unnötig große Datenübertragungen und blockierende Verarbeitung von Anfang an berücksichtigt.

## 7. Modulkatalog und Dashboard-Konfiguration

Der zentrale Modulkatalog ist die gemeinsame Quelle für alle verfügbaren Bausteine. Er zeigt einer angemeldeten Person nur die Module und Metadaten, die sie verwenden oder verwalten darf. Module können nach Fachgebiet, Organisationseinheit, Datentyp, Quelle, Aktualitätsstatus und zugelassener Zielansicht gefiltert werden.

Eine Dashboarddefinition speichert ausschließlich Referenzen auf registrierte Module und deren zulässige Darstellungskonfiguration, insbesondere:

- Modul-ID und Modulversion;
- Position, Größe und Reihenfolge;
- freigegebene Filter und Darstellungsvariante;
- Zielgruppe beziehungsweise erforderliche Berechtigung;
- Datenaktualisierung und sichtbare Statusinformationen;
- Version, Eigentümer, Freigabestatus und Änderungszeitpunkt.

Dashboardkonfigurationen werden vor dem Speichern und erneut beim Laden validiert. Ungültige Modul-IDs, nicht erlaubte Kombinationen, Rechteüberschreitungen, überlappende Positionen oder manipulierte Filter führen zu einer verständlichen Fehlermeldung. Ein Dashboard kann keine Rechte verleihen; es referenziert nur bereits freigegebene Module.

## 8. Gestaltung und Bedienung

Die Oberfläche soll modern, ruhig, konsistent und für den Verwaltungsalltag schnell erfassbar sein. Gestaltung dient der Orientierung und darf Datenqualität oder Berechtigungsgrenzen nicht verdecken.

- Einheitliches Designsystem für Farben, Typografie, Abstände, Raster, Karten, Tabellen und Statusanzeigen;
- responsive Darstellung für Arbeitsplatzbildschirme, kleinere Browserfenster und gesondert optimierte 16:9-Wallboards;
- gute Kontraste, Tastaturbedienbarkeit, sichtbare Fokuszustände und verständliche Beschriftungen;
- klare Unterscheidung zwischen „keine Daten“, „nicht berechtigt“, „Quelle gestört“ und „Daten veraltet“, ohne vertrauliche Existenzinformationen preiszugeben;
- konsistente Anzeige von Quelle, Datenstand und letzter erfolgreicher Synchronisation;
- Vorschau beim Zusammenstellen eines Dashboards und leicht verständliche Suche im Modulkatalog;
- keine unnötigen Admin- oder Integrationsdetails in normalen Fachansichten.

Apache ECharts für Diagramme und MapLibre GL JS für Karten sind geeignete Open-Source-Kandidaten. React mit TypeScript ist eine mögliche Frontend-Basis. Für Anmeldung und Identitätsverwaltung kann eine etablierte Open-Source-Lösung beziehungsweise die vorhandene städtische Identitätsinfrastruktur geprüft werden. Keine dieser Optionen gilt ohne technische, lizenzrechtliche und betriebliche Prüfung als beschlossen. Bibliotheken und Karteninhalte sollen lokal beziehungsweise über freigegebene interne Dienste ausgeliefert werden; Verwaltungsdaten dürfen nicht ungeprüft an CDNs, Telemetrie- oder externe Kartenanbieter übertragen werden.

## 9. Sicherheit, Datenschutz und Datenqualität

- Eingaben, API-Antworten, Uploads und Excel-Dateien gelten als nicht vertrauenswürdig und werden serverseitig nach Typ, Größe, Format, Inhalt und Berechtigung validiert.
- Authentifizierung und Autorisierung werden nach dem Least-Privilege-Prinzip umgesetzt.
- SQL-/Command-Injection, XSS, CSRF, SSRF, Path Traversal, unsichere Deserialisierung, IDOR und unkontrollierte Uploads sind durch geeignete Architektur- und Implementierungsmaßnahmen zu verhindern.
- Logs sind strukturiert und datensparsam; Secrets und sensible Fachdaten werden nicht unkontrolliert protokolliert.
- Datenherkunft, Transformationsregeln und Konflikte bleiben nachvollziehbar. Unklare Identitäten werden nicht automatisch zusammengeführt.
- Exporte benötigen eigene Berechtigungen und Schutzmaßnahmen, weil sie Daten leichter aus dem kontrollierten Nutzungskontext herauslösen.
- Wallboard-Inhalte werden separat freigegeben und nicht automatisch aus normalen Fachrechten abgeleitet.
- Reale Daten werden erst nach fachlicher, datenschutzrechtlicher und technischer Freigabe angebunden. Prototypen verwenden synthetische, eindeutig gekennzeichnete Daten.

## 10. Umsetzung in prüfbaren Schritten

1. **Anforderungen und Referenzbestand abgleichen:** Bestehenden Proof of Concept, Fachreferenz, Organisationseinheiten, gewünschte Kennzahlen und Bedienabläufe erfassen. Offene Quellen, Schutzbedarfe und Freigaben dokumentieren.
2. **Modell des Modulkatalogs festlegen:** Atomare Werte, Fachmodule, Visualisierungen, Dashboardkomposition, Quellenstatus und Versionierung anhand synthetischer Beispiele definieren.
3. **RBAC und Delegation spezifizieren:** Rollen, Organisationseinheiten, Vererbung, Ausnahmen, Verwaltungsbereiche und Datensichtrechte mit den zuständigen Stellen bestätigen. Eine formale Rechte-Matrix und Missbrauchsfälle festhalten.
4. **Lokale Docker-Umgebung aufbauen:** Den vollständigen Stack auf dem eigenen Rechner mit einem dokumentierten Compose-Start und persistenter Testdatenbank reproduzierbar starten; Zugriff zunächst lokal begrenzen und keine Echtdaten oder fest eingebauten Secrets verwenden.
5. **Vertikalen Prototyp umsetzen:** Anmeldung mit Testkonten, Modulkatalog, ein Fachmodul mit mehreren atomaren Untermodulen, zwei unterschiedlich zusammengesetzte Dashboards und sichtbaren Quellenstatus umsetzen.
6. **Berechtigungen nachweisen:** Erlaubte und verweigerte Zugriffe über Oberfläche und direkte API prüfen, einschließlich Einzelwerten, Kompositionen, Filtern, Exporten, Kartenlayern und delegierter Verwaltung.
7. **Karte und Wallboard ergänzen:** Lokale synthetische Geodaten verwenden und Wallboard-Profile strikt von normalen Fachansichten trennen.
8. **Datenquellen schrittweise anbinden:** Pro Quelle Steckbrief, Freigabe, Adapter, Validierung, Aktualitätsanzeige, Ausfallverhalten und Tests ergänzen.
9. **Dauerbetrieb vorbereiten:** Den Umzug des gleichen Docker-Stacks auf einen ständig laufenden internen Rechner mit freigegebenem Netzwerkzugang, SSO, TLS, Backups, Restore, automatischem Wiederanlauf, Monitoring, Updates, Schwachstellenprüfung, Support und Verantwortlichkeiten mit der städtischen IT festlegen.

## 11. Mindestkriterien für einen ersten funktionsfähigen Stand

- Eine angemeldete Testperson sieht ausschließlich die atomaren Werte, Module, Dashboards und Datensätze, für die sie berechtigt ist.
- Mindestens zwei Testrollen und eine individuelle Benutzerzuweisung weisen erlaubte und verweigerte Zugriffe über UI und direkte API nach.
- Eine übergeordnete Testrolle kann Rechte nur innerhalb ihres festgelegten Verwaltungsbereichs delegieren und weder eigene Grenzen noch Datensichtrechte umgehen.
- Das Beispiel-Fachmodul besteht aus mehreren unabhängig berechtigbaren Untermodulen; mindestens ein atomarer Wert wird ohne Codekopie in zwei Dashboards verwendet.
- Dashboarddefinitionen, Modulmetadaten, Rollen und Testdaten werden persistent in der Datenbank gespeichert und über kontrollierte Migrationen aufgebaut.
- Ein Neustart der lokalen Docker-Umgebung erhält die persistenten Testdaten; Backup und Wiederherstellung werden mindestens für die Testumgebung nachgewiesen.
- Der vollständige Stack startet auf einem Rechner mit Docker und Compose-Unterstützung anhand einer dokumentierten Konfiguration; Anwendung und Datenbank benötigen keine separat auf dem Host installierten Laufzeitpakete.
- Der Wechsel zu einem internen Dauerbetriebsrechner ist mit dokumentierter Konfiguration, Datenübernahme und Wiederanlauf prüfbar, bevor eine Netzfreigabe erfolgt.
- Quelle, Quellzeitpunkt, letzte erfolgreiche Synchronisation und Fehler-/Veraltungsstatus sind sichtbar.
- Der Ausfall eines Adapters blockiert andere Module nicht.
- Ein neues atomäres Modul lässt sich über einen dokumentierten Vertrag ergänzen und in ein Dashboard aufnehmen, ohne bestehende Fachmodule zu kopieren; seine Datenabfrage und Berechtigung sind separat prüfbar.
- Karte und Wallboard zeigen ausschließlich separat freigegebene synthetische Inhalte.
- Unit-, Integrations-, Rechte-, Migrations- und zentrale UI-Tests bestehen; der lokale Start ist dokumentiert und reproduzierbar.

## 12. Offene Entscheidungen

Vor einer produktiven Umsetzung sind insbesondere folgende Punkte verbindlich zu klären:

- tatsächliche Organisations-, Rollen- und Vertretungshierarchie;
- Regeln für Vererbung, Einzelzuweisungen, Einschränkungen, Delegation und Genehmigung;
- städtisches SSO beziehungsweise Identitäts- und Benutzer-Lifecycle-Management;
- Auswahl und Betrieb des ständig laufenden Rechners, Netzwerkzonen, interner Hostname, TLS, Docker-Freigabe und Betriebsmodell der Produktivdatenbank;
- konkrete Datenquellen, Datenklassifikation, Rechtsgrundlagen und Speicherfristen;
- fachliche Definition jedes Kennwerts sowie Verantwortlichkeit für seine Freigabe;
- bestätigte Objekt-IDs und Regeln für die Zusammenführung mehrerer Quellen;
- Kartenbasis, Geodienste, Lizenzen und interner Betrieb;
- zulässige Wallboard-Inhalte und physische Sichtbarkeit im Besprechungsraum;
- Backup-, Restore-, Monitoring-, Patch- und Supportprozesse.

Bis diese Punkte bestätigt sind, bleiben Rollenbezeichnungen, Beispielmodule, Technologieoptionen und Datenflüsse konzeptionelle Vorschläge. „Live“ bedeutet nicht automatisch Echtzeit, und ein neu gerendertes Dashboard ist kein Nachweis für neue Quelldaten.

## 13. Verwendung als Entwicklungsreferenz

Bei späteren Entwicklungsaufträgen sind diese Datei, `AGENTS.md`, `Projektkontext_Stadtverwaltung_Ludwigshafen_Dashboard.md` und die jeweils relevante Fachreferenz gemeinsam zu lesen. Die Umsetzung erfolgt in kleinen, modularen und lokal prüfbaren Schritten. Bestätigte Anforderungen haben Vorrang vor offenen Vorschlägen in diesem Zielbild.

Änderungen und Tests werden dokumentiert. Es erfolgen keine Commits, Pushes, Deployments, externen Datenimporte, Produktivmigrationen oder Netzfreigaben ohne ausdrücklichen Auftrag und die jeweils erforderliche städtische Freigabe.
