"""路線網を、輪になっている部分ごとに分けて、同じ駅を2回通らずに寄れる駅を見分ける。

どの2駅の間も、1駅が使えなくなっても行き来できる部分(二重連結成分)を「かたまり」と呼ぶ。
a から b へ、同じ駅を2回通らずに寄れるのは、間にあるかたまりの中の駅だけ。
"""

from collections.abc import Callable, Iterable
from functools import cache


class Blocks:
    def __init__(self, stations: Iterable[str], near: Callable[[str], Iterable[str]]) -> None:
        self.of: dict[str, set[int]] = {}  # 駅 → その駅が入っているかたまりの番号
        # かたまりと駅を交互につないだ木。親と、根からの深さ
        self.parent: dict[object, object] = {}
        self.depth: dict[object, int] = {}
        blocks: list[set[str]] = []
        for station in stations:
            if station not in self.of:
                self._split(station, near, blocks)
        for start in list(self.of):
            if start in self.depth:
                continue
            self.depth[start] = 0
            stack: list[object] = [start]
            while stack:
                node = stack.pop()
                for other in blocks[node] if isinstance(node, int) else self.of[node]:
                    if other not in self.depth:
                        self.depth[other] = self.depth[node] + 1
                        self.parent[other] = node
                        stack.append(other)

    def _split(self, start: str, near, blocks: list[set[str]]) -> None:
        """深さ優先でたどり、start からつながる駅をかたまりに分ける。"""
        self.of[start] = set()
        order, low = {start: 0}, {start: 0}
        waiting = [start]
        stack = [(start, "", iter(near(start)))]
        while stack:
            station, before, ways = stack[-1]
            other = next(ways, None)
            if other is None:
                stack.pop()
                if not stack:
                    return
                low[before] = min(low[before], low[station])
                if low[station] >= order[before]:
                    block = {before}
                    while station not in block:
                        block.add(waiting.pop())
                    for member in block:
                        self.of.setdefault(member, set()).add(len(blocks))
                    blocks.append(block)
            elif other not in order:
                order[other] = low[other] = len(order)
                waiting.append(other)
                stack.append((other, station, iter(near(other))))
            elif other != before:
                low[station] = min(low[station], order[other])

    @cache
    def between(self, a: str, b: str) -> frozenset[int]:
        """a と b の間にあるかたまり。つながっていなければ空。"""
        found = set()
        one, two = a, b
        while one != two:
            if self.depth[one] < self.depth[two]:
                one, two = two, one
            if one not in self.parent:
                return frozenset()
            if isinstance(one, int):
                found.add(one)
            one = self.parent[one]
        if isinstance(one, int):
            found.add(one)
        return frozenset(found)

    def passes(self, a: str, middle: str, b: str) -> bool:
        """a から middle を通って b へ、同じ駅を2回通らずに行けるか。"""
        return len({a, middle, b}) == 3 and not self.of[middle].isdisjoint(self.between(a, b))
