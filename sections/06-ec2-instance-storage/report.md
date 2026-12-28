# 06 · EC2 Instance Storage · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 25/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Ba loại lưu trữ, chọn theo hai câu hỏi: **mất dữ liệu có sao không** và **bao nhiêu máy cần dùng chung**.

| | Instance Store | EBS | EFS |
|---|---|---|---|
| Bản chất | Đĩa gắn trong máy chủ vật lý | Ổ đĩa qua mạng | Hệ thống file NFS qua mạng |
| Tốc độ | Nhanh nhất | Nhanh, chọn được mức | Độ trễ cao hơn, tổng băng thông lớn |
| Stop máy | **Mất dữ liệu** | Giữ | Giữ |
| Dùng chung | Không | Một máy (trừ Multi-Attach) | Hàng nghìn máy, nhiều AZ |
| Phạm vi | Một máy | Một AZ | Cả Region |
| Trả tiền | Kèm giá máy | Theo dung lượng **cấp phát** | Theo dung lượng **sử dụng** |
| Hệ điều hành | Mọi loại | Mọi loại | Chỉ Linux |

Dữ liệu dùng qua API, không cần mount như ổ đĩa, thường thuộc về **S3** ([section 11](../11-amazon-s3/README.md)).

## 2. Kiến thức cần hiểu

### 2.1 EBS cơ bản (tr. 2–5)

- Ổ đĩa qua mạng, tháo từ máy này và gắn sang máy khác trong **cùng AZ**.
- Trả tiền theo dung lượng đã cấp, dù chưa dùng hết.
- Tăng dung lượng được khi đang chạy. **Ngoài slide:** không giảm được.
- **Delete on Termination** (tr. 5): root volume **mặc định bị xóa**, volume gắn thêm **mặc định được giữ**.

### 2.2 Snapshot (tr. 6–7)

- Bản sao tại một thời điểm. Không bắt buộc tháo volume, nhưng nên làm để dữ liệu nhất quán.
- **Chuyển AZ**: snapshot → tạo volume mới ở AZ đích. **Chuyển Region**: snapshot → copy sang Region → tạo volume.
- **Ngoài slide:** snapshot là gia tăng (incremental); snapshot sau chỉ lưu block đã đổi.

| Tính năng | Dùng để | Điều cần nhớ |
|---|---|---|
| Snapshot Archive | Lưu lâu, rẻ hơn đến 75% | Khôi phục mất 24–72 giờ; hợp khi giữ từ 90 ngày |
| Recycle Bin | Cứu snapshot xóa nhầm | Giữ từ 1 ngày đến 1 năm |
| Fast Snapshot Restore | Volume đạt đủ hiệu năng ngay | Đắt; bật theo từng snapshot và từng AZ |

Vì sao cần Fast Snapshot Restore? Volume tạo từ snapshot phải tải block từ S3 về trong lần đọc đầu, nên lúc đầu chậm.

### 2.3 AMI (tr. 8–9)

- AMI = hệ điều hành + phần mềm + cấu hình đóng sẵn. Tạo AMI cũng tạo snapshot EBS.
- Thuộc một **Region**, copy sang Region khác được.
- Nguồn: AWS cung cấp, tự tạo, hoặc Marketplace.
- Quy trình: cấu hình máy → stop để bảo đảm toàn vẹn → tạo AMI → khởi động máy mới từ AMI.

| | User data | AMI |
|---|---|---|
| Thời điểm cài | Mỗi lần có máy mới | Một lần, khi build AMI |
| Khởi động | Chậm hơn | Nhanh |
| Cập nhật | Sửa script | Build AMI mới |

Cách làm phổ biến: phần nặng, ít đổi vào AMI; phần nhỏ, theo môi trường vào user data.

### 2.4 Instance Store (tr. 10–11)

- IOPS rất cao: bảng tr. 11 cho thấy `i3.16xlarge` đọc ngẫu nhiên 3,3 triệu IOPS, so với tối đa 256.000 của io2.
- Mất dữ liệu khi **stop, hibernate, terminate** hoặc hỏng phần cứng. **Reboot thì vẫn còn.**
- Dùng cho cache, buffer, dữ liệu tạm. Sao lưu và nhân bản là việc của bạn.

### 2.5 Các loại EBS (tr. 12–16)

