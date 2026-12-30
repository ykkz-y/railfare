import unittest
from decimal import Decimal
from itertools import pairwise

from railfare import station_fare
from railfare.lines import KAWAGOE


class KawagoeLine(unittest.TestCase):
    def test_gaps_match_source(self):
        """出典の「駅間」欄と照合し、「起点から」欄の写し間違いを見つける。"""
        gaps = [str(b - a) for a, b in pairwise(KAWAGOE.stations.values())]
        self.assertEqual(
            gaps, ["3.7", "2.6", "1.4", "4.7", "3.7", "2.6", "2.2", "2.9", "3.2", "3.6"]
        )

    def test_distance_is_same_in_both_directions(self):
        self.assertEqual(KAWAGOE.distance("川越", "高麗川"), Decimal("14.5"))
        self.assertEqual(KAWAGOE.distance("高麗川", "川越"), Decimal("14.5"))


class StationFare(unittest.TestCase):
    """期待値は条文から手計算したもの。

    大宮から日進・川越・高麗川は、乗換案内のきっぷ運賃とも一致した(2026年12月30日)。
    """

    def test_fares(self):
        cases = {
            ("日進", "西大宮"): 160,  # 2.6 km
            ("大宮", "日進"): 200,    # 3.7 → 4 km
            ("大宮", "指扇"): 210,    # 7.7 → 8 km
            ("高麗川", "川越"): 260,  # 14.5 → 15 km
            ("大宮", "川越"): 350,    # 16.1 → 17 km
            ("大宮", "高麗川"): 620,  # 30.6 → 31 km、33 km: 559.68 → 560、税 56 → 60
        }
        for (origin, destination), expected in cases.items():
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(station_fare(origin, destination).yen, expected)

    def test_rejects_unknown_or_same_station(self):
        for pair in (("大宮", "東京"), ("東京", "大宮"), ("大宮", "大宮")):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                station_fare(*pair)

    def test_first_step_shows_section(self):
        step = station_fare("大宮", "川越").steps[0]
        self.assertEqual(step.article, "第14条第2項")


if __name__ == "__main__":
    unittest.main()
