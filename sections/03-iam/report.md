# 03 · IAM · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Sổ câu sai](../../review.md)

Số trang (tr.) tính theo PDF của chương. Phần đánh dấu **Ngoài slide** là kiến thức bổ sung từ tài liệu AWS, kiểm tra ngày 25/12/2026. Câu hỏi luyện tập do Claude soạn theo phong cách SAA-C03, không phải đề thi thật.

## 1. Tóm tắt trong một phút

IAM trả lời một câu hỏi: **ai được làm gì, trên tài nguyên nào, trong điều kiện nào**. IAM là dịch vụ global, không chọn Region.

| Thành phần | Là gì | Dùng khi |
|---|---|---|
| Root user | Danh tính tạo cùng tài khoản, có toàn quyền | Chỉ cho vài tác vụ bắt buộc dùng root |
| User | Một người, có credential dài hạn | Hạn chế; ưu tiên Identity Center |
| Group | Tập hợp user, không chứa group khác | Gán quyền theo vai trò công việc |
| Role | Danh tính được "mượn" tạm thời, không có mật khẩu | EC2, Lambda, CI, truy cập chéo tài khoản |
| Policy | Tài liệu JSON mô tả quyền | Gắn vào user, group, role hoặc tài nguyên |

Quy tắc chọn nhanh cho đề thi: **code chạy trên AWS cần gọi AWS → role**, không phải access key.

## 2. Kiến thức cần hiểu

### 2.1 User và group (tr. 2, 4)

- Group chỉ chứa user. Không lồng group vào group.
- Một user có thể không thuộc group nào, hoặc thuộc nhiều group. Quyền là **hợp** của mọi policy áp dụng.
- Sơ đồ tr. 4: Charles thuộc Developers và Audit Team nên nhận quyền của cả hai. Fred không thuộc group nào và dùng inline policy.
- **Ngoài slide:** group không thể làm `Principal` trong policy và không thể assume role thay cho user.

| Loại policy | Đặc điểm |
|---|---|
| AWS managed | AWS viết và cập nhật; tiện nhưng thường rộng quyền |
| Customer managed | Bạn viết, tái sử dụng được, có version. Nên dùng mặc định |
| Inline | Gắn chặt với đúng một user, group hoặc role; xóa danh tính là mất policy |

