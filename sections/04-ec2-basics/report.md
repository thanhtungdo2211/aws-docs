# 04 · EC2 Basics · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 25–28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

EC2 là máy ảo thuê theo giờ hoặc giây. Section này xoay quanh ba quyết định:

1. **Loại máy nào?** Xem workload nghẽn ở CPU, RAM, ổ đĩa hay GPU.
2. **Ai được kết nối?** Security group.
3. **Trả tiền kiểu nào?** Workload có ổn định không, và có chịu được việc bị ngắt không.

Câu hỏi thứ ba xuất hiện nhiều nhất trong đề.

## 2. Kiến thức cần hiểu

### 2.1 User data (tr. 4)

- Script chạy bằng quyền **root**, mặc định **chỉ một lần** ở lần khởi động đầu tiên.
- Dùng để cài gói, tải cấu hình, khởi động service.
- **Ngoài slide:** tối đa 16 KB. Xem lỗi ở `/var/log/cloud-init-output.log`. Không đặt secret trong user data, vì process trên máy đọc được qua metadata.

### 2.2 Đọc tên instance (tr. 6–11)

`m5.2xlarge` = họ `m`, thế hệ `5`, kích thước `2xlarge`.

| Nhóm | Họ thường gặp | Từ khóa trong đề |
|---|---|---|
| General Purpose | T, M | Web server, cân bằng, dev/test |
| Compute Optimized | C | Batch, transcoding, HPC, game server |
| Memory Optimized | R, X | Database lớn, cache, xử lý in-memory |
| Storage Optimized | I, D | OLTP tần suất cao, đọc ghi tuần tự trên đĩa cục bộ |
| Accelerated Computing | G, P, Inf, Trn | GPU, train và chạy model |
| HPC Optimized | Hpc | Mô phỏng khoa học, tính toán hiệu năng cao |

**Ngoài slide:**

- Hậu tố sau số thế hệ: `g` là Graviton (ARM), `d` là có NVMe cục bộ, `n` là mạng mạnh hơn. Ví dụ `c5d` trong bảng tr. 11 có 1 × 400 NVMe SSD.
- Đừng nhầm: `g` **đứng đầu** (`g5`) là họ GPU, `g` **đứng sau** (`m7g`) là chip ARM. Docker image phải build cho `arm64` thì mới chạy trên Graviton.
- Họ T dùng CPU credit. Chạy CPU cao liên tục sẽ bị giới hạn về mức nền hoặc phát sinh thêm phí.

### 2.3 Security group (tr. 12–17)

- Chỉ có rule **allow**, không có deny. Muốn chặn một IP cụ thể thì dùng network ACL.
- Mặc định: chặn toàn bộ inbound, cho phép toàn bộ outbound.
- Nguồn của rule có thể là dải IP hoặc **một security group khác**.
- Một security group gắn được cho nhiều máy, một máy gắn được nhiều security group.
- Nằm bên ngoài máy: traffic bị chặn thì hệ điều hành không hề thấy.
- **Ngoài slide:** security group là **stateful**. Request vào được phép thì response tự động ra được, bất kể rule outbound.

Tham chiếu security group (tr. 16) là mẫu quan trọng nhất. Rule "cho phép từ `sg-worker`" vẫn đúng khi worker tăng, giảm hoặc đổi IP.

| Triệu chứng | Nghi ngờ trước |
|---|---|
| **Timeout** | Security group; sau đó là route table, network ACL |
| **Connection refused** | Đã tới máy, nhưng ứng dụng chưa chạy hoặc sai cổng |

| Cổng | Dịch vụ | Cổng | Dịch vụ |
|---|---|---|---|
| 22 | SSH, SFTP | 3389 | RDP |
| 21 | FTP | 5432 | PostgreSQL |
| 80 | HTTP | 6379 | Redis |
| 443 | HTTPS | 9200 | OpenSearch tự vận hành |

Cột cổng 5432, 6379, 9200 nằm ngoài slide nhưng bạn dùng hằng ngày.

### 2.4 Vào máy (tr. 18–23)

| Cách | Cần cổng 22 | Cần quản lý key |
|---|---|---|
| SSH, PuTTY | Có | Có |
| EC2 Instance Connect | Có | Không; AWS đẩy key tạm thời |
| SSM Session Manager (**ngoài slide**) | Không | Không; dùng IAM và lưu được lịch sử |

Đề nói "không mở cổng inbound", "không quản lý SSH key" → Session Manager.

### 2.5 Các cách trả tiền (tr. 24–33)

