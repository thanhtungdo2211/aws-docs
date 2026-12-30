# 27 · Disaster Recovery and Migrations · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Whitepaper DR](disaster-recovery-workloads-on-aws.pdf) · [Sổ câu sai](../../review.md)

**tr.** là trang trong PDF của chương. **WP tr.** là số trang in ở chân trang của whitepaper AWS *Disaster Recovery of Workloads on AWS* (bản tải về tháng 4/2023). Phần **Ngoài slide** lấy từ tài liệu AWS, kiểm tra ngày 30/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

Hai câu hỏi quyết định mọi thứ trong DR:

- **RPO**: được phép mất bao nhiêu **dữ liệu**?
- **RTO**: được phép ngừng bao lâu?

```mermaid
flowchart LR
  bk["Bản sao lưu<br/>gần nhất"] -->|"RPO<br/>dữ liệu bị mất"| d["Thảm họa"]
  d -->|"RTO<br/>thời gian ngừng"| ok["Hệ thống<br/>chạy lại"]
```

| Chiến lược | Ở Region dự phòng có gì | RPO / RTO | Chi phí |
|---|---|---|---|
| **Backup & Restore** | Chỉ có bản sao lưu | Hàng giờ | $ |
| **Pilot Light** | Dữ liệu chạy sẵn, **server chưa chạy** | Hàng chục phút | $$ |
| **Warm Standby** | Hệ thống đầy đủ, chạy ở **quy mô nhỏ** | Vài phút | $$$ |
| **Multi-Site Active/Active** | Chạy đủ tải, cùng phục vụ | Gần bằng 0 | $$$$ |

Phần còn lại của chương là di chuyển lên AWS: **DMS** cho database, **MGN** cho server, **AWS Backup** cho sao lưu tập trung.

Ba điều dễ nhầm nhất:

- **Multi-AZ không thay được backup.** Lệnh xóa nhầm cũng được sao chép sang bản dự phòng.
- **Pilot light chưa nhận được request**, warm standby thì nhận được ngay.
- **DRS** dùng để phòng thảm họa, **MGN** dùng để chuyển hẳn lên AWS. Công nghệ bên dưới giống nhau.

## 2. Disaster Recovery

### 2.1 Thảm họa là gì, và HA khác DR ra sao (tr. 2, WP tr. 2–7)

Whitepaper chia thảm họa thành ba nhóm. Mỗi nhóm cần cách chống khác nhau:

| Nhóm | Ví dụ | Multi-AZ | Sao chép sang Region khác | Backup theo thời điểm |
|---|---|---|---|---|
| Thiên nhiên | Ngập một data center | Đủ | Đủ | Chậm |
| Kỹ thuật | Mất điện, mất mạng cả Region | Không | Đủ | Chậm |
| Con người | Xóa nhầm, bị tấn công, deploy lỗi làm hỏng dữ liệu | **Không** | **Không đủ** | **Bắt buộc** |

Dòng cuối là ý quan trọng nhất của whitepaper: sao chép liên tục cũng sao chép luôn lỗi.

```mermaid
flowchart LR
  bug["Lệnh xóa nhầm"] --> p["Database chính"]
  p -->|"sao chép trong<br/>vài giây"| r["Bản sao ở<br/>Region khác"]
  r --> x["Cũng mất dữ liệu"]
  p -.->|"backup lúc 02:00"| b["Bản sao lưu<br/>không đổi"]
  b --> ok["Khôi phục được"]
```

| | High Availability | Disaster Recovery |
|---|---|---|
| Đối phó với | Lỗi nhỏ, thường gặp: một máy, một AZ | Sự kiện lớn, hiếm gặp |
| Đo bằng | Tỉ lệ thời gian hoạt động, ví dụ 99,9% | RTO và RPO cho **một** sự kiện |
| Cách làm | Dự phòng từng thành phần | Một bản sao riêng của cả hệ thống |

**Trách nhiệm chia sẻ** (WP tr. 4): AWS lo hạ tầng, Region và AZ. Bạn lo cách bố trí, sao lưu, versioning và sao chép dữ liệu. Dùng S3 hay DynamoDB vẫn phải tự lo phần backup.

### 2.2 RPO và RTO (tr. 3, WP tr. 8–10)

RPO và RTO do **doanh nghiệp** quyết định từ thiệt hại khi ngừng, không phải do đội kỹ thuật chọn theo công nghệ. Nếu chi phí phục hồi cao hơn thiệt hại thì không nên làm, trừ khi luật bắt buộc. Với hệ thống ít quan trọng, không có DR cũng là một quyết định hợp lệ.

**Tính RPO thực tế.** Backup mỗi 6 giờ, chép sang Region khác mất 1 giờ:

- Backup lúc 00:00, chép xong lúc 01:00. Backup lúc 06:00, chép xong lúc 07:00.
- Region hỏng lúc 06:59 thì bản mới nhất còn dùng được là bản lúc 00:00.
- Mất gần **7 giờ** dữ liệu, không phải 6.

**Tính RTO thực tế.** RTO bắt đầu từ lúc ngừng, không phải từ lúc bạn gõ lệnh đầu tiên (WP tr. 23):

| Bước | Phút |
|---|---|
| Phát hiện và báo người trực | 5 |
| Đánh giá, quyết định chuyển | 15 |
| Khôi phục database | 25 |
| Deploy ứng dụng | 10 |
| Chuyển DNS, client nhận bản ghi mới | 5 |
| **Tổng** | **60** |

RTO một giờ mà phần kỹ thuật đã mất 60 phút thì kế hoạch chắc chắn trượt.

### 2.3 Bốn chiến lược (tr. 4–9, WP tr. 13–22)

```mermaid
flowchart TD
  a{"Chịu được ngừng<br/>nhiều giờ?"} -->|"Được"| br["Backup & Restore"]
  a -->|"Không"| b{"Region dự phòng phải<br/>nhận request ngay?"}
  b -->|"Không, chờ vài<br/>chục phút được"| pl["Pilot Light"]
  b -->|"Phải"| c{"Chấp nhận vài phút<br/>để tăng quy mô?"}
  c -->|"Được"| ws["Warm Standby"]
  c -->|"Không, gần như<br/>không được ngừng"| ms["Multi-Site<br/>Active/Active"]
```

