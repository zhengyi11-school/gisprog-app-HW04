"""高雄 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

import pandas as pd
import plotly.express as px
import solara
import leafmap
from tdx import 取得即時資料

# 啟動時讀取高雄快照，供地圖、圖表與表格共用。
快照 = 取得即時資料("Kaohsiung", 使用快照=True)
站點資料 = 快照["表"]
營運資料 = 站點資料[站點資料["ServiceStatus"] == 1]
借還資料時間 = 快照["資料時間"].strftime("%Y-%m-%d %H:%M:%S")
站點資料時間 = 快照["站點資料時間"].strftime("%Y-%m-%d %H:%M:%S")


def 加入可借車分級(資料):
    """依可借車數分組，供地圖顏色與圖例使用。"""
    資料 = 資料.copy()
    資料["可借車分級"] = pd.cut(
        資料["可借車"],
        bins=[-1, 0, 2, 5, float("inf")],
        labels=["0 台", "1–2 台", "3–5 台", "6 台以上"],
    )
    return 資料


def 建立站點地圖(資料):
    """依目前篩選結果繪製站點地圖。"""
    有座標 = 資料.dropna(subset=["緯度", "經度"])
    if 有座標.empty:
        solara.Markdown("目前篩選結果沒有可用座標的站點。")
        return

    有座標 = 加入可借車分級(有座標)
    中心點 = (
        有座標["緯度"].mean(),
        有座標["經度"].mean(),
    )
    地圖 = leafmap.Map(center=中心點, zoom=11)
    地圖.layout.height = "480px"
    地圖.layout.width = "100%"

    # 以由深到淺的顏色區分級距，讓使用者也能透過明暗辨認。
    分級顏色 = {
        "0 台": "black",
        "1–2 台": "cadetblue",
        "3–5 台": "lightblue",
        "6 台以上": "beige",
    }
    for 分級, 顏色 in 分級顏色.items():
        分級資料 = 有座標[有座標["可借車分級"] == 分級].copy()
        分級資料 = 分級資料.reset_index(drop=True)
        if 分級資料.empty:
            continue

        分級資料["站點"] = 分級資料["站名"]
        分級資料["可借車數"] = 分級資料["可借車"]
        地圖.add_points_from_xy(
            分級資料,
            x="經度",
            y="緯度",
            popup=["站點", "可借車數"],
            layer_name=f"{分級}可借車",
            color_column="可借車分級",
            marker_colors=[顏色],
            add_legend=False,
        )

    地圖.add_legend(
        title="可借車數",
        legend_dict={
            "0 台": "#000000",
            "1–2 台": "#5F9EA0",
            "3–5 台": "#ADD8E6",
            "6 台以上": "#F5F5DC",
        },
    )

    # 依篩選後站點範圍取景，並留一點邊界，避免邊緣站點被切掉。
    緯度留白 = max((有座標["緯度"].max() - 有座標["緯度"].min()) * 0.08, 0.003)
    經度留白 = max((有座標["經度"].max() - 有座標["經度"].min()) * 0.08, 0.003)
    地圖.fit_bounds(
        [
            [有座標["緯度"].min() - 緯度留白, 有座標["經度"].min() - 經度留白],
            [有座標["緯度"].max() + 緯度留白, 有座標["經度"].max() + 經度留白],
        ]
    )
    solara.display(地圖)

# 門檻變更時，頁面會重新計算空站比例。
門檻 = solara.reactive(0)


@solara.component
def Page():
    solara.Title("高雄 YouBike 空站觀察")
    solara.Markdown("# 高雄 YouBike 空站觀察")
    solara.Markdown(f"資料來源為 TDX 高雄 YouBike 快照。借還車資料時間為 {借還資料時間}（臺灣時間）。")
    solara.Style(
        """
        .responsive-chart,
        .responsive-chart .js-plotly-plot,
        .responsive-chart .plot-container,
        .responsive-chart .svg-container {
            box-sizing: border-box;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
        }
        """
    )

    with solara.Column(
        style={"max-width": "480px", "min-width": "0", "width": "100%"}
    ):
        solara.SliderInt("空站門檻：可借車 ≤", value=門檻, min=0, max=5)

    站數 = len(營運資料)
    空站數 = int((營運資料["可借車"] <= 門檻.value).sum())
    空站比例 = 空站數 / 站數 if 站數 else 0
    摘要表 = pd.DataFrame(
        {"範圍": ["高雄市"], "營運站數": [站數], "空站數": [空站數], "空站比例": [空站比例]}
    )
    圖 = px.bar(
        摘要表,
        x="空站比例",
        y="範圍",
        orientation="h",
        labels={"範圍": "", "空站比例": "空站比例"},
    )
    x軸上限 = min(1, max(空站比例 * 1.1, 0.05))
    圖.update_layout(
        margin={"l": 90, "r": 20, "t": 10, "b": 55, "pad": 0},
        yaxis={"categoryorder": "total ascending", "fixedrange": True, "automargin": True},
        xaxis={
            "tickformat": ".0%",
            "range": [0, x軸上限],
            "dtick": 0.05,
            "fixedrange": True,
            "automargin": True,
        },
        height=200,
        autosize=True,
        dragmode=False,
        showlegend=False,
    )
    solara.Markdown("## 高雄市站點地圖")
    with solara.ColumnsResponsive(
        default=12,
        medium=[6, 6],
        style={"min-width": "0", "width": "100%"},
    ):
        with solara.Column(style={"min-width": "0", "width": "100%"}):
            建立站點地圖(站點資料)
        with solara.Column(style={"min-width": "0", "width": "100%"}):
            solara.Markdown(
                f"### 全市空站比例（可借車 ≤ {門檻.value} 台，只計營運站點）"
            )
            with solara.Div(
                classes=["responsive-chart"],
                style={"width": "100%", "max-width": "100%", "min-width": "0"},
            ):
                solara.FigurePlotly(圖)

    solara.Markdown("## 全市空站狀況")
    solara.DataFrame(摘要表.assign(空站比例=摘要表["空站比例"].map("{:.1%}".format)))

    solara.Markdown("## 站點狀況")
    站點表 = 站點資料.sort_values("站名")[
        ["站名", "狀態", "車柱數", "可借車", "可還空位"]
    ]
    solara.DataFrame(站點表)

    solara.Markdown(
        f"站點基本資料時間為 {站點資料時間}（臺灣時間）。"
        "底圖來源為 © OpenStreetMap contributors。"
    )
