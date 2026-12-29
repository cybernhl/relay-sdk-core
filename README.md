# relay-sdk-core

[![CI](https://github.com/cybernhl/relay-sdk-core/actions/workflows/ci.yml/badge.svg)](https://github.com/cybernhl/relay-sdk-core/actions/workflows/ci.yml)

Version: `v0.1.0-poc`（PoC 階段，介面可能變更）

Shared SDK core — envelope, matching handshake, end-to-end encryption, session state machine and transport abstraction. Private.

SDK 共用核心：envelope、媒合交握、端到端加密、session 狀態機、傳輸抽象。私有

## 職責

私有共用核心：envelope、媒合交握、Ed25519/X25519/HKDF/ChaCha20-Poly1305、解密失敗零容忍、session 狀態機、傳輸抽象、備援驗簽與竄改回報。供 server/client SDK 共用，協定文件放本 repo。

## 結構（對照 core / shared / app 分層）

本 repo 是 **core 層（共用核心）**：server/client SDK 都依賴它；整合者不直接使用本 repo，只用 server/client SDK 公開介面。

```
relay-sdk-core/
├── relay_sdk_core/     Python 核心（PoC 權威實作）
│   ├── common.py       envelope、Ed25519/X25519/HKDF/AEAD、收據
│   ├── peer.py         媒合 session 狀態機、交握、傳輸接線
│   ├── init_brokers.py 入口/備援驗簽與切換
│   ├── server_group.py §19 多 client KV、證書驗證、epoch fencing
│   ├── camouflage.py / cover_traffic.py   偽裝與掩護分類
│   └── errors.py       中立錯誤碼 + ErrorLog（不靜默吞錯）
├── kmp/                Kotlin Multiplatform 骨架（Phase 4）
│   └── crypto / envelope / session / transport / platform（各單一職責）
├── docs/               協定、KMP、怪異 request/response 案例與測試報告
├── scripts/            向量產生、偽裝示範、真實環境實測
└── tests/              smoke、怪異 HTTP/鏈路、robustness fuzz
```

| 模組 | 職責 |
|---|---|
| `common.py` | 加密原語與 envelope；解密失敗零容忍 |
| `peer.py` | 媒合交握與 session 狀態機（兩端共用） |
| `init_brokers.py` | 初始/備援入口驗簽、TLS 指紋釘選、切換 |
| `server_group.py` | §19 server 群組容錯核心 |
| `kmp/` | 跨平台正式 SDK 骨架（JVM/Android/iOS），CI 驗證 |
| `tests/` + `docs/weird-*.md` | 怪異案例向量與 accept/reject 規格 |

## 快速開始

```bash
pip install -r requirements.txt
python3 tests/test_smoke.py
python3 scripts/demo_camouflage.py      # 偽裝層示範
# KMP 建置走 GitHub Actions（不本機跑 Gradle），見 docs/kmp.md
```

## 與其他 repo 的關係

| Repo | 職責 |
|---|---|
| relay-market-web | 商城前端 |
| relay-market-api | 商城後端 |
| relay-init-gateway | 信令閘道 |
| relay-sdk-core | SDK 共用核心（私有） |
| relay-sdk-server | 加工端 SDK |
| relay-sdk-client | 執行端 SDK |
| relay-demo-server-app | 加工端示意 app |
| relay-demo-client-app | 執行端示意 app（含 Android demo） |

## 狀態

PoC 已拆分進本 repo（`v0.1.0-poc`），機制經本地 PoC 與 smoke test 驗證；尚未發布正式版，介面可能變更。

## 文件索引

- [docs/README.md](docs/README.md)：文件總索引
- [docs/protocol.md](docs/protocol.md)：協定文件
- [docs/kmp.md](docs/kmp.md)：KMP SDK 骨架（Phase 4）
- [docs/weird-request-response-cases.md](docs/weird-request-response-cases.md)：怪異案例清單
- [docs/robustness-audit.md](docs/robustness-audit.md)：強韌性審查
- [docs/CHANGELOG.md](docs/CHANGELOG.md)：變更歷史

## PoC 程式碼

`relay_sdk_core/`：common（envelope/Ed25519/X25519/HKDF/ChaCha20-Poly1305/hello/收據）、peer（媒合 session 狀態機）、init_brokers（bootstrap/備援驗簽）、camouflage（偽裝層）、cover_traffic（掩護分類）。server/client SDK 以 vendored 副本引用本核心，正式版改套件依賴。測試：`python3 tests/test_smoke.py`；偽裝示範：`python3 scripts/demo_camouflage.py`。

## Server 群組與容錯（SPEC §19）

`relay_sdk_core/server_group.py` 為共用核心：多 client KV 狀態（client_id+session_id 命名空間隔離、每 client 併發上限、txn 上下文/seq/配額/最後活動）、商城簽章成員證書驗證（無證書/偽造/過期/撤銷拒絕）、成員移除撤銷+群組金鑰輪替（舊金鑰解不開新 wrapped 上下文）、epoch/lease fencing（舊 epoch 與同 epoch 衝突拒絕）、client 單一 active server + presence/LWT 與低頻心跳閾值切換 + rekey（新 ephemeral session key、未完成 txn 標記失敗不重打）、KV/JSON canonical 編碼（headers/query 陣列保序保重複鍵、body base64、特殊字元由 JSON serializer 跳脫；MD5 是雜湊非編碼，不用於傳輸，完整性靠 AEAD tag 與簽章）。

> PoC 轉正式規劃：[PRODUCTION-PLAN（relay-market-api 主副本）](https://github.com/cybernhl/relay-market-api/blob/main/docs/PRODUCTION-PLAN.md)，本 repo 不複製內容。

> Git 規則：動手前先 fetch / pull --rebase 同步、不開分支、不 force push，見 [docs/git-workflow.md](docs/git-workflow.md)。

> 授權：`LICENSE` 目前為 proprietary 佔位（All rights reserved），正式授權方式待 owner 決定；public 前須先定版，勿逕行套用開源授權。

## History / 變更歷史

| 日期 | 版本 | 變更 |
|---|---|---|
| 2026-12-29 | v0.1.0-poc | public 前整理：README 補結構圖/模組職責表/快速開始/文件索引、LICENSE 佔位提醒；secret 與 transport 洩漏掃描（見 docs/CHANGELOG） |
| 2026-12-24 | v0.1.0-poc | 初始骨架：README + docs/protocol.md（私有協定文件）（`f6384b9`） |
| 2026-12-24 | v0.1.0-poc | PoC 拆分進 repo：common/peer/init_brokers/camouflage/cover_traffic 共用核心（`1c7335a`） |
| 2026-12-24 | v0.1.0-poc | 補齊 .gitignore、LICENSE 佔位、SECURITY.md、CI workflow、版本 badge（`a6a1ec3`） |
| 2026-12-24 | v0.1.0-poc | SPEC §19 server 群組容錯核心 server_group.py：多 client KV、成員證書驗證、epoch fencing、切換 rekey、KV/JSON canonical 編碼（`63a30a4`） |
| 2026-12-24 | v0.1.0-poc | README History 章節 + docs/CHANGELOG.md；修正狀態敘述與文件索引 |
| 2026-12-24 | v0.1.0-poc | SPEC §19 HiveMQ 真 broker 實測：presence/LWT+心跳+announce 接線、MqttConn will/keepalive、scripts/test_hivemq_server_group.py（15/15） |
| 2026-12-24 | v0.1.0-poc | README/docs 連結 PRODUCTION-PLAN 主副本（relay-market-api） |

| 2026-12-24 | v0.2.0-SNAPSHOT | KMP 骨架（Phase 4）：`kmp/` 模組化單一職責、JVM/Android/iOS targets、CI 三 job；未本機編譯，CI 驗證 |

| 2026-12-24 | v0.1.0-poc | Git 工作規則：fetch/pull 先行、不開分支（docs/git-workflow.md） |

| 2026-12-25 | v0.2.0-SNAPSHOT | 強韌性：錯誤分類/log/回傳、靜默吞錯清零、fuzz 316 零崩潰（docs/robustness-audit.md） |
| 2026-12-24 | v0.2.0-SNAPSHOT | KMP 修正：5 模組 android {} 改 extensions.configure<LibraryExtension>（無 RELAY_ANDROID 時 script 可編譯）、KvValidation regex escape 修正；本機不跑 gradle，CI 驗證 |

| 2026-12-24 | v0.2.0-SNAPSHOT | 怪異 HTTP 傳輸測試 390 筆（AEAD→拆解→真實重組）全過；Kotlin wire 格式修正 path/body_b64/pair array + KvValidation + 向量對照測試（docs/weird-http-transport-test.md） |

| 2026-12-24 | v0.2.0-SNAPSHOT | 怪異回應完整鏈路測試 519 筆（四段 AEAD+真實 socket+server 加工）全過；Kotlin ResponseProcessing + 向量對照（docs/weird-response-chain-test.md） |

| 2026-12-24 | v0.2.0-SNAPSHOT | 怪異回應鏈路雙層加密：加工 key 加密 body、client 傳輸加密、server 雙解，538 筆全過；Kotlin ProcessingBodyCipher + 向量（docs/weird-response-chain-test.md） |

| 2026-12-24 | v0.2.0-SNAPSHOT | Ktor 跨平台自動執行：processed KV 重組 post target、response KV 化（盲寫，CI 驗證） |

| 2026-12-28 | v0.2.0-SNAPSHOT | 怪異案例擴充：A 390→480（+90 smuggling 變體/注入/unicode 正規化/壓縮炸彈/超大數字/trailer/Expect/Upgrade/CONNECT/absolute-form/obs-text/重複 Content-Type）、B 538→605（+67）；全過；案例清單 docs/weird-request-response-cases.md |

完整紀錄見 [docs/CHANGELOG.md](docs/CHANGELOG.md)。

## KMP SDK（Phase 4）

`kmp/`：Kotlin Multiplatform + Ktor，core 五模組（platform/envelope/crypto/session/transport）。詳見 [docs/kmp.md](docs/kmp.md)。未本機編譯，CI 驗證。
- 2026-12-24 KMP CI blind fix: Android target gated by RELAY_ANDROID=1 (runner ANDROID_HOME no longer hijacks JVM/iOS jobs), Android/iOS jobs continue-on-error with SDK34 install, iOS job compiles Kotlin/Native instead of missing XCFramework task.
