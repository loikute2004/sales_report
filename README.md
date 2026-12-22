# TicketDesk

TicketDesk là ứng dụng web tiếp nhận và xử lý yêu cầu hỗ trợ nội bộ. Dự án
được thực hiện theo giáo trình Full-stack Python/Django Rainscales 2026.
README này ghi lại kết quả bài tập Tuần 4 — Django core: từ model tới view.

## Báo cáo Tuần 4

### Mục tiêu

- Dựng project Django và tổ chức code theo app nghiệp vụ.
- Tạo custom User, model nghiệp vụ và trang quản trị.
- Hoàn thiện luồng đăng nhập, CRUD ticket và phân quyền theo vai trò.
- Chạy được capstone tại máy local với dữ liệu mẫu.

### Nội dung đã thực hiện

- Khởi tạo `config/` với settings riêng cho `dev`, `test`, `prod`; cấu hình
  `AUTH_USER_MODEL = "accounts.User"` ngay từ đầu.
- Tạo app `accounts` với vai trò `customer`, `agent`, `manager`.
- Tạo các model `Category`, `Ticket`, `Comment`; dùng trạng thái và ưu tiên
  có lựa chọn rõ ràng, cùng quan hệ người tạo, người xử lý, danh mục và bình
  luận.
- Đăng ký tài khoản, danh mục, ticket và bình luận trong Django admin.
- Xây dựng trang đăng nhập/đăng xuất và các trang danh sách, chi tiết, tạo,
  cập nhật, xóa ticket.
- Áp dụng giới hạn dữ liệu theo vai trò ở server:
  - Khách hàng chỉ xem ticket của mình; chỉ tạo ticket và sửa/xóa ticket còn
    ở trạng thái “Mới”.
  - Nhân viên hỗ trợ chỉ xem ticket được giao cho mình và có thể cập nhật.
  - Quản lý xem được mọi ticket, cập nhật trạng thái và phân công nhân viên.
- Danh sách ticket có lọc trạng thái và phân trang tối đa 20 bản ghi.
- Thêm giao diện tiếng Việt, responsive và migration ban đầu cho hai app.

### Đối chiếu đầu ra giáo trình

| Đầu ra Tuần 4 | Kết quả |
|---|---|
| Khung dự án và custom User | Hoàn thành |
| Model, migration và Django admin | Hoàn thành |
| CRUD Ticket trên web | Hoàn thành |
| Đăng nhập/đăng xuất và quyền theo vai trò | Hoàn thành |
| Capstone chạy local | Hoàn thành |

### Kiểm thử đã thực hiện

- 14 Django tests: đăng nhập bắt buộc, giới hạn ticket theo quyền, tạo/cập
  nhật/xóa, mã hóa mật khẩu và phân trang.
- 8 pytest cho chức năng Sales Report từ Tuần 1.
- Django system check, kiểm tra migration và Ruff lint.

## Công nghệ và cấu trúc

- Python 3.12, Django 5.2, `uv`.
- SQLite dùng cho môi trường phát triển và test. PostgreSQL thuộc nội dung
  Tuần 5.
- `apps/accounts/`: user và vai trò.
- `apps/tickets/`: model, form, admin, view và URL của ticket.
- `config/settings/`: cấu hình theo môi trường.
- `templates/`, `static/`: giao diện và stylesheet.
- `docs/`: tài liệu yêu cầu, thiết kế và đặc tả đã làm ở các tuần trước.
- `src/sales_report/`: bài CLI đọc CSV từ Tuần 1, được giữ lại trong repo.

## Chạy trên máy local

### 1. Cài dependencies và tạo database

```bash
uv sync
uv run python manage.py migrate
```

### 2. Tạo tài khoản quản trị

```bash
uv run python manage.py createsuperuser
```

### 3. Khởi chạy web

```bash
uv run python manage.py runserver
```

- TicketDesk: <http://127.0.0.1:8000/>
- Django admin: <http://127.0.0.1:8000/admin/>

Trong Django admin, tạo danh mục và tài khoản thử nghiệm với các vai trò
`customer`, `agent`, `manager`. Gán vai trò trong phần quản lý người dùng;
người dùng mới mặc định là `customer`. Mật khẩu được Django hash trước khi
lưu. Sau khi tạo tài khoản và danh mục, đăng nhập bằng từng vai trò để kiểm
tra quyền truy cập.

## Lệnh kiểm tra

```bash
DJANGO_SETTINGS_MODULE=config.settings.test uv run python manage.py test
uv run pytest
uv run ruff check .
uv run ruff format --check apps/accounts apps/tickets config manage.py
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
```

## Sales Report CLI — Tuần 1

Đọc `data/sales.csv` và in báo cáo doanh số:

```bash
uv run sales-report
```

## Phạm vi tiếp theo

Tuần 5 sẽ chuyển database sang PostgreSQL, bổ sung truy vấn ORM/thống kê và
thực hành tối ưu truy vấn. DRF, Celery, Docker và deploy chưa nằm trong phạm
vi hoàn thành của Tuần 4.
