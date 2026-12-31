"""デフォルメした路線図の、駅の置き場所を作る。

使い方: python3 -m railfare.deform    data/station-layout.csv を書き直す

実際に近い図から始めて、次の力で少しずつ駅を動かす。
- 隣の駅との間を同じくらいにし、線を縦・横・斜め45度にそろえる
- 線を途中で折れ曲がらせない
- 駅と駅、駅とほかの線を離して、押しやすくする
- 歩いて乗り換える駅どうしを近づける
"""

import csv
import math
from itertools import pairwise
from pathlib import Path

from .railmap import LAYOUT_CSV, real_map, walks

GAP = 1.0  # 隣の駅との間隔
APART = 1.15  # つながっていない駅との間隔
CLEAR = 0.75  # 駅と、ほかの線との間隔
ROUNDS = 900
CENTER_SCALE = 3.6  # 実際に近い図の都心を、はじめに何倍に広げるか
FADE = 22.0  # 都心からこのくらい離れると、広げる倍率が半分になる
STRAIGHT = 1.2  # 線をまっすぐに保つ強さ
WALK = 0.8  # 歩いて乗り換える駅どうしを近づける強さ


def widen(x: float, y: float) -> tuple[float, float]:
    """都心ほど大きく広げる。"""
    scale = CENTER_SCALE / (1 + math.hypot(x, y) / FADE)
    return x * scale, y * scale


def deform(rounds: int = ROUNDS) -> dict[str, tuple[float, float]]:
    drawing = real_map()
    names = list(drawing["stations"])
    index = {name: i for i, name in enumerate(names)}
    home = [widen(s["x"], s["y"]) for s in drawing["stations"].values()]
    at = [list(p) for p in home]

    edges = sorted(
        {tuple(sorted((index[a], index[b]))) for line in drawing["lines"] for a, b in pairwise(line["stops"])}
    )
    bends = [
        (index[a], index[b], index[c])
        for line in drawing["lines"]
        for a, b, c in zip(line["stops"], line["stops"][1:], line["stops"][2:])
    ]
    walking = [(index[a], index[b]) for a, b in walks()]
    joined = {pair for edge in edges for pair in (edge, edge[::-1])}

    for step in range(rounds):
        late = step / rounds
        pull = [[0.0, 0.0, 0.0] for _ in names]  # 行きたい場所の合計と、重みの合計

        def want(i: int, x: float, y: float, weight: float) -> None:
            p = pull[i]
            p[0] += x * weight
            p[1] += y * weight
            p[2] += weight

        anchor = 0.05 * (1 - late) + 0.004
        for i, (x, y) in enumerate(home):
            want(i, x, y, anchor)
        for a, b in edges:
            (ax, ay), (bx, by) = at[a], at[b]
            dx, dy = bx - ax, by - ay
            length = math.hypot(dx, dy) or 0.01
            angle = math.atan2(dy, dx)
            snapped = round(angle / (math.pi / 4)) * (math.pi / 4)
            angle += (snapped - angle) * min(1.0, late * 2)
            wanted = min(max(length, GAP), GAP * 1.5)
            tx, ty = math.cos(angle) * wanted, math.sin(angle) * wanted
            want(a, bx - tx, by - ty, 1.0)
            want(b, ax + tx, ay + ty, 1.0)
        for a, b in walking:
            (ax, ay), (bx, by) = at[a], at[b]
            rate = APART / max(math.hypot(bx - ax, by - ay), APART)
            want(a, bx - (bx - ax) * rate, by - (by - ay) * rate, WALK)
            want(b, ax + (bx - ax) * rate, ay + (by - ay) * rate, WALK)
        for a, b, c in bends:
            want(b, (at[a][0] + at[c][0]) / 2, (at[a][1] + at[c][1]) / 2, STRAIGHT)

        cells: dict[tuple[int, int], list[int]] = {}
        for i, (x, y) in enumerate(at):
            cells.setdefault((math.floor(x / 2), math.floor(y / 2)), []).append(i)

        def around(x: float, y: float):
            cx, cy = math.floor(x / 2), math.floor(y / 2)
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1):
                    yield from cells.get((cx + ox, cy + oy), ())

        for i, (x, y) in enumerate(at):
            for j in around(x, y):
                if j <= i or (i, j) in joined:
                    continue
                dx, dy = at[j][0] - x, at[j][1] - y
                length = math.hypot(dx, dy)
                if length < APART:
                    if length < 0.001:
                        dx, dy, length = 0.001 * (1 + i % 3), 0.001 * (1 + j % 5), 0.003
                    push = (APART - length) / 2 / length
                    want(i, x - dx * push, y - dy * push, 1.5)
                    want(j, at[j][0] + dx * push, at[j][1] + dy * push, 1.5)
        for a, b in edges:
            (ax, ay), (bx, by) = at[a], at[b]
            dx, dy = bx - ax, by - ay
            square = dx * dx + dy * dy or 0.0001
            for i in set(around((ax + bx) / 2, (ay + by) / 2)):
                if i in (a, b):
                    continue
                x, y = at[i]
                t = ((x - ax) * dx + (y - ay) * dy) / square
                if not 0.05 < t < 0.95:
                    continue
                ox, oy = x - ax - dx * t, y - ay - dy * t
                off = math.hypot(ox, oy)
                if off < CLEAR:
                    if off < 0.001:
                        ox, oy, off = -dy, dx, math.sqrt(square)
                    push = (CLEAR - min(off, CLEAR)) / 2 / off
                    want(i, x + ox * push, y + oy * push, 1.2)
                    want(a, ax - ox * push, ay - oy * push, 0.6)
                    want(b, bx - ox * push, by - oy * push, 0.6)

        for p, (x, y, weight) in zip(at, pull):
            p[0] += (x / weight - p[0]) * 0.7
            p[1] += (y / weight - p[1]) * 0.7
    return {name: (p[0], p[1]) for name, p in zip(names, at)}


