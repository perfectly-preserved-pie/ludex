"""Shared read model for first-response HTML and interactive Dash views."""

import gzip
import json
import re
from unicodedata import normalize
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
from urllib.parse import urlencode

with gzip.open(Path(__file__).with_name("data") / "guide.json.gz") as file:
    GAMES = json.load(file)
VIEW_PATHS = {
    "item": "/xenosaga/item-finder",
    "area": "/xenosaga/room-maps",
    "chapter": "/xenosaga/chapter-guide",
    "character": "/xenosaga/characters",
    "ability": "/xenosaga/abilities",
}
DEFAULT_EPISODE = "1"
VIEW_NAMES = {
    "item": "Item Finder",
    "area": "Room Maps",
    "chapter": "Chapter Guide",
    "character": "Characters",
    "ability": "Abilities",
    "enemy": "Enemy loot",
}
DEFAULTS = {
    "1": ("event_item:15", "0140", 1),
    "2": ("accessory:19", "1020", 1),
    "3": ("es_disk:13", "2410", 4),
}
ROOM_NAMES = {
    "1": {"0140": "Drill tutorial", "0130": "Hangar"},
    "2": {"1020": "Opening streets"},
    "3": {
        "2410": "Shop clearing",
        "2420": "Forest path",
        "2430": "Rocky path",
        "2440": "Ledges",
        "2450": "Waterfalls",
        "2460": "Bird’s nest",
    },
}


def slugify(name):
    ascii_name = normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")


def ability_slugs(abilities):
    bases = {key: slugify(ability["name"]) or "ability" for key, ability in abilities.items()}
    counts = Counter(bases.values())
    used = {base for base, count in counts.items() if count == 1}
    result = {}
    for key in sorted(abilities):
        base = bases[key]
        if counts[base] == 1:
            result[key] = base
            continue
        candidate = f"{base}-{slugify(abilities[key]['kind'])}"
        if candidate in used:
            candidate = f"{base}-{slugify(key)}"
        while candidate in used:
            candidate += "-entry"
        used.add(candidate)
        result[key] = candidate
    return result


for ep, game in GAMES.items():
    game["ability_slugs"] = ability_slugs(game["abilities"])
    game["ability_by_slug"] = {slug: key for key, slug in game["ability_slugs"].items()}
    game["by_room"] = defaultdict(list)
    game["by_item"] = defaultdict(list)
    game["enemy_loot"] = defaultdict(list)
    if ep == "3":
        game["by_room"]["2420"] = []
    game["encounters"] = defaultdict(list)
    for scene, room in game["rooms"].items():
        for enemy in room["encounters"]:
            game["encounters"][enemy].append(scene)
    for uid, row in game["sources"].items():
        game["by_item"][row["item"]].append(uid)
        if row.get("enemy"):
            game["enemy_loot"][row["enemy"]].append(uid)
        if row.get("scene"):
            game["by_room"][row["scene"]].append(uid)


def url(ep, view, **params):
    if view == "ability" and "ability" in params:
        key = params["ability"]
        params["ability"] = GAMES[ep]["ability_slugs"].get(key, key)
    if view == "enemy":
        return "/xenosaga?" + urlencode(dict(episode=ep, view=view, **params))
    return VIEW_PATHS[view] + "?" + urlencode(dict(episode=ep, **params))


def ability_key(ep, selected):
    return GAMES[ep]["ability_by_slug"].get(selected, selected)


def state(episode=DEFAULT_EPISODE, view="item", item=None, room=None, chapter=None, **kwargs):
    ep = episode if episode in GAMES else DEFAULT_EPISODE
    game = GAMES[ep]
    view = view if view in VIEW_NAMES else "item"
    first, scene, step = DEFAULTS[ep]
    if str(chapter) in map(str, range(1, len(game["chapters"]) + 1)):
        step = int(chapter)
    return (
        ep,
        view,
        item if item in game["items"] else first,
        room if room in game["by_room"] else scene,
        step,
    )


def title(ep, s):
    r = GAMES[ep]["rooms"][s]
    if s in ROOM_NAMES[ep]:
        return ROOM_NAMES[ep][s]
    siblings = [
        k for k, v in GAMES[ep]["rooms"].items() if v["area"] == r["area"] and k in GAMES[ep]["by_room"]
    ]
    return f"Room {siblings.index(s) + 1}" if s in siblings else "Connecting passage"


