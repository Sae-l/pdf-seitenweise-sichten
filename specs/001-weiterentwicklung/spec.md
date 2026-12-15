# Spezifikation 001: Weiterentwicklung (Genauigkeit, Tokeneffizienz, Umbenennung, OCR-Prüfung)

Stand: 16.12.2026 · Status: Entwurf zur Freigabe · Ablage nach GitHub-Spec-Kit-Schema (`spec.md` → `plan.md` → Issues)

## 1. Absicht

**Leitziel (Nutzer, 16.12.2026):** Ein allgemeines Werkzeug, dem jeder Nutzer vertrauen kann, um in großen Projekten PDFs **günstig, genau, sicher und schnell** zu lesen und zu analysieren – unabhängig von Größe und Inhalt. Andere Dateiformate sind wünschenswert, aber nachrangig.

**Befunde vom 16.12.2026 (hier gemessen, synthetisch):**
- Eine einzige beschädigte PDF bricht `extract` für den ganzen Ordner ab (`Failed to load document`). Auch die intakte PDF wird nicht indiziert, und es bleibt ein halb angelegter Ausgabeordner (`md/`, `bilder/`) zurück, den ein erneuter Lauf als „nicht leer“ ablehnt.
- 3 000 Seiten (3,5 MB): `extract` 19,8 s, Spitzen-RAM 123 MB, `search` 0,83 s. Die Geschwindigkeit skaliert also. Der `Seitenindex.md` hat aber 335 062 Zeichen und ist damit als Überblick für einen Agenten unbrauchbar.
- Verschlüsselte PDFs sind ungetestet, weil der Abbruch vorher eintrat.

Der Skill soll für beliebige Fach-PDFs verlässlicher und sparsamer werden und einen englischen Namen erhalten. Jede Verbesserung wird vorher mit einer festgelegten Messung begründet und danach gemessen (Methode aus `evidence-first`). Grundlage bleiben die Anforderungen und Kriterien Z1–Z4 in [10 Ziel und Erfolgskriterien](../../Obsidian-Plan/10%20Ziel%20und%20Erfolgskriterien.md); Z1–Z4 sind bisher **nicht gemessen**.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- G1 Genauigkeit: Seiten, deren Rohtext Formeln oder Grafiken verfälscht oder verliert, werden markiert und haben vorab ein Bild (Z2).
- G2 Messbarkeit: wiederholbare Auswertung für Flags, Fundstellen (Z3), „nicht gefunden“ (Z4) und Ausgabegröße (Z1).
- G3 Tokeneffizienz: Gliederung pro Dokument aus PDF-Lesezeichen; Suche ohne Treffer liefert begründete Teiltreffer statt leerer Liste.
- G4 Englischer Name für Repository, Skill und Plugin ohne Funktionsverlust.
- G5 Entscheidung über lokale OCR (PaddleOCR-VL-1.8) auf Grundlage eigener Messung.
- G6 Robustheit: Beschädigte, verschlüsselte, leere oder seitenlose PDFs stoppen den Lauf nicht. Sie erscheinen in Manifest und Index als Fehler mit Grund; alle übrigen PDFs werden verarbeitet; es bleiben keine halb geschriebenen Ausgaben zurück.
- G7 Großbestände: Bei Tausenden Seiten bleibt der erste Lesezugriff klein (Überblick ≤ 3 000 Zeichen, unabhängig von der Seitenzahl). Zeit und RAM werden als Regressionsschutz gemessen.
- G8 Sicherheit: PDF-Inhalte bleiben Daten; Ressourcenverbrauch beim Rendern ist begrenzt (Pixelobergrenze); ein schriftliches Bedrohungsmodell nennt Schutz und Grenzen.
- G9 Inhaltsvielfalt: Der Auswertungssatz enthält auch arabischen/RTL- und gemischtsprachigen Text, mehrspaltige Seiten und Scans; Suchqualität dafür wird gemessen, nicht angenommen.

**Nicht-Ziele:** andere Dateiformate (DOCX, PPTX, Bilder) in dieser Spezifikation – geparkt, Anlass: PDF-Ziele G1–G9 erreicht; Cloud-OCR oder andere Dienste mit Dokumentversand; Embeddings/semantische Suche; SQLite-FTS5 (bleibt geparkt, Anlass laut Parkplatz nicht erfüllt: Suche 0,3 s bei 490 Seiten gemessen); KI-Seitenzusammenfassungen; neue Oberfläche.

