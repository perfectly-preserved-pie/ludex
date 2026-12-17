"""Build comparison rows from the same records as the Xenosaga detail pages."""

from functools import lru_cache

from games.xenosaga.guide import GAMES, location, url

COMPARISON_VIEWS = ("ability", "enemy")


def number(facts, *names):
    for name in names:
        value = facts.get(name)
        if value and value.lstrip("-").isdigit():
            return int(value)
    return None


@lru_cache(maxsize=6)
def comparison_rows(ep, view):
    game = GAMES[ep]
    rows = []
    if view == "ability":
        for key, ability in game["abilities"].items():
            facts = dict(ability["facts"])
            costs = [
                f"{value} {unit}"
                for label, unit in (
                    ("Base cost (EP)", "EP"),
                    ("EP cost", "EP"),
                    ("Base cost (Boost Stock)", "Boost"),
                    ("Stock required", "Stock"),
                    ("E.S. energy required", "EN"),
                )
                if (value := facts.get(label)) is not None
            ]
            rows.append(
                dict(
                    id=key,
                    name=ability["name"],
                    name_url=url(ep, view, ability=key),
                    kind=ability["kind"],
                    power=number(facts, "Base power", "Power rating"),
                    cost=" · ".join(costs),
                    ep=number(facts, "Base cost (EP)", "EP cost"),
                    boost=number(facts, "Base cost (Boost Stock)"),
                    stock=number(facts, "Stock required"),
                    energy=number(facts, "E.S. energy required"),
                    element=facts.get("Element") or facts.get("Damage attributes", ""),
                    targets=facts.get("Targets", ""),
                    effect=ability["note"]
                    or " · ".join(
                        f"{label} {value}"
                        for label, value in ability["facts"]
                        if label
                        not in {
                            "Base power",
                            "Power rating",
                            "EP cost",
                            "Base cost (EP)",
                            "Base cost (Boost Stock)",
                            "Stock required",
                            "E.S. energy required",
                            "Targets",
                            "Element",
                            "Damage attributes",
                            "Equipable by",
                        }
                    ),
                )
            )
        return sorted(rows, key=lambda row: (row["name"].casefold(), row["kind"], row["id"]))

    for enemy, keys in game["enemy_loot"].items():
        rooms = [scene for scene in game["encounters"].get(enemy, []) if scene in game["by_room"]]
        for key in keys:
            source = game["sources"][key]
            item = source["item"]
            rate = source.get("chance", "")
            rows.append(
                dict(
                    id=key,
                    name=game["items"][item][0],
                    name_url=url(ep, "item", item=item),
                    item_id=item,
                    enemy=enemy,
                    enemy_url=url(ep, view, enemy=enemy),
                    method="Drop or steal" if ep == "2" else source["method"],
                    rate=float(rate) if rate else None,
                    area=" · ".join(dict.fromkeys(game["rooms"][scene]["area"] for scene in rooms)),
                    room=location(ep, rooms[0])
                    if len(rooms) == 1
                    else f"{len(rooms)} possible rooms"
                    if rooms
                    else "",
                    room_url=(
                        url(ep, "area", room=rooms[0]) if len(rooms) == 1 else url(ep, view, enemy=enemy)
                    )
                    if rooms
                    else "",
                )
            )
    return sorted(rows, key=lambda row: (row["name"].casefold(), row["enemy"].casefold(), row["id"]))


@lru_cache(maxsize=6)
def comparison_index(ep, view):
    return {row["id"]: row for row in comparison_rows(ep, view)}
