"""Trilogy guide regression checks run against the small public projection."""

import json
from pathlib import Path

from games.xenosaga.guide import GAMES, direction, room_routes, room_waypoints, state


def test_guide_references_and_bounds():
    for g in GAMES.values():
        for scene, keys in g["by_room"].items():
            room = g["rooms"][scene]
            assert len(set(keys)) == len(keys)
            assert all(g["sources"][k]["item"] in g["items"] for k in keys)
            assert set(room["links"]) <= g["rooms"].keys()
            for kind, uid, point in room["pins"]:
                if kind in ("Chest", "Treasure", "Pickup"):
                    assert uid in keys
                if point:
                    for v, axis in zip(point, zip(*(p for loop in room["loops"] for p in loop))):
                        assert min(axis) - 1 <= v <= max(axis) + 1


def test_clearing_matches_previous_schematic_and_shared_stock():
    game = GAMES["3"]
    old = json.loads(Path("tests/fixtures/xenosaga/episode3_forest_map.json").read_text())
    room = game["rooms"]["2410"]
    assert room["loops"] == old["outlines"]
    assert {tuple(p["point"]) for p in old["pins"]} == {
        tuple(p) for kind, _, p in room["pins"] if kind not in {"Entry", "Exit"}
    }
    assert set(room["links"]) == {"2420", "2480"}
    assert room_waypoints("3", "2410") == [
        ("Door", (21.16, 20.35), "In/Out 1", [("Enter from or exit to", "2420")]),
        ("Door", (-45.47, 24.53), "In/Out 2", [("Enter from or exit to", "2480")]),
    ]
    assert any(marker is None for marker, _, _ in room_routes("1", "0140"))
    assert any("Enter from" == label for _, label, _ in room_routes("2", "1020"))
    assert "west" in direction("3", "2410-75")
    assert game["sources"]["2410-75"]["item"] == "es_disk:13"
    assert game["sources"]["2460-reward-item:54"]["quantity"] == 3
    early = game["sources"]["s5-2410-item:1"]
    late = game["sources"]["s22-2410-item:1"]
    assert early["chapter"] == 4 and late["chapter"] is None
    assert "progress < 212" in early["ref"] and "progress ≥ 212" in late["ref"]


def test_guide_first_response_and_spoilers(client):
    assert "Drill Passport" in client.get("/xenosaga/items").text
    assert "Power Shield" in client.get("/xenosaga/items?episode=2&view=area&room=1020").text
    chapter = client.get("/xenosaga/items?episode=3&view=chapter&chapter=4").text
    assert "D-Treasure I" in chapter and "west edge" in chapter
    assert "Michtam" not in chapter and "Later stock" not in chapter
    assert state(episode="0", room="missing", chapter="-1") == state()


def test_hidden_items_use_the_interaction_point():
    # A zero-position child, a moved object, nested containers, and a hidden chest.
    for ep, uid, expected in [
        ("1", "0230-3", [-8.03, 12.69]),
        ("1", "0324-11", [-1.8, -44.6]),
        ("1", "0560-81", [-4.18, -3.0]),
        ("2", "1040-6", [43.44, 86.98]),
        ("2", "5210-210", [44.0, 10.0]),
        ("3", "2940-113", [40.5, 11.0]),
    ]:
        game = GAMES[ep]
        scene = game["sources"][uid]["scene"]
        assert [p for _, k, p in game["rooms"][scene]["pins"] if k == uid] == [expected]
    assert "part 8" in GAMES["1"]["sources"]["0230-3"]["ref"]
    assert "objx.move" in GAMES["2"]["sources"]["1040-6"]["ref"]
    assert "2710-93" in GAMES["3"]["by_room"]["2710"]
    assert not any(k == "2710-93" for _, k, _ in GAMES["3"]["rooms"]["2710"]["pins"])


def test_character_progression_and_enemy_loot_first_response(client):
    ether = client.get("/xenosaga/items?episode=1&view=character&character=3").text
    assert "Ether evolution" in ether and "Medica" in ether
    tech = client.get("/xenosaga/items?episode=2&view=character&character=4").text
    assert "Ice Brand" in tech and "Jin + chaos · Stock 2" in tech
    learning = client.get("/xenosaga/items?episode=3&view=character&character=1").text
    assert "Level 1 · Analyze" in learning and "White Silver" in learning
    loot = client.get("/xenosaga/items?episode=3&view=enemy&enemy=U-TIC+Soldier+A").text
    assert "Possible encounter rooms" in loot and "room=2430" in loot
    assert "No loot recorded for this enemy" not in loot


