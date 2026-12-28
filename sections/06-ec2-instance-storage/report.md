# 06 · EC2 Instance Storage · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 25–28/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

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

Dữ liệu dùng qua API, không cần mount như ổ đĩa, thường thuộc về **S3** ([section 11](../11-amazon-s3/report.md)).

```mermaid
flowchart TD
  a{"Truy cập như file<br/>hay qua API?"} -->|"API"| s3["S3"]
  a -->|"File, ổ đĩa"| b{"Mất khi stop<br/>có sao không?"}
  b -->|"Không sao, cần nhanh nhất"| is["Instance store"]
  b -->|"Phải giữ"| c{"Nhiều máy, nhiều AZ<br/>cùng dùng?"}
  c -->|"Không"| ebs["EBS"]
  c -->|"Có, Linux"| efs["EFS"]
  c -->|"Có, Windows"| fsx["FSx for Windows"]
```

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
- Tạo snapshot có dùng I/O của volume, nên tránh lúc tải cao (tr. 24).

```mermaid
flowchart LR
  v1["Volume<br/>AZ-a"] -->|"snapshot"| sn["Snapshot<br/>thuộc Region"]
  sn -->|"tạo volume"| v2["Volume mới<br/>AZ-b"]
  sn -->|"copy"| sn2["Snapshot<br/>Region khác"]
  sn2 --> v3["Volume mới<br/>Region khác"]
  sn -->|"copy + mã hóa"| sn3["Snapshot<br/>đã mã hóa"]
```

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

- **io1 và io2:** IOPS mua riêng, tối đa 50 IOPS mỗi GiB với io1 và 1.000 với io2 Block Express. io1 trên máy không dùng Nitro chỉ tới 32.000 (tr. 14).
- **st1 và sc1:** từ 125 GiB tới 16 TiB (tr. 15).
- **gp2 và gp3:** gp2 có 3 IOPS mỗi GiB, muốn nhanh hơn phải mua ổ lớn hơn, tối đa 16.000 ở 5.334 GiB. Ổ gp2 nhỏ được **burst tới 3.000 IOPS**, hết credit thì chậm lại (tr. 13). gp3 có sẵn 3.000 IOPS và 125 MiB/s, tăng IOPS và throughput độc lập với dung lượng.
- **IOPS** quan trọng với đọc ghi nhỏ, ngẫu nhiên (database). **Throughput** quan trọng với đọc ghi lớn, tuần tự (log, model weight).
- Hiệu năng thật còn bị giới hạn bởi băng thông EBS của loại máy.

### 2.6 Multi-Attach (tr. 17)

- Chỉ dòng Provisioned IOPS (io1, io2, và io2a ngoài slide), tối đa **16 máy**, cùng **một AZ**.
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
- Chỉ cho Linux. Giá khoảng 3 lần gp2 theo slide. Mã hóa bằng KMS.
- Mỗi AZ cần một **mount target**, có security group riêng (tr. 25). Mount bị timeout thì kiểm tra hai thứ này trước.

```mermaid
flowchart TB
  subgraph A["AZ-a"]
    e1["EC2 / Fargate"] -->|"NFS 2049"| m1["Mount target<br/>sg-efs"]
  end
  subgraph B["AZ-b"]
    e2["EC2 / Fargate"] -->|"NFS 2049"| m2["Mount target<br/>sg-efs"]
  end
  m1 --> fs["EFS file system"]
  m2 --> fs
```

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

### 4.6 Đĩa tạm của Lambda và Fargate

| | Lambda `/tmp` | Fargate | EC2 instance store |
|---|---|---|---|
| Dung lượng | 512 MB đến 10 GB | 20 đến 200 GiB | Theo loại máy |
| Mất khi | Môi trường bị thu hồi | Task dừng | Stop, hibernate, terminate |
| Dùng lại giữa các job | **Có thể** | Có, trong cùng task | Có |

Ba lỗi hay gặp với worker xử lý tài liệu:

1. **`/tmp` của Lambda không tự sạch.** Môi trường được dùng lại thì file của job trước vẫn còn. Hậu quả: đầy đĩa sau vài chục job, và nặng hơn là đọc nhầm file của khách hàng khác. Tạo thư mục riêng cho mỗi job và xóa trong `finally`.
2. **Quên tính phần nở ra.** PDF 50 MB render thành ảnh từng trang, hoặc file Excel chuyển qua LibreOffice, có thể nở nhiều lần. Đo dung lượng đỉnh rồi mới đặt kích thước.
3. **Root filesystem chỉ đọc.** Đây là cấu hình tốt cho container, nhưng heartbeat và file tạm cần một volume ghi được, mount riêng.

