# 07 · High Availability and Scalability · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Chương này ghép hai dịch vụ thành khung của hầu hết hệ thống trên AWS:

- **Elastic Load Balancer (ELB):** một địa chỉ vào, chia tải, bỏ qua máy hỏng.
- **Auto Scaling Group (ASG):** giữ đủ số máy, thêm khi tải tăng, bớt khi tải giảm, thay máy hỏng.

```mermaid
flowchart LR
  c["Client"] -->|"443"| alb["ALB<br/>nhiều AZ"]
  alb --> tg["Target group"]
  tg --> a["Máy hoặc task<br/>AZ-a"]
  tg --> b["Máy hoặc task<br/>AZ-b"]
  asg["ASG hoặc<br/>ECS service"] -.->|"giữ đủ số lượng"| a
  asg -.-> b
```

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| Scale dọc (up/down) | Máy lớn hơn | `m7g.large` → `m7g.xlarge` |
| Scale ngang (out/in) | Nhiều máy hơn | 2 task → 10 task |
| Elasticity | Scale ngang tự động theo tải | ASG với target tracking |
| High availability | Chịu được việc mất một AZ | Ít nhất 2 AZ |

**Scale và HA là hai việc khác nhau.** Mười máy trong một AZ thì chịu tải tốt nhưng không HA.

## 2. Kiến thức cần hiểu

### 2.1 Vì sao dùng load balancer (tr. 7–10, 12)

Chia tải, một DNS duy nhất, health check, kết thúc TLS, giữ phiên bằng cookie, HA qua nhiều AZ, tách mạng công khai khỏi mạng riêng.

Mẫu security group bắt buộc nhớ (tr. 12):

- ALB nhận 80 và 443 từ Internet.
- Ứng dụng chỉ nhận traffic **từ security group của ALB**.

Load balancer có thể **internet-facing** hoặc **internal**. Service AI chỉ phục vụ backend của bạn thì dùng internal.

### 2.2 Chọn loại load balancer (tr. 11–24)

| | ALB | NLB | GWLB |
|---|---|---|---|
| Tầng | 7 (HTTP) | 4 (TCP, UDP, TLS) | 3 (IP) |
| Hiểu | URL, host, header, query | IP và cổng | Gói tin |
| Điểm mạnh | Định tuyến linh hoạt | Độ trễ cực thấp, hàng triệu request/giây | Đưa traffic qua firewall bên thứ ba |
| IP tĩnh | Không, chỉ có DNS | **Có, một IP mỗi AZ**, gắn được Elastic IP | — |
| Target | EC2, IP, ECS, **Lambda** | EC2, IP, **ALB** | EC2, IP |
| Từ khóa trong đề | Microservice, container, path, WebSocket | IP tĩnh, UDP, hiệu năng cực cao | Firewall, IDS/IPS, GENEVE cổng 6081 |

Classic Load Balancer là thế hệ cũ. Trong đề, nó thường là đáp án sai hoặc là thứ cần thay thế.

**Cần cả định tuyến HTTP lẫn IP tĩnh?** Đặt NLB phía trước ALB, vì NLB nhận ALB làm target. Một cách khác là Global Accelerator ([section 14](../14-cloudfront-and-global-accelerator/README.md)).

### 2.3 ALB chi tiết (tr. 14–19)

Ba tầng cấu hình: **listener** (cổng, giao thức) → **rule** (điều kiện) → **target group** (nơi nhận).

```mermaid
flowchart LR
  l80["Listener 80"] -->|"redirect"| l443["Listener 443<br/>chứng chỉ ACM"]
  l443 -->|"/api/*"| t1["Target group API<br/>ECS task"]
  l443 -->|"/images/*"| t2["Target group ảnh<br/>EC2"]
  l443 -->|"mặc định"| t3["Lambda"]
```

- Hỗ trợ HTTP/2 và WebSocket (tr. 14).
- Điều kiện của rule: path, host, header, query string, và cả method, IP nguồn (**ngoài slide**).
- Hành động: chuyển tiếp, redirect (HTTP → HTTPS), trả lời cố định.
- Một ALB phục vụ được nhiều service. Với CLB thì mỗi ứng dụng cần một cái.
- Với ECS trên EC2, ALB hỗ trợ **dynamic port mapping**: nhiều container cùng loại trên một máy. Fargate dùng target kiểu `ip`.
- Target kiểu `ip` phải là IP **private**, gồm cả server on-premises nối qua VPN hoặc Direct Connect (tr. 17–18).
- Target là Lambda thì request HTTP được đổi thành event JSON (tr. 17).
- Health check cấu hình **theo target group**.

**IP của client.** ALB kết thúc kết nối rồi mở kết nối mới, nên ứng dụng chỉ thấy IP của ALB. IP thật nằm trong `X-Forwarded-For`, kèm `X-Forwarded-Port` và `X-Forwarded-Proto`. Client có thể tự gửi header này từ trước, nên chỉ tin phần do ALB của bạn thêm vào.

### 2.4 NLB chi tiết (tr. 20–22)

- Một IP tĩnh mỗi AZ, gắn được Elastic IP. Phù hợp khi đối tác cần allowlist IP **của bạn**.
- Health check hỗ trợ TCP, HTTP, HTTPS.
- **Ngoài slide:** target kiểu instance thấy được IP thật của client. NLB nay gắn được security group, nhưng phải gắn **ngay lúc tạo**; tạo không có thì sau này không thêm được.

### 2.5 Health check (tr. 10)

| Tham số của ALB | Mặc định | Ý nghĩa |
|---|---|---|
| Interval | 30 giây | Khoảng cách giữa hai lần kiểm tra |
| Timeout | 5 giây | Chờ trả lời |
| Unhealthy threshold | 2 | Số lần lỗi liên tiếp để coi là hỏng |
| Healthy threshold | 5 | Số lần tốt để quay lại |
| Mã thành công | 200 | Đổi được, ví dụ `200-299` |

Với mặc định, mất khoảng 30–60 giây để phát hiện một máy hỏng.

**Ngoài slide, fail open:** nếu **mọi** target đều hỏng, ALB gửi request tới tất cả thay vì trả lỗi ngay.

### 2.6 Sticky session (tr. 25–26)

Cùng một client luôn tới cùng một target. ALB và CLB dùng cookie; NLB cũng hỗ trợ, nhưng không dùng cookie.

| Loại | Cookie | Do ai tạo |
|---|---|---|
| Application-based, tùy biến | Tên bạn đặt | Ứng dụng |
| Application-based, của ALB | `AWSALBAPP` | ALB |
| Duration-based | `AWSALB` (ALB), `AWSELB` (CLB) | Load balancer |