**Backup & Restore.** Chép snapshot, AMI và file sang Region khác. Khi có sự cố thì dựng lại hạ tầng rồi khôi phục dữ liệu.

- Phải có **Infrastructure as Code**. Dựng lại bằng tay sẽ vượt RTO.
- Sao lưu cả code, cấu hình và AMI, không chỉ dữ liệu.
- Từ on-premises: Storage Gateway, DataSync hoặc Snowball đưa dữ liệu vào S3 (tr. 5).

**Pilot Light.** Dữ liệu được sao chép liên tục sang database **đang chạy** ở Region dự phòng. Server ứng dụng chưa chạy.

- Whitepaper khuyên **không tạo** server cho tới khi cần, thay vì tạo rồi tắt (WP tr. 16).
- Phải deploy hạ tầng và code tới cả hai Region mỗi lần thay đổi.
- Nên dùng **tài khoản AWS khác** cho Region dự phòng, để lộ credential không làm mất cả hai (WP tr. 17).

**Warm Standby.** Một bản thu nhỏ nhưng đầy đủ, luôn chạy. Khi có sự cố chỉ cần tăng quy mô.

**Multi-Site Active/Active.** Mọi Region cùng phục vụ. Mất một Region thì dồn traffic sang phần còn lại. **Hot standby** là biến thể: chạy đủ tải nhưng không nhận traffic.

Cách phân biệt nhanh khi đề mô tả hệ thống:

| Đề viết | Đáp án |
|---|---|
| "Only the database is running in the DR Region" | Pilot Light |
| "Scaled-down but fully functional" | Warm Standby |
| "Restore from snapshots", "lowest cost", "hours are acceptable" | Backup & Restore |
| "Near-zero downtime", "users served from both Regions" | Multi-Site |

### 2.4 Sao chép dữ liệu sang Region khác (WP tr. 14–18, 22)

| Dịch vụ | Cách sao chép liên tục | Điểm cần nhớ |
|---|---|---|
| **Aurora** | Global Database | Trễ thường dưới 1 giây. Chuyển Region tính bằng phút |
| **RDS** | Cross-Region read replica | Phải **promote**, mất vài phút và có khởi động lại |
| **DynamoDB** | Global tables | **Ghi được ở mọi Region**. Mặc định bản ghi sau thắng |
| **S3** | Cross-Region Replication | Cần versioning. Mặc định không chép delete marker |
| **ElastiCache** | Global Datastore | Region phụ chỉ đọc |
| **DocumentDB** | Global clusters | Tương tự Aurora |

Cả bảng trên là sao chép, **chưa phải backup**. Mỗi dòng vẫn cần bản sao theo thời điểm:

- RDS, Aurora và DynamoDB có **PITR**, giữ tối đa 35 ngày. Khôi phục luôn tạo ra instance, cluster hoặc bảng **mới**, nên ứng dụng phải đổi endpoint hoặc tên bảng.
- S3 dùng versioning, hoặc AWS Backup.

**Multi-AZ của RDS là HA**, nằm trong một Region. Đề hỏi mất cả Region thì Multi-AZ luôn sai.

**Ba cách xử lý ghi khi chạy active/active** (WP tr. 22):

| Cách | Ghi ở đâu | Hợp với |
|---|---|---|
| Write global | Mọi lượt ghi về một Region | Aurora Global Database |
| Write local | Region gần nhất | DynamoDB global tables |
| Write partitioned | Mỗi nhóm người dùng một Region | S3 sao chép hai chiều, dữ liệu chia theo user |

### 2.5 Chuyển traffic (WP tr. 18–19)

| Cách | Tự động theo health check | Ghi chú |
|---|---|---|
| **Route 53 failover** | Có | Client có thể còn giữ DNS cũ, nên đặt TTL thấp |
| **Global Accelerator** | Có | IP tĩnh, **không bị DNS cache** |
| **CloudFront origin failover** | Theo từng request | Chỉ cho `GET`, `HEAD`, `OPTIONS` |
| **ARC routing control** | Không, bạn bấm công tắc | Chủ động, thiết kế cho lúc sự cố |

**Tự động hay bấm tay?** Chuyển nhầm khi chỉ có báo động giả cũng gây ngừng và mất dữ liệu. Nhiều đội chọn: **con người quyết định, máy thực hiện mọi bước** (WP tr. 18).

**Data plane và control plane** (WP tr. 13). Data plane là phần phục vụ, ví dụ Route 53 trả lời DNS. Control plane là phần thay đổi cấu hình, ví dụ sửa bản ghi hay tạo máy. Control plane dễ gián đoạn hơn khi có sự cố lớn, nên kế hoạch failover càng ít phụ thuộc nó càng tốt.

| Bước failover | Thuộc |
|---|---|
| Route 53 health check tự chuyển | Data plane |
| Bật công tắc routing control của ARC | Data plane |
| Sửa trọng số bản ghi weighted | Control plane |
| Đổi traffic dial của Global Accelerator | Control plane |
| Tăng desired của Auto Scaling | Control plane |
| Khôi phục từ backup | Control plane |

Vì vậy hệ thống rất quan trọng chạy sẵn đủ máy ở Region dự phòng. Whitepaper gọi đó là **statically stable**.

### 2.6 Phát hiện và diễn tập (WP tr. 23–24)

- Kiểm tra theo trải nghiệm người dùng, không chỉ "process còn sống".
- **Đường phục hồi duy nhất đáng tin là đường được thử thường xuyên.** Ít đường phục hồi thì dễ thử hơn.
- Lỗi hay gặp khi diễn tập: AMI cũ, cấu hình lệch, và **quota ở Region dự phòng quá thấp**.
- **AWS Config** và CloudFormation drift detection phát hiện cấu hình lệch. **AWS Resilience Hub** đánh giá hệ thống có đạt RTO, RPO không.

