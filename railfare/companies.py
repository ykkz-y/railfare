"""JR東日本と東京メトロの運賃を、まとめて調べる。"""

from . import fare, metro, routes
from .fare import Fare, station_name

# 名前は同じでも、会社によって場所が違う駅。
DIFFERENT_PLACES = {
    "入谷": "入谷は、JR東日本(相模線)と東京メトロ(日比谷線)で場所が違う、別の駅です。"
}


def is_jr(station: str) -> bool:
    return bool(routes.neighbors(station))


def company_fares(origin: str, destination: str) -> list[Fare]:
    """両方の駅がある会社ごとの運賃を、安い順に並べる。会社をまたぐ経路は扱わない。"""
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
    if not fares:
        jr, subway = pair if is_jr(pair[0]) else pair[::-1]
        raise ValueError(
            f"{jr}はJR東日本、{subway}は東京メトロの駅です。2つの会社にまたがる運賃は、まだ計算できません"
        )
    return sorted(fares, key=lambda found: found.yen)


def place_note(origin: str, destination: str) -> str:
    """同じ名前の別の駅があるときの注意。なければ空。"""
    return "".join(DIFFERENT_PLACES.get(station_name(s), "") for s in (origin, destination))