| Cách mua | Giảm giá (slide) | Cam kết | Chọn khi |
|---|---|---|---|
| On-Demand | 0% | Không | Ngắn hạn, khó đoán, không được ngắt |
| Reserved Instance | Đến 72% | 1 hoặc 3 năm, theo cấu hình | Tải ổn định, ví dụ database |
| Convertible RI | Đến 66% | 1 hoặc 3 năm | Ổn định nhưng có thể đổi họ máy |
| EC2 Instance Savings Plan | Đến 72% | $/giờ, một họ máy, một Region; đổi tự do kích thước, hệ điều hành, tenancy | Biết chắc họ máy |
| Compute Savings Plan (**ngoài slide**) | Đến 66% | $/giờ | Muốn đổi họ, Region, hoặc dùng cả Fargate và Lambda |
| Spot | Đến 90% | Không | Chịu được ngắt giữa chừng |
| Dedicated Host | Đắt nhất | Theo giờ hoặc đặt trước | License theo socket hoặc core (BYOL), quy định tuân thủ |
| Dedicated Instance | — | Không | Chỉ cần phần cứng không dùng chung với khách khác |
| Capacity Reservation | 0% | Không | Phải chắc chắn có máy trong một AZ |

```mermaid
flowchart TD
  a{"Chịu được bị<br/>ngắt giữa chừng?"} -->|"Có"| spot["Spot"]
  a -->|"Không"| b{"License theo socket,<br/>core?"}
  b -->|"Có"| host["Dedicated Host"]
  b -->|"Không"| c{"Chạy đều<br/>1–3 năm?"}
  c -->|"Có"| sp["Savings Plan hoặc<br/>Reserved Instance"]
  c -->|"Không"| d{"Phải chắc chắn<br/>có máy trong AZ?"}
  d -->|"Có"| cr["Capacity Reservation"]
  d -->|"Không"| od["On-Demand"]
```

Thêm từ slide: On-Demand Linux và Windows tính **theo giây** sau phút đầu tiên (tr. 25). Reserved Instance trả **toàn bộ trước** được giảm nhiều nhất, và bán lại được trên Marketplace (tr. 26). Dedicated Instance có thể chung phần cứng với máy khác **cùng tài khoản** (tr. 30).

Bốn điểm dễ nhầm:

- **Giảm giá khác giữ chỗ.** Savings Plan và Regional RI chỉ giảm giá. Zonal RI và Capacity Reservation mới giữ chỗ.
- **Capacity Reservation tính tiền cả khi không chạy máy.** Kết hợp với Savings Plan hoặc Regional RI để được giảm giá.
- **Dedicated Host** cho thấy socket, core và kiểm soát vị trí đặt máy. **Dedicated Instance** thì không.
- Phần dùng vượt cam kết của Savings Plan tính theo giá On-Demand.

### 2.6 Spot (tr. 28, 34–37)

- Có cảnh báo khoảng **2 phút** trước khi máy bị stop hoặc terminate.
- **One-time**: bị ngắt là hết. **Persistent**: tự yêu cầu máy lại khi có capacity.
- Thứ tự dừng hẳn: **hủy Spot request trước, terminate máy sau**. Làm ngược lại với persistent request thì AWS lại mở máy mới.
- Hủy request không tự terminate máy đang chạy.

Spot Fleet = Spot + On-Demand tùy chọn, lấy từ nhiều launch pool. Fleet ngừng thêm máy khi đủ capacity mục tiêu hoặc chạm chi phí tối đa (tr. 37):

| Chiến lược | Ý nghĩa |
|---|---|
| `lowestPrice` | Pool rẻ nhất; dễ bị ngắt hơn |
| `diversified` | Rải đều các pool; hợp workload dài |
| `capacityOptimized` | Pool nhiều capacity nhất; ít bị ngắt |
| `priceCapacityOptimized` | Xét capacity trước, giá sau. **Khuyến nghị mặc định** |

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| Mất Spot khi giá vượt max price | Giá Spot nay thay đổi chậm. Lý do ngắt chính là AWS cần lại capacity. Nếu đặt max price, máy bị ngắt thường xuyên hơn | Đáp án đúng vẫn là "chịu được ngắt" |
| `lowestPrice` hợp tối ưu chi phí | Tài liệu ghi rõ là không khuyến nghị | Ưu tiên `priceCapacityOptimized` |
| Instance Connect chỉ sẵn trên Amazon Linux 2 | Có sẵn trên AL2023 bản chuẩn, Ubuntu và macOS đời mới. Có Endpoint cho máy không có public IP | Vẫn nhớ: Instance Connect thường cần cổng 22 |
| Security group khóa theo Region và VPC | Có thể liên kết với nhiều VPC **trong cùng Region** | Vẫn khóa theo Region |
| Khóa học dùng `t2.micro` | Có nhiều thế hệ mới hơn | Tên máy cụ thể hiếm khi là trọng tâm |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Chọn máy theo điểm nghẽn

