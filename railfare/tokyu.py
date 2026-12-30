"""東急電鉄の普通旅客運賃を計算する。

旅客営業規則の本文は自動取得できないため、公式サイトの「運賃について」と、
そこにある営業粁程表・普通運賃表をもとにしている。
駅間の距離は data/tokyu-distances.csv から読み込む。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km
from .subway import Network, half_rounded_up, via

NETWORK = Network(
    "東急電鉄",
    Path(__file__).parent.parent / "data" / "tokyu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# (何キロメートルまで, 運賃)
FARES = (
    (3, 140),
    (7, 180),
    (11, 230),
    (15, 250),
    (20, 290),
    (25, 310),
    (30, 350),
    (35, 390),
    (40, 430),
    (45, 470),
    (50, 500),
    (56, 540),
)

# 均一運賃の路線。ほかの線と続けて乗るときも、別々に計算して足す。
FLAT_FARES = {"こどもの国線": 160, "世田谷線": 160}

# 新綱島・新横浜間に乗るときの加算運賃。新横浜は端の駅なので、発着駅のときだけ通る。
SURCHARGE_STATION = "新横浜"
SURCHARGE = 70


@dataclass(frozen=True)
class TokyuFare(Fare):
    child: int = 0

    company = "東急電鉄"
    rulebook = "東急電鉄の公式サイト「運賃について」"
    child_rule = "大人の半額、10円未満切り上げ"
    student_note = "東急の片道きっぷの学割は、計算していません。"
    route_note = "運賃の計算に使う、最も短い経路です。どの経路で行っても運賃は変わりません。"

    @property
    def child_yen(self) -> int:
        return self.child

    @property
    def student_yen(self) -> None:
        return None


@cache
def station_fare(origin: str, destination: str) -> TokyuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    steps = [
        Step("営業キロ程", f"{s.line.name} {s.origin} → {s.destination} {s.distance} km")
        for s in route
    ]
    parts = []
    ordinary = tuple(s for s in route if s.line.name not in FLAT_FARES)
    if ordinary:
        length = sum(section.distance for section in ordinary)
        km = round_up_km(length)
        yen = next(yen for longest, yen in FARES if km <= longest)
        steps.append(Step("最短経路", f"最も短い経路({via(ordinary)}) {length} km"))
        steps.append(Step("端数計算", f"{length} km → {km} km"))
        steps.append(Step("普通運賃表", f"{km} km の運賃 {yen} 円"))
        if SURCHARGE_STATION in (origin, destination):
            steps.append(
                Step(
                    "加算運賃",
                    f"新綱島〜新横浜に乗るので {yen} 円 + {SURCHARGE} 円 = {yen + SURCHARGE} 円",
                )
            )
            yen += SURCHARGE
        parts.append(yen)
    for section in route:
        if section.line.name in FLAT_FARES:
            yen = FLAT_FARES[section.line.name]
            steps.append(Step("均一運賃", f"{section.line.name}の運賃 {yen} 円"))
            parts.append(yen)
    if len(parts) > 1:
        amounts = " + ".join(f"{yen} 円" for yen in parts)
        steps.append(Step("路線別の計算", f"別々に計算して足す {amounts} = {sum(parts)} 円"))
    return TokyuFare(
        sum(parts),
        tuple(steps),
        via(route),
        sum(section.distance for section in route),
        route,
        child=sum(half_rounded_up(yen) for yen in parts),
    )