### 2.7 Elastic Disaster Recovery, DRS (tr. 11, WP tr. 19)

```mermaid
flowchart LR
  src["Server nguồn<br/>on-premises, cloud khác, EC2"] -->|"sao chép block<br/>liên tục"| st["Staging<br/>EC2 nhỏ, EBS rẻ"]
  st -->|"failover<br/>vài phút"| pr["EC2 đúng cỡ<br/>để chạy thật"]
  pr -.->|"failback"| src
```

- RPO vài giây, RTO vài phút, theo kiểu **pilot light**.
- Bảo vệ **server**: hệ điều hành, ứng dụng, database tự cài trên máy. Không dùng cho RDS.
- Giữ các mốc thời gian trước đó, nên hữu ích khi gặp ransomware.
- Tên cũ: CloudEndure Disaster Recovery.

### 2.8 AWS Backup (tr. 20–23)

- Một nơi đặt lịch và thời gian giữ cho EC2, EBS, S3, RDS, Aurora, DynamoDB, EFS, FSx, Storage Gateway và nhiều dịch vụ khác.
- **Backup plan**: tần suất, khung giờ, chuyển sang cold storage, thời gian giữ. Gắn tài nguyên theo **tag**.
- Chép sang **Region khác** và **tài khoản khác**.

**Vault Lock** chống xóa, theo kiểu ghi một lần:

| Chế độ | Ai gỡ được |
|---|---|
| Governance | Người có quyền IAM phù hợp |
| Compliance | **Không ai, kể cả root**, sau thời gian chờ tối thiểu 72 giờ |

## 3. Di chuyển lên AWS

### 3.1 Chọn công cụ

```mermaid
flowchart TD
  a{"Chuyển cái gì?"} -->|"Database"| b{"Cùng engine?"}
  b -->|"Cùng"| dms["DMS"]
  b -->|"Khác"| sct["SCT đổi schema<br/>+ DMS chuyển dữ liệu"]
  a -->|"Cả server"| mgn["MGN"]
  a -->|"File"| c{"Đường truyền<br/>đủ nhanh?"}
  c -->|"Đủ"| ds["DataSync"]
  c -->|"Không"| sn["Snowball"]
```

### 3.2 Database Migration Service (tr. 12–16)

```mermaid
flowchart LR
  s["Database nguồn<br/>vẫn phục vụ"] -->|"1. chép toàn bộ"| d["DMS"]
  s -->|"2. CDC: chép<br/>thay đổi mới"| d
  d --> t["Database đích"]
  sct["SCT"] -->|"tạo schema trước,<br/>nếu khác engine"| t
```

- Nguồn **vẫn hoạt động** trong lúc chuyển. **CDC** chép tiếp thay đổi, nên chỉ ngừng ngắn khi đổi ứng dụng sang đích.
- Cùng engine thì **không cần SCT**. PostgreSQL tự cài sang RDS PostgreSQL là cùng engine.
- Đích không chỉ là database: S3, Kinesis Data Streams, Kafka, OpenSearch, Redshift, DynamoDB, Neptune. S3 cũng làm **nguồn** được.
- **Multi-AZ** cho replication instance: có bản dự phòng đồng bộ ở AZ khác, tránh gián đoạn việc sao chép.

### 3.3 RDS và MySQL, PostgreSQL ngoài AWS sang Aurora (tr. 17–18)

| Nguồn | Chấp nhận ngừng | Ngừng tối thiểu |
|---|---|---|
| RDS MySQL hoặc PostgreSQL | Khôi phục snapshot thành Aurora | Tạo **Aurora read replica**, chờ lag bằng 0 rồi promote |
| MySQL ngoài AWS | Percona XtraBackup → S3 → Aurora. `mysqldump` chậm hơn | DMS |
| PostgreSQL ngoài AWS | Backup lên S3, nạp bằng extension `aws_s3` | DMS |

### 3.4 Server và khảo sát (tr. 19, 24–26)

- **MGN**: lift-and-shift. Sao chép server liên tục, chạy thử, rồi cutover với thời gian ngừng ngắn.
- **Application Discovery Service**: khảo sát trước khi chuyển. **Agentless** lấy thông tin máy ảo, CPU, RAM, đĩa. **Agent** lấy thêm tiến trình và **kết nối mạng giữa các máy**.
- **VM Import/Export**: đưa máy ảo vào EC2 và lấy ra lại.
- **VMware Cloud on AWS**: giữ nguyên công cụ vSphere, chạy trên hạ tầng AWS.

### 3.5 Tính thời gian truyền dữ liệu (tr. 27)

Công thức: `dung lượng (bit) ÷ băng thông (bit/giây)`. Nhớ nhân 8 để đổi byte sang bit.

| 200 TB qua | Thời gian truyền | Thời gian chuẩn bị |
|---|---|---|
| Internet hoặc VPN 100 Mbps | Khoảng **185 ngày** | Có ngay |
| Direct Connect 1 Gbps | Khoảng **18,5 ngày** | Hơn một tháng để lắp |
| Snowball | Khoảng một tuần cả quy trình | Đặt thiết bị |

Đây là khi dùng hết 100% băng thông. Thực tế chậm hơn.

## 4. Slide, whitepaper và thực tế hiện nay

