"""会社間で2回乗り継ぐ場合の普通旅客運賃を計算する。

JR東日本と都営地下鉄の普通の連絡きっぷはない(東京都地下高速電車連絡運輸規程 第2条第2項第四は
定期乗車券だけ)。そのため、きっぷを分けて買うときの額を足す。東京メトロと都営地下鉄が
続くところは、連絡きっぷで 70 円引きになる。

扱わない経路:
- JR→東京メトロ→JR。通しのきっぷでは前後のJRの距離をつないで計算する(旅客連絡運輸規則
  第43条)が、そのきっぷを売っている区間の公式の資料が見つかっていない。
- 同じ地下鉄に2回乗る経路(東京メトロ→都営地下鉄→東京メトロ など)。その地下鉄だけに乗る
  運賃の方が必ず安い(tests/test_two_transfers.py で確かめている)。
"""

from dataclasses import dataclass

from . import metro, toei
from .fare import Fare, Step
from .subway import half_rounded_up
from .transfer import (
    JR_METRO,
    JR_TOEI,
    LABELS,
    METRO_TOEI,
    SUBWAY_DISCOUNT,
    Jr,
    TransferFare,
    can_connect,
    stop_name,
)

Leg = tuple[object, str, str]  # 会社, 乗る駅, 降りる駅


@dataclass(frozen=True)
class ThreeCompanyFare(TransferFare):
    company = "JR東日本・東京メトロ・都営地下鉄"
    rulebook = "3社の規則と東京都地下高速電車連絡運輸規程"
    child_rule = "きっぷごとに大人の半額。10円未満は、JRは切り捨て、地下鉄は切り上げ"
    route_note = (
        "3つの会社を1枚で乗れる普通のきっぷはないので、分けて買うときの額です。"
        "東京メトロと都営地下鉄を続けて乗るところは、連絡きっぷを使って70円引きにしています"
        "(連絡運輸規程 第4条第2項)。"
    )


@dataclass(frozen=True)
class JrToeiJrFare(TransferFare):
    company = "JR東日本・都営地下鉄・JR東日本"
    rulebook = "両社の規則"
    child_rule = "きっぷごとに大人の半額。10円未満は、JRは切り捨て、都営地下鉄は切り上げ"
    route_note = (
        "JR東日本と都営地下鉄を1枚で乗れる普通のきっぷはないので、"
        "3枚に分けて買うときの額です。"
    )


def yen_of(legs: tuple[Leg, ...]) -> int:
    total = sum(company.station_fare(a, b).yen for company, a, b in legs)
    return total - SUBWAY_DISCOUNT if through_subways(legs) else total


def through_subways(legs: tuple[Leg, ...]) -> tuple[int, int] | None:
    """東京メトロと都営地下鉄を続けて乗るところ。"""
    for i in range(len(legs) - 1):
        if Jr not in (legs[i][0], legs[i + 1][0]):
            return i, i + 1
    return None


def build(legs: tuple[Leg, ...]) -> TransferFare:
    fares: list[Fare] = [company.station_fare(a, b) for company, a, b in legs]
    labels = [LABELS[company] for company, _, _ in legs]
    steps = [
        Step(f"{label} {step.article}", step.text)
        for label, part in zip(labels, fares)
        for step in part.steps
    ]
    tickets = [(label, part.yen, part.child_yen) for label, part in zip(labels, fares)]
    together = through_subways(legs)
    if together:
        i, j = together
        both = fares[i].yen + fares[j].yen
        yen = both - SUBWAY_DISCOUNT
        steps.append(
            Step(
                "連絡運輸規程 第4条第2項",
                f"{labels[i]} {fares[i].yen} 円 + {labels[j]} {fares[j].yen} 円"
                f" - 割引 {SUBWAY_DISCOUNT} 円 = {yen} 円",
            )
        )
        tickets[i : j + 1] = [("メトロ・都営の連絡きっぷ", yen, half_rounded_up(yen))]
    total = sum(yen for _, yen, _ in tickets)
    amounts = " + ".join(f"{label} {yen} 円" for label, yen, _ in tickets)
    steps.append(Step("きっぷを分けて買う", f"{amounts} = {total} 円"))
    changes = "、".join(stop_name(p[2], q[1]) for p, q in zip(legs, legs[1:]))
    kind = ThreeCompanyFare if metro in (company for company, _, _ in legs) else JrToeiJrFare
    return kind(
        total,
        tuple(steps),
        f"{changes}で乗り継ぎ",
        sum(part.operating_km for part in fares),
        tuple(section for part in fares for section in part.route),
        child=sum(child for _, _, child in tickets),
    )


def journeys(a: str, b: str) -> list[tuple[Leg, ...]]:
    """a から b へ、会社間で2回乗り継ぐ経路。逆向きに乗る形は a と b を入れかえて呼ぶ。"""
    found: list[tuple[Leg, ...]] = []
    if a in Jr.STATIONS and b in toei.STATIONS:
        found += [
            ((Jr, a, j), (metro, m, m2), (toei, t, b))
            for j, m in JR_METRO
            for m2, t in METRO_TOEI
            if can_connect(Jr, metro, a, j, m, m2) and can_connect(metro, toei, m, m2, t, b)
        ]
    if a in Jr.STATIONS and b in metro.STATIONS:
        found += [
            ((Jr, a, j), (toei, t, t2), (metro, m, b))
            for j, t in JR_TOEI
            for m, t2 in METRO_TOEI
            if can_connect(Jr, toei, a, j, t, t2) and can_connect(metro, toei, b, m, t2, t)
        ]
    if a in metro.STATIONS and b in toei.STATIONS:
        found += [
            ((metro, a, m), (Jr, j, j2), (toei, t, b))
            for j, m in JR_METRO
            for j2, t in JR_TOEI
            if can_connect(Jr, metro, j2, j, m, a) and can_connect(Jr, toei, j, j2, t, b)
        ]
    if a in Jr.STATIONS and b in Jr.STATIONS:
        found += [
            ((Jr, a, j), (toei, t, t2), (Jr, j2, b))
            for j, t in JR_TOEI
            for j2, t2 in JR_TOEI
            if j != j2 and can_connect(Jr, toei, a, j, t, t2) and can_connect(Jr, toei, b, j2, t2, t)
        ]
    return found


def station_fares(origin: str, destination: str, limit: int = 20) -> list[TransferFare]:
    """2回の乗り継ぎで行ける運賃を、安い順(同額なら短い順)に求める。"""
    found = journeys(origin, destination)
    if not (origin in Jr.STATIONS and destination in Jr.STATIONS):
        found += [reverse(legs) for legs in journeys(destination, origin)]
    else:
        # JR→都営→JR は両向きとも同じ経路になるので、JR以外の駅を含む形だけ逆向きも調べる。
        found += [
            reverse(legs) for legs in journeys(destination, origin) if metro in (x[0] for x in legs)
        ]

    def cost(legs: tuple[Leg, ...]):
        return yen_of(legs), sum(company.station_fare(a, b).operating_km for company, a, b in legs)

    return [build(legs) for legs in sorted(found, key=cost)[:limit]]


def reverse(legs: tuple[Leg, ...]) -> tuple[Leg, ...]:
    return tuple((company, b, a) for company, a, b in reversed(legs))
