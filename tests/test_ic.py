"""IC カードの運賃。"""

import unittest
from itertools import combinations

from railfare import metro, toei, tokyu, transfer
from railfare.ic import ic_fare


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


class NotYet(unittest.TestCase):
    def test_other_companies(self):
        self.assertIsNone(ic_fare(tokyu.station_fare("渋谷", "横浜")))


if __name__ == "__main__":
    unittest.main()