| Slide hoặc whitepaper | Hiện nay | Khi làm đề |
|---|---|---|
| Aurora Global: tối đa 5 Region phụ (WP tr. 22) | Tối đa **10** | Nhớ ý: trễ dưới 1 giây, một Region ghi |
| Aurora chuyển Region dưới 1 phút (WP tr. 18) | Tài liệu ghi RTO **tính bằng phút**, RPO tính bằng giây. Chuyển có kế hoạch (switchover) thì RPO bằng 0 | Đề "RTO dưới 1 phút" vẫn thường nhắm tới Aurora Global |
| DynamoDB global tables: bản ghi sau thắng | Vẫn là mặc định. Có thêm chế độ **nhất quán mạnh** trên 3 Region, RPO bằng 0 | Vẫn là đáp án cho ghi nhiều Region |
| AWS Backup không có khôi phục tự động theo lịch (WP tr. 15) | Có **restore testing**: tự khôi phục thử theo lịch | Chọn khi đề hỏi kiểm tra backup định kỳ |
| Route 53 Application Recovery Controller | Tên mới: Amazon Application Recovery Controller. Thêm **Region switch** để điều phối cả quy trình chuyển Region | Vai trò không đổi |
| DMS phải tạo EC2 chạy replication (tr. 12) | Có **DMS Serverless**, tự tăng giảm | Đề nhấn mạnh ít vận hành, tải thay đổi → Serverless |
| SCT cài trên máy riêng (tr. 15) | Có thêm **DMS Schema Conversion** ngay trong console | Khác engine vẫn là "SCT + DMS" |
| Snowball | **Không nhận khách hàng mới**. AWS gợi ý DataSync hoặc Data Transfer Terminal | Đề cũ vẫn dùng Snowball |
| Application Discovery Service, Migration Hub | Không nhận khách mới, **ngừng ngày 31/3/2027**. Thay bằng AWS Transform | Đề cũ vẫn dùng |
| MGN | Tên mới: AWS Transform MGN | Vẫn là lift-and-shift |
| VMware Cloud on AWS | Trang VMware của AWS nay giới thiệu **Amazon EVS** | Đề có vSphere → chọn dịch vụ VMware |

**RPO và RTO theo từng nguồn.** Bảng ở mục 1 theo hình 6 của whitepaper. Well-Architected Framework hiện ghi chi tiết hơn: Backup & Restore có RPO hàng giờ, RTO dưới 24 giờ; Pilot Light có RPO vài phút, RTO vài chục phút; Warm Standby có RPO vài giây, RTO vài phút. Thứ tự giống nhau, nên hãy nhớ **thứ tự** thay vì con số.

## 5. Áp dụng vào hệ thống AI của bạn

### 5.1 Phân loại dữ liệu trước khi chọn chiến lược

Không phải mọi dữ liệu đều cần cùng mức bảo vệ. Hỏi: **mất thì tạo lại được không, tốn bao nhiêu?**

| Dữ liệu | Tạo lại được? | Nên làm |
|---|---|---|
| File khách tải lên | **Không** | Versioning + CRR + bản sao ở tài khoản khác |
| Kết quả người dùng đã sửa tay | **Không** | PITR + sao chép sang Region khác |
| Kết quả LLM trích xuất | Được, nhưng **tốn tiền và quota** | Sao chép như dữ liệu gốc nếu chạy lại đắt |
| Embedding, index tìm kiếm | Được từ tài liệu gốc | Lưu embedding trên S3 để dựng lại index mà không gọi model |
| Trạng thái job | Một phần, đối chiếu từ S3 | PITR |
| Message trong queue | Không tự khôi phục được | Xem 5.3 |
| Prompt, cấu hình | Được, nếu nằm trong Git | Git + deploy tới cả hai Region |
| Ảnh trang, file tạm | Được | Không sao lưu |

Ước lượng thời gian dựng lại trước khi viết "tạo lại được" vào kế hoạch. Ví dụ 300.000 tài liệu, mỗi tài liệu 20 giây, chạy 60 luồng: 300.000 × 20 ÷ 60 = 100.000 giây, tức **khoảng 28 giờ**. RTO 4 giờ thì cách này không đạt.

### 5.2 Pilot light cho pipeline tài liệu

```mermaid
flowchart LR
  subgraph A["Region chính"]
    s3a["S3<br/>file gốc, kết quả"]
    dba["DynamoDB<br/>trạng thái job"]
    ea["ECR<br/>image"]
    wa["SQS + Worker<br/>đang chạy"]
  end
  subgraph B["Region dự phòng"]
    s3b["S3"]
    dbb["DynamoDB"]
    eb["ECR"]
    wb["SQS + Worker<br/>desired = 0, rule tắt"]
  end
  s3a -->|"CRR"| s3b
  dba -->|"global tables"| dbb
  ea -->|"ECR replication"| eb
  wa -.->|"chỉ bật khi<br/>failover"| wb
```

Những thứ hay thiếu ở Region dự phòng:

- [ ] **Image**: ECR replication chỉ chép image được push **sau khi** cấu hình. Image cũ cần push lại hoặc chạy replication backfill.
- [ ] **Secret**: Secrets Manager có replica secret. ARN khác ở phần Region, nên đừng ghi cứng ARN.
- [ ] **KMS key**: key thường chỉ thuộc một Region. Bản sao S3 phải được mã hóa bằng key ở Region đích, và role sao chép cần quyền trên cả hai key. Nếu mỗi khách có một key riêng, dùng multi-Region key và bật `UseSourceMultiRegionKey`: một rule sao chép được cho mọi khách.
- [ ] **Quota**: vCPU của Fargate, và token mỗi phút của model. Tài khoản mới ở Region mới thường có quota thấp. Xin tăng **trước**.
- [ ] **Model**: model bạn dùng có ở Region đó không, hoặc có inference profile liên Region không.
- [ ] **Quy định dữ liệu**: hợp đồng có cho phép dữ liệu rời quốc gia không. Điều này áp dụng cả cho inference profile.
- [ ] **EventBridge rule và lịch chạy**: tạo sẵn nhưng để **tắt**, tránh hai Region cùng xử lý.

Dòng cuối dễ gây lỗi thật. CRR ghi object vào bucket đích, và bucket đó cũng phát sự kiện. Nếu rule đang bật, mỗi file sẽ được xử lý hai lần và tốn gấp đôi tiền LLM.

### 5.3 Queue không tự sao chép

SQS thuộc một Region và không có tính năng sao chép message sang Region khác. Khi mất Region, message đang chờ coi như không lấy được. Cách phục hồi là **dựng lại queue từ dữ liệu bền**:

1. Lấy danh sách file đầu vào ở bucket dự phòng.
2. Trừ đi các job đã `DONE` trong database.
3. Gửi phần còn lại vào queue mới, có giới hạn tốc độ.

