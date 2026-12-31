"""通る駅を指定した経路の運賃。"""

import random
import unittest
from itertools import pairwise

from railfare import metro, seibu, station_fare, toei
from railfare.blocks import Blocks
from railfare.companies import company_fares
from railfare.transfer import COMPANIES, PLACES, Jr, rides
from railfare.turnback import plans
from railfare.waypoints import (
    GATES,
    Outlook,
    as_point,
    between,
    distances_to,
    nearby,
    path,
    ride,
    search,
    serves,
    shortest_through,
    split_tickets,
    waypoint_fares,
)


def fares(*names):
    return [(f.yen, f.child_yen, f.company, f.via) for f in waypoint_fares(list(names))]


class Detour(unittest.TestCase):
    """1枚のきっぷで遠回りする経路。"""

    def test_jr(self):
        # 第157条第2項: 遠回りしても、新宿〜渋谷のきっぷで乗れる。
        found = waypoint_fares(["新宿", "八王子", "渋谷"])[0]
        direct = Jr.station_fare("新宿", "渋谷")
        self.assertEqual((found.yen, found.child_yen), (direct.yen, direct.child_yen))
        self.assertIn("八王子", path(found.route))
        self.assertIn("JR 第157条第2項", [step.article for step in found.steps])
        self.assertIn("八王子では改札の外に出られません", found.route_note)

    def test_same_as_fare_route(self):
        found = waypoint_fares(["川越", "大宮", "熊谷"])[0]
        self.assertEqual(found.yen, Jr.station_fare("川越", "熊谷").yen)
        self.assertNotIn("JR 第157条第2項", [step.article for step in found.steps])

    def test_visits_in_order_once(self):
        rng = random.Random(1)
        for company in (Jr, metro, toei, seibu):
            stations = sorted(company.STATIONS)
            for _ in range(60):
                points = tuple(rng.sample(stations, 3))
                if not all(rides(company, a, b) for a, b in pairwise((*points, points[0]))):
                    continue
                route = ride(company, points)
                if route is None:
                    continue
                passed = path(route)
                with self.subTest(points=points):
                    self.assertEqual(len(passed), len(set(passed)))
                    self.assertEqual([s for s in passed if s in points], list(points))

    def test_gates(self):
        """改札を出る乗り換えは、そこまでの運賃がきっぷより高いとできない(メトロ第83条、都営第56条の2)。"""
        rng = random.Random(2)
        checked = 0
        for company in (metro, toei):
            stations = sorted(company.STATIONS)
            for _ in range(300):
                a, middle, b = rng.sample(stations, 3)
                if not rides(company, a, b):
                    continue
                route = ride(company, (a, middle, b))
                if route is None or path(route) == path(company.station_fare(a, b).route):
                    continue
                for one, two in pairwise(route):
                    change = ((one.destination, one.line.name), (two.origin, two.line.name))
                    if change not in GATES[company]:
                        continue
                    checked += 1
                    for end, stop in ((a, one.destination), (two.origin, b)):
                        if rides(company, end, stop):
                            self.assertLessEqual(
                                company.station_fare(end, stop).yen, company.station_fare(a, b).yen
                            )
        self.assertGreater(checked, 10)

    def test_gate_names(self):
        for company, pairs in GATES.items():
            lines = {line.name: line.stations for line in company.LINES}
            used = {
                stop for pair in pairs if all(s in lines[line] for s, line in pair) for stop in pair
            }
            for (station, line), _ in pairs:
                self.assertIn(line, lines)
                self.assertTrue(any(s == station for s, _ in used), station)

    def test_every_way(self):
        """通れるかどうかと、いちばん短い長さが、全部の道を調べた結果と同じになる。"""
        rng = random.Random(3)
        for _ in range(1500):
            n = rng.randint(4, 8)
            pairs = {tuple(sorted(rng.sample(range(n), 2))) for _ in range(rng.randint(n - 1, n + 4))}
            km = {pair: rng.randint(1, 30) for pair in pairs}
            graph = {
                v: [(b if a == v else a, ((None, v, b if a == v else a),), km[a, b]) for a, b in pairs if v in (a, b)]
                for v in range(n)
            }
            a, middle, b = rng.sample(range(n), 3)
            closed = {v for v in range(n) if v not in (a, middle, b) and rng.random() < 0.15}

            def walk(at, seen, length):
                if at == b:
                    return [length] if middle in seen else []
                return [
                    total
                    for to, _, more in graph[at]
                    if to not in seen | closed
                    for total in walk(to, seen | {to}, length + more)
                ]

            lengths = walk(a, {a}, 0)
            ways = between(graph, a, middle, b, closed)
            self.assertEqual(ways is not None, bool(lengths))
            if ways:
                to_a, to_b = ways
                self.assertEqual((to_a[0], to_a[-1], to_b[0], to_b[-1]), (middle, a, middle, b))
                self.assertEqual(len({*to_a, *to_b}), len(to_a) + len(to_b) - 1)
                self.assertFalse(closed & {*to_a, *to_b})
                for one, two in [*pairwise(to_a), *pairwise(to_b)]:
                    self.assertIn(two, [to for to, _, _ in graph[one]])
            if not closed:
                blocks = Blocks(map(str, range(n)), lambda v: [str(to) for to, _, _ in graph[int(v)]])
                self.assertEqual(blocks.passes(str(a), str(middle), str(b)), bool(lengths))
            found = shortest_through(graph, a, middle, b, closed)
            if not lengths:
                self.assertIsNone(found)
                continue
            total, way = found
            self.assertEqual(total, min(lengths))
            stops = [way[0][0], *(two for _, two, _ in way)]
            self.assertEqual((stops[0], stops[-1], len(set(stops))), (a, b, len(stops)))
            self.assertIn(middle, stops)
            for one, two, chain in way:
                self.assertEqual((chain[0][1], chain[-1][2]), (one, two))

    def test_large_loop(self):
        """東北本線・水戸線・常磐線を回る、大きな輪の経路。"""
        for points in (("代々木", "土呂", "舞浜"), ("船橋", "南柏", "秋葉原"), ("東京", "小山", "高崎", "上野")):
            self.assertIsNotNone(ride(Jr, points), points)

    def test_unconnected_line(self):
        """西武の多摩川線は、ほかの線とつながっていない。"""
        self.assertEqual(waypoint_fares(["所沢", "是政", "池袋"])[0].yen > 0, True)