| Workload | Nghẽn ở đâu | Bắt đầu với |
|---|---|---|
| FastAPI, LangGraph agent, LLM gateway gọi model qua API | Chờ mạng; CPU thấp | M nhỏ, hoặc T nếu tải nhẹ |
| Worker parse PDF, Excel, OCR bằng CPU | CPU | C |
| OpenSearch, PostgreSQL, Redis tự vận hành | RAM, sau đó là đĩa | R |
| Tự host LLM, embedding, reranker | VRAM | G |
| Train, fine-tune lớn | Nhiều GPU, mạng giữa các máy | P |

Agent gọi LLM qua API dành phần lớn thời gian để chờ. Tăng số request đồng thời bằng async sẽ hiệu quả hơn là tăng số vCPU. Đừng thuê GPU khi model không chạy trên máy của bạn.

### 4.2 Security group cho hệ thống RAG

```mermaid
flowchart LR
  net["Internet"] -->|"443"| alb["sg-alb"]
  alb -->|"8000"| api["sg-agent-api"]
  api -->|"5432"| pg["sg-postgres"]
  api -->|"6379"| rd["sg-redis"]
  api -->|"9200"| os["sg-opensearch"]
  wk["sg-worker<br/>không có inbound"] --> pg
  wk --> rd
  wk --> os
```

- `sg-postgres` chỉ nhận 5432 từ `sg-agent-api` và `sg-worker`. Không dùng `0.0.0.0/0`.
- `sg-worker` **không cần inbound nào**, vì worker chủ động kéo job từ SQS hoặc Redis.
- Redis và OpenSearch mở ra Internet là lỗi rất phổ biến. Trong Docker Compose, `ports: "6379:6379"` bind lên mọi interface; khi đó security group là lớp chặn cuối.
- Sandbox chạy tool của agent: siết cả **outbound**. Mặc định mở toàn bộ outbound nghĩa là dữ liệu có thể bị gửi ra ngoài. Lưu ý security group **không** chặn được địa chỉ metadata; phải chặn trong máy hoặc tắt IMDS.

### 4.3 Worker trên Spot

Worker lấy job từ queue là workload hợp Spot, **nếu** job làm lại được.

| Job | Spot? | Lý do |
|---|---|---|
| Parse một file, embedding theo lô, chạy eval offline | Có | Ngắn, chạy lại được |
| Training có checkpoint lên S3 | Có | Tiếp tục từ checkpoint |
| Training vài giờ không có checkpoint | Không | Bị ngắt là mất toàn bộ |
| Celery beat, Redis broker, PostgreSQL | Không | Chỉ có một bản hoặc giữ trạng thái |
| Agent API đang stream cho người dùng | On-Demand làm nền, Spot cho phần tăng thêm | Ngắt giữa câu trả lời |

Điều kiện để an toàn:

1. **Ack sau khi xong.** Celery đặt `acks_late=True`; SQS chỉ `DeleteMessage` khi job thành công.
2. **Idempotent.** Job có thể chạy hai lần, nên ghi kết quả theo khóa cố định (`job_id`) và kiểm tra trước khi gọi LLM để khỏi trả tiền hai lần.
3. **Visibility timeout dài hơn thời gian chạy job.** Đánh đổi: đặt quá dài thì khi máy chết, job phải chờ hết timeout mới được giao lại.
4. **Phản ứng trong 2 phút.** Nhận cảnh báo, ngừng nhận job mới, lưu checkpoint, trả job đang dở về queue. Với SQS, gọi `ChangeMessageVisibility` về 0.

Kiểm tra cảnh báo từ trong máy (trả 404 khi chưa có cảnh báo):

```bash
TOKEN=$(curl -sX PUT "http://169.254.169.254/latest/api/token" \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 21600")
curl -s -o /dev/null -w '%{http_code}\n' \
  -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/spot/instance-action
```

### 4.4 Phối hợp các cách mua

Ví dụ hệ thống có agent API 24/7, worker theo giờ hành chính và training cuối tuần:

- API, broker, database: **Savings Plan** cho mức nền. Chọn Compute Savings Plan nếu có thể chuyển sang Fargate hoặc Lambda.
- Worker: **Spot**, rải nhiều loại máy và nhiều AZ, `priceCapacityOptimized`.
- GPU suy luận phải luôn có máy: On-Demand kèm **Capacity Reservation**.
- Fine-tune vài ngày theo lịch: **Capacity Blocks for ML** (ngoài slide), đặt trước GPU cho một khoảng thời gian.

