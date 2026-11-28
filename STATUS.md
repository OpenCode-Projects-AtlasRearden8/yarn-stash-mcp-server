# Status

## What was built

`yarn-stash-mcp` is a local stdio Model Context Protocol server for knitters and crocheters. It stores yarn, projects, and needles in one plain JSON file and exposes 11 tools:

- `add_yarn`, `list_yarn`, `get_yarn`, `adjust_yarn`
- `add_project`, `set_project_status`, `list_projects`
- `add_needle`, `list_needles`
- `what_can_i_make`
- `stash_summary`

Yarn records include weight, color, dye lot, yardage per skein, skein count, grams, fiber, bin location, and notes. Weight names are normalized from common aliases. Projects link yarn and needles and report linked yardage plus any shortfall against a pattern's required yardage. The yardage tool uses a curated catalog of common projects for each yarn weight and labels each idea `comfortable` or `tight`.

The runtime uses only the Python standard library. Data is written atomically with `0600` permissions where supported. There are no network calls, accounts, keys, or telemetry.

Also included:

- `schema/stash.schema.json` — JSON Schema for the store.
- `tests/` — store, catalog, server, schema, and subprocess integration tests.
- `README.md` — usage, tool reference, data format, privacy, and testing.
- `LICENSE` — MIT, copyright 2026 Asdale Dynamics, LLC.
- `pyproject.toml` — optional install and `yarn-stash-mcp` console script.

## How to run it

From this folder:

```bash
python3 -m yarn_stash_mcp.server --data ./my-stash.json
```

The server reads newline-delimited JSON-RPC from stdin and writes responses to stdout. Use `YARN_STASH_FILE` or `--data` to choose the JSON file. The default is `~/.yarn-stash/stash.json`.

For an MCP client, use an entry such as:

```json
{
  "mcpServers": {
    "yarn-stash": {
      "command": "python3",
      "args": ["-m", "yarn_stash_mcp.server", "--data", "/tmp/yarn-stash-demo.json"]
    }
  }
}
```

The README contains a complete copy-paste demo session and example prompts.

## Verification results

All checks were run from the project folder on Python 3.13.5:

- `python3 -m unittest discover -s tests -v` — 59 tests passed.
- `python3 -m pytest -q` — 59 tests passed.
- `python3 -m ruff check .` — all checks passed.
- `python3 -m ruff format --check .` — all project files already formatted.
- `python3 -m mypy yarn_stash_mcp` — success, no issues in 5 source files.
- `python3 -m compileall -q yarn_stash_mcp tests` — compiled without errors.
- Wheel build with `python3 -m pip wheel . --no-deps --no-build-isolation -w ./dist` — succeeded.
- README demo session over stdio — 6 responses, including a stored Rios record with 630 total yards and a `what_can_i_make` result for 630 worsted yards.
- Integration tests exercise initialize, tools/list, add_yarn, add_needle, add_project, list_yarn, what_can_i_make, stash_summary, list_projects, set_project_status, shutdown, persistence across restarts, and parse-error recovery.

The tests use temporary directories and do not need network access. `jsonschema` is used for full schema validation when installed; the suite also has a standard-library fallback.

## Known gaps

- Yardage-to-project results are broad estimates for common project types, not matches against a specific pattern's size, gauge, or construction. The README and tool response both say this.
- The JSON store is designed for one server process at a time. There is no cross-process file lock, so two servers writing the same file simultaneously could overwrite each other's changes.
- Yarn records can be added, listed, fetched, and adjusted; needle records can be added and listed. There is no delete or full edit tool for any record. Project status is the only project field that can be changed after creation.
- No photo storage, barcode scanning, pattern import, Ravelry sync, or graphical interface. This keeps the project local, small, and dependency-free.
- File permissions are enforced with `chmod` on POSIX systems; Windows may ignore the `0600` setting.
- Tested on Python 3.13. The package declares Python 3.9+ and avoids third-party runtime dependencies, but older interpreters were not available in this environment for a direct run.
