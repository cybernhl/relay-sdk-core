# 怪異 request / response 案例清單（Sit 查閱版）

日期：2026-12-28。來源：relay-sdk-core `tests/weird_http/cases.py`、`response_cases.py` 與向量 JSON。

## 總覽

| 套件 | 筆數 | accept | reject | 驗證方式 |
|---|---:|---:|---:|---|

| A 傳輸拆解（原 390） | 480 | 394 | 86 | KV→AEAD→拆解→validate→真 HTTP 重組 vs raw mock |
| B 完整回應鏈（原 538） | 605 | 552 | 53 | server KV→client 重組 post→mock 怪異回應→KV 化→server 雙解加工→client 抽出 |

**2026-12-28 新增**：A +90 筆（390→480）、B +67 筆（538→605，含 A 新增案例自動轉 response 方向 + wire 變體 7 筆）。全部跑測通過才列入：A 480/480、B 605/605。

## 雙層加密鏈路（B 套件每筆）

1. server 組 KV request（headers/query 為 `[key,value]` pair array 保序保重複、body base64）→ AEAD `prepared-request` → client 解密拆解
2. client 驗證後重組真實 HTTP post → mock target（擷取必須等於 prepared KV）
3. mock 回怪異 wire response，**body 本身以加工 key AEAD 加密**（`X-Body-Encryption: chacha20poly1305-processing-v1`，加工 key 只有 target+server 持有）
4. client 不知加工 key：嚴格檢查 framing/status，KV 化密文 → AEAD `process-response`（**第二次加密**）
5. server **雙解**（先傳輸層、再加工層）→ 加工（add-header/json-mark/none）→ AEAD `processed-response` → client 抽出明文比對
6. 任一層竄改/key 不符 → 中止，不產出結果（零容忍）

## 判定原則

- **accept**：KV 無損傳輸且可重組真 HTTP，mock 收到/回傳逐項一致
- **reject**：拆解或重組會歧義/注入/損壞，嚴格拒絕而非靜默修正（framing 歧義、CR/LF/NUL、非 token header 名、非 latin-1 header 值、204/304 帶 body、非 final status、absolute/authority-form path）
- **保留但標風險**：重複 Content-Type/Host、Transfer_Encoding 仿冒名、fragment path、未知 Content-Encoding——傳輸層原樣保留，target/下游決定，文件明標

## 已知缺口（誠實標明）

- `103 Early Hints`：Python http.client 當 final 回傳，嚴格 validate 拒絕；正式 engine 必須跳 interim 1xx，Ktor 行為待驗
- 冒號前空白（`X-Bad : v`）：parser 先正規化成 `X-Bad`，client-validate 看不到原形（KV 側同形狀有拒絕案例）
- leading CRLF：http.client BadStatusLine 拒絕（RFC 建議忽略一行）
- trailer 內容不進 KV（只驗不重框）；query flag 無 `=` 重組為 `a=` 非 byte-identical
- json-mark 是語意加工（重複 key 折疊、浮點重格式化）；byte-identical 用 add-header/none
- 壓縮 body 不解壓（gzip bomb 形狀只傳壓縮 bytes）；加工端若解壓必須設上限


## A. 傳輸拆解案例（480 筆）

| 分類 | 筆數 | accept | reject | 說明 |
|---|---:|---:|---:|---|
| `dup-header` | 12 | 12 | 0 | 重複 header 大小寫混合 |
| `header-name` | 19 | 19 | 0 | 合法 token 特殊字元 header 名 |
| `header-value` | 29 | 29 | 0 | header 值特殊字元/latin-1/超長 |
| `header-value-reject` | 18 | 0 | 18 | 控制字元/CRLF/非 latin-1/obs-fold 值拒絕 |
| `header-name-reject` | 12 | 0 | 12 | 非法 header 名拒絕 |
| `cookie` | 12 | 12 | 0 | Cookie 多值/空值/多行 |
| `set-cookie` | 10 | 10 | 0 | Set-Cookie Expires 逗號不可合併 |
| `dup-query` | 15 | 15 | 0 | 重複 query key |
| `query` | 15 | 14 | 1 | query 特殊字元/空 key/超長 |
| `path` | 17 | 17 | 0 | path 百分號/分號/超長/深層 |
| `path-reject` | 11 | 0 | 11 | 空格/中文/壞百分號/NUL path 拒絕 |
| `method` | 15 | 12 | 3 | 標準+自訂 method |
| `body` | 13 | 13 | 0 | binary/空/全 byte/64KB body |
| `body-gzip` | 1 | 1 | 0 | gzip body 原樣 |
| `json-body` | 21 | 21 | 0 | JSON 大數/巢狀/重複 key/NaN/壞 JSON（不解析） |
| `form` | 8 | 8 | 0 | form-urlencoded 怪形狀 |
| `multipart` | 2 | 2 | 0 | multipart binary 附件 |
| `framing-reject` | 6 | 0 | 6 | CL/TE framing 歧義拒絕 |
| `hop-by-hop` | 2 | 2 | 0 | Connection/Keep-Alive/Upgrade 剝除 |
| `chunked-note` | 1 | 1 | 0 | chunked dechunk 後不回加 TE |
| `status` | 22 | 22 | 0 | 各種 status+Location |
| `status-reject` | 4 | 0 | 4 | 204/304 帶 body、1xx、999 拒絕 |
| `auth` | 5 | 5 | 0 | Authorization/WWW-Authenticate 各形狀 |
| `mixed` | 20 | 20 | 0 | 綜合真實 API 形狀 |
| `bulk-header` | 30 | 30 | 0 | 20 個 header 大量 |
| `bulk-response` | 30 | 30 | 0 | 大量 response+Set-Cookie |
| `fuzz-body` | 40 | 40 | 0 | 隨機 binary body |
| `smuggling-reject` | 19 | 0 | 19 | TE/CL 混淆變體（TE.TE/CL.TE 家族）拒絕 |
| `smuggling-lookalike` | 4 | 4 | 0 | Transfer_Encoding 等仿冒名（plain header，文件標風險） |
| `header-injection` | 8 | 2 | 6 | CRLF/unicode 行分隔注入 |
| `unicode-norm` | 14 | 13 | 1 | NFC/NFD/Kelvin/連字/overlong 百分號不做正規化 |
| `compression` | 7 | 7 | 0 | gzip bomb 形狀/巢狀/未知編碼不解壓 |
| `huge-number` | 7 | 7 | 0 | JSON/ header/query 超大數字不解析 |
| `trailer` | 2 | 2 | 0 | Trailer 宣告 hop-by-hop 剝除 |
| `expect` | 3 | 3 | 0 | Expect 100-continue/未知 |
| `upgrade` | 3 | 2 | 1 | Upgrade websocket/h2c、101 拒絕 |
| `connect-form` | 1 | 1 | 0 | CONNECT method |
| `target-form-reject` | 4 | 0 | 4 | authority/asterisk/absolute-form 拒絕 |
| `target-form` | 8 | 8 | 0 | //host、fragment、反斜線等 opaque path |
| `obs-text` | 5 | 5 | 0 | 0x80-0xFF obs-text 值 |
| `dup-singleton` | 5 | 5 | 0 | 重複 Content-Type/Host/Authorization 保留 |

### 每類範例（原始格式）


#### `dup-header`（12 筆）

- `dup-header-001` **accept** request
  - `POST /echo` query=[] headers=[['X-Dup', 'v0'], ['X-Dup', 'w0'], ['x-dup', 'z0']] body='b0'
- `dup-header-002` **accept** request
  - `POST /echo` query=[] headers=[['X-Dup', 'v1'], ['X-Dup', 'w1'], ['x-dup', 'z1']] body='b1'
- `dup-header-003` **accept** request
  - `POST /echo` query=[] headers=[['X-Dup', 'v2'], ['X-Dup', 'w2'], ['x-dup', 'z2']] body='b2'

#### `header-name`（19 筆）

- `header-name-013` **accept** request
  - `POST /echo` query=[] headers=[['X-CASE', '1']] body=(empty)
- `header-name-014` **accept** request
  - `POST /echo` query=[] headers=[['x-case', '1']] body=(empty)
- `header-name-015` **accept** request
  - `POST /echo` query=[] headers=[['X-CaSe', '1']] body=(empty)

#### `header-value`（29 筆）

- `header-value-032` **accept** request
  - `POST /echo` query=[] headers=[['X-V', '']] body=(empty)
- `header-value-033` **accept** request
  - `POST /echo` query=[] headers=[['X-V', 'a,b,c']] body=(empty)
- `header-value-034` **accept** request
  - `POST /echo` query=[] headers=[['X-V', 'a;b;c']] body=(empty)

#### `header-value-reject`（18 筆）

- `header-value-reject-061` **reject** request
  - `POST /echo` query=[] headers=[['X-V', ' ']] body=(empty)
- `header-value-reject-062` **reject** request
  - `POST /echo` query=[] headers=[['X-V', '  padded  ']] body=(empty)
- `header-value-reject-063` **reject** request
  - `POST /echo` query=[] headers=[['X-V', 'line1\nline2']] body=(empty)

#### `header-name-reject`（12 筆）

- `header-name-reject-079` **reject** request
  - `POST /echo` query=[] headers=[['X Bad', '1']] body=(empty)
- `header-name-reject-080` **reject** request
  - `POST /echo` query=[] headers=[['X:Bad', '1']] body=(empty)
- `header-name-reject-081` **reject** request
  - `POST /echo` query=[] headers=[['X\tBad', '1']] body=(empty)

#### `cookie`（12 筆）

- `cookie-091` **accept** request
  - `POST /echo` query=[] headers=[['Cookie', 'a=0; b=x0; c=']] body=(empty)
- `cookie-092` **accept** request
  - `POST /echo` query=[] headers=[['Cookie', 'a=1; b=x1; c=']] body=(empty)
- `cookie-093` **accept** request
  - `POST /echo` query=[] headers=[['Cookie', 'a=2; b=x2; c=']] body=(empty)

#### `set-cookie`（10 筆）

- `set-cookie-101` **accept** response
  - `HTTP/1.1 200` headers=[['Set-Cookie', 's=0; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=0; Max-Age=3600; HttpOnly']] body='ok'
- `set-cookie-102` **accept** response
  - `HTTP/1.1 200` headers=[['Set-Cookie', 's=1; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=1; Max-Age=3600; HttpOnly']] body='ok'
- `set-cookie-103` **accept** response
  - `HTTP/1.1 200` headers=[['Set-Cookie', 's=2; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=2; Max-Age=3600; HttpOnly']] body='ok'

#### `dup-query`（15 筆）

- `dup-query-113` **accept** request
  - `POST /echo` query=[['a', '0'], ['a', '1'], ['b', '']] headers=[] body=(empty)
- `dup-query-114` **accept** request
  - `POST /echo` query=[['a', '1'], ['a', '2'], ['b', '']] headers=[] body=(empty)
- `dup-query-115` **accept** request
  - `POST /echo` query=[['a', '2'], ['a', '3'], ['b', '']] headers=[] body=(empty)

#### `query`（15 筆）

- `query-140` **reject** request
  - `POST /echo` query=[['a', 'line\nbreak']] headers=[] body=(empty)
- `query-128` **accept** request
  - `POST /echo` query=[['q', 'a b']] headers=[] body=(empty)
- `query-129` **accept** request
  - `POST /echo` query=[['q', 'a+b']] headers=[] body=(empty)

#### `path`（17 筆）

- `path-143` **accept** request
  - `POST /` query=[] headers=[] body=(empty)
- `path-144` **accept** request
  - `POST /a/b/c` query=[] headers=[] body=(empty)
- `path-145` **accept** request
  - `POST /a%20b` query=[] headers=[] body=(empty)

#### `path-reject`（11 筆）

- `path-reject-160` **reject** request
  - `POST /a b` query=[] headers=[] body=(empty)
- `path-reject-161` **reject** request
  - `POST /中文` query=[] headers=[] body=(empty)
- `path-reject-162` **reject** request
  - `POST /😀` query=[] headers=[] body=(empty)

#### `method`（15 筆）

- `method-183` **reject** request
  - `GE T /echo` query=[] headers=[] body=(empty)
- `method-171` **accept** request
  - `GET /echo` query=[] headers=[] body=(empty)
- `method-172` **accept** request
  - `POST /echo` query=[] headers=[] body='x'

#### `body`（13 筆）

- `body-186` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/octet-stream']] body=(empty)
- `body-187` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/octet-stream']] body='x'
- `body-188` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/octet-stream']] body='hello world'

#### `body-gzip`（1 筆）

- `body-gzip-199` **accept** request
  - `POST /echo` query=[] headers=[['Content-Encoding', 'gzip']] body=<binary 39B head=1f8b0800dd5e316b02ffcb48cdc9c95748afca2cc818658d>

#### `json-body`（21 筆）

- `json-body-200` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":1e400}'
- `json-body-201` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":9007199254740993}'
- `json-body-202` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":0.1}'

#### `form`（8 筆）

- `form-221` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/x-www-form-urlencoded']] body='a=1&b=2'
- `form-222` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/x-www-form-urlencoded']] body='a=&b'
- `form-223` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/x-www-form-urlencoded']] body='a'

#### `multipart`（2 筆）

- `multipart-229` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'multipart/form-data; boundary=BOUND']] body='--BOUND\r\nContent-Disposition: form-data; name="f"; filename="a.txt"\r\nContent-Type: text/plain\r\n\r\nfile-content\r\n--BOUND--\r\n'
- `multipart-230` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'multipart/form-data; boundary=B']] body=<binary 314B head=2d2d420d0a436f6e74656e742d446973706f736974696f6e>

#### `framing-reject`（6 筆）

- `framing-reject-231` **reject** request
  - `POST /echo` query=[] headers=[['Content-Length', '5']] body='hello'
- `framing-reject-232` **reject** request
  - `POST /echo` query=[] headers=[['Content-Length', '5'], ['Content-Length', '6']] body='hello'
- `framing-reject-233` **reject** request
  - `POST /echo` query=[] headers=[['Content-Length', '5'], ['content-length', '5']] body='hello'

#### `hop-by-hop`（2 筆）

- `hop-by-hop-237` **accept** request — hop-by-hop stripped on reconstruct
  - `POST /echo` query=[] headers=[['Connection', 'keep-alive'], ['Keep-Alive', 'timeout=5'], ['X-Real', '1']] body=(empty)
- `hop-by-hop-238` **accept** request
  - `POST /echo` query=[] headers=[['Connection', 'close'], ['Upgrade', 'h2c']] body=(empty)

#### `chunked-note`（1 筆）

- `chunked-note-239` **accept** response — target chunked response arrives dechunked; KV must not re-add TE
  - `HTTP/1.1 200` headers=[] body='dechunked-body'

#### `status`（22 筆）

- `status-240` **accept** response
  - `HTTP/1.1 200` headers=[] body='status-200'
- `status-241` **accept** response
  - `HTTP/1.1 201` headers=[] body='status-201'
- `status-242` **accept** response
  - `HTTP/1.1 202` headers=[] body='status-202'

#### `status-reject`（4 筆）

- `status-reject-262` **reject** response
  - `HTTP/1.1 204` headers=[] body='nope'
- `status-reject-263` **reject** response
  - `HTTP/1.1 304` headers=[] body='nope'