class Tickets(unittest.TestCase):
    def test_turning_back(self):
        """来た道を戻るときは、きっぷを分ける(同じ駅を2回通れない)。"""
        self.assertEqual(
            fares("お花茶屋", "柴又", "押上")[0],
            (370, 190, "京成電鉄", "柴又で折り返し"),
        )

    def test_transfer_at_waypoint(self):
        found = fares("新宿", "下北沢", "渋谷")
        self.assertEqual(found[0], (210, 110, "京王電鉄", "乗り継ぎなし"))
        self.assertEqual(found[1][2:], ("小田急電鉄・京王電鉄", "下北沢で乗り継ぎ"))

    def test_metro_and_toei(self):
        """東京メトロと都営は、どこで乗り継いでも、いちばん安い経路の額(連絡運輸規程 第4条第2項)。"""
        cheapest = min(f.yen for f in company_fares("渋谷", "光が丘") if f.company == "東京メトロと都営地下鉄")
        found = waypoint_fares(["渋谷", "大手町", "光が丘"])[0]
        self.assertEqual((found.company, found.yen), ("東京メトロ・都営地下鉄", cheapest))

    def test_same_as_company_fares(self):
        """いちばん安い経路の途中の駅を指定すれば、指定しないときと同じか、それより安い。"""
        for a, b, middle in (
            ("本厚木", "二俣川", "海老名"),
            ("検見川浜", "千石", "西船橋"),
            ("椎名町", "下落合", "高田馬場"),
            ("田町", "新馬場", "品川"),
            ("表参道", "三軒茶屋", "渋谷"),
        ):
            with self.subTest(a=a, b=b):
                self.assertEqual(fares(a, middle, b)[0][:2], self.first(a, b))

    @staticmethod
    def first(a, b):
        fare = company_fares(a, b)[0]
        return fare.yen, fare.child_yen

    def test_order_of_answers(self):
        found = waypoint_fares(["新宿", "大手町", "浅草"])
        self.assertEqual([f.yen for f in found], sorted(f.yen for f in found))

    def test_places_with_the_same_name(self):
        jr = waypoint_fares(["大和(水戸線)", "小山"])[0]
        self.assertEqual(jr.company, "JR東日本")
        odakyu = waypoint_fares(["大和(小田急・相鉄)", "海老名"])[0]
        self.assertEqual(odakyu.company, "相模鉄道")

    def test_errors(self):
        for names, message in (
            (["新宿", "大阪", "渋谷"], "大阪"),
            (["新宿", "新宿", "渋谷"], "同じ駅"),
            (["新宿", *(["渋谷", "池袋"] * 3), "上野"], "5 つまで"),
        ):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, message):
                waypoint_fares(names)


