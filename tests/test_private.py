"""小田急・京王・西武・京成・相鉄・東武の運賃と、乗り継ぎの表。

金額と距離は、各社の公式の運賃表・営業キロ程表・旅客営業規則から写した値。
"""

import unittest
from decimal import Decimal

from railfare import company_fares, keio, keisei, odakyu, private_links, seibu, sotetsu, tobu
from railfare.companies import place_note
from railfare.transfer import KEYS, LABELS, Jr, station_fares


class Lengths(unittest.TestCase):
    def test_lengths(self):
        """路線の長さの合計と駅の数。"""
        for company, km, count in (
            (keio, "84.7", 69),
            (seibu, "176.6", 92),
            (sotetsu, "42.2", 27),
            (odakyu, "120.7", 70),
            (keisei, "134.9", 87),
            # 公式の路線の長さは 463.3 km。押上〜曳舟の 1.3 km と、小泉線の運賃計算用のキロ程
            # (第14条第2項)の増える分 3.9 km を足す。
            (tobu, "468.5", 205),
        ):
            with self.subTest(company=LABELS[company]):
                self.assertEqual(
                    sum(max(line.stations.values()) for line in company.LINES), Decimal(km)
                )
                self.assertEqual(len(company.STATIONS), count)


class Fares(unittest.TestCase):
    def check(self, company, rows):
        for origin, destination, km, yen, child in rows:
            with self.subTest(origin=origin, destination=destination):
                for pair in ((origin, destination), (destination, origin)):
                    fare = company.station_fare(*pair)
                    self.assertEqual(
                        (fare.operating_km, fare.yen, fare.child_yen), (Decimal(km), yen, child)
                    )

    def test_odakyu(self):
        """別表第1号ロの額に、バリアフリー料金 10 円を足す(第66条)。"""
        self.check(
            odakyu,
            (
                ("新宿", "南新宿", "0.8", 140, 70),
                ("新宿", "町田", "30.8", 390, 200),
                ("新宿", "小田原", "82.5", 910, 460),
            ),
        )

    def test_odakyu_junction(self):
        """第14条第2項: 江ノ島線と小田急相模原から先は、相模大野分岐点経由の 0.4 km 短い距離。"""
        base = odakyu.station_fare("相模大野", "海老名").operating_km
        branch = odakyu.station_fare("相模大野", "大和").operating_km
        fare = odakyu.station_fare("海老名", "大和")
        self.assertEqual(fare.operating_km, base + branch - Decimal("0.4"))
        self.assertIn("第14条第2項", [step.article for step in fare.steps])
        for pair in (("相模大野", "大和"), ("町田", "大和"), ("新宿", "海老名")):
            steps = odakyu.station_fare(*pair).steps
            self.assertNotIn("第14条第2項", [step.article for step in steps])

    def test_keio(self):
        self.check(
            keio,
            (
                ("渋谷", "神泉", "0.5", 140, 70),
                ("新宿", "京王八王子", "37.9", 410, 210),
                ("新宿", "橋本", "38.1", 410, 210),
                ("吉祥寺", "高尾山口", "47.3", 430, 220),
            ),
        )

    def test_seibu(self):
        self.check(
            seibu,
            (
                ("池袋", "椎名町", "1.9", 170, 90),
                ("池袋", "所沢", "24.8", 410, 210),
                ("池袋", "西武秩父", "76.8", 800, 400),
                ("西武新宿", "本川越", "47.5", 600, 300),
                ("武蔵境", "是政", "8.0", 210, 110),
            ),
        )

    def test_seibu_separate_line(self):
        """多摩川線は、西武のほかの線とつながっていない。"""
        with self.assertRaisesRegex(ValueError, "つながっていません"):
            seibu.station_fare("池袋", "是政")

    def test_sotetsu_surcharges(self):
        """別表第1号ただし書き: いずみ野線 20〜70 円、相鉄新横浜線 30・40・70 円の加算。"""
        self.check(
            sotetsu,
            (
                ("横浜", "海老名", "24.6", 330, 170),
                ("二俣川", "いずみ野", "6.0", 210, 110),
                ("いずみ中央", "湘南台", "3.1", 190 + 30, 110),
                ("横浜", "湘南台", "21.8", 370, 190),
                ("西谷", "羽沢横浜国大", "2.1", 190, 100),
                ("羽沢横浜国大", "新横浜", "4.2", 230, 120),
                ("横浜", "新横浜", "13.2", 320, 160),
            ),
        )

    def test_tobu(self):
        self.check(
            tobu,
            (
                ("浅草", "とうきょうスカイツリー", "1.1", 160, 80),
                ("浅草", "北千住", "7.1", 210, 110),
                ("北千住", "春日部", "28.2", 430, 220),
                ("浅草", "東武日光", "135.5", 1400, 700),
                ("浅草", "伊勢崎", "114.5", 1230, 620),
                ("押上", "北千住", "6.0", 180, 90),
                ("大宮", "船橋", "62.7", 830, 420),
                ("池袋", "寄居", "75.0", 920, 460),
                ("池袋", "越生", "51.5", 750, 380),
                ("館林", "太田", "20.1", 380, 190),
            ),
        )

    def test_tobu_oshiage(self):
        """第16条の2: 浅草の側と押上の間は、曳舟で来た道を戻るので、分けて計算する(第68条)。"""
        self.check(
            tobu,
            (
                ("とうきょうスカイツリー", "押上", "2.6", 320, 160),
                ("浅草", "押上", "3.7", 320, 160),
                ("曳舟", "押上", "1.3", 160, 80),
                ("亀戸", "押上", "4.7", 180, 90),
            ),
        )

    def test_tobu_separate_line(self):
        """東上線は、東武のほかの線とつながっていない。"""
        with self.assertRaisesRegex(ValueError, "つながっていません"):
            tobu.station_fare("池袋", "浅草")

    def test_keisei(self):
        self.check(
            keisei,
            (
                ("京成上野", "日暮里", "2.1", 150, 80),
                ("京成上野", "京成成田", "61.2", 860, 430),
                ("京成上野", "成田空港", "69.3", 1060, 530),
                ("京成上野", "東成田", "68.3", 990, 500),
                ("京成成田", "空港第2ビル", "7.1", 280, 140),
                ("東成田", "成田空港", "3.2", 240, 120),
                ("京成上野", "押上", "17.2", 340, 170),
            ),
        )

    def test_keisei_chihara_and_matsudo(self):
        """第77条の2(千原線と続けて乗る割引)と、第93条の2(松戸線との乗継割引)。"""
        for origin, destination, yen in (
            ("千葉中央", "千葉寺", 200),
            ("京成千葉", "千葉寺", 290),
            ("京成千葉", "ちはら台", 450),
            ("京成津田沼", "千葉寺", 430),
            ("船橋競馬場", "ちはら台", 710),
            ("京成津田沼", "松戸", 280),
            ("松戸", "ちはら台", 890),
            ("谷津", "前原", 300),
            ("京成上野", "松戸", 730),
        ):
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual(keisei.station_fare(origin, destination).yen, yen)
        self.assertEqual(keisei.station_fare("谷津", "前原").child_yen, 160)
        self.assertEqual(keisei.station_fare("京成上野", "松戸").child_yen, 370)


