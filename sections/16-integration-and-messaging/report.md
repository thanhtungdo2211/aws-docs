# 16 · Integration and Messaging · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Khi service A gọi thẳng service B, B chậm hay sập thì A cũng chậm hay sập theo. Chương này đặt một lớp trung gian ở giữa để hai bên **scale và hỏng độc lập** với nhau.

| Dịch vụ | Mô hình | Một câu để nhớ |
|---|---|---|
| **SQS** | Queue, consumer tự kéo | Một việc, **một** worker làm, làm xong thì xóa |
| **SNS** | Pub/sub, đẩy đi | Một tin, **nhiều** bên cùng nhận, không lưu lại |
| **Kinesis Data Streams** | Luồng dữ liệu có thứ tự | Nhiều bên cùng đọc, **đọc lại** được |
| **Data Firehose** | Ống nạp dữ liệu | Gom lại rồi **ghi vào S3, Redshift, OpenSearch** |
| **Amazon MQ** | Broker chuẩn mở | **Chuyển** ứng dụng dùng RabbitMQ, ActiveMQ lên AWS |

Với worker xử lý tài liệu và gọi LLM, SQS là phần quan trọng nhất. Ba điều phải thuộc:

1. Nhận message **không** xóa message. Worker phải gọi xóa sau khi làm xong.
2. Message có thể được giao **hơn một lần**. Code phải chịu được điều đó.
3. Message lỗi mãi phải có chỗ để đi: **dead-letter queue (DLQ)**.

## 2. Kiến thức cần hiểu

### 2.1 SQS standard (tr. 4–10)

| Thuộc tính | Giá trị |
|---|---|
| Thông lượng, số message | Gần như không giới hạn |
| Thời gian lưu | Mặc định **4 ngày**, tối đa **14 ngày** (tối thiểu 1 phút) |
| Kích thước message | Tối đa 1.024 KB |
| Số message mỗi lần nhận | Tối đa **10** |
| Giao hàng | Ít nhất một lần, có thể trùng |
| Thứ tự | Cố gắng giữ, không đảm bảo |

Vòng đời một message:

```mermaid
stateDiagram-v2
  direction LR
  state "Đang chờ" as V
  state "In flight, bị ẩn" as F
  state "DLQ" as D
  [*] --> V: SendMessage
  V --> F: ReceiveMessage
  F --> [*]: DeleteMessage
  F --> V: Hết visibility timeout
  V --> D: Quá maxReceiveCount
  D --> V: Redrive
```

Hai mẫu kiến trúc trong slide:

- **Tách tầng web và tầng xử lý** (tr. 10): web trả lời ngay, xử lý nặng nằm sau queue.
- **Đệm trước database** (tr. 17–18): đỉnh tải vào queue, worker ghi xuống database theo tốc độ database chịu được. Không mất giao dịch.

```mermaid
flowchart LR
  u["Đỉnh tải<br/>5.000 đơn/phút"] --> web["Web tier<br/>ASG"]
  web -->|"trả lời ngay"| q["SQS<br/>giữ đơn"]
  q -->|"worker kéo"| wk["Worker<br/>ASG"]
  wk -->|"1.000 đơn/phút"| db["Database"]
```

Queue không làm hệ thống nhanh hơn. Nó đổi "quá tải và mất dữ liệu" thành "chờ lâu hơn". Nếu tải vào **luôn** cao hơn tốc độ xử lý thì queue chỉ dài ra mãi.

### 2.2 Visibility timeout (tr. 12–13)

Message vừa được nhận sẽ bị ẩn trong một khoảng thời gian, mặc định **30 giây**, tối đa **12 giờ**.

| Đặt | Hậu quả |
|---|---|
| Quá ngắn | Job đang chạy bị giao cho worker khác, xử lý hai lần |
| Quá dài | Worker chết thì phải chờ rất lâu mới được thử lại |

`ChangeMessageVisibility` cho phép:

- Kéo dài khi job lâu hơn dự kiến (heartbeat).
- Đặt về **0** để trả message lại ngay.
- Đặt một khoảng chờ trước lần thử lại tiếp theo (backoff).

**Ngoài slide:** mốc 12 giờ tính từ **lần nhận đầu**, kéo dài không đặt lại mốc này. Việc lâu hơn thế thì dùng Step Functions hoặc chia nhỏ.

### 2.3 Long polling (tr. 14)

- `WaitTimeSeconds` từ 1 đến **20** giây; đặt ở queue hoặc ở từng lần gọi.
- Ít lần gọi API hơn, rẻ hơn, nhận message sớm hơn.
- **Ngoài slide:** short polling chỉ hỏi **một phần** server của SQS, nên có thể trả rỗng dù queue có message. Long polling hỏi tất cả.

### 2.4 FIFO queue (tr. 15)

- Tên queue phải kết thúc bằng `.fifo`.
- **300** lần gọi mỗi giây; **3.000** message mỗi giây khi gộp lô 10.
- `MessageGroupId` bắt buộc. Thứ tự chỉ đảm bảo **trong cùng một group**.
- `MessageDeduplicationId` loại message gửi trùng trong cửa sổ **5 phút** (ngoài slide). Có thể để SQS tự băm nội dung.

**Group ID quyết định mức song song.** Khi một message của group đang được xử lý, các message sau của group đó phải chờ. Một group duy nhất cho cả queue nghĩa là xử lý tuần tự từng lô, thêm worker cũng không nhanh hơn. Dùng `customer_id` hoặc `session_id` làm group thì mỗi khách có thứ tự riêng và các khách chạy song song.

"Exactly-once" ở đây là phía **gửi và giao**. Worker xử lý xong nhưng chết trước khi xóa thì message vẫn quay lại. Vẫn cần idempotent.

### 2.5 Dead-letter queue (ngoài slide, hay gặp trong đề)

- `maxReceiveCount`: số lần nhận tối đa trước khi SQS chuyển message sang DLQ.
- DLQ phải **cùng loại** với queue nguồn (FIFO với FIFO), cùng account và Region.
- **Redrive**: đẩy message từ DLQ về lại queue nguồn sau khi sửa lỗi.
- Với standard queue, thời hạn lưu tính từ **lúc gửi ban đầu**, không tính lại khi vào DLQ. Vì vậy DLQ phải có thời gian lưu **dài hơn** queue chính, thường đặt 14 ngày.

### 2.6 Delay và message lớn (ngoài slide)

- **Delay queue**: mọi message ẩn 0–15 phút trước khi giao. Message timer đặt cho từng message, FIFO không hỗ trợ.
- **Message lớn hơn 1 MB**: để dữ liệu ở S3, message chỉ mang địa chỉ. Có thư viện SQS Extended Client cho Java và Python, tới 2 GB.

| | Visibility timeout | Delay |
|---|---|---|
| Ẩn message | **Sau** khi nhận | **Trước** lần giao đầu tiên |
| Tối đa | 12 giờ | 15 phút |

