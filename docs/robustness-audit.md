# 全流程缺口 + SDK 強韌性審查（2026-12-25）

Sit 要求：怪異 request/response 不可拆解錯誤、SDK 自動打自動處理不可崩潰、
不可 try-catch 攔下後什麼都不知道。原則：**錯誤必須分類（中立錯誤碼）、
記錄（error log 可查）、回傳（caller/狀態機收尾），永不靜默、永不崩潰。**

## 本次修正（已實作）
1. `relay_sdk_core/errors.py`：中立錯誤碼目錄（invalid_input/decode_failed/
   verify_failed/crypto_failed/transport_unavailable/timeout/peer_rejected/
   quota_exceeded/internal）、`RelayError`、`ErrorLog`（200 筆 ring，可查）、
   `classify()`、`guard()`（記錄後回 default，非靜默）。
2. 靜默吞錯清零：common.py callback/disconnect、peer.py 7 處 `except: pass`、
   tamper queue 載入失敗，全部改 `ERROR_LOG.record(where, e)`。
3. `_on_msg` handler 例外不再殺 paho thread 且無聲：記錄後繼續收訊。
4. 真漏修正：`SessionCrypto.decrypt` 對壞 base64 ciphertext 原丟未分類
   binascii.Error，改 `CryptoFailure("bad_ciphertext_encoding")`（零容忍路徑一致）。
5. Kotlin 鏡像（盲寫 CI 驗）：`RelayErrorLog.kt` 錯誤碼 enum + log + relayGuard。
6. Fuzz 測試 `tests/test_robustness_fuzz.py`（CI 加入）：316 probes——
   垃圾輸入餵 validate/unwrap/cover/b64/verify/canon + 200 筆隨機密文
   decrypt，全部只准分類錯誤、零崩潰洩漏；guard 必記錄驗證。**316/316 PASS**。

## 全流程缺口（分級）
### P0（全測/給 SDK 前）
- [x] 錯誤分類+log+回傳（本次）
- [ ] KMP CI 綠 + jar/AAR 實物驗證（等 Actions 結果）
- [ ] 商城點購買 → gateway 打 init → 兩 SDK 收通知全測（進行中，另一線）
- [ ] Android demo 實機/模擬器一鍵怪異測試截圖證據（Actions KVM）
- [ ] 加工 key 模型定版 + 加工失敗 fallback 拍板（建議 502 中立錯誤）
- [ ] KV 格式統一 pair array（主流程 dict 格式殘留，見怪異測試報告）

### P1（上線前）
- 真試連+定期複檢、seat 原子扣減競態、session 續期/排空、大 payload 分塊
- 加工 key 輪替/外洩處置、DNS rebinding 解析檢查
- 帳本稽核/爭議收據 schema/宿主錢包補償、風控真額度連動
- error log 上報商城（比照 tamper report 通道，離線佇列）
- 版本相容矩陣、envelope 未知欄位忽略/必填缺失拒絕定版

### P2
- 多 match 路由、HiveMQ resend 根因、cover/camouflage 預設開關評估

## 驗證
- fuzz 316/316、smoke + 怪異 390 + 鏈路 538 回歸（CI 同跑）
- Kotlin 未本機跑 gradle（Sit 指示），Actions 驗證
