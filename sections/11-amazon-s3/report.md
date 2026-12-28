# 11 · Amazon S3 · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu và bảng giá AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

S3 lưu **object** (file) trong **bucket**, truy cập qua API HTTP. Không có ổ đĩa để mount, không có thư mục thật, không phải lo dung lượng.

Bốn ý chính của chương:

1. **Key** là toàn bộ đường dẫn. "Thư mục" chỉ là phần đầu của key, gọi là prefix.
2. **Quyền** đến từ IAM policy và bucket policy. Bucket mới mặc định là riêng tư.
3. **Versioning** giữ bản cũ khi ghi đè hoặc xóa. Replication cần versioning.
4. **Storage class** đổi giá lưu trữ lấy phí đọc, thời gian chờ và thời gian lưu tối thiểu.

Ba chương S3 chia nhau như sau: chương này là nền tảng, [chương 12](../12-s3-advanced/report.md) là lifecycle, sự kiện và hiệu năng, [chương 13](../13-s3-security/report.md) là bảo mật.

## 2. Kiến thức cần hiểu

### 2.1 Bucket và object (tr. 4–6)

| | Quy tắc |
|---|---|
| Bucket | Thuộc **một Region**. Tên 3–63 ký tự, chữ thường, không gạch dưới, không giống địa chỉ IP |
| Tên bucket | Duy nhất toàn cầu, hoặc dùng namespace riêng theo account và Region. Không bắt đầu bằng `xn--`, không kết thúc bằng `-s3alias` |
| Key | Toàn bộ đường dẫn, ví dụ `uploads/job-0001/source.pdf` |
| Kích thước object | Tối đa **50 TB** |
| Một lần PUT | Tối đa **5 GB**. Lớn hơn thì bắt buộc multipart upload |
| Metadata | Cặp key/value gắn vào object, đặt lúc ghi |
| Tag | Tối đa 10, dùng cho lifecycle, phân quyền, chi phí |

**Ngoài slide, tính nhất quán:** S3 là **strong read-after-write**. Ghi xong là đọc và list thấy ngay, kể cả ghi đè và xóa. Tài liệu cũ nói "eventual consistency" đã lỗi thời.

Object không sửa được một phần. Muốn đổi một dòng là ghi lại cả file. Vì vậy S3 không thay được database hay ổ đĩa.

### 2.2 Quyền truy cập (tr. 7–13)

Trong **cùng account**, request được phép khi:

```text
(IAM policy cho phép  HOẶC  bucket policy cho phép)  VÀ  không có Deny nào
```

```mermaid
flowchart TD
  rq["Request tới object"] --> bpa{"Truy cập công khai<br/>và BPA đang bật?"}
  bpa -->|"Có"| no["TỪ CHỐI"]
  bpa -->|"Không"| deny{"Có explicit Deny?"}
  deny -->|"Có"| no
  deny -->|"Không"| acc{"Cùng account<br/>với bucket?"}
  acc -->|"Cùng"| one["Cần IAM policy HOẶC<br/>bucket policy cho phép"]
  acc -->|"Khác"| both["Cần CẢ HAI cho phép"]
```

**Khác account** thì cần **cả hai** bên cho phép: IAM policy ở account gọi và bucket policy ở account sở hữu.

| Tình huống | Dùng |
|---|---|
| EC2, ECS, Lambda của bạn đọc S3 | IAM role |
| Account khác đọc bucket | Bucket policy |
| Công khai cho mọi người | Bucket policy, sau khi tắt Block Public Access |
| Cho một người tải tạm thời | Pre-signed URL ([chương 13](../13-s3-security/report.md)) |

- **Block Public Access** thắng mọi bucket policy công khai. Có thể đặt cho cả account. Bucket mới mặc định bật.
- **ACL** là cơ chế cũ, bucket mới mặc định tắt. Dùng policy.

