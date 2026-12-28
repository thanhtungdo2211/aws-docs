# 13 · S3 Security · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

| Mối lo | Công cụ |
|---|---|
| Lộ dữ liệu khi lưu | Mã hóa: SSE-S3, SSE-KMS, DSSE-KMS, SSE-C, phía client |
| Lộ dữ liệu trên đường truyền | HTTPS, bắt buộc bằng `aws:SecureTransport` |
| Cho người ngoài dùng tạm | **Pre-signed URL** |
| Trình duyệt bị chặn khi gọi bucket | **CORS** |
| Xóa nhầm, xóa ác ý | Versioning, MFA Delete, Object Lock |
| Bucket policy quá dài | Access Points |
| Ai đã truy cập | Access Logs, CloudTrail |

Phần sát công việc của bạn nhất là pre-signed URL, KMS và phân quyền theo prefix. Đề thi thì hỏi nhiều về **chọn kiểu mã hóa** và **Object Lock**.

## 2. Kiến thức cần hiểu

### 2.1 Bốn kiểu mã hóa (tr. 2–8)

| Kiểu | Ai giữ key | Ai mã hóa | Từ khóa trong đề |
|---|---|---|---|
| **SSE-S3** | AWS | S3 | Mặc định, không phải làm gì |
| **SSE-KMS** | KMS, bạn kiểm soát được | S3 | **Audit** ai dùng key, kiểm soát quyền key, tự xoay key |
| **DSSE-KMS** | KMS | S3, hai lớp | Quy định đòi **mã hóa hai lớp** |
| **SSE-C** | **Bạn**, gửi key trong mỗi request | S3 | Key ở ngoài AWS nhưng để S3 mã hóa. Bắt buộc HTTPS |
| **Client-side** | Bạn | **Bạn**, trước khi gửi | AWS **không bao giờ** thấy dữ liệu gốc |

```mermaid
flowchart TD
  a{"AWS được thấy<br/>dữ liệu gốc?"} -->|"Không"| cse["Client-side<br/>encryption"]
  a -->|"Được"| b{"Key phải nằm<br/>ngoài AWS?"}
  b -->|"Phải"| ssec["SSE-C"]
  b -->|"Không"| c{"Bắt buộc<br/>hai lớp mã hóa?"}
  c -->|"Có"| dsse["DSSE-KMS"]
  c -->|"Không"| d{"Cần audit hoặc<br/>kiểm soát key?"}
  d -->|"Có"| kms["SSE-KMS"]
  d -->|"Không"| s3["SSE-S3"]
```

Giá trị header `x-amz-server-side-encryption` (tr. 3, 4, 6): SSE-S3 là `AES256`, SSE-KMS là `aws:kms`, DSSE-KMS là `aws:kms:dsse`.

Cách chọn: AWS được thấy dữ liệu gốc không? Không → client-side. Được, nhưng key phải do bạn giữ → SSE-C. Cần audit hoặc kiểm soát key → SSE-KMS. Còn lại → SSE-S3.

### 2.2 SSE-KMS cần thêm quyền và quota (tr. 5)

- Upload gọi `kms:GenerateDataKey`, download gọi `kms:Decrypt`. Thiếu quyền KMS thì có `s3:GetObject` vẫn bị **403**.
- Mỗi lần gọi tính vào quota KMS. Slide ghi 5.500, 10.000 hoặc 30.000 mỗi giây tùy Region; hiện nay là 10.000, 20.000 (gồm Tokyo và Singapore) hoặc 100.000.

**Ngoài slide:**

- **S3 Bucket Key** giảm tới 99% số lần gọi KMS. Nên bật khi dùng SSE-KMS. Chỉ có tác dụng với object ghi **sau khi** bật; object cũ phải copy lại.
- Multipart upload cần **cả** `GenerateDataKey` và `Decrypt`.
- Object mã hóa bằng key do AWS quản lý (`aws/s3`) **không chia sẻ được sang account khác**. Phải dùng customer managed key.

