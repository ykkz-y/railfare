"""東日本旅客鉄道会社線の大人普通旅客運賃を計算する。

金額の誤差を避けるため、途中の計算はすべて銭単位の整数で行う。
"""

import unicodedata
from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import ClassVar

from . import routes, tables

SEN_PER_YEN = 100

Distance = int | str | Decimal


@dataclass(frozen=True)
class Step:
    """計算の1段階と、その根拠の条文。"""

    article: str
    text: str


@dataclass(frozen=True)
class Fare:
    yen: int  # 大人の運賃
    steps: tuple[Step, ...]
    via: str = ""  # 「大宮経由」など。駅名から計算したときだけ入る
    operating_km: Decimal = Decimal(0)  # 運賃計算に使った営業キロ(換算する前)
    route: routes.Route = ()  # 乗る区間。駅名から計算したときだけ入る

    company: ClassVar[str] = "JR東日本"
    rulebook: ClassVar[str] = "旅客営業規則"
    child_rule: ClassVar[str] = "第74条第1項: 大人の半額、10円未満切り捨て"
    route_note: ClassVar[str] = (
        "すべて東京近郊区間の中なので、JR東日本のどの経路のきっぷでも、"
        "JR東日本のほかの経路に乗れます(第157条第2項)。"
    )

    @property
    def student_note(self) -> str:
        if self.student_yen:
            return "学割は大人の2割引で、学校の割引証が要ります(第28条・第92条)。"
        return "学割は、100 km を超える区間だけで使えます(第28条)。"

    @property
    def child_yen(self) -> int:
        """第74条第1項: 小児の運賃。大人の運賃を折半し、10円未満を切り捨てる。"""
        return self.yen // 20 * 10

    @property
    def student_yen(self) -> int | None:
        """第28条・第92条: 学生割引の運賃。100 km を超える区間だけで、それ以外は None。

        大人の運賃から2割を引き、10円未満を切り捨てる(第74条の2第1項)。
        """
        if self.operating_km <= 100:
            return None
        return self.yen * 8 // 100 * 10


# ---- 運賃 ----
# 小数の営業キロは "12.3" のような文字列か Decimal で渡す。
# float は誤差で1キロメートル切り上がるおそれがあるので受け付けない。


def adult_fare(distance: Distance) -> Fare:
    """幹線だけに乗る場合の大人普通旅客運賃(消費税込み)を、営業キロから求める。"""
    km = round_up_km(distance)
    steps = [Step("第8条", f"営業キロ {distance} km → {km} km")]
    if km <= 10:
        fare = short_fare(km, tables.SHORT_FARES, "第84条の3第1号", steps)
    else:
        fare = trunk_rate_fare(km, steps)
    return replace(fare, operating_km=to_km(distance))


def local_fare(distance: Distance) -> Fare:
    """地方交通線だけに乗る場合の大人普通旅客運賃(消費税込み)を、営業キロから求める。"""
    km = round_up_km(distance)
    steps = [Step("第8条", f"営業キロ {distance} km → {km} km")]
    if km <= 10:
        return replace(
            short_fare(km, tables.LOCAL_SHORT_FARES, "第84条の3第2号", steps),
            operating_km=to_km(distance),
        )

    specific = find_band(km, tables.LOCAL_SPECIFIC_FARES)
    if specific:
        return replace(
            specific_fare(specific, "第77条の8第2項・別表第2号イの6", steps),
            operating_km=to_km(distance),
        )

    band = find_band(km, tables.LOCAL_DISTANCE_BANDS)
    if band is None:
        raise ValueError(f"別表第2号イの4にない営業キロです: {km} km")
    calc_km = band[2]
    steps.append(
        Step("第77条の8第1項(第77条の6第2項・別表第2号イの4)", f"計算に使う営業キロ {calc_km} km")
    )
    fare = rate_fare(km, calc_km, tables.LOCAL_RATES_SEN, "第77条の8第1項・", steps)
    return replace(fare, operating_km=to_km(distance))


