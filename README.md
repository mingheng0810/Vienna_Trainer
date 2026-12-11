# MH Vienna Trainer

航空適性練習工具，使用 Python / Pygame。Windows 與 Intel Mac 下載版免安裝 Python。

## 下載

請到 [最新版本](https://github.com/mingheng0810/Vienna_Trainer/releases/latest) 的 **Assets** 選擇：

- **Windows**：`Vienna_Trainer_MH_v版本.exe`。
- **Intel Mac（macOS Sonoma 14 或更新）**：`Vienna_Trainer_MH_v版本_macOS_Intel.zip`。解壓後將 `.app` 放入「應用程式」。Mac 無法開啟 Windows 的 `.exe` 或 `.lnk`。
- Mac 版未經 Apple Developer ID 公證。首次開啟若被擋，確認來源為本倉庫後，依「系統設定 → 隱私權與安全性」的實際提示允許；不要停用整體系統保護。

建置使用 GitHub 的 Intel macOS 主機，並檢查最低系統版本不高於14.8。使用者的 Sonoma 14.8 仍需要首次實機確認搖桿軸向、聲音與全螢幕。建議使用 USB 有線搖桿。

## 功能

- 找正方形：黑白配色、1～30分鐘、固定或隨機慢速、單一2×2目標、偶爾消失一點並異地補回。
- 白點繞圈圈：速度、事件率、連續跳格、反應期限與時間設定。
- Pizza：平移、深淺、傾倒三軸，保留靈敏度、斥力與評分設定。
- Multi-Capacity 刪數字＋問答：上方左右數字、右側時鐘及Calendar／Telephone book／Next，底部固定Word bank。電話簿及日曆採用可關閉的彈出視窗。
- 總時鐘第一次到3:30時，強制將當前頁往下一頁一次；手動Next不重設時鐘，後續頁面不再套用3:30限時。最多六頁，6:00自動提交當前頁並結束；沒看過的後續頁不列入漏刪。保留斜線劃除。
- 50題題庫，每局隨機抽12～15題，涵蓋電話簿、日曆、最多三個數字的簡易運算、數列、分類題。英文語音已打包，可離線使用；可選擇顯示題目文字或只練刪數字。
- 問題使用從0:00開始、扣除暫停的總時鐘。語音直接念出完整題目，指定時間題只加上When the clock reads…條件。立即題在語音結束後20秒內回答；指定時間題等待時仍會繼續播題，語音依序不重疊；指定時間題預設前後2秒有效，可改為1、3、5秒。單擊底部Word bank即送出並整局鎖定；若誤用未來題目的答案，該題也不能再使用此選項。提早或語音未完的點擊不消耗答案；R重播語音。
- Word bank固定20個選項，整局位置不變，包含本局正解及相似電話、數值、時間、姓名等干擾項；已送出的答案保留底線並變灰，不能重複使用，不代表答對。
- 刪數字和問答分開計分。提前完成六頁即結束本局，尚未出題不算漏答。每局報告含問答曲線、逐題答案與時間，以及`questions.csv`匯出。
- 多工報告新增原始成績表、單項／多工比較、原始表現及個人歷史PR剖面，可列印或儲存為PDF。沒有正式測驗常模，因此不提供正式PR／Z；個人PR／Z至少需5局同設定、已完成且早於本局的紀錄，並清楚標示為個人比較。
- 蓋房子、打地鼠仍暫停開放；日曆、電話簿與Word bank僅示範，不計分。
- 本機分類成績、當局報告、錯誤時間軸及同設定跨局學習曲線。

## 成績與更新

Windows 成績在執行檔旁 `results`；更新時請保留。Mac 成績在 `~/Library/Application Support/MH Vienna Trainer/results`，更換 `.app` 不會搬動這個資料夾。

目前兩台成績不自動同步，App 也尚無內建自動更新。此倉庫不包含個人練習紀錄。本工具不代表正式測驗規格或合格標準。

## 維護者：兩平台一起更新

以此倉庫為共用原始碼來源；不要兩台同時修改 iCloud 中同一份程式。

1. 修改功能、更新程式中的版本號及 `RELEASE_NOTES.md`。
2. 提交並推送 `main`。
3. 建立與 `main.py` 的 `VERSION` 完全相符的新標籤（例如 `v0.8.19`）並推送。
4. Actions 自動測試並建置兩平台，全部成功後才在同一個 Release 提供兩個下載檔與 SHA256 校驗檔。

若任何平台失敗，不會正式發布半套版本。不要移動舊標籤或覆寫已發布的不同內容。手動執行workflow預設只建置測試下載檔；勾選publish才會在全部成功後自動建立版本標籤與Release。

Mac Retina版本採用原生高DPI視窗與實際像素繪製。若發生問題，可在 `~/Library/Logs/MH Vienna Trainer/diagnostics.log` 找到本機診斷紀錄；診斷檔不會自動上傳。

本機開發使用Python 3.12與虛擬環境：`python tools/smoke_test.py` 驗證；`python tools/build_release.py` 在目標系統建置。

題庫、電話簿及日曆在`games/multi_capacity_data.py`；可閱讀`docs/MULTI_CAPACITY_50_QUESTIONS.txt`核對全部50題及答案。語音是離線預錄檔，不會將題目或個人成績送到語音雲端服務。

- 播題時刻每局隨機，間隔約20～25秒；指定時間題可與後續題目同時等待回答，指定回答時間窗優先接收單擊，其餘時間回答最近播報的立即題。連續開局不重複第一道題。原始16題保留在50題庫，詳見 docs/MULTI_CAPACITY_QUESTION_AUDIT.txt。
- Calendar／Telephone book按鈕與內容改粗體；再按同一按鈕收合。

- 刪數字為主要成績；問答另外列分，不混入刪數字分數。指定時間題每局隨機3～5題，總問答題數維持12～15。
