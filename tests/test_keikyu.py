"""京急電鉄の運賃と、京急がかかわる乗り継ぎ。"""

import unittest
from decimal import Decimal

from railfare import company_fares, toei, tokyu
from railfare.keikyu import LINES, STATIONS, station_fare
from railfare.transfer import (
    JR_KEIKYU,
    JR_KEIKYU_DISCOUNTS,
    TOEI_KEIKYU_DISCOUNTS,
    TOKYU_KEIKYU_DISCOUNTS,
    Jr,
    station_fares,
)

TERMINAL_3, TERMINALS_1_2 = "羽田空港第3ターミナル", "羽田空港第1・第2ターミナル"


class Fares(unittest.TestCase):
    def test_official_table(self):
        """公式の営業キロ程表と普通旅客運賃表(大人・小児)から写した値。"""
        for origin, destination, km, yen, child in (
            ("泉岳寺", "品川", "1.2", 150, 80),
            ("品川", "京急蒲田", "8.0", 230, 120),
            ("横浜", "横須賀中央", "27.7", 410, 210),
            ("泉岳寺", "三崎口", "66.9", 740, 370),
            ("浦賀", "三崎口", "16.6", 320, 160),
            ("逗子・葉山", "小島新田", "39.5", 510, 260),
        ):
            with self.subTest(origin=origin, destination=destination):
                fare = station_fare(origin, destination)
                self.assertEqual((fare.operating_km, fare.yen, fare.child_yen), (Decimal(km), yen, child))
                self.assertEqual(station_fare(destination, origin).yen, yen)

    def test_specific_fares(self):
        """第78条。"""
        for origin, destination, yen in (
            ("品川", "京急川崎", 240),
            ("品川", "六郷土手", 240),
            ("新馬場", "京急川崎", 240),
            ("京急川崎", "横浜", 240),
            ("品川", "横浜", 320),
            ("北品川", "神奈川", 320),
        ):
            with self.subTest(origin=origin, destination=destination):
                fare = station_fare(origin, destination)
                self.assertEqual((fare.yen, fare.steps[-1].article), (yen, "第78条"))
        self.assertEqual(station_fare("北品川", "六郷土手").yen, 230)

    def test_airport(self):
        """第79条・第80条: 加算運賃 50 円と、空港の3駅の間の特定の額。"""
        for origin, destination, yen in (
            ("品川", TERMINALS_1_2, 280 + 50),
            ("横浜", TERMINALS_1_2, 350 + 50),
            ("穴守稲荷", TERMINAL_3, 150 + 50),
            ("天空橋", TERMINALS_1_2, 180),
            ("天空橋", TERMINAL_3, 150),
            (TERMINAL_3, TERMINALS_1_2, 150),
        ):
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(station_fare(origin, destination).yen, yen)
        self.assertEqual(station_fare("品川", TERMINALS_1_2).child_yen, 170)
        self.assertEqual(station_fare("品川", "天空橋").yen, 280)

    def test_station_name(self):
        """全角の数字や「ヶ」でも調べられる。"""
        self.assertEqual(station_fare("井土ヶ谷", "羽田空港第３ターミナル").yen, 400)

    def test_lengths(self):
        lengths = {line.name: max(line.stations.values()) for line in LINES}
        self.assertEqual(
            {name: str(km) for name, km in lengths.items()},
            {"本線": "56.7", "空港線": "6.5", "大師線": "4.5", "逗子線": "5.9", "久里浜線": "13.4"},
        )
        self.assertEqual(sum(lengths.values()), Decimal("87.0"))
        self.assertEqual(len(STATIONS), 73)


class Transfers(unittest.TestCase):
    def fare(self, company, origin, destination, via):
        return next(
            f
            for f in station_fares(origin, destination)
            if (f.company, f.via) == (company, f"{via}で乗り継ぎ")
        )

    def test_discounts(self):
        """第94条の2。金額は、鉄道営業のご案内 5ページの例と同じ。"""
        for company, origin, destination, via, yen, child in (
            ("都営地下鉄と京急電鉄", "三田", "品川", "泉岳寺", 180 + 150 - 20, 160),
            ("JR東日本と京急電鉄", "田町", "北品川", "品川", 160 + 150 - 10, 150),
            ("JR東日本と京急電鉄", "桜木町", "戸部", "横浜", 160 + 150 - 10, 150),
            ("東急電鉄と京急電鉄", "反町", "戸部", "横浜", 140 + 150 - 20, 140),
        ):
            with self.subTest(company=company):
                for pair in ((origin, destination), (destination, origin)):
                    fare = self.fare(company, *pair, via)
                    self.assertEqual((fare.yen, fare.child_yen), (yen, child))

    def test_no_discount(self):
        """乗継割引の区間の外は、両社の合計。浅草橋〜品川は乗換案内でも 370 円。"""
        self.assertEqual(self.fare("都営地下鉄と京急電鉄", "浅草橋", "品川", "泉岳寺").yen, 220 + 150)

    def test_different_names(self):
        fare = self.fare("JR東日本と京急電鉄", "大宮", TERMINALS_1_2, "川崎(京急川崎)")
        self.assertEqual(
            fare.yen, Jr.station_fare("大宮", "川崎").yen + station_fare("京急川崎", TERMINALS_1_2).yen
        )
        self.assertEqual(company_fares("東京", TERMINALS_1_2)[0].yen, 210 + 330)

    def test_stations_exist(self):
        for jr, keikyu in JR_KEIKYU:
            self.assertIn(jr, Jr.STATIONS)
            self.assertIn(keikyu, STATIONS)
        for table, company in (
            (JR_KEIKYU_DISCOUNTS, Jr),
            (TOEI_KEIKYU_DISCOUNTS, toei),
            (TOKYU_KEIKYU_DISCOUNTS, tokyu),
        ):
            for ends, stop, keikyu_ends, _ in table:
                self.assertLessEqual(ends | {stop}, company.STATIONS)
                self.assertLessEqual(keikyu_ends | {stop}, STATIONS)


if __name__ == "__main__":
    unittest.main()
