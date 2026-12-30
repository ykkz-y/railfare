"""路線ごとの駅と、起点からの営業キロ。

数値を変えるときは、必ず公的な資料の原文から写すこと。出典は README を参照。
"""

from dataclasses import dataclass
from decimal import Decimal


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
    routes = [route for route in routes if not is_missing_shortcut(route)]
    if not routes:
        raise ValueError(f"駅の資料がそろっていないため計算できません: {origin} → {destination}")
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


def is_missing_shortcut(route: tuple[Section, ...]) -> bool:
    """高崎線と八高線の両方を通る経路か。

    実際には倉賀野でつながるが、駅の資料が未入手。遠回りの大宮経由だけで答えないように除く。
    """
    used = [section.line for section in route]
    return TAKASAKI in used and HACHIKO in used


# 川越線。規則の別表第1号(地方交通線)に載っていないので幹線。
KAWAGOE = Line(
    "川越線",
    {
        "大宮": Decimal("0.0"),
        "日進": Decimal("3.7"),
        "西大宮": Decimal("6.3"),
        "指扇": Decimal("7.7"),
        "南古谷": Decimal("12.4"),
        "川越": Decimal("16.1"),
        "西川越": Decimal("18.7"),
        "的場": Decimal("20.9"),
        "笠幡": Decimal("23.8"),
        "武蔵高萩": Decimal("27.0"),
        "高麗川": Decimal("30.6"),
    },
)

# 高崎線。別表第1号に載っていないので幹線。神保原より先(新町・倉賀野・高崎)は資料が未入手。
TAKASAKI = Line(
    "高崎線",
    {
        "大宮": Decimal("0.0"),
        "宮原": Decimal("4.0"),
        "上尾": Decimal("8.2"),
        "北上尾": Decimal("9.9"),
        "桶川": Decimal("11.8"),
        "北本": Decimal("16.4"),
        "鴻巣": Decimal("20.0"),
        "北鴻巣": Decimal("24.3"),
        "吹上": Decimal("27.3"),
        "行田": Decimal("29.6"),
        "熊谷": Decimal("34.4"),
        "籠原": Decimal("41.0"),
        "深谷": Decimal("45.8"),
        "岡部": Decimal("50.1"),
        "本庄": Decimal("55.7"),
        "神保原": Decimal("59.7"),
    },
)

# 八高線。別表第1号に載っている地方交通線。営業キロは八王子から。
# 金子より八王子側と、丹荘より倉賀野側の駅は資料が未入手。
HACHIKO = Line(
    "八高線",
    {
        "金子": Decimal("20.5"),
        "東飯能": Decimal("25.6"),
        "高麗川": Decimal("31.1"),
        "毛呂": Decimal("36.9"),
        "越生": Decimal("39.6"),
        "明覚": Decimal("44.8"),
        "小川町": Decimal("52.8"),
        "竹沢": Decimal("56.3"),
        "折原": Decimal("60.3"),
        "寄居": Decimal("63.9"),
        "用土": Decimal("68.4"),
        "松久": Decimal("71.1"),
        "児玉": Decimal("75.9"),
        "丹荘": Decimal("80.0"),
    },
    is_local=True,
)

# 以下の3つは、大宮・南浦和・武蔵浦和を結ぶ輪の部分だけ。どれも幹線。
# 輪の外の駅を足すと、赤羽経由など、ここにない近道が抜けてしまう。
KEIHIN_TOHOKU = Line(
    "京浜東北線",
    {
        "南浦和": Decimal("22.5"),
        "浦和": Decimal("24.2"),
        "北浦和": Decimal("26.0"),
        "与野": Decimal("27.6"),
        "さいたま新都心": Decimal("28.7"),
        "大宮": Decimal("30.3"),
    },
)

SAIKYO = Line(
    "埼京線",
    {
        "武蔵浦和": Decimal("20.9"),
        "中浦和": Decimal("22.1"),
        "南与野": Decimal("23.8"),
        "与野本町": Decimal("25.4"),
        "北与野": Decimal("26.5"),
        "大宮": Decimal("28.3"),
    },
)

MUSASHINO = Line(
    "武蔵野線",
    {
        "武蔵浦和": Decimal("29.8"),
        "南浦和": Decimal("31.7"),
    },
)

LINES = (KAWAGOE, TAKASAKI, HACHIKO, KEIHIN_TOHOKU, SAIKYO, MUSASHINO)
