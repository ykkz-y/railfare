import unittest
from decimal import Decimal
from itertools import pairwise

from railfare import station_fare
from railfare.lines import KAWAGOE, LINES, TAKASAKI, find_route


class SourceData(unittest.TestCase):
    """出典の「駅間」欄と照合し、「起点から」欄の写し間違いを見つける。"""

    def check_gaps(self, line, expected):
        gaps = [str(b - a) for a, b in pairwise(line.stations.values())]
        self.assertEqual(gaps, expected.split())

    def test_kawagoe(self):
        self.check_gaps(KAWAGOE, "3.7 2.6 1.4 4.7 3.7 2.6 2.2 2.9 3.2 3.6")

    def test_takasaki(self):
        self.check_gaps(TAKASAKI, "4.0 4.2 1.7 1.9 4.6 3.6 4.3 3.0 2.3 4.8 6.6 4.8 4.3 5.6 4.0")


class FindRoute(unittest.TestCase):
    def route(self, origin, destination):
        return [
            (s.line.name, s.origin, s.destination, str(s.distance))
            for s in find_route(origin, destination)
        ]

    def test_same_line(self):
        self.assertEqual(self.route("高麗川", "川越"), [("川越線", "高麗川", "川越", "14.5")])
        self.assertEqual(self.route("大宮", "熊谷"), [("高崎線", "大宮", "熊谷", "34.4")])

    def test_change_at_omiya(self):
        self.assertEqual(
            self.route("川越", "熊谷"),
            [("川越線", "川越", "大宮", "16.1"), ("高崎線", "大宮", "熊谷", "34.4")],
        )
        self.assertEqual(
            self.route("熊谷", "川越"),
            [("高崎線", "熊谷", "大宮", "34.4"), ("川越線", "大宮", "川越", "16.1")],
        )

    def test_rejects_unknown_or_same_station(self):
        for pair in (("大宮", "東京"), ("東京", "大宮"), ("大宮", "大宮")):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                find_route(*pair)


class StationFare(unittest.TestCase):
    """期待値は条文から手計算したもの。

    次の区間は、乗換案内のきっぷ運賃とも一致した(2026年12月30日)。
    大宮〜日進・川越・高麗川・熊谷、西大宮〜上尾、川越〜熊谷
    """

    def check(self, cases):
        for (origin, destination), expected in cases.items():
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(station_fare(origin, destination).yen, expected)

    def test_kawagoe_line(self):
        self.check({
            ("日進", "西大宮"): 160,  # 2.6 km
            ("大宮", "日進"): 200,    # 3.7 → 4 km
            ("大宮", "指扇"): 210,    # 7.7 → 8 km
            ("高麗川", "川越"): 260,  # 14.5 → 15 km
            ("大宮", "川越"): 350,    # 16.1 → 17 km
            ("大宮", "高麗川"): 620,  # 30.6 → 31 km、33 km: 559.68 → 560、税 56 → 60
        })

    def test_takasaki_line(self):
        self.check({
            ("大宮", "上尾"): 210,     # 8.2 → 9 km
            ("熊谷", "本庄"): 440,     # 21.3 → 22 km、23 km: 390.08 → 400、税 40
            ("大宮", "熊谷"): 620,     # 34.4 → 35 km
            ("大宮", "神保原"): 1040,  # 59.7 → 60 km
        })

    def test_across_lines(self):
        self.check({
            ("川越", "熊谷"): 1040,      # 16.1 + 34.4 = 50.5 → 51 km
            ("高麗川", "神保原"): 1790,  # 30.6 + 59.7 = 90.3 → 91 km
        })

    def test_distance_is_rounded_after_adding(self):
        """6.3 + 8.2 = 14.5 → 15 km。路線ごとに切り上げると 7 + 9 = 16 km で 350 円になる。"""
        self.check({("西大宮", "上尾"): 260})

    def test_fare_is_same_in_both_directions(self):
        """川越線はどの路線ともつながる。高崎線と八高線の組は経路がないので除く。"""
        for line in LINES:
            names = set(KAWAGOE.stations) | set(line.stations)
            for a in names:
                for b in names - {a}:
                    self.assertEqual(station_fare(a, b).yen, station_fare(b, a).yen)

    def test_steps_show_sections_and_total(self):
        self.assertEqual(
            [step.article for step in station_fare("川越", "熊谷").steps[:4]],
            ["第14条第2項", "第14条第2項", "第67条・第68条第1項第1号", "第8条"],
        )
        self.assertEqual(station_fare("大宮", "川越").steps[1].article, "第8条")


if __name__ == "__main__":
    unittest.main()
