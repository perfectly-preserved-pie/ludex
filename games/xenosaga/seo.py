from __future__ import annotations

import html
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from typing import Any

from games.xenosaga.guide import VIEW_PATHS
from helpers.seo import (
    SITE_ORIGIN,
    SOCIAL_IMAGE_URL,
    build_social_head_metadata,
    publisher_entity,
    serialize_json_ld,
    website_entity,
)

XENOSAGA_PATH = "/xenosaga"
XENOSAGA_URL = f"{SITE_ORIGIN}{XENOSAGA_PATH}"
XENOSAGA_LICENSE_PATH = f"{XENOSAGA_PATH}/license"
XENOSAGA_TITLE = "Xenosaga Enemy Database: Stats, Weaknesses & Drops | Ludex"
XENOSAGA_DESCRIPTION = (
    "Search all 325 enemies from Xenosaga Episodes I, II and III. Compare HP, "
    "weaknesses, resistances, EXP, drops, stealable items and boss stats."
)
XENOSAGA_SOCIAL_IMAGE_URL = SOCIAL_IMAGE_URL

DATABASE_PATH = Path(__file__).resolve().parents[2] / "assets" / "xenosaga" / "xenosaga.db"

EPISODES = (
    {
        "id": "episode-1",
        "label": "Xenosaga Episode I: Der Wille zur Macht",
        "table": "episode1",
        "source_label": "Episode I Enemies FAQ on GameFAQs",
        "source_url": (
            "https://gamefaqs.gamespot.com/ps2/519264-xenosaga-episode-i-"
            "der-wille-zur-macht/faqs/22927"
        ),
    },
    {
        "id": "episode-2",
        "label": "Xenosaga Episode II: Jenseits von Gut und Böse",
        "table": "episode2",
        "source_label": "Episode II Enemy FAQ on IGN",
        "source_url": (
            "https://www.ign.com/articles/2005/04/06/xenosaga-episode-ii-"
            "jenseits-von-gut-und-bose-enemy-faq-545281"
        ),
    },
    {
        "id": "episode-3",
        "label": "Xenosaga Episode III: Also sprach Zarathustra",
        "table": "episode3",
        "source_label": "Episode III Enemy FAQ on GameFAQs",
        "source_url": (
            "https://gamefaqs.gamespot.com/ps2/929933-xenosaga-episode-iii-"
            "also-sprach-zarathustra/faqs/45192"
        ),
    },
)


def _escape(value: Any) -> str:
    """Return a safe, readable HTML representation of a database value."""

    if value is None or value == "":
        return "&mdash;"
    return html.escape(str(value))


@lru_cache(maxsize=3)
def _episode_data(table_name: str) -> tuple[list[str], list[tuple]]:
    """Read the same ordered records for both the HTML and Markdown editions."""

    with closing(sqlite3.connect(f"{DATABASE_PATH.as_uri()}?mode=ro", uri=True)) as connection:
        columns = [
            row[1]
            for row in connection.execute(f'PRAGMA table_info("{table_name}")')
            if row[1] != "uuid"
        ]
        quoted_columns = ", ".join(f'"{column}"' for column in columns)
        rows = connection.execute(
            f'SELECT {quoted_columns} FROM "{table_name}" ORDER BY "Name"'
        ).fetchall()
    return columns, rows


def _render_episode_table(episode: dict[str, str]) -> tuple[str, int]:
    """Render one complete episode table as semantic, non-JavaScript HTML."""

    episode_id, episode_label = episode["id"], episode["label"]
    columns, rows = _episode_data(episode["table"])
    header_cells = "".join(
        f'<th scope="col">{html.escape(column)}</th>' for column in columns
    )
    body_rows: list[str] = []
    for row in rows:
        name_cell, *remaining_cells = row
        cells = [f'<th scope="row">{_escape(name_cell)}</th>']
        cells.extend(f"<td>{_escape(value)}</td>" for value in remaining_cells)
        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    table_html = (
        f'<section id="{episode_id}" class="mb-5">'
        f"<h2>{html.escape(episode_label)} enemies</h2>"
        '<div class="table-responsive">'
        '<table class="table table-sm table-striped table-hover align-middle">'
        f"<caption>{len(rows)} enemies and their game statistics.</caption>"
        f"<thead><tr>{header_cells}</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody>"
        "</table>"
        "</div>"
        "</section>"
    )
    return table_html, len(rows)


