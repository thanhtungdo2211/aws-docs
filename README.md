# AWS Solutions Architect Associate · SAA-C03

Sổ tay tự học theo [khóa học của Stéphane Maarek](https://www.udemy.com/course/aws-certified-solutions-architect-associate-saa-c02/). Đường dẫn ghi C02 nhưng slide v50 trang 6 ghi C03. Số thứ tự bên dưới theo PDF, gộp bìa và mục lục vào phần mở đầu.

## Cách học

- Mở ghi chú từng bài để xem slide và lab trên máy. Đọc script trước khi chạy, dùng tài khoản thực hành và xóa tài nguyên sau buổi học.
- Tự giải thích một tình huống chọn dịch vụ, ghi lại lý do loại các đáp án khác và đánh dấu [x] sau khi tự kiểm tra.
- Xem lại [sổ câu sai](review.md) sau 1, 3 và 7 ngày. Dùng ví dụ giả lập trong ghi chú, tránh lưu khóa và thông tin tài khoản.

## Tiến độ

- [ ] [01 · Introduction](sections/01-introduction/README.md) · tr. 1–13
- [ ] [02 · Getting Started with AWS](sections/02-getting-started-with-aws/README.md) · tr. 14–23
- [ ] [03 · IAM](sections/03-iam/README.md) · tr. 24–40
- [ ] [04 · EC2 Basics](sections/04-ec2-basics/README.md) · tr. 41–77 · lab
- [ ] [05 · EC2 Associate](sections/05-ec2-associate/README.md) · tr. 78–93 · lab
- [ ] [06 · EC2 Instance Storage](sections/06-ec2-instance-storage/README.md) · tr. 94–118 · lab
- [ ] [07 · High Availability and Scalability](sections/07-high-availability-and-scalability/README.md) · tr. 119–160
- [ ] [08 · RDS Aurora and ElastiCache](sections/08-rds-aurora-and-elasticache/README.md) · tr. 161–193
- [ ] [09 · Route 53](sections/09-route-53/README.md) · tr. 194–227 · lab
- [ ] [10 · Classic Solutions Architecture](sections/10-classic-solutions-architecture/README.md) · tr. 228–267
- [ ] [11 · Amazon S3](sections/11-amazon-s3/README.md) · tr. 268–293 · lab
- [ ] [12 · S3 Advanced](sections/12-s3-advanced/README.md) · tr. 294–313
- [ ] [13 · S3 Security](sections/13-s3-security/README.md) · tr. 314–339 · lab
- [ ] [14 · CloudFront and Global Accelerator](sections/14-cloudfront-and-global-accelerator/README.md) · tr. 340–354
- [ ] [15 · AWS Storage Extras](sections/15-aws-storage-extras/README.md) · tr. 355–379
- [ ] [16 · Integration and Messaging](sections/16-integration-and-messaging/README.md) · tr. 380–418 · lab
- [ ] [17 · Containers on AWS](sections/17-containers-on-aws/README.md) · tr. 419–445
- [ ] [18 · Serverless Overview](sections/18-serverless-overview/README.md) · tr. 446–498 · lab
- [ ] [19 · Serverless Architectures](sections/19-serverless-architectures/README.md) · tr. 499–520
- [ ] [20 · Databases in AWS](sections/20-databases-in-aws/README.md) · tr. 521–534
- [ ] [21 · Data and Analytics](sections/21-data-and-analytics/README.md) · tr. 535–567 · lab
- [ ] [22 · Machine Learning](sections/22-machine-learning/README.md) · tr. 568–582
- [ ] [23 · Monitoring Audit and Performance](sections/23-monitoring-audit-and-performance/README.md) · tr. 583–626
- [ ] [24 · Advanced Identity](sections/24-advanced-identity/README.md) · tr. 627–655
- [ ] [25 · Security and Encryption](sections/25-security-and-encryption/README.md) · tr. 656–704 · lab
- [ ] [26 · Amazon VPC](sections/26-amazon-vpc/README.md) · tr. 705–782
- [ ] [27 · Disaster Recovery and Migrations](sections/27-disaster-recovery-and-migrations/README.md) · tr. 783–809
- [ ] [28 · More Solutions Architecture](sections/28-more-solutions-architecture/README.md) · tr. 810–831
- [ ] [29 · Other Services](sections/29-other-services/README.md) · tr. 832–859 · lab
- [ ] [30 · White Papers and Architectures](sections/30-white-papers-and-architectures/README.md) · tr. 860–866
- [ ] [31 · Exam Review and Tips](sections/31-exam-review-and-tips/README.md) · tr. 867–882
- [ ] [32 · Congratulations](sections/32-congratulations/README.md) · tr. 883–884

## Khôi phục trên máy mới

Git chỉ lưu ghi chú, cấu hình và công cụ. Theo yêu cầu ở trang 2, giữ tài liệu khóa học trên máy cá nhân. Các liên kết slide và lab chỉ hoạt động sau khi chuẩn bị tài liệu cục bộ.

Đặt file `AWS Certified Solutions Architect Slides v50.pdf` ở thư mục gốc hoặc trong `source/`. Đặt các thư mục lab gốc trực tiếp trong `source/`. Chạy từ thư mục gốc với Python 3.10+.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/prepare.py
```

Script chỉ tạo file còn thiếu. Để tạo lại một PDF, di chuyển bản cũ ra ngoài thư mục bài rồi chạy lại. File `sections.txt` ghi trang bắt đầu, tên bài và đường dẫn lab sau dấu `|`. Lab S3 về bảo mật nằm ở bài 13, truy vấn Athena ở bài 21.

## Lưu tiến độ

```sh
git add README.md review.md sections/
git diff --cached
git commit -m "notes(iam): phân biệt role và policy"
```
