# relay-sdk-core

[![CI](https://github.com/cybernhl/relay-sdk-core/actions/workflows/ci.yml/badge.svg)](https://github.com/cybernhl/relay-sdk-core/actions/workflows/ci.yml)

Version: `v0.1.0-poc`（PoC 階段，介面可能變更）

Shared SDK core — envelope, matching handshake, end-to-end encryption, session state machine and transport abstraction. Private.

SDK 共用核心：envelope、媒合交握、端到端加密、session 狀態機、傳輸抽象。私有

## 職責

私有共用核心：envelope、媒合交握、Ed25519/X25519/HKDF/ChaCha20-Poly1305、解密失敗零容忍、session 狀態機、傳輸抽象、備援驗簽與竄改回報。供 server/client SDK 共用，協定文件放本 repo。

## 與其他 repo 的關係

| Repo | 職責 |
|---|---|
| relay-market-web | 商城前端 |
| relay-market-api | 商城後端 |
| relay-init-gateway | 信令閘道 |
| relay-sdk-core | SDK 共用核心（私有） |
| relay-sdk-server | 加工端 SDK |
| relay-sdk-client | 執行端 SDK |

## 狀態

PoC 規劃中：機制已在本地 PoC 驗證，本 repo 為正式拆分骨架，尚未發布。

## 文件

見 [docs/](docs/README.md)。

## PoC 程式碼

`relay_sdk_core/`：common（envelope/Ed25519/X25519/HKDF/ChaCha20-Poly1305/hello/收據）、peer（媒合 session 狀態機）、init_brokers（bootstrap/備援驗簽）、camouflage（偽裝層）、cover_traffic（掩護分類）。server/client SDK 以 vendored 副本引用本核心，正式版改套件依賴。測試：`python3 tests/test_smoke.py`；偽裝示範：`python3 scripts/demo_camouflage.py`。
