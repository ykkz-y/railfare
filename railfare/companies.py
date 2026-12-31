"""扱っているすべての会社と、会社間の乗り継ぎの運賃を、まとめて調べる。"""

from . import fare, routes, transfer, two_transfers
from .fare import Fare, station_name
from .transfer import PLACES
from .waypoints import walking_fare

# 名前は同じでも、会社によって場所が違う駅。
DIFFERENT_PLACES = {
    "入谷": "入谷は、JR東日本(相模線)と東京メトロ(日比谷線)で場所が違う、別の駅です。",
    "小川町": "小川町は、JR東日本(八高線)・東武鉄道(東上線)と都営地下鉄(新宿線)で場所が違う、別の駅です。",
    "大和": "大和は、JR東日本(水戸線)と小田急電鉄・相模鉄道で場所が違う、別の駅です。",
    "霞ケ関": "霞ケ関は、東京メトロと東武鉄道(東上線)で場所が違う、別の駅です。",
    "浅草": "浅草は、東京メトロ・都営地下鉄・東武鉄道と、つくばエクスプレスで場所が違う、別の駅です。",
    "弘明寺": "弘明寺は、京急電鉄と横浜市営地下鉄で場所が違う、別の駅です。",
}

MAX_TRANSFERS = 3
MAX_TWO_TRANSFERS = 2


def company_fares(origin: str, destination: str) -> list[Fare]:
    """1つの会社だけの運賃と、会社間の乗り継ぎの運賃を、安い順に並べる。

    1つの会社だけで行けるときは、それより安い乗り継ぎと、割引や特例のある乗り継ぎだけを加える。
    2回の乗り継ぎは、1回までの乗り継ぎより安いときだけ加える。
    """
    pair = [station_name(origin), station_name(destination)]
    for station in pair:
        if not any(station in c.STATIONS for c in transfer.COMPANIES):
            raise ValueError(f"扱っていない駅です: {station}")
    fares: list[Fare] = []
    if transfer.Jr.STATIONS.issuperset(pair):
        fares += fare.station_fares(*pair)
    refused = None
    for company in transfer.COMPANIES[1:]:
        if company.STATIONS.issuperset(pair) and company.NETWORK.connected(*pair):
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
                if place(found, end) not in {place(other, end) for other in [*fares, *shown]}:
                    shown.append(found)
    found = [*fares, *shown]

    def places(fare: Fare) -> tuple[bool, ...]:
        """別の場所にある同じ名前の駅の、どちらを使うか。"""
        return tuple(place(fare, end) for end in (0, 1) if pair[end] in DIFFERENT_PLACES)

    cheaper = [
        two
        for two in two_transfers.station_fares(*pair)
        if all(two.yen < one.yen for one in found if places(one) == places(two))
    ]
    return sorted([*found, *cheaper[:MAX_TWO_TRANSFERS]], key=lambda fare: fare.yen)


def fares_with_walks(origin: str, destination: str) -> list[Fare]:
    """company_fares に、近くの駅まで歩くと安くなる経路を1つ加える。"""
    fares = company_fares(origin, destination)
    walked = walking_fare(origin, destination, min((fare.yen for fare in fares), default=1 << 30))
    return [walked, *fares] if walked else fares


def place(found: Fare, end: int) -> str | None:
    """発駅(end が 0)か着駅(1)が、同じ名前の駅のうちのどれか(PLACES の呼び名)。"""
    section = found.route[-end]
    station = section.destination if end else section.origin
    for name, (shared, owners) in PLACES.items():
        if shared == station and any(section.line in lines(company) for company in owners):
            return name
    return None


def lines(company) -> tuple:
    return routes.LINES if company is transfer.Jr else company.LINES


def place_note(origin: str, destination: str) -> str:
    """同じ名前の別の駅があるときの注意。なければ空。"""
    return "".join(DIFFERENT_PLACES.get(station_name(s), "") for s in (origin, destination))
