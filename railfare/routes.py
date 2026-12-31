"""経路を探す。"""

import heapq
from collections.abc import Callable, Iterable
from decimal import Decimal
from functools import cache
from itertools import count, pairwise

from .lines import LINES, Line, Section

Route = tuple[Section, ...]
Edge = tuple[Line, str, str]  # 路線と、隣り合う2駅(乗る順)

LINE = {line.name: line for line in LINES}


# ---- 距離の測り方(0.1 km を1とする整数。None は通れない) ----


def by_operating_km(section: Section) -> int | None:
    """営業キロ。"""
    return int(section.distance * 10)


def by_calculated_km(section: Section) -> int | None:
    """運賃計算キロ。"""
    return int(section.calculated * 10)


def trunk_only(section: Section) -> int | None:
    return None if section.line.is_local else by_operating_km(section)


def local_only(section: Section) -> int | None:
    return by_operating_km(section) if section.line.is_local else None


Measure = Callable[[Section], int | None]


# ---- 範囲 ----


class Zone:
    """規則の図の太線区間。"""

    def __init__(self, *parts: tuple[str, str, str]) -> None:
        paths = [Section(LINE[name], a, b).path for name, a, b in parts]
        self.stations = frozenset(station for path in paths for station in path)
        self.edges = frozenset(frozenset(pair) for path in paths for pair in pairwise(path))


# 第86条第1項第1号の図の太線区間(東京山手線内)
YAMANOTE = Zone(
    ("山手線", "品川", "田端"),
    ("東海道本線", "東京", "品川"),
    ("東北本線", "東京", "田端"),
    ("中央本線", "神田", "代々木"),
    ("総武本線(御茶ノ水・錦糸町間)", "御茶ノ水", "秋葉原"),
)

# 第70条第1項の図の太線区間
CENTRAL_TOKYO = Zone(
    ("山手線", "品川", "田端"),
    ("東海道本線", "東京", "品川"),
    ("東北本線", "東京", "赤羽"),
    ("東北本線(尾久経由)", "日暮里", "赤羽"),
    ("赤羽線", "池袋", "赤羽"),
    ("中央本線", "神田", "代々木"),
    ("総武本線(御茶ノ水・錦糸町間)", "御茶ノ水", "錦糸町"),
    ("総武本線", "東京", "錦糸町"),
)

# 第69条第1項第2〜5号: 端から端まで通ると、別の経路(右。規則の○印)の営業キロで計算する路線。
REPLACED_LINES = {
    "東北本線(尾久経由)": (("東北本線", "日暮里", "赤羽"),),
    "東北本線(戸田公園経由)": (("東北本線", "赤羽", "大宮"),),
    "東海道本線(西大井経由)": (("東海道本線", "品川", "鶴見"),),
    "京葉線": (("総武本線", "東京", "千葉"), ("外房線", "千葉", "蘇我")),
}


# ---- 探す ----


@cache
def neighbors(station: str) -> tuple[Section, ...]:
    """隣の駅までの区間。"""
    result = []
    for line in LINES:
        names = list(line.stations)
        if station in line.stations:
            i = names.index(station)
            result += [
                Section(line, station, names[k])
                for k in (i - 1, i + 1)
                if 0 <= k < len(names)
            ]
    return tuple(result)


@cache
def steps(station: str, measure: Measure) -> tuple[tuple[Line, str, frozenset[str], int], ...]:
    """隣の駅へ乗る路線、隣の駅、2駅の組、距離。通れない区間は入れない。"""
    return tuple(
        (section.line, section.destination, frozenset((station, section.destination)), length)
        for section in neighbors(station)
        if (length := measure(section)) is not None
    )