**Bẫy ARN hay thi:** quyền trên bucket và trên object là hai resource khác nhau.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::example-documents"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:::example-documents/*"
    }
  ]
}
```

### 2.3 Static website (tr. 14)

- Phục vụ HTML, CSS, JS qua endpoint website. Endpoint này chỉ có **HTTP**, dạng `bucket.s3-website-region.amazonaws.com` hoặc `bucket.s3-website.region.amazonaws.com` tùy Region.
- Lỗi **403** thường do chưa cho đọc công khai.
- Cần HTTPS và tên miền riêng → **CloudFront** phía trước. Khi đó giữ bucket riêng tư và chỉ cho CloudFront đọc.

### 2.4 Versioning (tr. 15)

- Bật ở mức bucket. Ghi đè tạo version mới.
- Xóa thường chỉ thêm **delete marker**; xóa marker là khôi phục được. Xóa kèm version ID là **xóa vĩnh viễn**.
- Object có trước khi bật mang version `null`.

```mermaid
flowchart LR
  v1["PUT lần 1<br/>version 111"] --> v2["PUT lần 2<br/>version 222"]
  v2 --> dm["DELETE thường<br/>thêm delete marker"]
  dm -->|"xóa marker"| back["version 222<br/>hiện lại"]
  dm -->|"DELETE kèm<br/>version 222"| gone["222 mất vĩnh viễn<br/>111 vẫn còn"]
```

- Đã bật thì chỉ **tạm dừng** được, không quay về trạng thái chưa bật. Tạm dừng không xóa version cũ.
- **Mọi version đều tính tiền đầy đủ.** Cần lifecycle dọn version cũ.

### 2.5 Replication (tr. 16–17)

| | CRR (khác Region) | SRR (cùng Region) |
|---|---|---|
| Dùng cho | Tuân thủ, DR, giảm độ trễ | Gom log, đồng bộ prod sang test |

```mermaid
flowchart LR
  a["Bucket A<br/>versioning"] -->|"object mới,<br/>bất đồng bộ"| b["Bucket B<br/>versioning"]
  old["Object có từ trước"] -->|"S3 Batch<br/>Replication"| b
  b -.->|"không nối chuỗi"| c["Bucket C"]
  a -->|"muốn tới C thì<br/>thêm rule từ A"| c
```

Các điểm hay thi:

- Cả hai bucket phải bật **versioning**. S3 cần IAM role để sao chép. Khác account được.
- Bất đồng bộ. Chỉ object **mới**; object cũ dùng **S3 Batch Replication**.
- Delete marker: mặc định **không** sao chép, bật tùy chọn được. Xóa theo version ID thì **không bao giờ** sao chép.
- Không nối chuỗi: A → B → C thì object từ A không tới C.
- **Ngoài slide:** cần cam kết thời gian thì dùng **Replication Time Control**, 99,9% object trong 15 phút.

Replication không thay cho backup: ghi đè nhầm ở nguồn cũng được sao chép sang đích. Versioning mới là thứ cứu bạn.

### 2.6 Storage class (tr. 18–25)

Độ bền như nhau: **11 số 9**, tức là lưu 10 triệu object thì trung bình 10.000 năm mới mất một. Khác nhau ở độ sẵn sàng, số AZ, giá và cách đọc.

| Class | AZ | Lấy dữ liệu | Lưu tối thiểu | Dung lượng tính tối thiểu | Dùng khi |
|---|---|---|---|---|---|
| Standard | ≥3 | Tức thì | — | — | Đọc thường xuyên |
| Intelligent-Tiering | ≥3 | Tức thì, trừ hai tầng archive tùy chọn | — | — | **Không biết** mẫu truy cập |
| Standard-IA | ≥3 | Tức thì | 30 ngày | 128 KB | Khoảng một lần mỗi tháng |
| One Zone-IA | **1** | Tức thì | 30 ngày | 128 KB | Dữ liệu **tạo lại được** |
| Glacier Instant Retrieval | ≥3 | **Tức thì** | 90 ngày | 128 KB | Khoảng một lần mỗi quý |
| Glacier Flexible Retrieval | ≥3 | 1–5 phút, 3–5 giờ, 5–12 giờ | 90 ngày | 40 KB (*) | Lưu trữ, chờ được |
| Glacier Deep Archive | ≥3 | 12 hoặc 48 giờ | 180 ngày | 40 KB (*) | Rẻ nhất, lưu nhiều năm |

(*) Slide ghi là mức tối thiểu. Theo tài liệu AWS, đó là **40 KB metadata cộng thêm** cho mỗi object, nên lưu trữ hàng triệu file nhỏ ở đây rất lãng phí. Hãy gộp lại trước.

- **Độ sẵn sàng theo thiết kế** (tr. 24): Standard 99,99%; Standard-IA, Intelligent-Tiering, Glacier Instant 99,9%; One Zone-IA 99,5%.
- **Tầng của Intelligent-Tiering** (tr. 23): Frequent → Infrequent sau 30 ngày → Archive Instant sau 90 ngày, đều tự động. Archive (từ 90 ngày) và Deep Archive (từ 180 ngày) là tùy chọn, phải restore mới đọc được.

```mermaid
flowchart TD
  k{"Đoán được<br/>mẫu truy cập?"} -->|"Không"| it["Intelligent-Tiering"]
  k -->|"Có"| h{"Đọc thường xuyên?"}
  h -->|"Có"| std["Standard"]
  h -->|"Không"| ms{"Cần đọc ngay<br/>trong mili giây?"}
  ms -->|"Có"| az{"Mất một AZ<br/>tạo lại được?"}
  az -->|"Được"| oz["One Zone-IA"]
  az -->|"Không"| f{"Bao lâu<br/>đọc một lần?"}
  f -->|"Mỗi tháng"| ia["Standard-IA"]
  f -->|"Mỗi quý"| gir["Glacier Instant"]
  ms -->|"Không"| w{"Chờ được<br/>12 giờ trở lên?"}
  w -->|"Không"| gfr["Glacier Flexible"]
  w -->|"Có"| gda["Deep Archive"]
