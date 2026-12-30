import unittest
from decimal import Decimal
from itertools import pairwise

from railfare import station_fare, station_fares
from railfare.lines import (
    KAWAGOE,
    KEIHIN_TOHOKU,
    LINES,
    MUSASHINO,
    SAIKYO,
    TAKASAKI,
    find_routes,
)


class SourceData(unittest.TestCase):
    """出典の「駅間」欄と照合し、「起点から」欄の写し間違いを見つける。"""

    def check_gaps(self, line, expected):
        gaps = [str(b - a) for a, b in pairwise(line.stations.values())]
        self.assertEqual(gaps, expected.split())

    def test_kawagoe(self):
        self.check_gaps(KAWAGOE, "3.7 2.6 1.4 4.7 3.7 2.6 2.2 2.9 3.2 3.6")

    def test_takasaki(self):
        self.check_gaps(TAKASAKI, "4.0 4.2 1.7 1.9 4.6 3.6 4.3 3.0 2.3 4.8 6.6 4.8 4.3 5.6 4.0 4.5 6.1 4.4")

    def test_omiya_loop(self):
        self.check_gaps(KEIHIN_TOHOKU, "1.7 1.8 1.6 1.1 1.6")
        self.check_gaps(SAIKYO, "1.2 1.7 1.6 1.1 1.8")
        self.check_gaps(MUSASHINO, "1.9")


class FindRoutes(unittest.TestCase):
    def route(self, origin, destination):
        """経路が1つだけのとき、その区間を返す。"""
        (route,) = find_routes(origin, destination)
        return [(s.line.name, s.origin, s.destination, str(s.distance)) for s in route]

    def test_branch_line_has_one_route(self):
        self.assertEqual(self.route("高崎", "倉賀野"), [("高崎線", "高崎", "倉賀野", "4.4")])

    def test_sections(self):
        """短い順に並べたときの、いちばん短い経路の区間。"""
        for pair, expected in {
            ("高麗川", "川越"): [("川越線", "高麗川", "川越", "14.5")],
            ("大宮", "熊谷"): [("高崎線", "大宮", "熊谷", "34.4")],
            ("川越", "熊谷"): [("川越線", "川越", "大宮", "16.1"), ("高崎線", "大宮", "熊谷", "34.4")],
            ("熊谷", "川越"): [("高崎線", "熊谷", "大宮", "34.4"), ("川越線", "大宮", "川越", "16.1")],
        }.items():
            with self.subTest(pair=pair):
                route = min(find_routes(*pair), key=lambda r: sum(s.distance for s in r))
                self.assertEqual(
                    [(s.line.name, s.origin, s.destination, str(s.distance)) for s in route],
                    expected,
                )

    def test_rejects_unknown_or_same_station(self):
        for pair in (("大宮", "東京"), ("東京", "大宮"), ("大宮", "大宮")):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                find_routes(*pair)

    def test_routes_around_two_loops(self):
        """大宮の輪で2通り、高麗川と倉賀野を通る大きな輪でも2通りあり、合わせて4通り。"""
        routes = {
            tuple(s.line.name for s in route): str(sum(s.distance for s in route))
            for route in find_routes("川越", "南浦和")
        }
        self.assertEqual(
            routes,
            {
                ("川越線", "京浜東北線"): "23.9",
                ("川越線", "埼京線", "武蔵野線"): "25.4",
                ("川越線", "八高線", "高崎線", "京浜東北線"): "153.5",
                ("川越線", "八高線", "高崎線", "埼京線", "武蔵野線"): "155.0",
            },
        )

    def test_no_route_passes_a_station_twice(self):
        for a in KEIHIN_TOHOKU.stations:
            for b in SAIKYO.stations:
                if a != b:
                    self.assertEqual(len(find_routes(a, b)), 2, (a, b))


class StationFare(unittest.TestCase):
    """期待値は条文から手計算したもの。

    次の区間は、乗換案内のきっぷ運賃とも一致した(2026年12月30日)。
    大宮〜日進・川越・高麗川・熊谷、西大宮〜上尾、川越〜熊谷・南浦和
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
        })

    def test_distance_is_rounded_after_adding(self):
        """6.3 + 8.2 = 14.5 → 15 km。路線ごとに切り上げると 7 + 9 = 16 km で 350 円になる。"""
        self.check({("西大宮", "上尾"): 260})

    def test_fare_is_same_in_both_directions(self):
        names = {name for line in LINES for name in line.stations}
        for a in names:
            for b in names - {a}:
                self.assertEqual(station_fare(a, b).yen, station_fare(b, a).yen)

    def test_cheapest_route_comes_first(self):
        """第67条の経路ごとの運賃を比べる。"""
        cases = {
            # 23.9 → 24 km / 25.4 → 26 km (28 km: 474.88 → 480、税 48 → 50)
            # ほかの2つは 14.5 + 67.0 + 70.3 + 7.8 = 159.6 → 160 km、+ 1.5 で 161.1 → 162 km
            # (150 km: 2544.00 → 2500、税 250 / 170 km: 2883.20 → 2900、税 290)
            ("川越", "南浦和"): [
                ("大宮経由", 440),
                ("大宮・武蔵浦和経由", 530),
                ("高麗川・倉賀野・大宮経由", 2750),
                ("高麗川・倉賀野・大宮・武蔵浦和経由", 3190),
            ],
            # 7.4 → 8 km / 7.8 + 1.9 = 9.7 → 10 km。同額なら短い方が先
            ("大宮", "武蔵浦和"): [("埼京線のみ", 210), ("南浦和経由", 210)],
            # 1.2 + 1.9 + 1.7 = 4.8 → 5 km / 6.2 + 6.1 = 12.3 → 13 km
            ("中浦和", "浦和"): [("武蔵浦和・南浦和経由", 200), ("大宮経由", 260)],
            # 4.5 + 1.9 = 6.4 → 7 km / 2.9 + 7.8 = 10.7 → 11 km
            ("与野本町", "南浦和"): [("武蔵浦和経由", 210), ("大宮経由", 260)],
            # 67.0 + 10.6 = 77.6 → 78 km (75 km: 1272.00 → 1280、税 128 → 130)
            # 30.6 + 59.7 = 90.3 → 91 km
            ("高麗川", "神保原"): [("倉賀野経由", 1410), ("大宮経由", 1790)],
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual([(f.via, f.yen) for f in station_fares(*pair)], expected)
                self.assertEqual(station_fare(*pair).yen, expected[0][1])

    def test_steps_show_sections_and_total(self):
        self.assertEqual(
            [step.article for step in station_fare("川越", "熊谷").steps[:4]],
            ["第14条第2項", "第14条第2項", "第67条・第68条第1項第1号", "第8条"],
        )
        self.assertEqual(station_fare("大宮", "川越").steps[1].article, "第8条")


if __name__ == "__main__":
    unittest.main()
