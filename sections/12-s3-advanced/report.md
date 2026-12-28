# 12 · S3 Advanced · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu và bảng giá AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Chương này trả lời bốn câu hỏi vận hành:

| Câu hỏi | Công cụ |
|---|---|
| Làm sao tự chuyển lớp và tự xóa? | Lifecycle rule, Storage Class Analysis |
| Làm sao chạy code khi có file mới? | Event Notifications, EventBridge |
| Làm sao tải lên, tải xuống nhanh? | Multipart, Transfer Acceleration, byte-range |
| Làm sao xử lý hàng triệu object, và biết tiền đi đâu? | Batch Operations, Storage Lens |

## 2. Kiến thức cần hiểu

### 2.1 Lifecycle rule (tr. 2–5)

Hai loại hành động:

- **Transition**: chuyển sang lớp rẻ hơn sau N ngày.
- **Expiration**: xóa object, xóa version cũ, hủy multipart upload bỏ dở.

Lọc theo **prefix**, **tag**, hoặc kích thước. Chỉ chuyển theo một chiều, từ nóng xuống nguội:

```mermaid
flowchart LR
  std["Standard"] --> ia["Standard-IA"] --> it["Intelligent-<br/>Tiering"] --> oz["One Zone-IA"]
  it --> gi["Glacier<br/>Instant"]
  oz --> gf["Glacier<br/>Flexible"]
  gi --> gf --> da["Deep<br/>Archive"]
```

Được bỏ qua bậc, không đi ngược lại. Ngoại lệ (ngoài slide): One Zone-IA **không** chuyển thẳng sang Glacier Instant, chỉ sang Glacier Flexible hoặc Deep Archive. Muốn đưa object từ Glacier Flexible về Standard thì restore rồi **copy**.

**Ngoài slide:**

- Object **nhỏ hơn 128 KB mặc định không được chuyển lớp**, vì phí chuyển thường lớn hơn phần tiết kiệm.
- Thời hạn lưu tối thiểu cộng dồn trong một rule: vào Glacier Instant ở ngày 4 thì sớm nhất ngày **94** mới xuống Deep Archive.
- Lifecycle chạy bất đồng bộ. Object hết hạn có thể còn thấy thêm một thời gian.

Hai tình huống của slide, đáng thuộc:

| Yêu cầu | Thiết kế |
|---|---|
| Ảnh gốc đọc ngay trong 60 ngày, sau đó chờ được 6 giờ; thumbnail tạo lại được, giữ 60 ngày | Ảnh gốc: Standard → Glacier Flexible sau 60 ngày. Thumbnail: One Zone-IA, xóa sau 60 ngày |
| Khôi phục file đã xóa ngay trong 30 ngày; đến 365 ngày thì trong 48 giờ | Bật **versioning**; version cũ → Standard-IA → Deep Archive |

### 2.2 Storage Class Analysis (tr. 6)

- Gợi ý thời điểm chuyển **từ Standard sang Standard-IA**.
- Không áp dụng cho One Zone-IA và Glacier.
- Cập nhật hằng ngày, cần 24–48 giờ mới có dữ liệu đầu tiên.

### 2.3 Requester Pays (tr. 7)

- Người tải trả phí request và phí truyền dữ liệu. Chủ bucket vẫn trả phí lưu.
- Người tải **phải đăng nhập AWS**, không ẩn danh.
- Từ khóa: "chia sẻ bộ dữ liệu lớn cho nhiều account mà không chịu phí tải".

### 2.4 Event Notifications (tr. 8–10)

```mermaid
flowchart LR
  s3["S3"] -->|"lọc prefix, suffix"| d["SQS, SNS, Lambda"]
  s3 -->|"mọi sự kiện"| eb["EventBridge"]
  eb -->|"lọc theo kích thước,<br/>metadata, wildcard"| t["Hơn 18 dịch vụ:<br/>Step Functions, Kinesis..."]
  eb --> ar["Archive và replay"]
```

Các loại sự kiện thường dùng: `s3:ObjectCreated`, `s3:ObjectRemoved`, `s3:ObjectRestore`, `s3:Replication` (tr. 8).

