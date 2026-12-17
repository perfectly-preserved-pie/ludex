"""Validate all five sources, write local provenance and a compact public report."""

import gzip
import json
import sqlite3
from collections import Counter
from pathlib import Path

from archive import DISCS, ROOT, digest

GUIDE = Path("games/xenosaga/data/guide.json.gz")
REPORT = Path("games/xenosaga/COVERAGE.md")


def scalar(db, sql, *args):
    return db.execute(sql, args).fetchone()[0]


def validate(db, key):
    meta = json.loads((ROOT / key / "manifest.json").read_text())
    assert meta["status"] == "complete", key
    assert scalar(db, "select sha256 from disc where key=?", key) == meta["sha256"]
    counts = dict(db.execute("select kind,count(*) from asset where disc=? group by kind", (key,)))
    assert counts == meta["inventory"]
    total = scalar(db, "select count(*) from original where disc=?", key)
    assert total == scalar(db, "select count(distinct path) from original where disc=?", key)
    assert total == scalar(
        db,
        """select count(*) from original o join asset a using(disc,path)
        where disc=? and a.kind='files' and a.bytes=o.size""",
        key,
    )
    assert not scalar(
        db,
        """select count(*) from (select path,id from record where disc=? and kind='tables'
        group by path,id having count(*)>1)""",
        key,
    )
    if key[1] != "1":
        # The app merges only identical tables and place scripts. Changed map assets stay separate.
        assert not scalar(
            db,
            """select count(*) from comparison where episode=? and status!='shared'
            and (kind='tables' or (kind='files' and path like 'cf/%.sb'))""",
            key[:2],
        )
    return meta, total


def main():
    db = sqlite3.connect(ROOT / "archive.sqlite")
    guide = json.load(gzip.open(GUIDE))
    package = {
        "origin": "https://github.com/OpokXeno/project-zohar",
        "guide_sha256": digest(GUIDE),
        "scripts": {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*")) if p.is_file()},
        "commands": [
            "python3 scripts/xenosaga/" + x + ".py" for x in ("archive", "index", "scan", "build", "report")
        ],
        "discs": {},
    }
    lines = [
        "# Xenosaga archive coverage",
        "",
        "Project Zohar 0.2.1 · North America. Each original path matched an exported file of the expected unpacked size. Raw counts include container members. Other counts measure files in each export folder, including sidecars.",
        "",
        "| Disc | Release | VER | Original | Raw | Models | Textures | Sounds | Movies | Text CSV | Tables | Field scripts | Outlines |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in sorted(DISCS):
        meta, total = validate(db, key)
        package["discs"][key] = meta
        release = meta["identity"].split("release:")[1].split()[0]
        files = [
            meta["inventory"][k]
            for k in ("files", "models", "textures", "sounds", "movies", "text", "tables")
        ]
        scenes = scalar(db, "select count(*) from scene where disc=?", key)
        maps = scalar(
            db, "select count(*) from terrain where disc=? and json_array_length(data,'$.loops')>0", key
        )
        lines.append(
            "| " + " | ".join(map(str, [key, release, meta["revision"], total, *files, scenes, maps])) + " |"
        )
    lines += [
        "",
        "All images are structurally complete. Four match the conversion catalog. The uncensored English dub of III D2 has modified common and story directories. VER comes from SYSTEM.CNF. Per-image SHA-256, command histories and tool fingerprints are in the private manifest.",
        "",
        "| Episode | Identical raw paths | Changed | Only D1 | Only D2 | Shared field scripts |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for ep in ("x2", "x3"):
        counts = dict(
            db.execute(
                "select status,count(*) from comparison where episode=? and kind='files' group by status",
                (ep,),
            )
        )
        n = scalar(
            db,
            "select count(*) from comparison where episode=? and kind='files' and path like 'cf/%.sb' and status='shared'",
            ep,
        )
        lines.append(
            "| "
            + ep
            + " | "
            + " | ".join(str(counts.get(k, 0)) for k in ("shared", "changed", ep + "d1", ep + "d2"))
            + f" | {n} |"
        )
    lines += [
        "",
        "## Player guide",
        "",
        "Rooms include the forest connector. Field records count distinct scene and pickup keys, so a return visit can repeat an item. Rewards count positive script references grouped by room and item. A stock list or battle slot can exist without a verified encounter or shop location.",
        "",
        "| Episode | Named items | Rooms | Mapped | Field records | Field pins | Rewards | Stock lists | Drop slots | Steal slots | Unresolved |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ep in "123":
        g = guide[ep]
        rows = g["sources"]
        assert len(rows) == scalar(db, "select count(*) from source where episode=?", int(ep))
        useful = {r["scene"] for r in rows.values() if r.get("scene")}
        if ep == "3":
            useful.add("2420")
        assert all(r["item"] in g["items"] for r in rows.values())
        assert all(not r.get("chapter") or 1 <= r["chapter"] <= len(g["chapters"]) for r in rows.values())
        pins = 0
        for s in useful:
            room = g["rooms"][s]
            assert set(room["links"]) <= g["rooms"].keys()
            for kind, k, p in room["pins"]:
                if kind in ("Chest", "Treasure", "Pickup"):
                    assert rows[k]["scene"] == s and p
                    pins += 1
        methods = Counter(r["method"] for r in rows.values())
        stats = [
            ep,
            len(g["items"]),
            len(useful),
            sum(bool(g["rooms"][s]["loops"]) for s in useful),
            sum(methods[k] for k in ("Chest", "Pickup", "Treasure")),
            pins,
            methods["Reward"],
            len({r["stock"] for r in rows.values() if "stock" in r}),
            sum(count for name, count in methods.items() if "drop" in name.lower()),
            methods["Steal"],
            scalar(db, "select count(*) from unresolved where episode=?", int(ep)),
        ]
        lines.append("| " + " | ".join(map(str, stats)) + " |")
    lines += [
        "",
        "Episode II uses a shared drop and steal pool. The guide shows its base rates. Unresolved counts include placeholders, dangling transitions, invalid quantities and out-of-bounds markers. The private problem table records empty collision sections and open boundaries separately. Indirect calls are retained in instruction. Full quest chains, exact story gates and floor assignments remain incomplete.",
        "",
    ]
    lines += [
        "## Item and ability details",
        "",
        "Additional details count decoded facts, original effect summaries or related ability links. Basic names, types and prices are excluded from this count.",
        "",
        "| Episode | Named abilities | Abilities with additional details | Named items | Items with additional details |",
        "|---|---:|---:|---:|---:|",
    ]
    for ep in "123":
        game = guide[ep]
        abilities = game["abilities"]
        covered = sum(bool(row["facts"] or row["note"]) for row in abilities.values())
        lines.append(
            f"| {ep} | {len(abilities)} | {covered} | {len(game['items'])} | {len(game['item_details'])} |"
        )
    lines += [
        "",
        "Episode I skill and Ether summaries use the separate help tables and battle logic. Some item help entries resolve to flavor text or mechanics that the guide does not yet interpret. Episodes II and III expose descriptions in the exported tables. The guide extracts supported facts and keeps other entries on their decoded fields.",
        "",
    ]
    REPORT.write_text("\n".join(lines))
    (ROOT / "manifest.json").write_text(json.dumps(package, indent=2) + "\n")


if __name__ == "__main__":
    main()