**Anti-Ziele (Fehlschlag, auch wenn es technisch läuft):**
- Ein Flag oder OCR-Text wird als Formelfreigabe verstanden. Rohtext bleibt unverändert, OCR bleibt „OCR, ungeprüft“.
- Kernwerkzeug benötigt nach der Änderung mehr als `pypdfium2` und `Pillow`.
- Bestehende Sichtungen werden überschrieben oder ohne Hinweis ungültig.
- Echte Kursunterlagen gelangen ins Repository oder in die CI.
- Eine Verbesserung wird nur am synthetischen Satz belegt.

## 3. Randbedingungen

- Entwicklung nur in Feature-Branches mit Pull Request; `main` ist geschützt (Pflichtprüfungen Ubuntu/Windows, Python 3.12, gilt auch für Admins – siehe [Repository-Konfiguration](../../docs/repository-konfiguration.md)).
- Repository-Regeln aus `AGENTS.md`: `plugins/` nur über `scripts/plugin_paket.py`; danach `scripts/pruefsummen.py --fix` und erneut `plugin_paket.py`; Zeilenenden unverändert (`CHANGELOG.md`, `SKILL.md` CRLF; Skripte LF); `README.en.md` parallel zu `README.md`.
- Ausgabeformat (`Seitenindex.md`, `manifest.json`, `md/`, `bilder/`) ist stabil; jede Änderung braucht Versionshinweis und `check`-Kompatibilität mit Altbeständen.
- Zeitbudget 5–8 h/Woche. Jeder Schritt hat eine Zeitgrenze und eine Stoppregel.
- Lizenz: MIT. Übernommener Code aus `evidence-first` (MIT) behält seine Kopfzeile.

## 4. Ansätze und Entscheidungen

| Thema | Betrachtete Ansätze | Entscheidung | Grund |
| --- | --- | --- | --- |
| OCR | a) optionaler `--ocr`-Zweig sofort; b) erst Spike + Messung, dann ggf. optional; c) nicht verfolgen | **b** (vom Nutzer bestätigt) | Gewinn auf eigenen Formeln unbekannt; CPU-Laufzeit und Speicher unbekannt; Benchmarks sind Herstellerangaben |
| Umbenennung | a) zusammen mit Features; b) eigener PR | **b** | 75 Vorkommen in 28 Dateien; gemischte PRs erzeugen Konflikte |
| Spezifikation | a) Spec-Kit installieren; b) Spec-Kit-Dateischema ohne Installation; c) nur Vault | **b**, Entscheidungen zusätzlich im Vault (`40 Entscheidungen`) | Keine neue Abhängigkeit; Vault-Prüfung bleibt Quelle der Projektentscheidungen |
| Auswertung | a) eigenes Skript; b) `evidence-first/lib/scoring.py` übernehmen | **b** | getestete Kennzahlen (Top-k, Kappa, Block-Bootstrap), MIT |
| Formel-/Grafikerkennung | a) Schriftgröße + Grundlinie + Mathezeichen + Objektzählung (pdfium); b) Mathefont-Namen; c) OCR | **a** (Branch `feat/inhaltsarten`, ungemerged) | lokal, keine neue Abhängigkeit, 9 ms/Seite gemessen; b als spätere Verfeinerung |

## 5. Arbeitspakete

### A. Inhaltsarten-Flags (vorhanden, Branch `feat/inhaltsarten`)
`[Formel]` (Hoch-/Tiefstellung, Mathezeichen) und `[Grafik]` (Rasterbild > 2 % Seitenfläche oder Pfade ≥ max(15, 2 × Dokumentmedian)); diese Seiten werden vorab gerendert. **Merge erst nach Messung in Paket B** am realen Satz.

### B. Auswertung (`eval/`, nur Entwicklung, nicht im Plugin-Paket)
- `eval/scoring.py` + Test aus `evidence-first` 0.1.3 unverändert mit Kopfzeile.
- `eval/synthetisch.py`: erzeugt mit `reportlab` beschriftete Fälle (Hoch-/Tiefstellung, Bruch, Diagramm, Tabelle, Folienvorlage, Fußnote, Scan-Raster, Fließtext, arabischer und gemischtsprachiger Text, zweispaltige Seite).
- `eval/auswerten.py <sichtung> <labels.json> [fragen.json]`: Flag-Recall und -Präzision mit Zählungen, Top-1/Top-3-Fundstelle, Anteil korrekt „nicht gefunden“, Zeichen der Werkzeugausgaben je Frage; Vergleich zweier Sichtungen mit Block-Bootstrap über Dokumente.
- Lokaler Realsatz unter `eval/lokal/` (per `.gitignore` ausgeschlossen): gemischter Testsatz aus Z-Kriterien (Formelsammlung, Folien, Scan, Datenblatt), etwa 40 vom Nutzer beschriftete Seiten und 10 Fragen inkl. ≥ 1 ohne Fundstelle.
- **Vorab festgelegte Schwellen** (vor jedem Tuning, Änderungen nur mit Begründung im Vault):
  - Formel-Recall ≥ 0,95 am Realsatz (Sicherheit, Z2-Vorstufe); Präzision ≥ 0,50 (Leitplanke Bild-/Speicherkosten).
  - Grafik-Recall ≥ 0,90; Präzision ≥ 0,50.
  - Z3 ≥ 9/10; Z4: jede Frage ohne Fundstelle liefert „nicht gefunden“ + Suchgrenze.
  - E1 bleibt: ≤ 116 Zeichen pro Seite im Index am CuD-Referenzsatz.