### 2.7 Bảo mật SQS và SNS (tr. 11, 24)

- Truyền qua HTTPS; mã hóa lưu trữ bằng KMS, hoặc key do SQS tự quản lý (SSE-SQS, ngoài slide). Muốn AWS không đọc được nội dung thì client tự mã hóa trước khi gửi.
- **IAM policy**: ai trong account được gọi API nào.
- **Access policy** gắn lên queue hoặc topic: cho **account khác** hoặc **dịch vụ AWS** (S3, SNS, EventBridge) gửi vào.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "events.amazonaws.com" },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:ap-northeast-1:111122223333:parse-jobs",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:events:ap-northeast-1:111122223333:rule/document-uploaded"
        }
      }
    }
  ]
}
```

Thiếu `Condition` thì rule của account khác cũng có thể được dùng để gửi vào queue của bạn.

**Bẫy KMS (ngoài slide):** queue mã hóa bằng key do AWS quản lý (`aws/sqs`) thì S3 và EventBridge **không gửi vào được**, vì không sửa được key policy để cấp quyền cho chúng. Dùng **customer managed key** có key policy phù hợp, hoặc SSE-SQS.

### 2.8 SNS (tr. 20–23, 30)

- Publisher gửi một lần vào **topic**; mọi subscription đều nhận.
- Gửi thông báo di động qua direct publish: tạo platform application và endpoint cho từng thiết bị (FCM, APNs...) (tr. 23).
- Nhiều dịch vụ AWS gửi thẳng vào SNS: CloudWatch Alarm, S3, Auto Scaling, Budgets, CloudFormation (tr. 22).
- Nơi nhận: SQS, Lambda, Firehose, HTTP(S), email, SMS, thông báo di động.
- Tới 12,5 triệu subscription mỗi topic, 100.000 topic.
- **Không lưu message.** Giao không được sau khi hết lượt thử là mất, trừ khi subscription có DLQ.
- **Filter policy**: mỗi subscription chỉ nhận message khớp điều kiện. Không có filter thì nhận tất cả.

**Ngoài slide:** giao tới SQS và Lambda được thử lại hơn 100.000 lần trong 23 ngày. Giao tới **HTTP/S** thì mặc định chỉ thử lại **3 lần**; chỉnh được tới 100 lần trong tối đa 3.600 giây. Email, SMS và thông báo di động: 50 lần trong 6 giờ. Vì vậy subscription HTTP nên có DLQ, hoặc đặt SQS ở giữa.

### 2.9 Fan-out: SNS + SQS (tr. 25–29)

```mermaid
flowchart LR
  s3["S3 event"] --> sns["SNS topic"]
  sns --> qa["SQS A"] --> wa["Worker trích xuất"]
  sns --> qb["SQS B"] --> wb["Worker thumbnail"]
  sns --> qc["SQS C"] --> wc["Ghi audit log"]
  sns --> fh["Data Firehose"] --> kho["S3 lưu trữ<br/>mọi sự kiện"]
```

Mỗi bên có queue riêng nên có tốc độ, retry và DLQ riêng. Bên này chết không ảnh hưởng bên kia, và thêm bên thứ tư không cần sửa publisher.

- Queue phải có access policy cho SNS gửi vào.
- Gửi được sang queue ở **Region khác**.
- **S3 event** (tr. 26): mỗi tổ hợp loại sự kiện và prefix chỉ có một rule, nên muốn nhiều nơi nhận thì fan-out qua SNS, hoặc dùng EventBridge.
- Cần thứ tự và chống trùng: **SNS FIFO + SQS FIFO**. SNS FIFO gửi được vào cả SQS standard, nhưng khi đó consumer mất đảm bảo thứ tự.

### 2.10 Kinesis Data Streams (tr. 31–33)

Dữ liệu được ghi vào các **shard**. Bản ghi có cùng **partition key** vào cùng một shard và giữ thứ tự ở đó.

| | Mỗi shard |
|---|---|
| Ghi | **1 MB/giây** hoặc 1.000 bản ghi/giây |
| Đọc kiểu chung | **2 MB/giây**, chia cho mọi consumer |
| Đọc kiểu enhanced fan-out | 2 MB/giây **cho mỗi consumer** |

```mermaid
flowchart LR
  p1["device-1"] -->|"key = device-1"| s1["Shard 1<br/>giữ thứ tự"]
  p2["device-2"] -->|"key = device-2"| s2["Shard 2<br/>giữ thứ tự"]
  p3["device-3"] -->|"key = device-3"| s1
  s1 --> c1["Consumer A<br/>thời gian thực"]
  s2 --> c1
  s1 --> c2["Consumer B<br/>đọc lại từ hôm qua"]
  s2 --> c2