```python
import tempfile
from pathlib import Path

def parse_job(job_id: str, download, parse) -> dict:
    # Thư mục riêng cho từng job, luôn được xóa kể cả khi có lỗi.
    with tempfile.TemporaryDirectory(prefix=f"{job_id}-") as workdir:
        source = Path(workdir) / "source"
        download(source)
        return parse(source, workdir=Path(workdir))
```

Kết quả phải nằm trên S3 trước khi xóa message khỏi queue. Đĩa tạm không bao giờ là nơi lưu duy nhất.

### 4.7 OpenSearch vector search: thiếu RAM hay thiếu IOPS

Đồ thị HNSW cần nằm trong RAM để tìm nhanh. Ước lượng theo tài liệu OpenSearch:

```text
RAM ≈ 1,1 × (4 × số chiều + 8 × m) × số vector      (byte, cho mỗi bản sao)
```

Ví dụ 1 triệu vector, 1.536 chiều, `m = 16`:

- 1,1 × (6.144 + 128) × 1.000.000 ≈ 6,9 tỷ byte ≈ **6,4 GiB**.
- Thêm một replica: khoảng **12,8 GiB** cho cả cluster.
- Theo mặc định của OpenSearch Service, node 32 GiB RAM có khoảng **8 GiB** cho đồ thị. Vậy cần ít nhất hai node như vậy, chưa tính tăng trưởng.

Khi tìm kiếm chậm, xem theo thứ tự:

1. Bộ nhớ đồ thị có vượt giới hạn không? Nếu có thì thêm RAM, giảm số chiều, hoặc nén vector (quantization). Mua thêm IOPS chỉ che triệu chứng.
2. Ghi, merge segment hoặc snapshot có đang chiếm đĩa không? Khi đó IOPS và throughput của gp3 mới là chỗ cần tăng.
3. Mỗi trường vector có một đồ thị riêng. Hai trường vector trên một document là gấp đôi RAM.

### 4.8 Vòng đời file trong pipeline tài liệu

| Dữ liệu | Truy cập | Xử lý |
|---|---|---|
| File gốc | Nhiều trong vài ngày đầu, sau đó hiếm | S3 Standard, chuyển lớp rẻ hơn bằng lifecycle |
| Upload nhiều phần bị bỏ dở | Không ai thấy nhưng **vẫn tính tiền** | Quy tắc hủy multipart sau vài ngày |
| Kết quả trích xuất | Đọc thường xuyên | S3 Standard |
| Snapshot EBS của database | Hiếm | Giữ theo hạn, archive nếu cần lâu dài |

Trước khi chuyển file gốc sang **Glacier Instant Retrieval**, hỏi: có hay phải parse lại toàn bộ khi đổi model không? Lớp này đọc nhanh, nhưng tính phí lấy dữ liệu và tối thiểu 90 ngày lưu trữ. Chạy lại hàng loạt có thể tốn hơn phần đã tiết kiệm. S3 học kỹ ở [section 11](../11-amazon-s3/report.md) và [12](../12-s3-advanced/report.md).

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
| Lambda cần dùng chung file lớn hơn 10 GB giữa các lần gọi | EFS mount vào Lambda |
| Fargate cần lưu trữ bền, dùng chung | EFS |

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
- B. Bật mã hóa trong phần sửa volume, không cần tạo lại hay dừng máy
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
- C. KMS giải mã chậm ở lần đọc đầu; tắt mã hóa rồi tạo lại volume từ đầu
- D. Block được tải từ snapshot trong lần đọc đầu; bật Fast Snapshot Restore

<details><summary>Đáp án</summary>

**D.** Đây là quá trình khởi tạo volume. gp3 không dùng burst credit, gp2 mới dùng. Mã hóa EBS ảnh hưởng độ trễ rất nhỏ.

</details>

**Câu 13.** Lambda xử lý tài liệu chạy tốt, nhưng sau nhiều lần gọi thì báo hết dung lượng đĩa. Mỗi file chỉ 100 MB, `/tmp` đặt 512 MB. Vì sao?