| Loại | IOPS tối đa | Throughput tối đa | Boot | Chọn khi |
|---|---|---|---|---|
| **gp3** | 80.000 | 2.000 MiB/s | Có | Mặc định cho hầu hết |
| gp2 | 16.000 | 250 MiB/s | Có | Hệ thống cũ |
| **io2 Block Express** | 256.000 | 4.000 MiB/s | Có | Database quan trọng, độ trễ dưới 1 ms |
| io1 | 64.000 | 1.000 MiB/s | Có | Thế hệ trước của io2 |
| **st1** (HDD) | 500 | 500 MiB/s | **Không** | Big data, log, đọc tuần tự |
| **sc1** (HDD) | 250 | 250 MiB/s | **Không** | Ít truy cập, rẻ nhất |

- **gp2 và gp3:** gp2 có 3 IOPS mỗi GiB, muốn nhanh hơn phải mua ổ lớn hơn. gp3 có sẵn 3.000 IOPS và 125 MiB/s, tăng IOPS và throughput độc lập với dung lượng.
- **IOPS** quan trọng với đọc ghi nhỏ, ngẫu nhiên (database). **Throughput** quan trọng với đọc ghi lớn, tuần tự (log, model weight).
- Hiệu năng thật còn bị giới hạn bởi băng thông EBS của loại máy.

### 2.6 Multi-Attach (tr. 17)

- Chỉ io1 và io2, tối đa **16 máy**, cùng **một AZ**.
- Mọi máy đều đọc và ghi được, nên cần **file system hiểu cluster**. Dùng XFS hoặc EXT4 sẽ hỏng dữ liệu.
- Không thay cho EFS.

### 2.7 Mã hóa EBS (tr. 18–19)

Volume mã hóa thì dữ liệu lưu trữ, dữ liệu truyền giữa máy và volume, snapshot, và volume tạo từ snapshot đều được mã hóa. Dùng KMS (AES-256), ảnh hưởng độ trễ rất nhỏ.

Không mã hóa trực tiếp volume có sẵn. Cách làm trong slide:

```text
Volume chưa mã hóa → snapshot → copy snapshot, bật mã hóa → volume mới → gắn lại
```

**Ngoài slide:** có thể bật mã hóa ngay khi tạo volume từ snapshot chưa mã hóa, bỏ qua bước copy. Nên bật *encryption by default* cho từng Region.

### 2.8 EFS (tr. 20–23)

- NFSv4.1, nhiều máy và nhiều AZ cùng mount, tự co giãn, trả theo dung lượng dùng.
- Kiểm soát truy cập mạng bằng security group (NFS dùng cổng 2049, **ngoài slide**).
- Chỉ cho Linux. Giá khoảng 3 lần gp2 theo slide.

| Nhóm | Lựa chọn |
|---|---|
| Performance mode | General Purpose (mặc định), Max I/O |
| Throughput mode | Elastic (tải khó đoán), Provisioned (biết trước), Bursting (theo dung lượng) |
| Storage class | Standard, Infrequent Access, Archive; chuyển bằng lifecycle policy |
| Độ bền | Standard (nhiều AZ), One Zone (một AZ, rẻ hơn) |

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| gp3: tr. 13 ghi 80.000 IOPS, bảng ảnh tr. 16 ghi 16.000 | **80.000 IOPS, 2.000 MiB/s, 64 TiB** là số đúng. Bảng ở tr. 16 là ảnh cũ | Đề cũ có thể dùng mốc 16.000; đọc kỹ các đáp án còn lại |
| EBS khóa trong một AZ | gp3 và io2 có tùy chọn **Multi-AZ**, nhân bản đồng bộ sang AZ thứ hai. Volume thường vẫn khóa trong một AZ | Mặc định vẫn là "snapshot rồi tạo lại ở AZ khác" |
| 6 loại volume | Thêm **gp3a** và **io2a**, tính tiền theo dung lượng thực dùng | Slide v50 chưa có; chỉ chọn khi đề nhắc tới |
| EFS Elastic: 3 GiB/s đọc, 1 GiB/s ghi | Tối đa 20–60 GiB/s đọc và 1–5 GiB/s ghi, tùy Region | Nhớ khi nào chọn Elastic, không cần nhớ số |
| Max I/O cho big data | Là thế hệ cũ, không dùng chung với Elastic. AWS khuyên General Purpose | Đề cũ vẫn có thể hỏi Max I/O |
| EFS Archive, IA | Vẫn đúng | Ít truy cập → lifecycle policy |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Đặt dữ liệu ở đâu

