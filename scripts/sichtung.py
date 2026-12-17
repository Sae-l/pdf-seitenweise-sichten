#!/usr/bin/env python3
"""Store PDF text locally; the chat only needs the short page index.

  sichtung.py extract <pdf-folder> <new-output-folder> [--alt <previous-review-folder>] [--titel "<heading>"]
  sichtung.py check   <output-folder>
  sichtung.py render  <pdf-file> <page> <output-folder> [--scale 2]
  sichtung.py search <review-folder> <search-text> [--limit 5] [--offset 0]
  sichtung.py read   <review-folder> <pdf-name> <page> [--arbeitsfassung]
  sichtung.py save   <review-folder> <pdf-name> <page> <work-file> [--status offen]

Output (same layout as the earlier project helper):
  Seitenindex.md, manifest.json, md/<pdf>.md with "## PDF-Seite N", bilder/<pdf>-S###.png
Requires: pypdfium2. Originals are only read.
"""
from pathlib import Path
import argparse, collections, contextlib, ctypes, getpass, hashlib, io, json, math, os, re, shutil, statistics, sys
from urllib.parse import quote, unquote

try:
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
    from PIL import Image
except ImportError:
    sys.exit("PDF dependency missing: install pypdfium2 and Pillow from scripts/requirements.txt")

STATUS = dict(text_read=False, original_image_viewed=False, subject_review="offen")
PAGE_NUMBER = re.compile(r"^(Seite \d+( von \d+)?|\d+( / \d+)?|©.*)$")
ANSWERS = re.compile(r"(?im)^[ \t]*(?:Endantworten|Lösungen|Loesungen|Musterlösungen|Answers|Solutions)[ \t]*(?::|$)")


def dehyphenate(text):
    # pdfium reports end-of-line hyphens as U+FFFE; before a capital letter it is a real hyphen (Commit-Nachricht),
    # otherwise hyphenation (Code-zeile). shortcut: a lower-case letter after a real hyphen ("E-mail") loses the hyphen,
    # switch to glyph spacing if needed.
    return re.sub("\ufffe(?=[A-ZÄÖÜ])", "-", text).replace("\ufffe", "")


def source_link(source, md_folder):
    # Windows has no relative path between drives (PDFs on D:, output on C:); check reads both.
    try:
        return Path(os.path.relpath(source, md_folder)).as_posix()
    except ValueError:
        return Path(source).resolve().as_posix()


MATH_CHARS = re.compile("[∫∑∏√∂∇∆±×÷≤≥≈≠≡∞→⇒⇔∈∉⊂⊆∀∃α-ωΓΔΘΛΞΠΣΦΨΩµΩ]")  # including micro and ohm signs


ARROW_BULLET = re.compile(r"(?m)^[ \t]*[→⇒][ \t]")  # an arrow at the start of a line is a bullet, not math
CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f]")  # tab, newlines and form feed are normal


def damaged_text(raw):
    """True if the text has replacement or private-use characters, or is mostly control characters.

    A broken ToUnicode map yields control characters instead of letters (pdf.js TAMReview.pdf)."""
    visible = len(re.sub(r"\s", "", raw))
    return bool(re.search(r"[�-]", raw)) or len(CONTROL.findall(raw)) > .05 * max(visible, 1)


def content_kinds(page, textpage):
    """(Super-/subscript, positions of large raster images, number of vector paths) of a page.

    Super- and subscripts are lost silently in the raw text (mc² → mc2, xᵢ → xi): a smaller font
    directly right of the previous character, baseline slightly shifted (not: next line, subtitle)."""
    shifted, previous, tp = False, None, textpage.raw  # previous: (index, font size) of the last visible character
    x0, y0, x1, y1 = (ctypes.c_double() for _ in range(4))
    matrix = pdfium_c.FS_MATRIX()
    for i in range(textpage.count_chars()):
        if not chr(pdfium_c.FPDFText_GetUnicode(tp, i)).isalnum():  # whitespace, bullets, footnote asterisks
            continue
        # Effective size: many generators set 1 Tf and scale through the text matrix (pdfium then reports 1.0).
        pdfium_c.FPDFText_GetMatrix(tp, i, matrix)
        size = pdfium_c.FPDFText_GetFontSize(tp, i) * (math.hypot(matrix.c, matrix.d) or 1)
        if previous and abs(size - previous[1]) > .1 * max(size, previous[1]):
            pdfium_c.FPDFText_GetCharOrigin(tp, previous[0], x0, y0)
            pdfium_c.FPDFText_GetCharOrigin(tp, i, x1, y1)
            larger = max(size, previous[1])
            if 0 <= x1.value - x0.value < 2 * larger and .08 * larger < abs(y1.value - y0.value) < .6 * larger:
                shifted = True
                break
        previous = (i, size)
    area, images, path_count = page.get_width() * page.get_height(), [], 0
    for obj in page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE, pdfium_c.FPDF_PAGEOBJ_PATH)):
        if obj.type == pdfium_c.FPDF_PAGEOBJ_PATH:
            path_count += 1
            continue
        box, form = obj.get_bounds(), obj.container
        while form is not None:  # bounds inside a Form XObject are in form space
            box, form = form.get_matrix().on_rect(*box), form.container
        left, bottom, right, top = box
        if (right - left) * (top - bottom) > .02 * area:  # logos and icons do not count
            images.append((round(left), round(bottom), round(right), round(top)))
    return shifted, images, path_count


