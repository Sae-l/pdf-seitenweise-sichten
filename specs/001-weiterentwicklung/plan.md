# PageCite 001 – Umsetzungsplan

> Historical planning notes, German, not maintained. Current documentation: README.md and SKILL.md in the repository root.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein PDF-Werkzeug, dem jeder Nutzer bei beliebiger Größe und beliebigem Inhalt vertrauen kann – genauer (A), messbar (B), robust und sicher (H), international (C), sparsam bei Großbeständen (D, E), OCR nur nach Messung (F).

**Architecture:** `scripts/sichtung.py` bleibt eine Datei mit `pypdfium2` + `Pillow`. Messung liegt in `eval/` (nicht im Release-ZIP, nicht im Plugin-Paket). Jedes Paket = eigener Branch + PR auf das geschützte `main`.

**Tech Stack:** Python 3.12, `unittest`, `pypdfium2`, `Pillow`, `reportlab` (nur Tests/Generator), GitHub Actions.

**Spec:** [spec.md](spec.md)

## Global Constraints

- Nie auf `main` arbeiten; Branches `feat/…`, `fix/…`, `docs/…`, `spike/…`; Merge nur per PR mit grüner CI (Ubuntu + Windows).
- Kernwerkzeug ohne neue Laufzeitabhängigkeit.
- Nach Änderungen an `SKILL.md`, `scripts/`, `references/`, `ARCHIVE.json`: `python scripts/plugin_paket.py` → `python scripts/pruefsummen.py --fix` → `python scripts/plugin_paket.py`.
- Neue versionierte Dateien zuerst in `SHA256SUMS` eintragen, dann `pruefsummen.py --fix`.
- Zeilenenden unverändert: `CHANGELOG.md`, `SKILL.md` CRLF; Python LF.
- Keine echten Unterlagen und keine DocLayNet-Dateien im Repository (`eval/lokal/` in `.gitignore`).
- Schwellen wörtlich aus spec §5B.
- Passwörter nie als CLI-Argument, nie in Manifest, Index oder Ausgabe.

## Review Focus

1. Label verweist auf PDF/Seite außerhalb des Manifests → klarer Fehler mit Name und Seite, nie stilles „falsch negativ“ (Task B1).
2. Label auf byte-identisches Duplikat (`duplicate_of`) → zählt wie das Original (Task B1).
3. Keine positiven Labels → Recall `None`; `--schwellen` meldet „nicht messbar“, nie „bestanden“ (Task B1).
4. PDF-Namen mit Umlauten in NFC/NFD → gleiche Zuordnung (Task B1).
5. Frage ohne Fundstelle bei `seiten_ausgeblendet > 0` → „Suchgrenze“, nicht „korrekt nicht gefunden“ (Task B3).

---

## Fahrplan

| # | Was | Wie | Warum | Wann | Fertig, wenn |
| --- | --- | --- | --- | --- | --- |
| 0 | Spec + Plan mergen | PR `docs/plan-weiterentwicklung`; Entscheidungen in `Obsidian-Plan/40 Entscheidungen.md`; Issues A–G per `gh api` | gemeinsame Grundlage | jetzt, 0,5 h | PR gemergt, Issues verlinken spec.md |
| 1 | **A Flags** | Tasks A1–A2 | Rang 1 im Schaden: `mc² → mc2` | Woche 1, 1 h | PR #27 gemergt ✅; Release 1.7.0 ✅ |
| 2 | **B Auswertung** | Tasks B1–B5 | Fortschritt belegen, Schwellen kalibrieren | Woche 1–2, 5 h | CI führt synthetische Auswertung mit `--schwellen` aus; DocLayNet-Bericht im Vault |
| 3 | **H Robustheit + Sicherheit** | eigener Detailplan (TDD) nach spec §5H | Rang 2 im Schaden: Abbruch | Woche 3, 3 h | Testordner mit intakter, abgeschnittener, verschlüsselter (mit/ohne Passwort) und leerer PDF: intakte + entschlüsselte indiziert, Rest als Fehler, Exit ≠ 0, kein Restordner; 1.8.0 |
| 4 | **C PageCite + Englisch** | eigener Detailplan; Nutzer benennt Repo um | Name früh, solange keine Nutzer betroffen | Woche 4, 2–3 h | `plattformtest.py` grün; Installation über neuen Marketplace-Namen in Claude Code geprüft; 2.0.0 — PR #30 gemergt ✅, Installationstest offen |
| 5 | **D Überblick** | eigener Detailplan; `Ueberblick.md`, `get_toc()`, Kürzungsreihenfolge spec §5D | 3 000 Seiten → 335 062 Zeichen Index | Woche 5, 2 h | Worst-Case-Test (500 Dokumente, lange Namen, 40 Lesezeichen) ≤ 3 000 Zeichen; Skalierungslauf innerhalb der Grenzen; 2.1.0 |
| 6 | **E Teiltreffer** | eigener Detailplan | weniger Suchaufrufe | Woche 5, 1,5 h | Suchaufrufe/Frage nicht schlechter, Z4 erfüllt; 2.2.0 |
| 7 | **F OCR-Spike** | Branch `spike/ocr-paddleocr-vl`, Nutzerrechner | Scans gehören zum Ziel | Woche 6, 2 h, dann Stopp | Ergebnis im Vault; bei Erfolg Spezifikation 002 |
| 8 | **G Endabnahme** | Z1–Z4 mit Werkzeugprotokoll; Release | Z1–Z4 bisher ungemessen | Woche 7, 2 h | Release veröffentlicht, Nachweis im Vault |

