"""Project decoded combat fields into guide facts and ability references."""

import re

from episode1_effects import ETHERS, SKILLS
from progression import reference_name

ABILITY_TABLES = {
    1: {"technique": "techniques", "ether": "ethers", "skill": "skills"},
    2: {
        "technique": "techniques",
        "ether": "ethers",
        "skill": "skills",
        "double_tech": "double_techs",
        "es_attack": "es_attacks",
        "es_special": "es_special_attacks",
    },
    3: {
        "command": "commands",
        "tech_attack": "tech_attacks",
        "ether": "ethers",
        "special_attack": "special_attacks",
        "skill": "skills",
        "enemy_command": "enemy_commands",
    },
}
ABILITY_LABELS = {
    "technique": "Technique",
    "tech_attack": "Tech attack",
    "ether": "Ether",
    "skill": "Skill",
    "double_tech": "Double Tech",
    "es_attack": "E.S. attack",
    "es_special": "E.S. special attack",
    "command": "Command",
    "special_attack": "Special attack",
    "enemy_command": "Enemy command",
}
LABELS = {
    "attack": "Attack",
    "ammo_attack": "Ammo attack",
    "power": "Base power",
    "power_level": "Power rating",
    "break_power": "Break power",
    "hit_count": "Hits",
    "physical_defense": "Physical defense",
    "ether_defense": "Ether defense",
    "physical_armor": "Physical armor",
    "ether_armor": "Ether armor",
    "agility": "Agility",
    "frame_hp": "Frame HP",
    "max_hp": "Max HP",
    "drive_power": "Drive power",
    "accuracy": "Base accuracy",
    "slot_cost": "Slots used",
    "characters": "Equipable by",
    "pilots": "Pilots",
    "required_stock": "Stock required",
    "required_es_energy": "E.S. energy required",
}
TARGETS = {
    "own_side": "Allied side",
    "other_side": "Enemy side",
    "self": "Self",
    "whole_side": "Whole side",
    "range_line": "Line",
    "range_air": "Airborne targets",
    "not_agws": "No A.G.W.S.",
    "fallen": "Fallen targets",
    "enemies": "Enemies",
    "allies": "Allies",
}
EP3_NOTES = {
    "Analyze": "Use this to inspect an enemy’s battle data.",
    "Medica S": "Use this for a small heal on one ally.",
    "Medica M": "Use this for a stronger single-target heal.",
    "Rare Steal": "Use this to try to steal from an enemy.",
    "Lunar Blade I": "Use this on one enemy within short range.",
    "Lock Shot": "Hits all enemies with beam Ether damage and can seal Boost.",
}
EP2_SKILL_NOTES = {
    "Expansion Pack": "Adds one skill slot.",
    "Memory": "Keeps enemy break zones visible after you discover them.",
    "Lost AGL": "Preserves Agility after casting Ether.",
    "Rapid Refresh": "Doubles reserve regeneration.",
    "Guard": "Reduces incoming damage by 20% while guarding.",
    "Focus 1": "Stock restores 10% EP.",
    "Focus 2": "Stock restores 15% EP.",
    "Inner Peace": "Stock raises Evasion.",
    "Limiter Up": "Raises maximum HP and EP by 10%.",
    "Double Power": "Doubles stat bonuses from equipped skills.",
    "CRTC+5": "Raises critical hit rate by 5%.",
    "Damage-10": "Reduces incoming damage by 10%.",
    "EP Half": "Cuts EP costs by half.",
    "ST Double": "Doubles status effect duration.",
    "Revenge Power": "After an enemy lands a single-target critical hit, there is a 25% chance of a Counterboost.",
    "Combo Boost": "Allows Boost even while this character’s icon is showing.",
    "EP Regen": "Restores 2 EP each turn.",
    "Samurai Soul": "Raises attack when an ally is KO’d.",
    "Knight Soul": "Raises defense when an ally is KO’d.",
    "Last Revenge": "Once per battle, a KO triggers a Counterboost with 1 HP and full Stock.",
    "Ether Burst": "Doubles Ether attack damage and its EP cost.",
    "First Combo": "Starts battle with one additional Stock.",
    "Rebound": "While using Stock, guarding or evading gives a 50% chance of a Counterboost.",
    "Overload": "Stock has a 50% chance to add two units of Stock.",
}

