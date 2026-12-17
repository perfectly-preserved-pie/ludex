"""Index field script evidence and collision, independently for each local export."""

import json
import re
import sqlite3
import struct
import subprocess
from pathlib import Path

import episode1
import field
from archive import ROOT


def scan(db, key):
    ep = int(key[1])
    export = ROOT / key / "export"
    files = export / "files"
    scripts = ["", "data/scene/ST*.evt", "cf/sc*.sb", "cf/us/*.sb"][ep]
    for path in sorted(files.glob(scripts)):
        scene = path.stem[-4:]
        name = path.relative_to(files).as_posix()
        resource = [
            "",
            f"data/scene/cf{scene}.txt",
            f"cf/cf{scene}.txt",
            f"cf/{scene}.t",
        ][ep]
        text = (
            (files / resource).read_bytes().decode("ascii", "ignore") if (files / resource).is_file() else ""
        )
        match = re.search(r"(?im)^\s*(?:\d+\s+loadmap|map)\s+(?:[A-Z0-9]\s+)?(\w+)", text)
        model = match[1] if match else None
        db.execute("insert into scene values(?,?,?,?,?)", (key, scene, name, resource, model))
        bindings = {}
        stream = episode1.calls(path, bindings) if ep == 1 else field.calls(path, ep)
        for pc, method, args in stream:
            db.execute(
                "insert into instruction values(?,?,?,?,?)",
                (
                    key,
                    scene,
                    pc,
                    method,
                    json.dumps(args) if args is not None else None,
                ),
            )
        db.executemany(
            "insert into binding values(?,?,?,?,?)",
            [(key, scene, pc, part, ref) for pc, (part, ref) in bindings.items()],
        )
    for path in sorted(files.glob(["", "data/map/*.id", "model/map/*.id", "mdl/map/cf/*.map"][ep])):
        source = path.relative_to(files).as_posix()
        try:
            data = field.geometry(export, source)
            db.execute(
                "insert into terrain values(?,?,?,?)",
                (key, path.stem, source, json.dumps(data, allow_nan=False)),
            )
        except (
            subprocess.CalledProcessError,
            struct.error,
            ValueError,
            IndexError,
        ) as error:
            db.execute("insert into problem values(?,?,?)", (key, source, str(error)))


if __name__ == "__main__":
    src = field.SRC / "x3/convert"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O2",
            "-I",
            src,
            Path(__file__).with_name("collision.cpp"),
            src / "x3_xc.cpp",
            "-o",
            ROOT / "collision",
        ],
        check=True,
    )
    db = sqlite3.connect(ROOT / "archive.sqlite")
    db.executescript("""
    drop table if exists binding;
    create table binding(disc,scene,offset int,part int,owner_offset int,primary key(disc,scene,offset));
    drop table if exists scene;
    drop table if exists instruction;
    drop table if exists terrain;
    drop table if exists problem;
    create table scene(disc,scene,path,resource,model,primary key(disc,scene));
    create table instruction(disc,scene,offset int,method,args json,primary key(disc,scene,offset));
    create table terrain(disc,model,path,data json,primary key(disc,model));
    create table problem(disc,path,error);
    """)
    for (key,) in db.execute("select key from disc order by key desc").fetchall():
        with db:
            scan(db, key)
        print(key, "scanned", flush=True)
