"""Ludex trilogy guide. Rendering uses only the published archive projection."""

from collections import Counter, defaultdict
from functools import partial

import dash_bootstrap_components as dbc
import dash_mantine_components as dmc
import plotly.graph_objects as go
from dash import Input, Output, State, callback, dcc, html, register_page
from dash.exceptions import PreventUpdate

from games.xenosaga.comparison_grid import comparison_grid
from games.xenosaga.guide import (
    GAMES,
    REFERENCE_VIEWS,
    ability_facts,
    ability_key,
    item_facts,
    VIEW_NAMES,
    VIEW_PATHS,
    direction,
    location,
    state,
    reference_options,
    reference_sections,
    room_routes,
    room_waypoints,
    title,
    url,
    value,
)

from games.xenosaga.navigation import browse_menu

PINS = {
    "NPC": ("circle", "#76d8ad", "NPCs"),
    "Panache": ("circle", "#76d8ad", "Panache"),
    "Chest": ("diamond", "#f6c57b", "Chests"),
    "Treasure": ("diamond", "#f6c57b", "Breakables"),
    "Pickup": ("circle", "#76d8ad", "Pickups"),
    "Shop": ("square", "#f29c88", "Shop"),
    "Save": ("triangle-up", "#8fcbff", "Save point"),
    "Exit": ("triangle-right", "#fff4dc", "Exits"),
    "Entry": ("triangle-left", "#9ce7d4", "Entrances"),
    "Door": ("diamond-open", "#fff4dc", "Entrances and exits"),
}
FILTERS = ["Field pickups", "Shops", "Enemy drops", "Steals"]
MUTED = "xs3-finder-muted"


def group(row):
    if row.get("stock"):
        return "Shops"
    if row["method"] == "Steal":
        return "Steals"
    if row.get("enemy"):
        return "Enemy drops"
    return "Field pickups"


def link(text, ep, view, **params):
    return dcc.Link(text, href=url(ep, view, **params))


def field_ids(g, scene):
    return [k for k in g["by_room"][scene] if "stock" not in g["sources"][k]]


def figure(ep, scene, item=None, done=()):
    g = GAMES[ep]
    room = g["rooms"][scene]
    fig = go.Figure()
    ids = field_ids(g, scene)
    for loop in room["loops"]:
        x, y = zip(*loop)
        fig.add_scatter(
            x=[*x, x[0]],
            y=[*y, y[0]],
            mode="lines",
            fill="toself",
            line=dict(color="#749988", width=1.3),
            fillcolor="#294338",
            showlegend=False,
            hoverinfo="skip",
        )
    pins = [(kind, uid, point, "", "") for kind, uid, point in room["pins"] if kind not in {"Entry", "Exit"}]
    pins.extend(
        (kind, "", point, marker, " · ".join(f"{label} {title(ep, target)}" for label, target in routes))
        for kind, point, marker, routes in room_waypoints(ep, scene)
    )
    for kind, (symbol, color, label) in PINS.items():
        dots = []
        for k, uid, p, marker, route_name in pins:
            if kind != k or not p:
                continue
            row = g["sources"].get(uid, {})
            name = g["items"][row["item"]][0] if row else label
            if marker:
                name = route_name
            selected = bool(item and row.get("item") == item)
            number = str(ids.index(uid) + 1) if uid in ids else ""
            text = marker or (name if selected else "✓" if uid in done else number)
            dots.append((p[0], p[1], name, uid, text, selected, uid in done))
        if not dots:
            continue
        x, y, names, keys, labels, active, checked = zip(*dots)
        navigation = kind in {"Entry", "Exit", "Door"}
        fig.add_scatter(
            x=x,
            y=y,
            name=label,
            mode="markers+text",
            cliponaxis=not navigation,
            customdata=list(zip(keys, names)),
            text=labels,
            textposition=["top right" if a or navigation else "middle center" for a in active],
            textfont={"size": 12, "color": ["#fff4dc" if a or navigation else "#11231e" for a in active]},
            marker=dict(
                symbol=symbol,
                color=["#82968d" if c else color for c in checked],
                size=[20 if a or key in ids else 11 for a, key in zip(active, keys)],
                line=dict(width=1, color="#fff4dc"),
            ),
            hovertemplate="<b>%{customdata[1]}</b><extra></extra>",
        )
    fig.update_layout(
        uirevision=ep + scene,
        dragmode="pan",
        clickmode="event",
        margin=dict(l=10, r=10, t=15, b=6),
        paper_bgcolor="#101e1b",
        plot_bgcolor="#101e1b",
        font_color="#e5efe8",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False, scaleanchor="x", scaleratio=1),
        legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.04, font_size=11),
    )
    return fig


