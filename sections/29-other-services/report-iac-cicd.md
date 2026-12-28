# 29 · CloudFormation, SAM, CodeBuild và CI/CD · Report chi tiết

[Mục lục](../../README.md) · [Ghi chú](README.md) · [Slide](slides.pdf) · [Lab](labs/) · [Sổ câu sai](../../review.md)

Report này chỉ gồm phần CloudFormation của chương 29 (tr. 2–6) và mở rộng sang SAM, CodeBuild, CI/CD. Slide không dạy ba chủ đề sau, nên hầu hết nội dung là **ngoài slide**, lấy từ tài liệu AWS, kiểm tra ngày 28/12/2026. Câu hỏi luyện tập do Claude soạn, không phải đề thi thật.

## 1. Tóm tắt trong một phút

**Có thi không?** Theo danh sách dịch vụ trong hướng dẫn thi SAA-C03:

| Dịch vụ | Trong phạm vi thi? | Học để |
|---|---|---|
| **CloudFormation** | **Có** | Thi và làm việc |
| Elastic Beanstalk, ECR, X-Ray | **Có** | Thi và làm việc |
| SAM | Không được nêu tên | Làm việc; đề có thể nhắc như một cách viết CloudFormation |
| CodeBuild, CodeDeploy, CodeCommit, CDK | **Ngoài phạm vi** | Làm việc |
| CodePipeline | Không được nêu tên | Làm việc |

Vì vậy: học kỹ mục 2.1–2.4 cho kỳ thi. Các mục còn lại phục vụ công việc hằng ngày, và là nền cho chứng chỉ Developer hoặc DevOps.

```mermaid
flowchart LR
  code["Code + template"] --> build["CodeBuild<br/>test, build image"]
  build --> ecr["ECR<br/>image theo commit"]
  build --> pkg["Template đã đóng gói"]
  ecr --> deploy{"Cách deploy"}
  pkg --> deploy
  deploy -->|"SAM / CloudFormation"| lambda["Lambda, API Gateway,<br/>SQS, DynamoDB"]
  deploy -->|"ECS hoặc CodeDeploy"| ecs["ECS service"]
```

## 2. Kiến thức cần hiểu

### 2.1 CloudFormation (tr. 2–5)

Bạn mô tả **kết quả muốn có** trong template YAML hoặc JSON. CloudFormation tạo tài nguyên theo đúng thứ tự và gom chúng vào một **stack**.

| Phần của template | Dùng để |
|---|---|
| `Resources` | Tài nguyên cần tạo. Phần **bắt buộc** duy nhất |
| `Parameters` | Giá trị thay đổi theo môi trường |
| `Mappings` | Bảng tra, ví dụ AMI theo Region |
| `Conditions` | Chỉ tạo tài nguyên khi thỏa điều kiện |
| `Outputs` | Giá trị xuất ra, dùng cho stack khác |

Lợi ích trong slide: không tạo tay, thay đổi được review như code, gắn tag để theo dõi chi phí, xóa dev buổi tối và dựng lại buổi sáng.

Xem sơ đồ của template bằng **Infrastructure Composer** (tr. 5). Tài nguyên chưa được hỗ trợ thì dùng **custom resource** (tr. 4).

### 2.2 Cập nhật stack an toàn (ngoài slide)

```mermaid
flowchart TD
  edit["Sửa template"] --> cs["Tạo change set"]
  cs --> look{"Có dòng<br/>Replacement: True?"}
  look -->|"Không"| run["Chạy change set"]
  look -->|"Có, tài nguyên không giữ dữ liệu"| run
  look -->|"Có, là database hoặc queue"| stop["Dừng lại:<br/>dữ liệu cũ có thể bị xóa"]
  run --> ok{"Thành công?"}
  ok -->|"Có"| done["UPDATE_COMPLETE"]
  ok -->|"Không"| back["Tự rollback về bản trước"]
```

- **Change set**: xem trước thay đổi. Không đảm bảo lúc chạy sẽ thành công.
- Mỗi thuộc tính có một kiểu cập nhật: không gián đoạn, gián đoạn ngắn, hoặc **Replacement**, tức là tạo tài nguyên mới rồi xóa cái cũ.
- Mặc định, cập nhật lỗi thì CloudFormation **tự rollback**.
- **Drift detection**: tìm tài nguyên bị sửa tay ngoài CloudFormation.

### 2.3 Giữ dữ liệu khi stack bị xóa (ngoài slide)

| Thuộc tính | Bảo vệ khi |
|---|---|
| `DeletionPolicy: Retain` | Xóa stack, hoặc gỡ tài nguyên khỏi template |
| `UpdateReplacePolicy: Retain` | Cập nhật làm **thay thế** tài nguyên |
| `Snapshot` cho cả hai | Tài nguyên hỗ trợ snapshot, như RDS, EBS |
| Termination protection | Xóa nhầm cả stack |

