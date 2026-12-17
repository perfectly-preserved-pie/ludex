"""Guide summaries checked against Episode I's separate skill and Ether help tables.

The North American help IDs are in data_eth_name_get.c (sklNameTbl and
ethNameTbl). Both tables use zero-based indexes while the CSVs start at 1.
"""

_GUARDS = {
    1: "critical hits",
    2: "Attack Poison",
    4: "Bind",
    5: "extra EP consumption",
    6: "Dexterity Down",
    7: "Evade Down",
    8: "Physical Attack Down",
    9: "Physical Defense Down",
    10: "Sleep",
    11: "Lost",
    12: "Ether Attack Down",
    13: "AP Half",
    14: "Slow",
    15: "Poison",
    16: "instant KO effects",
    17: "Attack Disable",
    18: "status abnormalities and support effects",
    19: "EP damage",
    66: "Confusion",
    67: "Stop",
}
_STACKING_SKILLS = {
    20: "Speed rises by 25%.",
    26: "Physical attack rises by 2.",
    27: "Physical defense rises by 2.",
    28: "Dexterity rises by 2.",
    29: "Evasion rises by 2.",
    30: "Ether attack rises by 2.",
    31: "Ether defense rises by 2.",
    32: "Agility rises by 1.",
    33: "Critical hit rate rises by 5%.",
    34: "Counter rate rises by 10%.",
    35: "Damage taken falls by 10%.",
    36: "Maximum HP rises by 15%.",
    37: "Maximum EP rises by 15%.",
    38: "Rare item acquisition rate rises by 10%.",
    39: "Rare item acquisition rate rises by 30%.",
    45: "Earn 25% more experience.",
    46: "Earn 25% more Tech Points.",
    47: "Earn 25% more Ether Points.",
    48: "Earn 25% more Skill Points.",
    51: "Take 20% less fire damage.",
    52: "Take 20% less lightning damage.",
    53: "Take 20% less ice damage.",
    54: "Take 20% less beam damage.",
    55: "Take 20% less slash and pierce damage.",
    57: "Physical defense rises by 4.",
    61: "Ether defense rises by 4.",
}
SKILLS = {
    **{key: f"Protects against {effect}." for key, effect in _GUARDS.items()},
    **{key: f"{effect} A matching accessory doubles the bonus." for key, effect in _STACKING_SKILLS.items()},
    21: "Cuts the EP spent on actions by half.",
    22: "Doubles the duration of status effects.",
    23: "Doubles the amount restored by recovery effects.",
    24: "Grants the Veil support effect.",
    25: "Grants the Anti-Veil support effect.",
    40: "A character recovers one additional AP per turn.",
    41: "The amount of damage dealt varies with HP.",
    42: "Allows two Tech Attacks in the same turn with the required input.",
    43: "Removes the EP cost of HI-slot Tech Attacks.",
    44: "Raises critical hit chance for HI-slot Tech Attacks.",
    49: "Strength rises as HP drops.",
    50: "Begin combat with one extra Boost.",
    62: "Physical defense rises as allies fall in battle.",
    63: "Ether defense rises as allies fall in battle.",
    64: "Automatically Boost when attacked if Counter+10 is also active.",
    65: "Lets you see enemy HP.",
}
ETHERS = {
    1: "Restores a small amount of HP to one target.",
    2: "Shows one enemy’s HP and item information.",
    3: "Lets an ally leave a battle that permits escape.",
    4: "Restores a moderate amount of HP to the party.",
    5: "Clears status changes from one ally.",
    6: "Adds one Boost for an ally.",
    7: "Reduces Dexterity on one machine enemy.",
    8: "Fully restores HP to one target.",
    9: "Revives an ally with a moderate amount of HP.",
    10: "Allows the recipient to survive at 1 HP once.",
    11: "Raises one ally’s speed by 25%.",
    12: "Steals from one enemy and can inflict instant KO.",
    13: "Deals beam damage to the enemy group once per battle.",
    14: "Deals slash damage to the enemy group once per battle.",
    15: "Hits the entire enemy group once per battle.",
    16: "Uses the combined form to slash the enemy group once per battle.",
    17: "Focuses the caster’s physical attack.",
    18: "Lowers Dexterity on one biological or Gnosis enemy.",
    19: "Lowers physical attack on one biological or Gnosis enemy.",
    20: "Weakens Ether on one biological or Gnosis enemy.",
    21: "Can instantly KO one enemy and deals quarter-HP damage against biological or Gnosis targets.",
    22: "Doubles the caster’s Ether attack damage and cost.",
    23: "Fires a satellite beam at the enemy group once per battle.",
    24: "Deals ice Ether damage to the enemy group.",
    25: "Deals fire Ether damage to the enemy group.",
    26: "Deals lightning Ether damage to the enemy group.",
    27: "Weakens Ether effects by 25% on one target.",
    28: "Restores a small amount of HP to the party.",
    29: "Deals ice Ether damage to one enemy.",
    30: "Clears status changes from the party.",
    31: "Deals fire Ether damage to one enemy.",
    32: "Deals lightning Ether damage to one enemy.",
    33: "Revives fallen party members once per battle.",
    34: "Halves HP recovery for one enemy.",
    35: "Resets attack and wait timing for the enemy group.",
    36: "Attacks the enemy group and clears its status changes.",
    37: "Restores a moderate amount of HP to one target.",
    38: "Deals non-elemental Ether damage to one enemy.",
    39: "Puts the pilot of one machine enemy to sleep.",
    40: "Adds a randomly selected item to your inventory.",
    41: "Revives one ally with a small amount of HP.",
    42: "Cuts one machine enemy’s action by 50%.",
    43: "Enters the Star Wind form once per battle.",
    44: "While in Star Wind, reduces Ether effects on the party by 25%.",
    45: "Fills one ally’s AP once per Star Wind transformation.",
    46: "Enters the Starlight form once per battle.",
    47: "Deals non-elemental Ether damage to one enemy while in Starlight.",
    48: "Deals non-elemental Ether damage to the enemy group once per Starlight transformation.",
    49: "Raises the caster’s physical attack.",
    50: "Strengthens Ether effects by 25% on one target.",
    51: "Can revive the caster once when a female ally is positioned behind them.",
    52: "Attempts to steal an item from one enemy.",
    53: "Lowers evasion on one biological or Gnosis enemy.",
    54: "Disables spellcasting for one biological or Gnosis enemy.",
    55: "Blocks stat changes and support effects on one ally.",
    56: "Raises one ally’s speed by 25%.",
    57: "Summons Great Joe against one enemy once per battle.",
    58: "Summons Great Joe against the enemy group once per battle.",
    72: "Focuses the caster’s physical defense.",
    73: "Raises Strength and defense with MOMO positioned behind the caster.",
    74: "Restores a moderate amount of HP to the caster.",
    75: "Focuses the caster’s Ether defense.",
    76: "Focuses the caster’s Ether attack.",
    77: "Restores HP and EP at twice the normal amount, once only.",
    78: "A one-use attack with an 80% critical hit rate against machine enemies.",
    79: "Raises the caster’s speed by 50%.",
}


def item_help(source):
    """Resolve Episode I item help only when both its table index and name agree."""
    import re

    definitions = (source / "src/ov01/data_eth_name_get.c").read_text()
    translation = (source / "text/ov01.en.txt").read_text()
    texts = dict(re.findall(r'^(\w+)\s+"((?:[^"\\]|\\.)*)"', translation, re.MULTILINE))
    tables = {
        "item": "itmNameTbl",
        "accessory": "accNameTbl",
        "weapon": "wepNameTbl",
        "ammo": "bltNameTbl",
        "engine": "engNameTbl",
        "frame": "frmNameTbl",
    }
    pointers = {
        (table, int(index) + 1, field): texts.get(symbol.lower(), "")
        for table, index, field, symbol in re.findall(
            r"X1_TEXT_POINTER_CELL\((\w+)\[(\d+)\]\.(name|text\.help),\s*X1_TEXT_OV01_(\w+)\)",
            definitions,
        )
    }
    return {
        (kind, str(index), name.strip().casefold()): pointers.get((table, index, "text.help"), "")
        for kind, table in tables.items()
        for index in range(1, 256)
        if (name := pointers.get((table, index, "name")))
    }
