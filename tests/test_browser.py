import re

import pytest
from playwright.sync_api import expect


pytestmark = pytest.mark.browser


def test_home_tree_navigation_and_theme(page, live_url):
    page.goto(live_url)
    expect(page.get_by_role("heading", name="Ludex", exact=True)).to_be_visible()
    document_requests = []

    def track_document_request(request):
        if request.resource_type == "document":
            document_requests.append(request.url)

    page.on("request", track_document_request)
    scheme = page.locator("html").get_attribute("data-mantine-color-scheme")
    page.locator("#theme-toggle").click()
    expect(page.locator("html")).not_to_have_attribute("data-mantine-color-scheme", scheme)
    page.get_by_text("Enemy Database", exact=True).click()
    expect(page).to_have_url(live_url + "/xenosaga")
    expect(page.locator("#xenosaga-grid .ag-cell[col-id='Name']").first).to_be_visible()
    page.get_by_role("link", name="Home", exact=True).click()
    expect(page).to_have_url(live_url + "/")
    page.get_by_text("Enemy Database", exact=True).click()
    expect(page).to_have_url(live_url + "/xenosaga")
    expect(page.locator("#xenosaga-grid .ag-cell[col-id='Name']").first).to_be_visible()
    assert document_requests == []


@pytest.mark.parametrize(
    ("label", "destination", "heading"),
    [
        ("Item Finder", "/xenosaga/item-finder", "Drill Passport"),
        ("Room Maps", "/xenosaga/room-maps", "Woglinde"),
        ("Chapter Guide", "/xenosaga/chapter-guide", "Woglinde"),
        ("Characters", "/xenosaga/characters", "Shion"),
        ("Abilities", "/xenosaga/abilities", "Compare abilities"),
    ],
)
def test_home_xenosaga_reference_menu(page, live_url, label, destination, heading):
    page.goto(live_url)
    page.locator("#games-tree").get_by_text(label, exact=True).click()
    expect(page).to_have_url(live_url + destination)
    expect(page.get_by_role("heading", level=1, name=f"Xenosaga {label}", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    page.get_by_role("link", name="Home", exact=True).click()
    page.locator("#games-tree").get_by_text("Item Finder", exact=True).click()
    expect(page).to_have_url(live_url + "/xenosaga/item-finder")


@pytest.mark.parametrize("episode", ["Episode I", "Episode II", "Episode III"])
def test_enemy_grid_sorted_filtered_click_uses_correct_row(page, live_url, episode):
    page.goto(live_url + "/xenosaga")
    page.get_by_role("tab", name=episode, exact=True).click()
    grid = page.locator("#xenosaga-grid")
    episode_id = {"Episode I": "ep1", "Episode II": "ep2", "Episode III": "ep3"}[episode]
    episode_rows = grid.locator(f".ag-row[row-id^='{episode_id}:']")
    expect(episode_rows.first).to_be_visible()
    cells = episode_rows.locator(".ag-cell[col-id='Name']")
    expect(cells.first).to_be_visible()
    grid.locator(".ag-header-cell[col-id='Name'] .ag-header-cell-label").click()
    grid.locator(".ag-header-cell[col-id='Name'] .ag-header-cell-label").click()
    expected = cells.first.inner_text()
    row_id = cells.first.locator("xpath=ancestor::div[@role='row']").get_attribute("row-id")
    page.evaluate("""async (name) => {
        const api = await dash_ag_grid.getApiAsync('xenosaga-grid');
        api.setFilterModel({Name: {filterType: 'text', type: 'equals', filter: name}});
    }""", expected)
    row = grid.locator(f".ag-row[row-id='{row_id}']")
    name_cell = row.locator(".ag-cell[col-id='Name']").first
    expect(name_cell).to_have_text(expected)
    name_cell.click()
    modal = page.locator(".modal.show")
    expect(modal.get_by_role("heading", name=expected, exact=True)).to_be_visible()
    expect(modal).not_to_contain_text("_row_id")
    modal.locator(".modal-footer").get_by_role("button", name="Close", exact=True).click()
    expect(modal).to_have_count(0)


@pytest.mark.parametrize("character", ["Gustave", "Lune", "Maelle", "Monoco", "Sciel", "Verso"])
def test_skill_tabs_and_detail_dialog(page, live_url, character):
    page.goto(live_url + "/exp33/skilldamage")
    page.get_by_role("tab", name=character, exact=True).click()
    grid = page.locator("#exp33-skill-damage-grid")
    # Wait for the selected character's data, not the previous tab's rows.
    expect(grid.locator(f".ag-row[row-id^='{character.lower()}:']").first).to_be_visible()
    expect(grid).not_to_contain_text("Invalid Number")
    grid.locator(".ag-header-cell[col-id='Skill'] .ag-header-cell-label").click()
    expect(grid.locator(".ag-header-cell[col-id='Skill']")).to_have_attribute("aria-sort", "ascending")
    active_first_row = grid.locator(
        f".ag-row[row-id^='{character.lower()}:'][row-index='0']"
    )
    expect(active_first_row).to_be_visible()
    cell = active_first_row.locator(".ag-cell[col-id='Skill']")
    expected = cell.inner_text()
    requests = []
    page.on("request", lambda request: requests.append(request.post_data_json)
            if request.url.split("?", 1)[0].endswith("/_dash-update-component") else None)
    cell.click()
    modal = page.locator(".modal.show")
    expect(modal.get_by_role("heading", name=expected, exact=True)).to_be_visible()
    detail_requests = [request for request in requests if "modal-content" in request["output"]]
    assert detail_requests and not detail_requests[-1].get("state")
    assert len(str(detail_requests[-1])) < 2000
    expect(modal).not_to_contain_text("_row_id")


def test_zone_level_number_filter(page, live_url):
    page.goto(live_url + "/exp33/zonelevels")
    levels = page.locator(".ag-cell[col-id='level']")
    expect(levels.first).to_be_visible()
    before = levels.count()
    page.locator(".ag-header-cell[col-id='level'] .ag-header-cell-filter-button").click()
    filter_input = page.get_by_role("spinbutton", name="Filter Value").first
    filter_input.fill("20")
    expect(levels).to_have_count(0)
    expect(page.locator(".ag-overlay").get_by_text("No Matching Rows", exact=True)).to_be_visible()
    filter_input.fill("3")
    expect(levels.first).to_have_text("3")
    expect(levels).to_have_count(1)
    assert before > 1


def test_calculator_updates_and_rejects_invalid_save(page, live_url):
    page.goto(live_url + "/exp33/calculator")
    result = page.locator("#exp33-calculator-result-body")
    expect(result.get_by_role("heading", name="Lightning Dance", exact=True)).to_be_visible()
    attack = page.locator("#exp33-calculator-attack")
    attack.fill("1000")
    attack.press("Tab")
    expect(result.get_by_role("heading", name="3,600", exact=True)).to_be_visible()
    attack.fill("2000")
    attack.press("Tab")
    expect(result.get_by_role("heading", name="7,200", exact=True)).to_be_visible()
    page.locator("#exp33-calculator-character").click()
    page.get_by_role("option", name="Gustave", exact=True).click()
    expect(result.get_by_role("heading", name="Overcharge 0 Charges", exact=True)).to_be_visible()
    page.locator("#exp33-calculator-save-upload input[type=file]").set_input_files({
        "name": "invalid.sav", "mimeType": "application/octet-stream", "buffer": b"not a save",
    })
    status = page.locator("#exp33-calculator-save-import-status")
    expect(status).to_be_visible()
    expect(status).to_contain_text(re.compile("could not be parsed|could not be imported", re.I))


def test_rybbit_calculator_and_xenosaga_events(page, live_url):
    page.route("**/analytics/script.js?*", lambda route: route.fulfill(content_type="application/javascript", body=""))
    page.route("https://plausible.automateordie.dev/**", lambda route: route.fulfill(content_type="application/javascript", body=""))
    page.add_init_script("""window.analyticsEvents = [];
        window.rybbit = {event: (name, props) => window.analyticsEvents.push({name, props})};""")
    page.goto(live_url + "/exp33/calculator")
    result = page.locator("#exp33-calculator-result-body")
    expect(result.get_by_role("heading", name="Lightning Dance", exact=True)).to_be_visible()
    assert page.evaluate("window.analyticsEvents") == []
    attack = page.locator("#exp33-calculator-attack")
    attack.fill("2000")
    attack.press("Tab")
    expect(result.get_by_role("heading", name="7,200", exact=True)).to_be_visible()
    page.wait_for_function("analyticsEvents.some(e => e.name === 'calculator_used')")
    attack.fill("1000")
    attack.press("Tab")
    expect(result.get_by_role("heading", name="3,600", exact=True)).to_be_visible()
    assert page.evaluate("analyticsEvents.filter(e => e.name === 'calculator_used').length") == 1
    page.locator("#exp33-calculator-save-upload input[type=file]").set_input_files({
        "name": "private-name.sav", "mimeType": "application/octet-stream", "buffer": b"invalid",
    })
    page.wait_for_function("analyticsEvents.some(e => e.name === 'save_import_failed')")
    assert "private-name" not in str(page.evaluate("analyticsEvents"))
    # Exercise the successful response contract without uploading a real save.
    page.evaluate("""dash_clientside.set_props('exp33-calculator-save-import-status', {
        children: 'Imported a save.', color: 'info', is_open: true
    })""")
    page.wait_for_function("analyticsEvents.some(e => e.name === 'save_import_succeeded')")

    page.goto(live_url + "/xenosaga")
    grid = page.locator("#xenosaga-grid")
    expect(grid.locator(".ag-row").first).to_be_visible()
    assert page.evaluate("analyticsEvents") == []
    page.get_by_role("tab", name="Episode II", exact=True).click()
    page.wait_for_function("analyticsEvents.some(e => e.name === 'xenosaga_episode_selected')")
    expect(grid.locator(".ag-row[row-id^='ep2:']").first).to_be_visible()
    grid.locator(".ag-cell[col-id='Name']").first.click()
    page.wait_for_function("analyticsEvents.some(e => e.name === 'xenosaga_enemy_details_opened')")
    page.locator("#xenosaga-close").click()
    page.evaluate("""async () => {
        const api = await dash_ag_grid.getApiAsync('xenosaga-grid');
        api.setFilterModel({Name: {filterType: 'text', type: 'contains', filter: 'a'}});
    }""")
    page.wait_for_function("analyticsEvents.some(e => e.name === 'xenosaga_table_filtered')")
    # An unavailable tracker must not break the interaction callback.
    page.evaluate("""() => {
        delete window.rybbit;
        dash_clientside.analytics.saveImport(null, 'danger', true);
    }""")


def test_xenosaga_is_readable_without_javascript(browser, live_url):
    context = browser.new_context(java_script_enabled=False)
    try:
        page = context.new_page()
        response = page.goto(live_url)
        assert response.status == 200
        page.get_by_role("link", name="Xenosaga Enemy Database", exact=False).click()
        expect(page).to_have_url(f"{live_url}/xenosaga")
        expect(page.get_by_role("heading", name="Xenosaga Enemy Database", exact=True)).to_be_visible()
        expect(page.get_by_role("table")).to_have_count(3)
        expect(page.locator("th[scope='row']")).to_have_count(325)
        assert page.get_by_role("link", name="Markdown edition").get_attribute("href") == "/xenosaga.md"
    finally:
        context.close()


@pytest.mark.parametrize("reduced_motion", ["no-preference", "reduce"])
def test_navigation_and_enemy_dialog_respect_motion_preference(page, live_url, reduced_motion):
    page.emulate_media(reduced_motion=reduced_motion)
    page.add_init_script("""
        const startTransition = document.startViewTransition.bind(document);
        window.completedPageTransitions = 0;
        document.startViewTransition = update => {
            const transition = startTransition(update);
            transition.ready.then(() => window.completedPageTransitions++, () => {});
            return transition;
        };
    """)
    page.goto(live_url)
    page.get_by_text("Enemy Database", exact=True).click()
    expect(page).to_have_url(f"{live_url}/xenosaga")
    cell = page.locator("#xenosaga-grid .ag-cell[col-id='Name']").first
    expect(cell).to_be_visible()
    if reduced_motion == "no-preference":
        page.wait_for_function("window.completedPageTransitions === 1")
    else:
        assert page.evaluate("window.completedPageTransitions") == 0

    cell.click()
    dialog = page.locator(".xenosaga-enemy-dialog .modal-dialog")
    expect(dialog).to_be_visible()
    expect(dialog).to_have_css(
        "transition-duration", "0s" if reduced_motion == "reduce" else "0.16s"
    )


def test_home_footer_links_to_project_information(page, live_url):
    page.goto(live_url)
    footer = page.locator("footer")
    expect(footer.get_by_role("heading")).to_have_count(0)
    expect(footer.get_by_role("link")).to_have_count(3)
    footer.get_by_role("link", name="Privacy").click()
    expect(page).to_have_url(f"{live_url}/about#privacy")
    expect(page.locator("#privacy").get_by_role("heading", name="Privacy")).to_be_visible()


def test_xenosaga_item_finder_filters_cards_and_highlights_map(page, live_url):
    page.goto(live_url + "/xenosaga")
    browse = page.locator("#xenosaga-browse")
    expect(page.get_by_text("Trilogy room checklists", exact=True)).to_have_count(0)
    browse.locator("summary").click()
    expect(browse.get_by_role("link", name="Item Finder")).to_have_attribute("href", re.compile(r"episode=1"))
    page.get_by_role("tab", name="Episode III", exact=True).click()
    expect(page.locator("#xenosaga-grid .ag-row[row-id^='ep3:']").first).to_be_visible()
    expect(browse.locator("a", has_text="Item Finder")).to_have_attribute("href", re.compile(r"episode=3"))
    browse.locator("summary").click()
    item_finder = browse.get_by_role("link", name="Item Finder")
    item_finder.click()
    expect(page).to_have_url(live_url + "/xenosaga/item-finder?episode=3")

    expect(page.get_by_role("heading", name="D-Treasure I", exact=True)).to_be_visible()
    expect(page.get_by_text("Chest off the west edge of the clearing", exact=False)).to_be_visible()
    map_graph = page.locator("#xs3-finder-map")
    expect(page.get_by_text("Source details", exact=True)).to_have_count(0)
    expect(map_graph.get_by_text("D-Treasure I", exact=True)).to_be_visible()

    item = page.get_by_role("combobox", name="Item", exact=True)
    item.fill("Lemon Ice Cream")
    page.get_by_role("option", name="Lemon Ice Cream", exact=True).click()

    method = page.get_by_role("combobox", name="Acquisition method")
    method.click()
    page.get_by_role("option", name="Shops", exact=True).click()
    expect(page.get_by_role("heading", name="Lemon Ice Cream", exact=True)).to_be_visible()
    expect(page.get_by_text("Old Miltia · Ice cream truck", exact=True)).to_be_visible()
    expect(map_graph.get_by_text("D-Treasure I", exact=True)).to_have_count(0)

    method.click()
    page.get_by_role("option", name="Steals", exact=True).click()
    expect(page.get_by_text("No acquisition records match your selection.")).to_be_visible()
    expect(map_graph).to_be_hidden()
    expect(page.get_by_role("link", name="Open room checklist →")).to_have_count(0)

    page.goto(live_url + "/xenosaga/item-finder?episode=3&item=es_disk%3A13")

    chest = map_graph.locator(".scatterlayer .trace").nth(1).locator(".point")
    expect(chest).to_be_visible()
    # Plotly handles pointer events through an overlay above its SVG markers.
    chest.click(force=True)
    expect(page.get_by_role("heading", name="D-Treasure I", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Field pickups", exact=True)).to_be_visible()


@pytest.mark.parametrize("width", [390, 1280])
def test_trilogy_room_checklist_and_chapter(page, live_url, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(live_url + "/xenosaga/room-maps?episode=3&room=2410")
    progress = page.locator("#xs-progress")
    expect(progress).to_contain_text("0 of 5")
    chest = page.locator("#xs-room-map .scatterlayer .trace").nth(1).locator(".point")
    expect(chest).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    chest.click(force=True)
    expect(progress).to_contain_text("1 of 5")
    check = page.get_by_role("checkbox", name=re.compile("D-Treasure I"))
    expect(check).to_be_checked()
    page.reload()
    expect(check).to_be_checked()
    check.uncheck()
    expect(progress).to_contain_text("0 of 5")
    picker = page.locator(".xs-tool-picker")
    expect(picker.get_by_role("link", name="Chapter Guide")).to_be_hidden()
    picker.locator("summary").press("Enter")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    picker.get_by_role("link", name="Chapter Guide", exact=True).click()
    expect(page.get_by_role("link", name="D-Treasure I")).to_be_visible()
    expect(page.locator("#xs-chapter-list")).not_to_contain_text("Michtam")
    page.locator("label", has_text="Show later locations").click()
    expect(page.locator("#xs-chapter-list")).to_contain_text("Michtam")
    page.get_by_role("combobox", name="Chapter").click()
    page.get_by_role("option", name="Chapter 2", exact=True).click()
    expect(page).to_have_url(re.compile(r"chapter=2$"))
    expect(page.locator("#xs-chapter-list")).not_to_contain_text("D-Treasure I")
    page.get_by_role("link", name="Episode II", exact=True).click()
    expect(page.locator("#xs-chapter-list")).to_contain_text("Power Shield")
    expect(picker.get_by_role("link", name="Room Maps")).to_be_hidden()
    picker.locator("summary").click()
    picker.get_by_role("link", name="Room Maps", exact=True).click()
    expect(page.get_by_role("heading", name="Xenosaga Room Maps")).to_be_visible()
    expect(page.locator("#xs-check")).to_contain_text("Power Shield")
    page.get_by_role("link", name="Episode I", exact=True).click()
    expect(page.locator("#xs-check")).to_contain_text("Drill Passport")


def test_trilogy_room_navigation_and_item_link(page, live_url):
    page.set_viewport_size({"width": 390, "height": 860})
    page.goto(live_url + "/xenosaga/room-maps?episode=3&room=2410")
    expect(page.locator("#xs-room-map").get_by_text("In/Out 1", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Entrances and exits")).to_be_visible()
    page.get_by_text("Shop stock · Chapter 4", exact=False).click()
    expect(page.get_by_text("Stock source", exact=True)).to_have_count(0)
    page.get_by_role("link", name="Forest path").click()
    expect(page).to_have_url(re.compile("room=2420$"))
    page.get_by_role("link", name="Rocky path").click()
    expect(page.locator("#xs-check")).to_contain_text("Hero's Bracelet")
    page.get_by_text("Possible encounters and loot").click()
    expect(page.get_by_text("U-TIC Soldier A", exact=True)).to_be_visible()
    search = page.get_by_role("combobox", name="Area and room")
    search.fill("shop clearing")
    page.get_by_role("option", name=re.compile("Shop clearing")).click()
    expect(page).to_have_url(re.compile("room=2410$"))
    page.get_by_text("Item links", exact=True).click()
    page.get_by_role("link", name="D-Treasure I", exact=True).click()
    expect(page.get_by_role("heading", name="D-Treasure I", exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading", name="D-Treasure I", exact=True)).to_be_visible()
    item = page.get_by_role("combobox", name="Item", exact=True)
    item.click()
    item.fill("no-such-item")
    expect(page.get_by_text("No matching item")).to_be_visible()


def test_xenosaga_database_view_switch(page, live_url):
    page.goto(live_url + "/xenosaga?episode=3")
    page.get_by_role("link", name="Loot & Locations", exact=True).click()
    expect(page.get_by_role("heading", name="Compare enemy loot")).to_be_visible()
    page.get_by_label("Search all columns").fill("U-TIC Soldier A Med Kit L")
    page.locator("#xs-reference-grid").get_by_role("link", name="U-TIC Soldier A").first.click()
    expect(page.get_by_role("heading", name="Possible encounter rooms")).to_be_visible()
    page.get_by_role("link", name="Stats", exact=True).click()
    expect(page.locator("#xenosaga-grid .ag-cell[col-id='Name']").first).to_have_text("U-TIC Soldier A")
    expect(page.get_by_role("link", name="Loot & Locations")).to_have_attribute("href", re.compile("episode=3&view=enemy&enemy="))


def test_trilogy_progression_and_enemy_rooms(page, live_url):
    page.set_viewport_size({"width": 390, "height": 850})
    page.goto(live_url + "/xenosaga/characters?episode=3&character=1")
    expect(page.get_by_text("Level 1 · Analyze", exact=True)).to_be_visible()
    page.get_by_role("combobox", name="Character").click()
    page.get_by_role("option", name="Jin", exact=True).click()
    expect(page).to_have_url(re.compile(r"character=2$"))
    expect(page.get_by_role("heading", name="Jin", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.goto(live_url + "/xenosaga/room-maps?episode=3&room=2430")
    page.get_by_text("Possible encounters and loot", exact=True).click()
    page.get_by_role("link", name="U-TIC Soldier A", exact=True).click()
    expect(page.get_by_role("heading", name="Possible encounter rooms")).to_be_visible()
    page.get_by_role("link", name=re.compile("Rocky path")).click()
    expect(page).to_have_url(re.compile(r"room=2430$"))

    page.goto(live_url + "/xenosaga")
    page.get_by_role("tab", name="Episode III", exact=True).click()
    grid = page.locator("#xenosaga-grid")
    episode_rows = grid.locator(".ag-row[row-id^='ep3:']")
    expect(episode_rows.first).to_be_visible()
    page.evaluate("""async () => {
        const api = await dash_ag_grid.getApiAsync('xenosaga-grid');
        api.setFilterModel({Name: {filterType: 'text', type: 'equals', filter: 'U-TIC Soldier A'}});
    }""")
    episode_rows.locator(".ag-cell[col-id='Name']", has_text="U-TIC Soldier A").first.click()
    page.get_by_role("link", name="Loot and encounter rooms").click()
    expect(page.get_by_role("heading", name="U-TIC Soldier A", exact=True)).to_be_visible()


def test_trilogy_ability_and_item_disclosures(page, live_url):
    page.set_viewport_size({"width": 390, "height": 850})
    page.goto(live_url + "/xenosaga/characters?episode=1&character=3")
    knuckle = page.get_by_role("link", name="Knuckle", exact=True)
    knuckle.focus()
    expect(page.get_by_role("tooltip")).to_contain_text("Strike")
    knuckle.press("Enter")
    expect(page).to_have_url(re.compile(r"/xenosaga/abilities\?episode=1&ability=knuckle$"))
    expect(page.get_by_role("heading", name="Knuckle", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.goto(live_url + "/xenosaga/item-finder?episode=2&item=item%3A1")
    expect(page.get_by_role("heading", name="Item details", exact=True)).to_be_visible()
    expect(page.get_by_text("25% of maximum HP", exact=True)).to_be_visible()

    page.goto(live_url + "/xenosaga?episode=3&view=enemy&enemy=U-TIC+Soldier+A")
    potion = page.get_by_role("link", name="Med Kit L", exact=True)
    potion.focus()
    expect(page.get_by_role("tooltip")).to_contain_text("Full HP recovery")
    potion.press("Enter")
    expect(page.get_by_role("heading", name="Med Kit L", exact=True)).to_be_visible()


@pytest.mark.parametrize("width", [390, 1920])
def test_xenosaga_ability_grid_fits_viewport_and_wraps_effects(page, live_url, width):
    page.set_viewport_size({"width": width, "height": 850})
    page.goto(live_url + "/xenosaga/abilities?episode=1")
    grid = page.locator("#xs-reference-grid")
    page.get_by_label("Search all columns").fill("AGL+1")
    ability = grid.get_by_role("button", name="Details for AGL+1", exact=True)
    expect(ability).to_be_visible()
    assert grid.bounding_box()["width"] > width - 120
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.evaluate("""async () => {
        const api = await dash_ag_grid.getApiAsync('xs-reference-grid');
        api.ensureColumnVisible('effect');
    }""")
    effect = grid.get_by_role("row", name=re.compile(r"Details for AGL\+1")).locator(".ag-cell[col-id='effect']")
    expect(effect).to_have_text("Agility rises by 1. A matching accessory doubles the bonus.")
    assert effect.evaluate("""(cell, shouldWrap) => {
        const text = document.createRange();
        text.selectNodeContents(cell);
        const lines = [...text.getClientRects()];
        const bounds = cell.getBoundingClientRect();
        return lines.length >= (shouldWrap ? 2 : 1) && lines.every(line =>
            line.right <= bounds.right && line.bottom <= bounds.bottom
        );
    }""", width == 390)
    effect.click()
    expect(page.get_by_role("dialog").get_by_role("heading", name="AGL+1", exact=True)).to_be_visible()


def test_xenosaga_comparison_grids(page, live_url):
    page.set_viewport_size({"width": 390, "height": 850})
    page.goto(live_url + "/xenosaga/abilities?episode=1")
    grid = page.locator("#xs-reference-grid")
    search = page.get_by_label("Search all columns")
    expect(grid.get_by_role("columnheader", name="EP", exact=True)).to_be_attached()
    costs = page.evaluate("""async () => {
        const api = await dash_ag_grid.getApiAsync('xs-reference-grid');
        api.applyColumnState({state: [{colId: 'ep', sort: 'asc'}], defaultState: {sort: null}});
        const values = [];
        api.forEachNodeAfterFilterAndSort(({data}) => {
            if (data?.ep != null) values.push(data.ep);
        });
        return values;
    }""")
    assert costs and costs == sorted(costs) and isinstance(costs[0], int)
    search.fill("Cherry Bomb")
    ability = grid.get_by_role("button", name="Details for Cherry Bomb", exact=True)
    expect(ability).to_be_visible()
    expect(ability).to_have_text("Cherry Bomb")
    expect(grid.locator(".ag-cell[col-id='power']").first).to_have_text("18")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    ability.press("Enter")
    modal = page.get_by_role("dialog")
    expect(modal.get_by_role("heading", name="Cherry Bomb")).to_be_visible()
    expect(modal.get_by_text("Fire", exact=True)).to_be_visible()
    modal.get_by_role("button", name="Close", exact=True).click()
    expect(search).to_have_value("Cherry Bomb")
    expect(page).to_have_url(live_url + "/xenosaga/abilities?episode=1")
    search.fill("KO Guard")
    grid.get_by_role("button", name="Details for KO Guard", exact=True).click()
    expect(modal.get_by_text("Protects against instant KO effects.", exact=True)).to_be_visible()
    expect(modal.get_by_role("link", name="Defibrillator Vest")).to_be_visible()
    ability_share = modal.get_by_role("link", name="Link to this row").get_attribute("href")
    assert ability_share.endswith("ability=ko-guard")
    page.goto(live_url + ability_share)
    expect(modal.get_by_role("heading", name="KO Guard")).to_be_visible()
    modal.get_by_role("button", name="Close", exact=True).click()
    expect(grid).to_be_visible()

    page.goto(live_url + "/xenosaga?episode=3&view=enemy")
    search = page.get_by_label("Search all columns")
    search.fill("no-such-loot")
    expect(grid.get_by_text("No records match your filters.")).to_be_visible()
    search.fill("U-TIC Soldier A Med Kit L")
    loot = grid.get_by_role("link", name="Med Kit L", exact=True).first
    expect(loot).to_be_visible()
    grid.get_by_role("button", name="Details for Med Kit L").first.click()
    modal = page.get_by_role("dialog")
    expect(modal.get_by_text("Full HP recovery", exact=True)).to_be_visible()
    loot_share = modal.get_by_role("link", name="Link to this row").get_attribute("href")
    assert loot_share.startswith("/xenosaga?episode=3&view=enemy&loot=")
    page.goto(live_url + loot_share)
    expect(modal.get_by_role("heading", name="Med Kit L", exact=True)).to_be_visible()
    expect(modal.get_by_text("Full HP recovery", exact=True)).to_be_visible()
    modal.get_by_role("link", name="Open item page").click()
    expect(page.get_by_role("heading", name="Med Kit L", exact=True)).to_be_visible()


def test_xenosaga_ability_names_and_machine_defense(page, live_url):
    page.goto(live_url + "/xenosaga/abilities?episode=2")
    page.get_by_label("Search all columns").fill("Ice Brand")
    ice_brand = page.get_by_role("button", name="Details for Ice Brand", exact=True)
    expect(ice_brand).to_have_count(1)
    ice_brand.click()
    modal = page.get_by_role("dialog")
    expect(modal.get_by_text("110", exact=True)).to_be_visible()
    expect(modal.get_by_text("Single enemy", exact=True)).to_be_visible()
    modal.get_by_role("button", name="Close", exact=True).click()
    page.get_by_role("link", name="Episode III", exact=True).click()
    expect(page).to_have_url(live_url + "/xenosaga/abilities?episode=3")
    expect(page.locator('.xs-tabs [aria-current="page"]')).to_have_text("Episode III")
    page.get_by_label("Search all columns").fill("2x Defense vs. M")
    page.get_by_role("button", name="Details for 2x Defense vs. M", exact=True).click()
    expect(modal.get_by_text("Damage from machine-type enemies", exact=True)).to_be_visible()
    expect(modal.get_by_text("50% reduction", exact=True)).to_be_visible()