Đánh đổi: tải có thể lệch, và máy chết là mất phiên. Cách bền hơn là lưu phiên ở ElastiCache hoặc DynamoDB để ứng dụng **không trạng thái**.

### 2.7 Cross-zone load balancing (tr. 27–28)

Ví dụ trong slide: AZ-1 có 2 máy, AZ-2 có 8 máy, mỗi AZ nhận 50% traffic.

```mermaid
flowchart LR
  subgraph OFF["Tắt cross-zone"]
    direction LR
    x1["Node AZ-1: 50%"] --> x2["2 máy<br/>25% mỗi máy"]
    x3["Node AZ-2: 50%"] --> x4["8 máy<br/>6,25% mỗi máy"]
  end
  subgraph ON["Bật cross-zone"]
    direction LR
    y1["Node AZ-1: 50%"] --> y2["10 máy ở cả hai AZ<br/>10% mỗi máy"]
    y3["Node AZ-2: 50%"] --> y2
  end
```

| | Mỗi máy ở AZ-1 | Mỗi máy ở AZ-2 |
|---|---|---|
| Bật | 10% | 10% |
| Tắt | **25%** | 6,25% |

| | Mặc định | Phí truyền dữ liệu giữa AZ |
|---|---|---|
| ALB | **Bật** | Không |
| NLB, GWLB | **Tắt** | Có, nếu bật |
| CLB | Tắt (tạo bằng Console thì bật sẵn) | Không |

### 2.8 TLS và SNI (tr. 29–32)

- Chứng chỉ gắn vào load balancer, quản lý bằng **ACM**. TLS kết thúc ở load balancer.
- **SNI**: client nói tên miền muốn tới ngay khi bắt tay TLS, nên một listener phục vụ nhiều chứng chỉ.
- Chứng chỉ lấy từ ACM hoặc tự tải lên. **Security policy** của listener quy định phiên bản TLS và bộ mã hóa được dùng, cần khi phải hỗ trợ client cũ (tr. 30).
- ALB và NLB hỗ trợ SNI. CLB chỉ một chứng chỉ, nhiều tên miền thì phải dùng nhiều CLB.

### 2.9 Connection draining (tr. 33)

- Tên gọi: *Connection Draining* ở CLB, **Deregistration Delay** ở ALB và NLB.
- Máy đang bị gỡ sẽ không nhận request mới nhưng được làm nốt request cũ.
- 0–3.600 giây, mặc định **300**. Đặt 0 để tắt.
- Request ngắn → đặt thấp để deploy nhanh. Request dài → đặt cao hơn thời gian request dài nhất.

### 2.10 Auto Scaling Group (tr. 34–37)

- `min ≤ desired ≤ max`. ASG luôn cố đưa số máy về `desired`.
- Miễn phí; chỉ trả tiền cho tài nguyên bên dưới.
- **Launch template** chứa AMI, loại máy, user data, EBS, security group, key pair, IAM role. Launch configuration đã cũ.
- Tự đăng ký máy mới vào load balancer, tự thay máy hỏng.

**Bẫy hay thi:** ASG mặc định chỉ xem **EC2 status check**. Máy còn chạy nhưng ứng dụng đã treo thì ASG không biết. Phải **bật ELB health check** cho ASG, và đặt grace period đủ dài để ứng dụng khởi động.

### 2.11 Chính sách scale (tr. 38–41)

| Chính sách | Cách hoạt động | Từ khóa trong đề |
|---|---|---|
| **Target tracking** | Giữ một chỉ số quanh mức đích | "Giữ CPU quanh 40%", "đơn giản nhất" |
| Step | Vượt ngưỡng nhiều thì thêm nhiều | "Thêm số máy khác nhau theo mức độ" |
| Simple | Một alarm, một hành động, chờ cooldown | Cách cũ |
| **Scheduled** | Theo lịch | "Mỗi thứ Sáu lúc 17:00" |
| **Predictive** | Dự báo từ lịch sử, tăng trước | "Chu kỳ lặp lại", "khởi động lâu" |

Kết hợp được nhiều chính sách. Khi có nhiều target tracking, chỉ cần **một** chính sách muốn tăng là tăng, nhưng phải **tất cả** đồng ý mới giảm.

Chỉ số tốt phải **tỉ lệ với số máy**: thêm máy thì chỉ số giảm.

| Chỉ số | Hợp khi |
|---|---|
| `CPUUtilization` | Việc nặng CPU |
| `RequestCountPerTarget` | Các request tốn công tương đương |
| Network In/Out | Nghẽn mạng |
| Tùy biến, ví dụ backlog mỗi worker | Worker đọc queue |

**Ngoài slide:** tổng `RequestCount` của ALB và số message thô trong SQS **không** dùng được cho target tracking, vì thêm máy không làm chúng giảm theo tỉ lệ.

### 2.12 Cooldown và warmup (tr. 42)

- Cooldown mặc định 300 giây: chờ chỉ số ổn định rồi mới scale tiếp.
- Dùng AMI đóng sẵn để máy sẵn sàng nhanh hơn.
- **Ngoài slide:** cooldown chủ yếu cho simple scaling. AWS khuyên dùng target tracking hoặc step scaling, cùng **default instance warmup**.

### 2.13 Các tính năng ASG ngoài slide, có thể gặp trong đề

| Tính năng | Giải quyết |
|---|---|
| **Lifecycle hook** | Tạm dừng máy lúc khởi động hoặc trước khi tắt để chạy việc riêng, ví dụ đẩy log. Mặc định chờ 1 giờ |
| **Instance refresh** | Thay dần toàn bộ máy sang AMI mới |
| **Warm pool** | Máy khởi tạo sẵn, chờ dùng, cho ứng dụng khởi động lâu |
| **Mixed instances** | Trộn On-Demand và Spot, nhiều loại máy trong một ASG |
| **Scale-in protection** | Không tắt máy đang xử lý job dài |

Khi scale in, ASG mặc định chọn AZ **nhiều máy nhất** trước, rồi máy dùng launch template cũ, rồi máy gần hết giờ tính tiền.

### 2.14 ASG và ECS service

Bạn dùng ECS Fargate nên hầu hết kiến thức ASG chuyển sang như sau:

| ASG | ECS service |
|---|---|
| Launch template | Task definition |
| Instance | Task |
| Desired capacity | Desired count |
| Target tracking, step, scheduled, predictive | Có đủ, qua Service Auto Scaling |
| Health check grace period | `healthCheckGracePeriodSeconds` |
| Lifecycle hook khi tắt | `SIGTERM` + `stopTimeout` (Fargate tối đa 120 giây) |
| Scale-in protection | Task scale-in protection (đến 48 giờ) |
| Instance refresh | Rolling hoặc blue/green deployment |

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| Bốn loại load balancer | CLB là thế hệ trước | Ưu tiên ALB, NLB, GWLB |
| Health check phải trả 200 | Mã thành công tùy chỉnh được | Mặc định vẫn là 200 |
| Không nói tới security group của NLB | NLB hỗ trợ, phải gắn lúc tạo | Đề cũ có thể coi NLB không có security group |
| Cooldown 300 giây | Đúng cho simple scaling; nay ưu tiên warmup | "Giảm cooldown bằng AMI sẵn" vẫn đúng |
| Launch configuration "deprecated" | Không hỗ trợ loại máy mới từ 2023 | Chọn launch template |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Chuỗi timeout cho API gọi LLM

LLM trả lời trong 5–60 giây, đúng vùng nguy hiểm vì ALB có **idle timeout mặc định 60 giây**. Ba con số phải xếp theo thứ tự:

```text
deadline của ứng dụng  <  idle timeout của ALB  <  keep-alive của ứng dụng
        55s                       60s                        75s
```

- **Deadline của ứng dụng ngắn hơn ALB:** hết giờ thì ứng dụng tự trả lỗi có cấu trúc và ghi log. Nếu ALB hết giờ trước, client nhận **504** trong khi LLM vẫn chạy và vẫn tính tiền.
- **Keep-alive dài hơn ALB:** nếu uvicorn đóng kết nối rảnh trước, ALB có thể gửi request vào đúng kết nối vừa đóng. Client nhận **502**, còn log ứng dụng **không có dòng nào**. Mặc định của uvicorn là 5 giây, nên phải chỉnh.

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --timeout-keep-alive 75
```

Deadline phải bao trùm **cả retry**. Mỗi lần gọi LLM 40 giây, thử tối đa 3 lần, thì trường hợp xấu nhất là 120 giây chứ không phải 40. Truyền thời gian còn lại xuống từng lần gọi.

Đọc mã lỗi của ALB:

| Mã | Nghĩa | Kiểm tra |
|---|---|---|
| **502** | Target đóng kết nối hoặc trả lời sai định dạng | Keep-alive, process chết vì hết RAM, deregistration delay quá ngắn |
| **503** | Target group không có target nào | Service về 0 task, chưa đăng ký target |
| **504** | Không kết nối được, hoặc target trả lời quá chậm | Security group, network ACL, LLM chậm |

So sánh `HTTPCode_ELB_5XX_Count` (lỗi do ALB) với `HTTPCode_Target_5XX_Count` (lỗi do ứng dụng) để biết ai trả lỗi.

**Khi LLM cần hơn 60 giây**, theo thứ tự ưu tiên:

1. **Chuyển sang bất đồng bộ:** API trả `202` kèm `job_id`, đẩy job vào SQS, client hỏi trạng thái hoặc nhận callback. Hợp với tài liệu dài và agent nhiều bước.
2. **Streaming (SSE):** idle timeout chỉ đếm lúc **không có byte nào**. Token chảy đều thì kết nối sống. Khi agent đang chạy tool và im lặng, gửi một dòng comment như `: ping` mỗi 15 giây.
3. **Tăng idle timeout** (tối đa 4.000 giây): đơn giản, nhưng giữ kết nối lâu và dễ bị ngắt ở các lớp khác trên đường đi.

### 4.2 Liveness và readiness: cái bẫy làm sập cả service

| | `/healthz` (liveness) | `/readyz` (readiness) |
|---|---|---|
| Câu hỏi | Process còn sống không? | Có phục vụ được request không? |
| Kiểm tra dependency | **Không** | Có chọn lọc |
| Lỗi thì nên | Khởi động lại | Ngừng nhận traffic |

Kubernetes tách hai hành động này. **ECS thì không:** ECS thay cả task bị fail container health check **lẫn** task bị fail health check của target group. ASG có bật ELB health check cũng vậy.

Hệ quả, nếu target group trỏ vào một `/readyz` có kiểm tra database dùng chung:

```mermaid
flowchart TD
  db["Database dùng chung chậm 1 phút"] --> rd["/readyz của MỌI task cùng fail"]
  rd --> kill["ECS thay các task"]
  kill --> new["Task mới cũng fail /readyz"]
  new --> kill
  kill --> load["Mất cache nóng, dồn kết nối mới"]
  load --> db
```

ALB fail open nên có thể vẫn gửi request vào các task này, nhưng ECS đang tắt chúng. Khởi động lại không sửa được database, mà còn làm mất cache nóng và dồn kết nối mới vào database đang yếu.

Nguyên tắc:

1. Health check của target group chỉ nên fail vì thứ **thay task mới sửa được**: process treo, model nạp lỗi, cấu hình sai.
2. Dependency **dùng chung** hỏng thì báo bằng metric và alarm; ứng dụng tự suy giảm: trả dữ liệu cũ, bỏ phần cá nhân hóa, hoặc trả 503 cho **đúng endpoint** bị ảnh hưởng.
3. Nếu vẫn kiểm tra dependency, đặt timeout trong code **ngắn hơn** timeout của ALB (mặc định 5 giây).
4. Ứng dụng nạp model lâu: tăng `healthCheckGracePeriodSeconds`. Mặc định là 0, và task có thể bị giết trước khi kịp sẵn sàng.

### 4.3 Scale worker theo SQS

CPU là chỉ số sai cho worker gọi LLM: queue có 5.000 job mà CPU vẫn 8%, vì worker chỉ đang chờ. Dùng **backlog mỗi task**:

```text
backlog mỗi task          = message đang chờ ÷ số task đang chạy
backlog chấp nhận được    = thời gian chờ chấp nhận được ÷ thời gian xử lý trung bình × số job song song mỗi task
```

Ví dụ: job trung bình 20 giây, mỗi task chạy 10 job song song, chấp nhận chờ 120 giây.

- Mức đích: 120 ÷ 20 × 10 = **60 message mỗi task**.
- Queue đang có 900 message: 900 ÷ 60 = **15 task**.

Cấu hình target tracking cho ECS bằng metric math, không cần tự đẩy metric:

```json
{
  "TargetValue": 60,
  "ScaleOutCooldown": 60,
  "ScaleInCooldown": 300,
  "CustomizedMetricSpecification": {
    "Metrics": [
      {
        "Id": "m1",
        "ReturnData": false,
        "MetricStat": {
          "Stat": "Sum",
          "Metric": {
            "Namespace": "AWS/SQS",
            "MetricName": "ApproximateNumberOfMessagesVisible",
            "Dimensions": [{ "Name": "QueueName", "Value": "parse-jobs" }]
          }
        }
      },
      {
        "Id": "m2",
        "ReturnData": false,
        "MetricStat": {
          "Stat": "Average",
          "Metric": {
            "Namespace": "ECS/ContainerInsights",
            "MetricName": "RunningTaskCount",
            "Dimensions": [
              { "Name": "ClusterName", "Value": "example-cluster" },
              { "Name": "ServiceName", "Value": "parse-worker" }
            ]
          }
        }
      },
      { "Id": "e1", "Expression": "m1 / m2", "Label": "BacklogPerTask", "ReturnData": true }
    ]
  }
}
```

Cần bật Container Insights để có `RunningTaskCount`. Giữ tối thiểu 1 task, vì chia cho 0 thì không có dữ liệu.

**Bẫy 1: worker kéo message quá tay làm chỉ số bằng 0.** Nếu vòng lặp nhận message liên tục rồi xếp hàng trong RAM, mọi message chuyển sang trạng thái *in flight*. `ApproximateNumberOfMessagesVisible` gần 0 đúng lúc worker quá tải nhất, nên không scale. Đồng thời message chờ trong RAM vẫn tiêu tốn visibility timeout và bị giao lại. Chỉ nhận đúng số chỗ trống:

```python
free_slots = max_jobs - len(in_flight)
if free_slots > 0:
    messages = await queue.receive(max_messages=min(free_slots, 10))
