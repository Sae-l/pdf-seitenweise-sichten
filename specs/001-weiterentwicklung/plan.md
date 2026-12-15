# Weiterentwicklung 001 – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein Werkzeug, dem jeder Nutzer bei PDFs jeder Größe und jedes Inhalts vertrauen kann: erst messbar machen (B), dann genauer (A), robust und sicher (H), umbenennen (C), große Bestände klein halten (D), Suche verbessern (E), OCR nur nach bestandener Messung (F).

**Architecture:** Kernwerkzeug `scripts/sichtung.py` bleibt eine Datei mit `pypdfium2` + `Pillow`. Messung lebt getrennt in `eval/` (nur Entwicklung, nicht im Release-ZIP oder Plugin-Paket) und nutzt `evidence-first/lib/scoring.py`. Jedes Paket = eigener Branch + PR auf das geschützte `main`.

**Tech Stack:** Python 3.12 (CI), Standardbibliothek `unittest`, `pypdfium2`, `Pillow`, `reportlab` (nur Tests), GitHub Actions.

**Spec:** [spec.md](spec.md)

## Global Constraints

- Nie auf `main` arbeiten; Branch-Namen `feat/…`, `fix/…`, `docs/…`, `spike/…`; Merge nur per PR mit grüner CI (Ubuntu + Windows).
- Kernwerkzeug: keine neue Laufzeitabhängigkeit außer `pypdfium2` und `Pillow`.
- Nach Änderungen an `SKILL.md`, `scripts/`, `references/`, `ARCHIVE.json`: `python scripts/plugin_paket.py` → `python scripts/pruefsummen.py --fix` → erneut `python scripts/plugin_paket.py`; `plugins/` nie von Hand.
- Neue versionierte Dateien zuerst als Zeile in `SHA256SUMS` eintragen, dann `pruefsummen.py --fix`.
- Zeilenenden unverändert (`.gitattributes: * -text`): `CHANGELOG.md`, `SKILL.md` CRLF; Python LF.
- Keine Kursunterlagen oder echte Sichtungen ins Repository; Tests nutzen synthetische PDFs (`reportlab`).
- `CHANGELOG.md` → „Unveröffentlicht“; `README.en.md` parallel zu `README.md`.
- Schwellen aus spec.md §5B gelten wörtlich: Formel-Recall ≥ 0,95, Präzision ≥ 0,50; Grafik-Recall ≥ 0,90, Präzision ≥ 0,50; Z3 ≥ 9/10; E1 ≤ 116 Zeichen/Seite.
- Zeitbudget 5–8 h/Woche; jede Phase hat eine Stoppregel.

## Review Focus

1. Label verweist auf PDF/Seite, die nicht im Manifest steht (Tippfehler) → klarer Fehler mit Name und Seite, nie stilles „falsch negativ“. Test in Task 2.
2. Label auf ein byte-identisches Duplikat (`duplicate_of`, ohne `page_index`) → wird auf das Original abgebildet. Test in Task 2.
3. Keine positiven Labels für ein Flag → Recall `None`, kein `ZeroDivisionError`; Schwellenprüfung meldet „nicht messbar“ statt „bestanden“. Tests in Tasks 2 und 5.
4. PDF-Namen mit Umlauten/Leerzeichen und unterschiedlicher Unicode-Normalform (macOS NFD vs. NFC) → gleiche Zuordnung. Test in Task 2.
5. Frage ohne erwartete Fundstelle, aber `seiten_ausgeblendet > 0` → zählt nicht als korrekt „nicht gefunden“, sondern als „Suchgrenze“. Test in Task 4.

---

## Fahrplan (alle Pakete)

