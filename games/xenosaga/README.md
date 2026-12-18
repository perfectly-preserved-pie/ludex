# Xenosaga

Ludex includes an [enemy database](/xenosaga) and a [trilogy item guide](#trilogy-item-guide).

## Enemy database

This is a modern, mobile optimized web application that hosts a searchable and sortable database of all the enemies in the Xenosaga PS2 series. Every enemy has detailed stats, weaknesses, loot drops, etc. 

Each game has been split into its own separate table/tab for organization.

## Framework
This website's frontend uses a mix of:

* [Dash Open Source](https://dash.plotly.com/) for the layout and HTML structures.
* [Dash AG-Grid](https://dash.plotly.com/dash-ag-grid) for the grid/table.

## How To Use
Each column in the grid can be resized, filtered, and sorted as you'd like. 

Clicking anywhere on a row will make a modal pop up that contains that selected enemy's stats.

## Data Sources
The data comes from the following sources, which I extracted using BeautifulSoup 4 and regex (except for Episode 2, which I had to do manually):

* Episode I https://gamefaqs.gamespot.com/ps2/519264-xenosaga-episode-i-der-wille-zur-macht/faqs/22927
* Episode II https://www.ign.com/articles/2005/04/06/xenosaga-episode-ii-jenseits-von-gut-und-bose-enemy-faq-545281
* Episode III https://gamefaqs.gamespot.com/ps2/929933-xenosaga-episode-iii-also-sprach-zarathustra/faqs/45192

I used ChatGPT to craft the regexes for me.

### Items
* Episode I: https://www.xenoserieswiki.org/wiki/List_of_items_(XS1)
* Episode II: https://www.xenoserieswiki.org/wiki/List_of_items_(XS2)
* Episode III: https://www.xenoserieswiki.org/wiki/List_of_items_(XS3)

## Getting Started

### Docker
1. `docker pull strayingfromthepath:ludex`
2. `docker run ludex`

### Python
1. `git clone https://github.com/perfectly-preserved-pie/ludex.git`
2. `uv pip install .`
3. `gunicorn -b 0.0.0.0:80 --workers=4 --preload app:server`

## Trilogy item guide

The trilogy guide starts at `/xenosaga/item-finder`. Try
[D-Treasure I](/xenosaga/item-finder?episode=3&item=es_disk%3A13),
[Old Miltia Forest](/xenosaga/room-maps?episode=3&room=2410), or
[Chapter 4](/xenosaga/chapter-guide?episode=3&chapter=4).
Use `episode=1` or `episode=2` for the earlier games.

Room maps label script-supported entrances **In**, exits **Out**, and
shared doorways **In/Out**. Match each label to the connected room in
the route list. Unpositioned routes remain in the list. Episode II has
positioned arrivals where a return transition identifies the marker.
Episode III has positioned jump points and destination entry markers.

Use [Characters](/xenosaga/characters) to browse character stats and progression. Episode I
includes tech attacks and Ether evolution, Episode II includes Double Tech
partners and Stock, and Episode III includes ability levels and starting
equipment. The builder reads the archived battle tables through
`scripts/xenosaga/progression.py`.

Hover over or focus an ability or loot link for a short preview.
Open the link to see its full details. The searchable [Abilities reference](/xenosaga/abilities) includes named combat
records beyond the character lists. Use **Item details** on an item page
to inspect equipment stats, recovery effects and related skills. The builder
projects known mechanics and selected original explanations through
`scripts/xenosaga/battle_details.py`. Some records have only basic fields.

Use [Enemy loot](/xenosaga/enemy-loot) to browse enemy loot and possible encounter rooms. Enemy
details in the enemy database link to this view when the episode and name
match the disc exports. Encounter room links currently come from Episode
III field scripts and cover the rooms already published in the field guide.

The Abilities and Enemy loot menu entries open episode-specific comparison
grids. Search across the grid or filter individual columns. Select an ability
name or a loot row’s **Details** button to see its popup. Use **Copy row link** in a popup to share the selected record. Ability
links from character pages open the corresponding popup. Sort or filter EP
as a number. Boost Stock, Stock and E.S. energy have separate columns
where the data includes them. The grids enable AG Grid
Enterprise and use Set Filters for ability type, element, and acquisition
method. Set `AGGRID_ENTERPRISE` to the deployment's license key.

`guide.py` reads `data/guide.json.gz` for the initial HTML and the Dash
callbacks in `item_finder.py`. The app needs no archive, extractor or database
connection for this guide. Area checkmarks persist in the browser by episode
and room. In the chapter view, later locations and sources of uncertain
timing start hidden. Episodes I and II use story areas as milestones.
See [coverage by disc and episode](COVERAGE.md) for the limits of the data.

### Rebuild in WSL

Run these commands from the repository root on the Linux filesystem. The
current archive is ready to use. For edits to guide facts or normalization,
run just these two commands with Python 3.12. For styling and interaction
changes, run the app directly.

```sh
python3 scripts/xenosaga/build.py
python3 scripts/xenosaga/report.py
```

To rebuild the database from the private exports, keep the manifests,
`*.log` files, `export/` folders and matching Zohar source tree. Move
`.xenosaga/archive.sqlite` aside first for a fresh inventory. Otherwise
the index reuses discs by SHA-256 and inventory status. For parser changes,
start with `scan.py`. These steps require no ISO or converted pack.

```sh
python3 scripts/xenosaga/index.py
python3 scripts/xenosaga/scan.py
python3 scripts/xenosaga/build.py
python3 scripts/xenosaga/report.py
```

For initial ingestion only, install 7-Zip (`7z`), Python 3.12 and a C++17
compiler (`g++`). Unpack the Linux distribution of
[Project Zohar 0.2.1](https://github.com/OpokXeno/project-zohar/releases)
directly under `.xenosaga/`. Keep its README.txt, executables, libraries,
resource directories and x1/x2/x3 project packs together. Put the matching
[source tree](https://github.com/OpokXeno/project-zohar) at
`.xenosaga/source/` so the scanner can read `games/` and compile the
collision reader with `games/x3/convert/x3_xc.cpp`.

Keep the five original North American `.7z` files in the repo root. The
filename patterns are in `archive.py`. Allow roughly 107 GiB for this
archive in addition to the compressed inputs. Run the following command
before the four steps above.

```sh
python3 scripts/xenosaga/archive.py
```

Pass a disc key such as `x3d2` to retry one disc. The script keeps each
disc's packs isolated, records commands and failures in
`.xenosaga/<disc>/manifest.json` and uses unfiltered `zmod extract --raw`.
It checks input metadata, tool fingerprints, pack sizes and indexed export
paths and sizes on restart. This quick check cannot detect all same-size
corruption. Preserve the previous folder separately if the input changes.
The consolidated `.xenosaga/manifest.json` records ISO SHA-256 values,
Zohar identification, SYSTEM.CNF versions, inventories and script hashes.
Keep all bulk files, runtime captures and the SQLite database private.

All five images passed structural identification. **Episode III Disc 2 is
the modified uncensored English dub.** Its common and story directory hashes
differ from the Zohar catalog. The earlier conversion was reused after
checking the directory hashes and verifying both packs. The separate
Disc 1 and Disc 2 exports agree on field scripts and gameplay tables for
both multi-disc games. The builder checks this before merging shared
sources and uses Disc 1 for public geometry. A catalog match is limited
to the checks made by Zohar.

### Trace a guide entry

In `.xenosaga/archive.sqlite`, `original` indexes the disc directory,
`asset` holds export hashes and `comparison` distinguishes identical,
changed and disc-exclusive files. `record` retains every exported table
and text CSV row, including dialogue, mail and database entries. Use
`scene`, `instruction`, `terrain` and `problem` to investigate individual
scripts and collision sections. The story and encounter reference views
select candidate calls. Arguments that could not be read as literals
remain unknown.

For Episode I, the `binding` table links an item constructor to a
breakable's constructor through a shared Java field. The scanner uses
the map part's primary transform, as in Zohar's `x1_GetPartsPos`.
For Episode II, a unique explicit `objx.move` destination can override
the part location. For nested breakables the guide uses the outer
object. In Episode III, both forms of `objx.sikomi` link a hidden item
to its owner. These positions are estimates from scripts and models.
Missing coordinates and positions beyond the outline bounds stay
off the map. A bounds check alone cannot establish walkability.

Items use an episode and category plus numeric ID. A field source uses
the episode, scene and pickup key. The `evidence` view expands a source
back to its discs, revision, hash and source references. For example,
this query shows the same D-Treasure I interaction on both discs.

```sh
sqlite3 .xenosaga/archive.sqlite "select disc,name,script,reference from evidence where episode=3 and uid='2410-75'"
sqlite3 .xenosaga/archive.sqlite "select episode,reason,count(*) from unresolved group by episode,reason"
```

A stock or loot slot establishes the table contents. A script call or
enemy model alone cannot establish access during a particular visit.
Episode II has a shared drop and steal pool. The private unresolved rows
include 54 out-of-range E.S. disk references from Episode III shops 23–25.
The trilogy annotations in `scripts/xenosaga/annotations.json` supply location hints,
and `scripts/build_xenosaga_item_sources.py` supplies category definitions
and CSV parsing. See the Zohar references for
[data tables](https://zohar.godsibb.net/docs/x3/tables) and
[field scripts](https://zohar.godsibb.net/docs/x3/script-machine).

### Old Miltia Forest checks

Scene 2410 uses the ground collision boundary of E3_MOR01 projected onto
X and negative Z. Chest and terminal positions come from the script.
Breakable pickups use the prop the player targets. Room links, entry
markers, landmarks, pin positions, pickup quantities, directions and
visit conditions are separate so text remains usable without a pin.
The shop switches from stock 5 to 22 at script progress 212. The later
visit has no verified chapter assignment.

Run `bash scripts/xenosaga/check_forest.sh` to load Disc 1 in Zohar's
offscreen runtime, start at scene 2430, set progress 150 and travel to
each entry of 2410. Inspect `.xenosaga/forest{1,2}.json`, logs and
captures. These debug visits check scene loading and orientation.
Individual interactions and a continuous route still need playtesting.
The regression test compares the outline and original pins against
`tests/fixtures/xenosaga/episode3_forest_map.json`.

Editorial directions and timing draw on the [forest walkthrough](https://xenosaga.fandom.com/wiki/Xenosaga_Walkthrough/Episode_III/Page_4),
[Woglinde walkthrough](https://guides.flactem.com/xenosaga-episode-i/walkthrough/woglinde/),
[Episode III walkthrough](https://gamefaqs.gamespot.com/ps2/929933-xenosaga-episode-iii-also-sprach-zarathustra/faqs/43778)
and [Japanese chapter guide](https://gametoushi.com/xenosaga-episode-iii-ps2-jp/).

### Regression tests

Install the locked Node dependencies with `npm ci --ignore-scripts` if
needed. Run the browser suite and the separate crawler audit locally.

```sh
uv run --frozen pytest -q --run-browser
uv run --frozen pytest -q --run-geo -m geo
```