# ---- 方眼に置く ----

SPREAD = 1.3  # 方眼に置く前に、図を何倍に広げるか
SWEEPS = (4, 4, 3, 3, 2, 2, 2, 1, 1, 1)  # 各回に、駅を何マス先まで動かしてみるか
BEND_COST = {0: 0.0, 1: 1.6, 2: 4.0, 3: 6.0, 4: 12.0}  # 線の曲がり(45度を1とする)


class Grid:
    """方眼の上に1マス1駅で置いた図。駅を1つずつ、図がよくなる所へ動かす。"""

    def __init__(self, placed: dict[str, tuple[float, float]]) -> None:
        drawing = real_map()
        self.names = list(placed)
        index = {name: i for i, name in enumerate(self.names)}
        self.home = [(x * SPREAD, y * SPREAD) for x, y in placed.values()]
        self.edges = sorted(
            {tuple(sorted((index[a], index[b]))) for line in drawing["lines"] for a, b in pairwise(line["stops"])}
        )
        self.near: list[list[int]] = [[] for _ in self.names]
        for a, b in self.edges:
            self.near[a].append(b)
            self.near[b].append(a)
        self.walks: list[list[int]] = [[] for _ in self.names]
        for a, b in walks():
            self.walks[index[a]].append(index[b])
            self.walks[index[b]].append(index[a])
        self.bends: list[list[tuple[int, int, int]]] = [[] for _ in self.names]
        bends = set()
        for line in drawing["lines"]:
            stops = [index[s] for s in line["stops"]]
            bends |= {min((a, b, c), (c, b, a)) for a, b, c in zip(stops, stops[1:], stops[2:])}
        self.lines = [[index[s] for s in line["stops"]] for line in drawing["lines"]]
        for bend in bends:
            for i in bend:
                self.bends[i].append(bend)
        self.at: list[tuple[int, int]] = []
        self.taken: dict[tuple[int, int], int] = {}
        for i, (x, y) in enumerate(self.home):
            spot = min(
                (
                    (math.dist((x, y), (cx, cy)), (cx, cy))
                    for cx in range(round(x) - 6, round(x) + 7)
                    for cy in range(round(y) - 6, round(y) + 7)
                    if (cx, cy) not in self.taken
                )
            )[1]
            self.at.append(spot)
            self.taken[spot] = i
        self.cells: dict[tuple[int, int], set[tuple[int, int]]] = {}
        for edge in self.edges:
            self.mark(edge, True)

    def covered(self, edge: tuple[int, int]) -> set[tuple[int, int]]:
        """線が通るマス。"""
        (ax, ay), (bx, by) = self.at[edge[0]], self.at[edge[1]]
        n = max(abs(bx - ax), abs(by - ay)) * 2 or 1
        return {(round(ax + (bx - ax) * k / n), round(ay + (by - ay) * k / n)) for k in range(n + 1)}

    def mark(self, edge: tuple[int, int], on: bool) -> None:
        for cell in self.covered(edge):
            if on:
                self.cells.setdefault(cell, set()).add(edge)
            else:
                self.cells[cell].discard(edge)

    def move(self, stations: list[int], dx: int, dy: int) -> None:
        touched = {(min(i, j), max(i, j)) for i in stations for j in self.near[i]}
        for edge in touched:
            self.mark(edge, False)
        for i in stations:
            if self.taken.get(self.at[i]) == i:
                del self.taken[self.at[i]]
        for i in stations:
            self.at[i] = (self.at[i][0] + dx, self.at[i][1] + dy)
            self.taken[self.at[i]] = i
        for edge in touched:
            self.mark(edge, True)

    def cost(self, stations: list[int]) -> float:
        """stations のまわりの見にくさ。"""
        total = 0.0
        edges = {(min(i, j), max(i, j)) for i in stations for j in self.near[i]}
        for a, b in edges:
            (ax, ay), (bx, by) = self.at[a], self.at[b]
            dx, dy = bx - ax, by - ay
            slope = min(abs(dx), abs(dy), abs(abs(dx) - abs(dy)))
            total += 3.0 * (slope > 0) + 2.0 * slope / math.hypot(dx, dy)
            long = max(abs(dx), abs(dy)) - 1
            total += 0.5 * long + (0.6 * (long - 2) if long > 2 else 0)
            crossed = set()
            for cell in self.covered((a, b)):
                other = self.taken.get(cell)
                if other is not None and other not in (a, b) and off_line(cell, (ax, ay), (bx, by)) < 0.6:
                    total += 8.0
                crossed |= self.cells.get(cell, set())
            for c, d in crossed:
                if len({a, b, c, d}) == 4 and crosses(self.at[a], self.at[b], self.at[c], self.at[d]):
                    total += 2.5
        for i in stations:
            for a, b in self.cells.get(self.at[i], ()):
                if i not in (a, b) and off_line(self.at[i], self.at[a], self.at[b]) < 0.6:
                    total += 8.0
            total += 0.12 * math.dist(self.at[i], self.home[i])
            for j in self.walks[i]:
                total += 1.5 * max(math.dist(self.at[i], self.at[j]) - 1.5, 0)
        for a, b, c in {bend for i in stations for bend in self.bends[i]}:
            one = math.atan2(self.at[b][1] - self.at[a][1], self.at[b][0] - self.at[a][0])
            two = math.atan2(self.at[c][1] - self.at[b][1], self.at[c][0] - self.at[b][0])
            turn = abs((two - one + math.pi) % (2 * math.pi) - math.pi) / (math.pi / 4)
            total += BEND_COST[round(turn)]
        # 同じ駅から同じ向きに出る線が重ならないように。
        for i in {j for s in stations for j in (s, *self.near[s])}:
            ways = [math.atan2(self.at[j][1] - self.at[i][1], self.at[j][0] - self.at[i][0]) for j in self.near[i]]
            ways.sort()
            for one, two in zip(ways, [*ways[1:], ways[0] + 2 * math.pi] if len(ways) > 1 else []):
                if two - one < 0.6:
                    total += 5.0
        return total

    def improve(self, stations: list[int], reach: int) -> bool:
        """stations をまとめて動かし、いちばん見やすい所に置く。"""
        best, choice = self.cost(stations) - 1e-6, None
        own = set(stations)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx, dy) == (0, 0) or any(
                    self.taken.get((self.at[i][0] + dx, self.at[i][1] + dy), i) not in own for i in stations
                ):
                    continue
                self.move(stations, dx, dy)
                cost = self.cost(stations)
                self.move(stations, -dx, -dy)
                if cost < best:
                    best, choice = cost, (dx, dy)
        if choice:
            self.move(stations, *choice)
        return choice is not None

    def runs(self, size: int) -> list[list[int]]:
        """線の上で続いている size 個の駅。"""
        return [line[i : i + size] for line in self.lines for i in range(len(line) - size + 1)]

    def groups(self) -> list[list[int]]:
        """分かれ道と分かれ道の間の、ひと続きの駅。"""
        found, seen = [], set()
        for start, near in enumerate(self.near):
            if len(near) > 2 or start in seen:
                continue
            group, stack = [], [start]
            while stack:
                i = stack.pop()
                if i in seen or len(self.near[i]) > 2:
                    continue
                seen.add(i)
                group.append(i)
                stack += self.near[i]
            if len(group) > 1:
                found.append(group)
        return found


def off_line(p, a, b) -> float:
    """点 p と、線分 a-b の間の距離。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = min(max(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1), 0), 1)
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def crosses(a, b, c, d) -> bool:
    def side(p, q, r) -> int:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def arrange(placed: dict[str, tuple[float, float]]) -> dict[str, tuple[int, int]]:
    """方眼に置いて、見やすく並べ直す。"""
    grid = Grid(placed)
    groups = grid.groups()
    for reach in SWEEPS:
        for i in range(len(grid.names)):
            grid.improve([i], reach)
        for group in groups:
            grid.improve(group, 2)
        for size in (2, 3, 5, 8):  # 線の一部を、続けてまとめて動かす
            for run in grid.runs(size):
                grid.improve(run, 1)
    return dict(zip(grid.names, grid.at))


def main() -> None:
    placed = arrange(deform())
    cx, cy = placed["東京"]
    with Path(LAYOUT_CSV).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("station", "x", "y"))
        writer.writerows((name, x - cx, y - cy) for name, (x, y) in placed.items())


if __name__ == "__main__":
    main()
