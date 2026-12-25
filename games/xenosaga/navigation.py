"""Shared navigation between Xenosaga pages."""

from dash import dcc, html

from games.xenosaga.guide import VIEW_NAMES, url


def browse_menu(episode, current):
    label = "Browse Xenosaga"
    destinations = [(name, url(episode, view)) for view, name in VIEW_NAMES.items() if view != current and view != "enemy"]
    if current != "database":
        destinations.append(("Enemy Database", f"/xenosaga?episode={episode}"))
    links = [
        dcc.Link(name, href=href)
        for name, href in sorted(destinations, key=lambda entry: entry[0].casefold())
    ]
    return html.Details(
        [html.Summary(label), html.Nav(links, **{"aria-label": label})],
        key=f"{episode}-{current}",
        className="xs-tool-picker",
    )