Cách này chỉ an toàn khi worker **idempotent**, vì chắc chắn có job đã chạy dở. Xem [section 16](../16-integration-and-messaging/report.md).

### 5.4 Provider LLM sập cũng là một thảm họa

Với hệ thống AI, sự cố hay gặp nhất không phải mất Region mà là provider lỗi, hết quota, hoặc model bị ngừng. Áp dụng đúng tư duy DR:

| Chiến lược | Với LLM |
|---|---|
| Backup & Restore | Dừng nhận job, giữ trong queue, chạy lại khi provider hồi phục |
| Pilot Light | Có sẵn key và code cho provider thứ hai, bật bằng cấu hình |
| Warm Standby | Luôn gửi vài phần trăm traffic qua provider thứ hai |
| Active/Active | Gateway chia tải và tự chuyển khi lỗi |

Đổi model là đổi hành vi. Provider dự phòng phải **qua bộ eval** với prompt riêng trước khi cần tới, giống việc diễn tập failover. Ghi tên model vào từng kết quả, để sau này lọc ra và chạy lại phần do model dự phòng làm.

Với pipeline chạy nền, chiến lược đầu tiên thường đủ và rẻ nhất: queue giữ message tới 14 ngày. Chat trực tiếp thì cần hai dòng cuối.

### 5.5 Deploy lỗi làm hỏng dữ liệu

Prompt mới trích xuất sai và ghi đè kết quả cũ suốt hai ngày. Đây là thảm họa nhóm "con người", và Multi-Region không giúp gì. Ba lớp bảo vệ:

- Ghi kết quả theo phiên bản, ví dụ `output/<job_id>/v4/`, không ghi đè.
- PITR cho database. Khôi phục ra **bảng mới**, rồi chỉ chép lại các bản ghi hỏng. Đổi cả ứng dụng sang bảng cũ sẽ mất dữ liệu đúng của hai ngày đó.
- Lưu phiên bản prompt và model trong mỗi kết quả, để biết chính xác phần nào hỏng.

### 5.6 Kế hoạch diễn tập tối thiểu

Mỗi quý, chọn một bài, đo thời gian và ghi lại:

- [ ] Khôi phục database về 10 phút trước vào bảng hoặc instance mới, so sánh số bản ghi
- [ ] Dựng toàn bộ stack ở Region khác từ template, không sửa tay
- [ ] Dựng lại index tìm kiếm từ S3
- [ ] Chặn provider LLM chính trong staging, xem hệ thống làm gì
- [ ] Mở một bản backup bằng tài khoản **không phải** admin của production

## 6. Dấu hiệu nhận biết trong đề

| Thấy trong đề | Nghĩ tới |
|---|---|
| Rẻ nhất, chấp nhận ngừng nhiều giờ | Backup & Restore |
| Database chạy sẵn, server chỉ bật khi có sự cố | Pilot Light |
| Bản thu nhỏ luôn chạy | Warm Standby |
| Không được ngừng, người dùng ở nhiều Region | Multi-Site Active/Active |
| Quan hệ, đọc ở nhiều Region, RPO vài giây | Aurora Global Database |
| NoSQL, **ghi** ở nhiều Region | DynamoDB global tables |
| Khôi phục về trước lúc xóa nhầm | PITR |
| Server on-premises cần DR sang AWS, RPO vài giây | Elastic Disaster Recovery |
| Chuyển hẳn server lên AWS, ít sửa | MGN |
| Đổi engine database | SCT + DMS |
| Chuyển database, nguồn vẫn chạy | DMS với CDC |
| Sao lưu tập trung nhiều dịch vụ, nhiều tài khoản | AWS Backup |
| Không ai xóa được backup, kể cả root | Backup Vault Lock, Compliance |
| Chuyển Region mà không bị DNS cache | Global Accelerator |
| Phụ thuộc giữa các server trước khi chuyển | Application Discovery Service, bản agent |
| Direct Connect hỏng, cần đường dự phòng rẻ | Site-to-Site VPN |

## 7. Câu hỏi luyện tập

**Câu 1.** Công ty chấp nhận mất tối đa 24 giờ dữ liệu và ngừng 12 giờ. Muốn chi phí thấp nhất.

- A. Warm standby ở Region thứ hai, giảm số máy xuống mức thấp nhất ban đêm
- B. Sao chép snapshot sang Region khác hằng ngày, kèm template CloudFormation
- C. Pilot light với Aurora Global Database
- D. Active/active với Route 53 latency routing

<details><summary>Đáp án</summary>

**B.** RPO và RTO đều tính bằng giờ nên Backup & Restore là đủ. Template giúp dựng lại hạ tầng kịp 12 giờ.

</details>

**Câu 2.** Region dự phòng có database nhận dữ liệu liên tục. Server ứng dụng chỉ được tạo khi có sự cố. Đây là chiến lược nào?

- A. Backup & Restore
- B. Warm Standby
- C. Multi-Site
- D. Pilot Light

<details><summary>Đáp án</summary>

**D.** Dữ liệu chạy sẵn, phần tính toán thì chưa. Warm Standby phải có server đang chạy và nhận được request ngay.

</details>

**Câu 3.** RTO là 5 phút. Region dự phòng phải nhận được request ngay, nhưng công ty không muốn trả tiền cho đủ công suất.

- A. Warm Standby
- B. Pilot Light
- C. Backup & Restore với AMI có sẵn
- D. Multi-Site Active/Active

<details><summary>Đáp án</summary>

**A.** Bản thu nhỏ nhận request ngay rồi tăng quy mô. D đáp ứng được RTO nhưng phải trả cho đủ công suất.

</details>

**Câu 4.** RDS for MySQL đang bật Multi-AZ. Một kỹ sư chạy nhầm `DELETE` không có `WHERE`. Khôi phục thế nào?

- A. Failover sang bản standby ở AZ khác
- B. Khởi động lại instance để hoàn tác transaction
- C. Point-in-time recovery về ngay trước lúc xóa, ra một instance mới
- D. Promote read replica trong cùng Region rồi đổi endpoint của ứng dụng

<details><summary>Đáp án</summary>

