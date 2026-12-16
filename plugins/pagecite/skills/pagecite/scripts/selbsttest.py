#!/usr/bin/env python3
"""Selbsttest für sichtung.py: python scripts/selbsttest.py (benötigt zusätzlich reportlab)."""
import hashlib, io, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

from reportlab.pdfgen import canvas
from PIL import Image

SKRIPT = Path(__file__).with_name("sichtung.py")
os.environ.pop("PAGECITE_PASSWORD", None)  # a developer's own password must not change the results


def lauf(*args, env=None):
    # stdin closed: no test may wait for a password prompt
    return subprocess.run([sys.executable, str(SKRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                          stdin=subprocess.DEVNULL, env=env)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    quelle = tmp / "quelle"
    quelle.mkdir()
    assert lauf("extract", quelle, tmp / "leer" / "out").returncode != 0
    assert not (tmp / "leer").exists(), "leere Quelle erzeugt einen scheinbar gültigen Index"
    assert lauf("extract", tmp / "fehlt", tmp / "leer").returncode != 0
    pdf = quelle / "Test.pdf"
    c = canvas.Canvas(str(pdf))
    for kopf, zeilen in [("Kapitel 1 Einführung in die Mechanik", ["Grundbegriffe der Kinematik"]),
                         ("Formeln", ["F = m · a, Einheit kg·m/s²", "Aufgabe 1: Kraft berechnen"]),
                         ("Endantworten:", ["12 N"]), (None, [])]:
        c.drawString(72, 800, "Mechanik Skript WS")  # Kopfzeile auf jeder Seite
        c.drawString(72, 40, "Seite 1")
        if kopf:
            c.drawString(72, 750, kopf)
            for i, z in enumerate(zeilen):
                c.drawString(72, 730 - 20 * i, z)
        c.showPage()
    c.save()
    shutil.copy(pdf, quelle / "Kopie.pdf")  # byte-identisches Duplikat

    r = lauf("extract", quelle, tmp / "out")
    assert r.returncode == 0, r.stdout + r.stderr
    index = (tmp / "out" / "Seitenindex.md").read_text(encoding="utf-8")
    zeilen = [z for z in index.splitlines() if z.startswith("- S.")]
    assert len(zeilen) == 4, index                                    # Duplikat nicht doppelt indiziert
    assert "Byte-identisch mit Kopie.pdf" in index or "Byte-identisch mit Test.pdf" in index
    assert "Mechanik Skript WS" not in index and "Seite 1" not in "".join(zeilen), index  # Kopfzeile kein Titel
    assert zeilen[0].startswith("- S. 1: Kapitel 1 Einführung")
    assert "Aufgabe/Beispiel" in zeilen[1] and "Aufgabe/Beispiel" not in zeilen[0]
    assert "Endantworten-Abschnitt" in zeilen[2] and "Endantworten-Abschnitt" not in zeilen[1]
    assert "wenig Text" in zeilen[3]  # Testseiten sind alle kurz; leere Seite muss es sicher sein
    manifest = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
    seiten = next(d for d in manifest if "page_index" in d)["page_index"]
    assert seiten[0]["text_read"] is False and seiten[0]["subject_review"] == "offen"
    assert seiten[3]["image"] and (tmp / "out" / seiten[3]["image"]).exists()

    assert lauf("extract", quelle, tmp / "out").returncode != 0, "bestehender Index wurde nicht geschützt"
    assert lauf("check", tmp / "out").returncode == 0

    # Jede Mutation wird einzeln zurückgesetzt: ein früherer Fehler darf keinen späteren verdecken.
    mf = tmp / "out" / "manifest.json"
    manifest_bytes = mf.read_bytes()
    canonical = next(d for d in manifest if "page_index" in d)
    bild = tmp / "out" / seiten[3]["image"]
    bild_bytes = bild.read_bytes()
    bild.unlink()
    assert lauf("check", tmp / "out").returncode != 0, "fehlendes Bild übersehen"
    bild.write_bytes(bild_bytes)
    for invalid in ("{", "{}", "[]"):
        mf.write_text(invalid, encoding="utf-8")
        r = lauf("check", tmp / "out")
        assert r.returncode != 0 and "Traceback" not in r.stderr
    mf.write_bytes(manifest_bytes)
    for change in (lambda d: d[0]["page_index"][0].update(page=2),
                   lambda d: d[0]["page_index"][0].update(image="../fremd.png"),
                   lambda d: d[0].update(markdown="../fremd.md")):
        bad = json.loads(manifest_bytes)
        change(bad)
        mf.write_text(json.dumps(bad), encoding="utf-8")
        assert lauf("check", tmp / "out").returncode != 0
    mf.write_bytes(manifest_bytes)
    for broken in ("# Leer\n", index.replace("- S. 2:", "- S. 1:"), index.replace("[Markdown](md/", "[Markdown](falsch/")):
        (tmp / "out" / "Seitenindex.md").write_text(broken, encoding="utf-8")
        assert lauf("check", tmp / "out").returncode != 0
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")
    rawpath = tmp / "out" / canonical["markdown"]
    rawbytes = rawpath.read_bytes()
    rawpath.write_bytes(rawbytes + b"\nFalscher Zusatz\n")
    assert lauf("check", tmp / "out").returncode != 0, "veränderten Rohtext übersehen"
    rawpath.write_bytes(rawbytes)
    assert lauf("check", tmp / "out").returncode == 0
    # Alle Metadaten können zueinander passen und trotzdem der Originalseitenzahl widersprechen.
    shortened = rawbytes.decode("utf-8").split("## PDF-Seite 4")[0]
    rawpath.write_text(shortened, encoding="utf-8")
    bad = json.loads(manifest_bytes)
    bad[0].update(pages=3, page_index=bad[0]["page_index"][:3], markdown_sha256=hashlib.sha256(rawpath.read_bytes()).hexdigest())
    mf.write_text(json.dumps(bad), encoding="utf-8")
    (tmp / "out" / "Seitenindex.md").write_text("\n".join(z for z in index.replace("(4 PDF-Seiten)", "(3 PDF-Seiten)").splitlines() if not z.startswith("- S. 4:")), encoding="utf-8")
    r = lauf("check", tmp / "out")
    assert r.returncode != 0 and "PDF-Seitenzahl" in r.stdout
    rawpath.write_bytes(rawbytes)
    mf.write_bytes(manifest_bytes)
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")

    # Begrenzte Suche, seitenweises Lesen und ausdrückliches Einbeziehen von Lösungen.
    r = lauf("search", tmp / "out", "Kinematik")
    assert r.returncode == 0, r.stderr
    found = json.loads(r.stdout)
    assert found["gesamt"] == 1 and found["treffer"][0]["pdf_seite"] == 1
    numbered = json.loads(lauf("search", tmp / "out", "Aufgabe 1").stdout)
    assert numbered["gesamt"] == 1 and numbered["treffer"][0]["pdf_seite"] == 2
    verborgen = json.loads(lauf("search", tmp / "out", "12 N").stdout)
    assert verborgen["gesamt"] == 0 and verborgen["seiten_ausgeblendet"] >= 1, "Lösungsschutz verschweigt ausgeblendete Seiten"
    offen = json.loads(lauf("search", tmp / "out", "12 N", "--mit-antworten").stdout)
    assert offen["gesamt"] == 1 and offen["seiten_ausgeblendet"] == 0
    assert lauf("search", tmp / "out", "", "--limit", 0).returncode != 0
    page = json.loads(lauf("read", tmp / "out", canonical["pdf"], 3).stdout)
    assert "12 N" not in page["text"] and page["antworten_ausgeblendet"] and page["bild"] is None
    page = json.loads(lauf("read", tmp / "out", canonical["pdf"], 1).stdout)
    first = json.loads(lauf("read", tmp / "out", canonical["pdf"], 1, "--zeichen", 20).stdout)
    rest = json.loads(lauf("read", tmp / "out", canonical["pdf"], 1, "--offset", 20).stdout)
    assert first["naechster_offset"] == 20 and first["text"] + rest["text"] == page["text"]
    assert lauf("read", tmp / "out", canonical["pdf"], 99).returncode != 0
    assert lauf("read", tmp / "out", canonical["pdf"], 1, "--offset", 99999).returncode != 0

    note = tmp / "geprueft.md"
    note.write_text("# Kinematik\nArbeitsfassung mit Quellenbezug.\n", encoding="utf-8")
    r = lauf("save", tmp / "out", canonical["pdf"], 1, note, "--status", "original-geprüft")
    assert r.returncode == 0, r.stderr
    asset = Path(json.loads(r.stdout)["datei"])
    assert lauf("save", tmp / "out", canonical["pdf"], 1, note).returncode != 0
    reused = json.loads(lauf("read", tmp / "out", canonical["pdf"], 1, "--arbeitsfassung").stdout)
    assert reused["text"] == note.read_text(encoding="utf-8")
    assert reused["arbeitsfassung"]["status"] == "original-geprüft"
    assert json.loads(mf.read_text(encoding="utf-8")) == manifest, "Speichern erfindet keine Sichtungsmarken"
    asset.write_text("verändert", encoding="utf-8")
    assert lauf("read", tmp / "out", canonical["pdf"], 1, "--arbeitsfassung").returncode != 0
    assert lauf("save", tmp / "out", canonical["pdf"], 3, note).returncode != 0

    (tmp / "out" / "Seitenindex.md").unlink()
    r = lauf("check", tmp / "out")
    assert r.returncode != 0 and "Seitenindex.md" in r.stdout, "fehlender Seitenindex übersehen"
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")

    shutil.copy(pdf, quelle / "Neu.pdf")
    r = lauf("check", tmp / "out")
    assert r.returncode != 0 and "Neu.pdf" in r.stdout, r.stdout
    (quelle / "Neu.pdf").unlink()

    md = tmp / "out" / next(d for d in manifest if "markdown" in d)["markdown"]
    original = md.read_text(encoding="utf-8")
    md.write_text(original.replace("## PDF-Seite 2", "## PDF-Seite 1"), encoding="utf-8")
    assert lauf("check", tmp / "out").returncode != 0, "doppelte Seitennummer übersehen"
    md.unlink()
    assert lauf("check", tmp / "out").returncode != 0, "fehlendes Markdown übersehen"
    md.write_text(original, encoding="utf-8")

    geschützt = tmp / "geschuetzt"
    geschützt.mkdir()
    (geschützt / "manifest.json").write_text("[]", encoding="utf-8")
    assert lauf("extract", quelle, geschützt).returncode != 0
    assert (geschützt / "manifest.json").read_text(encoding="utf-8") == "[]"
    assert lauf("check", geschützt).returncode != 0

    # Prüfstatus und handgerenderte Bilder werden mit --alt übernommen
    seiten[1].update(text_read=True, original_image_viewed=True, image="bilder/hand-S002.png")
    (tmp / "out" / "bilder" / "hand-S002.png").write_bytes(b"png")
    (tmp / "out" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    r = lauf("extract", quelle, tmp / "neu", "--alt", tmp / "out")
    assert r.returncode == 0 and "Prüfstände übernommen" in r.stdout, r.stdout + r.stderr
    neu = next(d for d in json.loads((tmp / "neu" / "manifest.json").read_text(encoding="utf-8")) if "page_index" in d)
    assert neu["page_index"][1]["text_read"] is True and neu["page_index"][1]["original_image_viewed"] is True
    assert (tmp / "neu" / neu["page_index"][1]["image"]).read_bytes() == b"png"

    # Ohne alte Prüfsumme gibt es keinen Beleg für unveränderte Quellen.
    ohne_hash = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
    for d in ohne_hash:
        d.pop("sha256", None)
    (tmp / "out" / "manifest.json").write_text(json.dumps(ohne_hash), encoding="utf-8")
    assert lauf("check", tmp / "out").returncode != 0
    r = lauf("extract", quelle, tmp / "ohne_hash", "--alt", tmp / "out")
    assert r.returncode == 0, r.stdout + r.stderr
    ohne = next(d for d in json.loads((tmp / "ohne_hash" / "manifest.json").read_text(encoding="utf-8")) if "page_index" in d)
    assert ohne["page_index"][1]["text_read"] is False
    assert ohne["page_index"][1]["original_image_viewed"] is False
    assert (tmp / "ohne_hash" / ohne["page_index"][1]["image"]).read_bytes() != b"png"

    # Geändertes PDF: check meldet VERALTET, alter Prüfstatus wird nicht übernommen
    pdf.write_bytes(pdf.read_bytes() + b"\n%geaendert\n")
    r = lauf("check", tmp / "neu")
    assert r.returncode != 0 and "VERALTET" in r.stdout, r.stdout
    lauf("extract", quelle, tmp / "neu2", "--alt", tmp / "neu")
    neu2 = json.loads((tmp / "neu2" / "manifest.json").read_text(encoding="utf-8"))
    test = next(d for d in neu2 if d["pdf"] == "Test.pdf")
    assert test["page_index"][1]["text_read"] is False, "Status eines geänderten PDFs wurde übernommen"

    r = lauf("render", pdf, 2, tmp / "bilder")
    assert r.returncode == 0 and (tmp / "bilder" / "Test-S002.png").exists(), r.stderr
    assert lauf("render", pdf, 9, tmp / "bilder").returncode != 0
    bild = tmp / "bilder" / "Test-S002.png"
    vorher = bild.stat().st_mtime_ns
    assert lauf("render", pdf, 2, tmp / "bilder").returncode == 0
    assert bild.stat().st_mtime_ns == vorher, "unverändertes Bild unnötig neu gerendert"
    assert lauf("render", pdf, 2, tmp / "bilder", "--scale", 3).returncode != 0
    assert bild.stat().st_mtime_ns == vorher, "abweichender Renderauftrag überschreibt ein Bild"
    for scale in ("0", "nan", "inf", "7"):
        assert lauf("render", pdf, 2, tmp / "bilder", "--scale", scale).returncode != 0

    pdf.unlink()
    assert lauf("check", tmp / "neu2").returncode != 0, "entfernte PDF übersehen"

    # Gleiche alte Bildnamen verschiedener PDFs dürfen einander nicht überschreiben.
    collision_source = tmp / "bildquellen"
    collision_source.mkdir()
    for name in ("A", "B"):
        c = canvas.Canvas(str(collision_source / f"{name}.pdf"))
        c.drawString(72, 750, f"Dokument {name}")
        c.showPage()
        c.save()
    old = tmp / "alte_bilder"
    r = lauf("extract", collision_source, old)
    assert r.returncode == 0, r.stdout + r.stderr
    old_records = json.loads((old / "manifest.json").read_text(encoding="utf-8"))
    expected = {}
    for doc, color in zip(old_records, ("red", "blue")):
        image = old / doc["pdf"] / "page.png"
        image.parent.mkdir()
        Image.new("RGB", (2, 2), color).save(image)
        expected[doc["pdf"]] = image.read_bytes()
        doc["page_index"][0].update(image=image.relative_to(old).as_posix(), original_image_viewed=True)
    (old / "manifest.json").write_text(json.dumps(old_records), encoding="utf-8")
    new = tmp / "neue_bilder"
    r = lauf("extract", collision_source, new, "--alt", old)
    assert r.returncode == 0, r.stdout + r.stderr
    new_records = json.loads((new / "manifest.json").read_text(encoding="utf-8"))
    assert len({d["page_index"][0]["image"] for d in new_records}) == 2, "übernommene Bilder kollidieren"
    for doc in new_records:
        page = doc["page_index"][0]
        assert page["original_image_viewed"] is True
        assert (new / page["image"]).read_bytes() == expected[doc["pdf"]], "übernommenes Bild verändert"

    # Erstseitenköpfe, gemischte Lösungsseiten und Fortsetzungsseiten ohne erneuten Marker.
    source = tmp / "gemischt"
    source.mkdir()
    for name in ("Algebra", "Mechanik"):
        c = canvas.Canvas(str(source / f"{name}.pdf"))
        c.drawString(50, 815, "Institut fuer Testunterlagen")
        c.drawString(50, 790, "Lehre und Forschung")
        c.drawString(50, 750, f"Aufgabe {name}: Thema {name}")
        c.drawString(50, 720, "Endantworten: Geheimwert 98765")
        c.showPage()
        c.drawString(50, 750, "Fortsetzung der Ergebnisse: Geheimwert 54321")
        c.save()
    out = tmp / "gemischte_sichtung"
    r = lauf("extract", source, out)
    assert r.returncode == 0, r.stderr
    idx = (out / "Seitenindex.md").read_text(encoding="utf-8")
    assert "Institut fuer" not in idx and "Lehre und Forschung" not in idx
    assert "Aufgabe Algebra" in idx and "98765" not in idx and "54321" not in idx
    for keyword in ("98765", "54321"):
        assert json.loads(lauf("search", out, keyword).stdout)["gesamt"] == 0
    mixed = json.loads(lauf("read", out, "Algebra.pdf", 1).stdout)
    assert "Aufgabe Algebra" in mixed["text"] and "98765" not in mixed["text"] and mixed["bild"] is None
    hits = json.loads(lauf("search", out, "Aufgabe", "--limit", 1).stdout)
    assert hits["gesamt"] == 2 and len(hits["treffer"]) == 1 and hits["naechster_offset"] == 1
    more = json.loads(lauf("search", out, "Aufgabe", "--limit", 1, "--offset", 1).stdout)
    assert more["treffer"][0]["pdf"] != hits["treffer"][0]["pdf"] and more["naechster_offset"] is None
    assert lauf("extract", source, source / "ausgabe").returncode != 0

    # Bild-/Vektorseiten ohne Text bleiben als visueller Prüfbedarf sichtbar.
    scan_source = tmp / "bildseiten"
    scan_source.mkdir()
    raster = tmp / "raster.png"
    Image.new("RGB", (80, 80), "green").save(raster)
    c = canvas.Canvas(str(scan_source / "Bild.pdf"))
    c.drawImage(str(raster), 60, 550, width=160, height=160)
    c.showPage()
    c.line(50, 500, 400, 500)
    c.line(50, 500, 50, 750)
    c.line(50, 500, 350, 700)
    c.save()
    scan_out = tmp / "bildsichtung"
    assert lauf("extract", scan_source, scan_out).returncode == 0
    result = json.loads(lauf("search", scan_out, "unbekanntes Thema").stdout)
    assert result["gesamt"] == 0 and result["seiten_mit_bildbedarf"] == 2
    for number in (1, 2):
        page = json.loads(lauf("read", scan_out, "Bild.pdf", number).stdout)
        assert page["bild"] and page["status"]["original_image_viewed"] is False
        with Image.open(page["bild"]) as image:
            assert image.width > 100 and image.height > 100
    r = lauf("save", scan_out, "Bild.pdf", 1, raster)
    assert r.returncode == 0, r.stderr
    note = json.loads(lauf("read", scan_out, "Bild.pdf", 1, "--arbeitsfassung").stdout)
    assert note["text"] == "" and Path(note["arbeitsfassung"]["datei"]).read_bytes() == raster.read_bytes()
    assert note["arbeitsfassung"]["status"] == "offen"
    invalid = tmp / "kaputt.png"
    invalid.write_bytes(b"kein Bild")
    assert lauf("save", scan_out, "Bild.pdf", 2, invalid).returncode != 0
    invalid = tmp / "kaputt.txt"
    invalid.write_bytes(b"\xff\xfe")
    assert lauf("save", scan_out, "Bild.pdf", 2, invalid).returncode != 0
    assert not (scan_out / "arbeitsfassung" / "Bild-S002.json").exists()

    # Ein Lösungskapitel im Inhaltsverzeichnis darf den Rest des Skripts nicht ausblenden.
    toc_source = tmp / "skript"
    toc_source.mkdir()
    c = canvas.Canvas(str(toc_source / "Skript.pdf"))
    for zeilen in (["Inhaltsverzeichnis", "Kapitel 1 Kinematik", "Lösungen", "Anhang"],
                   ["Kapitel 1 Kinematik", "Geschwindigkeit v = s/t"],
                   ["Kapitel 2 Energie", "E = 1/2 m v^2"],
                   ["Lösungen", "v = 3 m/s"]):
        for i, z in enumerate(zeilen):
            c.drawString(72, 760 - 20 * i, z)
        c.showPage()
    c.save()
    toc_out = tmp / "skriptsichtung"
    r = lauf("extract", toc_source, toc_out)
    assert r.returncode == 0, r.stdout + r.stderr
    energie = json.loads(lauf("search", toc_out, "Energie").stdout)
    assert energie["gesamt"] == 1 and energie["treffer"][0]["pdf_seite"] == 3, "Inhaltsverzeichnis sperrt das Skript"
    assert json.loads(lauf("search", toc_out, "3 m/s").stdout)["gesamt"] == 0, "echtes Lösungskapitel sichtbar"
    toc_doc = json.loads((toc_out / "manifest.json").read_text(encoding="utf-8"))[0]
    assert toc_doc["answer_start_page"] == 4

    # pdfium liefert Silbentrennung am Zeilenende als U+FFFE; getrennte Wörter müssen auffindbar bleiben.
    trenn_source = tmp / "trennung"
    trenn_source.mkdir()
    c = canvas.Canvas(str(trenn_source / "Trennung.pdf"))
    c.drawString(72, 760, "welche einzelne Code-")
    c.drawString(72, 740, "zeile fehlt")
    c.showPage()
    c.save()
    trenn_out = tmp / "trennsichtung"
    r = lauf("extract", trenn_source, trenn_out)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "\ufffe" not in (trenn_out / "md" / "Trennung.md").read_text(encoding="utf-8"), "U+FFFE im Markdown"
    assert json.loads(lauf("search", trenn_out, "Codezeile").stdout)["gesamt"] == 1, "getrenntes Wort nicht gefunden"
    # Hoch-/Tiefstellungen gehen im Rohtext verloren (mc² → mc2): Seite als Formel markieren und vorab rendern.
    # Pfade einer Folienvorlage auf jeder Seite sind keine Grafik, ein Diagramm mit vielen Pfaden schon.
    art_source = tmp / "inhaltsarten"
    art_source.mkdir()
    c = canvas.Canvas(str(art_source / "Arten.pdf"))
    for seite in ("hoch", "tief", "normal", "diagramm"):
        for i in range(20):  # Vorlage: Rahmenlinien auf jeder Seite
            c.line(20 + i, 20, 20 + i, 30)
        c.setFont("Helvetica", 12)
        for i in range(8):
            c.drawString(72, 600 - 18 * i, f"Fließtext Zeile {i} mit ausreichend vielen Zeichen für eine volle Seite.")
        if seite == "hoch":
            c.drawString(72, 760, "Energie E = mc")
            c.setFont("Helvetica", 8)
            c.drawString(72 + c.stringWidth("Energie E = mc", "Helvetica", 12), 766, "2")
        elif seite == "tief":
            c.drawString(72, 760, "Messwert x")
            c.setFont("Helvetica", 8)
            c.drawString(72 + c.stringWidth("Messwert x", "Helvetica", 12), 756, "i")
        elif seite == "diagramm":
            for i in range(60):
                c.line(100 + 5 * i, 300, 100 + 5 * i, 300 + (i * 7) % 120)
        c.showPage()
    c.save()
    art_out = tmp / "artsichtung"
    r = lauf("extract", art_source, art_out)
    assert r.returncode == 0, r.stdout + r.stderr
    art = json.loads((art_out / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"]
    assert "mc2" in (art_out / "md" / "Arten.md").read_text(encoding="utf-8"), "Testannahme: Hochstellung geht verloren"
    assert ["Formel" in p["flags"] for p in art] == [True, True, False, False], [p["flags"] for p in art]
    assert ["Grafik" in p["flags"] for p in art] == [False, False, False, True], [p["flags"] for p in art]
    assert [bool(p["image"]) for p in art] == [True, True, False, True], "Verdachtsseiten nicht vorab gerendert"

    # Review-Befunde PR #27: Titel/Untertitel ist keine Hochstellung; kleine LaTeX-Tiefstellung (0,15 em) zählt;
    # reine Diagramm-Dokumente und Einzelseiten verlieren [Grafik] nicht; Folienhintergrund ist keine Grafik.
    faelle = tmp / "faelle"
    faelle.mkdir()

    def dokument(name, seiten, zeichne):
        c = canvas.Canvas(str(faelle / name))
        for nummer in range(seiten):
            zeichne(c, nummer)
            c.setFont("Helvetica", 11)
            for i in range(6):
                c.drawString(72, 500 - 16 * i, f"Fließtext Zeile {i} mit ausreichend vielen Zeichen für eine Seite.")
            c.showPage()
        c.save()

    def titel(c, _):
        c.setFont("Helvetica-Bold", 32); c.drawString(72, 700, "Kapitel Mechanik")
        c.setFont("Helvetica", 20); c.drawString(72, 672, "Kraft und Bewegung")

    def tief_klein(c, _):
        c.setFont("Helvetica", 10); c.drawString(72, 700, "Messwert x")
        c.setFont("Helvetica", 7); c.drawString(72 + c.stringWidth("Messwert x", "Helvetica", 10), 698.5, "i")

    def diagramm(c, _):
        for i in range(100):
            c.line(100 + 3 * i, 600, 100 + 3 * i, 600 + (i * 7) % 90)

    hintergrund = tmp / "hintergrund.png"
    Image.new("RGB", (60, 80), "white").save(hintergrund)

    def folie(c, _):
        c.drawImage(str(hintergrund), 0, 0, width=595, height=842)

    def einheiten(c, _):
        c.setFont("Helvetica", 11); c.drawString(72, 700, "Widerstand 5 Ω, Kapazität 3 µF")

    dokument("Titel.pdf", 2, titel)
    dokument("Tiefklein.pdf", 1, tief_klein)
    dokument("Diagramme.pdf", 6, diagramm)
    dokument("Einseite.pdf", 1, diagramm)
    dokument("Folien.pdf", 5, folie)
    def aufzaehlung(c, _):  # echter Fehlalarm aus pdf.js/tracemonkey.pdf: kleinere, versetzte Punkte und Fußnotensterne
        for i, zeile in enumerate(("Erster Punkt der Liste", "Zweiter Punkt der Liste")):
            c.setFont("Helvetica", 8); c.drawString(72, 703 - 16 * i, "•")
            c.setFont("Helvetica", 11); c.drawString(80, 700 - 16 * i, zeile)
        c.drawString(72, 650, "Autorin Muster")
        c.setFont("Helvetica", 7); c.drawString(72 + c.stringWidth("Autorin Muster", "Helvetica", 11), 655, "*+")

    dokument("Einheiten.pdf", 1, einheiten)
    dokument("Aufzaehlung.pdf", 1, aufzaehlung)

    # Independent review 2026-12-16: cases from real PDFs (pdf.js TAMReview.pdf, htmldoc/cairo-style output).
    def raw_pdf(name, content):
        """Minimal one-page PDF with Helvetica and a hand-written content stream."""
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"]
        out, offsets = b"%PDF-1.4\n", []
        for i, obj in enumerate(objs, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
        (faelle / name).write_bytes(out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))

    body = b"".join(b"11 0 0 11 72 %d Tm (Body text line %d with enough characters for a full page.) Tj " % (500 - 16 * i, i)
                    for i in range(6))
    # 1 Tf plus a scaled text matrix: pdfium reports font size 1.0 for every character.
    raw_pdf("UnitFontSize.pdf", b"BT /F1 1 Tf " + body + b"12 0 0 12 72 700 Tm (Energy E = mc) Tj 8 0 0 8 156.7 706 Tm (2) Tj ET")
    # Broken ToUnicode mapping: extracted text is mostly control characters (TAMReview.pdf, pages 2-22).
    raw_pdf("ControlChars.pdf", b"BT /F1 11 Tf " + body.replace(b"Body text line", bytes(range(1, 9)) * 4) + b"ET")

    def pfeil(c, _):  # an arrow used as a bullet is not a formula
        c.setFont("Helvetica", 11); c.drawString(72, 700, "→ Summary of the session")

    def form_bild(c, _):  # images inside a Form XObject: bounds must be in page space
        c.beginForm("logo"); c.drawImage(str(hintergrund), 0, 0, 500, 400); c.endForm()
        c.saveState(); c.translate(500, 780); c.scale(0.05, 0.05); c.doForm("logo"); c.restoreState()

    def form_gross(c, _):
        c.beginForm("photo"); c.drawImage(str(hintergrund), 0, 0, 50, 40); c.endForm()
        c.saveState(); c.translate(100, 550); c.scale(6, 6); c.doForm("photo"); c.restoreState()

    dokument("Arrow.pdf", 1, pfeil)
    dokument("FormLogo.pdf", 1, form_bild)
    dokument("FormPhoto.pdf", 1, form_gross)
    faelle_out = tmp / "faellesichtung"
    r = lauf("extract", faelle, faelle_out)
    assert r.returncode == 0, r.stdout + r.stderr
    flags = {d["pdf"]: [p["flags"] for p in d["page_index"]]
             for d in json.loads((faelle_out / "manifest.json").read_text(encoding="utf-8"))}
    assert not any("Formel" in f for f in flags["Titel.pdf"]), flags["Titel.pdf"]
    assert "Formel" in flags["Tiefklein.pdf"][0], "kleine Tiefstellung übersehen"
    assert all("Grafik" in f for f in flags["Diagramme.pdf"]), flags["Diagramme.pdf"]
    assert "Grafik" in flags["Einseite.pdf"][0], "Diagramm auf Einzelseite übersehen"
    assert not any("Grafik" in f for f in flags["Folien.pdf"]), flags["Folien.pdf"]
    assert "Formel" in flags["Einheiten.pdf"][0], "Ohm-/Mikrozeichen übersehen"
    assert "Formel" not in flags["Aufzaehlung.pdf"][0], "Aufzählungspunkt oder Fußnotenstern als Formel"
    assert "Formel" in flags["UnitFontSize.pdf"][0], "superscript missed with 1 Tf and a scaled text matrix"
    assert "Zeichen prüfen" in flags["ControlChars.pdf"][0], "control-character text not flagged"
    assert "Formel" not in flags["Arrow.pdf"][0], "arrow bullet flagged as formula"
    assert "Grafik" not in flags["FormLogo.pdf"][0], "small logo inside a Form XObject flagged as graphic"
    assert "Grafik" in flags["FormPhoto.pdf"][0], "large image inside a Form XObject missed"

    # --alt: Eine Fachprüfung am Rohtext gilt nicht mehr, wenn die Seite neu als Formel/Grafik markiert wird
    # und das Original noch nicht angesehen wurde.
    alt_manifest = json.loads((art_out / "manifest.json").read_text(encoding="utf-8"))
    alt_manifest[0]["page_index"][0].update(flags=[], text_read=True, subject_review="fachlich-geprüft")
    alt_manifest[0]["page_index"][2].update(text_read=True, subject_review="fachlich-geprüft")
    (art_out / "manifest.json").write_text(json.dumps(alt_manifest, ensure_ascii=False), encoding="utf-8")
    r = lauf("extract", art_source, tmp / "artneu", "--alt", art_out)
    assert r.returncode == 0, r.stdout + r.stderr
    neu = json.loads((tmp / "artneu" / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"]
    assert neu[0]["text_read"] is True and neu[0]["subject_review"] == "offen", neu[0]
    assert neu[2]["subject_review"] == "fachlich-geprüft", "unveränderte Seite verlor ihren Prüfstatus"

    sys.path.insert(0, str(SKRIPT.parent))
    from sichtung import trennung
    assert trennung("Verarbei\ufffetung der Commit\ufffeNachricht") == "Verarbeitung der Commit-Nachricht"

    from sichtung import damaged_text  # normal English, German and Arabic text is not damaged
    for text in ("Measurement uncertainty and calibration.", "Gr\u00f6\u00dfe, Ma\u00df und \u00dcbung f\u00fcr \u00c4u\u00dferes.",
                 "\u0627\u0644\u0642\u064a\u0627\u0633 \u0648\u0627\u0644\u0645\u0639\u0627\u064a\u0631\u0629",
                 "Tab\tand form feed\x0c between pages are allowed."):
        assert not damaged_text(text), text
    assert damaged_text("\x04\x05\x06\x04\x07\x08 text \x0b\x0c\x04\x08"), "control characters not detected"
    assert damaged_text("Replacement \ufffd character")

    from sichtung import quellverweis
    assert quellverweis(tmp / "quelle" / "Test.pdf", tmp / "out" / "md") == "../../quelle/Test.pdf"
    if sys.platform == "win32":  # Quelle und Ausgabe auf verschiedenen Laufwerken: absoluter Verweis statt Abbruch
        assert quellverweis(Path("D:/Kurs/Test.pdf"), Path("C:/Sichtung/md")) == "D:/Kurs/Test.pdf"
        assert (Path("C:/Sichtung/md") / "D:/Kurs/Test.pdf").resolve() == Path("D:/Kurs/Test.pdf").resolve()

# Robustness (spec 5H, decision 10): one unreadable PDF must not stop the folder run.
# Cleanup errors ignored: pypdfium2 keeps a 0-page PDF open after its error, and Windows cannot delete open files.
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp = Path(tmp)
    quelle = tmp / "mixed"
    quelle.mkdir()
    c = canvas.Canvas(str(quelle / "Good.pdf"))
    c.drawString(72, 700, "Readable page with enough body text for the index.")
    c.showPage(); c.save()
    good = (quelle / "Good.pdf").read_bytes()
    (quelle / "Truncated.pdf").write_bytes(good[:len(good) // 2])
    c = canvas.Canvas(str(quelle / "Locked.pdf"), encrypt="secret")
    c.drawString(72, 700, "Locked page")
    c.showPage(); c.save()
    import pypdfium2
    with pypdfium2.PdfDocument.new() as leer:  # PDFium itself reports this saved 0-page file as a password error
        leer.save(quelle / "NoPages.pdf")

    r = lauf("extract", quelle, tmp / "out")
    assert r.returncode != 0, "unreadable PDFs must give a non-zero exit"
    assert "Traceback" not in r.stderr, r.stderr
    manifest = {d["pdf"]: d for d in json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))}
    assert manifest["Good.pdf"]["pages"] == 1 and "fehler" not in manifest["Good.pdf"]
    assert (tmp / "out" / "md" / "Good.md").is_file()
    for name in ("Truncated.pdf", "Locked.pdf", "NoPages.pdf"):
        assert manifest[name]["fehler"] and manifest[name]["sha256"] == hashlib.sha256((quelle / name).read_bytes()).hexdigest()
    assert "Passwort" in manifest["Locked.pdf"]["fehler"]
    assert "Passwort" not in manifest["NoPages.pdf"]["fehler"], "PDFium reports 0 pages as a password error"
    index = (tmp / "out" / "Seitenindex.md").read_text(encoding="utf-8")
    assert index.count("nicht lesbar: ") == 3, index
    r = lauf("check", tmp / "out")
    assert r.returncode != 0 and r.stdout.count("WARNUNG") == 3 and "FEHLER" not in r.stdout, r.stdout
    r = lauf("search", tmp / "out", "Readable")
    assert r.returncode == 0 and json.loads(r.stdout)["gesamt"] == 1, r.stdout + r.stderr
    r = lauf("read", tmp / "out", "Locked.pdf", 1)
    assert r.returncode != 0 and "Traceback" not in r.stderr and "nicht lesbar" in r.stderr, r.stderr

    # Atomic output (spec 5H): the target appears only after a passing check; an abort leaves nothing behind.
    assert not list(tmp.glob("out.tmp-*")), "temporary folder left after a successful run"
    import contextlib, sichtung
    (tmp / "atomic").mkdir()  # an existing empty target must stay untouched
    for name, broken in (("inhaltsarten", lambda *a: 1 / 0), ("check", lambda *a, **k: 1)):
        original = getattr(sichtung, name)
        setattr(sichtung, name, broken)
        try:
            with contextlib.suppress(ZeroDivisionError), contextlib.redirect_stdout(None):
                sichtung.extract(quelle, tmp / "atomic")
        finally:
            setattr(sichtung, name, original)
        assert not any((tmp / "atomic").iterdir()) and not list(tmp.glob("atomic.tmp-*")), name
    fremd = tmp / f"foreign.tmp-{os.getpid()}"  # same name as our temp folder, but not ours: never delete it
    fremd.mkdir()
    (fremd / "keep.txt").write_text("keep", encoding="utf-8")
    with contextlib.suppress(FileExistsError), contextlib.redirect_stdout(None):
        sichtung.extract(quelle, tmp / "foreign")
    assert (fremd / "keep.txt").is_file(), "extract deleted a folder it did not create"

    # Password (decision 11): only from PAGECITE_PASSWORD or one hidden prompt per run, never as an argument.
    locked = tmp / "locked"
    locked.mkdir()
    shutil.copy(quelle / "Good.pdf", locked)
    shutil.copy(quelle / "Locked.pdf", locked)
    c = canvas.Canvas(str(locked / "Locked2.pdf"), encrypt="secret")
    c.drawString(72, 700, "Second locked page")
    c.showPage(); c.save()
    r = lauf("extract", locked, tmp / "wrong", env={**os.environ, "PAGECITE_PASSWORD": "nope"})
    assert r.returncode != 0 and "Passwort" in json.loads((tmp / "wrong" / "manifest.json").read_text(encoding="utf-8"))[1]["fehler"]
    r = lauf("extract", locked, tmp / "unlocked", env={**os.environ, "PAGECITE_PASSWORD": "secret"})
    assert r.returncode == 0 and r.stdout.count("Klartext") == 2, r.stdout + r.stderr
    r = lauf("check", tmp / "unlocked")  # no password here: the SHA-256 match is enough
    assert r.returncode == 0 and "FEHLER" not in r.stdout, r.stdout
    assert json.loads(lauf("search", tmp / "unlocked", "Second locked").stdout)["gesamt"] == 1
    r = lauf("render", locked / "Locked.pdf", 1, tmp / "bilder", env={**os.environ, "PAGECITE_PASSWORD": "secret"})
    assert r.returncode == 0, r.stderr
    assert "--password" not in lauf("extract", "--help").stdout

    stdin, stderr, getpass = sys.stdin, sys.stderr, sichtung.getpass.getpass
    sys.stdin = sys.stderr = type("Tty", (), {"isatty": lambda self: True, "write": lambda self, s: None})()
    try:
        for answer, ok in (("secret", True), ("nope", False)):  # a wrong answer must not prompt again per file
            prompts = []
            sichtung.getpass.getpass = lambda prompt: prompts.append(prompt) or answer
            with contextlib.redirect_stdout(None):
                assert (sichtung.extract(locked, tmp / f"asked-{answer}") == 0) == ok
            assert len(prompts) == 1, prompts
        sys.stderr = io.StringIO()  # Windows: stdin=NUL claims to be a TTY, stderr is a pipe -> must not prompt
        prompts = []
        with contextlib.redirect_stdout(None):
            assert sichtung.extract(locked, tmp / "no-console") != 0
        assert not prompts, "prompted without a console"
    finally:
        sys.stdin, sys.stderr, sichtung.getpass.getpass = stdin, stderr, getpass

    # Render limit (spec 5H): 40 megapixels; a page of 14400 pt x 14400 pt would need 467 MP at scale 1.5.
    gross = tmp / "huge"
    gross.mkdir()
    c = canvas.Canvas(str(gross / "Huge.pdf"), pagesize=(14400, 14400))
    c.drawString(72, 700, "x")
    c.showPage(); c.save()
    r = lauf("render", gross / "Huge.pdf", 1, tmp / "huge-png", "--scale", 1)
    assert r.returncode != 0 and "0.43" in r.stderr and "Traceback" not in r.stderr, r.stderr
    r = lauf("extract", gross, tmp / "huge-out")
    assert r.returncode == 0, r.stdout + r.stderr
    bild = json.loads((tmp / "huge-out" / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"][0]["image"]
    with Image.open(tmp / "huge-out" / bild) as png:
        assert png.width * png.height <= 40_000_000, png.size

print("Selbsttest bestanden")
