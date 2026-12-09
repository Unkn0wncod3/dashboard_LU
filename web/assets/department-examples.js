// Synthetische Beispieldaten nach den Themen der Fachreferenz.
export const departments = [
  { id: "strassenbau", code: "4-141", name: "Straßenbau" },
  { id: "technische-verwaltung", code: "4-142", name: "Technische Verwaltung" },
  { id: "bauwerke", code: "4-143", name: "Bauwerke" },
  { id: "verkehrstechnik", code: "4-145", name: "Verkehrstechnik" },
  { id: "verwaltungssekretariat", code: "4-14001", name: "Verwaltungssekretariat" },
];

export const topics = [
  {
    id: "markierung", name: "Markierung und Beschilderung",
    description: "Aufträge nach Gebiet, Maßnahmen und Mittel.",
    metrics: [["Beispielaufträge", "4"], ["In Arbeit", "1"], ["Abgeschlossen", "1"]],
    locations: [[20, 54, "West", "Fahrbahnmarkierung · In Arbeit"], [47, 74, "Süd", "Querung · Geplant"], [40, 20, "Nord", "Schulweg · Geplant"], [63, 43, "Mitte", "Beschilderung · Abgeschlossen"]],
    tables: [
      { title: "Aufträge im Stadtgebiet", columns: ["Auftrag", "Gebiet", "Maßnahme", "Status"], rows: [
        ["MB-01", "West", "Fahrbahnmarkierung", "In Arbeit"], ["MB-02", "Süd", "Querung markieren", "Geplant"],
        ["MB-03", "Nord", "Schulweg markieren", "Geplant"], ["MB-04", "Mitte", "Beschilderung erneuern", "Abgeschlossen"],
      ] },
      { title: "Maßnahmen und Mittel", columns: ["Maßnahme", "Ansatz", "Gebunden"], rows: [
        ["Fahrbahnmarkierung", "80.000 €", "46.000 €"], ["Beschilderung", "45.000 €", "18.000 €"],
      ] },
    ],
  },
  {
    id: "uvm", name: "Umweltsensitives Verkehrsmanagement",
    description: "Verkehrslage, LED-Schilder und Luftmesswerte.",
    metrics: [["Hochstraße Süd", "Stufe 1"], ["Kurt-Schumacher-Brücke", "Fließend"], ["Messstationen im Beispiel", "2"]],
    locations: [[35, 67, "Hochstraße Süd", "Simulierte Eskalationsstufe 1"], [63, 30, "Kurt-Schumacher-Brücke", "Simulierte Verkehrslage: fließend"]],
    tables: [
      { title: "Anzeige auf den LED-Schildern", columns: ["Schild", "Beispielanzeige"], rows: [
        ["LED-01", "Verkehrshinweis aktiv"], ["LED-02", "Keine Anzeige"],
      ] },
      { title: "Luftmesswerte", columns: ["Messstation", "NO₂ (µg/m³)", "PM₁₀ (µg/m³)"], rows: [
        ["Demo West", "27", "16"], ["Demo Mitte", "34", "21"],
      ] },
      { title: "Fehlermeldungen", columns: ["Quelle", "Simulierter Status"], rows: [["Messstation Demo West", "Übertragung verzögert"]] },
    ],
  },
  {
    id: "beleuchtung", name: "Straßenbeleuchtung",
    description: "Beleuchtungsbestand, Modernisierung und Aufträge.",
    metrics: [["Leuchten im Bestand", "8.400"], ["Smarte Leuchten", "2.100"], ["Anteil smart", "25 %"]],
    series: { title: "Fortschritt smarte Beleuchtung", unit: "%", values: [["2023", 12], ["2024", 18], ["2025", 25]] },
    tables: [
      { title: "Aufträge und Maßnahmen", columns: ["Auftrag", "Gebiet", "Maßnahme", "Umfang", "Status"], rows: [
        ["SB-01", "Nord", "LED-Umrüstung", "18 Leuchten", "In Arbeit"],
        ["SB-02", "Süd", "Mastaustausch", "4 Masten", "Geplant"],
        ["SB-03", "West", "Kabel und Schaltschränke", "2 Schränke", "Geplant"],
        ["SB-04", "Mitte", "Störungsbeseitigung", "3 Leuchten", "Abgeschlossen"],
        ["SB-05", "Nord", "Überwegbeleuchtung", "1 Querung", "Geplant"],
        ["SB-06", "West", "Dimm- und Steuerungstechnik", "8 Leuchten", "In Arbeit"],
      ] },
      { title: "Fehlermeldungen", columns: ["Objekt", "Simulierter Status"], rows: [["Demo-Schaltschrank 02", "Rückmeldung fehlt"]] },
    ],
  },
  {
    id: "parkschein", name: "Parkscheinautomaten",
    description: "Ausbaustand, Einnahmen, Füllstände und Störungen.",
    metrics: [["Automaten im Beispiel", "3"], ["Einnahmen letzte Beispielwoche", "1.240 €"], ["Offene Störungen", "1"]],
    series: { title: "Monatliche Einnahmen der Automaten", unit: "€", values: [["Januar", 4300], ["Februar", 4750], ["März", 5210]] },
    tables: [
      { title: "Ausbaustand und Füllstände", columns: ["Automat", "Standort", "Füllstand", "Status"], rows: [
        ["PSA-01", "Demo Mitte", "82 %", "In Betrieb"], ["PSA-02", "Demo Nord", "38 %", "In Betrieb"],
        ["PSA-03", "Demo Süd", "16 %", "Störung"],
      ] },
      { title: "Einnahmen je Standort", columns: ["Zeitraum", "Standort", "Einnahmen"], rows: [
        ["Beispielwoche", "Demo Mitte", "640 €"], ["Beispielwoche", "Demo Nord", "420 €"], ["Beispielwoche", "Demo Süd", "180 €"],
      ] },
      { title: "Jahresvergleich nach Zahlungsweg", columns: ["Jahr", "Automaten", "Apps und Dienstleister", "Gesamt"], rows: [
        ["2024", "52.800 €", "23.500 €", "76.300 €"], ["2025", "57.500 €", "28.700 €", "86.200 €"],
      ] },
      { title: "Störungsmeldungen", columns: ["Automat", "Simulierte Meldung"], rows: [["PSA-03", "Kartenzahlung gestört"]] },
    ],
  },
  {
    id: "lsa", name: "Lichtsignalanlagen",
    description: "Anlagen, Erneuerungen, Strom- und Wartungskosten.",
    metrics: [["Beispielanlagen", "3"], ["Geplante Erneuerungen", "1"], ["Offene Störungen", "1"]],
    locations: [[34, 24, "LSA-01", "Demo Nord · In Betrieb"], [53, 48, "LSA-02", "Demo Mitte · Erneuerung geplant"], [36, 76, "LSA-03", "Demo Süd · Störung"]],
    series: { title: "Stromkosten im Jahresvergleich", unit: "€", values: [["2023", 7200], ["2024", 6600], ["2025", 6100]] },
    tables: [
      { title: "Anlagen und Wartungskosten", columns: ["Nummer", "Standort", "Status", "Wartung pro Jahr"], rows: [
        ["LSA-01", "Demo Nord", "In Betrieb", "2.400 €"], ["LSA-02", "Demo Mitte", "Erneuerung geplant", "3.100 €"],
        ["LSA-03", "Demo Süd", "Störung", "2.850 €"],
      ] },
      { title: "Maßnahmen und Mittel", columns: ["Anlage", "Maßnahme", "Ansatz"], rows: [["LSA-02", "Steuergerät erneuern", "28.000 €"]] },
      { title: "Fehlermeldungen", columns: ["Anlage", "Simulierte Meldung"], rows: [["LSA-03", "Rückmeldung vom Steuergerät fehlt"]] },
    ],
  },
];