```

- Bên ghi: SDK, Kinesis Agent, hoặc KPL. Bên đọc: Lambda, KCL, Managed Service for Apache Flink, hoặc Data Firehose.
- Lưu 24 giờ mặc định, tối đa **365 ngày**. Đọc lại được. Không xóa được từng bản ghi.
- Bản ghi tối đa 10 MB, nhưng thiết kế cho nhiều bản ghi nhỏ.
- **Provisioned**: tự chọn số shard. **On-demand**: tự scale theo đỉnh của 30 ngày gần nhất, mặc định 4 MB/giây. Dữ liệu mã hóa bằng KMS được.
- **Hot shard**: partition key lệch thì một shard quá tải (`ProvisionedThroughputExceededException`) dù các shard khác rảnh. Chọn key phân tán hơn; thêm shard chỉ giúp khi key có nhiều giá trị.

**Tính số shard.** Ghi 3 MB/giây và 2.500 bản ghi/giây, có 3 ứng dụng cùng đọc toàn bộ:

- Theo dung lượng ghi: 3 ÷ 1 = 3 shard. Theo số bản ghi: 2.500 ÷ 1.000 → 3 shard.
- Đọc kiểu chung: 3 × 3 = 9 MB/giây, 9 ÷ 2 → **5 shard**.
- Dùng enhanced fan-out: **3 shard** là đủ, vì mỗi ứng dụng có 2 MB/giây trên mỗi shard.

### 2.11 Data Firehose (tr. 34–36)

- Nhận dữ liệu, gom theo **dung lượng hoặc thời gian**, rồi ghi ra đích. Đích: S3, Redshift, OpenSearch, Splunk, HTTP và đối tác khác.
- **Gần** thời gian thực, không lưu dữ liệu, không đọc lại được, không phải quản lý gì.
- Biến đổi bằng Lambda, đổi sang Parquet hoặc ORC, nén.
- Bản ghi lỗi hoặc toàn bộ dữ liệu gốc có thể sao lưu vào S3.

| | Data Streams | Firehose |
|---|---|---|
| Độ trễ | Thời gian thực (khoảng 70–200 ms) | Theo buffer, thường từ một phút |
| Viết consumer | Có | Không |
| Lưu và đọc lại | Có | Không |
| Dùng khi | Nhiều ứng dụng tự xử lý | Chỉ cần đưa dữ liệu vào kho |

### 2.12 Amazon MQ (tr. 38–39)

- Broker quản lý sẵn cho **ActiveMQ** và **RabbitMQ**. Giao thức MQTT, AMQP, STOMP, OpenWire, WSS.
- Chạy trên máy chủ, không scale bằng SQS và SNS.
- HA: ActiveMQ có broker active và standby ở hai AZ, dữ liệu trên **EFS**.
- Chọn khi đề nói "**không muốn viết lại** ứng dụng" và có tên giao thức. Ứng dụng mới thì chọn SQS, SNS.

### 2.13 Bảng chọn nhanh (tr. 37)

| Câu hỏi | SQS | SNS | Kinesis | EventBridge |
|---|---|---|---|---|
| Ai lấy dữ liệu | Worker kéo | AWS đẩy | Consumer kéo, hoặc đẩy với enhanced fan-out | AWS đẩy |
| Số bên nhận một tin | Một | Nhiều | Nhiều | Nhiều, theo rule |
| Lưu lại | Đến khi xóa, ≤14 ngày | Không, riêng FIFO topic có archive | 1–365 ngày | Không, trừ khi bật archive |
| Đọc lại | Không | Không, riêng FIFO topic có replay | **Có** | Có, từ archive |
| Thứ tự | FIFO | FIFO | Theo shard | Không |
| Lọc | Không | Filter policy | Không | **Mạnh nhất**, theo nội dung |

EventBridge học ở [section 23](../23-monitoring-audit-and-performance/README.md). Ở đây chỉ cần phân biệt: SNS hợp khi cần **thông lượng cao, nhiều subscriber, email hoặc SMS**; EventBridge hợp khi sự kiện đến từ **dịch vụ AWS hoặc SaaS** và cần định tuyến theo nội dung.

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| Message SQS 1.024 KB | Đúng | Đề cũ có thể ghi **256 KB**. Dữ liệu lớn vẫn để ở S3 |
| Không nói kích thước message SNS | Mặc định 256 KB, nâng được lên 1 MB. Khi đó topic chỉ gửi được tới SQS, Lambda, Firehose, tối đa 100 subscription | Đừng cho rằng SNS giống SQS |
| FIFO 300 và 3.000 message/giây | Có chế độ high throughput, cao hơn nhiều, tùy Region | 300 và 3.000 vẫn là đáp án mặc định |
| `MessageGroupId` chỉ nói ở FIFO | Standard queue cũng nhận, để chia công bằng giữa tenant (**fair queue**), **không** giữ thứ tự | Đề thi: group ID = thứ tự trong FIFO |
| Kinesis có hai chế độ | On-demand tách thành Standard và Advantage | Vẫn là provisioned và on-demand |
| Scale ASG theo độ dài queue | Dùng được với alarm và step scaling | Target tracking thì dùng backlog mỗi instance ([section 7](../07-high-availability-and-scalability/report.md#43-scale-worker-theo-sqs)) |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Pipeline tài liệu chuẩn

```mermaid
flowchart LR
  c["Client"] -->|"presigned PUT"| s3["S3<br/>input/"]
  s3 --> eb["EventBridge<br/>rule lọc input/"]
  eb --> q["SQS"]
  q --> w["Worker"]
  w --> out["S3<br/>output/"]
  w --> db["DynamoDB<br/>trạng thái"]
  q -->|"quá số lần nhận"| dlq["DLQ"]
  dlq --> f["Đánh dấu FAILED<br/>và alarm"]
```

Có thể nối S3 thẳng vào SQS. Khi nào thêm EventBridge?

| | S3 → SQS | S3 → EventBridge → SQS |
|---|---|---|
| Lọc | Prefix, suffix | Pattern phong phú: wildcard, kích thước, nhiều điều kiện |
| Nhiều nơi nhận | Cần SNS ở giữa | Nhiều rule, nhiều target |
| Gửi vào SQS FIFO | Không | Được |
| Số thành phần | Ít hơn | Nhiều hơn |

Ba lỗi hay gặp:

1. **Vòng lặp vô tận.** Worker ghi kết quả vào cùng bucket, trùng điều kiện lọc, nên lại sinh sự kiện mới. Mỗi vòng là một lần trả tiền LLM. Tách prefix đầu vào và đầu ra, và để pattern **chỉ** khớp đầu vào. Tách hẳn bucket còn chắc hơn.
2. **Job nhiều file chạy khi mới có một nửa.** Mỗi file sinh một sự kiện riêng, không có thứ tự. Cho client ghi một file đánh dấu cuối cùng, hoặc gọi API "đã tải xong", và chỉ kích hoạt từ đó.
3. **Tên file tiếng Nhật hoặc có dấu cách.** Sự kiện S3 gửi thẳng có key đã mã hóa kiểu URL; phải giải mã bằng `urllib.parse.unquote_plus` trước khi gọi S3.

Sự kiện S3 được giao **ít nhất một lần**, thường trong vài giây nhưng có lúc hơn một phút.

### 4.2 Message nên chứa gì

**Chỉ mang ID và địa chỉ, không mang dữ liệu.**

```json
{ "schema_version": 1, "job_id": "job-0001", "s3_key": "uploads/job-0001/source.pdf" }
```

- Worker đọc trạng thái **mới nhất** từ database lúc xử lý. Message đến muộn hay sai thứ tự thì vẫn ghi đúng dữ liệu hiện tại.
- Không lộ dữ liệu cá nhân trong queue, DLQ và log.
- Không bao giờ chạm giới hạn kích thước.
- `schema_version` giúp worker mới đọc được message cũ còn trong queue lúc deploy.

Ngoại lệ: dữ liệu cần đúng **tại thời điểm gửi**, ví dụ phiên bản prompt đã chọn. Khi đó ghi rõ phiên bản vào message.

### 4.3 Đặt visibility timeout cho job gọi LLM

Bắt đầu từ thời gian đo được, không phải từ con số mặc định 30 giây:

- **Lambda:** AWS khuyến nghị ít nhất **6 lần** timeout của hàm. Đặt sát hơn chỉ khi có lease và batch size bằng 1 ([section 7](../07-high-availability-and-scalability/report.md#44-tắt-task-mà-không-mất-job)).
- **Worker trên Fargate hoặc EC2:** đặt cao hơn hẳn p95, rồi cân nhắc thời gian chờ khi worker chết. p95 là 110 giây, đặt 600 giây thì job sống không bị giao trùng, đổi lại job của worker chết phải chờ tối đa 10 phút.
- **Tính cả trường hợp xấu nhất.** Một lần trích xuất hỏi lại tối đa 9 lần, mỗi lần timeout 60 giây, là 540 giây, chưa kể OCR.

Khi thời gian xử lý chênh lệch lớn, dùng **heartbeat**: đặt timeout ngắn và gia hạn khi job còn sống.

```python
import asyncio

