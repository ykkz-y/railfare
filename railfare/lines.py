"""路線ごとの駅と、起点からの営業キロ。

数値を変えるときは、必ず公的な資料の原文から写すこと。出典は README を参照。
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Line:
    name: str
    stations: dict[str, Decimal]  # 駅名 → 起点からの営業キロ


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


def find_route(origin: str, destination: str) -> tuple[Section, ...]:
    """発駅から着駅までの経路を求める。乗り換えは1回まで。"""
    for station in (origin, destination):
        if not any(station in line.stations for line in LINES):
            raise ValueError(f"扱っていない駅です: {station}")
    if origin == destination:
        raise ValueError(f"発駅と着駅が同じです: {origin}")

    for line in LINES:
        if origin in line.stations and destination in line.stations:
            return (Section(line, origin, destination),)

    for first in LINES:
        for second in LINES:
            if origin in first.stations and destination in second.stations:
                for junction in first.stations:
                    if junction in second.stations:
                        return (
                            Section(first, origin, junction),
                            Section(second, junction, destination),
                        )
    raise ValueError(f"経路が見つかりません: {origin} → {destination}")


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

LINES = (KAWAGOE, TAKASAKI)