**C.** Lệnh xóa đã được sao chép đồng bộ sang standby, và rất nhanh cũng tới read replica. PITR luôn tạo instance mới, nên phải đổi endpoint.

</details>

**Câu 5.** Ứng dụng quan hệ toàn cầu cần đọc nhanh ở ba châu lục, và nếu mất Region chính thì chỉ mất vài giây dữ liệu.

- A. RDS Multi-AZ với hai bản standby
- B. Aurora với 15 replica trong một Region
- C. DynamoDB global tables
- D. Aurora Global Database

<details><summary>Đáp án</summary>

**D.** Trễ sao chép thường dưới một giây. C không phải database quan hệ. A và B chỉ nằm trong một Region.

</details>

**Câu 6.** Ứng dụng NoSQL cần cho người dùng ở Mỹ và châu Âu **ghi** vào Region gần họ nhất.

- A. Aurora Global Database
- B. DynamoDB global tables
- C. DynamoDB với DAX ở mỗi Region
- D. S3 CRR hai chiều với file JSON

<details><summary>Đáp án</summary>

**B.** Mọi replica đều ghi được. Aurora Global chỉ có một Region ghi. DAX là cache, không sao chép dữ liệu.

</details>

**Câu 7.** Người dùng di động hay giữ DNS cũ rất lâu. Khi chuyển Region, họ phải được đưa sang ngay.

- A. Global Accelerator với endpoint ở hai Region
- B. Route 53 failover với health check và TTL 60 giây
- C. Route 53 weighted routing
- D. CloudFront với hai domain riêng

<details><summary>Đáp án</summary>

**A.** IP tĩnh không đổi khi failover, nên DNS cache không ảnh hưởng. B và C phụ thuộc vào việc client hỏi lại DNS.

</details>

**Câu 8.** Quy định yêu cầu giữ backup 7 năm và không ai xóa được, kể cả tài khoản root.

- A. IAM policy từ chối `backup:DeleteRecoveryPoint`
- B. AWS Backup Vault Lock ở chế độ Governance
- C. AWS Backup Vault Lock ở chế độ Compliance
- D. Recycle Bin với thời gian giữ một năm

<details><summary>Đáp án</summary>

**C.** Sau thời gian chờ, không ai gỡ được khóa. Governance vẫn gỡ được bằng quyền IAM phù hợp.

</details>

**Câu 9.** Công ty có 40 tài khoản AWS, dùng EBS, RDS, DynamoDB và EFS. Cần một chính sách sao lưu chung, tự áp dụng theo tag.

- A. Lambda chạy theo lịch trong từng tài khoản, đọc tag rồi tạo snapshot
- B. AWS Backup với backup plan gắn theo tag
- C. Amazon Data Lifecycle Manager cho mọi dịch vụ
- D. S3 Cross-Region Replication

<details><summary>Đáp án</summary>

**B.** AWS Backup hỗ trợ cả bốn dịch vụ và quản lý tập trung. Data Lifecycle Manager chỉ lo EBS snapshot và AMI.

</details>

**Câu 10.** 200 server vật lý chạy phần mềm đóng gói cần DR sang AWS, RPO vài giây, RTO vài phút, chi phí thường ngày thấp.

- A. AWS Backup với lịch mỗi giờ
- B. Application Migration Service, cutover toàn bộ
- C. Chạy 200 EC2 cùng cấu hình ở chế độ chờ
- D. AWS Elastic Disaster Recovery

<details><summary>Đáp án</summary>

**D.** Sao chép block liên tục vào vùng staging rẻ, chỉ tạo máy đủ cỡ khi failover. B là chuyển hẳn lên AWS, không phải DR.

</details>

**Câu 11.** Backup RDS chạy mỗi 4 giờ, và chép sang Region khác mất 1 giờ. RPO xấu nhất khi mất cả Region chính là khoảng bao nhiêu?

- A. 1 giờ
- B. 3 giờ
- C. 4 giờ
- D. 5 giờ

<details><summary>Đáp án</summary>

**D.** Sự cố xảy ra ngay trước khi bản mới chép xong thì phải dùng bản trước đó: 4 + 1 = 5 giờ.

</details>

**Câu 12.** Trong kế hoạch failover, bước nào **ít** rủi ro nhất khi chính AWS đang có sự cố lớn?

- A. Route 53 health check tự ngừng trả về endpoint hỏng
- B. Tạo Auto Scaling group mới ở Region dự phòng
- C. Sửa trọng số của bản ghi weighted trong Route 53
- D. Khôi phục database từ snapshot

<details><summary>Đáp án</summary>

**A.** Đây là hoạt động của data plane. Ba bước còn lại đều gọi control plane để thay đổi cấu hình hoặc tạo tài nguyên.

</details>

**Câu 13.** Những việc nào giúp giảm RTO của chiến lược Backup & Restore? (Chọn hai)

- A. Tăng tần suất backup từ mỗi 6 giờ lên mỗi giờ cho mọi database
- B. Định nghĩa hạ tầng bằng CloudFormation và thử deploy định kỳ
- C. Bật MFA Delete trên bucket chứa backup
- D. Chép sẵn AMI đã cài ứng dụng sang Region dự phòng
- E. Chuyển backup sang Glacier Deep Archive

<details><summary>Đáp án</summary>

**B và D.** Cả hai rút ngắn thời gian dựng lại. A cải thiện RPO, không phải RTO. E làm RTO tệ hơn vì phải chờ lấy dữ liệu.

</details>

**Câu 14.** Công ty nối với AWS bằng một đường Direct Connect. Cần đường dự phòng rẻ nhất, chấp nhận chậm hơn.

- A. Đường Direct Connect thứ hai ở địa điểm khác
- B. VPC peering
- C. Site-to-Site VPN qua Internet
- D. AWS PrivateLink

<details><summary>Đáp án</summary>

**C.** Slide nêu đúng mẫu này (tr. 10). A bền hơn nhưng đắt và lắp lâu.

</details>

**Câu 15.** Diễn tập cho thấy Region dự phòng khởi động đúng, nhưng không tăng được số máy vượt quá 20 dù Auto Scaling đặt max 200. Nguyên nhân khả dĩ nhất?

