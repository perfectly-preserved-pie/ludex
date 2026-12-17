"""Build player-facing character progression from the exported battle tables."""

import re


STAT_LABELS = {
    "max_hp": "HP",
    "max_ep": "EP",
    "attack": "Attack",
    "physical_attack": "Physical attack",
    "physical_defense": "Physical defense",
    "physical_defence": "Physical defense",
    "ether_attack": "Ether attack",
    "ether_defense": "Ether defense",
    "ether_defence": "Ether defense",
    "break_limit": "Break limit",
    "accuracy": "Accuracy",
    "hit_rate": "Hit rate",
    "dexterity": "Dexterity",
    "evasion": "Evasion",
    "agility": "Agility",
    "luck": "Luck",
    "speed": "Speed",
}


def reference_name(value):
    match = re.fullmatch(r"\d+ \((.+)\)", value)
    if match and match[1] != "-" and not match[1].startswith("Reserve"):
        return match[1]
    return ""


def progression(ep, rows, items):
    folder = "units" if ep == 3 else "battle"
    roster = {r["id"]: r for r in rows(f"{folder}/" + ("units" if ep == 1 else "characters"))}
    ids = {
        1: ("3", "2", "5", "6", "1", "7"),
        2: ("3", "2", "5", "6", "1", "7", "4"),
        3: tuple(map(str, range(1, 11))),
    }[ep]
    growth = {r["id"]: r for r in rows("menus/parameter-growth" if ep == 1 else f"{folder}/growth")}
    equipment = {}
    if ep != 2:
        equipment = {
            r["id"]: r for r in rows("battle/default-equipment" if ep == 1 else "units/start_equipment")
        }
    characters = {}
    for cid in ids:
        unit = roster[cid]
        profile = growth[cid]
        name = unit.get("name") or unit["[name]"]
        gear = {}
        for slot, ref in equipment.get(cid, {}).items():
            kind = re.sub(r"_\d+$", "", slot)
            if kind not in {"weapon", "ammo", "accessory", "armour", "agws", "frame", "engine"}:
                continue
            label = reference_name(ref)
            if label:
                item = f"{kind}:{ref.split()[0]}"
                gear[label] = item if item in items and items[item][0] == label else None
        characters[cid] = {
            "name": name,
            "level": unit["level"],
            "gear": gear,
            "stats": [
                [label, unit[field], profile.get(f"target_{field}")]
                for field, label in STAT_LABELS.items()
                if field in unit
            ],
            "sections": {},
        }

    if ep == 1:
        ethers = {r["id"]: r for r in rows("battle/ethers")}
        branches = {r["id"]: r for r in rows("menus/ether-tree")}
        techniques = {r["id"]: r for r in rows("battle/normal-init")}
        for row in rows("battle/ether-init"):
            if row["id"] not in characters:
                continue
            sections = characters[row["id"]]["sections"]
            sections["Tech attacks"] = [
                [name, "", f"technique:{value.split()[0]}"]
                for value in list(techniques[row["id"]].values())[2:]
                if (name := reference_name(value))
            ]
            roots = [ref.split()[0] for ref in list(row.values())[2:] if reference_name(ref)]
            seen = set()
            tree = []
            while roots:
                eid = roots.pop(0)
                if eid in seen:
                    continue
                seen.add(eid)
                ether = ethers[eid]
                branch = branches.get(eid, {})
                children = [
                    ref for key, ref in branch.items() if key.startswith("evolution_") and reference_name(ref)
                ]
                roots.extend(ref.split()[0] for ref in children)
                detail = f"{ether['point_cost']} Ether Points"
                if children:
                    detail += " · Evolves into " + ", ".join(map(reference_name, children))
                tree.append([ether["[name]"], detail, f"ether:{eid}"])
            sections["Ether evolution"] = tree

    if ep == 2:
        for row in rows("battle/double_techs"):
            pair = [row[k].split()[0] for k in ("first_character", "second_character")]
            detail = " + ".join(characters[cid]["name"] for cid in pair) + f" · Stock {row['required_stock']}"
            for cid in pair:
                key = f"double_tech:{row['id']}"
                characters[cid]["sections"].setdefault("Double Techs", []).append(
                    [row["name"].strip(), detail, key]
                )

    if ep == 3:
        for cid, key in zip(
            ids, ("shion", "jin", "momo", "ziggy", "kos_mos", "chaos", "jr", "miyuki", "canaan", "allen")
        ):
            moves = []
            for row in rows("units/learning"):
                name = reference_name(row[f"{key}_id"])
                if name:
                    moves.append(
                        [
                            f"Level {row['id']} · {name}",
                            row[f"{key}_kind"].replace("_", " ").capitalize(),
                            f"{row[f'{key}_kind']}:{row[f'{key}_id'].split()[0]}",
                        ]
                    )
            if moves:
                characters[cid]["sections"]["Learned by level"] = moves
    return characters