- `status-reject-264` **reject** response
  - `HTTP/1.1 100` headers=[] body=(empty)

#### `auth`（5 筆）

- `auth-266` **accept** request
  - `POST /echo` query=[] headers=[['Authorization', 'Bearer abc.def.ghi']] body=(empty)
- `auth-267` **accept** request
  - `POST /echo` query=[] headers=[['Authorization', 'Basic dXNlcjpwYXNz']] body=(empty)
- `auth-268` **accept** request
  - `POST /echo` query=[] headers=[['Authorization', 'Bearer ']] body=(empty)

#### `mixed`（20 筆）

- `mixed-271` **accept** request
  - `POST /api/v0/items/0` query=[['page', '0'], ['tag', 'a'], ['tag', 'b']] headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-0'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body='{"i": 0, "s": "\\u503c"}'
- `mixed-272` **accept** request
  - `PUT /api/v1/items/1` query=[['page', '1'], ['tag', 'a'], ['tag', 'b']] headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-1'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body='{"i": 1, "s": "\\u503c\\u503c"}'
- `mixed-273` **accept** request
  - `PATCH /api/v2/items/2` query=[['page', '2'], ['tag', 'a'], ['tag', 'b']] headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-2'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body='{"i": 2, "s": "\\u503c\\u503c\\u503c"}'

#### `bulk-header`（30 筆）

- `bulk-header-291` **accept** request
  - `POST /echo` query=[] headers=[['X-H-0', 'v0-0'], ['X-H-1', 'v1-0'], ['X-H-2', 'v2-0'], ['X-H-3', 'v3-0'], ['X-H-4', 'v4-0'], ['X-H-5', 'v5-0'], ['X-H-6', 'v6-0'], ['X-H-7', 'v7-0'], ['X-H-8', 'v8-0'], ['X-H-9', 'v9-0'], ['X-H-10', 'v10-0'], ['X-H-11', 'v11-0'], ['X-H-12', 'v12-0'], ['X-H-13', 'v13-0'], ['X-H-14', 'v14-0'], ['X-H-15', 'v15-0'], ['X-H-16', 'v16-0'], ['X-H-17', 'v17-0'], ['X-H-18', 'v18-0'], ['X-H-19', 'v19-0']] body='bulk-0'
- `bulk-header-292` **accept** request
  - `POST /echo` query=[] headers=[['X-H-0', 'v0-1'], ['X-H-1', 'v1-1'], ['X-H-2', 'v2-1'], ['X-H-3', 'v3-1'], ['X-H-4', 'v4-1'], ['X-H-5', 'v5-1'], ['X-H-6', 'v6-1'], ['X-H-7', 'v7-1'], ['X-H-8', 'v8-1'], ['X-H-9', 'v9-1'], ['X-H-10', 'v10-1'], ['X-H-11', 'v11-1'], ['X-H-12', 'v12-1'], ['X-H-13', 'v13-1'], ['X-H-14', 'v14-1'], ['X-H-15', 'v15-1'], ['X-H-16', 'v16-1'], ['X-H-17', 'v17-1'], ['X-H-18', 'v18-1'], ['X-H-19', 'v19-1']] body='bulk-1'
- `bulk-header-293` **accept** request
  - `POST /echo` query=[] headers=[['X-H-0', 'v0-2'], ['X-H-1', 'v1-2'], ['X-H-2', 'v2-2'], ['X-H-3', 'v3-2'], ['X-H-4', 'v4-2'], ['X-H-5', 'v5-2'], ['X-H-6', 'v6-2'], ['X-H-7', 'v7-2'], ['X-H-8', 'v8-2'], ['X-H-9', 'v9-2'], ['X-H-10', 'v10-2'], ['X-H-11', 'v11-2'], ['X-H-12', 'v12-2'], ['X-H-13', 'v13-2'], ['X-H-14', 'v14-2'], ['X-H-15', 'v15-2'], ['X-H-16', 'v16-2'], ['X-H-17', 'v17-2'], ['X-H-18', 'v18-2'], ['X-H-19', 'v19-2']] body='bulk-2'

#### `bulk-response`（30 筆）

- `bulk-response-321` **accept** response
  - `HTTP/1.1 200` headers=[['X-R', '0'], ['Set-Cookie', 'a=0; Path=/']] body=<binary 200B head=000102030405060708090a0b0c0d0e0f1011121314151617>
- `bulk-response-322` **accept** response
  - `HTTP/1.1 201` headers=[['X-R', '1'], ['Set-Cookie', 'a=1; Path=/']] body=<binary 200B head=0102030405060708090a0b0c0d0e0f101112131415161718>
- `bulk-response-323` **accept** response
  - `HTTP/1.1 202` headers=[['X-R', '2'], ['Set-Cookie', 'a=2; Path=/']] body=<binary 200B head=02030405060708090a0b0c0d0e0f10111213141516171819>

#### `fuzz-body`（40 筆）

- `fuzz-body-351` **accept** request
  - `POST /echo` query=[] headers=[['X-Fuzz', '0']] body=(empty)
- `fuzz-body-352` **accept** request
  - `POST /echo` query=[] headers=[['X-Fuzz', '1']] body=<binary 13B head=1f30415263748596a7b8c9daeb>
- `fuzz-body-353` **accept** request
  - `POST /echo` query=[] headers=[['X-Fuzz', '2']] body=<binary 26B head=3e4f60718293a4b5c6d7e8f90a1b2c3d4e5f708192a3b4c5>

#### `smuggling-reject`（19 筆）

- `smuggling-reject-391` **reject** request — framing ambiguity must reject
  - `POST /echo` query=[] headers=[['Transfer-Encoding', 'xchunked']] body='hello'
- `smuggling-reject-392` **reject** request — framing ambiguity must reject
  - `POST /echo` query=[] headers=[['Transfer-Encoding', 'chunked\x0b']] body='hello'
- `smuggling-reject-393` **reject** request — framing ambiguity must reject
  - `POST /echo` query=[] headers=[['Transfer-Encoding', 'chunked\x0c']] body='hello'

#### `smuggling-lookalike`（4 筆）

- `smuggling-lookalike-410` **accept** request — lookalike name: plain header here; some downstream parsers normalize _/- (documented risk)
  - `POST /echo` query=[] headers=[['Transfer_Encoding', 'chunked']] body='hello'
- `smuggling-lookalike-411` **accept** request — lookalike name: plain header here; some downstream parsers normalize _/- (documented risk)
  - `POST /echo` query=[] headers=[['Content_Length', '5']] body='hello'
- `smuggling-lookalike-412` **accept** request — lookalike name: plain header here; some downstream parsers normalize _/- (documented risk)
  - `POST /echo` query=[] headers=[['X-Transfer-Encoding', 'chunked']] body='hello'

#### `header-injection`（8 筆）

- `header-injection-414` **reject** request — CRLF/unicode line separators reject; %-encoded and NEL obs-text are inert bytes
  - `POST /echo` query=[] headers=[['X-V', 'a\r\nSet-Cookie: evil=1']] body=(empty)
- `header-injection-415` **reject** request — CRLF/unicode line separators reject; %-encoded and NEL obs-text are inert bytes
  - `POST /echo` query=[] headers=[['X-V', 'a\nLocation: /evil']] body=(empty)
- `header-injection-416` **reject** request — CRLF/unicode line separators reject; %-encoded and NEL obs-text are inert bytes
  - `POST /echo` query=[] headers=[['X-V', 'a\rb']] body=(empty)

#### `unicode-norm`（14 筆）

- `unicode-norm-435` **reject** request — combining mark is non-latin-1 in header value
  - `POST /echo` query=[] headers=[['X-V', 'café']] body=(empty)
- `unicode-norm-422` **accept** request — NFC/NFD/Kelvin/ligature preserved byte-exact in KV
  - `POST /echo` query=[['q', 'café']] headers=[] body=(empty)
- `unicode-norm-423` **accept** request — NFC/NFD/Kelvin/ligature preserved byte-exact in KV
  - `POST /echo` query=[['q', 'café']] headers=[] body=(empty)

#### `compression`（7 筆）

- `compression-436` **accept** request — gzip bomb shape: 1003B expands to 1MB; transport carries compressed bytes only
  - `POST /echo` query=[] headers=[['Content-Encoding', 'gzip']] body=<binary 1003B head=1f8b0800dd5e316b02ffedc101010000008220ffaf6e4840>
- `compression-437` **accept** request — nested gzip, duplicate coding list
  - `POST /echo` query=[] headers=[['Content-Encoding', 'gzip, gzip']] body=<binary 60B head=1f8b0800dd5e316b02ff93efe660b81b6798cdf4ffed4146>
- `compression-438` **accept** request — unknown/foreign coding: opaque bytes, no decode attempt
  - `POST /echo` query=[] headers=[['Content-Encoding', 'br']] body=<binary 14B head=1b030066616b652d62726f746c69>

#### `huge-number`（7 筆）

- `huge-number-443` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":1e9999}'
- `huge-number-444` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":-1e9999}'
- `huge-number-445` **accept** request
  - `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"a":99999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999'…(206B)

#### `trailer`（2 筆）

- `trailer-450` **accept** request — Trailer announcement is hop-by-hop, stripped on rebuild
  - `POST /echo` query=[] headers=[['Trailer', 'X-Checksum'], ['X-Real', '1']] body='x'
- `trailer-451` **accept** response
  - `HTTP/1.1 200` headers=[['Trailer', 'Expires'], ['X-Real', '1']] body='x'

#### `expect`（3 筆）

- `expect-452` **accept** request — Expect forwarded as-is; unknown expectation may 417 at target, transport does not decide
  - `POST /echo` query=[] headers=[['Expect', '100-continue']] body='x'
- `expect-453` **accept** request — Expect forwarded as-is; unknown expectation may 417 at target, transport does not decide
  - `POST /echo` query=[] headers=[['Expect', '100-Continue']] body='x'
- `expect-454` **accept** request — Expect forwarded as-is; unknown expectation may 417 at target, transport does not decide
  - `POST /echo` query=[] headers=[['Expect', 'banana']] body='x'

#### `upgrade`（3 筆）

- `upgrade-457` **reject** response — 101 Switching Protocols is not final here
  - `HTTP/1.1 101` headers=[] body=(empty)
- `upgrade-455` **accept** request — Upgrade/Connection hop-by-hop stripped; no tunnel in KV
  - `POST /echo` query=[] headers=[['Upgrade', 'websocket'], ['Connection', 'Upgrade'], ['Sec-WebSocket-Key', 'dGhlIHNhbXBsZSBub25jZQ=='], ['Sec-WebSocket-Version', '13']] body=(empty)
- `upgrade-456` **accept** request
  - `POST /echo` query=[] headers=[['Upgrade', 'h2c'], ['HTTP2-Settings', 'AAMAAABkAAQAAP__']] body=(empty)

#### `connect-form`（1 筆）

- `connect-form-458` **accept** request — CONNECT token transports; authority-form target below
  - `CONNECT /echo` query=[] headers=[] body=(empty)

#### `target-form-reject`（4 筆）

- `target-form-reject-459` **reject** request — authority/asterisk/absolute-form not in KV path shape; origin-form only, reject rather than guess
  - `POST example.com:443` query=[] headers=[] body=(empty)
- `target-form-reject-460` **reject** request — authority/asterisk/absolute-form not in KV path shape; origin-form only, reject rather than guess
  - `POST *` query=[] headers=[] body=(empty)
- `target-form-reject-461` **reject** request — authority/asterisk/absolute-form not in KV path shape; origin-form only, reject rather than guess
  - `POST http://example.com/echo` query=[] headers=[] body=(empty)

#### `target-form`（8 筆）

