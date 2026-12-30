"""会社間で2回乗り継ぐ経路。"""

import unittest

from railfare import company_fares, metro, station_fare, toei
from railfare.transfer import SUBWAY_DISCOUNT, TransferFare
from railfare.two_transfers import JrToeiJrFare, ThreeCompanyFare, station_fares

TWO = (ThreeCompanyFare, JrToeiJrFare)


class TwoTransfers(unittest.TestCase):
    def fare(self, origin, destination, via):
        return next(f for f in station_fares(origin, destination, 1000) if f.via == via)

    def test_jr_metro_toei(self):
        """連絡運輸規程 第4条第2項: 地下鉄どうしは70円引き、小児は引いたあとの半額。JRは別のきっぷ。"""
        parts = (
            station_fare("検見川浜", "西船橋").yen,
            metro.station_fare("西船橋", "後楽園").yen,
            toei.station_fare("春日", "千石").yen,
        )
        self.assertEqual(parts, (260, 300, 180))
        fare = self.fare("検見川浜", "千石", "西船橋、後楽園(春日)で乗り継ぎ")
        self.assertEqual((fare.yen, fare.child_yen), (260 + (300 + 180 - 70), 130 + 210))
        back = self.fare("千石", "検見川浜", "春日(後楽園)、西船橋で乗り継ぎ")
        self.assertEqual((back.yen, back.child_yen), (fare.yen, fare.child_yen))
        self.assertEqual(company_fares("検見川浜", "千石")[0].yen, fare.yen)

    def test_jr_between_subways(self):
        """間にJRが入るときは、70円引きにならない。"""
        fare = self.fare("落合", "西台", "中野、水道橋で乗り継ぎ")
        yen = (
            metro.station_fare("落合", "中野").yen,
            station_fare("中野", "水道橋").yen,
            toei.station_fare("水道橋", "西台").yen,
        )
        self.assertEqual(fare.yen, sum(yen))
        self.assertNotIn("割引", "".join(step.text for step in fare.steps))

    def test_jr_toei_jr(self):
        """JRと都営の普通の連絡きっぷはないので、3枚の合計。前後のJRは通算しない。"""
        fare = self.fare("検見川浜", "向河原", "本八幡、大門(浜松町)で乗り継ぎ")
        parts = (
            station_fare("検見川浜", "本八幡"),
            toei.station_fare("本八幡", "大門"),
            station_fare("浜松町", "向河原"),
        )
        self.assertEqual(fare.yen, sum(p.yen for p in parts))
        self.assertEqual(fare.child_yen, sum(p.child_yen for p in parts))
        self.assertIsInstance(fare, JrToeiJrFare)

    def test_no_jr_metro_jr(self):
        """前後のJRを通算する区間の公式の資料がないので、答えに入れない。"""
        for fare in station_fares("三鷹", "船橋", 1000):
            self.assertIsInstance(fare, JrToeiJrFare)

    def test_shown_only_when_cheaper(self):
        for pair in (("川越", "六本木"), ("天王台", "練馬"), ("鎌倉", "幕張"), ("渋谷", "光が丘")):
            with self.subTest(pair=pair):
                found = company_fares(*pair)
                two = [f for f in found if isinstance(f, TWO)]
                self.assertLessEqual(len(two), 2)
                others = min(f.yen for f in found if f not in two)
                self.assertTrue(all(f.yen < others for f in two))

    def test_same_subway_twice_is_never_cheaper(self):
        """同じ地下鉄に2回乗る経路を調べない理由。いちばん安い組み合わせでも、1社の最高額を超える。"""
        cheapest_jr = min(station_fare(*p).yen for p in (("東京", "神田"), ("中野", "東中野")))
        jr_discounts = 2 * 20
        for company, other in ((metro, toei), (toei, metro)):
            low, high = self.limits(company)
            self.assertGreater(2 * low + self.limits(other)[0] - SUBWAY_DISCOUNT, high)
            self.assertGreater(2 * low + cheapest_jr - jr_discounts, high)

    def limits(self, company):
        yen = [
            company.station_fare(a, b).yen
            for a in company.STATIONS
            for b in company.STATIONS
            if a != b and b not in company.linked(a)
        ]
        return min(yen), max(yen)

    def test_is_transfer(self):
        fare = station_fares("検見川浜", "千石")[0]
        self.assertIsInstance(fare, TransferFare)
        self.assertIsNone(fare.student_yen)


if __name__ == "__main__":
    unittest.main()