def route_list(ep, scene):
    rows = room_routes(ep, scene)
    if not rows:
        return None
    return html.Div(
        [
            html.H3("Entrances and exits"),
            html.Ul(
                [
                    html.Li(
                        [
                            html.Strong(f"{marker} · ") if marker else None,
                            label + " ",
                            link(title(ep, target), ep, "area", room=target)
                            if target in GAMES[ep]["by_room"]
                            else location(ep, target),
                        ]
                    )
                    for marker, label, target in rows
                ]
            ),
        ],
        className="xs-map-routes",
    )


def panel(ep, scene):
    r = GAMES[ep]["rooms"][scene]
    notes = []
    if ep == "3" and scene == "2410":
        notes.append(
            "From the forest path, head west to the shop and save point. Follow the clearing’s west edge for the hidden chest."
        )
        notes.append("Both entrances checked in a debug session. Pickup pins use script and prop positions.")
    else:
        if r["loops"]:
            notes.append(
                "Map directions are relative to this outline. Missing pins mean the exact position is unknown."
            )
        else:
            notes.append("No verified outline for this room. Use the checklist and nearby rooms below.")
    return html.Section(
        [
            html.H2("Old Miltia Forest" if scene == "2410" and ep == "3" else r["area"]),
            html.P(title(ep, scene), className=MUTED),
            dcc.Graph(
                id="xs-room-map",
                responsive=True,
                style={"height": "clamp(245px, 27vw, 340px)", "display": "block" if r["loops"] else "none"},
                config={"displayModeBar": False, "scrollZoom": False, "doubleClick": "reset"},
            ),
            html.P("Tap a numbered pin to check it off.", className=MUTED)
            if field_ids(GAMES[ep], scene) and r["pins"]
            else None,
            *[html.P(n, className=MUTED) for n in notes],
            route_list(ep, scene),
        ],
        className="xs3-finder-map-panel",
    )


def item_view(ep, item):
    g = GAMES[ep]
    counts = Counter(n for n, _, _ in g["items"].values())
    options = []
    seen = Counter()
    for k, (n, cat, _) in sorted(g["items"].items(), key=lambda t: t[1][0].casefold()):
        label = n if counts[n] == 1 else f"{n} · {cat}"
        seen[label] += 1
        options.append(dict(value=k, label=label if seen[label] == 1 else f"{label} ({seen[label]})"))
    return [
        html.Div(
            [
                dmc.Select(
                    id="xs3-finder-item",
                    label="Item",
                    value=item,
                    searchable=True,
                    clearable=True,
                    data=options,
                    nothingFoundMessage="No matching item",
                ),
                dmc.Select(
                    id="xs3-finder-method",
                    label="Acquisition method",
                    placeholder="All methods",
                    clearable=True,
                    data=FILTERS,
                ),
            ],
            className="xs3-finder-controls",
        ),
        html.Div(
            [
                html.Section(id="xs3-finder-results", **{"aria-live": "polite"}),
                html.Section(
                    [
                        html.H2(id="xs-map-name"),
                        dcc.Graph(
                            id="xs3-finder-map",
                            responsive=True,
                            style={"height": "clamp(245px, 27vw, 340px)"},
                            config={"displayModeBar": False, "scrollZoom": False, "doubleClick": "reset"},
                        ),
                        html.Div(id="xs-map-note"),
                    ],
                    id="xs3-finder-map-panel",
                    hidden=True,
                    className="xs3-finder-map-panel",
                ),
            ],
            className="xs3-finder-content",
        ),
    ]