### 2.3 Bắt buộc HTTPS và bắt buộc mã hóa (tr. 9–11)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyPlainHttp",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::example-documents",
        "arn:aws:s3:::example-documents/*"
      ],
      "Condition": { "Bool": { "aws:SecureTransport": "false" } }
    }
  ]
}
```

- Mặc định mọi object mới đều được mã hóa SSE-S3.
- Muốn từ chối upload không dùng KMS: bucket policy `Deny` khi header `x-amz-server-side-encryption` khác `aws:kms`.
- Bucket policy được xét **trước** default encryption. Upload không có header sẽ bị policy từ chối, dù bucket có mặc định là KMS.

### 2.4 CORS (tr. 12–14)

Trình duyệt chặn trang ở origin A gọi sang origin B, trừ khi B cho phép. Origin gồm **giao thức, tên miền và cổng**.

- Cấu hình CORS đặt ở bucket **được gọi**, không phải bucket chứa trang web.
- Với `PUT`, `DELETE` hoặc header tùy chỉnh, trình duyệt gửi request `OPTIONS` (preflight) trước. `GET` đơn giản thì không có preflight, nhưng vẫn cần header cho phép trong câu trả lời.

```mermaid
sequenceDiagram
  participant B as Trình duyệt
  participant W as Origin A (trang web)
  participant S as Bucket (origin B)
  B->>W: Tải trang
  W-->>B: HTML, JavaScript
  B->>S: OPTIONS, Origin A, muốn PUT
  alt Bucket cho phép origin A
    S-->>B: Access-Control-Allow-Origin A
    B->>S: PUT file
    S-->>B: 200, ETag
  else Không có cấu hình CORS
    S-->>B: 403
    Note over B: Trình duyệt chặn, báo CORS error
  end
```
- CORS chỉ có tác dụng với **trình duyệt**. Nó không phải cơ chế phân quyền; `curl` và server không quan tâm.

Dấu hiệu: gọi bằng `curl` hoặc Postman thì được, trên trình duyệt thì lỗi.

### 2.5 MFA Delete (tr. 15)

- Cần MFA để: xóa vĩnh viễn một version, hoặc tạm dừng versioning.
- Không cần MFA để: bật versioning, liệt kê version.
- Chỉ **root** của account sở hữu bật và tắt được, và phải bật versioning trước.
- **Ngoài slide:** không bật được trên console, phải dùng CLI. Không dùng chung với lifecycle.

### 2.6 Access Logs (tr. 16–17)

- Ghi mọi request, kể cả bị từ chối, sang bucket khác **cùng Region**.
- **Không** ghi log vào chính bucket đang theo dõi, vì sẽ tạo vòng lặp.
- Phân tích bằng Athena.
- **Ngoài slide:** log đến chậm, thường trong vài giờ. Cần audit chắc chắn từng lệnh gọi API thì dùng CloudTrail data events ([chương 23](../23-monitoring-audit-and-performance/README.md)).

### 2.7 Pre-signed URL (tr. 18)

- URL tạm, mang **quyền của người tạo ra nó**, cho đúng một thao tác trên đúng một key.
- Hết hạn: console tối đa 12 giờ; CLI và SDK mặc định 1 giờ, tối đa **7 ngày**.

**Ngoài slide, ba điều hay bị hiểu sai:**

1. Tạo URL không gọi AWS và không kiểm tra quyền. Người tạo thiếu quyền thì URL vẫn sinh ra, nhưng dùng sẽ bị 403.
2. URL tạo bằng **role** hết hạn khi credential tạm của role hết hạn, dù bạn đặt 7 ngày.
3. Dùng được **nhiều lần** cho tới lúc hết hạn. Không có tùy chọn dùng một lần.

### 2.8 Object Lock và Glacier Vault Lock (tr. 19–20)

Mô hình **WORM**: ghi một lần, đọc nhiều lần.

| | Governance | Compliance |
|---|---|---|
| Ai xóa được trước hạn | Người có quyền đặc biệt | **Không ai, kể cả root** |
| Rút ngắn thời hạn | Được, nếu có quyền | Không |
| Từ khóa | "Ngăn đa số người dùng" | "Quy định pháp luật", "không ai xóa được" |

- **Retention period**: khóa đến một thời điểm, gia hạn được.
- **Legal hold**: khóa vô thời hạn đến khi gỡ, độc lập với retention. Cần quyền `s3:PutObjectLegalHold`.
- Object Lock cần versioning và khóa **từng version**. Ghi đè vẫn tạo được version mới.
- **Vault Lock**: khóa chính sách của Glacier vault, đã khóa thì không sửa được nữa.

### 2.9 Access Points (tr. 21–25)

- Mỗi nhóm một access point, có DNS và policy riêng. Thay cho một bucket policy khổng lồ.
- **VPC origin**: chỉ truy cập được từ trong VPC, cần VPC endpoint. Endpoint policy phải cho phép cả bucket và access point.
- **Multi-Region Access Point**: một endpoint toàn cầu, đưa request tới bucket gần nhất, kèm replication hai chiều. Hỗ trợ active-active và active-passive, chuyển hướng trong vài phút.

```mermaid
flowchart LR
  f["Nhóm Tài chính"] --> ap1["Access point finance<br/>đọc ghi finance/*"]
  s["Nhóm Bán hàng"] --> ap2["Access point sales<br/>đọc ghi sales/*"]
  an["Nhóm Phân tích"] --> ap3["Access point analytics<br/>chỉ đọc cả hai"]
  ap1 --> b["Một bucket<br/>policy đơn giản"]
  ap2 --> b
  ap3 --> b
