"""高雄 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

from html import escape
from pathlib import Path
import sqlite3

import pandas as pd
import solara
from ipyleaflet import GeoJSON, Map, Popup, TileLayer
from ipywidgets import HTML

from tdx import 取得即時資料, 即時模式, 快取分鐘

縣市 = "Kaohsiung"
所有行政區 = "所有行政區"
未配對行政區 = "行政區未配對"
資料夾 = Path(__file__).parent / "data"
行政區檔案 = 資料夾 / "w9_kaohsiung.gpkg"
if not 行政區檔案.is_file():
    行政區檔案 = 資料夾 / "w9_kaohsiung_terrain.gpkg"


def 讀取行政區():
    """以唯讀方式取得站點代碼和行政區。"""
    if not 行政區檔案.is_file():
        return pd.DataFrame(columns=["StationUID", "行政區"])

    with sqlite3.connect(行政區檔案.as_uri() + "?mode=ro&immutable=1", uri=True) as 連線:
        對照 = pd.read_sql_query(
            'SELECT StationUID, 鄉鎮市區 AS 行政區 FROM stations', 連線
        )
    對照["行政區"] = 對照["行政區"].str.strip().replace("", pd.NA)
    return 對照.dropna().drop_duplicates()


行政區對照 = 讀取行政區()
已知行政區 = sorted(行政區對照["行政區"].unique())

檢查秒數 = 60
站況樣式 = {
    "空車": ("#D55E00", 9),
    "滿站": ("#0072B2", 7),
    "正常": ("#009E73", 5),
    "暫停營運": ("#505050", 3),
}

# 快照只在啟動時讀取。即時模式由開啟的頁面讀取共用快取。
快照 = None if 即時模式 else 取得即時資料(縣市)


def use_定時檢查():
    """頁面開啟時檢查共用快取，離開頁面時取消等待。"""
    初始資料 = solara.use_memo(lambda: 取得即時資料(縣市) if 即時模式 else 快照, [])

    def 檢查(取消):
        if 即時模式:
            while not 取消.wait(檢查秒數):
                yield 取得即時資料(縣市)

    結果 = solara.use_thread(檢查, [], intrusive_cancel=False)
    return 結果.value or 初始資料


def 建立站點地圖(資料):
    """每種站況共用一個地圖圖層，站點可點選查看資訊。"""
    有座標 = 資料.dropna(subset=["緯度", "經度"])
    if 有座標.empty:
        return None

    中心點 = (有座標["緯度"].mean(), 有座標["經度"].mean())
    底圖 = TileLayer(
        name="臺灣通用電子地圖",
        url="https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}",
        attribution="© 內政部國土測繪中心",
        max_zoom=20,
    )
    地圖 = Map(center=中心點, zoom=11, layers=(底圖,))
    地圖.layout.height = "480px"
    地圖.layout.width = "100%"

    站點資訊 = HTML()
    彈出視窗 = Popup(child=站點資訊, close_button=True, auto_close=True)

    def 顯示站點(feature, **事件):
        站 = feature["properties"]
        經度, 緯度 = feature["geometry"]["coordinates"]
        站點資訊.value = (
            f"<strong>{escape(站['站名'])}</strong><br>"
            f"{站['狀態']}<br>可借車 {站['可借車']} 台<br>可還空位 {站['可還空位']} 位"
        )
        彈出視窗.location = (緯度, 經度)
        if 彈出視窗 in 地圖.layers:
            地圖.remove(彈出視窗)
        地圖.add(彈出視窗)

    for 狀態, (顏色, 半徑) in 站況樣式.items():
        站點 = 有座標[有座標["狀態"] == 狀態]
        點位 = []
        for 站 in 站點.to_dict("records"):
            點位.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [站["經度"], 站["緯度"]]},
                "properties": {
                    "站名": 站["站名"],
                    "狀態": 狀態,
                    "可借車": str(站["可借車"]) if pd.notna(站["可借車"]) else "無資料",
                    "可還空位": str(站["可還空位"]) if pd.notna(站["可還空位"]) else "無資料",
                },
            })
        圖層 = GeoJSON(
            name=狀態,
            data={"type": "FeatureCollection", "features": 點位},
            point_style={
                "radius": 半徑, "color": "#202020", "weight": 1,
                "fillColor": 顏色, "fillOpacity": 0.9,
            },
        )
        圖層.on_click(顯示站點)
        地圖.add(圖層)

    # 依篩選後站點範圍取景，並留一點邊界，避免邊緣站點被切掉。
    緯度留白 = max((有座標["緯度"].max() - 有座標["緯度"].min()) * 0.08, 0.003)
    經度留白 = max((有座標["經度"].max() - 有座標["經度"].min()) * 0.08, 0.003)
    地圖.fit_bounds(
        [
            [有座標["緯度"].min() - 緯度留白, 有座標["經度"].min() - 經度留白],
            [有座標["緯度"].max() + 緯度留白, 有座標["經度"].max() + 經度留白],
        ]
    )
    return 地圖

# 門檻變更時，頁面會重新計算空站比例。
門檻 = solara.reactive(0)


def 計算站況(營運資料, 門檻值, 分組):
    """彙總營運站的空站與滿站數，兩種比例都以營運站為分母。"""
    計數資料 = 營運資料.assign(
        空站=營運資料["可借車"].le(門檻值).fillna(False),
        滿站=營運資料["可還空位"].eq(0).fillna(False),
    )
    統計 = 計數資料.groupby(分組).agg(
        營運站數=("StationUID", "size"),
        空站數=("空站", "sum"),
        滿站數=("滿站", "sum"),
    )
    統計["空站比例"] = 統計["空站數"] / 統計["營運站數"]
    統計["滿站比例"] = 統計["滿站數"] / 統計["營運站數"]
    return 統計


def 顯示行政區表格(統計, 選取區):
    """將站數與比例放在同一列，凸顯目前選取的行政區。"""
    欄位 = ["營運站數", "空站數", "空站比例", "滿站數", "滿站比例"]
    表頭 = "".join(f'<th scope="col">{名稱}</th>' for 名稱 in ["行政區", *欄位])
    資料列 = []
    for 行政區, 數值 in 統計.iterrows():
        已選取 = 行政區 == 選取區
        標籤 = escape(行政區) + ("（已選取）" if 已選取 else "")
        樣式 = ' class="selected-district"' if 已選取 else ""
        儲存格 = []
        for 名稱 in 欄位:
            值 = 數值[名稱]
            if 名稱.endswith("比例"):
                文字 = f"{值:.1%}" if pd.notna(值) else "—"
            else:
                文字 = f"{值:,.0f}"
            儲存格.append(
                f'<td><span class="mobile-metric" aria-hidden="true">{名稱}</span>{文字}</td>'
            )
        資料列.append(f'<tr{樣式}><th scope="row">{標籤}</th>{"".join(儲存格)}</tr>')

    solara.Style("""
        .district-summary table { width: 100%; border-collapse: collapse; white-space: nowrap; }
        .district-summary th, .district-summary td { padding: 8px 12px; border-bottom: 1px solid #8885; }
        .district-summary th[scope="row"] { text-align: left; font-weight: normal; }
        .district-summary td { text-align: right; }
        .district-summary .selected-district { background: #0072b220; }
        .district-summary .selected-district th { font-weight: bold; }
        .district-summary .mobile-metric { display: none; }

        @media (max-width: 600px) {
            .district-summary table { display: block; white-space: normal; }
            .district-summary thead {
                position: absolute;
                width: 1px;
                height: 1px;
                overflow: hidden;
                clip-path: inset(50%);
            }
            .district-summary tbody { display: block; }
            .district-summary tr {
                display: grid;
                grid-template-columns: repeat(2, minmax(0, 1fr));
                padding: 8px 0;
                border-bottom: 1px solid #8885;
            }
            .district-summary th[scope="row"] { grid-column: 1 / -1; font-weight: bold; }
            .district-summary th, .district-summary td {
                border: 0;
                text-align: left;
                overflow-wrap: anywhere;
            }
            .district-summary .mobile-metric { display: block; font-size: 0.85em; }
        }
    """)
    solara.HTML(
        tag="div",
        classes=["district-summary"],
        style="width: 100%; min-width: 0;",
        unsafe_innerHTML=(
            f'<table aria-label="各行政區站況"><thead><tr>{表頭}</tr></thead>'
            f'<tbody>{"".join(資料列)}</tbody></table>'
        ),
    )


def 格式化時間(時間):
    return 時間.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(時間) else "無資料"


@solara.component
def Page():
    資料 = use_定時檢查()
    原始站點 = 資料["表"]
    站點資料 = solara.use_memo(
        lambda: 原始站點.merge(行政區對照, on="StationUID", how="left", validate="many_to_one")
        .fillna({"行政區": 未配對行政區}),
        [id(原始站點)],
    )
    有未配對 = bool(站點資料["行政區"].eq(未配對行政區).any())
    各區 = 已知行政區 + ([未配對行政區] if 有未配對 else [])
    選項 = [所有行政區] + 各區
    選取區, 設定選取區 = solara.use_state(所有行政區)
    顯示區 = 選取區 if 選取區 in 選項 else 所有行政區

    def 取得顯示站點():
        if 顯示區 == 所有行政區:
            return 站點資料
        return 站點資料[站點資料["行政區"] == 顯示區]

    顯示站點 = solara.use_memo(取得顯示站點, [id(站點資料), 顯示區])
    地圖 = solara.use_memo(lambda: 建立站點地圖(顯示站點), [id(顯示站點)])
    營運資料 = 站點資料[站點資料["ServiceStatus"] == 1]
    顯示營運站 = 顯示站點[顯示站點["ServiceStatus"] == 1]
    站數 = len(顯示營運站)
    空車站數 = int(顯示營運站["可借車"].eq(0).sum())
    滿站數 = int(顯示營運站["可還空位"].eq(0).sum())
    空車比例 = f"{空車站數 / 站數:.1%}" if 站數 else "無營運站"
    滿站比例 = f"{滿站數 / 站數:.1%}" if 站數 else "無營運站"

    with solara.Column(style={"width": "100%", "min-width": "0"}):
        solara.Title("高雄 YouBike 空站觀察")
        solara.Markdown("# 高雄 YouBike 空站觀察")
        來源 = "TDX 高雄 YouBike 快照" if 資料["抓取時間"] is None else "TDX 高雄 YouBike 即時資料"
        solara.Markdown(
            f"資料來源為 **{來源}**。  \n"
            f"借還車資料時間為 **{格式化時間(資料['資料時間'])}**（臺灣時間）。"
        )
        if 即時模式:
            solara.Markdown(
                f"下次可更新時間為 **{格式化時間(資料['下次更新'])}**（臺灣時間）。  \n"
                f"借還車資料通常每 **{快取分鐘} 分鐘**更新一次。"
                f"頁面開啟時每 **{檢查秒數} 秒**檢查一次共用快取。"
            )
        else:
            solara.Markdown("下次更新時間與更新頻率皆不適用，目前顯示固定快照。")
        if 資料["錯誤"]:
            solara.Warning(f"{資料['錯誤']}。目前顯示先前取得的資料。")

        if 行政區對照.empty:
            solara.Warning("找不到站點行政區對照，目前仍可查看全市站點。")
        else:
            solara.Markdown(f"行政區來源為 `{行政區檔案.name}`，以 StationUID 配對。")
        solara.Select("行政區", value=顯示區, values=選項, on_value=設定選取區)

        solara.Markdown(f"## {顯示區}站點地圖")
        solara.Markdown(
            "🟠 **空車（最大）**　🔵 **滿站（中大）**　"
            "🟢 **正常（中小）**　⚫ **暫停營運（最小）**"
        )
        if 地圖 is None:
            solara.Markdown("目前沒有可用座標的站點。")
        else:
            solara.display(地圖)

        with solara.ColumnsResponsive(default=12, small=[6, 6]):
            with solara.Card("空車站數"):
                solara.Markdown(f"## {空車站數:,} 站")
            with solara.Card("空車比例"):
                solara.Markdown(f"## {空車比例}")
            with solara.Card("滿站數"):
                solara.Markdown(f"## {滿站數:,} 站")
            with solara.Card("滿站比例"):
                solara.Markdown(f"## {滿站比例}")
        solara.Markdown(
            f"分母為目前範圍的營運站數（{站數:,} 站）。空車比例以可借車 0 台的營運站為分子，"
            "滿站比例以可還空位 0 位的營運站為分子。"
        )

        solara.Markdown("## 各行政區站況比較")
        solara.SliderInt("空站門檻（可借車數上限）", value=門檻, min=0, max=5)
        solara.Markdown(f"表格中的空站為可借車 ≤ {門檻.value} 台的營運站。")
        各區統計 = 計算站況(營運資料, 門檻.value, "行政區").reindex(各區)
        站數欄 = ["營運站數", "空站數", "滿站數"]
        各區統計[站數欄] = 各區統計[站數欄].fillna(0).astype(int)
        顯示行政區表格(各區統計, 顯示區)