- A. AMI chưa được mã hóa
- B. Service quota về vCPU ở Region đó còn thấp
- C. Route 53 chưa chuyển hết traffic
- D. Snapshot chưa chép xong

<details><summary>Đáp án</summary>

**B.** Quota tính riêng cho từng Region. Whitepaper nhắc kiểm tra quota là một phần của diễn tập.

</details>

### Migration

**Câu 16.** Chuyển Oracle on-premises sang Aurora PostgreSQL với thời gian ngừng ngắn nhất.

- A. SCT để đổi schema, rồi DMS với full load và CDC
- B. DMS với full load, để DMS tự đổi stored procedure
- C. Snapshot của Oracle khôi phục thành Aurora
- D. DataSync chép file dữ liệu của Oracle

<details><summary>Đáp án</summary>

**A.** Khác engine nên phải đổi schema. CDC giữ đích cập nhật cho tới lúc chuyển.

</details>

**Câu 17.** Chuyển PostgreSQL tự cài trên EC2 sang RDS for PostgreSQL, nguồn vẫn phải phục vụ. Cần gì?

- A. SCT và DMS
- B. Chỉ SCT
- C. Chỉ DMS
- D. Application Migration Service

<details><summary>Đáp án</summary>

**C.** Cùng engine nên không cần SCT. RDS chỉ là nền tảng chạy PostgreSQL.

</details>

**Câu 18.** Chuyển RDS for MySQL sang Aurora MySQL, chỉ được ngừng vài phút.

- A. `mysqldump` rồi nạp vào Aurora
- B. Chụp snapshot và khôi phục thành Aurora
- C. Percona XtraBackup lên S3, nạp vào Aurora rồi đổi endpoint
- D. Tạo Aurora read replica từ RDS, chờ lag bằng 0 rồi promote

<details><summary>Đáp án</summary>

**D.** Dữ liệu đồng bộ sẵn trước khi chuyển. Ba cách còn lại thiếu phần ghi mới phát sinh trong lúc chép, nên phải ngừng lâu hơn.

</details>

**Câu 19.** Cần chuyển 150 TB lên S3 trong hai tuần. Đường Internet 200 Mbps. Cách nào kịp?

- A. Truyền qua Internet bằng multipart upload
- B. Đặt lắp Direct Connect 10 Gbps
- C. AWS Snowball
- D. Site-to-Site VPN với hai tunnel

<details><summary>Đáp án</summary>

**C.** Qua Internet mất 150 × 8.000.000 ÷ 200 = 6.000.000 giây, khoảng 69 ngày. Direct Connect thường mất hơn một tháng để lắp. Ngoài đề, Snowball nay không nhận khách hàng mới.

</details>

**Câu 20.** Trước khi chuyển 300 server, công ty cần biết server nào nói chuyện với server nào.

- A. Application Discovery Service, bản agentless
- B. Application Discovery Service, cài agent trên server
- C. AWS Config
- D. VPC Flow Logs ở tài khoản đích

<details><summary>Đáp án</summary>

**B.** Theo slide, chi tiết kết nối mạng và tiến trình cần agent. Bản agentless cho thông tin máy ảo và mức sử dụng.

</details>

**Câu 21.** Lift-and-shift 80 server Windows và Linux lên EC2, thử trước khi chuyển, ngừng ít nhất.

- A. AWS Application Migration Service
- B. VM Import/Export cho từng máy
- C. AWS DMS
- D. Cài lại phần mềm trên EC2 mới rồi chép dữ liệu

<details><summary>Đáp án</summary>

**A.** Sao chép liên tục, có bước chạy thử rồi mới cutover. DMS chỉ dành cho dữ liệu của database.

</details>

**Câu 22.** DMS đang sao chép liên tục từ on-premises lên RDS. Việc sao chép không được đứt khi một AZ hỏng.

- A. Bật Multi-AZ cho database đích là đủ
- B. Tăng cỡ của replication instance
- C. Bật Multi-AZ cho replication instance
- D. Chạy hai task cùng ghi vào một đích

<details><summary>Đáp án</summary>

**C.** Replication instance là điểm hỏng đơn lẻ. A chỉ bảo vệ đích, việc sao chép vẫn dừng khi AZ chứa replication instance hỏng.

</details>

### Tình huống AI

**Câu 23.** Region dự phòng có S3 nhận bản sao qua CRR và một pipeline giống hệt đang bật. Hóa đơn LLM tăng gấp đôi dù không có sự cố. Vì sao?

- A. CRR đọc lại object nhiều lần để kiểm tra
- B. Bản sao ở bucket đích cũng phát sự kiện, nên worker ở đó xử lý thêm lần nữa
- C. DynamoDB global tables ghi trùng kết quả nên worker phải gọi lại model
- D. Pre-signed URL được dùng ở cả hai Region

<details><summary>Đáp án</summary>

**B.** Pipeline dự phòng nên được tạo sẵn nhưng tắt rule và để worker bằng 0.

</details>

**Câu 24.** Mất Region chính khi SQS còn 8.000 job. File đầu vào đã có ở bucket dự phòng, trạng thái job có ở DynamoDB global table. Cách phục hồi đúng?

- A. Chờ SQS sao chép message sang Region dự phòng
- B. Mở DLQ ở Region dự phòng và redrive
- C. Yêu cầu khách tải lại toàn bộ file của các job chưa có kết quả
- D. So danh sách file với job đã xong, gửi phần còn thiếu vào queue mới

<details><summary>Đáp án</summary>

**D.** SQS không sao chép giữa các Region. Worker phải idempotent, vì một số job đã chạy dở.

</details>

**Câu 25.** Bộ tìm kiếm RAG có 2 triệu đoạn văn. Mất index thì phải dựng lại trong 2 giờ. Quota embedding chỉ đủ tạo lại trong 20 giờ. Thiết kế rẻ nhất đạt yêu cầu?

