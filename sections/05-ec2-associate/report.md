# 05 · EC2 Associate · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 25–28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Section này nói về bốn thứ gắn với một EC2 đang chạy:

| Chủ đề | Câu hỏi cần trả lời |
|---|---|
| IP | Địa chỉ nào đổi khi stop rồi start? |
| Placement group | Các máy nên nằm gần nhau hay xa nhau? |
| ENI | Làm sao chuyển địa chỉ mạng sang máy khác? |
| Hibernate | Làm sao giữ lại RAM khi tắt máy? |

## 2. Kiến thức cần hiểu

### 2.1 Public, private và Elastic IP (tr. 2–7)

| | Private IP | Public IP | Elastic IP |
|---|---|---|---|
| Phạm vi | Trong mạng riêng | Internet | Internet |
| Duy nhất | Trong mạng đó | Toàn cầu | Toàn cầu |
| Stop rồi start | **Giữ nguyên** | **Đổi** | Giữ nguyên |
| Reboot | Giữ nguyên | Giữ nguyên | Giữ nguyên |

- Ngoại lệ: máy có **ENI phụ** thì sau khi stop rồi start sẽ **không** được cấp public IP mới.
- Dải private: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`. Hai công ty có thể trùng dải (tr. 3), và đó là vấn đề khi nối hai mạng với nhau.
- Máy chỉ có private IP ra Internet qua NAT.
- Elastic IP gắn vào một máy tại một thời điểm và chuyển nhanh sang máy khác để che lỗi.
- Slide khuyên **tránh Elastic IP**: nên dùng DNS hoặc load balancer.

### 2.2 Placement group (tr. 8–12)

| Loại | Cách đặt | Được | Mất | Từ khóa |
|---|---|---|---|---|
| **Cluster** | Gần nhau, **một AZ** | Độ trễ thấp, băng thông cao | AZ lỗi là mất hết | HPC, training phân tán |
| **Spread** | Mỗi máy một phần cứng riêng | Cô lập lỗi tốt nhất | Tối đa **7 máy mỗi AZ** mỗi group | Vài máy cực kỳ quan trọng |
| **Partition** | Theo nhóm rack, tối đa **7 partition mỗi AZ** | Hàng trăm máy, biết mình ở partition nào | Lỗi một partition ảnh hưởng nhiều máy | Kafka, Cassandra, HDFS |
| **Precision time** | Phần cứng có nguồn giờ chính xác cao | Đồng bộ đồng hồ cỡ micro giây | Chỉ một số họ máy | Giao dịch tài chính, sắp thứ tự sự kiện |

```mermaid
flowchart TB
  subgraph C["Cluster: một AZ, sát nhau"]
    c1["Máy 1"] <--> c2["Máy 2"] <--> c3["Máy 3"]
  end
  subgraph S["Spread: mỗi máy một phần cứng"]
    s1["Rack 1<br/>Máy 1"]
    s2["Rack 2<br/>Máy 2"]
    s3["Rack 3<br/>Máy 3"]
  end
  subgraph P["Partition: mỗi nhóm một cụm rack"]
    p1["Partition 1<br/>Máy 1–40"]
    p2["Partition 2<br/>Máy 41–80"]
    p3["Partition 3<br/>Máy 81–120"]
  end
  c3 ~~~ s1 & s2 & s3
  s1 ~~~ p1
  s2 ~~~ p2
  s3 ~~~ p3