def mixed_fare(trunk: Distance, local: Distance, converted: Decimal | None = None) -> Fare:
    """幹線と地方交通線を連続して乗る場合の大人普通旅客運賃を、それぞれの営業キロから求める。

    converted は、別に定められた賃率換算キロ。なければ local から計算する。
    """
    trunk, local = to_km(trunk), to_km(local)
    total = trunk + local
    km = round_up_km(total)
    if km <= 10:
        steps = [Step("第8条", f"営業キロ {total} km → {km} km")]
        return replace(
            short_fare(km, tables.LOCAL_SHORT_FARES, "第84条の3第2号", steps), operating_km=total
        )

    if converted is None:
        converted = converted_km(local)
    calculated = trunk + converted
    km = round_up_km(calculated)
    steps = [
        Step("第14条の2第2項第2号", f"地方交通線 {local} km の賃率換算キロ {converted} km"),
        Step("第14条の2第1項", f"運賃計算キロ {trunk} + {converted} = {calculated} km"),
        Step("第8条", f"運賃計算キロ {calculated} km → {km} km"),
        Step("第81条の3", "運賃計算キロに幹線の計算(第77条の3)を準用"),
    ]
    return replace(trunk_rate_fare(km, steps), operating_km=total)


def station_fare(origin: str, destination: str) -> Fare:
    """駅名から大人普通旅客運賃を求める。経路が複数あれば、いちばん安いものを返す。

    扱う駅はすべて東京近郊区間(第156条第2号イ)にあり、どの経路のきっぷでも
    ほかの経路に乗れる(第157条第2項)ので、安い経路のきっぷを買えばよい。
    扱う駅は lines.LINES を参照。
    """
    origin, destination = station_name(origin), station_name(destination)
    routes.check_stations(origin, destination)
    return compare(routes.cheapest_candidates(origin, destination))[0]


def station_fares(origin: str, destination: str, others: int = 2) -> list[Fare]:
    """いちばん安い運賃と、ほかの経路の運賃を others 個まで、安い順(同額なら短い順)に求める。"""
    origin, destination = station_name(origin), station_name(destination)
    routes.check_stations(origin, destination)
    best = routes.cheapest_candidates(origin, destination)
    more = [
        route
        for route in routes.short_routes(origin, destination, limit=10)
        if routes.is_fare_route(route)
    ]
    return compare(routes.unique([*best, *more]))[: others + 1]


def station_name(name: str) -> str:
    """データの表記に合わせる(市ヶ谷 → 市ケ谷、羽田空港第３ → 羽田空港第3)。"""
    return unicodedata.normalize("NFKC", name).replace("ヶ", "ケ")


def compare(candidates: list[routes.Route]) -> list[Fare]:
    candidates = sorted(candidates, key=routes.charged_length)
    ends = {candidates[0][0].origin, candidates[0][-1].destination}
    fares = [route_fare(route) for route in candidates]
    for a, b, yen in tables.SPECIFIC_SECTION_FARES:
        if ends == {a, b}:
            step = Step("第79条第1項・別表第2号イの7", f"{a}・{b}間の最短経路の特定額 {yen} 円")
            shortest = fares[0]
            distance_steps = tuple(s for s in shortest.steps if s.article in ROUTE_ARTICLES)
            fares[0] = replace(shortest, yen=yen, steps=(*distance_steps, step))
    return sorted(fares, key=lambda fare: fare.yen)


ROUTE_ARTICLES = ("第14条第2項", "第67条・第68条第1項第1号")


def route_fare(route: routes.Route) -> Fare:
    """第67条: 1つの経路の大人普通旅客運賃を求める。"""
    steps = [
        Step("第14条第2項", f"{s.line.name} {s.origin} → {s.destination} 営業キロ {s.distance} km")
        for s in route
    ]
    trunk = sum((s.distance for s in route if not s.line.is_local), Decimal(0))
    local = sum((s.distance for s in route if s.line.is_local), Decimal(0))
    if len(route) > 1:
        steps.append(
            Step(
                "第67条・第68条第1項第1号",
                f"{routes.via(route)}で通算した営業キロ {trunk + local} km",
            )
        )
    if routes.replaced_line(route) == "京葉線":
        # ほかの路線は、別の経路より長いので最短にならない。京葉線は同じ距離なので、ここに来る。
        steps.append(
            Step(
                "第69条第1項第5号",
                "東京〜蘇我は京葉線に乗っても総武本線・外房線の営業キロ 43.0 km で計算",
            )
        )
    crossing = routes.crossing_of_central_tokyo(route)
    if crossing:
        entry, exit_, km = crossing
        steps.append(Step("第70条第1項", f"都心の太線区間は最短の {entry}〜{exit_} {km} km で計算"))
    adjustment = routes.tokyo_adjustment(route)
    if adjustment:
        inner, outer, change = adjustment
        trunk += change
        steps.append(
            Step(
                "第87条第1項",
                f"{outer}は東京駅から 100 km を超えるので、{inner}ではなく東京駅から計算"
                f" 営業キロ {trunk + local} km",
            )
        )
    if not local:
        fare = adult_fare(trunk)
    elif not trunk:
        fare = local_fare(local)
    else:
        converted = sum((s.calculated for s in route if s.line.is_local), Decimal(0))
        fare = mixed_fare(trunk, local, converted)
    return Fare(fare.yen, (*steps, *fare.steps), routes.via(route), trunk + local, route)