| Dữ liệu | Chọn | Lý do |
|---|---|---|
| PDF gốc, kết quả parse, artifact của agent | **S3** | Bền, rẻ, mọi worker đọc được |
| Data của PostgreSQL, OpenSearch | **EBS gp3**, lên io2 khi đo thấy cần | Độ trễ thấp, bền |
| File tạm khi parse, cache embedding | **Instance store** hoặc đĩa tạm | Mất thì làm lại |
| Model weight khi chạy | S3 làm bản gốc, **instance store** làm cache | Đọc nhanh, luôn tải lại được |
| Workspace dùng chung giữa nhiều máy | **EFS** | Nhiều máy cùng đọc ghi file |
| Checkpoint training trên Spot | Ghi nhanh ra đĩa cục bộ rồi **đẩy lên S3** | Máy có thể bị thu hồi |

Không đặt dữ liệu PostgreSQL, OpenSearch hoặc SQLite trên EFS. Chúng cần độ trễ thấp và cơ chế khóa file mà NFS không phù hợp.

### 4.2 Bẫy Docker volume trên EC2

Chạy Docker Compose với named volume cho PostgreSQL, OpenSearch, Redis và MinIO trên một EC2. Named volume nằm ở `/var/lib/docker/volumes`, tức là trên **root volume**. Root volume mặc định bị xóa khi terminate, nên **terminate máy là mất toàn bộ database**.

Cách sửa, theo thứ tự:

1. Gắn một EBS riêng cho dữ liệu và mount làm nơi lưu volume.
2. Tắt Delete on Termination cho volume dữ liệu.
3. Lập lịch snapshot, và **thử khôi phục**.
4. Về lâu dài chuyển sang RDS, OpenSearch Service và S3.

Snapshot khi database đang ghi chỉ tương đương trạng thái mất điện đột ngột. PostgreSQL phục hồi được từ WAL nếu toàn bộ dữ liệu nằm trên một volume, nhưng vẫn nên có thêm backup logic hoặc `pg_basebackup`.

### 4.3 Nạp model 40 GiB mất bao lâu

Thời gian đọc tối thiểu, chưa kể nạp vào GPU:

| Nguồn | Throughput | Thời gian |
|---|---|---|
| gp3 mặc định | 125 MiB/s | 40 × 1024 ÷ 125 ≈ **328 giây** |
| gp3 cấu hình 1.000 MiB/s | 1.000 MiB/s | ≈ **41 giây** |

- gp3 cho 0,25 MiB/s trên mỗi IOPS, nên 1.000 MiB/s cần ít nhất 4.000 IOPS.
- Máy phải có băng thông EBS tương ứng, nếu không throughput mua thêm là lãng phí.
- Nếu model nằm trong AMI, volume mới còn phải tải block từ S3 ở lần đọc đầu và có thể **chậm hơn** bảng trên. Các lựa chọn: Fast Snapshot Restore, hoặc tải song song từ S3 về NVMe cục bộ khi khởi động.

Hãy đo trước khi mua thêm IOPS. Với model weight, chỉ số quan trọng là **throughput**.

### 4.4 Workspace của agent harness

Agent chạy nhiều bước, đọc ghi file, và có thể tiếp tục trên worker khác.

| Cách | Hợp khi | Điểm yếu |
|---|---|---|
| Đĩa cục bộ + đồng bộ S3 cuối mỗi bước | Mặc định nên dùng | Mất phần chưa đồng bộ khi máy chết |
| EFS, mỗi phiên một thư mục | Nhiều máy cần thấy cùng file ngay | Chậm với nhiều file nhỏ như `node_modules`, `.git` |
| EBS riêng cho mỗi phiên | Workspace lớn, một máy | Khóa AZ, phải tháo và gắn |

Nếu dùng EFS cho nhiều tenant, dùng **EFS access point** (ngoài slide) để ép thư mục gốc và user ID cho từng tenant, thay vì chỉ dựa vào đường dẫn trong code.

### 4.5 AMI cho worker

