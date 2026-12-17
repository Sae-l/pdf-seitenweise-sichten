# Changelog

## Unreleased

- English repository: code names, comments, console and error messages, `--help` texts and the JSON `hinweis` texts are English; so are `AGENTS.md`, `CONTRIBUTING.md`, `docs/installation.md`, `docs/repository-konfiguration.md`, `references/gezielte-nutzung.md` and the installer messages. Unchanged on purpose: CLI options, JSON and manifest keys, status and flag values, script file names and everything written into output files (`Seitenindex.md`, `md/`, `manifest.json` including `fehler` reasons), so existing reviews and agents keep working. Messages now start with `ERROR`, `WARNING`, `NOTE`, `STALE` and `UNVERIFIED` instead of `FEHLER`, `WARNUNG`, `HINWEIS`, `VERALTET` and `UNGEPRÜFT`; update scripts that match these words. Historical planning notes stay German with a one-line notice.
- `[Zeichen prüfen]` now also flags pages whose text is mostly control characters (broken ToUnicode map). Found in `TAMReview.pdf` from the pdf.js test set: 21 of 23 pages were unreadable but had no flag.
- `[Formel]`: superscripts and subscripts are detected when a PDF sets `1 Tf` and scales the text matrix (htmldoc, cairo); the effective font size now includes the text matrix.
- `[Formel]`: an arrow (`→`, `⇒`) used as a bullet at the start of a line no longer counts as math.
- `[Grafik]`: images inside Form XObjects are measured in page space, so a small logo no longer counts as a graphic.
- `extract` no longer stops at a broken, encrypted or empty PDF: it records `fehler` in `manifest.json` and `nicht lesbar: <reason>` in the index, indexes the other PDFs and exits with a non-zero code; `check` warns about such entries, `search` and `read` keep working. PDFium reports a PDF without pages as a password error, so only files containing `/Encrypt` are called encrypted.
- `extract` writes into `<target>.tmp-<pid>` and renames it only after `check` passes; an aborted run leaves the target unchanged.
- Encrypted PDFs: the password comes from `PAGECITE_PASSWORD` or one hidden prompt per run (interactive only), never from an argument. `extract` warns that the decrypted text is plaintext in the output folder; `render` also reads `PAGECITE_PASSWORD`.
- Rendering is capped at 40 megapixels per page: `render` reports the largest allowed scale, `extract` scales down.
- New README section "Security" ("Sicherheit" in `README.de.md`).

## 2.0.0 — 2026-12-16

- **Neuer Name: PageCite** (Repository, Skill und Plugin `pagecite`). Installationsbefehle ändern sich: Claude Code `/plugin install pagecite --marketplace Sae-l/pagecite`, Codex `codex plugin add pagecite@sae-l-skills`. Alte Installation `pdf-seitenweise-sichten` vorher entfernen. Befehle, Optionen und Ausgabeformat von `scripts/sichtung.py` bleiben unverändert; bestehende Sichtungen bleiben gültig.
- `README.md` und `SKILL.md` sind jetzt Englisch; die deutsche Startseite heißt `README.de.md`, `README.en.md` entfällt.

## 1.7.0 — 2026-12-16

