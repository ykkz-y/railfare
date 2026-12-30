"""京王電鉄の普通旅客運賃を計算する。

条文は京王電鉄「旅客営業規則」のもの。
駅間の距離は data/keio-distances.csv から読み込む。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "京王電鉄",
    Path(__file__).parent.parent / "data" / "keio-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条: (何キロメートルまで, 運賃)
FARES = (
    (4, 140),
    (6, 160),
    (9, 190),
    (12, 210),
    (15, 230),
    (19, 280),
    (24, 320),
    (30, 360),
    (37, 390),
    (44, 410),
    (52, 430),
)


@dataclass(frozen=True)
class KeioFare(Fare):
    company = "京王電鉄"
    rulebook = "京王電鉄 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "京王の片道きっぷの学割は、計算していません。"
    route_note = "京王の中では、この経路だけです。"

    @property
    def child_yen(self) -> int:
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


@cache
def station_fare(origin: str, destination: str) -> KeioFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    length, steps = distance_steps(route, "第14条・別表第1号", "第68条")
    yen, more = table_fare(FARES, length, "第77条")
    return KeioFare(yen, (*steps, *more), via(route), length, route)
