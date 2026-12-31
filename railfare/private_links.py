"""小田急・京王・西武・京成・相鉄・東武と small.py の会社と、ほかの会社との、乗り継げる駅と乗継割引。

会社は記号で書く(jr, metro, toei, tokyu, keikyu, odakyu, keio, seibu, keisei, sotetsu, tobu と、
small.py の tx, yokohama, minatomirai, saitama, toyo, tama, yurikamome, rinkai, monorail)。
乗り継げる駅は、各社の規則の割引表、東京都地下高速電車連絡運輸規程、旅客連絡運輸規則別表、
京王・西武・京成の公式路線図、西武・相鉄・東武・京急と
small.py の会社の公式の駅案内で、乗り換えられると書かれている駅。
"""


def stations(names: str) -> set[str]:
    return set(names.split())


def same(names: str) -> tuple[tuple[str, str], ...]:
    """両社で名前が同じ接続駅。"""
    return tuple((name, name) for name in names.split())


# (会社1, 会社2) → 乗り継げる駅の組
CONNECTIONS = {
    # 小田原でも乗り継げるが、JRの駅のデータにまだない。
    ("jr", "odakyu"): same("新宿 登戸 厚木 海老名 町田 藤沢"),
    ("metro", "odakyu"): same("新宿 代々木上原"),
    ("toei", "odakyu"): (("新宿", "新宿"), ("新宿西口", "新宿")),
    ("tokyu", "odakyu"): same("中央林間"),
    ("jr", "keio"): (
        *same("新宿 渋谷 吉祥寺 分倍河原 高尾 橋本"),
        ("八王子", "京王八王子"),
        ("稲田堤", "京王稲田堤"),
    ),
    ("metro", "keio"): same("新宿 渋谷"),
    ("toei", "keio"): (("新宿", "新宿"), ("新宿西口", "新宿")),
    ("tokyu", "keio"): same("渋谷 下高井戸"),
    ("odakyu", "keio"): (
        *same("新宿 下北沢"),
        ("小田急永山", "京王永山"),
        ("小田急多摩センター", "京王多摩センター"),
    ),
    ("jr", "seibu"): (
        *same("池袋 高田馬場 国分寺 武蔵境 拝島 東飯能"),
        ("新宿", "西武新宿"),
        ("新秋津", "秋津"),
        ("川越", "本川越"),
    ),
    ("metro", "seibu"): (*same("池袋 高田馬場 小竹向原"), ("新宿", "西武新宿")),
    ("toei", "seibu"): (*same("練馬 中井"), ("新宿西口", "西武新宿")),
    ("jr", "keisei"): (
        *same("日暮里 松戸"),
        ("上野", "京成上野"),
        ("本八幡", "京成八幡"),
        ("船橋", "京成船橋"),
        ("津田沼", "新津田沼"),
        ("幕張本郷", "京成幕張本郷"),
        ("千葉", "京成千葉"),
        ("金町", "京成金町"),
        ("新八柱", "八柱"),
    ),
    ("metro", "keisei"): (*same("町屋 押上"), ("上野", "京成上野")),
    ("toei", "keisei"): (("押上", "押上"), ("本八幡", "京成八幡")),
    ("jr", "sotetsu"): same("横浜 海老名 新横浜"),
    ("tokyu", "sotetsu"): same("横浜 新横浜"),
    ("keikyu", "sotetsu"): same("横浜"),
    ("odakyu", "sotetsu"): same("海老名 大和 湘南台"),
    ("jr", "tobu"): (
        *same(
            "北千住 亀戸 久喜 栗橋 栃木 佐野 伊勢崎 大宮 柏 船橋"
            " 池袋 川越 越生 小川町 寄居"
        ),
        ("南越谷", "新越谷"),
        ("北朝霞", "朝霞台"),
    ),
    ("metro", "tobu"): (
        *same("浅草 押上 北千住 池袋 和光市"),
        ("押上", "とうきょうスカイツリー"),
    ),
    ("toei", "tobu"): (*same("浅草 押上"), ("押上", "とうきょうスカイツリー")),
    ("seibu", "tobu"): same("池袋"),
    ("keisei", "tobu"): (
        *same("押上 新鎌ケ谷"),
        ("押上", "とうきょうスカイツリー"),
        ("京成曳舟", "曳舟"),
        ("京成関屋", "牛田"),
        ("京成船橋", "船橋"),
    ),
    # つくばエクスプレスの浅草は、ほかの会社の浅草と離れている。
    ("jr", "tx"): same("秋葉原 南千住 北千住 南流山"),
    ("metro", "tx"): same("秋葉原 南千住 北千住"),
    ("toei", "tx"): (("新御徒町", "新御徒町"), ("岩本町", "秋葉原")),
    ("tobu", "tx"): same("北千住 流山おおたかの森"),
    ("jr", "yokohama"): same("新横浜 横浜 桜木町 関内 戸塚 中山"),
    ("tokyu", "yokohama"): same("あざみ野 新横浜 横浜 日吉"),
    ("keikyu", "yokohama"): same("横浜 上大岡"),
    ("odakyu", "yokohama"): same("湘南台"),
    ("sotetsu", "yokohama"): same("横浜 新横浜 湘南台"),
    ("jr", "minatomirai"): same("横浜"),
    ("tokyu", "minatomirai"): same("横浜"),
    ("keikyu", "minatomirai"): same("横浜"),
    ("sotetsu", "minatomirai"): same("横浜"),
    ("yokohama", "minatomirai"): same("横浜"),
    ("jr", "saitama"): same("東川口"),
    ("metro", "saitama"): same("赤羽岩淵"),
    ("jr", "toyo"): same("西船橋"),
    ("metro", "toyo"): same("西船橋"),
    ("keisei", "toyo"): (("北習志野", "北習志野"), ("勝田台", "東葉勝田台")),
    ("jr", "tama"): (("立川", "立川南"), ("立川", "立川北")),
    ("odakyu", "tama"): (("小田急多摩センター", "多摩センター"),),
    ("keio", "tama"): (*same("多摩動物公園 高幡不動"), ("京王多摩センター", "多摩センター")),
    ("seibu", "tama"): same("玉川上水"),
    ("jr", "yurikamome"): same("新橋"),
    ("metro", "yurikamome"): same("新橋 豊洲"),
    ("toei", "yurikamome"): same("新橋 汐留"),
    ("jr", "rinkai"): same("新木場 大井町 大崎"),
    ("metro", "rinkai"): same("新木場"),
    ("tokyu", "rinkai"): same("大井町"),
    ("yurikamome", "rinkai"): (("有明", "国際展示場"),),
    ("jr", "monorail"): (("浜松町", "モノレール浜松町"),),
    ("toei", "monorail"): (("大門", "モノレール浜松町"),),
    ("keikyu", "monorail"): (
        *same("天空橋 羽田空港第3ターミナル"),
        ("羽田空港第1・第2ターミナル", "羽田空港第1ターミナル"),
        ("羽田空港第1・第2ターミナル", "羽田空港第2ターミナル"),
    ),
    ("rinkai", "monorail"): same("天王洲アイル"),
}