- S3 gửi được nhờ **resource policy** trên SQS, SNS hoặc Lambda. Không dùng IAM role của S3.
- Thường đến trong vài giây, có lúc hơn một phút.
- **Ngoài slide:** giao ít nhất một lần. SQS **FIFO** không nhận trực tiếp được, phải qua EventBridge.

Chi tiết về queue phía sau ở [chương 16](../16-integration-and-messaging/report.md#41-pipeline-tài-liệu-chuẩn).

### 2.5 Hiệu năng (tr. 11–13)

- Độ trễ khoảng 100–200 ms cho byte đầu tiên.
- Ít nhất **3.500** ghi và **5.500** đọc mỗi giây, **trên mỗi prefix**. Số prefix không giới hạn.
- Ví dụ của slide: đọc đều trên 4 prefix được 22.000 request mỗi giây.

| Kỹ thuật | Giúp gì | Khi nào |
|---|---|---|
| **Multipart upload** | Tải song song, chỉ gửi lại phần lỗi | Nên dùng từ 100 MB, **bắt buộc** trên 5 GB |
| **Transfer Acceleration** | Vào mạng AWS qua edge location gần nhất | Người dùng ở **xa** Region |
| **Byte-range fetch** | Tải song song, hoặc chỉ lấy một phần | File lớn, hoặc chỉ cần phần đầu |

**Ngoài slide:** S3 mở rộng dần chứ không tức thì. Tăng tải đột ngột lên một prefix mới có thể gặp **503 Slow Down**. SDK tự thử lại; nếu vẫn lỗi thì giảm song song và tăng tải từ từ.

### 2.6 Batch Operations (tr. 14)

Chạy một thao tác trên rất nhiều object có sẵn: copy, đổi tag, đổi mã hóa, restore từ Glacier, **gọi Lambda cho từng object**.

```mermaid
flowchart LR
  inv["S3 Inventory<br/>danh sách object"] --> ath["Athena<br/>lọc"]
  ath --> bo["S3 Batch<br/>Operations"]
  bo --> act["Copy, tag, mã hóa,<br/>restore, gọi Lambda"]
  bo --> rep["Báo cáo<br/>thành công, lỗi"]
```

S3 lo việc thử lại, theo dõi tiến độ và báo cáo. Tốt hơn tự viết vòng lặp.

### 2.7 Storage Lens (tr. 15–20)

- Nhìn toàn cảnh lưu trữ trên cả **Organization**: account, Region, bucket, prefix.
- Tìm bucket tăng nhanh, version cũ tốn chỗ, multipart bỏ dở, bucket chưa bật mã hóa.
- Có sẵn một dashboard mặc định cho mọi Region và account; tắt được nhưng không xóa được. Xuất số liệu hằng ngày ra CSV hoặc Parquet.
- Miễn phí: giữ 14 ngày. Slide ghi khoảng 28 chỉ số, AWS hiện ghi 62. Trả phí: chi tiết theo prefix, gợi ý, đẩy sang CloudWatch, giữ 15 tháng.

| Công cụ | Trả lời câu hỏi |
|---|---|
| Storage Lens | Cả tổ chức đang dùng S3 thế nào? |
| Storage Class Analysis | Bucket này nên chuyển sang IA sau bao nhiêu ngày? |
| S3 Inventory | Danh sách từng object và thuộc tính? |

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| 5.500 GET/giây mỗi prefix | Tài liệu hiện ghi **11.000** GET/HEAD | Đề vẫn dùng 3.500 và **5.500** |
| Chuyển sang IA sau 60 ngày | Đề cũ nhắc mốc tối thiểu **30 ngày** ở Standard trước khi sang IA. Trang tài liệu hiện tại không còn nêu mốc này | Gặp đáp án "sang IA sau 7 ngày", kiểm tra xem có đáp án từ 30 ngày trở lên |
| Lifecycle chuyển mọi object | Mặc định bỏ qua object dưới 128 KB | Object rất nhỏ: chuyển lớp không có lợi |
| Storage Lens miễn phí khoảng 28 chỉ số | 62 chỉ số | Nhớ khác biệt: 14 ngày miễn phí, 15 tháng trả phí |
| Bốn đích sự kiện | EventBridge mở ra nhiều đích hơn | "Lọc theo kích thước", "phát lại sự kiện" → EventBridge |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Lifecycle cho pipeline tài liệu

Dùng cách chia prefix ở [chương 11](../11-amazon-s3/report.md#41-thiết-kế-key-cho-pipeline-tài-liệu):

```yaml
LifecycleConfiguration:
  Rules:
    - Id: ArchiveInputs
      Status: Enabled
      Prefix: input/
      Transitions:
        - StorageClass: GLACIER_IR
          TransitionInDays: 60
      ExpirationInDays: 730
    - Id: DeleteWorkFiles
      Status: Enabled
      Prefix: work/
      ExpirationInDays: 7
    - Id: AbortIncompleteUploads
      Status: Enabled
      AbortIncompleteMultipartUpload:
        DaysAfterInitiation: 3
```

Bốn điểm dễ sai:

1. **Hủy multipart phải áp dụng cho cả bucket.** Đặt theo một prefix thì prefix khác vẫn tích rác. Phần bỏ dở không hiện khi list object nhưng vẫn tính tiền.
2. **Mỗi prefix mới phải có quy tắc riêng.** Thêm pipeline thứ hai mà quên lifecycle là lỗi rất phổ biến. Đưa câu "dữ liệu này sống bao lâu?" vào checklist review.
3. **Có versioning** thì `ExpirationInDays` chỉ thêm delete marker. Cần thêm `NoncurrentVersionExpiration`.
4. **Thời hạn xóa là quyết định pháp lý**, không chỉ là chi phí. Ảnh giấy tờ tùy thân và kết quả thô của LLM nên có hạn ngắn, được khách hàng đồng ý.

Lifecycle theo ngày, không phải tức thì. Cần xóa ngay khi xong job thì worker tự xóa, lifecycle chỉ là lưới an toàn.

### 4.2 Tải file nhanh và đỡ tốn RAM

| Tình huống | Cách làm |
|---|---|
| Client tải PDF vài MB | Một PUT bằng pre-signed URL |
| File vài trăm MB qua mạng yếu | Multipart với pre-signed URL cho từng phần |
| Worker tải file lớn | `download_file` của SDK: ghi thẳng ra đĩa, tự chia phần song song |
| Kiểm tra loại file trước khi tải hết | Byte-range lấy vài byte đầu |

```python
def looks_like_pdf(s3, bucket: str, key: str) -> bool:
    # Chỉ tải 5 byte đầu, từ chối sớm file giả đuôi .pdf.
    response = s3.get_object(Bucket=bucket, Key=key, Range="bytes=0-4")
    return response["Body"].read() == b"%PDF-"
```

Với worker chạy nhiều job song song, `response["Body"].read()` cho file lớn là nguyên nhân hết RAM quen thuộc. Kiểm tra `ContentLength` trước, đặt giới hạn, và ghi ra đĩa thay vì giữ trong bộ nhớ.

Byte-range cũng là cách Athena và Spark đọc Parquet: đọc phần cuối file để biết cột nằm ở đâu, rồi chỉ lấy cột cần.

### 4.3 Khi nào gặp 503 Slow Down

Pipeline tài liệu bình thường không chạm 3.500 ghi mỗi giây. Dễ gặp khi:

- Tách 100.000 PDF thành ảnh từng trang, tất cả ghi vào một prefix.
- Hàng nghìn Lambda khởi động cùng lúc và cùng đọc một prefix.

Cách xử lý: tăng song song từ từ, để SDK thử lại với backoff, và trải key ra nhiều prefix. Prefix có `tenant_id` hoặc `job_id` đã tự trải tải. Prefix theo ngày (`2026/12/28/`) thì dồn toàn bộ tải của hôm nay vào một chỗ.

### 4.4 Chạy lại toàn bộ kho tài liệu

Đổi model embedding hoặc sửa prompt, cần xử lý lại 500.000 file.

| Cách | Hợp khi |
|---|---|
| Batch Operations gọi Lambda | Mỗi file xử lý nhanh, không vướng quota ngoài |
| Inventory → danh sách → **gửi vào SQS có giới hạn tốc độ** | Mỗi file gọi LLM, bị quota chặn |
| Glue, EMR | Biến đổi dữ liệu nặng, không gọi LLM |

Với LLM, cách thứ hai thường đúng: dùng lại worker sẵn có, có DLQ, dừng và chạy tiếp được. Nhớ tách khỏi luồng thời gian thực ([chương 16](../16-integration-and-messaging/report.md#49-backfill-làm-nghẽn-việc-thời-gian-thực)).

```mermaid
flowchart LR
  inv["S3 Inventory"] --> list["Danh sách<br/>500.000 file"]
  list -->|"gửi có giới hạn<br/>tốc độ"| qb["SQS backfill"]
  live["Upload mới"] --> ql["SQS thời gian thực"]
  qb --> wb["Worker backfill<br/>trần quota thấp"]
  ql --> wl["Worker chính"]
  wb --> llm["LLM / Embedding<br/>quota chung"]
  wl --> llm
  llm --> v2["output/.../v4/<br/>phiên bản mới"]
```

Trước khi bấm chạy, tính bốn khoản: tiền LLM, phí lấy dữ liệu nếu file đã ở lớp Glacier hoặc IA, thời gian theo quota, và thử trên 100 file trước. Ghi kết quả vào **phiên bản mới** của đường dẫn, kiểm tra xong mới chuyển sang dùng.

### 4.5 Sự kiện đến trùng hoặc sai thứ tự

Sự kiện S3 có trường **`sequencer`**. Với cùng một key, so sánh hai chuỗi này để biết sự kiện nào mới hơn.

```python
def is_newer(current: str | None, incoming: str) -> bool:
    # Hai chuỗi hex có thể khác độ dài: thêm số 0 vào bên trái chuỗi ngắn hơn.
    if current is None:
        return True
    width = max(len(current), len(incoming))
    return incoming.rjust(width, "0") > current.rjust(width, "0")
```

Lưu `sequencer` gần nhất của mỗi key trong DynamoDB, ghi có điều kiện. Chỉ cần khi **cùng key bị ghi nhiều lần**. Nếu mỗi job có key riêng và chỉ ghi một lần thì thiết kế đó đã tránh được vấn đề.

### 4.6 Tìm chỗ tốn tiền

Khi hóa đơn S3 tăng, xem theo thứ tự:

1. **Storage Lens**: version cũ và multipart bỏ dở chiếm bao nhiêu?
2. Prefix nào tăng nhanh nhất? Thường là file trung gian không có hạn xóa.
3. Số request: có vòng lặp `HeadObject` hoặc `ListObjects` để chờ kết quả không?
4. Phí lấy dữ liệu: có job nào đọc lại file ở lớp Glacier hoặc IA không?
5. **Dữ liệu S3 có đi qua NAT Gateway không?** Task trong private subnet nên dùng **S3 Gateway Endpoint**, không mất phí thêm. Khoản này nằm ở hóa đơn VPC nên dễ bị bỏ sót.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Tự động chuyển lớp, tự xóa sau N ngày | Lifecycle rule |
| Khi nào nên chuyển sang IA | Storage Class Analysis |
| Khôi phục object đã xóa trong N ngày | Versioning + lifecycle cho noncurrent version |
| Người tải trả phí | Requester Pays |
| Chạy code khi có file mới | Event Notifications |
| Lọc nâng cao, nhiều đích, phát lại | EventBridge |
| Upload nhanh từ châu lục khác | Transfer Acceleration |
| Upload file lớn, mạng chập chờn | Multipart upload |
| Chỉ cần phần đầu file | Byte-range fetch |
| Mã hóa hoặc gắn tag hàng triệu object có sẵn | S3 Batch Operations |
| Tổng quan S3 trên nhiều account | Storage Lens |
| Phí lưu trữ tăng mà không thấy object | Multipart bỏ dở, hoặc version cũ |

## 6. Câu hỏi luyện tập

**Câu 1.** Log cần đọc ngay trong 30 ngày, hiếm khi đọc đến ngày 90, giữ đến 1 năm và chờ được 12 giờ, sau đó xóa. Rẻ nhất?

- A. Standard suốt 1 năm, kèm lifecycle tự xóa khi đủ 365 ngày
- B. Lifecycle: Standard → Standard-IA (30) → Deep Archive (90) → xóa (365)
- C. One Zone-IA ngay từ đầu
- D. Intelligent-Tiering rồi xóa bằng tay

<details><summary>Đáp án</summary>

**B.** Khớp từng giai đoạn. Deep Archive giữ 275 ngày, vượt mức tối thiểu 180.

</details>

**Câu 2.** Người dùng ở châu Âu upload video 2 GB lên bucket ở Sydney rất chậm. Bucket phải ở Sydney.

- A. Tạo thêm prefix
- B. Requester Pays
- C. Đổi sang One Zone-IA để giảm số AZ phải ghi
- D. Transfer Acceleration kết hợp multipart upload

<details><summary>Đáp án</summary>

**D.** Dữ liệu vào edge location gần người dùng rồi đi theo mạng AWS.

</details>

**Câu 3.** Ứng dụng chỉ cần 200 byte đầu của file 5 GB để đọc header.

- A. Byte-range fetch
- B. Transfer Acceleration
- C. Multipart upload
- D. S3 Batch Operations

<details><summary>Đáp án</summary>

**A.** Yêu cầu đúng dải byte cần, không tải cả file.

</details>

**Câu 4.** 20 triệu object có sẵn cần gắn tag mới. Cần theo dõi tiến độ và báo cáo lỗi, ít code nhất.

- A. S3 Batch Operations với danh sách từ S3 Inventory
- B. Lifecycle rule
- C. Script chạy trên EC2, liệt kê bucket rồi gắn tag từng object
- D. Event Notifications gọi Lambda

<details><summary>Đáp án</summary>

**A.** D chỉ áp dụng cho sự kiện mới, không cho object có sẵn.

</details>

**Câu 5.** Hóa đơn S3 cao hơn nhiều so với tổng dung lượng thấy khi list bucket. Ứng dụng thường xuyên upload file lớn và hay bị ngắt. Không bật versioning.

- A. Object bị sao chép sang Region khác
- B. S3 tính phí theo số prefix, upload lớn tạo nhiều prefix; phải gộp lại
- C. Các phần multipart bỏ dở vẫn tính tiền; thêm lifecycle để hủy
- D. Block Public Access tính phí

<details><summary>Đáp án</summary>

**C.** Phần đã tải không hiện khi list object nhưng vẫn lưu.

</details>

**Câu 6.** Mỗi file mới lớn hơn 100 MB phải khởi động Step Functions, đồng thời gửi vào một SQS queue. Sự kiện cần phát lại được khi có lỗi.

- A. S3 Event Notifications tới Lambda
- B. S3 → SNS, mỗi bên nhận tự bỏ qua file nhỏ hơn 100 MB
- C. S3 Inventory chạy hằng ngày
- D. S3 → EventBridge với rule lọc theo kích thước và nhiều target

<details><summary>Đáp án</summary>

**D.** Lọc theo kích thước, gọi Step Functions, và archive/replay đều là khả năng của EventBridge.

</details>

**Câu 7.** Viện nghiên cứu chia sẻ 200 TB dữ liệu cho nhiều công ty có account AWS, không muốn trả phí tải.

- A. Public bucket
- B. Requester Pays
- C. CloudFront
- D. Transfer Acceleration

<details><summary>Đáp án</summary>

**B.** Người tải trả phí request và truyền dữ liệu, và phải đăng nhập AWS.

</details>

**Câu 8.** Công ty có 60 account, muốn tìm bucket tăng nhanh nhất và bucket chưa có cấu hình bảo vệ dữ liệu.

- A. Storage Class Analysis
- B. S3 Access Logs
- C. S3 Storage Lens
- D. CloudWatch Logs

<details><summary>Đáp án</summary>

**C.** Tổng hợp trên cả Organization. A chỉ gợi ý chuyển lớp cho từng bucket.

</details>

**Câu 9.** Ứng dụng cần 20.000 GET mỗi giây trên dữ liệu trong một bucket. Theo mức cơ bản trong slide, làm thế nào?

- A. Trải object ra ít nhất 4 prefix và đọc đều
- B. Tạo 20 bucket ở 20 Region và bật replication
- C. Bật versioning
- D. Chuyển sang Standard-IA

<details><summary>Đáp án</summary>

**A.** 4 × 5.500 = 22.000. Nếu cùng vài object được đọc nhiều lần, CloudFront còn hợp hơn.

</details>

### Tình huống AI

**Câu 10.** Pipeline ghi ảnh từng trang vào `work/`, dùng xong không cần nữa. Bucket bật versioning, lifecycle xóa `work/` sau 7 ngày, nhưng dung lượng vẫn tăng. Vì sao?

- A. Lifecycle không lọc được theo prefix
- B. Ảnh nhỏ hơn 128 KB không bị lifecycle xóa; phải gộp thành file lớn
- C. Lifecycle chỉ chạy mỗi năm
- D. Hết hạn chỉ thêm delete marker; thiếu quy tắc xóa noncurrent version

<details><summary>Đáp án</summary>

**D.** Thêm `NoncurrentVersionExpiration`, hoặc tách file trung gian sang bucket không có versioning. Giới hạn 128 KB chỉ áp dụng cho việc chuyển lớp, không cho việc xóa.

</details>

**Câu 11.** Cần tạo lại embedding cho 300.000 tài liệu. Provider giới hạn 60 lời gọi đồng thời. Người dùng vẫn đang upload tài liệu mới.

- A. Batch Operations gọi Lambda với song song tối đa, dùng chung quota với luồng upload mới
- B. Đưa danh sách từ Inventory vào queue riêng, giới hạn tốc độ và trần quota thấp hơn luồng chính
- C. Xóa mọi object rồi upload lại
- D. Bật Transfer Acceleration

<details><summary>Đáp án</summary>

**B.** Giữ quota cho luồng thời gian thực, có DLQ và dừng được giữa chừng. A sẽ chiếm hết quota.

</details>

**Câu 12.** Worker Fargate trong private subnet tải vài TB từ S3 mỗi ngày qua NAT Gateway. Giảm chi phí với ít thay đổi nhất?

- A. Chuyển worker sang public subnet
- B. Bật Requester Pays
- C. Thêm S3 Gateway Endpoint vào route table của subnet
- D. Dùng Transfer Acceleration cho mọi lần tải của worker

<details><summary>Đáp án</summary>

**C.** Không tính phí thêm và không phải sửa code. A mở thêm mặt tấn công.

</details>

### Luyện thêm

**Câu 13.** Chỉ những object gắn nhãn "tạm thời" ở nhiều prefix khác nhau cần xóa sau 14 ngày.

- A. Một rule cho mỗi prefix
- B. Lambda quét bucket hằng ngày
- C. Object Lock 14 ngày
- D. Lifecycle rule lọc theo object tag

<details><summary>Đáp án</summary>

**D.** Lifecycle lọc được theo tag, không phụ thuộc vị trí. Object Lock làm ngược lại: ngăn xóa.

</details>

**Câu 14.** Cần dữ liệu để quyết định sau bao nhiêu ngày nên chuyển từ Standard sang Standard-IA.

- A. S3 Storage Class Analysis
- B. S3 Batch Operations
- C. CloudTrail
- D. Transfer Acceleration

<details><summary>Đáp án</summary>

**A.** Công cụ này chỉ gợi ý cho cặp Standard và Standard-IA.

</details>

**Câu 15.** Object ở Glacier Flexible Retrieval cần dùng lại thường xuyên từ nay về sau.

- A. Lifecycle rule chuyển ngược về Standard
- B. Restore, rồi copy object sang lớp Standard
- C. Tắt versioning
- D. Đọc trực tiếp bằng GET

<details><summary>Đáp án</summary>

**B.** Lifecycle chỉ đi một chiều. Restore chỉ tạo bản tạm trong số ngày bạn chọn. Object chưa restore thì GET báo lỗi.

</details>

**Câu 16.** Job mới khởi động 5.000 Lambda cùng lúc, cùng đọc một prefix, nhận nhiều lỗi 503 Slow Down. Cách xử lý? (Chọn hai)

- A. Chuyển object sang Glacier
- B. Tăng song song từ từ và thử lại với backoff
- C. Bật MFA Delete
- D. Trải object ra nhiều prefix
- E. Bật Requester Pays

<details><summary>Đáp án</summary>

**B và D.** Giới hạn áp dụng cho mỗi prefix và S3 cần thời gian để mở rộng.

</details>

**Câu 17.** Sự kiện upload cần đi vào một SQS **FIFO** queue.

- A. S3 Event Notifications gửi thẳng vào queue
- B. Đổi tên queue bỏ đuôi `.fifo`
- C. S3 → EventBridge → SQS FIFO
- D. Bật long polling

<details><summary>Đáp án</summary>

**C.** S3 Event Notifications không hỗ trợ FIFO queue làm đích trực tiếp.

</details>

**Câu 18.** Hai triệu object cũ mã hóa bằng SSE-S3, nay phải dùng SSE-KMS với key của công ty.

- A. Đổi default encryption của bucket là đủ
- B. S3 Batch Operations copy object với mã hóa mới
- C. Lifecycle rule
- D. Bật Transfer Acceleration

<details><summary>Đáp án</summary>

**B.** Default encryption chỉ áp dụng cho object ghi mới. Object cũ phải được ghi lại.

</details>

**Câu 19.** Người dùng khắp thế giới tải về **cùng** một bộ file tĩnh, đọc rất nhiều lần.

- A. CloudFront trước S3
- B. Transfer Acceleration
- C. Multipart upload
- D. Requester Pays

<details><summary>Đáp án</summary>

**A.** CloudFront cache file ở edge. Transfer Acceleration hợp với upload từ xa, và không cache.

</details>

**Câu 20.** Ứng dụng upload file 3 GB qua mạng di động, thường đứt giữa chừng và phải tải lại từ đầu.

- A. Đổi sang One Zone-IA
- B. Tăng số prefix
- C. Dùng byte-range fetch
- D. Multipart upload

<details><summary>Đáp án</summary>

**D.** Chỉ gửi lại phần bị lỗi. Byte-range dùng cho tải xuống.

</details>

**Câu 21.** Cùng một key bị ghi đè hai lần trong một giây. Sự kiện đến sai thứ tự, và worker lưu nhầm metadata của bản cũ.

- A. Sắp xếp theo thời điểm worker nhận sự kiện
- B. Tăng visibility timeout
- C. So sánh `sequencer` và chỉ ghi khi sự kiện mới hơn
- D. Bật Storage Lens

<details><summary>Đáp án</summary>

**C.** `sequencer` cho biết thứ tự của các sự kiện trên cùng một key. Thời điểm nhận không nói lên thứ tự ghi.

</details>

**Câu 22.** Hợp đồng yêu cầu ảnh giấy tờ phải biến mất hoàn toàn sau 30 ngày. Bucket bật versioning. Lifecycle cần gì? (Chọn hai)

- A. Expiration cho version hiện tại
- B. Transition sang Deep Archive
- C. Requester Pays
- D. Storage Class Analysis
- E. NoncurrentVersionExpiration cho version cũ

<details><summary>Đáp án</summary>

**A và E.** Chỉ có A thì bản cũ vẫn còn sau delete marker. Tổng số ngày của hai bước phải nằm trong 30, nên đặt sớm hơn vì lifecycle chạy không tức thì.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Viết lifecycle cho đầu vào, file trung gian và kết quả của một pipeline
- [ ] Vì sao xóa bằng lifecycle trên bucket có versioning chưa giải phóng dung lượng
- [ ] Hai tình huống lifecycle của slide, không nhìn lại
- [ ] Chọn giữa S3 Event Notifications và EventBridge
- [ ] Khi nào dùng multipart, Transfer Acceleration, byte-range
- [ ] Khác nhau giữa Storage Lens, Storage Class Analysis và Inventory
- [ ] Kế hoạch chạy lại 500.000 tài liệu mà không làm nghẽn người dùng thật

## Nguồn

- [Quy tắc chuyển lớp của lifecycle](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html), [hết hạn object](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-expire-general-considerations.html), [hủy multipart bỏ dở](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpu-abort-incomplete-mpu-lifecycle-config.html)
- [Tối ưu hiệu năng](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html), [multipart upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpuoverview.html), [Transfer Acceleration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/transfer-acceleration.html)
- [Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/EventNotifications.html), [cấu trúc sự kiện và sequencer](https://docs.aws.amazon.com/AmazonS3/latest/userguide/notification-content-structure.html)
- [Batch Operations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/batch-ops.html), [Storage Lens](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage_lens.html), [Requester Pays](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysBuckets.html)
- [Gateway endpoint cho S3](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)

Trước: [11 · Amazon S3](../11-amazon-s3/report.md) · Tiếp theo: [13 · S3 Security](../13-s3-security/report.md)