def search(
    origin: str,
    measure: Measure,
    zone: Zone | None = None,
    closed: Iterable[str] = (),
    closed_edges: Iterable[frozenset[str]] = (),
) -> dict[str, tuple[Edge, ...]]:
    """発駅から各駅への最短経路(ダイクストラ法)。同じ距離なら乗り換えの少ないもの。"""
    closed, closed_edges = set(closed), set(closed_edges)
    order = count()
    queue = [(0, 0, next(order), origin, None, None)]
    done: dict[tuple[str, Line | None], tuple] = {}
    first: dict[str, tuple[str, str | None]] = {}
    while queue:
        distance, changes, _, station, line, previous = heapq.heappop(queue)
        state = (station, line and line.name)
        if state in done:
            continue
        done[state] = (previous, line)
        first.setdefault(station, state)
        for next_line, following, pair, length in steps(station, measure):
            if following in closed or pair in closed_edges or (zone and pair not in zone.edges):
                continue
            changed = line is not None and next_line is not line
            heapq.heappush(
                queue,
                (distance + length, changes + changed, next(order), following, next_line, state),
            )

    # done は近い順なので、1つ前の駅までの経路は、いつも先にできている。
    edges: dict[tuple[str, str | None], tuple[Edge, ...]] = {}
    for state, (previous, line) in done.items():
        edges[state] = (*edges[previous], (line, previous[0], state[0])) if previous else ()
    return {station: edges[state] for station, state in first.items()}


@cache
def search_all(origin: str, measure: Measure, zone: Zone | None = None) -> dict:
    return search(origin, measure, zone)


def to_route(edges: Iterable[Edge]) -> Route:
    """1駅ずつの経路を、路線ごとの区間にまとめる。"""
    sections: list[Section] = []
    for line, a, b in edges:
        if sections and sections[-1].line is line:
            sections[-1] = Section(line, sections[-1].origin, b)
        else:
            sections.append(Section(line, a, b))
    return tuple(sections)


def path(route: Route) -> tuple[str, ...]:
    return (route[0].origin, *(station for section in route for station in section.path[1:]))


def length(route: Route) -> Decimal:
    return sum((section.distance for section in route), Decimal(0))


def via(route: Route) -> str:
    """経路の呼び名。乗り換える駅で表す。"""
    if len(route) == 1:
        return f"{route[0].line.name}のみ"
    return "・".join(section.destination for section in route[:-1]) + "経由"


def check_stations(origin: str, destination: str) -> None:
    for station in (origin, destination):
        if not neighbors(station):
            raise ValueError(f"扱っていない駅です: {station}")
    if origin == destination:
        raise ValueError(f"発駅と着駅が同じです: {origin}")


def cheapest_candidates(origin: str, destination: str) -> list[Route]:
    """いちばん安い経路になりうる経路。

    運賃は距離が延びても下がらないので、幹線だけ、地方交通線だけ、両方を使う場合の
    それぞれで最短の経路だけを比べればよい。両方を使う場合は、10 km までは営業キロ、
    それを超えると運賃計算キロで決まるので、2通りの最短を調べる。
    """
    found = []
    for measure in (by_calculated_km, by_operating_km, trunk_only, local_only):
        edges = search_all(origin, measure).get(destination)
        if edges:
            found.append(to_route(edges))
    for a, b in ((origin, destination), (destination, origin)):
        if a in YAMANOTE.stations and b not in YAMANOTE.stations:
            route = through_tokyo_exit(a, b)
            found.append(route if a == origin else reverse(route))
    return unique(found)


def through_tokyo_exit(origin: str, destination: str) -> Route:
    """東京駅からの最短経路と同じ駅から、東京山手線内の外へ出る経路(第87条のため)。"""
    edges = search_all("東京", by_calculated_km)[destination]
    inside = 0
    while inside < len(edges) and edges[inside][2] in YAMANOTE.stations:
        inside += 1
    head = search_all(origin, by_operating_km, YAMANOTE)[edges[inside][1]]
    return to_route((*head, *edges[inside:]))


def reverse(route: Route) -> Route:
    return tuple(Section(s.line, s.destination, s.origin) for s in reversed(route))


def unique(routes: Iterable[Route]) -> list[Route]:
    """通る駅が同じ経路を1つにする。"""
    return list({path(route): route for route in reversed(list(routes))}.values())[::-1]