```

Mẹo nhớ: **Cluster = nhanh. Spread = ít máy, an toàn. Partition = nhiều máy, tự nhân bản dữ liệu.**

Spread và Partition trải được nhiều AZ. Cluster thì không.

### 2.3 ENI (tr. 13)

ENI là card mạng ảo trong VPC, mang theo:

- Private IPv4 chính và các IP phụ
- Elastic IP hoặc public IP
- Security group
- MAC address

ENI phụ tháo được khỏi máy A và gắn sang máy B. Private IP, Elastic IP, IPv6, security group và MAC đi theo; public IP **tự cấp** thì không. ENI **khóa trong một AZ**, nên không dùng để failover sang AZ khác. Mỗi private IPv4 gắn được một Elastic IP. **Ngoài slide:** không tháo được ENI chính của máy.

### 2.4 Stop, terminate, hibernate, reboot (tr. 14–16)

| | Reboot | Stop | Hibernate | Terminate |
|---|---|---|---|---|
| RAM | Mất | Mất | **Giữ** (ghi vào root EBS) | Mất |
| EBS root | Giữ | Giữ | Giữ | Mặc định bị xóa |
| Instance store | **Giữ** | Mất | Mất | Mất |
| Public IP | Giữ | Đổi | Đổi | Mất |
| User data chạy lại | Không | Không | Không | — |
| Tiền máy khi dừng | — | Không | Không | Không |

Khi stop hoặc hibernate, bạn vẫn trả tiền EBS và Elastic IP. Hibernate dùng được với On-Demand, Reserved và Spot (tr. 16).

Điều kiện hibernate:

- Root volume là EBS, **được mã hóa**, đủ lớn để chứa RAM.
- RAM dưới 150 GiB. **Ngoài slide:** Windows tối đa 16 GiB.
- Không dùng được với bare metal.
- Không giữ quá 60 ngày.
- **Ngoài slide:** phải bật **lúc tạo máy**. Máy đang có sẵn không bật được.

### 2.5 Instance metadata (lab [`ec2-metadata.sh`](labs/cli/ec2-metadata.sh))

Địa chỉ `169.254.169.254` trả về thông tin máy và credential của role. File lab dùng kiểu cũ (IMDSv1), sẽ nhận **401** nếu máy bắt buộc IMDSv2. Dùng cách này:

```bash
TOKEN=$(curl -sX PUT "http://169.254.169.254/latest/api/token" \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 21600")
curl -s -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/instance-id
```

Đề hỏi "ứng dụng trên EC2 lấy instance ID hoặc IP của chính nó" → instance metadata.

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| 5 Elastic IP mỗi tài khoản | 5 mỗi **Region**, xin tăng được | Nhớ số 5 |
| Không nói về phí IP | AWS tính phí **mọi** public IPv4, kể cả Elastic IP đang dùng | Giảm chi phí → giảm public IP, dùng private subnet |
| Cluster: 10 Gbps giữa các máy (khi bật Enhanced Networking) | 10 Gbps là giới hạn cho **một luồng**. Tổng băng thông tùy loại máy | Vẫn chọn Cluster khi cần độ trễ thấp |
| Hibernate hỗ trợ C3, C4, C5... | Hỗ trợ rất nhiều họ mới (M7, C8, R9...). Danh sách không có họ GPU G và P | Nhớ điều kiện, không cần nhớ họ máy |
| Không SSH được bằng private IP | Đúng khi đi từ Internet; được nếu có VPN hoặc Endpoint | Máy trong private subnet → Session Manager hoặc Endpoint |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Đừng ghi cứng IP vào cấu hình

Agent API trỏ tới OpenSearch bằng public IP. Cuối tuần tắt máy dev để tiết kiệm, sáng thứ Hai mọi thứ hỏng vì IP đã đổi.

- Giữa các service trong VPC: dùng private DNS. Private IP giữ nguyên khi stop và start, nhưng sẽ khác khi **thay** máy mới.
- Người dùng truy cập: load balancer kèm tên miền.
- Traffic nội bộ đi qua public IP vừa tốn phí vừa buộc bạn mở security group rộng hơn.

**Khi nào Elastic IP hợp lý?** Đối tác hoặc provider LLM yêu cầu allowlist IP nguồn. Khi đó đặt Elastic IP ở **NAT Gateway**, để mọi worker trong private subnet ra ngoài bằng một IP cố định, thay vì gắn cho từng worker. Có nhiều NAT Gateway (mỗi AZ một cái) thì đối tác phải cho phép tất cả IP của chúng.

### 4.2 Placement group theo workload

| Workload | Chọn | Lý do |
|---|---|---|
| Fine-tune trên nhiều máy GPU | Cluster | Các máy trao đổi gradient liên tục |
| Ba node OpenSearch hoặc Kafka nhỏ | Spread, trải 3 AZ | Mỗi node một phần cứng |
| Kafka, Cassandra hàng chục node | Partition | Đặt các replica ở partition khác nhau |
| Worker Celery, SQS độc lập | **Không cần** | Các worker không nói chuyện với nhau; hãy rải nhiều AZ |
| Agent API gọi LLM bên ngoài | **Không cần** | Độ trễ nằm ở LLM, không nằm giữa các máy |

Bẫy của Cluster: xin thêm máy sau này dễ gặp lỗi thiếu capacity. Nên khởi động tất cả trong một yêu cầu, cùng loại máy, hoặc giữ chỗ trước.

### 4.3 Hibernate có giúp máy chạy LLM khởi động nhanh không?

Ý tưởng hợp lý: nạp model mất vài phút, vậy hibernate để giữ sẵn. Nhưng:

- Hibernate lưu **RAM**, còn model đang nằm trong **VRAM** của GPU.
- Các họ G và P không có trong danh sách hỗ trợ.

Cách khả thi để giảm thời gian nạp model: AMI đóng sẵn, lưu model trên NVMe cục bộ hoặc EBS nhanh ([section 6](../06-ec2-instance-storage/report.md)), hoặc giữ sẵn một máy tối thiểu.

Hibernate hợp với: máy dev có index hoặc dữ liệu lớn trong RAM; sandbox của agent cần dừng rồi tiếp tục đúng phiên làm việc. Lưu ý kết nối tới database, Redis và LLM sẽ đứt trong lúc ngủ, nên harness phải tự kết nối lại. Credential đã cache có thể đã hết hạn.

### 4.4 Container và metadata

Worker chạy trong Docker trên EC2, role đã gắn, chạy trực tiếp trên host thì được nhưng trong container báo không tìm thấy credential.

Nguyên nhân thường gặp: hop limit của IMDSv2 đang là **1**, và mạng bridge của Docker thêm một chặng. Giá trị mặc định tùy AMI: **Amazon Linux 2023 là 2**, còn AMI không đặt `imds-support: v2.0` là 1. Launch template hoặc cấu hình của tài khoản có thể ghi đè. Kiểm tra giá trị thật trên máy trước khi sửa.

```bash
aws ec2 modify-instance-metadata-options \
  --instance-id i-0123456789abcdef0 \
  --http-tokens required \
  --http-put-response-hop-limit 2
```

Đánh đổi: hop limit 2 cho **mọi** container trên máy đọc được credential của role, gồm cả container chạy tool của agent. Nếu máy có sandbox không tin cậy, **đặt rõ** hop limit là 1 (đừng dựa vào mặc định), chặn địa chỉ metadata từ sandbox, và tốt nhất là tách sandbox sang máy khác không có role.

### 4.5 ENI để failover một service có trạng thái

License hoặc allowlist gắn với một IP hoặc MAC, và service chỉ chạy một bản. Đặt IP đó trên ENI phụ; khi máy chính hỏng, gắn ENI sang máy dự phòng **cùng AZ**. Với API không trạng thái, load balancer đơn giản và tốt hơn.

### 4.6 Mỗi Fargate task là một ENI

Kiến thức về ENI ở 2.3 áp dụng thẳng cho container. Mỗi task Fargate nhận một ENI, tức là **một private IP của subnet** và security group riêng. Hệ quả:

- **Subnet có thể hết IP.** AWS giữ lại 5 IP mỗi subnet, nên subnet `/28` chỉ dùng được 11.
- Khi deploy, task cũ và mới chạy **cùng lúc**. Service 6 task có thể cần 12 IP trong vài phút. Cộng thêm ALB, Lambda trong VPC và VPC endpoint.
- Task mới có IP mới. Đừng lưu IP của task; dùng load balancer hoặc service discovery.

Fargate không có placement group hay hibernate. Muốn khởi động nhanh thì giảm kích thước image và giữ sẵn số task tối thiểu.

### 4.7 Task chết ngay khi khởi động vì không có đường ra

Triệu chứng: task dừng trước khi code chạy, lý do `ResourceInitializationError`, không kéo được secret hoặc image. Log ứng dụng trống vì ứng dụng chưa từng chạy.

Nguyên nhân thường gặp: task nằm trong private subnet nhưng không có đường tới ECR, Secrets Manager hoặc SSM.

| Cách sửa | Ưu | Nhược |
|---|---|---|
| Public subnet + gán public IP | Nhanh, tiện cho lần chạy thử | Task có IP công khai; vẫn phải siết security group |
| Private subnet + NAT Gateway | Ra được mọi nơi, kể cả API của LLM | Tính phí theo giờ và theo dữ liệu |
| Private subnet + VPC endpoint | Traffic tới AWS không qua Internet | Mỗi service một endpoint; **không** tới được LLM bên ngoài |

Gọi LLM bên ngoài AWS thì bắt buộc phải có đường ra Internet. Mẫu phổ biến: NAT cho provider bên ngoài, cộng **S3 Gateway Endpoint** để dữ liệu S3 không đi qua NAT. Chi tiết ở [section 26](../26-amazon-vpc/README.md).

### 4.8 Allowlist IP theo cả hai chiều

**Chiều vào.** API Gateway của bạn chỉ nhận request từ danh sách IP. Phía gọi phải có IP cố định, nên đặt họ sau NAT Gateway có Elastic IP. Allowlist IP là lớp phụ và không thay cho xác thực.

**Chiều ra.** Lambda gọi server GPU on-premises, và server chỉ mở cho một IP. Lambda mặc định **không có IP nguồn cố định**. Cách làm:

```mermaid
flowchart LR
  l["Lambda<br/>private subnet"] --> nat["NAT Gateway<br/>Elastic IP"]
  nat --> igw["Internet Gateway"]
  igw --> fw["Firewall on-premises<br/>chỉ cho phép IP này"]
  fw --> gpu["Server GPU"]
```

Để chịu được việc mất một AZ, thường có mỗi AZ một NAT Gateway. Khi đó đối tác phải cho phép **tất cả** Elastic IP của chúng.

Bẫy hay thi: đặt Lambda vào **public subnet không làm nó ra được Internet**, vì Lambda không được gán public IP. Phải là private subnet kèm NAT.

Nếu nhiều hệ thống cần kết nối riêng tư lâu dài, xét VPN hoặc Direct Connect thay cho mở cổng ra Internet.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Độ trễ mạng thấp nhất giữa các máy | Cluster placement group |
| Vài máy quan trọng, không hỏng cùng lúc | Spread placement group |
| Hadoop, Cassandra, Kafka quy mô lớn | Partition placement group |
| Đồng bộ thời gian cỡ micro giây | Precision time placement group |
| Chuyển private IP hoặc MAC sang máy dự phòng cùng AZ | ENI phụ |
| Khởi tạo lâu, cần giữ trạng thái RAM | Hibernate |
| IP cố định để đối tác allowlist | Elastic IP (thường ở NAT Gateway) |
| Lấy thông tin máy từ bên trong máy | Instance metadata |
| Lambda trong VPC cần ra Internet | Private subnet + NAT Gateway |
| Lambda hoặc Fargate cần IP nguồn cố định | NAT Gateway có Elastic IP |
| Fargate không khởi động được vì hết IP | Subnet quá nhỏ; mỗi task một ENI |

## 6. Câu hỏi luyện tập

**Câu 1.** Mô phỏng HPC cần độ trễ mạng thấp nhất giữa 16 máy. Chấp nhận rủi ro khi AZ lỗi.

- A. Spread, một AZ
- B. Partition, ba AZ
- C. Cluster, một AZ
- D. Không dùng placement group, bật Elastic IP

<details><summary>Đáp án</summary>

**C.** Đề đã nói chấp nhận rủi ro AZ. A còn sai vì tối đa 7 máy mỗi AZ.

</details>

**Câu 2.** Cần 12 máy, mỗi máy trên phần cứng riêng, dùng một spread placement group. Tối thiểu mấy AZ?

- A. 2
- B. 1
- C. 3
- D. 12

<details><summary>Đáp án</summary>

**A.** Mỗi AZ tối đa 7 máy, nên hai AZ chứa được 14.

</details>

**Câu 3.** Một máy có public IP tự cấp (không phải Elastic IP) được stop rồi start. Điều gì xảy ra?

- A. Cả hai IP giữ nguyên
- B. Private IP đổi, public IP giữ nguyên
- C. Cả hai đổi
- D. Private IP giữ nguyên, public IP đổi

<details><summary>Đáp án</summary>

**D.** Nếu chỉ **reboot** thì cả hai giữ nguyên.

</details>

**Câu 4.** Ứng dụng mất 20 phút để dựng cache trong RAM. Máy chỉ chạy giờ hành chính. Muốn tiết kiệm và sáng hôm sau dùng được ngay.

- A. Stop mỗi tối và chạy lại user data
- B. Hibernate, root EBS được mã hóa
- C. Terminate và tạo từ AMI
- D. Chuyển cache sang instance store rồi stop

<details><summary>Đáp án</summary>

**B.** RAM được ghi vào root EBS. AMI chỉ chụp ổ đĩa, không chụp RAM. Instance store mất khi stop.

</details>

**Câu 5.** Muốn bật hibernate cho một EC2 đang chạy, root EBS chưa mã hóa. Cách đúng?

- A. Bật tùy chọn hibernate khi máy đang chạy
- B. Stop máy, bật hibernate trong phần sửa cấu hình, rồi start lại
- C. Tạo máy mới có root volume mã hóa và bật hibernate lúc tạo
- D. Gắn thêm một EBS đã mã hóa

<details><summary>Đáp án</summary>

**C.** Hibernate chỉ bật được khi tạo máy, và chính root volume phải được mã hóa. Có thể tạo AMI từ máy cũ rồi khởi động máy mới từ AMI đó.

</details>

**Câu 6.** Máy chính hỏng, máy dự phòng cùng AZ phải nhận đúng private IP cũ trong thời gian ngắn.

- A. Đổi bản ghi DNS với TTL 24 giờ
- B. Tháo ENI phụ và gắn sang máy dự phòng
- C. Tạo cluster placement group
- D. Hibernate máy hỏng

<details><summary>Đáp án</summary>

**B.** Private IP, security group và MAC đi theo ENI. Nếu dự phòng ở AZ khác thì cách này không dùng được.

</details>

**Câu 7.** Cassandra 60 node, một nhóm rack hỏng không được làm mất nhiều replica của cùng dữ liệu.

- A. Partition placement group
- B. Spread placement group trong một AZ
- C. Cluster placement group
- D. Dedicated Host

<details><summary>Đáp án</summary>

**A.** Ứng dụng biết mình ở partition nào để đặt replica khác partition. B giới hạn 7 máy mỗi AZ.

</details>

**Câu 8.** Đối tác chỉ cho phép một IP nguồn. Bạn có 30 worker trong private subnet, số lượng thay đổi liên tục.

- A. Gắn Elastic IP cho từng worker
- B. Gửi danh sách private IP cho đối tác
- C. Đặt worker trong cluster placement group
- D. Cho worker ra ngoài qua NAT Gateway có Elastic IP

<details><summary>Đáp án</summary>

**D.** Mọi worker ra Internet bằng một IP. Private IP không có ý nghĩa ngoài mạng của bạn. Chi tiết NAT ở [section 26](../26-amazon-vpc/README.md).

</details>

**Câu 9.** Script `curl http://169.254.169.254/latest/meta-data/instance-id` trả về 401 trên máy mới. Vì sao?

- A. Security group chặn địa chỉ metadata
- B. Máy bắt buộc IMDSv2, cần lấy token trước
- C. Máy chưa có public IP
- D. Role thiếu quyền `ec2:DescribeInstances`

<details><summary>Đáp án</summary>

**B.** Lấy token bằng `PUT` rồi gửi kèm header. Security group không lọc traffic tới metadata, và metadata không cần quyền IAM.

</details>

**Câu 10.** Lambda gắn vào public subnet để gọi API bên ngoài nhưng luôn timeout. Sửa thế nào?

- A. Gắn Elastic IP cho Lambda
- B. Chuyển sang private subnet có route tới NAT Gateway
- C. Mở inbound 443 trên security group của Lambda cho API đó
- D. Tăng timeout của Lambda

<details><summary>Đáp án</summary>

**B.** ENI của Lambda không có public IP nên không đi qua Internet Gateway được. Nếu Lambda không cần tài nguyên trong VPC, cách đơn giản hơn là không gắn VPC.

</details>

**Câu 11.** ECS service 8 task Fargate trong một subnet `/28`. Deploy kiểu chạy song song bản cũ và mới bị kẹt, task mới không khởi động. Vì sao?

- A. Fargate giới hạn 8 task mỗi service
- B. Security group có quá nhiều rule
- C. Subnet chỉ có 11 IP dùng được, trong khi cần 16
- D. Cần bật placement group kiểu Spread

<details><summary>Đáp án</summary>

**C.** Mỗi task cần một IP. Dùng subnet lớn hơn và trải nhiều AZ.

</details>

**Câu 12.** Fargate task trong private subnet dừng với `ResourceInitializationError` khi lấy secret. Quy định cấm traffic đi qua Internet. Task chỉ dùng dịch vụ AWS.

- A. Gán public IP cho task
- B. Thêm NAT Gateway
- C. Ghi secret thẳng vào image để task không phải gọi Secrets Manager
- D. Tạo VPC endpoint cho Secrets Manager, ECR và các dịch vụ liên quan

<details><summary>Đáp án</summary>

**D.** NAT Gateway cũng sửa được lỗi, nhưng tạo đường ra Internet cho task, trái với quy định. C làm lộ secret cho mọi người đọc được image.

</details>

### Luyện thêm

**Câu 13.** Website chạy trên một EC2 với Elastic IP. Công ty muốn tăng lên nhiều máy, thay máy bất kỳ lúc nào mà người dùng không bị ảnh hưởng.

- A. Gắn cùng một Elastic IP cho mọi máy
- B. Load balancer phía trước, tên miền trỏ vào load balancer
- C. Mỗi máy một Elastic IP, người dùng tự chọn
- D. Ghi private IP vào DNS công khai

<details><summary>Đáp án</summary>

**B.** Elastic IP chỉ gắn vào một máy tại một thời điểm. Đây là lời khuyên trong slide: ưu tiên load balancer và DNS.

</details>

**Câu 14.** Cassandra cần đặt trong partition placement group trên 3 AZ. Tối đa bao nhiêu partition?

- A. 3
- B. 7
- C. 21
- D. 100

<details><summary>Đáp án</summary>

**C.** Tối đa 7 partition mỗi AZ, nhân với 3 AZ.

</details>

**Câu 15.** Máy chính ở `ap-northeast-1a` hỏng. Có thể gắn ENI phụ của nó sang máy dự phòng ở `ap-northeast-1c` không?

- A. Có, trong cùng Region là được
- B. Có, nếu cùng security group
- C. Có, nếu bật Multi-Attach
- D. Không, ENI thuộc một AZ

<details><summary>Đáp án</summary>

**D.** Failover khác AZ thì dùng load balancer hoặc đổi DNS.

</details>

**Câu 16.** Điều kiện nào bắt buộc để hibernate? (Chọn hai)

- A. Root volume là EBS được mã hóa
- B. Máy bare metal
- C. Bật hibernate lúc tạo máy
- D. Có Elastic IP
- E. Dùng instance store làm root

<details><summary>Đáp án</summary>

**A và C.** RAM được ghi vào root EBS nên phải mã hóa và đủ chỗ. Bare metal không hỗ trợ.

</details>

**Câu 17.** Ứng dụng chạy trực tiếp trên EC2 lấy được credential của role, nhưng khi chạy trong Docker (mạng bridge) thì không. Máy bắt buộc IMDSv2, hop limit là 1.

- A. Tăng hop limit lên 2, sau khi cân nhắc container không tin cậy trên cùng máy
- B. Ghi access key của một IAM user vào image để container khỏi cần metadata
- C. Mở inbound 80 trên security group
- D. Tạo role riêng cho Docker daemon

<details><summary>Đáp án</summary>

**A.** Mạng bridge thêm một chặng nên gói trả lời không tới được container.

</details>

**Câu 18.** Hóa đơn có khoản lớn cho địa chỉ IPv4 công khai. 40 worker đều có public IP nhưng chỉ gọi ra ngoài.

- A. Đổi toàn bộ public IP thành Elastic IP để chỉ trả tiền khi máy chạy
- B. Tắt security group
- C. Chuyển worker vào private subnet, ra ngoài qua NAT Gateway và VPC endpoint
- D. Gộp worker vào cluster placement group

<details><summary>Đáp án</summary>

**C.** Elastic IP cũng tính phí. Nhớ so sánh với phí của NAT Gateway và dùng gateway endpoint cho S3.

</details>

**Câu 19.** Thêm một máy vào cluster placement group đang chạy thì gặp lỗi thiếu capacity. Cách khắc phục hợp lý?

- A. Chuyển group sang nhiều AZ
- B. Stop rồi start tất cả máy trong group
- C. Gắn thêm ENI
- D. Bật hibernate

<details><summary>Đáp án</summary>

**B.** Các máy có thể được đặt lại sang phần cứng đủ chỗ. Tốt nhất là khởi động tất cả trong một yêu cầu ngay từ đầu.

</details>

**Câu 20.** Ba node quản lý trạng thái quan trọng, yêu cầu không bao giờ nằm chung một phần cứng vật lý.

- A. Cluster placement group
- B. Spread placement group
- C. Dedicated Host duy nhất
- D. Cùng một subnet

<details><summary>Đáp án</summary>

**B.** Mỗi máy một phần cứng riêng. C đặt cả ba lên cùng một máy chủ.

</details>

**Câu 21.** Lambda gắn VPC để đọc RDS. Hàm cũng cần đọc S3, và quy định cấm đi ra Internet. Chi phí thấp nhất?

- A. NAT Gateway
- B. Gán public IP cho Lambda
- C. Chuyển RDS ra public subnet
- D. S3 gateway endpoint

<details><summary>Đáp án</summary>

**D.** Gateway endpoint cho S3 không tính phí thêm. A tạo đường ra Internet và tốn phí.

</details>

**Câu 22.** Máy chạy sandbox cho agent dùng Amazon Linux 2023 và có gắn role. Làm gì để code trong container sandbox không lấy được credential? Chọn cách tốt nhất.

- A. Giữ nguyên máy, tin rằng hop limit mặc định đã chặn request từ container
- B. Yêu cầu model không gọi `169.254.169.254`
- C. Chạy sandbox trên máy riêng không gắn role, và chặn địa chỉ metadata
- D. Thêm rule deny vào security group

<details><summary>Đáp án</summary>

**C.** AL2023 mặc định hop limit là 2, nên container đọc được metadata. Security group không có deny và không lọc địa chỉ này.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] IP nào đổi khi reboot, stop và thay máy
- [ ] Chọn placement group cho ba bài toán: training phân tán, 3 node quan trọng, Kafka 50 node
- [ ] Vì sao ENI không dùng để failover sang AZ khác
- [ ] Bốn điều kiện chính của hibernate, và vì sao nó không giữ được model trên GPU
- [ ] Vì sao container trên EC2 có thể không lấy được credential, và rủi ro khi tăng hop limit
- [ ] Vì sao deploy có thể làm hết IP trong subnet
- [ ] Cách cho Lambda hoặc Fargate một IP nguồn cố định

## Nguồn

- [Placement strategies](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/placement-strategies.html)
- [Điều kiện hibernate](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/hibernating-prerequisites.html)
- [Elastic IP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/elastic-ip-addresses-eip.html)
- [Elastic network interface](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-eni.html)
- [Vòng đời EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html)
- [Cấu hình IMDS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html) và [giá trị mặc định cho máy mới](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)
- [Mạng của Fargate task](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html) và [lỗi ResourceInitializationError](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/resource-initialization-error.html)
- [Lambda ra Internet từ VPC](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc-internet.html)
- [Kích thước subnet](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)

Trước: [04 · EC2 Basics](../04-ec2-basics/report.md) · Tiếp theo: [06 · EC2 Instance Storage](../06-ec2-instance-storage/report.md)
