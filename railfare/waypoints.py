"""途中の駅を指定した経路の普通旅客運賃を計算する。

「ここから、ここを通って(ここで降りて)、ここまで」の経路を探し、必要なきっぷの額を足す。

- 1つの会社に続けて乗る間は、1枚のきっぷとして計算する。遠回りしても運賃の計算に使う経路は
  変わらない会社(DETOUR)では、指定した駅を通る遠回りの経路にも、同じ額で乗れる。
- 1枚のきっぷでは、同じ駅を2回通れない。来た道を戻るときは、通る駅できっぷを分ける。
- 途中で降りる駅では、きっぷが終わる。降りる駅で区間に分けて、別々に計算する。
  次の区間は、名前の違う近くの駅(nearby)まで歩いて、そこから乗ってもよい。
- 会社の間の乗り継ぎは、指定した駅と駅の間でそれぞれ2回まで。
"""

import heapq
from collections import deque
from collections.abc import Collection
from dataclasses import dataclass, replace
from functools import cache
from itertools import combinations, count, pairwise, product

from . import metro, routes, seibu, toei, tokyu
from .fare import Step, station_name
from .lines import Section
from .routes import Route
from .subway import half_rounded_up
from .transfer import COMPANIES, LABELS, NAMES, Jr, TransferFare, rides, stop_name
from .two_transfers import LINKS, Leg, connects, together

MAX_WAYPOINTS = 5
DIRECT = "乗り継ぎなし"
MAX_TRANSFERS = 2  # 指定した駅と駅の間で
MAX_ROUTES = 3
MAX_LABELS = 3  # 同じ駅に着く途中の経路を、安い順にいくつまで残すか
MARGIN = 70  # 連絡きっぷの割引のいちばん大きい額
# どの会社のきっぷも、これより安くはない(tests/test_waypoints.py で確かめている)。
MIN_FARE = 140
YEN_PER_KM = 8
MAX_STEPS = 300  # 遠回りの経路を探すのをあきらめるまでの回数
FEW_STEPS = 40  # 候補が多いときに、後の方の候補にかける回数
CAREFUL = 80  # 遠回りの候補のうち、安い方からいくつまで MAX_STEPS をかけて調べるか

# 名前は同じでも場所が違う駅の、区別した呼び名 → (駅名, JR東日本の駅か)
PLACES = {
    "入谷(相模線)": ("入谷", True),
    "入谷(日比谷線)": ("入谷", False),
    "小川町(八高線)": ("小川町", True),
    "小川町(新宿線)": ("小川町", False),
    "大和(水戸線)": ("大和", True),
    "大和(小田急・相鉄)": ("大和", False),
}

# 運賃の計算に使う経路と違う経路に乗れる決まり。ない会社では、遠回りの経路を答えない。
DETOUR = {
    Jr: "第157条第2項",
    metro: "第82条第1項",
    toei: "第56条の2第1項",
    seibu: "第159条・第160条",
    tokyu: "公式サイト「運賃について」",
}

Point = tuple[str, bool | None]  # 駅名と、JR東日本の駅か(None は区別しない)


# ---- 改札を出る乗り換えの制限 ----

# 発駅か着駅から乗換駅までの運賃が、きっぷの運賃より高いと、そこで乗り換えられない線の組。
# 東京メトロ 旅客営業規程 第83条第1項。大手町・池袋・新宿三丁目は、改札を出ずに
# 乗り換えられる(同条第3項)ので入れない。
METRO_GATES = (
    ("上野", "銀座線", "日比谷線"),
    ("飯田橋", "東西線", "有楽町線 南北線"),
    ("日比谷 有楽町", "日比谷線 千代田線", "有楽町線"),
    ("淡路町 新御茶ノ水", "丸ノ内線", "千代田線"),
    ("三越前", "銀座線", "半蔵門線"),
    ("上野広小路 仲御徒町", "銀座線", "日比谷線"),
    ("渋谷", "銀座線", "副都心線"),
    ("人形町 水天宮前", "日比谷線", "半蔵門線"),
    ("築地 新富町", "日比谷線", "有楽町線"),
    ("銀座 銀座一丁目", "銀座線 丸ノ内線 日比谷線", "有楽町線"),
    ("虎ノ門 虎ノ門ヒルズ", "銀座線", "日比谷線"),
)
# 東京都地下高速電車旅客営業規程 第56条の2第1項の表
TOEI_GATES = (
    ("東日本橋 馬喰横山", "浅草線", "新宿線"),
    ("蔵前", "浅草線", "大江戸線"),
)


