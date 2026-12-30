"""東京メトロの運賃。期待値は、旅客営業規程の別表第2号表(全駅間の運賃表)から写した。"""

import unittest
from decimal import Decimal

from railfare import company_fares
from railfare.metro import LINES, STATIONS, station_fare


class Fares(unittest.TestCase):
    def test_official_table(self):
        for origin, destination, yen in (
            ("浅草", "田原町", 180),
            ("和光市", "赤坂見附", 300),
            ("地下鉄成増", "新大塚", 260),
            ("北綾瀬", "末広町", 210),
            ("木場", "渋谷", 260),
            ("上野", "地下鉄赤塚", 300),
            ("綾瀬", "町屋", 180),
            ("目黒", "白金高輪", 180),
            ("目黒", "麻布十番", 180),
        ):
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(station_fare(origin, destination).yen, yen)
                self.assertEqual(station_fare(destination, origin).yen, yen)

    def test_calculated_km_changes_the_fare(self):
        """第13条の運賃計算キロ程を使わないと、公式の表と違う額になる区間。"""
        for origin, destination, yen in (
            ("新橋", "渋谷", 180),
            ("六本木", "表参道", 180),
            ("代々木公園", "虎ノ門", 180),
            ("上野広小路", "溜池山王", 210),
            ("平和台", "池袋", 210),
            ("本郷三丁目", "神谷町", 210),
        ):
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(station_fare(origin, destination).yen, yen)

    def test_ayase(self):
        """第52条: 営業のご案内(2026年3月14日版)の額。"""
        fare = station_fare("綾瀬", "北千住")
        self.assertEqual((fare.yen, fare.child_yen), (160, 80))
        self.assertEqual(fare.steps[-1].article, "第52条第1項")

    def test_child_rounds_up(self):
        """第47条: 半額の10円未満は切り上げ。JR は切り捨て。"""
        fares = {f.yen: f.child_yen for f in (station_fare("和光市", s) for s in STATIONS - {"和光市"})}
        self.assertEqual(fares, {180: 90, 210: 110, 260: 130, 300: 150, 330: 170})

    def test_walking_transfer(self):
        fare = station_fare("浅草", "六本木")
        self.assertEqual(fare.via, "虎ノ門(虎ノ門ヒルズ)経由")
        with self.assertRaises(ValueError):
            station_fare("赤坂見附", "永田町")


class Lines(unittest.TestCase):
    def test_lengths(self):
        """「営業のご案内」(2026年3月14日版)にある路線の長さと同じ。"""
        self.assertEqual(
            {line.name: max(line.stations.values()) for line in LINES},
            {
                "銀座線": Decimal("14.2"),
                "丸ノ内線": Decimal("24.2"),
                "丸ノ内線(中野坂上・方南町間)": Decimal("3.2"),
                "日比谷線": Decimal("20.3"),
                "東西線": Decimal("30.8"),
                "千代田線": Decimal("24.0"),
                "有楽町線": Decimal("28.3"),
                "半蔵門線": Decimal("16.8"),
                "南北線": Decimal("21.3"),
                "副都心線": Decimal("11.9"),
            },
        )
        self.assertEqual(len(STATIONS), 144)


class Companies(unittest.TestCase):
    def test_both(self):
        fares = company_fares("新宿", "東京")
        self.assertEqual({f.company: f.yen for f in reversed(fares)}, {"東京メトロ": 210, "JR東日本": 260})
        self.assertEqual(fares[0].company, "東京メトロ")

    def test_only_one(self):
        self.assertEqual({f.company for f in company_fares("川越", "東京")}, {"JR東日本"})
        self.assertEqual({f.company for f in company_fares("銀座", "東京")}, {"東京メトロ"})

    def test_across_companies(self):
        with self.assertRaisesRegex(ValueError, "またがる"):
            company_fares("川越", "銀座")


if __name__ == "__main__":
    unittest.main()
