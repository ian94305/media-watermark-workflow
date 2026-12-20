# 分層作畫與逐格重組

優先使用已連線的 Krita MCP。查看 status，工作區使用新文件，操作時限定該文件。原稿有獨立浮水印圖層就先核對圖層名稱，在副本中隱藏該層，再檢查其餘內容。已合併的圖層則在新圖層補繪背景與被遮住的線條。原物件與遮蓋物重疊時保留改動範圍供比較。只關閉本次建立的文件。

## 用腳本重現圖層

也可用 Node.js 22.15+ 和支援 create_document、add_vector_art、save_document、export_document 等操作的 Krita MCP stdio 伺服器。先啟動 Krita 與橋接外掛，將 KRITA_MCP 設為伺服器執行檔完整路徑。透明畫布另將 KRITA_BACKGROUND 設為新文件預設底層名稱，英文預設 Background，繁中常為「背景」。版本或語系不同時先檢查實際名稱。

每個姿勢一個 JSON。以下僅示範圖層，依實際內容重畫。body 接受 SVG 幾何片段，按陣列順序由底至頂。strokes 可用已確認存在的原生筆刷預設。乾筆細節見 [dry-nib.cjs](../scripts/dry-nib.cjs)。

```json
{"width":256,"height":192,"transparent":true,"layers":[
  {"name":"底色","body":"<rect x='15' y='15' width='200' height='130' fill='#3e6280'/>"},
  {"name":"細節","body":"<circle cx='110' cy='80' r='38' fill='#ddaf35'/>"}
]}
```

```sh
node scripts/krita-draw.cjs pose.json
```

保存 pose.kra、pose.png 和 pose.mcp.json。比對匯出圖與分層稿，檢查尺寸、裁切和手繪線條。若工具離線，保留製作指令並報告缺少的橋接服務。不能用模擬紀錄取代實際匯出。

## APNG 與影片

```sh
python scripts/media.py extract original.png reference
python scripts/media.py rebuild original.png C.png --frames edited --report C-check.json
python scripts/media.py extract original.mp4 reference-video
python scripts/media.py rebuild original.mp4 C.mp4 --frames edited-video --report movie-check.json
```

extract 輸出從 000000.png 開始的全尺寸畫格。預留足夠磁碟空間，另建 edited 工作目錄，依原序放入同名的完成稿。重複姿勢僅須畫一次，依原本每格的字幕與裝飾分別合成。圖片序列中只放完整、連號、尺寸一致的 PNG，KRA 與預覽另存。逐格標出畫面內字幕區，未變動部分沿用原畫素。音訊與獨立字幕由原影片複製。

APNG 依原毫秒時序與循環次數寫出，不合併連續相同格。預設逐格保留透明度。已確認因重繪而改變剪影時，rebuild 加 --allow-alpha-change 只允許透明度差異。報告會保留 technical_match=false 並附 accepted_alpha_change=true，仍需目視檢查透明邊緣。獨立封面 APNG、旋轉影片、可變幀率、非零起點與非 yuv420p 影片需個別製作。勿任意轉成固定節拍。自動合成目標為零起點、固定幀率的單視訊軌影片，需 libx264 與原容器可容納的軌道。對照原時間戳、聲音與字幕封包雜湊，有差異時先保留檢查報告。