def gate_pairs(table) -> frozenset:
    """(駅, 線) から (駅, 線) への、制限のある乗り換え。"""
    found = set()
    for names, first, second in table:
        stations = names.split()
        for a in first.split():
            for b in second.split():
                for s in stations:
                    for t in stations:
                        found |= {((s, a), (t, b)), ((t, b), (s, a))}
    return frozenset(found)


GATES = {metro: gate_pairs(METRO_GATES), toei: gate_pairs(TOEI_GATES)}


# ---- 1つの会社の中の、駅を通る経路 ----


@cache
def neighbors(company, station: str) -> tuple[tuple[str, Section | None, int], ...]:
    """隣の駅、乗る区間(歩くときは None)、距離(0.1 km を1とする)。"""
    if company is Jr:
        sections = routes.neighbors(station)
    else:
        sections = company.NETWORK.sections(station)
    return (
        *((s.destination, s, int(s.distance * 10)) for s in sections),
        *((other, None, 0) for other in company.linked(station)),
    )


@cache
def distances_to(company, goal: str) -> dict[str, int]:
    """各駅から goal までの、いちばん短い距離(0.1 km を1とする)。"""
    found: dict[str, int] = {}
    queue = [(0, goal)]
    while queue:
        km, station = heapq.heappop(queue)
        if station in found:
            continue
        found[station] = km
        for other, _, more in neighbors(company, station):
            if other not in found:
                heapq.heappush(queue, (km + more, other))
    return found


def between(graph: dict, a: str, middle: str, b: str, closed: set[str]) -> bool:
    """a から middle を通って b へ、closed の駅を通らず、同じ駅を2回通らずに行けるか。

    middle から a と b へ、駅を共有しない2本の道があるかを調べる(流量2の最大流)。
    """
    # 1本目の道。a か b の近い方に着く。
    first = trace(graph, middle, {a, b}, closed, {})
    if first is None:
        return False
    # 2本目の道。1本目の駅に入ったら、1本目を逆にたどるしかない。
    after = dict(pairwise(first))
    back = {two: one for one, two in after.items()}
    goal = b if first[-1] == a else a
    return trace(graph, middle, {goal}, closed, back, after.get(middle)) is not None


def trace(
    graph: dict, start: str, goals: set[str], closed: set[str], back: dict[str, str], used: str | None = None
) -> list[str] | None:
    """start から goals のどれかへの道。back は、もうある道の (駅 → 1つ前の駅)。"""
    previous: dict[tuple[str, bool], tuple[str, bool] | None] = {(start, False): None}
    queue = deque([(start, False)])
    while queue:
        node = queue.popleft()
        station, stuck = node  # stuck: もうある道の駅に入ったばかりで、逆にたどるしかない
        if station in goals:
            stations = []
            step: tuple[str, bool] | None = node
            while step is not None:
                stations.append(step[0])
                step = previous[step]
            return stations[::-1]
        nexts = []
        if station in back and station != start:
            before = back[station]
            if before != start:
                nexts.append((before, False))
        if not stuck:
            for other, _, _ in graph[station]:
                if other in closed or other == start or (station == start and other == used):
                    continue
                if back.get(other) != station and back.get(station) != other:
                    nexts.append((other, other in back))
        for following in nexts:
            if following not in previous:
                previous[following] = node
                queue.append(following)
    return None


def shortest_through(graph: dict, a: str, middle: str, b: str, closed: set[str]) -> tuple[int, tuple] | None:
    """a から middle を通って b へ、同じ駅を2回通らない、いちばん短い道。(長さ, 区間の並び)

    middle から a と b へ、駅を共有しない2本の道の、長さの合計を最小にする(最小費用流)。
    駅は「入る側」(False)と「出る側」(True)に分け、1駅に1本しか通さない。
    """
    flow: dict[tuple, tuple] = {}  # (から, まで) → (長さ, 区間)
    for _ in range(2):
        best: dict[tuple, int] = {(middle, True): 0}
        previous: dict[tuple, tuple] = {}
        queue = deque([(middle, True)])
        while queue:  # 長さが負の辺もあるので、ベルマン・フォード法で探す
            node = queue.popleft()
            station, out = node
            nexts = []
            if out:
                for other, chain, km in graph[station]:
                    edge = (node, (other, False))
                    if other not in closed and other != middle and edge not in flow:
                        nexts.append(((other, False), km, (km, chain)))
                if ((station, False), node) in flow:
                    nexts.append(((station, False), 0, None))
            else:
                if station not in (a, b) and (node, (station, True)) not in flow:
                    nexts.append(((station, True), 0, (0, None)))
                for one, two in flow:
                    if two == node and one[1]:
                        nexts.append((one, -flow[one, two][0], None))
            for following, km, edge in nexts:
                if best[node] + km < best.get(following, 1 << 60):
                    best[following] = best[node] + km
                    previous[following] = (node, edge)
                    queue.append(following)
        ends = [(best[(end, False)], end) for end in (a, b)
                if (end, False) in best and ((end, False), "end") not in flow]
        if not ends:
            return None
        node = (min(ends)[1], False)
        flow[node, "end"] = (0, None)
        while node in previous:
            before, edge = previous[node]
            if edge is None:
                del flow[node, before]
            else:
                flow[before, node] = edge
            node = before

    def follow(end: str) -> list[tuple]:
        """middle から end への道の区間を、end の側から並べる。"""
        chains_, node = [], (end, False)
        while node != (middle, True):
            before = next(one for one, two in flow if two == node)
            if before[1]:
                chains_.append((before[0], node[0], flow[before, node][1]))
            node = before
        return chains_

    to_middle = [(two, one, reverse_chain(chain)) for one, two, chain in follow(a)]
    onward = follow(b)[::-1]
    return sum(km for km, _ in flow.values()), (*to_middle, *onward)


