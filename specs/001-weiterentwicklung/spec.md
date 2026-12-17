# Spezifikation 001: PageCite – vertrauenswürdige PDF-Sichtung für große Projekte

> Historical planning notes, German, not maintained. Current documentation: README.md and SKILL.md in the repository root.

Stand: 16.12.2026 · Status: mit dem Nutzer abgestimmt (Befragung in drei Runden) · Spec-Kit-Schema (`spec.md` → `plan.md` → Issues)

## 1. Absicht

**Leitziel (Nutzer):** Ein allgemeines Werkzeug, dem jeder Nutzer vertrauen kann, um in großen Projekten PDFs **günstig, genau, sicher und schnell** zu lesen und zu analysieren – unabhängig von Größe und Inhalt. Andere Formate sind wünschenswert, aber nachrangig.

**Zielgruppe:** technische Nutzer mit einem Agenten (Claude Code, Codex, Copilot u. a.), Python 3.12, Windows/macOS/Linux. Keine grafische Oberfläche.

**Schadensrangfolge (bestimmt die Reihenfolge):** 1. falsche Formel ohne Hinweis · 2. Abbruch wegen einer Datei · 3. „nicht gefunden“, obwohl vorhanden · 4. Langsamkeit · 5. Tokenkosten.

**Befunde vom 16.12.2026 (hier gemessen, synthetisch):**
- `E = mc²` wird im Rohtext zu `E = mc2`, `xᵢ` zu `xi` – ohne Flag, ohne Bild.
- Eine beschädigte PDF bricht `extract` für den ganzen Ordner ab; ein halb angelegter Ausgabeordner bleibt zurück und wird beim nächsten Lauf als „nicht leer“ abgelehnt.
- 3 000 Seiten: `extract` 19,8 s, Spitzen-RAM 123 MB, `search` 0,83 s; `Seitenindex.md` 335 062 Zeichen – als Überblick für Agenten unbrauchbar.
- Repository: 1 Stern, 0 Forks, nicht auf skills.sh – keine sichtbaren externen Nutzer, Umbenennung jetzt billig.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- G1 Genauigkeit: Seiten, deren Rohtext Formeln oder Grafiken verfälscht oder verliert, werden markiert und vorab gerendert.
- G2 Messbarkeit ohne Handarbeit: wiederholbare Auswertung gegen menschliche Annotationen (DocLayNet) und synthetische Fälle.
- G3 Robustheit: keine Datei stoppt den Lauf; keine halben Ausgaben; verschlüsselte PDFs mit Passwort lesbar.
- G4 Großbestände: erster Lesezugriff ≤ 3 000 Zeichen, unabhängig von der Seitenzahl.
- G5 Sicherheit: PDF-Inhalt bleibt Daten; begrenzter Ressourcenverbrauch; Passwörter nie in Argumenten oder Ausgaben.
- G6 Internationale Nutzbarkeit: Name **PageCite**, Dokumentation und `SKILL.md` auf Englisch.
- G7 OCR-Entscheidung auf Grundlage eigener Messung.

**Nicht-Ziele:** andere Formate (geparkt bis G1–G7 erreicht); Cloud-Dienste mit Dokumentversand; Embeddings; SQLite-FTS5 (geparkt bis `search` > 2 s im Skalierungslauf); grafische Oberfläche; Umbenennen der JSON-Felder der CLI (`treffer`, `pdf_seite` …).

**Anti-Ziele:** Flag oder OCR gilt als Formelfreigabe; Kernwerkzeug braucht mehr als `pypdfium2` + `Pillow`; bestehende Sichtungen werden überschrieben; echte oder lizenzierte Fremdunterlagen landen im Repository; Verbesserung nur synthetisch belegt.

## 3. Randbedingungen

- Nur Feature-Branches + PR; `main` geschützt (Ubuntu + Windows, Python 3.12, gilt für Admins).
- Regeln aus `AGENTS.md`: `plugins/` nur per `plugin_paket.py`; `pruefsummen.py --fix`; Zeilenenden unverändert (`CHANGELOG.md`, `SKILL.md` CRLF; Python LF).
- Ausgabeformat (`Seitenindex.md`, `manifest.json`, `md/`, `bilder/`) bleibt kompatibel; Neues kommt **hinzu**.
- Zeitbudget 5–8 h/Woche; jede Phase hat eine Stoppregel.
- DocLayNet: CDLA-Permissive-1.0; nur lokal verwenden, nie ins Repository; in Berichten Quelle nennen.

## 4. Entscheidungen (Befragung 16.12.2026)