def location(ep, s):
    return GAMES[ep]["rooms"][s]["area"] + " · " + title(ep, s)


ROUTE_LABELS = {"Door": "Enter from or exit to", "Entry": "Enter from", "Exit": "Exit to"}


def room_waypoints(ep, scene):
    """Assign one map label to each position, even when several routes share it."""
    room = GAMES[ep]["rooms"][scene]
    points = defaultdict(lambda: defaultdict(set))
    for kind, target, point in room["pins"]:
        if kind in {"Entry", "Exit"} and point is not None:
            points[tuple(point)][target].add(kind)
    waypoints = []
    for number, (point, destinations) in enumerate(points.items(), 1):
        kinds = set().union(*destinations.values())
        kind = "Door" if len(kinds) == 2 else next(iter(kinds))
        prefix = {"Door": "In/Out", "Entry": "In", "Exit": "Out"}[kind]
        routes = [
            (ROUTE_LABELS["Door" if len(modes) == 2 else next(iter(modes))], target)
            for target, modes in destinations.items()
        ]
        waypoints.append((kind, point, f"{prefix} {number}", routes))
    return waypoints


def room_routes(ep, scene):
    game = GAMES[ep]
    rows = [
        (marker, label, target)
        for _, _, marker, routes in room_waypoints(ep, scene)
        for label, target in routes
    ]
    mapped_exits = {target for _, label, target in rows if label != "Enter from"}
    rows.extend(
        (None, "Route out · exact position unknown", target)
        for target in game["rooms"][scene]["links"]
        if target not in mapped_exits
    )
    return rows


def direction(ep, uid):
    g = GAMES[ep]
    r = g["sources"][uid]
    if r.get("hint"):
        return r["hint"]
    if r.get("enemy"):
        if ep == "2":
            return "Drop or steal pool · base slot rate."
        return "Steal during battle." if r["method"] == "Steal" else "Defeat this enemy."
    if r.get("stock"):
        if ep == "3" and r["scene"] == "2410":
            visit = "Early stock" if r["stock"] == "5" else "Later stock"
            return visit + " · Use the shop plate beside the save point."
        return "Check the vendor’s inventory." if r["scene"] else "Stock table only. No vendor confirmed."
    room = g["rooms"][r["scene"]]
    point = next((p for _, key, p in room["pins"] if key == uid), None)
    action = "Open the chest" if r["method"] == "Chest" else "Check breakable objects"
    if not point:
        return action + ". Exact spot unverified."
    xs, ys = zip(*(p for loop in room["loops"] for p in loop))

    def band(v, axis):
        return min(2, max(0, int(3 * (v - min(axis)) / (max(axis) - min(axis) or 1))))

    zone = [
        "lower left",
        "bottom",
        "lower right",
        "left",
        "center",
        "right",
        "upper left",
        "top",
        "upper right",
    ][band(point[0], xs) + 3 * band(point[1], ys)]
    return f"{action} near the {zone} of the map."


def value(ep, row):
    if row.get("quantity"):
        return f"×{row['quantity']}"
    if row.get("chance"):
        return row["chance"] + "%"
    if row.get("stock"):
        price = GAMES[ep]["items"][row["item"]][2]
        return f"{int(price):,} G" if price else ""
    return ""


def reference_options(ep, view):
    game = GAMES[ep]
    if view == "character":
        return {key: row["name"] for key, row in game["characters"].items()}
    if view == "ability":
        options = {key: f"{row['name']} · {row['kind']}" for key, row in game["abilities"].items()}
        counts = Counter(options.values())
        return {
            key: label if counts[label] == 1 else f"{label} · {key.split(':')[1]}"
            for key, label in options.items()
        }
    return {name: name for name in game["enemy_names"]}


REFERENCE_VIEWS = ("character", "ability", "enemy")


def item_facts(ep, item):
    game = GAMES[ep]
    _, category, price = game["items"][item]
    info = game["item_details"].get(item, {})
    facts = [(label, value, None) for label, value in [("Category", category), *info.get("facts", [])]]
    if price and int(price):
        facts.append(("Listed price", f"{int(price):,} G", None))
    facts.extend(
        ("Related ability", name, url(ep, "ability", ability=key))
        for key, name in info.get("links", {}).items()
    )
    if item.startswith("double_tech:") and item in game["abilities"]:
        facts.append(("Ability", game["abilities"][item]["name"], url(ep, "ability", ability=item)))
    return facts