| # | Was | Wie | Warum | Wann (Aufwand) | Fertig, wenn |
| --- | --- | --- | --- | --- | --- |
| 0 | Spezifikation und Plan mergen | PR `docs/plan-weiterentwicklung`; Eintrag in `Obsidian-Plan/40 Entscheidungen.md`; Issues pro Paket per `gh api` | gemeinsame, prüfbare Grundlage | jetzt (0,5 h) | PR gemergt, 7 Issues (A–G) verlinken spec.md |
| 1 | **B Auswertung** | Tasks 1–6 unten | ohne Messung kein belegter Fortschritt | Woche 1 (4–5 h) | CI führt Auswertungstests und synthetischen Bericht aus |
| 2 | B Realsatz messen | Task 7 unten (Nutzer beschriftet) | synthetisch allein ist Anti-Ziel | Woche 2 (2 h Nutzer) | Bericht für `main` und `feat/inhaltsarten` im Vault `20 Ist-Stand und Messung` |
| 3 | **A Flags mergen** | `feat/inhaltsarten` auf `main` aufsetzen, Messung aus 2 anhängen, Merge-Regel spec §7.1, CI-Schritt `--schwellen` aktivieren | Z2-Risiko `mc² → mc2` | Woche 2 (1–2 h) | PR gemergt, Recall/Präzision im CHANGELOG, Version 1.7.0 |
| 4 | **H Robustheit + Sicherheit** | eigener Detailplan (TDD); Fehlereinträge statt Abbruch, atomare Ausgabe über `<ziel>.tmp-<pid>`, Pixelobergrenze, `docs/sicherheit.md`, Review `ecc:security-review` | eine kaputte PDF stoppt heute den ganzen Ordner (gemessen) | Woche 3 (3 h) | Test: Ordner mit intakter, abgeschnittener, verschlüsselter und leerer PDF → intakte indiziert, 3 Fehler mit Grund, Exit ≠ 0, kein Restordner; 1.8.0 |
| 5 | Namen festlegen | Nutzer wählt; `npx skills find <name>` gegen Kollision | Voraussetzung für C | Woche 3 (0,5 h) | Name im Vault `40 Entscheidungen` |
| 6 | **C Umbenennung** | eigener Detailplan; `git grep` aller Vorkommen außer `docs/releases/*` und alten CHANGELOG-Einträgen; Nutzer benennt GitHub-Repo um | englischer Name, Auffindbarkeit | Woche 4 (2 h) | `plattformtest.py` grün, Installation per neuem Marketplace-Namen in Claude Code geprüft |
| 7 | **D Großbestände** | eigener Detailplan; Indexformat 2 (Überblick + `index/<pdf>.md`), `PdfDocument.get_toc()` Ebenen 1–2, Skalierungslauf 3 000 Seiten | 3 000 Seiten erzeugen heute einen Index von 335 062 Zeichen (gemessen) | Woche 4–5 (3 h) | Überblick ≤ 3 000 Zeichen; `check` liest Format 1 und 2; extract ≤ 60 s, RAM ≤ 500 MB, search ≤ 2 s; zusammen mit C als 2.0.0 |
| 8 | **E Teiltreffer** | eigener Detailplan; Felder `teiltreffer`, `fehlende_woerter` | weniger Suchaufrufe pro Frage | Woche 5 (1,5 h) | Suchaufrufe/Frage am Fragensatz nicht schlechter, Z4 weiter erfüllt; 2.1.0 |
| 9 | **F OCR-Spike** | Wegwerfskript im Branch `spike/ocr-paddleocr-vl`, nur Nutzerrechner | Scans gehören zum Ziel; Nutzen von PaddleOCR-VL unbelegt | Woche 6 (2 h, Stopp danach) | Ergebnis gegen spec §5F im Vault; bei Erfolg Spezifikation 002 |
| 10 | **G Endabnahme** | Z1–Z4 mit Werkzeugprotokoll in einer Zielumgebung; Release-Action | Z1–Z4 bisher ungemessen | Woche 7 (2 h) | Release veröffentlicht, Nachweis im Vault |

**Jetzt nötig:** 0–4 · **Später empfohlen:** 5–10 · **Optional:** – · **Geparkt:** andere Dateiformate (Anlass: G1–G9 erreicht), SQLite-FTS5 (Anlass: search > 2 s im Skalierungslauf), Mathefont-Erkennung, Überschriften-Gliederung ohne Lesezeichen, kompaktes JSON (−15 % Suchausgabe gemessen).

