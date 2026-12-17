#!/usr/bin/env python3
"""Install portable skill copies for local agents and GitHub Copilot.

  python scripts/install_projekt.py <existing-project-folder>

Creates .agents/skills/pagecite and .claude/skills/pagecite.
Existing targets stay unchanged. Original PDFs are not copied.
"""
import argparse
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NAME = "pagecite"


def install(project):
    project = Path(project).resolve()
    if not project.is_dir():
        raise ValueError(f"Project folder missing: {project}")
    targets = [project / folder / "skills" / NAME for folder in (".agents", ".claude")]
    for target in targets:
        if not target.resolve().is_relative_to(project):
            raise ValueError(f"Skill target points outside the project: {target}")
        if target.exists() or target.is_symlink() or target.is_junction():
            raise FileExistsError(f"Target stays unchanged: {target}. For an update, compare and back up first.")
    for target in targets:
        copy_skill(target)
        print(f"installed: {target}")


def copy_skill(target):
    """Complete skill copy; also the source of the plugin package (plugin_paket.py)."""
    target.mkdir(parents=True)
    for name in ("SKILL.md", "LICENSE", "ARCHIVE.json"):
        shutil.copy2(ROOT / name, target / name)
    files = git_files("scripts", "references")
    if files is None:
        for name in ("scripts", "references"):
            shutil.copytree(ROOT / name, target / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        return
    for name in files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target / name)


def git_files(*folders):
    """Files not matched by .gitignore (e.g. local course material in references/); None outside a Git repository."""
    # shortcut: without Git (ZIP download) everything is copied; then keep references/ free of own files first.
    try:
        result = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others",
                                 "--exclude-standard", "--", *folders], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    names = [name for name in result.stdout.decode("utf-8").split("\0") if name]
    return [name for name in names if (ROOT / name).is_file() and "__pycache__" not in name and not name.endswith(".pyc")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    try:
        install(args.project)
    except (OSError, ValueError) as error:
        parser.exit(1, f"ERROR: {error}\n")