def ability_facts(ep, key):
    ability = GAMES[ep]["abilities"].get(key, {})
    return [(label, value, None) for label, value in ability.get("facts", [])]


def reference_sections(ep, view, params):
    """Share headings, facts and links between initial HTML and Dash."""
    g = GAMES[ep]
    options = reference_options(ep, view)
    key = params.get(view)
    if view == "ability":
        key = ability_key(ep, key)
    if key not in options:
        key = next(iter(options))
    sections = []
    if view == "character":
        row = g["characters"][key]
        sections.append(
            (
                "Base stats",
                [
                    (f"{label} {start}", f"Growth target {target}" if target else "", None)
                    for label, start, target in row["stats"]
                ],
            )
        )
        if row["gear"]:
            sections.append(
                (
                    "Starting equipment",
                    [
                        (name, "", url(ep, "item", item=item) if item else None)
                        for name, item in row["gear"].items()
                    ],
                )
            )
        sections.extend(
            (
                title,
                [
                    (
                        name,
                        detail,
                        url(ep, "ability", ability=ability) if ability in g["abilities"] else None,
                        ability,
                    )
                    for name, detail, ability in entries
                ],
            )
            for title, entries in row["sections"].items()
        )
        note = (
            f"Base record at level {row['level']}. Growth targets are the values stored in the game tables."
        )
    elif view == "ability":
        row = g["abilities"][key]
        facts = [("Type", row["kind"], None), *ability_facts(ep, key)]
        equipment = [
            (g["items"][item][0], "", url(ep, "item", item=item))
            for item, details in g["item_details"].items()
            if key in details.get("links", {})
        ]
        note = row["note"]
        if not note and len(facts) == 1:
            note = "Effect details are unavailable for this ability."
        if key.startswith("double_tech:") and key in g["items"]:
            facts.append(("How to unlock", row["name"], url(ep, "item", item=key)))
        sections.append(("Ability details", facts))
        if equipment:
            sections.append(("Related items", equipment))
        return key, row["name"], note, sections
    else:
        rooms = [scene for scene in g["encounters"].get(key, []) if scene in g["by_room"]]
        sections.append(
            (
                "Possible encounter rooms",
                [(location(ep, scene), "", url(ep, "area", room=scene)) for scene in rooms]
                or [("No encounter rooms verified in this guide.", "", None)],
            )
        )
        loot = []
        for uid in g["enemy_loot"].get(key, []):
            row = g["sources"][uid]
            method = "Drop or steal" if ep == "2" else row["method"]
            detail = " · ".join(filter(None, (method, value(ep, row))))
            loot.append((g["items"][row["item"]][0], detail, url(ep, "item", item=row["item"]), row["item"]))
        sections.append(("Loot", loot or [("No loot recorded for this enemy.", "", None)]))
        note = "Room links come from field script references. Loot chances are base rates from the battle tables."
    return key, options[key], note, sections


