import gzip
import json
import re
import struct
from html import escape
from html.parser import HTMLParser
from xml.etree import ElementTree

import pytest
from dash import page_registry


@pytest.mark.parametrize("path", ["/", "/xenosaga", "/exp33/skilldamage", "/exp33/zonelevels", "/exp33/calculator"])
def test_pages_serve_react19(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert '<html lang="en"' in response.text
    assert "react@19" in response.text


def test_xenosaga_has_crawlable_data_and_canonical_metadata(client):
    response = client.get("/xenosaga")
    assert '<link rel="canonical" href="https://games.automateordie.dev/xenosaga"' in response.text
    assert response.text.count('<th scope="row">') == 325
    assert 'property="og:title"' in response.text
    redirect = client.get("/xenosaga/?search=gnosis")
    assert redirect.status_code == 308
    assert redirect.location == "/xenosaga?search=gnosis"


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metas = {}
        self.canonicals = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            self.metas.setdefault(key, []).append(attrs.get("content"))
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])


@pytest.mark.parametrize("path, title", [
    ("/", "Ludex | Game Tools & Reference"),
    ("/xenosaga", "Xenosaga Enemy Database: Stats, Weaknesses & Drops | Ludex"),
    ("/exp33/skilldamage", "Expedition 33 Skill Damage Reference | Ludex"),
    ("/exp33/zonelevels", "Expedition 33 Zone Levels | Ludex"),
    ("/exp33/calculator", "Expedition 33 Skill Damage Calculator"),
])
def test_social_card_in_initial_html(client, path, title):
    # Preview clients need complete tags without executing Dash's JavaScript.
    response = client.get(path + "?utm_source=imessage", base_url="https://proxy.example", headers={"User-Agent": "facebookexternalhit/1.1"})
    head = HeadParser()
    head.feed(response.text.split("</head>", 1)[0])
    image = "https://games.automateordie.dev/assets/social-preview.png?v=2"
    assert head.canonicals == [f"https://games.automateordie.dev{path}"]
    assert head.metas["og:url"] == head.metas["twitter:url"] == head.canonicals
    assert head.metas["og:title"] == head.metas["twitter:title"] == [title]
    assert head.metas["og:image"] == head.metas["twitter:image"] == [image]
    assert head.metas["og:image:width"] == ["1200"]
    assert head.metas["og:image:height"] == ["630"]
    assert head.metas["twitter:card"] == ["summary_large_image"]
    assert head.metas["description"] == head.metas["og:description"] == head.metas["twitter:description"]
    assert head.metas["description"][0]


def test_social_card_image_is_public_png(client):
    response = client.get("/assets/social-preview.png")
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", response.data[16:24]) == (1200, 630)


def test_sitemap_matches_registered_pages(client, dash_app):
    response = client.get("/sitemap.xml")
    document = ElementTree.fromstring(response.data)
    locations = {element.text for element in document.findall("{*}url/{*}loc")}
    assert locations == {f"https://games.automateordie.dev{page['path']}" for page in page_registry.values()}
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("path, content_type", [("/robots.txt", "text/plain"), ("/llms.txt", "text/plain")])
def test_crawler_resources(client, path, content_type):
    response = client.get(path)
    assert response.status_code == 200
    assert response.mimetype == content_type
    expected_line = {
        "/robots.txt": "Sitemap: https://games.automateordie.dev/sitemap.xml",
        "/llms.txt": "Canonical site: https://games.automateordie.dev/",
    }[path]
    assert expected_line in response.text.splitlines()


@pytest.mark.parametrize("path", ["/xenosaga", "/_dash-layout", "/_dash-dependencies"])
def test_gzip_responses_preserve_content_and_reduce_transfer(client, path):
    original = client.get(path)
    compressed = client.get(path, headers={"Accept-Encoding": "gzip"})
    assert compressed.status_code == 200
    assert compressed.headers["Content-Encoding"] == "gzip"
    decoded = gzip.decompress(compressed.data)
    # Dash signs a fresh end_id for each HTML request.
    normalize = lambda body: re.sub(rb'"end_id":"[^"]+"', b'"end_id":"TOKEN"', body)
    assert normalize(decoded) == normalize(original.data)
    assert len(compressed.data) < len(original.data) * 0.5