| # | Frage | Entscheidung |
| --- | --- | --- |
| 1 | Zielgruppe | Agent-Nutzer, CLI + Skill, keine GUI |
| 2 | Schadensrangfolge | wie §1 |
| 3 | Flags (A) erst nach Messung mergen? | **Nein – jetzt mergen** (Recall heute 0, Flags löschen nichts); Messung kalibriert später |
| 4 | Umfang Auswertung | **ein Skript** + Generator + DocLayNet-Adapter; keine Bootstrap-Intervalle (zu wenige Dokumente) |
| 5 | Großbestände | **zusätzliche Datei `Ueberblick.md`**, kein neues Indexformat |
| 6 | Umbenennung | früh, direkt nach A und H |
| 7 | OCR-Installationsgröße | großes optionales Extra (torch) akzeptiert; Kern bleibt schlank |
| 8 | Name | **PageCite**, Repository `pagecite` (16.12.2026: DocuLoupe auf Wunsch des Nutzers zu lang; PageCite ohne Treffer auf skills.sh und ohne gleichnamige Software; Docufy verworfen: DOCUFY GmbH, Technische Dokumentation; Doculab/Doculoop verworfen: Doculabs-Marke, DocsLoop) |
| 9 | Handbeschriftung | **keine**; Wahrheit aus DocLayNet (menschlich annotiert) + synthetische Fälle |
| 10 | Fehler einer Datei | weiterlaufen, Fehler mit Grund in Manifest/Index, **Exit ≠ 0** |
| 11 | Verschlüsselte PDFs | lesen mit Passwort aus `PAGECITE_PASSWORD` oder verdeckter Eingabe (`getpass`, nur interaktiv); nie als Argument; ein Passwort je Lauf; Warnhinweis „Klartext im Ausgabeordner“ |
| 12 | Sprache | `README.md` + `SKILL.md` Englisch ab 2.0.0, `README.de.md` Deutsch; CLI-Felder unverändert |

## 5. Arbeitspakete

### A. Inhaltsarten-Flags (PR #27, gemergt am 16.12.2026; Release 1.7.0 am 16.12.2026)
`[Formel]`: Hoch-/Tiefstellung (kleinere Schrift direkt rechts neben dem vorigen Zeichen, Grundlinienversatz 8–60 % der Schriftgröße) oder Mathezeichen inkl. µ und Ω. `[Grafik]`: Rasterbild > 2 % der Seitenfläche oder ≥ 15 Pfade; ab 4 Seiten zählt, was auf mindestens der Hälfte der Seiten wiederkehrt, nicht, und die Pfadgrenze ist min(2 × Median, 60). Vorab gerendert. `--alt` setzt `subject_review` auf „offen“, wenn eine Seite neu markiert wird und das Original ungesehen ist. Bekannte Fehlalarme: hochgestellte Fußnotenzeichen, griechische Buchstaben in Prosa.

### B. Auswertung (`eval/`, nur Entwicklung)
- `eval/messen.py`: Flag-Recall/-Präzision (Zählungen), Top-1/Top-3-Fundstelle, korrektes „nicht gefunden“ vs. Suchgrenze, Zeichen der Suchausgabe, Index-Zeichen je Seite; `--schwellen` → Exit 1 bei Verfehlen.
- `eval/synthetisch.py`: Fälle mit bekannter Wahrheit (Hoch-/Tiefstellung inline, Bruch, Mathezeichen, Diagramm, Tabelle, Rasterbild, Folienvorlage, Fußnote, Fließtext, Arabisch und Deutsch/Arabisch gemischt, zweispaltig, Scan-Raster ohne Text). Beschädigte, verschlüsselte und leere PDFs gehören **nicht** in diesen Satz, solange H nicht gemergt ist, weil sie `extract` heute abbrechen; ihre Tests entstehen in H (`selbsttest.py`) und werden danach in den Satz übernommen.
- `eval/doclaynet.py`: wandelt eine lokale DocLayNet-Stichprobe (≈ 300 Seiten des Test-Splits, Einzelseiten-PDFs aus `DocLayNet_extra`) in Labels (`formel` = Formula-Box vorhanden; `grafik` = Picture- oder Table-Box) und Fragen (Text einer Section-header-Box → erwartete Seite; plus Fragen mit Wörtern, die nicht vorkommen).
- **Schwellen (vor jedem Tuning fest):** Formel-Recall ≥ 0,95 synthetisch, auf DocLayNet berichtet und Ziel ≥ 0,80 (DocLayNet annotiert nur abgesetzte Formeln); Präzision ≥ 0,50; Grafik-Recall ≥ 0,90, Präzision ≥ 0,50; Z3 Top-1 ≥ 0,90; Z4 alle Fragen ohne Fundstelle korrekt oder als Suchgrenze gemeldet; E1 ≤ 116 Zeichen/Seite.
- Goodhart-Schutz: Wahrheit nur aus Annotation bzw. Konstruktion; Präzision als Gegenmaß.
- Grenze: DocLayNet ist zu 95 % englisch, 2,5 % deutsch, ohne Arabisch – Arabisch nur synthetisch belegt.

