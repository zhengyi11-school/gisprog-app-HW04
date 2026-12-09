---
title: YouBike 空站觀察
emoji: 🚲
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# 臺北 YouBike 空站觀察

> 上面 `---` 之間的設定是給 HuggingFace Spaces 讀的。HF 自 2026 年 7 月起免費帳號不能建立 Docker Space，本課程改用 Render 部署，這段設定 Render 不會讀，保留或刪除都可以。

115-1 地理資訊系統運用程式的 App 範本。選擇時段與空站門檻，查看臺北各區的 YouBike 空站比例。

## App 用途

（HW4：用你自己的話寫這個 App 能回答什麼問題）

## 資料

| 項目 | 內容 |
|---|---|
| 來源 | 臺北市資料大平臺「YouBike2.0 臺北市公共自行車即時資訊」 |
| 網址 | `https://tcgbusfs.blob.core.windows.net/dotapp/youbike/v2/youbike_immediate.json` |
| 授權 | 政府資料開放授權條款－第 1 版（使用時須註明來源） |
| 資料時間 | 2026-09-25（五）12:28、17:58、23:28 三個時段的快照 |
| 檔案 | `data/youbike_sample.csv` |

（HW4：換成你自己 HW3 的資料後，更新這張表）

`app.py` 需要的欄位：`時段`、`sno`、`sarea`、`act`、`available_rent_bikes`。

## 在 Codespaces 執行

1. 在 repo 頁面按 **Code → Codespaces → Create codespace on main**。
2. 等環境建好（第一次約 2–3 分鐘，會自動安裝 `requirements.txt` 的套件）。
3. 在終端機輸入：

   ```bash
   solara run app.py
   ```

4. 右下角出現提示時，按 **Open in Browser**；或到「連接埠」分頁，開啟 8765 埠。

## 每月點數估算

以下以高雄 YouBike 的 **2 分鐘更新情境**估算。App 目前的即時借還車快取為 10 分鐘，站點快取為 24 小時。只有使用者開啟頁面且快取到期時，才會向 TDX 取資料。

- 部署前預計測試 5～10 次，試算取 **7 次即時資料抓取**，並假設與部署後的 30 天用量合併計算。讀取本地快照或命中快取時，不會增加 API 次數。
- 假設一個月 30 天，每天 10 人在不同時間各看 5 分鐘。每次瀏覽以 `5 ÷ 2 = 2.5` 次即時抓取粗估，單次回應大小假設為 **30 KB（解壓縮前）**。
- 站點資料以 24 小時共用快取估算，假設部署前測試共抓 1 次，部署後每天抓 1 次。每次大小用 `data/snapshot/station_Kaohsiung.json.gz` 的 69,369 位元組近似，實際傳輸量以 TDX 紀錄為準。

依 TDX 基礎服務費率，每 1,500 次計 1 點，每 150 MB 計 1 點。下表沿用原試算的 `1 MB = 1,024 KB` 換算方式。[TDX 基礎服務費率](https://tdx.transportdata.tw/data-service/basic)

| 資料 | 估計次數 | 估計傳輸量（MB） | 計次點數 | 計量點數 | 合計點數 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 即時借還車（`Availability`） | 757 | 22.177734 | 0.504667 | 0.147852 | 0.652518 |
| 站點（`Station`） | 31 | 2.050818 | 0.020667 | 0.013672 | 0.034339 |
| **合計** | **788** | **24.228553** | **0.525333** | **0.161524** | **0.686857** |

- 即時資料次數為 `7 + (5 ÷ 2 × 10) × 30 = 757`。計次為 `757 ÷ 1,500`，計量為 `757 × (30 ÷ 1,024) ÷ 150 = 0.1478515625`，合計約 **0.652518 點**。
- 站點資料次數為 `1 + 30 = 31`。計次為 `31 ÷ 1,500`，計量為 `31 × (69,369 ÷ 1,024²) ÷ 150`，合計約 **0.034339 點**。

表中的合計使用四捨五入前的數值。實際用量會隨訪客間隔、快取命中和回應大小而變動。

## 修改之後

```bash
git status          # 哪些檔案被改了？
git diff            # 改了哪幾行？
git add app.py      # 只加入你確認過的檔案
git commit -m "說明你改了什麼"
git push
```

**agent 改完之後，一定先看 `git diff` 再 commit。**

## 授權

- **程式碼**（`app.py`、`Dockerfile` 等）：MIT License，見 [`LICENSE`](LICENSE)。可以自由使用、修改、公開，請保留 `LICENSE` 檔。
- **資料**（`data/youbike_sample.csv`）：取自臺北市資料大平臺，依政府資料開放授權條款－第 1 版使用，不適用 MIT。換成自己的資料後，請在上方「資料」表格寫明來源與授權。
