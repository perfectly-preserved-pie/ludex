"""Shared navigation between Xenosaga pages."""

from dash import dcc, html

from games.xenosaga.guide import VIEW_NAMES, url


def browse_menu(episode, current):
    label = "Browse Xenosaga"
    links = [dcc.Link(name, href=url(episode, view)) for view, name in VIEW_NAMES.items() if view != current]
    if current != "database":
        links.insert(0, dcc.Link("Enemy Database", href="/xenosaga"))
    return html.Details(
        [html.Summary(label), html.Nav(links, **{"aria-label": label})],
        key=f"{episode}-{current}",
        className="xs-tool-picker",
    )