def reverse_chain(chain: tuple | None) -> tuple | None:
    return chain and tuple((line, b, a) for line, a, b in reversed(chain))


@cache
def ride(company, points: tuple[str, ...], steps: int = MAX_STEPS) -> Route | None:
    """points の駅を順に通り、同じ駅を2回通らない、いちばん短い経路。なければ None。"""
    origin, destination = points[0], points[-1]
    plain = company.station_fare(origin, destination).route
    if len(points) == 2:
        return plain
    passed = path(plain)
    if [s for s in passed if s in points] == list(points):
        return plain
    if company not in DETOUR or len(set(points)) < len(points):
        return None
    graph = chains(company, points)
    for one, two, three in combinations(points, 3):
        if not between(graph, one, two, three, set()):
            return None
    found, finished = explore(company, points, 1, steps)
    if not finished:
        # 経路の組み合わせが多すぎるとき。長さは最短とは限らないが、通れる経路を探す。
        # 逆の向きから探すと、早く見つかることがある。
        found, finished = explore(company, points[::-1], 5, steps * 2)
        found = found and routes.reverse(found)
        if not finished:
            found, _ = explore(company, points, 5, steps * 2)
    return found


def explore(company, points: tuple[str, ...], weight: int, steps: int) -> tuple[Route | None, bool]:
    """points を順に通る経路を、steps 回まで探す。(経路, 調べ終わったか)

    weight が 1 なら、いちばん短い経路が見つかる。大きくすると、短いとは限らないが早く見つかる。
    """
    origin, destination = points[0], points[-1]
    graph = chains(company, points)
    ticket = company.station_fare(origin, destination).yen

    def blocked(station: str, line: str, other: str, next_line: str) -> bool:
        """改札を出る乗り換えの制限にかかるか。"""
        if ((station, line), (other, next_line)) not in GATES.get(company, ()):
            return False
        return any(
            rides(company, end, stop) and company.station_fare(end, stop).yen > ticket
            for end, stop in ((origin, station), (other, destination))
        )

    index = {station: 1 << k for k, station in enumerate(graph)}
    # 歩いて乗り換えられる駅は、1つの駅と同じに扱う。
    group = {
        station: sum(index[near] for near in (station, *company.linked(station)) if near in index)
        for station in graph
    }

    def possible(station: str, visited: int, i: int) -> bool:
        """まだ通っていない駅だけを通って、残りの駅を順に通れそうか。"""
        closed = {s for s in graph if visited & index[s]} - {station}
        if i == len(points) - 1:
            return trace(graph, station, {destination}, closed, {}) is not None
        later = set(points[i + 2 :])
        return between(graph, station, points[i], points[i + 1], closed | later) and all(
            between(graph, points[k - 1], points[k], points[k + 1], closed | {station})
            for k in range(i + 1, len(points) - 1)
        )

    ahead = [distances_to(company, point) for point in points]
    rest = [0] * (len(points) + 1)
    for i in range(len(points) - 2, 0, -1):
        rest[i] = rest[i + 1] + ahead[i + 1][points[i]]

    order = count()
    # (見積もった長さ, 乗り換え, 番号, ここまでの長さ, 駅, 次に通る駅の番号, 通った駅, 区間, 歩いた元の駅)
    queue: list[tuple] = [
        (ahead[1][origin] + rest[1], 0, next(order), 0, origin, 1, index[origin], (), None)
    ]
    for _ in range(steps):
        if not queue:
            return None, True
        _, changes, _, km, station, i, visited, edges, walked = heapq.heappop(queue)
        if i == len(points):
            return routes.to_route(edge for chain in edges for edge in chain), True
        if station == points[i]:
            i += 1
            if i == len(points):
                return routes.to_route(edge for chain in edges for edge in chain), True
        if i == len(points) - 2 and company not in GATES:
            # 通る駅の残りが1つなら、最後までのいちばん短い道が決まる。
            closed = {s for s in graph if visited & index[s]} - {station}
            rest_way = shortest_through(graph, station, points[i], destination, closed)
            if rest_way:
                more, way = rest_way
                done = (km + more, destination, len(points), visited, (*edges, *(c for _, _, c in way)), None)
                heapq.heappush(queue, (km + more, changes, next(order), *done))
            continue
        if not possible(station, visited, i):
            continue
        later = points[i + 1 :]
        for other, chain, more in graph[station]:
            if visited & index[other] or other in later:
                continue
            if chain is None:
                if walked or not edges or other == destination:
                    continue
                state = (changes, km, other, i, visited | index[other], edges, station)
            else:
                line, change = chain[0][0], 0
                if edges and edges[-1][-1][0] is not line:
                    if blocked(walked or station, edges[-1][-1][0].name, station, line.name):
                        continue
                    change = 1
                if group[other] & visited & ~index[station]:
                    continue
                state = (
                    changes + change, km + more, other, i, visited | index[other], (*edges, chain), None
                )
            guess = ahead[i].get(other)
            if guess is not None:
                ahead_km = (guess + rest[i]) * weight
                heapq.heappush(queue, (state[1] + ahead_km, state[0], next(order), *state[1:]))
    return None, False