@callback(
    Output("xs3-finder-results", "children"),
    Output("xs3-finder-map", "figure"),
    Output("xs-map-name", "children"),
    Output("xs-map-note", "children"),
    Output("xs3-finder-map-panel", "hidden"),
    Input("xs3-finder-item", "value"),
    Input("xs3-finder-method", "value"),
    State("xs-episode", "data"),
)
def find_item_sources(item, method, ep):
    g = GAMES[ep]
    if item not in g["items"]:
        return html.P("Choose an item to see where to get it."), {}, None, None, True
    name, cat, _ = g["items"][item]
    result = [
        html.H2(name),
        html.P([cat, " · ", link("Link to this item", ep, "item", item=item)], className=MUTED),
    ]
    result.append(
        html.Section(
            [html.H3("Item details"), fact_list(item_facts(ep, item))],
            className="xs-reference-detail",
        )
    )
    if g["debt"].get(item):
        result.append(html.P(f"K2 debt repayment value · {g['debt'][item]:,}"))
    groups = defaultdict(list)
    scene = None
    mapped = False
    unlocated_stock = []
    for uid in g["by_item"].get(item, []):
        row = g["sources"][uid]
        s = row.get("scene")
        category = group(row)
        if method == "Steals" and ep == "2" and row.get("enemy"):
            category = "Steals"
        if method and method != category:
            continue
        if s and g["rooms"][s]["loops"] and not mapped:
            pinned = any(key == uid and point for _, key, point in g["rooms"][s]["pins"])
            if not scene or pinned:
                scene, mapped = s, pinned
        if not s and row.get("stock"):
            unlocated_stock.append(row)
            continue
        place = g["rooms"][s]["area"] if s else row.get("enemy", "Location unverified")
        when = row.get("chapter")
        availability = g["chapters"][when - 1] + " · " if when else ""
        availability += (
            ("Timing unverified" if not when else "Visit guide · check story conditions")
            if not row.get("enemy")
            else row["method"] + " · base table"
        )
        nearby = [s for s in g["encounters"].get(row.get("enemy"), []) if s in g["by_room"]]
        groups[category].append(
            html.Li(
                [
                    html.Div(
                        [
                            html.Strong(place),
                            direction(ep, uid),
                            link("Enemy loot and locations →", ep, "enemy", enemy=row["enemy"])
                            if row.get("enemy")
                            else None,
                            link(title(ep, s) + " →", ep, "area", room=s) if s else None,
                            html.Small(availability, className=MUTED),
                            html.Details(
                                [
                                    html.Summary("Possible encounters"),
                                    html.Ul(
                                        [html.Li(link(location(ep, t), ep, "area", room=t)) for t in nearby]
                                    ),
                                ]
                            )
                            if nearby
                            else None,
                        ],
                        className="xs3-finder-source-text",
                    ),
                    html.Span(value(ep, row), className="xs3-finder-source-value"),
                ]
            )
        )
    if unlocated_stock:
        groups["Shops"].append(
            html.Li(
                [
                    html.Div(
                        [
                            html.Strong("Shop location unknown"),
                            html.Small("Vendor and opening time are unverified.", className=MUTED),
                        ],
                        className="xs3-finder-source-text",
                    ),
                    html.Span(value(ep, unlocated_stock[0]), className="xs3-finder-source-value"),
                ]
            )
        )
    result.extend(
        html.Section([html.H3(label), html.Ul(groups[label])], className="xs3-finder-source-card")
        for label in FILTERS
        if groups[label]
    )
    if not any(groups.values()):
        result.append(html.P("No acquisition records match your selection."))
    if scene is None:
        return result, {}, None, None, True
    if mapped:
        note = "Select a numbered pin to look up its item. Positions are script estimates."
    else:
        note = "This room is referenced. The exact interaction point is unverified."
    return (
        result,
        figure(ep, scene, item),
        location(ep, scene),
        [
            html.P(note, className=MUTED),
            route_list(ep, scene),
            link("Open room checklist →", ep, "area", room=scene),
        ],
        False,
    )


