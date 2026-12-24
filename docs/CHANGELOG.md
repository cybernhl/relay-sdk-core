# relay-sdk-core CHANGELOG

## v0.1.0-poc（2026-12-24）

- 2026-12-24：連結 PRODUCTION-PLAN 主副本（relay-market-api docs/PRODUCTION-PLAN.md），不複製內容

- 2026-12-24：SPEC §19 HiveMQ 真 broker 實測：presence/LWT+心跳+announce 接線、MqttConn will/keepalive、scripts/test_hivemq_server_group.py（15/15）

- 2026-12-24：README History 章節 + docs/CHANGELOG.md；修正狀態敘述與文件索引
- 2026-12-24：SPEC §19 server 群組容錯核心 server_group.py：多 client KV、成員證書驗證、epoch fencing、切換 rekey、KV/JSON canonical 編碼（`63a30a4`）
- 2026-12-24：補齊 .gitignore、LICENSE 佔位、SECURITY.md、CI workflow、版本 badge（`a6a1ec3`）
- 2026-12-24：PoC 拆分進 repo：common/peer/init_brokers/camouflage/cover_traffic 共用核心（`1c7335a`）
- 2026-12-24：初始骨架：README + docs/protocol.md（私有協定文件）（`f6384b9`）

> 本 repo 全程 private；授權方式待定（見 LICENSE 佔位）。