@cache
def chains(company, stops: tuple[str, ...] = ()) -> dict[str, list[tuple[str, tuple | None, int]]]:
    """分かれ道の駅と stops の駅だけの路線網。間の駅はまとめる。

    駅 → (次の駅, 1駅ずつの (路線, 駅, 駅)。歩くときは None, 距離) の一覧。
    """
    if stops:
        graph = chains(company, stops[:-1])
        return graph if stops[-1] in graph else split_chain(graph, stops[-1])
    kept = {
        s
        for s in company.STATIONS
        if company.linked(s)
        or len(neighbors(company, s)) != 2
        or len({section.line.name for _, section, _ in neighbors(company, s)}) != 1
    }
    graph = {}
    for start in kept:
        graph[start] = []
        for other, section, km in neighbors(company, start):
            if section is None:
                graph[start].append((other, None, 0))
                continue
            edges, before = [(section.line, start, other)], start
            while other not in kept:
                before, (other, section, more) = other, next(
                    item for item in neighbors(company, other) if item[0] != before
                )
                edges.append((section.line, before, other))
                km += more
            graph[start].append((other, tuple(edges), km))
    return graph


def split_chain(graph: dict, stop: str) -> dict:
    """まとめた区間の途中にある stop で、区間を2つに分ける。"""
    result = {**graph, stop: []}
    for start, ways in graph.items():
        for way in ways:
            other, chain, _ = way
            cut = next((i for i, edge in enumerate(chain or ()) if edge[2] == stop), None)
            if cut is None:
                continue
            head, tail = chain[: cut + 1], chain[cut + 1 :]
            result[start] = [w for w in result[start] if w is not way]
            result[start].append((stop, head, chain_length(head)))
            result[stop].append((other, tail, chain_length(tail)))
    return result


def chain_length(chain: tuple) -> int:
    line, first, last = chain[0][0], chain[0][1], chain[-1][2]
    return int(Section(line, first, last).distance * 10)


def path(route: Route) -> tuple[str, ...]:
    """通る駅を順に並べる。歩いて乗り換えるときは、両方の駅が入る。"""
    stations = [route[0].origin]
    for section in route:
        stations += [s for s in section.path if s != stations[-1]]
    return tuple(stations)


# ---- 会社をまたぐ経路 ----


@dataclass(frozen=True)
class Ride:
    """1つの会社に続けて乗る区間。"""

    leg: Leg
    points: tuple[str, ...]  # 乗る駅、通るように指定した駅、降りる駅
    steps: int = MAX_STEPS

    @property
    def route(self) -> Route:
        return ride(self.leg[0], self.points, self.steps)

    @property
    def fare(self):
        return self.leg[0].station_fare(*self.leg[1:])

    @property
    def detours(self) -> bool:
        return path(self.route) != path(self.fare.route)