CONTENTS = re.compile(r"(?im)^[ \t]*(?:Inhaltsverzeichnis|Inhalt|Contents|Table of Contents)[ \t]*:?[ \t]*$")


def answer_marker(raw):
    """Start of the solutions; a chapter entry in the table of contents is not one."""
    return None if CONTENTS.search(raw) else ANSWERS.search(raw)


def output_path(folder, name):
    """Manifest paths must not lead out of the output folder, not even through links."""
    root = Path(folder).resolve()
    path = root / name
    if Path(name).is_absolute() or not path.resolve().is_relative_to(root) or path.resolve() == root:
        raise ValueError(f"Invalid output path: {name}")
    return path


def load_manifest(folder):
    data = json.loads((Path(folder) / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Manifest contains no PDF list")
    names = set()
    for doc in data:
        name = doc["pdf"]
        if not isinstance(name, str) or "/" in name or "\\" in name or Path(name).suffix.lower() != ".pdf" or name in names:
            raise ValueError("Invalid or duplicate PDF name in the manifest")
        names.add(name)
        if "fehler" in doc and (not isinstance(doc["fehler"], str) or not doc["fehler"]):
            raise ValueError(f"Invalid error entry: {name}")
        if "duplicate_of" in doc or "fehler" in doc:
            continue
        if type(doc["pages"]) is not int or doc["pages"] < 1:
            raise ValueError(f"Invalid page count: {name}")
        if (not isinstance(doc["page_index"], list) or any(type(p["page"]) is not int for p in doc["page_index"])
                or [p["page"] for p in doc["page_index"]] != list(range(1, doc["pages"] + 1))):
            raise ValueError(f"Manifest page order does not match: {name}")
        answer = doc.get("answer_start_page")
        if answer is not None and (type(answer) is not int or not 1 <= answer <= doc["pages"]):
            raise ValueError(f"Invalid start of final answers: {name}")
        output_path(folder, doc["markdown"])
        for page in doc["page_index"]:
            if not isinstance(page["flags"], list) or not all(isinstance(f, str) for f in page["flags"]):
                raise ValueError(f"Invalid page flags: {name}")
            for field in ("text_read", "original_image_viewed"):
                if type(page[field]) is not bool:
                    raise ValueError(f"Invalid review status: {name}")
            if not isinstance(page["subject_review"], str):
                raise ValueError(f"Invalid subject review: {name}")
            if page.get("image"):
                output_path(folder, page["image"])
    for doc in data:
        if "duplicate_of" in doc:
            original = next((d for d in data if d["pdf"] == doc["duplicate_of"] and "duplicate_of" not in d), None)
            if original is None or (doc.get("sha256") and original.get("sha256") and doc["sha256"] != original["sha256"]):
                raise ValueError(f"Invalid duplicate reference: {doc['pdf']}")
    return data


def page_sections(text):
    parts = re.split(r"(?m)^## PDF-Seite (\d+)\n", text)
    return [(int(parts[i]), parts[i + 1].strip().removeprefix("```text\n").removesuffix("```").rstrip())
            for i in range(1, len(parts), 2)]


def task_text(raw, page_no, answer_start):
    marker = answer_marker(raw)
    if marker:
        return raw[:marker.start()].rstrip(), True
    if answer_start is not None and page_no >= answer_start:
        return "", True
    return raw, False


def first_page_headers(sources, open_source):
    """Treat only recurring lines in the top band of the first page as headers."""
    counter, seen = collections.Counter(), set()
    for source in sources:
        digest = sha256(source)
        if digest in seen:
            continue
        seen.add(digest)
        doc, _ = open_source(source)
        if doc is None:
            continue
        with doc:
            page = doc[0]
            textpage = page.get_textpage()
            text = textpage.get_text_bounded(0, page.get_height() * .8, page.get_width(), page.get_height())
            counter.update({z.strip() for z in text.splitlines() if z.strip()
                            and not re.search(r"\b(Aufgabe|Beispiel|Kapitel|Chapter|Exercise)\b", z, re.I)})
            textpage.close()
            page.close()
    return {z for z, count in counter.items() if count >= max(2, len(seen) / 2)}


ENCRYPTED = "verschlüsselt, kein gültiges Passwort"


def open_pdf(source, password=None):
    """Return (document, None) or (None, reason) so one bad file does not stop the folder run."""
    try:
        # shortcut: pypdfium2 leaves a 0-page file open after this error (one handle until the process ends);
        # load from a file object closed here if a long-running process ever calls this.
        document = pdfium.PdfDocument(source, password=password)
    except pdfium.PdfiumError as error:
        # PDFium also reports a file without pages as a password error; only /Encrypt proves encryption.
        if getattr(error, "err_code", None) == pdfium_c.FPDF_ERR_PASSWORD and b"/Encrypt" in Path(source).read_bytes():
            return None, ENCRYPTED
        return None, "beschädigt oder ohne Seiten"
    if not len(document):
        document.close()
        return None, "keine Seiten"
    return document, None


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def old_reviews(folder):
    """Review status from earlier manifest.json files, keyed by (PDF name, SHA-256, page)."""
    old = {}
    for manifest in Path(folder).rglob("manifest.json"):
        data = load_manifest(manifest.parent)
        for doc in data if isinstance(data, list) else []:
            for entry in doc.get("page_index", []):
                image = output_path(manifest.parent, entry["image"]) if entry.get("image") else None
                key = (Path(doc["pdf"]).name, doc.get("sha256"), entry["page"])
                value = (doc.get("sha256"), {k: entry[k] for k in STATUS if k in entry}, image)
                if key in old and old[key][:3] != value:
                    raise ValueError(f"Ambiguous old review records: {doc['pdf']}, page {entry['page']}")
                old_flags = old[key][3] if key in old else set()
                old[key] = (*value, old_flags | set(entry["flags"]))
    return old


def extract(source_dir, out_dir, old_dir=None, heading=None):
    """Write into a sibling temp folder and publish it only after check passes (spec 5H)."""
    source_dir, out_dir = Path(source_dir), Path(out_dir)
    sources = sorted(source_dir.glob("*.pdf")) if source_dir.is_dir() else []
    if not sources:
        sys.exit(f"No PDFs in the source folder: {source_dir}")
    if out_dir.resolve().is_relative_to(source_dir.resolve()):
        raise ValueError("Output must be outside the source folder")
    if (out_dir / "Seitenindex.md").exists() or (out_dir / "manifest.json").exists():
        sys.exit(f"Index or manifest already exists in {out_dir}. Choose a new output folder and adopt it only after comparing.")
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError("Output folder must be new or empty")
    # A sibling keeps the relative source links in md/ identical after the rename.
    work_dir = out_dir.resolve().with_name(f"{out_dir.resolve().name}.tmp-{os.getpid()}")
    work_dir.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir()  # outside try: a folder that already exists is not ours to delete
    try:
        problems, unreadable = _extract_in(source_dir, sources, work_dir, old_dir, heading)
        if not problems:
            if out_dir.exists():
                out_dir.rmdir()
            work_dir.rename(out_dir)
        else:
            print(f"Output not published; {out_dir} stays unchanged.")
        return problems or unreadable
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _extract_in(source_dir, sources, out_dir, old_dir, heading):
    (out_dir / "md").mkdir()
    (out_dir / "bilder").mkdir(exist_ok=True)
    password = [os.environ.get("PAGECITE_PASSWORD")]

    def open_source(source):
        document, reason = open_pdf(source, password[0])
        # Windows reports NUL (stdin=DEVNULL) as a TTY; requiring stderr too keeps agents and CI from hanging.
        if reason == ENCRYPTED and password[0] is None and sys.stdin.isatty() and sys.stderr.isatty():
            password[0] = getpass.getpass("Password for encrypted PDFs (valid for this run): ")  # asked once
            document, reason = open_pdf(source, password[0])
        return document, reason

    old = old_reviews(old_dir) if old_dir else {}
    headers = first_page_headers(sources, open_source)
    records, seen, carried_over = [], {}, 0
    index = [f"# {heading or 'Seitenindex: ' + source_dir.name}", "",
             "Maschinelle Textextraktion zum Suchen. Formeln, Tabellen und Zeichnungen am Original prüfen.", ""]
    for source in sources:
        digest = sha256(source)
        if digest in seen:
            index += [f"## {source.stem}", f"Byte-identisch mit {seen[digest]}; nicht erneut indiziert.", ""]
            records.append(dict(pdf=source.name, sha256=digest, duplicate_of=seen[digest]))
            continue
        seen[digest] = source.name
        document, reason = open_source(source)
        if reason:
            index += [f"## {source.stem}", f"nicht lesbar: {reason}", ""]
            records.append(dict(pdf=source.name, sha256=digest, fehler=reason))
            continue
        if pdfium_c.FPDF_GetSecurityHandlerRevision(document.raw) != -1:
            print(f"WARNING {source.name}: decrypted; plaintext is stored unprotected in the output folder")
        texts, kinds = [], []
        for number in range(1, len(document) + 1):
            page = document[number - 1]
            textpage = page.get_textpage()
            texts.append(dehyphenate(textpage.get_text_range().replace("\r\n", "\n").replace("\r", "\n")))
            kinds.append(content_kinds(page, textpage))
            textpage.close()
            page.close()
        # What at least half of the pages carry (slide template, frame, background image) is not yet a graphic.
        # The upper limit 60 protects documents made only of diagrams; short documents have no template.
        short = len(kinds) < 4
        path_limit = 15 if short else max(15, min(2 * statistics.median(a[2] for a in kinds), 60))
        image_count = collections.Counter(b for a in kinds for b in set(a[1]))
        template_images = set() if short else {b for b, n in image_count.items() if n >= len(kinds) / 2}
        # Lines on at least half of the pages are headers/footers and are no use as titles.
        counter = collections.Counter(z for t in texts for z in {l.strip() for l in t.splitlines() if l.strip()})
        repeated = {z for z, c in counter.items() if len(texts) >= 4 and c >= len(texts) / 2}
        relative_source = source_link(source, out_dir / "md")
        extracted = [f"# {source.stem}", "", f"Quelle: {relative_source}",
                     "Die Seitenzahlen unten sind PDF-Seiten, keine behaupteten Foliennummern.", ""]
        index += [f"## {source.stem} ({len(document)} PDF-Seiten)",
                  f"[Markdown]({quote('md/' + source.stem + '.md', safe='/')})", ""]
        pages, answer_start_page = [], None
        for number, raw in enumerate(texts, 1):
            marker = answer_marker(raw)
            if marker and answer_start_page is None:
                answer_start_page = number
            safe_text, _ = task_text(raw, number, answer_start_page)
            lines = [l.strip() for l in safe_text.splitlines() if l.strip()]
            meaningful = [l for l in lines if l not in repeated and not PAGE_NUMBER.match(l)
                          and not (number == 1 and l in headers)]
            headings = [l for l in meaningful if re.search(r"[A-Za-zÄÖÜäöüß]{4}", l)]
            preview = " / ".join(headings[:2] or meaningful[:3])[:100].replace("|", "/")
            if not safe_text and answer_start_page is not None:
                preview = "Endantworten (ausgeblendet)"
            thin = len(re.sub(r"\s", "", raw)) < 80
            damaged = damaged_text(raw)
            tasks = bool(re.search(r"\b(Übung\w*|Aufgabe\w*|Beispiel\w*)\b", raw, re.I))
            shifted, raster_images, path_count = kinds[number - 1]
            formula = shifted or bool(MATH_CHARS.search(ARROW_BULLET.sub("", raw)))
            graphic = any(b not in template_images for b in raster_images) or path_count >= path_limit
            flags = [label for yes, label in [(thin, "wenig Text"), (damaged, "Zeichen prüfen"), (formula, "Formel"),
                                              (graphic, "Grafik"), (tasks, "Aufgabe/Beispiel")] if yes]
            if answer_start_page is not None:
                flags.append("Endantworten-Abschnitt")
            extracted += [f"## PDF-Seite {number}", "", "```text", raw.strip(), "```", ""]
            index.append(f"- S. {number}: {preview}" + (" [" + ", ".join(flags) + "]" if flags else ""))
            image, status = None, dict(STATUS)
            old_hash, old_status, old_image, old_flags = old.get((source.name, digest, number), (None, None, None, set()))
            if old_status is not None and old_hash == digest:
                status.update(old_status)
                carried_over += 1
                # A subject review of the raw text does not cover formulas/graphics that are only flagged now.
                if {"Formel", "Grafik"} & set(flags) - old_flags and not status["original_image_viewed"]:
                    status["subject_review"] = "offen"
                if old_image and old_image.is_file():  # an image already viewed takes precedence over a new rendering
                    image = f"bilder/{source.stem}-S{number:03}{old_image.suffix}"
                    (out_dir / image).write_bytes(old_image.read_bytes())
            if image is None and (thin or damaged or formula or graphic):
                image = f"bilder/{source.stem}-S{number:03}.png"
                page = document[number - 1]
                page.render(scale=min(1.5, largest_scale(page))).to_pil().save(out_dir / image)
                page.close()
            pages.append(dict(page=number, characters=len(raw), flags=flags, image=image, **status))
        target = out_dir / "md" / f"{source.stem}.md"
        target.write_text("\n".join(extracted), encoding="utf-8")
        records.append(dict(pdf=source.name, sha256=digest, markdown_sha256=sha256(target), pages=len(document),
                            markdown=f"md/{source.stem}.md", answer_start_page=answer_start_page, page_index=pages))
        document.close()
        index.append("")
    (out_dir / "Seitenindex.md").write_text("\n".join(index), encoding="utf-8")
    (out_dir / "manifest.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    page_total = sum(r.get("pages", 0) for r in records)
    unreadable = sum("fehler" in r for r in records)
    print(f"{len(records)} PDFs, {page_total} pages, {sum(1 for r in records if 'duplicate_of' in r)} duplicates, "
          f"{sum(p['image'] is not None for r in records for p in r.get('page_index', []))} image cases, "
          f"{carried_over} review records carried over, {unreadable} not readable.")
    return check(out_dir, source_dir, allow_unreadable=True), unreadable


def check(out_dir, source_dir=None, allow_unreadable=False):
    """Check technical integrity; no proof of an image or subject review."""
    out_dir = Path(out_dir)
    problems = unreadable = 0
    try:
        records = load_manifest(out_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"ERROR manifest: {error}")
        return 1
    index = (out_dir / "Seitenindex.md").read_text(encoding="utf-8") if (out_dir / "Seitenindex.md").is_file() else ""
    if not index:
        print("ERROR: Seitenindex.md is missing or empty"); problems += 1
    index_parts = re.split(r"(?m)^## (.+)\n", index)
    groups = list(zip(index_parts[1::2], index_parts[2::2]))
    if len(groups) != len(records):
        print("ERROR: document count in Seitenindex.md does not match"); problems += 1
    for d in records:
        name = d["pdf"]
        if "fehler" in d:
            blocks = [block for title, block in groups if title == Path(name).stem]
            if len(blocks) != 1 or f"nicht lesbar: {d['fehler']}" not in blocks[0]:
                print(f"ERROR {name}: error entry missing from the index"); problems += 1
            else:
                print(f"WARNING {name}: not readable ({d['fehler']}); not indexed"); unreadable += 1
        elif "duplicate_of" not in d:
            md = output_path(out_dir, d["markdown"])
            if not md.is_file():
                print(f"ERROR {md.name}: Markdown missing"); problems += 1
                continue
            text = md.read_text(encoding="utf-8")
            sections = page_sections(text)
            if [n for n, _ in sections] != list(range(1, d["pages"] + 1)):
                print(f"ERROR {md.name}: page sections missing, duplicated or out of order"); problems += 1
            answer = next((n for n, raw in sections if answer_marker(raw)), None)
            if answer != d.get("answer_start_page"):
                print(f"ERROR {md.name}: start of final answers does not match; extract again"); problems += 1
            if d.get("markdown_sha256") and sha256(md) != d["markdown_sha256"]:
                print(f"ERROR {md.name}: raw text changed; save corrections separately"); problems += 1
            source = re.search(r"(?m)^Quelle: (.+)$", text)
            original = (md.parent / source.group(1)).resolve() if source else None
            if source_dir is None and original is not None:
                source_dir = original.parent
            if original is None or source_dir is None or original != (Path(source_dir) / name).resolve():
                print(f"ERROR {md.name}: source link does not match"); problems += 1
            header = f"{Path(name).stem} ({d['pages']} PDF-Seiten)"
            blocks = [block for title, block in groups if title == header]
            if len(blocks) != 1:
                print(f"ERROR {name}: index entry missing or duplicated"); problems += 1
            else:
                numbers = [int(n) for n in re.findall(r"(?m)^- S\. (\d+):", blocks[0])]
                links = re.findall(r"\[Markdown\]\(([^\n]+)\)", blocks[0])
                if numbers != list(range(1, d["pages"] + 1)) or [unquote(l) for l in links] != [d["markdown"]]:
                    print(f"ERROR {name}: index pages or Markdown link do not match"); problems += 1
            for page in d["page_index"]:
                if page.get("image") and not output_path(out_dir, page["image"]).is_file():
                    print(f"ERROR {name}, page {page['page']}: image missing"); problems += 1
        else:
            blocks = [block for title, block in groups if title == Path(name).stem]
            if len(blocks) != 1 or f"Byte-identisch mit {d['duplicate_of']};" not in blocks[0]:
                print(f"ERROR {name}: duplicate missing from the index"); problems += 1
    if source_dir is None or not Path(source_dir).is_dir():
        print("ERROR: source folder missing or cannot be determined")
        return problems + 1
    for name in sorted({p.name for p in Path(source_dir).glob("*.pdf")} - {d["pdf"] for d in records}):
        print(f"STALE {name}: new PDF, extract again"); problems += 1
    for d in records:
        pdf = Path(source_dir) / d["pdf"]
        if not pdf.exists():
            print(f"WARNING {d['pdf']}: original not found"); problems += 1
        elif not d.get("sha256"):
            print(f"UNVERIFIED {d['pdf']}: SHA-256 missing, extract again"); problems += 1
        elif sha256(pdf) != d["sha256"]:
            print(f"STALE {d['pdf']}: PDF changed, extract again"); problems += 1
        elif "duplicate_of" not in d and "fehler" not in d:
            document, reason = open_pdf(pdf)
            if document is None:  # the SHA-256 above already proves the file is unchanged
                print(f"NOTE {d['pdf']}: page count not checked ({reason})")
                continue
            with document:
                if len(document) != d["pages"]:
                    print(f"ERROR {d['pdf']}: PDF page count does not match"); problems += 1
    if not problems:
        print("OK: sources, page lists, index links and listed image files technically checked.")
        if any("markdown_sha256" not in d for d in records if "duplicate_of" not in d and "fehler" not in d):
            print("NOTE: older output without raw-text checksum; Markdown content integrity not proven.")
    # Unreadable PDFs are recorded results, not broken output: search may use the rest, the exit code still says so.
    return problems if allow_unreadable else problems + unreadable


MAX_PIXEL = 40_000_000  # spec 5H: one rendered page must not exhaust memory


def largest_scale(page):
    """Largest scale that keeps the page within MAX_PIXEL, rounded down to 2 decimals."""
    return math.floor(100 * math.sqrt(MAX_PIXEL / max(page.get_width() * page.get_height(), 1))) / 100


def render(pdf, page_no, out_dir, scale):
    if not math.isfinite(scale) or not 0 < scale <= 6:
        raise ValueError("Render scale must be greater than 0 and at most 6")
    out_dir = Path(out_dir)
    if out_dir.resolve() == Path(pdf).resolve().parent:
        raise ValueError("Save images outside the source folder")
    with pdfium.PdfDocument(str(pdf), password=os.environ.get("PAGECITE_PASSWORD")) as doc:
        if not 1 <= page_no <= len(doc):
            raise ValueError(f"Page {page_no} outside 1–{len(doc)}")
        max_scale = largest_scale(doc[page_no - 1])
        if scale > max_scale:
            raise ValueError(f"Page too large for scale {scale}: at most --scale {max_scale} (40 megapixels)")
        out_dir.mkdir(parents=True, exist_ok=True)
        out = output_path(out_dir, f"{Path(pdf).stem}-S{page_no:03}.png")
        meta = output_path(out_dir, out.stem + ".json")
        expected = dict(pdf_sha256=sha256(pdf), page=page_no, scale=scale)
        if out.exists() or meta.exists():
            if out.is_file() and meta.is_file():
                old = json.loads(meta.read_text(encoding="utf-8"))
                if old == dict(**expected, image_sha256=sha256(out)):
                    print(out.resolve()); return
            raise FileExistsError("Existing image is kept; choose a new image folder")
        page = doc[page_no - 1]
        page.render(scale=scale).to_pil().save(out)
        page.close()
        meta.write_text(json.dumps(dict(**expected, image_sha256=sha256(out)), indent=2), encoding="utf-8")
    print(out.resolve())


def checked_groups(folder):
    root = Path(folder)
    manifests = [root / "manifest.json"] if (root / "manifest.json").is_file() else sorted(root.rglob("manifest.json"))
    if not manifests:
        raise ValueError("No manifest.json found; extract first")
    for manifest in manifests:
        with contextlib.redirect_stdout(io.StringIO()) as log:
            problems = check(manifest.parent, allow_unreadable=True)
        if problems:
            raise ValueError(f"Review folder not current: {manifest.parent}\n{log.getvalue().strip()}")
        yield manifest.parent, load_manifest(manifest.parent)


def document_page(folder, name, page_no):
    matches = [(group, doc) for group, docs in checked_groups(folder) for doc in docs if doc["pdf"] == name]
    if len(matches) != 1:
        raise ValueError("PDF name missing or ambiguous; use the group folder and the full PDF name")
    group, doc = matches[0]
    if "fehler" in doc:
        raise ValueError(f"PDF not readable: {doc['fehler']}")
    if "duplicate_of" in doc:
        raise ValueError(f"Byte-identical; read {doc['duplicate_of']} instead")
    if not 1 <= page_no <= doc["pages"]:
        raise ValueError(f"Page outside 1–{doc['pages']}")
    raw = dict(page_sections(output_path(group, doc["markdown"]).read_text(encoding="utf-8")))[page_no]
    return group, doc, raw


def search(folder, query, limit=5, offset=0, with_answers=False):
    task_no = re.search(r"\b(?:Aufgabe|Nr\.?|Nummer)\s*(\d+)\b", query, re.I)
    words = re.findall(r"\w+", (query[:task_no.start()] + query[task_no.end():] if task_no else query).casefold())
    task_pattern = re.compile(r"(?im)^[ \t]*(?:Aufgabe[ \t]+)?" + task_no[1] + r"(?:[.):]|[ \t]+)") if task_no else None
    if (not words and not task_no) or not 1 <= limit <= 50 or offset < 0:
        raise ValueError("Search text needs words; --limit 1–50, --offset at least 0")
    matches, low_text_pages, hidden = [], 0, 0
    for group, docs in checked_groups(folder):
        for doc in docs:
            if "duplicate_of" in doc or "fehler" in doc:
                continue
            for number, raw in page_sections(output_path(group, doc["markdown"]).read_text(encoding="utf-8")):
                # Older outputs still contain U+FFFE from hyphenation.
                text, answers_hidden = task_text(dehyphenate(raw), number, doc.get("answer_start_page"))
                if with_answers:
                    text = raw
                hidden += int(answers_hidden and not with_answers)
                low_text_pages += int("wenig Text" in doc["page_index"][number - 1]["flags"])
                if not text:
                    continue
                task = task_pattern.search(text) if task_pattern else None
                if task_pattern and task is None:
                    continue
                head = " ".join(text.splitlines()[:4])
                corpus = (doc["pdf"] + " " + text).casefold()
                if not all(w in corpus for w in words):
                    continue
                score = sum(3 * (w in doc["pdf"].casefold()) + 2 * (w in head.casefold()) for w in words)
                flat = " ".join((text[task.start():] if task else text).split())
                start = max(0, min((flat.casefold().find(w) for w in words if w in flat.casefold()), default=0) - 45)
                matches.append((score, dict(ordner=str(group.resolve()), pdf=doc["pdf"], pdf_seite=number,
                                           vorschau=flat[start:start + 160], antworten_ausgeblendet=answers_hidden and not with_answers)))
    matches.sort(key=lambda item: (-item[0], item[1]["ordner"], item[1]["pdf"], item[1]["pdf_seite"]))
    return dict(gesamt=len(matches), treffer=[hit for _, hit in matches[offset:offset + limit]],
                naechster_offset=offset + limit if offset + limit < len(matches) else None,
                seiten_mit_bildbedarf=low_text_pages, seiten_ausgeblendet=hidden,
                hinweis="Word search, not semantic search. Scans and image content without text may not be found. Solution markers are heuristic.")


def read(folder, name, page_no, with_answers=False, offset=0, max_chars=12000, working_copy=False):
    if offset < 0 or not 1 <= max_chars <= 50000:
        raise ValueError("--offset at least 0; --zeichen 1–50000")
    group, doc, raw = document_page(folder, name, page_no)
    text, answers_hidden = task_text(raw, page_no, doc.get("answer_start_page"))
    if with_answers:
        text = raw
    page = doc["page_index"][page_no - 1]
    result = dict(pdf=name, pdf_seite=page_no, pdf_sha256=doc["sha256"],
                  flags=page["flags"], status={k: page[k] for k in STATUS},
                  antworten_ausgeblendet=answers_hidden and not with_answers,
                  bild=str(output_path(group, page["image"]).resolve()) if page.get("image") and (with_answers or not answers_hidden) else None,
                  hinweis="View formulas, tables and diagrams on the original, even without a warning flag. Rendering is not an image review.")
    if working_copy:
        if answers_hidden and not with_answers:
            raise ValueError("Read a working copy of a solution/mixed page only with --mit-antworten")
        meta = output_path(group, f"arbeitsfassung/{Path(name).stem}-S{page_no:03}.json")
        note = json.loads(meta.read_text(encoding="utf-8"))
        asset = output_path(group, note["datei"])
        if (note["pdf_sha256"] != doc["sha256"] or note["pdf"] != name or note["pdf_seite"] != page_no
                or note["markdown_sha256"] != sha256(output_path(group, doc["markdown"])) or note["datei_sha256"] != sha256(asset)):
            raise ValueError("Working copy or source changed; check again, the old version is kept")
        result["arbeitsfassung"] = dict(datei=str(asset.resolve()), status=note["status"], hinweis="Review status stated by the editor, not an automatic subject approval")
        text = asset.read_text(encoding="utf-8") if asset.suffix.lower() in (".md", ".txt", ".csv", ".tex") else ""
    if offset > len(text):
        raise ValueError("--offset is past the end of the text")
    result.update(text=text[offset:offset + max_chars], gesamtzeichen=len(text),
                  naechster_offset=offset + max_chars if offset + max_chars < len(text) else None)
    return result


def save(folder, name, page_no, work_file, status="offen", with_answers=False):
    group, doc, raw = document_page(folder, name, page_no)
    if task_text(raw, page_no, doc.get("answer_start_page"))[1] and not with_answers:
        raise ValueError("Save a working copy of a solution/mixed page only with --mit-antworten")
    source = Path(work_file)
    if source.suffix.lower() not in (".md", ".txt", ".csv", ".tex", ".png", ".jpg", ".jpeg"):
        raise ValueError("Work file must be Markdown, text, CSV, LaTeX, PNG or JPEG")
    payload = source.read_bytes()
    if source.suffix.lower() in (".md", ".txt", ".csv", ".tex"):
        payload.decode("utf-8")
    else:
        with Image.open(io.BytesIO(payload)) as image:
            image.verify()
    base = f"arbeitsfassung/{Path(name).stem}-S{page_no:03}"
    asset, meta = output_path(group, base + source.suffix.lower()), output_path(group, base + ".json")
    if meta.exists() or asset.exists():
        raise FileExistsError("Working copy is kept; for a revision, compare and back up first")
    record = dict(pdf=name, pdf_seite=page_no, pdf_sha256=doc["sha256"],
                  markdown_sha256=sha256(output_path(group, doc["markdown"])),
                  datei=asset.relative_to(group.resolve()).as_posix(),
                  datei_sha256=hashlib.sha256(payload).hexdigest(), status=status)
    asset.parent.mkdir(parents=True, exist_ok=True)
    with asset.open("xb") as file:
        file.write(payload)
    with meta.open("x", encoding="utf-8") as file:
        json.dump(record, file, ensure_ascii=False, indent=2)
    return dict(datei=str(asset.resolve()), nachweis=str(meta.resolve()), status=status)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract"); e.add_argument("source"); e.add_argument("target")
    e.add_argument("--alt", help="previous review folder whose review status is carried over")
    e.add_argument("--titel", help="heading of Seitenindex.md")
    c = sub.add_parser("check"); c.add_argument("target")
    r = sub.add_parser("render"); r.add_argument("pdf"); r.add_argument("page", type=int)
    r.add_argument("target"); r.add_argument("--scale", type=float, default=2)
    s = sub.add_parser("search"); s.add_argument("folder"); s.add_argument("query")
    s.add_argument("--limit", type=int, default=5); s.add_argument("--offset", type=int, default=0)
    l = sub.add_parser("read"); l.add_argument("folder"); l.add_argument("pdf"); l.add_argument("page", type=int)
    l.add_argument("--offset", type=int, default=0); l.add_argument("--zeichen", type=int, default=12000)
    l.add_argument("--arbeitsfassung", action="store_true")
    p = sub.add_parser("save"); p.add_argument("folder"); p.add_argument("pdf"); p.add_argument("page", type=int)
    p.add_argument("work_file"); p.add_argument("--status", choices=("offen", "original-geprüft", "fachlich-geprüft"), default="offen")
    for parser in (s, l, p):
        parser.add_argument("--mit-antworten", action="store_true", help="explicitly include solution areas")
    a = ap.parse_args()
    try:
        if a.cmd == "extract":
            sys.exit(1 if extract(a.source, a.target, a.alt, a.titel) else 0)
        if a.cmd == "check":
            sys.exit(1 if check(a.target) else 0)
        if a.cmd == "render":
            render(a.pdf, a.page, a.target, a.scale)
        elif a.cmd == "search":
            print(json.dumps(search(a.folder, a.query, a.limit, a.offset, a.mit_antworten), ensure_ascii=False, indent=2))
        elif a.cmd == "read":
            print(json.dumps(read(a.folder, a.pdf, a.page, a.mit_antworten, a.offset, a.zeichen, a.arbeitsfassung), ensure_ascii=False, indent=2))
        elif a.cmd == "save":
            print(json.dumps(save(a.folder, a.pdf, a.page, a.work_file, a.status, a.mit_antworten), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, pdfium.PdfiumError) as error:
        ap.exit(1, f"ERROR: {error}\n")
