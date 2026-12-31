"""つくばエクスプレスや横浜市営地下鉄など、small.py の会社の運賃と乗り継ぎ。

金額と距離は、各社の公式の運賃表・旅客営業規則から写した値。
"""

import unittest
from decimal import Decimal

from railfare import small
from railfare.companies import company_fares, place_note
from railfare.small import minatomirai, monorail, rinkai, saitama, tama, toyo, tx, yokohama, yurikamome


def names(company, line=0):
    return list(company.LINES[line].stations)


class Lengths(unittest.TestCase):
    def test_lengths(self):
        """路線の長さの合計と、駅の数。"""
        for company, km, count in (
            (tx, "58.3", 20),
            (yokohama, "53.4", 40),
            (minatomirai, "4.1", 6),
            (saitama, "14.6", 8),
            (toyo, "16.2", 9),
            (tama, "16.0", 19),
            (yurikamome, "14.7", 16),
            (rinkai, "12.2", 8),
            (monorail, "17.8", 11),
        ):
            with self.subTest(company=company.NETWORK.company):
                self.assertEqual(sum(max(line.stations.values()) for line in company.LINES), Decimal(km))
                self.assertEqual(len(company.STATIONS), count)


class Fares(unittest.TestCase):
    def check(self, company, rows):
        """rows は、運賃表の右上半分。1行目は、最初の駅から次の駅、その次の駅…までの運賃。"""
        stations = names(company)
        self.assertEqual(len(rows), len(stations) - 1)
        for i, row in enumerate(rows):
            fares = [int(yen) for yen in row.split()]
            self.assertEqual(len(fares), len(stations) - 1 - i)
            for station, yen in zip(stations[i + 1 :], fares):
                with self.subTest(origin=stations[i], destination=station):
                    self.assertEqual(company.station_fare(stations[i], station).yen, yen)
                    self.assertEqual(company.station_fare(station, stations[i]).yen, yen)

    def test_saitama(self):
        self.check(
            saitama,
            (
                "210 270 310 350 400 440 480",
                "210 270 310 350 400 440",
                "210 270 310 350 400",
                "210 270 310 350",
                "210 270 350",
                "210 270",
                "210",
            ),
        )

    def test_toyo(self):
        self.check(
            toyo,
            (
                "210 370 440 520 520 580 640 640",
                "300 370 440 440 580 580 640",
                "210 300 300 440 520 520",
                "210 210 370 440 440",
                "210 300 370 370",
                "210 300 370",
                "210 210",
                "210",
            ),
        )

    def test_monorail(self):
        """区の境目は 1.5 km や 4.5 km で、1 km 未満を切り上げない(第36条第2項・別表第1号)。"""
        self.check(
            monorail,
            (
                "230 320 390 390 460 460 520 520 520 520",
                "230 320 320 390 390 390 460 460 520",
                "230 230 320 320 320 390 390 460",
                "180 230 230 320 320 390 390",
                "230 230 230 320 320 390",
                "180 230 230 320 320",
                "180 230 230 320",
                "230 230 230",
                "180 230",
                "180",
            ),
        )

    def test_rinkai(self):
        for destination, km, yen, child in (
            ("東雲", "2.2", 210, 110),
            ("国際展示場", "3.5", 280, 140),
            ("天王洲アイル", "7.8", 340, 170),
            ("大井町", "10.5", 400, 200),
            ("大崎", "12.2", 400, 200),
        ):
            fare = rinkai.station_fare("新木場", destination)
            with self.subTest(destination=destination):
                self.assertEqual((fare.operating_km, fare.yen, fare.child_yen), (Decimal(km), yen, child))

    def test_yokohama(self):
        """普通旅客運賃表の、あざみ野の列と日吉の行。"""
        stations = [*names(yokohama), "中山", "川和町", "都筑ふれあいの丘", "北山田", "東山田", "高田", "日吉本町", "日吉"]
        for origin, expected in (
            (
                "あざみ野",
                "210 250 250 250 280 280 280 310 310 340 340 340 340 370 370 370 370 370 400 400 400 430"
                " 430 430 470 470 470 500 500 500 530 280 280 250 250 250 280 280 280",
            ),
            (
                "日吉",
                "280 280 280 280 280 310 310 340 340 340 370 370 370 370 400 400 400 400 400 430 430 430"
                " 470 470 470 500 500 500 530 530 530 560 310 310 280 250 250 210 210",
            ),
        ):
            others = [station for station in stations if station != origin]
            found = [yokohama.station_fare(origin, station).yen for station in others]
            self.assertEqual(found, [int(yen) for yen in expected.split()])

    def test_tama(self):
        for origin, destination, yen, child in (
            ("立川南", "立川北", 110, 60),  # 隣の駅までの割引
            ("柴崎体育館", "立川北", 110, 60),
            ("立川南", "高松", 110, 60),
            ("立川北", "立飛", 220, 110),
            ("立川北", "高幡不動", 270, 140),  # 特定運賃
            ("立川南", "桜街道", 270, 140),
            ("立川南", "砂川七番", 220, 110),
            ("立川南", "高幡不動", 270, 140),
            ("立川北", "上北台", 320, 160),
            ("多摩センター", "上北台", 410, 210),
        ):
            fare = tama.station_fare(origin, destination)
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual((fare.yen, fare.child_yen), (yen, child))

    def test_short_lines(self):
        for company, destination, yen, child in (
            (minatomirai, "馬車道", 200, 100),
            (minatomirai, "日本大通り", 230, 120),
            (yurikamome, "竹芝", 190, 100),
            (yurikamome, "日の出", 260, 130),
            (yurikamome, "お台場海浜公園", 330, 170),
            (yurikamome, "豊洲", 390, 200),
        ):
            fare = company.station_fare(names(company)[0], destination)
            with self.subTest(destination=destination):
                self.assertEqual((fare.yen, fare.child_yen), (yen, child))

    def test_tx(self):
        for origin, destination, yen, child in (
            ("秋葉原", "新御徒町", 180, 90),
            ("秋葉原", "つくば", 1280, 640),
            ("北千住", "守谷", 800, 400),
            ("浅草", "六町", 320, 160),
            ("研究学園", "つくば", 180, 90),
        ):
            fare = tx.station_fare(origin, destination)
            with self.subTest(origin=origin, destination=destination):
                self.assertEqual((fare.yen, fare.child_yen), (yen, child))
        self.assertEqual(len(tx.pairs), 20 * 19 // 2)

    def test_tx_table_fits_the_distances(self):
        """運賃表の額が、旅客営業規則 別表第1号の距離の区分と、地図から測った距離に合う。"""
        bands = (
            *((3, 180), (5, 230), (7, 280), (9, 320), (11, 370), (13, 420), (15, 460), (18, 520), (21, 580)),
            *((24, 630), (27, 690), (30, 750), (33, 800), (36, 860), (39, 920), (42, 970), (45, 1020)),
            *((48, 1070), (51, 1130), (54, 1180), (57, 1230), (59, 1280)),
        )
        lowest = {yen: longest for (longest, _), (_, yen) in zip(((0, 0), *bands), bands)}
        highest = {yen: longest for longest, yen in bands}
        for pair, yen in tx.pairs.items():
            km = float(tx.station_fare(*pair).operating_km)
            with self.subTest(pair=sorted(pair)):
                self.assertGreater(km, lowest[yen] - 0.25)
                self.assertLess(km, highest[yen] + 0.25)


class Links(unittest.TestCase):
    def find(self, origin, destination, company):
        return next(f for f in company_fares(origin, destination) if f.company == company)

    def test_discounts(self):
        """大人と小児の、合計の割引額。"""
        for company, origin, destination, adult, child in (
            ("東京メトロと埼玉高速鉄道", "志茂", "川口元郷", 30, 20),
            ("東京メトロと東葉高速鉄道", "妙典", "東海神", 20, 10),
            ("東急電鉄とみなとみらい線", "白楽", "馬車道", 20, 10),
            ("京急電鉄とみなとみらい線", "戸部", "新高島", 20, 10),
            ("相模鉄道とみなとみらい線", "平沼橋", "みなとみらい", 20, 10),
        ):
            for pair in ((origin, destination), (destination, origin)):
                with self.subTest(pair=pair):
                    fare = self.find(*pair, company)
                    text = next(step.text for step in fare.steps if "乗継割引" in step.text)
                    self.assertIn(f"大人 {adult} 円引き", text)
                    self.assertIn(f"小児 {child} 円引き", text)

    def test_different_places(self):
        """つくばエクスプレスの浅草と、横浜市営の弘明寺は、ほかの会社の同じ名前の駅と離れている。"""
        self.assertIn("つくばエクスプレス", place_note("浅草", "渋谷"))
        self.assertIn("横浜市営地下鉄", place_note("横浜", "弘明寺"))
        for company, stations in ((small.tx, "浅草"), (small.yokohama, "弘明寺")):
            self.assertIn(stations, company.STATIONS)

    def test_yurikamome_and_rinkai(self):
        fare = self.find("台場", "大崎", "ゆりかもめとりんかい線")
        self.assertIn("有明(国際展示場)", fare.via)


if __name__ == "__main__":
    unittest.main()