**Jetzt nötig:** 0–3 · **Später empfohlen:** 4–8 · **Geparkt:** andere Formate, SQLite-FTS5, Mathefont-Erkennung, Überschriften-Gliederung ohne Lesezeichen, Passwort je Datei, kompaktes JSON.

**Stoppregeln:** Aufwand +50 % → anhalten, im Vault begründen, neu planen. Schwelle nach zwei Nachbesserungsrunden verfehlt → Messwert dokumentieren, nicht weiter tunen.

---

## Paket A: Flags fertigstellen (Branch `feat/inhaltsarten`)

### Task A1: Branch auf aktuellen Stand und Commit
- [x] **Step 1:** `git rebase main` (falls `main` neuer); Konflikte nur in `SHA256SUMS`/`ARCHIVE.json` durch erneutes `plugin_paket.py` → `pruefsummen.py --fix` → `plugin_paket.py` lösen.
- [x] **Step 2:** Alle Prüfungen aus `AGENTS.md` → jeweils OK/PASS.
- [ ] **Step 3:** CHANGELOG-Eintrag um Version `1.7.0` ergänzen, `docs/releases/v1.7.0.md` anlegen (Muster `v1.6.1.md`), README/README.en Versionsangaben – eigener kleiner PR `docs/release-1.7.0`.
- [x] **Step 4:** Commit `feat: Flags [Formel] und [Grafik] mit Vorab-Rendern`.

### Task A2: PR und Review
- [x] **Step 1:** Push, PR #27 gegen `main`; Review mit `ecc:python-review` und `ecc:code-review`; Befunde behoben (Zeilenbedingung, 8 %-Versatz, Pfad-Obergrenze 60, Hintergrundbilder, µ/Ω, `--alt`-Rücksetzung).
- [x] **Step 2:** CI grün auf Ubuntu und Windows → Merge (16.12.2026).
- [ ] **Step 3:** Release über Release-Action (`v1.7.0`), danach Download- und Byte-Vergleich laut `docs/repository-konfiguration.md`.

---

## Paket B: Auswertung (Branch `feat/auswertung`)

Tests: `python -m unittest discover -s eval -p "test_*.py"`

### Task B1: Flag-Metriken

**Files:** Create `eval/messen.py`, `eval/test_messen.py`

**Interfaces:**
- Produces: Label-Schema `{"pdf": str, "seite": int, "formel": bool, "grafik": bool}`; `flag_metriken(sichtung: Path, labels: list[dict], flag: str) -> dict` mit `tp, fp, fn, tn, recall, praezision` (`None` bei Nenner 0); `"Formel"` ↔ `"formel"`, `"Grafik"` ↔ `"grafik"`.

- [ ] **Step 1: Failing Tests** (Manifest als kleines JSON im Temp-Ordner):
  - `test_zaehlt_tp_fp_fn_tn`: Flags `[["Formel"], ["Formel"], [], []]`, Labels `[True, False, True, False]` → `tp=1, fp=1, fn=1, tn=1, recall=0.5, praezision=0.5`.
  - `test_unbekannte_seite_ist_fehler`: `{"pdf": "A.pdf", "seite": 9}` bei 4 Seiten → `ValueError` mit `"A.pdf"` und `"9"`.
  - `test_duplikat_auf_original`: Label auf `Kopie.pdf` (`duplicate_of: "A.pdf"`) zählt wie `A.pdf`.
  - `test_keine_positiven_recall_none`: alle `formel=False` → `recall is None`.
  - `test_unicode_normalform`: Manifest NFC `"Übung 1.pdf"`, Label NFD → gleiche Zuordnung.
- [ ] **Step 2:** → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3:** Umsetzen; Namen mit `unicodedata.normalize("NFC", …)` vergleichen.
- [ ] **Step 4:** → `OK`.
- [ ] **Step 5:** `.gitignore` + `eval/lokal/`; `SHA256SUMS`-Zeilen; `checks.yml`: Schritt „Auswertung testen“ mit obigem Testbefehl, Syntax-Check-Tupel um `'eval'`; `pruefsummen.py --fix`. Commit `feat: Flag-Metriken für die Auswertung`.

### Task B2: Synthetischer Generator

**Files:** Create `eval/synthetisch.py`, `eval/test_synthetisch.py`

**Interfaces:**
- Produces: `erzeuge(ziel: Path) -> tuple[Path, list[dict], list[dict]]` → `(pdf_ordner, labels, fragen)`; schreibt zusätzlich `ziel/labels.json`, `ziel/fragen.json`.

