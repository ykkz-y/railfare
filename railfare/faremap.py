"""1つの駅から全駅への、いちばん安い大人の運賃をまとめて計算する(運賃マップ用)。

答えは companies.company_fares のいちばん安い額と同じになる(歩く経路は含まない)。
額だけを求め、経路、計算の過程、ほかの候補は作らないので速い。考え方は docs/calculation.md。
"""

from collections.abc import Iterable, Iterator
from functools import cache

from . import two_transfers
from .fare import station_name
from .transfer import (
    COMPANIES,
    KINDS,
    PLACES,
    SUBWAY_DISCOUNT,
    can_connect,
    rides,
    through,
)

# 続けて乗る2社の割引や特例で安くなる額の上限。これより大きい割引を足すときは直す
# (tests/test_faremap.py で確かめている)。2回の乗り継ぎで割引を使うのは1か所だけ。
MAX_DISCOUNT = SUBWAY_DISCOUNT

NONE = 1 << 30  # 運賃がない


@cache
def yen(company, origin: str, destination: str) -> int:
    """1つの会社だけに乗る運賃。乗れないときは NONE。"""
    if origin > destination:
        # どちら向きに乗っても同じ額なので、片方だけ計算する(tests/test_faremap.py で確かめている)。
        return yen(company, destination, origin)
    if not rides(company, origin, destination):
        return NONE
    try:
        return company.station_fare(origin, destination).yen
    except ValueError:
        return NONE


def end(name: str) -> tuple[str, tuple]:
    """路線図の上の呼び名を、(駅名, その駅がある会社)にする。"""
    if name in PLACES:
        return PLACES[name]
    station = station_name(name)
    return station, tuple(company for company in COMPANIES if station in company.STATIONS)


def station_names() -> list[str]:
    """路線図の上の呼び名の一覧。"""
    placed = {station for station, _ in PLACES.values()}
    plain = {station for company in COMPANIES for station in company.STATIONS} - placed
    return sorted(plain | set(PLACES))


def cheapest_from(origin: str, destinations: Iterable[str] | None = None) -> Iterator[tuple[str, int]]:
    """origin から各駅への最安の運賃を、(呼び名, 円) で順に返す。行けない駅は返さない。"""
    station, companies = end(origin)
    if not companies:
        raise ValueError(f"扱っていない駅です: {origin}")
    firsts = first_legs(station, companies)
    for name in station_names() if destinations is None else destinations:
        other, others = end(name)
        if other == station and set(companies) & set(others):
            continue  # 同じ駅。名前が同じでも場所が違う駅へは、乗って行ける。
        best = direct(station, companies, other, others)
        if best == NONE and any(other in c.linked(station) for c in companies if c in others):
            continue  # 歩いて乗り換える駅どうしには運賃の決まりがない。company_fares もエラーにする。
        best = one_transfer(station, companies, other, others, best)
        best = two(station, other, others, firsts, best)
        if best < NONE:
            yield name, best


def direct(a: str, a_companies: tuple, b: str, b_companies: tuple) -> int:
    """1つの会社だけに乗る最安。"""
    return min((yen(c, a, b) for c in a_companies if c in b_companies), default=NONE)


def one_transfer(origin: str, a_companies: tuple, destination: str, b_companies: tuple, best: int) -> int:
    """1回の乗り継ぎまで入れた最安。"""
    for _, first, second, connections in KINDS:
        # a は first の駅、b は second の駅。逆向きに乗るときは、着駅が first の側になる。
        for a, b, forward in ((origin, destination, True), (destination, origin, False)):
            a_owners, b_owners = (a_companies, b_companies) if forward else (b_companies, a_companies)
            if first not in a_owners or second not in b_owners:
                continue
            for a_stop, b_stop in connections:
                total = yen(first, a, a_stop) + yen(second, b_stop, b)
                if total - MAX_DISCOUNT >= best or total >= NONE:
                    continue
                if can_connect(first, second, a, a_stop, b_stop, b):
                    best = min(best, through(first, second, a, a_stop, b_stop, b)[0])
    return best


def first_legs(origin: str, companies: tuple) -> list[tuple]:
    """2回の乗り継ぎの、行き先によらない部分。会社の順番ごとの、1区間目の候補。"""
    found = []
    for x, y, z in two_transfers.ORDERS:
        if x not in companies:
            continue
        legs = [
            (x_stop, y_in, fare)
            for x_stop, y_in in two_transfers.links(x, y)
            if (fare := yen(x, origin, x_stop)) < NONE
        ]
        if legs:
            found.append((x, y, z, legs))
    return found


def two(origin: str, destination: str, b_companies: tuple, firsts: list[tuple], best: int) -> int:
    """2回の乗り継ぎまで入れた最安。"""
    for x, y, z, legs in firsts:
        if z not in b_companies:
            continue
        lasts = [
            (y_out, z_stop, fare)
            for y_out, z_stop in two_transfers.links(y, z)
            if (fare := yen(z, z_stop, destination)) < NONE
        ]
        if not lasts:
            continue
        cheapest_last = min(fare for _, _, fare in lasts)
        for x_stop, y_in, first in legs:
            if first + cheapest_last - MAX_DISCOUNT >= best:
                continue
            for y_out, z_stop, last in lasts:
                if first + last - MAX_DISCOUNT >= best:
                    continue
                total = first + yen(y, y_in, y_out) + last
                if total - MAX_DISCOUNT >= best or total >= NONE:
                    continue
                if (
                    x_stop != z_stop
                    and two_transfers.connects(x, y, origin, x_stop, y_in, y_out)
                    and two_transfers.connects(y, z, y_in, y_out, z_stop, destination)
                ):
                    journey = ((x, origin, x_stop), (y, y_in, y_out), (z, z_stop, destination))
                    best = min(best, two_transfers.cheapest(journey)[0])
    return best
