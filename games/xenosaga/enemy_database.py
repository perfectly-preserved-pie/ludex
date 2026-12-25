from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import dash_ag_grid as dag
import dash_bootstrap_components as dbc
from assets.xenosaga.load_sqlite_database import load_sqlite_database
from dash import Input, Output, callback, callback_context, dcc, html, no_update, register_page
from dash.exceptions import PreventUpdate
from dash_iconify import DashIconify
from games.xenosaga.guide import GAMES, reference_options, url
from games.xenosaga.comparison import comparison_index
from games.xenosaga.comparison_grid import comparison_grid
from games.xenosaga.helpers import (
    ALL_DROP_EFFECT_FIELDS,
    apply_element_style,
    build_episode1_item_detail,
    build_column_defs,
    enrich_episode_drop_columns,
    format_value,
    load_episode_rows,
    normalize_grid_frame,
    style_episode_drop_columns,
)
from games.xenosaga.navigation import browse_menu
from games.xenosaga.seo import (
    XENOSAGA_DESCRIPTION,
    XENOSAGA_LICENSE_PATH,
    XENOSAGA_SOCIAL_IMAGE_URL,
    XENOSAGA_TITLE,
)
from helpers.ag_grid import AUTO_SIZE_COLUMNS, default_dash_grid_options, default_grid_column_config, index_grid_rows

EPISODE_TABS = {
    "ep1": {"label": "Episode I", "table": "episode1"},
    "ep2": {"label": "Episode II", "table": "episode2"},
    "ep3": {"label": "Episode III", "table": "episode3"},
}


# Dark theme for ag-grid
# https://www.dash-mantine-components.com/dash-ag-grid#dash-ag-grid-%E2%89%A5-v33
ag_grid_theme = {
    "function": (
        "themeQuartz.withParams({"
        "accentColor: 'var(--mantine-primary-color-filled)', "
        "backgroundColor: 'var(--mantine-color-body)', "
        "foregroundColor: 'var(--mantine-color-text)', "
        "fontFamily: 'var(--mantine-font-family)', "
        "headerFontWeight: 600"
        "})"
    )
}
with load_sqlite_database() as conn:
    episode_frames = {tab_id: load_episode_rows(conn, cfg["table"]) for tab_id, cfg in EPISODE_TABS.items()}


episode_payloads = {}
for tab_id, frame in episode_frames.items():
    display_frame = enrich_episode_drop_columns(frame, tab_id)
    column_defs = style_episode_drop_columns(build_column_defs(frame), tab_id)

    safe_frame = normalize_grid_frame(display_frame)
    episode_payloads[tab_id] = {
        "rowData": safe_frame.to_dict("records"),
        "columnDefs": column_defs,
    }

rows_by_id = index_grid_rows(episode_payloads)

title_card = dbc.Card(
    [
        html.H1("Xenosaga Enemy Database", className="card-title"),
        html.I("Mystic powers, grant me a miracle! ✨", style={"margin-bottom": "10px"}),
        html.P(
            "Browse 325 enemies from Xenosaga Episodes I, II, and III, with HP, "
            "experience, weaknesses, resistances, item drops, stealable items, "
            "and other battle statistics.",
            style={"margin-bottom": "0px"},
        ),
        html.P(
            "Select a stats row for battle details, or search Loot & Locations by item or enemy.",
            style={"margin-bottom": "0px"},
        ),
        html.Div(
            [
                html.Span(
                    [
                        DashIconify(icon="octicon:mark-github-16"),
                        html.A(
                            "GitHub",
                            href="https://github.com/perfectly-preserved-pie/ludex/tree/main/games/xenosaga",
                            target="_blank",
                        ),
                    ],
                    style={
                        "display": "inline-flex",
                        "alignItems": "center",
                        "gap": "5px",
                    },
                ),
                html.Span(
                    [
                        DashIconify(icon="streamline-color:send-email"),
                        html.A(
                            "hey@automateordie.dev",
                            href="mailto:hey@automateordie.dev",
                            target="_blank",
                        ),
                    ],
                    style={
                        "display": "inline-flex",
                        "alignItems": "center",
                        "gap": "5px",
                    },
                ),
            ],
            style={
                "display": "flex",
                "alignItems": "center",
                "columnGap": "15px",
                "rowGap": "8px",
                "flexWrap": "wrap",
            },
        ),
    ],
    body=True,
)