Hai thuộc tính đầu **không thay cho nhau**. Chỉ đặt `DeletionPolicy` thì một lần đổi tên bảng DynamoDB vẫn xóa bảng cũ. Luôn đặt cả hai cho nơi giữ dữ liệu.

Mặc định khi không khai báo: tài nguyên bị xóa. Ngoại lệ: RDS cluster, và RDS instance không thuộc cluster, mặc định là `Snapshot`. Bucket S3 còn object thì xóa stack sẽ lỗi.

### 2.4 Quyền và chia sẻ giữa các stack (tr. 6)

**Service role**: CloudFormation dùng role này để tạo tài nguyên thay cho người chạy.

```mermaid
flowchart LR
  dev["Developer<br/>cloudformation:*<br/>iam:PassRole"] -->|"gửi template + role"| cfn["CloudFormation"]
  cfn -->|"mượn"| role["Service role<br/>quyền tạo S3"]
  role --> s3["S3 bucket"]
  dev -.->|"không có quyền trực tiếp"| s3
```

Developer chỉ cần `iam:PassRole` trên đúng role đó. Đây là cách trả lời cho đề "cho phép tạo tài nguyên qua template nhưng không cho quyền trực tiếp".

| Nhu cầu | Dùng |
|---|---|
| Một template cho **nhiều account và Region** | **StackSets** |
| Stack này dùng giá trị của stack khác, cùng account và Region | `Export` và `Fn::ImportValue` |
| Đóng gói thành phần dùng lại trong một stack lớn | Nested stack |

### 2.5 SAM: cách viết ngắn cho serverless

SAM là CloudFormation với cú pháp rút gọn. Dòng `Transform: AWS::Serverless-2016-10-31` báo CloudFormation mở rộng template trước khi chạy.

| Viết trong SAM | CloudFormation tạo ra |
|---|---|
| `AWS::Serverless::Function` | Lambda function, IAM role |
| `Events` kiểu `SQS` | Event source mapping và quyền đọc queue |
| `Events` kiểu `Api` | API Gateway và quyền gọi Lambda |
| `AutoPublishAlias` | Lambda version và alias |
| `DeploymentPreference` | Tài nguyên CodeDeploy để chuyển traffic dần |

```mermaid
flowchart LR
  tpl["template.yaml"] --> b["sam build"]
  b --> art[".aws-sam/build"]
  art --> d["sam deploy"]
  d -->|"file zip"| s3["S3"]
  d -->|"container image"| ecr["ECR"]
  d --> cs["Change set"]
  cs --> stack["CloudFormation stack"]
```

| Lệnh | Dùng khi |
|---|---|
| `sam validate --lint` | Kiểm tra template, chạy trong CI |
| `sam build` | Đóng gói code và thư viện |
| `sam local invoke` | Chạy thử hàm trên máy bằng Docker |
| `sam deploy` | Tạo change set và triển khai |
| `sam sync` | Đẩy code nhanh lúc phát triển. **Không** dùng cho production |

Hai điều cần nhớ:

- SAM tự tạo IAM role nên lệnh deploy phải có `CAPABILITY_IAM`.
- **Policy template** như `SQSPollerPolicy`, `S3ReadPolicy`, `DynamoDBCrudPolicy` cho quyền hẹp theo từng tài nguyên. Nhưng `Crud` gồm cả quyền xóa, nên hàm chỉ đọc thì chọn bản `Read`.

**SAM, CDK hay Terraform?**

| | Hợp khi |
|---|---|
| SAM | Hệ thống chủ yếu là Lambda, API Gateway, SQS, DynamoDB |
| CDK | Muốn viết hạ tầng bằng Python, TypeScript. Cuối cùng vẫn sinh ra CloudFormation |
| Terraform | Nhiều nhà cung cấp, hoặc công ty đã chuẩn hóa. Không dùng CloudFormation |

Tránh để **hai công cụ cùng quản lý một tài nguyên**. Pipeline đăng ký task definition mới trong khi Terraform vẫn giữ bản cũ là nguồn xung đột quen thuộc.

### 2.6 CodeBuild

Dịch vụ chạy build trong container dùng một lần. Không phải giữ server build, trả tiền theo thời gian chạy.

| Khái niệm | Ý nghĩa |
|---|---|
| Build project | Nguồn code, môi trường, role, nơi lưu kết quả |
| `buildspec.yml` | Các lệnh cần chạy, mặc định nằm ở gốc repo |
| Service role | Quyền của build: đẩy ECR, đọc secret, deploy |
| Privileged mode | Cần bật để build Docker image trên compute EC2 |
| Artifacts | File kết quả, lưu ở S3 |
| Log | CloudWatch Logs |

Bốn phase chạy theo thứ tự: `install` → `pre_build` → `build` → `post_build`.

