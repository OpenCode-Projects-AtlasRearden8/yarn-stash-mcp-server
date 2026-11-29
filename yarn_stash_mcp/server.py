from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, TextIO

from . import __version__
from .catalog import projects_for_yardage
from .store import StashError, StashStore, normalize_weight

SERVER_NAME = "yarn-stash-mcp"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

INSTRUCTIONS = (
    "Local yarn stash manager for knitters and crocheters. Use add_yarn to record skeins "
    "with weight, color, dye lot, and yardage; adjust_yarn to subtract used skeins; "
    "add_project, set_project_status, and list_projects to track projects; add_needle and "
    "list_needles to track tools; list_yarn and get_yarn to search the stash; "
    "what_can_i_make to turn a yardage or a stored yarn into feasible project ideas; and "
    "stash_summary for totals. Data stays in a plain JSON file on this computer. No network calls."
)

YARDAGE_ESTIMATE_NOTE = (
    "Yardage ranges are broad estimates for common projects, not a guarantee for a "
    "specific pattern. Check the pattern's size and gauge before casting on."
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "add_yarn",
        "description": (
            "Add yarn to the local stash with weight, dye lot, yardage per skein, color, and "
            "optional bin location. Returns the stored record and its total yardage."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Yarn name, for example Rios.",
                },
                "brand": {
                    "type": "string",
                    "description": "Brand or dyer, for example Malabrigo.",
                },
                "weight": {
                    "type": "string",
                    "description": (
                        "Yarn weight: lace, fingering, sport, dk, worsted, aran, bulky, or "
                        "super-bulky. Common aliases such as 4ply, chunky, and worsted weight work too."
                    ),
                },
                "color": {"type": "string", "description": "Color name or number."},
                "dye_lot": {
                    "type": "string",
                    "description": "Dye lot from the label. Defaults to unknown if omitted.",
                },
                "yardage_per_skein": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Yards in one full skein.",
                },
                "skeins": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "default": 1,
                    "description": "Number of skeins owned. Fractions are allowed.",
                },
                "grams_per_skein": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Grams in one full skein, if known.",
                },
                "fiber": {
                    "type": "string",
                    "description": "Fiber content, for example 100% merino.",
                },
                "location": {
                    "type": "string",
                    "description": "Bin, shelf, or tote location.",
                },
                "notes": {"type": "string", "description": "Free-form notes."},
            },
            "required": ["name", "weight", "color", "yardage_per_skein"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_yarn",
        "description": (
            "List stash yarn, optionally filtered by weight, color, brand, dye lot, minimum total "
            "yardage, or in-stock status. Returns each yarn with a computed total_yardage."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "weight": {
                    "type": "string",
                    "description": "Yarn weight to filter by.",
                },
                "color": {
                    "type": "string",
                    "description": "Case-insensitive color substring.",
                },
                "brand": {
                    "type": "string",
                    "description": "Case-insensitive brand substring.",
                },
                "dye_lot": {
                    "type": "string",
                    "description": "Case-insensitive dye lot substring.",
                },
                "min_yardage": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Only return yarn with at least this much total yardage.",
                },
                "in_stock_only": {
                    "type": "boolean",
                    "default": False,
                    "description": "Exclude yarn with zero skeins remaining.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_yarn",
        "description": "Get one yarn record by id, including computed total yardage.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "yarn_id": {
                    "type": "string",
                    "description": "Yarn id from add_yarn or list_yarn.",
                }
            },
            "required": ["yarn_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "adjust_yarn",
        "description": (
            "Change how many skeins of a yarn are on hand. Use delta_skeins to subtract used skeins "
            "or add new ones, or set_skeins to set an exact count. An optional note is appended "
            "with the date."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "yarn_id": {"type": "string", "description": "Yarn id to adjust."},
                "delta_skeins": {
                    "type": "number",
                    "description": "Change in skeins, for example -1 after finishing a hat.",
                },
                "set_skeins": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Exact skein count to set.",
                },
                "note": {
                    "type": "string",
                    "description": "Optional dated note about the change.",
                },
            },
            "required": ["yarn_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "add_project",
        "description": (
            "Add a knitting or crochet project, linking stash yarn ids and needle ids. Returns "
            "linked yardage and any shortfall against required_yardage. Linked yardage is "
            "informational; it does not reserve or subtract yarn from the stash."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Project name, for example Flax Cardigan.",
                },
                "pattern": {
                    "type": "string",
                    "description": "Pattern name, designer, or link text.",
                },
                "status": {
                    "type": "string",
                    "enum": ["planned", "in_progress", "finished", "frogged"],
                    "default": "planned",
                    "description": "Project status.",
                },
                "yarn_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Yarn ids assigned to this project.",
                },
                "required_yardage": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Yardage the pattern calls for, if known.",
                },
                "needle_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Needle or hook ids assigned to this project.",
                },
                "notes": {"type": "string", "description": "Free-form notes."},
            },
            "required": ["name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "set_project_status",
        "description": "Change a project's status, for example from in_progress to finished.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "Project id to update.",
                },
                "status": {
                    "type": "string",
                    "enum": ["planned", "in_progress", "finished", "frogged"],
                    "description": "New project status.",
                },
            },
            "required": ["project_id", "status"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_projects",
        "description": "List projects, optionally filtered by status, with linked yarn and needles.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["planned", "in_progress", "finished", "frogged"],
                    "description": "Only return projects with this status.",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "add_needle",
        "description": "Add a knitting needle or crochet hook to the local inventory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "size_mm": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Size in millimeters.",
                },
                "type": {
                    "type": "string",
                    "enum": [
                        "circular",
                        "straight",
                        "double-pointed",
                        "interchangeable",
                        "crochet-hook",
                        "other",
                    ],
                    "default": "circular",
                    "description": "Tool type.",
                },
                "size_us": {
                    "type": "string",
                    "description": "US size label, for example 6 or H-8.",
                },
                "length_cm": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Cable or tool length in centimeters.",
                },
                "material": {
                    "type": "string",
                    "description": "Material, for example metal or wood.",
                },
                "quantity": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 1,
                    "description": "How many identical tools are owned.",
                },
                "notes": {"type": "string", "description": "Free-form notes."},
            },
            "required": ["size_mm"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_needles",
        "description": "List needles and hooks, optionally filtered by type, size, or material.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "description": "Needle or hook type."},
                "size_mm": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Exact size in millimeters.",
                },
                "material": {
                    "type": "string",
                    "description": "Case-insensitive material substring.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "what_can_i_make",
        "description": (
            "Answer what a given yardage can make. Pass yardage with an optional weight, or pass a "
            "stored yarn_id to use that yarn's weight and total yardage. Returns project ideas with "
            "fit labels: comfortable means the yardage covers the high end of the estimate, tight "
            "means it only covers the low end."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "yardage": {
                    "type": "number",
                    "exclusiveMinimum": 0,
                    "description": "Available yardage to use.",
                },
                "yarn_id": {
                    "type": "string",
                    "description": "Use a stored yarn's weight and total yardage instead of a raw number.",
                },
                "weight": {
                    "type": "string",
                    "description": "Yarn weight for the yardage, improving the estimate.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "stash_summary",
        "description": (
            "Summarize the stash: total skeins and yardage, breakdown by weight, low or out-of-stock "
            "yarn, project counts, and needle records plus total tool quantity."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
]


class YarnStashServer:
    def __init__(self, store: StashStore):
        self.store = store
        self.running = True

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return self._error(None, -32600, "Invalid Request: expected a JSON object")
        is_notification = "id" not in message
        message_id = message.get("id")
        method = message.get("method")
        if not isinstance(method, str) or not method:
            if is_notification:
                return None
            return self._error(message_id, -32600, "Invalid Request: missing method")
        if is_notification:
            if method == "exit":
                self.running = False
            return None
        try:
            if method == "initialize":
                result = self._initialize(message.get("params"))
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                return self._handle_tool_call(message_id, message.get("params"))
            elif method == "shutdown":
                self.running = False
                result = None
            else:
                return self._error(message_id, -32601, f"Method not found: {method}")
        except StashError as exc:
            return self._error(message_id, -32602, str(exc))
        return {"jsonrpc": "2.0", "id": message_id, "result": result}

    def _initialize(self, params: Any) -> dict[str, Any]:
        requested = None
        if isinstance(params, dict):
            requested = params.get("protocolVersion")
        if requested in SUPPORTED_PROTOCOL_VERSIONS:
            version = requested
        else:
            version = DEFAULT_PROTOCOL_VERSION
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": __version__},
            "instructions": INSTRUCTIONS,
        }

    def _handle_tool_call(self, message_id: Any, params: Any) -> dict[str, Any]:
        if not isinstance(params, dict):
            return self._error(message_id, -32602, "Invalid params: expected an object")
        name = params.get("name")
        if not isinstance(name, str) or not name:
            return self._error(
                message_id, -32602, "Invalid params: tool name is required"
            )
        arguments = params.get("arguments", {})
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return self._error(
                message_id, -32602, "Invalid params: arguments must be an object"
            )
        try:
            data = self.call_tool(name, arguments)
        except StashError as exc:
            return self._tool_error(message_id, str(exc))
        except (TypeError, ValueError, KeyError) as exc:
            return self._tool_error(message_id, str(exc) or exc.__class__.__name__)
        except Exception as exc:
            print(f"{SERVER_NAME}: internal error in {name}: {exc}", file=sys.stderr)
            return self._tool_error(message_id, f"Internal error: {exc}")
        return {
            "jsonrpc": "2.0",
            "id": message_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(data, indent=2, ensure_ascii=False),
                    }
                ],
                "isError": False,
            },
        }

    def _tool_error(self, message_id: Any, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": message_id,
            "result": {
                "content": [{"type": "text", "text": message}],
                "isError": True,
            },
        }

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if name == "add_yarn":
            self._check_keys(
                arguments,
                {
                    "name",
                    "brand",
                    "weight",
                    "color",
                    "dye_lot",
                    "yardage_per_skein",
                    "skeins",
                    "grams_per_skein",
                    "fiber",
                    "location",
                    "notes",
                },
            )
            return self.store.add_yarn(
                name=self._required(arguments, "name"),
                weight=self._required(arguments, "weight"),
                color=self._required(arguments, "color"),
                yardage_per_skein=self._required(arguments, "yardage_per_skein"),
                brand=arguments.get("brand", ""),
                dye_lot=arguments.get("dye_lot", "unknown"),
                skeins=arguments.get("skeins", 1),
                grams_per_skein=arguments.get("grams_per_skein"),
                fiber=arguments.get("fiber", ""),
                location=arguments.get("location", ""),
                notes=arguments.get("notes", ""),
            )
        if name == "list_yarn":
            self._check_keys(
                arguments,
                {"weight", "color", "brand", "dye_lot", "min_yardage", "in_stock_only"},
            )
            items = self.store.list_yarn(
                weight=arguments.get("weight"),
                color=arguments.get("color"),
                brand=arguments.get("brand"),
                dye_lot=arguments.get("dye_lot"),
                min_yardage=arguments.get("min_yardage"),
                in_stock_only=self._boolean(
                    arguments.get("in_stock_only", False), "in_stock_only"
                ),
            )
            return {"count": len(items), "yarn": items}
        if name == "get_yarn":
            self._check_keys(arguments, {"yarn_id"})
            return self.store.get_yarn(self._required(arguments, "yarn_id"))
        if name == "adjust_yarn":
            self._check_keys(
                arguments, {"yarn_id", "delta_skeins", "set_skeins", "note"}
            )
            return self.store.adjust_yarn(
                yarn_id=self._required(arguments, "yarn_id"),
                delta_skeins=arguments.get("delta_skeins"),
                set_skeins=arguments.get("set_skeins"),
                note=arguments.get("note"),
            )
        if name == "add_project":
            self._check_keys(
                arguments,
                {
                    "name",
                    "pattern",
                    "status",
                    "yarn_ids",
                    "required_yardage",
                    "needle_ids",
                    "notes",
                },
            )
            return self.store.add_project(
                name=self._required(arguments, "name"),
                pattern=arguments.get("pattern", ""),
                status=arguments.get("status") or "planned",
                yarn_ids=arguments.get("yarn_ids"),
                required_yardage=arguments.get("required_yardage"),
                needle_ids=arguments.get("needle_ids"),
                notes=arguments.get("notes", ""),
            )
        if name == "set_project_status":
            self._check_keys(arguments, {"project_id", "status"})
            return self.store.set_project_status(
                project_id=self._required(arguments, "project_id"),
                status=self._required(arguments, "status"),
            )
        if name == "list_projects":
            self._check_keys(arguments, {"status"})
            items = self.store.list_projects(status=arguments.get("status"))
            return {"count": len(items), "projects": items}
        if name == "add_needle":
            self._check_keys(
                arguments,
                {
                    "size_mm",
                    "type",
                    "size_us",
                    "length_cm",
                    "material",
                    "quantity",
                    "notes",
                },
            )
            return self.store.add_needle(
                size_mm=self._required(arguments, "size_mm"),
                type=arguments.get("type") or "circular",
                size_us=arguments.get("size_us", ""),
                length_cm=arguments.get("length_cm"),
                material=arguments.get("material", ""),
                quantity=arguments.get("quantity", 1),
                notes=arguments.get("notes", ""),
            )
        if name == "list_needles":
            self._check_keys(arguments, {"type", "size_mm", "material"})
            items = self.store.list_needles(
                type=arguments.get("type"),
                size_mm=arguments.get("size_mm"),
                material=arguments.get("material"),
            )
            return {"count": len(items), "needles": items}
        if name == "what_can_i_make":
            return self._what_can_i_make(arguments)
        if name == "stash_summary":
            self._check_keys(arguments, set())
            return self.store.summary()
        raise StashError(
            f"Unknown tool '{name}'. Available tools: {', '.join(tool['name'] for tool in TOOLS)}"
        )

    def _what_can_i_make(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self._check_keys(arguments, {"yardage", "yarn_id", "weight"})
        yardage_arg = arguments.get("yardage")
        yarn_id = arguments.get("yarn_id")
        weight_arg = arguments.get("weight")
        if isinstance(yarn_id, str) and not yarn_id.strip():
            yarn_id = None
        if isinstance(yardage_arg, str) and not yardage_arg.strip():
            yardage_arg = None
        if isinstance(weight_arg, str) and not weight_arg.strip():
            weight_arg = None
        if (yardage_arg is None) == (yarn_id is None):
            raise StashError("Provide exactly one of yardage or yarn_id")
        if yarn_id is not None:
            if weight_arg is not None:
                raise StashError(
                    "Do not pass weight with yarn_id; the yarn already has a weight"
                )
            yarn = self.store.get_yarn(yarn_id)
            available = float(yarn["total_yardage"])
            weight = yarn["weight"]
            basis: dict[str, Any] = {
                "type": "stored_yarn",
                "yarn_id": yarn["id"],
                "name": yarn["name"],
                "brand": yarn["brand"],
                "color": yarn["color"],
                "dye_lot": yarn["dye_lot"],
                "skeins": yarn["skeins"],
            }
        else:
            if yardage_arg is None:
                raise StashError("yardage is required")
            if isinstance(yardage_arg, bool):
                raise StashError("yardage must be a number")
            try:
                available = float(yardage_arg)
            except (TypeError, ValueError) as exc:
                raise StashError("yardage must be a number") from exc
            if not math.isfinite(available) or available <= 0:
                raise StashError("yardage must be greater than zero")
            weight = normalize_weight(weight_arg) if weight_arg is not None else None
            basis = {"type": "yardage"}
        if available <= 0:
            return {
                "available_yardage": round(available, 1),
                "weight": weight if weight is not None else "any",
                "basis": basis,
                "projects": [],
                "note": YARDAGE_ESTIMATE_NOTE,
                "message": (
                    "This yarn has no yardage left. Adjust its skein count after you restock it, "
                    "or choose another yarn."
                ),
            }
        projects = projects_for_yardage(available, weight)
        result: dict[str, Any] = {
            "available_yardage": round(available, 1),
            "weight": weight if weight is not None else "any",
            "basis": basis,
            "projects": projects,
            "note": YARDAGE_ESTIMATE_NOTE,
        }
        if not projects:
            result["message"] = (
                "No catalog project fits this yardage at this weight. Try a smaller project, a "
                "lighter yarn weight, or hold the yarn double for a different gauge."
            )
        return result

    @staticmethod
    def _check_keys(arguments: dict[str, Any], allowed: set[str]) -> None:
        unknown = sorted(set(arguments) - allowed)
        if unknown:
            raise StashError(f"Unknown argument(s): {', '.join(unknown)}")

    @staticmethod
    def _required(arguments: dict[str, Any], key: str) -> Any:
        if key not in arguments or arguments[key] is None:
            raise StashError(f"{key} is required")
        return arguments[key]

    @staticmethod
    def _boolean(value: Any, field: str) -> bool:
        if value is None:
            return False
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"", "false", "0", "no"}:
                return False
            if lowered in {"true", "1", "yes"}:
                return True
        raise StashError(f"{field} must be true or false")

    @staticmethod
    def _error(message_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": message_id,
            "error": {"code": code, "message": message},
        }

    def serve(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        input_stream = stdin if stdin is not None else sys.stdin
        output_stream = stdout if stdout is not None else sys.stdout
        self.running = True
        for line in input_stream:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError as exc:
                response: Any = self._error(None, -32700, f"Parse error: {exc.msg}")
            else:
                if isinstance(message, list):
                    if not message:
                        response = self._error(
                            None, -32600, "Invalid Request: empty batch"
                        )
                    else:
                        responses = [self.handle_message(item) for item in message]
                        response = [item for item in responses if item is not None]
                        if not response:
                            response = None
                else:
                    response = self.handle_message(message)
            if response is not None:
                output_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
                output_stream.flush()
            if not self.running:
                break


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yarn-stash-mcp",
        description="Local stdio MCP server for a knitter's or crocheter's yarn stash.",
    )
    parser.add_argument(
        "--data",
        metavar="PATH",
        help="Path to the stash JSON file (default: $YARN_STASH_FILE or ~/.yarn-stash/stash.json).",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="Print the data file path to stderr."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    args = parser.parse_args(argv)
    try:
        store = StashStore(args.data)
    except StashError as exc:
        print(f"{SERVER_NAME}: {exc}", file=sys.stderr)
        return 1
    if args.verbose:
        print(f"{SERVER_NAME} {__version__} using {store.path}", file=sys.stderr)
    server = YarnStashServer(store)
    try:
        server.serve()
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
