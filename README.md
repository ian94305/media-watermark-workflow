# Media Watermark Workflow

**繁體中文** · [English](README.en.md) · [下載 ZIP](https://github.com/ian94305/media-watermark-workflow/archive/refs/heads/main.zip)

用 Codex 或命令列修復自有素材的固定角標、重組透明 APNG、透過 Krita MCP 分層重繪，並比對輸出前後的畫格、音訊與字幕。核心流程在本機執行，保留原檔。

| 原始示範圖 | 修復右上角後 |
| --- | --- |
| ![自製山景測試圖，右上角印有 PREVIEW](docs/original.png) | ![修復後的山景圖，右上角已恢復天空底色](docs/repaired.png) |

示範圖由程式繪製，角標覆蓋單色天空。複雜背景、移動標記或被擋住的五官只能近似修復，建議用分層原稿處理。

## 一次安裝並試跑

準備支援 venv 和 pip 的 **Python 3.11 以上版本**。下載 ZIP 並解壓，在含有 `install.py` 的目錄開啟終端機。也可以用 Git 取得程式。

```sh
git clone https://github.com/ian94305/media-watermark-workflow.git
cd media-watermark-workflow
```

**Windows**

```powershell
py -3 install.py --demo
```

**macOS / Linux**

```sh
python3 install.py --demo
```

安裝程式會在個人目錄建立獨立環境，透過 pip 安裝 Pillow 和 imageio-ffmpeg，檢查 FFmpeg，並將 Skill 放進 `~/.agents/skills/media-watermark-workflow/`。若已在舊版 Codex 技能目錄安裝，程式會沿用該位置。首次安裝需連網取得套件，無須管理員權限。

看到 **PASS** 後，開啟終端列出的 `work/demo-…/`。其中有原圖、修復圖、`check.json` 和 `versions.json`。每次試跑都會建立新目錄。

## 在 Codex 使用

重新開啟 Codex 工作階段，指定有權編輯的檔案。也可以直接複製以下例子。

> 用 $media-watermark-workflow 檢查 docs/original.png。修復左上角座標為 (488, 17)、寬 136、高 50 像素的右上角標，另存新檔，列出修改區域和透明度差異。只做本機處理。

> 用 $media-watermark-workflow 把我的透明 APNG 拆成逐格 PNG。用 Krita MCP 忠實重繪指定畫格，再照原本停留時間與循環次數合成。保留分層檔和檢查報告。

## 在終端機使用

將以下 `python` 換成系統使用的 Python 指令。預設安裝可直接執行以下示範。若安裝到其他位置，使用安裝程式最後列出的 `run.py` 完整路徑。輸出檔名請勿重複。

```sh
python "$HOME/.agents/skills/media-watermark-workflow/run.py" inspect docs/original.png
python "$HOME/.agents/skills/media-watermark-workflow/run.py" repair docs/original.png work/result.png --box 488 17 136 50 --report work/check.json
python "$HOME/.agents/skills/media-watermark-workflow/run.py" matrix docs/original.png --A work/result.png --report work/versions.json
```

`--box` 依序是原始像素的 X、Y、寬、高，以左上角為原點。四邊都需保留取樣空間。請按實際畫面換掉範例數字。

| 工作 | 做法與限制 |
| --- | --- |
| A · 固定角標 | `repair` 使用 FFmpeg delogo。支援靜態圖和透明 APNG 的不透明區域。輸出為 8 位元 RGBA PNG，部分中繼資料可能改變。 |
| B / C / D · 分層作畫 | 分別用於調整畫風、忠實重繪和從零作畫。另需 Krita、相容的 MCP 橋接程式和 Node.js 22.15+。見[分層示範](skills/media-watermark-workflow/references/krita.md)。 |
| 動圖與影片 | `extract` 拆格、`rebuild` 合成。影片另需 FFprobe 和支援 libx264 的 FFmpeg。自動合成限零起點、無旋轉、固定幀率的單視訊軌 yuv420p 影片。重新編碼視訊，複製音軌和獨立字幕。 |
| 驗收 | `compare` 比兩個檔案，`matrix` 依 SHA-256 整理各版本與外部紀錄。回傳碼 3 表示發現技術差異。見[檢測紀錄](skills/media-watermark-workflow/references/checks.md)。 |

若系統工具不相容，可用 `FFMPEG` 和 `FFPROBE` 環境變數指定執行檔。分層重繪和第三方 AI 標記工具為選配，安裝程式不下載模型，也不替你送驗。**technical_match 只表示媒體結構符合檢查條件。** 目視品質仍需人工核對。內建工具無法判斷是否由 AI 製作，也無法驗證 SynthID。

## 更新、移除與測試

- 只裝在某專案時，用 `python install.py --project "專案根目錄" --demo`。環境和技能放在該專案的 `.agents/` 下，虛擬環境與備份請勿提交至版本庫。
- 更新原始碼後執行 `python install.py --update`。若先前用了 `--project`，請帶上相同參數。程式會先將舊技能存入 `.agents/media-watermark-workflow/backup-…`。
- 移除時先保留所需備份，僅移除安裝位置的 `skills/media-watermark-workflow/` 和同層環境目錄 `media-watermark-workflow/`。請勿刪除整個 `.agents` 或 `.codex`。
- 開發測試使用具備 FFprobe 的環境，先執行 `python -m pip install -r requirements.txt`，再執行 `python -m unittest discover -s tests -v`。

## 授權

[個人使用授權](LICENSE)允許個人下載、安裝和非商業使用。商用、再散布及轉授權須另行取得許可。第三方程式、模型、服務及使用者的媒體各自適用原條款。請保留來源和製作紀錄，只處理有權編輯的內容。
