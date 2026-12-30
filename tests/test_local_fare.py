"""地方交通線(八高線)の運賃。期待値は条文から手計算したもの。

明覚〜小川町、高麗川〜明覚、大宮〜明覚、児玉〜本庄、高麗川〜高崎は、乗換案内のきっぷ運賃とも一致した(2026年12月30日)。
"""

import unittest
from decimal import Decimal
from itertools import pairwise

from railfare import station_fare, tables
from railfare.fare import converted_km, local_fare, mixed_fare


class Tables(unittest.TestCase):
    def test_bands_are_continuous(self):
        """別表第2号イの4: 区間にすき間や重なりがなく、中央の値が区間の真ん中にある。"""
        bands = tables.LOCAL_DISTANCE_BANDS
        self.assertEqual((len(bands), bands[0][0], bands[-1][1]), (57, 11, 1200))
        for (_, upper, _), (lower, _, _) in pairwise(bands):
            self.assertEqual(upper + 1, lower)
        for lower, upper, center in bands:
            self.assertLessEqual(abs(2 * center - lower - upper), 1)

    def test_specific_fares_match_bands(self):
        bands = {(lower, upper) for lower, upper, _ in tables.LOCAL_DISTANCE_BANDS}
        self.assertEqual(len(tables.LOCAL_SPECIFIC_FARES), 26)
        for lower, upper, _ in tables.LOCAL_SPECIFIC_FARES:
            self.assertIn((lower, upper), bands)


class LocalFare(unittest.TestCase):
    def test_fares(self):
        cases = {
            3: 160, 4: 200, 6: 200, 7: 220, 10: 220,  # 第84条の3第2号
            11: 260, 28: 530, 49: 1040,  # 別表第2号イの6
            29: 620,   # 30 km: 559.80 → 560、税 56 → 60
            41: 810,   # 39 km: 727.74 → 730、税 73 → 80
            100: 1980,  # 96 km: 1791.36 → 1800、税 180
            111: 2420,  # 119 km: 2220.54 → 2200、税 220
            274: 5720,  # 282 km: 5094.18 + 133.20 = 5227.38 → 5200、税 520
        }
        for km, expected in cases.items():
            with self.subTest(km=km):
                self.assertEqual(local_fare(km).yen, expected)

    def test_never_decreases_with_distance(self):
        fares = [local_fare(km).yen for km in range(1, 1201)]
        self.assertEqual(fares, sorted(fares))

    def test_rejects_distance_beyond_table(self):
        with self.assertRaises(ValueError):
            local_fare(1201)


class MixedFare(unittest.TestCase):
    def test_converted_km(self):
        """第14条の2第2項第2号: 1.1 倍して小数第1位未満を四捨五入する。"""
        for local, expected in (("8.5", "9.4"), ("5.8", "6.4"), ("13.7", "15.1")):
            with self.subTest(local=local):
                self.assertEqual(converted_km(Decimal(local)), Decimal(expected))

    def test_up_to_10_km_uses_operating_km(self):
        """第84条の3第2号(注): 換算すると 10.6 km だが、営業キロ 10.0 km で決まる。"""
        self.assertEqual(mixed_fare("3.6", "6.4").yen, 220)

    def test_over_10_km_uses_calculated_km(self):
        self.assertEqual(mixed_fare("3.6", "6.5").yen, 260)  # 3.6 + 7.2 = 10.8 → 11 km


class StationFare(unittest.TestCase):
    def test_hachiko_line_only(self):
        cases = {
            ("高麗川", "毛呂"): 200,    # 5.8 → 6 km
            ("明覚", "小川町"): 220,    # 8.0 km。幹線なら 210 円
            ("高麗川", "明覚"): 260,    # 13.7 → 14 km
            ("高麗川", "折原"): 620,    # 29.2 → 30 km
            ("丹荘", "高麗川"): 1040,   # 48.9 → 49 km
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).yen, expected)

    def test_with_kawagoe_line(self):
        cases = {
            ("武蔵高萩", "東飯能"): 220,  # 3.6 + 5.5 = 9.1 → 10 km
            ("笠幡", "毛呂"): 260,        # 6.8 + 6.4 = 13.2 → 14 km
            ("川越", "毛呂"): 440,        # 14.5 + 6.4 = 20.9 → 21 km
            ("大宮", "明覚"): 910,        # 30.6 + 15.1 = 45.7 → 46 km。換算しないと 45 km で 810 円
            ("小川町", "大宮"): 1040,     # 23.9 + 30.6 = 54.5 → 55 km
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).yen, expected)

    def test_with_takasaki_line(self):
        cases = {
            ("児玉", "本庄"): 620,    # 17.7 + 14.6 = 32.3 → 33 km
            ("高崎", "群馬藤岡"): 260,  # 4.4 + 8.0 = 12.4 → 13 km
            ("高崎", "高麗川"): 1410,  # 4.4 + 67.0 = 71.4 → 72 km
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                fare = station_fare(*pair)
                self.assertEqual((fare.yen, fare.via), (expected, "倉賀野経由"))

    def test_uses_published_converted_km(self):
        """賃率換算キロは「別に定める」もの(第14条の2第2項)。駅ごとの値の差を使う。

        乗る区間の営業キロを1.1倍すると 0.1 km ずれ、運賃が変わる区間がある。
        """
        cases = {
            # 32.3 + 6.1 + (34.2 - 22.6) = 50.0 km。11.6 km が 11.7 km になると 51 km で 1040 円
            ("南浦和", "金子"): 910,
            # (75.2 - 10.9) + 25.7 = 90.0 km。64.4 km になると 91 km で 1790 円
            ("用土", "荻窪"): 1600,
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).yen, expected)

    def test_steps_cite_articles(self):
        articles = [step.article for step in station_fare("大宮", "明覚").steps]
        self.assertEqual(
            articles[3:7], ["第14条の2第2項第2号", "第14条の2第1項", "第8条", "第81条の3"]
        )


if __name__ == "__main__":
    unittest.main()