**Stoppregeln:** Paket überschreitet Aufwand um 50 % → anhalten, im Vault begründen, neu planen. Schwelle zweimal verfehlt → Ergebnis dokumentieren, nicht weiter tunen (spec §7.1).

---

## Paket B: Auswertung (`eval/`) – Detailtasks

Branch: `feat/auswertung` von `main`. Tests: `python -m unittest discover -s eval/tests -t .`

### Task 1: Kennzahlen aus evidence-first übernehmen

**Files:**
- Create: `eval/__init__.py` (leer), `eval/scoring.py`, `eval/tests/__init__.py` (leer), `eval/tests/test_scoring.py`
- Modify: `.gitignore`, `.github/workflows/checks.yml`, `SHA256SUMS`

**Interfaces:**
- Produces: `eval.scoring.paired_bootstrap(diffs, n_boot=2000, seed=0, block=1, level=0.95)`, `eval.scoring.top_k_hit(ranked, truth, k)` – unverändert aus evidence-first 0.1.3.

- [ ] **Step 1:** `lib/scoring.py` und `lib/tests/test_scoring.py` aus evidence-first 0.1.3 kopieren; Kopfzeile `# evidence-first 0.1.3 | MIT | lib/scoring.py` bleibt; im Test nur den Import auf `from eval import scoring` ändern.
- [ ] **Step 2:** `python -m unittest discover -s eval/tests -t .` → Erwartet: `OK`.
- [ ] **Step 3:** `.gitignore` um `eval/lokal/` ergänzen; in `checks.yml` nach „Selbsttest“ Schritt `Auswertung testen` mit `python -m unittest discover -s eval/tests -t .`; im Syntax-Check das Ordner-Tupel um `'eval'` und `'eval/tests'` erweitern; neue `.py`-Dateien in `SHA256SUMS` eintragen, `python scripts/pruefsummen.py --fix`.
- [ ] **Step 4:** `python scripts/pruefsummen.py` → `Prüfsummen: PASS`.
- [ ] **Step 5:** Commit `feat: Kennzahlen aus evidence-first für eval/`.

### Task 2: Flag-Metriken gegen Hand-Labels

**Files:**
- Create: `eval/metriken.py`, `eval/tests/test_metriken.py`

**Interfaces:**
- Consumes: `manifest.json` (Liste von Dokumenten; `page_index[].flags: list[str]`; Duplikate mit `duplicate_of` ohne `page_index`).
- Produces: `lade_labels(pfad: Path) -> list[dict]` (Schema `{"pdf": str, "seite": int, "formel": bool, "grafik": bool}`); `flag_metriken(sichtung: Path, labels: list[dict], flag: str) -> dict` mit `tp, fp, fn, tn, recall, praezision` (`recall`/`praezision` = `None` bei Nenner 0). Zuordnung Flag ↔ Label: `"Formel"` ↔ `"formel"`, `"Grafik"` ↔ `"grafik"`.

- [ ] **Step 1: Failing Tests** in `eval/tests/test_metriken.py` (Manifest als kleines JSON im Temp-Ordner, kein PDF nötig):
  - `test_zaehlt_tp_fp_fn_tn`: 4 Seiten, Flags `[["Formel"], ["Formel"], [], []]`, Labels formel `[True, False, True, False]` → `tp=1, fp=1, fn=1, tn=1, recall=0.5, praezision=0.5`.
  - `test_unbekannte_seite_ist_fehler`: Label `{"pdf": "A.pdf", "seite": 9}` bei 4 Seiten → `ValueError`, Meldung enthält `"A.pdf"` und `"9"`.
  - `test_duplikat_auf_original`: Label auf `Kopie.pdf` (`duplicate_of: "A.pdf"`) zählt wie `A.pdf`.
  - `test_keine_positiven_recall_none`: alle Labels `formel=False` → `recall is None`.
  - `test_unicode_normalform`: Manifestname NFC `"Übung 1.pdf"`, Label NFD → gleiche Zuordnung.
