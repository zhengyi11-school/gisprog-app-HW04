"""高雄 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

from html import escape

import leafmap
import pandas as pd
import plotly.express as px
import solara
from ipyleaflet import GeoJSON, Popup
from ipywidgets import HTML

from tdx import 取得即時資料, 即時模式, 快取分鐘

縣市 = "Kaohsiung"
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
    地圖 = leafmap.Map(center=中心點, zoom=11)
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


def 格式化時間(時間):
    return 時間.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(時間) else "無資料"


@solara.component
def Page():
    資料 = use_定時檢查()
    站點資料 = 資料["表"]
    地圖 = solara.use_memo(lambda: 建立站點地圖(站點資料), [id(站點資料)])
    營運資料 = 站點資料[站點資料["ServiceStatus"] == 1]
    站數 = len(營運資料)
    空車站數 = int((營運資料["可借車"] == 0).sum())
    空車比例 = f"{空車站數 / 站數:.1%}" if 站數 else "無營運站"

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

    solara.Markdown("## 高雄市站點地圖")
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
    solara.Markdown(
        f"空車比例為可借車 0 台的營運站數 ÷ 全部營運站數（{站數:,} 站）。"
    )

    solara.Markdown("## 全市空站比例")
    solara.SliderInt("空站門檻（可借車數上限）", value=門檻, min=0, max=5)
    空站數 = int((營運資料["可借車"].fillna(0) <= 門檻.value).sum())
    空站比例 = 空站數 / 站數 if 站數 else 0
    圖 = px.bar(
        pd.DataFrame({"範圍": ["高雄市"], "空站比例": [空站比例]}),
        x="空站比例",
        y="範圍",
        orientation="h",
        labels={"範圍": "", "空站比例": "空站比例"},
    )
    圖.update_layout(
        margin={"l": 90, "r": 20, "t": 10, "b": 55},
        xaxis={"tickformat": ".0%", "range": [0, min(1, max(空站比例 * 1.1, 0.05))]},
        height=200,
    )
    solara.FigurePlotly(圖)
    solara.Markdown(f"符合門檻的營運站有 {空站數:,} 站。底圖來源為 © OpenStreetMap contributors。")
