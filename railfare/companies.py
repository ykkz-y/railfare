"""JR東日本、東京メトロ、都営地下鉄と、そのうち2社の乗り継ぎの運賃を、まとめて調べる。"""

from . import fare, metro, routes, toei, transfer
from .fare import Fare, station_name

# 名前は同じでも、会社によって場所が違う駅。
DIFFERENT_PLACES = {
    "入谷": "入谷は、JR東日本(相模線)と東京メトロ(日比谷線)で場所が違う、別の駅です。",
    "小川町": "小川町は、JR東日本(八高線)と都営地下鉄(新宿線)で場所が違う、別の駅です。",
}

MAX_TRANSFERS = 3


def company_fares(origin: str, destination: str) -> list[Fare]:
    """1つの会社だけの運賃と、2社の乗り継ぎの運賃を、安い順に並べる。

    1つの会社だけで行けるときは、それより安い乗り継ぎと、割引や特例のある乗り継ぎだけを加える。
    """
    pair = [station_name(origin), station_name(destination)]
    for station in pair:
        if not any(station in c.STATIONS for c in (transfer.Jr, metro, toei)):
            raise ValueError(f"扱っていない駅です: {station}")
    fares: list[Fare] = []
    if transfer.Jr.STATIONS.issuperset(pair):
        fares += fare.station_fares(*pair)
    refused = None
    for company in (metro, toei):
        if company.STATIONS.issuperset(pair):
            try:
                fares.append(company.station_fare(*pair))
            except ValueError as error:
                refused = error
    if refused and not fares:
        raise refused

    transfers = transfer.station_fares(*pair)
    shown = transfers
    if fares:
        cheapest = min(found.yen for found in fares)
        shown = [t for t in transfers if t.yen < cheapest or t.special]
    shown = shown[:MAX_TRANSFERS]
    for end, station in enumerate(pair):
        if station in DIFFERENT_PLACES:
            # 別の駅が2つあるので、どちらの駅の運賃も隠れないようにする。
            for found in transfers:
                if uses_jr(found, end) not in {uses_jr(other, end) for other in [*fares, *shown]}:
                    shown.append(found)
    return sorted([*fares, *shown], key=lambda found: found.yen)


def uses_jr(found: Fare, end: int) -> bool:
    """発駅(end が 0)か着駅(1)で乗り降りするのが、JR東日本の線か。"""
    return found.route[-end].line in routes.LINES


def place_note(origin: str, destination: str) -> str:
    """同じ名前の別の駅があるときの注意。なければ空。"""
    return "".join(DIFFERENT_PLACES.get(station_name(s), "") for s in (origin, destination))
