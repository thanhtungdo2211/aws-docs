# 05 · EC2 Associate · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 25/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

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

Mẹo nhớ: **Cluster = nhanh. Spread = ít máy, an toàn. Partition = nhiều máy, tự nhân bản dữ liệu.**

Spread và Partition trải được nhiều AZ. Cluster thì không.

### 2.3 ENI (tr. 13)

ENI là card mạng ảo trong VPC, mang theo:

- Private IPv4 chính và các IP phụ
- Elastic IP hoặc public IP
- Security group
- MAC address

ENI phụ tháo được khỏi máy A và gắn sang máy B, mọi thuộc tính trên đi theo. ENI **khóa trong một AZ**, nên không dùng để failover sang AZ khác. **Ngoài slide:** không tháo được ENI chính của máy.

### 2.4 Stop, terminate, hibernate, reboot (tr. 14–16)

| | Reboot | Stop | Hibernate | Terminate |
|---|---|---|---|---|
| RAM | Mất | Mất | **Giữ** (ghi vào root EBS) | Mất |
| EBS root | Giữ | Giữ | Giữ | Mặc định bị xóa |
| Instance store | **Giữ** | Mất | Mất | Mất |
| Public IP | Giữ | Đổi | Đổi | Mất |
| User data chạy lại | Không | Không | Không | — |
| Tiền máy khi dừng | — | Không | Không | Không |

Khi stop hoặc hibernate, bạn vẫn trả tiền EBS và Elastic IP.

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
| Cluster: 10 Gbps giữa các máy | 10 Gbps là giới hạn cho **một luồng**. Tổng băng thông tùy loại máy | Vẫn chọn Cluster khi cần độ trễ thấp |
| Hibernate hỗ trợ C3, C4, C5... | Hỗ trợ rất nhiều họ mới (M7, C8, R9...). Danh sách không có họ GPU G và P | Nhớ điều kiện, không cần nhớ họ máy |
| Không SSH được bằng private IP | Đúng khi đi từ Internet; được nếu có VPN hoặc Endpoint | Máy trong private subnet → Session Manager hoặc Endpoint |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Đừng ghi cứng IP vào cấu hình

Agent API trỏ tới OpenSearch bằng public IP. Cuối tuần tắt máy dev để tiết kiệm, sáng thứ Hai mọi thứ hỏng vì IP đã đổi.

- Giữa các service trong VPC: dùng private DNS. Private IP giữ nguyên khi stop và start, nhưng sẽ khác khi **thay** máy mới.
- Người dùng truy cập: load balancer kèm tên miền.
- Traffic nội bộ đi qua public IP vừa tốn phí vừa buộc bạn mở security group rộng hơn.

**Khi nào Elastic IP hợp lý?** Đối tác hoặc provider LLM yêu cầu allowlist IP nguồn. Khi đó đặt Elastic IP ở **NAT Gateway**, để mọi worker trong private subnet ra ngoài bằng một IP cố định, thay vì gắn cho từng worker.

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

Nguyên nhân thường gặp: hop limit của IMDSv2 đang là **1**, và mạng bridge của Docker thêm một chặng. Giá trị mặc định tùy AMI: thường là 1, nhưng AMI đặt `imds-support` là `v2.0` thì mặc định là 2. Kiểm tra giá trị thật trên máy trước khi sửa.

```bash
aws ec2 modify-instance-metadata-options \
  --instance-id i-0123456789abcdef0 \
  --http-tokens required \
  --http-put-response-hop-limit 2
```

Đánh đổi: hop limit 2 cho **mọi** container trên máy đọc được credential của role, gồm cả container chạy tool của agent. Nếu máy có sandbox không tin cậy, **đặt rõ** hop limit là 1 (đừng dựa vào mặc định), chặn địa chỉ metadata từ sandbox, và tốt nhất là tách sandbox sang máy khác không có role.

### 4.5 ENI để failover một service có trạng thái

License hoặc allowlist gắn với một IP hoặc MAC, và service chỉ chạy một bản. Đặt IP đó trên ENI phụ; khi máy chính hỏng, gắn ENI sang máy dự phòng **cùng AZ**. Với API không trạng thái, load balancer đơn giản và tốt hơn.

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
- B. Stop máy rồi bật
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

## 7. Đạt section này khi bạn giải thích được

- [ ] IP nào đổi khi reboot, stop và thay máy
- [ ] Chọn placement group cho ba bài toán: training phân tán, 3 node quan trọng, Kafka 50 node
- [ ] Vì sao ENI không dùng để failover sang AZ khác
- [ ] Bốn điều kiện chính của hibernate, và vì sao nó không giữ được model trên GPU
- [ ] Vì sao container trên EC2 có thể không lấy được credential, và rủi ro khi tăng hop limit

## Nguồn

- [Placement strategies](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/placement-strategies.html)
- [Điều kiện hibernate](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/hibernating-prerequisites.html)
- [Elastic IP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/elastic-ip-addresses-eip.html)
- [Elastic network interface](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-eni.html)
- [Vòng đời EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html)
- [Cấu hình IMDS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html) và [giá trị mặc định cho máy mới](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)

Trước: [04 · EC2 Basics](../04-ec2-basics/report.md) · Tiếp theo: [06 · EC2 Instance Storage](../06-ec2-instance-storage/report.md)