DOUBLE_TECH_NOTES = (
    "Ice-element slash against one enemy.",
    "Boosts the effect of allies’ Veil Ethers.",
    "Aura Ether damage against every enemy.",
    "Physical pierce damage against every enemy.",
    "Beam Ether damage against one enemy.",
    "Physical strike damage against one enemy.",
    "Physical strike damage against one enemy with L Slow.",
    "Deals non-elemental Ether damage to one enemy.",
    "Fire-element strike against one enemy.",
    "Physical slash damage against one enemy.",
    "Inflicts H Lost on the enemy group.",
    "Grants the allied party an automatic revival effect.",
    "Beam Ether damage against one enemy.",
    "Physical strike damage against one enemy.",
    "Fire-element pierce damage against the enemy group.",
    "Aura Ether damage against one enemy.",
)


def readable(value):
    return ", ".join(
        part.replace("_", " ").title().replace("Hp", "HP").replace("Ep", "EP")
        for part in value.split("|")
        if part and part != "0" and not part.startswith("0x")
    )


def equipment_users(ep, tables):
    if ep == 1:
        return {
            f"character_{row['id']}": row["[name]"].strip()
            for row in tables("battle/units")
            if row["[name]"].strip()
        }
    if ep == 3:
        return {
            re.sub(r"[^a-z0-9 ]", "", row["name"].lower()).replace(" ", "_"): row["name"]
            for row in tables("units/characters")
            if row["name"] != "-"
        }
    return {}


def combat_facts(row, users):
    facts = [[label, row[field]] for field, label in LABELS.items() if row.get(field) not in (None, "", "0")]
    for field, label in (
        ("target", "Targets"),
        ("attribute", "Damage attributes"),
        ("attributes", "Damage attributes"),
        ("element", "Element"),
        ("statuses", "Status effects"),
        ("restores", "Restores"),
        ("effects", "Effects"),
    ):
        value = row.get(field, "")
        text = ", ".join(TARGETS.get(flag, readable(flag)) for flag in value.split("|") if readable(flag))
        if text:
            facts.append([label, text])
    if row.get("status_chance") not in (None, "", "0") and readable(row.get("statuses", "")):
        facts.append(["Base status chance", row["status_chance"] + "%"])
    if row.get("ep_cost") not in (None, ""):
        facts.append(["EP cost", row["ep_cost"]])
    if row.get("characters"):
        names = [users.get(flag, "Unidentified user") for flag in row["characters"].split("|")]
        facts = [
            [label, ", ".join(dict.fromkeys(names)) if label == "Equipable by" else value]
            for label, value in facts
        ]
    return facts


