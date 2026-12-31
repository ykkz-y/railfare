"""JR東日本と東京メトロの乗り継ぎ。"""

import unittest

from railfare import company_fares, station_fare
from railfare.lines import LINES
from railfare.metro import STATIONS
from railfare.metro import station_fare as metro_fare
from railfare.transfer import DISCOUNTS, JR_METRO, JR_TOEI, METRO_TOEI, station_fares

JR_STATIONS = {station for line in LINES for station in line.stations}


class Transfers(unittest.TestCase):
    def cheapest(self, origin, destination):
        fare = station_fares(origin, destination)[0]
        return fare.via, fare.yen, fare.child_yen

    def test_sum(self):
        """第48条・第51条第1号: 会社ごとに計算して足す。小児の端数はJRが切り捨て、メトロが切り上げ。"""
        jr, metro = station_fare("川越", "王子"), metro_fare("王子", "銀座")
        self.assertEqual((jr.yen, metro.yen), (720, 210))
        fare = next(f for f in station_fares("川越", "銀座") if f.company == "JR東日本と東京メトロ")
        self.assertEqual((fare.via, fare.yen, fare.child_yen), ("王子で乗り継ぎ", 930, 360 + 110))

    def test_discounts(self):
        for origin, destination, expected in (
            ("三鷹", "落合", ("中野で乗り継ぎ", 210 + 180 - 20, 100 + 90 - 10)),
            ("行徳", "津田沼", ("西船橋で乗り継ぎ", 180 + 210 - 20, 90 + 100 - 10)),
            ("金町", "町屋", ("北千住で乗り継ぎ", 210 + 180 - 20, 100 + 90 - 10)),
            ("原木中山", "下総中山", ("西船橋で乗り継ぎ", 180 + 160 - 10, 90 + 80 - 10)),
            ("亀有", "北綾瀬", ("綾瀬で乗り継ぎ", 160 + 180 - 10, 80 + 90 - 10)),
        ):
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(self.cheapest(origin, destination), expected)
                self.assertEqual(self.cheapest(destination, origin), expected)

    def test_discount_stations_exist(self):
        for metro_ends, stop, jr_ends, _ in DISCOUNTS:
            self.assertLessEqual(metro_ends | {stop}, STATIONS)
            self.assertLessEqual(jr_ends | {stop}, JR_STATIONS)

    def test_shared_track(self):
        """営業のご案内 12: 綾瀬・北千住間は、JR常磐線とまたがるときJRの区間。"""
        self.assertIn("北千住で乗り継ぎ", {f.via for f in station_fares("亀有", "町屋")})
        self.assertNotIn("綾瀬で乗り継ぎ", {f.via for f in station_fares("亀有", "町屋")})
        self.assertNotIn("北千住で乗り継ぎ", {f.via for f in station_fares("三河島", "北綾瀬")})

    def test_ayase_nishi_nippori(self):
        fare = next(f for f in company_fares("綾瀬", "新宿") if f.via == "西日暮里で乗り継ぎ")
        self.assertEqual((fare.yen, fare.child_yen), (180 + 260, 90 + 130))
        other = next(f for f in station_fares("北綾瀬", "新大久保") if f.via == "西日暮里で乗り継ぎ")
        self.assertFalse(other.special)

    def test_connections(self):
        self.assertIn(("原宿", "明治神宮前"), JR_METRO)
        self.assertNotIn(("入谷", "入谷"), JR_METRO)
        for jr, metro in JR_METRO:
            self.assertIn(jr, JR_STATIONS)
            self.assertIn(metro, STATIONS)

    def test_one_company_first(self):
        """1つの会社で行けるときは、安くなる乗り継ぎか、割引や特例のある乗り継ぎだけを出す。"""
        self.assertEqual({f.company for f in company_fares("新宿", "東京")}, {"東京メトロ", "JR東日本"})
        self.assertEqual(company_fares("西船橋", "三鷹")[0].company, "JR東日本と東京メトロ")

    def test_iriya(self):
        """JRの入谷から乗る場合も出す。"""
        found = {f.company: f.yen for f in company_fares("入谷", "銀座")}
        self.assertEqual(found["東京メトロ"], 210)
        self.assertGreater(found["JR東日本と東京メトロ"], 1000)


if __name__ == "__main__":
    unittest.main()