def test_all_index_script_bundles_are_registered(client):
    response = client.get("/")
    paths = re.findall(r'<script[^>]+src="(/_dash-component-suites/[^\"]+)"', response.text)
    assert paths
    for path in paths:
        bundle = client.get(path)
        assert bundle.status_code == 200, path
        assert bundle.mimetype in {"text/javascript", "application/javascript"}


def test_analytics_script_without_reverse_proxy(client):
    response = client.get("/analytics/script.js?siteId=63c3e597eb6d")
    assert response.status_code == 200
    assert response.mimetype == "text/javascript"
    assert response.text.startswith("//")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_legacy_chunk_redirects_only_registered_files(client, dash_app):
    paths = dash_app.registered_paths["dash"]
    chunk = next(path for path in paths if path.startswith("dcc/async-") and path.endswith(".js"))
    response = client.get(f"/_dash-component-suites/dash/dcc/113.{chunk.removeprefix('dcc/')}")
    assert response.status_code == 307
    assert response.location == f"/_dash-component-suites/dash/{chunk}"
    assert client.get(response.location).status_code == 200


def test_oversized_callback_request_is_rejected(client, dash_app):
    size = dash_app.server.config["MAX_CONTENT_LENGTH"] + 1
    response = client.post("/_dash-update-component", data=b" " * size, content_type="application/json")
    assert response.status_code == 413


def test_detail_callbacks_do_not_upload_table_state(client):
    dependencies = client.get("/_dash-dependencies").json
    details = [item for item in dependencies if "modal-content.children" in item["output"]]
    assert len(details) == 2
    assert all(not item["state"] for item in details)


def post_callback(client, dash_app, component_id, inputs, changed):
    key = next(key for key in dash_app.callback_map if f"{component_id}." in key)
    outputs = dash_app.callback_map[key]["output"]
    if not isinstance(outputs, list):
        outputs = [outputs]
    return client.post("/_dash-update-component", json={
        "output": key,
        "outputs": [{"id": output.component_id, "property": output.component_property} for output in outputs],
        "inputs": [{"id": id_, "property": prop, "value": value} for id_, prop, value in inputs],
        "state": [],
        "changedPropIds": [changed],
    })


@pytest.mark.parametrize("grid_id, tabs_id, tab, label", [
    ("xenosaga-grid", "xenosaga-tabs", "ep3", "Name"),
    ("exp33-skill-damage-grid", "exp33-skill-damage-tabs", "verso", "Skill"),
])
def test_grid_tab_and_detail_callbacks(client, dash_app, grid_id, tabs_id, tab, label):
    response = post_callback(client, dash_app, grid_id, [(tabs_id, "active_tab", tab)], f"{tabs_id}.active_tab")
    assert response.status_code == 200
    grid = response.json["response"][grid_id]
    assert grid["columnSize"] == "autoSize"
    rows = grid["rowData"]
    assert rows and all(row["_row_id"].startswith(tab + ":") for row in rows)
    assert len({row["_row_id"] for row in rows}) == len(rows)
    prefix = "xenosaga" if grid_id == "xenosaga-grid" else "exp33-skill-damage"
    clicked = rows[-1]
    # rowIndex is deliberately wrong: sorted/paginated positions aren't row identities.
    click = {"rowId": clicked["_row_id"], "rowIndex": 0, "data": {label: "forged"}}
    inputs = [(grid_id, "cellClicked", click), (f"{prefix}-close", "n_clicks", 0)]
    response = post_callback(client, dash_app, f"{prefix}-modal", inputs, f"{grid_id}.cellClicked")
    assert response.status_code == 200
    detail = response.json["response"]
    assert detail[f"{prefix}-modal"]["is_open"] is True
    assert detail[f"{prefix}-modal-header"]["children"]["props"]["children"] == clicked[label]
    assert "_row_id" not in json.dumps(detail[f"{prefix}-modal-content"])
    close = post_callback(client, dash_app, f"{prefix}-modal", inputs, f"{prefix}-close.n_clicks")
    assert close.json["response"][f"{prefix}-modal"]["is_open"] is False
    inputs[0] = (grid_id, "cellClicked", {"rowId": "not-a-row"})
    assert post_callback(client, dash_app, f"{prefix}-modal", inputs, f"{grid_id}.cellClicked").status_code == 204