**Bẫy:** khi `build` lỗi, `post_build` **vẫn chạy**. Nếu lệnh push hoặc deploy nằm ở `post_build`, phải tự kiểm tra biến `CODEBUILD_BUILD_SUCCEEDING`.

**Tăng tốc build image:**

| Cách cache | Đặc điểm |
|---|---|
| S3 cache | Dùng chung giữa các máy build, tốn thời gian tải |
| Local cache (source, Docker layer) | Nhanh, nhưng chỉ còn khi trúng đúng máy cũ. Kém hiệu quả nếu build thưa |

**Build trong VPC:** cần khi test phải vào database ở private subnet. Khi đó phải có **NAT Gateway** để ra Internet, vì build không được gán public IP. Đây là câu hỏi mạng quen thuộc, giống Lambda trong VPC ([chương 5](../05-ec2-associate/report.md#48-allowlist-ip-theo-cả-hai-chiều)).

CodeBuild còn chạy được làm **self-hosted runner cho GitHub Actions**: giữ workflow ở GitHub, còn máy chạy nằm trong AWS, có IAM role và vào được VPC.

### 2.7 CodePipeline và CodeDeploy

- **CodePipeline** nối các bước: Source → Build → Approval → Deploy. Bước duyệt tay chờ tối đa **7 ngày**, quá hạn coi như lỗi.
- **CodeDeploy** lo phần chuyển phiên bản cho EC2, on-premises, Lambda và ECS, và tự rollback khi alarm kêu.
- Pipeline lỗi có thể báo qua EventBridge ([chương 23](../23-monitoring-audit-and-performance/README.md), tr. 22 có nêu CodeBuild là nguồn sự kiện).

### 2.8 Các chiến lược deploy

| Chiến lược | Cách làm | Rollback | Tốn thêm |
|---|---|---|---|
| All-at-once | Thay hết cùng lúc | Chậm, có gián đoạn | Không |
| Rolling | Thay từng phần | Phải deploy lại bản cũ | Ít |
| **Blue/green** | Dựng đủ bản mới, chuyển traffic | **Nhanh**, bản cũ còn đó | Gấp đôi trong lúc deploy |
| **Canary** | 10% trước, theo dõi, rồi phần còn lại | Nhanh, ít người bị ảnh hưởng | Tùy nền tảng |
| Linear | Tăng đều, ví dụ 10% mỗi phút | Nhanh | Tùy nền tảng |

```mermaid
flowchart LR
  user["Người dùng"] --> alias["Lambda alias: live"]
  alias -->|"90%"| v1["Version 7"]
  alias -->|"10%"| v2["Version 8"]
  v2 --> alarm{"Alarm lỗi kêu<br/>trong 10 phút?"}
  alarm -->|"Có"| rb["CodeDeploy đưa<br/>100% về version 7"]
  alarm -->|"Không"| go["100% sang version 8"]
```

Trên ECS:

- **Rolling** là mặc định. Bật **deployment circuit breaker** kèm rollback để tự quay lại khi task mới không khỏe.
- Blue/green, canary: ECS nay làm được trực tiếp; cách cũ là qua CodeDeploy.

### 2.9 ECR

- Gắn tag theo **commit**, và bật **tag immutability** để không ai ghi đè. Có thể loại trừ riêng tag như `latest`.
- **Lifecycle policy** dọn image cũ. Kiểm tra bằng preview trước khi áp dụng, và luôn giữ đủ bản để rollback.
- Bật quét lỗ hổng khi push.

## 3. Slide và thực tế hiện nay

| Slide hoặc quan niệm cũ | Hiện nay | Khi làm bài |
|---|---|---|
| CloudFormation hỗ trợ gần như mọi tài nguyên | Đúng | "Hạ tầng lặp lại, nhiều môi trường" → CloudFormation |
| "CodeCommit đã ngừng nhận khách mới" (tin 7/2024) | AWS đã **mở lại** cho khách hàng mới | Ngoài phạm vi thi |
| Blue/green trên ECS phải dùng CodeDeploy | ECS có sẵn blue/green và canary | Ngoài phạm vi thi |
| Lưu access key trong CI | Dùng **OIDC** để lấy credential tạm | Đáp án có access key dài hạn gần như luôn sai |

## 4. Áp dụng vào hệ thống AI của bạn

### 4.1 Hai mẫu pipeline thường gặp

**Mẫu A: serverless bằng SAM.** Mọi thứ nằm trong một template, hợp với API nhỏ và Lambda xử lý tài liệu.

**Mẫu B: container trên ECS.** Hạ tầng do Terraform giữ, pipeline chỉ build image và cập nhật service.

```mermaid
sequenceDiagram
  autonumber
  participant G as GitHub Actions
  participant S as AWS STS
  participant B as CodeBuild
  participant E as ECR
  participant C as ECS
  G->>S: Đổi OIDC token lấy credential tạm
  S-->>G: Credential hết hạn sau 1 giờ
  G->>B: Kích hoạt build theo commit
  B->>E: Push image, tag là commit
  B->>C: Chạy task migration, chờ exit code 0
  B->>C: Cập nhật service sang task definition mới
  C-->>B: Service ổn định, hoặc tự rollback
```

### 4.2 GitHub Actions vào AWS không cần access key

Trust policy của role phải khóa **đúng repo và đúng nhánh**:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/example-repo:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

- `sub` là `repo:example-org/*` thì **mọi repo** trong tổ chức đều deploy được, kể cả repo thử nghiệm.
- Workflow dùng GitHub environment thì `sub` có dạng `repo:example-org/example-repo:environment:prd`. Khi đó phải đặt quy tắc bảo vệ cho environment.
- Mỗi môi trường một role, và production nên ở account riêng.

### 4.3 Buildspec cho image

```yaml
version: 0.2

phases:
  pre_build:
    commands:
      - IMAGE_TAG=$(echo "$CODEBUILD_RESOLVED_SOURCE_VERSION" | cut -c 1-12)
      - aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
  build:
    commands:
      - docker build --build-arg APP_VERSION="$IMAGE_TAG" -t "$REPOSITORY_URI:$IMAGE_TAG" .
      - docker run --rm "$REPOSITORY_URI:$IMAGE_TAG" python -c "import app"
  post_build:
    commands:
      # post_build vẫn chạy khi build lỗi, nên phải tự dừng lại.
      - test "$CODEBUILD_BUILD_SUCCEEDING" = "1"
      - docker push "$REPOSITORY_URI:$IMAGE_TAG"
      - printf '{"ImageURI":"%s"}' "$REPOSITORY_URI:$IMAGE_TAG" > imageDetail.json

artifacts:
  files:
    - imageDetail.json
```

- **Build một lần, dùng cho mọi môi trường.** Build lại cho production nghĩa là production chạy một image chưa ai kiểm tra.
- Task definition trỏ vào tag theo commit, không dùng `latest`. Với `latest`, bạn không biết đang chạy bản nào và không rollback được chắc chắn.
- `docker run ... import app` là bước rẻ nhất để bắt lỗi thiếu thư viện trước khi deploy.
- Build nhiều image: build **hết** rồi mới push. Nếu không, lỗi giữa chừng để lại một nửa image mới.

### 4.4 Thứ tự deploy khi có thay đổi schema

Trong lúc deploy, bản cũ và bản mới **chạy cùng lúc** và đọc chung database, queue, index.

```mermaid
flowchart LR
  a["1. Thêm cột hoặc field mới<br/>code cũ không cần biết"] --> b["2. Deploy code ghi<br/>cả cũ và mới"]
  b --> c["3. Backfill"]
  c --> d["4. Deploy code chỉ<br/>đọc field mới"]
  d --> e["5. Xóa field cũ"]
```

- **Migration chạy trước**, là một task riêng, và pipeline phải **chờ và đọc exit code**. Lệnh `run-task` trả về thành công ngay khi ECS nhận yêu cầu, không phải khi task xong.
- Message trong queue: worker mới phải đọc được message cũ. Dùng `schema_version` ([chương 16](../16-integration-and-messaging/report.md#42-message-nên-chứa-gì)).
- Chỉ xóa thứ cũ ở lần deploy **sau**, khi chắc chắn không cần rollback.

### 4.5 Rollback có thật sự chạy được không?

| Thay đổi | Quay lại bằng |
|---|---|
| Code của container | Task definition cũ, vẫn trỏ image theo commit |
| Code của Lambda | Chuyển alias về version cũ |
| Hạ tầng CloudFormation | Deploy lại commit cũ |
| Schema đã xóa cột | **Không quay lại được** |
| Embedding tạo bằng model mới | Giữ index cũ, đổi alias về |
| Prompt | Chọn lại version prompt cũ, không cần deploy |

Pipeline chờ service ổn định rồi hết giờ **không có nghĩa là đã rollback**. Nếu chưa bật circuit breaker kèm rollback, ECS vẫn tiếp tục thử bản lỗi.

### 4.6 SAM cho Lambda xử lý tài liệu

```yaml
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31

Resources:
  JobsTable:
    Type: AWS::DynamoDB::Table
    DeletionPolicy: Retain
    UpdateReplacePolicy: Retain
    Properties:
      BillingMode: PAY_PER_REQUEST
      PointInTimeRecoverySpecification:
        PointInTimeRecoveryEnabled: true
      AttributeDefinitions:
        - AttributeName: job_id
          AttributeType: S
      KeySchema:
        - AttributeName: job_id
          KeyType: HASH

  JobDeadLetterQueue:
    Type: AWS::SQS::Queue
    Properties:
      MessageRetentionPeriod: 1209600

  JobQueue:
    Type: AWS::SQS::Queue
    Properties:
      VisibilityTimeout: 1800
      RedrivePolicy:
        deadLetterTargetArn: !GetAtt JobDeadLetterQueue.Arn
        maxReceiveCount: 3

  ParserFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: src/
      Handler: app.handler
      Runtime: python3.13
      Timeout: 300
      MemorySize: 1024
      AutoPublishAlias: live
      DeploymentPreference:
        Type: Canary10Percent10Minutes
        Alarms:
          - !Ref ParserErrorAlarm
      Environment:
        Variables:
          JOBS_TABLE: !Ref JobsTable
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !Ref JobsTable
      Events:
        Jobs:
          Type: SQS
          Properties:
            Queue: !GetAtt JobQueue.Arn
            BatchSize: 1
            FunctionResponseTypes: [ReportBatchItemFailures]
            ScalingConfig:
              MaximumConcurrency: 4

  ParserErrorAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/Lambda
      MetricName: Errors
      Dimensions:
        - Name: FunctionName
          Value: !Ref ParserFunction
      Statistic: Sum
      Period: 60
      EvaluationPeriods: 1
      Threshold: 3
      ComparisonOperator: GreaterThanOrEqualToThreshold
      TreatMissingData: notBreaching
```

Đọc template này bằng kiến thức các chương trước:

- Visibility timeout 1.800 giây bằng 6 lần timeout của hàm ([chương 16](../16-integration-and-messaging/report.md#43-đặt-visibility-timeout-cho-job-gọi-llm)).
- `MaximumConcurrency` bảo vệ quota LLM ([chương 7](../07-high-availability-and-scalability/report.md#43-scale-worker-theo-sqs)).
- Không đặt tên cố định cho bảng và queue, để hai môi trường cùng account không trùng tên. Nếu bắt buộc phải đặt tên, đưa tên môi trường vào.
- Canary với worker ít job thì 10 phút có thể **không có job nào** đi qua bản mới. Khi đó canary không chứng minh được gì; hãy gửi một job mẫu sau khi deploy.

### 4.7 Secret trong pipeline

- **Build** cần secret: khai báo ở `env/secrets-manager` hoặc `env/parameter-store` của buildspec, không ghi vào biến thường.
- **Ứng dụng** cần secret: đọc lúc chạy từ Secrets Manager hoặc SSM bằng role. Không đưa vào image.
- Không truyền secret bằng `--build-arg`: giá trị nằm lại trong lịch sử của image. Dùng `docker build --secret`.
- Thêm secret mới vào task definition thì phải tạo giá trị ở **mọi môi trường trước** khi merge, nếu không task không khởi động được.

### 4.8 Cổng kiểm tra riêng cho hệ thống LLM

Test thông thường không bắt được việc prompt mới trả lời kém hơn. Thêm một bước:

```mermaid
flowchart LR
  pr["PR đổi prompt,<br/>model hoặc schema"] --> unit["Unit test<br/>mỗi PR"]
  unit --> small["Eval 20–50 mẫu<br/>khi đổi prompt"]
  small --> gate{"Điểm ≥ bản<br/>đang chạy?"}
  gate -->|"Không"| fail["Chặn merge"]
  gate -->|"Có"| stg["Staging: eval đầy đủ"]
  stg --> canary["Canary trên production"]
```

- Bộ mẫu eval là dữ liệu tổng hợp hoặc đã ẩn danh. Không để tài liệu khách hàng trong repo.
- Đặt **trần chi phí** cho mỗi lần chạy, và chỉ chạy khi file liên quan thay đổi.
- Kết quả LLM dao động, nên so sánh với ngưỡng chênh lệch, không đòi điểm bằng tuyệt đối.
- Ghi model, phiên bản prompt và commit vào mỗi kết quả để truy ngược được.

### 4.9 Checklist trước khi merge thay đổi hạ tầng

- [ ] Change set không có `Replacement` trên bảng, bucket, queue
- [ ] Nơi giữ dữ liệu có cả `DeletionPolicy` và `UpdateReplacePolicy`
- [ ] Role của pipeline chỉ deploy được đúng môi trường
- [ ] Image dùng tag theo commit
- [ ] Rollback đã được **thử**, không chỉ được ghi trong tài liệu
- [ ] Secret mới đã có ở mọi môi trường

## 5. Dấu hiệu nhận biết trong đề

| Đề nhắc tới | Nghĩ ngay đến |
|---|---|
| Hạ tầng dưới dạng code, dựng lại nhiều lần | CloudFormation |
| Cùng template cho nhiều account và Region | StackSets |
| Xem trước tác động của thay đổi | Change set |
| Có người sửa tay tài nguyên của stack | Drift detection |
| Giữ database khi xóa stack | `DeletionPolicy` là `Retain` hoặc `Snapshot` |
| Tạo tài nguyên qua template mà không cho quyền trực tiếp | Service role và `iam:PassRole` |
| Developer chỉ muốn nộp code web, không quản lý hạ tầng | Elastic Beanstalk |
| Hạ tầng serverless viết ngắn gọn | SAM |
| Chuyển traffic dần, tự rollback theo alarm | CodeDeploy canary (ngoài phạm vi thi) |
| CI bên ngoài cần gọi AWS | IAM role với OIDC |

## 6. Câu hỏi luyện tập

### CloudFormation, trong phạm vi thi

**Câu 1.** Công ty cần triển khai cùng một cấu hình bảo mật vào 40 account ở 3 Region, quản lý tập trung. Ít vận hành nhất?

- A. Chạy script CLI trong từng account
- B. CloudFormation StackSets
- C. Nested stack trong một account
- D. Export giá trị giữa các stack

<details><summary>Đáp án</summary>

**B.** StackSets triển khai một template sang nhiều account và Region. Nested stack và export chỉ hoạt động trong phạm vi hẹp hơn.

</details>

**Câu 2.** Trước khi cập nhật stack production, đội muốn biết tài nguyên nào sẽ bị thay thế.

- A. Drift detection
- B. CloudTrail
- C. Termination protection
- D. Change set

<details><summary>Đáp án</summary>

**D.** Change set so sánh template mới với stack hiện tại. Drift detection so sánh stack với thực tế đang chạy.

</details>

**Câu 3.** Xóa stack test nhưng phải giữ lại bảng DynamoDB trong stack đó.

- A. Đặt `DeletionPolicy: Retain` cho bảng
- B. Bật drift detection
- C. Chuyển bảng sang `Outputs`
- D. Dùng `Conditions` để ẩn bảng

<details><summary>Đáp án</summary>

**A.** Bảng ở lại và tiếp tục tính tiền. D còn làm tài nguyên bị gỡ khỏi stack.

</details>

**Câu 4.** Developer cần tạo S3 bucket qua CloudFormation, nhưng không được có quyền S3 trực tiếp.

- A. Cấp `s3:*` cho developer trong lúc deploy, rồi thu hồi sau khi stack tạo xong
- B. Dùng access key của admin trong template
- C. Dùng service role có quyền S3, cấp cho developer `iam:PassRole` trên role đó
- D. Tắt IAM cho CloudFormation

<details><summary>Đáp án</summary>

**C.** CloudFormation dùng quyền của service role. Giới hạn `PassRole` vào đúng một role.

</details>

**Câu 5.** Một kỹ sư sửa security group bằng console. Security group này do CloudFormation quản lý. Phát hiện sự khác biệt bằng gì?

- A. Drift detection
- B. Change set với template cũ
- C. StackSets
- D. Cost Explorer

<details><summary>Đáp án</summary>

**A.** Drift detection chỉ ra thuộc tính nào khác với template. CloudTrail cho biết ai đã sửa.

</details>

**Câu 6.** Cập nhật stack bị lỗi giữa chừng, cấu hình mặc định. Điều gì xảy ra?

- A. Stack bị xóa
- B. Tài nguyên đã đổi được giữ nguyên trạng thái mới
- C. CloudFormation chờ người dùng sửa lỗi
- D. CloudFormation rollback về trạng thái trước

<details><summary>Đáp án</summary>

**D.** Rollback là mặc định. Có tùy chọn giữ lại phần đã thành công để gỡ lỗi.

</details>

**Câu 7.** Template dùng AMI khác nhau cho từng Region. Cách viết phù hợp, không cần người dùng nhập tay?

- A. `Outputs`
- B. `Mappings` tra theo `AWS::Region`
- C. Một template cho mỗi Region
- D. `DeletionPolicy`

<details><summary>Đáp án</summary>

**B.** Mappings là bảng tra tĩnh theo khóa. Có thể dùng tham số SSM công khai để luôn lấy AMI mới nhất.

</details>

**Câu 8.** Stack mạng tạo VPC. Các stack ứng dụng cùng account và Region cần ID của subnet, không ghi cứng.

- A. StackSets
- B. Custom resource gọi Lambda
- C. `Export` ở stack mạng, `Fn::ImportValue` ở stack ứng dụng
- D. Ghi ID vào user data của từng stack ứng dụng khi deploy

<details><summary>Đáp án</summary>

**C.** Export chỉ dùng được trong cùng account và Region.

</details>

**Câu 9.** Đội nhỏ muốn đưa một ứng dụng web Python lên AWS, có load balancer và auto scaling, mà không viết template.

- A. CloudFormation
- B. SAM
- C. Elastic Beanstalk
- D. EC2 cài tay

<details><summary>Đáp án</summary>

**C.** Bạn nộp code, Beanstalk dựng hạ tầng và vẫn cho xem các tài nguyên bên dưới.

</details>

**Câu 10.** Môi trường dev chỉ cần trong giờ làm việc. Cách giảm chi phí tự động, dựng lại đúng như cũ?

- A. Tự động xóa stack buổi tối và tạo lại buổi sáng từ template
- B. Mua Reserved Instance
- C. Chụp lại cấu hình trên console buổi tối, buổi sáng dựng lại bằng tay
- D. Chuyển sang Dedicated Host

<details><summary>Đáp án</summary>

**A.** Đúng chiến lược tiết kiệm trong slide. Dữ liệu cần giữ phải nằm ngoài stack hoặc có `Retain`.

</details>

### SAM, CodeBuild và CI/CD, phục vụ công việc

**Câu 11.** Dòng nào trong template cho biết đây là SAM?

- A. `AWSTemplateFormatVersion`
- B. `Resources`
- C. `Type: AWS::Lambda::Function`
- D. `Transform: AWS::Serverless-2016-10-31`

<details><summary>Đáp án</summary>

**D.** Transform báo CloudFormation mở rộng các tài nguyên `AWS::Serverless::*`.

</details>

**Câu 12.** Bảng DynamoDB có `DeletionPolicy: Retain`. Một PR đổi `TableName`. Sau deploy, bảng cũ và dữ liệu biến mất. Vì sao?

- A. `Retain` chỉ có tác dụng với S3
- B. Thiếu `UpdateReplacePolicy: Retain`; đổi tên làm bảng bị thay thế
- C. DynamoDB tự xóa bảng cũ sau khi chép xong dữ liệu sang bảng mới
- D. SAM bỏ qua `DeletionPolicy`

<details><summary>Đáp án</summary>

**B.** Hai thuộc tính bảo vệ hai tình huống khác nhau. Change set đã báo trước dòng `Replacement: True`.

</details>

**Câu 13.** CodeBuild báo không kết nối được Docker daemon khi chạy `docker build`. Kiểm tra gì trước?

- A. Security group của ECR
- B. Tag immutability
- C. Lifecycle policy
- D. Privileged mode của project

<details><summary>Đáp án</summary>

**D.** Build Docker image trên compute EC2 cần privileged mode.

</details>

**Câu 14.** Lệnh `docker build` lỗi nhưng log cho thấy lệnh deploy ở `post_build` vẫn chạy. Sửa thế nào?

- A. Đổi thứ tự các lệnh trong pha `build` để deploy chạy sau cùng
- B. Tăng timeout của build
- C. Kiểm tra `CODEBUILD_BUILD_SUCCEEDING` ở đầu `post_build`
- D. Bật S3 cache

<details><summary>Đáp án</summary>

**C.** `post_build` vẫn chạy khi `build` lỗi. Tách deploy thành một stage riêng của pipeline cũng là cách tốt.

</details>

**Câu 15.** CodeBuild cần chạy test với RDS trong private subnet, và tải thư viện từ Internet.

- A. Gắn project vào private subnet có route qua NAT Gateway
- B. Mở RDS ra Internet
- C. Gắn project vào public subnet, bật tự cấp public IP cho subnet
- D. Gán Elastic IP cho CodeBuild

<details><summary>Đáp án</summary>

**A.** Build trong VPC không có public IP, nên C không ra được Internet.

</details>

**Câu 16.** GitHub Actions cần deploy lên AWS. Cách nào an toàn nhất?

- A. IAM user có access key lưu trong GitHub Secrets, xoay mỗi năm
- B. OIDC provider và role, trust policy khóa theo repo và nhánh
- C. OIDC với `sub` là `repo:example-org/*`
- D. Commit file credential đã mã hóa

<details><summary>Đáp án</summary>

**B.** Credential tạm và giới hạn đúng nơi gọi. C cho mọi repo của tổ chức quyền deploy.

</details>

**Câu 17.** Task definition trỏ `my-app:latest`. Bản mới lỗi, đội deploy lại revision cũ nhưng lỗi vẫn còn. Vì sao?

- A. Revision cũ cũng trỏ `latest`, tức là image lỗi
- B. ECS không cho deploy lại một revision đã từng bị thay thế
- C. ECR đã xóa image
- D. ALB giữ cache

<details><summary>Đáp án</summary>

**A.** Dùng tag theo commit và bật tag immutability, để mỗi revision luôn trỏ đúng một image.

</details>

**Câu 18.** Lambda đang phục vụ người dùng. Muốn bản mới nhận 10% traffic trong 10 phút, tự quay lại nếu lỗi tăng.

- A. `sam sync`
- B. Tăng reserved concurrency
- C. `AutoPublishAlias` và `DeploymentPreference` canary kèm CloudWatch alarm
- D. Hai stack riêng, đổi DNS bằng tay và xem log để quay lại khi có lỗi

<details><summary>Đáp án</summary>

**C.** SAM tạo sẵn tài nguyên CodeDeploy. Nơi gọi phải gọi qua alias, không gọi `$LATEST`.

</details>

**Câu 19.** Pipeline gọi `aws ecs run-task` để chạy migration, lệnh thành công, rồi deploy. Service mới lỗi vì thiếu cột. Nguyên nhân?

- A. Migration phải chạy sau khi deploy xong service, để bảng được tạo theo đúng code mới
- B. `run-task` chỉ xác nhận đã nhận yêu cầu; pipeline chưa chờ task xong và chưa đọc exit code
- C. Fargate không chạy được migration
- D. Thiếu `CAPABILITY_IAM`

<details><summary>Đáp án</summary>

**B.** Chờ `tasks-stopped`, rồi kiểm tra exit code bằng 0 trước khi đi tiếp.

</details>

**Câu 20.** Đổi prompt trích xuất: unit test đều qua, nhưng khách hàng báo kết quả kém hơn. Bổ sung gì vào pipeline?

- A. Tăng RAM cho CodeBuild
- B. Thêm approval thủ công, không có dữ liệu kèm theo
- C. Bật tag immutability
- D. Bước eval trên bộ mẫu cố định, so điểm với phiên bản đang chạy

<details><summary>Đáp án</summary>

**D.** Unit test kiểm tra code, không kiểm tra chất lượng câu trả lời. B chỉ có ích khi người duyệt thấy điểm eval.

</details>

## 7. Đạt phần này khi bạn giải thích được

- [ ] Dịch vụ nào trong số này nằm trong phạm vi thi SAA-C03
- [ ] Change set, drift detection và StackSets khác nhau thế nào
- [ ] Vì sao cần cả `DeletionPolicy` và `UpdateReplacePolicy`
- [ ] Vai trò của service role và `iam:PassRole`
- [ ] SAM sinh ra những tài nguyên nào từ một `AWS::Serverless::Function`
- [ ] Bốn phase của CodeBuild, và điều gì xảy ra khi `build` lỗi
- [ ] Blue/green, canary và rolling: cái nào rollback nhanh, cái nào tốn thêm
- [ ] Trình tự deploy khi vừa đổi schema vừa đổi code
- [ ] Vì sao tag `latest` làm hỏng rollback

## Lab

- [`0-just-ec2.yaml`](labs/cloudformation/0-just-ec2.yaml): tạo stack với một EC2.
- [`1-ec2-with-sg-eip.yaml`](labs/cloudformation/1-ec2-with-sg-eip.yaml): cập nhật stack trên bằng file này qua **change set**. Trước khi chạy, tìm tài nguyên nào có `Replacement`.

Template lab ghi cứng `us-east-1` và một AMI cụ thể. Region khác thì phải đổi AMI. Mẫu thứ hai mở cổng 22 cho mọi IP, nên xóa stack ngay sau khi học. Xóa **stack**, không xóa tay từng tài nguyên.

## Nguồn

- Phạm vi thi: [dịch vụ trong phạm vi](https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-associate-03/saa-03-in-scope-services.html), [ngoài phạm vi](https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-associate-03/saa-03-out-of-scope-services.html)
- CloudFormation: [change set](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-changesets.html), [kiểu cập nhật](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-update-behaviors.html), [DeletionPolicy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-attribute-deletionpolicy.html), [UpdateReplacePolicy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-attribute-updatereplacepolicy.html), [service role](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-iam-servicerole.html), [StackSets](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/what-is-cfnstacksets.html), [drift](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-stack-drift.html)
- SAM: [tổng quan](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam.html), [tài nguyên được sinh ra](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-specification-generated-resources.html), [deploy dần](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/automating-updates-to-serverless-apps.html), [policy template](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-policy-templates.html)
- CodeBuild: [buildspec](https://docs.aws.amazon.com/codebuild/latest/userguide/build-spec-ref.html), [biến môi trường](https://docs.aws.amazon.com/codebuild/latest/userguide/build-env-ref-env-vars.html), [cache](https://docs.aws.amazon.com/codebuild/latest/userguide/build-caching.html), [VPC](https://docs.aws.amazon.com/codebuild/latest/userguide/vpc-support.html), [GitHub Actions runner](https://docs.aws.amazon.com/codebuild/latest/userguide/action-runner-overview.html)
- Deploy: [CodePipeline approval](https://docs.aws.amazon.com/codepipeline/latest/userguide/approvals.html), [cấu hình CodeDeploy](https://docs.aws.amazon.com/codedeploy/latest/userguide/deployment-configurations.html), [ECS blue/green](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-type-blue-green.html), [ECS circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
- [OIDC cho GitHub Actions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html), [ECR tag immutability](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html), [CodeCommit mở lại](https://aws.amazon.com/blogs/devops/aws-codecommit-returns-to-general-availability/)

Liên quan: [03 · IAM](../03-iam/report.md) · [07 · High Availability](../07-high-availability-and-scalability/report.md) · [16 · Integration and Messaging](../16-integration-and-messaging/report.md) · [17 · Containers](../17-containers-on-aws/README.md)
