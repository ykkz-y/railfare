"""路線ごとの駅と、起点からの営業キロ。

数値を変えるときは、必ず公的な資料の原文から写すこと。出典は README を参照。
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Line:
    name: str
    stations: dict[str, Decimal]  # 駅名 → 起点からの営業キロ

    def distance(self, origin: str, destination: str) -> Decimal:
        """第14条第2項: 発着区間の駅間の営業キロ。"""
        for station in (origin, destination):
            if station not in self.stations:
                raise ValueError(f"{self.name}にない駅です: {station}")
        if origin == destination:
            raise ValueError(f"発駅と着駅が同じです: {origin}")
        return abs(self.stations[destination] - self.stations[origin])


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
