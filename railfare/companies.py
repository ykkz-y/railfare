"""JR東日本、東京メトロ、両社の乗り継ぎの運賃を、まとめて調べる。"""

from . import fare, metro, routes, transfer
from .fare import Fare, station_name

# 名前は同じでも、会社によって場所が違う駅。
DIFFERENT_PLACES = {
    "入谷": "入谷は、JR東日本(相模線)と東京メトロ(日比谷線)で場所が違う、別の駅です。"
}

MAX_TRANSFERS = 3


def is_jr(station: str) -> bool:
    return bool(routes.neighbors(station))


def company_fares(origin: str, destination: str) -> list[Fare]:
    """JR東日本だけ、東京メトロだけ、両社の乗り継ぎの運賃を、安い順に並べる。

    1つの会社だけで行けるときは、それより安い乗り継ぎと、割引や特例のある乗り継ぎだけを加える。
    """
    pair = [station_name(origin), station_name(destination)]
    for station in pair:
        if not is_jr(station) and station not in metro.STATIONS:
            raise ValueError(f"扱っていない駅です: {station}")
    fares: list[Fare] = []
    if all(map(is_jr, pair)):
        fares += fare.station_fares(*pair)
    if all(station in metro.STATIONS for station in pair):
        try:
            fares.append(metro.station_fare(*pair))
        except ValueError:
            if not fares:
                raise
    transfers = transfer.station_fares(*pair)
    if fares:
        cheapest = min(found.yen for found in fares)
        # 入谷のように別の駅が2つあるときは、もう一方の駅を使う乗り継ぎも隠さない。
        hidden_place = bool(place_note(*pair)) and len({found.company for found in fares}) == 1
        transfers = [t for t in transfers if t.yen < cheapest or t.special or hidden_place]
    return sorted([*fares, *transfers[:MAX_TRANSFERS]], key=lambda found: found.yen)


def place_note(origin: str, destination: str) -> str:
    """同じ名前の別の駅があるときの注意。なければ空。"""
    return "".join(DIFFERENT_PLACES.get(station_name(s), "") for s in (origin, destination))
