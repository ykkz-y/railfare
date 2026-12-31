"""IC カードの運賃。"""

import unittest
from itertools import combinations

from railfare import metro, toei, tokyu, transfer
from railfare.ic import ic_fare, trip_fare
from railfare.waypoints import waypoint_fares


class Toei(unittest.TestCase):
    def test_fares(self):
        """東京都地下高速電車ICカード乗車券取扱規程 第6条・第6条の2。"""
        for origin, destination, adult, child in (
            ("新宿", "新宿三丁目", 178, 89),
            ("新宿", "神保町", 220, 110),
            ("目黒", "白金高輪", 178, 89),
            ("光が丘", "大門", 325, 162),
            ("西馬込", "西高島平", 430, 215),
        ):
            with self.subTest(f"{origin}〜{destination}"):
                fare = ic_fare(toei.station_fare(origin, destination))
                self.assertEqual((fare.yen, fare.child_yen), (adult, child))

    def test_never_more_than_a_ticket(self):
        for pair in combinations(sorted(toei.STATIONS), 2):
            if pair[1] in toei.linked(pair[0]):
                continue
            ticket = toei.station_fare(*pair)
            fare = ic_fare(ticket)
            self.assertTrue(ticket.yen - 10 < fare.yen <= ticket.yen, pair)
            self.assertTrue(ticket.child_yen - 10 < fare.child_yen <= ticket.child_yen, pair)


class Metro(unittest.TestCase):
    def test_fares(self):
        """営業のご案内(2026年3月14日版)の 2章・12章・23章の、IC カードの運賃。"""
        for origin, destination, adult, child in (
            ("銀座", "日本橋", 178, 89),
            ("浅草", "渋谷", 252, 126),
            ("綾瀬", "北千住", 155, 77),
            ("目黒", "白金高輪", 178, 89),
            ("北綾瀬", "北千住", 178, 89),
        ):
            with self.subTest(f"{origin}〜{destination}"):
                fare = ic_fare(metro.station_fare(origin, destination))
                self.assertEqual((fare.yen, fare.child_yen), (adult, child))

    def test_every_pair_matches_the_ticket(self):
        """営業のご案内 23章: きっぷと IC カードの運賃の対照表。"""
        table = {
            (180, 90): (178, 89),
            (210, 110): (209, 104),
            (260, 130): (252, 126),
            (300, 150): (293, 146),
            (330, 170): (324, 162),
            (160, 80): (155, 77),  # 綾瀬・北千住間(12章)
        }
        seen = set()
        for pair in combinations(sorted(metro.STATIONS), 2):
            if pair[1] in metro.linked(pair[0]):
                continue
            ticket = metro.station_fare(*pair)
            fare = ic_fare(ticket)
            key = ticket.yen, ticket.child_yen
            self.assertEqual((fare.yen, fare.child_yen), table[key], pair)
            seen.add(key)
        self.assertEqual(seen, set(table))


class MetroToei(unittest.TestCase):
    def test_sum_minus_discount(self):
        """会社ごとの額の合計から、大人は 70 円、小児は 35 円(推定)を引く。"""
        for origin, destination in (("渋谷", "光が丘"), ("光が丘", "渋谷"), ("西馬込", "北千住")):
            rides = [
                fare
                for fare in transfer.station_fares(origin, destination)
                if isinstance(fare, transfer.MetroToeiFare)
            ]
            self.assertTrue(rides)
            for ticket in rides:
                with self.subTest(f"{origin}〜{destination} {ticket.via}"):
                    first, second = (ic_fare(part) for part in ticket.parts)
                    fare = ic_fare(ticket)
                    self.assertEqual(fare.yen, first.yen + second.yen - 70)
                    self.assertEqual(fare.child_yen, first.child_yen + second.child_yen - 35)
                    self.assertTrue(ticket.yen - 20 < fare.yen <= ticket.yen)


class Waypoints(unittest.TestCase):
    def fare_by(self, companies, names, stops=()):
        return next(fare for fare in waypoint_fares(names, stops) if fare.company == companies)

    def test_passing(self):
        """通るだけの駅を指定しても、2駅の間の運賃と同じ。"""
        fare = ic_fare(self.fare_by("東京メトロ", ["浅草", "銀座", "渋谷"]))
        self.assertEqual((fare.yen, fare.child_yen), (252, 126))

    def test_getting_off(self):
        """降りる駅があれば、そこまでと、そこからの運賃を足す。"""
        fare = ic_fare(self.fare_by("東京メトロ", ["浅草", "銀座", "渋谷"], {1}))
        parts = [ic_fare(metro.station_fare(*pair)) for pair in (("浅草", "銀座"), ("銀座", "渋谷"))]
        self.assertEqual(fare.yen, sum(part.yen for part in parts))
        self.assertEqual(fare.child_yen, sum(part.child_yen for part in parts))

    def test_transfer(self):
        """きっぷはどこで乗り継いでも最も安い経路の額、IC カードは実際に乗る経路の額(第15条)。"""
        ticket = self.fare_by("東京メトロ・都営地下鉄", ["葛西", "大手町", "光が丘"])
        self.assertEqual((ticket.via, ticket.yen), ("中野坂上で乗り継ぎ", 470))
        fare = ic_fare(ticket)
        self.assertEqual((fare.yen, fare.child_yen), (293 + 272 - 70, 146 + 136 - 35))

    def test_no_discount_across_the_stop(self):
        """改札を出て降りる駅の前と後では、乗り継ぎの割引をしない。"""
        fare = ic_fare(self.fare_by("東京メトロ・都営地下鉄", ["葛西", "大手町", "光が丘"], {1}))
        self.assertEqual((fare.yen, fare.child_yen), (209 + 325, 104 + 162))

    def test_not_yet(self):
        """扱っていない会社を含む形と、同じ会社に2回乗る形。"""
        jr = self.fare_by("JR東日本", ["大宮", "上野", "横浜"])
        self.assertIsNone(ic_fare(jr))
        ride, other = metro.station_fare("浅草", "銀座"), toei.station_fare("日比谷", "三田")
        self.assertIsNone(trip_fare((ride, ride)))
        self.assertIsNone(trip_fare((ride, other, ride)))


class NotYet(unittest.TestCase):
    def test_other_companies(self):
        self.assertIsNone(ic_fare(tokyu.station_fare("渋谷", "横浜")))


if __name__ == "__main__":
    unittest.main()