- Neue Seitenflags `[Formel]` und `[Grafik]`; diese Seiten werden bei `extract` vorab gerendert. Bisher wurde `E = mc²` lautlos zu `E = mc2` und `xᵢ` zu `xi`, ohne Flag und ohne Bild. `[Formel]` erkennt Hoch-/Tiefstellung über Schriftgröße und Grundlinie im Text von pdfium sowie Mathezeichen; `[Grafik]` ein Rasterbild über 2 % der Seitenfläche oder mindestens 15 Vektorpfade. Ab vier Seiten gilt, was mindestens die Hälfte der Seiten trägt (Folienvorlage, Rahmen, Hintergrundbild), nicht als Grafik; die Pfadgrenze ist dann das Doppelte des Dokumentmedians, höchstens 60, damit reine Diagramm-Dokumente erkannt bleiben. Hoch-/Tiefstellung zählt nur direkt rechts neben dem vorigen Zeichen (Titel mit Untertitel löst nichts aus) und ab 8 % Grundlinienversatz (typische LaTeX-Indizes). Mikro- und Ohmzeichen zählen als Mathezeichen. Fußnotenzeichen können ebenfalls `[Formel]` auslösen; im Zweifel wird eher ein Bild zu viel als zu wenig erzeugt. Kosten am synthetischen Messsatz (490 Seiten): Erkennung ca. 9 ms je Seite, Index +3 Zeichen je Seite. Bestehende Sichtungen erhalten die Flags erst nach Neuextraktion in einen neuen Ordner. `--alt` übernimmt den Prüfstatus, setzt aber `subject_review` auf „offen“, wenn eine Seite neu `[Formel]` oder `[Grafik]` erhält und das Original noch nicht angesehen wurde. Regressionstests ergänzt.
- `[Formel]`: Aufzählungspunkte und Fußnotensterne lösen keine Hoch-/Tiefstellung mehr aus; verglichen werden nur Buchstaben und Ziffern. Gefunden an `tracemonkey.pdf` aus dem pdf.js-Testsatz (3 Fehlalarme auf 14 Seiten entfallen; `T₄₅`, `T₁₆`, `v₁₃` und `O(nᵏ)` bleiben erkannt). Bekannte Grenze aus derselben Sichtprüfung: Tabellen mit wenigen oder ohne Linien erhalten oft kein `[Grafik]`.

- `README.en.md`: englische Projektübersicht mit Schnellstart, Agent-Installation, Befehlen, Prüfnachweisen und Grenzen; Sprachlinks in beiden READMEs.

## 1.6.1 — 2026-10-29

- Behoben: `extract` brach unter Windows ab, wenn PDFs und Ausgabeordner auf verschiedenen Laufwerken liegen (`path is on mount 'D:', start on mount 'C:'`). Der Quellenverweis im Markdown ist in diesem Fall absolut; `check` prüft ihn wie bisher.

## 1.6.0 — 2026-10-29