```

Cách chọn nhanh:

1. Cần đọc trong **mili giây**? Có → Standard, IA, hoặc Glacier Instant. Không → Glacier Flexible hoặc Deep Archive.
2. Không đoán được mẫu truy cập? → Intelligent-Tiering. Có phí giám sát theo object nhưng **không có phí lấy dữ liệu**.
3. Mất một AZ có chấp nhận không? Chỉ khi có → One Zone-IA.

**"Rẻ hơn" chỉ đúng khi ít đọc và giữ đủ lâu.** Xóa trước thời hạn tối thiểu vẫn trả đủ số ngày.

### 2.7 S3 Express One Zone (tr. 26)

- Độ trễ một chữ số mili giây, hàng trăm nghìn request mỗi giây, đặt cùng AZ với máy tính.
- Dùng **directory bucket**, chỉ một AZ.
- Hợp với huấn luyện model và job đọc rất nhiều file nhỏ. Không phải nơi lưu bản gốc duy nhất.

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| Object tối đa 50 TB | Đúng | Đề cũ ghi **5 TB**. PUT một lần vẫn là 5 GB |
| Tên bucket duy nhất toàn cầu, hoặc theo account và Region | AWS khuyên dùng namespace riêng của account cho bucket mới | Đáp án quen thuộc vẫn là "duy nhất toàn cầu" |
| Không nói về tính nhất quán | Strong consistency cho mọi thao tác | Loại đáp án thêm "chờ dữ liệu đồng bộ" |
| Bảng giá us-east-1 | Giá thay đổi theo Region | Đề hỏi thứ tự rẻ/đắt, không hỏi con số |
| ACL là một cách phân quyền | Mặc định tắt | Ưu tiên bucket policy |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Thiết kế key cho pipeline tài liệu

Key là thứ khó đổi nhất về sau, vì event rule, IAM và lifecycle đều bám vào prefix.

```text
input/{tenant_id}/{job_id}/source.pdf              client ghi, kích hoạt pipeline
work/{tenant_id}/{job_id}/page-0001.png            file trung gian, xóa sau vài ngày
output/{tenant_id}/{job_id}/v3/result.json         kết quả, có phiên bản pipeline
```

- **Mục đích đứng trước.** Lifecycle và event chỉ lọc theo **đầu** key. Nếu tách theo tenant trước, bạn không viết được một rule "xóa mọi file trung gian sau 7 ngày".
- **Đầu vào tách khỏi đầu ra** để không tạo vòng lặp sự kiện.
- **ID do server sinh**, không dùng tên file của người dùng. Tên gốc lưu trong database. Tránh trùng, tránh ký tự lạ, tránh lộ thông tin cá nhân trong log.
- **Có phiên bản pipeline** trong đường dẫn kết quả, để chạy model mới mà không ghi đè kết quả cũ.
- `work/` có thể tạo lại nên không cần versioning hay replication. Nếu bật versioning cho đầu vào thì nên tách bucket, vì versioning áp dụng cho cả bucket.

### 4.2 S3 không phải database

| Muốn | Đừng | Nên |
|---|---|---|
| Liệt kê job của một người dùng | `ListObjects` rồi lọc | DynamoDB hoặc SQL giữ trạng thái và key |
| Biết job xong chưa | Hỏi S3 liên tục xem có `result.json` | Trạng thái trong DynamoDB |
| Đếm trang, kích thước, loại file | Đọc từng object | Ghi metadata vào database lúc xử lý |

`ListObjectsV2` trả tối đa **1.000** key mỗi trang. Quên phân trang là lỗi âm thầm: chạy đúng ở dev, thiếu dữ liệu ở production. Dùng paginator, hoặc ít nhất kiểm tra `IsTruncated`.

**Thứ tự ghi** quan trọng khi có hai nơi lưu: ghi kết quả lên S3 **trước**, rồi mới đổi trạng thái thành DONE. Làm ngược lại thì client có lúc thấy DONE mà file chưa có. Strong consistency đảm bảo ghi xong là đọc được ngay.

### 4.3 Chọn storage class: tính trước khi chuyển

Ví dụ 1 TB tài liệu gốc, trung bình 2 MB, tức 500.000 file. Giá Tokyo tháng 12/2026:

| | Standard | Glacier Instant Retrieval |
|---|---|---|
| Lưu mỗi tháng | 1.000 × $0,025 = **$25** | 1.000 × $0,005 = **$5** |
| Chuyển vào, một lần | — | 500 × $0,02 = **$10** |
| Đọc lại toàn bộ, mỗi lần | khoảng $0,2 | 1.000 × $0,03 + $5 = **$35** |

- Tiết kiệm $20 mỗi tháng, hoàn vốn phí chuyển sau nửa tháng.
- **Một lần chạy lại toàn bộ** vì đổi model hay sửa prompt tốn $35, gần bằng hai tháng tiết kiệm.
- Xóa file sau 30 ngày kể từ khi chuyển vẫn trả đủ 90 ngày.

Kết luận: chuyển lớp khi file đã "nguội" thật, tức pipeline đã ổn định và người dùng ít mở lại. Còn đang thử model mỗi tuần thì để ở Standard.

Kết quả JSON nhỏ hơn 128 KB thì để ở Standard. Các lớp IA và Glacier Instant tính tối thiểu 128 KB mỗi object.

| Dữ liệu | Lớp hợp lý |
|---|---|
| File gốc mới, đang xử lý | Standard |
| File gốc cũ, thỉnh thoảng xem lại | Glacier Instant Retrieval |
| File trung gian, thumbnail | Standard với lifecycle xóa sớm; One Zone-IA nếu giữ trên 30 ngày **và** file lớn hơn 128 KB |
| Dữ liệu huấn luyện dùng lại thất thường | Intelligent-Tiering |
| Log phải giữ nhiều năm để kiểm toán | Deep Archive |

### 4.4 Versioning cho prompt, model và cấu hình

Versioning rất hợp với những file **ít, nhỏ và quan trọng**: prompt, schema trích xuất, cấu hình routing model, artifact LoRA.

- Sửa prompt làm giảm chất lượng → khôi phục version trước.
- Ghi `prompt_version_id` vào kết quả của từng job. Khi có lỗi, biết chính xác prompt nào đã chạy.

Đừng bật versioning cho bucket file trung gian. Mỗi lần retry ghi đè là thêm một version vẫn tính tiền.

**Cẩn thận với dữ liệu cá nhân:** trên bucket có versioning, xóa thường **chưa xóa** dữ liệu. Yêu cầu xóa của người dùng phải xóa mọi version, hoặc có lifecycle dọn version cũ trong thời hạn đã cam kết.

### 4.5 Kho vector: OpenSearch hay S3 Vectors

**Ngoài slide.** S3 nay có loại bucket riêng cho vector.

| | S3 Vectors | OpenSearch k-NN |
|---|---|---|
| Hạ tầng | Không có server | Node chạy liên tục, tốn RAM ([chương 6](../06-ec2-instance-storage/report.md#47-opensearch-vector-search-thiếu-ram-hay-thiếu-iops)) |
| Độ trễ | Dưới một giây; khoảng 100 ms khi truy vấn thường xuyên | Thấp hơn, ổn định hơn |
| Ghi | Tối đa 2.500 vector/giây mỗi index | Theo kích thước cluster |
| Tìm kiếm | Vector, full-text, hybrid, lọc metadata | Thêm aggregation, facet, xếp hạng tùy biến |
| Hợp với | RAG nội bộ, nhiều index ít truy vấn, bộ nhớ dài hạn của agent | Tìm kiếm cho người dùng cuối, QPS cao |

Đề SAA-C03 khó hỏi S3 Vectors. Nhưng nó đáng cân nhắc khi cluster OpenSearch phần lớn thời gian ngồi không.

### 4.6 DR cho dữ liệu AI

Phân loại theo **có tạo lại được không**:

| Dữ liệu | Tạo lại được? | Bảo vệ |
|---|---|---|
| File gốc của khách hàng | Không | Versioning, cân nhắc CRR |
| Kết quả đã được người sửa tay | Không | Versioning và backup |
| Kết quả trích xuất tự động | Được, tốn tiền LLM | So sánh giá chạy lại với giá sao chép |
| Embedding, index | Được | Script tạo lại, đo sẵn thời gian |

Khách hàng yêu cầu dữ liệu ở trong nước thì CRR sang Region khác có thể **vi phạm hợp đồng**. Chọn Region đích trước khi bật.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| File lớn hơn 5 GB | Multipart upload |
| Khôi phục khi xóa nhầm | Versioning |
| Sao chép sang Region khác | CRR, versioning ở cả hai bucket |
| Object có sẵn chưa được sao chép | S3 Batch Replication |
| Sao chép trong 15 phút | Replication Time Control |
| Mẫu truy cập không đoán được | Intelligent-Tiering |
| Ít đọc nhưng phải có ngay | Standard-IA, hoặc Glacier Instant Retrieval |
| Tạo lại được, rẻ | One Zone-IA |
| Chờ được 12 giờ, rẻ nhất | Glacier Deep Archive |
| Website tĩnh cần HTTPS | CloudFront trước S3 |
| 403 trên website S3 | Bucket policy và Block Public Access |
| Account khác cần đọc bucket | Bucket policy cùng IAM policy bên gọi |
| Độ trễ mili giây một chữ số cho ML | S3 Express One Zone |

## 6. Câu hỏi luyện tập

**Câu 1.** Upload file 20 GB lên S3 bằng một lệnh PUT bị lỗi. Vì sao?

- A. S3 chỉ lưu object tới 5 GB, phải tách thành nhiều object
- B. Bucket chưa bật versioning
- C. Một lần PUT tối đa 5 GB, cần multipart upload
- D. Cần S3 Express One Zone

<details><summary>Đáp án</summary>

**C.** Object lưu được lớn hơn nhiều, nhưng phải tải theo từng phần.

</details>

**Câu 2.** Dữ liệu có mẫu truy cập thay đổi liên tục, không đoán được. Muốn giảm chi phí mà không bị phí lấy dữ liệu.

- A. S3 Intelligent-Tiering
- B. S3 Standard-IA
- C. S3 One Zone-IA
- D. Glacier Flexible Retrieval

<details><summary>Đáp án</summary>

**A.** Tự chuyển tầng và không tính phí lấy dữ liệu. Các lớp còn lại đều có phí đó.

</details>

**Câu 3.** Ảnh xem trước khoảng 500 KB có thể tạo lại từ ảnh gốc, giữ 6 tháng, ít được xem, cần đọc ngay. Rẻ nhất?

- A. S3 Standard
- B. S3 Standard-IA
- C. Glacier Flexible Retrieval
- D. S3 One Zone-IA

<details><summary>Đáp án</summary>

**D.** Mất AZ thì tạo lại, nên không cần trả tiền cho nhiều AZ. C không đọc ngay được.

</details>

**Câu 4.** Hồ sơ y tế mở lại khoảng một lần mỗi quý, khi mở phải có trong mili giây, lưu 7 năm.

- A. Glacier Deep Archive
- B. Glacier Instant Retrieval
- C. S3 Standard
- D. Glacier Flexible Retrieval với Expedited

<details><summary>Đáp án</summary>

**B.** Lấy tức thì, giá gần mức lưu trữ. Expedited vẫn mất 1–5 phút.

</details>

**Câu 5.** Bật replication từ bucket A sang bucket B. File có từ trước không thấy ở B. Làm gì?

- A. Chạy S3 Batch Replication
- B. Tắt rồi bật lại versioning
- C. Chờ 24 giờ
- D. Đổi A sang Standard-IA

<details><summary>Đáp án</summary>

**A.** Replication chỉ áp dụng cho object mới kể từ khi bật.

</details>

**Câu 6.** Bucket bật versioning. Một người xóa `report.pdf` bằng lệnh xóa thông thường. Khôi phục thế nào?

- A. Không khôi phục được
- B. Khôi phục từ Glacier
- C. Xóa delete marker
- D. Bật lại versioning

<details><summary>Đáp án</summary>

**C.** Xóa không kèm version ID chỉ thêm delete marker. Bản cũ vẫn còn.

</details>

**Câu 7.** Bucket A sao chép sang B, B sao chép sang C. Object mới ghi vào A có tới C không?

- A. Có, sau 15 phút
- B. Không, replication không nối chuỗi
- C. Có, nếu cùng Region
- D. Chỉ khi bật delete marker replication

<details><summary>Đáp án</summary>

**B.** Muốn tới C thì cấu hình A sao chép tới cả B và C.

</details>

**Câu 8.** IAM role có `s3:GetObject` trên `arn:aws:s3:::data`. Ứng dụng vẫn bị từ chối khi đọc `data/a.csv`. Sửa thế nào?

- A. Bật ACL
- B. Tắt Block Public Access của bucket `data`
- C. Thêm `s3:ListAllMyBuckets`
- D. Đổi resource thành `arn:aws:s3:::data/*`

<details><summary>Đáp án</summary>

**D.** `GetObject` tác động lên object, nên ARN phải có `/*`. ARN không có `/*` chỉ là bucket.

</details>

**Câu 9.** Website tĩnh trên S3 cần HTTPS với tên miền riêng, và bucket không được công khai.

- A. Bật HTTPS trên endpoint website của S3
- B. Đặt NLB trước S3
- C. Gắn Elastic IP vào bucket
- D. CloudFront trước S3, chỉ cho CloudFront đọc bucket

<details><summary>Đáp án</summary>

**D.** Endpoint website của S3 chỉ hỗ trợ HTTP.

</details>

**Câu 10.** Role ở account X đã có quyền `s3:GetObject` lên bucket của account Y nhưng vẫn bị từ chối. Thiếu gì?

- A. Bucket policy ở account Y cho phép role đó
- B. VPC peering
- C. Versioning
- D. IAM user ở account Y có cùng tên với role đó

<details><summary>Đáp án</summary>

**A.** Truy cập khác account cần cả hai bên cho phép. Nếu object mã hóa bằng KMS thì còn cần quyền trên key.

</details>

### Tình huống AI

**Câu 11.** Worker ghi `result.json` lên S3 rồi mới cập nhật DynamoDB thành DONE. Có người đề nghị thêm `sleep(5)` ở giữa để S3 kịp đồng bộ.

- A. Đồng ý, S3 là eventual consistency
- B. Đồng ý, nhưng cần khoảng 60 giây để S3 chép qua đủ ba AZ
- C. Không cần, S3 đọc thấy ngay sau khi ghi thành công
- D. Không cần, vì DynamoDB sẽ chờ S3

<details><summary>Đáp án</summary>

**C.** S3 có strong read-after-write consistency. Thứ tự ghi S3 trước, DONE sau là đúng.

</details>

**Câu 12.** Trang quản trị liệt kê kết quả bằng `ListObjectsV2`. Khi vượt vài nghìn job, nhiều job không hiện. Vì sao?

- A. S3 chỉ cho phép 1.000 object trong mỗi prefix của bucket
- B. Mỗi lần gọi trả tối đa 1.000 key, code chưa phân trang
- C. Object mới cần 24 giờ mới list được
- D. Thiếu versioning

<details><summary>Đáp án</summary>

**B.** Dùng paginator để sửa ngay. Về lâu dài nên truy vấn trạng thái từ database.

</details>

**Câu 13.** File gốc được chuyển sang Glacier Instant Retrieval sau 30 ngày. Đội AI chạy lại toàn bộ kho tài liệu mỗi tháng để đánh giá model mới. Hóa đơn tăng. Vì sao?

- A. Phí lấy dữ liệu theo GB lớn hơn khoản tiết kiệm lưu trữ
- B. Glacier Instant Retrieval chỉ có một AZ
- C. Phải restore từng file trong 12 giờ trước khi đọc được nội dung
- D. S3 tự nhân bản file khi đọc

<details><summary>Đáp án</summary>

**A.** Đọc mỗi tháng thì không còn là dữ liệu nguội. Giữ ở Standard, hoặc đánh giá trên một tập mẫu nhỏ để riêng.

</details>

### Luyện thêm

**Câu 14.** Bucket policy cho phép đọc công khai, nhưng trình duyệt vẫn nhận 403. IAM và policy đều đúng cú pháp. Kiểm tra gì tiếp?

- A. Versioning
- B. Block Public Access của bucket và của account
- C. Replication
- D. Storage class của object có cho đọc công khai không

<details><summary>Đáp án</summary>

**B.** Block Public Access thắng mọi bucket policy công khai, và có thể đặt ở mức account.

</details>

**Câu 15.** Chuyển file sang Standard-IA rồi xóa sau 10 ngày. Hóa đơn tính bao nhiêu ngày lưu trữ?

- A. 10
- B. 15
- C. 0, vì đã xóa
- D. 30

<details><summary>Đáp án</summary>

**D.** Standard-IA có thời gian lưu tối thiểu 30 ngày. Dữ liệu sống ngắn thì để ở Standard.

</details>

**Câu 16.** Điều kiện để cấu hình CRR? (Chọn hai)

- A. Versioning bật ở cả hai bucket
- B. Hai bucket cùng Region
- C. IAM role cho phép S3 sao chép
- D. Bật Transfer Acceleration
- E. Hai bucket cùng tên

<details><summary>Đáp án</summary>

**A và C.** CRR là khác Region. Bucket đích có thể thuộc account khác.

</details>

**Câu 17.** Log kiểm toán giữ 7 năm, một năm mở khoảng một lần, chờ được 12 giờ. Rẻ nhất?

- A. Glacier Instant Retrieval
- B. Glacier Deep Archive
- C. Standard-IA
- D. One Zone-IA

<details><summary>Đáp án</summary>

**B.** Rẻ nhất khi chờ được 12 giờ trở lên. Các lớp còn lại trả tiền cho khả năng đọc ngay mà đề không cần.

</details>

**Câu 18.** CRR đang chạy với cấu hình mặc định. Người dùng xóa object ở nguồn (không kèm version ID). Ở bucket đích thì sao?

- A. Object bị xóa vĩnh viễn
- B. Có delete marker
- C. Object vẫn đọc được bình thường
- D. Replication dừng lại

<details><summary>Đáp án</summary>

**C.** Delete marker không được sao chép trừ khi bật tùy chọn. Xóa kèm version ID thì không bao giờ được sao chép.

</details>

**Câu 19.** Tạm dừng versioning trên bucket có 3 version của mỗi file. Điều gì đúng?

- A. Các version cũ bị xóa
- B. Bucket trở về trạng thái chưa từng bật
- C. Không ghi được file mới
- D. Version cũ vẫn còn và vẫn tính tiền

<details><summary>Đáp án</summary>

**D.** Muốn giảm chi phí thì phải xóa version cũ, thường bằng lifecycle.

</details>

**Câu 20.** Ứng dụng ghi thêm một dòng vào file log dùng chung mỗi giây từ nhiều máy Linux ở nhiều AZ. Đội định dùng S3 general purpose bucket. Lựa chọn hợp hơn?

- A. EFS
- B. S3 với versioning
- C. S3 One Zone-IA
- D. Glacier Flexible Retrieval

<details><summary>Đáp án</summary>

**A.** Object trong bucket thông thường phải ghi lại toàn bộ khi thay đổi. EFS cho nhiều máy cùng mở và ghi file.

</details>

**Câu 21.** EC2 cần đọc một bucket riêng tư trong cùng account. Cách đúng?

- A. Tắt Block Public Access
- B. Gắn IAM role có `s3:GetObject` cho EC2
- C. Mở cổng 443 vào bucket
- D. Cho phép IP công khai của EC2 trong ACL

<details><summary>Đáp án</summary>

**B.** Role cấp credential tạm thời. Bucket không cần công khai.

</details>

**Câu 22.** Huấn luyện model đọc hàng triệu file nhỏ, cần độ trễ một chữ số mili giây. Dữ liệu gốc đã có bản sao ở bucket khác.

- A. Glacier Instant Retrieval
- B. S3 Standard-IA
- C. CRR sang Region gần hơn, dùng lớp Standard-IA
- D. S3 Express One Zone, cùng AZ với máy huấn luyện

<details><summary>Đáp án</summary>

**D.** Chỉ một AZ, nhưng đã có bản gốc ở nơi khác nên chấp nhận được.

</details>

**Câu 23.** Pipeline ghi hàng tỷ file JSON 5 KB, ít khi đọc lại. Kỹ sư muốn chuyển tất cả sang Glacier Instant Retrieval. Đánh giá?

- A. Nên: giá lưu trữ mỗi GB rẻ hơn khoảng 5 lần, mà file ít khi được đọc lại
- B. Nên, vì không mất phí chuyển
- C. Không nên: tính tối thiểu 128 KB mỗi object và mất phí chuyển theo số object
- D. Không được, vì JSON không hỗ trợ

<details><summary>Đáp án</summary>

**C.** File 5 KB bị tính như 128 KB, gấp hơn 25 lần. Hãy gộp nhiều bản ghi vào một file lớn, ví dụ Parquet.

</details>

**Câu 24.** Prompt sản xuất lưu trên S3. Bản sửa hôm qua làm giảm chất lượng. Cần quay lại nhanh, và biết job nào đã chạy bằng bản lỗi.

- A. Bật versioning, ghi version ID của prompt vào kết quả từng job
- B. Bật CRR
- C. Chuyển prompt sang Glacier
- D. Đặt tên file có ngày, sửa đè lên đúng file đó mỗi khi đổi prompt

<details><summary>Đáp án</summary>

**A.** Version ID chỉ đúng một nội dung. CRR sao chép luôn cả bản lỗi.

</details>

**Câu 25.** SaaS có 3.000 khách hàng, mỗi khách một index RAG nhỏ, phần lớn chỉ vài truy vấn mỗi ngày, trễ dưới một giây là được. Muốn không vận hành server.

- A. Mỗi khách một cluster OpenSearch
- B. Một EC2 lớn chạy vector database
- C. S3 Vectors, mỗi khách một index
- D. Quét toàn bộ file trên S3 cho mỗi truy vấn

<details><summary>Đáp án</summary>

**C.** Một vector bucket chứa tới 10.000 index, trả theo lượng dùng. Khách nào có tải cao thì chuyển riêng sang OpenSearch.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Vì sao S3 không có thư mục thật, và điều đó ảnh hưởng thế nào tới thiết kế key
- [ ] Quy tắc quyền cùng account và khác account
- [ ] Khác nhau giữa delete marker và xóa theo version ID
- [ ] Năm điểm hay thi của replication
- [ ] Chọn storage class từ ba câu: đọc nhanh cỡ nào, đọc bao nhiêu lần, mất một AZ có sao không
- [ ] Tính xem chuyển sang Glacier Instant Retrieval có lợi không khi phải chạy lại pipeline
- [ ] Vì sao xóa file trên bucket có versioning chưa đủ cho yêu cầu xóa dữ liệu cá nhân

## Lab

`labs/s3/` có website mẫu và ảnh. Nên làm theo thứ tự: tạo bucket → upload → bật website → sửa lỗi 403 → bật versioning → ghi đè `index.html` → xóa rồi khôi phục. Phần CORS dùng ở [chương 13](../13-s3-security/report.md).

## Nguồn

- [Tổng quan và tính nhất quán của S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html), [upload object](https://docs.aws.amazon.com/AmazonS3/latest/userguide/upload-objects.html), [quy tắc đặt tên bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html)
- [Storage class](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html), [bảng giá](https://aws.amazon.com/s3/pricing/)
- [Replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html), [cái gì được sao chép](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html), [Replication Time Control](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-time-control.html)
- [Xóa object có version](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html), [Object Ownership và ACL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html)
- [S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html), [dùng cùng OpenSearch](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-opensearch.html)

Trước: [10 · Classic Solutions Architecture](../10-classic-solutions-architecture/README.md) · Tiếp theo: [12 · S3 Advanced](../12-s3-advanced/report.md)