@lru_cache(maxsize=1)
def build_xenosaga_static_html() -> str:
    """Build the crawlable and no-JavaScript version of the database page."""

    episode_tables: list[str] = []
    episode_counts: list[tuple[str, str, int]] = []
    for episode in EPISODES:
        table_html, count = _render_episode_table(episode)
        episode_tables.append(table_html)
        episode_counts.append((episode["id"], episode["label"], count))

    total_enemies = sum(count for _, _, count in episode_counts)
    episode_links = "".join(
        f'<li><a href="#{episode_id}">{html.escape(label)}</a> '
        f"({count} records)</li>"
        for episode_id, label, count in episode_counts
    )
    source_links = "".join(
        f'<li><a href="{html.escape(episode["source_url"], quote=True)}">'
        f'{html.escape(episode["source_label"])}</a></li>'
        for episode in EPISODES
    )

    return (
        '<main id="xenosaga-static-content" class="container-fluid pb-5">'
        '<article aria-labelledby="xenosaga-page-heading">'
        '<header class="card card-body mb-3">'
        '<h1 id="xenosaga-page-heading" class="card-title">'
        "Xenosaga Enemy Database"
        "</h1>"
        '<p class="lead">A complete, mobile-friendly reference for enemies in '
        "Xenosaga Episodes I, II and III.</p>"
        f"<p>Browse {total_enemies} enemy records with HP, experience, weaknesses, "
        "resistances, item drops, stealable items, and other episode-specific "
        "battle statistics. The interactive version adds searching, sorting, and "
        "column filters when JavaScript is available.</p>"
        "<nav aria-label=\"Xenosaga episode index\"><h2>Choose an episode</h2>"
        f"<ul>{episode_links}</ul></nav>"
        '<p><a href="/">Ludex home</a> · <a href="/xenosaga.md">Markdown edition</a> · '
        f'<a href="{VIEW_PATHS["item"]}">Item Finder</a> · <a href="{VIEW_PATHS["ability"]}">Abilities</a> · '
        f'<a href="{XENOSAGA_LICENSE_PATH}">Dataset license</a></p>'
        "</header>"
        f"{''.join(episode_tables)}"
        '<section id="sources" class="card card-body">'
        "<h2>Sources and methodology</h2>"
        "<p>The database was compiled from community enemy guides and normalized "
        "into searchable tables. Episode I and III data were extracted and checked "
        "programmatically; Episode II data was transcribed manually. Item effect "
        "descriptions are supplemented from Xenoseries Wiki item lists.</p>"
        f"<ul>{source_links}</ul>"
        '<p><a href="https://github.com/perfectly-preserved-pie/ludex/tree/main/'
        'games/xenosaga">View the database code and documentation on GitHub</a> or '
        '<a href="mailto:hey@automateordie.dev">report a correction</a>.</p>'
        "</section>"
        "</article>"
        "</main>"
    )


def _markdown_cell(value: Any) -> str:
    if value is None or value == "":
        return "—"
    text = html.escape(" ".join(str(value).splitlines()), quote=False)
    return text.replace("\\", "\\\\").replace("|", r"\|")


@lru_cache(maxsize=1)
def build_xenosaga_markdown_details() -> str:
    """Render every enemy record with episode-specific columns and source links."""

    lines = []
    for episode in EPISODES:
        columns, rows = _episode_data(episode["table"])
        lines.extend([
            f'## {episode["label"]}',
            "",
            f'{len(rows)} enemy records. [{episode["source_label"]}]({episode["source_url"]})',
            "",
            "| " + " | ".join(map(_markdown_cell, columns)) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
        ])
        lines.extend("| " + " | ".join(map(_markdown_cell, row)) + " |" for row in rows)
        lines.append("")
    lines.extend([
        "## Sources and methodology",
        "",
        "Episode I and III data were extracted and checked programmatically. Episode II "
        "data was transcribed manually. Xenoseries Wiki item lists supplement item effect descriptions.",
        "",
        f"[Dataset license]({SITE_ORIGIN}{XENOSAGA_LICENSE_PATH})",
        "",
        "[Source code and documentation](https://github.com/perfectly-preserved-pie/ludex/tree/main/games/xenosaga) · "
        "[Report a correction](mailto:hey@automateordie.dev)",
        "",
    ])
    return "\n".join(lines)


