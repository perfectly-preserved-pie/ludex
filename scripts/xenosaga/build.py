"""Normalize the SQLite catalog and publish only compact guide records."""

import gzip
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

from archive import ROOT
from battle_details import ability_catalog, equipment_users, item_details
from progression import progression
from episode1_effects import item_help
from field import SRC, actors, encounter_codes, forest_stock, panache_rewards, reward_context

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_xenosaga_item_sources import CATEGORIES, read_table

DATA = Path("games/xenosaga/data")
NAMES = {
    "MC_VOK": "Woglinde",
    "MC_ELS": "Elsa",
    "MC_PRO": "Pleroma",
    "MC_UTK": "U-TIC Battleship",
    "MC_KOU": "Dock Colony",
    "MC_GNU": "Cathedral Ship",
    "MC_DYU": "Durandal",
    "MC_KUK": "Kukai Foundation",
    "MC_KAS": "Encephalon",
    "MC_UTA": "Song of Nephilim",
    "MC_GNK": "Proto Merkabah",
    "E2_MID": "Second Miltia · Highway",
    "E2_VEC": "Second Miltia · Vector",
    "E2_EXA": "Desert",
    "E2_EXB": "Industrial Plant",
    "E2_EXC": "Heaven’s Ruins",
    "E2_KML": "Old Miltia",
    "E2_MIL": "Second Miltia",
    "E2_ELS": "Elsa",
    "E2_DYU": "Durandal",
    "E2_KUK": "Kukai Foundation",
    "E2_UMN": "U.M.N. Center",
    "E2_MOM": "Subconscious Domain",
    "E2_SYD": "Ormus Stronghold",
    "E2_OLM": "Old Miltia · Return",
    "E2_SUI": "Submerged City",
    "E2_RAV": "Labyrinthos",
    "E2_OMG": "Ω System",
    "E3_ZCF": "C.A.T. Testing Ground",
    "E3_ZDA": "Floating Landmass",
    "E3_HOS": "Old Miltia · Hospital",
    "E3_MIK": "Michtam",
    "E3_MOR": "Old Miltia · Forest",
    "E3_MUJ": "Pedea Island",
    "E3_MEV": "Fifth Jerusalem",
    "E3_UMD": "U.M.N. Control Center",
    "E3_ELS": "Elsa",
    "E3_DYU": "Durandal",
}
CHAPTERS = {
    1: [
        "Woglinde",
        "Elsa",
        "Pleroma",
        "U-TIC Battleship",
        "Dock Colony",
        "Cathedral Ship",
        "Durandal",
        "Kukai Foundation",
        "Encephalon",
        "Song of Nephilim",
        "Proto Merkabah",
    ],
    2: [
        "Old Miltia",
        "Second Miltia",
        "U.M.N. Center",
        "Subconscious Domain",
        "Elsa",
        "Ormus Stronghold",
        "Old Miltia · Return",
        "Submerged City",
        "Labyrinthos",
        "Ω System",
    ],
    3: [
        "Chapter 1",
        "Chapter 2",
        "Chapter 3",
        "Chapter 4",
        "Chapter 5",
        "Chapter 6",
        "Chapter 7",
        "Chapter 8",
        "Chapter 9",
    ],
}
CH3 = {
    "U.M.N. Control Center": 1,
    "Pedea Island": 1,
    "Fifth Jerusalem": 2,
    "C.A.T. Testing Ground": 2,
    "Floating Landmass": 3,
    "Floating Landmass · Ancient Temple": 3,
    "Dabrye Mine": 4,
    "Old Miltia · City": 5,
    "Old Miltia · Ice cream truck": 5,
    "Old Miltia · Hospital": 6,
    "Merkabah": 8,
    "Durandal": 8,
    "Abel’s Ark": 8,
    "Michtam": 9,
}
ANNOTATIONS = json.loads(Path(__file__).with_name("annotations.json").read_text())
SCANS = actors()
ENCOUNTERS = encounter_codes()
REWARDS = {
    1: {0: "item", 1: "weapon", 2: "ammo", 3: "accessory", 10: "event_item"},
    2: {1: "item", 2: "accessory", 3: "secret_key", 4: "key_item", 5: "double_tech"},
    3: dict(enumerate(CATEGORIES)) | {10: "money"},
}