Chỉ cam kết cho phần tải thấp nhất luôn chạy. Đo vài tuần rồi mới mua.

### 4.5 Bootstrap worker

User data nên ngắn: đăng nhập registry bằng **role**, kéo image theo tag cố định, chạy container. Nếu cài đặt lâu, hãy đóng sẵn vào AMI ([section 6](../06-ec2-instance-storage/report.md)). Với Spot, máy khởi động càng nhanh thì phục hồi càng nhanh.

### 4.6 EC2, Fargate hay Lambda

Hệ thống AI thực tế thường dùng cả ba. Chọn theo **thời gian chạy, GPU, và job chờ mạng hay dùng CPU**.

| | Lambda (mặc định) | ECS Fargate | EC2 |
|---|---|---|---|
| Bạn quản lý | Code | Container | Cả hệ điều hành |
| Thời gian chạy | Có giới hạn (xem ghi chú) | Không giới hạn | Không giới hạn |
| GPU | Không | Không | **Có** |
| RAM tối đa | 10 GB | Theo task size | Theo loại máy |
| Nhiều job trong một process | Không, mỗi môi trường xử lý một lần gọi | Có | Có |
| Báo trước khi dừng | Không; tự theo dõi thời gian còn lại | `SIGTERM`, tối đa 120 giây | Spot: khoảng 2 phút |
| Khi rảnh | Không tốn tiền chạy | Trả tiền theo task đang chạy | Trả tiền theo máy đang chạy |

> **Lambda Managed Instances** là chế độ riêng, chạy hàm trên EC2 do AWS quản lý: có GPU họ G (từ 11/2026), xử lý nhiều lần gọi trong một môi trường, và chạy tới 90 phút với lời gọi bất đồng bộ. Đề thi hiện chưa hỏi; bảng trên nói về Lambda thông thường.
>
> **Giới hạn thời gian của Lambda:** tài liệu AWS hiện ghi **30 phút**. Slide và phần lớn đề thi vẫn dùng mốc cũ **15 phút**. Khi đề nói "job chạy 20 phút" và có đáp án Lambda, đọc các ràng buộc còn lại thay vì chỉ nhớ một con số.

Áp vào từng loại workload:

| Workload | Chọn | Vì sao |
|---|---|---|
| Parse một tài liệu, vài phút, tải lúc có lúc không | Lambda + SQS | Không trả tiền lúc rảnh, tự mở rộng |
| Worker chờ LLM, OCR; mỗi process giữ 10 job cùng lúc | Fargate | Nhiều job chia nhau một process trong lúc chờ mạng. Với Lambda thông thường, mỗi job tự trả tiền cho thời gian chờ của nó |
| Vòng lặp CDC đọc thay đổi mỗi 15 giây | Fargate, luôn một task | Chạy liên tục, giữ kết nối và con trỏ vị trí |
| Batch gợi ý chạy ban đêm | EventBridge Scheduler → ECS RunTask | Chạy một lần rồi thoát, không cần service thường trực |
| Dò bố cục trang, VLM, embedding tự host | EC2 họ G, hoặc GPU on-premises | Cần GPU |

**Ngoài slide:** muốn chạy container GPU mà không tự quản lý máy, có thể xem ECS Managed Instances. Đề SAA thường chỉ hỏi "ECS trên EC2 với GPU".

### 4.7 Security group khi chạy Fargate và Lambda

- Mỗi Fargate task có **card mạng và security group riêng**. Quy tắc tham chiếu security group ở 4.2 áp dụng y hệt.
- Lambda không gắn VPC thì **không có security group**, và không vào được database trong private subnet.

| Security group | Inbound cần mở | Từ |
|---|---|---|
| `sg-alb` | 443 | Client, hoặc backend nếu là ALB nội bộ |
| `sg-ai-api` | Cổng container, ví dụ 8000 | `sg-alb` |
| `sg-worker` | Không có | — |
| `sg-mysql` | 3306 | `sg-ai-api`, `sg-worker` |
| `sg-redis` | 6379 | `sg-ai-api`, và `sg-worker` nếu worker dùng Redis làm broker hoặc cache |
| `sg-search` | 443 với OpenSearch Service, 9200 nếu tự vận hành | `sg-ai-api`, `sg-worker` |

Quy trình gỡ lỗi khi worker không kết nối được:

1. **Timeout** → security group của **đích** có cho phép security group của worker không? Rồi mới tới route table, network ACL.
2. **Connection refused** → đúng host và cổng chưa, service đã chạy chưa?
3. **403 hoặc AccessDenied** → mạng đã thông. Xem IAM role và access policy.
4. **Name or service not known** → DNS, chưa liên quan security group.

### 4.8 Batch ban đêm có nên dùng Spot?