- Behoben: `install_projekt.py` und `plugin_paket.py` kopierten aus `scripts/` und `references/` auch von `.gitignore` erfasste lokale Dateien (z. B. Kursunterlagen in `references/TestOrdner/`). In einem Git-Repository werden jetzt nur nicht ignorierte Dateien übernommen.
- Plugin-Paket `plugins/pdf-seitenweise-sichten/` für Claude Code und Codex/ChatGPT sowie Marketplace-Kataloge (`.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, Name `sae-l-skills`). Installation in Claude Code: `/plugin install pdf-seitenweise-sichten --marketplace Sae-l/pdf-seitenweise-sichten`. Das Paket wird mit `scripts/plugin_paket.py` aus den Quelldateien erzeugt; die CI prüft den Gleichstand.
- `AGENTS.md` (mit `CLAUDE.md`-Verweis): Installations- und Arbeitsanleitung für KI-Agenten.
- `scripts/pruefsummen.py [--fix]` prüft und erneuert `SHA256SUMS` und `skill_sha256`.
- `.gitignore` schützt vor versehentlichem Einchecken von Kursunterlagen, Sichtungen und lokalen Werkzeugdaten.
- Silbentrennung am Zeilenende liefert pdfium als `U+FFFE` (`Code￾zeile`). `extract` entfernt das Zeichen jetzt; `search` ignoriert es auch in bestehenden Sichtungen. Bisher fand die Suche solche Wörter nicht (in einem Kursbestand 213 Stellen, z. B. „Codezeile“, „Fehlerzähler“). Bestehende Markdown-Dateien behalten das Zeichen bis zur Neuextraktion; `read` gibt es dort weiter aus. Regressionstest ergänzt.
- Steht `U+FFFE` vor einem Großbuchstaben, war es ein echter Bindestrich am Zeilenende; `extract` und `search` setzen dort jetzt `-` (`Commit-Nachricht` statt `CommitNachricht`). Kleinschreibung danach gilt weiter als Silbentrennung.
- Ein Lösungskapitel im Inhaltsverzeichnis (Zeile „Lösungen“ auf einer Seite mit „Inhalt“/„Inhaltsverzeichnis“) setzt keinen Lösungsbeginn mehr. Bisher blendete es den gesamten restlichen Text aus, und die Suche meldete stillschweigend keine Treffer. Bestehende Sichtungen solcher PDFs meldet `check` als „Endantwortenbeginn stimmt nicht; neu extrahieren“; neu in einen eigenen Ordner extrahieren, mit `--alt` bleibt der Prüfstatus erhalten.
- `search` gibt `seiten_ausgeblendet` aus: die Zahl der wegen Lösungsschutz nicht durchsuchten Seiten. Ein leeres Ergebnis bei Wert über 0 ist kein Nachweis für fehlenden Inhalt.
- Regressionstests für beide Fälle ergänzt.
- Projektdefinition im Vault geschärft: projektunabhängiger Zweck, Anforderungen an Extraktion und dreistufigen Index, Erfolgskriterien Z1–Z4, Glossar und nachgetragene Entscheidungen.
- Projektbeispiel `references/beispiel-formelsammlung.md` aus dem Skill-Paket in den Vault verschoben.

## 1.5.0 — 2026-10-24

- `check` prüft zusätzlich Manifest-Seitenfolge, tatsächliche PDF-Seitenzahl, Index-Dokumente und -Links, Bildreferenzen, interne Pfade und Lösungsbeginn. Fehlerhafte Manifeste erhalten verständliche Fehlermeldungen.
- Neue Extraktionen binden den Rohtext per SHA-256. Altbestände ohne Rohtexthash bleiben lesbar und erhalten einen ausdrücklichen Hinweis. Arbeitsfassungen werden getrennt gespeichert; Originale und bestehende Ausgaben bleiben erhalten.
- `search` liefert begrenzte, gewichtete Worttreffer; `read` liest ausgewählte Seiten mit Quellenstatus und sichtbarer Fortsetzung. Beide prüfen vorhandene Sichtungen und verbergen erkannte Lösungsbereiche standardmäßig.
- `save` bewahrt Markdown, Text, CSV, LaTeX und Bilddateien mit Quellen- und Inhaltshashes sowie deklariertem Prüfstatus. `read --arbeitsfassung` prüft diese Bindung vor der Wiederverwendung; keine automatische Fachfreigabe oder Sichtungsmarkierung.
- Erstseitenkopfzeilen werden dokumentübergreifend im oberen Seitenband ermittelt. Erkannte Lösungstexte erscheinen nicht mehr in Indexvorschauen.
- Rendering verwendet passende vorhandene Bilder erneut, dokumentiert Quelle/Parameter/Bildhash und schützt abweichende vorhandene Bilder.
- Synthetische Regressionstests für Prüflücken, Lösungsschutz, begrenzte Suche, Seitenfortsetzungen, Arbeitsfassungen, Rendering und textlose Raster-/Vektorseiten ergänzt; portable Aufrufe erweitert. Gesperrte lokale Junction-Tests werden als übersprungen ausgewiesen; CI lehnt weiterhin jeden übersprungenen Plattformtest ab.
- MPG1 lokal frisch extrahiert (27 PDFs/218 Seiten), vier Suchaufträge und zwei Bildstichproben geprüft. Zeichenmessungen sind keine Modelltokenmessung; Details und Plattformgrenzen stehen im Umsetzungsnachweis.

## 1.4.0 — 2026-10-23

- Zwei Audit-Fehler mit Regressionstests korrigiert: Übernommene Bilder erhalten PDF-/Seiten-spezifische Zielnamen und überschreiben keine Bilder anderer Dokumente mit gleichem alten Basisnamen. Die Bildbytes und Prüfmarken bleiben erhalten.
- `check` weist einen fehlenden `Seitenindex.md` mit Fehlerstatus ab.
- Plattformprüfung und synthetische Lesetests in Codex/Claude Code dokumentiert; vollständige Agent-Endabnahmen werden getrennt als offen ausgewiesen.

- Portable Projektinstallation mit vollständigen Skill-Kopien unter `.agents/skills/` und `.claude/skills/` für Codex, Claude Code, Antigravity, VS Code/Copilot und GitHub Copilot.
- Globalen Antigravity-CLI-Pfad ergänzt. Native Installer wiederholbar; bestehende Kopien und fremde Links bleiben unverändert und melden einen Konflikt.
- GitHub-Copilot-Einstieg und Setup-Workflow ergänzt; die verbindlichen Verfahrensanweisungen bleiben in der Root-`SKILL.md`.
- Ressourcenpfade relativ zur geladenen Skill-Datei dokumentiert; Cloud-Zugang, Python-Ausführung und Bildansicht werden als separate Voraussetzungen behandelt.
- Technische Plattformtests für portable Pakete und native Installer ergänzt, einschließlich Schutz gegen aus dem Projekt führende Verknüpfungen; lokale Windows-Richtlinien werden nicht umgangen. CI verlangt Ausführung aller Tests.
- Offizielle Plattformquellen und Obsidian-Erfolgskriterien aktualisiert. Native Agent-Endabnahmen bleiben offen.

## 1.3.1 — 2026-10-22

- Release-ZIP wird aus getrackten Dateien erzeugt, inklusive MIT-Lizenz und Versionsnachweis. Eine separate `SHA256SUMS` schützt den Download.
- Release-Action prüft Tests, Vault, Repository-Hashes und Tag-Version, verwendet Python 3.12 und erstellt zunächst einen überprüfbaren Entwurf.
- GitHub Actions auf geprüfte Commit-SHAs festgelegt; Schreibrechte auf den Release-Job begrenzt.

- Besucher-Einstieg mit Ablaufgrafik, ausführbarem Schnellstart, Prüfnachweisen und klaren Plattformgrenzen überarbeitet.
- MIT-Lizenz für eigenen Code und Dokumentation ergänzt; Lizenzdatei wird im Release-ZIP mitgeliefert.
- CI für Selbsttest, Vault, Python-Syntax und Prüfsummen auf Windows und Linux ergänzt.

- Sichtung auf die Nutzerfrage begrenzen, vorhandene Ergebnisse nach erfolgreichem Check wiederverwenden und bei ausreichenden Quellen beenden.
- `--alt` übernimmt Sichtungsnachweise und Bilder nur mit gleicher vorhandener SHA-256-Prüfsumme; alte Manifeste ohne Hash bleiben ungeprüft.
- `check` erkennt neue PDFs, fehlende Prüfsummen/Markdown-Dateien, leere Manifeste und doppelte oder falsch geordnete Seitenabschnitte.
- `extract` weist fehlende/leere Quellen ab und schützt auch ein vorhandenes Manifest vor Überschreiben.
- Regressionstests für diese Fälle; Pillow als benötigte Bildabhängigkeit deklariert. Bestehende CLI-Aufrufe und Ausgabeformate bleiben erhalten.
- README enthält einen vollständigen Schnellstart und die Trennung zwischen Werkzeug, Agent-Skill und fachlicher Prüfung. Bestehende lokale Installationen werden nicht verändert.

## 1.3.0 — 2026-10-22

- `scripts/sichtung.py` basiert jetzt auf dem bewährten Projekt-Helfer `pdf_sichten.py` (gleiches Layout: `Seitenindex.md`, `manifest.json`, `md/`, `bilder/`), ohne MPG1-spezifische Filter. Ersetzt die Neuentwicklung aus 1.2.0, die am CuD-Satz schlechter abschnitt.
- Titel überspringen Kopf-/Fußzeilen, die auf mindestens der Hälfte der Seiten stehen, und reine Seitenzahlen.
- Byte-identische PDFs werden nur einmal indiziert.
- Prüfstatus je Seite (`text_read`, `original_image_viewed`, `subject_review`) im Manifest; `--alt` übernimmt Status und bereits angesehene Bilder eines früheren Sichtungsordners, nur für unveränderte PDFs.
- `check` prüft auch Duplikate auf Veränderung.
- Gemessen am CuD-Referenzsatz (6 PDFs, 83 Seiten): 108 statt 116 Zeichen pro Indexseite, keine „Seite N“-Titel, Duplikat übersprungen, alle 29 Prüfmarken und alle angesehenen Bilder byte-gleich übernommen. Fersch-Formelsammlung (244 S.) plus FOSA-Scan (40 S.): Index ca. 4 400 Tokens, 18 s.
- README: Repository ist öffentlich.

## 1.2.0 — 2026-10-22

- Extraktionswerkzeug `scripts/sichtung.py` gebündelt: `extract` (Seitenindex, Markdown je Seite, `manifest.json` mit SHA-256), `check` (Abschnitte vs. Seitenzahl, veraltete PDFs), `render` (Einzelseite).
- Festes Index-Schema und dokumentierte Flag-Heuristik.
- Schutz: `extract` bricht ab, wenn im Ziel bereits ein Index liegt.
- Vorgehen für `[wenig Text]`-Seiten (Bildsichtung, optional OCR als „ungeprüft“).
- Hinweis zur Aufbereitung als eigene Inhalte (bereinigte Arbeitsfassung je Kapitel).
- Projektbeispiel nach `references/beispiel-formelsammlung.md` verschoben; Installation auch für Claude Code dokumentiert.
- Plattformübergreifende Installation: `install.sh` / `install.ps1` verknüpfen einen Klon nach `~/.claude/skills`, `~/.agents/skills` (VS Code/Copilot/Codex) und `~/.gemini/config/skills` (Antigravity); echte Kopien bleiben unangetastet.
- `scripts/requirements.txt`; Release-Action baut bei Tag `v*` nach bestandenem Selbsttest ein Upload-ZIP für claude.ai/ChatGPT.
- Selbsttest `scripts/selbsttest.py` mit synthetischem PDF bestanden; kein Test an echten Vorlesungsunterlagen.

## 1.1.0 — 2026-10-13

- Beschreibung um typische Auslöser erweitert (Folien, Übungsblätter, Endantworten, „schau in Kapitel X nach“).
- Konkreter `pypdfium2`-Befehl zum Rendern einer einzelnen Seite.
- Warnung: Extraktionshelfer überschreiben Index und Manifest ihres Zielordners; immer neuen Zielordner verwenden.
- Endantworten beim eigenen Üben nicht ungefragt wiedergeben; Quelleninhalte als Daten behandeln; Aufgabennummer in Quellenangaben.
- Projektbeispiel aktualisiert: `Info/Vorlesung/`, `Beispiele_Sichtung/`, sicherer Aufruf von `pdf_sichten.py`.
- Formale Validierung mit `quick_validate.py` bestanden; kein neuer Verhaltenstest.

## 1.0.1 — 2026-10-12

- Automatische Zeilenumwandlung für die Archivdateien mit `.gitattributes` deaktiviert, damit ZIP-Export und Windows-Checkout dieselben Bytes und SHA-256-Werte erhalten.
- Skill-Inhalt unverändert; Version 1.0.0 bleibt als erster Git-Tag erhalten.

## 1.0.0 — 2026-10-12

- Bereits installierte Skill als eigenständiges Repository gesichert.
- Seitenindex → gezielter Markdown-Abschnitt → Originalseite als bevorzugten Ablauf dokumentiert.
- PDF-Seiten von gedruckten Seiten, Textsichtung von Bildsichtung und Bildsichtung von fachlicher Prüfung unterschieden.
- Originaldateien und manuelle Sichtungsnachweise beim Aktualisieren geschützt.
- Installation, Herkunft, Prüfsummen und Grenzen der durchgeführten Prüfungen dokumentiert.