- `target-form-463` **accept** request — opaque ASCII path preserved (fragment/backslash semantics are target's problem, documented)
  - `POST //example.com/echo` query=[] headers=[] body=(empty)
- `target-form-464` **accept** request — opaque ASCII path preserved (fragment/backslash semantics are target's problem, documented)
  - `POST /a#fragment` query=[] headers=[] body=(empty)
- `target-form-465` **accept** request — opaque ASCII path preserved (fragment/backslash semantics are target's problem, documented)
  - `POST /a\b` query=[] headers=[] body=(empty)

#### `obs-text`（5 筆）

- `obs-text-471` **accept** request — obs-text bytes preserved as latin-1
  - `POST /echo` query=[] headers=[['X-V', '\x80\x81\x82']] body=(empty)
- `obs-text-472` **accept** request — obs-text bytes preserved as latin-1
  - `POST /echo` query=[] headers=[['X-V', '\x9f']] body=(empty)
- `obs-text-473` **accept** request — obs-text bytes preserved as latin-1
  - `POST /echo` query=[] headers=[['X-V', '\xa0nbsp']] body=(empty)

#### `dup-singleton`（5 筆）

- `dup-singleton-476` **accept** request — duplicate Content-Type preserved
  - `POST /echo` query=[] headers=[['Content-Type', 'text/plain'], ['Content-Type', 'application/json']] body='{}'
- `dup-singleton-477` **accept** request — duplicate Host preserved; strict targets reject
  - `POST /echo` query=[] headers=[['Host', 'a.example'], ['Host', 'b.example']] body=(empty)
- `dup-singleton-478` **accept** request
  - `POST /echo` query=[] headers=[['Authorization', 'Bearer a'], ['Authorization', 'Bearer b']] body=(empty)

## B. 完整回應鏈案例（605 筆）

| 分類 | 筆數 | accept | reject | 說明 |
|---|---:|---:|---:|---|
| `reuse-response` | 67 | 67 | 0 | reuse-response |
| `reuse-reject` | 4 | 0 | 4 | reuse-reject |
| `reuse-interim` | 1 | 1 | 0 | reuse-interim |
| `resp-dup-header` | 12 | 12 | 0 | 重複 header 大小寫混合 |
| `resp-header-name` | 19 | 19 | 0 | 合法 token 特殊字元 header 名 |
| `resp-header-value` | 29 | 29 | 0 | header 值特殊字元/latin-1/超長 |
| `resp-cookie` | 12 | 12 | 0 | Cookie 多值/空值/多行 |
| `resp-body` | 13 | 13 | 0 | binary/空/全 byte/64KB body |
| `resp-body-gzip` | 1 | 1 | 0 | gzip body 原樣 |
| `resp-json-body` | 21 | 21 | 0 | JSON 大數/巢狀/重複 key/NaN/壞 JSON（不解析） |
| `resp-form` | 8 | 8 | 0 | form-urlencoded 怪形狀 |
| `resp-multipart` | 2 | 2 | 0 | multipart binary 附件 |
| `resp-hop-by-hop` | 2 | 2 | 0 | Connection/Keep-Alive/Upgrade 剝除 |
| `resp-auth` | 4 | 4 | 0 | Authorization/WWW-Authenticate 各形狀 |
| `resp-mixed` | 20 | 20 | 0 | 綜合真實 API 形狀 |
| `resp-bulk-header` | 30 | 30 | 0 | 20 個 header 大量 |
| `resp-fuzz-body` | 40 | 40 | 0 | 隨機 binary body |
| `resp-smuggling-lookalike` | 4 | 4 | 0 | Transfer_Encoding 等仿冒名（plain header，文件標風險） |
| `resp-header-injection` | 2 | 2 | 0 | CRLF/unicode 行分隔注入 |
| `resp-unicode-norm` | 13 | 13 | 0 | NFC/NFD/Kelvin/連字/overlong 百分號不做正規化 |
| `resp-compression` | 7 | 7 | 0 | gzip bomb 形狀/巢狀/未知編碼不解壓 |
| `resp-huge-number` | 7 | 7 | 0 | JSON/ header/query 超大數字不解析 |
| `resp-trailer` | 1 | 1 | 0 | Trailer 宣告 hop-by-hop 剝除 |
| `resp-expect` | 3 | 3 | 0 | Expect 100-continue/未知 |
| `resp-upgrade` | 2 | 2 | 0 | Upgrade websocket/h2c、101 拒絕 |
| `resp-connect-form` | 1 | 1 | 0 | CONNECT method |
| `resp-target-form` | 8 | 8 | 0 | //host、fragment、反斜線等 opaque path |
| `resp-obs-text` | 5 | 5 | 0 | 0x80-0xFF obs-text 值 |
| `resp-dup-singleton` | 3 | 3 | 0 | 重複 Content-Type/Host/Authorization 保留 |
| `req-variety` | 60 | 60 | 0 | req-variety |
| `status-sweep` | 55 | 55 | 0 | status-sweep |
| `status-reject` | 4 | 0 | 4 | 204/304 帶 body、1xx、999 拒絕 |
| `wire-chunked` | 12 | 12 | 0 | wire-chunked |
| `wire-chunked-ext` | 6 | 6 | 0 | wire-chunked-ext |
| `wire-close` | 8 | 8 | 0 | wire-close |
| `wire-gzip` | 8 | 8 | 0 | wire-gzip |
| `wire-dup-cl` | 4 | 0 | 4 | wire-dup-cl |
| `wire-cl-plus-te` | 4 | 0 | 4 | wire-cl-plus-te |
| `wire-truncated` | 4 | 0 | 4 | wire-truncated |
| `wire-bad-chunk` | 3 | 0 | 3 | wire-bad-chunk |
| `wire-extra-junk` | 4 | 4 | 0 | wire-extra-junk |
| `wire-head` | 1 | 1 | 0 | wire-head |
| `wire-204-cl` | 1 | 0 | 1 | wire-204-cl |
| `weird-resp-header` | 17 | 17 | 0 | weird-resp-header |
| `json-resp` | 20 | 20 | 0 | json-resp |
| `binary-resp` | 15 | 15 | 0 | binary-resp |
| `tamper-process` | 6 | 0 | 6 | tamper-process |
| `tamper-processed` | 6 | 0 | 6 | tamper-processed |
| `tamper-processing-body` | 8 | 0 | 8 | tamper-processing-body |
| `wrong-processing-key` | 6 | 0 | 6 | wrong-processing-key |
| `client-blind` | 4 | 4 | 0 | client-blind |
| `body-encryption-none` | 1 | 1 | 0 | body-encryption-none |
| `wire-trailer-cl` | 1 | 1 | 0 | wire-trailer-cl |
| `wire-chunk-overflow` | 1 | 0 | 1 | wire-chunk-overflow |
| `wire-chunk-uppercase` | 1 | 1 | 0 | wire-chunk-uppercase |
| `wire-bare-lf` | 1 | 1 | 0 | wire-bare-lf |
| `wire-space-before-colon` | 1 | 1 | 0 | wire-space-before-colon |
| `wire-interim-103` | 1 | 0 | 1 | wire-interim-103 |
| `wire-leading-crlf` | 1 | 0 | 1 | wire-leading-crlf |

### 每類範例（原始格式）


#### `reuse-response`（67 筆）

- `chain-reuse-response-001` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Set-Cookie', 's=0; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=0; Max-Age=3600; HttpOnly']] body(明文)='ok'
- `chain-reuse-response-002` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Set-Cookie', 's=1; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=1; Max-Age=3600; HttpOnly']] body(明文)='ok'
- `chain-reuse-response-003` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Set-Cookie', 's=2; Expires=Wed, 09 Jun 2027 10:18:14 GMT; Path=/'], ['Set-Cookie', 't=2; Max-Age=3600; HttpOnly']] body(明文)='ok'

#### `reuse-reject`（4 筆）

- `chain-reuse-reject-034` **reject** reject@client-validate wire=`cl` process=`add-header` — strict client rejects before KV-izing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 204` headers=[] body(明文)='nope'
- `chain-reuse-reject-035` **reject** reject@client-validate wire=`cl` process=`add-header` — strict client rejects before KV-izing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 304` headers=[] body(明文)='nope'
- `chain-reuse-reject-037` **reject** reject@client-validate wire=`cl` process=`add-header` — strict client rejects before KV-izing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 999` headers=[] body(明文)=(empty)

#### `reuse-interim`（1 筆）

- `chain-reuse-interim-036` **accept** wire=`interim-100` process=`add-header` — 100 Continue is interim, not final
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='after-100'

#### `resp-dup-header`（12 筆）

- `chain-resp-dup-header-073` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['X-Dup', 'v0'], ['X-Dup', 'w0'], ['x-dup', 'z0']] body(明文)='b0'
- `chain-resp-dup-header-074` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['X-Dup', 'v1'], ['X-Dup', 'w1'], ['x-dup', 'z1']] body(明文)='b1'
- `chain-resp-dup-header-075` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['X-Dup', 'v2'], ['X-Dup', 'w2'], ['x-dup', 'z2']] body(明文)='b2'

#### `resp-header-name`（19 筆）

- `chain-resp-header-name-085` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['X-CASE', '1']] body(明文)=(empty)
- `chain-resp-header-name-086` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['x-case', '1']] body(明文)=(empty)
- `chain-resp-header-name-087` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-CaSe', '1']] body(明文)=(empty)

#### `resp-header-value`（29 筆）

- `chain-resp-header-value-104` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['X-V', '']] body(明文)=(empty)
- `chain-resp-header-value-105` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['X-V', 'a,b,c']] body(明文)=(empty)
- `chain-resp-header-value-106` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['X-V', 'a;b;c']] body(明文)=(empty)

#### `resp-cookie`（12 筆）

- `chain-resp-cookie-133` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Cookie', 'a=0; b=x0; c=']] body(明文)=(empty)
- `chain-resp-cookie-134` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Cookie', 'a=1; b=x1; c=']] body(明文)=(empty)
- `chain-resp-cookie-135` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Cookie', 'a=2; b=x2; c=']] body(明文)=(empty)

#### `resp-body`（13 筆）

- `chain-resp-body-145` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Content-Type', 'application/octet-stream']] body(明文)=(empty)
- `chain-resp-body-146` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Content-Type', 'application/octet-stream']] body(明文)='x'
- `chain-resp-body-147` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/octet-stream']] body(明文)='hello world'

#### `resp-body-gzip`（1 筆）

- `chain-resp-body-gzip-158` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Content-Encoding', 'gzip']] body(明文)=<binary 39B head=1f8b0800dd5e316b02ffcb48cdc9c95748afca2cc818658d>

#### `resp-json-body`（21 筆）

- `chain-resp-json-body-159` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Content-Type', 'application/json']] body(明文)='{"a":1e400}'
- `chain-resp-json-body-160` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Content-Type', 'application/json']] body(明文)='{"a":9007199254740993}'
- `chain-resp-json-body-161` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Content-Type', 'application/json']] body(明文)='{"a":0.1}'

#### `resp-form`（8 筆）

- `chain-resp-form-180` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Content-Type', 'application/x-www-form-urlencoded']] body(明文)='a=1&b=2'
- `chain-resp-form-181` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Content-Type', 'application/x-www-form-urlencoded']] body(明文)='a=&b'
- `chain-resp-form-182` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/x-www-form-urlencoded']] body(明文)='a'

#### `resp-multipart`（2 筆）

- `chain-resp-multipart-188` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Content-Type', 'multipart/form-data; boundary=BOUND']] body(明文)='--BOUND\r\nContent-Disposition: form-data; name="f"; filename="a.txt"\r\nContent-Type: text/plain\r\n\r\nfile-content\r\n--BOUND--\r\n'
- `chain-resp-multipart-189` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Content-Type', 'multipart/form-data; boundary=B']] body(明文)=<binary 314B head=2d2d420d0a436f6e74656e742d446973706f736974696f6e>

#### `resp-hop-by-hop`（2 筆）

- `chain-resp-hop-by-hop-190` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Connection', 'keep-alive'], ['Keep-Alive', 'timeout=5'], ['X-Real', '1']] body(明文)=(empty)
- `chain-resp-hop-by-hop-191` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Connection', 'close'], ['Upgrade', 'h2c']] body(明文)=(empty)

#### `resp-auth`（4 筆）

- `chain-resp-auth-192` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Authorization', 'Bearer abc.def.ghi']] body(明文)=(empty)
- `chain-resp-auth-193` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Authorization', 'Basic dXNlcjpwYXNz']] body(明文)=(empty)
- `chain-resp-auth-194` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Authorization', 'Bearer ']] body(明文)=(empty)

#### `resp-mixed`（20 筆）

- `chain-resp-mixed-196` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-0'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body(明文)='{"i": 0, "s": "\\u503c"}'
- `chain-resp-mixed-197` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-1'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body(明文)='{"i": 1, "s": "\\u503c\\u503c"}'
- `chain-resp-mixed-198` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Content-Type', 'application/json'], ['X-Req-Id', 'r-2'], ['Accept', 'application/json'], ['Accept', 'text/plain']] body(明文)='{"i": 2, "s": "\\u503c\\u503c\\u503c"}'

#### `resp-bulk-header`（30 筆）

- `chain-resp-bulk-header-216` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['X-H-0', 'v0-0'], ['X-H-1', 'v1-0'], ['X-H-2', 'v2-0'], ['X-H-3', 'v3-0'], ['X-H-4', 'v4-0'], ['X-H-5', 'v5-0'], ['X-H-6', 'v6-0'], ['X-H-7', 'v7-0'], ['X-H-8', 'v8-0'], ['X-H-9', 'v9-0'], ['X-H-10', 'v10-0'], ['X-H-11', 'v11-0'], ['X-H-12', 'v12-0'], ['X-H-13', 'v13-0'], ['X-H-14', 'v14-0'], ['X-H-15', 'v15-0'], ['X-H-16', 'v16-0'], ['X-H-17', 'v17-0'], ['X-H-18', 'v18-0'], ['X-H-19', 'v19-0']] body(明文)='bulk-0'
- `chain-resp-bulk-header-217` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-H-0', 'v0-1'], ['X-H-1', 'v1-1'], ['X-H-2', 'v2-1'], ['X-H-3', 'v3-1'], ['X-H-4', 'v4-1'], ['X-H-5', 'v5-1'], ['X-H-6', 'v6-1'], ['X-H-7', 'v7-1'], ['X-H-8', 'v8-1'], ['X-H-9', 'v9-1'], ['X-H-10', 'v10-1'], ['X-H-11', 'v11-1'], ['X-H-12', 'v12-1'], ['X-H-13', 'v13-1'], ['X-H-14', 'v14-1'], ['X-H-15', 'v15-1'], ['X-H-16', 'v16-1'], ['X-H-17', 'v17-1'], ['X-H-18', 'v18-1'], ['X-H-19', 'v19-1']] body(明文)='bulk-1'
- `chain-resp-bulk-header-218` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['X-H-0', 'v0-2'], ['X-H-1', 'v1-2'], ['X-H-2', 'v2-2'], ['X-H-3', 'v3-2'], ['X-H-4', 'v4-2'], ['X-H-5', 'v5-2'], ['X-H-6', 'v6-2'], ['X-H-7', 'v7-2'], ['X-H-8', 'v8-2'], ['X-H-9', 'v9-2'], ['X-H-10', 'v10-2'], ['X-H-11', 'v11-2'], ['X-H-12', 'v12-2'], ['X-H-13', 'v13-2'], ['X-H-14', 'v14-2'], ['X-H-15', 'v15-2'], ['X-H-16', 'v16-2'], ['X-H-17', 'v17-2'], ['X-H-18', 'v18-2'], ['X-H-19', 'v19-2']] body(明文)='bulk-2'

#### `resp-fuzz-body`（40 筆）

- `chain-resp-fuzz-body-246` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['X-Fuzz', '0']] body(明文)=(empty)
- `chain-resp-fuzz-body-247` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Fuzz', '1']] body(明文)=<binary 13B head=1f30415263748596a7b8c9daeb>
- `chain-resp-fuzz-body-248` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['X-Fuzz', '2']] body(明文)=<binary 26B head=3e4f60718293a4b5c6d7e8f90a1b2c3d4e5f708192a3b4c5>

#### `resp-smuggling-lookalike`（4 筆）

- `chain-resp-smuggling-lookalike-286` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Transfer_Encoding', 'chunked']] body(明文)='hello'
- `chain-resp-smuggling-lookalike-287` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content_Length', '5']] body(明文)='hello'
- `chain-resp-smuggling-lookalike-288` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['X-Transfer-Encoding', 'chunked']] body(明文)='hello'

#### `resp-header-injection`（2 筆）

- `chain-resp-header-injection-290` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['X-V', 'a\x85b']] body(明文)=(empty)
- `chain-resp-header-injection-291` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['X-V', 'a%0d%0aInjected: 1']] body(明文)=(empty)

#### `resp-unicode-norm`（13 筆）

- `chain-resp-unicode-norm-292` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)=(empty)
- `chain-resp-unicode-norm-293` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[] body(明文)=(empty)
- `chain-resp-unicode-norm-294` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[] body(明文)=(empty)

#### `resp-compression`（7 筆）

- `chain-resp-compression-305` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Content-Encoding', 'gzip']] body(明文)=<binary 1003B head=1f8b0800dd5e316b02ffedc101010000008220ffaf6e4840>
- `chain-resp-compression-306` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Content-Encoding', 'gzip, gzip']] body(明文)=<binary 60B head=1f8b0800dd5e316b02ff93efe660b81b6798cdf4ffed4146>
- `chain-resp-compression-307` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Encoding', 'br']] body(明文)=<binary 14B head=1b030066616b652d62726f746c69>

#### `resp-huge-number`（7 筆）

- `chain-resp-huge-number-312` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"a":1e9999}'
- `chain-resp-huge-number-313` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Content-Type', 'application/json']] body(明文)='{"a":-1e9999}'
- `chain-resp-huge-number-314` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Content-Type', 'application/json']] body(明文)='{"a":99999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999'…(206B)

#### `resp-trailer`（1 筆）

- `chain-resp-trailer-319` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Trailer', 'X-Checksum'], ['X-Real', '1']] body(明文)='x'

#### `resp-expect`（3 筆）

- `chain-resp-expect-320` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Expect', '100-continue']] body(明文)='x'
- `chain-resp-expect-321` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Expect', '100-Continue']] body(明文)='x'
- `chain-resp-expect-322` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Expect', 'banana']] body(明文)='x'

#### `resp-upgrade`（2 筆）

- `chain-resp-upgrade-323` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[['Upgrade', 'websocket'], ['Connection', 'Upgrade'], ['Sec-WebSocket-Key', 'dGhlIHNhbXBsZSBub25jZQ=='], ['Sec-WebSocket-Version', '13']] body(明文)=(empty)
- `chain-resp-upgrade-324` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Upgrade', 'h2c'], ['HTTP2-Settings', 'AAMAAABkAAQAAP__']] body(明文)=(empty)

#### `resp-connect-form`（1 筆）

- `chain-resp-connect-form-325` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[] body(明文)=(empty)

#### `resp-target-form`（8 筆）

- `chain-resp-target-form-326` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[] body(明文)=(empty)
- `chain-resp-target-form-327` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)=(empty)
- `chain-resp-target-form-328` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[] body(明文)=(empty)

#### `resp-obs-text`（5 筆）

- `chain-resp-obs-text-334` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['X-V', '\x80\x81\x82']] body(明文)=(empty)
- `chain-resp-obs-text-335` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['X-V', '\x9f']] body(明文)=(empty)
- `chain-resp-obs-text-336` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['X-V', '\xa0nbsp']] body(明文)=(empty)

#### `resp-dup-singleton`（3 筆）

- `chain-resp-dup-singleton-339` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[['Content-Type', 'text/plain'], ['Content-Type', 'application/json']] body(明文)='{}'
- `chain-resp-dup-singleton-340` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 418` headers=[['Host', 'a.example'], ['Host', 'b.example']] body(明文)=(empty)
- `chain-resp-dup-singleton-341` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 500` headers=[['Authorization', 'Bearer a'], ['Authorization', 'Bearer b']] body(明文)=(empty)

#### `req-variety`（60 筆）

- `chain-req-variety-342` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Cookie', 'a=0; b=x0; c=']] body=(empty)
  - response: `HTTP/1.1 200` headers=[['X-Echo-Idx', '0']] body(明文)='{"i": 0}'
- `chain-req-variety-343` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Cookie', 'a=1; b=x1; c=']] body=(empty)
  - response: `HTTP/1.1 200` headers=[['X-Echo-Idx', '1']] body(明文)='{"i": 1}'
- `chain-req-variety-344` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Cookie', 'a=2; b=x2; c=']] body=(empty)
  - response: `HTTP/1.1 200` headers=[['X-Echo-Idx', '2']] body(明文)='{"i": 2}'

#### `status-sweep`（55 筆）

- `chain-status-sweep-402` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='body-200-'
- `chain-status-sweep-403` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 201` headers=[] body(明文)='body-201-x'
- `chain-status-sweep-404` **accept** wire=`cl` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 202` headers=[] body(明文)='body-202-xx'

#### `status-reject`（4 筆）

- `chain-status-reject-457` **reject** reject@client-validate wire=`cl` process=`add-header` — non-final / out-of-range status must not enter KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 600` headers=[] body(明文)='nope'
- `chain-status-reject-458` **reject** reject@client-validate wire=`cl` process=`add-header` — non-final / out-of-range status must not enter KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 999` headers=[] body(明文)='nope'
- `chain-status-reject-459` **reject** reject@client-validate wire=`cl` process=`add-header` — non-final / out-of-range status must not enter KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 199` headers=[] body(明文)=(empty)

#### `wire-chunked`（12 筆）

- `chain-wire-chunked-461` **accept** wire=`chunked` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Chunk', '0']] body(明文)=<binary 300B head=000102030405060708090a0b0c0d0e0f1011121314151617>
- `chain-wire-chunked-462` **accept** wire=`chunked` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Chunk', '1']] body(明文)=<binary 301B head=0102030405060708090a0b0c0d0e0f101112131415161718>
- `chain-wire-chunked-463` **accept** wire=`chunked` process=`add-header`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Chunk', '2']] body(明文)=<binary 302B head=02030405060708090a0b0c0d0e0f10111213141516171819>

#### `wire-chunked-ext`（6 筆）

- `chain-wire-chunked-ext-473` **accept** wire=`chunked-ext` process=`add-header` — chunk extensions + trailer ignored
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0ext-0'
- `chain-wire-chunked-ext-474` **accept** wire=`chunked-ext` process=`add-header` — chunk extensions + trailer ignored
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1ext-1'
- `chain-wire-chunked-ext-475` **accept** wire=`chunked-ext` process=`add-header` — chunk extensions + trailer ignored
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2ext-2'

#### `wire-close`（8 筆）

- `chain-wire-close-479` **accept** wire=`close` process=`add-header` — no Content-Length; body until close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Close', '0']] body(明文)='close-delimited-0'
- `chain-wire-close-480` **accept** wire=`close` process=`add-header` — no Content-Length; body until close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Close', '1']] body(明文)='close-delimited-1'
- `chain-wire-close-481` **accept** wire=`close` process=`add-header` — no Content-Length; body until close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Close', '2']] body(明文)='close-delimited-2'

#### `wire-gzip`（8 筆）

- `chain-wire-gzip-487` **accept** wire=`cl` process=`add-header` — gzip body stays compressed bytes through KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Encoding', 'gzip'], ['Content-Type', 'application/json']] body(明文)=<binary 45B head=1f8b0800dd5e316b02ffab56ca54b25230d051502a06d24a>
- `chain-wire-gzip-488` **accept** wire=`cl` process=`add-header` — gzip body stays compressed bytes through KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Encoding', 'gzip'], ['Content-Type', 'application/json']] body(明文)=<binary 45B head=1f8b0800dd5e316b02ffab56ca54b25230d451502a06d24a>
- `chain-wire-gzip-489` **accept** wire=`cl` process=`add-header` — gzip body stays compressed bytes through KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Encoding', 'gzip'], ['Content-Type', 'application/json']] body(明文)=<binary 45B head=1f8b0800dd5e316b02ffab56ca54b25230d251502a06d24a>

#### `wire-dup-cl`（4 筆）

- `chain-wire-dup-cl-495` **reject** reject@client-validate wire=`dup-cl` process=`add-header` — duplicate Content-Length = smuggling ambiguity
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-dup-cl-496` **reject** reject@client-validate wire=`dup-cl` process=`add-header` — duplicate Content-Length = smuggling ambiguity
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-dup-cl-497` **reject** reject@client-validate wire=`dup-cl` process=`add-header` — duplicate Content-Length = smuggling ambiguity
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'

#### `wire-cl-plus-te`（4 筆）

- `chain-wire-cl-plus-te-499` **reject** reject@client-validate wire=`cl-plus-te` process=`add-header` — CL + TE together must reject
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-cl-plus-te-500` **reject** reject@client-validate wire=`cl-plus-te` process=`add-header` — CL + TE together must reject
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-cl-plus-te-501` **reject** reject@client-validate wire=`cl-plus-te` process=`add-header` — CL + TE together must reject
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'

#### `wire-truncated`（4 筆）

- `chain-wire-truncated-503` **reject** reject@client-read wire=`truncated` process=`add-header` — Content-Length larger than body then close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='short'
- `chain-wire-truncated-504` **reject** reject@client-read wire=`truncated` process=`add-header` — Content-Length larger than body then close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='short'
- `chain-wire-truncated-505` **reject** reject@client-read wire=`truncated` process=`add-header` — Content-Length larger than body then close
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='short'

#### `wire-bad-chunk`（3 筆）

- `chain-wire-bad-chunk-507` **reject** reject@client-read wire=`bad-chunk` process=`add-header` — non-hex chunk size
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-bad-chunk-508` **reject** reject@client-read wire=`bad-chunk` process=`add-header` — non-hex chunk size
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'
- `chain-wire-bad-chunk-509` **reject** reject@client-read wire=`bad-chunk` process=`add-header` — non-hex chunk size
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'

#### `wire-extra-junk`（4 筆）

- `chain-wire-extra-junk-510` **accept** wire=`extra-junk` process=`add-header` — bytes after CL body ignored, connection closes
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='exact'
- `chain-wire-extra-junk-511` **accept** wire=`extra-junk` process=`add-header` — bytes after CL body ignored, connection closes
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='exact'
- `chain-wire-extra-junk-512` **accept** wire=`extra-junk` process=`add-header` — bytes after CL body ignored, connection closes
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='exact'

#### `wire-head`（1 筆）

- `chain-wire-head-514` **accept** wire=`cl` process=`add-header` — HEAD response has no body
  - request: `HEAD /echo` query=[] headers=[['Content-Type', 'application/json']] body=(empty)
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'text/html']] body(明文)=(empty)

#### `wire-204-cl`（1 筆）

- `chain-wire-204-cl-515` **reject** reject@client-validate wire=`cl` process=`add-header` — 204 with Content-Length > 0 rejected strictly
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 204` headers=[] body(明文)='must-not'

#### `weird-resp-header`（17 筆）

- `chain-weird-resp-header-516` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Set-Cookie', 'a=1; Expires=Wed, 09 Jun 2027 10:18:14 GMT'], ['Set-Cookie', 'b=2; Expires=Thu, 10 Jun 2027 10:18:14 GMT'], ['Set-Cookie', 'c=3; Path=/; Secure; HttpOnly; SameSite=Lax']] body(明文)='{"hdr": 0}'
- `chain-weird-resp-header-517` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Link', '</a>; rel="next", </b>; rel="last"'], ['Link', '</c>; rel="prev"']] body(明文)='{"hdr": 1}'
- `chain-weird-resp-header-518` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 429` headers=[['Cache-Control', 'no-store, no-cache, must-revalidate'], ['Expires', 'Wed, 09 Jun 2027 10:18:14 GMT'], ['ETag', '"686897696a7c876b7e"']] body(明文)='{"hdr": 2}'

#### `json-resp`（20 筆）

- `chain-json-resp-533` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json; charset=utf-8']] body(明文)='{"i": 0, "nested": {"a": [1, 2, {"b": "值"}]}, "f": 0.1, "n": null, "big": 9007199254740993}'
- `chain-json-resp-534` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json; charset=utf-8']] body(明文)='{"i": 1, "nested": {"a": [1, 2, {"b": "值"}]}, "f": 1.1, "n": null, "big": 9007199254740993}'
- `chain-json-resp-535` **accept** wire=`cl` process=`json-mark`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json; charset=utf-8']] body(明文)='{"i": 2, "nested": {"a": [1, 2, {"b": "值"}]}, "f": 2.1, "n": null, "big": 9007199254740993}'

#### `binary-resp`（15 筆）

- `chain-binary-resp-553` **accept** wire=`cl` process=`none`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/octet-stream']] body(明文)=<binary 1000B head=00070e151c232a31383f464d545b626970777e858c939aa1>
- `chain-binary-resp-554` **accept** wire=`cl` process=`none`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/octet-stream']] body(明文)=<binary 1100B head=0d141b222930373e454c535a61686f767d848b9299a0a7ae>
- `chain-binary-resp-555` **accept** wire=`cl` process=`none`
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/octet-stream']] body(明文)=<binary 1200B head=1a21282f363d444b525960676e757c838a91989fa6adb4bb>

#### `tamper-process`（6 筆）

- `chain-tamper-process-568` **reject** reject@aead-process wire=`cl` process=`add-header` tamper=`process` — ciphertext flip on process-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t0'
- `chain-tamper-process-569` **reject** reject@aead-process wire=`cl` process=`add-header` tamper=`process` — ciphertext flip on process-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t1'
- `chain-tamper-process-570` **reject** reject@aead-process wire=`cl` process=`add-header` tamper=`process` — ciphertext flip on process-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t2'

#### `tamper-processed`（6 筆）

- `chain-tamper-processed-574` **reject** reject@aead-processed wire=`cl` process=`add-header` tamper=`processed` — ciphertext flip on processed-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t0'
- `chain-tamper-processed-575` **reject** reject@aead-processed wire=`cl` process=`add-header` tamper=`processed` — ciphertext flip on processed-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t1'
- `chain-tamper-processed-576` **reject** reject@aead-processed wire=`cl` process=`add-header` tamper=`processed` — ciphertext flip on processed-response: zero tolerance
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='t2'

#### `tamper-processing-body`（8 筆）

- `chain-tamper-processing-body-580` **reject** reject@processing-decrypt wire=`cl` process=`json-mark` tamper=`processing-body` — flip byte in processing ciphertext: server double-decrypt fails
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"secret": "plain-0"}'
- `chain-tamper-processing-body-581` **reject** reject@processing-decrypt wire=`cl` process=`json-mark` tamper=`processing-body` — flip byte in processing ciphertext: server double-decrypt fails
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"secret": "plain-1"}'
- `chain-tamper-processing-body-582` **reject** reject@processing-decrypt wire=`cl` process=`json-mark` tamper=`processing-body` — flip byte in processing ciphertext: server double-decrypt fails
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"secret": "plain-2"}'

#### `wrong-processing-key`（6 筆）

- `chain-wrong-processing-key-588` **reject** reject@processing-decrypt wire=`cl` process=`add-header` tamper=`wrong-processing-key` — target encrypted under a key the server does not hold
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='secret-0'
- `chain-wrong-processing-key-589` **reject** reject@processing-decrypt wire=`cl` process=`add-header` tamper=`wrong-processing-key` — target encrypted under a key the server does not hold
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='secret-1'
- `chain-wrong-processing-key-590` **reject** reject@processing-decrypt wire=`cl` process=`add-header` tamper=`wrong-processing-key` — target encrypted under a key the server does not hold
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='secret-2'

#### `client-blind`（4 筆）

- `chain-client-blind-594` **accept** wire=`cl` process=`json-mark` — client KV/transport layers contain ciphertext only; plaintext appears only after server processing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"token": "TOPSECRET-0", "v": 0}'
- `chain-client-blind-595` **accept** wire=`cl` process=`json-mark` — client KV/transport layers contain ciphertext only; plaintext appears only after server processing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"token": "TOPSECRET-1", "v": 1}'
- `chain-client-blind-596` **accept** wire=`cl` process=`json-mark` — client KV/transport layers contain ciphertext only; plaintext appears only after server processing
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['Content-Type', 'application/json']] body(明文)='{"token": "TOPSECRET-2", "v": 2}'

#### `body-encryption-none`（1 筆）

- `chain-body-encryption-none-598` **accept** wire=`cl` process=`add-header` — unencrypted target body still chains (no processing header)
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='plain-body'

#### `wire-trailer-cl`（1 筆）

- `chain-wire-trailer-cl-599` **accept** wire=`chunked-trailer-cl` process=`add-header` — trailer Content-Length must not reframe; trailers not in KV
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-A', '1']] body(明文)='trailer-body'

#### `wire-chunk-overflow`（1 筆）

- `chain-wire-chunk-overflow-600` **reject** reject@client-read wire=`chunk-overflow` process=`add-header` — chunk size overflow must not hang or wrap
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='hello'

#### `wire-chunk-uppercase`（1 筆）

- `chain-wire-chunk-uppercase-601` **accept** wire=`chunk-uppercase` process=`add-header` — uppercase hex chunk size
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='upper-hex'

#### `wire-bare-lf`（1 筆）

- `chain-wire-bare-lf-602` **accept** wire=`bare-lf` process=`add-header` — bare LF line endings: parser leniency documented
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-A', '1']] body(明文)='lf-body'

#### `wire-space-before-colon`（1 筆）

- `chain-wire-space-before-colon-603` **accept** wire=`space-before-colon` process=`add-header` — whitespace before colon: http.client normalizes name to X-Bad before client-validate can see it (known parser leniency; KV-side name with space rejects in 390 suite)
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[['X-Bad', 'v']] body(明文)='x'

#### `wire-interim-103`（1 筆）

- `chain-wire-interim-103-604` **reject** reject@client-validate wire=`interim-103` process=`add-header` — 103 Early Hints: http.client returns it as final, strict validate rejects non-final status (known gap: engine must skip interim 1xx; Ktor behaviour to verify)
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='after-103'

#### `wire-leading-crlf`（1 筆）

- `chain-wire-leading-crlf-605` **reject** reject@client-read wire=`leading-crlf` process=`add-header` — leading blank lines: http.client BadStatusLine (RFC 9112 suggests ignoring one; strict reject here)
  - request: `POST /echo` query=[] headers=[['Content-Type', 'application/json']] body='{"ping":1}'
  - response: `HTTP/1.1 200` headers=[] body(明文)='lead'

## 附錄：全部案例索引


### A（480）

| id | 分類 | expect |
|---|---|---|
| `dup-header-001` | `dup-header` | accept |
| `dup-header-002` | `dup-header` | accept |
| `dup-header-003` | `dup-header` | accept |
| `dup-header-004` | `dup-header` | accept |
| `dup-header-005` | `dup-header` | accept |
| `dup-header-006` | `dup-header` | accept |
| `dup-header-007` | `dup-header` | accept |
| `dup-header-008` | `dup-header` | accept |
| `dup-header-009` | `dup-header` | accept |
| `dup-header-010` | `dup-header` | accept |
| `dup-header-011` | `dup-header` | accept |
| `dup-header-012` | `dup-header` | accept |
| `header-name-013` | `header-name` | accept |
| `header-name-014` | `header-name` | accept |
| `header-name-015` | `header-name` | accept |
| `header-name-016` | `header-name` | accept |
| `header-name-017` | `header-name` | accept |
| `header-name-018` | `header-name` | accept |
| `header-name-019` | `header-name` | accept |
| `header-name-020` | `header-name` | accept |
| `header-name-021` | `header-name` | accept |
| `header-name-022` | `header-name` | accept |
| `header-name-023` | `header-name` | accept |
| `header-name-024` | `header-name` | accept |
| `header-name-025` | `header-name` | accept |
| `header-name-026` | `header-name` | accept |
| `header-name-027` | `header-name` | accept |
| `header-name-028` | `header-name` | accept |
| `header-name-029` | `header-name` | accept |
| `header-name-030` | `header-name` | accept |
| `header-name-031` | `header-name` | accept |
| `header-value-032` | `header-value` | accept |
| `header-value-033` | `header-value` | accept |
| `header-value-034` | `header-value` | accept |
| `header-value-035` | `header-value` | accept |
| `header-value-036` | `header-value` | accept |
| `header-value-037` | `header-value` | accept |
| `header-value-038` | `header-value` | accept |
| `header-value-039` | `header-value` | accept |
| `header-value-040` | `header-value` | accept |
| `header-value-041` | `header-value` | accept |
| `header-value-042` | `header-value` | accept |
| `header-value-043` | `header-value` | accept |
| `header-value-044` | `header-value` | accept |
| `header-value-045` | `header-value` | accept |
| `header-value-046` | `header-value` | accept |
| `header-value-047` | `header-value` | accept |
| `header-value-048` | `header-value` | accept |
| `header-value-049` | `header-value` | accept |
| `header-value-050` | `header-value` | accept |
| `header-value-051` | `header-value` | accept |
| `header-value-052` | `header-value` | accept |
| `header-value-053` | `header-value` | accept |
| `header-value-054` | `header-value` | accept |
| `header-value-055` | `header-value` | accept |
| `header-value-056` | `header-value` | accept |
| `header-value-057` | `header-value` | accept |
| `header-value-058` | `header-value` | accept |
| `header-value-059` | `header-value` | accept |
| `header-value-060` | `header-value` | accept |
| `header-value-reject-061` | `header-value-reject` | reject |
| `header-value-reject-062` | `header-value-reject` | reject |
| `header-value-reject-063` | `header-value-reject` | reject |
| `header-value-reject-064` | `header-value-reject` | reject |
| `header-value-reject-065` | `header-value-reject` | reject |
| `header-value-reject-066` | `header-value-reject` | reject |
| `header-value-reject-067` | `header-value-reject` | reject |
| `header-value-reject-068` | `header-value-reject` | reject |
| `header-value-reject-069` | `header-value-reject` | reject |
| `header-value-reject-070` | `header-value-reject` | reject |
| `header-value-reject-071` | `header-value-reject` | reject |
| `header-value-reject-072` | `header-value-reject` | reject |
| `header-value-reject-073` | `header-value-reject` | reject |
| `header-value-reject-074` | `header-value-reject` | reject |
| `header-value-reject-075` | `header-value-reject` | reject |
| `header-value-reject-076` | `header-value-reject` | reject |
| `header-value-reject-077` | `header-value-reject` | reject |
| `header-value-reject-078` | `header-value-reject` | reject |
| `header-name-reject-079` | `header-name-reject` | reject |
| `header-name-reject-080` | `header-name-reject` | reject |
| `header-name-reject-081` | `header-name-reject` | reject |
| `header-name-reject-082` | `header-name-reject` | reject |
| `header-name-reject-083` | `header-name-reject` | reject |
| `header-name-reject-084` | `header-name-reject` | reject |
| `header-name-reject-085` | `header-name-reject` | reject |
| `header-name-reject-086` | `header-name-reject` | reject |
| `header-name-reject-087` | `header-name-reject` | reject |
| `header-name-reject-088` | `header-name-reject` | reject |
| `header-name-reject-089` | `header-name-reject` | reject |
| `header-name-reject-090` | `header-name-reject` | reject |
| `cookie-091` | `cookie` | accept |
| `cookie-092` | `cookie` | accept |
| `cookie-093` | `cookie` | accept |
| `cookie-094` | `cookie` | accept |
| `cookie-095` | `cookie` | accept |
| `cookie-096` | `cookie` | accept |
| `cookie-097` | `cookie` | accept |
| `cookie-098` | `cookie` | accept |
| `cookie-099` | `cookie` | accept |
| `cookie-100` | `cookie` | accept |
| `set-cookie-101` | `set-cookie` | accept |
| `set-cookie-102` | `set-cookie` | accept |
| `set-cookie-103` | `set-cookie` | accept |
| `set-cookie-104` | `set-cookie` | accept |
| `set-cookie-105` | `set-cookie` | accept |
| `set-cookie-106` | `set-cookie` | accept |
| `set-cookie-107` | `set-cookie` | accept |
| `set-cookie-108` | `set-cookie` | accept |
| `set-cookie-109` | `set-cookie` | accept |
| `set-cookie-110` | `set-cookie` | accept |
| `cookie-111` | `cookie` | accept |
| `cookie-112` | `cookie` | accept |
| `dup-query-113` | `dup-query` | accept |
| `dup-query-114` | `dup-query` | accept |
| `dup-query-115` | `dup-query` | accept |
| `dup-query-116` | `dup-query` | accept |
| `dup-query-117` | `dup-query` | accept |
| `dup-query-118` | `dup-query` | accept |
| `dup-query-119` | `dup-query` | accept |
| `dup-query-120` | `dup-query` | accept |
| `dup-query-121` | `dup-query` | accept |
| `dup-query-122` | `dup-query` | accept |
| `dup-query-123` | `dup-query` | accept |
| `dup-query-124` | `dup-query` | accept |
| `dup-query-125` | `dup-query` | accept |
| `dup-query-126` | `dup-query` | accept |
| `dup-query-127` | `dup-query` | accept |
| `query-128` | `query` | accept |
| `query-129` | `query` | accept |
| `query-130` | `query` | accept |
| `query-131` | `query` | accept |
| `query-132` | `query` | accept |
| `query-133` | `query` | accept |
| `query-134` | `query` | accept |
| `query-135` | `query` | accept |
| `query-136` | `query` | accept |
| `query-137` | `query` | accept |
| `query-138` | `query` | accept |
| `query-139` | `query` | accept |
| `query-140` | `query` | reject |
| `query-141` | `query` | accept |
| `query-142` | `query` | accept |
| `path-143` | `path` | accept |
| `path-144` | `path` | accept |
| `path-145` | `path` | accept |
| `path-146` | `path` | accept |
| `path-147` | `path` | accept |
| `path-148` | `path` | accept |
| `path-149` | `path` | accept |
| `path-150` | `path` | accept |
| `path-151` | `path` | accept |
| `path-152` | `path` | accept |
| `path-153` | `path` | accept |
| `path-154` | `path` | accept |
| `path-155` | `path` | accept |
| `path-156` | `path` | accept |
| `path-157` | `path` | accept |
| `path-158` | `path` | accept |
| `path-159` | `path` | accept |
| `path-reject-160` | `path-reject` | reject |
| `path-reject-161` | `path-reject` | reject |
| `path-reject-162` | `path-reject` | reject |
| `path-reject-163` | `path-reject` | reject |
| `path-reject-164` | `path-reject` | reject |
| `path-reject-165` | `path-reject` | reject |
| `path-reject-166` | `path-reject` | reject |
| `path-reject-167` | `path-reject` | reject |
| `path-reject-168` | `path-reject` | reject |
| `path-reject-169` | `path-reject` | reject |
| `path-reject-170` | `path-reject` | reject |
| `method-171` | `method` | accept |
| `method-172` | `method` | accept |
| `method-173` | `method` | accept |
| `method-174` | `method` | accept |
| `method-175` | `method` | accept |
| `method-176` | `method` | accept |
| `method-177` | `method` | accept |
| `method-178` | `method` | accept |
| `method-179` | `method` | accept |
| `method-180` | `method` | accept |
| `method-181` | `method` | accept |
| `method-182` | `method` | accept |
| `method-183` | `method` | reject |
| `method-184` | `method` | reject |
| `method-185` | `method` | reject |
| `body-186` | `body` | accept |
| `body-187` | `body` | accept |
| `body-188` | `body` | accept |
| `body-189` | `body` | accept |
| `body-190` | `body` | accept |
| `body-191` | `body` | accept |
| `body-192` | `body` | accept |
| `body-193` | `body` | accept |
| `body-194` | `body` | accept |
| `body-195` | `body` | accept |
| `body-196` | `body` | accept |
| `body-197` | `body` | accept |
| `body-198` | `body` | accept |
| `body-gzip-199` | `body-gzip` | accept |
| `json-body-200` | `json-body` | accept |
| `json-body-201` | `json-body` | accept |
| `json-body-202` | `json-body` | accept |
| `json-body-203` | `json-body` | accept |
| `json-body-204` | `json-body` | accept |
| `json-body-205` | `json-body` | accept |
| `json-body-206` | `json-body` | accept |
| `json-body-207` | `json-body` | accept |
| `json-body-208` | `json-body` | accept |
| `json-body-209` | `json-body` | accept |
| `json-body-210` | `json-body` | accept |
| `json-body-211` | `json-body` | accept |
| `json-body-212` | `json-body` | accept |
| `json-body-213` | `json-body` | accept |
| `json-body-214` | `json-body` | accept |
| `json-body-215` | `json-body` | accept |
| `json-body-216` | `json-body` | accept |
| `json-body-217` | `json-body` | accept |
| `json-body-218` | `json-body` | accept |
| `json-body-219` | `json-body` | accept |
| `json-body-220` | `json-body` | accept |
| `form-221` | `form` | accept |
| `form-222` | `form` | accept |
| `form-223` | `form` | accept |
| `form-224` | `form` | accept |
| `form-225` | `form` | accept |
| `form-226` | `form` | accept |
| `form-227` | `form` | accept |
| `form-228` | `form` | accept |
| `multipart-229` | `multipart` | accept |
| `multipart-230` | `multipart` | accept |
| `framing-reject-231` | `framing-reject` | reject |
| `framing-reject-232` | `framing-reject` | reject |
| `framing-reject-233` | `framing-reject` | reject |
| `framing-reject-234` | `framing-reject` | reject |
| `framing-reject-235` | `framing-reject` | reject |
| `framing-reject-236` | `framing-reject` | reject |
| `hop-by-hop-237` | `hop-by-hop` | accept |
| `hop-by-hop-238` | `hop-by-hop` | accept |
| `chunked-note-239` | `chunked-note` | accept |
| `status-240` | `status` | accept |
| `status-241` | `status` | accept |
| `status-242` | `status` | accept |
| `status-243` | `status` | accept |
| `status-244` | `status` | accept |
| `status-245` | `status` | accept |
| `status-246` | `status` | accept |
| `status-247` | `status` | accept |
| `status-248` | `status` | accept |
| `status-249` | `status` | accept |
| `status-250` | `status` | accept |
| `status-251` | `status` | accept |
| `status-252` | `status` | accept |
| `status-253` | `status` | accept |
| `status-254` | `status` | accept |
| `status-255` | `status` | accept |
| `status-256` | `status` | accept |
| `status-257` | `status` | accept |
| `status-258` | `status` | accept |
| `status-259` | `status` | accept |
| `status-260` | `status` | accept |
| `status-261` | `status` | accept |
| `status-reject-262` | `status-reject` | reject |
| `status-reject-263` | `status-reject` | reject |
| `status-reject-264` | `status-reject` | reject |
| `status-reject-265` | `status-reject` | reject |
| `auth-266` | `auth` | accept |
| `auth-267` | `auth` | accept |
| `auth-268` | `auth` | accept |
| `auth-269` | `auth` | accept |
| `auth-270` | `auth` | accept |
| `mixed-271` | `mixed` | accept |
| `mixed-272` | `mixed` | accept |
| `mixed-273` | `mixed` | accept |
| `mixed-274` | `mixed` | accept |
| `mixed-275` | `mixed` | accept |
| `mixed-276` | `mixed` | accept |
| `mixed-277` | `mixed` | accept |
| `mixed-278` | `mixed` | accept |
| `mixed-279` | `mixed` | accept |
| `mixed-280` | `mixed` | accept |
| `mixed-281` | `mixed` | accept |
| `mixed-282` | `mixed` | accept |
| `mixed-283` | `mixed` | accept |
| `mixed-284` | `mixed` | accept |
| `mixed-285` | `mixed` | accept |
| `mixed-286` | `mixed` | accept |
| `mixed-287` | `mixed` | accept |
| `mixed-288` | `mixed` | accept |
| `mixed-289` | `mixed` | accept |
| `mixed-290` | `mixed` | accept |
| `bulk-header-291` | `bulk-header` | accept |
| `bulk-header-292` | `bulk-header` | accept |
| `bulk-header-293` | `bulk-header` | accept |
| `bulk-header-294` | `bulk-header` | accept |
| `bulk-header-295` | `bulk-header` | accept |
| `bulk-header-296` | `bulk-header` | accept |
| `bulk-header-297` | `bulk-header` | accept |
| `bulk-header-298` | `bulk-header` | accept |
| `bulk-header-299` | `bulk-header` | accept |
| `bulk-header-300` | `bulk-header` | accept |
| `bulk-header-301` | `bulk-header` | accept |
| `bulk-header-302` | `bulk-header` | accept |
| `bulk-header-303` | `bulk-header` | accept |
| `bulk-header-304` | `bulk-header` | accept |
| `bulk-header-305` | `bulk-header` | accept |
| `bulk-header-306` | `bulk-header` | accept |
| `bulk-header-307` | `bulk-header` | accept |
| `bulk-header-308` | `bulk-header` | accept |
| `bulk-header-309` | `bulk-header` | accept |
| `bulk-header-310` | `bulk-header` | accept |
| `bulk-header-311` | `bulk-header` | accept |
| `bulk-header-312` | `bulk-header` | accept |
| `bulk-header-313` | `bulk-header` | accept |
| `bulk-header-314` | `bulk-header` | accept |
| `bulk-header-315` | `bulk-header` | accept |
| `bulk-header-316` | `bulk-header` | accept |
| `bulk-header-317` | `bulk-header` | accept |
| `bulk-header-318` | `bulk-header` | accept |
| `bulk-header-319` | `bulk-header` | accept |
| `bulk-header-320` | `bulk-header` | accept |
| `bulk-response-321` | `bulk-response` | accept |
| `bulk-response-322` | `bulk-response` | accept |
| `bulk-response-323` | `bulk-response` | accept |
| `bulk-response-324` | `bulk-response` | accept |
| `bulk-response-325` | `bulk-response` | accept |
| `bulk-response-326` | `bulk-response` | accept |
| `bulk-response-327` | `bulk-response` | accept |
| `bulk-response-328` | `bulk-response` | accept |
| `bulk-response-329` | `bulk-response` | accept |
| `bulk-response-330` | `bulk-response` | accept |
| `bulk-response-331` | `bulk-response` | accept |
| `bulk-response-332` | `bulk-response` | accept |
| `bulk-response-333` | `bulk-response` | accept |
| `bulk-response-334` | `bulk-response` | accept |
| `bulk-response-335` | `bulk-response` | accept |
| `bulk-response-336` | `bulk-response` | accept |
| `bulk-response-337` | `bulk-response` | accept |
| `bulk-response-338` | `bulk-response` | accept |
| `bulk-response-339` | `bulk-response` | accept |
| `bulk-response-340` | `bulk-response` | accept |
| `bulk-response-341` | `bulk-response` | accept |
| `bulk-response-342` | `bulk-response` | accept |
| `bulk-response-343` | `bulk-response` | accept |
| `bulk-response-344` | `bulk-response` | accept |
| `bulk-response-345` | `bulk-response` | accept |
| `bulk-response-346` | `bulk-response` | accept |
| `bulk-response-347` | `bulk-response` | accept |
| `bulk-response-348` | `bulk-response` | accept |
| `bulk-response-349` | `bulk-response` | accept |
| `bulk-response-350` | `bulk-response` | accept |
| `fuzz-body-351` | `fuzz-body` | accept |
| `fuzz-body-352` | `fuzz-body` | accept |
| `fuzz-body-353` | `fuzz-body` | accept |
| `fuzz-body-354` | `fuzz-body` | accept |
| `fuzz-body-355` | `fuzz-body` | accept |
| `fuzz-body-356` | `fuzz-body` | accept |
| `fuzz-body-357` | `fuzz-body` | accept |
| `fuzz-body-358` | `fuzz-body` | accept |
| `fuzz-body-359` | `fuzz-body` | accept |
| `fuzz-body-360` | `fuzz-body` | accept |
| `fuzz-body-361` | `fuzz-body` | accept |
| `fuzz-body-362` | `fuzz-body` | accept |
| `fuzz-body-363` | `fuzz-body` | accept |
| `fuzz-body-364` | `fuzz-body` | accept |
| `fuzz-body-365` | `fuzz-body` | accept |
| `fuzz-body-366` | `fuzz-body` | accept |
| `fuzz-body-367` | `fuzz-body` | accept |
| `fuzz-body-368` | `fuzz-body` | accept |
| `fuzz-body-369` | `fuzz-body` | accept |
| `fuzz-body-370` | `fuzz-body` | accept |
| `fuzz-body-371` | `fuzz-body` | accept |
| `fuzz-body-372` | `fuzz-body` | accept |
| `fuzz-body-373` | `fuzz-body` | accept |
| `fuzz-body-374` | `fuzz-body` | accept |
| `fuzz-body-375` | `fuzz-body` | accept |
| `fuzz-body-376` | `fuzz-body` | accept |
| `fuzz-body-377` | `fuzz-body` | accept |
| `fuzz-body-378` | `fuzz-body` | accept |
| `fuzz-body-379` | `fuzz-body` | accept |
| `fuzz-body-380` | `fuzz-body` | accept |
| `fuzz-body-381` | `fuzz-body` | accept |
| `fuzz-body-382` | `fuzz-body` | accept |
| `fuzz-body-383` | `fuzz-body` | accept |
| `fuzz-body-384` | `fuzz-body` | accept |
| `fuzz-body-385` | `fuzz-body` | accept |
| `fuzz-body-386` | `fuzz-body` | accept |
| `fuzz-body-387` | `fuzz-body` | accept |
| `fuzz-body-388` | `fuzz-body` | accept |
| `fuzz-body-389` | `fuzz-body` | accept |
| `fuzz-body-390` | `fuzz-body` | accept |
| `smuggling-reject-391` | `smuggling-reject` | reject |
| `smuggling-reject-392` | `smuggling-reject` | reject |
| `smuggling-reject-393` | `smuggling-reject` | reject |
| `smuggling-reject-394` | `smuggling-reject` | reject |
| `smuggling-reject-395` | `smuggling-reject` | reject |
| `smuggling-reject-396` | `smuggling-reject` | reject |
| `smuggling-reject-397` | `smuggling-reject` | reject |
| `smuggling-reject-398` | `smuggling-reject` | reject |
| `smuggling-reject-399` | `smuggling-reject` | reject |
| `smuggling-reject-400` | `smuggling-reject` | reject |
| `smuggling-reject-401` | `smuggling-reject` | reject |
| `smuggling-reject-402` | `smuggling-reject` | reject |
| `smuggling-reject-403` | `smuggling-reject` | reject |
| `smuggling-reject-404` | `smuggling-reject` | reject |
| `smuggling-reject-405` | `smuggling-reject` | reject |
| `smuggling-reject-406` | `smuggling-reject` | reject |
| `smuggling-reject-407` | `smuggling-reject` | reject |
| `smuggling-reject-408` | `smuggling-reject` | reject |
| `smuggling-reject-409` | `smuggling-reject` | reject |
| `smuggling-lookalike-410` | `smuggling-lookalike` | accept |
| `smuggling-lookalike-411` | `smuggling-lookalike` | accept |
| `smuggling-lookalike-412` | `smuggling-lookalike` | accept |
| `smuggling-lookalike-413` | `smuggling-lookalike` | accept |
| `header-injection-414` | `header-injection` | reject |
| `header-injection-415` | `header-injection` | reject |
| `header-injection-416` | `header-injection` | reject |
| `header-injection-417` | `header-injection` | reject |
| `header-injection-418` | `header-injection` | reject |
| `header-injection-419` | `header-injection` | accept |
| `header-injection-420` | `header-injection` | accept |
| `header-injection-421` | `header-injection` | reject |
| `unicode-norm-422` | `unicode-norm` | accept |
| `unicode-norm-423` | `unicode-norm` | accept |
| `unicode-norm-424` | `unicode-norm` | accept |
| `unicode-norm-425` | `unicode-norm` | accept |
| `unicode-norm-426` | `unicode-norm` | accept |
| `unicode-norm-427` | `unicode-norm` | accept |
| `unicode-norm-428` | `unicode-norm` | accept |
| `unicode-norm-429` | `unicode-norm` | accept |
| `unicode-norm-430` | `unicode-norm` | accept |
| `unicode-norm-431` | `unicode-norm` | accept |
| `unicode-norm-432` | `unicode-norm` | accept |
| `unicode-norm-433` | `unicode-norm` | accept |
| `unicode-norm-434` | `unicode-norm` | accept |
| `unicode-norm-435` | `unicode-norm` | reject |
| `compression-436` | `compression` | accept |
| `compression-437` | `compression` | accept |
| `compression-438` | `compression` | accept |
| `compression-439` | `compression` | accept |
| `compression-440` | `compression` | accept |
| `compression-441` | `compression` | accept |
| `compression-442` | `compression` | accept |
| `huge-number-443` | `huge-number` | accept |
| `huge-number-444` | `huge-number` | accept |
| `huge-number-445` | `huge-number` | accept |
| `huge-number-446` | `huge-number` | accept |
| `huge-number-447` | `huge-number` | accept |
| `huge-number-448` | `huge-number` | accept |
| `huge-number-449` | `huge-number` | accept |
| `trailer-450` | `trailer` | accept |
| `trailer-451` | `trailer` | accept |
| `expect-452` | `expect` | accept |
| `expect-453` | `expect` | accept |
| `expect-454` | `expect` | accept |
| `upgrade-455` | `upgrade` | accept |
| `upgrade-456` | `upgrade` | accept |
| `upgrade-457` | `upgrade` | reject |
| `connect-form-458` | `connect-form` | accept |
| `target-form-reject-459` | `target-form-reject` | reject |
| `target-form-reject-460` | `target-form-reject` | reject |
| `target-form-reject-461` | `target-form-reject` | reject |
| `target-form-reject-462` | `target-form-reject` | reject |
| `target-form-463` | `target-form` | accept |
| `target-form-464` | `target-form` | accept |
| `target-form-465` | `target-form` | accept |
| `target-form-466` | `target-form` | accept |
| `target-form-467` | `target-form` | accept |
| `target-form-468` | `target-form` | accept |
| `target-form-469` | `target-form` | accept |
| `target-form-470` | `target-form` | accept |
| `obs-text-471` | `obs-text` | accept |
| `obs-text-472` | `obs-text` | accept |
| `obs-text-473` | `obs-text` | accept |
| `obs-text-474` | `obs-text` | accept |
| `obs-text-475` | `obs-text` | accept |
| `dup-singleton-476` | `dup-singleton` | accept |
| `dup-singleton-477` | `dup-singleton` | accept |
| `dup-singleton-478` | `dup-singleton` | accept |
| `dup-singleton-479` | `dup-singleton` | accept |
| `dup-singleton-480` | `dup-singleton` | accept |

### B（605）

| id | 分類 | expect |
|---|---|---|
| `chain-reuse-response-001` | `reuse-response` | accept |
| `chain-reuse-response-002` | `reuse-response` | accept |
| `chain-reuse-response-003` | `reuse-response` | accept |
| `chain-reuse-response-004` | `reuse-response` | accept |
| `chain-reuse-response-005` | `reuse-response` | accept |
| `chain-reuse-response-006` | `reuse-response` | accept |
| `chain-reuse-response-007` | `reuse-response` | accept |
| `chain-reuse-response-008` | `reuse-response` | accept |
| `chain-reuse-response-009` | `reuse-response` | accept |
| `chain-reuse-response-010` | `reuse-response` | accept |
| `chain-reuse-response-011` | `reuse-response` | accept |
| `chain-reuse-response-012` | `reuse-response` | accept |
| `chain-reuse-response-013` | `reuse-response` | accept |
| `chain-reuse-response-014` | `reuse-response` | accept |
| `chain-reuse-response-015` | `reuse-response` | accept |
| `chain-reuse-response-016` | `reuse-response` | accept |
| `chain-reuse-response-017` | `reuse-response` | accept |
| `chain-reuse-response-018` | `reuse-response` | accept |
| `chain-reuse-response-019` | `reuse-response` | accept |
| `chain-reuse-response-020` | `reuse-response` | accept |
| `chain-reuse-response-021` | `reuse-response` | accept |
| `chain-reuse-response-022` | `reuse-response` | accept |
| `chain-reuse-response-023` | `reuse-response` | accept |
| `chain-reuse-response-024` | `reuse-response` | accept |
| `chain-reuse-response-025` | `reuse-response` | accept |
| `chain-reuse-response-026` | `reuse-response` | accept |
| `chain-reuse-response-027` | `reuse-response` | accept |
| `chain-reuse-response-028` | `reuse-response` | accept |
| `chain-reuse-response-029` | `reuse-response` | accept |
| `chain-reuse-response-030` | `reuse-response` | accept |
| `chain-reuse-response-031` | `reuse-response` | accept |
| `chain-reuse-response-032` | `reuse-response` | accept |
| `chain-reuse-response-033` | `reuse-response` | accept |
| `chain-reuse-reject-034` | `reuse-reject` | reject |
| `chain-reuse-reject-035` | `reuse-reject` | reject |
| `chain-reuse-interim-036` | `reuse-interim` | accept |
| `chain-reuse-reject-037` | `reuse-reject` | reject |
| `chain-reuse-response-038` | `reuse-response` | accept |
| `chain-reuse-response-039` | `reuse-response` | accept |
| `chain-reuse-response-040` | `reuse-response` | accept |
| `chain-reuse-response-041` | `reuse-response` | accept |
| `chain-reuse-response-042` | `reuse-response` | accept |
| `chain-reuse-response-043` | `reuse-response` | accept |
| `chain-reuse-response-044` | `reuse-response` | accept |
| `chain-reuse-response-045` | `reuse-response` | accept |
| `chain-reuse-response-046` | `reuse-response` | accept |
| `chain-reuse-response-047` | `reuse-response` | accept |
| `chain-reuse-response-048` | `reuse-response` | accept |
| `chain-reuse-response-049` | `reuse-response` | accept |
| `chain-reuse-response-050` | `reuse-response` | accept |
| `chain-reuse-response-051` | `reuse-response` | accept |
| `chain-reuse-response-052` | `reuse-response` | accept |
| `chain-reuse-response-053` | `reuse-response` | accept |
| `chain-reuse-response-054` | `reuse-response` | accept |
| `chain-reuse-response-055` | `reuse-response` | accept |
| `chain-reuse-response-056` | `reuse-response` | accept |
| `chain-reuse-response-057` | `reuse-response` | accept |
| `chain-reuse-response-058` | `reuse-response` | accept |
| `chain-reuse-response-059` | `reuse-response` | accept |
| `chain-reuse-response-060` | `reuse-response` | accept |
| `chain-reuse-response-061` | `reuse-response` | accept |
| `chain-reuse-response-062` | `reuse-response` | accept |
| `chain-reuse-response-063` | `reuse-response` | accept |
| `chain-reuse-response-064` | `reuse-response` | accept |
| `chain-reuse-response-065` | `reuse-response` | accept |
| `chain-reuse-response-066` | `reuse-response` | accept |
| `chain-reuse-response-067` | `reuse-response` | accept |
| `chain-reuse-response-068` | `reuse-response` | accept |
| `chain-reuse-response-069` | `reuse-response` | accept |
| `chain-reuse-reject-070` | `reuse-reject` | reject |
| `chain-reuse-response-071` | `reuse-response` | accept |
| `chain-reuse-response-072` | `reuse-response` | accept |
| `chain-resp-dup-header-073` | `resp-dup-header` | accept |
| `chain-resp-dup-header-074` | `resp-dup-header` | accept |
| `chain-resp-dup-header-075` | `resp-dup-header` | accept |
| `chain-resp-dup-header-076` | `resp-dup-header` | accept |
| `chain-resp-dup-header-077` | `resp-dup-header` | accept |
| `chain-resp-dup-header-078` | `resp-dup-header` | accept |
| `chain-resp-dup-header-079` | `resp-dup-header` | accept |
| `chain-resp-dup-header-080` | `resp-dup-header` | accept |
| `chain-resp-dup-header-081` | `resp-dup-header` | accept |
| `chain-resp-dup-header-082` | `resp-dup-header` | accept |
| `chain-resp-dup-header-083` | `resp-dup-header` | accept |
| `chain-resp-dup-header-084` | `resp-dup-header` | accept |
| `chain-resp-header-name-085` | `resp-header-name` | accept |
| `chain-resp-header-name-086` | `resp-header-name` | accept |
| `chain-resp-header-name-087` | `resp-header-name` | accept |
| `chain-resp-header-name-088` | `resp-header-name` | accept |
| `chain-resp-header-name-089` | `resp-header-name` | accept |
| `chain-resp-header-name-090` | `resp-header-name` | accept |
| `chain-resp-header-name-091` | `resp-header-name` | accept |
| `chain-resp-header-name-092` | `resp-header-name` | accept |
| `chain-resp-header-name-093` | `resp-header-name` | accept |
| `chain-resp-header-name-094` | `resp-header-name` | accept |
| `chain-resp-header-name-095` | `resp-header-name` | accept |
| `chain-resp-header-name-096` | `resp-header-name` | accept |
| `chain-resp-header-name-097` | `resp-header-name` | accept |
| `chain-resp-header-name-098` | `resp-header-name` | accept |
| `chain-resp-header-name-099` | `resp-header-name` | accept |
| `chain-resp-header-name-100` | `resp-header-name` | accept |
| `chain-resp-header-name-101` | `resp-header-name` | accept |
| `chain-resp-header-name-102` | `resp-header-name` | accept |
| `chain-resp-header-name-103` | `resp-header-name` | accept |
| `chain-resp-header-value-104` | `resp-header-value` | accept |
| `chain-resp-header-value-105` | `resp-header-value` | accept |
| `chain-resp-header-value-106` | `resp-header-value` | accept |
| `chain-resp-header-value-107` | `resp-header-value` | accept |
| `chain-resp-header-value-108` | `resp-header-value` | accept |
| `chain-resp-header-value-109` | `resp-header-value` | accept |
| `chain-resp-header-value-110` | `resp-header-value` | accept |
| `chain-resp-header-value-111` | `resp-header-value` | accept |
| `chain-resp-header-value-112` | `resp-header-value` | accept |
| `chain-resp-header-value-113` | `resp-header-value` | accept |
| `chain-resp-header-value-114` | `resp-header-value` | accept |
| `chain-resp-header-value-115` | `resp-header-value` | accept |
| `chain-resp-header-value-116` | `resp-header-value` | accept |
| `chain-resp-header-value-117` | `resp-header-value` | accept |
| `chain-resp-header-value-118` | `resp-header-value` | accept |
| `chain-resp-header-value-119` | `resp-header-value` | accept |
| `chain-resp-header-value-120` | `resp-header-value` | accept |
| `chain-resp-header-value-121` | `resp-header-value` | accept |
| `chain-resp-header-value-122` | `resp-header-value` | accept |
| `chain-resp-header-value-123` | `resp-header-value` | accept |
| `chain-resp-header-value-124` | `resp-header-value` | accept |
| `chain-resp-header-value-125` | `resp-header-value` | accept |
| `chain-resp-header-value-126` | `resp-header-value` | accept |
| `chain-resp-header-value-127` | `resp-header-value` | accept |
| `chain-resp-header-value-128` | `resp-header-value` | accept |
| `chain-resp-header-value-129` | `resp-header-value` | accept |
| `chain-resp-header-value-130` | `resp-header-value` | accept |
| `chain-resp-header-value-131` | `resp-header-value` | accept |
| `chain-resp-header-value-132` | `resp-header-value` | accept |
| `chain-resp-cookie-133` | `resp-cookie` | accept |
| `chain-resp-cookie-134` | `resp-cookie` | accept |
| `chain-resp-cookie-135` | `resp-cookie` | accept |
| `chain-resp-cookie-136` | `resp-cookie` | accept |
| `chain-resp-cookie-137` | `resp-cookie` | accept |
| `chain-resp-cookie-138` | `resp-cookie` | accept |
| `chain-resp-cookie-139` | `resp-cookie` | accept |
| `chain-resp-cookie-140` | `resp-cookie` | accept |
| `chain-resp-cookie-141` | `resp-cookie` | accept |
| `chain-resp-cookie-142` | `resp-cookie` | accept |
| `chain-resp-cookie-143` | `resp-cookie` | accept |
| `chain-resp-cookie-144` | `resp-cookie` | accept |
| `chain-resp-body-145` | `resp-body` | accept |
| `chain-resp-body-146` | `resp-body` | accept |
| `chain-resp-body-147` | `resp-body` | accept |
| `chain-resp-body-148` | `resp-body` | accept |
| `chain-resp-body-149` | `resp-body` | accept |
| `chain-resp-body-150` | `resp-body` | accept |
| `chain-resp-body-151` | `resp-body` | accept |
| `chain-resp-body-152` | `resp-body` | accept |
| `chain-resp-body-153` | `resp-body` | accept |
| `chain-resp-body-154` | `resp-body` | accept |
| `chain-resp-body-155` | `resp-body` | accept |
| `chain-resp-body-156` | `resp-body` | accept |
| `chain-resp-body-157` | `resp-body` | accept |
| `chain-resp-body-gzip-158` | `resp-body-gzip` | accept |
| `chain-resp-json-body-159` | `resp-json-body` | accept |
| `chain-resp-json-body-160` | `resp-json-body` | accept |
| `chain-resp-json-body-161` | `resp-json-body` | accept |
| `chain-resp-json-body-162` | `resp-json-body` | accept |
| `chain-resp-json-body-163` | `resp-json-body` | accept |
| `chain-resp-json-body-164` | `resp-json-body` | accept |
| `chain-resp-json-body-165` | `resp-json-body` | accept |
| `chain-resp-json-body-166` | `resp-json-body` | accept |
| `chain-resp-json-body-167` | `resp-json-body` | accept |
| `chain-resp-json-body-168` | `resp-json-body` | accept |
| `chain-resp-json-body-169` | `resp-json-body` | accept |
| `chain-resp-json-body-170` | `resp-json-body` | accept |
| `chain-resp-json-body-171` | `resp-json-body` | accept |
| `chain-resp-json-body-172` | `resp-json-body` | accept |
| `chain-resp-json-body-173` | `resp-json-body` | accept |
| `chain-resp-json-body-174` | `resp-json-body` | accept |
| `chain-resp-json-body-175` | `resp-json-body` | accept |
| `chain-resp-json-body-176` | `resp-json-body` | accept |
| `chain-resp-json-body-177` | `resp-json-body` | accept |
| `chain-resp-json-body-178` | `resp-json-body` | accept |
| `chain-resp-json-body-179` | `resp-json-body` | accept |
| `chain-resp-form-180` | `resp-form` | accept |
| `chain-resp-form-181` | `resp-form` | accept |
| `chain-resp-form-182` | `resp-form` | accept |
| `chain-resp-form-183` | `resp-form` | accept |
| `chain-resp-form-184` | `resp-form` | accept |
| `chain-resp-form-185` | `resp-form` | accept |
| `chain-resp-form-186` | `resp-form` | accept |
| `chain-resp-form-187` | `resp-form` | accept |
| `chain-resp-multipart-188` | `resp-multipart` | accept |
| `chain-resp-multipart-189` | `resp-multipart` | accept |
| `chain-resp-hop-by-hop-190` | `resp-hop-by-hop` | accept |
| `chain-resp-hop-by-hop-191` | `resp-hop-by-hop` | accept |
| `chain-resp-auth-192` | `resp-auth` | accept |
| `chain-resp-auth-193` | `resp-auth` | accept |
| `chain-resp-auth-194` | `resp-auth` | accept |
| `chain-resp-auth-195` | `resp-auth` | accept |
| `chain-resp-mixed-196` | `resp-mixed` | accept |
| `chain-resp-mixed-197` | `resp-mixed` | accept |
| `chain-resp-mixed-198` | `resp-mixed` | accept |
| `chain-resp-mixed-199` | `resp-mixed` | accept |
| `chain-resp-mixed-200` | `resp-mixed` | accept |
| `chain-resp-mixed-201` | `resp-mixed` | accept |
| `chain-resp-mixed-202` | `resp-mixed` | accept |
| `chain-resp-mixed-203` | `resp-mixed` | accept |
| `chain-resp-mixed-204` | `resp-mixed` | accept |
| `chain-resp-mixed-205` | `resp-mixed` | accept |
| `chain-resp-mixed-206` | `resp-mixed` | accept |
| `chain-resp-mixed-207` | `resp-mixed` | accept |
| `chain-resp-mixed-208` | `resp-mixed` | accept |
| `chain-resp-mixed-209` | `resp-mixed` | accept |
| `chain-resp-mixed-210` | `resp-mixed` | accept |
| `chain-resp-mixed-211` | `resp-mixed` | accept |
| `chain-resp-mixed-212` | `resp-mixed` | accept |
| `chain-resp-mixed-213` | `resp-mixed` | accept |
| `chain-resp-mixed-214` | `resp-mixed` | accept |
| `chain-resp-mixed-215` | `resp-mixed` | accept |
| `chain-resp-bulk-header-216` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-217` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-218` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-219` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-220` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-221` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-222` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-223` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-224` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-225` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-226` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-227` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-228` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-229` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-230` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-231` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-232` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-233` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-234` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-235` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-236` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-237` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-238` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-239` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-240` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-241` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-242` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-243` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-244` | `resp-bulk-header` | accept |
| `chain-resp-bulk-header-245` | `resp-bulk-header` | accept |
| `chain-resp-fuzz-body-246` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-247` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-248` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-249` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-250` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-251` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-252` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-253` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-254` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-255` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-256` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-257` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-258` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-259` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-260` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-261` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-262` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-263` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-264` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-265` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-266` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-267` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-268` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-269` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-270` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-271` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-272` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-273` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-274` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-275` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-276` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-277` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-278` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-279` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-280` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-281` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-282` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-283` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-284` | `resp-fuzz-body` | accept |
| `chain-resp-fuzz-body-285` | `resp-fuzz-body` | accept |
| `chain-resp-smuggling-lookalike-286` | `resp-smuggling-lookalike` | accept |
| `chain-resp-smuggling-lookalike-287` | `resp-smuggling-lookalike` | accept |
| `chain-resp-smuggling-lookalike-288` | `resp-smuggling-lookalike` | accept |
| `chain-resp-smuggling-lookalike-289` | `resp-smuggling-lookalike` | accept |
| `chain-resp-header-injection-290` | `resp-header-injection` | accept |
| `chain-resp-header-injection-291` | `resp-header-injection` | accept |
| `chain-resp-unicode-norm-292` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-293` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-294` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-295` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-296` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-297` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-298` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-299` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-300` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-301` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-302` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-303` | `resp-unicode-norm` | accept |
| `chain-resp-unicode-norm-304` | `resp-unicode-norm` | accept |
| `chain-resp-compression-305` | `resp-compression` | accept |
| `chain-resp-compression-306` | `resp-compression` | accept |
| `chain-resp-compression-307` | `resp-compression` | accept |
| `chain-resp-compression-308` | `resp-compression` | accept |
| `chain-resp-compression-309` | `resp-compression` | accept |
| `chain-resp-compression-310` | `resp-compression` | accept |
| `chain-resp-compression-311` | `resp-compression` | accept |
| `chain-resp-huge-number-312` | `resp-huge-number` | accept |
| `chain-resp-huge-number-313` | `resp-huge-number` | accept |
| `chain-resp-huge-number-314` | `resp-huge-number` | accept |
| `chain-resp-huge-number-315` | `resp-huge-number` | accept |
| `chain-resp-huge-number-316` | `resp-huge-number` | accept |
| `chain-resp-huge-number-317` | `resp-huge-number` | accept |
| `chain-resp-huge-number-318` | `resp-huge-number` | accept |
| `chain-resp-trailer-319` | `resp-trailer` | accept |
| `chain-resp-expect-320` | `resp-expect` | accept |
| `chain-resp-expect-321` | `resp-expect` | accept |
| `chain-resp-expect-322` | `resp-expect` | accept |
| `chain-resp-upgrade-323` | `resp-upgrade` | accept |
| `chain-resp-upgrade-324` | `resp-upgrade` | accept |
| `chain-resp-connect-form-325` | `resp-connect-form` | accept |
| `chain-resp-target-form-326` | `resp-target-form` | accept |
| `chain-resp-target-form-327` | `resp-target-form` | accept |
| `chain-resp-target-form-328` | `resp-target-form` | accept |
| `chain-resp-target-form-329` | `resp-target-form` | accept |
| `chain-resp-target-form-330` | `resp-target-form` | accept |
| `chain-resp-target-form-331` | `resp-target-form` | accept |
| `chain-resp-target-form-332` | `resp-target-form` | accept |
| `chain-resp-target-form-333` | `resp-target-form` | accept |
| `chain-resp-obs-text-334` | `resp-obs-text` | accept |
| `chain-resp-obs-text-335` | `resp-obs-text` | accept |
| `chain-resp-obs-text-336` | `resp-obs-text` | accept |
| `chain-resp-obs-text-337` | `resp-obs-text` | accept |
| `chain-resp-obs-text-338` | `resp-obs-text` | accept |
| `chain-resp-dup-singleton-339` | `resp-dup-singleton` | accept |
| `chain-resp-dup-singleton-340` | `resp-dup-singleton` | accept |
| `chain-resp-dup-singleton-341` | `resp-dup-singleton` | accept |
| `chain-req-variety-342` | `req-variety` | accept |
| `chain-req-variety-343` | `req-variety` | accept |
| `chain-req-variety-344` | `req-variety` | accept |
| `chain-req-variety-345` | `req-variety` | accept |
| `chain-req-variety-346` | `req-variety` | accept |
| `chain-req-variety-347` | `req-variety` | accept |
| `chain-req-variety-348` | `req-variety` | accept |
| `chain-req-variety-349` | `req-variety` | accept |
| `chain-req-variety-350` | `req-variety` | accept |
| `chain-req-variety-351` | `req-variety` | accept |
| `chain-req-variety-352` | `req-variety` | accept |
| `chain-req-variety-353` | `req-variety` | accept |
| `chain-req-variety-354` | `req-variety` | accept |
| `chain-req-variety-355` | `req-variety` | accept |
| `chain-req-variety-356` | `req-variety` | accept |
| `chain-req-variety-357` | `req-variety` | accept |
| `chain-req-variety-358` | `req-variety` | accept |
| `chain-req-variety-359` | `req-variety` | accept |
| `chain-req-variety-360` | `req-variety` | accept |
| `chain-req-variety-361` | `req-variety` | accept |
| `chain-req-variety-362` | `req-variety` | accept |
| `chain-req-variety-363` | `req-variety` | accept |
| `chain-req-variety-364` | `req-variety` | accept |
| `chain-req-variety-365` | `req-variety` | accept |
| `chain-req-variety-366` | `req-variety` | accept |
| `chain-req-variety-367` | `req-variety` | accept |
| `chain-req-variety-368` | `req-variety` | accept |
| `chain-req-variety-369` | `req-variety` | accept |
| `chain-req-variety-370` | `req-variety` | accept |
| `chain-req-variety-371` | `req-variety` | accept |
| `chain-req-variety-372` | `req-variety` | accept |
| `chain-req-variety-373` | `req-variety` | accept |
| `chain-req-variety-374` | `req-variety` | accept |
| `chain-req-variety-375` | `req-variety` | accept |
| `chain-req-variety-376` | `req-variety` | accept |
| `chain-req-variety-377` | `req-variety` | accept |
| `chain-req-variety-378` | `req-variety` | accept |
| `chain-req-variety-379` | `req-variety` | accept |
| `chain-req-variety-380` | `req-variety` | accept |
| `chain-req-variety-381` | `req-variety` | accept |
| `chain-req-variety-382` | `req-variety` | accept |
| `chain-req-variety-383` | `req-variety` | accept |
| `chain-req-variety-384` | `req-variety` | accept |
| `chain-req-variety-385` | `req-variety` | accept |
| `chain-req-variety-386` | `req-variety` | accept |
| `chain-req-variety-387` | `req-variety` | accept |
| `chain-req-variety-388` | `req-variety` | accept |
| `chain-req-variety-389` | `req-variety` | accept |
| `chain-req-variety-390` | `req-variety` | accept |
| `chain-req-variety-391` | `req-variety` | accept |
| `chain-req-variety-392` | `req-variety` | accept |
| `chain-req-variety-393` | `req-variety` | accept |
| `chain-req-variety-394` | `req-variety` | accept |
| `chain-req-variety-395` | `req-variety` | accept |
| `chain-req-variety-396` | `req-variety` | accept |
| `chain-req-variety-397` | `req-variety` | accept |
| `chain-req-variety-398` | `req-variety` | accept |
| `chain-req-variety-399` | `req-variety` | accept |
| `chain-req-variety-400` | `req-variety` | accept |
| `chain-req-variety-401` | `req-variety` | accept |
| `chain-status-sweep-402` | `status-sweep` | accept |
| `chain-status-sweep-403` | `status-sweep` | accept |
| `chain-status-sweep-404` | `status-sweep` | accept |
| `chain-status-sweep-405` | `status-sweep` | accept |
| `chain-status-sweep-406` | `status-sweep` | accept |
| `chain-status-sweep-407` | `status-sweep` | accept |
| `chain-status-sweep-408` | `status-sweep` | accept |
| `chain-status-sweep-409` | `status-sweep` | accept |
| `chain-status-sweep-410` | `status-sweep` | accept |
| `chain-status-sweep-411` | `status-sweep` | accept |
| `chain-status-sweep-412` | `status-sweep` | accept |
| `chain-status-sweep-413` | `status-sweep` | accept |
| `chain-status-sweep-414` | `status-sweep` | accept |
| `chain-status-sweep-415` | `status-sweep` | accept |
| `chain-status-sweep-416` | `status-sweep` | accept |
| `chain-status-sweep-417` | `status-sweep` | accept |
| `chain-status-sweep-418` | `status-sweep` | accept |
| `chain-status-sweep-419` | `status-sweep` | accept |
| `chain-status-sweep-420` | `status-sweep` | accept |
| `chain-status-sweep-421` | `status-sweep` | accept |
| `chain-status-sweep-422` | `status-sweep` | accept |
| `chain-status-sweep-423` | `status-sweep` | accept |
| `chain-status-sweep-424` | `status-sweep` | accept |
| `chain-status-sweep-425` | `status-sweep` | accept |
| `chain-status-sweep-426` | `status-sweep` | accept |
| `chain-status-sweep-427` | `status-sweep` | accept |
| `chain-status-sweep-428` | `status-sweep` | accept |
| `chain-status-sweep-429` | `status-sweep` | accept |
| `chain-status-sweep-430` | `status-sweep` | accept |
| `chain-status-sweep-431` | `status-sweep` | accept |
| `chain-status-sweep-432` | `status-sweep` | accept |
| `chain-status-sweep-433` | `status-sweep` | accept |
| `chain-status-sweep-434` | `status-sweep` | accept |
| `chain-status-sweep-435` | `status-sweep` | accept |
| `chain-status-sweep-436` | `status-sweep` | accept |
| `chain-status-sweep-437` | `status-sweep` | accept |
| `chain-status-sweep-438` | `status-sweep` | accept |
| `chain-status-sweep-439` | `status-sweep` | accept |
| `chain-status-sweep-440` | `status-sweep` | accept |
| `chain-status-sweep-441` | `status-sweep` | accept |
| `chain-status-sweep-442` | `status-sweep` | accept |
| `chain-status-sweep-443` | `status-sweep` | accept |
| `chain-status-sweep-444` | `status-sweep` | accept |
| `chain-status-sweep-445` | `status-sweep` | accept |
| `chain-status-sweep-446` | `status-sweep` | accept |
| `chain-status-sweep-447` | `status-sweep` | accept |
| `chain-status-sweep-448` | `status-sweep` | accept |
| `chain-status-sweep-449` | `status-sweep` | accept |
| `chain-status-sweep-450` | `status-sweep` | accept |
| `chain-status-sweep-451` | `status-sweep` | accept |
| `chain-status-sweep-452` | `status-sweep` | accept |
| `chain-status-sweep-453` | `status-sweep` | accept |
| `chain-status-sweep-454` | `status-sweep` | accept |
| `chain-status-sweep-455` | `status-sweep` | accept |
| `chain-status-sweep-456` | `status-sweep` | accept |
| `chain-status-reject-457` | `status-reject` | reject |
| `chain-status-reject-458` | `status-reject` | reject |
| `chain-status-reject-459` | `status-reject` | reject |
| `chain-status-reject-460` | `status-reject` | reject |
| `chain-wire-chunked-461` | `wire-chunked` | accept |
| `chain-wire-chunked-462` | `wire-chunked` | accept |
| `chain-wire-chunked-463` | `wire-chunked` | accept |
| `chain-wire-chunked-464` | `wire-chunked` | accept |
| `chain-wire-chunked-465` | `wire-chunked` | accept |
| `chain-wire-chunked-466` | `wire-chunked` | accept |
| `chain-wire-chunked-467` | `wire-chunked` | accept |
| `chain-wire-chunked-468` | `wire-chunked` | accept |
| `chain-wire-chunked-469` | `wire-chunked` | accept |
| `chain-wire-chunked-470` | `wire-chunked` | accept |
| `chain-wire-chunked-471` | `wire-chunked` | accept |
| `chain-wire-chunked-472` | `wire-chunked` | accept |
| `chain-wire-chunked-ext-473` | `wire-chunked-ext` | accept |
| `chain-wire-chunked-ext-474` | `wire-chunked-ext` | accept |
| `chain-wire-chunked-ext-475` | `wire-chunked-ext` | accept |
| `chain-wire-chunked-ext-476` | `wire-chunked-ext` | accept |
| `chain-wire-chunked-ext-477` | `wire-chunked-ext` | accept |
| `chain-wire-chunked-ext-478` | `wire-chunked-ext` | accept |
| `chain-wire-close-479` | `wire-close` | accept |
| `chain-wire-close-480` | `wire-close` | accept |
| `chain-wire-close-481` | `wire-close` | accept |
| `chain-wire-close-482` | `wire-close` | accept |
| `chain-wire-close-483` | `wire-close` | accept |
| `chain-wire-close-484` | `wire-close` | accept |
| `chain-wire-close-485` | `wire-close` | accept |
| `chain-wire-close-486` | `wire-close` | accept |
| `chain-wire-gzip-487` | `wire-gzip` | accept |
| `chain-wire-gzip-488` | `wire-gzip` | accept |
| `chain-wire-gzip-489` | `wire-gzip` | accept |
| `chain-wire-gzip-490` | `wire-gzip` | accept |
| `chain-wire-gzip-491` | `wire-gzip` | accept |
| `chain-wire-gzip-492` | `wire-gzip` | accept |
| `chain-wire-gzip-493` | `wire-gzip` | accept |
| `chain-wire-gzip-494` | `wire-gzip` | accept |
| `chain-wire-dup-cl-495` | `wire-dup-cl` | reject |
| `chain-wire-dup-cl-496` | `wire-dup-cl` | reject |
| `chain-wire-dup-cl-497` | `wire-dup-cl` | reject |
| `chain-wire-dup-cl-498` | `wire-dup-cl` | reject |
| `chain-wire-cl-plus-te-499` | `wire-cl-plus-te` | reject |
| `chain-wire-cl-plus-te-500` | `wire-cl-plus-te` | reject |
| `chain-wire-cl-plus-te-501` | `wire-cl-plus-te` | reject |
| `chain-wire-cl-plus-te-502` | `wire-cl-plus-te` | reject |
| `chain-wire-truncated-503` | `wire-truncated` | reject |
| `chain-wire-truncated-504` | `wire-truncated` | reject |
| `chain-wire-truncated-505` | `wire-truncated` | reject |
| `chain-wire-truncated-506` | `wire-truncated` | reject |
| `chain-wire-bad-chunk-507` | `wire-bad-chunk` | reject |
| `chain-wire-bad-chunk-508` | `wire-bad-chunk` | reject |
| `chain-wire-bad-chunk-509` | `wire-bad-chunk` | reject |
| `chain-wire-extra-junk-510` | `wire-extra-junk` | accept |
| `chain-wire-extra-junk-511` | `wire-extra-junk` | accept |
| `chain-wire-extra-junk-512` | `wire-extra-junk` | accept |
| `chain-wire-extra-junk-513` | `wire-extra-junk` | accept |
| `chain-wire-head-514` | `wire-head` | accept |
| `chain-wire-204-cl-515` | `wire-204-cl` | reject |
| `chain-weird-resp-header-516` | `weird-resp-header` | accept |
| `chain-weird-resp-header-517` | `weird-resp-header` | accept |
| `chain-weird-resp-header-518` | `weird-resp-header` | accept |
| `chain-weird-resp-header-519` | `weird-resp-header` | accept |
| `chain-weird-resp-header-520` | `weird-resp-header` | accept |
| `chain-weird-resp-header-521` | `weird-resp-header` | accept |
| `chain-weird-resp-header-522` | `weird-resp-header` | accept |
| `chain-weird-resp-header-523` | `weird-resp-header` | accept |
| `chain-weird-resp-header-524` | `weird-resp-header` | accept |
| `chain-weird-resp-header-525` | `weird-resp-header` | accept |
| `chain-weird-resp-header-526` | `weird-resp-header` | accept |
| `chain-weird-resp-header-527` | `weird-resp-header` | accept |
| `chain-weird-resp-header-528` | `weird-resp-header` | accept |
| `chain-weird-resp-header-529` | `weird-resp-header` | accept |
| `chain-weird-resp-header-530` | `weird-resp-header` | accept |
| `chain-weird-resp-header-531` | `weird-resp-header` | accept |
| `chain-weird-resp-header-532` | `weird-resp-header` | accept |
| `chain-json-resp-533` | `json-resp` | accept |
| `chain-json-resp-534` | `json-resp` | accept |
| `chain-json-resp-535` | `json-resp` | accept |
| `chain-json-resp-536` | `json-resp` | accept |
| `chain-json-resp-537` | `json-resp` | accept |
| `chain-json-resp-538` | `json-resp` | accept |
| `chain-json-resp-539` | `json-resp` | accept |
| `chain-json-resp-540` | `json-resp` | accept |
| `chain-json-resp-541` | `json-resp` | accept |
| `chain-json-resp-542` | `json-resp` | accept |
| `chain-json-resp-543` | `json-resp` | accept |
| `chain-json-resp-544` | `json-resp` | accept |
| `chain-json-resp-545` | `json-resp` | accept |
| `chain-json-resp-546` | `json-resp` | accept |
| `chain-json-resp-547` | `json-resp` | accept |
| `chain-json-resp-548` | `json-resp` | accept |
| `chain-json-resp-549` | `json-resp` | accept |
| `chain-json-resp-550` | `json-resp` | accept |
| `chain-json-resp-551` | `json-resp` | accept |
| `chain-json-resp-552` | `json-resp` | accept |
| `chain-binary-resp-553` | `binary-resp` | accept |
| `chain-binary-resp-554` | `binary-resp` | accept |
| `chain-binary-resp-555` | `binary-resp` | accept |
| `chain-binary-resp-556` | `binary-resp` | accept |
| `chain-binary-resp-557` | `binary-resp` | accept |
| `chain-binary-resp-558` | `binary-resp` | accept |
| `chain-binary-resp-559` | `binary-resp` | accept |
| `chain-binary-resp-560` | `binary-resp` | accept |
| `chain-binary-resp-561` | `binary-resp` | accept |
| `chain-binary-resp-562` | `binary-resp` | accept |
| `chain-binary-resp-563` | `binary-resp` | accept |
| `chain-binary-resp-564` | `binary-resp` | accept |
| `chain-binary-resp-565` | `binary-resp` | accept |
| `chain-binary-resp-566` | `binary-resp` | accept |
| `chain-binary-resp-567` | `binary-resp` | accept |
| `chain-tamper-process-568` | `tamper-process` | reject |
| `chain-tamper-process-569` | `tamper-process` | reject |
| `chain-tamper-process-570` | `tamper-process` | reject |
| `chain-tamper-process-571` | `tamper-process` | reject |
| `chain-tamper-process-572` | `tamper-process` | reject |
| `chain-tamper-process-573` | `tamper-process` | reject |
| `chain-tamper-processed-574` | `tamper-processed` | reject |
| `chain-tamper-processed-575` | `tamper-processed` | reject |
| `chain-tamper-processed-576` | `tamper-processed` | reject |
| `chain-tamper-processed-577` | `tamper-processed` | reject |
| `chain-tamper-processed-578` | `tamper-processed` | reject |
| `chain-tamper-processed-579` | `tamper-processed` | reject |
| `chain-tamper-processing-body-580` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-581` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-582` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-583` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-584` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-585` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-586` | `tamper-processing-body` | reject |
| `chain-tamper-processing-body-587` | `tamper-processing-body` | reject |
| `chain-wrong-processing-key-588` | `wrong-processing-key` | reject |
| `chain-wrong-processing-key-589` | `wrong-processing-key` | reject |
| `chain-wrong-processing-key-590` | `wrong-processing-key` | reject |
| `chain-wrong-processing-key-591` | `wrong-processing-key` | reject |
| `chain-wrong-processing-key-592` | `wrong-processing-key` | reject |
| `chain-wrong-processing-key-593` | `wrong-processing-key` | reject |
| `chain-client-blind-594` | `client-blind` | accept |
| `chain-client-blind-595` | `client-blind` | accept |
| `chain-client-blind-596` | `client-blind` | accept |
| `chain-client-blind-597` | `client-blind` | accept |
| `chain-body-encryption-none-598` | `body-encryption-none` | accept |
| `chain-wire-trailer-cl-599` | `wire-trailer-cl` | accept |
| `chain-wire-chunk-overflow-600` | `wire-chunk-overflow` | reject |
| `chain-wire-chunk-uppercase-601` | `wire-chunk-uppercase` | accept |
| `chain-wire-bare-lf-602` | `wire-bare-lf` | accept |
| `chain-wire-space-before-colon-603` | `wire-space-before-colon` | accept |
| `chain-wire-interim-103-604` | `wire-interim-103` | reject |
| `chain-wire-leading-crlf-605` | `wire-leading-crlf` | reject |

## 檔案

- 案例生成：`tests/weird_http/cases.py`、`response_cases.py`
- 驗證規則：`tests/weird_http/validate.py`
- 向量：`tests/vectors/weird-http-vectors.json`、`weird-response-chain-vectors.json`（Kotlin 對照同步）
- 報告：`docs/weird-http-transport-test.md`、`docs/weird-response-chain-test.md`