Batch tạo gợi ý chạy trong cửa sổ 0:00–6:00: đọc vector, xếp hạng, ghi một **thế hệ dữ liệu mới**, kiểm tra, rồi mới đổi con trỏ sang thế hệ đó.

- **Về tính đúng đắn: an toàn.** Bị ngắt giữa chừng thì con trỏ chưa đổi, người dùng vẫn thấy dữ liệu cũ nhưng nhất quán.
- **Về thời hạn: tùy.** Phải chạy lại từ đầu. Batch 1 giờ trong cửa sổ 6 giờ thì còn chỗ thử lại. Batch 5 giờ thì không.

Kết luận: dùng Spot khi `thời gian chạy × số lần thử` vẫn nằm gọn trong cửa sổ, hoặc khi đã chia batch thành nhiều phần có checkpoint. Nếu không, dùng On-Demand hoặc Fargate thường.

Mẫu **ghi thế hệ mới rồi đổi con trỏ** đáng nhớ: nó biến một job dài dễ hỏng thành một thay đổi nguyên tử.

### 4.9 GPU: tự host hay gọi API

```text
chi phí mỗi tài liệu = giá máy mỗi giờ ÷ số tài liệu xử lý thật mỗi giờ
```

Mẫu số là số tài liệu **thật**, không phải công suất tối đa. Máy GPU rảnh 90% thời gian có chi phí mỗi tài liệu gấp 10 lần lúc đầy tải. Vì vậy:

- Tải thấp hoặc thất thường → gọi API theo lượng dùng.
- Tải đều và cao, hoặc dữ liệu không được rời hạ tầng → GPU riêng, mua Savings Plan sau khi đo.
- Tải theo lô → gom tài liệu vào queue, bật máy GPU theo queue, xử lý xong thì tắt.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Batch, chịu lỗi, thời gian linh hoạt, rẻ nhất | Spot |
| Database chạy liên tục 1–3 năm | Reserved Instance hoặc Savings Plan |
| Cam kết chi tiêu, dùng cả Fargate và Lambda | Compute Savings Plan |
| License theo socket, core; BYOL | Dedicated Host |
| Bảo đảm capacity trong một AZ, thời gian ngắn | On-Demand Capacity Reservation |
| Không được ngắt, không đoán trước, không cam kết | On-Demand |
| Timeout khi kết nối | Security group |
| Chỉ cho tầng web gọi database | Rule tham chiếu security group |
| Chặn một IP cụ thể | Network ACL, không phải security group |
| Vào máy mà không mở cổng 22 | SSM Session Manager |
| Container, không muốn quản lý server | Fargate |
| Container cần GPU | ECS trên EC2 (họ G, P) |
| Tải thất thường, xử lý ngắn theo sự kiện | Lambda |

## 6. Câu hỏi luyện tập

**Câu 1.** Hệ thống xử lý ảnh ban đêm, mỗi ảnh độc lập, bị ngắt thì xử lý lại được. Rẻ nhất?

- A. Reserved Instance 3 năm
- B. Spot Instance
- C. On-Demand
- D. Dedicated Host

<details><summary>Đáp án</summary>

**B.** Đủ ba tín hiệu: độc lập, làm lại được, thời gian linh hoạt. A lãng phí vì máy chỉ chạy ban đêm.

</details>

**Câu 2.** Phần mềm cũ có license tính theo số socket vật lý. Chọn gì?

- A. Dedicated Instance
- B. Capacity Reservation
- C. Zonal Reserved Instance
- D. Dedicated Host

<details><summary>Đáp án</summary>

**D.** Chỉ Dedicated Host cho thấy socket và core. A cô lập phần cứng nhưng không cho kiểm soát ở mức này.

</details>

**Câu 3.** Sự kiện kéo dài 3 ngày cần chắc chắn khởi động được 20 máy trong `ap-southeast-1a`. Không muốn cam kết dài hạn.

- A. On-Demand Capacity Reservation
- B. Compute Savings Plan
- C. Regional Reserved Instance
- D. Spot Fleet

<details><summary>Đáp án</summary>

**A.** B và C giảm giá nhưng không giữ chỗ, lại phải cam kết ít nhất 1 năm. D không bảo đảm capacity.

</details>

**Câu 4.** `curl` tới EC2 bị timeout. Ứng dụng đang chạy và `curl localhost` trên máy thành công. Kiểm tra gì trước?

- A. IAM role của EC2 đã có quyền nhận request chưa
- B. Loại instance
- C. Rule inbound của security group
- D. User data

<details><summary>Đáp án</summary>

