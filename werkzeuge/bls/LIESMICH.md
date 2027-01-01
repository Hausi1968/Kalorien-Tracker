# Bundeslebensmittelschlüssel (BLS) einbauen

Daten: Max Rubner-Institut (2025), Bundeslebensmittelschlüssel (BLS), Version 4.0, Karlsruhe,
DOI 10.25826/Data20251217-134202-0, Lizenz CC BY 4.0. In der App unter Profil → Datenquellen genannt.
Download: https://blsdb.de/download (ZIP mit zwei Excel-Dateien und einer Dokumentation).

```bash
pip install openpyxl
unzip BLS_4_0_2025_DE.zip -d /tmp/bls
python3 -I baue_bls.py /tmp/bls/BLS_4_0_2025_DE/BLS_4_0_Daten_2025_DE.xlsx \
  /tmp/bls/BLS_4_0_2025_DE/BLS_4_0_Components_DE_EN.xlsx \
  ../../app/src/main/assets/bls.tsv.gzip ../../app/src/main/assets/startdaten.json
```

Danach `BlsImport.VERSION` hochzählen, sonst lesen bestehende Installationen die neue Datei nicht ein.

Was das Skript ergänzt: Getränke in ml (die BLS-Werte gelten je 100 g), Portionen und Beliebtheit der
früheren Startdaten, Alltagswörter für die Suche („Teigwaren“ findet man auch mit „Nudeln“) und
Vitamine/Mineralstoffe im Format von `core.Mikros`. Bei einer neuen BLS-Version die Zuordnung `START`
(alte Startdaten → BLS-Code) prüfen: Codes können wegfallen, die Dokumentation enthält eine Tabelle dazu.
