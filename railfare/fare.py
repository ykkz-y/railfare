"""営業キロから、東日本旅客鉄道会社線・幹線の大人普通旅客運賃を計算する。

金額の誤差を避けるため、途中の計算はすべて銭単位の整数で行う。
"""

from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from . import lines, tables

SEN_PER_YEN = 100


@dataclass(frozen=True)
class Step:
    """計算の1段階と、その根拠の条文。"""

    article: str
    text: str


@dataclass(frozen=True)
class Fare:
    yen: int
    steps: tuple[Step, ...]


def adult_fare(distance: int | str | Decimal) -> Fare:
    """営業キロから大人普通旅客運賃(消費税込み)を求める。

    小数の営業キロは "12.3" のような文字列か Decimal で渡す。
    float は誤差で1キロメートル切り上がるおそれがあるので受け付けない。
    """
    km = round_up_km(distance)
    steps = [Step("第8条", f"営業キロ {distance} km → {km} km")]

    for upper, yen in tables.SHORT_FARES:
        if km <= upper:
            steps.append(Step("第84条の3第1号", f"{upper} km までの運賃 {yen} 円"))
            return Fare(yen, tuple(steps))

    for lower, upper, yen in tables.SPECIFIC_FARES:
        if lower <= km <= upper:
            steps.append(
                Step("第77条の3第3項・別表第2号イの2", f"{lower}〜{upper} km の特定額 {yen} 円")
            )
            return Fare(yen, tuple(steps))

    calc_km = calculation_km(km)
    steps.append(Step("第77条の3第2項(第77条第2項)", f"計算に使う営業キロ {calc_km} km"))

    raw_sen = distance_charge_sen(calc_km)
    base = round_base_fare(raw_sen, km)
    steps.append(
        Step(
            "第77条の3第1項第1号",
            f"賃率による額 {raw_sen // SEN_PER_YEN}.{raw_sen % SEN_PER_YEN:02d} 円 → {base} 円",
        )
    )

    tax = round_up(base * 10, 1000) // 100  # 100分の10を乗じ、10円未満を切り上げ
    steps.append(Step("第77条の3第1項第2号", f"100分の10の額(10円単位に切り上げ) {tax} 円"))
    return Fare(base + tax, tuple(steps))


def station_fare(origin: str, destination: str) -> Fare:
    """駅名から大人普通旅客運賃を求める。扱う駅は lines.LINES を参照。"""
    route = lines.find_route(origin, destination)
    steps = [
        Step("第14条第2項", f"{s.line.name} {s.origin} → {s.destination} 営業キロ {s.distance} km")
        for s in route
    ]
    total = sum(section.distance for section in route)
    if len(route) > 1:
        via = "・".join(section.destination for section in route[:-1])
        steps.append(Step("第67条・第68条第1項第1号", f"{via}経由で通算した営業キロ {total} km"))
    fare = adult_fare(total)
    return Fare(fare.yen, (*steps, *fare.steps))


def round_up_km(distance: int | str | Decimal) -> int:
    """第8条: 1キロメートル未満の端数を1キロメートルに切り上げる。"""
    if isinstance(distance, bool) or not isinstance(distance, (int, str, Decimal)):
        raise TypeError("営業キロは int、str、Decimal のいずれかで渡してください")
    try:
        value = Decimal(distance)
    except InvalidOperation:
        raise ValueError(f"営業キロとして読めません: {distance!r}") from None
    if not value.is_finite() or value <= 0:
        raise ValueError(f"営業キロは正の数にしてください: {distance!r}")
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def calculation_km(km: int) -> int:
    """第77条第2項: 営業キロの区分ごとに、計算に使う営業キロを求める(11 km 以上)。"""
    if km <= 10:
        raise ValueError("第77条第2項は11キロメートル以上に適用します")
    lower = 11
    for upper, width, first in tables.DISTANCE_BANDS:
        if upper is None or km <= upper:
            return first + (km - lower) // width * width
        lower = upper + 1
    raise AssertionError("DISTANCE_BANDS の最後は上限なしにする")


def distance_charge_sen(calc_km: int) -> int:
    """第77条の3第1項第1号: 地帯ごとに賃率を乗じて合計する(端数処理の前、銭単位)。"""
    total = 0
    lower = 0
    for upper, rate in tables.RATES_SEN:
        end = calc_km if upper is None else min(calc_km, upper)
        total += max(0, end - lower) * rate
        lower = end
    return total


def round_base_fare(sen: int, km: int) -> int:
    """第77条の3第1項第1号: 端数処理をして円単位の額にする。

    100 km 以下は10円単位に切り上げ、100 km を超えるときは50円を境に100円単位にする。
    """
    if km <= 100:
        return round_up(sen, 10 * SEN_PER_YEN) // SEN_PER_YEN
    unit = 100 * SEN_PER_YEN
    return (sen + unit // 2) // unit * unit // SEN_PER_YEN


def round_up(value: int, unit: int) -> int:
    return -(-value // unit) * unit
