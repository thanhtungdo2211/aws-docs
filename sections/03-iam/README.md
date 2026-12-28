# 03 · IAM

[Mục lục](../../README.md) · [Report chi tiết](report.md) · [Slide 24–40](slides.pdf)

## IAM Best Practices

Đọc [trang 14–16 của chương](slides.pdf#page=14) (tr. 37–39 bản gốc). Trang 16 là checklist. Nếu chưa quen policy, xem lại [trang 3–5](slides.pdf#page=3).

- **Người dùng** — Ưu tiên đăng nhập liên kết qua IAM Identity Center và dùng thông tin xác thực tạm thời. Bật MFA, bảo vệ tài khoản root và chỉ dùng root khi tác vụ yêu cầu.
- **Ứng dụng** — Gắn IAM role cho EC2 qua instance profile để SDK lấy thông tin xác thực tạm thời. Tránh lưu access key dài hạn trong mã nguồn.
- **Quyền tối thiểu** — Xác định hành động và tài nguyên cụ thể. Định kỳ rà soát và gỡ quyền không dùng.

Khi đọc ví dụ về IAM user và access key trong slide, đối chiếu với [khuyến nghị hiện hành của AWS](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

## Tự kiểm tra

Ứng dụng trên EC2 đã biết tên từng file cần đọc trong `s3://example-bucket/reports/`. Ứng dụng không cần liệt kê, ghi hoặc xóa file. Bạn sẽ cấp quyền gì và bằng cách nào?

<details>
<summary>Đối chiếu sau khi tự trả lời</summary>

Gắn role cho EC2. Trong policy của role, cho phép `s3:GetObject` trên `arn:aws:s3:::example-bucket/reports/*`. Giả sử bucket cùng tài khoản, dùng SSE-S3 và không có deny áp dụng. Không cần `s3:ListBucket` vì ứng dụng biết sẵn object key.

</details>

Tiếp tục với [đường mạng từ EC2 đến S3](../26-amazon-vpc/README.md) · [Ghi câu sai](../../review.md)
