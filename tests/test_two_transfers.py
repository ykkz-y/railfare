"""会社間で2回乗り継ぐ経路。"""

import unittest

from railfare import company_fares, metro, seibu, station_fare, toei, tokyu
from railfare.transfer import SUBWAY_DISCOUNT, Jr, TransferFare, rides
from railfare.two_transfers import (
    COMPANIES,
    TWICE,
    TwoTransferFare,
    linked_companies,
    links,
    station_fares,
)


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
        self.assertEqual(fare.company, "JR東日本・都営地下鉄・JR東日本")

    def test_no_jr_metro_jr(self):
        """前後のJRを通算する区間の公式の資料がないので、答えに入れない。"""
        for fare in station_fares("三鷹", "船橋", 1000):
            self.assertNotEqual("JR東日本・東京メトロ・JR東日本", fare.company)

    def test_shown_only_when_cheaper(self):
        for pair in (("川越", "六本木"), ("天王台", "練馬"), ("鎌倉", "幕張"), ("渋谷", "光が丘")):
            with self.subTest(pair=pair):
                found = company_fares(*pair)
                two = [f for f in found if isinstance(f, TwoTransferFare)]
                self.assertLessEqual(len(two), 2)
                others = min(f.yen for f in found if f not in two)
                self.assertTrue(all(f.yen < others for f in two))

    def test_same_company_twice_is_never_cheaper(self):
        """JR以外の同じ会社に2回乗る経路を調べない理由。その会社だけに乗るより安くならない。"""
        for company in COMPANIES[1:]:
            for middle in COMPANIES:
                if linked_companies(company, middle) and (company, middle) not in TWICE:
                    with self.subTest(company=company, middle=middle):
                        self.assertGreater(self.smallest_gap(company, middle), 0)

    def smallest_gap(self, company, middle):
        """割引をいちばん大きく見ても残る、1社だけの運賃との差の最小。"""
        saving = {
            frozenset((metro, toei)): SUBWAY_DISCOUNT,
            frozenset((metro, Jr)): 30,
            frozenset((tokyu, Jr)): 0,
        }.get(frozenset((company, middle)), 20)

        def yen(one, a, b):
            return one.station_fare(a, b).yen

        stops = links(company, middle)
        gaps = []
        for a in company.STATIONS:
            reach = {}  # 2つ目の乗り継ぎ駅までの、いちばん安い額
            for x, i in stops:
                for y, j in stops:
                    if rides(company, a, x) and rides(middle, i, j):
                        reach[y] = min(reach.get(y, 9999), yen(company, a, x) + yen(middle, i, j))
            for b in company.STATIONS:
                if rides(company, a, b):
                    gaps += [
                        total + yen(company, y, b) - saving - yen(company, a, b)
                        for y, total in reach.items()
                        if rides(company, y, b)
                    ]
        # 乗り継げる駅が1つしかない2社では、行って戻る経路がない。
        return min(gaps, default=9999)

    def test_same_company_twice(self):
        """西武の池袋線と新宿線の都心側は、所沢を回るよりJRをはさむほうが安い。"""
        self.assertEqual(seibu.station_fare("椎名町", "下落合").yen, 630)
        fare = self.fare("椎名町", "下落合", "池袋、高田馬場で乗り継ぎ")
        self.assertEqual((fare.yen, fare.company), (170 + 160 + 170 - 10, "西武鉄道・JR東日本・西武鉄道"))
        self.assertEqual(company_fares("椎名町", "下落合")[0].yen, fare.yen)
        # 多摩川線は、西武のほかの線とつながっていない。
        found = company_fares("所沢", "是政")
        self.assertIn("西武鉄道・JR東日本・西武鉄道", {f.company for f in found})

    def test_tobu_twice(self):
        """東武の東上線と伊勢崎線はつながっていないので、JRか東京メトロをはさむ。"""
        companies = {f.company for f in company_fares("大山", "五反野")}
        self.assertTrue(companies & {"東武鉄道・JR東日本・東武鉄道", "東武鉄道・東京メトロ・東武鉄道"})

    def test_tokyu(self):
        """東急を含む経路。連絡きっぷの割引は、続けて乗る2社の1か所だけに使う。"""
        fare = self.fare("本八幡", "武蔵小山", "九段下、目黒で乗り継ぎ")
        parts = (
            toei.station_fare("本八幡", "九段下").yen,
            metro.station_fare("九段下", "目黒").yen,
            tokyu.station_fare("目黒", "武蔵小山").yen,
        )
        self.assertEqual(fare.yen, sum(parts) - SUBWAY_DISCOUNT)
        self.assertEqual(fare.company, "東京メトロ・都営地下鉄・東急電鉄")
        back = self.fare("武蔵小山", "本八幡", "目黒、九段下で乗り継ぎ")
        self.assertEqual((back.yen, back.child_yen, back.company), (fare.yen, fare.child_yen, fare.company))

    def test_is_transfer(self):
        fare = station_fares("検見川浜", "千石")[0]
        self.assertIsInstance(fare, TransferFare)
        self.assertIsNone(fare.student_yen)


if __name__ == "__main__":
    unittest.main()
