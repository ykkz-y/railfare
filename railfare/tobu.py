"""東武鉄道の普通旅客運賃を計算する。

条文は東武鉄道「旅客営業規則」のもの。
駅間の距離は data/tobu-distances.csv から読み込む。
東上線・越生線は、東武のほかの線とつながっていない。
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .fare import Fare, Step
from .lines import Section
from .routes import Route
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "東武鉄道",
    Path(__file__).parent.parent / "data" / "tobu-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条の額に、鉄道駅バリアフリー料金 10 円を足した、公式の対キロ表の額。
# (何キロメートルまで, 運賃)
FARES = (
    (4, 160),
    (7, 180),
    (10, 210),
    (15, 270),
    (20, 330),
    (25, 380),
    (30, 430),
    (35, 490),
    (40, 540),
    (45, 610),
    (50, 670),
    (60, 750),
    (70, 830),
    (80, 920),
    (90, 1000),
    (100, 1090),
    (120, 1230),
    (140, 1400),
    (178, 1590),
)

BRANCH = "曳舟"  # 押上への線と、浅草への線が分かれる駅


@dataclass(frozen=True)
class TobuFare(Fare):
    company = "東武鉄道"
    rulebook = "東武鉄道 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ"
    student_note = "東武の片道きっぷの学割は、計算していません。"
    route_note = (
        "館林〜太田の間は、足利市を通っても東小泉を通っても、同じきっぷで乗れます"
        "(第159条・第159条の2)。経路が2つ以上あるのは、この間だけです。"
    )

    @property
    def child_yen(self) -> int:
        """区間を分けて計算したときは、区間ごとに半額にして足す。"""
        return sum(half_rounded_up(table_fare(FARES, part_length(part), "")[0]) for part in split(self.route))

    @property
    def student_yen(self) -> None:
        return None


def part_length(route: Route):
    return sum(section.distance for section in route)


def split(route: Route) -> tuple[Route, ...]:
    """運賃を分けて計算する区間。

    とうきょうスカイツリー〜曳舟と押上〜曳舟は同じ線路として扱う(第16条の2)ので、
    浅草の側と押上の間は来た道を戻ることになり、曳舟でキロ程を打ち切る(第68条)。
    """
    for i, section in enumerate(route[1:], 1):
        ends = {route[i - 1].path[-2], section.path[1]}
        if section.origin == BRANCH and ends == {"押上", "とうきょうスカイツリー"}:
            return route[:i], route[i:]
    return (route,)


@cache
def station_fare(origin: str, destination: str) -> TobuFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route: tuple[Section, ...] = NETWORK.shortest_route(origin, destination)
    parts = split(route)
    total, amounts = 0, []
    steps: list[Step] = []
    if len(parts) > 1:
        text = (
            "とうきょうスカイツリー〜曳舟と押上〜曳舟は同じ線路として扱うので、"
            "来た道を戻ることになり、曳舟で分けて計算する"
        )
        steps.append(Step("第16条の2・第68条", text))
    for part in parts:
        length, more = distance_steps(part, "第14条", "第68条")
        yen, last = table_fare(FARES, length, "第77条", "バリアフリー料金 10 円を含めて、")
        steps += [*more, *last]
        total += yen
        amounts.append(f"{yen} 円")
    if len(parts) > 1:
        steps.append(Step("第68条", f"{' + '.join(amounts)} = {total} 円"))
    return TobuFare(total, tuple(steps), via(route), part_length(route), route)