VISIBILITY_SECONDS = 120
HEARTBEAT_SECONDS = 40


async def extend_visibility(queue, receipt_handle: str) -> None:
    while True:
        await asyncio.sleep(HEARTBEAT_SECONDS)
        await queue.change_visibility(receipt_handle, VISIBILITY_SECONDS)


async def handle(message, queue, process, mark_failed) -> None:
    heartbeat = asyncio.create_task(extend_visibility(queue, message.receipt_handle))
    try:
        await process(message.body)
    except PermanentError as error:
        # Thử lại cũng hỏng: ghi trạng thái rồi xóa message ở cuối hàm.
        await mark_failed(message.body, error)
    except TransientError:
        # Dừng heartbeat trước, để nó không ghi đè thời gian chờ thử lại.
        heartbeat.cancel()
        await queue.change_visibility(message.receipt_handle, retry_delay(message.receive_count))
        return
    finally:
        heartbeat.cancel()
    await queue.delete(message.receipt_handle)


def retry_delay(receive_count: int) -> int:
    return {1: 30, 2: 120}.get(receive_count, 600)
```

Lỗi không thuộc hai loại trên sẽ thoát ra ngoài mà không xóa message, nên SQS tự giao lại. Heartbeat phải nằm cùng event loop với job: nếu job làm treo process thì heartbeat cũng dừng, và message được giao cho worker khác. Đó là điều bạn muốn.

### 4.4 Lambda + SQS: bẫy batch với job đắt tiền

Event source mapping mặc định gom tới **10 message** mỗi lần gọi. Nếu hàm ném exception, **cả lô** quay lại queue, kể cả message đã xử lý xong.

Ví dụ lô 10 tài liệu, tài liệu thứ 9 lỗi, `maxReceiveCount = 3`:

- 8 tài liệu đầu đã trích xuất xong vẫn chạy lại. Riêng chúng đã tốn 24 lần gọi LLM thay vì 8.
- Sau ba lần, **cả 10** message có thể vào DLQ, dù chỉ một tài liệu hỏng.
- Xử lý tuần tự 90 giây mỗi tài liệu là 900 giây. Hàm có timeout 600 giây bị ngắt giữa chừng, và lại chạy lại cả lô.

Cách sửa, theo thứ tự ưu tiên:

1. **`BatchSize: 1`** cho job dài và tốn tiền.
2. **`ReportBatchItemFailures`** và trả về danh sách message lỗi. Bật cấu hình mà code vẫn ném exception thì vẫn là lỗi cả lô.
3. Kiểm tra kết quả đã có trước khi gọi LLM.

```python
def lambda_handler(event, context):
    failures = []
    for record in event["Records"]:
        try:
            process_record(record)
        except Exception:
            logger.exception("Record failed", extra={"message_id": record["messageId"]})
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
```

```yaml
Events:
  JobQueue:
    Type: SQS
    Properties:
      Queue: !GetAtt JobQueue.Arn
      BatchSize: 1
      FunctionResponseTypes: [ReportBatchItemFailures]
      ScalingConfig:
        MaximumConcurrency: 4
```

Lô lớn chỉ có lợi khi mỗi message xử lý vài mili giây, ví dụ ghi log vào database.

### 4.5 Phân loại lỗi trước khi thử lại

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Do tài liệu này | File hỏng, có mật khẩu, bị content filter, sai schema | **Không** thử lại. Ghi FAILED kèm lý do, xóa message |
| Tạm thời | 429, timeout, 5xx | Thử lại, thời gian chờ tăng dần |
| Provider sập, hoặc sai key | Mọi lời gọi đều lỗi | **Ngừng nhận message** đến khi provider sống lại |

```mermaid
flowchart TD
  e["Job lỗi"] --> t{"Lỗi do đâu?"}
  t -->|"Tài liệu hỏng,<br/>sai schema"| p["Ghi FAILED kèm lý do<br/>rồi xóa message"]
  t -->|"429, timeout, 5xx"| r["Tăng thời gian chờ<br/>rồi để SQS giao lại"]
  t -->|"Provider sập,<br/>sai API key"| s["Ngừng nhận message<br/>thăm dò định kỳ"]
  r -->|"quá maxReceiveCount"| d["DLQ"]
