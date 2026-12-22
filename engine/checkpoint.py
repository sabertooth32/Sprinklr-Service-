#!/usr/bin/env python3
"""Save or restore a work folder as one JSON file, so a run can be taken over after a session dies.

Usage: python3 engine/checkpoint.py save accounts/<slug>       writes accounts/<slug>/checkpoint.json
       python3 engine/checkpoint.py restore accounts/<slug>    reads  accounts/<slug>/checkpoint.json

A checkpoint holds the folder's text files only (.json, .jsonl, .md). The built pack in out/ is left out:
it is rebuilt from the dossier. A checkpoint is data. Restore writes files and runs nothing.
Restore never writes outside the work folder, and never writes any other kind of file.
Exit 0 = done. Exit 1 = nothing to save, or no readable checkpoint.
"""
import json
import sys
from pathlib import Path

KINDS = (".json", ".jsonl", ".md")
NAME = "checkpoint.json"


def save(root):
    """Bundle the work folder. Returns the number of files saved."""
    root = Path(root).resolve()
    bundle = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not p.is_symlink() and p.suffix in KINDS and "out" not in rel.parts and p.name != NAME:
            try:
                bundle[rel.as_posix()] = p.read_text()
            except (OSError, UnicodeDecodeError):
                continue  # not a text file after all
    if bundle:
        (root / NAME).write_text(json.dumps(bundle, ensure_ascii=False))
    return len(bundle)


def restore(root):
    """Write the files of checkpoint.json back into the work folder. Returns (restored, skipped)."""
    root = Path(root).resolve()
    bundle = json.loads((root / NAME).read_text())
    if not isinstance(bundle, dict):
        raise ValueError("a checkpoint is one JSON object: file path to file text")
    restored, skipped = 0, []
    for rel, text in bundle.items():
        p = (root / str(rel)).resolve()
        if root not in p.parents or p.suffix not in KINDS or p.name == NAME or "out" in p.relative_to(root).parts \
                or not isinstance(text, str):
            skipped.append(str(rel))  # never outside the work folder, never another kind of file
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        restored += 1
    return restored, skipped


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("save", "restore"):
        sys.exit(__doc__)
    action, root = sys.argv[1], Path(sys.argv[2])
    if not root.is_dir():
        sys.exit(f"checkpoint: {root} is not a folder")
    if action == "save":
        n = save(root)
        if not n:
            sys.exit(f"checkpoint: no text files to save in {root}")
        print(f"{n} files saved to {root / NAME}")
        return
    try:
        n, skipped = restore(root)
    except (OSError, ValueError) as e:
        sys.exit(f"checkpoint: cannot read {root / NAME}: {e}")
    print(f"{n} files restored")
    if skipped:
        print(f"skipped {len(skipped)} entries that are not text files inside the work folder: {', '.join(skipped[:5])}")


if __name__ == "__main__":
    main()