- A. Tăng số node của cluster tìm kiếm để tạo embedding nhanh hơn
- B. Lưu embedding trên S3, khi cần thì nạp thẳng vào index mới
- C. Tạo lại embedding bằng nhiều worker hơn
- D. Chạy hai cluster đủ tải ở hai Region

<details><summary>Đáp án</summary>

**B.** Phần chậm là gọi model, nên giữ lại kết quả của nó. C không vượt được quota. D đạt được nhưng đắt hơn nhiều. Vẫn phải đo tốc độ nạp thực tế.

</details>

**Câu 26.** Prompt mới ghi sai 12.000 kết quả vào DynamoDB trong hai ngày. Cùng thời gian đó người dùng sửa tay 900 bản ghi khác. Khôi phục thế nào?

- A. PITR ra bảng mới, rồi chép lại đúng các bản ghi do prompt lỗi tạo ra
- B. PITR về hai ngày trước và trỏ ứng dụng sang bảng mới
- C. Chuyển sang replica ở Region khác
- D. Tắt global tables rồi bật lại để đồng bộ

<details><summary>Đáp án</summary>

**A.** Giữ được 900 bản sửa tay. B làm mất chúng. C vô ích vì replica đã nhận cùng dữ liệu sai. Muốn lọc được thì mỗi kết quả phải lưu phiên bản prompt.

</details>

**Câu 27.** Pipeline trích xuất chạy nền, khách chấp nhận chờ một ngày. Provider LLM thỉnh thoảng sập vài giờ. Cách ứng phó hợp lý nhất?

- A. Chạy song song hai provider cho mọi tài liệu, lấy kết quả nào về trước
- B. Dựng GPU riêng ở hai Region
- C. Ngừng nhận message khi provider lỗi, để job nằm trong SQS và chạy tiếp khi hồi phục
- D. Giảm `maxReceiveCount` xuống 1 để lỗi vào DLQ nhanh

<details><summary>Đáp án</summary>

**C.** RTO một ngày thì chờ là đủ và gần như miễn phí. D đẩy hàng nghìn job tốt vào DLQ.

</details>

**Câu 28.** Đội định dùng provider LLM thứ hai làm dự phòng. Việc nào **bắt buộc** làm trước khi coi đó là phương án DR?

- A. Chạy bộ eval và thử chuyển traffic thật sang provider đó
- B. Ký hợp đồng 3 năm để có giá tốt
- C. Chép nguyên prompt hiện tại sang và chờ sự cố
- D. Tăng timeout của mọi lời gọi LLM

<details><summary>Đáp án</summary>

**A.** Đường phục hồi chưa thử thì chưa đáng tin. Cùng một prompt có thể cho kết quả khác hẳn trên model khác.

</details>

## 8. Đạt section này khi bạn giải thích được

- [ ] RPO và RTO khác nhau thế nào, và ai là người quyết định
- [ ] Vì sao Multi-AZ và sao chép liên tục không thay được backup
- [ ] Pilot Light khác Warm Standby ở đúng một điểm nào
- [ ] Vì sao nên tránh thao tác control plane khi failover
- [ ] Khi nào chuyển Region nên để con người quyết định
- [ ] Khi nào cần SCT, khi nào chỉ cần DMS
- [ ] DRS và MGN giống và khác nhau ở đâu
- [ ] Trong hệ thống của bạn, dữ liệu nào không thể tạo lại
- [ ] Làm gì với message còn trong SQS khi mất Region

## Nguồn

- AWS, [Disaster Recovery of Workloads on AWS](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-workloads-on-aws.html) · [bản PDF trên máy](disaster-recovery-workloads-on-aws.pdf)
- [Well-Architected: chọn chiến lược DR](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_disaster_recovery.html)
- [Aurora Global Database](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database.html), [switchover và failover](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database-disaster-recovery.html), [DynamoDB global tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/V2globaltables_HowItWorks.html), [PITR của DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Point-in-time-recovery.html)
- [S3 Replication sao chép những gì](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html), [object mã hóa bằng KMS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html), [bản sao có phát sự kiện ở bucket đích](https://repost.aws/questions/QUWy4DeorXSkOOm5otiBZPyg/does-s3-object-replication-trigger-objectcreated-event) (AWS re:Post)
- [Application Recovery Controller](https://docs.aws.amazon.com/r53recovery/latest/dg/what-is-route53-recovery.html), [Region switch](https://docs.aws.amazon.com/r53recovery/latest/dg/region-switch.html), [CloudFront origin failover](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html), [Resilience Hub](https://docs.aws.amazon.com/resilience-hub/latest/userguide/what-is.html)
- [AWS Backup: restore testing](https://docs.aws.amazon.com/aws-backup/latest/devguide/restore-testing.html), [Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html), [PITR](https://docs.aws.amazon.com/aws-backup/latest/devguide/point-in-time-recovery.html), [Elastic Disaster Recovery](https://docs.aws.amazon.com/drs/latest/userguide/what-is-drs.html)
- [DMS Serverless](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Serverless.html), [DMS Schema Conversion](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_SchemaConversion.html), [MGN](https://docs.aws.amazon.com/mgn/latest/ug/what-is-application-migration-service.html), [Application Discovery Service](https://docs.aws.amazon.com/application-discovery/latest/userguide/what-is-appdiscovery.html), [Migration Hub](https://docs.aws.amazon.com/migrationhub/latest/ug/whatishub.html), [Snowball Edge](https://docs.aws.amazon.com/snowball/latest/developer-guide/whatisedge.html), [Amazon EVS](https://docs.aws.amazon.com/evs/latest/userguide/what-is-evs.html)
- [ECR replication](https://docs.aws.amazon.com/AmazonECR/latest/userguide/replication.html), [replica secret](https://docs.aws.amazon.com/secretsmanager/latest/userguide/replicate-secrets.html), [KMS multi-Region key](https://docs.aws.amazon.com/kms/latest/developerguide/multi-region-keys-overview.html), [Bedrock cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)

Trước: [26 · Amazon VPC](../26-amazon-vpc/README.md) · Tiếp theo: [28 · More Solutions Architecture](../28-more-solutions-architecture/README.md)
