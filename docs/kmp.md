# KMP SDK 骨架（Phase 4）

`kmp/` 為 Kotlin Multiplatform + Ktor 專案，模組化單一職責：core 五模組（platform/envelope/crypto/session/transport）。

- Targets：JVM（jar）、Android（AAR，`ANDROID_HOME` 設定時啟用）、iOS x64/arm64/simulator（XCFramework 由 CI macOS 建）
- 版本：Kotlin 2.0.21、Ktor 3.0.3、AGP 8.7.3、Gradle 8.11.1、JDK 17
- 加密：Ed25519/X25519/HKDF-SHA256/ChaCha20-Poly1305，不用 RSA；解密失敗零容忍
- expect/actual 平台層：platform（名稱/時鐘/CSPRNG）、crypto（JVM 用 JDK 內建實作；Android/iOS 待 Keystore/Secure Enclave 或 Rust core 經 UniFFI）
- Python PoC 為行為對照，PoC tests 為遷移向量

## 驗證狀態

**未本機編譯**：開發機 Gradle daemon 連 127.0.0.1 被擋，依 Sit 指示盲寫先行、不觸發 Gradle 網路請求。
由 GitHub Actions `kmp-ci.yml` 驗證：JVM test+jar、Android AAR、iOS XCFramework 三 job。
gradle-wrapper.jar 待 CI 或可正常跑 Gradle 的機器產生（`gradle wrapper`），CI 以 setup-gradle 提供 Gradle。

## KV HTTP 自動執行（transport 共用層）

`transport` commonMain 提供跨平台共用件，client-runtime 以 allowlist 包裝使用：

- `KvHttpExecutor`：processed KV -> target -> response KV 介面
- `KvHttpRebuilder` / `QueryEncoding`：KV 重組（query 編碼保序保重複、headers pair-array、body_b64 解碼）
- `FramingGuard`：framing 檢查（CL/TE 不來自 KV、CL+TE/重複 CL/204-304 帶 body/非 final status 拒絕）
- `ResponseKvEncoder`：wire response KV 化（pair-array 保重複、Set-Cookie 不合併、body 原 bytes）
- `KtorHttpExecutor`：Ktor common 執行，engine 注入（CIO/Darwin/Mock），不跟 redirect、錯誤 status 不 throw