```

**Bẫy 2: nút thắt là quota của provider, không phải số task.** Tiếp ví dụ trên: provider cho phép 60 lời gọi đồng thời, mỗi job dùng 1 lời gọi tại một thời điểm.

- Số task hữu ích tối đa: 60 ÷ 10 = **6**, không phải 15.
- Thời gian xử lý hết 900 message: 900 ÷ (6 × 10 ÷ 20) = **300 giây**, vượt mục tiêu 120 giây.
- Task thứ 7 trở đi chỉ tạo thêm lỗi 429, retry và chi phí.

Vì vậy `max capacity = quota đồng thời ÷ số lời gọi đồng thời mỗi task`. Muốn nhanh hơn thì phải xin thêm quota, đổi model, hoặc giảm số lời gọi mỗi job. Nếu nhiều service dùng chung quota, đặt giới hạn ở LLM gateway chung.

**Với Lambda đọc SQS:** dùng **maximum concurrency** của event source mapping (từ 2 đến 1.000). Ví dụ giới hạn 4, mỗi lần gọi chạy 16 lời gọi LLM, thì provider phải chịu được 64. Đừng chỉ dùng reserved concurrency: khi Lambda bị throttle, message quay lại queue, tăng số lần nhận và có thể rơi vào DLQ dù chưa hề được xử lý.

Alarm nên đặt: `ApproximateAgeOfOldestMessage` theo SLA, và số message trong **DLQ > 0**.

### 4.4 Tắt task mà không mất job

Mỗi lần deploy hoặc scale in, task bị tắt. Trình tự đúng:

```mermaid
sequenceDiagram
  participant E as ECS
  participant W as Worker
  participant Q as SQS
  E->>W: SIGTERM
  W->>W: Ngừng nhận job mới
  W->>W: Làm nốt job đang chạy
  alt Xong trước stopTimeout
    W->>Q: DeleteMessage
    W-->>E: Tự thoát
  else Quá stopTimeout
    E->>W: SIGKILL
    Note over Q: Hết visibility timeout,<br/>message được giao lại
  end
```

| Ràng buộc | Vì sao |
|---|---|
| Thời gian chờ trong code < `stopTimeout` | Còn thời gian đóng kết nối. Ví dụ 110 < 120 |
| `stopTimeout` ≤ 120 giây trên Fargate | Giới hạn của nền tảng; mặc định chỉ 30 |
| Thời gian job < visibility timeout | Nếu không, job đang chạy bị giao cho worker khác |
| Xóa message **sau** khi xong | Task chết thì SQS giao lại |
| Ghi kết quả idempotent | SQS standard có thể giao trùng |

**Job dài hơn 2 phút** thì không chờ kịp. Các lựa chọn: bật **task scale-in protection** khi đang có job; chia job thành các bước có checkpoint; hoặc chấp nhận chạy lại nếu job rẻ và hiếm. Protection áp dụng cho scale in và deploy, không cứu được khi task crash.

**PID 1 phải nhận được `SIGTERM`.** Nếu container khởi động qua shell script, thêm `exec` trước lệnh cuối; nếu không, shell giữ tín hiệu và ứng dụng luôn bị SIGKILL.

**Job có thể bị chạy đồng thời hai lần** khi worker cũ bị treo rồi sống lại. Cách chống là **lease**: ghi có điều kiện vào DynamoDB "job này tôi giữ đến giờ X".

```text
timeout của hàm  ≤  thời hạn lease  <  visibility timeout
     900                 900                  960