def short_routes(origin: str, destination: str, limit: int) -> list[Route]:
    """運賃計算キロの短い順に、同じ駅を2度通らない経路を limit 個まで探す(Yen の方法)。"""

    def cost(edges: tuple[Edge, ...]) -> int:
        return sum(by_calculated_km(Section(*edge)) for edge in edges)

    def stations(edges: tuple[Edge, ...]) -> tuple[str, ...]:
        return (edges[0][1], *(edge[2] for edge in edges))

    found = [search_all(origin, by_calculated_km)[destination]]
    waiting: dict[tuple[str, ...], tuple[Edge, ...]] = {}
    while len(found) < limit:
        latest = found[-1]
        for i in range(len(latest)):
            head = latest[:i]
            here = stations(latest)[: i + 1]
            if len(neighbors(here[-1])) <= 2 and i > 0:
                continue  # 分かれ道のない駅
            used = {
                frozenset(stations(edges)[i : i + 2])
                for edges in found
                if stations(edges)[: i + 1] == here
            }
            tail = search(here[-1], by_calculated_km, None, here[:-1], used).get(destination)
            if tail:
                candidate = (*head, *tail)
                waiting.setdefault(stations(candidate), candidate)
        for edges in found:
            waiting.pop(stations(edges), None)
        if not waiting:
            break
        found.append(waiting.pop(min(waiting, key=lambda key: cost(waiting[key]))))
    return [to_route(edges) for edges in found]


# ---- 計算に使う経路の決まり ----


def replaced_line(route: Route) -> str | None:
    """第69条第1項で、別の経路の営業キロを使うことになる路線。なければ None。

    別の経路の線路にもまたがって乗るときは当てはまらない(同項本文)。
    """
    used = {(s.line.name, frozenset(pair)) for s in route for pair in pairwise(s.path)}
    for section in route:
        name, stations = section.line.name, tuple(section.line.stations)
        if name in REPLACED_LINES and {section.origin, section.destination} == {
            stations[0],
            stations[-1],
        }:
            other = {
                (line, frozenset(pair))
                for line, a, b in REPLACED_LINES[name]
                for pair in pairwise(Section(LINE[line], a, b).path)
            }
            if not used & other:
                return name
    return None


def is_fare_route(route: Route) -> bool:
    """運賃計算にそのまま使える経路か。使えない経路は、別の経路の運賃になる。"""
    if replaced_line(route):
        return False  # 第69条第1項、第70条第2項
    crossing = crossing_of_central_tokyo(route)
    if crossing is None:
        return True
    entry, exit_, km = crossing
    return km == shortest_in(CENTRAL_TOKYO, entry, exit_)  # 第70条第1項


def crossing_of_central_tokyo(route: Route) -> tuple[str, str, Decimal] | None:
    """第70条の太線区間を通過するなら、入る駅、出る駅、その間の営業キロ。"""
    stations = path(route)
    inside = [i for i, station in enumerate(stations) if station in CENTRAL_TOKYO.stations]
    if len(inside) < 2 or inside[0] == 0 or inside[-1] == len(stations) - 1:
        return None
    before = distances_along(route)
    return stations[inside[0]], stations[inside[-1]], before[inside[-1]] - before[inside[0]]


def distances_along(route: Route) -> list[Decimal]:
    """発駅から、経路の各駅までの営業キロ。"""
    result = [Decimal("0.0")]
    for section in route:
        base = result[-1]
        start = section.line.stations[section.origin]
        result += [base + abs(section.line.stations[s] - start) for s in section.path[1:]]
    return result


def charged_length(route: Route) -> Decimal:
    """運賃計算に使う営業キロ(第87条で置きかえた後)。"""
    adjustment = tokyo_adjustment(route)
    return length(route) + (adjustment[2] if adjustment else 0)


def shortest_in(zone: Zone, a: str, b: str) -> Decimal:
    """太線区間の中だけを通る最短の営業キロ。"""
    if a == b:
        return Decimal("0.0")
    return length(to_route(search_all(a, by_operating_km, zone)[b]))


def tokyo_adjustment(route: Route) -> tuple[str, str, Decimal] | None:
    """第87条: 東京山手線内の駅を東京駅に置きかえるなら、その駅、外の駅、営業キロの差。"""
    for direction in (route, reverse(route)):
        stations = path(direction)
        inside = [station in YAMANOTE.stations for station in stations]
        if not inside[0] or inside[-1] or stations[0] == "東京":
            continue
        last = inside.index(False) - 1  # 東京山手線内の最後の駅
        if any(inside[last + 1 :]):
            return None  # 外に出てから、また東京山手線内を通る
        along = distances_along(direction)
        change = shortest_in(YAMANOTE, "東京", stations[last]) - along[last]
        if 100 < along[-1] + change <= 200:
            return stations[0], stations[-1], change
    return None