```

### 2.10 S3 Object Lambda (tr. 26)

Lambda sửa dữ liệu **lúc đọc**: che thông tin cá nhân, đổi định dạng, đóng dấu ảnh. Một bucket gốc, nhiều cách nhìn. Cần một S3 Access Point và một Object Lambda Access Point phía trên.

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| SSE-C là một lựa chọn bình thường | Từ 4/2026, bucket mới **tắt SSE-C theo mặc định**, phải bật thủ công | Vẫn là đáp án khi key do khách hàng giữ và S3 mã hóa |
| S3 Object Lambda | Từ 11/2025 chỉ dành cho khách hàng đang dùng | Đề vẫn có thể hỏi. Hệ thống mới thì không dùng được |
| Phải gửi header để có SSE-S3 | Mã hóa tự động từ 1/2023, không cần header | "Mã hóa mặc định, ít công nhất" → SSE-S3 |
| Access Logs vào bucket | Nay gửi được cả vào CloudWatch Logs | Đáp án quen thuộc: bucket riêng + Athena |
| Quota KMS 5.500 / 10.000 / 30.000 | 10.000 / 20.000 / 100.000 mỗi giây | Đề hỏi cách xử lý throttling, không hỏi con số |
| Glacier Vault Lock | Dịch vụ Glacier kiểu vault không nhận khách hàng mới. Object Lock thay thế, dùng cho mọi lớp | Đọc kỹ: "vault" → Vault Lock, "object" → Object Lock |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Upload trực tiếp từ client

Cho file đi qua API thì tốn băng thông, tốn RAM và vướng giới hạn payload. Mẫu chuẩn:

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as API
  participant S as S3
  participant Q as EventBridge + SQS
  participant W as Worker
  C->>A: POST /jobs
  A->>A: Kiểm tra quyền, tạo job PENDING
  A-->>C: job_id và pre-signed URL
  C->>S: PUT file, không qua API
  S->>Q: Object Created (size, ETag)
  Q->>W: Giao job
  W->>W: Kiểm tra size
  W->>S: GET với IfMatch = ETag
  W->>S: Ghi kết quả vào output/
  W->>A: Đổi trạng thái DONE trong database
```

Pre-signed PUT đơn giản có ba lỗ hổng, vì chữ ký chỉ gồm những gì bạn đưa vào:

| Lỗ hổng | Hậu quả | Cách chặn |
|---|---|---|
| **Không giới hạn kích thước** | Gửi file 5 GB, worker hết RAM | Pre-signed **POST** với `content-length-range`; hoặc client khai báo kích thước và API ký kèm đúng `ContentLength` đó; luôn kiểm tra lại `size` trong worker |
| **Content-Type tùy ý** | File HTML hoặc file thực thi giả làm PDF | Ký kèm `ContentType`, và kiểm tra nội dung thật trong worker |
| **URL dùng lại được** | Ghi đè file **sau khi** đã kiểm tra | Ký kèm `If-None-Match: *`; hoặc worker đọc với `IfMatch` |

Pre-signed POST để S3 tự từ chối file quá lớn:

```python
upload = s3.generate_presigned_post(
    Bucket=bucket,
    Key=f"input/{tenant_id}/{job_id}/source.pdf",
    Fields={"Content-Type": "application/pdf"},
    Conditions=[
        {"Content-Type": "application/pdf"},
        ["content-length-range", 1, 50 * 1024 * 1024],
    ],
    ExpiresIn=300,
)
```

Pre-signed PUT chỉ ghi được một lần:

```python
upload_url = s3.generate_presigned_url(
    "put_object",
    Params={
        "Bucket": bucket,
        "Key": key,
        "ContentType": "application/pdf",
        "IfNoneMatch": "*",
    },
    ExpiresIn=300,
)
```

Client phải gửi **đúng** các header đã ký, ở đây là `Content-Type: application/pdf` và `If-None-Match: *`. Nếu object đã tồn tại, S3 trả **412**. Lỗi `SignatureDoesNotMatch` thường do header gửi lên khác lúc ký.

Bốn quy tắc nữa:

- **Key do server quyết định**, không lấy từ client. Nếu không, người dùng có thể ghi vào thư mục của người khác.
- Hết hạn ngắn, 5–15 phút.
- Job PENDING mà không có file sau vài giờ thì dọn đi.
- Không ghi URL vào log. Phần query string **là credential**.

### 4.2 File bị thay đổi giữa lúc kiểm tra và lúc xử lý

URL còn hạn nên client có thể PUT lần nữa sau khi hệ thống đã kiểm tra kích thước và xếp hàng. Worker sẽ xử lý một file **chưa từng được kiểm tra**.

Cách chắc chắn: lưu `ETag` từ sự kiện, và worker chỉ đọc đúng bản đó.