def effect_facts(description):
    """Extract facts from known description forms without publishing the original text."""
    text = " ".join(description.replace(r"\n", " ").split())
    facts = []
    recovery = re.match(r"Recover (\d+% of MAX|all|(?:small|medium|large) amount of) (HP|EP)\b", text, re.I)
    if recovery:
        amount, stat = recovery.groups()
        if amount.endswith("of MAX"):
            effect = f"{amount.split()[0]} of maximum {stat.upper()}"
        else:
            tier = amount.split()[0].lower()
            effect = (
                f"{tier.title()} {stat.upper()} recovery"
                if tier != "all"
                else f"Full {stat.upper()} recovery"
            )
        facts.append(["Recovery", effect])
        if "for all allies" in text.lower():
            facts.append(["Targets", "All allies"])
    recovery_tier = re.search(r"\b(HP & EP|HP|EP|FHP) recovery/(Low|Mid|High|Max)\b", text, re.I)
    if recovery_tier:
        stat, tier = recovery_tier.groups()
        amounts = {"low": "Small", "mid": "Moderate", "high": "Large", "max": "Full"}
        facts.append(["Recovery", f"{amounts[tier.lower()]} {stat.upper()} recovery"])
    if "Revives a KO'd ally" in text:
        facts.append(["Effect", "Revives one fallen ally"])
    for pattern, effect in (
        ("All Status Clear", "Clears status ailments"),
        ("Phys Status Clear", "Clears physical status ailments"),
        ("Psych Status Clear", "Clears mental status ailments"),
        ("Escape from battle", "Allows escape where permitted"),
    ):
        if pattern in text:
            facts.append(["Effect", effect])
    if re.search(r"\bBoost\s*\+1\b", text):
        facts.append(["Boost gained", "1"])
    boost = re.search(r"Increases? (Phys Atk|Phys Def|speed) (\d+)%", text, re.I)
    if boost:
        stat = {"phys atk": "Physical attack", "phys def": "Physical defense", "speed": "Speed"}
        facts.append([stat[boost[1].lower()], f"+{boost[2]}%"])
    defense = re.fullmatch(r"Halve damage from type-([BMG]) enemies\.", text, re.I)
    if defense:
        enemies = {"B": "biological", "M": "machine-type", "G": "Gnosis"}
        facts.append([f"Damage from {enemies[defense[1].upper()]} enemies", "50% reduction"])
    if text == "Halve damage during guard.":
        facts.append(["Damage while guarding", "50% reduction"])
    tier = re.search(r"\b(Low|Mid|High) (HP|EP) recovery", text, re.I)
    if tier:
        amount = {"low": "Small", "mid": "Moderate", "high": "Large"}
        facts.append(["Recovery", f"{amount[tier[1].lower()]} {tier[2]} recovery"])
    reduction = re.fullmatch(r"Reduce (\w+) damage (\d+)%\.", text, re.I)
    if reduction:
        facts.append([f"{reduction[1].capitalize()} damage taken", f"{reduction[2]}% reduction"])
    maximum = re.fullmatch(r"Increase maximum (HP|EP|BL|boost value) by (\d+)\.", text, re.I)
    if maximum:
        attribute = {"hp": "HP", "ep": "EP", "bl": "Break limit", "boost value": "Boost"}
        facts.append([f"Max {attribute[maximum[1].lower()]}", f"+{maximum[2]}"])
    stat_bonus = re.match(
        r"(STR|VIT|DEX|EVA|EATK|EDEF|AGI|LUCK|HP|EP|EN|CRTC)\s*\+(\d+)(%?)(?:\.|$| Increase)", text, re.I
    )
    if stat_bonus:
        stats = {
            "STR": "Physical attack",
            "VIT": "Physical defense",
            "DEX": "Dexterity",
            "EVA": "Evasion",
            "EATK": "Ether attack",
            "EDEF": "Ether defense",
            "AGI": "Agility",
            "LUCK": "Luck",
            "HP": "HP",
            "EP": "EP",
            "EN": "E.S. energy",
            "CRTC": "Critical hit rate",
        }
        facts.append([stats[stat_bonus[1].upper()], f"+{stat_bonus[2]}{stat_bonus[3]}"])
    status = re.fullmatch(r"Halve (.+?) rates?\.", text)
    if status:
        facts.append(["Status chance against wearer", f"{status[1]} reduced by half"])
    nullify = re.fullmatch(r"Nullify (.+?)\.?", text)
    if nullify and not text.endswith("damage."):
        facts.append(["Negates", nullify[1]])
    decoder = re.fullmatch(r"Decoder to unlock Segment Address No\. (\d+)\.", text, re.I)
    if decoder:
        facts.append(["Unlocks", f"Segment Address {decoder[1]}"])
    points = re.search(r"(?:Skill Points \+(\d+)|Increase skill points by (\d+))", text, re.I)
    if points:
        facts.append(["Skill Points gained", points[1] or points[2]])
    guard = re.match(r"Damage reduction \+(\d+)% when defending\.", text, re.I)
    if guard:
        facts.append(["Damage reduction while defending", guard[1] + "%"])
    modifier = re.fullmatch(r"([A-Za-z][A-Za-z .-]*?) ([+-]\d+)%?\.", text)
    if modifier and not points:
        value = modifier[2] + ("%" if "%" in text else "")
        facts.append([modifier[1], value])
    added = re.fullmatch(r"Add ([A-Za-z]+)( attribute)? to physical attacks\.", text)
    if added:
        facts.append(["Physical attack element" if added[2] else "Physical attack effect", added[1].title()])
    resistance = re.fullmatch(r"(Halve|Nullify|Absorb) (.+?)( attribute| attack)? damage\.", text)
    if resistance:
        effect = {"Halve": "50% reduction", "Nullify": "Negates damage", "Absorb": "Absorbs damage"}
        facts.append([f"{resistance[2].capitalize()} damage taken", effect[resistance[1]]])
    drain = re.fullmatch(r"Absorb (HP|EP) during physical attacks\.", text)
    if drain:
        facts.append(["On physical hit", f"{drain[1]} drain"])
    return facts


