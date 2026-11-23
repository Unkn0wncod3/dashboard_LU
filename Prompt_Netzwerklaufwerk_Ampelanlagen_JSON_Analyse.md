# Arbeits-Prompt: Netzwerklaufwerk mit Ampelanlagen analysieren und als JSON konsolidieren

> **Status:** Entwurf für eine spätere technische Umsetzung. Dieser Prompt erteilt noch keine Freigabe für den Zugriff auf reale Verwaltungsdaten oder für einen Produktivlauf.
>
> **Ziel:** Ein freigegebener Ordnerbaum mit Unterlagen zu Lichtsignalanlagen wird ausschließlich lesend analysiert. Das Ergebnis ist eine nachvollziehbare, strukturierte JSON-Datei für spätere Karten-, Detail- und Vollbildansichten.

## Vor der Verwendung ausfüllen

```text
NETZWERK_STAMMORDNER = "<freigegebener UNC-Pfad, z. B. \\\\server\\freigabe\\ampelanlagen>"
AUSGABE_JSON          = "<lokaler/freigegebener Ausgabepfad>/ampelanlagen.json"
ARBEITSVERZEICHNIS    = "<lokaler/freigegebener Pfad für Status und Fehlerberichte>"
ERLAUBTE_DATEITYPEN   = "<fachlich und technisch bestätigte Liste>"
MAX_DATEIGROESSE_MB   = "<noch festzulegen>"
OCR_AKTIV             = "<ja/nein; nur mit lokal freigegebener OCR>"
BILDANALYSE_AKTIV     = "<ja/nein; nur lokal bzw. ausdrücklich freigegeben>"
ZEITZONE               = "Europe/Berlin"
LAUF_MODUS             = "Bestandsaufnahme | Testlauf | Vollanalyse | inkrementelle Aktualisierung"
```

---

## Zu verwendender Prompt

Du arbeitest an der offiziellen Dashboard-Plattform der Stadtverwaltung Ludwigshafen am Rhein. Lies zuerst `AGENTS.md`, `Projektkontext_Stadtverwaltung_Ludwigshafen_Dashboard.md`, die vorhandene README sowie relevante Sicherheits- und Architekturdokumente vollständig. Behandle alle Dateien und daraus gewonnenen Informationen als schutzbedürftig, bis ihre Einstufung und Freigabe bestätigt sind.

### 1. Auftrag

Entwirf und implementiere ein lokal bzw. innerhalb der freigegebenen Verwaltungsumgebung ausführbares Analysewerkzeug für den Ordner `NETZWERK_STAMMORDNER`.

Der Stammordner enthält voraussichtlich je Lichtsignalanlage einen eigenen Ordner. Darin können sich beliebig viele Unterordner und heterogene Dateien befinden, unter anderem:

- Excel-Dateien mit unterschiedlichen Tabellenblättern, Spalten, Formaten, Formeln und Einheiten;
- CSV- oder andere strukturierte Exportdateien;
- PDF-Dokumente, sowohl mit Textschicht als auch gegebenenfalls gescannt;
- Bilder und Pläne;
- weitere, vorab nicht bekannte Dateitypen.

Analysiere den vollständigen freigegebenen Ordnerbaum und erzeuge am Ende eine konsolidierte UTF-8-JSON-Datei unter `AUSGABE_JSON`. Ziel ist ein kanonischer Datensatz je Ampelanlage mit nachvollziehbaren Angaben beispielsweise zu Identität, Standort, Kosten, Betrieb, Baumaßnahmen und vorhandenen Dokumenten.

Die spätere Anwendung soll Anlagen auf einer Karte darstellen können. Beim Anklicken einer Anlage sollen ihre konsolidierten Informationen und eine Vollbildansicht verfügbar sein. Diese spätere UI ist Kontext, aber nicht automatisch Teil dieses Auftrags. Das JSON muss sie durch ein stabiles, versioniertes Datenmodell unterstützen.

### 2. Gesicherte Angaben und offene Annahmen

Als gesichert gilt nur:

- Es gibt einen Netzwerk-Stammordner mit vielen Unterordnern.
- Die Unterlagen beziehen sich auf Ampelanlagen.
- Die Ablage enthält heterogene Formate und teilweise Bilder und PDFs.
- Bilder und andere Dokumente sollen mindestens aufgelistet, aber nicht in der UI automatisch angezeigt werden.
- Ein späterer Klick auf einen Dokumenteintrag soll zur Originaldatei im Netzlaufwerk führen.

Nicht als gesichert behandeln:

- dass jeder Ordner exakt einer Anlage entspricht;
- dass Ordnernamen, Dateinamen oder Tabellenfelder eindeutige Anlagen-IDs enthalten;
- dass gleich benannte Felder dieselbe fachliche Bedeutung haben;
- dass Standortdaten oder Koordinaten vorhanden, korrekt oder in einem einheitlichen Koordinatensystem angegeben sind;
- dass Kostenwerte dieselbe Währung, denselben Zeitraum oder dieselbe Kostenart meinen;
- dass neuere Dateien automatisch fachlich führend sind;
- dass Dokumentinhalte zwischen Fachbereichen oder im Wallboard sichtbar sein dürfen;
- dass OCR- oder Bildanalyseergebnisse fachlich korrekt sind.

Dokumentiere jede zusätzliche Annahme. Wenn eine fachliche Entscheidung Daten verändern, Anlagen zusammenführen oder eine Quelle priorisieren würde, stelle sie als offene Entscheidung dar und erfinde keine Regel.

### 3. Unverhandelbare Sicherheitsregeln

1. Greife auf den Netzwerkbestand ausschließlich lesend zu. Dateien und Ordner im Netzlaufwerk dürfen weder verändert, umbenannt, verschoben noch gelöscht werden.
2. Lade keine Datei und keinen extrahierten Inhalt in öffentliche Dienste, externe KI-APIs, Telemetrie, Cloud-OCR oder fremde Kartenanbieter. OCR und Bildanalyse nur mit ausdrücklich freigegebenen lokalen Komponenten.
3. Führe niemals Makros, Formeln, Skripte, eingebettete Programme, Hyperlinks, externe Datenverbindungen oder aktive Inhalte aus. Excel-Formeln dürfen nur als Text und – falls sicher verfügbar – mit ihrem gespeicherten Ergebnis gelesen werden.
4. Behandle Dateinamen, Tabellenwerte, PDF-Inhalte, Metadaten und Pfade als nicht vertrauenswürdige Eingaben. Schütze vor Path Traversal, Formelinjektion, Zip-Bombs, übergroßen Dateien, beschädigten Dokumenten, Symlinks/Reparse Points außerhalb des freigegebenen Stammordners und unsicherer Deserialisierung.
5. Folge keinen Verknüpfungen oder Reparse Points aus `NETZWERK_STAMMORDNER` heraus. Kanonisiere und prüfe jeden Pfad gegen den freigegebenen Stammordner.
6. Setze Größen-, Zeit-, Speicher-, Rekursions- und Dateianzahlgrenzen. Fehler in einer Datei dürfen den Gesamtlauf nicht abbrechen.
7. Schreibe keine Dokumentinhalte oder personenbezogenen Daten unkontrolliert in Logs. Protokolliere strukturierte technische Angaben und maskiere sensible Werte.
8. Schreibe die Ergebnisdatei atomar: zunächst in eine temporäre Datei im vorgesehenen Ausgabeverzeichnis, nach erfolgreicher Validierung ersetzen. Überschreibe kein vorhandenes valides Ergebnis mit einer unvollständigen oder ungültigen Datei.
9. Nutze für Entwicklung und Tests ausschließlich synthetische Testdateien. Ein Lauf gegen den realen Netzwerkbestand benötigt eine ausdrückliche technische, fachliche, datenschutzrechtliche und betriebliche Freigabe.
10. Führe keine Git-Commits, Pushes, Deployments oder Änderungen an produktiven Diensten aus.

### 4. Vorgehen in kontrollierten Phasen

#### Phase A – Bestandsaufnahme ohne Inhaltsanalyse

Ermittle zunächst ausschließlich Metadaten des freigegebenen Ordnerbaums:

