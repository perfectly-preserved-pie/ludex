# Crawler regression checks

After changes to public HTML, metadata, routing, crawler files, or deployment
settings that affect those responses, run `npm ci --ignore-scripts` if needed
and `uv run --frozen pytest -q --run-geo -m geo` against the local build.
Fix crawler regressions and rerun the check. The overall score and advisory
warnings are diagnostic. Report a blocker if the audit cannot run.

# Xenosaga

For Xenosaga work, read [games/xenosaga/AGENTS.md](games/xenosaga/AGENTS.md).
It covers the Dash guide, its hooks in `app.py`, styles, tests, and the
private archive and parsers under `scripts/xenosaga/`.
