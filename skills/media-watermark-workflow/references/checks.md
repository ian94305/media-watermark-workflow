# 工具處理與外部驗證

## A 版的選用工具

若本機已裝 remove-ai-watermarks，可使用[上游工具](https://github.com/wiltodelta/remove-ai-watermarks)處理有權編輯的自有生成素材。它是獨立選配，未隨本技能散布。先以本機 --help 和試片確認版本、支援的標記、硬體與模型。只在需要的功能上安裝相應依賴，模型可能另需下載。沒有可用工具時如實記錄，不能擅自改送線上服務。

```sh
remove-ai-watermarks identify original.png --json
remove-ai-watermarks video identify original.mp4 --json
remove-ai-watermarks visible original.png --keep-metadata -o A.png
remove-ai-watermarks video visible original.mp4 -o A.mp4
```

若使用者明確要處理自有作品的非加密像素浮水印，依安裝版本支援的 invisible 模式另存獨立試稿。影片需保留原音時先確認支援 --no-audio-invisible。僅做可見標記時不啟用此模式。勿操作加密保護、簽章或權利存取機制。任何重繪或重編碼都可能影響原始憑證，原件須另存。

確認輸出檔可解碼及實際回傳碼。部分版本 2 可代表未找到目標或參數錯誤，讀取完整訊息。失敗或部分完成均須標示。APNG 工具若只讀首格，先依[逐格流程](krita.md)拆出各張並分別處理，確認透明度、尺寸和順序再組回。來源未授權的付費圖庫預覽及第三方商標不走此流程。

## 檢測紀錄

- 將可見角標、C2PA 憑證、SynthID 和一般分類器分開記錄。檔案 SHA-256 只用於比對送驗版本。若使用 C2PA 讀取器，記錄清單是否存在、驗證狀態與簽署者。有清單不代表可信，讀取失敗也不等於沒有清單。
- 使用者允許後，依指定服務實際支援格式送驗，例如 [OpenAI Verify](https://openai.com/research/verify/) 或 Google 的 SynthID 檢查介面。分別閱讀每個訊號欄位，照錄日期、服務、檔案雜湊和原文。若頁面只給總結，不可拆成多項陰性。
- 影片無法直接送驗時，可在授權範圍內抽取對應畫格。記錄原片 SHA-256、抽樣時間、幀號和送驗圖的 SHA-256。抽查結果只適用該格。為各畫格另跑 matrix，比對同一時點的各版本。APNG 整檔也不能推定服務逐格檢測。
- 影像分類器應列模型版本、分數、標籤和適用範圍。無法登入、格式不支援、未送驗、未檢出是不同結果。未取得可確認的結果前保留未驗證狀態。

以下為人工紀錄的欄位示例。用實際值取代，沒有證據就省略 --evidence。每個訊號單獨一筆。報告只依照雜湊關聯，並不為人工填入內容背書。

```json
[{"sha256":"填入受測檔案的完整 SHA-256","tool":"服務或工具名稱及版本","date":"YYYY-MM-DD","signal":"受測訊號","scope":"整檔或幀號與時間","result":"原文與狀態"}]
```

```sh
python scripts/matrix.py original.png --A A.png --B B.png --C C.png --D D.png --evidence observations.json --report versions.json
```

只列實際完成的版本。若提交未對應的雜湊，先查明是否誤用縮圖或其他版本。沒有紀錄時報告顯示 not_tested。不要以外部服務陰性結果證明人工作畫或推斷所有浮水印均已消失。