- erreichbarer kanonischer Stammordner;
- Anzahl der mutmaßlichen Anlagenordner, Unterordner und Dateien;
- Dateiendungen und MIME-Typen, soweit lokal sicher ermittelbar;
- Größenverteilung, älteste und neueste Änderungszeit;
- nicht lesbare, beschädigte, ungewöhnlich große oder nicht unterstützte Dateien;
- symbolische Links/Reparse Points und Ziele außerhalb des Stammordners, ohne ihnen zu folgen;
- mögliche Ordner- und Dateinamensmuster;
- geschätzte Laufzeit und Netzlast für Stichprobe und Vollanalyse.

Gib vor der Vollanalyse einen Bestandsbericht aus. Der Bericht darf keine vollständigen Dokumentinhalte enthalten. Wenn Limits, Freigaben, Pfad oder Leserechte fehlen, brich kontrolliert ab und benenne den konkreten Blocker.

#### Phase B – Repräsentative, freigegebene Stichprobe

Untersuche eine kleine, fachlich freigegebene und möglichst vielfältige Stichprobe. Erstelle daraus:

- einen Quellensteckbrief je erkanntem Format bzw. Dateimuster;
- vorgeschlagene Feldzuordnungen zum kanonischen Modell;
- erkannte Einheiten, Datumsformate, Koordinatenformate und mögliche Anlagenkennungen;
- Liste fachlicher Mehrdeutigkeiten und Konflikte;
- Datenqualitätsregeln und sichere Parserstrategie je Format;
- Abschätzung, welche Inhalte nur inventarisiert und welche zuverlässig extrahiert werden können.

Die Zuordnungsregeln müssen konfigurierbar und versioniert sein. Keine nur aus einer Stichprobe abgeleitete Regel stillschweigend auf den gesamten Bestand anwenden.

#### Phase C – Vollanalyse nach Freigabe

Analysiere alle zulässigen Dateien rekursiv und deterministisch. Eine Datei muss mindestens im Dokumentinventar erscheinen, auch wenn ihr Inhalt nicht gelesen werden kann oder ihr Format nicht unterstützt wird.

Verarbeite unterstützte Formate mindestens wie folgt:

- **Excel:** alle sichtbaren und ausgeblendeten Tabellenblätter inventarisieren; Zellwerte, gespeicherte Formelergebnisse, Tabellenbereiche und fachlich relevante Kopfzeilen sicher auslesen; Formeln niemals berechnen oder externe Verbindungen aktualisieren; Makros niemals ausführen.
- **CSV/Text:** Zeichensatz, Trennzeichen, Kopfzeile und Spaltentypen kontrolliert erkennen; Erkennungsunsicherheit dokumentieren; CSV-Formelinjektion bei späteren Exporten verhindern.
- **PDF:** Metadaten und Seitenzahl erfassen; vorhandene Textschicht lokal extrahieren; OCR nur bei `OCR_AKTIV=ja`; eingebettete Dateien, JavaScript und Links nicht ausführen.
- **Bilder:** mindestens Dateimetadaten, Typ, Größe, Abmessungen und Zuordnung zur Anlage erfassen. Bei `BILDANALYSE_AKTIV=ja` nur lokal eine knappe, als maschinell erzeugt gekennzeichnete Beschreibung bzw. Texterkennung ergänzen. Keine Vorschaubilder, Binärdaten oder Base64-Inhalte ins JSON aufnehmen.
- **Nicht unterstützte Formate:** vollständig inventarisieren, mit Status `nicht_unterstuetzt` kennzeichnen und nicht stillschweigend verwerfen.

#### Phase D – Konsolidierung

Ordne Dateien und extrahierte Fakten einer Anlage nur nach dokumentierten Regeln zu. Ein direkter Anlagenordner kann als Zuordnungshinweis dienen, ist aber ohne fachliche Bestätigung kein Beweis für Identität.

Für Identitätszuordnungen gelten folgende Prioritäten:

1. fachlich bestätigte stabile Anlagen-ID;
2. bestätigte Zuordnungstabelle;
3. eindeutig verifizierte Kombination aus Merkmalen;
4. andernfalls keine automatische Verschmelzung.

Bei unsicherer Identität:

