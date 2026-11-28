# Yarn Stash MCP

A local-first [Model Context Protocol](https://modelcontextprotocol.io) server for knitters and crocheters who keep their yarn in bins, tote bags, and forgotten spreadsheets. It tracks skeins by weight, dye lot, yardage, and color; remembers projects and needles; and answers the question every stash owner asks: **what can I make with this yardage?**

Everything is stored in one plain JSON file on your computer. No account, no cloud, no network calls, no API keys, and no telemetry. The server uses only the Python standard library.

## Why this exists

Dye lots are the quiet heartbreak of stash knitting. You finish a cardigan body, need one more skein, and discover the label is long gone. A spreadsheet from three years ago has a color name but no dye lot. You order a new skein, and the sleeve visibly stripes.

Yarn Stash MCP keeps the details that matter, in a file you own, and lets any MCP-capable AI assistant query them in plain language:

- "Which bin has the Malabrigo Rios in dye lot 22B?"
- "I have 900 yards of DK. What can I make?"
- "Subtract one skein from the Rios; I finished a hat."
- "What projects are in progress, and which needles are assigned?"

## Features

- **Yarn records** with name, brand, weight, color, dye lot, yardage per skein, skein count, grams, fiber, bin location, and notes.
- **Weight normalization** for common names and aliases: lace, fingering, sport, DK, worsted, aran, bulky, super-bulky, plus 4ply, 8ply, chunky, worsted weight, and friends.
- **Project tracking** with status, pattern, required yardage, linked yarn, and linked needles or hooks.
- **Needle and hook inventory** with size in millimeters, US size, type, length, material, and quantity.
- **Yardage-to-project suggestions** from a curated catalog of common projects at each yarn weight, with `comfortable` and `tight` fit labels.
- **Stash summary** with total skeins, total yardage, breakdown by weight, low stock, out-of-stock yarn, project counts, and needle count.
- **Safe local writes** using a temporary file and atomic replace, with `0600` permissions where the operating system supports them.
- **Plain JSON** that you can read, back up, or edit with any text editor.

## Requirements

- Python 3.9 or newer.
- An MCP client if you want to talk to it through an AI assistant. The server also works from a terminal with JSON-RPC messages, which is how the examples below run.

No `pip install` is required to run from this folder. If you want a command on your `PATH`, see [Optional install](#optional-install).

## Usage

### 1. Run the server

From this folder:

```bash
python3 -m yarn_stash_mcp.server --data ./my-stash.json
```

The server speaks JSON-RPC over standard input and output. Leave it running and connect an MCP client, or pipe messages into it as shown below. Startup messages are not printed to stdout, so the protocol stays clean.

By default the data file is `~/.yarn-stash/stash.json`. Override it with `--data` or the `YARN_STASH_FILE` environment variable:

```bash
YARN_STASH_FILE=/path/to/stash.json python3 -m yarn_stash_mcp.server
```

### 2. Copy-paste demo

This command sends a complete session to a demo stash file: initialize, add a skein of Malabrigo Rios, list it, ask what 630 yards of worsted can make, summarize the stash, and shut down.

```bash
rm -f ./demo-stash.json && printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"terminal-demo","version":"1.0"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"add_yarn","arguments":{"name":"Rios","brand":"Malabrigo","weight":"worsted","color":"Cielo y Tierra","dye_lot":"22B","yardage_per_skein":210,"skeins":3,"location":"Bin 4"}}}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_yarn","arguments":{"weight":"worsted"}}}' \
  '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"what_can_i_make","arguments":{"yardage":630,"weight":"worsted"}}}' \
  '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"stash_summary","arguments":{}}}' \
  '{"jsonrpc":"2.0","id":6,"method":"shutdown"}' \
  | python3 -m yarn_stash_mcp.server --data ./demo-stash.json
```

Each response is one line of JSON. Tool results put a human-readable JSON payload inside `result.content[0].text`. The demo writes `./demo-stash.json` in the current folder; delete it when you are done.

### 3. Connect an MCP client

Add a server entry to your MCP client configuration. This example uses a demo file under `/tmp`; point `--data` at the file you actually want to keep:

```json
{
  "mcpServers": {
    "yarn-stash": {
      "command": "python3",
      "args": [
        "-m",
        "yarn_stash_mcp.server",
        "--data",
        "/tmp/yarn-stash-demo.json"
      ]
    }
  }
}
```

If your client launches commands from another directory, either use an absolute path to this project or install the package as shown below. You can also set `YARN_STASH_FILE` in the server's `env` block instead of passing `--data`.

### 4. Example prompts

Once connected, ask your assistant things like:

- "Add three skeins of Malabrigo Rios in Cielo y Tierra, dye lot 22B, 210 yards per skein, stored in Bin 4."
- "Show me every fingering-weight yarn with at least 400 yards left."
- "Which yarns have dye lot 22B?"
- "I have 900 yards of DK. What can I make?"
- "What can I make with yarn id `yarn_abc1234567`?"
- "Create a project called Flax Cardigan, in progress, using that Rios and my US 6 circular needle, and the pattern needs 800 yards."
- "I used one skein of Rios. Subtract it and note that I finished a hat."
- "Mark the Flax Cardigan finished."
- "Summarize my stash and tell me what is running low."

## Tools

| Tool | What it does | Key arguments |
| --- | --- | --- |
| `add_yarn` | Add a yarn to the stash | `name`, `weight`, `color`, `yardage_per_skein`, `dye_lot`, `skeins`, `brand`, `grams_per_skein`, `fiber`, `location`, `notes` |
| `list_yarn` | Search the stash | `weight`, `color`, `brand`, `dye_lot`, `min_yardage`, `in_stock_only` |
| `get_yarn` | Fetch one yarn by id | `yarn_id` |
| `adjust_yarn` | Change skein count | `yarn_id`, `delta_skeins` or `set_skeins`, `note` |
| `add_project` | Add a project and link yarn and needles | `name`, `pattern`, `status`, `yarn_ids`, `needle_ids`, `required_yardage`, `notes` |
| `set_project_status` | Mark a project planned, in progress, finished, or frogged | `project_id`, `status` |
| `list_projects` | List projects | `status` |
| `add_needle` | Add a needle or hook | `size_mm`, `type`, `size_us`, `length_cm`, `material`, `quantity`, `notes` |
| `list_needles` | List needles and hooks | `type`, `size_mm`, `material` |
| `what_can_i_make` | Turn yardage into project ideas | `yardage` plus optional `weight`, or `yarn_id` |
| `stash_summary` | Totals, weight breakdown, low stock, counts | none |

Valid yarn weights are `lace`, `fingering`, `sport`, `dk`, `worsted`, `aran`, `bulky`, and `super-bulky`. Common aliases are accepted and normalized.

Project statuses are `planned`, `in_progress`, `finished`, and `frogged`. Aliases such as "in progress", "wip", "done", and "ripped" are accepted.

Needle types are `circular`, `straight`, `double-pointed`, `interchangeable`, `crochet-hook`, and `other`. Aliases such as "dpn" and "hook" are accepted.

## Data file and schema

The stash is a single JSON object:

```json
{
  "schema_version": 1,
  "yarn": [],
  "projects": [],
  "needles": []
}
```

The full JSON Schema is in [`schema/stash.schema.json`](schema/stash.schema.json). It documents every field, enum, id pattern, and required property. If the file does not exist yet, the server starts with an empty store and creates the file on the first write. Writes are atomic: the server writes a temporary file in the same directory, flushes it, then replaces the stash file.

To back up your stash, copy the JSON file. To move it, point `--data` at the new location. To inspect it, open it in any text editor. No database and no migration tool are involved.

## Privacy

- All data stays in the local JSON file.
- The server makes no network requests.
- There are no API keys, accounts, telemetry, or analytics.
- The server does not read files other than the stash file you specify.
- Tests use temporary directories and run offline.

## Testing

Run the standard-library test suite:

```bash
python3 -m unittest discover -s tests -v
```

Or, if you have pytest installed:

```bash
python3 -m pytest -q
```

The tests cover store validation, filtering, persistence, file permissions, catalog matching, MCP handshake and tool calls, schema validation, and a full subprocess integration session over stdio. No network access is needed.

## Optional install

To get a `yarn-stash-mcp` command:

```bash
python3 -m pip install --user .
```

Then run:

```bash
yarn-stash-mcp --data ./my-stash.json
```

Installing is optional. Running `python3 -m yarn_stash_mcp.server` from this folder works without installing anything.

## Project layout

```text
.
├── idea.md
├── LICENSE
├── README.md
├── STATUS.md
├── pyproject.toml
├── schema/
│   └── stash.schema.json
├── yarn_stash_mcp/
│   ├── __init__.py
│   ├── __main__.py
│   ├── catalog.py
│   ├── server.py
│   └── store.py
└── tests/
    ├── test_catalog.py
    ├── test_integration.py
    ├── test_schema.py
    ├── test_server.py
    └── test_store.py
```

## License

MIT License. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.

Built and maintained by **Asdale Dynamics, LLC** as a practical, local-first tool for crafters. Find more plain-English AI guides and tools at [dylanasdale.github.io](https://dylanasdale.github.io).