**C.** Timeout nghĩa là gói tin không tới. Nếu là "connection refused" thì mới nghi ứng dụng. IAM role không quyết định ai được kết nối tới cổng của máy.

</details>

**Câu 5.** Chỉ worker trong Auto Scaling group được gọi PostgreSQL trên EC2. IP của worker đổi liên tục.

- A. Cho phép 5432 từ `0.0.0.0/0` và đặt mật khẩu mạnh
- B. Cho phép 5432 từ security group của worker
- C. Dùng script cập nhật danh sách IP mỗi phút
- D. Gắn Elastic IP cho từng worker

<details><summary>Đáp án</summary>

**B.** Rule theo danh tính nhóm, không phụ thuộc IP. C và D chạy được nhưng nhiều việc vận hành và dễ lỗi.

</details>

**Câu 6.** Bạn terminate các máy Spot thuộc persistent request, vài phút sau máy mới lại xuất hiện. Phải làm gì?

- A. Hủy Spot request, rồi terminate máy
- B. Terminate lại nhiều lần
- C. Giảm max price về 0
- D. Xóa AMI

<details><summary>Đáp án</summary>

**A.** Persistent request còn hiệu lực sẽ xin máy mới. Hủy request không tự dừng máy đang chạy nên cần cả hai bước.

</details>

**Câu 7.** Công ty dùng EC2 và sẽ chuyển dần sang Fargate, Lambda trong 3 năm tới. Muốn giảm giá suốt quá trình.

- A. Standard Reserved Instance
- B. EC2 Instance Savings Plan
- C. Compute Savings Plan
- D. Convertible Reserved Instance

<details><summary>Đáp án</summary>

**C.** Đây là lựa chọn duy nhất áp dụng cho cả EC2, Fargate và Lambda. B giảm nhiều hơn nhưng khóa theo họ máy và Region.

</details>

**Câu 8.** Security group cho phép inbound 443 và không có rule outbound nào. Client gọi HTTPS tới máy thì sao?

- A. Request vào được nhưng response bị chặn
- B. Cả request và response đều qua
- C. Request bị chặn
- D. Chỉ hoạt động nếu network ACL là stateful

<details><summary>Đáp án</summary>

**B.** Security group là stateful nên response được phép ra. Tuy vậy máy không thể tự mở kết nối mới ra ngoài.

</details>

**Câu 9.** Worker đọc SQS trên Spot. Thỉnh thoảng job biến mất khi máy bị thu hồi. Code gọi `DeleteMessage` ngay sau khi nhận. Sửa thế nào?

- A. Tăng kích thước instance
- B. Chuyển sang Dedicated Instance
- C. Giảm số worker trên mỗi máy để từng job chạy nhanh hơn
- D. Chỉ xóa message sau khi xử lý xong, và làm job idempotent

<details><summary>Đáp án</summary>

**D.** Message chưa xóa sẽ hiện lại sau visibility timeout. Cần idempotent vì job có thể chạy lại.

</details>

**Câu 10.** User data cài phần mềm. Bạn sửa user data, stop rồi start máy, nhưng thay đổi không chạy. Vì sao?

- A. User data mặc định chỉ chạy ở lần khởi động đầu tiên
- B. User data chỉ chạy trên Windows
- C. Thiếu quyền root
- D. Security group chặn máy đọc lại user data từ metadata

<details><summary>Đáp án</summary>

**A.** Tạo máy mới, hoặc cấu hình cloud-init để chạy ở mỗi lần khởi động. Script vốn đã chạy bằng root.

</details>

**Câu 11.** Spot Fleet chạy ETL cần cân bằng giữa chi phí thấp và ít bị ngắt. Chiến lược nào?

- A. `lowestPrice` với một loại máy rẻ nhất trong một AZ
- B. `priceCapacityOptimized` với nhiều loại máy và AZ
- C. `diversified` với một AZ
- D. Chỉ dùng On-Demand

<details><summary>Đáp án</summary>

**B.** Fleet cần nhiều pool để có lựa chọn. Một loại máy trong một AZ chỉ là một pool.

</details>

**Câu 12.** Agent service gọi LLM qua API bên ngoài. CPU 8%, RAM 30%, nhưng request phải xếp hàng. Bước hợp lý đầu tiên?

- A. Chuyển sang họ P để GPU xử lý các lời gọi LLM nhanh hơn, giữ nguyên số request đồng thời
- B. Chuyển sang họ I
- C. Tăng số request đồng thời (async, thêm worker process) trong giới hạn rate limit của provider
- D. Mua Dedicated Host

<details><summary>Đáp án</summary>

**C.** Điểm nghẽn là thời gian chờ mạng và mức đồng thời, không phải phần cứng. Câu này thiên về thực tế công việc hơn là đề thi.