def clicked(data):
    if data and data.get("points"):
        custom = data["points"][0].get("customdata")
        if custom:
            return custom[0]
    raise PreventUpdate


@callback(
    Output("xs3-finder-item", "value"),
    Output("xs3-finder-method", "value"),
    Input("xs3-finder-map", "clickData"),
    State("xs-episode", "data"),
    prevent_initial_call=True,
)
def select_map_item(data, ep):
    uid = clicked(data)
    if uid in GAMES[ep]["sources"]:
        return GAMES[ep]["sources"][uid]["item"], None
    raise PreventUpdate


def stock_list(ep, keys):
    g = GAMES[ep]
    stock = defaultdict(list)
    for uid in keys:
        row = g["sources"][uid]
        if row.get("stock"):
            stock[row["stock"]].append(uid)
    result = []
    early = {g["sources"][k]["item"] for k in stock.get("5", [])}
    for goods in stock.values():
        first = g["sources"][goods[0]]
        when = first.get("chapter")
        label = g["chapters"][when - 1] if when else "Timing unverified"
        if ep == "3" and first["scene"] == "2410":
            label = "Chapter 4 · First visit" if first["stock"] == "5" else "Later visit · Changed inventory"

        def line(k):
            row = g["sources"][k]
            item = row["item"]
            note = (
                "New · "
                if ep == "3" and first["scene"] == "2410" and first["stock"] == "22" and item not in early
                else ""
            )
            return html.Li([link(note + g["items"][item][0], ep, "item", item=item), value(ep, row)])

        result.append(
            html.Details(
                [
                    html.Summary(f"Shop stock · {label} · {len(goods)} items"),
                    html.Ul([line(k) for k in goods]),
                ],
                className="xs-stock xs3-finder-source-card",
            )
        )
    return result


def encounters(ep, scene):
    g = GAMES[ep]
    names = g["rooms"][scene]["encounters"]
    if not names:
        return None
    lines = []
    for name in names:
        rewards = []
        for r in g["sources"].values():
            if r.get("enemy") == name:
                label = f"{r['method']} · {g['items'][r['item']][0]} {value(ep, r)}"
                rewards.append(html.Li(link(label, ep, "item", item=r["item"])))
        lines.append(html.Section([link(name, ep, "enemy", enemy=name), html.Ul(rewards)]))
    return html.Details(
        [
            html.Summary("Possible encounters and loot"),
            html.P(
                "These enemy models appear in the script. The battle formation and timing can vary.",
                className=MUTED,
            ),
            *lines,
        ],
        className="xs-stock xs3-finder-source-card",
    )


