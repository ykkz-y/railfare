"""東京側の経路と特例。期待値は条文から手計算したもの。"""

import unittest
from decimal import Decimal

from railfare import station_fare, station_fares, tables
from railfare.lines import LINES, Section
from railfare.routes import (
    CENTRAL_TOKYO,
    LINE,
    REPLACED_LINES,
    YAMANOTE,
    by_operating_km,
    cheapest_candidates,
    is_fare_route,
    length,
    search_all,
    shortest_in,
    to_route,
    tokyo_adjustment,
)
from railfare.fare import route_fare


def route(*parts):
    return tuple(Section(LINE[name], a, b) for name, a, b in parts)


class Zones(unittest.TestCase):
    def test_boundaries(self):
        """2つの図の違いは、赤羽側と錦糸町側を含むかどうか。"""
        self.assertLess(YAMANOTE.stations, CENTRAL_TOKYO.stations)
        self.assertEqual(
            CENTRAL_TOKYO.stations - YAMANOTE.stations,
            set("板橋 十条 赤羽 東十条 王子 上中里 尾久 浅草橋 両国 錦糸町 馬喰町 新日本橋".split()),
        )

    def test_shortest_in_zone(self):
        self.assertEqual(shortest_in(CENTRAL_TOKYO, "品川", "赤羽"), Decimal("20.0"))
        self.assertEqual(shortest_in(CENTRAL_TOKYO, "新宿", "赤羽"), Decimal("10.3"))


class FareRoutes(unittest.TestCase):
    def test_article_69(self):
        self.assertFalse(is_fare_route(route(("東海道本線(西大井経由)", "品川", "鶴見"))))
        self.assertFalse(is_fare_route(route(("東北本線(戸田公園経由)", "大宮", "赤羽"))))
        self.assertTrue(is_fare_route(route(("東北本線(戸田公園経由)", "戸田", "赤羽"))))

    def test_article_69_except_when_both_lines_are_used(self):
        """第69条第1項本文: 両方の線路にまたがるときは、乗るとおりに計算する。"""
        keiyo = ("京葉線", "東京", "蘇我")
        self.assertFalse(is_fare_route(route(keiyo)))
        self.assertTrue(is_fare_route(route(keiyo, ("外房線", "蘇我", "本千葉"))))

    def test_article_69_keiyo_line(self):
        """東京〜蘇我は、京葉線も総武本線・外房線(39.2 + 3.8)も 43.0 km。"""
        for name, parts in REPLACED_LINES.items():
            other = sum(section.distance for section in route(*parts))
            stations = tuple(LINE[name].stations)
            own = Section(LINE[name], stations[0], stations[-1]).distance
            with self.subTest(line=name):
                if name == "京葉線":
                    self.assertEqual((own, other), (Decimal("43.0"), Decimal("43.0")))
                else:
                    self.assertGreater(own, other)
        fare = station_fare("東京", "蘇我")
        self.assertEqual(fare.yen, 810)  # 43 km: 729.28 → 730、税 73 → 80
        self.assertIn("第69条第1項第5号", [step.article for step in fare.steps])

    def test_article_70_2(self):
        """第70条第2項: 蘇我と中野方面の間は、千葉・錦糸町と都心の最短で計算する。

        3.8 + 34.4 + 4.3 + 御茶ノ水〜阿佐ケ谷 14.7 = 57.2 → 58 km
        京葉線と東京を通る 43.0 + 17.3 = 60.3 → 61 km (1230 円)では計算しない。
        """
        fares = station_fares("蘇我", "阿佐ケ谷", others=2)
        self.assertEqual(fares[0].yen, 1040)
        self.assertFalse([fare for fare in fares if "東京" in fare.via])

    def test_article_70(self):
        """都心を通り抜けるときは、太線区間の中で遠回りした経路は使わない。"""
        through_tokyo = route(
            ("中央本線", "中野", "神田"), ("東北本線", "神田", "日暮里"), ("常磐線", "日暮里", "北千住")
        )
        through_tabata = route(
            ("中央本線", "中野", "新宿"),
            ("山手線", "新宿", "田端"),
            ("東北本線", "田端", "日暮里"),
            ("常磐線", "日暮里", "北千住"),
        )
        self.assertFalse(is_fare_route(through_tokyo))
        self.assertTrue(is_fare_route(through_tabata))

    def test_article_70_does_not_apply_inside(self):
        """太線区間の中の駅から乗るときは「通過」ではない。"""
        self.assertTrue(is_fare_route(route(("山手線", "新宿", "品川"), ("東海道本線", "品川", "東京"))))


