"""相模鉄道(相鉄)の普通旅客運賃を計算する。

条文は相模鉄道「旅客営業規則」のもの。
駅間の距離は data/sotetsu-distances.csv から読み込む。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step
from .routes import Route
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "相模鉄道",
    Path(__file__).parent.parent / "data" / "sotetsu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条・別表第1号: (何キロメートルまで, 運賃)
FARES = ((3, 150), (7, 180), (11, 200), (15, 240), (19, 270), (23, 290), (26, 320))
BARRIER_FREE = 10


@dataclass(frozen=True)
class SotetsuFare(Fare):
    company = "相模鉄道"
    rulebook = "相模鉄道 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "相鉄の片道きっぷの学割は、計算していません。"
    route_note = "相鉄の中では、この経路だけです。"

    @property
    def child_yen(self) -> int:
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


def surcharges(route: Route) -> list[tuple[str, int]]:
    """別表第1号ただし書き: いずみ野線と相鉄新横浜線の、区間ごとの加算額。"""
    found = []
    for section in route:
        stations = section.line.stations
        start, end = sorted((stations[section.origin], stations[section.destination]))
        if section.line.name == "いずみ野線":
            boundary = stations["いずみ中央"]
            if start < boundary:
                km = min(end, boundary) - start
                found.append(("二俣川〜いずみ中央間", 20 if km <= 6 else 40))
            if end > boundary:
                found.append(("いずみ中央〜湘南台間", 30))
        elif section.line.name == "相鉄新横浜線":
            boundary = stations["羽沢横浜国大"]
            if start < boundary:
                found.append(("西谷〜羽沢横浜国大間", 30))
            if end > boundary:
                found.append(("羽沢横浜国大〜新横浜間", 40))
    return found


@cache
def station_fare(origin: str, destination: str) -> SotetsuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    length, steps = distance_steps(route, "第14条", "第68条")
    yen, more = table_fare(FARES, length, "第77条・別表第1号")
    steps += more
    for name, extra in surcharges(route):
        steps.append(Step("別表第1号ただし書き", f"{name}の加算 {yen} 円 + {extra} 円 = {yen + extra} 円"))
        yen += extra
    total = yen + BARRIER_FREE
    text = f"鉄道駅バリアフリー料金 {yen} 円 + {BARRIER_FREE} 円 = {total} 円"
    steps.append(Step("第66条・第131条", text))
    return SotetsuFare(total, tuple(steps), via(route), length, route)