def xenosaga_dataset_entity() -> dict:
    """Describe the same dataset from the home and Xenosaga pages."""

    return {
        "@type": "Dataset",
        "@id": f"{XENOSAGA_URL}#dataset",
        "name": "Xenosaga Enemy Database",
        "description": XENOSAGA_DESCRIPTION,
        "url": XENOSAGA_URL,
        "license": f"{SITE_ORIGIN}{XENOSAGA_LICENSE_PATH}",
        "creator": {"@id": f"{SITE_ORIGIN}/#publisher"},
        "isBasedOn": [episode["source_url"] for episode in EPISODES],
        "distribution": {
            "@type": "DataDownload",
            "encodingFormat": "text/markdown",
            "contentUrl": f"{XENOSAGA_URL}.md",
        },
        "keywords": [
            "Xenosaga enemies",
            "Xenosaga enemy database",
            "Xenosaga enemy stats",
            "Xenosaga weaknesses",
            "Xenosaga item drops",
        ],
    }


def build_xenosaga_license_html() -> str:
    """Publish the license and its scope for the Xenosaga dataset."""

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Xenosaga Dataset License | Ludex</title>
  <link rel="canonical" href="{SITE_ORIGIN}{XENOSAGA_LICENSE_PATH}">
</head>
<body>
  <main>
    <h1>Xenosaga Dataset License</h1>
    <p>Ludex licenses its original contributions to the Xenosaga Enemy Database,
      including any rights Ludex holds in the compilation, under
      <a href="https://creativecommons.org/licenses/by-nc/4.0/">Creative Commons
      Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)</a>.</p>
    <p>You may share or adapt the licensed material for noncommercial purposes.
      Credit Ludex, link to the <a href="{XENOSAGA_URL}">Xenosaga Enemy Database</a>
      and the license, and indicate any changes. To request commercial
      permission for Ludex's contributions, email
      <a href="mailto:hey@automateordie.dev">hey@automateordie.dev</a>.</p>
    <h2>Third-party material</h2>
    <p>The license excludes third-party material, including any material from
      the GameFAQs and IGN enemy guides, Xenoseries Wiki item lists, and the
      Xenosaga games. That material remains subject to the applicable terms of
      its respective rights holders. See the
      <a href="{XENOSAGA_URL}.md">Markdown edition</a> for source links.</p>
  </main>
</body>
</html>
"""


def build_xenosaga_json_ld() -> str:
    """Return JSON-LD describing the visible Xenosaga database content."""

    data = {
        "@context": "https://schema.org",
        "@graph": [
            website_entity(),
            publisher_entity(),
            xenosaga_dataset_entity(),
            {
                "@type": "WebPage",
                "@id": f"{XENOSAGA_URL}#webpage",
                "url": XENOSAGA_URL,
                "name": XENOSAGA_TITLE,
                "description": XENOSAGA_DESCRIPTION,
                "isPartOf": {"@id": f"{SITE_ORIGIN}/#website"},
                "mainEntity": {"@id": f"{XENOSAGA_URL}#dataset"},
                "breadcrumb": {"@id": f"{XENOSAGA_URL}#breadcrumb"},
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{XENOSAGA_URL}#breadcrumb",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Ludex",
                        "item": f"{SITE_ORIGIN}/",
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Xenosaga Enemy Database",
                        "item": XENOSAGA_URL,
                    },
                ],
            },
        ],
    }
    return serialize_json_ld(data)


def build_xenosaga_head_metadata(existing_metas: str) -> str:
    """Replace Dash's generic social metadata with Xenosaga-specific tags."""

    social_metadata = build_social_head_metadata(
        existing_metas,
        title=XENOSAGA_TITLE,
        description=XENOSAGA_DESCRIPTION,
        path=XENOSAGA_PATH,
    )
    page_tags = (
        '<meta name="robots" content="index,follow,max-image-preview:large">'
        '<script type="application/ld+json">'
        f"{build_xenosaga_json_ld()}"
        "</script>"
    )
    return f"{social_metadata}\n      {page_tags}"
