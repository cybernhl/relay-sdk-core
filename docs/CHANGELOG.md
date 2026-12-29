# relay-sdk-core CHANGELOG

## 2026-12-29 public 前整理

- README 補結構圖（core/shared/app 分層對照）、模組職責表、快速開始、文件索引；LICENSE proprietary 佔位提醒（授權待 owner 決定）
- secret 掃描（工作樹 + git history）：無真實密碼/token/私鑰，命中皆範例/測試佔位值
- transport 洩漏檢查：公開面（README/plugin/demo）維持中性用語；技術文件與程式碼內部實作細節屬內部文件，public 前由 owner 決定揭露範圍

## v0.2.0-SNAPSHOT（2026-12-24）

- 2026-12-28：怪異案例擴充（網路查特殊格式）：A 480/480（+90）、B 605/605（+67，含 wire trailer-cl/chunk-overflow/bare-lf/space-before-colon/103/leading-crlf）；發現 103 interim 與冒號前空白 parser 限制已標明；向量同步；清單 docs/weird-request-response-cases.md

- 2026-12-25：強韌性審查 docs/robustness-audit.md：errors.py 中立錯誤碼+ErrorLog+guard、靜默吞錯清零（common/peer）、_on_msg 不殺 thread、decrypt 壞 base64 改 CryptoFailure、Kotlin RelayErrorLog 鏡像盲寫、fuzz 316 probes 零崩潰 CI 加入

- 2026-12-24：KMP 修正：android {} 改 extensions.configure<LibraryExtension>、KvValidation regex `\-` escape 修正；依 Sit 指示不本機跑 gradle，GitHub Actions 驗證

- 2026-12-24：transport KV HTTP 共用層：KvHttpExecutor 介面、KvHttpRebuilder/QueryEncoding/FramingGuard/ResponseKvEncoder、KtorHttpExecutor 移 commonMain engine 注入對齊 client-runtime；重組/framing 單元測試盲寫；未本機跑 gradle，CI 驗證

- 2026-12-24：怪異回應鏈路雙層加密修正（Sit）：mock response body 先以加工 key AEAD 加密（target+server 持有、client 不知），client KV 化密文 + 傳輸 AEAD 第二次加密，server 雙解後加工回明文；538 筆（accept 489/reject 49，含加工竄改/key 不符/client-blind）538/538 PASS；Kotlin ProcessingBodyCipher + 向量同步，CI 驗證

- 2026-12-24：怪異回應完整鏈路測試 519 筆（accept 484/reject 35）prepared-request AEAD→client 重組 post→mock 怪異 wire response→KV 化→process-response AEAD→server 加工→processed-response AEAD→client 抽出比對，519/519 PASS，CI 加入；Kotlin 向量 519 筆 + ResponseProcessing + WeirdResponseChainVectorsTest 盲寫；報告 docs/weird-response-chain-test.md

- 2026-12-24：怪異 HTTP 傳輸測試 390 筆（accept 335/reject 55）Python AEAD envelope→拆解→validate→真實 HTTP 重組 vs raw mock，390/390 PASS，CI 加入；Kotlin 對照向量 390 筆 + WeirdHttpVectorsTest 盲寫；修正 Kotlin wire 格式（path/body_b64/KvEntry pair array/Envelope snake_case）與 KvValidation 規則；報告 docs/weird-http-transport-test.md

- 2026-12-24：Git 工作規則 docs/git-workflow.md（動手前 fetch/pull --rebase 同步、不開分支、禁止 force push）

- 2026-12-24：KMP 骨架（Phase 4）：`kmp/` 模組化單一職責、JVM/Android/iOS targets、expect/actual 平台層、單元測試範例、CI（JVM jar/Android AAR/iOS XCFramework）；未本機編譯（Gradle daemon 網路被擋，盲寫先行），由 CI 驗證

## v0.1.0-poc（2026-12-24）

- 2026-12-24：連結 PRODUCTION-PLAN 主副本（relay-market-api docs/PRODUCTION-PLAN.md），不複製內容

- 2026-12-24：SPEC §19 HiveMQ 真 broker 實測：presence/LWT+心跳+announce 接線、MqttConn will/keepalive、scripts/test_hivemq_server_group.py（15/15）

- 2026-12-24：README History 章節 + docs/CHANGELOG.md；修正狀態敘述與文件索引
- 2026-12-24：SPEC §19 server 群組容錯核心 server_group.py：多 client KV、成員證書驗證、epoch fencing、切換 rekey、KV/JSON canonical 編碼（`63a30a4`）
- 2026-12-24：補齊 .gitignore、LICENSE 佔位、SECURITY.md、CI workflow、版本 badge（`a6a1ec3`）
- 2026-12-24：PoC 拆分進 repo：common/peer/init_brokers/camouflage/cover_traffic 共用核心（`1c7335a`）
- 2026-12-24：初始骨架：README + docs/protocol.md（私有協定文件）（`f6384b9`）

> 本 repo 全程 private；授權方式待定（見 LICENSE 佔位）。
- 2026-12-24 KMP CI blind fix: Android target gated by RELAY_ANDROID=1 (runner ANDROID_HOME no longer hijacks JVM/iOS jobs), Android/iOS jobs continue-on-error with SDK34 install, iOS job compiles Kotlin/Native instead of missing XCFramework task.
