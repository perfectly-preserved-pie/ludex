"""Build the private SQLite catalog from finished exports. No ISO access."""

import csv
import json
import re
import sqlite3
import sys
from collections import Counter

from archive import DISCS, ROOT, digest


def index(db, key):
    folder = ROOT / key
    manifest = folder / "manifest.json"
    meta = json.loads(manifest.read_text())
    if meta.get("status") != "complete":
        print(key, meta.get("status", "pending"))
        return
    if (
        meta.get("inventory")
        and db.execute("select 1 from disc where key=? and sha256=?", (key, meta["sha256"])).fetchone()
    ):
        return
    for table in ("disc", "record", "asset", "original"):
        db.execute(f"delete from {table} where " + ("key" if table == "disc" else "disc") + "=?", (key,))
    revision = re.search(r"VER\s*=\s*([\d.]+)", (folder / "revision.log").read_text())[1]
    db.execute(
        "insert into disc values (?,?,?,?,?,?,?)",
        (key, int(key[1]), int(key[3]), revision, meta["sha256"], meta["identity"], meta["version"]),
    )
    counts = Counter()
    rows = Counter()
    for path in sorted((folder / "export").rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(folder / "export").as_posix()
        kind, source = name.split("/", 1) if "/" in name else ("metadata", name)
        counts[kind] += 1
        db.execute(
            "insert into asset values (?,?,?,?,?)", (key, kind, source, path.stat().st_size, digest(path))
        )
        if kind in ("text", "tables") and path.suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as f:
                for n, row in enumerate(csv.DictReader(f), 1):
                    db.execute(
                        "insert into record values (?,?,?,?,?,?)",
                        (key, kind, source, n, row.get("id"), json.dumps(row, ensure_ascii=False)),
                    )
                    rows[kind] += 1
    for line in (folder / "files.log").read_text().splitlines():
        if line.startswith("group ") or not line.strip():
            continue
        group, sector, stored, size, flag, path = line.split(None, 5)
        db.execute(
            "insert into original values (?,?,?,?,?,?,?)",
            (key, group, sector, stored, size, flag, path.replace(chr(92), "/")),
        )
    meta["inventory"] = dict(counts)
    meta["rows"] = dict(rows)
    manifest.write_text(json.dumps(meta, indent=2) + "\n")
    print(key, counts, rows, flush=True)


if __name__ == "__main__":
    db = sqlite3.connect(ROOT / "archive.sqlite")
    db.executescript("""
    create table if not exists disc(key text primary key, episode int, disc int, revision text,
        sha256 text, identity text, version text);
    create table if not exists asset(disc text, kind text, path text, bytes int, sha256 text,
        primary key(disc,kind,path));
    create table if not exists original(disc text, grp text, sector int, stored int, size int, flag text, path text);
    create table if not exists record(disc text, kind text, path text, row_no int, id text, data json,
        primary key(disc,kind,path,row_no));
    create view if not exists comparison as
      select substr(disc,1,2) episode,kind,path,
        case when count(*)=1 then min(disc) when count(distinct sha256)=1 then 'shared' else 'changed' end status
      from asset group by 1,2,3;
    """)
    for key in sys.argv[1:] or DISCS:
        with db:
            index(db, key)
