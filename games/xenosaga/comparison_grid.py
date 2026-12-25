"""Dash layouts for the episode-scoped comparison indexes."""

import os

import dash_ag_grid as dag
import dash_bootstrap_components as dbc
from dash import Input, Output, Patch, State, callback, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate
from flask import has_request_context, request

from games.xenosaga.comparison import COMPARISON_VIEWS, comparison_index, comparison_rows
from games.xenosaga.guide import GAMES, item_facts, reference_sections, url

SET_LICENSE = os.getenv("AGGRID_ENTERPRISE")
SET_FILTER = "agSetColumnFilter"
LINK = "XenosagaReferenceLink"
NUMERIC = "agNumberColumnFilter"
GRID_THEME = {
    "function": (
        "themeQuartz.withParams({"
        "accentColor: 'var(--mantine-primary-color-filled)', "
        "backgroundColor: 'var(--mantine-color-body)', "
        "foregroundColor: 'var(--mantine-color-text)', "
        "headerFontWeight: 600})"
    )
}


def comparison_grid(ep, view, selected=None, enemy=None):
    rows = comparison_rows(ep, view)
    row = comparison_index(ep, view).get(selected)
    title, body = row_preview(ep, view, row) if row else ("", [])
    action = {
        "colId": "details",
        "headerName": "",
        "cellRenderer": "XenosagaPreviewButton",
        "width": 86,
        "minWidth": 86,
        "maxWidth": 86,
        "sortable": False,
        "resizable": False,
        "filter": False,
        "floatingFilter": False,
    }
    if view == "ability":
        costs = [
            {"field": field, "headerName": label, "filter": NUMERIC, "type": "numericColumn"}
            for field, label in (
                ("ep", "EP"),
                ("boost", "Boost Stock"),
                ("stock", "Stock"),
                ("energy", "E.S. Energy"),
            )
            if field == "ep" or any(row[field] is not None for row in rows)
        ]
        columns = [
            {
                "field": "name",
                "headerName": "Ability",
                "cellRenderer": "XenosagaPreviewButton",
                "flex": 1.5,
                "minWidth": 165,
            },
            {"field": "kind", "headerName": "Type", "filter": SET_FILTER},
            {"headerName": "Cost", "children": costs},
            {
                "headerName": "Battle",
                "children": [
                    {"field": "power", "filter": NUMERIC},
                    {"field": "element", "filter": SET_FILTER},
                    {"field": "targets", "flex": 1.5, "minWidth": 150},
                ],
            },
            {"field": "effect", "flex": 3, "minWidth": 230},
        ]
        note = (
            "Power ratings use each episode’s own scale. A blank means no cost is listed for that resource."
        )
        heading = "Compare abilities"
    else:
        columns = [
            action,
            {"field": "name", "headerName": "Item", "cellRenderer": LINK, "flex": 2, "minWidth": 155},
            {"field": "enemy", "cellRenderer": LINK, "minWidth": 165},
            {
                "headerName": "Acquisition",
                "children": [
                    {"field": "method", "filter": SET_FILTER},
                    {
                        "field": "rate",
                        "headerName": "Base chance",
                        "filter": NUMERIC,
                        "valueFormatter": {"function": "params.value == null ? '' : params.value + '%'"},
                    },
                ],
            },
            {
                "headerName": "Possible encounters",
                "children": [
                    {"field": "area", "minWidth": 170},
                    {"field": "room", "headerName": "Room", "cellRenderer": LINK, "minWidth": 150},
                ],
            },
        ]
        note = "Rates are base chances. A blank rate or location is unverified."
        heading = "Compare enemy loot"
    return html.Section(
        [
            html.H2(heading),
            html.P(note, className="xs3-finder-muted"),
            dcc.Store(id="xs-comparison-context", data=[ep, view]),
            html.Label("Search all columns", htmlFor="xs-grid-search"),
            dcc.Input(id="xs-grid-search", type="search", className="form-control mb-3", debounce=False),
            dag.AgGrid(
                id="xs-reference-grid",
                rowData=rows,
                filterModel={"enemy": {"filterType": "text", "type": "equals", "filter": enemy}} if enemy else {},
                columnDefs=columns,
                getRowId="params.data.id",
                defaultColDef={
                    "sortable": True,
                    "resizable": True,
                    "filter": "agTextColumnFilter",
                    "floatingFilter": True,
                    "minWidth": 112,
                    "flex": 1,
                    **(
                        {"wrapText": True, "autoHeight": True, "wrapHeaderText": True, "autoHeaderHeight": True}
                        if view == "ability"
                        else {}
                    ),
                },
                enableEnterpriseModules=True,
                licenseKey=SET_LICENSE,
                dashGridOptions={
                    "theme": GRID_THEME,
                    "pagination": True,
                    "paginationPageSize": 25,
                    "paginationPageSizeSelector": False,
                    "animateRows": False,
                    "suppressNoRowsOverlay": False,
                    "localeText": {"noMatchingRows": "No records match your filters."},
                },
                style={"height": "min(65vh, 640px)", "minHeight": "330px", "width": "100%"},
            ),
            dbc.Modal(
                [
                    dbc.ModalHeader(
                        html.H4(title, id="xs-comparison-title", className="modal-title"), close_button=False
                    ),
                    dbc.ModalBody(body, id="xs-comparison-body"),
                    dbc.ModalFooter(dbc.Button("Close", id="xs-comparison-close", color="secondary")),
                ],
                id="xs-comparison-modal",
                is_open=row is not None,
                scrollable=True,
                centered=True,
                class_name="xenosaga-enemy-dialog",
                labelledby="xs-comparison-title",
            ),
        ]
    )


