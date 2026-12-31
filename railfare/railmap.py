"""画面の路線図に使う、駅の位置と路線。

駅の位置は data/station-positions.csv(国土交通省の国土数値情報から作成)。
都心の駅が重ならないように、中心から遠いほど縮めて描く。
"""

import csv
import math
from functools import cache
from pathlib import Path

from . import routes
from .transfer import COMPANIES, KEYS, NAMES, PLACES, Jr
from .waypoints import CHANGES

POSITIONS_CSV = Path(__file__).parent.parent / "data" / "station-positions.csv"
LAYOUT_CSV = Path(__file__).parent.parent / "data" / "station-layout.csv"
CENTER = (35.6825, 139.7528)  # 都心
NEAR_KM = 6.0  # 中心からこのくらいまでは、ほぼ距離のとおりに描く
KM_PER_LAT = 111.0

LINE_COLORS = {
    "銀座線": "#f0941f",
    "丸ノ内線": "#e0303f",
    "丸ノ内線(中野坂上・方南町間)": "#e0303f",
    "日比谷線": "#8f979c",
    "東西線": "#0f9fc9",
    "千代田線": "#1fa45b",
    "有楽町線": "#b79a4e",
    "半蔵門線": "#8a76c4",
    "南北線": "#12a99b",
    "副都心線": "#99603a",
    "浅草線": "#e4604f",
    "三田線": "#2a6cb5",
    "新宿線": "#7fae3c",
    "大江戸線": "#b52a6a",
    "大江戸線(新宿・光が丘間)": "#b52a6a",
}
COMPANY_COLORS = {
    "jr": "#1c2540",
    "tokyu": "#cf2438",
    "keikyu": "#1b9ad6",
    "odakyu": "#3f7fd0",
    "keio": "#c9317f",
    "seibu": "#d9a400",
    "keisei": "#2f58a8",
    "sotetsu": "#e07b2a",
    "tobu": "#4a56a6",
    "tx": "#23479b",
    "yokohama": "#2a8fc4",
    "minatomirai": "#5a4fa2",
    "saitama": "#2f9e8f",
    "toyo": "#3aa66a",
    "tama": "#ef8a3c",
    "yurikamome": "#3f6fb5",
    "rinkai": "#1f8ea8",
    "monorail": "#4c7a3f",
}
KEY = {company: key for key, company in KEYS.items()}
PLACE_NAMES = {(station, company): name for name, (station, owners) in PLACES.items() for company in owners}


def place(station: str, company) -> str:
    """路線図の上の駅の呼び名。同じ名前で場所の違う駅は、「大和(水戸線)」のように区別する。"""
    return PLACE_NAMES.get((station, company), station)


def company_lines(company):
    return routes.LINES if company is Jr else company.LINES


def project(lat: float, lon: float) -> tuple[float, float]:
    """緯度と経度を、図の上の位置(右、下)にする。"""
    x = (lon - CENTER[1]) * KM_PER_LAT * math.cos(math.radians(CENTER[0]))
    y = (CENTER[0] - lat) * KM_PER_LAT
    far = math.hypot(x, y)
    scale = math.asinh(far / NEAR_KM) * NEAR_KM / far if far else 1.0
    return x * scale, y * scale


@cache
def positions() -> dict[tuple[str, str], tuple[float, float]]:
    """(会社の記号, 駅名) → 緯度、経度。"""
    with POSITIONS_CSV.open(encoding="utf-8", newline="") as file:
        return {
            (row["company"], row["station"]): (float(row["lat"]), float(row["lon"]))
            for row in csv.DictReader(file)
        }


@cache
def layout() -> dict[str, tuple[float, float]]:
    """デフォルメした図での、駅の置き場所(右、下)。deform.py で作る。"""
    with LAYOUT_CSV.open(encoding="utf-8", newline="") as file:
        return {row["station"]: (float(row["x"]), float(row["y"])) for row in csv.DictReader(file)}


@cache
def walks() -> list[tuple[str, str]]:
    """歩いて乗り換える、名前の違う駅の組。"""
    pairs = [
        ((company, station), other)
        for company in COMPANIES
        for station in company.STATIONS
        for other in (
            *CHANGES.get((company, station), ()),
            *((company, name) for name in company.linked(station)),
        )
    ]
    named = {
        tuple(sorted((place(station, company), place(other_station, other))))
        for (company, station), (other, other_station) in pairs
    }
    return sorted(pair for pair in named if pair[0] != pair[1])


@cache
def railmap() -> dict:
    """路線図に描く駅と路線。x, y は実際に近い図、dx, dy はデフォルメした図の位置。"""
    drawing = real_map()
    placed = layout()
    stations = {
        name: {**stop, "dx": placed[name][0], "dy": placed[name][1]}
        for name, stop in drawing["stations"].items()
    }
    return {"stations": stations, "lines": drawing["lines"], "walks": walks()}


@cache
def real_map() -> dict:
    """実際に近い図の、駅と路線。"""
    where = positions()
    found: dict[str, dict] = {}
    lines = []
    for company in COMPANIES:
        key = KEY[company]
        for line in company_lines(company):
            for station, kana in line.kana.items():
                stop = found.setdefault(
                    place(station, company), {"kana": kana, "at": {}, "companies": [], "lines": 0}
                )
                stop["at"][key] = where[key, station]
                stop["lines"] += 1
                if NAMES[company] not in stop["companies"]:
                    stop["companies"].append(NAMES[company])
            lines.append(
                {
                    "name": line.name,
                    "company": NAMES[company],
                    "jr": company is Jr,
                    "color": LINE_COLORS.get(line.name) if key in ("metro", "toei") else COMPANY_COLORS[key],
                    "stops": [place(station, company) for station in line.stations],
                }
            )
    stations = {}
    for name, stop in found.items():
        points = list(stop["at"].values())
        x, y = project(*(sum(axis) / len(points) for axis in zip(*points)))
        stations[name] = {
            "x": round(x, 3),
            "y": round(y, 3),
            "kana": stop["kana"],
            "companies": stop["companies"],
            "lines": stop["lines"],
        }
    return {"stations": stations, "lines": lines}
