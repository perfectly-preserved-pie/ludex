"""Read SB imports and contiguous literal arguments. PCs are byte offsets in the original file."""

import json
import re
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from struct import unpack_from

from archive import ROOT

SRC = ROOT / "source/games"


@lru_cache
def lengths(ep):
    path, table = ("ov01", "x2_sbOpLengths") if ep == 2 else ("main", "x3_sbOpLengthTable")
    code = (SRC / f"x{ep}/src/{path}/sb_vm.c").read_text()
    return list(map(int, re.findall(r"\d+", re.search(table + r"\[\d+\] = {([^}]+)", code)[1])))


def actors():
    code = (
        (SRC / "x3/src/main/mapUnitTables.c").read_text().split("x3_gActorScanTable[] = {")[1].split("};")[0]
    )
    return {
        int(k): (int(f) >> 8, int(i), int(q))
        for k, f, i, q in re.findall(r"\{\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\}", code)
    }


def calls(path, ep):
    data = path.read_bytes()
    if data[:4] != b"SB  ":
        return

    def u(p):
        return unpack_from("<I", data, p)[0]

    if ep == 3:
        section = u(24)
        at, count = section + u(section), u(section + 4)
        pc = u(8) + u(u(8))
        end = pc + u(u(8) + 8)
    else:
        at, count, pc, end = u(36), u(16), u(20), u(24)

    def name(i):
        p = at + count * 4 + i
        return data[p : data.index(b"\0", p)].decode("ascii")

    imports = [name(w >> 16) + "." + name(w & 65535) for w in unpack_from(f"<{count}I", data, at)]
    sizes = lengths(ep)
    stack = []
    while pc < end:
        if ep == 3:
            op = data[pc]
            n = 6 + 8 * data[pc + 1] if op == 98 else sizes[op]
            value = int.from_bytes(data[pc + 1 : pc + n], "big", signed=op <= 21)
            if 22 <= op <= 31:
                value = op - 23
            push, call = 19 <= op <= 33, op in (73, 74)
        else:
            op = unpack_from("<H", data, pc)[0]
            value = unpack_from("<i", data, pc + 2)[0] if sizes[op] != 1 else None
            n = 2 * (value * 4 + 5 if op == 37 else sizes[op])
            if 38 <= op <= 45:
                value = max(0, op - 39)
            push, call = op in (3, 4) or 38 <= op <= 45, op == 21
        if n <= 0:
            raise ValueError(f"Invalid opcode {op} at {path}:{pc}")
        if call:
            argc = stack[-1] if stack else -1
            stride = 2 if ep == 2 else 1
            args = stack[-stride * argc - 1 : -1 : stride] if 0 <= stride * argc < len(stack) else None
            if ep == 2 and args and any(t != 1 for t in stack[-stride * argc : -1 : 2]):
                args = [v if t == 1 else None for v, t in zip(args, stack[-stride * argc : -1 : 2])]
            yield pc, imports[value], args
        if push:
            stack.append(value)
        else:
            stack.clear()
        pc += n


def outline(data, entry, first=False):
    count, keep, vertices = unpack_from("<HHI", data, entry)
    edges = Counter()
    for i in range(count):
        a, b, c = unpack_from(
            "<3H",
            data,
            unpack_from("<I", data, entry + 12)[0] + 8 + 24 * i if first else entry + 24 + 16 * i,
        )
        edges.update(tuple(sorted(edge)) for edge in ((a, b), (b, c), (c, a)))
    graph = defaultdict(set)
    for (a, b), times in edges.items():
        # Pair shared edges even where three triangles meet along a seam.
        if times % 2 and a != b:
            graph[a].add(b)
            graph[b].add(a)
    loops = []
    while graph:
        origin = current = min(graph)
        loop = []
        while True:
            x, y, z = unpack_from("<3f", data, vertices + (1 if first else 16) * current)
            loop.append([round(x, 2), round(-z, 2)])
            if not graph[current]:
                raise ValueError("open boundary")
            other = min(graph[current])
            for a, b in ((current, other), (other, current)):
                graph[a].remove(b)
                if not graph[a]:
                    del graph[a]
            current = other
            if current == origin:
                break
        loops.append(loop)
    return loops


