#!/usr/bin/env python3
"""Check or update SHA256SUMS and ARCHIVE.json/skill_sha256.

  python scripts/pruefsummen.py          # check (like CI)
  python scripts/pruefsummen.py --fix    # rewrite after changes to listed files

Add a new file by hand first as a line "<anything>  <path>" in SHA256SUMS, then run --fix.
"""
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMS, ARCHIVE = ROOT / "SHA256SUMS", ROOT / "ARCHIVE.json"


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def main(fix):
    archive_text = ARCHIVE.read_text(encoding="utf-8")
    old = json.loads(archive_text)["skill_sha256"]
    if fix and old != sha("SKILL.md"):
        # Replace only the hash so that the formatting and line endings of ARCHIVE.json are kept.
        ARCHIVE.write_bytes(ARCHIVE.read_bytes().replace(old.encode(), sha("SKILL.md").encode()))
    lines, mismatches = [], []
    for line in SUMS.read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        if expected != sha(name):
            mismatches.append(name)
        lines.append(f"{sha(name)}  {name}")
    if json.loads(ARCHIVE.read_text(encoding="utf-8"))["skill_sha256"] != sha("SKILL.md"):
        mismatches.append("ARCHIVE.json: skill_sha256")
    if fix:
        SUMS.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"updated: {', '.join(mismatches) or 'nothing'}")
    elif mismatches:
        sys.exit("Checksum mismatch: " + ", ".join(mismatches) + "\nFix: python scripts/pruefsummen.py --fix")
    else:
        print("Checksums: PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fix", action="store_true")
    main(parser.parse_args().fix)