# ---- 割引 ----

METRO_SHINJUKU = stations(
    "新宿御苑前 新宿三丁目 西新宿 中野坂上 新中野 中野新橋 東新宿 北参道"
)
METRO_SHIBUYA = stations(
    "表参道 外苑前 青山一丁目 代々木公園 明治神宮前 乃木坂 北参道"
)
METRO_IKEBUKURO = stations(
    "新大塚 茗荷谷 千川 要町 東池袋 護国寺 雑司が谷 西早稲田"
)
ODAKYU_SHINJUKU = stations("南新宿 参宮橋 代々木八幡 代々木上原")
KEIO_SHINJUKU = stations("初台 幡ケ谷 笹塚")
KEIO_SHIBUYA = stations("神泉 駒場東大前 池ノ上 下北沢 新代田 東松原")
SEIBU_SHINJUKU = stations("高田馬場 下落合 中井")
SEIBU_IKEBUKURO = stations("椎名町 東長崎")
SEIBU_TAKADANOBABA = stations("西武新宿 下落合 中井 新井薬師前")
KEISEI_OSHIAGE = stations("京成曳舟 八広")
SOTETSU_YOKOHAMA = stations("平沼橋 西横浜 天王町")
TOBU_ASAKUSA = stations("とうきょうスカイツリー 曳舟 東向島 小村井")
TOBU_IKEBUKURO = stations("北池袋 下板橋 大山 中板橋")
MINATOMIRAI_YOKOHAMA = stations("新高島 みなとみらい 馬車道")

