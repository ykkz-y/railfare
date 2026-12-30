"""距離が最も短い経路で運賃が決まる会社の、駅と経路。JR東日本のほかの会社で使う。"""

import csv
import heapq
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Step, round_up_km, station_name
from .lines import Line, Section
from .routes import Route


class Network:
    """1つの会社の路線網。

    linked は、名前が違っても乗り換えられる駅の組(間の距離は計算に入れない)。
    calculated_km は、隣り合う駅の間で、営業キロ程のかわりに運賃の計算に使う距離。
    """

    def __init__(
        self,
        company: str,
        distances_csv: Path,
        linked: tuple[tuple[str, str], ...],
        calculated_km: dict[frozenset[str], Decimal] | None = None,
    ) -> None:
        self.company = company
        self.lines = load_lines(distances_csv, calculated_km or {})
        self.stations = {station for line in self.lines for station in line.stations}
        self._line = {line.name: line for line in self.lines}
        self._linked = linked
        self._neighbors: dict[str, list[Section]] = {station: [] for station in self.stations}
        for line in self.lines:
            names = list(line.stations)
            for a, b in zip(names, names[1:]):
                self._neighbors[a].append(Section(line, a, b))
                self._neighbors[b].append(Section(line, b, a))

    def sections(self, station: str) -> list[Section]:
        """隣の駅までの区間。"""
        return self._neighbors[station]

    def linked(self, station: str) -> list[str]:
        return [b if station == a else a for a, b in self._linked if station in (a, b)]

    def check(self, origin: str, destination: str) -> tuple[str, str]:
        """駅名の表記をそろえ、運賃を計算できる組か確かめる。"""
        origin, destination = station_name(origin), station_name(destination)
        for station in (origin, destination):
            if station not in self.stations:
                raise ValueError(f"{self.company}の駅ではありません: {station}")
        if origin == destination:
            raise ValueError(f"発駅と着駅が同じです: {origin}")
        if destination in self.linked(origin):
            raise ValueError(
                f"{origin}と{destination}は歩いて乗り換える駅どうしなので、運賃の決まりがありません"
            )
        return origin, destination

    def shortest_route(self, origin: str, destination: str) -> Route:
        """最も短い経路。同じ距離なら乗り換えの少ない経路。"""
        found = self._shortest_from(origin)
        if destination not in found:
            raise ValueError(f"{self.company}の線路だけでは、つながっていません: {origin}〜{destination}")
        return tuple(Section(self._line[name], a, b) for name, a, b in found[destination])

    def connected(self, origin: str, destination: str) -> bool:
        """その会社の線路だけで行けるか。"""
        return destination in self._shortest_from(origin)

    @cache
    def _shortest_from(self, origin: str) -> dict[str, tuple[tuple[str, str, str], ...]]:
        """origin からすべての駅への最も短い経路。区間は (路線名, 乗る駅, 降りる駅)。"""
        queue: list[tuple] = [(Decimal(0), 0, origin, "", ())]
        done = set()
        found: dict[str, tuple[tuple[str, str, str], ...]] = {}
        while queue:
            km, rides, station, line, route = heapq.heappop(queue)
            found.setdefault(station, route)
            if (station, line) in done:
                continue
            done.add((station, line))
            for other in self.linked(station):
                heapq.heappush(queue, (km, rides, other, "", route))
            for section in self._neighbors[station]:
                name, to = section.line.name, section.destination
                if name == line:
                    ridden, more = (*route[:-1], (name, route[-1][1], to)), 0
                else:
                    ridden, more = (*route, (name, station, to)), 1
                heapq.heappush(queue, (km + section.calculated, rides + more, to, name, ridden))
        return found


def load_lines(path: Path, calculated_km: dict[frozenset[str], Decimal]) -> tuple[Line, ...]:
    rows: dict[str, list[dict[str, str]]] = {}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            rows.setdefault(row["line"], []).append(row)
    lines = []
    for name, stops in rows.items():
        distances = {row["station"]: Decimal(row["km"]) for row in stops}
        calculated = {stops[0]["station"]: Decimal(0)}
        for (a, start), (b, end) in zip(list(distances.items()), list(distances.items())[1:]):
            calculated[b] = calculated[a] + calculated_km.get(frozenset((a, b)), end - start)
        kana = {row["station"]: row["kana"] for row in stops}
        lines.append(Line(name, distances, converted=calculated, kana=kana))
    return tuple(lines)


def via(route: Route) -> str:
    """経路の呼び名。乗り換える駅で表す。"""
    if len(route) == 1:
        return f"{route[0].line.name}のみ"
    changes = [
        a.destination if a.destination == b.origin else f"{a.destination}({b.origin})"
        for a, b in zip(route, route[1:])
    ]
    return "・".join(changes) + "経由"


def half_rounded_up(yen: int) -> int:
    """半額にして、10円未満を切り上げる。"""
    return -(-yen // 20) * 10


def distance_steps(route: Route, article: str, total_article: str) -> tuple[Decimal, list[Step]]:
    """営業キロを足す計算。(合計, 計算の段階)"""
    steps = [
        Step(article, f"{s.line.name} {s.origin} → {s.destination} 営業キロ {s.distance} km")
        for s in route
    ]
    length = sum((section.distance for section in route), Decimal(0))
    if len(route) > 1:
        steps.append(Step(total_article, f"{via(route)}で通算した営業キロ {length} km"))
    return length, steps


def table_fare(
    fares: tuple[tuple[int, int], ...], length: Decimal, article: str, name: str = ""
) -> tuple[int, list[Step]]:
    """「何キロメートルまで」の表で決まる運賃。(運賃, 計算の段階)"""
    km = round_up_km(length)
    yen = next(yen for longest, yen in fares if km <= longest)
    return yen, [Step("第8条", f"{length} km → {km} km"), Step(article, f"{name}{km} km の運賃 {yen} 円")]