def area_view(ep, scene):
    g = GAMES[ep]
    choices = [
        dict(value=s, label=location(ep, s))
        for s in sorted(g["by_room"], key=lambda s: (g["rooms"][s]["area"], s))
    ]
    keys = field_ids(g, scene)
    opts = []
    for n, k in enumerate(keys, 1):
        row = g["sources"][k]
        name = g["items"][row["item"]][0]
        opts.append(
            dict(
                value=k,
                label=html.Span([html.Strong(f"{n}. {name} {value(ep, row)}"), html.Small(direction(ep, k))]),
            )
        )
    return [
        dmc.Select(
            id="xs-room",
            label="Area and room",
            data=choices,
            searchable=True,
            value=scene,
            allowDeselect=False,
            nothingFoundMessage="No matching room",
        ),
        html.Div(
            [
                html.Section(
                    [
                        html.H2("Before you leave"),
                        html.P(id="xs-progress", className=MUTED),
                        html.Div(
                            dcc.Checklist(
                                id="xs-check",
                                options=opts,
                                value=[],
                                persistence=ep + "-" + scene,
                                persistence_type="local",
                                className="xs-list",
                            ),
                            key=ep + scene,
                        ),
                        html.Details(
                            [
                                html.Summary("Item links"),
                                html.Ul(
                                    [
                                        html.Li(
                                            link(
                                                g["items"][g["sources"][k]["item"]][0],
                                                ep,
                                                "item",
                                                item=g["sources"][k]["item"],
                                            )
                                        )
                                        for k in keys
                                    ]
                                ),
                            ]
                        )
                        if keys
                        else html.P("No confirmed pickups indexed for this room."),
                        *stock_list(ep, g["by_room"][scene]),
                        encounters(ep, scene),
                    ]
                ),
                panel(ep, scene),
            ],
            className="xs3-finder-content",
        ),
    ]


@callback(
    Output("xs-check", "value"),
    Input("xs-room-map", "clickData"),
    State("xs-check", "value"),
    State("xs-room", "value"),
    State("xs-episode", "data"),
    prevent_initial_call=True,
)
def toggle_pin(data, done, s, ep):
    uid = clicked(data)
    if uid not in field_ids(GAMES[ep], s):
        raise PreventUpdate
    return [k for k in done if k != uid] if uid in done else done + [uid]


@callback(
    Output("xs-room-map", "figure"),
    Output("xs-progress", "children"),
    Input("xs-check", "value"),
    State("xs-room", "value"),
    State("xs-episode", "data"),
)
def draw_room(done, s, ep):
    available = field_ids(GAMES[ep], s)
    progress = (
        f"{len(set(done).intersection(available))} of {len(available)} checked · Saved on this device"
        if available
        else ""
    )
    return figure(ep, s, done=done), progress


def chapter_view(ep, step):
    return [
        html.Div(
            [
                dmc.Select(
                    id="xs-chapter",
                    label="Chapter" if ep == "3" else "Story area",
                    value=str(step),
                    allowDeselect=False,
                    data=[dict(value=str(n), label=name) for n, name in enumerate(GAMES[ep]["chapters"], 1)],
                ),
                dmc.Switch(
                    id="xs-spoilers", label="Show later locations and uncertain timing", checked=False
                ),
            ],
            className="xs3-finder-controls xs-story",
        ),
        html.Section(id="xs-chapter-list"),
    ]


@callback(
    Output("xs-chapter-list", "children"),
    Input("xs-chapter", "value"),
    Input("xs-spoilers", "checked"),
    State("xs-episode", "data"),
)
def chapter_list(step, spoilers, ep):
    g = GAMES[ep]
    chapters = g["chapters"]
    step = int(step)
    out = [
        html.H2(chapters[step - 1]),
        html.P(
            "Check these rooms as you go. Scripts also cover return visits, so some pickups may require more progress.",
            className=MUTED,
        ),
    ]
    if ep == "3" and step == 4:
        out.append(
            html.P(
                "Forest route · Start at the shop clearing. Follow the path east, check the ledges and save before leaving the waterfalls. Keep the branch supporting the chest intact."
            )
        )
    found = False
    extra = defaultdict(set)
    for s, keys in sorted(g["by_room"].items()):
        matches = []
        for uid in keys:
            row = g["sources"][uid]
            when = row.get("chapter")
            if when == step:
                matches.append(uid)
            elif spoilers and (not when or when > step):
                extra[when].add(s)
        if not matches:
            continue
        found = True
        pickups = []
        for k in matches:
            row = g["sources"][k]
            if "stock" in row:
                continue
            pickups.append(
                html.Li(
                    [
                        html.Div(
                            [
                                link(g["items"][row["item"]][0], ep, "item", item=row["item"]),
                                html.Small(direction(ep, k)),
                            ],
                            className="xs3-finder-source-text",
                        ),
                        value(ep, row),
                    ]
                )
            )
        out.append(
            html.Section(
                [
                    html.H3(link(location(ep, s), ep, "area", room=s)),
                    html.Ul(pickups),
                    *stock_list(ep, matches),
                ],
                className="xs3-finder-source-card",
            )
        )
    if not found:
        out.append(html.P("No verified visit records yet. Try a different chapter or show uncertain timing."))
    if spoilers:
        out.append(html.H2("Later visits and uncertain timing"))
        for n in sorted(extra, key=lambda k: k or 999):
            out.append(
                html.Details(
                    [
                        html.Summary(chapters[n - 1] if n else "Timing unverified"),
                        html.Ul(
                            [html.Li(link(location(ep, s), ep, "area", room=s)) for s in sorted(extra[n])]
                        ),
                    ]
                )
            )
    return out


