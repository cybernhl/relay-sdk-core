# 協定文件（私有）

- 兩段加工 envelope 與 KV 形狀、txn 去重
- 交握 transcript 綁定與 hello 亂序緩衝
- 備援資訊驗簽五項與 key_id 輪替
- 竄改回報與風控訊號

狀態：PoC 已實作對應機制並拆分進 repo（v0.1.0-poc）；正式版依驗證結果逐步落實。

## Server 群組與容錯（SPEC §19）

- 多 client KV：key 以 client_id+session_id 命名空間隔離；每 client 併發上限、公平排程；狀態含 session 參數、txn 上下文、seq、配額、最後活動。
- 成員證書：商城 Ed25519 簽章（seller_id、server_id、server 公鑰、角色、優先序、效期、group_id）；client 只接受驗證通過者。
- 群組金鑰：wrapped txn 上下文同步用；成員變更即輪替，舊金鑰解不開新 wrapped 上下文；session key 不共享，切換 rekey。
- Epoch/lease：商城核發單調 epoch，切換宣告帶 lease；舊 epoch 拒絕、同 epoch 不同 server 衝突拒絕。
- 故障偵測：broker presence/LWT + 低頻心跳（預設 30s）連續失敗閾值；未完成 txn 標記失敗不重打。
- KV/JSON：canonical JSON；headers/query 陣列保序保重複鍵；body base64；特殊字元由 serializer 跳脫。MD5 是雜湊不是編碼，不可逆，不能傳 body；完整性靠 AEAD tag 與簽章，不靠 MD5。
