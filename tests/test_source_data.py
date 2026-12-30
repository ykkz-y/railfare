"""CSV から読み込んだ営業キロを、別の公的な資料と照合する。"""

import unittest
from itertools import pairwise

from railfare.fare import converted_km
from railfare.lines import LINES
from railfare.routes import LINE

# 埼玉県「県内鉄道線の営業キロ」の「駅間」欄。駅名の間の数字が駅間の営業キロ。
SAITAMA = {
    "川越線": "大宮 3.7 日進 2.6 西大宮 1.4 指扇 4.7 南古谷 3.7 川越 2.6 西川越 2.2 的場 2.9 笠幡"
    " 3.2 武蔵高萩 3.6 高麗川",
    "高崎線": "大宮 4.0 宮原 4.2 上尾 1.7 北上尾 1.9 桶川 4.6 北本 3.6 鴻巣 4.3 北鴻巣 3.0 吹上"
    " 2.3 行田 4.8 熊谷 6.6 籠原 4.8 深谷 4.3 岡部 5.6 本庄 4.0 神保原",
    "八高線": "金子 5.1 東飯能 5.5 高麗川 5.8 毛呂 2.7 越生 5.2 明覚 8.0 小川町 3.5 竹沢 4.0 折原"
    " 3.6 寄居 4.5 用土 2.7 松久 4.8 児玉 4.1 丹荘",
    "東北本線": "川口 2.0 西川口 1.9 蕨 2.8 南浦和 1.7 浦和 1.8 北浦和 1.6 与野 1.1 さいたま新都心"
    " 1.6 大宮 3.0 土呂 2.1 東大宮 3.8 蓮田 4.3 白岡 2.4 新白岡 3.0 久喜 2.7 東鷲宮 5.6 栗橋",
    "東北本線(戸田公園経由)": "戸田公園 1.3 戸田 1.4 北戸田 2.4 武蔵浦和 1.2 中浦和 1.7 南与野"
    " 1.6 与野本町 1.1 北与野 1.8 大宮",
    "武蔵野線": "東所沢 4.0 新座 3.1 北朝霞 5.0 西浦和 2.0 武蔵浦和 1.9 南浦和 3.7 東浦和"
    " 3.8 東川口 4.3 南越谷 2.8 越谷レイクタウン 1.9 吉川 1.6 吉川美南 1.5 新三郷 2.1 三郷",
}

# 関東運輸局の鉄道一覧にある、路線全体の営業キロ(扱う区間と同じもの)。
TRANSPORT_BUREAU = {
    "川越線": "30.6",
    "高崎線": "74.7",
    "八高線": "92.0",
    "山手線": "20.6",
    "赤羽線": "5.5",
    "横浜線": "42.6",
    "横須賀線": "23.9",
    "水戸線": "50.2",
    "両毛線": "84.4",
    "根岸線": "22.1",
    "東北本線(尾久経由)": "7.6",
    "東海道本線(西大井経由)": "17.8",
}


class SourceData(unittest.TestCase):
    def test_matches_saitama_prefecture(self):
        for name, text in SAITAMA.items():
            with self.subTest(line=name):
                expected = text.split()
                items = list(LINE[name].stations.items())
                items = items[[station for station, _ in items].index(expected[0]) :]
                actual = [expected[0]]
                for (_, a), (station, b) in pairwise(items):
                    actual += [str(b - a), station]
                self.assertEqual(actual[: len(expected)], expected)

    def test_total_length_matches_transport_bureau(self):
        for name, km in TRANSPORT_BUREAU.items():
            with self.subTest(line=name):
                stations = list(LINE[name].stations.values())
                self.assertEqual(str(stations[-1] - stations[0]), km)

    def test_converted_km_follows_article_14_2(self):
        """賃率換算キロは、起点からの営業キロを第14条の2の方法で換算した値と一致する。"""
        line = LINE["八高線"]
        for station, km in line.stations.items():
            with self.subTest(station=station):
                self.assertEqual(line.converted[station], converted_km(km))

    def test_only_hachiko_is_local(self):
        """別表第1号に載っている地方交通線は八高線だけ。"""
        self.assertEqual([line.name for line in LINES if line.is_local], ["八高線"])


if __name__ == "__main__":
    unittest.main()