- A. Lambda giữ lại `/tmp` khi dùng lại môi trường, và code không xóa file
- B. S3 giới hạn dung lượng tải
- C. `/tmp` dùng chung cho mọi Lambda trong tài khoản nên bị hàm khác làm đầy
- D. IAM role thiếu quyền ghi

<details><summary>Đáp án</summary>

**A.** Xóa file theo từng job. Tăng `/tmp` chỉ làm lỗi đến chậm hơn.

</details>

**Câu 14.** Nhiều Fargate task ở hai AZ cần đọc ghi chung một bộ file, và dữ liệu phải còn sau khi task dừng.

- A. Ephemeral storage 200 GiB
- B. Instance store
- C. io2 Multi-Attach
- D. EFS

<details><summary>Đáp án</summary>

**D.** Ephemeral storage mất khi task dừng và không dùng chung. Multi-Attach chỉ trong một AZ và cần gắn vào EC2.

</details>

**Câu 15.** Vector search trên OpenSearch chậm dần khi số vector tăng gấp ba. CPU thấp, bộ nhớ đồ thị chạm giới hạn, đĩa đọc nhiều. Nên làm gì trước?

- A. Chuyển EBS sang io2
- B. Thêm RAM (node lớn hơn hoặc nhiều node hơn), hoặc nén vector
- C. Chuyển dữ liệu sang EFS
- D. Giảm số replica xuống 0 để mỗi node có ít dữ liệu phải ghi hơn

<details><summary>Đáp án</summary>

**B.** Đĩa đọc nhiều là hậu quả của việc đồ thị không vừa RAM. D giải phóng RAM nhưng mất dự phòng. Câu này thiên về thực tế công việc hơn là đề thi.

</details>

### Luyện thêm

**Câu 16.** Volume gp2 100 GiB chạy nhanh vào buổi sáng, đến trưa chậm hẳn. Tải không đổi. Sửa tiết kiệm nhất?

- A. Chuyển sang sc1 và tăng dung lượng để có thêm throughput
- B. Tạo thêm snapshot
- C. Chuyển sang gp3, có sẵn 3.000 IOPS không phụ thuộc credit
- D. Bật Multi-Attach

<details><summary>Đáp án</summary>

**C.** gp2 100 GiB chỉ có 300 IOPS nền; hết burst credit thì tụt về mức đó.

</details>

**Câu 17.** File trên EFS được đọc nhiều trong tuần đầu, sau đó hầu như không ai mở. Giảm chi phí, không sửa ứng dụng.

- A. EFS lifecycle policy chuyển sang Infrequent Access
- B. Chuyển toàn bộ sang instance store rồi mount lại như cũ
- C. Đổi sang Max I/O
- D. Chép tay sang EBS

<details><summary>Đáp án</summary>

**A.** File vẫn ở nguyên đường dẫn, chỉ đổi lớp lưu trữ.

</details>

**Câu 18.** EC2 ở AZ-b mount EFS bị timeout, máy ở AZ-a mount bình thường. Kiểm tra gì? (Chọn hai)

- A. IAM password policy
- B. AZ-b đã có mount target chưa
- C. Loại volume gp3
- D. Security group của mount target cho phép cổng 2049 từ máy ở AZ-b chưa
- E. Hibernate đã bật chưa

<details><summary>Đáp án</summary>

**B và D.** Timeout là vấn đề đường mạng. EFS dùng NFS qua cổng 2049.

</details>

**Câu 19.** AMI ở `us-east-1` cần dùng để khởi động máy ở `ap-northeast-1`.

- A. Dùng thẳng ID của AMI cũ
- B. Gắn EBS của máy cũ sang Region mới
- C. Copy AMI sang `ap-northeast-1`, dùng ID mới
- D. Tạo cluster placement group hai Region

<details><summary>Đáp án</summary>

**C.** AMI thuộc một Region. Bản copy có ID khác.

</details>

**Câu 20.** Snapshot phải giữ 5 năm để kiểm toán, gần như không khôi phục, chờ 3 ngày cũng được. Rẻ nhất?

- A. EBS Snapshot Archive
- B. Fast Snapshot Restore
- C. Giữ volume gp3 không gắn vào máy
- D. Recycle Bin

<details><summary>Đáp án</summary>

**A.** Rẻ hơn tới 75%, khôi phục mất 24–72 giờ. Recycle Bin chỉ giữ tối đa một năm và dành cho snapshot đã xóa.

