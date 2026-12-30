"""路線ごとの駅と、起点からの営業キロ。

営業キロは data/ の CSV から読み込む。出典は data/README.md を参照。
"""

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class Line:
    name: str
    stations: dict[str, Decimal]  # 駅名 → 起点からの営業キロ
    is_local: bool = False  # 地方交通線(別表第1号)なら True


@dataclass(frozen=True)
class Section:
    """1つの路線の中で乗る区間。"""

    line: Line
    origin: str
    destination: str

    @property
    def distance(self) -> Decimal:
        """第14条第2項: 発着区間の駅間の営業キロ。"""
        stations = self.line.stations
        return abs(stations[self.destination] - stations[self.origin])


def find_routes(origin: str, destination: str) -> list[tuple[Section, ...]]:
    """発駅から着駅まで、同じ駅を2度通らない経路をすべて求める。"""
    for station in (origin, destination):
        if not any(station in line.stations for line in LINES):
            raise ValueError(f"扱っていない駅です: {station}")
    if origin == destination:
        raise ValueError(f"発駅と着駅が同じです: {origin}")

    routes = []

    def walk(station: str, visited: tuple[str, ...], sections: tuple[Section, ...]) -> None:
        if station == destination:
            routes.append(sections)
            return
        for line, following in neighbors(station):
            if following not in visited:
                walk(following, (*visited, following), extend(sections, line, station, following))

    walk(origin, (origin,), ())
    if not routes:
        raise ValueError(f"経路が見つかりません: {origin} → {destination}")
    return routes


def via(route: tuple[Section, ...]) -> str:
    """経路の呼び名。乗り換える駅で表す。"""
    if len(route) == 1:
        return f"{route[0].line.name}のみ"
    return "・".join(section.destination for section in route[:-1]) + "経由"


def neighbors(station: str) -> list[tuple[Line, str]]:
    """隣の駅と、そこまでの路線。"""
    result = []
    for line in LINES:
        names = list(line.stations)
        if station in line.stations:
            i = names.index(station)
            result += [(line, names[k]) for k in (i - 1, i + 1) if 0 <= k < len(names)]
    return result


def extend(
    sections: tuple[Section, ...], line: Line, station: str, following: str
) -> tuple[Section, ...]:
    """1駅進む。同じ路線に乗り続けるなら、最後の区間を延ばす。"""
    if sections and sections[-1].line is line:
        return (*sections[:-1], Section(line, sections[-1].origin, following))
    return (*sections, Section(line, station, following))


# ---- 駅の営業キロのデータ ----

DISTANCES_CSV = Path(__file__).parent.parent / "data" / "kippu-navi-distances.csv"

# データでは、同じ名前の駅を区別するために印が付いている。
STATION_NAMES = {"（川）日進": "日進"}


def read_distances() -> dict[str, list[dict[str, str]]]:
    """データの路線名 → 駅の行(路線の順)。"""
    rows: dict[str, list[dict[str, str]]] = {}
    with DISTANCES_CSV.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            rows.setdefault(row["lineName"], []).append(row)
    return rows


def load_line(name: str, data_name: str, first: str, last: str) -> Line:
    """データの路線から first〜last の区間を取り出す。name は表示に使う通称。"""
    rows = DISTANCES[data_name]
    names = [STATION_NAMES.get(row["station"], row["station"]) for row in rows]
    section = slice(names.index(first), names.index(last) + 1)
    kinds = {row["classification"] for row in rows[section]}
    if kinds not in ({"幹線"}, {"地方交通線"}):
        raise ValueError(f"{name}の幹線・地方交通線の区別を決められません: {kinds}")
    stations = {
        station: Decimal(row["eigyoDeciKm"]).scaleb(-1)  # データの単位は 0.1 km
        for station, row in zip(names[section], rows[section])
    }
    return Line(name, stations, is_local=kinds == {"地方交通線"})


DISTANCES = read_distances()

# ---- 扱う路線 ----
# 路線を足すときは、ここにない近道が抜けないかを確かめる。抜けると高い運賃を答えてしまう。

KAWAGOE = load_line("川越線", "川越線", "大宮", "高麗川")
TAKASAKI = load_line("高崎線", "高崎線", "大宮", "高崎")

# 金子より八王子側は、拝島経由などの近道が抜けるため入れていない。
HACHIKO = load_line("八高線", "八高線", "金子", "倉賀野")

# 大宮・南浦和・武蔵浦和を結ぶ輪の部分だけ。輪の外は、赤羽経由などの近道が抜ける。
KEIHIN_TOHOKU = load_line("京浜東北線", "東北本線", "南浦和", "大宮")
SAIKYO = load_line("埼京線", "東北本線４", "武蔵浦和", "大宮")
MUSASHINO = load_line("武蔵野線", "武蔵野線", "武蔵浦和", "南浦和")

LINES = (KAWAGOE, TAKASAKI, HACHIKO, KEIHIN_TOHOKU, SAIKYO, MUSASHINO)