- Datensätze getrennt halten;
- mögliche Zuordnungen unter `zuordnungs_kandidaten` mit Begründung und Konfidenz dokumentieren;
- niemals allein aufgrund ähnlicher Namen, Adressen oder Koordinaten zusammenführen.

Bei widersprüchlichen Werten:

- beide Werte mit Quelle und Zeitbezug erhalten;
- Konflikt unter `konflikte` dokumentieren;
- nur nach bestätigter Prioritätsregel einen Wert als kanonisch markieren;
- niemals stillschweigend den neuesten, größten oder scheinbar plausibelsten Wert wählen.

#### Phase E – Validierung und Übergabe

Validiere die erzeugte JSON mindestens auf:

- gültiges UTF-8 und syntaktisch gültiges JSON;
- Schema-Konformität und Schema-Version;
- eindeutige interne IDs;
- referenzierte Dokument-IDs und Anlagen-IDs;
- vollständiges Dateiinventar innerhalb der dokumentierten Abdeckung;
- korrekt normalisierte Datums-/Zeitwerte mit Zeitzone;
- Kostenwerte mit Währung, Kostenart und Zeitraum oder ausdrücklichem `null`;
- Koordinaten mit CRS/EPSG-Angabe, Wertebereich und Transformationsprovenienz;
- keine eingebetteten Binärdaten, Secrets oder unzulässigen externen URLs;
- statistische Abstimmung zwischen gefundenen, verarbeiteten, übersprungenen und fehlerhaften Dateien.

Erzeuge zusätzlich einen knappen Laufbericht mit Abdeckung, Laufzeit, Warnungen, Fehlern, nicht unterstützten Formaten, Konflikten und offenen fachlichen Entscheidungen. Behaupte keine Vollständigkeit, wenn Dateien wegen Rechten, Limits, Fehlern oder fehlender Unterstützung nicht analysiert wurden.

### 5. Anforderungen an das kanonische JSON

Nutze ein versioniertes, erweiterbares Modell. Feldnamen sollen stabil, sprechend und auf Deutsch oder konsistent dokumentiert sein. Fehlende Werte sind `null`; unbekannt, nicht vorhanden, nicht lesbar und nicht freigegeben müssen unterscheidbar bleiben.

Jeder fachliche Wert benötigt nach Möglichkeit:

- den normalisierten Wert;
- Originalwert und ursprüngliche Einheit, soweit zulässig;
- Quellen-Datei-ID, Tabellenblatt/Seite und Zell-/Bereichsangabe;
- Änderungszeit der Quelldatei;
- Extraktionsmethode und Regelversion;
- Konfidenz (`hoch`, `mittel`, `niedrig`) und gegebenenfalls Warnungen.

Orientiere dich an dieser Mindeststruktur und erstelle zusätzlich ein maschinenlesbares JSON Schema:

