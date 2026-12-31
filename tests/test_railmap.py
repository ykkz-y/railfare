"""路線図の駅の位置。"""

import math
import unittest
from itertools import pairwise

from railfare.railmap import KEY, KM_PER_LAT, company_lines, layout, place, positions, project, railmap, walks
from railfare.transfer import COMPANIES

# 営業キロが、線路の実際の長さより短い区間(駅間の直線距離より短い)。
SHORT = {frozenset(("馬喰町", "錦糸町")), frozenset(("両国", "錦糸町"))}


class RailMap(unittest.TestCase):
    def test_every_station_has_a_position(self):
        wanted = {
            (KEY[company], station)
            for company in COMPANIES
            for line in company_lines(company)
            for station in line.stations
        }
        self.assertEqual(set(positions()), wanted)

    def test_positions_fit_the_distances(self):
        """隣の駅との直線距離が、営業キロより長くならない(別の場所の同じ名前の駅を取り違えていない)。"""
        for company in COMPANIES:
            for line in company_lines(company):
                for a, b in pairwise(line.stations):
                    if frozenset((a, b)) in SHORT:
                        continue
                    (lat1, lon1), (lat2, lon2) = (positions()[KEY[company], s] for s in (a, b))
                    east = (lon1 - lon2) * KM_PER_LAT * math.cos(math.radians(lat1))
                    straight = math.hypot((lat1 - lat2) * KM_PER_LAT, east)
                    km = float(abs(line.stations[a] - line.stations[b]))
                    with self.subTest(line=line.name, a=a, b=b):
                        self.assertLess(straight, km + 0.35)
                        self.assertGreater(straight, km * 0.45 - 0.1)

    def test_drawing(self):
        drawing = railmap()
        for line in drawing["lines"]:
            self.assertTrue(line["color"])
            self.assertTrue(set(line["stops"]) <= set(drawing["stations"]))
        self.assertNotIn("大和", drawing["stations"])
        self.assertEqual(drawing["stations"]["大和(水戸線)"]["companies"], ["JR東日本"])

    def test_layout(self):
        """模式図では、どの駅も1マス以上離れ、線の向きがほとんど45度刻みにそろう。"""
        placed = layout()
        drawing = railmap()
        self.assertEqual(set(placed), set(drawing["stations"]))
        self.assertEqual(len(set(placed.values())), len(placed))
        self.assertTrue(all(x == int(x) and y == int(y) for x, y in placed.values()))
        pairs = {frozenset(pair) for line in drawing["lines"] for pair in pairwise(line["stops"])}
        straight = 0
        for a, b in map(tuple, pairs):
            dx, dy = abs(placed[a][0] - placed[b][0]), abs(placed[a][1] - placed[b][1])
            straight += dx == 0 or dy == 0 or dx == dy
        self.assertGreater(straight / len(pairs), 0.95)

    def test_walks(self):
        """歩いて乗り換える駅は、名前が違い、実際に近く、模式図でも離れすぎない。"""
        found = walks()
        self.assertIn(("京王八王子", "八王子"), found)
        self.assertIn(("小川町(新宿線)", "淡路町"), found)
        self.assertEqual(len(set(found)), len(found))
        where: dict[str, list] = {}
        for company in COMPANIES:
            for line in company_lines(company):
                for s in line.stations:
                    where.setdefault(place(s, company), []).append(positions()[KEY[company], s])
        for a, b in found:
            with self.subTest(a=a, b=b):
                km = min(
                    math.hypot((p[0] - q[0]) * KM_PER_LAT, (p[1] - q[1]) * KM_PER_LAT * 0.81)
                    for p in where[a]
                    for q in where[b]
                )
                self.assertLess(km, 0.9)
                self.assertLess(math.dist(layout()[a], layout()[b]), 6)

    def test_project(self):
        x, y = project(35.6825, 139.7528)
        self.assertEqual((x, y), (0, 0))
        self.assertLess(project(36.0, 139.7528)[1], 0)  # 北が上


if __name__ == "__main__":
    unittest.main()
