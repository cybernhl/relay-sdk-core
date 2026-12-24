# relay-sdk-core KMP

Kotlin Multiplatform core. Modular, single-responsibility modules:

| Module | Responsibility |
|---|---|
| `:platform` | expect/actual: platform name, clock, CSPRNG |
| `:envelope` | Phase, KV payload, envelope, canonical JSON, base64 body |
| `:crypto` | Ed25519 identity, X25519 agreement, HKDF + ChaCha20-Poly1305 session cipher (interfaces; JVM actual via JDK, Android/iOS TODO Keystore/Secure Enclave or Rust/UniFFI) |
| `:session` | Session state machine, match outcome, txn dedupe |
| `:transport` | Transport abstraction + neutral errors; Ktor HTTP executor (JVM) |

Targets: JVM (jar), Android (AAR, enabled when ANDROID_HOME set), iOS x64/arm64/simulator (XCFramework via CI macOS).

Build (JDK 17):
```
./gradlew jvmTest publishToMavenLocal
ANDROID_HOME=... ./gradlew assembleRelease   # AAR
```

Python PoC in `../relay_sdk_core/` remains the behavior reference; its tests are the migration vectors.
