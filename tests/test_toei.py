"""都営地下鉄の運賃と、都営地下鉄がかかわる乗り継ぎ。"""

import unittest
from decimal import Decimal

from railfare import company_fares, metro
from railfare.toei import LINES, STATIONS, station_fare
from railfare.transfer import JR_TOEI, METRO_TOEI, Jr, station_fares


class Fares(unittest.TestCase):
    def test_bands(self):
        """第15条第1項: 距離の区切りの前後。1 km 未満は切り上げる(第7条の2)。"""
        for origin, destination, km, yen in (
            ("目黒", "三田", "4.0", 180),
            ("白金高輪", "内幸町", "4.1", 220),
            ("白金高輪", "春日", "9.0", 220),
            ("三田", "巣鴨", "10.6", 280),
            ("船堀", "新宿", "15.8", 330),
            ("一之江", "新宿", "17.5", 330),
            ("本八幡", "新宿", "23.5", 380),
        ):
            with self.subTest(origin=origin, destination=destination):
                fare = station_fare(origin, destination)
                self.assertEqual((fare.operating_km, fare.yen), (Decimal(km), yen))
                self.assertEqual(station_fare(destination, origin).yen, yen)

    def test_child_rounds_up(self):
        """第14条の6。"""
        fares = {f.yen: f.child_yen for f in (station_fare("西馬込", s) for s in STATIONS - {"西馬込"})}
        self.assertEqual(fares, {180: 90, 220: 110, 280: 140, 330: 170, 380: 190, 430: 220})

    def test_shortest_route(self):
        """第14条の4: 大江戸線は、都庁前から近い方の回りで計算する。"""
        fare = station_fare("都庁前", "六本木")
        self.assertEqual(fare.operating_km, Decimal("5.4"))
        self.assertEqual(station_fare("都庁前", "飯田橋").operating_km, Decimal("5.8"))

    def test_shared_track(self):
        self.assertEqual(station_fare("目黒", "白金高輪").steps[-1].article, "第15条第2項")

    def test_walking_transfer(self):
        self.assertEqual(station_fare("浅草橋", "浜町").operating_km, Decimal("1.3"))
        with self.assertRaises(ValueError):
            station_fare("東日本橋", "馬喰横山")

    def test_lengths(self):
        self.assertEqual(
            [max(line.stations.values()) for line in LINES],
            [Decimal(km) for km in ("18.3", "26.5", "23.5", "27.8", "12.9")],
        )
        self.assertEqual(len(STATIONS), 99)


class Transfers(unittest.TestCase):
    def test_metro(self):
        """連絡運輸規程 第4条第2項: 合計から 70 円引き。小児は割引したあとの半額。"""
        fare = station_fares("渋谷", "光が丘")[0]
        self.assertEqual((fare.via, fare.yen), ("中野坂上で乗り継ぎ", 180 + 280 - 70))
        self.assertEqual(fare.child_yen, 200)
        self.assertEqual(station_fares("光が丘", "渋谷")[0].yen, fare.yen)

    def test_jr(self):
        """JRとの間に割引はない。小児は会社ごとに計算して足す。"""
        fare = next(f for f in station_fares("横浜", "光が丘") if (f.company, f.via) == ("JR東日本と都営地下鉄", "五反田で乗り継ぎ"))
        jr, toei = Jr.station_fare("横浜", "五反田"), station_fare("五反田", "光が丘")
        self.assertEqual(fare.yen, jr.yen + toei.yen)
        self.assertEqual(fare.child_yen, jr.child_yen + toei.child_yen)

    def test_shared_track_is_not_a_transfer(self):
        """目黒〜白金高輪だけ片方の会社に乗ったことにして、割引を受けることはできない。"""
        self.assertNotIn("白金高輪で乗り継ぎ", {f.via for f in station_fares("目黒", "神保町")})

    def test_connections(self):
        for connections, first, second in (
            (JR_TOEI, Jr.STATIONS, STATIONS),
            (METRO_TOEI, metro.STATIONS, STATIONS),
        ):
            for a, b in connections:
                self.assertIn(a, first)
                self.assertIn(b, second)
        self.assertNotIn(("小川町", "小川町"), JR_TOEI)

    def test_ogawamachi(self):
        """JRの小川町(八高線)と都営の小川町(新宿線)は別の駅。"""
        found = {f.company: f.yen for f in company_fares("小川町", "新宿")}
        self.assertEqual((found["都営地下鉄"], found["JR東日本"]), (220, 1600))
        self.assertEqual(company_fares("小川町", "明覚")[0].yen, 220)
        self.assertIn("都営地下鉄", {f.company for f in company_fares("小川町", "光が丘")})
        self.assertIn("JR東日本と都営地下鉄", {f.company for f in company_fares("小川町", "光が丘")})


if __name__ == "__main__":
    unittest.main()