```

Khi message được giao lại, lease cũ đã hết hạn, nên worker mới lấy được job. AWS khuyến nghị visibility timeout bằng **6 lần** timeout của Lambda để có chỗ cho throttle. Đặt sát như trên giúp thử lại nhanh hơn, nhưng chỉ hợp lý khi batch size bằng 1, có lease và đã giới hạn concurrency.

### 4.5 Thành phần không scale ngang được

| Thành phần | Chạy hai bản thì | Cách làm |
|---|---|---|
| Worker đọc CDC, giữ con trỏ vị trí | Đọc trùng, ghi đè con trỏ của nhau | Đúng một bản đang hoạt động |
| Celery beat | Mỗi lịch chạy hai lần | Một bản, hoặc thay bằng EventBridge Scheduler |
| Migration, khởi tạo index | Chạy đua | Task chạy một lần, có khóa |

`desiredCount = 1` **chưa đủ**. Mặc định khi deploy, ECS khởi động task mới trước khi tắt task cũ, nên có lúc hai bản cùng chạy. Để không chồng nhau, đặt `minimumHealthyPercent = 0` và `maximumPercent = 100`, chấp nhận gián đoạn ngắn. An toàn hơn: thêm lease, và cập nhật con trỏ bằng ghi có điều kiện.

Cách thứ ba là **chấp nhận chồng nhau vài chục giây** để không bị gián đoạn. Chỉ làm vậy khi mọi lần ghi đều idempotent và con trỏ không bao giờ bị ghi lùi. Chồng nhau ngắn lúc deploy khác với chủ động scale lên hai bản.

**Một bản vẫn có thể HA.** Cho service dùng subnet ở nhiều AZ; task hoặc AZ hỏng thì ECS tạo lại ở AZ khác. Đây là HA kiểu **passive** (tr. 5): có gián đoạn ngắn, và việc còn dở được đọc lại từ con trỏ hoặc queue. Nhớ đặt alarm cho độ trễ, vì khi worker này chết, dữ liệu tìm kiếm chỉ cũ dần mà **không ai thấy lỗi**.

### 4.6 Scale API gọi LLM

- **CPU thấp không có nghĩa là rảnh.** Một process có thể đang giữ 200 request chờ LLM. Chỉ số hợp lý là số request đồng thời mỗi task, hoặc `RequestCountPerTarget` nếu các request tương đối đều.
- **Đổi thuật toán chia tải** của target group sang *least outstanding requests* (ngoài slide). Round robin chia đều **số lượng**, nhưng một request dịch câu ngắn mất 1 giây, còn dịch lô lớn mất 50 giây.
- **Tải theo giờ:** nếu người dùng đăng nhập dồn lúc 9 giờ, dùng scheduled hoặc predictive scaling để tăng trước. Target tracking chỉ phản ứng sau khi tải đã tăng.
- **Tách target group** cho request ngắn và request dài. Request dài làm đầy process sẽ kéo chậm cả phần còn lại.

### 4.7 Server GPU suy luận

Nạp model mất vài phút, nên scale theo phản ứng thường quá trễ.

1. Giữ tối thiểu ít nhất một máy, hai máy ở hai AZ nếu cần HA.
2. Đặt **queue** phía trước để hấp thụ đỉnh tải thay vì cố scale tức thì.
3. Dùng AMI đóng sẵn, warm pool hoặc tăng trước theo lịch.
4. Health check chỉ trả 200 khi **model đã nạp xong**; tăng grace period tương ứng.
5. Scale theo số request đang chờ hoặc đang chạy, không theo CPU.

Giữ lại máy nóng tốn tiền. So sánh với chi phí gọi API theo công thức ở [section 4, mục 4.9](../04-ec2-basics/report.md#49-gpu-tự-host-hay-gọi-api).

### 4.8 Agent harness phía sau load balancer

- **Đừng dựa vào sticky session** để giữ lịch sử hội thoại. Deploy hoặc scale in là mất. Lưu trạng thái phiên ở PostgreSQL, DynamoDB hoặc Redis, để request tiếp theo tới task nào cũng được.
- **Phiên agent chạy nhiều phút** nên chạy trong worker qua queue. API chỉ nhận yêu cầu và phát sự kiện tiến độ. Khi đó deploy API không giết phiên đang chạy.
- **WebSocket** hoạt động trên ALB, nhưng kết nối dính vào một task cho đến khi đóng. Sau khi scale out, kết nối cũ không tự chia lại. Client cần tự kết nối lại và tiếp tục từ vị trí cũ.
- **Idempotency key** cho mỗi lượt chạy: client gửi lại sau lỗi 502 không được tạo ra hai lượt agent, hai lần tính tiền và hai lần chạy tool có tác dụng phụ.

### 4.9 Bức tranh tổng

```mermaid
flowchart LR
  be["Backend"] --> alb["ALB nội bộ<br/>2 AZ"]
  alb -->|"/translate/*"| gw["LLM gateway<br/>Fargate ≥ 2 task"]
  alb -->|"/search/*"| se["Search API<br/>Fargate ≥ 2 task"]
  s3["S3"] --> eb["EventBridge"]
  eb --> q["SQS"]
  q --> wk["Worker trích xuất<br/>scale theo backlog,<br/>trần theo quota"]
  q --> dlq["DLQ + alarm"]
  sch["EventBridge<br/>Scheduler"] -->|"ban đêm"| batch["ECS RunTask<br/>ghi thế hệ mới,<br/>đổi con trỏ"]
  mysql["MySQL"] --> cdc["CDC worker<br/>đúng 1 bản, nhiều AZ"]