def fact_list(facts):
    return html.Dl(
        [
            html.Div([html.Dt(label), html.Dd(dcc.Link(value, href=href) if href else value)])
            for label, value, href in facts
        ],
        className="xs-fact-grid",
    )


def reference_entry(ep, view, target, label, detail, href, key=None):
    preview = []
    if key and view == "character" and key in GAMES[ep]["abilities"]:
        ability = GAMES[ep]["abilities"][key]
        preview = [ability["note"], *(f"{label} · {value}" for label, value, _ in ability_facts(ep, key))]
    elif key and view == "enemy":
        preview = [f"{label} · {value}" for label, value, _ in item_facts(ep, key) if label != "Category"]

    content = [dcc.Link(label, href=href, id=target) if href else html.Strong(label)]
    preview = [line for line in preview if line][:4]
    if href and preview:
        content.append(
            dbc.Tooltip(
                [html.Div(line) for line in preview],
                target=target,
                trigger="hover focus",
                className="xenosaga-item-tooltip",
            )
        )
    if detail:
        content.append(html.Small(detail, className=MUTED))
    return html.Li(content, className="xs3-finder-source-text")


def reference_view(ep, view, params):
    if view == "ability":
        return [comparison_grid(ep, view, ability_key(ep, params.get("ability")))]
    if view == "enemy" and (params.get("loot") or not params.get("enemy")):
        return [comparison_grid(ep, view, params.get("loot"))]
    key, name, note, sections = reference_sections(ep, view, params)
    return [
        dcc.Store(id="xs-reference-view", data=view),
        dmc.Select(
            id="xs-reference",
            label={"character": "Character", "ability": "Ability", "enemy": "Enemy"}[view],
            data=[{"value": key, "label": label} for key, label in reference_options(ep, view).items()],
            value=key,
            searchable=True,
            allowDeselect=False,
        ),
        html.H2(name),
        html.P(note) if note and view == "ability" else html.P(note, className=MUTED) if note else None,
        *[
            html.Section(
                [
                    html.H3(title),
                    fact_list(entries)
                    if view == "ability" and section_index == 0
                    else html.Ul(
                        [
                            reference_entry(ep, view, f"xs-preview-{section_index}-{index}", *entry)
                            for index, entry in enumerate(entries)
                        ]
                    ),
                ],
                className="xs3-finder-source-card",
            )
            for section_index, (title, entries) in enumerate(sections)
        ],
    ]


@callback(
    Output("xs-location", "href"),
    Input("xs-room", "value", allow_optional=True),
    Input("xs-chapter", "value", allow_optional=True),
    Input("xs-reference", "value", allow_optional=True),
    State("xs-reference-view", "data", allow_optional=True),
    State("xs-episode", "data"),
    prevent_initial_call=True,
)
def change_view(room, chapter, reference, view, ep):
    if reference and view in REFERENCE_VIEWS:
        return url(ep, view, **{view: reference})
    if room:
        return url(ep, "area", room=room)
    if chapter:
        return url(ep, "chapter", chapter=chapter)
    raise PreventUpdate