def test_ability_and_item_details_first_response(client):
    character = client.get("/xenosaga/items?episode=1&view=character&character=3").text
    assert "Knuckle" in character and "ability=knuckle" in character
    assert "Damage attributes Strike" in character
    ability = client.get("/xenosaga/items?episode=3&view=ability&ability=special_attack%3A2").text
    assert "Lock Shot" in ability and "Base cost (Boost Stock)" in ability and "Seal Boost" in ability
    item = client.get("/xenosaga/items?episode=2&view=item&item=item%3A1").text
    assert "Item details" in item and "25% of maximum HP" in item
    for ep, game in GAMES.items():
        for character in game["characters"].values():
            for entries in character["sections"].values():
                assert all(key in game["abilities"] for _, _, key in entries), ep
        assert set(game["item_details"]) <= game["items"].keys()
        for detail in game["item_details"].values():
            assert set(detail["links"]) <= game["abilities"].keys()


def test_equipment_uses_verified_roster_names(client):
    episode1 = client.get("/xenosaga/items?episode=1&item=accessory%3A2").text
    assert "chaos, Shion, Unidentified user, MOMO, Jr." in episode1
    assert "Character 1, Character" not in episode1
    episode3 = client.get("/xenosaga/items?episode=3&item=weapon%3A81").text
    assert "Equipable by · Jr." in episode3


def test_ko_guard_effect_and_equipment(client):
    html = client.get("/xenosaga/items?episode=1&view=ability&ability=skill%3A16").text
    assert "Protects against instant KO effects." in html
    assert "Defibrillator Vest" in html and "item=accessory%3A82" in html


def test_episode_one_separate_help_tables(client):
    abilities = GAMES["1"]["abilities"]
    assert all(entry["note"] for key, entry in abilities.items() if key.startswith(("skill:", "ether:")))
    prayer = client.get("/xenosaga/items?episode=1&view=ability&ability=ether%3A40").text
    assert "Adds a randomly selected item to your inventory." in prayer
    med_kit = client.get("/xenosaga/items?episode=1&item=item%3A1").text
    assert "Small HP recovery" in med_kit


def test_comparison_indexes_include_numeric_values_and_detail_links(client):
    abilities = client.get("/xenosaga/items?episode=1&view=ability").text
    assert "Compare abilities" in abilities and "ability=" in abilities
    loot = client.get("/xenosaga/items?episode=3&view=enemy").text
    assert "Compare enemy loot" in loot and "Base chance" in loot and "item=" in loot


def test_comparison_ep_cost_is_numeric():
    from games.xenosaga.comparison import comparison_rows

    episode1 = {row["name"]: row for row in comparison_rows("1", "ability") if row["kind"] == "Ether"}
    assert episode1["Prayer"]["ep"] == 6
    episode3 = {row["name"]: row for row in comparison_rows("3", "ability")}
    assert episode3["Medica S"]["ep"] == 4
    assert episode3["Lock Shot"]["ep"] is None and episode3["Lock Shot"]["boost"] == 2



def test_ability_names_have_unique_share_urls():
    from games.xenosaga.guide import ability_key, url

    assert url("1", "ability", ability="technique:17").endswith("ability=cherry-bomb")
    for ep, game in GAMES.items():
        slugs = game["ability_slugs"]
        assert len(set(slugs.values())) == len(game["abilities"])
        assert all(ability_key(ep, slug) == key for key, slug in slugs.items())


def test_episode_two_uses_named_abilities_and_joins_combat_records():
    abilities = GAMES["2"]["abilities"]
    assert all(not key.startswith("technique:") for key in abilities)
    assert all(not row["name"].isdecimal() for row in abilities.values())
    assert all(row["facts"] or row["note"] for row in abilities.values())
    assert dict(abilities["ether:1"]["facts"])["EP cost"] == "2"
    assert dict(abilities["ether:1"]["facts"])["Targets"] == "Single ally"
    assert dict(abilities["double_tech:1"]["facts"])["Base power"] == "110"
    assert "Kaiser Rifle" in abilities["ether:57"]["name"]
