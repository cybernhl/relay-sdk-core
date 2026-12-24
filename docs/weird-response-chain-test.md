# SDK 怪異回應完整鏈路測試（2026-12-24）

## 方法

519 筆案例（accept 484 / reject 35），每筆走完整兩段加工鏈路，
真 socket + 真 AEAD（Ed25519 簽章 + X25519/HKDF/ChaCha20-Poly1305），
同一 session 連續 seq：

1. server 組 KV request → AEAD `prepared-request` → client 解密拆解
2. client 驗證後重組真實 HTTP post → raw mock target
   （mock 擷取的 method/target/headers/body 必須等於 prepared KV）
3. mock 回怪異 wire response → client 以 http.client 讀取
4. client 嚴格檢查 framing/status，KV 化（剝 framing/hop-by-hop，
   pair array 保留順序與重複）→ AEAD `process-response` →
   server 解密（與 client 讀到的 status/headers/body 逐項比對）
5. server 加工（`processing.py`：add-header / json-mark / none）
   → KV → AEAD `processed-response` → client 解密抽出，
   與預期加工結果逐項比對（status/headers/body）

案例組成：既有 390 筆的 response 部分重用、request 怪異
header/body 轉 response 方向、status sweep（200–599 抽樣 + 拒絕
101/199/600/999）、wire framing（chunked/extension/trailer、
close-delimited、gzip 原樣、dup-CL、CL+TE、truncated、bad-chunk、
extra-junk、interim 100、HEAD、204 帶 CL）、真實怪異回應 header
（Set-Cookie Expires 逗號、Link、Warning、Content-Disposition
RFC 5987、Vary 多行、latin-1 值、4000 字 header、50 header）、
JSON/binary 回應、AEAD 竄改（process/processed 兩方向各 6 筆）。

## 結果

- Python：**519/519 PASS**（`python tests/test_weird_response_chain.py`，
  CI 已加入；既有 390 筆 suite 同步重跑 390/390）
- Reject 分佈：client-validate 16、client-read 7、
  aead-process 6、aead-processed 6，皆停在預期階段
- Kotlin：向量 `weird-response-chain-vectors.json`（519 筆，含
  expected_processed）放 envelope commonTest + jvmTest resources；
  `ResponseProcessing.kt` 鏡像加工邏輯，
  `WeirdResponseChainVectorsTest` 盲寫對照（decode→validate→
  processing 比對；json-mark 語意比對，浮點格式差異容忍），
  CI 驗證，未本機跑 gradle

## 發現與規則定版

1. **CL+TE 兩層防線**：body 非 chunked 時 parser 先以
   IncompleteRead 拒絕；body 正確 chunked 時 parser 會放行，
   必須由 client-validate 層檢查 framing 組合才擋得住——
   只靠 HTTP library 不夠，KV 化前必須自己查。
2. **dup-CL / 204·304 帶 CL>0 / 非 final status**：parser 多半
   照單全收（204 body 直接丟棄），嚴格 client 必須在 KV 化前
   檢查並拒絕，否則加工端看到的與 target 實際送的不同。
3. **chunked extension/trailer、interim 100、close-delimited、
   extra-junk**：parser 正確處理，KV 只帶 dechunk 後 body，
   不回加 Transfer-Encoding；trailer 不進 KV（已知取捨）。
4. **gzip 不解壓**：Content-Encoding 原樣保留、body 為壓縮
   bytes 進 KV，加工端 add-header 不碰 body 時全程無損；
   json-mark 對非 JSON-object（含 gzip）自動不改 body。
5. **json-mark 會正規化 JSON**：重複 key 折疊、大數/浮點
   重新格式化、NaN/Infinity 被 Python 寫回非標準 JSON——
   加工端改 JSON 必須意識到這是語意加工而非 byte 保留，
   需要 byte-identical 時用 add-header/none。
6. **AEAD 竄改零容忍**：process/processed 任一方向翻 1 byte
   即 CryptoFailure，鏈路中止、不產出加工結果（SPEC §16）。
7. **header 值 OWS 正規化**：wire 上 trailing tab/space 被
   parser 吃掉，KV 拿到的是 trim 後的值；預期比對以 trim
   後為準，加工端不應依賴尾隨空白語意。

## 檔案（模組化單一職責）

- `tests/weird_http/response_cases.py` 鏈路案例生成
- `tests/weird_http/processing.py` server 加工範例
- `tests/weird_http/chain.py` 四段鏈路 harness + raw mock
- `tests/test_weird_response_chain.py` runner
- `scripts/generate_chain_vectors.py` 向量產生
- `kmp/envelope/.../ResponseProcessing.kt` Kotlin 加工對照
- `kmp/envelope/src/jvmTest/.../WeirdResponseChainVectorsTest.kt`