</details>

**Câu 13.** Service chạy container suy luận cần GPU. Đội muốn dùng ECS. Launch type nào?

- A. Fargate
- B. Fargate Spot
- C. EC2, dùng instance họ G
- D. Lambda container image

<details><summary>Đáp án</summary>

**C.** Fargate không hỗ trợ GPU, còn Lambda không phải launch type của ECS. ECS vẫn điều phối container, còn máy bên dưới là EC2 có GPU.

</details>

**Câu 14.** Mỗi khi có file lên S3 cần xử lý 2 phút. Có ngày không có file nào, có ngày 5.000 file. Ít vận hành và rẻ nhất khi rảnh?

- A. Lambda nhận job qua SQS
- B. EC2 On-Demand chạy 24/7
- C. Dedicated Host
- D. Reserved Instance cho mức cao nhất

<details><summary>Đáp án</summary>

**A.** Không trả tiền chạy khi rảnh, SQS giữ lại phần vượt quá. B và D trả tiền cho máy rảnh.

</details>

**Câu 15.** Fargate worker báo `connection timed out` khi gọi Redis. Redis đang chạy, service khác dùng bình thường. Nguyên nhân nhiều khả năng nhất?

- A. IAM role của worker chưa có quyền kết nối tới ElastiCache
- B. Security group của Redis chưa cho phép security group của worker
- C. Worker cần Elastic IP
- D. Redis đã hết bộ nhớ

<details><summary>Đáp án</summary>

**B.** Service khác dùng được nên Redis và cổng đều ổn. Thiếu quyền IAM cho lỗi từ chối, không phải timeout.

</details>

**Câu 16.** Batch 5 giờ, không có checkpoint, phải xong trước 6:00 sáng và bắt đầu lúc 0:00. Chọn gì?

- A. Spot với `lowestPrice`
- B. Spot persistent request
- C. Hai Spot Instance chạy song song cùng một job
- D. On-Demand

<details><summary>Đáp án</summary>

**D.** Bị ngắt một lần là trễ hạn. Muốn dùng Spot thì phải chia nhỏ job và có checkpoint trước.

</details>

**Câu 17.** Công ty chạy 24/7: API trên Fargate, vài Lambda và một EC2. Muốn một cam kết giảm giá áp dụng cho cả ba.

- A. Zonal Reserved Instance
- B. EC2 Instance Savings Plan
- C. Capacity Reservation
- D. Compute Savings Plan

<details><summary>Đáp án</summary>

**D.** Chỉ Compute Savings Plan áp dụng cho EC2, Fargate và Lambda.

</details>

### Luyện thêm

**Câu 18.** Hôm qua SSH vào EC2 bình thường. Hôm nay bạn làm việc ở quán cà phê và bị timeout. Rule cổng 22 chỉ cho phép IP văn phòng. Nguyên nhân?

- A. Key pair hết hạn
- B. IP nguồn của bạn đã đổi, không khớp rule
- C. EC2 hết CPU credit
- D. User data chạy lại và ghi đè cấu hình SSH của máy

<details><summary>Đáp án</summary>

**B.** Security group chặn nên bị timeout. Dùng Session Manager để khỏi phụ thuộc IP.

</details>

**Câu 19.** Database in-memory cần 500 GB RAM. Họ máy nào?

- A. C
- B. T
- C. D
- D. R hoặc X

<details><summary>Đáp án</summary>

**D.** Memory Optimized. C dành cho CPU, D dành cho đĩa cục bộ dung lượng lớn.

</details>

**Câu 20.** Hệ thống chuyển mã video dùng 100% CPU suốt thời gian chạy. Đang dùng họ T và hiệu năng tụt sau vài phút.

- A. Chuyển sang họ C
- B. Tăng dung lượng EBS
- C. Thêm Elastic IP
- D. Chuyển sang họ R

<details><summary>Đáp án</summary>

**A.** Họ T bị giới hạn khi hết CPU credit. Việc nặng CPU liên tục hợp với Compute Optimized.

</details>

**Câu 21.** Chắc chắn dùng cùng một loại máy trong 3 năm và muốn giảm giá nhiều nhất với Reserved Instance.

- A. 1 năm, trả hằng tháng
- B. 3 năm, trả hằng tháng
- C. 3 năm, trả toàn bộ trước
- D. Convertible 1 năm, trả một phần trước

<details><summary>Đáp án</summary>

**C.** Cam kết dài hơn và trả trước nhiều hơn thì giảm nhiều hơn.

</details>

**Câu 22.** Quy định yêu cầu máy không chạy chung phần cứng với **khách hàng khác**. Không có yêu cầu về license hay vị trí đặt máy.