</details>

**Câu 21.** Phải giữ root volume sau khi terminate EC2 để điều tra sự cố.

- A. Bật termination protection
- B. Tắt Delete on Termination cho root volume
- C. Dùng instance store làm root
- D. Gắn thêm một EBS

<details><summary>Đáp án</summary>

**B.** Root volume mặc định bị xóa. Termination protection chỉ chặn lệnh terminate, không giữ ổ đĩa.

</details>

**Câu 22.** Muốn dùng HDD throughput cao làm ổ boot cho rẻ.

- A. st1
- B. sc1
- C. Cả st1 và sc1 đều được, miễn là lớn hơn 125 GiB
- D. Không được; boot phải dùng dòng gp hoặc io

<details><summary>Đáp án</summary>

**D.** Chỉ SSD làm được root volume.

</details>

**Câu 23.** Database cần 150.000 IOPS bền vững, độ trễ dưới 1 ms, trên **một** volume.

- A. gp3
- B. st1
- C. io2 Block Express
- D. EFS Elastic

<details><summary>Đáp án</summary>

**C.** io2 Block Express tới 256.000 IOPS. gp3 tối đa 80.000.

</details>

**Câu 24.** Chia sẻ snapshot đã mã hóa cho tài khoản khác. Snapshot dùng key mặc định `aws/ebs`.

- A. Chia sẻ trực tiếp, vì key `aws/ebs` dùng được ở mọi tài khoản trong cùng Region
- B. Copy snapshot, mã hóa lại bằng customer managed key, chia sẻ snapshot và quyền dùng key
- C. Bật Fast Snapshot Restore
- D. Đổi snapshot sang Archive

<details><summary>Đáp án</summary>

**B.** Không chia sẻ được snapshot mã hóa bằng key do AWS quản lý, vì không sửa được key policy.

</details>

**Câu 25.** Agent làm việc trên đĩa cục bộ của Fargate, mỗi phiên khoảng 40 phút. Task bị thay khi deploy và phiên mất trắng. Cách sửa phù hợp nhất?

- A. Tăng ephemeral storage lên 200 GiB
- B. Tăng RAM của task
- C. Gắn một volume io2 Multi-Attach để task cũ và task mới cùng ghi vào một ổ đĩa
- D. Đồng bộ workspace và trạng thái lên S3 sau mỗi bước, task mới tải về và chạy tiếp

<details><summary>Đáp án</summary>

**D.** Đĩa của Fargate mất cùng task, dung lượng lớn hơn không giúp gì.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Chọn instance store, EBS, EFS hoặc S3 cho từng loại dữ liệu trong một hệ thống RAG
- [ ] Dữ liệu nào còn, dữ liệu nào mất khi reboot, stop và terminate
- [ ] Khi nào cần IOPS, khi nào cần throughput
- [ ] Vì sao gp3 thường tốt hơn gp2
- [ ] Cách chuyển EBS sang AZ khác, sang Region khác, và cách mã hóa volume cũ
- [ ] Vì sao Multi-Attach không thay được EFS
- [ ] Vì sao Docker named volume trên root EBS có thể làm mất database
- [ ] Vì sao phải dọn `/tmp` giữa các job Lambda
- [ ] Ước lượng RAM cho một index vector và biết khi nào IOPS không phải là vấn đề

## Nguồn

- [Các loại EBS volume](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html) và [gp3](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [EBS Multi-Attach](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes-multi.html) và [EBS Multi-AZ](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html)
- [Khởi tạo volume](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html) và [Fast Snapshot Restore](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-fast-snapshot-restore.html)
- [Mã hóa EBS](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-encryption.html)
- [Vòng đời dữ liệu instance store](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-store-lifetime.html)
- [Môi trường chạy của Lambda](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html) và [đĩa tạm của Fargate](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-storage.html)
- [k-NN trên OpenSearch Service](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/knn.html) và [ước lượng bộ nhớ HNSW](https://docs.opensearch.org/latest/mappings/supported-field-types/knn-methods-engines/)
- [Các lớp lưu trữ S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)
- [Hiệu năng EFS](https://docs.aws.amazon.com/efs/latest/ug/performance.html)

Trước: [05 · EC2 Associate](../05-ec2-associate/report.md) · Tiếp theo: [07 · High Availability and Scalability](../07-high-availability-and-scalability/report.md)