class GettingOff(unittest.TestCase):
    """途中で降りる駅の指定。"""

    def test_split_at_the_stop(self):
        fares = waypoint_fares(["新宿", "八王子", "渋谷"], [1])
        found = next(fare for fare in fares if not fare.walks)
        first, second = (
            next(fare for fare in waypoint_fares(pair) if not fare.walks)
            for pair in (["新宿", "八王子"], ["八王子", "渋谷"])
        )
        self.assertEqual(found.yen, first.yen + second.yen)
        self.assertEqual(found.child_yen, first.child_yen + second.child_yen)
        self.assertEqual(found.tickets, first.tickets + second.tickets)
        self.assertGreater(found.yen, waypoint_fares(["新宿", "八王子", "渋谷"])[0].yen)

    def test_round_trip(self):
        found = waypoint_fares(["渋谷", "浅草", "渋谷"], [1])[0]
        self.assertEqual((found.yen, found.child_yen, found.via), (520, 260, "浅草で降りる"))
        self.assertIn("2 枚", found.route_note)

    def test_no_discount_across_the_stop(self):
        """降りる駅をはさむ2社には、連絡きっぷの割引を使わない。"""
        through = waypoint_fares(["渋谷", "九段下", "神保町", "光が丘"])[0].yen
        off = waypoint_fares(["渋谷", "神保町", "光が丘"], [1])[0].yen
        parts = [waypoint_fares(pair)[0].yen for pair in (["渋谷", "神保町"], ["神保町", "光が丘"])]
        self.assertEqual(off, sum(parts))
        self.assertGreater(off, through)

    def test_pass_and_stop(self):
        found = waypoint_fares(["池袋", "上野", "押上", "横浜"], [2])[0]
        self.assertIn("押上で降りる", found.via)
        self.assertIn("上野では改札の外に出られません", found.route_note)
        self.assertNotIn("押上では", found.route_note)

    def test_walk_after_getting_off(self):
        """降りた駅から、名前の違う近くの駅まで歩いて乗れる。歩かない経路も残す。"""
        found = waypoint_fares(["新宿", "八王子", "渋谷"], [1])
        self.assertEqual([(f.yen, f.walks) for f in found], [(820, 2), (1020, 1), (1220, 0)])
        first = waypoint_fares(["新宿", "京王八王子"])[0]
        second = waypoint_fares(["京王八王子", "渋谷"])[0]
        self.assertEqual(found[0].yen, first.yen + second.yen)
        self.assertIn("京王八王子で降りて八王子まで歩いて往復", found[0].via)
        self.assertIn("京王八王子 → 八王子 → 京王八王子(運賃はかからない)", [step.text for step in found[0].steps])

    def test_walk_at_the_ends(self):
        """乗る駅と降りる駅も、近くの駅に代えて歩ける。歩かない経路も残す。"""
        there = waypoint_fares(["新宿", "八王子"])
        back = waypoint_fares(["八王子", "新宿"])
        self.assertEqual((there[0].yen, there[0].walks, there[-1].walks), (410, 1, 0))
        self.assertEqual(there[0].via, "京王八王子で降りて八王子まで歩く")
        self.assertEqual(back[0].via, "京王八王子まで歩いて乗る")
        self.assertEqual(there[0].ends, ("新宿", "八王子"))
        self.assertEqual([fare.yen for fare in there], [fare.yen for fare in back])

    def test_walk_only_when_cheaper(self):
        found = {fare.walks: fare.yen for fare in reversed(waypoint_fares(["三田", "東京"]))}
        self.assertLess(found[1], found[0])
        for fare in waypoint_fares(["京王八王子", "新宿"]):
            self.assertEqual(fare.walks, 0)

    def test_same_both_ways(self):
        """行きと帰りで、いちばん安い額が同じ。"""
        for names in (["新宿", "八王子", "横浜"], ["三田", "渋谷", "立川北"], ["浅草", "流山おおたかの森", "大宮"]):
            for stops in ((), (1,)):
                with self.subTest(names=names, stops=stops):
                    there, back = waypoint_fares(names, stops)[0], waypoint_fares(names[::-1], stops)[0]
                    self.assertEqual(there.yen, back.yen)

    def test_walk_to_the_next_waypoint(self):
        """歩いた先が次に通る駅なら、もう一度は通らない。"""
        found = {fare.walks: fare.yen for fare in waypoint_fares(["渋谷", "八王子", "京王八王子", "新宿"], [1])}
        self.assertEqual((found[2], found[1]), (820, 1020))

    def test_nearby(self):
        self.assertEqual(nearby(("八王子", None)), (("京王八王子", None),))
        self.assertEqual(nearby(as_point("小川町(八高線・東上線)")), ())
        self.assertIn(as_point("小川町(新宿線)"), nearby(("淡路町", None)))

    def test_counts(self):
        for names, stops in ((["新宿", "八王子", "渋谷"], [1]), (["池袋", "上野", "押上", "横浜"], [2])):
            for fare in waypoint_fares(names, stops):
                self.assertEqual(sum(fare.counts), len(fare.route))
                self.assertEqual(len(fare.stops), len(stops))

    def test_errors(self):
        for stops in ([0], [2], [5]):
            with self.assertRaisesRegex(ValueError, "途中で降りる駅"):
                waypoint_fares(["新宿", "八王子", "渋谷"], stops)


