"""IC カードで乗るときの普通旅客運賃を、きっぷの運賃と同じ経路について計算する。

会社ごとに資料を確かめてから足す。まだ足していない会社の運賃は None。
"""

from collections.abc import Callable
from dataclasses import dataclass

from . import metro, toei
from .fare import Fare, Step, round_up_km
from .transfer import SUBWAY_DISCOUNT, MetroToeiFare


@dataclass(frozen=True)
class IcFare:
    yen: int  # 大人の運賃
    child_yen: int
    steps: tuple[Step, ...]
    rulebook: str


# 東京都地下高速電車ICカード乗車券取扱規程 第6条第2項: (何キロメートルまで, 運賃)
TOEI_FARES = ((4, 178), (9, 220), (15, 272), (21, 325), (27, 377), (46, 430))
# 同 第6条第3項: 東京メトロ南北線と線路を共用する、目黒・白金高輪間の運賃。
TOEI_SHARED_FARE = 178


# 東京メトロ ICカード乗車券取扱規則 第6条第2項: (何キロメートルまで, 運賃。バリアフリー料金は別)
METRO_FARES = ((6, 168), (11, 199), (19, 242), (27, 283), (40, 314))
# 同 第6条の3: 1乗車ごとに足す鉄道駅バリアフリー料金。
METRO_BARRIER_FREE = 10
# 同 第6条第2項第2号: 都営三田線と線路を共用する区間の運賃(バリアフリー料金は別)。
METRO_SHARED_FARE = 168
# 綾瀬・北千住間の特定運賃。規則(2025年4月1日施行)より新しい「営業のご案内」(2026年3月14日版)の額を使う。
# きっぷと同じで、バリアフリー料金は足さない。
METRO_AYASE_FARE = 155
# 東京メトロと都営地下鉄の乗り継ぎで、小児から引く額。大人の割引の半額とみなした推定で、
# 両社の規則と「営業のご案内」には、小児の IC カードの割引額が書かれていない。
SUBWAY_CHILD_DISCOUNT = SUBWAY_DISCOUNT // 2


def toei_fare(fare: Fare) -> IcFare:
    if ends(fare) <= toei.SHARED_STATIONS:
        yen = TOEI_SHARED_FARE
        step = Step("第6条第3項", f"目黒・白金高輪間の運賃 {yen} 円")
    else:
        km = round_up_km(fare.operating_km)
        yen = by_distance(TOEI_FARES, km)
        step = Step("第6条第2項", f"{km} km の運賃 {yen} 円(距離はきっぷと同じ)")
    return with_child(yen, step, "東京都地下高速電車ICカード乗車券取扱規程")


def metro_fare(fare: Fare) -> IcFare:
    if ends(fare) == metro.AYASE:
        yen = METRO_AYASE_FARE
        step = Step("営業のご案内 12", f"綾瀬・北千住間の特定運賃 {yen} 円")
    else:
        if ends(fare) <= metro.SHARED_STATIONS:
            base, reason = METRO_SHARED_FARE, "都営三田線との共用区間の運賃"
        else:
            km = round_up_km(sum(section.calculated for section in fare.route))
            base, reason = by_distance(METRO_FARES, km), f"{km} km の運賃(距離はきっぷと同じ)"
        yen = base + METRO_BARRIER_FREE
        text = f"{reason} {base} 円 + バリアフリー料金 {METRO_BARRIER_FREE} 円 = {yen} 円"
        step = Step("第6条第2項・第6条の3", text)
    return with_child(yen, step, "東京メトロ ICカード乗車券取扱規則")


def metro_toei_fare(fare: MetroToeiFare) -> IcFare:
    """会社ごとの額を足して、乗り継ぎの割引を引く(両社のICカード乗車券取扱規程・規則 第15条)。"""
    parts = [ic_fare(part) for part in fare.parts]
    labels = ["メトロ" if isinstance(part, metro.MetroFare) else "都営" for part in fare.parts]
    steps = [
        Step(f"{label} {step.article}", step.text)
        for label, part in zip(labels, parts)
        for step in part.steps
    ]
    total, child_total = sum(part.yen for part in parts), sum(part.child_yen for part in parts)
    yen, child = total - SUBWAY_DISCOUNT, child_total - SUBWAY_CHILD_DISCOUNT
    steps += [
        Step("第15条第1項", f"両社の運賃を足す 大人 {total} 円、小児 {child_total} 円"),
        Step("営業のご案内 14", f"乗り継ぎの割引 大人 {SUBWAY_DISCOUNT} 円引き = {yen} 円"),
        Step("推定", f"小児の割引は、大人の半額の {SUBWAY_CHILD_DISCOUNT} 円とみなす = {child} 円"),
    ]
    return IcFare(yen, child, tuple(steps), "東京メトロと都営地下鉄のICカード乗車券取扱規則・規程")


def ends(fare: Fare) -> set[str]:
    return {fare.route[0].origin, fare.route[-1].destination}


def by_distance(table: tuple[tuple[int, int], ...], km: int) -> int:
    return next(yen for longest, yen in table if km <= longest)


def with_child(yen: int, step: Step, rulebook: str) -> IcFare:
    """小児の運賃を足す。東京メトロも都営地下鉄も、第6条の2で同じ決まり。"""
    child = yen // 2
    child_step = Step("第6条の2", f"小児は大人の半額、1円未満切り捨て {child} 円")
    return IcFare(yen, child, (step, child_step), rulebook)


COMPANIES: dict[type[Fare], Callable[[Fare], IcFare]] = {
    metro.MetroFare: metro_fare,
    toei.ToeiFare: toei_fare,
    MetroToeiFare: metro_toei_fare,
}


def ic_fare(fare: Fare) -> IcFare | None:
    """きっぷの運賃と同じ経路に、IC カードで乗るときの運賃。計算できない会社なら None。"""
    calculate = COMPANIES.get(type(fare))
    return calculate(fare) if calculate else None
