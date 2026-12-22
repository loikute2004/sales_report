# TicketDesk REST API

Base URL: `/api`. Mọi API nghiệp vụ yêu cầu JWT trong header:

```http
Authorization: Bearer <access_token>
```

Tài liệu OpenAPI và Swagger UI có tại `/api/schema/` và `/api/docs/`.

## Xác thực

| Method | Endpoint | Mô tả | Kết quả |
|---|---|---|---|
| POST | `/auth/login/` | Đăng nhập bằng username/password | Trả `access`, `refresh` |
| POST | `/auth/refresh/` | Đổi refresh token lấy access token mới | Trả token mới |
| POST | `/auth/logout/` | Thu hồi refresh token của tài khoản hiện tại | `204` |

Logout nhận body `{"refresh": "<refresh_token>"}`. Token không hợp lệ hoặc
không thuộc tài khoản đang đăng nhập sẽ bị từ chối. Access token hết hạn sau
5 phút; refresh token sau 1 ngày và được blacklist khi logout/rotate.

## Phân quyền ticket

| Vai trò | Phạm vi đọc | Ghi |
|---|---|---|
| `customer` | Ticket do chính mình tạo | Tạo ticket; sửa/xóa ticket còn ở trạng thái `new` |
| `agent` | Ticket được giao cho mình | Cập nhật nội dung ticket được giao |
| `manager` | Tất cả ticket | Cập nhật/xóa, phân công và đóng ticket |

ID không thuộc phạm vi của người dùng trả về `404`, tránh làm lộ sự tồn tại của
ticket. `created_by`, `assignee` và `status` không được customer tự gán.

## Tickets

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/tickets/` | Danh sách ticket theo phạm vi quyền |
| POST | `/tickets/` | Customer tạo ticket |
| GET | `/tickets/{id}/` | Chi tiết ticket |
| PATCH / PUT | `/tickets/{id}/` | Customer sửa ticket mới; agent/manager sửa ticket trong phạm vi |
| DELETE | `/tickets/{id}/` | Xóa ticket mới của customer hoặc ticket trong phạm vi quản lý |
| POST | `/tickets/{id}/assign/` | Manager gán agent đang hoạt động |
| POST | `/tickets/{id}/close/` | Manager đóng ticket |

Ví dụ tạo ticket:

```json
{
  "title": "Không đăng nhập được",
  "description": "Ứng dụng báo lỗi sau khi nhập mật khẩu.",
  "category": 1,
  "priority": 2
}
```

Ví dụ phân công:

```json
{"assignee": 3}
```

Phân công ticket đã đóng và đóng ticket đã đóng trả `409`:

```json
{
  "detail": "Ticket đã đóng.",
  "code": "ticket_closed"
}
```

Danh sách hỗ trợ phân trang, lọc, tìm kiếm và sắp xếp:

```text
GET /tickets/?page=2&page_size=20
GET /tickets/?status=new&priority=3&category=1
GET /tickets/?search=đăng%20nhập
GET /tickets/?ordering=-created_at
```

`page_size` mặc định là 20, tối đa 100. `status` nhận `new`, `in_progress`,
`resolved`, `closed`; `priority` nhận `1`, `2`, `3`. Tìm kiếm trên `title` và
`description`; sắp xếp theo `created_at`, `updated_at`, `priority` hoặc
`status`.

## Danh mục và bình luận

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/categories/` | Danh sách danh mục có phân trang |
| GET | `/categories/{id}/` | Chi tiết danh mục |
| GET | `/tickets/{id}/comments/` | Danh sách bình luận trong ticket được phép xem |
| POST | `/tickets/{id}/comments/` | Thêm bình luận; tác giả lấy từ token |

Body tạo bình luận:

```json
{"content": "Tôi đã bổ sung thông tin cần thiết."}
```

## Tệp đính kèm

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/tickets/{id}/attachments/` | Danh sách file của ticket được phép xem |
| POST | `/tickets/{id}/attachments/` | Upload multipart với field `file` |
| GET | `/tickets/{id}/attachments/{file_id}/download/` | Tải file sau khi kiểm tra quyền |

Chấp nhận PDF, PNG, JPG/JPEG, TXT; dung lượng tối đa 5 MiB. Nội dung chữ ký
file ảnh/PDF và mã hóa UTF-8 của TXT được kiểm tra. File được tải qua endpoint
có xác thực, không công khai trực tiếp thư mục media.

## Mã lỗi

| HTTP | Ý nghĩa |
|---|---|
| `400` | Payload sai, thiếu trường hoặc file không hợp lệ |
| `401` | Thiếu/sai/hết hạn access token |
| `403` | Đã đăng nhập nhưng vai trò không được phép thao tác |
| `404` | Tài nguyên không tồn tại hoặc ngoài phạm vi người dùng |
| `409` | Xung đột trạng thái nghiệp vụ |
| `429` | Vượt giới hạn request |
