# SDK 傳輸怪異 HTTP 測試（2026-12-24）

## 方法

390 筆案例（accept 335 / reject 55），每筆走完整真實路徑：
KV payload（headers/query 為 `[key,value]` pair array、body base64）→
Ed25519 簽章 + X25519/HKDF/ChaCha20-Poly1305 AEAD envelope →
解密拆解 → 重組驗證 → `http.client` 重建真實 HTTP →
raw socket mock target 原始解析比對 method/target/headers/body。
Response 案例反向：mock 回 KV status/headers/body，client 讀回比對。

案例來源：RFC 9110/9112 邊界（重複欄位、Set-Cookie 不可逗號合併、
obs-fold 棄用、CR/LF/NUL 無效、framing 歧義=smuggling）與真實 API
怪異形狀（重複 header/query、大小寫、空值、unicode/emoji、控制字元、
引號反斜線換行、超長 URL/query/header、binary 全 byte、gzip、chunked
dechunk 後、204/301/404/500、JSON 巢狀/大數/浮點/重複 key、form/
multipart、cookie 多值、Set-Cookie expires 逗號、百分號編碼、null byte）。

## 結果

- Python：**390/390 PASS**（`python tests/test_weird_http.py`，CI 已加入）
- Kotlin：向量 `weird-http-vectors.json`（390 筆）放 envelope
  commonTest + jvmTest resources，`WeirdHttpVectorsTest` 盲寫對照
  （decode→pair/body fidelity→KvValidation verdict），CI 驗證，未本機跑 gradle

## 發現的拆解問題與修正

1. **三種 KV 格式並存（最嚴重）**：Python 主流程 headers 是 dict
   `{name:[values]}`（大小寫不同視為不同 key、順序靠 dict）、
   server_group 是 pair array、Kotlin KvEntry 是物件
   `{"name":..,"value":..}` 且欄位名 `url`/`bodyB64` 與 Python
   `path`/`body_b64` 不同——Kotlin 直接 decode Python payload 會全錯。
   修正：Kotlin 改 `@SerialName("path"/"body_b64")`、KvEntry 自訂
   serializer 為 pair array、Envelope 全欄位 snake_case。主流程 dict
   格式待統一為 pair array（follow-up，未在本批動主流程）。
2. **Framing header 不可來自 KV**：Content-Length/Transfer-Encoding
   重複或並存是 smuggling 歧義；重組時一律拒絕、長度由 body 重算。
   chunked 回應在 client 端 dechunk 後 KV 只帶 body，不回加 TE。
3. **Set-Cookie 不可逗號合併**：Expires 含逗號，pair array 天然保留
   多行；dict/join 做法會損壞（本批以 pair array 驗證通過）。
4. **Leading whitespace 值重組會被吃掉**：`" padded"` 上線後 parser
   去 OWS，值變形；嚴格拒絕（obs-fold 同理）。
5. **非 latin-1 header 值**（中文/emoji）KV 可完整傳輸，但重建 HTTP
   無法原樣上線，必須由加工端先編碼；驗證層拒絕而非靜默損壞。
6. **204/304 帶 body、1xx 當最終回應**：拒絕。
7. **Query flag 無 `=`**（`?a&b=1`）pair array 表示為 `["a",""]`，
   重組為 `a=`，語意多數等價但非 byte-identical，已知限制。
8. **Hop-by-hop header**（Connection/Keep-Alive/Upgrade 等）重組時剝除，
   不轉發。

## 檔案（模組化單一職責）

- `tests/weird_http/cases.py` 案例生成
- `tests/weird_http/validate.py` 重組驗證規則
- `tests/weird_http/harness.py` AEAD+真實重組+mock target
- `tests/test_weird_http.py` runner
- `scripts/generate_weird_vectors.py` 向量產生
- `kmp/envelope/.../KvValidation.kt` Kotlin 對照規則
- `kmp/envelope/src/jvmTest/.../WeirdHttpVectorsTest.kt` 向量測試

> 2026-12-28 擴充至 480 筆（+90），清單見 weird-request-response-cases.md。
