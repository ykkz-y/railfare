import unittest

from railfare import faremap, transfer
from railfare.companies import company_fares, place
from railfare.waypoints import waypoint_fares


def walks_at_ends(fare) -> bool:
    start, goal = getattr(fare, "ends", ("", ""))
    return start not in ("", fare.route[0].origin) or goal not in ("", fare.route[-1].destination)


class MaxDiscountTest(unittest.TestCase):
    """faremap は、割引が MAX_DISCOUNT を超えないことを使って候補を省く。"""

    def test_table_discounts(self):
        for _, table in transfer.DISCOUNT_TABLES.values():
            for row in table:
                self.assertLessEqual(row[3], faremap.MAX_DISCOUNT)

    def test_ayase_special_fare(self):
        regular = transfer.metro.station_fare("西日暮里", "綾瀬").yen
        self.assertLessEqual(regular - transfer.AYASE_NISHI_NIPPORI_FARE, faremap.MAX_DISCOUNT)


class SameAsCompanyFaresTest(unittest.TestCase):
    # 乗り継ぎ、割引、特例、歩いて乗り換える駅が関わる組を混ぜる。
    DESTINATIONS = (
        "東京", "熊谷", "落合", "石神井公園", "千石", "練馬", "向河原", "北綾瀬", "綾瀬",
        "亀有", "三軒茶屋", "光が丘", "新馬場", "湘南台", "春日部", "京成成田", "明治神宮前",
    )

    def test_same_cheapest_fare(self):
        for origin in ("新宿", "三鷹", "検見川浜", "天王台", "西日暮里"):
            destinations = [name for name in self.DESTINATIONS if name != origin]
            found = dict(faremap.cheapest_from(origin, destinations))
            for destination in destinations:
                with self.subTest(origin=origin, destination=destination):
                    fares = company_fares(origin, destination)
                    self.assertEqual(found.get(destination), min((f.yen for f in fares), default=None))

    def test_same_name_in_different_places(self):
        found = dict(faremap.cheapest_from("新宿", list(transfer.PLACES)))
        for name, (station, _) in transfer.PLACES.items():
            with self.subTest(name=name):
                # 運賃マップは、乗る駅や降りる駅を近くの駅に代えて歩く経路を含まない。
                fares = [
                    f
                    for f in waypoint_fares(["新宿", name])
                    if not walks_at_ends(f) and place(f, 1) in (name, None)
                ]
                self.assertEqual(found.get(name), min(f.yen for f in fares))


    def test_linked_stations_have_no_fare(self):
        for a, b in (("有楽町", "日比谷"), ("馬喰横山", "東日本橋")):
            for origin, destination in ((a, b), (b, a)):
                with self.subTest(origin=origin, destination=destination):
                    with self.assertRaises(ValueError):
                        company_fares(origin, destination)
                    self.assertEqual(dict(faremap.cheapest_from(origin, [destination])), {})

    def test_between_places_with_the_same_name(self):
        for origin, (station, _) in transfer.PLACES.items():
            others = [name for name, (same, _) in transfer.PLACES.items() if same == station and name != origin]
            found = dict(faremap.cheapest_from(origin, [origin, *others]))
            self.assertNotIn(origin, found)
            for name in others:
                with self.subTest(origin=origin, destination=name):
                    fares = [f for f in waypoint_fares([origin, name]) if not walks_at_ends(f)]
                    self.assertEqual(found.get(name), min(f.yen for f in fares))


class BothWaysTest(unittest.TestCase):
    """faremap は、どちら向きに乗っても同じ額であることを使って、片方だけ計算する。"""

    def test_same_fare_both_ways(self):
        for company in transfer.COMPANIES:
            stations = sorted(company.STATIONS)
            for a in stations[::9]:
                for b in stations[::5]:
                    if a != b and transfer.rides(company, a, b):
                        there, back = company.station_fare(a, b), company.station_fare(b, a)
                        self.assertEqual(there.yen, back.yen, (transfer.LABELS[company], a, b))


class StationNamesTest(unittest.TestCase):
    def test_same_name_is_split(self):
        names = faremap.station_names()
        self.assertIn("入谷(相模線)", names)
        self.assertNotIn("入谷", names)

    def test_unknown_station(self):
        with self.assertRaises(ValueError):
            list(faremap.cheapest_from("大阪"))


if __name__ == "__main__":
    unittest.main()