AMI chứa: Docker, driver GPU nếu cần, agent giám sát, image đã kéo sẵn. **Không** chứa `.env`, access key hoặc dữ liệu khách hàng, vì mọi máy và mọi người được chia sẻ AMI đều đọc được. Lấy secret lúc chạy bằng role ([section 3](../03-iam/report.md)).

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| IOPS cực cao, dữ liệu tạm, mất cũng được | Instance store |
| Nhiều EC2 Linux ở nhiều AZ dùng chung file | EFS |
| Nhiều EC2 **Windows** dùng chung file | FSx for Windows ([section 15](../15-aws-storage-extras/README.md)) |
| Database cần IOPS cao, ổn định, dưới 1 ms | io2 Block Express |
| Tăng IOPS mà không tăng dung lượng | gp3 |
| Log, big data, đọc tuần tự, rẻ | st1 |
| Ít truy cập, rẻ nhất trong EBS | sc1 |
| Chuyển EBS sang AZ khác | Snapshot rồi tạo lại |
| Một volume cho nhiều máy cùng AZ, app hiểu cluster | io1/io2 Multi-Attach |
| Giữ dữ liệu root sau terminate | Tắt Delete on Termination |
| Khởi động nhanh, phần mềm cài sẵn | AMI |
| Volume từ snapshot phải nhanh ngay | Fast Snapshot Restore |
| Tải EFS khó đoán | Elastic throughput |

## 6. Câu hỏi luyện tập

**Câu 1.** Website chạy trên EC2 Linux ở ba AZ, mọi máy phải đọc ghi chung thư mục ảnh qua giao diện file.

- A. EBS gp3 gắn cho cả ba máy
- B. Instance store và rsync
- C. EFS
- D. io2 Multi-Attach

<details><summary>Đáp án</summary>

**C.** gp3 không gắn nhiều máy. Multi-Attach chỉ trong một AZ và cần file system hiểu cluster.

</details>

**Câu 2.** Cache phân tán cần IOPS cao nhất. Dữ liệu đã nhân bản giữa các node và dựng lại được.

- A. Instance store
- B. io2 Block Express
- C. EFS Max I/O
- D. gp3 với 80.000 IOPS

<details><summary>Đáp án</summary>

**A.** Đề đã xử lý nhược điểm mất dữ liệu bằng nhân bản. Đĩa cục bộ nhanh hơn mọi lựa chọn qua mạng.

</details>

**Câu 3.** EBS 100 GiB ở `us-east-1a` cần dùng cho EC2 ở `us-east-1b`.

- A. Tháo volume và gắn sang máy mới
- B. Tạo snapshot, rồi tạo volume ở `us-east-1b`
- C. Bật Multi-Attach
- D. Đổi thuộc tính AZ của volume

<details><summary>Đáp án</summary>

**B.** Volume thường khóa trong một AZ. Snapshot thuộc Region nên tạo volume ở AZ nào cũng được, không cần copy.

</details>

**Câu 4.** Volume gp2 500 GiB có 1.500 IOPS nền. Ứng dụng cần 6.000 IOPS, dung lượng vẫn đủ. Tiết kiệm nhất?

- A. Tăng gp2 lên 2.000 GiB
- B. Chuyển sang st1
- C. Chuyển sang io2 với 6.000 IOPS
- D. Chuyển sang gp3 và cấp 6.000 IOPS

<details><summary>Đáp án</summary>

**D.** gp3 tách IOPS khỏi dung lượng. A phải mua 1.500 GiB thừa. C đáp ứng được nhưng đắt hơn. B tối đa 500 IOPS.

</details>

**Câu 5.** Mã hóa một EBS volume đang có dữ liệu.

- A. Snapshot, copy snapshot có mã hóa, tạo volume mới, gắn thay
- B. Bật mã hóa trong phần sửa volume
- C. Gắn IAM role có quyền KMS vào EC2
- D. Bật Delete on Termination

<details><summary>Đáp án</summary>

**A.** Không bật mã hóa trực tiếp cho volume đã tồn tại.

</details>

**Câu 6.** EC2 có root volume và một volume dữ liệu gắn thêm, dùng cấu hình mặc định. Terminate máy thì sao?

- A. Cả hai bị xóa
- B. Cả hai được giữ
- C. Root bị xóa, volume dữ liệu được giữ
- D. Root được giữ, volume dữ liệu bị xóa

<details><summary>Đáp án</summary>

**C.** Volume được giữ vẫn tính tiền. Volume mồ côi là nguồn lãng phí hay gặp.

</details>

