from __future__ import annotations

import math
from typing import Any

GENERAL_PROJECTS: list[dict[str, Any]] = [
    {
        "name": "Baby hat",
        "category": "accessory",
        "min_yardage": 80,
        "max_yardage": 120,
    },
    {
        "name": "Adult hat",
        "category": "accessory",
        "min_yardage": 150,
        "max_yardage": 250,
    },
    {
        "name": "Fingerless mitts",
        "category": "accessory",
        "min_yardage": 150,
        "max_yardage": 250,
    },
    {
        "name": "Mittens",
        "category": "accessory",
        "min_yardage": 200,
        "max_yardage": 350,
    },
    {"name": "Cowl", "category": "accessory", "min_yardage": 200, "max_yardage": 400},
    {"name": "Scarf", "category": "accessory", "min_yardage": 350, "max_yardage": 550},
    {"name": "Socks", "category": "accessory", "min_yardage": 350, "max_yardage": 500},
    {"name": "Shawl", "category": "accessory", "min_yardage": 500, "max_yardage": 900},
    {
        "name": "Baby blanket",
        "category": "home",
        "min_yardage": 1000,
        "max_yardage": 1600,
    },
    {
        "name": "Sweater",
        "category": "garment",
        "min_yardage": 1000,
        "max_yardage": 1800,
    },
    {
        "name": "Cardigan",
        "category": "garment",
        "min_yardage": 1200,
        "max_yardage": 2000,
    },
    {
        "name": "Throw blanket",
        "category": "home",
        "min_yardage": 1500,
        "max_yardage": 2500,
    },
]