def stats_grid(tab, enemy):
    return dag.AgGrid(
        id="xenosaga-grid",
        getRowId="params.data._row_id",
        rowData=episode_payloads[tab]["rowData"],
        columnDefs=episode_payloads[tab]["columnDefs"],
        filterModel={"Name": {"filterType": "text", "type": "equals", "filter": enemy}} if enemy else {},
        enableEnterpriseModules=True,
        **default_grid_column_config(),
        style={"width": "100%", "height": "calc(100vh - 330px)"},
        dashGridOptions=default_dash_grid_options(
            theme=ag_grid_theme,
            # Dash's columnSize callback can run before the grid finishes its first
            # render. Let AG Grid size the initial episode when its first rows land.
            autoSizeStrategy={"type": "fitCellContents"},
            tooltipShowDelay=150,
        ),
    )


modal = dbc.Modal(
    [
        dbc.ModalHeader(id="xenosaga-modal-header"),
        dbc.ModalBody(id="xenosaga-modal-content"),
        dbc.ModalFooter(
            dbc.Button("Close", id="xenosaga-close", className="ml-auto", n_clicks=0)
        ),
    ],
    id="xenosaga-modal",
    class_name="xenosaga-enemy-dialog",
    backdrop_class_name="xenosaga-enemy-backdrop",
    is_open=False,
    scrollable=True,
)


def stats_url(ep, enemy=None):
    params = {"episode": ep}
    if enemy:
        params["enemy"] = enemy
    return "/xenosaga?" + urlencode(params)


def view_links(ep, loot, enemy=None):
    return html.Nav(
        [
            html.Span(label, className="active", **{"aria-current": "page"})
            if active else dcc.Link(label, href=href)
            for label, active, href in (
                ("Stats", not loot, stats_url(ep, enemy)),
                ("Loot & Locations", loot, url(ep, "enemy", enemy=enemy) if enemy else url(ep, "enemy")),
            )
        ],
        className="xs-tabs",
        **{"aria-label": "Enemy database views"},
    )


def layout(episode="1", enemy=None, loot=None, **params):
    ep = episode if episode in GAMES else "1"
    tab = "ep" + ep
    show_loot = params.get("view") == "enemy" or bool(loot)
    selected = comparison_index(ep, "enemy").get(loot)
    if selected:
        enemy = selected["enemy"]
    if show_loot:
        from games.xenosaga.item_finder import reference_view

        content = [
            dcc.Location(id="xs-location", refresh="callback-nav"),
            dcc.Store(id="xs-episode", data=ep),
        ]
        if enemy in reference_options(ep, "enemy") and not selected:
            content.extend(reference_view(ep, "enemy", {"enemy": enemy}))
        elif enemy and not selected:
            content.extend([html.H2(enemy), html.P("No matching loot or encounter records. Clear the enemy filter to browse all rewards.")])
        content.append(comparison_grid(ep, "enemy", loot, enemy=enemy))
        episodes = html.Nav([
            html.Span(cfg["label"], className="active") if key == tab
            else dcc.Link(cfg["label"], href=url(key[-1], "enemy"))
            for key, cfg in EPISODE_TABS.items()
        ], className="xs-tabs", **{"aria-label": "Episodes"})
    else:
        episodes = dbc.Tabs(
            id="xenosaga-tabs", active_tab=tab,
            children=[dbc.Tab(label=cfg["label"], tab_id=key) for key, cfg in EPISODE_TABS.items()],
            className="mb-3",
        )
        content = [dcc.Store(id="xs-stats-selection", data=[ep, enemy]), stats_grid(tab, enemy), modal]
        if enemy and not any(row["Name"].strip().casefold() == enemy.casefold() for row in episode_payloads[tab]["rowData"]):
            content.insert(0, html.P(f"No exact stats match for {enemy}. Clear the Name filter to browse this episode."))
    return html.Div([
        title_card,
        episodes,
        html.Div([
            html.Div(view_links(ep, show_loot, enemy), id="xs-enemy-views"),
            html.Div(browse_menu(ep, "database"), id="xenosaga-browse"),
        ], className="xs-guide-toolbar my-3"),
        *content,
        html.P(html.A("Dataset license", href=XENOSAGA_LICENSE_PATH), className="mt-3"),
    ], className="xs3-finder" if show_loot else "")


