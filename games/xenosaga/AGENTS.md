# Working on the Xenosaga trilogy guide

Run commands from the Ludex repository root in WSL. Read
[COVERAGE.md](COVERAGE.md) for current counts and known gaps and
[README.md](README.md) for initial setup and archive recovery.
Follow the [root crawler instructions](../../AGENTS.md) for public changes.

## Choose where to make the change

| Task | Start here | Rebuild |
| --- | --- | --- |
| Initial HTML, URL defaults, directions, shared display values | `games/xenosaga/item-finder.py` and the `GUIDE_VIEWS_BY_PATH` hook in `app.py` | Restart the app |
| Dash cards, filters, map, checklist or spoilers | `games/xenosaga/item_finder.py` and `assets/css/xenosaga-item-finder.css` | Restart the app |
| Enemy database and its static page | `games/xenosaga/enemy_database.py` and `seo.py` | Restart the app |
| Item mapping, pickups, stock, routes, hints or chapter groupings | `scripts/xenosaga/build.py`, especially `location`, `build` and `publish` | Build and report |
| Bytecode, object bindings or geometry | `scripts/xenosaga/episode1.py`, `field.py`, `collision.cpp` and `scan.py` | Scan, build and report |
| Private export catalog or CSV import | `scripts/xenosaga/index.py` | Reindex, scan, build and report |

The app reads `games/xenosaga/data/guide.json.gz` at import time. A clean
checkout can run the guide and tests without the private archive. Never
hand-edit the gzip or generated coverage report.

### Editorial annotations and test fixtures

All three games share one runtime file, `games/xenosaga/data/guide.json.gz`,
keyed by `"1"`, `"2"` and `"3"`. Each disc's full CSV exports live privately
in `.xenosaga/<disc>/export/{tables,text}/`.

Edit `scripts/xenosaga/annotations.json` for scene location names and pickup
directions. Its episode keys contain `rooms`, keyed by four-digit scene ID.
A room can contain `location`, `pickups` keyed by pickup ID, and `shops`
keyed by stock ID. Optional episode-level `pickup_hints` provide directions
shared by that pickup ID across scenes and take precedence over room hints.
Episodes I and II initially have empty room annotations and use extracted
data and the existing model-name mappings.

Shop `availability_note` values retain the earlier editorial notes for
reference. The builder does not interpret those notes as verified story
conditions. Keep availability logic and evidence in `build.py`.
The original forest outline and pins live in
`tests/fixtures/xenosaga/episode3_forest_map.json`. Keep this fixture
independent of the generated guide so the test can detect geometry changes.

Keep `scripts/build_xenosaga_item_sources.py` available. The trilogy
builder imports its category definitions and CSV reader, even though
it no longer consumes that script's output. There is no need to recreate
or commit the historical `episode3_item_sources.csv` snapshot.

## Trace a pickup before changing it

Use `/xenosaga/room-maps?episode=3&room=2410` as the reference room.
In Old Miltia Forest, D-Treasure I has item ID `es_disk:13` and source
UID `2410-75`. Keep episode, item ID, scene and source UID distinct.
Preserve leading zeroes in scene IDs and keep UIDs stable across rebuilds.
Checklists and map clicks use source UIDs, so two pickups of one item
can be checked independently.

```sh
sqlite3 -readonly .xenosaga/archive.sqlite <<'SQL'
SELECT disc,revision,name,script,reference,collision
FROM evidence WHERE episode=3 AND uid='2410-75' ORDER BY disc;
SELECT printf('0x%x',offset),method,args FROM instruction
WHERE disc='x3d1' AND scene='2410' AND offset BETWEEN 0x1f30 AND 0x1f70
ORDER BY offset;
SELECT kind,target,x,negative_z FROM marker WHERE episode=3 AND scene='2410';
SQL
```

Both discs reference `cf/us/2410.sb` at byte offset `0x1f54`.
`runtime.setNumber` links unit 305 to ActorScan 75. The next
`runtime.setPos` supplies X and Z in hundredths. The plotted point
is `(-67.19, 5.19)`. Follow the same unit across calls. Other units
can be interleaved. Look up the original file under
`.xenosaga/<disc>/export/files/<script>`.

For other investigations, use `asset` for paths and SHA-256 hashes,
`comparison` for cross-disc differences and `record` for CSV rows by
disc, kind, path and row number. Inspect `unresolved` for failed joins
and `problem` for geometry failures. Use `story_reference` and
`encounter_reference` to find candidate calls. A null argument means
the parser lacks a literal value. Preserve that uncertainty.

## Parser and guide conventions

- Episode I embeds Java classes in `data/scene/ST*.evt`. The `binding`
  table connects a hidden pickup to a breakable through a Java field.
  Use the primary part matrix from the map's `.lex` glTF.
- Episode II uses `cf/sc*.sb`. Resolve treasure keys through
  `field/treasure_boxes.csv`. Follow nested breakables to the outer
  object and check `objx.move` for explicit destinations.
- Episode III uses `cf/us/*.sb`. Resolve pickup keys through Zohar's
  `x3_gActorScanTable`. Both forms of `objx.sikomi` can bind a pickup
  to a prop. The two-disc games use Disc 1 geometry. Preserve the
  script and table equality checks before merging sources. Episode III
  Disc 2 is the modified uncensored English dub.
- Project coordinates onto X and negative Z. Omit unreliable pins and
  keep the text entry. Bounds alone do not prove walkability. Label
  script, geometry and gameplay evidence separately. A script reference
  cannot establish a quest trigger, chapter gate or guaranteed drop.
- Update initial HTML and Dash together. Escape interpolated HTML and
  validate query parameters through `state()`. Keep later and uncertain
  visits hidden by default in both chapter views.

## Rebuild only the affected stages

Keep `.xenosaga/`, ISOs, 7z archives, packs, media, meshes and captures
local. The private database is `.xenosaga/archive.sqlite`. Check that
the needed exports and matching Project Zohar 0.2.1 source exist before
rebuilding. If they are absent, UI work and public tests can still proceed.

```sh
# Only for a new catalog or a changed CSV importer
python3 scripts/xenosaga/index.py
# For parser changes or after recreating the catalog
python3 scripts/xenosaga/scan.py
# For normalization changes or after scanning
python3 scripts/xenosaga/build.py
python3 scripts/xenosaga/report.py
```

The index skips known disc hashes. For a fresh import, preserve the old
SQLite file under a separate private name first. Scan and build replace
their own derived tables. Run stages in order and stop on failure.
Use `archive.py` only for initial ingestion or a missing or damaged export.
Check the per-disc manifests and logs before retrying a single disc.

## Verify the result

Review the coverage diff, unresolved records and affected source details.
For map changes, check the forest clearing in item, area and chapter 4
views. With the private runtime installed, `bash scripts/xenosaga/check_forest.sh`
loads both entry markers through debug travel. It does not test a full
playthrough. Keep its output private.

```sh
uv run --frozen pytest -q tests/test_xenosaga_guide.py
uv run --frozen pytest -q --run-browser tests/test_browser.py -k 'xenosaga or trilogy'
```

Check desktop and phone layouts, deep links, empty results, spoiler
controls and pin selection after reload. For public changes run the
full crawler audit in the root instructions. Check `git diff --cached --stat`
before committing to catch accidental bulk files.
