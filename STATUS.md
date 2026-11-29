# Status

## What was built

`yarn-stash-mcp` is a local stdio Model Context Protocol server for knitters and crocheters. It stores yarn, projects, and needles in one plain JSON file and exposes 11 tools:

- `add_yarn`, `list_yarn`, `get_yarn`, `adjust_yarn`
- `add_project`, `set_project_status`, `list_projects`
- `add_needle`, `list_needles`
- `what_can_i_make`
- `stash_summary`

Yarn records include weight, color, dye lot, yardage per skein, skein count, grams, fiber, bin location, and notes. Weight names are normalized from common aliases. Projects link yarn and needles and report linked yardage plus any shortfall against a pattern's required yardage. Linked yardage is informational and does not reserve or subtract stash yardage. The yardage tool uses a curated catalog of common projects for each yarn weight and labels each idea `comfortable` or `tight`. A stored yarn with zero skeins returns a friendly empty result instead of an error.

The runtime uses only the Python standard library. Data is written atomically with `0600` permissions where supported. The whole store is validated on load, including required fields, types, enums, ids, timestamps, and duplicate ids, so hand-edited files fail with a clear field path instead of crashing later. There are no network calls, accounts, keys, or telemetry.

Also included:

- `schema/stash.schema.json` — JSON Schema for the store, including zero-skein yarn after adjustment.
- `tests/` — 78 store, catalog, server, schema, and subprocess integration tests.
- `README.md` — setup, MCP client configuration, demo, tool reference, hand-editing notes, troubleshooting, privacy, and testing.
- `LICENSE` — MIT, with the exact line `Copyright (c) 2026 Asdale Dynamics, LLC`.
- `pyproject.toml` — optional install and `yarn-stash-mcp` console script.

## How to run it

From this folder:

```bash
python3 -m yarn_stash_mcp.server --data ./my-stash.json
```

`python3 -m yarn_stash_mcp` is equivalent. The server reads newline-delimited JSON-RPC from stdin and writes responses to stdout. Use `YARN_STASH_FILE` or `--data` to choose the JSON file; `--data` wins if both are set. The default is `~/.yarn-stash/stash.json`.

For an MCP client, the most reliable setup is to install the console script:

```bash
python3 -m pip install --user .
```

```json
{
  "mcpServers": {
    "yarn-stash": {
      "command": "yarn-stash-mcp",
      "args": ["--data", "/absolute/path/to/yarn-stash.json"]
    }
  }
}
```

Without installing, run the module from the project folder and use `cwd` (or set `PYTHONPATH` in the client's `env` block). The README has complete copy-paste examples, a demo session, and example prompts.

## Verification results

All checks were run from the project folder on Python 3.13.5:

- `python3 -m unittest discover -s tests -v` — 78 tests passed.
- `python3 -m pytest -q` — 78 tests passed.
- `python3 -m ruff check .` — all checks passed.
- `python3 -m ruff format --check .` — all project files already formatted.
- `python3 -m mypy yarn_stash_mcp` — success, no issues in 5 source files.
- `python3 -m compileall -q yarn_stash_mcp tests` — compiled without errors.
- `python3 -m pip wheel . --no-deps --no-build-isolation -w ./dist` — wheel built successfully.
- Wheel install smoke test in a clean virtual environment — console script and module entry point ran successfully.
- README demo session over stdio — 5 responses, including a stored Rios record with 630 total yards, a `what_can_i_make` result for 630 worsted yards, and a summary with 1 yarn record and 630 total yards.
- Separate smoke checks confirmed a zero-skein yarn returns an empty project list with a friendly message, summary reports total needle quantity, and a malformed hand-edited store exits with status 1 and the exact field path.
- Integration tests exercise initialize, tools/list, add_yarn, add_needle, add_project, list_yarn, what_can_i_make, stash_summary, list_projects, set_project_status, persistence across restarts, EOF shutdown, invalid-store startup failure, and parse-error recovery.

The tests use temporary directories and do not need network access. `jsonschema` is used for full schema validation when installed; the suite also has a standard-library fallback.

## Known gaps

- Yardage-to-project results are broad estimates for common project types, not matches against a specific pattern's size, gauge, or construction. The README and tool response both say this.
- Projects do not reserve or decrement stash yardage. Linked yardage is informational; two projects can link the same yarn and both show the full linked amount.
- The JSON store is designed for one server process at a time. There is no cross-process file lock, so two servers writing the same file simultaneously could overwrite each other's changes. External edits while a server is running are not picked up.
- Yarn records can be added, listed, fetched, and adjusted; needle records can be added and listed. There is no delete or full edit tool for any record. Project status is the only project field that can be changed after creation.
- The MCP surface is tools-only. It supports initialize, ping, tools/list, tools/call, plus local `shutdown`/`exit` conveniences; it does not implement resources, prompts, logging, or completions.
- No photo storage, barcode scanning, pattern import, Ravelry sync, or graphical interface. This keeps the project local, small, and dependency-free.
- File permissions are enforced with `chmod` on POSIX systems; Windows may ignore the `0600` setting.
- Tested on Python 3.13. The package declares Python 3.9+ and avoids third-party runtime dependencies, but older interpreters were not available in this environment for a direct run.
- There is no migration tool beyond `schema_version` 1. A future store format would need an explicit upgrade path.
