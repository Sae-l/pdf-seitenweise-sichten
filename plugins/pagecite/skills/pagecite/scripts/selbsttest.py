#!/usr/bin/env python3
"""Self-test for sichtung.py: python scripts/selbsttest.py (also needs reportlab)."""
import hashlib, io, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

from reportlab.pdfgen import canvas
from PIL import Image

SCRIPT = Path(__file__).with_name("sichtung.py")
os.environ.pop("PAGECITE_PASSWORD", None)  # a developer's own password must not change the results


def run(*args, env=None):
    # stdin closed: no test may wait for a password prompt
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                          stdin=subprocess.DEVNULL, env=env)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    source_dir = tmp / "quelle"
    source_dir.mkdir()
    assert run("extract", source_dir, tmp / "leer" / "out").returncode != 0
    assert not (tmp / "leer").exists(), "an empty source produced a seemingly valid index"
    assert run("extract", tmp / "fehlt", tmp / "leer").returncode != 0
    pdf = source_dir / "Test.pdf"
    c = canvas.Canvas(str(pdf))
    for heading, lines in [("Kapitel 1 Einführung in die Mechanik", ["Grundbegriffe der Kinematik"]),
                         ("Formeln", ["F = m · a, Einheit kg·m/s²", "Aufgabe 1: Kraft berechnen"]),
                         ("Endantworten:", ["12 N"]), (None, [])]:
        c.drawString(72, 800, "Mechanik Skript WS")  # header on every page
        c.drawString(72, 40, "Seite 1")
        if heading:
            c.drawString(72, 750, heading)
            for i, z in enumerate(lines):
                c.drawString(72, 730 - 20 * i, z)
        c.showPage()
    c.save()
    shutil.copy(pdf, source_dir / "Kopie.pdf")  # byte-identical duplicate

    r = run("extract", source_dir, tmp / "out")
    assert r.returncode == 0, r.stdout + r.stderr
    index = (tmp / "out" / "Seitenindex.md").read_text(encoding="utf-8")
    lines = [z for z in index.splitlines() if z.startswith("- S.")]
    assert len(lines) == 4, index                                    # duplicate not indexed twice
    assert "Byte-identisch mit Kopie.pdf" in index or "Byte-identisch mit Test.pdf" in index
    assert "Mechanik Skript WS" not in index and "Seite 1" not in "".join(lines), index  # a header is not a title
    assert lines[0].startswith("- S. 1: Kapitel 1 Einführung")
    assert "Aufgabe/Beispiel" in lines[1] and "Aufgabe/Beispiel" not in lines[0]
    assert "Endantworten-Abschnitt" in lines[2] and "Endantworten-Abschnitt" not in lines[1]
    assert "wenig Text" in lines[3]  # all test pages are short; the empty page must be flagged
    manifest = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
    pages = next(d for d in manifest if "page_index" in d)["page_index"]
    assert pages[0]["text_read"] is False and pages[0]["subject_review"] == "offen"
    assert pages[3]["image"] and (tmp / "out" / pages[3]["image"]).exists()

    assert run("extract", source_dir, tmp / "out").returncode != 0, "an existing index was not protected"
    assert run("check", tmp / "out").returncode == 0

    # Each mutation is reset on its own: an earlier failure must not hide a later one.
    mf = tmp / "out" / "manifest.json"
    manifest_bytes = mf.read_bytes()
    canonical = next(d for d in manifest if "page_index" in d)
    image_file = tmp / "out" / pages[3]["image"]
    image_bytes = image_file.read_bytes()
    image_file.unlink()
    assert run("check", tmp / "out").returncode != 0, "missing image overlooked"
    image_file.write_bytes(image_bytes)
    for invalid in ("{", "{}", "[]"):
        mf.write_text(invalid, encoding="utf-8")
        r = run("check", tmp / "out")
        assert r.returncode != 0 and "Traceback" not in r.stderr
    mf.write_bytes(manifest_bytes)
    for change in (lambda d: d[0]["page_index"][0].update(page=2),
                   lambda d: d[0]["page_index"][0].update(image="../fremd.png"),
                   lambda d: d[0].update(markdown="../fremd.md")):
        bad = json.loads(manifest_bytes)
        change(bad)
        mf.write_text(json.dumps(bad), encoding="utf-8")
        assert run("check", tmp / "out").returncode != 0
    mf.write_bytes(manifest_bytes)
    for broken in ("# Leer\n", index.replace("- S. 2:", "- S. 1:"), index.replace("[Markdown](md/", "[Markdown](falsch/")):
        (tmp / "out" / "Seitenindex.md").write_text(broken, encoding="utf-8")
        assert run("check", tmp / "out").returncode != 0
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")
    rawpath = tmp / "out" / canonical["markdown"]
    rawbytes = rawpath.read_bytes()
    rawpath.write_bytes(rawbytes + b"\nFalscher Zusatz\n")
    assert run("check", tmp / "out").returncode != 0, "changed raw text overlooked"
    rawpath.write_bytes(rawbytes)
    assert run("check", tmp / "out").returncode == 0
    # All metadata can agree with each other and still contradict the original page count.
    shortened = rawbytes.decode("utf-8").split("## PDF-Seite 4")[0]
    rawpath.write_text(shortened, encoding="utf-8")
    bad = json.loads(manifest_bytes)
    bad[0].update(pages=3, page_index=bad[0]["page_index"][:3], markdown_sha256=hashlib.sha256(rawpath.read_bytes()).hexdigest())
    mf.write_text(json.dumps(bad), encoding="utf-8")
    (tmp / "out" / "Seitenindex.md").write_text("\n".join(z for z in index.replace("(4 PDF-Seiten)", "(3 PDF-Seiten)").splitlines() if not z.startswith("- S. 4:")), encoding="utf-8")
    r = run("check", tmp / "out")
    assert r.returncode != 0 and "PDF page count" in r.stdout
    rawpath.write_bytes(rawbytes)
    mf.write_bytes(manifest_bytes)
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")

    # Limited search, page-wise reading and explicitly including solutions.
    r = run("search", tmp / "out", "Kinematik")
    assert r.returncode == 0, r.stderr
    found = json.loads(r.stdout)
    assert found["gesamt"] == 1 and found["treffer"][0]["pdf_seite"] == 1
    numbered = json.loads(run("search", tmp / "out", "Aufgabe 1").stdout)
    assert numbered["gesamt"] == 1 and numbered["treffer"][0]["pdf_seite"] == 2
    hidden = json.loads(run("search", tmp / "out", "12 N").stdout)
    assert hidden["gesamt"] == 0 and hidden["seiten_ausgeblendet"] >= 1, "solution protection does not report hidden pages"
    unhidden = json.loads(run("search", tmp / "out", "12 N", "--mit-antworten").stdout)
    assert unhidden["gesamt"] == 1 and unhidden["seiten_ausgeblendet"] == 0
    assert run("search", tmp / "out", "", "--limit", 0).returncode != 0
    page = json.loads(run("read", tmp / "out", canonical["pdf"], 3).stdout)
    assert "12 N" not in page["text"] and page["antworten_ausgeblendet"] and page["bild"] is None
    page = json.loads(run("read", tmp / "out", canonical["pdf"], 1).stdout)
    first = json.loads(run("read", tmp / "out", canonical["pdf"], 1, "--zeichen", 20).stdout)
    rest = json.loads(run("read", tmp / "out", canonical["pdf"], 1, "--offset", 20).stdout)
    assert first["naechster_offset"] == 20 and first["text"] + rest["text"] == page["text"]
    assert run("read", tmp / "out", canonical["pdf"], 99).returncode != 0
    assert run("read", tmp / "out", canonical["pdf"], 1, "--offset", 99999).returncode != 0

    note = tmp / "geprueft.md"
    note.write_text("# Kinematik\nArbeitsfassung mit Quellenbezug.\n", encoding="utf-8")
    r = run("save", tmp / "out", canonical["pdf"], 1, note, "--status", "original-geprüft")
    assert r.returncode == 0, r.stderr
    asset = Path(json.loads(r.stdout)["datei"])
    assert run("save", tmp / "out", canonical["pdf"], 1, note).returncode != 0
    reused = json.loads(run("read", tmp / "out", canonical["pdf"], 1, "--arbeitsfassung").stdout)
    assert reused["text"] == note.read_text(encoding="utf-8")
    assert reused["arbeitsfassung"]["status"] == "original-geprüft"
    assert json.loads(mf.read_text(encoding="utf-8")) == manifest, "save must not invent review marks"
    asset.write_text("verändert", encoding="utf-8")
    assert run("read", tmp / "out", canonical["pdf"], 1, "--arbeitsfassung").returncode != 0
    assert run("save", tmp / "out", canonical["pdf"], 3, note).returncode != 0

    (tmp / "out" / "Seitenindex.md").unlink()
    r = run("check", tmp / "out")
    assert r.returncode != 0 and "Seitenindex.md" in r.stdout, "missing Seitenindex.md overlooked"
    (tmp / "out" / "Seitenindex.md").write_text(index, encoding="utf-8")

    shutil.copy(pdf, source_dir / "Neu.pdf")
    r = run("check", tmp / "out")
    assert r.returncode != 0 and "Neu.pdf" in r.stdout, r.stdout
    (source_dir / "Neu.pdf").unlink()

    md = tmp / "out" / next(d for d in manifest if "markdown" in d)["markdown"]
    original = md.read_text(encoding="utf-8")
    md.write_text(original.replace("## PDF-Seite 2", "## PDF-Seite 1"), encoding="utf-8")
    assert run("check", tmp / "out").returncode != 0, "duplicate page number overlooked"
    md.unlink()
    assert run("check", tmp / "out").returncode != 0, "missing Markdown overlooked"
    md.write_text(original, encoding="utf-8")

    protected = tmp / "geschuetzt"
    protected.mkdir()
    (protected / "manifest.json").write_text("[]", encoding="utf-8")
    assert run("extract", source_dir, protected).returncode != 0
    assert (protected / "manifest.json").read_text(encoding="utf-8") == "[]"
    assert run("check", protected).returncode != 0

    # Review status and hand-rendered images are carried over with --alt
    pages[1].update(text_read=True, original_image_viewed=True, image="bilder/hand-S002.png")
    (tmp / "out" / "bilder" / "hand-S002.png").write_bytes(b"png")
    (tmp / "out" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    r = run("extract", source_dir, tmp / "neu", "--alt", tmp / "out")
    assert r.returncode == 0 and "review records carried over" in r.stdout, r.stdout + r.stderr
    fresh = next(d for d in json.loads((tmp / "neu" / "manifest.json").read_text(encoding="utf-8")) if "page_index" in d)
    assert fresh["page_index"][1]["text_read"] is True and fresh["page_index"][1]["original_image_viewed"] is True
    assert (tmp / "neu" / fresh["page_index"][1]["image"]).read_bytes() == b"png"

    # Without an old checksum there is no proof that the sources are unchanged.
    no_hash = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
    for d in no_hash:
        d.pop("sha256", None)
    (tmp / "out" / "manifest.json").write_text(json.dumps(no_hash), encoding="utf-8")
    assert run("check", tmp / "out").returncode != 0
    r = run("extract", source_dir, tmp / "ohne_hash", "--alt", tmp / "out")
    assert r.returncode == 0, r.stdout + r.stderr
    no_hash_doc = next(d for d in json.loads((tmp / "ohne_hash" / "manifest.json").read_text(encoding="utf-8")) if "page_index" in d)
    assert no_hash_doc["page_index"][1]["text_read"] is False
    assert no_hash_doc["page_index"][1]["original_image_viewed"] is False
    assert (tmp / "ohne_hash" / no_hash_doc["page_index"][1]["image"]).read_bytes() != b"png"

    # Changed PDF: check reports STALE, the old review status is not carried over
    pdf.write_bytes(pdf.read_bytes() + b"\n%geaendert\n")
    r = run("check", tmp / "neu")
    assert r.returncode != 0 and "STALE" in r.stdout, r.stdout
    run("extract", source_dir, tmp / "neu2", "--alt", tmp / "neu")
    fresh2 = json.loads((tmp / "neu2" / "manifest.json").read_text(encoding="utf-8"))
    test = next(d for d in fresh2 if d["pdf"] == "Test.pdf")
    assert test["page_index"][1]["text_read"] is False, "status of a changed PDF was carried over"

    r = run("render", pdf, 2, tmp / "bilder")
    assert r.returncode == 0 and (tmp / "bilder" / "Test-S002.png").exists(), r.stderr
    assert run("render", pdf, 9, tmp / "bilder").returncode != 0
    image_file = tmp / "bilder" / "Test-S002.png"
    mtime_before = image_file.stat().st_mtime_ns
    assert run("render", pdf, 2, tmp / "bilder").returncode == 0
    assert image_file.stat().st_mtime_ns == mtime_before, "unchanged image rendered again needlessly"
    assert run("render", pdf, 2, tmp / "bilder", "--scale", 3).returncode != 0
    assert image_file.stat().st_mtime_ns == mtime_before, "a different render request overwrote an image"
    for scale in ("0", "nan", "inf", "7"):
        assert run("render", pdf, 2, tmp / "bilder", "--scale", scale).returncode != 0

    pdf.unlink()
    assert run("check", tmp / "neu2").returncode != 0, "removed PDF overlooked"

    # Equal old image names of different PDFs must not overwrite each other.
    collision_source = tmp / "bildquellen"
    collision_source.mkdir()
    for name in ("A", "B"):
        c = canvas.Canvas(str(collision_source / f"{name}.pdf"))
        c.drawString(72, 750, f"Dokument {name}")
        c.showPage()
        c.save()
    old = tmp / "alte_bilder"
    r = run("extract", collision_source, old)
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
    r = run("extract", collision_source, new, "--alt", old)
    assert r.returncode == 0, r.stdout + r.stderr
    new_records = json.loads((new / "manifest.json").read_text(encoding="utf-8"))
    assert len({d["page_index"][0]["image"] for d in new_records}) == 2, "carried-over images collide"
    for doc in new_records:
        page = doc["page_index"][0]
        assert page["original_image_viewed"] is True
        assert (new / page["image"]).read_bytes() == expected[doc["pdf"]], "carried-over image changed"

    # First-page headers, mixed solution pages and continuation pages without a new marker.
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
    r = run("extract", source, out)
    assert r.returncode == 0, r.stderr
    idx = (out / "Seitenindex.md").read_text(encoding="utf-8")
    assert "Institut fuer" not in idx and "Lehre und Forschung" not in idx
    assert "Aufgabe Algebra" in idx and "98765" not in idx and "54321" not in idx
    for keyword in ("98765", "54321"):
        assert json.loads(run("search", out, keyword).stdout)["gesamt"] == 0
    mixed = json.loads(run("read", out, "Algebra.pdf", 1).stdout)
    assert "Aufgabe Algebra" in mixed["text"] and "98765" not in mixed["text"] and mixed["bild"] is None
    hits = json.loads(run("search", out, "Aufgabe", "--limit", 1).stdout)
    assert hits["gesamt"] == 2 and len(hits["treffer"]) == 1 and hits["naechster_offset"] == 1
    more = json.loads(run("search", out, "Aufgabe", "--limit", 1, "--offset", 1).stdout)
    assert more["treffer"][0]["pdf"] != hits["treffer"][0]["pdf"] and more["naechster_offset"] is None
    assert run("extract", source, source / "ausgabe").returncode != 0

    # Image/vector pages without text stay visible as needing a visual check.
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
    assert run("extract", scan_source, scan_out).returncode == 0
    result = json.loads(run("search", scan_out, "unbekanntes Thema").stdout)
    assert result["gesamt"] == 0 and result["seiten_mit_bildbedarf"] == 2
    for number in (1, 2):
        page = json.loads(run("read", scan_out, "Bild.pdf", number).stdout)
        assert page["bild"] and page["status"]["original_image_viewed"] is False
        with Image.open(page["bild"]) as image:
            assert image.width > 100 and image.height > 100
    r = run("save", scan_out, "Bild.pdf", 1, raster)
    assert r.returncode == 0, r.stderr
    note = json.loads(run("read", scan_out, "Bild.pdf", 1, "--arbeitsfassung").stdout)
    assert note["text"] == "" and Path(note["arbeitsfassung"]["datei"]).read_bytes() == raster.read_bytes()
    assert note["arbeitsfassung"]["status"] == "offen"
    invalid = tmp / "kaputt.png"
    invalid.write_bytes(b"kein Bild")
    assert run("save", scan_out, "Bild.pdf", 2, invalid).returncode != 0
    invalid = tmp / "kaputt.txt"
    invalid.write_bytes(b"\xff\xfe")
    assert run("save", scan_out, "Bild.pdf", 2, invalid).returncode != 0
    assert not (scan_out / "arbeitsfassung" / "Bild-S002.json").exists()

    # A solutions chapter in the table of contents must not hide the rest of the script.
    toc_source = tmp / "skript"
    toc_source.mkdir()
    c = canvas.Canvas(str(toc_source / "Skript.pdf"))
    for lines in (["Inhaltsverzeichnis", "Kapitel 1 Kinematik", "Lösungen", "Anhang"],
                   ["Kapitel 1 Kinematik", "Geschwindigkeit v = s/t"],
                   ["Kapitel 2 Energie", "E = 1/2 m v^2"],
                   ["Lösungen", "v = 3 m/s"]):
        for i, z in enumerate(lines):
            c.drawString(72, 760 - 20 * i, z)
        c.showPage()
    c.save()
    toc_out = tmp / "skriptsichtung"
    r = run("extract", toc_source, toc_out)
    assert r.returncode == 0, r.stdout + r.stderr
    energy = json.loads(run("search", toc_out, "Energie").stdout)
    assert energy["gesamt"] == 1 and energy["treffer"][0]["pdf_seite"] == 3, "the table of contents locks the script"
    assert json.loads(run("search", toc_out, "3 m/s").stdout)["gesamt"] == 0, "real solutions chapter visible"
    toc_doc = json.loads((toc_out / "manifest.json").read_text(encoding="utf-8"))[0]
    assert toc_doc["answer_start_page"] == 4

    # pdfium returns end-of-line hyphenation as U+FFFE; hyphenated words must stay findable.
    hyphen_source = tmp / "trennung"
    hyphen_source.mkdir()
    c = canvas.Canvas(str(hyphen_source / "Trennung.pdf"))
    c.drawString(72, 760, "welche einzelne Code-")
    c.drawString(72, 740, "zeile fehlt")
    c.showPage()
    c.save()
    hyphen_out = tmp / "trennsichtung"
    r = run("extract", hyphen_source, hyphen_out)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "\ufffe" not in (hyphen_out / "md" / "Trennung.md").read_text(encoding="utf-8"), "U+FFFE in the Markdown"
    assert json.loads(run("search", hyphen_out, "Codezeile").stdout)["gesamt"] == 1, "hyphenated word not found"
    # Super-/subscripts are lost in the raw text (mc² → mc2): flag the page as a formula and render it in advance.
    # Paths of a slide template on every page are not a graphic, a diagram with many paths is.
    kinds_source = tmp / "inhaltsarten"
    kinds_source.mkdir()
    c = canvas.Canvas(str(kinds_source / "Arten.pdf"))
    for kind in ("hoch", "tief", "normal", "diagramm"):
        for i in range(20):  # template: frame lines on every page
            c.line(20 + i, 20, 20 + i, 30)
        c.setFont("Helvetica", 12)
        for i in range(8):
            c.drawString(72, 600 - 18 * i, f"Fließtext Zeile {i} mit ausreichend vielen Zeichen für eine volle Seite.")
        if kind == "hoch":
            c.drawString(72, 760, "Energie E = mc")
            c.setFont("Helvetica", 8)
            c.drawString(72 + c.stringWidth("Energie E = mc", "Helvetica", 12), 766, "2")
        elif kind == "tief":
            c.drawString(72, 760, "Messwert x")
            c.setFont("Helvetica", 8)
            c.drawString(72 + c.stringWidth("Messwert x", "Helvetica", 12), 756, "i")
        elif kind == "diagramm":
            for i in range(60):
                c.line(100 + 5 * i, 300, 100 + 5 * i, 300 + (i * 7) % 120)
        c.showPage()
    c.save()
    kinds_out = tmp / "artsichtung"
    r = run("extract", kinds_source, kinds_out)
    assert r.returncode == 0, r.stdout + r.stderr
    kinds = json.loads((kinds_out / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"]
    assert "mc2" in (kinds_out / "md" / "Arten.md").read_text(encoding="utf-8"), "test assumption: the superscript is lost"
    assert ["Formel" in p["flags"] for p in kinds] == [True, True, False, False], [p["flags"] for p in kinds]
    assert ["Grafik" in p["flags"] for p in kinds] == [False, False, False, True], [p["flags"] for p in kinds]
    assert [bool(p["image"]) for p in kinds] == [True, True, False, True], "suspect pages not rendered in advance"

    # Review findings PR #27: title/subtitle is not a superscript; a small LaTeX subscript (0.15 em) counts;
    # pure diagram documents and single pages keep [Grafik]; a slide background is not a graphic.
    cases = tmp / "faelle"
    cases.mkdir()

    def document(name, pages, draw):
        c = canvas.Canvas(str(cases / name))
        for number in range(pages):
            draw(c, number)
            c.setFont("Helvetica", 11)
            for i in range(6):
                c.drawString(72, 500 - 16 * i, f"Fließtext Zeile {i} mit ausreichend vielen Zeichen für eine Seite.")
            c.showPage()
        c.save()

    def title_page(c, _):
        c.setFont("Helvetica-Bold", 32); c.drawString(72, 700, "Kapitel Mechanik")
        c.setFont("Helvetica", 20); c.drawString(72, 672, "Kraft und Bewegung")

    def small_subscript(c, _):
        c.setFont("Helvetica", 10); c.drawString(72, 700, "Messwert x")
        c.setFont("Helvetica", 7); c.drawString(72 + c.stringWidth("Messwert x", "Helvetica", 10), 698.5, "i")

    def diagram(c, _):
        for i in range(100):
            c.line(100 + 3 * i, 600, 100 + 3 * i, 600 + (i * 7) % 90)

    background = tmp / "hintergrund.png"
    Image.new("RGB", (60, 80), "white").save(background)

    def slide(c, _):
        c.drawImage(str(background), 0, 0, width=595, height=842)

    def units(c, _):
        c.setFont("Helvetica", 11); c.drawString(72, 700, "Widerstand 5 Ω, Kapazität 3 µF")

    document("Titel.pdf", 2, title_page)
    document("Tiefklein.pdf", 1, small_subscript)
    document("Diagramme.pdf", 6, diagram)
    document("Einseite.pdf", 1, diagram)
    document("Folien.pdf", 5, slide)
    def bullets(c, _):  # real false alarm from pdf.js/tracemonkey.pdf: smaller, shifted bullets and footnote asterisks
        for i, text_line in enumerate(("Erster Punkt der Liste", "Zweiter Punkt der Liste")):
            c.setFont("Helvetica", 8); c.drawString(72, 703 - 16 * i, "•")
            c.setFont("Helvetica", 11); c.drawString(80, 700 - 16 * i, text_line)
        c.drawString(72, 650, "Autorin Muster")
        c.setFont("Helvetica", 7); c.drawString(72 + c.stringWidth("Autorin Muster", "Helvetica", 11), 655, "*+")

    document("Einheiten.pdf", 1, units)
    document("Aufzaehlung.pdf", 1, bullets)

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
        (cases / name).write_bytes(out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))

    body = b"".join(b"11 0 0 11 72 %d Tm (Body text line %d with enough characters for a full page.) Tj " % (500 - 16 * i, i)
                    for i in range(6))
    # 1 Tf plus a scaled text matrix: pdfium reports font size 1.0 for every character.
    raw_pdf("UnitFontSize.pdf", b"BT /F1 1 Tf " + body + b"12 0 0 12 72 700 Tm (Energy E = mc) Tj 8 0 0 8 156.7 706 Tm (2) Tj ET")
    # Broken ToUnicode mapping: extracted text is mostly control characters (TAMReview.pdf, pages 2-22).
    raw_pdf("ControlChars.pdf", b"BT /F1 11 Tf " + body.replace(b"Body text line", bytes(range(1, 9)) * 4) + b"ET")

    def arrow(c, _):  # an arrow used as a bullet is not a formula
        c.setFont("Helvetica", 11); c.drawString(72, 700, "→ Summary of the session")

    def form_logo(c, _):  # images inside a Form XObject: bounds must be in page space
        c.beginForm("logo"); c.drawImage(str(background), 0, 0, 500, 400); c.endForm()
        c.saveState(); c.translate(500, 780); c.scale(0.05, 0.05); c.doForm("logo"); c.restoreState()

    def form_photo(c, _):
        c.beginForm("photo"); c.drawImage(str(background), 0, 0, 50, 40); c.endForm()
        c.saveState(); c.translate(100, 550); c.scale(6, 6); c.doForm("photo"); c.restoreState()

    document("Arrow.pdf", 1, arrow)
    document("FormLogo.pdf", 1, form_logo)
    document("FormPhoto.pdf", 1, form_photo)
    cases_out = tmp / "faellesichtung"
    r = run("extract", cases, cases_out)
    assert r.returncode == 0, r.stdout + r.stderr
    flags = {d["pdf"]: [p["flags"] for p in d["page_index"]]
             for d in json.loads((cases_out / "manifest.json").read_text(encoding="utf-8"))}
    assert not any("Formel" in f for f in flags["Titel.pdf"]), flags["Titel.pdf"]
    assert "Formel" in flags["Tiefklein.pdf"][0], "small subscript overlooked"
    assert all("Grafik" in f for f in flags["Diagramme.pdf"]), flags["Diagramme.pdf"]
    assert "Grafik" in flags["Einseite.pdf"][0], "diagram on a single page overlooked"
    assert not any("Grafik" in f for f in flags["Folien.pdf"]), flags["Folien.pdf"]
    assert "Formel" in flags["Einheiten.pdf"][0], "ohm/micro sign overlooked"
    assert "Formel" not in flags["Aufzaehlung.pdf"][0], "bullet or footnote asterisk flagged as a formula"
    assert "Formel" in flags["UnitFontSize.pdf"][0], "superscript missed with 1 Tf and a scaled text matrix"
    assert "Zeichen prüfen" in flags["ControlChars.pdf"][0], "control-character text not flagged"
    assert "Formel" not in flags["Arrow.pdf"][0], "arrow bullet flagged as formula"
    assert "Grafik" not in flags["FormLogo.pdf"][0], "small logo inside a Form XObject flagged as graphic"
    assert "Grafik" in flags["FormPhoto.pdf"][0], "large image inside a Form XObject missed"

    # --alt: a subject review of the raw text no longer holds when the page is newly flagged as formula/graphic
    # and the original has not been viewed yet.
    old_manifest = json.loads((kinds_out / "manifest.json").read_text(encoding="utf-8"))
    old_manifest[0]["page_index"][0].update(flags=[], text_read=True, subject_review="fachlich-geprüft")
    old_manifest[0]["page_index"][2].update(text_read=True, subject_review="fachlich-geprüft")
    (kinds_out / "manifest.json").write_text(json.dumps(old_manifest, ensure_ascii=False), encoding="utf-8")
    r = run("extract", kinds_source, tmp / "artneu", "--alt", kinds_out)
    assert r.returncode == 0, r.stdout + r.stderr
    fresh = json.loads((tmp / "artneu" / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"]
    assert fresh[0]["text_read"] is True and fresh[0]["subject_review"] == "offen", fresh[0]
    assert fresh[2]["subject_review"] == "fachlich-geprüft", "an unchanged page lost its review status"

    sys.path.insert(0, str(SCRIPT.parent))
    from sichtung import dehyphenate
    assert dehyphenate("Verarbei\ufffetung der Commit\ufffeNachricht") == "Verarbeitung der Commit-Nachricht"

    from sichtung import damaged_text  # normal English, German and Arabic text is not damaged
    for text in ("Measurement uncertainty and calibration.", "Gr\u00f6\u00dfe, Ma\u00df und \u00dcbung f\u00fcr \u00c4u\u00dferes.",
                 "\u0627\u0644\u0642\u064a\u0627\u0633 \u0648\u0627\u0644\u0645\u0639\u0627\u064a\u0631\u0629",
                 "Tab\tand form feed\x0c between pages are allowed."):
        assert not damaged_text(text), text
    assert damaged_text("\x04\x05\x06\x04\x07\x08 text \x0b\x0c\x04\x08"), "control characters not detected"
    assert damaged_text("Replacement \ufffd character")

    from sichtung import source_link
    assert source_link(tmp / "quelle" / "Test.pdf", tmp / "out" / "md") == "../../quelle/Test.pdf"
    if sys.platform == "win32":  # source and output on different drives: absolute link instead of an abort
        assert source_link(Path("D:/Kurs/Test.pdf"), Path("C:/Sichtung/md")) == "D:/Kurs/Test.pdf"
        assert (Path("C:/Sichtung/md") / "D:/Kurs/Test.pdf").resolve() == Path("D:/Kurs/Test.pdf").resolve()

# Robustness (spec 5H, decision 10): one unreadable PDF must not stop the folder run.
# Cleanup errors ignored: pypdfium2 keeps a 0-page PDF open after its error, and Windows cannot delete open files.
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp = Path(tmp)
    source_dir = tmp / "mixed"
    source_dir.mkdir()
    c = canvas.Canvas(str(source_dir / "Good.pdf"))
    c.drawString(72, 700, "Readable page with enough body text for the index.")
    c.showPage(); c.save()
    good = (source_dir / "Good.pdf").read_bytes()
    (source_dir / "Truncated.pdf").write_bytes(good[:len(good) // 2])
    c = canvas.Canvas(str(source_dir / "Locked.pdf"), encrypt="secret")
    c.drawString(72, 700, "Locked page")
    c.showPage(); c.save()
    import pypdfium2
    with pypdfium2.PdfDocument.new() as empty:  # PDFium itself reports this saved 0-page file as a password error
        empty.save(source_dir / "NoPages.pdf")

    r = run("extract", source_dir, tmp / "out")
    assert r.returncode != 0, "unreadable PDFs must give a non-zero exit"
    assert "Traceback" not in r.stderr, r.stderr
    manifest = {d["pdf"]: d for d in json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))}
    assert manifest["Good.pdf"]["pages"] == 1 and "fehler" not in manifest["Good.pdf"]
    assert (tmp / "out" / "md" / "Good.md").is_file()
    for name in ("Truncated.pdf", "Locked.pdf", "NoPages.pdf"):
        assert manifest[name]["fehler"] and manifest[name]["sha256"] == hashlib.sha256((source_dir / name).read_bytes()).hexdigest()
    assert "Passwort" in manifest["Locked.pdf"]["fehler"]
    assert "Passwort" not in manifest["NoPages.pdf"]["fehler"], "PDFium reports 0 pages as a password error"
    index = (tmp / "out" / "Seitenindex.md").read_text(encoding="utf-8")
    assert index.count("nicht lesbar: ") == 3, index
    r = run("check", tmp / "out")
    assert r.returncode != 0 and r.stdout.count("WARNING") == 3 and "ERROR" not in r.stdout, r.stdout
    r = run("search", tmp / "out", "Readable")
    assert r.returncode == 0 and json.loads(r.stdout)["gesamt"] == 1, r.stdout + r.stderr
    r = run("read", tmp / "out", "Locked.pdf", 1)
    assert r.returncode != 0 and "Traceback" not in r.stderr and "not readable" in r.stderr, r.stderr

    # Atomic output (spec 5H): the target appears only after a passing check; an abort leaves nothing behind.
    assert not list(tmp.glob("out.tmp-*")), "temporary folder left after a successful run"
    import contextlib, sichtung
    (tmp / "atomic").mkdir()  # an existing empty target must stay untouched
    for name, broken in (("content_kinds", lambda *a: 1 / 0), ("check", lambda *a, **k: 1)):
        original = getattr(sichtung, name)
        setattr(sichtung, name, broken)
        try:
            with contextlib.suppress(ZeroDivisionError), contextlib.redirect_stdout(None):
                sichtung.extract(source_dir, tmp / "atomic")
        finally:
            setattr(sichtung, name, original)
        assert not any((tmp / "atomic").iterdir()) and not list(tmp.glob("atomic.tmp-*")), name
    foreign = tmp / f"foreign.tmp-{os.getpid()}"  # same name as our temp folder, but not ours: never delete it
    foreign.mkdir()
    (foreign / "keep.txt").write_text("keep", encoding="utf-8")
    with contextlib.suppress(FileExistsError), contextlib.redirect_stdout(None):
        sichtung.extract(source_dir, tmp / "foreign")
    assert (foreign / "keep.txt").is_file(), "extract deleted a folder it did not create"

    # Password (decision 11): only from PAGECITE_PASSWORD or one hidden prompt per run, never as an argument.
    locked = tmp / "locked"
    locked.mkdir()
    shutil.copy(source_dir / "Good.pdf", locked)
    shutil.copy(source_dir / "Locked.pdf", locked)
    c = canvas.Canvas(str(locked / "Locked2.pdf"), encrypt="secret")
    c.drawString(72, 700, "Second locked page")
    c.showPage(); c.save()
    r = run("extract", locked, tmp / "wrong", env={**os.environ, "PAGECITE_PASSWORD": "nope"})
    assert r.returncode != 0 and "Passwort" in json.loads((tmp / "wrong" / "manifest.json").read_text(encoding="utf-8"))[1]["fehler"]
    r = run("extract", locked, tmp / "unlocked", env={**os.environ, "PAGECITE_PASSWORD": "secret"})
    assert r.returncode == 0 and r.stdout.count("plaintext") == 2, r.stdout + r.stderr
    r = run("check", tmp / "unlocked")  # no password here: the SHA-256 match is enough
    assert r.returncode == 0 and "ERROR" not in r.stdout, r.stdout
    assert json.loads(run("search", tmp / "unlocked", "Second locked").stdout)["gesamt"] == 1
    r = run("render", locked / "Locked.pdf", 1, tmp / "bilder", env={**os.environ, "PAGECITE_PASSWORD": "secret"})
    assert r.returncode == 0, r.stderr
    assert "--password" not in run("extract", "--help").stdout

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
    huge = tmp / "huge"
    huge.mkdir()
    c = canvas.Canvas(str(huge / "Huge.pdf"), pagesize=(14400, 14400))
    c.drawString(72, 700, "x")
    c.showPage(); c.save()
    r = run("render", huge / "Huge.pdf", 1, tmp / "huge-png", "--scale", 1)
    assert r.returncode != 0 and "0.43" in r.stderr and "Traceback" not in r.stderr, r.stderr
    r = run("extract", huge, tmp / "huge-out")
    assert r.returncode == 0, r.stdout + r.stderr
    image_file = json.loads((tmp / "huge-out" / "manifest.json").read_text(encoding="utf-8"))[0]["page_index"][0]["image"]
    with Image.open(tmp / "huge-out" / image_file) as png:
        assert png.width * png.height <= 40_000_000, png.size

print("Self-test passed")