```python
response = s3.get_object(Bucket=bucket, Key=key, IfMatch=expected_etag)
```

File đã đổi thì S3 trả 412, job dừng với lỗi rõ ràng. Bucket có versioning thì đọc theo `VersionId` cũng được.

### 4.3 Đưa file cho hệ thống bên ngoài đọc

Server GPU on-premises hoặc LLM provider cần tải file. Pre-signed GET tránh phải cấp access key cho họ.

- **Thời hạn phải dài hơn thời gian chờ trong hàng**, không chỉ thời gian tải. Ký ngay trước khi gọi, đừng ký lúc tạo job rồi để trong queue.
- URL ký bằng role chết theo credential của role. URL 7 ngày cho khách hàng không làm được bằng role của Lambda; hãy cho khách gọi API để nhận URL mới.
- Bên nhận tải từ URL do người khác gửi là nguy cơ **SSRF**. Chỉ chấp nhận host S3 của bạn, không theo redirect, giới hạn kích thước và thời gian.
- Provider có thể lưu lại nội dung đã tải. Đó là vấn đề hợp đồng, pre-signed URL không giải quyết.

### 4.4 Phân quyền theo từng thành phần

| Thành phần | Cần | Không cần |
|---|---|---|
| API ký URL upload | `PutObject` trên `input/*` | Đọc hoặc xóa |
| Worker | `GetObject` trên `input/*`; `PutObject` trên `work/*`, `output/*` | Ghi vào `input/*` |
| API trả kết quả | `GetObject` trên `output/*` | Quyền ghi |

URL thừa hưởng quyền của role ký, nên role của API càng hẹp thì một URL bị lộ hay một lỗi code càng ít nguy hiểm.

**404 hay 403?** Đọc một key không tồn tại: có `s3:ListBucket` thì trả **404**, không có thì trả **403**. Worker dựa vào 404 để biết "chưa có kết quả" sẽ hỏng khi bạn siết quyền. Có một bẫy sâu hơn, rút ra từ thực tế và chưa thấy tài liệu AWS nói rõ: điều kiện `StringLike` trên `s3:prefix` cũng làm mất 404, vì `GetObject` không mang theo giá trị `s3:prefix`. Có thể dùng `StringLikeIfExists`; hãy thử trên bucket của bạn trước:

```json
{
  "Effect": "Allow",
  "Action": "s3:ListBucket",
  "Resource": "arn:aws:s3:::example-documents",
  "Condition": { "StringLikeIfExists": { "s3:prefix": "output/*" } }
}
```

Đánh đổi: `IfExists` cũng cho phép lệnh list **không** kèm prefix, tức liệt kê được tên key của cả bucket. Chỉ dùng khi role đó được phép biết tên key.

### 4.5 Tách dữ liệu nhiều khách hàng

| Cách | Cô lập | Hợp khi |
|---|---|---|
| Prefix theo tenant, kiểm tra trong code | Yếu, một lỗi code là lộ | Công cụ nội bộ |
| Prefix + credential tạm giới hạn theo tenant (STS session policy) | Tốt | SaaS thông thường |
| Access point hoặc KMS key riêng mỗi tenant | Mạnh | Khách hàng yêu cầu tách key |
| Bucket hoặc account riêng | Mạnh nhất | Hợp đồng hoặc luật bắt buộc |

Key KMS riêng cho mỗi tenant có một lợi ích phụ: vô hiệu hóa key là toàn bộ dữ liệu của tenant đó không đọc được nữa.

### 4.6 SSE-KMS trong pipeline

Bật SSE-KMS cho bucket tài liệu là hợp lý khi khách hàng cần audit. Kiểm tra trước:

- [ ] Role của **mọi** thành phần có quyền KMS: API ký URL, worker, Lambda, job batch.
- [ ] **Bucket Key** đã bật **trước khi** ghi dữ liệu, để không chạm quota khi chạy lại hàng trăm nghìn file. File ghi trước đó phải copy lại.
- [ ] Dùng customer managed key nếu có account khác đọc.
- [ ] Queue nhận sự kiện S3 có key policy phù hợp ([chương 16](../16-integration-and-messaging/report.md#27-bảo-mật-sqs-và-sns-tr-11-24)).

Lỗi điển hình: bật KMS buổi chiều, tối đó batch đọc file báo `AccessDenied` dù IAM cho S3 không đổi.

### 4.7 Dữ liệu cá nhân: giữ và xóa

- **Gom đủ mọi bản sao** khi xóa: file gốc, ảnh từng trang, kết quả thô của LLM, embedding, version cũ, bucket đích của replication, log prompt.
- **Object Lock chế độ Compliance mâu thuẫn với quyền yêu cầu xóa.** Đã khóa thì không ai xóa được cho đến hết hạn. Chỉ dùng cho dữ liệu luật bắt giữ, không bật cho cả bucket tài liệu.
- Bucket có MFA Delete thì lifecycle không chạy được. Với dữ liệu cần tự xóa, chọn Object Lock chế độ Governance thay cho MFA Delete.
- **Che dữ liệu trước khi lưu** tốt hơn che lúc đọc, nhất là khi S3 Object Lambda không còn nhận khách hàng mới.

### 4.8 CORS cho upload từ trình duyệt

```yaml
CorsConfiguration:
  CorsRules:
    - AllowedOrigins: ["https://app.example.com"]
      AllowedMethods: [PUT, POST, GET]
      AllowedHeaders: ["Content-Type", "If-None-Match"]
      ExposedHeaders: [ETag]
      MaxAge: 3000
```

- `AllowedOrigins` ghi đúng giao thức và tên miền, **không có dấu `/` ở cuối**.
- Thêm header vào URL đã ký thì phải thêm vào `AllowedHeaders`.
- Multipart từ trình duyệt cần đọc `ETag` của từng phần, nên phải có trong `ExposedHeaders`.
- Trình duyệt báo "CORS error" cả khi lỗi thật là 403. Xem tab Network, hoặc thử lại bằng `curl` để thấy lỗi gốc.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Mã hóa mặc định, không quản lý key | SSE-S3 |
| Audit việc dùng key, kiểm soát key | SSE-KMS |
| Hai lớp mã hóa | DSSE-KMS |
| Key do khách hàng giữ, S3 mã hóa | SSE-C |
| AWS không được thấy dữ liệu gốc | Client-side encryption |
| Throttling khi dùng SSE-KMS | Quota KMS; S3 Bucket Key |
| Bắt buộc HTTPS | Bucket policy với `aws:SecureTransport` |
| Lỗi chỉ xảy ra trên trình duyệt | CORS, ở bucket được gọi |
| Cho tải hoặc upload tạm thời | Pre-signed URL |
| Không ai xóa được, kể cả root | Object Lock **Compliance** |
| Một số admin vẫn xóa được | Object Lock **Governance** |
| Giữ vô thời hạn cho vụ kiện | Legal hold |
| Chống xóa vĩnh viễn, cần mã xác thực | MFA Delete |
| Nhiều nhóm, nhiều prefix, policy phức tạp | Access Points |
| Một endpoint cho nhiều Region | Multi-Region Access Point |
| Biến đổi dữ liệu lúc đọc | S3 Object Lambda |
| Bucket phình to sau khi bật log | Log ghi vào chính nó |

## 6. Câu hỏi luyện tập

**Câu 1.** Quy định yêu cầu mã hóa, đồng thời ghi lại ai đã dùng key và khi nào. Ít vận hành nhất?

- A. SSE-S3
- B. SSE-C
- C. Client-side encryption
- D. SSE-KMS

<details><summary>Đáp án</summary>

**D.** CloudTrail ghi lại mỗi lần dùng key KMS. SSE-S3 không cho xem điều đó.

</details>

**Câu 2.** AWS không được phép thấy dữ liệu ở dạng chưa mã hóa vào bất kỳ lúc nào.

- A. SSE-C
- B. Client-side encryption
- C. SSE-KMS với customer managed key
- D. DSSE-KMS

<details><summary>Đáp án</summary>

**B.** Mọi kiểu SSE đều gửi dữ liệu gốc tới S3 rồi S3 mới mã hóa.

</details>

**Câu 3.** Ứng dụng liên tục ghi object mới bằng SSE-KMS rồi đọc lại ngay, và bị KMS throttling. Sửa ít thay đổi nhất?

- A. Bật S3 Bucket Key
- B. Chuyển sang Glacier
- C. Tắt mã hóa
- D. Bật Transfer Acceleration

<details><summary>Đáp án</summary>

**A.** Giảm mạnh số lần gọi KMS cho object ghi sau khi bật. Object cũ phải copy lại. Có thể xin thêm quota KMS nếu vẫn thiếu.

</details>

**Câu 4.** Role có `s3:GetObject` trên bucket nhưng đọc object mã hóa SSE-KMS bị `AccessDenied`.

- A. Thiếu `s3:ListAllMyBuckets`
- B. Bucket chưa bật versioning
- C. Thiếu `kms:Decrypt` trên key
- D. Thiếu CORS

<details><summary>Đáp án</summary>

**C.** Đọc object SSE-KMS cần cả quyền S3 lẫn quyền KMS.

</details>

**Câu 5.** Hồ sơ tài chính phải giữ 7 năm, không ai được xóa hay sửa, kể cả root.

- A. MFA Delete
- B. Object Lock chế độ Governance
- C. Object Lock chế độ Compliance
- D. Bucket policy từ chối `DeleteObject`

<details><summary>Đáp án</summary>

**C.** Governance và bucket policy đều có người gỡ được.

</details>

**Câu 6.** Website ở `https://www.example.com` tải font từ một bucket khác. `curl` tải được, trình duyệt báo lỗi.

- A. Cấu hình CORS trên bucket chứa font
- B. Cấu hình CORS trên bucket chứa website
- C. Bật Transfer Acceleration
- D. Đổi sang SSE-S3

<details><summary>Đáp án</summary>

**A.** Bucket được gọi phải cho phép origin của trang web.

</details>

**Câu 7.** Người dùng đã đăng nhập được tải báo cáo riêng của họ trong 10 phút. Bucket phải riêng tư.

- A. Bucket policy công khai kèm tên file khó đoán
- B. Tạo IAM user cho mỗi người dùng
- C. Static website hosting
- D. Pre-signed URL hết hạn sau 10 phút

<details><summary>Đáp án</summary>

**D.** Quyền tạm trên đúng một object, không cần tài khoản AWS cho người dùng.

</details>

**Câu 8.** Mọi truy cập vào bucket phải dùng HTTPS.

- A. Bật default encryption
- B. Bucket policy `Deny` khi `aws:SecureTransport` là `false`
- C. Bật Object Lock
- D. Bật Access Logs và cảnh báo khi thấy request dùng HTTP

<details><summary>Đáp án</summary>

**B.** Default encryption bảo vệ dữ liệu khi lưu, không liên quan đường truyền.

</details>

**Câu 9.** Sau khi bật Access Logs, dung lượng bucket tăng không ngừng dù không ai upload.

- A. Versioning tự bật
- B. Lifecycle bị lỗi
- C. KMS tạo thêm một object khóa cho mỗi lần đọc
- D. Log được ghi vào chính bucket đang theo dõi

<details><summary>Đáp án</summary>

**D.** Mỗi lần ghi log sinh ra một request mới, lại được ghi log. Dùng bucket riêng.

</details>

**Câu 10.** Data lake có 40 nhóm, mỗi nhóm một prefix. Bucket policy quá dài và khó sửa.

- A. Tạo access point riêng cho mỗi nhóm
- B. Dùng ACL cho từng object
- C. Tạo 40 pre-signed URL
- D. Bật Requester Pays

<details><summary>Đáp án</summary>

**A.** Mỗi access point có policy riêng, nhỏ và độc lập.

</details>

**Câu 11.** Account B cần đọc object mã hóa bằng key `aws/s3` trong account A. Bucket policy đã đúng nhưng vẫn bị từ chối.

- A. Bật CORS cho account B
- B. Mã hóa lại bằng customer managed key và cấp quyền key cho account B
- C. Bật Block Public Access
- D. Chuyển object sang One Zone-IA để account B đọc được mà không cần quyền trên key

<details><summary>Đáp án</summary>

**B.** Không sửa được key policy của key do AWS quản lý.

</details>

### Tình huống AI

**Câu 12.** API ký pre-signed PUT cho client. Một người dùng gửi file 4 GB làm worker hết RAM. Muốn S3 **tự từ chối** file quá 50 MB.

- A. Rút ngắn thời gian hết hạn
- B. Bật versioning
- C. Dùng pre-signed POST với điều kiện `content-length-range`
- D. Đặt CORS chỉ cho phép `PUT` và `MaxAge` rất nhỏ

<details><summary>Đáp án</summary>

**C.** Pre-signed PUT không đặt được khoảng kích thước. Worker vẫn nên tự kiểm tra để phòng xa.

</details>

**Câu 13.** Lambda ký pre-signed GET với thời hạn 7 ngày để gửi email cho khách. Khách báo link hỏng ngay trong ngày.

- A. URL hết hạn cùng credential tạm của role
- B. S3 chỉ cho URL tối đa 1 giờ
- C. Email làm đổi region của URL
- D. Khách chưa đăng nhập AWS

<details><summary>Đáp án</summary>

**A.** Gửi link tới API của bạn, và API ký URL mới mỗi khi khách bấm. Cách này còn kiểm tra được quyền và thu hồi được.

</details>

**Câu 14.** Hệ thống kiểm tra kích thước file rồi xếp job vào queue. Kẻ tấn công dùng lại URL upload để thay file trước khi worker đọc. Chặn thế nào?

- A. Tăng visibility timeout để message không bị worker khác nhận trong lúc kiểm tra file
- B. Bật Access Logs
- C. Mã hóa bằng SSE-KMS
- D. Worker đọc với `IfMatch` bằng ETag đã kiểm tra, hoặc ký URL kèm `If-None-Match: *`

<details><summary>Đáp án</summary>

**D.** Cách đầu phát hiện file bị đổi, cách sau không cho ghi lần hai. Các lựa chọn khác không ngăn được việc thay file.

</details>

**Câu 15.** Worker coi lỗi 404 của `GetObject` là "chưa có kết quả". Sau khi siết quyền IAM, nó nhận 403 và báo job lỗi. Nguyên nhân?

- A. S3 đang gặp sự cố
- B. Object bị khóa bởi Object Lock, nên role không đọc được cho tới khi hết hạn
- C. Role không còn `s3:ListBucket`, nên S3 trả 403 cho key không tồn tại
- D. Bucket chuyển sang Region khác

<details><summary>Đáp án</summary>

**C.** S3 không tiết lộ key có tồn tại hay không cho người không có quyền list. Cấp lại `ListBucket`, hoặc lấy trạng thái từ database.

</details>

### Luyện thêm

**Câu 16.** Công ty tự quản lý key trong HSM riêng, muốn S3 thực hiện việc mã hóa và không lưu key.

- A. SSE-S3
- B. SSE-KMS với key `aws/s3`
- C. SSE-C
- D. DSSE-KMS

<details><summary>Đáp án</summary>

**C.** Key đi kèm mỗi request qua HTTPS, S3 dùng xong thì bỏ. Mất key là mất dữ liệu. Bucket mới phải bật cho phép SSE-C.

</details>

**Câu 17.** Quy định đòi hai lớp mã hóa độc lập phía server.

- A. DSSE-KMS
- B. SSE-S3 bật hai lần
- C. SSE-KMS kèm Bucket Key
- D. Bật HTTPS

<details><summary>Đáp án</summary>

**A.** Từ khóa "dual-layer". Các lựa chọn còn lại chỉ có một lớp khi lưu.

</details>

**Câu 18.** Tài liệu liên quan tới vụ kiện phải giữ nguyên, chưa biết đến khi nào.

- A. Retention period 1 năm
- B. MFA Delete
- C. Lifecycle rule
- D. Object Lock legal hold

<details><summary>Đáp án</summary>

**D.** Legal hold không có ngày hết hạn, gỡ bằng quyền `s3:PutObjectLegalHold`.

</details>

**Câu 19.** Cần bật MFA Delete cho bucket. Ai làm và bằng cách nào?

- A. Root của account sở hữu bucket, qua CLI hoặc API
- B. Bất kỳ IAM admin nào có `s3:*`, trên console
- C. Người upload file
- D. AWS Support

<details><summary>Đáp án</summary>

**A.** Bucket phải bật versioning trước. Console không có tùy chọn này.

</details>

**Câu 20.** Giữ log 1 năm, ngăn nhân viên xóa, nhưng nhóm bảo mật vẫn xóa được khi thật cần.

- A. Object Lock Compliance, cấp quyền bypass cho nhóm bảo mật
- B. Glacier Vault Lock
- C. Object Lock Governance, cấp quyền bypass cho nhóm bảo mật
- D. Block Public Access

<details><summary>Đáp án</summary>

**C.** Compliance thì không ai xóa được, kể cả nhóm bảo mật.

</details>

**Câu 21.** Cần biết ai đã tải những file nào trong tháng trước, truy vấn bằng SQL, chi phí thấp. Access Logs đã bật từ đầu năm.

- A. S3 Storage Lens
- B. Cài agent trên S3
- C. Athena trên bucket chứa log
- D. Mở từng file log bằng tay

<details><summary>Đáp án</summary>

**C.** Slide nêu đúng mẫu này. Storage Lens chỉ có số liệu tổng hợp, không có từng request.

</details>

**Câu 22.** Bucket mặc định SSE-KMS, có thêm policy từ chối mọi `PutObject` thiếu header `aws:kms`. Client upload không gửi header mã hóa.

- A. Thành công, vì S3 thêm mã hóa KMS trước khi xét policy
- B. Bị từ chối, vì policy được xét trước mã hóa mặc định
- C. Bị chuyển sang SSE-S3
- D. Thành công nhưng không mã hóa

<details><summary>Đáp án</summary>

**B.** Client phải gửi header, hoặc bỏ điều kiện đó và dựa vào mặc định.

</details>

**Câu 23.** Chỉ ứng dụng trong VPC được truy cập dữ liệu qua một access point, không đi qua Internet.

- A. Access point có network origin là Internet
- B. Access point với VPC origin và VPC endpoint
- C. Static website hosting
- D. CORS chỉ cho phép IP của VPC

<details><summary>Đáp án</summary>

**B.** Endpoint policy phải cho phép cả bucket và access point. CORS không phải kiểm soát truy cập.

</details>

**Câu 24.** Ứng dụng toàn cầu cần **một** endpoint, tự tới bucket gần nhất, và chuyển Region khi có sự cố.

- A. Pre-signed URL cho từng Region
- B. Requester Pays
- C. Transfer Acceleration bật trên bucket ở mỗi Region
- D. S3 Multi-Region Access Point với replication

<details><summary>Đáp án</summary>

**D.** Transfer Acceleration chỉ rút ngắn đường tới một bucket duy nhất.

</details>

**Câu 25.** API nhận một URL do khách gửi rồi server của bạn tải file từ đó. Rủi ro chính và cách chặn?

- A. SSRF; chỉ cho phép host S3 đã định, không theo redirect, giới hạn kích thước và thời gian
- B. CORS; thêm origin của khách vào cấu hình bucket và chỉ cho phép `GET` từ trình duyệt
- C. Hết quota KMS; bật Bucket Key
- D. Lỗi phiên bản; bật versioning

<details><summary>Đáp án</summary>

**A.** URL có thể trỏ vào địa chỉ nội bộ hoặc metadata. Tốt hơn nữa là không nhận URL, mà cấp pre-signed URL để khách upload.

</details>

**Câu 26.** SaaS cam kết khi khách hủy hợp đồng thì toàn bộ dữ liệu của họ không còn đọc được, kể cả bản sao lưu. Thiết kế nào giúp làm nhanh và chắc?

- A. Đổi tên prefix của khách
- B. Tắt Access Logs
- C. Chuyển toàn bộ dữ liệu của khách sang Glacier Deep Archive và gỡ quyền đọc của ứng dụng
- D. Mã hóa bằng KMS key riêng cho mỗi khách, rồi vô hiệu hóa và lên lịch xóa key

<details><summary>Đáp án</summary>

**D.** Không còn key thì mọi bản sao đều vô dụng. Vẫn phải xóa dữ liệu ở các nơi không dùng key đó, như index và log.

</details>

**Câu 27.** Job ký pre-signed GET hạn 1 giờ lúc tạo job, rồi gửi vào queue cho server GPU. Lúc cao điểm nhiều job lỗi 403.

- A. Ký URL ngay trước khi server xử lý, hoặc để server gọi API lấy URL mới
- B. Mở bucket công khai trong giờ cao điểm rồi đóng lại khi queue đã hết job
- C. Tăng `MaxAge` của CORS
- D. Bật Transfer Acceleration

<details><summary>Đáp án</summary>

**A.** Thời gian chờ trong queue đã vượt hạn của URL. Kéo dài hạn thì URL lộ ra cũng sống lâu hơn, và vẫn bị giới hạn bởi credential của role.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Chọn kiểu mã hóa từ hai câu hỏi: ai giữ key, ai được thấy dữ liệu gốc
- [ ] Vì sao có quyền S3 mà vẫn bị 403 với object SSE-KMS
- [ ] CORS cấu hình ở đâu, và vì sao `curl` không gặp lỗi
- [ ] Khác nhau giữa Governance, Compliance và legal hold
- [ ] Ba lỗ hổng của pre-signed PUT đơn giản và cách chặn từng cái
- [ ] Vì sao URL 7 ngày ký bằng role lại hỏng sớm
- [ ] Vì sao siết quyền có thể biến 404 thành 403
- [ ] Danh sách mọi nơi phải xóa khi khách hàng yêu cầu xóa dữ liệu

## Lab

- [`pre-signed-url.sh`](labs/s3-advanced/pre-signed-url.sh): tạo URL với `--expires-in`. Thử thêm: mở URL hai lần, rồi mở lại sau khi hết hạn.
- [`mfa-delete.sh`](labs/s3-advanced/mfa-delete.sh): cần access key của root. **Chỉ đọc hiểu, không nên chạy** trên account thật. Nếu đã chạy, xóa access key của root ngay sau đó.

## Nguồn

- [Mã hóa phía server](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingServerSideEncryption.html), [SSE-KMS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html), [Bucket Key](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html), [SSE-C và thay đổi 4/2026](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerSideEncryptionCustomerKeys.html)
- [Pre-signed URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [điều kiện của POST policy](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTConstructPolicy.html), [ghi có điều kiện](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
- [Quota request của KMS](https://docs.aws.amazon.com/kms/latest/developerguide/requests-per-second.html), [Glacier kiểu vault](https://docs.aws.amazon.com/amazonglacier/latest/dev/introduction.html)
- [GetObject: khi nào trả 403 thay vì 404](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)
- [Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [MFA Delete](https://docs.aws.amazon.com/AmazonS3/latest/userguide/MultiFactorAuthenticationDelete.html), [Access Logs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerLogs.html)
- [CORS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cors.html), [Access Points](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points.html), [Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
- [Thay đổi của S3 Object Lambda](https://docs.aws.amazon.com/AmazonS3/latest/userguide/transforming-objects.html)

Trước: [12 · S3 Advanced](../12-s3-advanced/report.md) · Tiếp theo: [14 · CloudFront and Global Accelerator](../14-cloudfront-and-global-accelerator/README.md)