- [ ] **Step 2:** Tests ausführen → FAIL (`ModuleNotFoundError: eval.metriken`).
- [ ] **Step 3:** `lade_labels` und `flag_metriken` umsetzen; Namen mit `unicodedata.normalize("NFC", …)` vergleichen.
- [ ] **Step 4:** Tests → `OK`.
- [ ] **Step 5:** Commit `feat: Flag-Recall und -Präzision gegen Labels`.

### Task 3: Synthetischer Testsatz mit Labels

**Files:**
- Create: `eval/synthetisch.py`, `eval/tests/test_synthetisch.py`

**Interfaces:**
- Produces: `erzeuge(ziel: Path) -> tuple[Path, list[dict], list[dict]]` – schreibt PDFs nach `ziel/pdfs/` sowie `ziel/labels.json` und `ziel/fragen.json`; liefert `(pdf_ordner, labels, fragen)` im Schema aus Task 2 bzw. Task 4.

- [ ] **Step 1: Failing Test** `test_faelle_vollstaendig`: `erzeuge(tmp)` liefert je genau eine gelabelte Seite für: Hochstellung, Tiefstellung, Bruch (Bruchstrich als Pfad), Mathezeichen `∫`, Diagramm (≥ 60 Pfade), Tabelle (Gitterlinien), Rasterbild > 2 % Seitenfläche, Folienvorlage (20 Pfade auf jeder Seite, `grafik=False`), hochgestellte Fußnote (`formel=False`, bekannter Fehlalarm), reiner Fließtext, arabischer Text (eingebettete TTF mit arabischen Glyphen, z. B. DejaVu Sans), gemischt Deutsch/Arabisch, zweispaltige Seite; mindestens zwei Dokumente; mindestens eine Frage mit arabischem Suchwort; jede PDF öffnet mit `pypdfium2`; mindestens 3 Fragen, davon 1 mit `erwartet: null`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Mit `reportlab` umsetzen (Muster: `scripts/selbsttest.py`, Block „Inhaltsarten“ im Branch `feat/inhaltsarten`).
- [ ] **Step 4:** → `OK`.
- [ ] **Step 5:** Commit `feat: synthetischer Auswertungssatz`.

### Task 4: Fragen-Metriken (Z3, Z4, Ausgabegröße)

**Files:**
- Modify: `eval/metriken.py`, `eval/tests/test_metriken.py`

**Interfaces:**
- Consumes: `scripts/sichtung.py: suche(ordner, suchtext, limit=5, offset=0, mit_antworten=False) -> dict` (Felder `gesamt`, `treffer[{pdf, pdf_seite, …}]`, `seiten_ausgeblendet`), Import über `sys.path` auf `scripts/`.
- Produces: Fragen-Schema `{"frage": str, "suche": str, "erwartet": {"pdf": str, "seite": int} | null}`; `fragen_metriken(sichtung: Path, fragen: list[dict]) -> dict` mit `top1, top3, n_mit_fundstelle, nicht_gefunden_korrekt, suchgrenze, n_ohne_fundstelle, zeichen_median` (Zeichen = Länge der kompakten JSON-Suchausgabe).

- [ ] **Step 1: Failing Tests** (kleine `extract`-Sichtung aus synthetischen Seiten):
  - `test_top1_und_top3`: erwartete Seite auf Rang 1 → `top1 == 1`; auf Rang 2 → `top1 == 0`, `top3 == 1`.
  - `test_nicht_gefunden_korrekt`: `erwartet: null`, `gesamt == 0`, `seiten_ausgeblendet == 0` → `nicht_gefunden_korrekt == 1`.
  - `test_suchgrenze_nicht_als_korrekt`: `erwartet: null`, `gesamt == 0`, `seiten_ausgeblendet > 0` (Seite mit „Lösungen:“) → `nicht_gefunden_korrekt == 0`, `suchgrenze == 1`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Umsetzen; Rang über `scoring.top_k_hit` mit Liste aus `(pdf, pdf_seite)`.
- [ ] **Step 4:** → `OK`.
- [ ] **Step 5:** Commit `feat: Fundstellen- und Nicht-gefunden-Metriken`.

