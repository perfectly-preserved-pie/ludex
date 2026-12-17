"""Archive local North American discs using the Linux Project Zohar distribution."""

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(".xenosaga").resolve()
DISCS = {
    "x3d1": "Episode III ",
    "x3d2": "3 (Disc 2)",
    "x2d1": "Episode II *1)",
    "x2d2": "Episode II *2)",
    "x1d1": "Episode I ",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def valid_export(base, state):
    if not state.get("exported") or not (base / "export/.zmod-extract").is_file():
        return False
    if "inventory" not in state or not (ROOT / "archive.sqlite").exists():
        return all((base / "export" / name).is_dir() for name in ("tables", "files", "text"))
    # Check the catalog without rereading the ISO or decoding any asset.
    with sqlite3.connect(ROOT / "archive.sqlite") as catalog:
        records = catalog.execute("select kind,path,bytes from asset where disc=?", (base.name,))
        count = 0
        for kind, path, size in records:
            target = base / "export" / ("" if kind == "metadata" else kind) / path
            if not target.is_file() or target.stat().st_size != size:
                return False
            count += 1
        return count == sum(state["inventory"].values())


def process(key):
    base = ROOT / key
    base.mkdir(parents=True, exist_ok=True)
    manifest = base / "manifest.json"
    state = json.loads(manifest.read_text()) if manifest.exists() else {"commands": []}

    for command in state["commands"]:
        if "code" not in command:
            command["failure"] = "interrupted before exit status was recorded"

    def save():
        temp = manifest.with_suffix(".tmp")
        temp.write_text(json.dumps(state, indent=2) + "\n")
        temp.replace(manifest)

    def run(name, *args, allow=()):
        log = base / (name + ".log")
        if log.exists():
            log.rename(base / f"{name}-{len(state['commands'])}.log")
        argv = list(map(str, args))
        entry = dict(argv=argv, log=log.name)
        state["commands"].append(entry)
        save()
        with log.open("wb") as stream:
            code = subprocess.call(argv, stdout=stream, stderr=subprocess.STDOUT)
        entry["code"] = code
        save()
        if code and code not in allow:
            raise RuntimeError(f"{name} failed, see {log}")
        return log

    try:
        archives = list(Path.cwd().glob(f"Xenosaga {DISCS[key]}*.7z"))
        if not archives:
            raise FileNotFoundError("missing archive")
        (archive,) = archives
        stamp = [archive.name, archive.stat().st_size, archive.stat().st_mtime_ns]
        if "input" in state and state["input"] != stamp:
            raise ValueError("archive changed, move previous disc folder aside")
        version = (ROOT / "README.txt").read_text().splitlines()[0]
        if state.get("version", version) != version:
            raise ValueError("Zohar version changed, keep a separate output directory")
        state.update(input=stamp, version=version, region="USA")
        fingerprints = {name: digest(ROOT / name) for name in ("zconv", "zmod", key[:2] + ".project.zpk")}
        if state.get("tools", fingerprints) != fingerprints:
            raise ValueError("Project Zohar tool fingerprints changed")
        state["tools"] = fingerprints
        iso = base / "disc.iso"
        if state.get("sha256") and iso.exists():
            if iso.stat().st_size != state["size"] or (
                state.get("iso_mtime") != iso.stat().st_mtime_ns and digest(iso) != state["sha256"]
            ):
                raise ValueError("modified ISO, move the previous disc folder aside")
        if not state.get("sha256") or not iso.exists():
            run("unpack", "7z", "e", "-y", "-o" + str(base), archive, "*.iso")
            (original,) = [f for f in base.glob("*.iso") if f != iso]
            original.replace(iso)
            sha = digest(iso)
            if state.get("sha256", sha) != sha:
                raise ValueError("ISO digest changed")
            state.update(sha256=sha, size=iso.stat().st_size, member=original.name)
            save()
        state["iso_mtime"] = iso.stat().st_mtime_ns
        if not state.get("identity"):
            info = run("identify", ROOT / "zconv", "identify", iso, allow=(1,)).read_text()
            state["identity"] = info
            save()

        if "complete" not in state["identity"] or "incomplete" in state["identity"]:
            raise ValueError("incomplete disc")
        if (
            not re.search(r"game:\s+" + key[:2] + r"\b", state["identity"])
            or f"North America, disc {key[3]}" not in state["identity"]
        ):
            raise ValueError("unexpected game, disc or region")
        for name, args in {
            "list": (ROOT / "zconv", "list", iso, "--totals"),
            "directory": (ROOT / "zconv", "ls", iso),
            "files": (ROOT / "zconv", "list", iso),
            "revision": ("7z", "e", "-so", iso, "SYSTEM.CNF"),
        }.items():
            if not (base / (name + ".log")).exists() or not any(
                c.get("code") == 0 and c["log"] == name + ".log" for c in state["commands"]
            ):
                run(name, *args)
        state["revision"] = re.search(r"VER\s*=\s*([\d.]+)", (base / "revision.log").read_text())[1]
        state["modified"] = "none of the catalog" in state["identity"]
        packs = base / "converted"
        for name, size in state.get("packs", {}).items():
            if (packs / name).exists() and (packs / name).stat().st_size != size:
                raise ValueError("pack size changed: " + name)
        if not state.get("packs") or any(not (packs / name).is_file() for name in state["packs"]):
            previous = base / "conversion.log"
            if (
                key == "x3d2"
                and (packs / "main.zpk").exists()
                and (packs / "disc2.zpk").exists()
                and previous.exists()
                and all(
                    h in previous.read_text() and h in state["identity"]
                    for h in ["721b54a2887deac126bc0ec90f22e020", "ebf6100d4a7c655fefaf2ba5f27c4daa"]
                )
            ):
                state["reused"] = previous.name
                for pack in ("main", "disc2"):
                    run("verify-" + pack, ROOT / "zconv", "verify", packs / (pack + ".zpk"))
            else:
                run("convert", ROOT / "zconv", "convert", iso, packs)
            state["packs"] = {p.name: p.stat().st_size for p in packs.glob("*.zpk")}
            save()
        export = base / "export"
        if not valid_export(base, state):
            run(
                "export",
                ROOT / "zmod",
                "extract",
                "--game",
                key[:2],
                "--pack",
                packs / "main.zpk",
                "--raw",
                export,
            )
            state["exported"] = str(export)
            state.pop("inventory", None)
            state.pop("rows", None)
        state["status"] = "complete"
    except Exception as exc:
        state["status"] = str(exc)
    save()
    print(key, state["status"], flush=True)
    return state["status"] == "complete"


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(process, sys.argv[1:] or DISCS))
    sys.exit(0 if all(results) else 1)