### H. Robustheit und Sicherheit – 1.8.0
- Fehlerhafte PDF (beschädigt, verschlüsselt ohne gültiges Passwort, 0 Seiten): Manifesteintrag `{"pdf", "sha256", "fehler": "<Grund>"}`, Indexzeile `nicht lesbar: <Grund>`; `check` akzeptiert solche Einträge mit WARNUNG; übrige PDFs laufen weiter; Exit ≠ 0.
- Atomare Ausgabe: Schreiben in `<ziel>.tmp-<pid>`, Umbenennen erst nach erfolgreichem `check`; bei Abbruch Zielordner unberührt, Temp-Ordner entfernt.
- Passwort wie Entscheidung 11.
- Pixelobergrenze beim Rendern (40 Megapixel); Übermaß → Fehler mit größtem zulässigem Maßstab.
- Abschnitt „Security“ in der README: Bedrohungen (bösartige PDF, Prompt-Injection im Text, Pfadflucht, Ressourcenerschöpfung, Klartext entschlüsselter Inhalte), Schutz, Grenzen; Review `ecc:security-review`.

### C. Umbenennung zu PageCite + Englisch – 2.0.0 (PR #30, gemergt am 16.12.2026)
Alle Vorkommen außer `docs/releases/*` und alten CHANGELOG-Einträgen; Plugin-/Marketplace-Namen, `.github/skills/pagecite/`, Installer, Release-ZIP-Präfix, `ARCHIVE.json`, Prüfsummen. README-Dateien: Inhalt von `README.en.md` wird zu `README.md` (Englisch, Einstieg); das bisherige deutsche `README.md` wird zu `README.de.md`; `README.en.md` entfällt. Die Regel in `AGENTS.md` lautet danach „`README.de.md` inhaltlich parallel zu `README.md`“. `SKILL.md` englisch, Vault bleibt deutsch. Der Nutzer benennt das GitHub-Repository um (Weiterleitung der alten URL). Migrationshinweis mit neuen Installationsbefehlen.

### D. Großbestände – 2.1.0
`Ueberblick.md` mit harter Grenze 3 000 Zeichen für jede Eingabe: Kopfzeile (Anzahl Dokumente, Seiten, Fehler, Flag-Summen) und je Dokument eine Zeile (Name, Seitenzahl, Flag-Zählungen, Fehler, Link zum Indexabschnitt), danach Gliederung aus `get_toc()`. Passt es nicht, wird in fester Reihenfolge gekürzt: erst Gliederungsebene 2, dann Ebene 1, dann Dokumentzeilen ab dem Ende; Namen über 60 Zeichen werden mit „…“ gekürzt. Am Schluss steht immer eine Zeile „N weitere Dokumente/Gliederungseinträge: siehe Seitenindex.md“. Kopfzeile und Link auf `Seitenindex.md` entfallen nie. Test im schlimmsten Fall: 500 Dokumente mit 120 Zeichen langen Namen und je 40 Lesezeichen → ≤ 3 000 Zeichen und vollständige Kopfzeile. `SKILL.md`: zuerst `Ueberblick.md` oder `search`. Skalierungslauf (3 000 synthetische Seiten, lokal): `extract` ≤ 60 s, RAM ≤ 500 MB, `search` ≤ 2 s.

### E. Teiltreffer – 2.2.0
Bei `gesamt == 0` und ≥ 2 Suchwörtern: bis `limit` Seiten mit den meisten Wörtern, `teiltreffer: true`, `fehlende_woerter`. Messgröße: Suchaufrufe pro Frage.

### F. OCR-Spike PaddleOCR-VL-1.8 (Wegwerfcode)
Nur auf dem Nutzerrechner. 10 eingefrorene Seiten (Formeln, Tabelle, Scan). Erfolg: Formelfehler je Seite mindestens halbiert und absolut ≥ 1 weniger; 0 erfundene Inhalte; ≤ 60 s/Seite; RAM passt. Stopp nach 2 h. Erfolg → Spezifikation 002 (optionales Extra `--ocr`, Ausgabe `ocr/`, Kennzeichnung „OCR, ungeprüft“).

### G. Endabnahme
Z1–Z4 mit Werkzeugprotokoll in einer Zielumgebung; Veröffentlichung über die bestehende Release-Action; Eintrag auf skills.sh prüfen.

## 6. Werkzeuge und Skills

| Zweck | Skill / Werkzeug |
| --- | --- |
| Plan, TDD, Abschluss | `superpowers:writing-plans`, `superpowers:test-driven-development`, `superpowers:finishing-a-development-branch` |
| Kleinster vollständiger Umfang | `ponytail` |
| Review je PR | `ecc:python-review`, `ecc:code-review`; H zusätzlich `ecc:security-review` |
| `SKILL.md` | `ecc:skill-comply` |
| Messregeln | `evidence-first` (`evaluation.md`: Schwellen vorab, Goodhart-Check) |
| Issues | `gh api` |
| Namensprüfung | `find-skills` (`npx skills find`) |

## 7. Offen für den Umsetzenden

Interne Funktionsnamen, Labelstruktur über das Plan-Schema hinaus, genaue Darstellung von `Ueberblick.md` (solange ≤ 3 000 Zeichen), Download-Weg der DocLayNet-Stichprobe (Stoppregel: mehr als 10 GB nötig oder Seitenzuordnung scheitert → synthetisch + 20 öffentlich lizenzierte Beispiel-PDFs).