```

Dòng cuối dễ bị bỏ quên. Với visibility timeout 120 giây và `maxReceiveCount = 5`, provider sập **10 phút** là đủ để đẩy toàn bộ message đã nhận vào DLQ, dù tài liệu không có lỗi gì.

Message **chưa được nhận thì không bị tính lần nhận**. Vì vậy:

- Worker trên Fargate: gặp lỗi kiểu provider sập thì gọi thử một request nhỏ để xác nhận, rồi ngừng `receive` và chỉ thăm dò định kỳ. Queue dài ra, nhưng không mất gì.
- Lambda: không tự ngừng nhận được. Tắt tạm event source mapping, hoặc giảm maximum concurrency, từ một alarm.

Cẩn thận retry chồng nhau: SDK thử 3 lần, code thử 3 lần, SQS giao 5 lần là **45** lời gọi cho một tài liệu. Chọn một tầng chịu trách nhiệm thử lại chính.

### 4.6 Vận hành DLQ

DLQ không ai xem thì chỉ là nơi mất dữ liệu chậm hơn. Tối thiểu cần:

1. **Alarm** khi `ApproximateNumberOfMessagesVisible` của DLQ lớn hơn 0.
2. **Người dùng thấy được lỗi.** Một Lambda nhỏ đọc DLQ và chuyển job sang FAILED. Không có bước này, job kẹt ở PROCESSING mãi.
3. **Parking queue** cho message mà chính Lambda đó cũng xử lý lỗi. Không gắn consumer, để người xem bằng tay.
4. Thời gian lưu của DLQ **14 ngày**, dài hơn queue chính.
5. Quy trình redrive: sửa nguyên nhân → thử vài message → redrive với tốc độ giới hạn, để không dồn hết vào quota LLM.

Đặt thêm alarm `ApproximateAgeOfOldestMessage` trên queue chính. Nó báo "worker không theo kịp" sớm hơn DLQ.

### 4.7 Idempotent: nơi nào trùng, chống thế nào

| Nơi có thể trùng | Cách chống |
|---|---|
| Client bấm gửi hai lần | Idempotency key do client tạo, ghi có điều kiện vào DynamoDB |
| S3, EventBridge, SQS giao hai lần | `job_id` cố định theo key và phiên bản file |
| Hai worker cùng giữ một job | Lease bằng ghi có điều kiện |
| Worker chết sau khi ghi, trước khi xóa | Kết quả ghi vào **key S3 cố định**, chạy lại thì ghi đè |
| Gọi callback, gửi email, trừ tiền | Ghi "đã gửi" có điều kiện trước khi gửi, kèm ID để bên nhận tự loại trùng |

Không phải lúc nào cũng cần bảng chống trùng. Nếu chạy lại chỉ tốn thêm một lần gọi LLM và việc đó hiếm, ghi đè kết quả là đủ. Tác dụng phụ ra bên ngoài thì khác, vì không thu hồi được.

### 4.8 Có nên dùng FIFO?

Hỏi ba câu:

1. **Xử lý sai thứ tự có cho kết quả sai không?** Nếu message chỉ mang ID và worker đọc trạng thái mới nhất, thường là không.
2. **Hai worker cùng xử lý một đối tượng có hại không?** Nếu đã ghi có điều kiện theo phiên bản, thường là không.
3. **Có gửi lại cùng nội dung một cách hợp lệ không?** Ví dụ backfill, replay, hoặc cùng bản ghi đổi hai lần trong 5 phút. Chống trùng theo nội dung sẽ **âm thầm bỏ mất** lần thứ hai.

| Bài toán | Chọn |
|---|---|
| Trích xuất tài liệu độc lập | Standard |
| Đồng bộ index tìm kiếm, message chỉ có ID, ghi có điều kiện | Standard |
| Tin nhắn trong một phiên chat với agent | **FIFO**, group là `session_id` |
| Chuỗi lệnh thay đổi trạng thái: tạo, sửa, hủy | **FIFO**, group là `order_id` |

Dùng FIFO còn có mặt trái: một message lỗi **chặn cả group** cho đến khi xong hoặc vào DLQ. Và chuyển vào DLQ thì làm gãy thứ tự.

### 4.9 Backfill làm nghẽn việc thời gian thực

Đẩy 30.000 bản ghi để tạo lại embedding vào queue đang chạy thật thì tài liệu mới của người dùng phải xếp sau. Bốn cách, từ đơn giản:

1. **Giới hạn tốc độ gửi.** Ví dụ 20 message/giây, thấp hơn tốc độ xử lý, nên queue luôn gần rỗng. 30.000 message mất 25 phút để gửi.
2. **Hai queue**, worker ưu tiên queue thời gian thực. SQS không có mức ưu tiên cho từng message.
3. **Fair queue** (ngoài slide): gắn `MessageGroupId` là tenant trên standard queue. Tenant chiếm nhiều message đang xử lý thì các tenant khác được giao trước. Hợp với SaaS nhiều khách hàng.
4. **Worker riêng** cho backfill, với trần quota LLM riêng. Tách queue mà vẫn chung quota thì vẫn nghẽn.

### 4.10 Agent harness

- **Mỗi lượt chạy agent là một job.** API nhận yêu cầu, ghi trạng thái, đẩy `run_id` vào queue. Deploy API không giết agent đang chạy.
- **Lưu checkpoint sau mỗi bước.** Message giao lại thì agent tiếp tục từ bước cuối, không gọi lại mọi LLM và tool.
- **Tool có tác dụng phụ** (gửi email, tạo PR, ghi database) cần khóa idempotency gồm `run_id` và số bước.
- **Chờ người duyệt thì đừng giữ message.** Lưu trạng thái, xóa message, và khi được duyệt thì gửi message mới. Visibility timeout không phải chỗ để chờ con người.
- **Hủy:** SQS không gỡ được một message cụ thể khỏi queue. Ghi cờ `cancelled` vào database, worker kiểm tra trước mỗi bước tốn tiền.
- **Fan-out nhiều agent con:** mỗi agent con một message; đếm số việc còn lại bằng ghi nguyên tử trong DynamoDB, người cuối cùng gửi message tổng hợp. Khi luồng phức tạp hơn, dùng Step Functions.

### 4.11 Khi nào mới cần Kinesis, Firehose, Amazon MQ

| Nhu cầu | Chọn |
|---|---|
| Lưu log prompt, token, chi phí vào S3 để phân tích | **Firehose** → S3 dạng Parquet, đọc bằng Athena |
| Nhiều đội cùng đọc luồng hành vi người dùng, cần chạy lại để tính feature mới | **Kinesis Data Streams** |
| Job trích xuất, embedding, gọi LLM | **SQS** |
| Hệ Celery với RabbitMQ sẵn có, chuyển lên AWS mà không sửa code | **Amazon MQ** |

**Vì sao không dùng Kinesis cho job LLM?** Lambda đọc Kinesis theo thứ tự trong shard, nên một bản ghi lỗi có thể chặn các bản ghi sau. SQS cho mỗi job thử lại, chờ và vào DLQ độc lập.

Log prompt có thể chứa dữ liệu cá nhân. Che trước khi gửi vào Firehose và đặt thời hạn lưu cho bucket.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Decouple, đỉnh tải, không mất request | SQS |
| Database quá tải khi ghi | SQS làm bộ đệm |
| Message bị xử lý hai lần | Tăng visibility timeout, hoặc `ChangeMessageVisibility` |
| Nhiều lần gọi rỗng, tốn chi phí API | Long polling |
| Đúng thứ tự, không trùng | FIFO |
| Thứ tự theo từng khách hàng, vẫn song song | FIFO với `MessageGroupId` là khách hàng |
| Message lỗi lặp mãi | DLQ + `maxReceiveCount` |
| Trì hoãn message vài phút | Delay queue |
| Một sự kiện, nhiều hệ thống xử lý | SNS + SQS fan-out |
| Mỗi subscriber chỉ nhận một loại | SNS filter policy |
| Gửi email khi alarm | SNS |
| Thời gian thực, đọc lại, nhiều consumer | Kinesis Data Streams |
| Nạp vào S3, Redshift, OpenSearch, ít vận hành | Data Firehose |
| Consumer tranh nhau băng thông đọc | Enhanced fan-out |
| `ProvisionedThroughputExceededException` | Hot shard: đổi partition key, thêm shard |
| MQTT, AMQP, "không viết lại ứng dụng" | Amazon MQ |
| Account khác gửi vào queue | SQS access policy |

## 6. Câu hỏi luyện tập

### SQS

**Câu 1.** Web nhận đơn và ghi thẳng vào RDS. Lúc cao điểm một số đơn bị mất. Giải pháp bền và ít sửa nhất?

- A. SNS topic gửi email mỗi đơn
- B. Đưa đơn vào SQS, worker ghi xuống RDS theo tốc độ RDS chịu được
- C. Tăng timeout của web và cho web tự thử lại khi RDS từ chối kết nối
- D. Kinesis Data Firehose ghi vào RDS

<details><summary>Đáp án</summary>

**B.** Queue giữ đơn khi database chậm. SNS không lưu message. Firehose không có RDS làm đích.

</details>

**Câu 2.** Job mất 2 phút. Visibility timeout mặc định. Nhiều job bị xử lý hai lần. Sửa thế nào?

- A. Bật long polling
- B. Tăng visibility timeout lên trên thời gian xử lý
- C. Tăng thời gian lưu message trong queue lên 14 ngày
- D. Giảm số worker

<details><summary>Đáp án</summary>

**B.** Mặc định 30 giây, nên message hiện lại khi job chưa xong. Các lựa chọn còn lại không liên quan.

</details>

**Câu 3.** Hầu hết job mất 1 phút, một số ít mất 50 phút. Khi worker chết, job phải được thử lại nhanh.

- A. Xóa message ngay khi nhận
- B. Đặt visibility timeout 1 giờ cho cả queue, để job dài nhất cũng không bị giao lại
- C. Đặt visibility timeout khoảng 2 phút và gia hạn bằng `ChangeMessageVisibility` khi job còn chạy
- D. Dùng delay queue 15 phút

<details><summary>Đáp án</summary>

**C.** B khiến mọi job của worker chết phải chờ tới 1 giờ. A làm mất job khi worker chết.

</details>

**Câu 4.** Worker gọi `ReceiveMessage` liên tục, phần lớn trả rỗng. Giảm chi phí và độ trễ?

- A. Đổi sang FIFO
- B. Giảm visibility timeout
- C. Đặt `WaitTimeSeconds` là 20
- D. Thêm worker

<details><summary>Đáp án</summary>

**C.** Long polling chờ tới 20 giây và trả ngay khi có message.

</details>

**Câu 5.** Các bước của **mỗi** đơn hàng phải xử lý đúng thứ tự, nhưng các đơn khác nhau nên chạy song song.

- A. FIFO, `MessageGroupId` là mã đơn hàng
- B. Standard queue, một worker
- C. FIFO, mọi message chung một `MessageGroupId`
- D. SNS standard

<details><summary>Đáp án</summary>

**A.** Thứ tự giữ trong từng group, các group chạy song song. C đúng thứ tự nhưng xử lý tuần tự toàn bộ.

</details>

**Câu 6.** Một số message sai định dạng khiến worker lỗi và lặp lại mãi. Cần giữ chúng để phân tích.

- A. Tăng visibility timeout
- B. Giảm thời gian lưu còn 1 phút
- C. Bật long polling
- D. Cấu hình DLQ với `maxReceiveCount`

<details><summary>Đáp án</summary>

**D.** B làm mất cả message tốt.

</details>

**Câu 7.** Queue chính lưu 4 ngày, DLQ cũng lưu 4 ngày. Kỹ sư thấy message biến mất khỏi DLQ chỉ sau 1 ngày. Vì sao?

- A. Với standard queue, thời hạn tính từ lúc gửi ban đầu, không tính lại khi vào DLQ
- B. DLQ chỉ lưu tối đa 1 ngày
- C. Lambda tự xóa DLQ
- D. Long polling nhận message từ DLQ rồi tự xóa khi không ai xử lý trong một ngày

<details><summary>Đáp án</summary>

**A.** Message đã ở queue chính 3 ngày. Đặt DLQ 14 ngày.

</details>

**Câu 8.** S3 không gửi được sự kiện vào queue mới tạo ở cùng account. Thiếu gì nhiều khả năng nhất?

- A. IAM user cho S3
- B. NAT Gateway để S3 đi tới được queue
- C. Long polling
- D. SQS access policy cho phép S3 gửi vào

<details><summary>Đáp án</summary>

**D.** Dịch vụ AWS gửi vào queue cần resource policy. Nếu queue mã hóa bằng KMS thì key policy cũng phải cho phép S3.

</details>

**Câu 9.** Cần gửi dữ liệu 50 MB cho worker qua SQS.

- A. Tăng giới hạn message của queue
- B. Chia thành 50 message standard rồi ghép theo thứ tự nhận
- C. Lưu dữ liệu ở S3, gửi địa chỉ qua SQS
- D. Dùng SNS

<details><summary>Đáp án</summary>

**C.** Giới hạn cứng của SQS là 1 MB. B không đảm bảo thứ tự và có thể trùng.

</details>

**Câu 10.** Email xác nhận chỉ được gửi sau khi đặt hàng 10 phút, để khách kịp hủy.

- A. Visibility timeout 10 phút
- B. Long polling 10 phút
- C. Thời gian lưu 10 phút
- D. Delay queue 10 phút

<details><summary>Đáp án</summary>

**D.** Delay ẩn message trước lần giao đầu tiên. Visibility timeout chỉ có tác dụng sau khi đã nhận.

</details>

### SNS và fan-out

**Câu 11.** Khi có đơn hàng, ba service phải cùng xử lý. Service nào ngừng hoạt động cũng không được mất đơn.

- A. SNS gửi vào ba SQS queue, mỗi service một queue
- B. Một SQS queue cho cả ba service
- C. SNS gọi HTTP thẳng tới từng service, không có DLQ
- D. Order service gọi lần lượt ba API

<details><summary>Đáp án</summary>

**A.** Với B, mỗi message chỉ một service nhận. C mất message khi service ngừng quá lâu.

</details>

**Câu 12.** Một topic có mọi trạng thái đơn hàng. Service hoàn tiền chỉ cần đơn bị hủy. Ít công sức nhất?

- A. Tạo topic riêng cho mỗi trạng thái
- B. Đặt filter policy cho subscription của service hoàn tiền
- C. Service nhận hết rồi tự bỏ qua
- D. Thêm Lambda ở giữa để lọc rồi gửi tiếp vào topic thứ hai

<details><summary>Đáp án</summary>

**B.** Lọc ngay ở SNS, không cần code và không tốn chi phí nhận message thừa.

</details>

**Câu 13.** Cùng một sự kiện `ObjectCreated` với prefix `images/` cần vào ba queue. Cấu hình S3 event chỉ cho một đích.

- A. Tạo ba bucket
- B. Dùng SQS FIFO
- C. Bật S3 Versioning
- D. S3 → SNS topic → ba queue

<details><summary>Đáp án</summary>

**D.** Mẫu fan-out. S3 → EventBridge với nhiều target cũng đúng nếu có trong đáp án.

</details>

**Câu 14.** Cần fan-out tới hai service, giữ đúng thứ tự và không trùng.

- A. SNS standard + SQS standard
- B. SNS standard + SQS FIFO
- C. Hai Lambda đăng ký vào SNS standard
- D. SNS FIFO + SQS FIFO

<details><summary>Đáp án</summary>

**D.** Cả hai tầng phải là FIFO.

</details>

### Kinesis, Firehose, MQ

**Câu 15.** Thu clickstream, hai đội phân tích độc lập, và cần chạy lại dữ liệu của 5 ngày trước.

- A. Data Firehose
- B. SQS standard với thời gian lưu 14 ngày
- C. SNS
- D. Kinesis Data Streams với retention 7 ngày

<details><summary>Đáp án</summary>

**D.** Chỉ Data Streams cho nhiều consumer cùng đọc và đọc lại. Firehose không lưu dữ liệu.

</details>

**Câu 16.** Đưa log ứng dụng vào S3 dạng Parquet, ít vận hành nhất, trễ vài phút chấp nhận được.

- A. Data Firehose với chuyển đổi định dạng
- B. SQS và Lambda ghi từng file
- C. Kinesis Data Streams và ứng dụng KCL
- D. Amazon MQ

<details><summary>Đáp án</summary>

**A.** Gom lô, chuyển định dạng và ghi S3 đều có sẵn. B tạo rất nhiều file nhỏ.

</details>

**Câu 17.** Kinesis stream 10 shard, partition key là `country`. 90% dữ liệu từ một nước, bị báo vượt thông lượng.

- A. Tăng retention lên 7 ngày để consumer có thêm thời gian đọc
- B. Đổi partition key sang giá trị phân tán hơn, như `device_id`
- C. Bật enhanced fan-out
- D. Chuyển sang SNS

<details><summary>Đáp án</summary>

**B.** Hot shard ở chiều **ghi**. Enhanced fan-out chỉ giúp chiều đọc. Thêm shard không tách được một key duy nhất.

</details>

**Câu 18.** Năm ứng dụng cùng đọc một stream, đều bị chậm vì tranh băng thông đọc.

- A. Giảm số shard
- B. Tăng retention
- C. Enhanced fan-out
- D. Dùng chung một consumer

<details><summary>Đáp án</summary>

**C.** Mỗi consumer có riêng 2 MB/giây trên mỗi shard.

</details>

**Câu 19.** Hệ thống on-premises dùng RabbitMQ qua AMQP, chuyển lên AWS mà không sửa code.

- A. Amazon MQ
- B. SQS FIFO
- C. SNS
- D. Kinesis Data Streams

<details><summary>Đáp án</summary>

**A.** SQS và SNS dùng API riêng của AWS, phải viết lại phần gửi nhận.

</details>

### Tình huống AI và worker

Nhóm này thiên về thực tế công việc, dùng cùng nguyên lý với đề thi.

**Câu 20.** Lambda trích xuất tài liệu dùng batch size 10. Một tài liệu lỗi làm cả 10 chạy lại và tốn gấp ba chi phí LLM. Sửa tốt nhất?

- A. Tăng `maxReceiveCount` để cả 10 tài liệu có thêm cơ hội chạy lại thành công
- B. Batch size 1, trả lỗi theo từng message bằng `ReportBatchItemFailures`
- C. Tăng RAM cho Lambda
- D. Tắt DLQ

<details><summary>Đáp án</summary>

**B.** Mặc định, một exception làm cả lô quay lại. A còn làm tăng số lần chạy lại.

</details>

**Câu 21.** Worker ghi file kết quả vào cùng bucket với file đầu vào. Hóa đơn LLM tăng vọt dù chỉ có một file được tải lên.

- A. File kết quả khớp điều kiện lọc và kích hoạt lại pipeline
- B. SQS giao trùng, vì standard queue gửi mỗi message nhiều lần
- C. Visibility timeout quá dài
- D. Thiếu NAT Gateway

<details><summary>Đáp án</summary>

**A.** Vòng lặp vô tận. Tách prefix hoặc bucket cho đầu vào và đầu ra.

</details>

**Câu 22.** LLM provider sập 30 phút. Visibility timeout 120 giây, `maxReceiveCount` 5. Sau sự cố, hàng nghìn message nằm trong DLQ. Thiết kế nào tránh được?

- A. Giảm `maxReceiveCount` xuống 1
- B. Bỏ DLQ và để worker xóa message ngay khi provider báo lỗi, tránh queue bị đầy
- C. Thêm worker
- D. Worker phát hiện provider sập thì ngừng nhận message và chỉ thăm dò đến khi hồi phục

<details><summary>Đáp án</summary>

**D.** Message chưa nhận thì không bị tính lần nhận. Với các message đã vào DLQ, dùng redrive sau khi provider hồi phục.

</details>

**Câu 23.** Pipeline đồng bộ index: message chỉ chứa ID, worker đọc bản ghi mới nhất rồi ghi có điều kiện theo phiên bản. Có đề xuất đổi sang FIFO với chống trùng theo nội dung. Đánh giá?

- A. Nên: chống trùng 5 phút bảo đảm mọi thay đổi của cùng một ID đều được xử lý đúng một lần
- B. Nên, vì FIFO nhanh hơn standard
- C. Không nên: thứ tự đã không quan trọng, và lần thay đổi thứ hai của cùng ID trong 5 phút sẽ bị bỏ
- D. Bắt buộc, vì SQS standard làm mất message

<details><summary>Đáp án</summary>

**C.** Hai message có cùng nội dung `{id}` là hợp lệ khi bản ghi đổi hai lần. FIFO phù hợp khi cần chỉ một worker xử lý mỗi ID tại một thời điểm, và khi đó phải tự đặt deduplication ID khác nhau.

</details>

**Câu 24.** Agent cần người dùng duyệt trước khi chạy một tool. Việc duyệt có thể mất vài ngày. Xử lý message thế nào?

- A. Gia hạn visibility timeout liên tục cho đến khi được duyệt
- B. Đặt delay queue 3 ngày
- C. Lưu checkpoint, xóa message, gửi message mới khi được duyệt
- D. Giữ worker chạy và chờ

<details><summary>Đáp án</summary>

**C.** Visibility timeout tối đa 12 giờ, delay tối đa 15 phút. D trả tiền cho worker ngồi chờ và mất trạng thái khi deploy.

</details>

### Luyện thêm

**Câu 25.** Mọi message gửi vào SNS topic phải được lưu vào S3 để phân tích sau, ít code nhất.

- A. Lambda đăng ký vào topic và ghi từng file
- B. Đăng ký email rồi lưu tay
- C. Đăng ký Data Firehose vào topic, đích là S3
- D. Bật long polling cho SNS

<details><summary>Đáp án</summary>

**C.** SNS gửi thẳng được vào Firehose, Firehose gom lô và ghi S3. A chạy được nhưng phải viết code và tạo nhiều file nhỏ.

</details>

**Câu 26.** Luồng ghi 5 MB/giây với 4.000 bản ghi/giây. Một consumer duy nhất. Chế độ provisioned cần tối thiểu mấy shard?

- A. 3
- B. 5
- C. 4
- D. 10

<details><summary>Đáp án</summary>

**B.** Theo dung lượng: 5 ÷ 1 = 5. Theo số bản ghi: 4.000 ÷ 1.000 = 4. Lấy số lớn hơn. Chiều đọc: 5 ÷ 2 → 3 shard, đã đủ.

</details>

**Câu 27.** Ứng dụng ở tài khoản khác cần gửi message vào queue của bạn.

- A. Thêm SQS access policy cho phép tài khoản đó gọi `SendMessage`
- B. Mở security group của queue cho dải IP của tài khoản đó
- C. Bật DLQ
- D. Chuyển queue sang FIFO

<details><summary>Đáp án</summary>

**A.** Khác tài khoản cần resource policy ở phía queue, và IAM policy ở phía gửi. SQS không có security group.

</details>

**Câu 28.** Worker ghi kết quả vào database xong thì chết, chưa kịp gọi `DeleteMessage`. Điều gì xảy ra?

- A. SQS tự xóa message, vì kết quả đã ghi thành công vào database
- B. Message vào DLQ ngay
- C. Message bị mất
- D. Message được giao lại sau visibility timeout, nên việc ghi phải idempotent

<details><summary>Đáp án</summary>

**D.** SQS không biết công việc đã xong hay chưa.

</details>

**Câu 29.** Thiết bị IoT gửi dữ liệu vào Kinesis. Dữ liệu của **mỗi** thiết bị phải giữ đúng thứ tự, hàng nghìn thiết bị xử lý song song.

- A. Partition key ngẫu nhiên
- B. Một partition key chung
- C. Partition key là ID thiết bị
- D. Tăng retention lên 365 ngày

<details><summary>Đáp án</summary>

**C.** Cùng key vào cùng shard và giữ thứ tự. A làm mất thứ tự, B dồn hết vào một shard.

</details>

**Câu 30.** Nhận sự kiện từ một nền tảng SaaS đối tác, định tuyến theo nội dung JSON tới Lambda, SQS và Step Functions.

- A. Amazon EventBridge
- B. SQS FIFO
- C. Kinesis Data Streams
- D. Amazon MQ

<details><summary>Đáp án</summary>

**A.** EventBridge có nguồn sự kiện từ đối tác SaaS và lọc theo nội dung.

</details>

**Câu 31.** Queue FIFO cần 2.000 message/giây, chưa bật chế độ high throughput. Cách đơn giản nhất?

- A. Không thể, FIFO tối đa 300 message/giây
- B. Dùng 10 topic SNS
- C. Tăng visibility timeout
- D. Gửi theo lô 10 message mỗi lần gọi

<details><summary>Đáp án</summary>

**D.** 300 lần gọi mỗi giây nhân 10 là 3.000 message/giây.

</details>

**Câu 32.** Amazon MQ phải tiếp tục hoạt động khi một AZ hỏng.

- A. Một broker và snapshot hằng ngày
- B. Triển khai active/standby trên hai AZ
- C. Đặt broker trong cluster placement group
- D. Thêm SQS phía sau

<details><summary>Đáp án</summary>

**B.** Broker standby ở AZ khác tiếp quản. Slide dùng EFS làm nơi lưu chung cho ActiveMQ.

</details>

**Câu 33.** SDK gọi LLM tự thử lại, tổng 3 lần gọi. Code của worker bọc thêm vòng 3 lần. `maxReceiveCount` là 4. Một tài liệu luôn lỗi 500 tạo ra tối đa bao nhiêu lời gọi?

- A. 10
- B. 12
- C. 36
- D. 7

<details><summary>Đáp án</summary>

**C.** 3 × 3 × 4 = 36. Chọn một tầng chịu trách nhiệm thử lại chính và giảm các tầng còn lại về 1.

</details>

**Câu 34.** SNS gửi HTTP tới một service nội bộ. Service bảo trì 2 giờ và mất toàn bộ thông báo trong thời gian đó. Sửa thế nào cho chắc nhất?

- A. Đặt SQS giữa SNS và service, service tự kéo message
- B. Tăng băng thông và số máy của service trước khi bảo trì
- C. Đổi HTTP thành HTTPS
- D. Gửi mỗi thông báo hai lần

<details><summary>Đáp án</summary>

**A.** Giao tới HTTP mặc định chỉ thử lại vài lần, và cấu hình tối đa cũng chỉ một giờ. SQS giữ message tới 14 ngày.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Khác nhau giữa SQS, SNS, Kinesis Data Streams và Firehose, mỗi cái một ví dụ từ hệ thống của bạn
- [ ] Chuyện gì xảy ra với message khi worker chết ở từng thời điểm: trước, trong và sau khi xử lý
- [ ] Chọn visibility timeout cho một job từ p95 và trường hợp xấu nhất
- [ ] Vì sao `MessageGroupId` quyết định cả thứ tự lẫn mức song song
- [ ] Vì sao DLQ phải lưu lâu hơn queue chính
- [ ] Vẽ fan-out từ S3 tới ba worker, và nói queue cần quyền gì
- [ ] Tính số shard cho một luồng dữ liệu có nhiều consumer
- [ ] Vì sao batch size 10 làm tăng chi phí LLM khi có một tài liệu lỗi
- [ ] Phân biệt ba loại lỗi và cách xử lý khi provider sập
- [ ] Khi nào FIFO gây hại nhiều hơn lợi

## Lab

- [`labs/sqs/sqs.sh`](labs/sqs/sqs.sh): gửi, nhận, xóa message bằng CLI. Thử thêm: nhận message với `--visibility-timeout 10`, **không xóa**, chờ 10 giây rồi nhận lại.
- [`labs/kinesis/kinesis-data-streams.sh`](labs/kinesis/kinesis-data-streams.sh): ghi và đọc một stream. Đọc hai lần từ `TRIM_HORIZON` để thấy khả năng đọc lại, điều SQS không làm được.

Xóa stream ngay sau khi làm xong, vì Kinesis tính tiền theo giờ kể cả khi không có dữ liệu.

## Nguồn

- [SQS: quota message](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-messages.html), [visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html), [long polling](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-short-and-long-polling.html)
- [SQS: dead-letter queue](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html), [loại queue](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-queue-types.html), [fair queue](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-fair-queues.html), [quyền KMS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-key-management.html)
- [Lambda đọc SQS: xử lý lỗi và partial batch](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html), [cấu hình](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html)
- [SNS: retry](https://docs.aws.amazon.com/sns/latest/dg/sns-message-delivery-retries.html), [filter](https://docs.aws.amazon.com/sns/latest/dg/sns-message-filtering.html), [thứ tự trong FIFO topic](https://docs.aws.amazon.com/sns/latest/dg/fifo-topic-message-ordering.html), [message lớn](https://docs.aws.amazon.com/sns/latest/dg/large-message-payloads.html)
- [Kinesis: quota](https://docs.aws.amazon.com/streams/latest/dev/service-sizes-and-limits.html), [enhanced fan-out](https://docs.aws.amazon.com/streams/latest/dev/enhanced-consumers.html), [chế độ capacity](https://docs.aws.amazon.com/streams/latest/dev/how-do-i-size-a-stream.html)
- [Firehose là gì](https://docs.aws.amazon.com/firehose/latest/dev/what-is-this-service.html)
- [S3 Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/EventNotifications.html)
- [Chọn SQS, SNS hay EventBridge](https://docs.aws.amazon.com/decision-guides/latest/decision-guides/sns-or-sqs-or-eventbridge.html)

Trước: [15 · AWS Storage Extras](../15-aws-storage-extras/README.md) · Tiếp theo: [17 · Containers on AWS](../17-containers-on-aws/README.md)
