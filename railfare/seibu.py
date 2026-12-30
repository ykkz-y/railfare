"""西武鉄道の普通旅客運賃を計算する。

条文は西武鉄道「旅客営業規則」のもの。
駅間の距離は data/seibu-distances.csv から読み込む。
多摩川線(武蔵境〜是政)は、西武のほかの線とつながっていない。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "西武鉄道",
    Path(__file__).parent.parent / "data" / "seibu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条: (何キロメートルまで, 運賃)
FARES = (
    (4, 170),
    (8, 210),
    (12, 250),
    (16, 290),
    (20, 330),
    (24, 370),
    (28, 410),
    (32, 450),
    (36, 490),
    (40, 530),
    (44, 560),
    (48, 600),
    (52, 630),
    (56, 660),
    (60, 690),
    (64, 710),
    (68, 740),
    (72, 760),
    (76, 790),
    (81, 800),
)

# 第70条の図の太線区間にある線。経路が2つ以上あるのは、この中だけ。
SHORTEST_ONLY = {"狭山線", "山口線", "西武園線", "国分寺線", "拝島線", "多摩湖線"}


@dataclass(frozen=True)
class SeibuFare(Fare):
    company = "西武鉄道"
    rulebook = "西武鉄道 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "西武の片道きっぷの学割は、計算していません。"
    route_note = (
        "所沢・国分寺・小平・西武球場前などの間に経路が2つ以上あるときも、"
        "いちばん短い経路で計算した同じ額です(第70条)。"
    )

    @property
    def child_yen(self) -> int:
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


@cache
def station_fare(origin: str, destination: str) -> SeibuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    length, steps = distance_steps(route, "第14条", "第68条")
    if any(section.line.name in SHORTEST_ONLY for section in route):
        steps.append(Step("第70条", "経路が2つ以上ある区間は、最も短い営業キロで計算する"))
    yen, more = table_fare(FARES, length, "第77条")
    return SeibuFare(yen, (*steps, *more), via(route), length, route)