- A. Dedicated Instance
- B. Dedicated Host
- C. Spot Instance
- D. Capacity Reservation

<details><summary>Đáp án</summary>

**A.** Đáp ứng đúng yêu cầu mà không phải trả cho cả host. Nếu đề thêm license theo socket thì mới chọn B.

</details>

**Câu 23.** User data cần mật khẩu database lúc khởi động. Cách an toàn?

- A. Ghi mật khẩu thẳng vào user data
- B. Ghi vào tag của instance
- C. Đóng sẵn trong AMI riêng, không chia sẻ công khai
- D. Lưu trong Secrets Manager, máy đọc bằng IAM role

<details><summary>Đáp án</summary>

**D.** User data đọc được từ metadata của máy. AMI thì mọi máy và người được chia sẻ đều đọc được.

</details>

**Câu 24.** Một EC2 gắn hai security group: nhóm 1 cho phép 443 từ mọi nơi, nhóm 2 cho phép 22 từ IP văn phòng. Kết quả?

- A. Chỉ nhóm gắn trước có hiệu lực
- B. Cả hai rule đều có hiệu lực
- C. Bị chặn hết vì mâu thuẫn
- D. Chỉ phần giao của hai nhóm có hiệu lực

<details><summary>Đáp án</summary>

**B.** Các rule được cộng lại. Security group chỉ có allow nên không có mâu thuẫn.

</details>

**Câu 25.** Fine-tune model trên Spot, mỗi lần 6 giờ. Cần không mất kết quả khi máy bị thu hồi. Chọn hai.

- A. Lưu checkpoint định kỳ lên S3
- B. Đặt max price thật cao
- C. Theo dõi cảnh báo ngắt và lưu checkpoint cuối trong 2 phút
- D. Lưu checkpoint ở instance store
- E. Bật sticky session

<details><summary>Đáp án</summary>

**A và C.** B không ngăn được việc AWS cần lại capacity. D mất dữ liệu cùng với máy.

</details>

**Câu 26.** Công ty bắt buộc dùng Reserved Instance 3 năm, nhưng dự kiến đổi họ máy sau một năm.

- A. Standard Reserved Instance
- B. Zonal Reserved Instance loại Standard
- C. Convertible Reserved Instance
- D. Dedicated Host theo giờ

<details><summary>Đáp án</summary>

**C.** Convertible đổi được họ, hệ điều hành và kích thước, đổi lại giảm giá ít hơn Standard.

</details>

**Câu 27.** Kỹ sư cần vào EC2 ở private subnet, không mở cổng inbound, không quản lý SSH key, có lưu lịch sử lệnh.

- A. Bastion host ở public subnet
- B. Gắn Elastic IP cho từng máy
- C. EC2 Instance Connect qua Internet
- D. SSM Session Manager

<details><summary>Đáp án</summary>

**D.** Dùng IAM, không cần cổng 22, ghi log được vào S3 hoặc CloudWatch Logs. Máy cần SSM Agent, role phù hợp và đường tới dịch vụ SSM.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Vì sao timeout và connection refused chỉ tới hai nơi khác nhau
- [ ] Security group stateful nghĩa là gì, và vì sao nên tham chiếu security group thay vì IP
- [ ] Cách mua nào giảm giá, cách nào giữ chỗ, cách nào làm cả hai
- [ ] Dedicated Host khác Dedicated Instance ở đâu
- [ ] Bốn điều kiện để một Celery hoặc SQS worker chạy an toàn trên Spot
- [ ] Vì sao agent gọi LLM qua API không cần GPU
- [ ] Chọn Lambda, Fargate hay EC2 cho từng thành phần của hệ thống bạn đang làm, kèm lý do
- [ ] Vì sao batch "ghi thế hệ mới rồi đổi con trỏ" chịu được việc bị ngắt

## Nguồn

- [Spot interruption: hành vi](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/interruption-behavior.html) và [cảnh báo 2 phút](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-instance-termination-notices.html)
- [Spot best practices](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html) và [allocation strategy](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-fleet-allocation-strategy.html)
- [Các loại Savings Plans](https://docs.aws.amazon.com/savingsplans/latest/userguide/plan-types.html)
- [Phạm vi của Reserved Instance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/reserved-instances-scope.html)
- [Security group là stateful](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)
- [Quota của Lambda](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html) và [GPU trên Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-gpu.html)
- [Khác biệt của task definition trên Fargate](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html) và [Fargate Spot](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-capacity-providers.html)
- [Capacity Blocks for ML](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-capacity-blocks.html)

Trước: [03 · IAM](../03-iam/report.md) · Tiếp theo: [05 · EC2 Associate](../05-ec2-associate/report.md)
