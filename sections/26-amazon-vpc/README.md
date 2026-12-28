# 26 · Amazon VPC

[Mục lục](../../README.md) · [Slide 705–782](slides.pdf)

## Buổi đầu với VPC

Mở [sơ đồ trang 2](slides.pdf#page=2) và tìm EC2 trong private subnet. Các số trang dưới đây tính theo PDF của chương.

1. [Trang 3–12](slides.pdf#page=3) · CIDR và subnet. Tự chia `10.0.0.0/16` thành hai subnet /24 không trùng nhau.
2. [Trang 13–24](slides.pdf#page=13) · Internet Gateway, route table và NAT. Vẽ đường đi của một yêu cầu HTTPS từ EC2 ra Internet.
3. [Trang 25–32](slides.pdf#page=25) · Security group và network ACL. Đánh dấu nơi lọc lưu lượng và kiểm tra chiều phản hồi.
4. [Trang 36–40](slides.pdf#page=36) · VPC endpoints. Vẽ lại đường đi khi đích là S3 cùng Region.

## Tự kiểm tra

EC2 trong [bài IAM](../03-iam/README.md) có quyền đọc file. Subnet chỉ có route local, không có NAT. Làm thế nào để EC2 đọc S3 cùng Region mà không cần Internet Gateway?

<details>
<summary>Đối chiếu sau khi tự trả lời</summary>

Tạo **S3 Gateway Endpoint** và liên kết với route table của subnet chứa EC2. AWS thêm route cho prefix list của S3 trỏ đến endpoint. Kiểm tra cả security group, network ACL và endpoint policy.

Nếu xóa quyền đọc duy nhất của role, đường mạng vẫn tồn tại nhưng yêu cầu đọc sẽ bị từ chối. Nếu gỡ route đến endpoint và không còn đường khác, quyền IAM vẫn còn nhưng ứng dụng không kết nối được.

Xem [AWS về định tuyến qua gateway endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html).

</details>

[Ghi câu sai](../../review.md)