### Task 5: Bericht, Schwellen und CI-Lauf

**Files:**
- Create: `eval/auswerten.py`, `eval/tests/test_auswerten.py`
- Modify: `.github/workflows/checks.yml`, `SHA256SUMS`, `CONTRIBUTING.md` (Abschnitt „Messen“), `CHANGELOG.md`

**Interfaces:**
- Consumes: Tasks 2–4.
- Produces: CLI `python eval/auswerten.py <sichtung> <labels.json> [--fragen fragen.json] [--vergleich bericht.json] [--schwellen]` → Bericht-JSON `{"formel": {...}, "grafik": {...}, "fragen": {...}, "index_zeichen_pro_seite": float, "schwellen": {"bestanden": bool, "verfehlt": [str], "nicht_messbar": [str]}}`; Exit 1 nur bei `--schwellen` und nichtleerem `verfehlt`. `vergleiche(a: dict, b: dict) -> dict` mit Differenz und 95-%-Intervall über `scoring.paired_bootstrap`, Dokumente als unabhängige Einheiten (Bericht enthält dafür `je_dokument`). Konstante `SCHWELLEN` mit den Werten aus den Global Constraints.

- [ ] **Step 1: Failing Tests:** `test_schwelle_verfehlt_exit_1` (Formel-Recall 0,5 → Exit 1, `"formel.recall"` in `verfehlt`); `test_nicht_messbar_kein_bestanden` (keine positiven Labels → Eintrag in `nicht_messbar`, `bestanden` false); `test_vergleich_intervall` (Differenz +0,5 in jedem Dokument → Intervall enthält 0,5).
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Umsetzen.
- [ ] **Step 4:** → `OK`. Lokal zusätzlich: synthetischen Satz erzeugen, `python scripts/sichtung.py extract <tmp>/pdfs <tmp>/sichtung`, `python eval/auswerten.py <tmp>/sichtung <tmp>/labels.json --fragen <tmp>/fragen.json`. CI-Schritt in B **ohne** `--schwellen` (auf `main` fehlen die Flags noch); `--schwellen` wird in Paket A aktiviert.
- [ ] **Step 5:** `CONTRIBUTING.md` „Messen“ (Befehle; `eval/lokal/` bleibt lokal), CHANGELOG-Eintrag, `SHA256SUMS` + `pruefsummen.py --fix`; alle CI-Befehle aus `AGENTS.md` grün.
- [ ] **Step 6:** Commit `feat: Auswertungsbericht mit Schwellen`; PR öffnen; Review mit `ecc:python-review` und `ecc:code-review`.

### Task 6: Basismessung synthetisch

- [ ] **Step 1:** Bericht für `main` und `feat/inhaltsarten` auf dem synthetischen Satz erzeugen; `--vergleich` ausführen.
- [ ] **Step 2:** Zahlen, Befehle und Commit-SHAs in `Obsidian-Plan/20 Ist-Stand und Messung.md` als Abschnitt „Messung 001 synthetisch“; `python Obsidian-Plan/Pruefung/vault_pruefen.py` → grün.
- [ ] **Step 3:** Commit `docs: synthetische Basismessung 001`.

### Task 7: Realsatz (Nutzer, lokal)

- [ ] **Step 1 (Nutzer):** In `eval/lokal/pdfs/` den gemischten Testsatz ablegen (Formelsammlung, Folien, Scan, Datenblatt) und vor der Messung einfrieren.
- [ ] **Step 2 (Nutzer):** `eval/lokal/labels.json` für ~40 Seiten (≥ 10 mit Formel, ≥ 8 mit Grafik) und `eval/lokal/fragen.json` mit 10 Fragen, mindestens eine ohne Fundstelle; Beschriftung am gerenderten Seitenbild.
- [ ] **Step 3:** Beide Stände in neue Ordner extrahieren; Bericht + Vergleich; Zahlen (ohne Kursinhalte) in Vault „Messung 001 real“.
- [ ] **Step 4:** Entscheidung für A nach spec §7.1 im Vault festhalten.
