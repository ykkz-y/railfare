"""画面から呼ばれる部分。"""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from railfare import station_fare
from railfare.lines import LINES
from railfare.transfer import COMPANIES
from railfare.web import Handler


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, **query):
        port = self.server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}{path}?{urlencode(query)}") as response:
            return response.read().decode()

    def test_page(self):
        self.assertIn("非公式・学習目的", self.get("/"))

    def test_stations(self):
        data = json.loads(self.get("/api/stations"))
        stations = {s["name"]: s["kana"] for s in data}
        self.assertEqual(len(data), len(stations))
        self.assertEqual(
            set(stations),
            {name for line in LINES for name in line.stations}.union(
                *(company.STATIONS for company in COMPANIES[1:])
            ),
        )
        companies = {s["name"]: s["companies"] for s in data}
        self.assertEqual(companies["新宿"], ["JR", "東京メトロ", "都営", "小田急", "京王"])
        self.assertEqual(companies["銀座"], ["東京メトロ"])
        self.assertEqual(companies["渋谷"], ["JR", "東京メトロ", "東急", "京王"])
        self.assertEqual(stations["宇都宮"], "うつのみや")
        self.assertTrue(all(stations.values()))

    def test_fares(self):
        fares = json.loads(self.get("/api/fares", **{"from": "上野", "to": "宇都宮"}))["fares"]
        self.assertEqual((fares[0]["company"], fares[0]["adult"]), ("JR東日本・東京メトロ・東武鉄道", 1820))
        self.assertIn(("JR東日本と東京メトロ", 2050), [(f["company"], f["adult"]) for f in fares])
        fare = next(f for f in fares if f["company"] == "JR東日本")
        self.assertEqual((fare["adult"], fare["child"], fare["student"]), (2090, 1040, 1670))
        self.assertEqual(fare["sections"][0]["origin"], "上野")
        self.assertEqual(len(fare["steps"]), len(station_fare("上野", "宇都宮").steps))

    def test_two_companies(self):
        data = json.loads(self.get("/api/fares", **{"from": "入谷", "to": "上野"}))
        self.assertIn("別の駅", data["note"])
        self.assertEqual(
            [(f["company"], f["adult"], f["child"]) for f in data["fares"]][:2],
            [("東京メトロ", 180, 90), ("JR東日本", 1410, 700)],
        )

    def test_via(self):
        query = [("from", "新宿"), ("via", "八王子"), ("to", "渋谷")]
        port = self.server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}/api/fares?{urlencode(query)}") as response:
            fare = json.loads(response.read())["fares"][0]
        self.assertEqual(fare["company"], "JR東日本")
        self.assertIn("八王子", [stop for s in fare["sections"] for stop in s["stops"]])

    def test_stop_and_via_keep_the_order(self):
        query = [("from", "新宿"), ("stop", "八王子"), ("via", "町田"), ("to", "横浜")]
        port = self.server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}/api/fares?{urlencode(query)}") as response:
            fare = json.loads(response.read())["fares"][0]
        self.assertIn("八王子まで歩く", fare["via"])
        self.assertEqual(fare["walks"][0]["names"], ["京王八王子", "八王子"])
        stops = [stop for s in fare["sections"] for stop in s["stops"]]
        self.assertLess(stops.index("京王八王子"), stops.index("町田"))

    def test_walks(self):
        """最初と最後に歩く所と、1つの会社の中で歩いて乗り換える所。"""
        for pair, leg, section, names in (
            (("新宿", "八王子"), 1, 1, ["京王八王子", "八王子"]),
            (("三田", "東京"), 0, 0, ["三田", "田町"]),
            (("日比谷", "豊洲"), None, 1, ["銀座", "銀座一丁目"]),
        ):
            with self.subTest(pair=pair):
                fare = json.loads(self.get("/api/fares", **{"from": pair[0], "to": pair[1]}))["fares"][0]
                self.assertEqual(
                    fare["walks"], [{"leg": leg, "section": section, "names": names, "places": names}]
                )

    def test_legs(self):
        query = {"from": "武蔵小杉", "stop": "川崎", "to": "品川"}
        fare = json.loads(self.get("/api/fares", **query))["fares"][0]
        self.assertEqual(
            [(x["company"], x["origin"], x["destination"], x["stop"]) for x in fare["legs"]],
            [("JR東日本", "武蔵小杉", "川崎", True), ("京急電鉄", "京急川崎", "品川", False)],
        )
        fares = json.loads(self.get("/api/fares", **{"from": "検見川浜", "to": "千石"}))["fares"]
        self.assertEqual([x["company"] for x in fares[0]["legs"]], ["JR東日本", "東京メトロ", "都営地下鉄"])

    def test_map(self):
        stations = json.loads(self.get("/api/map"))["stations"]
        fares = json.loads(self.get("/api/fares", **{"from": "大和", "to": "小山"}))["fares"]
        stops = {stop for fare in fares for s in fare["sections"] for stop in s["stops"]}
        self.assertIn("大和(水戸線)", stops)
        self.assertLessEqual(stops, set(stations))

    def test_faremap(self):
        fares = json.loads(self.get("/api/faremap", **{"from": "上野"}))["fares"]
        self.assertEqual(fares["宇都宮"], 1820)
        self.assertNotIn("上野", fares)
        self.assertLessEqual(set(fares), set(json.loads(self.get("/api/map"))["stations"]))
        for query in ({"from": "大阪"}, {}):
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                self.get("/api/faremap", **query)
            self.assertEqual(caught.exception.code, 400)
            caught.exception.close()

    def test_unknown_station(self):
        with self.assertRaises(HTTPError) as caught:
            self.get("/api/fares", **{"from": "上野", "to": "大阪"})
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("大阪", json.loads(caught.exception.read())["error"])
        caught.exception.close()


if __name__ == "__main__":
    unittest.main()
