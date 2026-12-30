"""小児の運賃。期待値は条文に書かれた額か、条文から手計算したもの。"""

import unittest

from railfare import adult_fare, station_fare
from railfare.fare import local_fare


class ChildFare(unittest.TestCase):
    def test_matches_fares_written_in_article_84_3(self):
        """第84条の3は、10 km までの小児の額を直接定めている。"""
        for km, trunk, local in ((3, 80, 80), (6, 100, 100), (10, 100, 110)):
            with self.subTest(km=km):
                self.assertEqual(adult_fare(km).child_yen, trunk)
                self.assertEqual(local_fare(km).child_yen, local)

    def test_half_of_adult(self):
        cases = {
            ("新宿", "八王子"): 310,  # 620 円
            ("東京", "西船橋"): 170,  # 350 円 → 175 円
            ("新宿", "高崎"): 1040,  # 2090 円 → 1045 円
            ("南浦和", "金子"): 450,  # 910 円 → 455 円
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).child_yen, expected)


if __name__ == "__main__":
    unittest.main()