```json
{
  "schema_version": "1.0.0",
  "erzeugt_am": "2026-11-23T12:00:00+01:00",
  "lauf": {
    "lauf_id": "uuid",
    "modus": "bestandsaufnahme|testlauf|vollanalyse|inkrementell",
    "quell_stamm_id": "konfigurierte-logische-id-ohne-secret",
    "gestartet_am": "ISO-8601",
    "beendet_am": "ISO-8601",
    "vollstaendig": false,
    "abbruch_oder_luecken": [],
    "regelversion": "1.0.0"
  },
  "statistik": {
    "anlagen": 0,
    "ordner": 0,
    "dateien_gefunden": 0,
    "dateien_analysiert": 0,
    "dateien_nur_inventarisiert": 0,
    "dateien_fehlgeschlagen": 0,
    "konflikte": 0
  },
  "anlagen": [
    {
      "anlage_id": "stabile-interne-id",
      "quell_ids": [],
      "bezeichnung": null,
      "aliases": [],
      "identitaetsstatus": "bestaetigt|vorlaeufig|unklar",
      "zuordnungsgrundlage": [],
      "zuordnungs_kandidaten": [],
      "standort": {
        "adresse": null,
        "beschreibung": null,
        "koordinaten": null,
        "crs": null,
        "geokodierungsstatus": "quelle|transformiert|nicht_vorhanden|nicht_bestaetigt",
        "provenienz": []
      },
      "betrieb": [],
      "kosten": [
        {
          "art": null,
          "betrag": null,
          "waehrung": null,
          "zeitraum_von": null,
          "zeitraum_bis": null,
          "status": "ist|plan|prognose|unbekannt",
          "provenienz": []
        }
      ],
      "baumassnahmen": [],
      "weitere_fakten": [],
      "dokumente": [
        {
          "datei_id": "stabile-datei-id",
          "name": "beispiel.pdf",
          "relativer_pfad": "anlage-ordner/unterordner/beispiel.pdf",
          "dateityp": "pdf",
          "groesse_bytes": 0,
          "geaendert_am": "ISO-8601 oder null",
          "klassifikation": "noch_zu_klaeren",
          "verarbeitungsstatus": "analysiert|nur_inventarisiert|nicht_unterstuetzt|fehler|nicht_freigegeben",
          "inhalt_kurzbeschreibung": null,
          "ist_bild": false,
          "automatisch_anzeigen": false,
          "oeffnen": {
            "typ": "interne_dateireferenz",
            "datei_id": "stabile-datei-id"
          },
          "warnungen": []
        }
      ],
      "konflikte": [],
      "datenqualitaet": {
        "status": "vollstaendig|teilweise|unzureichend|ungeprueft",
        "hinweise": []
      },
      "provenienz": []
    }
  ],
  "nicht_zugeordnete_dokumente": [],
  "globale_konflikte": [],
  "datenqualitaet": {
    "warnungen": [],
    "fehler": [],
    "nicht_unterstuetzte_dateitypen": []
  }
}
```

Das Beispiel beschreibt die Mindestsemantik, nicht ein bereits fachlich freigegebenes Endschema. Ergänze benötigte Felder modular, statt unstrukturierte Sammelfelder zu erzeugen.

### 6. Dokumentlinks und Öffnen im Netzlaufwerk

Speichere im öffentlichen bzw. UI-nahen Datensatz keine frei manipulierbaren absoluten Pfade als direkt aufrufbare URL. Nutze eine stabile `datei_id` und einen relativen Pfad. Die serverseitige Dateireferenz darf nur innerhalb des konfigurierten, freigegebenen `NETZWERK_STAMMORDNER` aufgelöst werden.

Für die spätere Klickfunktion gilt:

- Der Browser bzw. Client sendet nur die `datei_id` an einen authentifizierten internen Endpunkt.
- Das Backend ermittelt den serverseitig hinterlegten kanonischen Pfad, prüft ihn erneut gegen die Allowlist und prüft die Benutzerberechtigung.
- Das Backend soll die Originaldatei nicht ungefragt in den Browser streamen. Bevorzugt wird – abhängig von den städtischen Client- und Browserrichtlinien – eine kontrollierte interne Öffnen-Funktion oder ein freigegebener UNC-/Datei-Link.
- Keine vom Client übergebenen absoluten Pfade akzeptieren.
- Pfade nicht in normalen Zugriffslogs ausgeben.
- Bilder standardmäßig nur als Dokumenteintrag auflisten. Keine automatische Vorschau, kein Base64 und keine Einbettung in das JSON.

Ob `file://`, ein interner Custom-Protocol-Handler oder ein kontrollierter Download-/Öffnen-Endpunkt verwendet werden darf, muss mit IT, Browserrichtlinien und Datenschutz abgestimmt werden. Implementiere keine unsichere Umgehung von Browser-Schutzmechanismen.

### 7. Inkrementelle Aktualisierung und Leistung

Die Lösung muss einen unterbrochenen Lauf fortsetzen können und spätere Aktualisierungen unterstützen, ohne bei jeder Ausführung unnötig alle großen Dateien neu zu analysieren.

- Verwende einen lokalen, geschützten Verarbeitungsstatus mit Datei-ID, relativem Pfad, Größe, Änderungszeit und optional sicher berechnetem Hash.
- Verlasse dich nicht ausschließlich auf den Dateinamen.
- Begrenze Parallelität und Netzlast konfigurierbar.
- Nutze Timeouts und isolierte Worker für fehleranfällige Parser.
- Dokumentiere, wann eine Datei erneut verarbeitet wird.
- Entfernte Dateien nicht stillschweigend aus der Historie löschen; als `nicht_mehr_gefunden` kennzeichnen, bis die fachliche Löschregel bestätigt ist.
- Messe typische Laufzeiten und Datenmengen, bevor Aussagen zur Performance gemacht werden.