### 2.2 Đọc một policy (tr. 3, 5)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadReports",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::example-bucket/reports/*"
    }
  ]
}
```

- `Version` là phiên bản **ngôn ngữ policy**, không phải ngày bạn viết. Giữ nguyên `2012-10-17`.
- Policy gắn vào danh tính cần `Effect`, `Action`, `Resource` (hoặc `NotAction`, `NotResource`). `Sid` và `Condition` là tùy chọn. Trust policy của role không có `Resource`, vì tài nguyên chính là role đó.
- `Principal` chỉ xuất hiện trong **resource-based policy** (như bucket policy) và **trust policy** của role. Policy gắn vào user hoặc role không có `Principal`, vì danh tính được gắn chính là principal. Slide liệt kê `Principal` chung với các trường khác nên dễ nhầm.

Bẫy ARN của S3:

| Action | Resource đúng |
|---|---|
| `s3:ListBucket` | `arn:aws:s3:::example-bucket` (bucket) |
| `s3:GetObject`, `s3:PutObject` | `arn:aws:s3:::example-bucket/*` (object) |

### 2.3 AWS quyết định cho phép hay từ chối (Ngoài slide, rất hay thi)

```mermaid
flowchart TD
  start["Request tới AWS"] --> deny{"Có explicit Deny<br/>ở bất kỳ policy nào?"}
  deny -->|"Có"| no["TỪ CHỐI"]
  deny -->|"Không"| cap{"SCP, boundary, session policy<br/>có chặn không?"}
  cap -->|"Có"| no
  cap -->|"Không"| allow{"Có Allow hợp lệ?"}
  allow -->|"Không"| no2["TỪ CHỐI<br/>implicit deny"]
  allow -->|"Có"| yes["CHO PHÉP"]
```

- Explicit deny luôn thắng mọi allow.
- **Cùng tài khoản:** identity policy và resource policy lấy phần **hợp**. Một bên allow thường là đủ. Ngoại lệ: **trust policy của role** và **KMS key policy** phải tự cho phép, identity policy một mình không đủ.
- **Khác tài khoản:** cả hai phía đều phải allow.
- Permissions boundary, SCP và session policy chỉ **giới hạn trần**, không tự cấp quyền. Kết quả là phần **giao**. Phần này học kỹ ở [section 24](../24-advanced-identity/README.md).

### 2.4 Role gồm hai policy (tr. 14)

1. **Trust policy**: ai được assume role. Ví dụ `ec2.amazonaws.com`.
2. **Permissions policy**: sau khi assume thì làm được gì.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "ec2.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

**Ngoài slide:**

- EC2 nhận role qua **instance profile**. Console tự tạo; CLI và Terraform phải khai báo.
- Người gắn role vào EC2 hoặc Lambda cần quyền `iam:PassRole`. Quyền này ngăn một developer gắn role admin vào máy của mình để leo thang đặc quyền.
- STS cấp credential tạm thời cho role. SDK tự làm mới, bạn không cần viết code.

```mermaid
sequenceDiagram
  participant App as Ứng dụng trên EC2
  participant IMDS as Instance metadata
  participant STS as AWS STS
  participant S3 as Amazon S3
  Note over IMDS,STS: Trust policy cho phép EC2 mượn role
  STS-->>IMDS: Credential tạm thời, tự xoay
  App->>IMDS: SDK hỏi credential
  IMDS-->>App: Access key, secret, session token
  App->>S3: Request ký bằng credential tạm
  Note over S3: Kiểm tra permissions policy của role
  S3-->>App: Kết quả hoặc AccessDenied
```

### 2.5 Bảo vệ đăng nhập (tr. 6–9)

- **Password policy**: độ dài tối thiểu, loại ký tự, hết hạn, cấm dùng lại mật khẩu, cho user tự đổi.
- **MFA** = thứ bạn biết + thứ bạn giữ. Mật khẩu lộ thì tài khoản vẫn chưa mất.
- Các loại: ứng dụng tạo mã (virtual), passkey hoặc security key (FIDO2/U2F), hardware key fob.

### 2.6 Ba cách truy cập (tr. 10–13)

| Cách | Bảo vệ bằng |
|---|---|
| Console | Mật khẩu + MFA |
| CLI | Access key, hoặc credential tạm thời |
| SDK trong code | Access key, hoặc credential tạm thời |

**Ngoài slide:** SDK tìm credential theo một chuỗi nguồn và **dừng ở nguồn hợp lệ đầu tiên**. Biến môi trường thường được xét trước role của EC2. Vì vậy một `AWS_ACCESS_KEY_ID` còn sót trong `.env` sẽ âm thầm thắng role.

### 2.7 Kiểm tra quyền (tr. 15)

| Công cụ | Phạm vi | Trả lời câu hỏi |
|---|---|---|
| Credentials Report | Cả tài khoản, file CSV | User nào chưa bật MFA? Key nào lâu chưa xoay? |
| Access Advisor (last accessed) | Từng danh tính | Quyền nào được cấp nhưng không dùng? |
| IAM Access Analyzer (**ngoài slide**) | Tài nguyên và policy | Tài nguyên nào bị mở ra ngoài? Policy có lỗi không? |

## 3. Slide và thực tế hiện nay

| Slide | Hiện nay | Khi làm bài |
|---|---|---|
| "One physical user = One AWS user" | AWS khuyến nghị người dùng đăng nhập liên kết qua IAM Identity Center | Nhiều nhân viên hoặc nhiều tài khoản → Identity Center |
| "Use Access Keys for CLI/SDK" | Workload dùng role. Máy cá nhân dùng SSO hoặc `aws login` để lấy credential tạm thời | Đáp án "lưu access key trên EC2" gần như luôn sai |
| U2F security key | Gọi chung là passkey và security key (FIDO2) | Cần chống phishing → chọn nhóm này |
| MFA nên bật cho root | AWS đã bắt buộc MFA cho root; mỗi root hoặc IAM user đăng ký tối đa 8 thiết bị | Vẫn chọn "bật MFA cho root" |
| Access Advisor là "user-level" | Xem được cho user, group, role và policy | Tìm quyền thừa → Access Advisor |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Mỗi worker một role

Pipeline trích xuất tài liệu: API tạo job → SQS → parser worker → S3 và DynamoDB → LLM. Nếu dùng chung một role, lỗi ở parser (phần xử lý file không tin cậy) mở ra toàn bộ hệ thống.

| Thành phần | Quyền cần | Không nên có |
|---|---|---|
| API tạo job | `s3:PutObject` ở `uploads/*`, `sqs:SendMessage` | Đọc kết quả của mọi khách |
| Parser worker | Nhận và xóa message, đọc `uploads/*`, ghi `parsed/*` | `s3:DeleteObject`, `s3:*` |
| LLM gateway | Gọi model, đọc secret của provider | Truy cập S3 dữ liệu gốc |
| Job đánh dấu timeout | `dynamodb:Query`, `dynamodb:UpdateItem` trên một bảng | Quyền SQS, S3 |

Policy cho parser worker:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ConsumeParseQueue",
      "Effect": "Allow",
      "Action": [
        "sqs:ReceiveMessage",
        "sqs:DeleteMessage",
        "sqs:ChangeMessageVisibility",
        "sqs:GetQueueAttributes"
      ],
      "Resource": "arn:aws:sqs:ap-southeast-1:111122223333:parse-jobs"
    },
    {
      "Sid": "ReadUploads",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::example-docs/uploads/*"
    },
    {
      "Sid": "WriteParsed",
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::example-docs/parsed/*"
    }
  ]
}
```

`ChangeMessageVisibility` hay bị quên. Thiếu nó, worker không gia hạn được cho file dài, message hiện lại và bị xử lý hai lần.

### 4.2 Agent harness: quyền phải nằm ngoài model

Harness thực thi tool thay cho model, nên mọi quyền của process harness đều trở thành quyền mà một prompt injection có thể lợi dụng. System prompt không phải ranh giới bảo mật; IAM mới là ranh giới.

Tình huống: agent có tool `run_shell`. Một tài liệu độc hại chèn lệnh gọi `http://169.254.169.254/` để lấy credential của role.

Các lớp phòng vệ:

1. Chạy tool trong sandbox riêng, tốt nhất là không có role nào.
2. Chặn sandbox truy cập địa chỉ metadata `169.254.169.254`. Security group không lọc địa chỉ này, nên phải chặn trong máy hoặc tắt IMDS. Xem thêm về hop limit ở [section 5](../05-ec2-associate/report.md#44-container-và-metadata).
3. Bắt buộc IMDSv2. Lớp này giảm rủi ro SSRF bằng GET đơn giản, nhưng **không** cứu được khi kẻ tấn công chạy được shell trên máy.
4. Tool cần AWS thì gọi qua một service hẹp, có role riêng và kiểm tra tham số.

### 4.3 Tách dữ liệu theo tenant

Một agent phục vụ nhiều khách hàng và đọc `s3://example-docs/<tenant>/`. Role của worker có quyền trên toàn bucket, nên một lỗi ghép chuỗi trong code có thể làm lộ dữ liệu chéo.

Cách làm: với mỗi job, gọi `sts:AssumeRole` kèm **session policy** chỉ cho phép prefix của tenant đó. Quyền thực tế là phần giao giữa role và session policy.

```python
import json

def tenant_credentials(sts, role_arn: str, bucket: str, tenant_id: str) -> dict:
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Action": "s3:GetObject",
            "Resource": f"arn:aws:s3:::{bucket}/{tenant_id}/*",
        }],
    }
    response = sts.assume_role(
        RoleArn=role_arn,
        RoleSessionName=f"tenant-{tenant_id}",
        Policy=json.dumps(policy),
        DurationSeconds=900,
    )
    return response["Credentials"]
```

```mermaid
flowchart LR
  job["Job của tenant A"] --> w["Worker<br/>role đọc cả bucket"]
  w -->|"AssumeRole +<br/>session policy A"| sts["STS"]
  sts --> cred["Credential chỉ<br/>đọc được A/*"]
  cred -->|"được phép"| a["s3 A/*"]
  cred -.->|"bị từ chối"| b["s3 B/*"]
```

- `tenant_id` phải lấy từ phiên đăng nhập đã xác thực và kiểm tra theo định dạng cố định. Không lấy từ output của model, vì ký tự `*` sẽ mở rộng quyền.
- Nếu worker đang chạy bằng một role rồi assume role khác (role chaining), phiên tối đa 1 giờ. Job dài hơn cần lấy credential mới giữa chừng.

### 4.4 Gọi LLM

- **Model trên Bedrock:** worker dùng role với `bedrock:InvokeModel` và `bedrock:InvokeModelWithResponseStream`, không cần API key. Nếu gọi qua inference profile, policy phải cho phép **cả** ARN của profile lẫn ARN của foundation model ở các Region đích. Thiếu một phần sẽ bị `AccessDenied` dù policy trông đúng.
- **Provider ngoài AWS:** IAM không thay được API key của họ. Lưu key trong Secrets Manager và chỉ cho role của LLM gateway gọi `secretsmanager:GetSecretValue`. Các worker khác gọi qua gateway và không thấy key gốc.

### 4.5 Máy cá nhân, CI và worker on-premises

| Nơi chạy | Cách lấy credential |
|---|---|
| Laptop | IAM Identity Center (`aws sso login`) hoặc `aws login` |
| GitHub Actions | OIDC và `AssumeRoleWithWebIdentity`; trust policy giới hạn đúng repo và branch |
| Worker trên EC2, ECS, Lambda | Instance profile, task role, execution role |
| Worker on-premises lấy job từ SQS | IAM Roles Anywhere, dùng chứng chỉ X.509 |

Với code chạy được cả local lẫn AWS: truyền `endpoint_url` khi dùng MinIO hoặc DynamoDB local, để trống khi lên AWS, và **không** truyền `aws_access_key_id` trong code. SDK sẽ tự lấy role.

### 4.6 Gỡ lỗi `AccessDenied`

1. `aws sts get-caller-identity`: đang là ai? Sai danh tính thường do key sót trong `.env`.
2. Đọc thông báo lỗi: thiếu allow, hay có explicit deny? Deny đến từ loại policy nào?
3. So đúng Action và đúng ARN. Với S3, xem lại bucket hay object.
4. Kiểm tra bucket policy, KMS key policy, SCP, permissions boundary.
5. S3 trả 403 cho file không tồn tại nếu bạn thiếu `s3:ListBucket`. Có quyền này thì mới thấy 404.

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| EC2 hoặc Lambda cần gọi S3, DynamoDB | Role |
| "Most secure" và có access key trong đáp án | Loại đáp án đó trước |
| User thuộc nhiều group, một group có Deny | Bị từ chối |
| Danh sách user và trạng thái MFA, tuổi key | Credentials Report |
| Tìm quyền không dùng để thu hẹp | Access Advisor |
| Tìm bucket hoặc role bị chia sẻ ra ngoài | Access Analyzer |
| Nhân viên đăng nhập nhiều tài khoản bằng tài khoản công ty | IAM Identity Center |
| Server on-premises, không muốn key dài hạn | IAM Roles Anywhere |

## 6. Câu hỏi luyện tập

Tự trả lời và nói lý do loại các đáp án còn lại trước khi mở.

**Câu 1.** Ứng dụng trên EC2 cần ghi file vào S3. Cách nào an toàn nhất?

- A. Tạo IAM user, lưu access key trong user data
- B. Lưu access key trong biến môi trường đã mã hóa
- C. Gắn IAM role có quyền `s3:PutObject` cho EC2
- D. Mở bucket public và giới hạn theo IP của EC2

<details><summary>Đáp án</summary>

**C.** Role cấp credential tạm thời và tự xoay. A và B vẫn là key dài hạn. D bỏ xác thực danh tính.

</details>

**Câu 2.** An thuộc group Developers (Allow `s3:*`) và group Contractors (Deny `s3:DeleteObject`). An xóa một object thì sao?

- A. Được, vì `s3:*` rộng hơn
- B. Bị từ chối, vì explicit deny thắng
- C. Phụ thuộc group nào được thêm trước
- D. Được, nếu An có thêm inline policy Allow

<details><summary>Đáp án</summary>

**B.** Thứ tự và độ rộng của allow không quan trọng. D cũng sai: thêm allow không vượt được deny.

</details>

**Câu 3.** Công ty cần danh sách mọi IAM user cùng trạng thái MFA và tuổi access key. Ít công sức nhất?

- A. IAM Access Advisor
- B. AWS CloudTrail
- C. IAM Access Analyzer
- D. IAM Credentials Report

<details><summary>Đáp án</summary>

**D.** A cho biết dịch vụ nào được truy cập lần cuối. B ghi lịch sử gọi API. C tìm truy cập từ bên ngoài và quyền thừa.

</details>

**Câu 4.** Role có policy Allow `s3:ListBucket` và `s3:GetObject` trên `arn:aws:s3:::example-bucket/*`. Tải file được nhưng liệt kê bị từ chối. Vì sao?

- A. Phải thêm ARN `arn:aws:s3:::example-bucket` cho `s3:ListBucket`
- B. `s3:ListBucket` chỉ dùng được với root
- C. Phải đổi `Version` sang ngày hôm nay
- D. Phải thêm `Principal` là chính role đó vào policy đang gắn trên role

<details><summary>Đáp án</summary>

**A.** `ListBucket` là hành động trên bucket, `GetObject` là hành động trên object. D sai vì identity policy không có `Principal`.

</details>

**Câu 5.** Worker ở tài khoản A đọc bucket ở tài khoản B. Bucket policy của B đã allow role của A nhưng vẫn `AccessDenied`. Nguyên nhân nhiều khả năng nhất?

- A. S3 không hỗ trợ truy cập chéo tài khoản
- B. Phải tạo IAM user trong tài khoản B
- C. Role ở A chưa có identity policy allow bucket của B
- D. Hai tài khoản phải cùng Region

<details><summary>Đáp án</summary>

**C.** Truy cập chéo tài khoản cần allow từ cả hai phía. Nếu object dùng SSE-KMS, còn phải xét quyền trên KMS key.

</details>

**Câu 6.** Developer được tạo EC2 nhưng gặp lỗi khi gắn role có sẵn vào máy. Cần quyền nào?

- A. `sts:GetCallerIdentity`
- B. `iam:PassRole` trên role đó
- C. `iam:CreateRole`
- D. `iam:AttachUserPolicy`

<details><summary>Đáp án</summary>

**B.** Giới hạn `Resource` ở đúng role được phép truyền. Allow `iam:PassRole` trên `*` tạo đường leo thang đặc quyền.

</details>

**Câu 7.** Worker trên EC2 đã gắn role mới nhưng `get-caller-identity` vẫn trả về một IAM user cũ. Nên kiểm tra gì trước?

- A. Biến môi trường và file credential còn chứa access key
- B. Security group của EC2 có cho phép outbound tới STS hay không
- C. Password policy của tài khoản
- D. Role chưa bật MFA

<details><summary>Đáp án</summary>

**A.** SDK dừng ở nguồn credential hợp lệ đầu tiên, và key tĩnh thường được xét trước role của EC2. Gỡ key rồi khởi động lại process.

</details>

**Câu 8.** Parser chạy on-premises cần đọc SQS và ghi S3. Quy định cấm credential dài hạn. Chọn gì?

- A. Access key xoay mỗi 90 ngày
- B. Instance profile
- C. Dùng chung role của Lambda bằng cách sao chép credential
- D. IAM Roles Anywhere với chứng chỉ X.509

<details><summary>Đáp án</summary>

**D.** A vẫn là credential dài hạn. B chỉ dành cho EC2. C không tự làm mới và phá vỡ việc truy vết.

</details>

**Câu 9.** Agent đa tenant dùng một role đọc toàn bucket. Cần bảo đảm mỗi job chỉ đọc được prefix của một tenant, kể cả khi code có lỗi. Cách phù hợp nhất?

- A. Ghi rõ trong system prompt là chỉ đọc tenant hiện tại
- B. Assume role cho từng job kèm session policy giới hạn prefix
- C. Bật MFA cho role
- D. Đặt tên file khó đoán

<details><summary>Đáp án</summary>

**B.** Quyền thực tế là phần giao của role và session policy, do AWS thực thi. A và D không phải kiểm soát truy cập. C không giới hạn prefix.

</details>

**Câu 10.** Phát biểu nào đúng? (Chọn hai)

- A. Group có thể chứa group khác
- B. IAM là dịch vụ global
- C. Một user chỉ thuộc một group
- D. Mặc định user mới có quyền đọc mọi dịch vụ
- E. User mới không có quyền gì cho đến khi được cấp

<details><summary>Đáp án</summary>

**B và E.** Mọi thứ bắt đầu từ implicit deny.

</details>

### Luyện thêm

**Câu 11.** Công ty muốn loại MFA chống được trang đăng nhập giả mạo (phishing). Chọn gì?

- A. Mã gửi qua email
- B. Ứng dụng tạo mã trên điện thoại
- C. Đổi mật khẩu mỗi 30 ngày
- D. Passkey hoặc security key FIDO2

<details><summary>Đáp án</summary>

**D.** Khóa FIDO2 gắn với đúng tên miền, nên trang giả không dùng được. Mã 6 số vẫn có thể bị người dùng nhập vào trang giả.

</details>

**Câu 12.** Policy có `Allow ec2:*` và `Deny ec2:TerminateInstances` khi `aws:MultiFactorAuthPresent` không phải `true`. User đăng nhập không có MFA thì sao?

- A. Không làm được gì với EC2
- B. Làm được mọi việc với EC2, trừ terminate
- C. Terminate được, vì `ec2:*` rộng hơn
- D. Chỉ xem được, không tạo được

<details><summary>Đáp án</summary>

**B.** Deny chỉ áp dụng cho đúng một action khi thiếu MFA. Đây là mẫu bảo vệ thao tác nguy hiểm.

</details>

**Câu 13.** Một role có quyền trên 20 dịch vụ. Cần biết dịch vụ nào thực sự được dùng để thu hẹp quyền.

- A. Credentials Report
- B. Password policy
- C. Access Advisor (last accessed)
- D. AWS Budgets

<details><summary>Đáp án</summary>

**C.** Access Advisor cho biết lần truy cập cuối của từng dịch vụ. Credentials Report chỉ nói về mật khẩu, key và MFA.

</details>

**Câu 14.** Công ty có 500 nhân viên trong Active Directory, cần vào 12 tài khoản AWS bằng tài khoản công ty sẵn có.

- A. IAM Identity Center kết nối với Active Directory
- B. Tạo 500 IAM user trong mỗi tài khoản
- C. Dùng chung một IAM user cho mỗi phòng ban
- D. Gửi access key của root qua kênh mã hóa

<details><summary>Đáp án</summary>

**A.** Đăng nhập một lần, credential tạm thời, quản lý tập trung. B tạo 6.000 user phải bảo trì.

</details>

**Câu 15.** Vừa tạo tài khoản AWS mới. Hai việc nên làm với root user? (Chọn hai)

- A. Tạo access key cho root để dùng CLI
- B. Dùng root cho công việc hằng ngày
- C. Bật MFA cho root
- D. Chia sẻ mật khẩu root cho cả đội
- E. Tạo danh tính quản trị riêng và ngừng dùng root hằng ngày

<details><summary>Đáp án</summary>

**C và E.** Root chỉ dành cho vài tác vụ bắt buộc. Không tạo access key cho root.

</details>

**Câu 16.** Lambda cần ghi vào bảng DynamoDB. Cấp quyền ở đâu?

- A. Access key trong biến môi trường của Lambda
- B. Execution role của Lambda
- C. Security group của Lambda
- D. Group chứa developer viết hàm

<details><summary>Đáp án</summary>

**B.** Lambda mượn execution role khi chạy. Security group không cấp quyền gọi API của AWS.

</details>

**Câu 17.** 200 developer cần cùng một bộ quyền, danh sách người thay đổi liên tục. Ít vận hành nhất với IAM?

- A. Gắn inline policy cho từng user
- B. Tạo cho mỗi người một policy riêng rồi gắn trực tiếp
- C. Dùng chung một user
- D. Gắn policy vào group, thêm hoặc bớt user khỏi group

<details><summary>Đáp án</summary>

**D.** Quyền theo vai trò nằm ở một chỗ. C làm mất khả năng truy vết ai đã làm gì.

</details>

**Câu 18.** Role có đủ quyền S3 nhưng EC2 không mượn được. Trust policy đang ghi `lambda.amazonaws.com`. Sửa gì?

- A. Đổi `Principal` thành `ec2.amazonaws.com`
- B. Thêm `s3:*` vào permissions policy
- C. Mở cổng 443 cho EC2
- D. Tạo access key cho role

<details><summary>Đáp án</summary>

**A.** Trust policy quyết định ai được mượn role. Permissions policy đã đúng. Role không có access key dài hạn.

</details>

**Câu 19.** Access key của một IAM user bị đẩy lên repo công khai. Làm gì **đầu tiên**?

- A. Xóa commit khỏi lịch sử Git rồi chuyển repo sang riêng tư
- B. Vô hiệu hóa key, rồi thay key và xem CloudTrail
- C. Đổi mật khẩu console của user
- D. Tạo thêm user mới

<details><summary>Đáp án</summary>

**B.** Key đã lộ thì coi như đã bị sao chép; xóa commit không thu hồi được nó. Đổi mật khẩu không ảnh hưởng access key.

</details>

**Câu 20.** Developer được tự tạo role cho ứng dụng, nhưng role đó không bao giờ được vượt quá một mức quyền định sẵn.

- A. Password policy
- B. Group riêng cho developer
- C. Xem Credentials Report hằng tuần để tìm role vượt quyền
- D. Permissions boundary bắt buộc trên role do developer tạo

<details><summary>Đáp án</summary>

**D.** Boundary đặt trần quyền: quyền thực tế là phần giao. C chỉ phát hiện, không ngăn.

</details>

**Câu 21.** 30 role cần cùng một policy, và khi sửa thì cả 30 phải đổi theo, có lịch sử phiên bản.

- A. Inline policy trong từng role
- B. AWS managed policy `AdministratorAccess`
- C. Customer managed policy gắn vào 30 role
- D. Bucket policy

<details><summary>Đáp án</summary>

**C.** Sửa một lần áp dụng cho tất cả và quay lại phiên bản cũ được. Inline phải sửa 30 nơi.

</details>

**Câu 22.** Công ty giám sát bên thứ ba cần mượn role trong tài khoản của bạn. Họ phục vụ nhiều khách hàng. Ngăn họ bị lợi dụng để truy cập nhầm tài khoản bằng cách nào?

- A. Yêu cầu `ExternalId` trong trust policy
- B. Gửi họ access key
- C. Cho phép `Principal` là `*`
- D. Tạo IAM user cho từng nhân viên của họ

<details><summary>Đáp án</summary>

**A.** External ID chống bài toán confused deputy. C cho bất kỳ ai mượn role.

</details>

**Câu 23.** Cần phát hiện bucket S3 và role nào đang được chia sẻ ra ngoài tài khoản.

- A. Access Advisor
- B. Credentials Report
- C. IAM policy simulator
- D. IAM Access Analyzer

<details><summary>Đáp án</summary>

**D.** Access Analyzer phân tích resource policy để tìm truy cập từ bên ngoài.

</details>

**Câu 24.** Agent có tool chạy code Python do LLM sinh ra. Agent cần đọc một bảng DynamoDB. Thiết kế quyền nào tốt nhất?

- A. Chạy code trong container của agent, dùng chung role
- B. Sandbox không có role; agent đọc bảng qua một tool riêng có role hẹp
- C. Ghi trong system prompt là không được đọc bảng khác
- D. Cho sandbox role `AdministratorAccess` để tránh lỗi

<details><summary>Đáp án</summary>

**B.** Code không tin cậy không chạm được credential. Với A, code chỉ cần gọi metadata là lấy được role.

</details>

**Câu 25.** Worker gọi model trên Bedrock qua inference profile liên Region và bị `AccessDenied`. Policy chỉ cho phép ARN của inference profile. Thiếu gì?

- A. Access key của Bedrock
- B. MFA cho role
- C. ARN của foundation model ở các Region đích
- D. Security group của worker mở cổng 443 tới mọi Region đích

<details><summary>Đáp án</summary>

**C.** Inference profile chuyển request tới model ở nhiều Region, nên policy phải cho phép cả hai loại ARN.

</details>

## 7. Đạt section này khi bạn giải thích được

- [ ] Vì sao role an toàn hơn access key, và SDK lấy credential của role bằng cách nào
- [ ] Trust policy khác permissions policy ở đâu
- [ ] Kết quả khi một allow gặp một deny; khi không có policy nào
- [ ] Khác biệt giữa truy cập cùng tài khoản và khác tài khoản
- [ ] ARN đúng cho `ListBucket` và `GetObject`
- [ ] Vì sao prompt không thể thay IAM khi giới hạn quyền của agent
- [ ] Khi nào dùng Credentials Report, Access Advisor, Access Analyzer

## Nguồn

- [Security best practices in IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
- [Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [MFA trong IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_mfa.html)
- [AssumeRole và session policy](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html)
- [Chuỗi credential của SDK](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html)
- [Quyền cho Bedrock inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html)

Tiếp theo: [04 · EC2 Basics](../04-ec2-basics/report.md)