def episode_two_facts(row, facts):
    """Prefer the menu's target and range labels over engine routing flags."""
    heading = row.get("description", "").split(r"\n", 1)[0]
    target = re.match(r"(?:One|Single|All) (?:enemy|enemies|ally|allies)\b|Self\b", heading)
    if target:
        facts = [fact for fact in facts if fact[0] != "Targets"]
        facts.append(["Targets", target[0].replace("One ", "Single ")])
    reach = re.search(r"/(Short|Long)\b", heading)
    if reach:
        facts.append(["Range", reach[1]])
    if row.get("first_ether") and row.get("second_ether"):
        prerequisites = [reference_name(row[field]) for field in ("first_ether", "second_ether")]
        if all(prerequisites):
            facts.append(["Combined Ethers", " + ".join(prerequisites)])
    return facts


def ability_catalog(ep, tables, users):
    abilities = {}
    tables_by_kind = {
        kind: {row["id"]: row for row in tables(f"battle/{filename}")}
        for kind, filename in ABILITY_TABLES[ep].items()
    }
    techniques = tables_by_kind.get("technique", {})
    for kind, rows in tables_by_kind.items():
        if ep == 2 and kind == "technique":
            # Episode II labels mechanics rows with the first named record that uses them.
            continue
        for ability_id, row in rows.items():
            name = (row.get("name") or row.get("[name]", "")).strip()
            if not name or name in {"-", "0", "予備"} or name.startswith("Reserve"):
                continue
            if ep == 2 and (name.isdecimal() or name.startswith(("予備", "敵", "合体"))):
                continue
            technique = techniques.get(row.get("technique", "0").split()[0], {})
            facts = combat_facts(dict(technique, **row), users)
            facts.extend(effect_facts(row.get("description", "")))
            note = ""
            if ep == 2:
                facts = episode_two_facts(row, facts)
                if kind == "skill":
                    note = EP2_SKILL_NOTES.get(name, "")
                if kind == "ether" and name == "Erde Kaiser Fury":
                    variants = {"55": "Kaiser Sword", "56": "Arm Drill", "57": "Kaiser Rifle"}
                    if ability_id in variants:
                        name += f" · {variants[ability_id]}"
            if ep == 1 and kind == "skill":
                note = SKILLS.get(int(ability_id), "")
            if ep == 1 and kind == "ether":
                facts.append(["Ether Points to learn", row["point_cost"]])
                note = ETHERS.get(int(ability_id), "")
            if ep == 2 and kind == "double_tech":
                note = DOUBLE_TECH_NOTES[int(ability_id) - 1]
                facts.extend(
                    [
                        [
                            "Partners",
                            " + ".join(
                                reference_name(row[k]) for k in ("first_character", "second_character")
                            ),
                        ]
                    ]
                )
            if ep == 3:
                if kind in {"ether", "tech_attack", "special_attack"}:
                    cost_unit = "Boost Stock" if kind == "special_attack" else "EP"
                    facts.append([f"Base cost ({cost_unit})", row["cost"]])
                note = EP3_NOTES.get(name, "")
            abilities[f"{kind}:{ability_id}"] = {
                "name": name,
                "kind": ABILITY_LABELS[kind],
                "facts": facts,
                "note": note,
            }
    return abilities


def item_details(kind, row, abilities, users, help_text="", technique=None):
    stats = dict(technique or {}, **row)
    facts = combat_facts(stats, users) + effect_facts(row.get("description", "") or help_text)
    if technique:
        facts = [fact for fact in episode_two_facts(row, facts) if fact[0] != "EP cost"]
    if kind == "es_generator" and row.get("max_ep"):
        facts.append(["Max EN", row["max_ep"]])
    for i in range(1, 5):
        stat = row.get(f"stat_{i}")
        amount = row.get(f"amount_{i}")
        if stat not in (None, "", "none", "0") and amount not in (None, "", "0"):
            facts.append([readable(stat), amount])
    links = {}
    for field, ref in row.items():
        if not (field in {"technique", "skill"} or field.startswith("skill_")) or not reference_name(ref):
            continue
        key = f"{'technique' if field == 'technique' else 'skill'}:{ref.split()[0]}"
        if key in abilities:
            links[key] = abilities[key]["name"]
    return {"facts": facts, "links": links}