@dataclass(frozen=True)
class WaypointFare(TransferFare):
    company: str = ""
    route_note: str = ""
    child_rule: str = ""
    tickets: int = 1  # きっぷの枚数
    remarks: str = ""  # route_note のうち、枚数のほかの注意
    counts: tuple[int, ...] = ()  # 1つの会社に続けて乗る区間ごとの、route の要素の数
    stops: tuple[int, ...] = ()  # そのうち、最後の駅で改札を出て降りる区間の番号
    walks: int = 0  # 降りた駅から別の駅まで歩く回数

    rulebook = "それぞれの会社の規則"


STOPS: dict[object, set[str]] = {company: set() for company in COMPANIES}
CHANGES: dict[tuple[object, str], list[tuple[object, str]]] = {}
for (_x, _y), _connections in LINKS.items():
    for _a, _b in _connections:
        STOPS[_x].add(_a)
        STOPS[_y].add(_b)
        CHANGES.setdefault((_x, _a), []).append((_y, _b))
        CHANGES.setdefault((_y, _b), []).append((_x, _a))


@cache
def subway_pair(a: str, b: str) -> int | None:
    """東京メトロの a と都営の b の間の運賃。どこで乗り継いでも、いちばん安い経路の額(第4条第2項)。"""
    return min(
        (
            together((metro, a, m), (toei, t, b))[0]
            for m, t in LINKS[metro, toei]
            if connects(metro, toei, a, m, t, b)
        ),
        default=None,
    )


@cache
def pair_fare(one: Leg, two: Leg) -> tuple[int, int, tuple[Step, ...]]:
    """続けて乗る2社の、連絡きっぷの運賃。(大人, 小児, 割引の計算)"""
    yen, child, steps, _ = together(one, two)
    if {one[0], two[0]} == {metro, toei}:
        ends = (one[1], two[2]) if one[0] is metro else (two[2], one[1])
        cheapest = subway_pair(*ends)
        if cheapest is not None and cheapest < yen:
            text = (
                "東京メトロと都営は、どこで乗り継いでも、いちばん安い経路の額で計算する"
                f"(70 円引きの後) = {cheapest} 円"
            )
            return cheapest, half_rounded_up(cheapest), (Step("連絡運輸規程 第4条第2項", text),)
    return yen, child, tuple(steps)


def split_tickets(legs: tuple[Leg, ...]) -> tuple[int, tuple[int, ...]]:
    """いちばん安いきっぷの分け方。(合計, 連絡きっぷにする所が何番目からか)"""
    totals: list[tuple[int, tuple[int, ...]]] = [(0, ())]
    for i, (company, a, b) in enumerate(legs):
        best = (totals[i][0] + company.station_fare(a, b).yen, totals[i][1])
        if i and legs[i - 1][0] is not company:
            total = totals[i - 1][0] + pair_fare(legs[i - 1], legs[i])[0]
            if total < best[0]:
                best = (total, (*totals[i - 1][1], i - 1))
        totals.append(best)
    return totals[-1]


def serves(company, point: Point) -> bool:
    station, jr = point
    return station in company.STATIONS and (jr is None or jr == (company is Jr))


def as_point(name: str) -> Point:
    name = station_name(name)
    if name in PLACES:
        return PLACES[name]
    if not any(name in company.STATIONS for company in COMPANIES):
        raise ValueError(f"扱っていない駅です: {name}")
    return name, None


@cache
def nearby(point: Point) -> tuple[Point, ...]:
    """歩いて乗り換えられる、名前の違う駅。乗り継ぎの資料に、乗り換えられると書かれている組だけ。"""
    station = point[0]
    found = {
        (other, name)
        for company in COMPANIES
        if serves(company, point)
        for other, name in (
            *CHANGES.get((company, station), ()),
            *((company, name) for name in company.linked(station)),
        )
        if name != station
    }
    shared = {name for name, _ in PLACES.values()}
    return tuple(
        sorted({(name, company is Jr if name in shared else None) for company, name in found}, key=lambda p: p[0])
    )


def distances_everywhere(goal: str) -> dict[tuple[object, str], int]:
    """どの会社の線に乗ってもよいときの、各駅から goal までのいちばん短い距離(0.1 km を1とする)。"""
    found: dict[tuple[object, str], int] = {}
    order = count()
    queue = [(0, next(order), company, goal) for company in COMPANIES if goal in company.STATIONS]
    while queue:
        km, _, company, station = heapq.heappop(queue)
        if (company, station) in found:
            continue
        found[company, station] = km
        for other, _, more in neighbors(company, station):
            heapq.heappush(queue, (km + more, next(order), company, other))
        for other, boarding in CHANGES.get((company, station), ()):
            heapq.heappush(queue, (km, next(order), other, boarding))
    return found


