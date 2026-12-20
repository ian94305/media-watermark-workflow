---
name: media-watermark-workflow
description: "Repair authorized visible overlays on stills, APNG and video, redraw with Krita MCP and compare variants. 處理有權修改的圖片、透明 APNG 動態貼圖和影片浮水印。適用於移除可見角標、既有 AI 標記工具處理、Krita MCP 分層重繪、逐格重組、保留影片字幕音軌，以及比對原版與 A/B/C/D 版本的檢測結果。"
---

# 媒體浮水印處理與驗證

先確認要處理的檔案、可修改範圍和必須保留的部分。只有檢測需求時做唯讀檢查。辨識使用者自己的署名、字幕、商標及想移除的標記。付費預覽或第三方權利標示請取得授權原檔。保留來源、簽署原件和實際製作紀錄。不得偽造驗證結果或冒充人工原作。

以下命令均以本技能目錄為起點，實際執行用絕對路徑指向獨立工作目錄。Python 3.11+ 需 Pillow 10.1+。固定區域修復需要支援 delogo 的 FFmpeg，影片另外需要 FFprobe，可指定 FFMPEG、FFPROBE。無 ffmpeg 指令時會嘗試 imageio-ffmpeg。Krita 路線另見[分層流程](references/krita.md)。

安裝程式建立的環境由 run.py 自動選用。用 python run.py demo 可在目前工作目錄下產生獨立的合成試片與檢查報告。手動安裝時用已安裝相依套件的 Python。

## 先看原件

1. 逐檔建立原版紀錄。用 `python run.py inspect original.png --report original.json` 取得雜湊、尺寸、畫格、透明度或影片時序和軌道。另看原尺寸畫面，影片至少看首尾、轉場和浮水印位置改變處。技術檢查不會偵測 SynthID。
2. 有原始圖層時，優先另存工作副本，隱藏指定的角標圖層，再匯出。扁平檔被遮住的細節只能近似修復。保留原檔，所有版本都從同一原件開始，另取新檔名。先試一個代表畫格。僅按要求製作需要的版本。
3. 外部檢測須先有對目標服務及檔案的上傳授權。沒有授權時照常完成本機工作。

## 按畫面選擇

- **A 直接處理。** 固定、四周有空間、背景簡單的可見標記，可用下方 repair。依原始像素確認框選範圍。動態位置、透明邊緣、跨越五官或字幕的標記改用圖層處理。自有生成檔的供應商標記另見[既有工具與檢測](references/checks.md)。
- **B 分層重繪。** 有調整畫風的需求時，按動作重設輪廓、配色與表情，記錄改動。
- **C 忠實重繪。** 保留構圖、原色、字形、筆觸及遮擋關係，不自行增添腮紅、陰影、裝飾等。音樂和字幕依原時間表保留。
- **D 重新作畫。** 只依題目與動作簡報從空白畫布畫起。盲畫先封存初稿，再看對照圖。B、C、D 使用 [Krita MCP](references/krita.md)，未經指定不改用生圖工具。

```sh
python run.py repair original.png A.png --box 30 30 36 20 --report A.json
python run.py repair original.mp4 A.mp4 --box 24 18 96 48 --report video-A.json
```

座標為左上角 X、Y、寬、高，示例值必須換成當篇範圍。圖片輸出 8 位元 RGBA PNG，可能不保留 EXIF、色彩描述檔及其他中繼資料。影片會重編視訊，原音軌和獨立字幕軌直接複製。需要保留完整檔案憑證時交付原件和獨立修訂稿。

## 驗收

```sh
python run.py compare original.png C.png --report C.json
python run.py matrix original.png --A A.png --C C.png --report versions.json
```

技術差異回傳 3，操作錯誤為非零。repair 和 rebuild 預設只在技術一致時寫入成品。檢查報告與實際檔案，不能把行程成功當成浮水印已移除。逐格檢查彩斑、雙線、字形、透明邊、畫格跳動及殘影。影片核對畫面內字幕、聲音與節拍。重繪確實要改輪廓時，可在 rebuild 加 --allow-alpha-change 單獨允許透明度變化，保留原始差異與驗收紀錄。

交付原檔與各版本的路徑、實際方法、尺寸、容量、技術差異、目視結論和[逐項檢測紀錄](references/checks.md)。保留可編輯稿及未驗證項目。不得把檢測陰性解讀成未使用 AI。
