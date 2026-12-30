"""東急電鉄の運賃と、東急がかかわる乗り継ぎ。"""

import unittest
from decimal import Decimal

from railfare import company_fares, metro, toei
from railfare.tokyu import LINES, STATIONS, station_fare
from railfare.transfer import (
    JR_TOKYU,
    METRO_TOKYU,
    METRO_TOKYU_DISCOUNTS,
    TOEI_TOKYU,
    TOEI_TOKYU_DISCOUNTS,
    Jr,
    station_fares,
)


class Fares(unittest.TestCase):
    def test_official_table(self):
        """公式の営業粁程表と普通運賃表から写した値。"""
        for origin, destination, km, yen in (
            ("渋谷", "中目黒", "2.2", 140),
            ("渋谷", "祐天寺", "3.2", 180),
            ("渋谷", "自由が丘", "7.0", 180),
            ("渋谷", "武蔵小杉", "10.8", 230),
            ("渋谷", "横浜", "24.2", 310),
            ("渋谷", "中央林間", "31.5", 390),
            ("横浜", "中央林間", "43.4", 470),
            ("大井町", "溝の口", "12.4", 250),
        ):
            with self.subTest(origin=origin, destination=destination):
                fare = station_fare(origin, destination)
                self.assertEqual((fare.operating_km, fare.yen), (Decimal(km), yen))
                self.assertEqual(station_fare(destination, origin).yen, yen)

    def test_child_rounds_up(self):
        stations = ("代官山", "武蔵小杉", "日吉", "横浜")
        fares = {f.yen: f.child_yen for f in (station_fare("渋谷", s) for s in stations)}
        self.assertEqual(fares, {140: 70, 230: 120, 250: 130, 310: 160})

    def test_surcharge(self):
        """新綱島〜新横浜の加算運賃 70 円。小児は、加えた大人の額の半額。"""
        for origin, yen, child in (("新綱島", 250, 130), ("日吉", 250, 130), ("渋谷", 360, 180)):
            with self.subTest(origin=origin):
                fare = station_fare(origin, "新横浜")
                self.assertEqual((fare.yen, fare.child_yen), (yen, child))
        self.assertEqual(station_fare("日吉", "新綱島").yen, 140)

    def test_flat_lines(self):
        """こどもの国線と世田谷線は均一運賃で、ほかの線とは別々に計算する。"""
        self.assertEqual(station_fare("長津田", "恩田").yen, 160)
        self.assertEqual(station_fare("三軒茶屋", "下高井戸").yen, 160)
        fare = station_fare("渋谷", "松陰神社前")
        self.assertEqual((fare.yen, fare.child_yen), (180 + 160, 90 + 80))
        self.assertEqual(station_fare("若林", "こどもの国").yen, 160 + 310 + 160)

    def test_lengths(self):
        """公式サイト「東急電鉄の路線」の距離。"""
        lengths = {line.name: max(line.stations.values()) for line in LINES}
        for name, km in (
            ("東横線", "24.2"),
            ("東急新横浜線", "5.8"),
            ("田園都市線", "31.5"),
            ("池上線", "10.9"),
            ("東急多摩川線", "5.6"),
            ("こどもの国線", "3.4"),
            ("世田谷線", "5.0"),
        ):
            self.assertEqual(lengths[name], Decimal(km))
        self.assertEqual(station_fare("目黒", "日吉").operating_km, Decimal("11.9"))
        self.assertEqual(len(STATIONS), 98)


class Transfers(unittest.TestCase):
    def fare(self, origin, destination, via):
        return next(f for f in station_fares(origin, destination) if f.via == f"{via}で乗り継ぎ")

    def test_jr(self):
        fare = next(
            f for f in station_fares("新宿", "自由が丘")
            if (f.company, f.via) == ("JR東日本と東急電鉄", "渋谷で乗り継ぎ")
        )
        jr, tokyu = Jr.station_fare("新宿", "渋谷"), station_fare("渋谷", "自由が丘")
        self.assertEqual((fare.yen, fare.child_yen), (jr.yen + 180, jr.child_yen + 90))
        fare = self.fare("登戸", "鷺沼", "武蔵溝ノ口(溝の口)")
        self.assertEqual(fare.yen, Jr.station_fare("登戸", "武蔵溝ノ口").yen + 180)

    def test_metro_discount(self):
        """営業のご案内 13。"""
        for origin, destination, stop, yen, child in (
            ("表参道", "三軒茶屋", "渋谷", 180 + 180 - 20, 90 + 90 - 10),
            ("広尾", "祐天寺", "中目黒", 180 + 140 - 20, 90 + 70 - 10),
            ("白金台", "武蔵小山", "目黒", 180 + 140 - 20, 90 + 70 - 10),
        ):
            with self.subTest(origin=origin):
                for pair in ((origin, destination), (destination, origin)):
                    fare = next(
                        f for f in station_fares(*pair)
                        if f.via == f"{stop}で乗り継ぎ" and f.company == "東京メトロと東急電鉄"
                    )
                    self.assertEqual((fare.yen, fare.child_yen), (yen, child))
        self.assertEqual(self.fare("表参道", "駒沢大学", "渋谷").yen, 180 + 180)

    def test_toei_discount(self):
        """連絡運輸規程 第4条第3項: 両社とも大人 10 円、小児 5 円引き。"""
        fare = next(f for f in company_fares("白金高輪", "不動前") if f.company == "都営地下鉄と東急電鉄")
        self.assertEqual((fare.yen, fare.child_yen), (180 + 140 - 20, 90 + 70 - 10))

    def test_connections(self):
        self.assertEqual({a for a, _ in METRO_TOKYU}, {"渋谷", "中目黒", "目黒"})
        self.assertEqual({a for a, _ in TOEI_TOKYU}, {"目黒", "五反田", "中延"})
        for jr, tokyu in JR_TOKYU:
            self.assertIn(jr, Jr.STATIONS)
            self.assertIn(tokyu, STATIONS)
        for table, company in ((METRO_TOKYU_DISCOUNTS, metro), (TOEI_TOKYU_DISCOUNTS, toei)):
            for ends, stop, tokyu_ends, _ in table:
                self.assertLessEqual(ends | {stop}, company.STATIONS)
                self.assertLessEqual(tokyu_ends | {stop}, STATIONS)


if __name__ == "__main__":
    unittest.main()