**Câu 7.** Dữ liệu trên instance store còn lại sau thao tác nào?

- A. Stop rồi start
- B. Reboot
- C. Hibernate
- D. Đổi loại instance

<details><summary>Đáp án</summary>

**B.** Đổi loại instance yêu cầu stop máy nên cũng mất dữ liệu.

</details>

**Câu 8.** Hệ thống xử lý log lớn, đọc ghi tuần tự, cần throughput với chi phí thấp. Không phải ổ boot.

- A. io2
- B. gp2
- C. sc1
- D. st1

<details><summary>Đáp án</summary>

**D.** Dữ liệu được truy cập thường xuyên nên st1 hợp hơn sc1.

</details>

**Câu 9.** Kỹ sư từng xóa nhầm snapshot quan trọng. Cần cách khôi phục trong 30 ngày sau khi xóa, ít vận hành nhất.

- A. Recycle Bin với quy tắc giữ 30 ngày
- B. Snapshot Archive
- C. Fast Snapshot Restore
- D. Lambda copy mọi snapshot sang Region khác

<details><summary>Đáp án</summary>

**A.** B giảm chi phí lưu lâu dài, C tăng tốc khôi phục. D làm được nhưng tốn công và chi phí.

</details>

**Câu 10.** Máy trong Auto Scaling group mất 12 phút để cài phần mềm bằng user data, quá chậm khi tải tăng.

- A. Chuyển sang instance lớn nhất
- B. Dùng EFS One Zone
- C. Tạo AMI đã cài sẵn phần mềm
- D. Bật Multi-Attach

<details><summary>Đáp án</summary>

**C.** Phần cài đặt chuyển sang lúc build. User data chỉ còn cấu hình nhỏ theo môi trường.

</details>

**Câu 11.** Hai EC2 cùng AZ gắn chung io2 Multi-Attach, định dạng EXT4, và dữ liệu bị hỏng. Vì sao?

- A. io2 không hỗ trợ Multi-Attach
- B. EXT4 không phối hợp ghi giữa nhiều máy
- C. Hai máy phải ở hai AZ khác nhau
- D. Volume chưa được mã hóa

<details><summary>Đáp án</summary>

**B.** Cần file system hiểu cluster, hoặc ứng dụng tự điều phối ghi. Nếu chỉ cần chia sẻ file, dùng EFS.

</details>

**Câu 12.** Máy suy luận mới tạo từ AMI nạp model rất chậm ở lần đầu, các lần sau nhanh. Volume là gp3 với throughput cao. Giải thích và xử lý?

- A. gp3 cần thời gian tích credit; đổi sang gp2
- B. Security group giới hạn băng thông; mở thêm cổng
- C. KMS mã hóa chậm; tắt mã hóa
- D. Block được tải từ snapshot trong lần đọc đầu; bật Fast Snapshot Restore

<details><summary>Đáp án</summary>

**D.** Đây là quá trình khởi tạo volume. gp3 không dùng burst credit, gp2 mới dùng. Mã hóa EBS ảnh hưởng độ trễ rất nhỏ.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Chọn instance store, EBS, EFS hoặc S3 cho từng loại dữ liệu trong một hệ thống RAG
- [ ] Dữ liệu nào còn, dữ liệu nào mất khi reboot, stop và terminate
- [ ] Khi nào cần IOPS, khi nào cần throughput
- [ ] Vì sao gp3 thường tốt hơn gp2
- [ ] Cách chuyển EBS sang AZ khác, sang Region khác, và cách mã hóa volume cũ
- [ ] Vì sao Multi-Attach không thay được EFS
- [ ] Vì sao Docker named volume trên root EBS có thể làm mất database

## Nguồn

- [Các loại EBS volume](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html) và [gp3](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [EBS Multi-Attach](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes-multi.html) và [EBS Multi-AZ](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html)
- [Khởi tạo volume](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html) và [Fast Snapshot Restore](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-fast-snapshot-restore.html)
- [Mã hóa EBS](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-encryption.html)
- [Vòng đời dữ liệu instance store](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-store-lifetime.html)
- [Hiệu năng EFS](https://docs.aws.amazon.com/efs/latest/ug/performance.html)

Trước: [05 · EC2 Associate](../05-ec2-associate/report.md) · Tiếp theo: [07 · High Availability and Scalability](../07-high-availability-and-scalability/README.md)