def location(ep, scene, model):
    area = NAMES.get((model or "")[:6])
    area = ANNOTATIONS[str(ep)]["rooms"].get(scene, {}).get("location", area)
    if ep == 3 and model and model.startswith("E3_RAV"):
        area = "Labyrinthos"
    if ep == 2 and area and area.startswith("Second Miltia"):
        return area, 2
    if not area:
        return "Unidentified area", None
    if ep == 3:
        chapter = 4 if area == "Old Miltia · Forest" and "2410" <= scene <= "2460" else CH3.get(area)
        if area == "Labyrinthos":
            chapter = 7 if scene in ("3420", "3550", "3560", "3570", "3580", "3590", "3630") else None
    else:
        chapter = CHAPTERS[ep].index(area) + 1 if area in CHAPTERS[ep] else None
    return area, chapter


def table(ep, path):
    return read_table(ROOT / f"x{ep}d1/export/tables/{path}.csv")


def key(kind, id):
    return kind + ":" + str(id).split()[0]


def build(db, ep):
    disc = f"x{ep}d1"
    enemy = ["", "battle/enemy-rewards", "battle/enemies", "units/enemies"][ep]
    enemies = {int(r["id"]): r for r in table(ep, enemy)}
    items = {}
    users = equipment_users(ep, lambda path: table(ep, path))
    abilities = ability_catalog(ep, lambda path: table(ep, path), users)
    details = {}
    help_texts = item_help(SRC / "x1") if ep == 1 else {}
    item_techniques = {r["id"]: r for r in table(ep, "battle/techniques")} if ep == 2 else {}
    rooms = {}
    sources = {}
    issues = []
    stock = defaultdict(list)
    places = defaultdict(set)
    conditions = {}
    kinds = dict(CATEGORIES)
    if ep == 1:
        kinds = {
            k: (f, " ".join(k.title().split("_")))
            for k, f in zip(
                [
                    "item",
                    "weapon",
                    "accessory",
                    "ammo",
                    "frame",
                    "engine",
                    "event_item",
                ],
                [
                    "items",
                    "weapons",
                    "accessories",
                    "ammo",
                    "frames",
                    "engines",
                    "event-items",
                ],
            )
        }
    if ep == 2:
        kinds = {k: v for k, v in kinds.items() if k in ("item", "accessory", "key_item")}
        kinds["secret_key"] = ("secret_keys", "Secret Key")
    for kind, (filename, label) in kinds.items():
        folder = "items" if ep != 1 else "field" if kind == "event_item" else "battle"
        for row in table(ep, f"{folder}/{filename}"):
            name = (row.get("name") or row.get("[name]", "")).strip()
            if name and name not in ("-", "予備") and not name.endswith("Reserve"):
                item = key(kind, row["id"])
                items[item] = [name, label, row.get("price", "")]
                detail = item_details(
                    kind,
                    row,
                    abilities,
                    users,
                    help_texts.get((kind, row["id"], name.casefold()), ""),
                    item_techniques.get(row.get("technique", "0").split()[0]),
                )
                if detail["facts"] or detail["links"]:
                    details[item] = detail
    if ep == 2:
        for r in table(2, "battle/double_techs"):
            items[key("double_tech", r["id"])] = [r["name"], "Double Tech", ""]
    if ep != 2:
        items["money:0"] = ["Gold", "Currency", ""]

    def add(uid, item, method, ref, **kw):
        if item not in items:
            issues.append((uid, item, ref))
            return
        assert uid not in sources, uid
        sources[uid] = dict(item=item, method=method, ref=ref, **kw)

    if ep < 3:
        boxes = {
            int(r["id"]): r for r in table(ep, "field/item-boxes" if ep == 1 else "field/treasure_boxes")
        }
    for scene, path, model, terrain in db.execute(
        """select s.scene,s.path,s.model,t.data from scene s left join terrain t
        on s.disc=t.disc and s.model=t.model where s.disc=? order by s.scene""",
        (disc,),
    ):
        area, chapter = location(ep, scene, model)
        geo = json.loads(terrain or "{}")
        room = dict(
            area=area,
            chapter=chapter,
            model=model,
            loops=geo.get("loops", []),
            links=[],
            pins=[],
            shops=[],
            encounters=[],
        )
        rooms[scene] = room
        calls = [
            (pc, m, json.loads(a))
            for pc, m, a in db.execute(
                "select offset,method,args from instruction where disc=? and scene=? and args is not null order by offset",
                (disc, scene),
            )
        ]
        if ep == 3 and scene == "2410":
            conditions = forest_stock(ROOT / disc / "export/files" / path, calls)
        bindings = {
            pc: (part, owner)
            for pc, part, owner in db.execute(
                "select offset,part,owner_offset from binding where disc=? and scene=?",
                (disc, scene),
            )
        }
        pos = {a[0]: [a[1] / 100, -a[3] / 100] for _, m, a in calls if m == "runtime.setPos" and len(a) >= 4}
        parts = {a[0]: a[2] for _, m, a in calls if m == "runtime.setNumber" and len(a) >= 3 and a[1] == 16}
        bound = {a[1]: a[0] for _, m, a in calls if m == "objx.sikomi" and len(a) in (2, 3) and a[1]}
        if ep == 2:
            # x2_objxMove in uwamono_objx.c overrides the part transform.
            # Keep a single explicit destination only, in hundredths of a unit.
            moves = defaultdict(dict)
            for pc, method, args in calls:
                if method == "objx.move" and len(args) >= 5:
                    moves[args[0]][args[2], args[4]] = pc
            parts = {
                a[0]: a[2] for _, m, a in calls if m == "runtime.setNumber" and len(a) >= 3 and a[1] == 2
            }
            bound = {
                a[5]: a[0] for _, m, a in calls if m == "uwamono.setKowaremonoAll" and len(a) >= 6 and a[5]
            }
        speakers = {}
        if any(m in ("runtime.setItem", "runtime.Item", "xeno/util/Runtime.addItem", "xeno/util/Runtime.addItemWin") for _, m, _ in calls):
            export = ROOT / disc / "export"
            speakers = reward_context(ep, export / "files" / path, export, scene)
        for pc, m, a in calls:
            ref = f"{path} +0x{pc:x}"
            if m in ("runtime.jumpPos", "runtime.jumpCF", "xeno/util/Runtime.jumpCF") and len(a) >= 2:
                dest = a[1] if ep == 3 else a[0]
                marker = a[0] if ep == 3 else None
                point = geo.get("markers", {}).get(str(marker))
                if dest is None:
                    continue
                if ep == 1:
                    dest &= ~0xF0000  # Runtime.jumpCF sound and transition flags
                target = str(dest).zfill(4)
                if target not in room["links"]:
                    room["links"].append(target)
                if point and ["Exit", target, point] not in room["pins"]:
                    room["pins"].append(["Exit", target, point])
            if ep == 3 and m == "runtime.setNumber" and len(a) >= 3 and a[1] == 8:
                enemy_id = ENCOUNTERS.get(a[2])
                if enemy_id in enemies:
                    name = enemies[enemy_id]["name"]
                    if name and name not in room["encounters"]:
                        room["encounters"].append(name)
                else:
                    issues.append((scene, a[2], ref + " · enemy model"))
            # Model 0x7006 is the save symbol. Its constructor takes world coordinates.
            if ep == 1 and m == "xeno/Uwamono.<init>" and len(a) == 4 and a[0] in (0x7006, 0x7007):
                room["pins"].append(
                    [
                        "Save" if a[0] == 0x7006 else "Shop",
                        "",
                        [round(a[1], 2), round(-a[3], 2)],
                    ]
                )
            if (
                m
                in (
                    "xeno/util/Runtime.addItem",
                    "xeno/util/Runtime.addItemWin",
                    "runtime.Item",
                    "runtime.setItem",
                )
                and len(a) >= 2
            ):
                qty = 1 if ep == 1 else (a[2] or 0)
                if qty <= 0:
                    continue
                if ep == 2 and a[0] in (6, 7, 8):
                    # Technique, skill or ether unlock. Retained in instruction.
                    continue
                item = key(REWARDS[ep].get(a[0], "unknown"), a[1])
                uid = f"{scene}-reward-{item}"
                if uid in sources:
                    continue
                hint = "Possible event reward. Trigger unverified."
                if ep == 2 and a[0] == 5:
                    hint = "Double Tech unlock in the field script. Quest conditions unverified."
                if pc in speakers and (ep, scene) != (3, "1420"):
                    speaker, position = speakers[pc]
                    hint = f"Nearby dialogue features {speaker}. Trigger unverified."
                    if position:
                        room["pins"].append(["NPC", uid, position])
                if ep == 1 and scene == "0140" and item == "event_item:15":
                    hint = "Missable · Complete Holgar’s drill tutorial before leaving the Woglinde."
                if ep == 3 and scene == "2460" and item == "item:54":
                    hint = "North of the chest, break through the bushes and shoot the nest. Collect the fallen eggs."
                    assert sum(1 for _, op, args in calls if op == m and args == a) == 3
                    qty = 3
                if ep == 3 and scene == "1420" and item in ("weapon:23", "accessory:55"):
                    point = panache_rewards(ROOT / disc / "export/files" / path, calls)
                    hint = (
                        "Talk to Panache about the legendary sword. Bring Prayer Beads and exactly one "
                        "unequipped VB-Crimson. Choose “I have them both.” Panache gives you VB-Dawn "
                        "and Nine Stones together."
                    )
                    room["pins"].append(["Panache", uid, point])
                add(uid, item, "Reward", ref, scene=scene, quantity=qty, hint=hint)
            shop = None
            if (
                m
                in (
                    "mm.OpenShop",
                    "xeno/util/Runtime.enterShop",
                    "xeno/Uwamono.SetShopNo",
                )
                and a
            ):
                shop = a[0]
            if ep == 3 and m == "runtime.setNumber" and a[1:3] in ([32768, 0], [32768, 3]):
                if a[2] == 3 and len(a) > 3:
                    shop = a[3]
                pin = ["Shop" if a[2] == 3 else "Save", "", pos.get(a[0])]
                if pin not in room["pins"]:
                    room["pins"].append(pin)
            if shop:
                places[str(shop)].add((scene, ref))
                if str(shop) not in room["shops"]:
                    room["shops"].append(str(shop))
            point = None
            hint = ""
            if ep == 3 and m == "runtime.setNumber" and len(a) == 4 and a[1] in (512, 1024):
                unit, kind, num, _ = a
                if num not in SCANS:
                    issues.append((scene, num, ref))
                    continue
                cat, id, qty = SCANS[num]
                item = key((list(CATEGORIES) + ["unknown", "money"])[cat], id)
                method = "Chest" if kind == 512 else "Pickup"
                point = pos.get(unit)
                if unit in bound:
                    part = parts.get(bound[unit])
                    if scene == "2410" and num == 78:
                        # push_8 (opcode 31) on the second bush
                        assert part == 8
                    point = geo.get("parts", {}).get(str(part))
                    ref += f" · part {part}"
                ref += f" · ActorScan {num}"
            elif ep == 2 and m == "runtime.setNumber" and len(a) >= 4 and a[1:3] == [8, 12]:
                num = a[3]
                if num not in boxes:
                    issues.append((scene, num, ref))
                    continue
                unit = a[0]
                # A destructible can itself be hidden inside another object.
                # Use the outer interaction point, ignoring the hidden object's
                # temporary position before it spawns.
                seen = set()
                while unit in bound and unit not in seen:
                    seen.add(unit)
                    unit = bound[unit]
                if unit not in seen:
                    point = geo.get("parts", {}).get(str(parts.get(unit)))
                    if len(moves[unit]) == 1:
                        (x, z), move_pc = next(iter(moves[unit].items()))
                        if x is not None and z is not None:
                            point = [x / 100, -z / 100]
                            ref += f" · objx.move +0x{move_pc:x}"
                    elif point:
                        ref += f" · part {parts[unit]}"
                row = boxes[num]
                qty = int(row["count"])
                method = "Treasure"
                if unit == a[0]:
                    hint = (
                        "Look for the treasure itself at the marked spot."
                        if point
                        else "Exact spot unverified."
                    )
                elif point:
                    hint = "Break the marked object and check what falls out."
                item = key(row["kind"], row["item_id"])
                ref += f" · treasure_boxes {num}"
            elif (
                ep == 1
                and m == "xeno/Uwamono.<init>"
                and len(a) == 6
                and a[0] in (0x7005, 0x7008, 0x7000, 0x7009, 0x700B, 0x700C)
            ):
                num = a[-1]
                if num not in boxes:
                    issues.append((scene, num, ref))
                    continue
                row = boxes[num]
                qty = int(row["money"]) or int(row["count"])
                item = "money:0" if int(row["money"]) else key(row["kind"], row["item"])
                method = "Chest" if a[0] in (0x7005, 0x7008) else "Pickup"
                if a[1] or a[3]:
                    point = [round(a[1], 2), round(-a[3], 2)]
                ref += f" · item-boxes {num}"
                if pc in bindings:
                    part, owner = bindings[pc]
                    ref += f" · breakable +0x{owner:x} · part {part}"
                    point = geo.get("parts", {}).get(str(part))
                    if method == "Chest":
                        hint = "Break the object hiding the chest, then open it."
            else:
                continue
            hint = ANNOTATIONS[str(ep)]["rooms"].get(scene, {}).get("pickups", {}).get(str(num), hint)
            hint = ANNOTATIONS[str(ep)].get("pickup_hints", {}).get(str(num), hint)
            uid = f"{scene}-{num}"
            if qty <= 0:
                issues.append((scene, num, "zero quantity " + ref))
                continue
            if uid in sources:
                continue
            add(uid, item, method, ref, scene=scene, quantity=qty, hint=hint)
            if uid in sources and point:
                room["pins"].append([method, uid, point])
    if ep == 1:
        for r in table(ep, "shops/goods"):
            shop, group = r["id"].split(":")
            for cell in list(r.values())[1:]:
                if cell == "0":
                    break
                kind = next(k for k, (f, _) in kinds.items() if f == group.removeprefix("agws-"))
                stock[shop].append(key(kind, cell))
        for r in table(ep, "shops/agws"):
            for cell in list(r.values())[1:]:
                if cell == "0":
                    continue
                item = key("agws", cell)
                items[item] = [cell.split("(", 1)[1].rstrip(")"), "A.G.W.S.", ""]
                stock[r["id"]].append(item)
    elif ep == 3:
        for r in table(ep, "shops/shops"):
            for kind, (col, _) in kinds.items():
                stock[r["id"]].extend(key(kind, id) for id in r.get(col, "").split())
    for shop, goods in stock.items():
        for item in dict.fromkeys(goods):
            for scene, ref in dict(sorted(places[shop])).items() or [("", "Location unverified")]:
                chapter = {1: 2, 2: 3, 3: 3, 4: 3, 5: 4, 21: 7}.get(int(shop)) if ep == 3 else None
                if scene == "2410" and ep == 3 and shop in conditions:
                    ref += " · " + conditions[shop]
                stock_table = "shops" if ep == 3 else "agws" if item.startswith("agws:") else "goods"
                add(
                    f"s{shop}-{scene}-{item}",
                    item,
                    "Shop",
                    f"shops/{stock_table}.csv · stock {shop} · {ref}",
                    scene=scene,
                    stock=shop,
                    chapter=chapter,
                )
    for r in enemies.values():
        name = r.get("name") or r.get("[name]")
        if not name:
            continue
        for slot in [
            [],
            ["normal_drop", "rare_drop"],
            ["rare_drop", "drop"],
            ["drop", "second_drop", "steal"],
        ][ep]:
            id = r[slot if ep == 1 else slot + "_id"].split()[0]
            rate = r.get(slot + ("_rate" if ep == 1 else "_chance"), "")
            if id == "0" or rate == "0":
                continue
            add(
                f"e{r['id']}-{slot}",
                key(r[slot + "_kind"], id),
                slot.replace("_", " ").capitalize(),
                f"{enemy}.csv · {r['id']}",
                enemy=name,
                chance=rate,
            )
    debt = {r["id"]: int(r["debt_value"]) for r in table(ep, "quests/k2-debt")} if ep == 2 else {}
    return dict(
        items=items,
        rooms=rooms,
        sources=sources,
        chapters=CHAPTERS[ep],
        debt=debt,
        characters=progression(ep, lambda path: table(ep, path), items),
        abilities=abilities,
        item_details=details,
        enemy_names=sorted(
            {r.get("name") or r.get("[name]") for r in enemies.values()} - {"", None}, key=str.casefold
        ),
    ), issues


