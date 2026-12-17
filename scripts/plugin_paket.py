#!/usr/bin/env python3
"""Build the plugin package for Claude Code and Codex/ChatGPT from the source files in the repository.

  python scripts/plugin_paket.py           # regenerate plugins/pagecite/
  python scripts/plugin_paket.py --check   # only check whether the committed package is current

The package is a generated copy: change only the source (SKILL.md, scripts/, references/).
"""
import argparse, filecmp, json, shutil, sys, tempfile
from pathlib import Path

from install_projekt import NAME, ROOT, copy_skill

TARGET = ROOT / "plugins" / NAME
DESCRIPTION = ("PageCite: token-efficient, page-cited review of local PDFs (slides, exercise sheets, manuals, papers): "
                "page index, per-page Markdown, flags for formulas and graphics, targeted original-page rendering.")


def build(target):
    archive = json.loads((ROOT / "ARCHIVE.json").read_text(encoding="utf-8"))
    copy_skill(target / "skills" / NAME)
    common = dict(name=NAME, version=archive["version"], description=DESCRIPTION,
                     author=dict(name=archive["owner"]), homepage=f"https://github.com/Sae-l/{NAME}",
                     repository=f"https://github.com/Sae-l/{NAME}", license="MIT",
                     keywords=["pdf", "lecture-notes", "study", "markdown", "token-efficient"])
    write_json(target / ".claude-plugin" / "plugin.json", common)
    write_json(target / "plugin.json", {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", **common})


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def differences(a, b):
    comparison = filecmp.dircmp(a, b, ignore=["__pycache__"])
    diffs = [f"{a / n}" for n in comparison.left_only] + [f"{b / n}" for n in comparison.right_only]
    diffs += [f"{a / n}" for n in comparison.common_files if not filecmp.cmp(a / n, b / n, shallow=False)]
    for sub in comparison.common_dirs:
        diffs += differences(a / sub, b / sub)
    return diffs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            expected = Path(tmp) / NAME
            build(expected)
            diffs = differences(expected, TARGET) if TARGET.is_dir() else [f"missing: {TARGET}"]
        if diffs:
            sys.exit("Plugin package out of date; run `python scripts/plugin_paket.py`:\n" + "\n".join(diffs))
        print("Plugin package: current")
    else:
        if TARGET.exists():
            shutil.rmtree(TARGET)  # generated copy; the source stays untouched
        build(TARGET)
        print(f"generated: {TARGET.relative_to(ROOT)}")
