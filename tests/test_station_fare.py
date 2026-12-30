import unittest

from railfare import station_fare, station_fares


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

    def test_cheapest_route_comes_first(self):
        """第67条の経路ごとの運賃を比べる。"""
        cases = {
            # 23.9 → 24 km / 25.4 → 26 km (28 km: 474.88 → 480、税 48 → 50)
            ("川越", "南浦和"): [("大宮経由", 440), ("大宮・武蔵浦和経由", 530)],
            # 7.4 → 8 km / 7.8 + 1.9 = 9.7 → 10 km。同額なら短い方が先
            ("大宮", "武蔵浦和"): [("東北本線(戸田公園経由)のみ", 210), ("南浦和経由", 210)],
            # 1.2 + 1.9 + 1.7 = 4.8 → 5 km / 6.2 + 6.1 = 12.3 → 13 km
            ("中浦和", "浦和"): [("武蔵浦和・南浦和経由", 200), ("大宮経由", 260)],
            # 67.0 + 10.6 = 77.6 → 78 km (75 km: 1272.00 → 1280、税 128 → 130)
            # 30.6 + 59.7 = 90.3 → 91 km
            ("高麗川", "神保原"): [("倉賀野経由", 1410), ("大宮経由", 1790)],
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                fares = station_fares(*pair, others=1)
                self.assertEqual([(f.via, f.yen) for f in fares], expected)
                self.assertEqual(station_fare(*pair).yen, expected[0][1])

    def test_steps_show_sections_and_total(self):
        self.assertEqual(
            [step.article for step in station_fare("川越", "熊谷").steps[:4]],
            ["第14条第2項", "第14条第2項", "第67条・第68条第1項第1号", "第8条"],
        )
        self.assertEqual(station_fare("大宮", "川越").steps[1].article, "第8条")


if __name__ == "__main__":
    unittest.main()
