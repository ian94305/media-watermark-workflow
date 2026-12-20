# Media Watermark Workflow

一套繁中 Codex Skill，處理自己有權編輯的靜態圖片、透明 APNG 和短片。可修復固定位置的可見浮水印、透過 Krita MCP 重繪、依原時序重組，並把原版與各版的檢測證據放進同一份報告。

## 安裝

將 [skills/media-watermark-workflow](skills/media-watermark-workflow) 整個資料夾複製到專案的 `.agents/skills/` 或個人 `~/.codex/skills/`。重新開啟 Codex 工作階段後，可直接說「用 $media-watermark-workflow 處理我的角標，保留原檔、字幕和音軌，並比較兩個版本」。

Python 3.11 以上可用 `python -m pip install "Pillow>=10.1" imageio-ffmpeg`。影片另裝 FFprobe。若系統 FFmpeg 不含 delogo 或 libx264，請用 FFMPEG 環境變數指定具備該功能的版本。分層重繪另需 Krita、Krita MCP 和 Node.js 22.15 以上。自動處理 AI 標記所用的第三方工具、模型與外部檢測服務均為選配。

## 本機試用

先讀[操作規範](skills/media-watermark-workflow/SKILL.md)。以下在儲存庫根目錄執行，範例座標需依素材調整。

```sh
python skills/media-watermark-workflow/scripts/media.py inspect input.png
python skills/media-watermark-workflow/scripts/media.py repair input.png repaired.png --box 30 30 36 20 --report check.json
python skills/media-watermark-workflow/scripts/matrix.py input.png --A repaired.png --report versions.json
```

- [Krita 分層與逐格合成](skills/media-watermark-workflow/references/krita.md)包含透明稿和音畫同步條件。
- [檢測與版本比較](skills/media-watermark-workflow/references/checks.md)說明如何核對外部結果。內建程式只做本機媒體檢查，不能判定創作來源或保證移除所有標記。
- `python -m unittest discover -s tests -v` 使用合成素材，檢查局部修復、APNG 時序、影音軌道、版本比對及防覆寫。測試需要上述 Python 和 FFmpeg 依賴。

原檔、分層稿、送檢紀錄與輸出請留在儲存庫外或已忽略的 work/。請保留原始製作紀錄。