- [ ] **Step 1: Failing Test** `test_faelle_vollstaendig`: je eine gelabelte Seite für Hochstellung, Tiefstellung, Bruch (Pfad-Bruchstrich), `∫`, Diagramm (≥ 60 Pfade), Tabelle (Gitter), Rasterbild > 2 %, Folienvorlage (20 Pfade je Seite, `grafik=False`), Fußnote hochgestellt (`formel=False`), Fließtext, zweispaltig; Arabisch und Deutsch/Arabisch, wenn eine TTF mit arabischen Glyphen gefunden wird (DejaVu Sans unter Linux, Arial unter Windows), sonst als übersprungen gemeldet; ≥ 2 Dokumente; ≥ 4 Fragen, ≥ 1 mit `erwartet: null`, ≥ 1 mit arabischem Suchwort, falls Arabisch erzeugt.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Mit `reportlab` umsetzen (Muster: Block „Inhaltsarten“ in `scripts/selbsttest.py`).
- [ ] **Step 4:** → `OK`.
- [ ] **Step 5:** Commit `feat: synthetischer Auswertungssatz`.

### Task B3: Fragen-Metriken, Bericht und Schwellen

**Files:** Modify `eval/messen.py`, `eval/test_messen.py`, `.github/workflows/checks.yml`, `CONTRIBUTING.md`, `CHANGELOG.md`

**Interfaces:**
- Consumes: `scripts/sichtung.py: suche(ordner, suchtext, limit=5, offset=0, mit_antworten=False) -> dict` (Import über `sys.path`).
- Produces: Fragen-Schema `{"frage": str, "suche": str, "erwartet": {"pdf": str, "seite": int} | null}`; `fragen_metriken(sichtung, fragen) -> dict` mit `top1, top3, n_mit_fundstelle, nicht_gefunden_korrekt, suchgrenze, n_ohne_fundstelle, zeichen_median`; CLI `python eval/messen.py <sichtung> <labels.json> [--fragen F] [--schwellen synthetisch|doclaynet]` → Bericht-JSON mit `formel`, `grafik`, `fragen`, `index_zeichen_pro_seite`, `schwellen: {bestanden, verfehlt, nicht_messbar}`; Exit 1 nur mit `--schwellen` bei nichtleerem `verfehlt`.

- [ ] **Step 1: Failing Tests:** `test_top1_und_top3`; `test_nicht_gefunden_korrekt`; `test_suchgrenze_nicht_als_korrekt` (Seite mit „Lösungen:“); `test_schwelle_verfehlt_exit_1`; `test_nicht_messbar_kein_bestanden`.
- [ ] **Step 2:** → FAIL.
- [ ] **Step 3:** Umsetzen; Schwellen als Konstante je Profil (`synthetisch`: Formel-Recall 0,95; `doclaynet`: 0,80; übrige Werte gleich, spec §5B).
- [ ] **Step 4:** → `OK`.
- [ ] **Step 5:** CI-Schritt: Satz erzeugen → `sichtung.py extract` → `messen.py … --schwellen synthetisch`. `CONTRIBUTING.md` Abschnitt „Messen“, CHANGELOG. Commit `feat: Auswertungsbericht mit Schwellen`.

### Task B4: DocLayNet-Adapter

**Files:** Create `eval/doclaynet.py`, `eval/test_doclaynet.py`

**Interfaces:**
- Consumes: lokaler Ordner mit Einzelseiten-PDFs aus `DocLayNet_extra` und den COCO-Annotationen des Test-Splits.
- Produces: `stichprobe(quelle: Path, ziel: Path, n: int = 300, seed: int = 0) -> tuple[Path, list[dict], list[dict]]` im Schema von B2/B3; Fragen aus Section-header-Texten (erwartete Seite) und je 10 % Fragen mit Zufallswörtern (`erwartet: null`).

- [ ] **Step 1: Failing Test** mit einer selbst erzeugten Mini-COCO-Datei (2 Seiten, Kategorien Formula/Picture/Section-header) und zwei `reportlab`-PDFs: Labels und Fragen korrekt abgeleitet; Kategorien-IDs werden aus `categories` gelesen, nicht fest kodiert.
- [ ] **Step 2:** → FAIL. **Step 3:** umsetzen. **Step 4:** → `OK`.
- [ ] **Step 5:** README-Abschnitt in `CONTRIBUTING.md`: Download nur lokal nach `eval/lokal/doclaynet/`, Lizenz CDLA-Permissive-1.0 und Quellenangabe. Commit `feat: DocLayNet-Stichprobe für die Auswertung`.

### Task B5: Messungen dokumentieren
- [ ] **Step 1:** Synthetisch und DocLayNet (falls Stoppregel nicht greift) für `main` messen; Zahlen, Befehle, Commit-SHA in `Obsidian-Plan/20 Ist-Stand und Messung.md` („Messung 001“), Quelle DocLayNet nennen.
- [ ] **Step 2:** Bei Verfehlen der DocLayNet-Schwellen höchstens zwei Kalibrierrunden in `inhaltsarten` (eigener PR), sonst Wert dokumentieren.
- [ ] **Step 3:** `vault_pruefen.py` grün; Commit `docs: Messung 001`; PR mit `ecc:python-review` und `ecc:code-review`.