@callback(Output("xs-reference-grid", "dashGridOptions"), Input("xs-grid-search", "value"))
def filter_comparison(query):
    options = Patch()
    options["quickFilterText"] = query or ""
    return options


def preview_facts(entries):
    return html.Dl(
        [
            html.Div([html.Dt(label), html.Dd(dcc.Link(value, href=href) if href else value)])
            for label, value, href in entries
        ],
        className="xs-fact-grid",
    )


@callback(
    Output("xs-comparison-modal", "is_open"),
    Output("xs-comparison-title", "children"),
    Output("xs-comparison-body", "children"),
    Input("xs-reference-grid", "cellClicked"),
    Input("xs-reference-grid", "cellRendererData"),
    Input("xs-comparison-close", "n_clicks"),
    State("xs-comparison-context", "data"),
    prevent_initial_call=True,
)
def preview_comparison(cell, button, close, context):
    if ctx.triggered_id == "xs-comparison-close":
        return False, no_update, no_update
    if not context:
        raise PreventUpdate
    ep, view = context
    if ep not in GAMES or view not in COMPARISON_VIEWS:
        raise PreventUpdate
    if "xs-reference-grid.cellRendererData" in ctx.triggered_prop_ids:
        data = button
    else:
        data = cell if view == "ability" else None
    if not data:
        raise PreventUpdate
    row = comparison_index(ep, view).get(str(data.get("rowId")))
    if row is None:
        raise PreventUpdate

    title, body = row_preview(ep, view, row)
    return True, title, body


def row_preview(ep, view, row):
    if view == "ability":
        _, _, note, sections = reference_sections(ep, view, {"ability": row["id"]})
        contents = [
            html.P(note) if note else None,
            preview_facts(sections[0][1]),
            *[
                html.Section(
                    [
                        html.H5(title),
                        html.Ul([html.Li(dcc.Link(name, href=href)) for name, _, href in entries]),
                    ]
                )
                for title, entries in sections[1:]
            ],
        ]
    else:
        rate = row["rate"]
        encounter = row["room"] or "Location unverified"
        contents = [
            preview_facts(
                [
                    ("Enemy", row["enemy"], row["enemy_url"]),
                    ("Method", row["method"], None),
                    ("Base chance", f"{rate:g}%" if rate is not None else "Unverified", None),
                    ("Possible encounter", encounter, row["room_url"]),
                ]
            ),
            html.H5("Item details"),
            preview_facts(item_facts(ep, row["item_id"])),
            dcc.Link("Open item page", href=row["name_url"]),
        ]
    query_key = "ability" if view == "ability" else "loot"
    href = url(ep, view, **{query_key: row["id"]})
    origin = request.host_url.rstrip("/") if has_request_context() else ""
    contents.append(
        html.Div(
            [
                html.A("Link to this row", href=href),
                dcc.Clipboard(content=origin + href, title="Copy row link"),
            ],
            className="d-flex align-items-center gap-2 mt-3",
        )
    )
    return row["name"], contents