- Goodhart-Schutz: Recall wird an Hand-Labels gemessen, nie an Flags einer anderen Version; Präzision als Gegenmaß gegen „alles markieren“.

### C. Umbenennung (eigener PR, Version 2.0.0)
- Nutzer wählt den Namen. Kriterien: Englisch, kebab-case, ≤ 3 Wörter, beschreibt seitengenaue lokale PDF-Nachschlagung, auf skills.sh nicht vergeben (`npx skills find`), keine Marke. Vorschläge: `pdf-page-index`, `pagewise-pdf`, `pdf-source-pages`.
- Umfang: alle Vorkommen außer historischen Release-Notizen (`docs/releases/*` und alte CHANGELOG-Einträge bleiben wörtlich), Plugin-/Marketplace-Namen, `.github/skills/<name>/`, Installer, `ARCHIVE.json`, Prüfsummen. Repository-Umbenennung auf GitHub macht der Nutzer (Admin-Recht); GitHub leitet alte URLs weiter.
- Migrationshinweis in README/CHANGELOG: neue Installationsbefehle, alte Installation entfernen. Werkzeugbefehle und Ausgabeformat bleiben unverändert.

### H. Robustheit und Sicherheit (neu, vor C)
- Fehlerhafte PDF (beschädigt, verschlüsselt, 0 Seiten): Manifesteintrag `{"pdf", "sha256", "fehler": "<Grund>"}`, Indexzeile „nicht lesbar: <Grund>“, `check` akzeptiert solche Einträge und meldet sie als WARNUNG; die anderen PDFs laufen weiter. Exit-Code ≠ 0, wenn mindestens eine PDF fehlschlug, damit Skripte es merken.
- Atomare Ausgabe: `extract` schreibt in `<ziel>.tmp-<pid>` und benennt erst nach erfolgreichem `check` um. Bei Abbruch bleibt das Ziel unberührt.
- Pixelobergrenze beim Rendern (z. B. 40 Megapixel je Bild; Übermaß → Fehlermeldung mit kleinerem zulässigem Maßstab).
- `docs/sicherheit.md`: Bedrohungsmodell (bösartige PDF, Prompt-Injection im Text, Pfadflucht, Ressourcenerschöpfung, Datenabfluss) mit vorhandenen Schutzmaßnahmen und Grenzen; Review mit `ecc:security-review`.

### D. Großbestände: Überblick und Gliederung (erweitert)
- Format 2: `Seitenindex.md` wird zum kurzen Überblick (je Dokument: Name, Seitenzahl, Anzahl Flags, Link, Gliederung aus Lesezeichen Ebenen 1–2) mit Ziel ≤ 3 000 Zeichen bei bis zu 50 Dokumenten; die Seitenzeilen wandern nach `index/<pdf>.md`. `check` liest Format 1 (Altbestand) und Format 2. Formatänderung → Hauptversion.
- `get_toc()` liefert Titel + Zielseite; ohne Lesezeichen keine Gliederung (Überschriften-Ersatz später).
- Messgrößen: Zeichen bis zur Fundstelle; Skalierungslauf mit 3 000 synthetischen Seiten als lokaler Regressionsschutz: `extract` ≤ 60 s, RAM ≤ 500 MB, `search` ≤ 2 s (Ausgangswerte 19,8 s / 123 MB / 0,83 s).
- E1 (≤ 116 Zeichen/Seite) gilt dann für `index/<pdf>.md`.

### E. Suche mit Teiltreffern
Bei `gesamt == 0` und ≥ 2 Suchwörtern: bis zu `limit` Seiten mit den meisten Wörtern, Feld `teiltreffer: true` und `fehlende_woerter`. Bestehende Felder unverändert. Messgröße: Suchaufrufe pro Frage am Fragensatz.

