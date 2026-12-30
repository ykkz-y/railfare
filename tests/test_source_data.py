"""CSV から読み込んだ営業キロを、別の公的な資料と照合する。"""

import unittest
from itertools import pairwise

from railfare import lines

# 埼玉県「県内鉄道線の営業キロ」の「駅間」欄。駅名の間の数字が駅間の営業キロ。
SAITAMA = {
    "川越線": "大宮 3.7 日進 2.6 西大宮 1.4 指扇 4.7 南古谷 3.7 川越 2.6 西川越 2.2 的場 2.9 笠幡"
    " 3.2 武蔵高萩 3.6 高麗川",
    "高崎線": "大宮 4.0 宮原 4.2 上尾 1.7 北上尾 1.9 桶川 4.6 北本 3.6 鴻巣 4.3 北鴻巣 3.0 吹上"
    " 2.3 行田 4.8 熊谷 6.6 籠原 4.8 深谷 4.3 岡部 5.6 本庄 4.0 神保原",
    "八高線": "金子 5.1 東飯能 5.5 高麗川 5.8 毛呂 2.7 越生 5.2 明覚 8.0 小川町 3.5 竹沢 4.0 折原"
    " 3.6 寄居 4.5 用土 2.7 松久 4.8 児玉 4.1 丹荘",
    "京浜東北線": "南浦和 1.7 浦和 1.8 北浦和 1.6 与野 1.1 さいたま新都心 1.6 大宮",
    "埼京線": "武蔵浦和 1.2 中浦和 1.7 南与野 1.6 与野本町 1.1 北与野 1.8 大宮",
    "武蔵野線": "武蔵浦和 1.9 南浦和",
}


class SourceData(unittest.TestCase):
    def test_all_lines_are_checked(self):
        self.assertEqual(set(SAITAMA), {line.name for line in lines.LINES})

    def test_matches_saitama_prefecture(self):
        for line in lines.LINES:
            with self.subTest(line=line.name):
                items = list(line.stations.items())
                actual = [items[0][0]]
                for (_, a), (station, b) in pairwise(items):
                    actual += [str(b - a), station]
                expected = SAITAMA[line.name].split()
                self.assertEqual(actual[: len(expected)], expected)

    def test_total_length_matches_transport_bureau(self):
        """関東運輸局の鉄道一覧。八高線の 92.0 km は八王子から。"""
        self.assertEqual(str(lines.KAWAGOE.stations["高麗川"]), "30.6")
        self.assertEqual(str(lines.TAKASAKI.stations["高崎"]), "74.7")
        self.assertEqual(str(lines.HACHIKO.stations["倉賀野"]), "92.0")

    def test_only_hachiko_is_local(self):
        """別表第1号に載っている地方交通線は八高線だけ。"""
        self.assertEqual([line.name for line in lines.LINES if line.is_local], ["八高線"])


if __name__ == "__main__":
    unittest.main()
