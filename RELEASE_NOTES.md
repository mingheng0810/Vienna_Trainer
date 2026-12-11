v0.8.19：Mac Retina 畫質與進入遊戲穩定性修正，Windows / Intel Mac 同步更新。

下載請依作業系統選擇：
- Windows：`Vienna_Trainer_MH_v0.8.19.exe`
- Intel Mac：`Vienna_Trainer_MH_v0.8.19_macOS_Intel.zip`，解壓後開啟 `.app`，免安裝 Python。

本次修正：
- Mac 使用允許 Retina 的原生 SDL 視窗，以實際螢幕像素繪製文字、圖形與點位，並校正滑鼠座標。
- 找正方形、Pizza、繞圈圈切換時不再全域關閉搖桿子系統。
- Mac 預設停用本工具不使用的 PlayStation 藍牙擴充震動報告，並在讀取到斷線裝置時回到中立輸入。藍牙仍需使用者實機測試，USB 已由使用者確認可用。
- 新增本機診斷紀錄及遊戲啟動錯誤保護；Mac 日誌在 `~/Library/Logs/MH Vienna Trainer/diagnostics.log`。
- 自動測試擴大為進入遊戲、設定、遊戲畫面、結果頁及成績保存；另在 GitHub Intel Mac 主機使用真正 Cocoa 視窗測試打包後的 App。

本版包含目前所有練習功能與調整：
- 找正方形支援黑白配色、1～30 分鐘、固定與隨機慢速節奏；正方形不因答對而立即跳走。
- 單一 2×2 目標，排除重疊 3×2 / 2×3；偶爾只消失一點，下一次在不同位置補回。
- 找正方形結果頁顯示當局表現曲線；可開啟報告、錯誤時間軸及跨局學習曲線。
- 刪數字每頁限時 3:30，空白也換頁；保留較粗斜線劃除。
- 保留 Pizza、繞圈圈設定與本機成績紀錄。蓋房子、打地鼠仍暫停開放。

Intel Mac 目標系統為 Sonoma 14.8；建置主機完成自動化啟動測試與 Intel / 最低系統版本檢查，使用者實機的搖桿、聲音與全螢幕仍需首次確認。Mac 版未經 Apple Developer ID 公證，首次開啟可能需要在「隱私權與安全性」確認允許，請勿停用整體系統保護。

Windows 更新時請保留執行檔旁的 `results`；Mac 成績儲存在 `~/Library/Application Support/MH Vienna Trainer/results`。成績尚未跨裝置自動同步，App 也尚未提供內建自動更新。