def search(points: list[Point]) -> list[tuple[Ride, ...]]:
    """points を順に通る経路を、安い順に探す。

    2つ目からは、それより安いどの経路よりも、きっぷの枚数が少ないか、はっきり短いものだけにする。
    """
    order = count()
    last = len(points) - 1
    queue: list[tuple] = []
    found: list[tuple[Ride, ...]] = []
    remaining = distances_everywhere(points[-1][0])
    results: list[tuple[int, float]] = []  # 答えにした経路の、きっぷの枚数と長さ

    def least(company, stop: str) -> int:
        """stop から降りる駅までに、少なくともかかる額(割引を引いた後)。"""
        return max(MIN_FARE, remaining[company, stop] * YEN_PER_KM // 10) - MARGIN

    def hopeless(tickets: int, km) -> bool:
        """もう答えにした経路より、枚数も長さも良くならないか。"""
        return any(tickets >= n and km >= shorter for n, shorter in results)

    def start(before: tuple[Ride, ...], state: tuple, company, origin: str, reached: int, changes: int):
        """company に origin から乗る。reached は、もう通った駅の番号。

        state は、ここまでの (合計, 最後の区間を除いた合計, 長さ)。
        """
        total, base, km = state
        previous = before[-1].leg if before else None
        again = previous is not None and previous[0] is company
        following = points[reached + 1]
        if origin == following[0] and serves(company, following):
            reached, changes = reached + 1, 0
            if reached == last:
                return
        middle: tuple[str, ...] = ()
        for i in range(reached + 1, last + 1):
            station, here = points[i][0], serves(company, points[i])
            for goal in STOPS[company] | {station} if here else STOPS[company]:
                if goal in middle or not rides(company, origin, goal):
                    continue
                leg = (company, origin, goal)
                if previous and not again and not connects(
                    previous[0], company, previous[1], previous[2], origin, goal
                ):
                    continue
                fare = company.station_fare(origin, goal)
                yen = total + fare.yen
                distance = km + shortest(company, (origin, *middle, goal))
                if previous and not again:
                    yen = min(yen, base + pair_fare(previous, leg)[0])
                if hopeless(len(before) + 1, distance):
                    continue
                hit = here and goal == station
                finished = hit and i == last
                heapq.heappush(
                    queue,
                    (
                        yen if finished else yen + least(company, goal),
                        yen,
                        len(before) + 1,
                        distance,
                        next(order),
                        (before, leg, (origin, *middle, goal)),
                        i if hit else i - 1,
                        0 if hit or middle else changes,
                        total,
                    ),
                )
            if not here or station == origin or station not in distances_to(company, origin):
                break
            middle = (*middle, station)

    for company in COMPANIES:
        if serves(company, points[0]):
            start((), (0, 0, 0), company, points[0][0], 0, 0)

    done: dict[tuple, list[tuple]] = {}
    tried = 0
    while queue and len(found) < MAX_ROUTES:
        guess, yen, tickets, km, _, (before, leg, stops), reached, changes, base = heapq.heappop(queue)
        if results and guess > limit:
            break
        company, _, stop = leg
        better = done.setdefault((company, stop, reached), [])
        # ここまでが安くても、次の会社との割引で逆転することがあるので、少し余裕を持たせて比べる。
        if hopeless(tickets, km) or any(
            yen >= other[0] + MARGIN and tickets >= other[1] and changes >= other[2] and km >= other[3]
            for other in better
        ):
            continue
        if sum(tickets >= other[1] and changes >= other[2] for other in better) >= MAX_LABELS:
            continue
        tried += len(stops) > 2
        this = Ride(leg, stops, MAX_STEPS if tried <= CAREFUL else FEW_STEPS)
        if this.route is None:
            continue
        if before and before[-1].leg[0] is company:
            # 前と同じ会社にもう一度乗るのは、来た道を戻るときだけ。
            if not set(path(before[-1].route)[:-1]) & set(path(this.route)[1:]):
                continue
        better.append((yen, tickets, changes, km))
        ridden = (*before, this)
        if reached == last:
            real = length(ridden)
            if not hopeless(tickets, real):
                found.append(ridden)
                results.append((tickets, float(real) * 0.9))
                limit = yen * 3 + 300 if len(found) == 1 else limit
            continue
        state = (yen, base, km)
        if stop == points[reached][0]:
            start(ridden, state, company, stop, reached, 0)
        if changes < MAX_TRANSFERS:
            for other, boarding in CHANGES.get((company, stop), ()):
                start(ridden, state, other, boarding, reached, changes + 1)
    return found


def shortest(company, points: tuple[str, ...]) -> float:
    """points を順に通る長さの下限(同じ駅を2回通ってもよいときの、いちばん短い長さ)。"""
    return sum(distances_to(company, b)[a] for a, b in pairwise(points)) / 10


def length(rides_: tuple[Ride, ...]):
    return sum(section.distance for r in rides_ for section in r.route)


def prepare() -> None:
    """乗り継ぐ駅の間の運賃を、先に計算して覚えておく。"""
    for company in COMPANIES:
        for a in STOPS[company]:
            for b in STOPS[company]:
                if rides(company, a, b):
                    company.station_fare(a, b)


# ---- 答え ----


def waypoint_fares(names: list[str], stops: Collection[int] = ()) -> list[WaypointFare]:
    """乗る駅、途中の駅、降りる駅を順に並べた names の運賃を、安い順に求める。

    stops は、途中の駅のうち、改札を出て降りる駅の番号(names の何番目か。乗る駅が 0)。
    ほかの途中の駅は、改札を出ずに通る。降りる駅できっぷは終わるので、区間ごとに計算して足す。
    降りた駅の次は、名前の違う近くの駅まで歩いて、そこから乗る経路も調べる。
    """
    points = [as_point(name) for name in names]
    last = len(points) - 1
    if last - 1 > MAX_WAYPOINTS:
        raise ValueError(f"途中の駅は {MAX_WAYPOINTS} つまでにしてください")
    if not all(0 < i < last for i in stops):
        raise ValueError("途中で降りる駅は、乗る駅と降りる駅の間から選んでください")
    for a, b in pairwise(points):
        if a == b:
            raise ValueError(f"同じ駅が続いています: {a[0]}")
    parts = []
    for a, b in pairwise((0, *sorted(set(stops)), last)):
        ways = [points[a : b + 1]]
        if a:
            for near in nearby(points[a]):
                # 歩いた先が次に通る駅なら、そこはもう通ったことにする。
                rest = points[a + 1 : b + 1]
                rest = rest[1:] if near[0] == rest[0][0] else rest
                if rest:
                    ways.append([near, *rest])
        found = [
            replace(build(rides_), walks=int(i > 0)) for i, way in enumerate(ways) for rides_ in search(way)
        ]
        if not found:
            raise ValueError(
                f"{points[a][0]}から{points[b][0]}まで、この順に駅を通る経路が見つかりません。"
                "途中の駅を減らすか、順番を変えてください"
            )
        parts.append(select(found) if len(ways) > 1 else found)
    if len(parts) == 1:
        return parts[0]

    return select([join(choice) for choice in product(*parts)])


def select(fares: list[WaypointFare]) -> list[WaypointFare]:
    """安い順に並べ、それより安いどの経路よりも、枚数か歩く回数が少ないか、はっきり短いものを選ぶ。"""
    shown: list[WaypointFare] = []
    for fare in sorted(fares, key=lambda fare: (fare.yen, fare.walks, fare.tickets, fare.operating_km)):
        if all(
            fare.tickets < other.tickets
            or fare.walks < other.walks
            or fare.operating_km < other.operating_km * 9 / 10
            for other in shown
        ):
            shown.append(fare)
    # 歩く回数がいちばん少ない経路は、必ず入れる。
    least = min(shown, key=lambda fare: fare.walks)
    chosen = shown[:MAX_ROUTES]
    return chosen if least in chosen else [*chosen[:-1], least]


def join(parts: tuple[WaypointFare, ...]) -> WaypointFare:
    """途中で降りる駅で分けた区間を、1つの答えにまとめる。"""
    steps: list[Step] = []
    vias: list[str] = []
    names: list[str] = []
    counts: tuple[int, ...] = ()
    stops: list[int] = []
    for i, part in enumerate(parts):
        counts += part.counts
        origin, destination = part.route[0].origin, part.route[-1].destination
        steps += [Step(f"{origin} → {destination}", f"{part.yen} 円"), *part.steps]
        if part.via != DIRECT:
            vias.append(part.via)
        if i < len(parts) - 1:
            stops.append(len(counts) - 1)
            boarding = parts[i + 1].route[0].origin
            if boarding == destination:
                vias.append(f"{destination}で降りる")
            else:
                vias.append(f"{destination}で降りて{boarding}まで歩く")
                steps.append(Step("徒歩", f"{destination} → {boarding}(運賃はかからない)"))
        names += [name for name in part.company.split("・") if not names or names[-1] != name]
    total = sum(part.yen for part in parts)
    amounts = " + ".join(f"{part.yen} 円" for part in parts)
    steps.append(Step("途中で降りる", f"降りた駅できっぷは終わるので、区間ごとの運賃を足す {amounts} = {total} 円"))
    tickets = sum(part.tickets for part in parts)
    remarks = "".join(dict.fromkeys(part.remarks for part in parts))
    return WaypointFare(
        total,
        tuple(steps),
        "、".join(vias),
        sum(part.operating_km for part in parts),
        tuple(section for part in parts for section in part.route),
        child=sum(part.child for part in parts),
        company="・".join(names),
        route_note=f"きっぷを {tickets} 枚に分けて買うときの額です。{remarks}",
        child_rule=child_rule(set(names)),
        tickets=tickets,
        remarks=remarks,
        counts=counts,
        stops=tuple(stops),
        walks=sum(part.walks for part in parts),
    )


def child_rule(names: set[str]) -> str:
    """names は会社の名前。"""
    if names == {NAMES[Jr]}:
        rounding = "、10円未満切り捨て"
    elif NAMES[Jr] in names:
        rounding = "。10円未満は、JRは切り捨て、ほかの会社は切り上げ"
    else:
        rounding = "、10円未満切り上げ"
    return f"きっぷごとに大人の半額{rounding}"


def build(rides_: tuple[Ride, ...]) -> WaypointFare:
    legs = tuple(r.leg for r in rides_)
    total, pairs = split_tickets(legs)
    steps: list[Step] = []
    tickets: list[tuple[str, int, int]] = []
    for i, r in enumerate(rides_):
        label = LABELS[r.leg[0]]
        steps += [Step(f"{label} {step.article}", step.text) for step in r.fare.steps]
        if r.detours:
            km = sum(section.distance for section in r.route)
            text = (
                f"{r.leg[1]}〜{r.leg[2]}の {r.fare.yen} 円のきっぷで、"
                f"{'・'.join(r.points[1:-1])}を通る {km} km の経路に乗れる"
            )
            steps.append(Step(f"{label} {DETOUR[r.leg[0]]}", text))
        if i - 1 in pairs:
            one, two = rides_[i - 1], r
            yen, child, discounts = pair_fare(one.leg, two.leg)
            names = [LABELS[x.leg[0]] for x in (one, two)]
            amounts = f"{names[0]} {one.fare.yen} 円 + {names[1]} {two.fare.yen} 円"
            steps.append(
                Step("連絡きっぷ", f"続けて乗る2社の運賃を足す {amounts} = {one.fare.yen + two.fare.yen} 円")
            )
            steps += discounts
            tickets[-1] = (f"{'・'.join(names)}の連絡きっぷ", yen, child)
        else:
            tickets.append((label, r.fare.yen, r.fare.child_yen))
    if len(tickets) > 1:
        amounts = " + ".join(f"{label} {yen} 円" for label, yen, _ in tickets)
        steps.append(Step("きっぷを分けて買う", f"{amounts} = {total} 円"))

    companies = [company for company, _, _ in legs]
    names = [NAMES[c] for i, c in enumerate(companies) if i == 0 or companies[i - 1] is not c]
    remarks = note(rides_)
    return WaypointFare(
        total,
        tuple(steps),
        describe(rides_),
        length(rides_),
        tuple(section for r in rides_ for section in r.route),
        child=sum(child for _, _, child in tickets),
        company="・".join(names),
        route_note=(f"きっぷを {len(tickets)} 枚に分けて買うときの額です。" if len(tickets) > 1 else "") + remarks,
        child_rule=child_rule(set(names)),
        tickets=len(tickets),
        remarks=remarks,
        counts=tuple(len(r.route) for r in rides_),
    )


def describe(rides_: tuple[Ride, ...]) -> str:
    """経路の呼び名。"""
    changes = []
    for one, two in pairwise(rides_):
        name = stop_name(one.leg[2], two.leg[1])
        changes.append(f"{name}で折り返し" if one.leg[0] is two.leg[0] else f"{name}で乗り継ぎ")
    return "、".join(changes) or DIRECT


def note(rides_: tuple[Ride, ...]) -> str:
    text = ""
    inside = [point for r in rides_ for point in r.points[1:-1]]
    if inside:
        text += f"{'・'.join(inside)}では改札の外に出られません(出ると、そこまでの運賃がかかります)。"
    companies = [r.leg[0] for r in rides_]
    if any(companies[i : i + 3] == [Jr, metro, Jr] for i in range(len(companies))):
        text += "JR・東京メトロ・JRの通しのきっぷがある区間では、もっと安いことがあります。"
    return text
