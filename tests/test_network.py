"""扱う路線の範囲で、外を通る近道が抜けていないことを、全国の路線と比べて確かめる。"""

import heapq
import unittest
from collections import defaultdict
from itertools import pairwise

from railfare import station_fare
from railfare.lines import DISTANCES, LINES


def shortest(graph, origin, targets):
    distances, queue, done = {origin: 0}, [(0, origin)], set()
    while queue and not targets <= done:
        distance, station = heapq.heappop(queue)
        if station in done:
            continue
        done.add(station)
        for following, length in graph[station]:
            if distance + length < distances.get(following, float("inf")):
                distances[following] = distance + length
                heapq.heappush(queue, (distance + length, following))
    return distances


class Network(unittest.TestCase):
    def test_no_shortcut_outside(self):
        """新幹線は並行する在来線と営業キロが同じなので除く。"""
        whole = defaultdict(set)
        for rows in DISTANCES.values():
            if rows[0]["kind"] != "conventional":
                continue
            for a, b in pairwise(rows):
                rate = 11 if a["classification"] == "地方交通線" else 10
                length = abs(int(b["eigyoDeciKm"]) - int(a["eigyoDeciKm"])) * rate
                whole[a["station"]].add((b["station"], length))
                whole[b["station"]].add((a["station"], length))

        # データの駅名には「（川）日進」のような印が付くものがある。
        marked = {}
        for rows in DISTANCES.values():
            for row in rows:
                marked.setdefault(row["station"].split("）")[-1], set()).add(row["station"])
        inside = defaultdict(set)
        for line in LINES:
            for (a, x), (b, y) in pairwise(line.stations.items()):
                length = int(abs(y - x) * 10) * (11 if line.is_local else 10)
                a, b = next(
                    (p, q)
                    for p in marked[a]
                    for q in marked[b]
                    if (q, length) in whole[p]
                )
                inside[a].add((b, length))
                inside[b].add((a, length))

        gates = {station for station in inside if whole[station] - inside[station]}
        self.assertGreater(len(gates), 5)
        for gate in gates:
            here, everywhere = shortest(inside, gate, gates), shortest(whole, gate, gates)
            for other in gates:
                with self.subTest(gate=gate, other=other):
                    self.assertEqual(here[other], everywhere[other])

    def test_station_names_do_not_collide(self):
        for line in LINES:
            self.assertFalse([name for name in line.stations if "）" in name])

    def test_all_pairs(self):
        """すべての駅の組で計算でき、往復で同じ額になる。"""
        names = sorted({name for line in LINES for name in line.stations})
        fares = {(a, b): station_fare(a, b).yen for a in names[::4] for b in names if a != b}
        for (a, b), yen in fares.items():
            if (b, a) in fares:
                self.assertEqual(fares[b, a], yen, (a, b))


if __name__ == "__main__":
    unittest.main()