class TurningBack(unittest.TestCase):
    """分岐駅を通り過ぎて戻る特例(旅客営業規則 第160条の2・第160条の4)。"""

    def check(self, names, plain, article):
        """1枚のきっぷで乗れて、行き過ぎた分がかからない。"""
        for way in (names, names[::-1]):
            with self.subTest(way=way):
                fares = [f for f in waypoint_fares(way) if f.company == "JR東日本"]
                self.assertEqual((fares[0].tickets, fares[0].yen), (1, station_fare(*plain).yen))
                self.assertIn(f"JR {article}", [step.article for step in fares[0].steps])
                stops = [stop for section in fares[0].route for stop in section.path]
                self.assertIn(way[1], stops)
        return fares[0]

    def test_branch(self):
        for names, plain in (
            (["西日暮里", "上野", "三河島"], ("西日暮里", "三河島")),
            (["西日暮里", "東京", "松戸"], ("西日暮里", "松戸")),
            (["鶯谷", "上野", "尾久"], ("鶯谷", "尾久")),
            (["西大井", "大崎", "田町"], ("西大井", "田町")),
            (["鶴見", "横浜", "新川崎"], ("鶴見", "新川崎")),
            (["菊名", "横浜", "武蔵中原"], ("菊名", "武蔵中原")),
        ):
            fare = self.check(names, plain, "第160条の2")
            self.assertNotIn("通過する列車", fare.route_note)

    def test_passing_trains(self):
        for names, plain, junction in (
            (["品川", "横浜", "菊名"], ("品川", "菊名"), "東神奈川"),
            (["上野", "東京", "御茶ノ水"], ("上野", "御茶ノ水"), "神田"),
            (["渋谷", "新宿", "四ツ谷"], ("渋谷", "四ツ谷"), "代々木"),
            (["本庄", "高崎", "群馬藤岡"], ("本庄", "群馬藤岡"), "倉賀野"),
        ):
            fare = self.check(names, plain, "第160条の4")
            self.assertIn(f"{junction}を通過する列車", fare.route_note)

    def test_not_covered(self):
        """特例の区間の外まで行ったときと、改札を出て降りたときは使えない。"""
        for names, stops in (
            (["西日暮里", "新橋", "三河島"], ()),
            (["品川", "桜木町", "菊名"], ()),
            (["品川", "横浜", "菊名"], (1,)),
            (["西日暮里", "上野", "赤羽"], ()),
        ):
            with self.subTest(names=names):
                for fare in waypoint_fares(names, stops):
                    self.assertFalse([s for s in fare.steps if "第160条" in s.article])

    def test_plans(self):
        self.assertEqual(plans(("品川", "菊名")), ())
        # 東神奈川に止まるなら、「通過する列車に乗るとき」ではない。
        found = plans(("品川", "東神奈川", "横浜", "菊名"))
        self.assertFalse([plan for plan in found if plan.turn.passing])

    def test_sections(self):
        """同じ路線で折り返すときも、行きと帰りが別の区間になる。"""
        fare = waypoint_fares(["品川", "横浜", "菊名"])[0]
        self.assertEqual(
            [(s.origin, s.destination) for s in fare.route],
            [("品川", "横浜"), ("横浜", "東神奈川"), ("東神奈川", "菊名")],
        )