@callback(
    Output("xenosaga-browse", "children"),
    Output("xs-enemy-views", "children"),
    Input("xenosaga-tabs", "active_tab"),
    Input("xenosaga-grid", "cellClicked"),
    Input("xs-stats-selection", "data"),
)
def update_browse_menu(active_tab, cell, initial):
    episode = active_tab[-1] if active_tab in EPISODE_TABS else "1"
    row = rows_by_id.get(str((cell or {}).get("rowId")), {})
    enemy = row.get("Name") if row.get("_row_id", "").startswith("ep" + episode + ":") else None
    if not cell and initial[0] == episode:
        enemy = initial[1]
    return browse_menu(episode, "database"), view_links(episode, False, enemy)


@callback(
    Output("xenosaga-grid", "rowData"),
    Output("xenosaga-grid", "columnDefs"),
    Output("xenosaga-grid", "columnSize"),
    Input("xenosaga-tabs", "active_tab"),
)
def update_grid_for_episode(active_tab: str) -> tuple[list[dict], list[dict], str]:
    """Swap the enemy grid payload when the selected episode changes.

    Args:
        active_tab: The id of the currently selected episode tab.

    Returns:
        A three-item tuple containing the row data, column definitions, and
        column auto-size command for the chosen episode, or the Episode I
        payload if the tab is unknown.
    """

    payload = episode_payloads.get(active_tab) or episode_payloads["ep1"]
    return payload["rowData"], payload["columnDefs"], AUTO_SIZE_COLUMNS


@callback(
    Output("xenosaga-modal", "is_open"),
    Output("xenosaga-modal-header", "children"),
    Output("xenosaga-modal-content", "children"),
    Input("xenosaga-grid", "cellClicked"),
    Input("xenosaga-close", "n_clicks"),
    prevent_initial_call=True,
)
def open_and_populate_modal(
    cell_clicked_data: dict[str, Any] | None,
    close_btn_clicks: int | None,
) -> tuple[bool, Any, Any]:
    """Open or close the enemy detail modal based on user interaction.

    Args:
        cell_clicked_data: The Dash AG Grid click payload for the selected
            enemy row.
        close_btn_clicks: The close button click count. It is only used as a
            callback trigger.

    Returns:
        A tuple of ``(is_open, header_children, body_children)`` for the modal.
    """

    ctx = callback_context
    if not ctx.triggered:
        raise PreventUpdate

    trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

    if trigger_id == "xenosaga-close":
        return False, no_update, no_update

    if trigger_id != "xenosaga-grid" or not cell_clicked_data:
        raise PreventUpdate

    selected_row = rows_by_id.get(str(cell_clicked_data.get("rowId")))

    if not selected_row:
        raise PreventUpdate

    enemy_name = selected_row.get("Name", "Enemy Details")
    hidden_fields = {"_row_id", *ALL_DROP_EFFECT_FIELDS.values()}
    details = {k: v for k, v in selected_row.items() if k != "Name" and k not in hidden_fields}

    content = []
    ep = selected_row["_row_id"].split(":", 1)[0][-1]
    enemy = next((name for name in reference_options(ep, "enemy")
                  if name.casefold() == enemy_name.strip().casefold()), None)
    if enemy:
        content.append(html.P(dcc.Link("Loot and encounter rooms", href=url(ep, "enemy", enemy=enemy))))
    for key, value in details.items():
        effect_field = ALL_DROP_EFFECT_FIELDS.get(key)
        if effect_field:
            content.append(build_episode1_item_detail(key, value, selected_row.get(effect_field)))
            continue

        if isinstance(value, str):
            spans = apply_element_style(value)
            content.append(html.Div([html.B(f"{key}: "), *spans], style={"margin-bottom": "10px"}))
        else:
            content.append(
                html.Div(
                    [html.B(f"{key}: "), html.Span(format_value(value))],
                    style={"margin-bottom": "10px"},
                )
            )

    return True, html.H4(enemy_name), html.Div(content, className="modal-content-wrapper")


register_page(
    __name__,
    path="/xenosaga",
    name="Enemy Database",
    title=XENOSAGA_TITLE,
    description=XENOSAGA_DESCRIPTION,
    image_url=XENOSAGA_SOCIAL_IMAGE_URL,
    layout=layout,
)