def entry_pins(db, ep, rooms):
    if ep == 1:
        return
    disc = f"x{ep}d1"
    method = "runtime.jumpPos" if ep == 3 else "runtime.jumpCF"
    positions = {
        scene: json.loads(data)["markers"]
        for scene, data in db.execute(
            "select scene,data from scene join terrain using(disc,model) where disc=?", (disc,)
        )
    }
    for source, args in db.execute(
        "select scene,args from instruction where disc=? and method=? and args is not null order by scene,offset",
        (disc, method),
    ):
        values = json.loads(args)
        if len(values) < (3 if ep == 3 else 2):
            continue
        destination, marker = values[1:3] if ep == 3 else values[:2]
        target = str(destination).zfill(4)
        if target not in rooms or source == target or marker is None or marker <= 0:
            continue
        if ep == 2 and source not in rooms[target]["links"]:
            # Episode II also uses jumpCF for event and story warps.
            continue
        point = positions.get(target, {}).get(str(marker))
        pin = ["Entry", source, point]
        if point and pin not in rooms[target]["pins"]:
            rooms[target]["pins"].append(pin)


def publish(db, ep, g, issues):
    rooms = g["rooms"]
    catalog = g["sources"]
    useful = set()
    for uid, row in catalog.items():
        s = row.get("scene")
        if s:
            useful.add(s)
            if "stock" not in row:
                row["chapter"] = rooms[s]["chapter"]
            if row.get("chapter"):
                assert 1 <= row["chapter"] <= len(g["chapters"])
            if "quantity" in row:
                assert row["quantity"] > 0, (uid, row)
        if row.get("chance"):
            assert 0 < int(row["chance"]) <= 100
        db.execute(
            "insert into source values(?,?,?, ?,?,?)",
            (ep, uid, row["item"], s, row["method"], json.dumps(row)),
        )
    if ep == 3:
        useful.add("2420")
    entry_pins(db, ep, rooms)
    for s, r in rooms.items():
        for link in set(r["links"]) - rooms.keys():
            issues.append((s, link, "unresolved transition"))
        r["links"] = [t for t in r["links"] if t in rooms]
        points = [p for loop in r["loops"] for p in loop]
        if not points:
            r["pins"] = []
            continue
        xs, ys = zip(*points)
        assert max(map(abs, xs + ys)) < 100000
        for pin in r["pins"][:]:
            kind, uid, p = pin
            if kind == "Exit" and uid not in r["links"]:
                r["pins"].remove(pin)
            elif p and not (min(xs) - 1 <= p[0] <= max(xs) + 1 and min(ys) - 1 <= p[1] <= max(ys) + 1):
                issues.append((s, uid, "pin beyond map bounds"))
                r["pins"].remove(pin)
    db.executemany(
        "insert into item values(?,?,?,?,?)",
        [(ep, k, n, cat, price or None) for k, (n, cat, price) in g["items"].items()],
    )
    for scene, room in rooms.items():
        db.execute(
            "insert into room values(?,?,?,?,?)",
            (ep, scene, room["area"], room["chapter"], room["model"]),
        )
        db.executemany("insert into route values(?,?,?)", [(ep, scene, t) for t in room["links"]])
        db.executemany(
            "insert into marker values(?,?,?,?,?,?)",
            [(ep, scene, k, ref, *point) for k, ref, point in room["pins"] if point],
        )
        db.executemany(
            "insert into encounter values(?,?,?)",
            [(ep, scene, name) for name in room["encounters"]],
        )
    db.executemany("insert into unresolved values(?,?,?,?)", [(ep, *i) for i in issues])
    g["rooms"] = {
        s: r for s, r in rooms.items() if s in useful or any(s in rooms[t]["links"] for t in useful)
    }
    for s, r in g["rooms"].items():
        if s not in useful:
            r["loops"] = []
            r["pins"] = []
        else:
            r["pins"] = [pin for pin in r["pins"] if pin[0] not in {"Entry", "Exit"} or pin[1] in g["rooms"]]
    print(
        ep,
        len(g["items"]),
        Counter(r["method"] for r in catalog.values()),
        len(useful),
        sum(bool(rooms[s]["loops"]) for s in useful),
        Counter(x[-1] for x in issues).most_common(4),
    )
    return g