### F. OCR-Spike PaddleOCR-VL-1.8 (Wegwerfcode, Branch `spike/ocr-paddleocr-vl`)
- Läuft auf dem Rechner des Nutzers, nicht in der CI. Modell lokal (Apache-2.0); keine Cloud-API.
- Stufe 0 = pdfium-Rohtext, Stufe 1 = PaddleOCR-VL über `transformers` (CPU, sonst GPU falls vorhanden).
- 10 Testseiten aus einem ungesehenen Dokument (Formeln, Tabelle, ein Scan); vor dem Lauf eingefroren.
- Erfolg nur wenn alle gelten: Formelfehler je Seite gegenüber Original mindestens halbiert **und** absolut ≥ 1 weniger; 0 erfundene Inhalte; ≤ 60 s/Seite; Spitzen-RAM passt auf das Gerät. Stoppregel: 2 h Nutzerzeit.
- Bei Erfolg Folgespezifikation 002 (optionaler Zweig `--ocr`, separate Ausgabe `ocr/`, eigene `requirements-ocr.txt`, CI mit Attrappe). Bei Misserfolg: Ergebnis im Vault, Thema geparkt.

### G. Abschluss
Agent-Endabnahme Z1–Z4 in mindestens einer Zielumgebung mit Werkzeugprotokoll (E6 teilweise), Release über bestehende Release-Action.

## 6. Werkzeuge und Skills je Schritt

| Zweck | Skill / Werkzeug |
| --- | --- |
| Plan, TDD, Branch-Abschluss | `superpowers:writing-plans`, `superpowers:test-driven-development`, `superpowers:finishing-a-development-branch` |
| Review je PR | `ecc:python-review` (Python), `ecc:code-review`, `ecc:security-review` nur für Pfad-/Dateizugriffe |
| SKILL.md-Qualität | `ecc:skill-comply` / `ecc:skill-health` |
| Messung | `evidence-first` (`evaluation.md`, `lib/scoring.py`) |
| Spezifikation → Issues | Spec-Kit-Schema; Issues per `gh api` (optional `github/awesome-copilot@create-github-issues-for-unmet-specification-requirements`, offizielle Quelle, ~9 K Installationen – nur installieren, wenn manuelles Anlegen zu aufwendig) |
| Namenssuche | `find-skills` (`npx skills find <name>`) |

Kostenhinweis: keine zusätzlichen Skills installieren, solange `gh api` und vorhandene Skills reichen.

## 7. Vom Planer entschieden (zur Kontrolle durch den Nutzer)

1. **Merge-Regel für A:** Ziel Formel-Recall ≥ 0,95. Darunter höchstens zwei Nachbesserungsrunden (Zeitgrenze 2 h). Danach wird A trotzdem gemergt, wenn die Präzision ≥ 0,50 ist und keine bestehende Prüfung bricht. Der gemessene Recall steht dann in CHANGELOG und Vault, denn ohne A liegt der Recall bei 0.
2. **CI:** Die Unit-Tests in `eval/` und die synthetische Auswertung mit ihren Schwellen laufen in `checks.yml`. Der Realsatz läuft nur lokal.
3. **Integrität und Paket:** Neue `eval/*.py` kommen in `SHA256SUMS`. Release-ZIP und Plugin-Paket enthalten `eval/` nicht; das bleibt so, weil Release-Action und `plugin_paket.py` nur `SKILL.md`, `LICENSE`, `scripts/`, `references/` und `ARCHIVE.json` übernehmen.
4. **Versionen:** A → 1.7.0; H → 1.8.0; B ohne Release; C + D → 2.0.0 (neuer Name und Indexformat 2 in einer Hauptversion, damit Nutzer nur einmal umstellen); E → 2.1.0.
5. **Reihenfolge der PRs:** Spezifikation/Plan → B → A (nach Messung) → H → C → D → E → F → G. Messung vor jedem Merge; Robustheit vor allem anderen, weil ein Abbruch das Vertrauen am stärksten beschädigt; Umbenennung vor neuen Features.
6. **OCR-Rang:** Da Scans ausdrücklich zum Inhalt gehören, ist F nicht mehr optional, sondern „später empfohlen“. Die Messregeln aus §5F bleiben unverändert.

## 7a. Offen für den Umsetzenden

Datei- und Funktionsnamen in `eval/`, genaue Labelstruktur, Darstellung der Gliederung im Index (solange `check` sie validiert und E1 hält), Reihenfolge innerhalb eines Pakets.

## 8. Entscheidungen des Nutzers, die noch ausstehen

1. Neuer Name (vor Paket C).
2. Beschriftung des lokalen Realsatzes (vor Merge von A).
3. Gerät für den OCR-Spike (CPU/GPU, RAM) (vor Paket F).