class Order(unittest.TestCase):
    def test_outlook(self):
        """残りの額の見積もりが、実際にかかる額より高くならない。"""
        rng = random.Random(8)
        stations = sorted(set().union(*(company.STATIONS for company in COMPANIES)) - {name for name, _ in PLACES.values()})
        for _ in range(25):
            points = [as_point(name) for name in rng.sample(stations, 4)]
            outlook = Outlook(points)
            for rides_ in search(points):
                total = split_tickets(tuple(r.leg for r in rides_))[0]
                reached = changes = 0
                for i, r in enumerate(rides_[:-1]):
                    if r.points[0] == points[reached + 1][0]:
                        reached, changes = reached + 1, 0
                    middle = len(r.points) - 2
                    reached += middle
                    company, origin, stop = r.leg
                    hit = stop == points[reached + 1][0] and serves(company, points[reached + 1])
                    reached += hit
                    changes = 0 if hit or middle else changes
                    paid = split_tickets(tuple(x.leg for x in rides_[: i + 1]))[0]
                    guess = outlook(company, stop, reached, changes) - outlook.extra_discount(company, origin, stop)
                    self.assertLessEqual(paid + guess, total)
                    if rides_[i + 1].leg[0] is not company:
                        changes += 1

    def test_cheapest_with_many_waypoints(self):
        """見込みのある順に調べることで見つかる、安い経路。"""
        fare = waypoint_fares(["青砥", "大泉学園", "金町", "川口", "恵比寿", "足利"])[0]
        self.assertLessEqual(fare.yen, 3060)


if __name__ == "__main__":
    unittest.main()