# ---- 運賃の部品 ----


def short_fare(km: int, table, article: str, steps: list[Step]) -> Fare:
    """第84条の3: 10 km までの運賃。"""
    upper, yen = next(row for row in table if km <= row[0])
    return Fare(yen, (*steps, Step(article, f"{upper} km までの運賃 {yen} 円")))


def specific_fare(row: tuple[int, int, int], article: str, steps: list[Step]) -> Fare:
    lower, upper, yen = row
    return Fare(yen, (*steps, Step(article, f"{lower}〜{upper} km の特定額 {yen} 円")))


def trunk_rate_fare(km: int, steps: list[Step]) -> Fare:
    """第77条の3: 11 km 以上の幹線の運賃。"""
    specific = find_band(km, tables.SPECIFIC_FARES)
    if specific:
        return specific_fare(specific, "第77条の3第3項・別表第2号イの2", steps)
    calc_km = calculation_km(km)
    step = Step("第77条の3第2項(第77条第2項)", f"計算に使う営業キロ {calc_km} km")
    return rate_fare(km, calc_km, tables.RATES_SEN, "", [*steps, step])


def rate_fare(km: int, calc_km: int, rates, prefix: str, steps: list[Step]) -> Fare:
    """第77条の3第1項: 賃率による額を端数処理し、消費税分を加える。"""
    raw_sen = distance_charge_sen(calc_km, rates)
    base = round_base_fare(raw_sen, km)
    tax = round_up(base * 10, 1000) // 100  # 100分の10を乗じ、10円未満を切り上げ
    raw = f"{raw_sen // SEN_PER_YEN}.{raw_sen % SEN_PER_YEN:02d}"
    return Fare(
        base + tax,
        (
            *steps,
            Step(f"{prefix}第77条の3第1項第1号", f"賃率による額 {raw} 円 → {base} 円"),
            Step(
                f"{prefix}第77条の3第1項第2号", f"100分の10の額(10円単位に切り上げ) {tax} 円"
            ),
        ),
    )


# ---- キロ数 ----


def to_km(distance: Distance) -> Decimal:
    if isinstance(distance, bool) or not isinstance(distance, (int, str, Decimal)):
        raise TypeError("営業キロは int、str、Decimal のいずれかで渡してください")
    try:
        value = Decimal(distance)
    except InvalidOperation:
        raise ValueError(f"営業キロとして読めません: {distance!r}") from None
    if not value.is_finite() or value <= 0:
        raise ValueError(f"営業キロは正の数にしてください: {distance!r}")
    return value


def round_up_km(distance: Distance) -> int:
    """第8条: 1キロメートル未満の端数を1キロメートルに切り上げる。"""
    return int(to_km(distance).to_integral_value(rounding=ROUND_CEILING))


def converted_km(local: Decimal) -> Decimal:
    """第14条の2第2項第2号: 地方交通線の営業キロを賃率換算キロに直す。

    賃率の比も結果も、小数第1位未満を四捨五入する。
    """
    ratio = Decimal(tables.LOCAL_RATES_SEN[0][1]) / tables.RATES_SEN[0][1]
    return round_tenth(local * round_tenth(ratio))


def round_tenth(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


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


def find_band(km: int, table) -> tuple[int, int, int] | None:
    return next((row for row in table if row[0] <= km <= row[1]), None)


# ---- 金額 ----


def distance_charge_sen(calc_km: int, rates) -> int:
    """第77条の3第1項第1号: 地帯ごとに賃率を乗じて合計する(端数処理の前、銭単位)。"""
    total = 0
    lower = 0
    for upper, rate in rates:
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