def main():
    db = sqlite3.connect(ROOT / "archive.sqlite")
    assert db.execute("select count(distinct disc) from scene").fetchone()[0] == 5
    if db.execute(
        "select 1 from comparison where episode in ('x2','x3') and status!='shared' and (kind='tables' or (kind='files' and path like 'cf/%.sb')) limit 1"
    ).fetchone():
        raise ValueError("Disc tables or scripts differ. Review them before merging sources.")
    db.executescript("""
    drop table if exists item;
    drop table if exists room;
    drop table if exists route;
    drop table if exists marker;
    drop table if exists encounter;
    create table item(episode int,id text,name text,category text,price int,primary key(episode,id));
    create table room(episode int,scene text,area text,visit int,model text,primary key(episode,scene));
    create table route(episode int,scene text,target text,primary key(episode,scene,target));
    create table marker(episode int,scene text,kind text,target text,x real,negative_z real);
    create table encounter(episode int,scene text,enemy_model text,primary key(episode,scene,enemy_model));
    drop table if exists source;
    drop table if exists unresolved;
    create table source(episode int,uid text,item text,scene text,method text,data json,primary key(episode,uid));
    create table unresolved(episode int,unit text,target text,reason text);
    """)
    guide = {}
    for ep in (3, 2, 1):
        g, issues = build(db, ep)
        guide[ep] = publish(db, ep, g, issues)
    db.executescript("""
    drop view if exists evidence;
    create view evidence as select s.*,i.name,i.category,i.price,
        json_extract(s.data,'$.quantity') as quantity, json_extract(s.data,'$.chance') as rate,
        json_extract(s.data,'$.chapter') as visit, json_extract(s.data,'$.ref') as reference,
        case when s.method='Shop' then 'stock table'
             when json_extract(s.data,'$.enemy') is not null then 'battle slot'
             else 'script reference' end as basis,
        d.key as disc,d.revision,d.sha256,sc.path as script,sc.resource,sc.model,t.path as collision
        from source s join item i on i.episode=s.episode and i.id=s.item join disc d on d.episode=s.episode
        left join scene sc on sc.disc=d.key and sc.scene=s.scene
        left join terrain t on t.disc=d.key and t.model=sc.model;
    """)
    db.executescript("""
    drop view if exists story_reference;
    create view story_reference as select disc,scene,offset,method,args from instruction
        where lower(method) like '%flag%' or lower(method) like '%quest%' or lower(method) like '%scenario%';
    drop view if exists encounter_reference;
    create view encounter_reference as select disc,scene,offset,method,args from instruction
        where lower(method) like '%encount%' or lower(method) like '%enemy%'
        or (method='runtime.setNumber' and ((disc like 'x3%' and json_extract(args,'$[1]')=8)
            or (disc like 'x2%' and json_extract(args,'$[1]')=1)));
    """)
    db.commit()
    encoded = json.dumps(guide, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    temp = DATA / "guide.json.gz.tmp"
    temp.write_bytes(gzip.compress(encoded, mtime=0))
    temp.replace(DATA / "guide.json.gz")


if __name__ == "__main__":
    main()
