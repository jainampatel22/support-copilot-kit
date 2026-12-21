"""Back up, check and restore the SQLite file. Stdlib only, so a VM needs no sqlite3 CLI.

    python -m copilot.backup create  --db data/ledgerly.db --dir data/backups --keep 14
    python -m copilot.backup check   --db data/ledgerly.db
    python -m copilot.backup restore data/backups/copilot-20261221T101500Z.db --db data/ledgerly.db

The file holds the index (rebuildable from the sources) and the things that are not:
traces, drafts and their reviews, feedback and the audit log.
`create` uses SQLite's online backup, so it is safe while the API runs.
`restore` must run with the API stopped. It checks the backup first and moves the
current file aside instead of deleting it.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

TABLES = ("documents", "chunks", "traces", "drafts", "feedback", "audit")


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def integrity(path: Path, quick: bool = False) -> str:
    """'ok', or SQLite's description of what is wrong."""
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            return conn.execute("PRAGMA quick_check(1)" if quick else "PRAGMA integrity_check").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return str(exc)


def counts(path: Path) -> dict[str, int]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    finally:
        conn.close()


def create(db: Path, out_dir: Path, keep: int = 14) -> Path:
    if not db.exists():
        raise SystemExit(f"no database at {db}")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"copilot-{_stamp()}.db"
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    result = integrity(target)
    if result != "ok":
        target.unlink()
        raise SystemExit(f"backup failed its integrity check ({result}); the source may be damaged: {db}")
    for old in sorted(out_dir.glob("copilot-*.db"))[:-keep]:
        old.unlink()
    return target


def restore(backup: Path, db: Path) -> Path | None:
    result = integrity(backup)
    if result != "ok":
        raise SystemExit(f"refusing to restore: {backup} failed its integrity check ({result})")
    aside = None
    if db.exists():
        aside = db.with_name(f"{db.name}.before-restore-{_stamp()}")
        shutil.move(db, aside)
    for suffix in ("-wal", "-shm", "-journal"):  # leftovers belong to the old file
        side = db.with_name(db.name + suffix)
        if side.exists():
            shutil.move(side, aside.with_name(aside.name + suffix) if aside else side.with_suffix(".orphan"))
    tmp = db.with_name(db.name + ".restoring")
    shutil.copyfile(backup, tmp)
    os.replace(tmp, db)
    return aside


def _default_db() -> Path:
    from .config import db_path
    return db_path()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m copilot.backup")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--dir", type=Path, default=None)
    c.add_argument("--keep", type=int, default=14)
    r = sub.add_parser("restore")
    r.add_argument("file", type=Path)
    k = sub.add_parser("check")
    for s in (c, r, k):
        s.add_argument("--db", type=Path, default=None)
    a = p.parse_args(argv)
    db = a.db or _default_db()

    if a.cmd == "create":
        target = create(db, a.dir or Path(os.getenv("COPILOT_BACKUP_DIR", db.parent / "backups")), a.keep)
        print(f"backup ok: {target} {counts(target)}")
    elif a.cmd == "check":
        result = integrity(db)
        lines = result.splitlines()
        shown = "\n".join(lines[:4]) + (f"\n... {len(lines) - 4} more lines" if len(lines) > 4 else "")
        print(f"{db}: {shown}" + (f" {counts(db)}" if result == "ok" else ""))
        return 0 if result == "ok" else 1
    else:
        aside = restore(a.file, db)
        print(f"restored {a.file} -> {db} {counts(db)}" + (f"; previous file kept at {aside}" if aside else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