def layout(**params):
    ep, view, item, room, step = state(**params)
    if view == "enemy":
        from games.xenosaga.enemy_database import layout as database_layout

        return database_layout(**params)
    if view in REFERENCE_VIEWS:
        content = reference_view(ep, view, params)
    else:
        content = {"item": item_view, "area": area_view, "chapter": chapter_view}[view](
            ep, {"item": item, "area": room, "chapter": step}[view]
        )
    return dmc.Stack(
        [
            dcc.Location(id="xs-location", refresh="callback-nav"),
            dcc.Store(id="xs-episode", data=ep),
            html.Header(
                [
                    html.H1(f"Xenosaga {VIEW_NAMES[view]}"),
                    html.Div(
                        [
                            html.Nav(
                                [
                                    html.Span(
                                        "Episode " + "I" * int(i),
                                        className="active",
                                        **{"aria-current": "page"},
                                    )
                                    if i == ep
                                    else dcc.Link("Episode " + "I" * int(i), href=url(i, view))
                                    for i in "123"
                                ],
                                className="xs-tabs",
                                **{"aria-label": "Episodes"},
                            ),
                            browse_menu(ep, view),
                        ],
                        className="xs-guide-toolbar",
                    ),
                ],
                className="xs3-finder-header",
            ),
            *content,
            html.Details(
                [
                    html.Summary("Coverage and sources"),
                    html.P(
                        f"This episode has {len(GAMES[ep]['items'])} named items and {len(GAMES[ep]['by_room'])} rooms in the guide. Room numbers are guide labels. Only the forest entrances were checked in a running game."
                    ),
                    html.P(
                        "Project Zohar 0.2.1 · North American discs. Episode III Disc 2 is modified. Public maps use Disc 1. Battle rates are base slot values. Script references do not guarantee availability. Area names and story visits are editorial groupings. Episode I and II use story areas in place of numbered chapters."
                    ),
                    html.P(
                        "Some rooms lack positions or a known name. Projections may overlap at different heights. Quest rewards, alternate stock and return visits are incomplete."
                    ),
                    html.A("Project Zohar", href="https://github.com/OpokXeno/project-zohar"),
                    " · ",
                    html.A(
                        "Chapter 4 walkthrough",
                        href="https://xenosaga.fandom.com/wiki/Xenosaga_Walkthrough/Episode_III/Page_4",
                    ),
                    " · ",
                    html.A(
                        "Woglinde walkthrough",
                        href="https://guides.flactem.com/xenosaga-episode-i/walkthrough/woglinde/",
                    ),
                ]
            ),
        ],
        className="xs3-finder xs-abilities" if view == "ability" else "xs3-finder",
    )


def guide_layout(view, /, **params):
    return layout(**(params | {"view": view}))


DESCRIPTIONS = {
    "item": "Find items across the Xenosaga trilogy with shop prices, drops, steals and field pickups.",
    "area": "Browse Xenosaga room maps with pickups, exits and encounters.",
    "chapter": "Follow Xenosaga chapter checklists for pickups, shops and rewards.",
    "character": "Browse character stats, progression and starting equipment across the Xenosaga trilogy.",
    "ability": "Compare abilities, costs, power, targets and effects across Xenosaga Episodes I, II and III.",
    "enemy": "Compare enemy drops, steals, base chances and encounter locations across the Xenosaga trilogy.",
}

for view, path in VIEW_PATHS.items():
    name = VIEW_NAMES[view]
    register_page(
        f"{__name__}.{view}",
        path=path,
        name=name,
        title=f"Xenosaga {name} | Ludex",
        description=DESCRIPTIONS[view],
        layout=partial(guide_layout, view),
    )
