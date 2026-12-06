#!/usr/bin/env python3
"""Opt-in GGUF loader compatibility patch for Ideogram / Ideogram 4.6.

Only edits ComfyUI-GGUF/loader.py and makes a one-time backup.
It does not change ComfyUI core, Python packages, or model files.
"""
import argparse
import ast
import re
import shutil
import sys
from pathlib import Path

REQUIRED = ("ideogram", "ideogram4")
ASSIGNMENT = re.compile(r"(?m)^[ \t]*IMG_ARCH_LIST[ \t]*=[ \t]*(\{[^}]*\})", re.DOTALL)


def locate_loader(script_path):
    return script_path.resolve().parent.parent / "ComfyUI-GGUF" / "loader.py"


def patch(loader, restore=False):
    if not loader.is_file():
        print("ERROR: ComfyUI-GGUF/loader.py not found:", loader, file=sys.stderr)
        print("Install ComfyUI-GGUF beside Rebels-Ideogram46, or pass --loader PATH.", file=sys.stderr)
        return 2
    backup = loader.with_name("loader.py.pre-ideogram.bak")
    if restore:
        if not backup.is_file():
            print("ERROR: Backup not found:", backup, file=sys.stderr)
            return 2
        original = backup.read_bytes()
        compile(original, str(loader), "exec")
        shutil.copy2(backup, loader)
        print("RESTORED:", loader)
        return 0
    try:
        source = loader.read_bytes().decode("utf-8")
        matches = list(ASSIGNMENT.finditer(source))
        if len(matches) != 1:
            raise ValueError(f"Expected one IMG_ARCH_LIST set; found {len(matches)}. No changes made.")
        m = matches[0]
        old_set = m.group(1)
        entries = ast.literal_eval(old_set)
        if not isinstance(entries, set) or not all(isinstance(s, str) for s in entries):
            raise ValueError("IMG_ARCH_LIST is not a literal set of strings. No changes made.")
        missing = [s for s in REQUIRED if s not in entries]
        if not missing:
            print("ALREADY SUPPORTED: both Ideogram architecture IDs are present in", loader)
            return 0
        inside = old_set[1:-1]
        content = inside.rstrip()
        whitespace = inside[len(content):]
        separator = "" if not content.strip() or content.endswith(",") else ","
        addition = separator + " " + ", ".join(repr(s) for s in missing)
        updated_set = "{" + content + addition + whitespace + "}"
        updated = source[:m.start(1)] + updated_set + source[m.end(1):]
        compile(updated, str(loader), "exec")
        check = list(ASSIGNMENT.finditer(updated))
        if len(check) != 1 or not set(REQUIRED).issubset(ast.literal_eval(check[0].group(1))):
            raise ValueError("Patch validation failed. No changes made.")
        if not backup.exists():
            shutil.copy2(loader, backup)
            print("BACKUP:", backup)
        elif not backup.is_file():
            raise ValueError("Backup path exists but is not a file. No changes made.")
        temporary = loader.with_suffix(".py.ideogram-tmp")
        try:
            temporary.write_bytes(updated.encode("utf-8"))
            temporary.replace(loader)
        finally:
            temporary.unlink(missing_ok=True)
        print("SUCCESS: Added", ", ".join(repr(s) for s in missing), "to", loader)
        print("Restart ComfyUI to reload the GGUF node.")
        return 0
    except (OSError, SyntaxError, UnicodeError, ValueError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loader", type=Path, default=locate_loader(Path(__file__)), help="Path to ComfyUI-GGUF/loader.py")
    parser.add_argument("--restore", action="store_true", help="Restore from the pre-ideogram backup")
    args = parser.parse_args()
    return patch(args.loader, args.restore)


if __name__ == "__main__":
    raise SystemExit(main())
