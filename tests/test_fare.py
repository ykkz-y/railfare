"""期待値は、特に断りがなければ、条文の賃率と端数処理から手計算したもの。"""

import unittest
from decimal import Decimal

from railfare import adult_fare, tables
from railfare.fare import calculation_km, round_base_fare, round_up_km


class RoundUpKm(unittest.TestCase):
    """第8条"""

    def test_fraction_is_rounded_up(self):
        for given, expected in (("0.1", 1), ("3.0", 3), ("3.1", 4), (Decimal("10.9"), 11), (12, 12)):
            with self.subTest(given=given):
                self.assertEqual(round_up_km(given), expected)

    def test_rejects_invalid_distance(self):
        for given in (0, -1, "", "abc", "NaN", "Infinity"):
            with self.subTest(given=given), self.assertRaises(ValueError):
                round_up_km(given)
        for given in (12.3, True, None):
            with self.subTest(given=given), self.assertRaises(TypeError):
                round_up_km(given)


class CalculationKm(unittest.TestCase):
    """第77条第2項"""

    def test_band_edges(self):
        cases = {
            11: 13, 15: 13, 16: 18, 46: 48, 50: 48,
            51: 55, 60: 55, 61: 65, 100: 95,
            101: 110, 120: 110, 121: 130, 600: 590,
            601: 620, 640: 620, 641: 660,
        }
        for km, expected in cases.items():
            with self.subTest(km=km):
                self.assertEqual(calculation_km(km), expected)


class RoundBaseFare(unittest.TestCase):
    """第77条の3第1項第1号の端数処理(引数は銭単位)"""

    def test_up_to_100_km_rounds_up_to_10_yen(self):
        self.assertEqual(round_base_fare(22000, 100), 220)
        self.assertEqual(round_base_fare(22001, 100), 230)

    def test_over_100_km_rounds_at_50_yen(self):
        self.assertEqual(round_base_fare(184999, 101), 1800)
        self.assertEqual(round_base_fare(185000, 101), 1900)


class AdultFare(unittest.TestCase):
    def check(self, cases):
        for km, expected in cases.items():
            with self.subTest(km=km):
                self.assertEqual(adult_fare(km).yen, expected)

    def test_up_to_10_km(self):
        """第84条の3第1号"""
        self.check({1: 160, 3: 160, "3.1": 200, 6: 200, 7: 210, 10: 210})

    def test_11_to_100_km(self):
        self.check({
            "10.1": 260,  # 13 km: 220.48 → 230、税 23 → 30
            16: 350,      # 18 km: 305.28 → 310、税 31 → 40
            50: 910,      # 48 km: 814.08 → 820、税 82 → 90
            51: 1040,     # 55 km: 932.80 → 940、税 94 → 100
            70: 1230,     # 65 km: 1102.40 → 1110、税 111 → 120
            100: 1790,    # 95 km: 1611.20 → 1620、税 162 → 170
        })

    def test_over_100_km(self):
        self.check({
            101: 2090,   # 110 km: 1865.60 → 1900、税 190
            300: 5390,   # 290 km: 4918.40 → 4900、税 490
            301: 5720,   # 310 km: 5088.00 + 134.50 = 5222.50 → 5200、税 520
            600: 9900,   # 590 km: 5088.00 + 3900.50 = 8988.50 → 9000、税 900
            601: 10230,  # 620 km: 5088.00 + 4035.00 + 141.00 = 9264.00 → 9300、税 930
            641: 10450,  # 660 km: 5088.00 + 4035.00 + 423.00 = 9546.00 → 9500、税 950
        })

    def test_matches_published_fares(self):
        """乗換案内のきっぷ運賃と一致することを確認した区間(2026年12月30日)。営業キロは概数。"""
        self.check({
            "28.9": 530,    # 小山 → 宇都宮
            "183.5": 3520,  # 仙台 → 盛岡
            "228.9": 4180,  # 高崎 → 新潟(特定額)
        })

    def test_specific_fares_take_priority(self):
        """別表第2号イの2。計算どおりなら 201 km は 3,960 円になる。"""
        self.check({200: 3520, 201: 3850, 220: 3850, 221: 4180, 240: 4180, 241: 4620, 880: 11990})

    def test_specific_fares_match_distance_bands(self):
        """特定額の区間は、第77条第2項の区分とちょうど重なる。"""
        for lower, upper, _ in tables.SPECIFIC_FARES:
            with self.subTest(lower=lower):
                self.assertEqual(calculation_km(lower), calculation_km(upper))
                self.assertNotEqual(calculation_km(lower - 1), calculation_km(lower))
                self.assertNotEqual(calculation_km(upper), calculation_km(upper + 1))

    def test_fare_never_decreases_with_distance(self):
        fares = [adult_fare(km).yen for km in range(1, 5001)]
        self.assertEqual(fares, sorted(fares))

    def test_steps_cite_articles(self):
        self.assertEqual(
            [step.article for step in adult_fare(16).steps],
            ["第8条", "第77条の3第2項(第77条第2項)", "第77条の3第1項第1号", "第77条の3第1項第2号"],
        )


if __name__ == "__main__":
    unittest.main()
