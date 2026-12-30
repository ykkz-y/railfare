"""小田急電鉄の普通旅客運賃を計算する。

条文は小田急電鉄「旅客営業規則」のもの。
駅間の距離は data/odakyu-distances.csv から読み込む。
"""

from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Fare, Step
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "小田急電鉄",
    Path(__file__).parent.parent / "data" / "odakyu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条・別表第1号ロ: (何キロメートルまで, バリアフリー料金を足す前の運賃)
FARES = (
    (3, 130),
    (6, 160),
    (9, 190),
    (13, 220),
    (17, 260),
    (21, 290),
    (25, 320),
    (29, 350),
    (33, 380),
    (37, 420),
    (41, 470),
    (46, 510),
    (51, 550),
    (56, 600),
    (61, 640),
    (66, 690),
    (71, 740),
    (76, 790),
    (81, 840),
    (83, 900),
)
BARRIER_FREE = 10

# 第14条第2項: 江ノ島線と、小田急相模原から先の小田原線の間は、相模大野駅ではなく
# 相模大野分岐点を通る営業キロで計算する。その差(分岐点と駅の間の往復)。
JUNCTION_KM = Decimal("0.4")


@dataclass(frozen=True)
class OdakyuFare(Fare):
    company = "小田急電鉄"
    rulebook = "小田急電鉄 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "小田急の片道きっぷの学割は、計算していません。"
    route_note = "小田急の中では、この経路だけです。"

    @property
    def child_yen(self) -> int:
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


def by_junction(route) -> bool:
    """江ノ島線と、小田急相模原から先の小田原線を続けて乗るか。"""
    west = LINES[0].stations["相模大野"]
    return any(section.line.name == "江ノ島線" for section in route) and any(
        section.line.name == "小田原線" and section.line.stations[end] > west
        for section in route
        for end in (section.origin, section.destination)
    )


@cache
def station_fare(origin: str, destination: str) -> OdakyuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    length, steps = distance_steps(route, "第14条", "第68条")
    if by_junction(route):
        text = f"相模大野分岐点を通る営業キロ {length} − {JUNCTION_KM} = {length - JUNCTION_KM} km"
        steps.append(Step("第14条第2項", text))
        length -= JUNCTION_KM
    yen, more = table_fare(FARES, length, "第77条・別表第1号ロ")
    total = yen + BARRIER_FREE
    text = f"鉄道駅バリアフリー料金 {yen} 円 + {BARRIER_FREE} 円 = {total} 円"
    steps += [*more, Step("第66条・第130条", text)]
    return OdakyuFare(total, tuple(steps), via(route), length, route)