PROJECT_CATALOG: dict[str, list[dict[str, Any]]] = {
    "lace": [
        {
            "name": "Fingerless mitts",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 350,
        },
        {
            "name": "Lightweight scarf",
            "category": "accessory",
            "min_yardage": 300,
            "max_yardage": 500,
        },
        {
            "name": "Lace shawl",
            "category": "accessory",
            "min_yardage": 600,
            "max_yardage": 1200,
        },
        {
            "name": "Sheer top",
            "category": "garment",
            "min_yardage": 800,
            "max_yardage": 1400,
        },
        {
            "name": "Christening shawl",
            "category": "accessory",
            "min_yardage": 1200,
            "max_yardage": 2000,
        },
    ],
    "fingering": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 300,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 250,
            "max_yardage": 400,
        },
        {
            "name": "Socks",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 450,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 550,
        },
        {
            "name": "Shawl",
            "category": "accessory",
            "min_yardage": 600,
            "max_yardage": 900,
        },
        {
            "name": "Baby blanket",
            "category": "home",
            "min_yardage": 1200,
            "max_yardage": 1800,
        },
        {
            "name": "Lightweight sweater",
            "category": "garment",
            "min_yardage": 1200,
            "max_yardage": 1800,
        },
    ],
    "sport": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 300,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 250,
            "max_yardage": 400,
        },
        {
            "name": "Socks",
            "category": "accessory",
            "min_yardage": 300,
            "max_yardage": 400,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 500,
        },
        {
            "name": "Baby blanket",
            "category": "home",
            "min_yardage": 1000,
            "max_yardage": 1600,
        },
        {
            "name": "Light sweater",
            "category": "garment",
            "min_yardage": 1100,
            "max_yardage": 1700,
        },
    ],
    "dk": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 300,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 350,
        },
        {
            "name": "Socks",
            "category": "accessory",
            "min_yardage": 300,
            "max_yardage": 400,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 500,
        },
        {
            "name": "Shawl",
            "category": "accessory",
            "min_yardage": 450,
            "max_yardage": 700,
        },
        {
            "name": "Baby blanket",
            "category": "home",
            "min_yardage": 1000,
            "max_yardage": 1500,
        },
        {
            "name": "Sweater",
            "category": "garment",
            "min_yardage": 1000,
            "max_yardage": 1600,
        },
        {
            "name": "Cardigan",
            "category": "garment",
            "min_yardage": 1100,
            "max_yardage": 1800,
        },
    ],
    "worsted": [
        {
            "name": "Fingerless mitts",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 300,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 350,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 500,
        },
        {
            "name": "Shawl",
            "category": "accessory",
            "min_yardage": 400,
            "max_yardage": 700,
        },
        {
            "name": "Baby blanket",
            "category": "home",
            "min_yardage": 1000,
            "max_yardage": 1500,
        },
        {
            "name": "Sweater",
            "category": "garment",
            "min_yardage": 1000,
            "max_yardage": 1800,
        },
        {
            "name": "Cardigan",
            "category": "garment",
            "min_yardage": 1200,
            "max_yardage": 2000,
        },
        {
            "name": "Throw blanket",
            "category": "home",
            "min_yardage": 1500,
            "max_yardage": 2500,
        },
    ],
    "aran": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 300,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 350,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 350,
            "max_yardage": 500,
        },
        {
            "name": "Sweater",
            "category": "garment",
            "min_yardage": 1100,
            "max_yardage": 1900,
        },
        {
            "name": "Cardigan",
            "category": "garment",
            "min_yardage": 1300,
            "max_yardage": 2100,
        },
        {
            "name": "Throw blanket",
            "category": "home",
            "min_yardage": 1800,
            "max_yardage": 2800,
        },
    ],
    "bulky": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 120,
            "max_yardage": 200,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 180,
            "max_yardage": 280,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 300,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 250,
            "max_yardage": 450,
        },
        {
            "name": "Sweater",
            "category": "garment",
            "min_yardage": 900,
            "max_yardage": 1500,
        },
        {
            "name": "Cardigan",
            "category": "garment",
            "min_yardage": 1100,
            "max_yardage": 1700,
        },
        {
            "name": "Throw blanket",
            "category": "home",
            "min_yardage": 1500,
            "max_yardage": 2500,
        },
    ],
    "super-bulky": [
        {
            "name": "Hat",
            "category": "accessory",
            "min_yardage": 100,
            "max_yardage": 180,
        },
        {
            "name": "Mittens",
            "category": "accessory",
            "min_yardage": 150,
            "max_yardage": 250,
        },
        {
            "name": "Cowl",
            "category": "accessory",
            "min_yardage": 120,
            "max_yardage": 250,
        },
        {
            "name": "Scarf",
            "category": "accessory",
            "min_yardage": 200,
            "max_yardage": 350,
        },
        {
            "name": "Sweater",
            "category": "garment",
            "min_yardage": 800,
            "max_yardage": 1300,
        },
        {
            "name": "Throw blanket",
            "category": "home",
            "min_yardage": 1200,
            "max_yardage": 2000,
        },
    ],
}


def catalog_for_weight(weight: str | None) -> list[dict[str, Any]]:
    if weight is None:
        return [dict(item) for item in GENERAL_PROJECTS]
    try:
        entries = PROJECT_CATALOG[weight]
    except KeyError as exc:
        raise ValueError(f"Unknown yarn weight: {weight}") from exc
    return [dict(item) for item in entries]


def projects_for_yardage(
    yardage: float, weight: str | None = None
) -> list[dict[str, Any]]:
    if not math.isfinite(yardage) or yardage <= 0:
        raise ValueError("yardage must be a finite number greater than zero")
    results: list[dict[str, Any]] = []
    for item in catalog_for_weight(weight):
        minimum = float(item["min_yardage"])
        maximum = float(item["max_yardage"])
        if yardage < minimum:
            continue
        fit = "comfortable" if yardage >= maximum else "tight"
        results.append(
            {
                "name": item["name"],
                "category": item["category"],
                "min_yardage": item["min_yardage"],
                "max_yardage": item["max_yardage"],
                "fit": fit,
                "headroom_yardage": round(max(0.0, yardage - maximum), 1),
            }
        )
    results.sort(key=lambda item: (-item["min_yardage"], item["name"]))
    return results