def initial_html(params):
    ep, view, item, room, step = state(**params)
    g = GAMES[ep]
    from games.xenosaga.comparison import COMPARISON_VIEWS, comparison_index, comparison_rows

    if view in COMPARISON_VIEWS and not params.get(view):
        heading = "Compare abilities" if view == "ability" else "Compare enemy loot"
        columns = (
            ("name", "kind", "cost", "power") if view == "ability" else ("name", "enemy", "method", "rate")
        )
        headers = (
            ("Ability", "Type", "Cost", "Power")
            if view == "ability"
            else ("Item", "Enemy", "Method", "Base chance")
        )
        rows = comparison_rows(ep, view)
        selected = comparison_index(ep, view).get(params.get("loot")) if view == "enemy" else None
        visible = rows[:25]
        if selected:
            visible = [selected, *(row for row in visible if row["id"] != selected["id"])]
        out = [f'<section><h2>{heading}</h2><nav aria-label="Episodes">']
        out.append(" · ".join(f'<a href="{escape(url(i, view))}">Episode {"I" * int(i)}</a>' for i in "123"))
        out.append(
            f"</nav><p>{len(rows):,} records. The interactive grid shows all rows.</p><table><thead><tr>"
        )
        out.extend(f'<th scope="col">{label}</th>' for label in headers)
        out.append("</tr></thead><tbody>")
        for row in visible:
            out.append("<tr>")
            for field in columns:
                cell_value = row[field]
                text = (
                    "" if cell_value is None else f"{cell_value:g}%" if field == "rate" else str(cell_value)
                )
                href = row.get(f"{field}_url")
                cell = f'<a href="{escape(href)}">{escape(text)}</a>' if href else escape(text)
                out.append(f"<td>{cell}</td>")
            out.append("</tr>")
        out.append("</tbody></table></section>")
        return "".join(out)
    if view in REFERENCE_VIEWS:
        _, name, note, sections = reference_sections(ep, view, params)
        links = [f'<a href="{escape(url(ep, v))}">{label}</a>' for v, label in VIEW_NAMES.items()]
        links.extend(f'<a href="{escape(url(i, view))}">Episode {"I" * int(i)}</a>' for i in "123")
        choices = reference_options(ep, view)
        options = " · ".join(
            f'<a href="{escape(url(ep, view, **{view: key}))}">{escape(label)}</a>'
            for key, label in choices.items()
        )
        out = ["<section><nav>", " · ".join(links), "</nav>", f"<h2>{escape(name)}</h2><p>{escape(note)}</p>"]
        for title, entries in sections:
            out.append(f"<h3>{escape(title)}</h3><ul>")
            for label, detail, href, *ability in entries:
                entry = f'<a href="{escape(href)}">{escape(label)}</a>' if href else escape(label)
                extra = ""
                if ability and ability[0] in g["abilities"]:
                    record = g["abilities"][ability[0]]
                    facts = " · ".join(f"{escape(k)} {escape(v)}" for k, v in record["facts"])
                    extra = f"<details><summary>Ability details</summary>{escape(record['note'])} {facts}</details>"
                out.append(f"<li>{entry} {escape(detail)}{extra}</li>")
            out.append("</ul>")
        out.append(
            f"<details><summary>Browse {escape(VIEW_NAMES[view].lower())}</summary>{options}</details></section>"
        )
        return "".join(out)
    if view == "item":
        name = g["items"][item][0]
        keys = g["by_item"].get(item, [])
    elif view == "area":
        name = location(ep, room)
        keys = g["by_room"][room]
    else:
        name = g["chapters"][step - 1]
        keys = [k for k, r in g["sources"].items() if r.get("chapter") == step]
    links = " · ".join(f'<a href="{escape(url(ep, k))}">{label}</a>' for k, label in VIEW_NAMES.items())
    episodes = " · ".join(f'<a href="{escape(url(i, view))}">Episode {"I" * int(i)}</a>' for i in "123")
    out = [
        f"<section><nav>{episodes}</nav><nav>{links}</nav><h2>{escape(name)}</h2><p>Episode {'I' * int(ep)} · {VIEW_NAMES[view]}. Script references may depend on story progress.</p><ul>"
    ]
    for uid in keys:
        r = g["sources"][uid]
        s = r.get("scene")
        label = location(ep, s) if s else r.get("enemy", "Location unverified")
        text = f"{label} · {g['items'][r['item']][0]} {value(ep, r)} — {direction(ep, uid)}"
        href = url(ep, "area", room=s) if s and view == "item" else url(ep, "item", item=r["item"])
        out.append(f'<li><a href="{escape(href)}">{escape(text)}</a></li>')
    if not keys:
        out.append("<li>No documented sources for this selection.</li>")
    out.append("</ul>")
    if view == "item":
        out.append("<section><h3>Item details</h3><ul>")
        for label, fact, href in item_facts(ep, item):
            value_html = f'<a href="{escape(href)}">{escape(fact)}</a>' if href else escape(fact)
            out.append(f"<li>{escape(label)} · {value_html}</li>")
        out.append("</ul></section>")
    if view == "area":
        routes = room_routes(ep, room)
        if routes:
            out.append("<h3>Entrances and exits</h3><ul>")
            for marker, label, target in routes:
                text = f"{marker} · {label}" if marker else label
                name = location(ep, target)
                if target in g["by_room"]:
                    name = f'<a href="{escape(url(ep, view, room=target))}">{escape(name)}</a>'
                else:
                    name = escape(name)
                out.append(f"<li>{escape(text)} {name}</li>")
            out.append("</ul>")
    out.append("</section>")
    return "".join(out)
