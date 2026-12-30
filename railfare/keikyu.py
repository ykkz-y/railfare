"""京急電鉄(京浜急行電鉄)の普通旅客運賃を計算する。

条文は京浜急行電鉄「旅客営業規則」のもの。
駅間の距離は data/keikyu-distances.csv から読み込む。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km
from .subway import Network, half_rounded_up, via

NETWORK = Network(
    "京急電鉄",
    Path(__file__).parent.parent / "data" / "keikyu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条: (何キロメートルまで, 運賃)
FARES = (
    (3, 150),
    (6, 180),
    (10, 230),
    (15, 280),
    (20, 320),
    (25, 350),
    (30, 410),
    (35, 460),
    (40, 510),
    (45, 570),
    (50, 620),
    (55, 670),
    (60, 710),
    (65, 740),
    (67, 740),
)

# 第78条: 特定の区間の運賃。
SPECIFIC_FARES = {
    frozenset((a, b)): yen
    for starts, ends, yen in (
        (("品川",), ("六郷土手", "京急川崎"), 240),
        (("北品川", "新馬場"), ("京急川崎",), 240),
        (("京急川崎",), ("横浜",), 240),
        (("品川",), ("京急東神奈川", "神奈川", "横浜"), 320),
        (("北品川", "新馬場"), ("神奈川", "横浜"), 320),
    )
    for a in starts
    for b in ends
}

# 第79条・第80条: 天空橋から先に乗るときの加算運賃と、空港の3駅の間の特定の額。
TERMINAL_3, TERMINALS_1_2 = "羽田空港第3ターミナル", "羽田空港第1・第2ターミナル"
AIRPORT = {TERMINAL_3, TERMINALS_1_2}
SURCHARGE = 50
AIRPORT_FARES = {
    frozenset(("天空橋", TERMINALS_1_2)): 180,
    frozenset((TERMINALS_1_2, TERMINAL_3)): 150,
    frozenset(("天空橋", TERMINAL_3)): 150,
}


@dataclass(frozen=True)
class KeikyuFare(Fare):
    company = "京急電鉄"
    rulebook = "京浜急行電鉄 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "京急の片道きっぷに、学割はありません。"
    route_note = "京急の中では、この経路だけです。"

    @property
    def child_yen(self) -> int:
        """第74条・第80条第3項: 小児の運賃。加算運賃を入れた大人の運賃の半額。"""
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


@cache
def station_fare(origin: str, destination: str) -> KeikyuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    pair = frozenset((origin, destination))
    route = NETWORK.shortest_route(origin, destination)
    steps = [
        Step("第14条", f"{s.line.name} {s.origin} → {s.destination} 営業キロ程 {s.distance} km")
        for s in route
    ]
    length = sum(section.distance for section in route)
    if len(route) > 1:
        steps.append(Step("第68条", f"{via(route)}で通算したキロ程 {length} km"))
    if pair in AIRPORT_FARES:
        yen = AIRPORT_FARES[pair]
        steps.append(Step("第80条第2項", f"{origin}・{destination}間の特定の額 {yen} 円"))
    elif pair in SPECIFIC_FARES:
        yen = SPECIFIC_FARES[pair]
        steps.append(Step("第78条", f"{origin}・{destination}間の特定の額 {yen} 円"))
    else:
        km = round_up_km(length)
        yen = next(yen for longest, yen in FARES if km <= longest)
        steps.append(Step("第8条", f"{length} km → {km} km"))
        steps.append(Step("第77条", f"{km} km の運賃 {yen} 円"))
        if pair & AIRPORT:
            text = f"天空橋から先の加算運賃 {yen} 円 + {SURCHARGE} 円 = {yen + SURCHARGE} 円"
            steps.append(Step("第79条・第80条第1項", text))
            yen += SURCHARGE
    return KeikyuFare(yen, tuple(steps), via(route), length, route)