def test_public_pages_advertise_reachable_markdown_companions(client):
    for page in page_registry.values():
        path = page["path"]
        mirror = "/index.md" if path == "/" else f"{path}.md"
        response = client.get(path)
        assert '<main ' in response.text
        structured_data = re.search(r'<script type="application/ld\+json">(.*?)</script>', response.text)
        graph = json.loads(structured_data.group(1))["@graph"]
        web_page = next(node for node in graph if node["@type"] == "WebPage")
        assert web_page["url"] == f"https://games.automateordie.dev{path}"
        assert '<link rel="alternate" type="text/plain" href="/llms.txt">' in response.text
        assert f'<link rel="alternate" type="text/markdown" href="https://games.automateordie.dev{mirror}">' in response.text
        assert f'<https://games.automateordie.dev{mirror}>; rel="alternate"; type="text/markdown"' in response.headers.getlist("Link")
        companion = client.get(mirror)
        assert companion.status_code == 200
        assert companion.mimetype == "text/markdown"
        assert companion.headers["Link"] == f'<https://games.automateordie.dev{path}>; rel="canonical"'
        assert page["description"] in companion.text


def test_xenosaga_markdown_publishes_the_complete_dataset(client):
    from games.xenosaga.seo import EPISODES

    mirror = client.get("/xenosaga.md").text
    full = client.get("/llms-full.txt")
    assert full.mimetype == "text/plain"
    assert mirror.split("---\n", 2)[2].strip() in full.text
    assert sum(line.startswith("| ") for line in mirror.splitlines()) == 325 + 2 * len(EPISODES)
    for episode in EPISODES:
        assert episode["label"] in mirror
        assert episode["source_url"] in mirror
    html = client.get("/xenosaga").text
    structured_data = re.search(r'<script type="application/ld\+json">(.*?)</script>', html)
    dataset = next(node for node in json.loads(structured_data.group(1))["@graph"] if node["@type"] == "Dataset")
    assert dataset["distribution"]["contentUrl"] == "https://games.automateordie.dev/xenosaga.md"
    license_path = "/xenosaga/license"
    assert dataset["license"] == f"https://games.automateordie.dev{license_path}"
    assert f'href="{license_path}"' in html
    assert dataset["license"] in mirror
    assert dataset["license"] in client.get("/").text
    license_page = client.get(license_path)
    assert license_page.status_code == 200
    assert license_page.mimetype == "text/html"
    assert "https://creativecommons.org/licenses/by-nc/4.0/" in license_page.text
    manifest = client.get("/llms.txt").text
    assert "https://games.automateordie.dev/llms-full.txt" in manifest
    assert "https://games.automateordie.dev/xenosaga.md" in manifest


def test_unknown_pages_and_discovery_files_have_real_404s(client):
    for path in ("/missing", "/missing/", "/missing.md", "/fake-sitemap.xml"):
        response = client.get(path)
        assert response.status_code == 404
        assert "Link" not in response.headers
        assert response.mimetype == "text/html"
        assert "Accept" in response.vary

        markdown = client.get(path, headers={"Accept": "text/markdown, text/html;q=0.5"})
        assert markdown.status_code == 404
        assert markdown.mimetype == "text/markdown"
        assert markdown.text.startswith("# Page not found")
        assert "Accept" in markdown.vary

    response = client.get("/exp33/calculator/?build=a%26b&mode&build=second")
    assert response.status_code == 308
    assert response.location == "/exp33/calculator?build=a%26b&mode&build=second"


def test_crawler_preferences_and_source_dates(client, monkeypatch):
    assert "Content-Signal: search=yes, ai-input=yes, ai-train=no" in client.get("/robots.txt").text
    monkeypatch.setenv("SITE_PAGE_LASTMOD", '{"/xenosaga":"2026-11-20","/":"invalid"}')
    document = ElementTree.fromstring(client.get("/sitemap.xml").data)
    dates = {
        entry.findtext("{*}loc"): entry.findtext("{*}lastmod")
        for entry in document.findall("{*}url")
    }
    assert dates["https://games.automateordie.dev/xenosaga"] == "2026-11-20"
    assert dates["https://games.automateordie.dev/"] is None


def test_home_links_to_crawlable_project_information(client):
    from helpers.seo import PROJECT_SECTIONS

    home = client.get("/").text
    about = client.get("/about")
    assert about.status_code == 200
    markdown = client.get("/about.md").text
    for slug, title, body, *_ in PROJECT_SECTIONS:
        assert f'<a href="/about#{slug}">{title}</a>' in home
        assert escape(body) not in home
        assert f'<section id="{slug}"><h2>{title}</h2>' in about.text
        assert escape(body) in about.text
        assert f"## {title}\n\n{body}" in markdown