### 8. Tests und Abnahmekriterien

Erstelle automatisierte Tests ausschließlich mit synthetischen Daten für mindestens:

- verschachtelte Anlagenordner und leere Ordner;
- unterschiedliche Excel-Schemata, Datumsformate, Dezimaltrennzeichen und Währungen;
- Formeln, externe Links und makrohaltige Dateien, ohne sie auszuführen;
- Text-PDF, Scan-PDF, beschädigte und passwortgeschützte PDF;
- Bilder mit und ohne Metadaten;
- unbekannte und übergroße Dateitypen;
- nicht lesbare Dateien sowie während des Laufs geänderte Dateien;
- doppelte und widersprüchliche Anlagen-IDs;
- fehlende und unterschiedliche Koordinatensysteme;
- Pfadmanipulation, Symlinks/Reparse Points und Pfade außerhalb des Stammordners;
- Wiederaufnahme nach Abbruch sowie inkrementelle Aktualisierung;
- atomisches Schreiben und Schema-Validierung;
- negative Berechtigungstests für die spätere Datei-Öffnen-Funktion.

Der Auftrag ist erst technisch erfüllt, wenn:

1. jede innerhalb der dokumentierten Abdeckung gefundene Datei gezählt und entweder verarbeitet oder mit einem konkreten Status erklärt ist;
2. das Ergebnis gegen das versionierte JSON Schema validiert;
3. Provenienz und Konflikte nachvollziehbar sind;
4. keine Quelldatei verändert wurde;
5. keine Daten die freigegebene Umgebung verlassen haben;
6. Tests, Einschränkungen, offene fachliche Fragen und verbleibende Risiken dokumentiert sind.

### 9. Erwartete Übergabe

Liefere ohne Commit, Push oder Deployment:

- Quellcode des modularen Analysewerkzeugs;
- versioniertes JSON Schema;
- konfigurierbare und versionierte Mappingregeln;
- synthetische Tests und Testfixtures;
- kurze Bedienungsanleitung für Bestandsaufnahme, Testlauf, Vollanalyse und inkrementelle Aktualisierung;
- Beispiel-JSON ausschließlich mit klar gekennzeichneten synthetischen Daten;
- Lauf- und Datenqualitätsbericht;
- Liste offener fachlicher Entscheidungen, insbesondere zu Anlagen-IDs, führenden Quellen, Kostenbedeutung, Koordinatensystem, Dokumentfreigaben und Link-/Öffnen-Verfahren.

Beginne nicht mit einer produktiven Vollanalyse. Starte mit der schreibgeschützten Bestandsaufnahme und trenne bestätigte Erkenntnisse, technische Vorschläge und offene Entscheidungen klar voneinander.

---

## Vor einem echten Lauf noch fachlich zu klären

- Welcher genaue UNC-Pfad ist freigegeben und wer ist fachlich verantwortlich?
- Ist wirklich jeder direkte Unterordner eine Ampelanlage oder existieren Sammel-/Archivordner?
- Welche stabile Anlagenkennung gilt fachlich als führend?
- Welche Dateitypen und Maximalgrößen kommen tatsächlich vor?
- Dürfen PDF-Text, Bildmetadaten, OCR-Texte und Bildbeschreibungen verarbeitet werden?
- Welche Informationen sind personenbezogen, vertraulich oder nur fachbereichsintern?
- Welche Daten dürfen in Karten-, Detail- und Vollbildansichten erscheinen?
- Welche Kostenarten, Währungen, Zeiträume und Statusbegriffe sind zu unterscheiden?
- In welchem Koordinatensystem liegen mögliche Standortangaben vor?
- Wie soll das Öffnen einer Originaldatei auf den eingesetzten Windows-Clients und in den freigegebenen Browsern technisch erfolgen?
- Wie werden archivierte, ersetzte und gelöschte Dateien fachlich behandelt?
- Welche Netzlast und welches Zeitfenster sind für Bestandsaufnahme und Vollanalyse zulässig?