```

| Mất gì | Chuyện gì xảy ra | Vì sao chịu được |
|---|---|---|
| Một task API | ALB bỏ qua, ECS tạo lại | Có ít nhất 2 task, không trạng thái |
| Một AZ | AZ còn lại nhận toàn bộ tải | Đủ công suất dự phòng, đã trải AZ |
| Worker giữa chừng | Message hiện lại | Xóa sau khi xong, ghi idempotent |
| LLM provider | Job chờ trong queue; API trả lỗi rõ ràng | Queue tách hai bên, có retry và DLQ |

**Tính công suất khi mất AZ:** cần 6 task lúc cao điểm. Với 2 AZ, phải chạy 12 để mất một AZ vẫn còn 6. Với 3 AZ chỉ cần 9. Trải nhiều AZ hơn thì phần dự phòng rẻ hơn.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Định tuyến theo path, host, header | ALB |
| Nhiều container hoặc microservice sau một địa chỉ | ALB + target group |
| IP tĩnh, UDP, độ trễ cực thấp | NLB |
| IP tĩnh **và** định tuyến theo path | NLB trước ALB |
| Firewall, IDS bên thứ ba | GWLB |
| Lấy IP của client sau ALB | `X-Forwarded-For` |
| Nhiều tên miền HTTPS trên một load balancer | SNI với ALB hoặc NLB |
| Người dùng bị đăng xuất khi đổi máy | Sticky session; tốt hơn là lưu phiên ở ElastiCache |
| Tải lệch giữa các AZ khi dùng NLB | Bật cross-zone |
| Request bị cắt khi scale in | Tăng deregistration delay |
| Ứng dụng treo nhưng ASG không thay máy | Bật ELB health check cho ASG |
| Máy mới bị thay liên tục trước khi khởi động xong | Tăng health check grace period |
| Giữ CPU quanh X% | Target tracking |
| Biết trước giờ cao điểm | Scheduled scaling |
| Chu kỳ lặp lại, khởi động lâu | Predictive scaling |
| Worker đọc SQS | Scale theo backlog mỗi instance |
| Chạy việc riêng trước khi tắt máy | Lifecycle hook |
| Đổi AMI cho cả nhóm máy | Instance refresh |
| HTTP sang HTTPS | Redirect ở listener của ALB |

## 6. Câu hỏi luyện tập

### Load balancer

**Câu 1.** Một tên miền, `/api/*` và `/images/*` do hai nhóm container khác nhau xử lý. Ít vận hành nhất?

- A. Hai Classic Load Balancer, mỗi cái cho một nhóm container
- B. NLB với hai listener
- C. ALB với rule theo path và hai target group
- D. Route 53 weighted routing

<details><summary>Đáp án</summary>

**C.** Định tuyến theo path là việc của tầng 7. NLB và DNS không thấy path.

</details>

**Câu 2.** Đối tác chỉ cho phép gọi tới địa chỉ IP cố định. Ứng dụng cần định tuyến theo path.

- A. NLB có Elastic IP, target là ALB
- B. ALB có Elastic IP gắn vào từng AZ
- C. CLB với cross-zone
- D. GWLB trước ALB

<details><summary>Đáp án</summary>

**A.** ALB không gắn được Elastic IP, IP của nó thay đổi. NLB cho IP tĩnh, ALB phía sau lo phần path.

</details>

**Câu 3.** Log ứng dụng sau ALB chỉ toàn IP private. Cần IP của người dùng.

- A. Bật cross-zone
- B. Gắn Elastic IP cho máy
- C. Bật sticky session
- D. Đọc header `X-Forwarded-For`

<details><summary>Đáp án</summary>

**D.** ALB kết thúc kết nối của client và mở kết nối mới tới target.

</details>

**Câu 4.** NLB có 2 máy ở AZ-a và 8 máy ở AZ-b, cấu hình mặc định. Máy ở AZ-a quá tải. Sửa thế nào?

- A. Bật sticky session
- B. Bật cross-zone load balancing
- C. Tăng deregistration delay
- D. Thêm chứng chỉ SNI

<details><summary>Đáp án</summary>

**B.** NLB tắt cross-zone theo mặc định, nên 2 máy ở AZ-a gánh 50% traffic. Bật lên có thể phát sinh phí truyền dữ liệu giữa AZ. Cân bằng số máy giữa các AZ cũng nên làm.

</details>

**Câu 5.** Cần phục vụ `a.example.com` và `b.example.com` qua HTTPS, mỗi tên một chứng chỉ riêng, dùng một load balancer.

- A. CLB với hai chứng chỉ
- B. Hai ALB, mỗi cái một chứng chỉ, chia bằng Route 53
- C. ALB, thêm cả hai chứng chỉ vào listener HTTPS
- D. NLB với listener TCP 80

<details><summary>Đáp án</summary>

**C.** ALB dùng SNI để chọn chứng chỉ. CLB chỉ giữ được một.

</details>

**Câu 6.** Mọi traffic vào VPC phải đi qua cụm firewall của bên thứ ba, cụm này cần scale.

- A. Gateway Load Balancer
- B. Application Load Balancer
- C. Network ACL
- D. Security group

<details><summary>Đáp án</summary>

**A.** Từ khóa: thiết bị ảo của bên thứ ba, kiểm tra gói tin, trong suốt.

</details>

**Câu 7.** Ứng dụng lưu giỏ hàng trong RAM. Sau khi thêm ALB, người dùng thỉnh thoảng mất giỏ hàng. Giải pháp **bền nhất**, kể cả khi máy hỏng?

- A. Sticky session theo thời gian
- B. Tăng idle timeout
- C. Giảm số máy còn một
- D. Lưu phiên ở ElastiCache hoặc DynamoDB

<details><summary>Đáp án</summary>

**D.** A giảm triệu chứng, nhưng máy chết là mất phiên. Nếu đề hỏi cách **nhanh nhất, không sửa code** thì A mới đúng.

</details>

**Câu 8.** API chỉ được truy cập qua ALB. Cấu hình security group của EC2 thế nào?

- A. Cho phép 80 từ `0.0.0.0/0`
- B. Cho phép cổng ứng dụng từ security group của ALB
- C. Cho phép cổng ứng dụng từ IP hiện tại của ALB
- D. Chặn mọi IP khác bằng rule deny

<details><summary>Đáp án</summary>

**B.** IP của ALB thay đổi. Security group không có rule deny.

</details>

### Auto Scaling

**Câu 9.** Ứng dụng trên EC2 bị treo, ALB báo unhealthy, nhưng ASG không thay máy. Vì sao?

- A. ASG đang chỉ dùng EC2 status check
- B. ASG chưa đạt max capacity nên chưa thay máy
- C. Cooldown quá ngắn
- D. ALB không hỗ trợ ASG

<details><summary>Đáp án</summary>

**A.** Bật ELB health check cho ASG. Máy vẫn "chạy" theo góc nhìn của EC2.

</details>

**Câu 10.** Ứng dụng cần 6 phút để khởi động. Sau khi bật ELB health check, ASG tạo và hủy máy liên tục.

- A. Giảm min capacity
- B. Đổi sang NLB
- C. Tăng health check grace period lên trên 6 phút
- D. Tắt cross-zone để health check chạy chậm hơn 6 phút

<details><summary>Đáp án</summary>

**C.** Máy bị đánh giá trước khi sẵn sàng. Về lâu dài nên giảm thời gian khởi động bằng AMI đóng sẵn.

</details>

**Câu 11.** Tải tăng mạnh lúc 9 giờ mỗi ngày làm việc. Target tracking theo CPU đang có nhưng 10 phút đầu luôn chậm. Cải thiện ít công sức nhất?

- A. Tăng max capacity
- B. Thêm scheduled scaling tăng min capacity trước 9 giờ
- C. Đổi sang simple scaling với cooldown dài khoảng 10 phút
- D. Dùng Dedicated Host

<details><summary>Đáp án</summary>

**B.** Thời điểm đã biết trước. Predictive scaling cũng hợp nếu có trong đáp án và đề nhấn mạnh việc tự học chu kỳ. A không giúp vì vấn đề là tăng trễ, không phải chạm trần.

</details>

**Câu 12.** Worker trên EC2 đọc SQS. CPU luôn thấp nhưng queue dài ra. Chỉ số nào phù hợp cho target tracking?

- A. CPUUtilization
- B. Tổng số message trong queue
- C. NetworkIn trung bình của toàn bộ instance trong nhóm
- D. Số message đang chờ chia cho số instance đang chạy

<details><summary>Đáp án</summary>

**D.** Chỉ số phải thay đổi tỉ lệ với số máy. B không phản ánh số máy đang có, nên dễ thêm quá nhiều.

</details>

**Câu 13.** Cần chép log từ máy lên S3 trước khi ASG terminate máy khi scale in.

- A. Lifecycle hook ở bước terminating
- B. User data
- C. Scheduled scaling
- D. Tăng cooldown để kịp chép log bằng tay

<details><summary>Đáp án</summary>

**A.** Hook giữ máy ở trạng thái chờ cho tới khi việc xong hoặc hết giờ. User data chỉ chạy lúc khởi động.

</details>

**Câu 14.** ASG có 4 máy ở AZ-a và 3 máy ở AZ-b. Chính sách mặc định, scale in một máy. Máy ở đâu bị tắt?

- A. AZ-b, vì ít máy hơn
- B. AZ-a, vì nhiều máy hơn
- C. Ngẫu nhiên trên cả hai AZ
- D. Máy mới nhất

<details><summary>Đáp án</summary>

**B.** Cân bằng AZ được xét trước, rồi mới tới launch template cũ.

</details>

**Câu 15.** Ứng dụng cần tối thiểu 6 máy để chịu tải, kể cả khi mất một AZ, chi phí thấp nhất. Region có 3 AZ.

- A. 6 máy, chia 3 AZ
- B. 12 máy, chia 2 AZ
- C. 9 máy, chia 3 AZ
- D. 18 máy, chia 3 AZ

<details><summary>Đáp án</summary>

**C.** Mất một AZ còn 6. A còn 4. B cũng đạt nhưng đắt hơn.

</details>

**Câu 16.** Web tier không trạng thái, muốn giảm chi phí nhưng luôn giữ mức nền ổn định.

- A. 100% Spot với một loại máy, đặt max price bằng giá On-Demand để khỏi bị ngắt
- B. ASG mixed instances: nền On-Demand, phần tăng thêm dùng Spot nhiều loại máy
- C. 100% Dedicated Instance
- D. Giảm max capacity xuống bằng min

<details><summary>Đáp án</summary>

**B.** Mức nền không bị thu hồi, phần co giãn thì rẻ. Mua thêm Savings Plan cho mức nền để giảm tiếp.

</details>

### Tình huống AI và worker

Nhóm này thiên về thực tế công việc, dùng cùng nguyên lý với đề thi.

**Câu 17.** API gọi LLM sau ALB thỉnh thoảng trả 502, log ứng dụng không có dòng nào cho các request đó. Uvicorn dùng cấu hình mặc định.

- A. LLM hết quota
- B. Security group chặn ALB
- C. Keep-alive của uvicorn ngắn hơn idle timeout của ALB
- D. Chứng chỉ TLS của ALB không khớp tên miền của ứng dụng

<details><summary>Đáp án</summary>

**C.** ALB gửi request vào kết nối mà ứng dụng vừa đóng. A sẽ để lại log. B gây lỗi liên tục với mã 504, không phải thỉnh thoảng.

</details>

**Câu 18.** Trích xuất một tài liệu mất 3–8 phút. Client gọi HTTP đồng bộ qua ALB và nhận 504. Thiết kế nào tốt nhất?

- A. API trả `202` và `job_id`, đẩy job vào SQS, worker xử lý, client hỏi trạng thái
- B. Tăng idle timeout của ALB lên 600 giây, client vẫn chờ đồng bộ đến khi xong
- C. Thêm task cho API
- D. Chuyển sang Gateway Load Balancer

<details><summary>Đáp án</summary>

**A.** Tách nhận yêu cầu khỏi xử lý, có retry và DLQ, deploy không cắt job. B chạy được nhưng mất kết nối là mất kết quả.

</details>

**Câu 19.** Health check của target group gọi `/readyz`, endpoint này ping database dùng chung. Database chậm trong 2 phút và ECS thay toàn bộ task liên tục. Sửa thế nào?

- A. Tăng số task gấp đôi và giảm interval của health check để luôn còn task khỏe khi database chậm
- B. Giảm interval của health check
- C. Bật sticky session
- D. Trỏ health check vào endpoint chỉ kiểm tra bản thân process; theo dõi database bằng alarm riêng

<details><summary>Đáp án</summary>

**D.** Task mới không sửa được database. A còn dồn thêm kết nối vào database đang yếu.

</details>

**Câu 20.** Provider cho phép 40 lời gọi LLM đồng thời. Mỗi worker task chạy 8 job, mỗi job một lời gọi tại một thời điểm. Max capacity hợp lý?

- A. 40
- B. 5
- C. 8
- D. Không giới hạn, vì đã có retry

<details><summary>Đáp án</summary>

**B.** 40 ÷ 8 = 5. Vượt mức này chỉ tăng lỗi 429. Nếu service khác dùng chung quota, trừ phần của họ trước.

</details>

**Câu 21.** Worker Fargate xử lý job khoảng 90 giây. Mỗi lần deploy, một số job chạy lại từ đầu. Code đã bắt `SIGTERM` và chờ job xong. `stopTimeout` chưa khai báo.

- A. Khai báo `stopTimeout` 120 giây
- B. Tăng deregistration delay
- C. Giảm visibility timeout xuống 30 giây
- D. Chuyển sang NLB

<details><summary>Đáp án</summary>

**A.** Mặc định là 30 giây, nên task bị SIGKILL giữa chừng. B chỉ liên quan tới load balancer, worker không có. C làm job bị giao trùng ngay cả khi không deploy.

</details>

**Câu 22.** Worker CDC phải chạy đúng một bản. `desiredCount` bằng 1 nhưng mỗi lần deploy vẫn thấy xử lý trùng trong vài chục giây. Vì sao?

- A. ALB gửi trùng request
- B. Fargate luôn chạy hai bản
- C. ECS khởi động task mới trước khi tắt task cũ
- D. SQS FIFO giao trùng message trong lúc deploy service

<details><summary>Đáp án</summary>

**C.** Đặt `minimumHealthyPercent = 0`, `maximumPercent = 100`, và dùng lease để an toàn hẳn.

</details>

### Luyện thêm

**Câu 23.** Mọi request HTTP phải chuyển sang HTTPS, ít công sức nhất.

- A. Sửa code của từng ứng dụng
- B. Listener 80 của ALB với hành động redirect sang 443
- C. Chặn cổng 80 ở security group để người dùng phải gõ HTTPS
- D. Đổi sang NLB

<details><summary>Đáp án</summary>

**B.** Redirect là hành động có sẵn của ALB. C khiến người dùng gõ `http://` bị timeout.

</details>

**Câu 24.** Game nhiều người chơi dùng UDP, cần hàng triệu gói mỗi giây và độ trễ rất thấp.

- A. ALB
- B. Classic Load Balancer
- C. Gateway Load Balancer
- D. NLB

<details><summary>Đáp án</summary>

**D.** Chỉ NLB trong các lựa chọn này nhận listener UDP cho ứng dụng.

</details>

**Câu 25.** Trong lúc chuyển lên AWS, ALB cần chia tải cho cả EC2 và server on-premises đã nối qua Direct Connect.

- A. Target group kiểu `ip`, đăng ký private IP của server on-premises
- B. Không làm được, ALB chỉ nhận EC2
- C. Target group kiểu Lambda
- D. Gắn Elastic IP cho server on-premises rồi đăng ký

<details><summary>Đáp án</summary>

**A.** Target kiểu `ip` nhận private IP tới được từ VPC. Public IP thì không.

</details>

**Câu 26.** Target tracking theo CPU 50%. CPU đang 90% nhưng ASG không thêm máy. Khả năng cao nhất?

- A. ASG đã đạt max capacity
- B. Cross-zone đang bật
- C. Sticky session đang tắt
- D. Launch template dùng Graviton

<details><summary>Đáp án</summary>

**A.** ASG không bao giờ vượt `max`. Kiểm tra thêm activity history để thấy lỗi thiếu quota hoặc capacity.

</details>

**Câu 27.** Yêu cầu: CPU trên 60% thêm 1 máy, trên 80% thêm 4 máy.

- A. Scheduled scaling
- B. Step scaling
- C. Predictive scaling
- D. Simple scaling

<details><summary>Đáp án</summary>

**B.** Mức thêm khác nhau theo độ vượt ngưỡng. Simple scaling chỉ có một hành động cho mỗi alarm.

</details>

**Câu 28.** Request của API đều xong trong 3 giây. Mỗi lần deploy phải chờ khoảng 5 phút để gỡ máy cũ.

- A. Tăng idle timeout
- B. Bật sticky session
- C. Giảm deregistration delay, ví dụ còn 30 giây
- D. Tăng health check interval lên bằng thời gian deploy

<details><summary>Đáp án</summary>

**C.** Mặc định 300 giây. Đặt cao hơn request dài nhất một chút là đủ.

</details>

**Câu 29.** Đã tạo AMI mới vá lỗi bảo mật. Cần thay dần 40 máy trong ASG mà vẫn phục vụ.

- A. Cập nhật launch template và chạy instance refresh
- B. Terminate cả 40 máy
- C. SSH vào từng máy để vá
- D. Tăng max lên 80 và chờ ASG tự thay máy cũ bằng AMI mới

<details><summary>Đáp án</summary>

**A.** Đổi launch template không tự thay máy đang chạy. Instance refresh thay theo từng đợt.

</details>

**Câu 30.** Tải lặp lại theo tuần, máy mất 8 phút để sẵn sàng. Muốn có máy **trước** khi tải tăng mà không tự đặt lịch.

- A. Target tracking
- B. Simple scaling
- C. Predictive scaling
- D. Tăng cooldown

<details><summary>Đáp án</summary>

**C.** Dự báo từ lịch sử và tăng trước. Target tracking phản ứng sau khi tải đã tăng.

</details>

**Câu 31.** Agent stream câu trả lời qua SSE sau ALB. Khi agent chạy một tool mất 90 giây, kết nối bị ngắt ở giây thứ 60.

- A. Thêm task cho service
- B. Giảm deregistration delay
- C. Bật cross-zone để kết nối chuyển sang task khác
- D. Gửi dòng heartbeat định kỳ trong lúc chờ tool

<details><summary>Đáp án</summary>

**D.** Idle timeout chỉ đếm lúc không có byte nào đi qua. Tăng idle timeout cũng được, nhưng heartbeat còn giúp qua được các proxy khác.

</details>

**Câu 32.** LLM gateway có 4 task. Request ngắn 1 giây lẫn request dài 50 giây. Round robin khiến một task quá tải trong khi task khác rảnh.

- A. Bật sticky session để mỗi client luôn dùng cùng một task
- B. Chuyển sang GWLB
- C. Giảm còn một task
- D. Đổi thuật toán target group sang least outstanding requests

<details><summary>Đáp án</summary>

**D.** Request mới tới task đang giữ ít request nhất. Sticky session làm lệch thêm.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Vì sao mười máy trong một AZ không phải là HA
- [ ] Chọn ALB, NLB hay GWLB từ một câu mô tả, và khi nào ghép NLB với ALB
- [ ] Tự tính ví dụ cross-zone 2 máy và 8 máy
- [ ] ASG biết ứng dụng treo bằng cách nào
- [ ] Chọn đúng chính sách scale cho: tải đều, giờ cao điểm cố định, chu kỳ lặp lại, worker đọc queue
- [ ] Thứ tự deadline < idle timeout < keep-alive, và lỗi gì xảy ra khi đảo ngược
- [ ] Vì sao health check phụ thuộc database dùng chung có thể làm sập cả service trên ECS
- [ ] Tính mức backlog mỗi task và số task tối đa theo quota LLM
- [ ] Chuỗi `SIGTERM` → `stopTimeout` → visibility timeout cho worker của bạn
- [ ] Công suất cần chạy để chịu được việc mất một AZ, với 2 AZ và với 3 AZ

## Nguồn

- [ALB: idle timeout và keep-alive](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html) và [xử lý lỗi 502, 503, 504](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-troubleshooting.html)
- [ALB: health check](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html) và [thuộc tính target group](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html)
- [NLB: security group](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html)
- [Cách ELB hoạt động, cross-zone](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)
- [ASG: target tracking](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html), [scale theo SQS](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-using-sqs-queue.html), [health check](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html), [termination policy](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-termination-policies.html)
- [ECS: Service Auto Scaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-auto-scaling.html), [thay task unhealthy](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs_services.html), [task scale-in protection](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-scale-in-protection.html)
- [Metric math cho backlog mỗi task](https://docs.aws.amazon.com/autoscaling/application/userguide/application-auto-scaling-target-tracking-metric-math.html)
- [Lambda đọc SQS: cấu hình queue](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html) và [maximum concurrency](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-scaling.html)

Trước: [06 · EC2 Instance Storage](../06-ec2-instance-storage/report.md) · Tiếp theo: [08 · RDS Aurora and ElastiCache](../08-rds-aurora-and-elasticache/README.md)
