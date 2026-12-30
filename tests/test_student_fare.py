"""学生割引の運賃。期待値は条文から手計算したもの。"""

import unittest

from railfare import adult_fare, station_fare
from railfare.fare import local_fare, mixed_fare


class StudentFare(unittest.TestCase):
    def test_only_over_100_km(self):
        """第28条: 営業キロが 100 km を超える区間だけ。"""
        for calculate in (adult_fare, local_fare):
            with self.subTest(calculate=calculate.__name__):
                self.assertIsNone(calculate("5.0").student_yen)
                self.assertIsNone(calculate("100.0").student_yen)
                self.assertIsNotNone(calculate("100.1").student_yen)

    def test_uses_operating_km_not_calculated_km(self):
        """第14条第1項: 条件は営業キロで決まる。運賃計算キロが 100 km を超えるだけでは対象外。"""
        fare = mixed_fare("40.0", "60.0")  # 運賃計算キロ 106.0 km
        self.assertEqual((fare.yen, fare.student_yen), (2090, None))
        self.assertEqual(mixed_fare("40.1", "60.0").student_yen, 1670)

    def test_twenty_percent_off(self):
        cases = {
            ("上野", "宇都宮"): 1670,  # 2090 - 418 = 1672
            ("新宿", "桐生"): 1930,  # 2420 - 484 = 1936
            ("千葉", "高崎"): 2200,  # 2750 - 550
            ("川越", "熊谷"): None,
            ("新宿", "八王子"): None,  # 特定運賃
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).student_yen, expected)

    def test_distance_from_tokyo_station(self):
        """第87条で東京駅から計算する区間は、その営業キロ(105.0 km)で判定する。"""
        self.assertEqual(station_fare("池袋", "高崎").student_yen, 1670)


if __name__ == "__main__":
    unittest.main()