def geometry(export, path):
    file = export / "files" / path
    data = subprocess.check_output([ROOT / "collision", file]) if path.endswith(".map") else file.read_bytes()
    out = {"loops": [], "markers": {}, "parts": {}}
    if not data:
        raise ValueError("empty collision section")
    if data[0] == 2:
        # Episode I direct mesh headers use byte offsets for vertex indices.
        for i in range(data[1]):
            out["loops"].extend(outline(data, 20 + 20 * i, True))
        # Zohar x1_GetPartsPos uses the translation of the part matrix indexed
        # by its serial. The exported glTF also has secondary "(B)" matrices.
        model = export / "models" / path.replace(".id", ".lex") / "model.gltf"
        if model.is_file():
            for node in json.loads(model.read_text())["nodes"]:
                match = re.fullmatch(r"part (\d+)", node.get("name", ""))
                if match and "matrix" in node:
                    x, _, z = node["matrix"][12:15]
                    if x or z:
                        out["parts"][int(match[1])] = [round(x, 2), round(-z, 2)]
        return out
    for g in unpack_from(f"<{data[1]}I", data, 4):
        group, n, reloc = unpack_from("<HBB", data, g)
        if group == 0x100 and not reloc:
            for entry in unpack_from(f"<{n}I", data, g + 4):
                out["loops"].extend(outline(data, entry))
        if group == 0x300 and n:
            entry = unpack_from("<I", data, g + 4)[0]
            for i in range(unpack_from("<H", data, entry)[0]):
                x, y, z, yaw, key = unpack_from("<3fhH", data, entry + 16 * (1 + i))
                out["markers"][key] = [round(x, 2), round(-z, 2)]
    files = list((export / "models" / path.replace(".id", ".pxy")).glob("model@*.gltf"))
    if len(files) == 1:
        for node in json.loads(files[0].read_text())["nodes"]:
            m = re.match("part (\\d+) ", node.get("name", ""))
            if m and "matrix" in node:
                x, _, z = node["matrix"][12:15]
                out["parts"][int(m[1])] = [round(x, 2), round(-z, 2)]
    return out


def encounter_codes():
    code = (
        (SRC / "x3/src/main/mapUnitTables.c")
        .read_text()
        .split("x3_gEncounterCodeTable[] = {")[1]
        .split("};")[0]
    )
    return {int(code): int(enemy) for code, enemy in re.findall(r"\{\s*(\d+),\s*(\d+),", code)}


def forest_stock(script, calls):
    """Validate the local if/else against SB instructions, including branch targets."""
    data = script.read_bytes()
    (pc,) = [pc for pc, m, args in calls if m == "runtime.setNumber" and args == [391, 32768, 3, 5]]
    start = max(p for p, m, _ in calls if p < pc and m == "runtime.getSceneFlag") + 2
    # push_result, push_i16, less-than, branch_if_zero
    if data[start : start + 2] != bytes([75, 21]) or data[start + 4 : start + 6] != bytes([13, 66]):
        raise ValueError("Unknown forest stock comparison")
    threshold = unpack_from(">h", data, start + 2)[0]
    branch = start + 5
    other = branch + unpack_from(">h", data, branch + 1)[0]
    assert data[other - 3] == 65 and branch < pc < other
    end = other - 3 + unpack_from(">h", data, other - 2)[0]
    assert any(other < p < end and m == "runtime.setNumber" and a == [391, 32768, 3, 22] for p, m, a in calls)
    assert threshold == 212
    return {"5": f"progress < {threshold}", "22": f"progress ≥ {threshold}"}