class SpecificSections(unittest.TestCase):
    """第79条"""

    def test_all_specific_fares(self):
        self.assertEqual(len(tables.SPECIFIC_SECTION_FARES), 29)
        for a, b, yen in tables.SPECIFIC_SECTION_FARES:
            with self.subTest(a=a, b=b):
                self.assertEqual(station_fare(a, b).yen, yen)
                self.assertEqual(station_fare(b, a).yen, yen)
                calculated = min(route_fare(r).yen for r in cheapest_candidates(a, b))
                self.assertLess(yen, calculated)

    def test_applies_only_to_shortest_route(self):
        """最短でない経路は、計算した額になる。"""
        first, second = station_fares("新宿", "八王子", others=1)
        self.assertEqual((first.yen, first.steps[-1].article), (620, "第79条第1項・別表第2号イの7"))
        self.assertGreater(second.yen, 620)


class TokyoYamanote(unittest.TestCase):
    """第87条"""

    def test_calculated_from_tokyo(self):
        """東京〜高崎は 30.3 + 74.7 = 105.0 km。池袋からは 97.3 km だが、東京駅から計算する。"""
        for station in ("東京", "新宿", "池袋", "品川", "御茶ノ水"):
            with self.subTest(station=station):
                self.assertEqual(station_fare(station, "高崎").yen, 2090)
                self.assertEqual(station_fare("高崎", station).yen, 2090)

    def test_not_applied(self):
        # 赤羽は東京山手線内ではない。17.1 + 74.7 = 91.8 → 92 km
        self.assertEqual(station_fare("赤羽", "高崎").yen, 1790)
        # 東京〜新町は 94.5 km なので、池袋から 22.6 + 64.2 = 86.8 → 87 km で計算する
        self.assertEqual(station_fare("池袋", "新町").yen, 1600)

    def test_utsunomiya_and_joban(self):
        # 東京〜宇都宮 109.5 → 110 km。上野からは 105.9 km だが、東京駅から計算する
        self.assertEqual(station_fare("上野", "宇都宮").yen, 2090)
        # 東京〜石橋は 95.4 km なので、上野から 91.8 → 92 km で計算する
        self.assertEqual(station_fare("上野", "石橋").yen, 1790)
        # 東京〜友部は 5.8 + 98.8 = 104.6 km。日暮里からは 98.8 km だが、東京駅から計算する
        self.assertEqual(station_fare("日暮里", "友部").yen, 2090)

    def test_article_86_is_not_needed(self):
        """第86条: 東京駅や横浜駅から 200 km を超える駅はない。"""
        names = {name for line in LINES for name in line.stations}
        for center in ("東京", "横浜"):
            for name in names - {center}:
                shortest = search_all(center, by_operating_km)[name]
                self.assertLessEqual(length(to_route(shortest)), 200, (center, name))

    def test_adjustment(self):
        line = route(
            ("山手線", "池袋", "田端"), ("東北本線", "田端", "大宮"), ("高崎線", "大宮", "高崎")
        )
        # 池袋〜田端 5.2 km のかわりに、東京〜田端 7.1 km
        self.assertEqual(tokyo_adjustment(line), ("池袋", "高崎", Decimal("1.9")))


class TokyoFares(unittest.TestCase):
    def test_fares(self):
        cases = {
            ("新宿", "東京"): 260,   # 10.3 → 11 km
            ("横浜", "大宮"): 1040,  # 59.1 → 60 km
            ("川崎", "立川"): 720,   # 35.5 → 36 km
            ("品川", "鶴見"): 260,   # 14.9 → 15 km
            ("東京", "久里浜"): 1410,  # 70.4 → 71 km。75 km: 1272.00 → 1280、税 130
            ("桜木町", "鎌倉"): 440,  # 横浜経由 2.0 + 17.7 + 4.5 = 24.2 → 25 km
            ("大船", "橋本"): 910,   # 茅ケ崎経由 12.1 + 33.3 = 45.4 → 46 km。横浜経由は 53.3 km
        }
        for pair, expected in cases.items():
            with self.subTest(pair=pair):
                self.assertEqual(station_fare(*pair).yen, expected)

    def test_station_name_spelling(self):
        self.assertEqual(station_fare("市ヶ谷", "東京"), station_fare("市ケ谷", "東京"))

    def test_rejects_unknown_or_same_station(self):
        for pair in (("大宮", "大阪"), ("大阪", "大宮"), ("大宮", "大宮")):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                station_fare(*pair)


if __name__ == "__main__":
    unittest.main()