# (会社1, 会社2) → (条文, 表)。表の行は
# (会社1の駅, 会社1の側の接続駅, 会社2の駅, 大人の割引額の合計)。
# 小児はどれも合計 10 円。違うときだけ、最後に小児の割引額を書く。
DISCOUNTS = {
    ("jr", "odakyu"): (
        "小田急 第78条",
        (
            (
                stations("信濃町 千駄ケ谷 代々木 大久保 東中野 高田馬場 新大久保 原宿"),
                "新宿",
                ODAKYU_SHINJUKU,
                10,
            ),
            (
                stations("久地 宿河原 中野島"),
                "登戸",
                stations("成城学園前 喜多見 狛江 和泉多摩川 向ケ丘遊園 生田 読売ランド前"),
                10,
            ),
        ),
    ),
    ("metro", "odakyu"): (
        "小田急 第78条",
        (
            (METRO_SHINJUKU, "新宿", ODAKYU_SHINJUKU, 20),
            (
                stations("明治神宮前 代々木公園"),
                "代々木上原",
                stations(
                    "新宿 南新宿 参宮橋 代々木八幡 東北沢 下北沢 世田谷代田 梅ケ丘 豪徳寺"
                ),
                20,
            ),
        ),
    ),
    ("toei", "odakyu"): (
        "小田急 第78条",
        ((stations("新宿三丁目 曙橋 都庁前 西新宿五丁目"), "新宿", ODAKYU_SHINJUKU, 20),),
    ),
    ("tokyu", "odakyu"): (
        "小田急 第78条",
        (
            (
                stations("つきみ野 南町田グランベリーパーク"),
                "中央林間",
                stations("相模大野 東林間 南林間 鶴間"),
                20,
            ),
        ),
    ),
    ("jr", "keio"): (
        "京王 第94条の2",
        (
            (
                stations("府中本町 西府 谷保 北府中"),
                "分倍河原",
                stations("多磨霊園 東府中 府中 府中競馬正門前 中河原 聖蹟桜ケ丘"),
                20,
            ),
            (
                stations("高田馬場 新大久保 代々木 原宿 東中野 大久保 千駄ケ谷 信濃町"),
                "新宿",
                KEIO_SHINJUKU,
                10,
            ),
            (stations("代々木 原宿 恵比寿"), "渋谷", KEIO_SHIBUYA, 10),
            (
                stations("西荻窪 三鷹"),
                "吉祥寺",
                stations("井の頭公園 三鷹台 久我山 富士見ケ丘 高井戸"),
                10,
            ),
        ),
    ),
    ("metro", "keio"): (
        "京王 第94条の2",
        (
            (METRO_SHINJUKU, "新宿", KEIO_SHINJUKU, 20),
            (METRO_SHIBUYA, "渋谷", KEIO_SHIBUYA, 20),
        ),
    ),
    ("toei", "keio"): (
        "京王 第94条の2",
        (
            (
                stations("新宿三丁目 曙橋 国立競技場 代々木 都庁前 西新宿五丁目"),
                "新宿",
                KEIO_SHINJUKU,
                20,
            ),
        ),
    ),
    ("tokyu", "keio"): (
        "京王 第94条の2",
        ((stations("代官山 中目黒 池尻大橋 三軒茶屋"), "渋谷", KEIO_SHIBUYA, 20),),
    ),
    ("odakyu", "keio"): (
        "京王 第94条の2",
        (
            (ODAKYU_SHINJUKU, "新宿", KEIO_SHINJUKU, 20),
            (
                stations(
                    "参宮橋 代々木八幡 代々木上原 東北沢 世田谷代田 梅ケ丘 豪徳寺 経堂"
                ),
                "下北沢",
                stations(
                    "渋谷 神泉 駒場東大前 池ノ上 新代田 東松原 明大前 永福町 西永福"
                    " 笹塚 代田橋 下高井戸 桜上水"
                ),
                20,
            ),
        ),
    ),
    # JRの牛浜・福生・熊川(拝島で乗り継ぎ)も割引の区間だが、JRの駅のデータにまだない。
    ("jr", "seibu"): (
        "西武 第78条・別表第4号",
        (
            (stations("武蔵小金井 西国分寺"), "国分寺", stations("鷹の台 恋ケ窪 青梅街道 一橋学園"), 20),
            (stations("昭島 東福生"), "拝島", stations("玉川上水 武蔵砂川 西武立川"), 20),
            (stations("三鷹 東小金井"), "武蔵境", stations("多磨 新小金井"), 20),
            (stations("目白 高田馬場 大塚 巣鴨 板橋"), "池袋", SEIBU_IKEBUKURO, 10),
            (stations("新大久保 新宿 目白 池袋"), "高田馬場", SEIBU_TAKADANOBABA, 10),
        ),
    ),
    ("metro", "seibu"): (
        "西武 第78条・別表第4号",
        (
            (
                stations("氷川台 平和台 千川 要町"),
                "小竹向原",
                stations("桜台 練馬 新桜台 豊島園"),
                20,
            ),
            (METRO_IKEBUKURO, "池袋", SEIBU_IKEBUKURO, 20),
            (METRO_SHINJUKU, "新宿", SEIBU_SHINJUKU, 20),
            (stations("早稲田 神楽坂 落合 中野"), "高田馬場", SEIBU_TAKADANOBABA, 20),
        ),
    ),
    ("toei", "seibu"): (
        "西武 第78条・別表第4号",
        (
            (stations("新宿 都庁前 西新宿五丁目 東新宿 若松河田"), "新宿西口", SEIBU_SHINJUKU, 20),
            (
                stations("豊島園 練馬春日町 新江古田 落合南長崎"),
                "練馬",
                stations(
                    "東長崎 江古田 桜台 中村橋 富士見台 練馬高野台 小竹向原 新桜台"
                ),
                20,
            ),
            (
                stations("東中野 中野坂上 落合南長崎 新江古田"),
                "中井",
                stations("西武新宿 高田馬場 下落合 新井薬師前 沼袋 野方"),
                20,
            ),
        ),
    ),
    ("metro", "keisei"): (
        "京成 第93条の2",
        (
            (stations("錦糸町 住吉"), "押上", KEISEI_OSHIAGE, 20),
            (
                stations("千駄木 西日暮里 北千住 綾瀬 南千住"),
                "町屋",
                stations("日暮里 新三河島 千住大橋 京成関屋"),
                20,
            ),
        ),
    ),
    ("toei", "keisei"): (
        "京成 第93条の2",
        ((stations("本所吾妻橋 浅草"), "押上", KEISEI_OSHIAGE, 20),),
    ),
    ("jr", "sotetsu"): (
        "相鉄 第94条の2",
        ((stations("東神奈川 保土ケ谷 桜木町 関内"), "横浜", SOTETSU_YOKOHAMA, 10),),
    ),
    ("tokyu", "sotetsu"): (
        "相鉄 第94条の2",
        ((stations("白楽 東白楽 反町"), "横浜", SOTETSU_YOKOHAMA, 20),),
    ),
    ("keikyu", "sotetsu"): (
        "相鉄 第94条の2",
        (
            (
                stations("子安 神奈川新町 京急東神奈川 神奈川 戸部 日ノ出町"),
                "横浜",
                SOTETSU_YOKOHAMA,
                20,
            ),
        ),
    ),
    ("odakyu", "sotetsu"): (
        "相鉄 第94条の2",
        (
            (
                stations("南林間 鶴間 桜ケ丘 高座渋谷"),
                "大和",
                stations("二俣川 希望ケ丘 三ツ境 瀬谷 相模大塚 さがみ野 かしわ台"),
                20,
            ),
            (
                stations("座間 相武台前 厚木 本厚木"),
                "海老名",
                stations("かしわ台 さがみ野"),
                20,
            ),
            (
                stations("高座渋谷 長後 六会日大前 善行"),
                "湘南台",
                stations("いずみ中央 ゆめが丘"),
                20,
            ),
        ),
    ),
    ("jr", "tobu"): (
        "東武 第94条の2",
        (
            (stations("錦糸町 両国 平井"), "亀戸", stations("曳舟 小村井 東あずま 亀戸水神"), 10),
            (
                stations("土呂 さいたま新都心 与野 北与野 与野本町"),
                "大宮",
                stations("北大宮 大宮公園 大和田"),
                10,
            ),
            (
                stations("南柏 北柏"),
                "柏",
                stations("初石 流山おおたかの森 豊四季 新柏 増尾"),
                10,
            ),
            (stations("西船橋 東船橋"), "船橋", stations("塚田 新船橋"), 10),
            (stations("高田馬場 目白 大塚 巣鴨 板橋"), "池袋", TOBU_IKEBUKURO, 10),
        ),
    ),
    ("metro", "tobu"): (
        "東武 第94条の2",
        (
            (stations("田原町 稲荷町"), "浅草", TOBU_ASAKUSA, 20),
            (
                stations("錦糸町 住吉"),
                "押上",
                stations("曳舟 東向島 鐘ケ淵 小村井 東あずま 亀戸水神"),
                20,
            ),
            (
                stations("南千住 三ノ輪 西日暮里 町屋 綾瀬 北綾瀬"),
                "北千住",
                stations("東向島 鐘ケ淵 堀切 牛田 小菅 五反野 梅島"),
                20,
            ),
            (METRO_IKEBUKURO, "池袋", TOBU_IKEBUKURO, 20),
            (stations("地下鉄成増 地下鉄赤塚"), "和光市", stations("朝霞 朝霞台"), 20),
        ),
    ),
    ("toei", "tobu"): (
        "東武 第94条の2",
        (
            (
                stations("浅草橋 蔵前 本所吾妻橋 押上 両国 新御徒町"),
                "浅草",
                TOBU_ASAKUSA,
                20,
            ),
        ),
    ),
    ("seibu", "tobu"): (
        "東武 第94条の2",
        ((SEIBU_IKEBUKURO, "池袋", TOBU_IKEBUKURO, 20),),
    ),
    ("keisei", "tobu"): (
        "東武 第94条の2",
        (
            (
                stations("町屋 千住大橋 堀切菖蒲園 お花茶屋"),
                "京成関屋",
                stations("曳舟 東向島 鐘ケ淵 堀切 北千住 小菅 五反野"),
                20,
            ),
        ),
    ),
    # みなとみらい線は「みなとみらい線の分」の 10 円だけを書いているが、京急と相鉄の規則に、両社とも
    # 10 円引きとある。東急も同じ形(割引額は別に定める)なので、合計 20 円とする。
    ("tokyu", "minatomirai"): (
        "横浜高速 第94条の2",
        ((stations("白楽 東白楽 反町"), "横浜", MINATOMIRAI_YOKOHAMA, 20),),
    ),
    ("keikyu", "minatomirai"): (
        "京急 第94条の2",
        (
            (
                stations("子安 神奈川新町 京急東神奈川 神奈川 戸部 日ノ出町"),
                "横浜",
                MINATOMIRAI_YOKOHAMA,
                20,
            ),
        ),
    ),
    ("sotetsu", "minatomirai"): (
        "相鉄 第94条の2",
        ((SOTETSU_YOKOHAMA, "横浜", MINATOMIRAI_YOKOHAMA, 20),),
    ),
    ("metro", "saitama"): (
        "営業のご案内 13",
        ((stations("志茂 王子神谷"), "赤羽岩淵", stations("川口元郷"), 30, 20),),
    ),
    ("metro", "toyo"): (
        "営業のご案内 13",
        ((stations("行徳 妙典 原木中山"), "西船橋", stations("東海神"), 20),),
    ),
}