class Links(unittest.TestCase):
    def test_tables(self):
        """表の駅がすべて実在し、割引の接続駅で乗り継げる。"""
        for (a, b), connections in private_links.CONNECTIONS.items():
            for x, y in connections:
                self.assertIn(x, KEYS[a].STATIONS)
                self.assertIn(y, KEYS[b].STATIONS)
        for (a, b), (_, table) in private_links.DISCOUNTS.items():
            for a_ends, stop, b_ends, discount, *_ in table:
                with self.subTest(a=a, b=b, stop=stop):
                    self.assertLessEqual(a_ends, KEYS[a].STATIONS)
                    self.assertLessEqual(b_ends, KEYS[b].STATIONS)
                    b_stops = {y for x, y in private_links.CONNECTIONS[a, b] if x == stop}
                    self.assertTrue(b_stops)
                    self.assertFalse(stop in a_ends or b_stops & b_ends)
                    self.assertIn(discount, (10, 20, 30))

    def test_discounts(self):
        for company, origin, destination, via, discount in (
            ("JR東日本と小田急電鉄", "代々木", "参宮橋", "新宿", 10),
            ("東京メトロと小田急電鉄", "明治神宮前", "下北沢", "代々木上原", 20),
            ("東急電鉄と小田急電鉄", "つきみ野", "鶴間", "中央林間", 20),
            ("小田急電鉄と京王電鉄", "経堂", "渋谷", "下北沢", 20),
            ("JR東日本と京王電鉄", "西府", "府中", "分倍河原", 20),
            ("JR東日本と西武鉄道", "三鷹", "多磨", "武蔵境", 20),
            ("都営地下鉄と西武鉄道", "東新宿", "中井", "新宿西口(西武新宿)", 20),
            ("東京メトロと京成電鉄", "千駄木", "日暮里", "町屋", 20),
            ("京急電鉄と相模鉄道", "戸部", "平沼橋", "横浜", 20),
            ("小田急電鉄と相模鉄道", "長後", "ゆめが丘", "湘南台", 20),
            ("東京メトロと京成電鉄", "上野", "京成曳舟", "押上", 0),
            ("JR東日本と東武鉄道", "錦糸町", "小村井", "亀戸", 10),
            ("東京メトロと東武鉄道", "住吉", "曳舟", "押上", 20),
            ("東京メトロと東武鉄道", "住吉", "曳舟", "押上(とうきょうスカイツリー)", 0),
            ("東京メトロと東武鉄道", "三ノ輪", "五反野", "北千住", 20),
            ("都営地下鉄と東武鉄道", "蔵前", "東向島", "浅草", 20),
            ("西武鉄道と東武鉄道", "椎名町", "大山", "池袋", 20),
            ("京成電鉄と東武鉄道", "町屋", "堀切", "京成関屋(牛田)", 20),
        ):
            with self.subTest(company=company):
                fare = next(
                    f
                    for f in station_fares(origin, destination)
                    if (f.company, f.via) == (company, f"{via}で乗り継ぎ")
                )
                first, second = (
                    next(c for c in KEYS.values() if name.startswith(company_name(c)))
                    for name in company.split("と")
                )
                stop, _, other = via.rstrip(")").partition("(")
                a = first.station_fare(origin, stop)
                b = second.station_fare(other or stop, destination)
                self.assertEqual(fare.yen, a.yen + b.yen - discount)
                self.assertEqual(
                    fare.child_yen, a.child_yen + b.child_yen - (10 if discount else 0)
                )
                self.assertEqual(fare.special, bool(discount))

    def test_different_kasumigaseki(self):
        """霞ケ関は、東京メトロと東上線で別の駅。どちらの運賃も出す。"""
        self.assertIn("東上線", place_note("霞ケ関", "池袋"))
        companies = {fare.company for fare in company_fares("霞ケ関", "池袋")}
        self.assertLessEqual({"東京メトロ", "東武鉄道"}, companies)

    def test_different_yamato(self):
        """大和は、JR水戸線と小田急・相鉄で別の駅。どちらの運賃も出す。"""
        self.assertIn("水戸線", place_note("大和", "横浜"))
        companies = {fare.company for fare in company_fares("大和", "横浜")}
        self.assertLessEqual({"JR東日本", "相模鉄道"}, companies)
        for first, second in private_links.CONNECTIONS.items():
            if first[0] == "jr":
                self.assertNotIn(("大和", "大和"), second)


def company_name(company) -> str:
    return "JR東日本" if company is Jr else company.NETWORK.company


if __name__ == "__main__":
    unittest.main()
