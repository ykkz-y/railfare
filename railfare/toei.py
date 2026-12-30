"""東京都地下高速電車(都営地下鉄)の普通旅客運賃を計算する。

条文は「東京都地下高速電車旅客営業規程」のもの。
駅間の距離は data/toei-subway-distances.csv から読み込む。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km
from .subway import Network, half_rounded_up, via

NETWORK = Network(
    "都営地下鉄",
    Path(__file__).parent.parent / "data" / "toei-subway-distances.csv",
    linked=(("東日本橋", "馬喰横山"),),  # 第14条の4第2項
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第15条第1項: (何キロメートルまで, 運賃)
FARES = ((4, 180), (9, 220), (15, 280), (21, 330), (27, 380), (46, 430))

# 第15条第2項: 東京メトロ南北線と線路を共用する区間の運賃。
SHARED_STATIONS = {"目黒", "白金台", "白金高輪"}
SHARED_FARE = 180


@dataclass(frozen=True)
class ToeiFare(Fare):
    company = "都営地下鉄"
    rulebook = "東京都地下高速電車旅客営業規程"
    child_rule = "第14条の6: 大人の半額、10円未満切り上げ"
    student_note = "都営地下鉄の片道きっぷに、学割はありません。"
    route_note = "運賃の計算に使う、最も短い経路です。どの経路で行っても運賃は変わりません(第14条の4)。"

    @property
    def child_yen(self) -> int:
        """第14条の6: 小児の運賃。大人の運賃の5割で、10円未満を切り上げる。"""
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


@cache
def station_fare(origin: str, destination: str) -> ToeiFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    steps = [
        Step("第13条の2", f"{s.line.name} {s.origin} → {s.destination} 営業キロ程 {s.distance} km")
        for s in route
    ]
    length = sum(section.distance for section in route)
    steps.append(Step("第14条の4第1項", f"最も短い経路({via(route)}) {length} km"))
    if {origin, destination} <= SHARED_STATIONS:
        yen = SHARED_FARE
        steps.append(Step("第15条第2項", f"東京メトロ南北線との共用区間の運賃 {yen} 円"))
    else:
        km = round_up_km(length)
        yen = next(yen for longest, yen in FARES if km <= longest)
        steps.append(Step("第7条の2", f"{length} km → {km} km"))
        steps.append(Step("第15条第1項", f"{km} km の運賃 {yen} 円"))
    return ToeiFare(yen, tuple(steps), via(route), length, route)
