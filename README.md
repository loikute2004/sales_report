# TicketDesk

TicketDesk là ứng dụng web tiếp nhận và xử lý yêu cầu hỗ trợ nội bộ, được
thực hiện theo giáo trình Full-stack Python/Django Rainscales 2026.

README này tổng hợp cách chạy TicketDesk và các kết quả đã triển khai theo
từng tuần của giáo trình.

## Frontend căn bản — Tuần 9

TicketDesk tiếp tục dùng Django templates và CSS hiện có, không chuyển sang SPA.
HTMX 2.0.3 được nạp từ CDN để tìm kiếm/lọc ticket theo tiêu đề, mô tả, trạng
thái và ưu tiên mà không tải lại trang. Manager có thể cập nhật trạng thái ticket
ngay trong danh sách; phần bảng được render lại từ server. Phân trang AJAX vẫn
cập nhật URL trình duyệt, còn các form và liên kết tiếp tục hoạt động khi
JavaScript/HTMX không tải được.

Trang danh sách, chi tiết, tạo ticket, dashboard, đăng nhập và trạng thái xuất
báo cáo dùng layout chung từ `base.html`. Danh sách ticket chuyển từ bảng rộng
sang thẻ thông tin xếp dọc trên màn hình nhỏ; form tìm kiếm, dashboard, trang
chi tiết và tạo ticket cũng có bố cục responsive.

Mọi POST HTMX gửi CSRF token qua header; cập nhật trạng thái chỉ dành cho
manager và kiểm tra status theo choices của model trước khi gọi service nghiệp
vụ. HTMX chỉ thay fragment của kết quả, không thay cả trang.

## Docker và CI/CD — Tuần 10

TicketDesk được đóng gói bằng Dockerfile nhiều stage: môi trường build dùng `uv`
để cài dependency theo lockfile và thu thập static files; image runtime chạy
Gunicorn dưới user không phải root. WhiteNoise phục vụ static assets đã nén từ
image. PostgreSQL, Redis, web, Celery worker, Beat và Mailpit được điều phối bằng
Docker Compose; migration hoàn tất trước khi web khởi động, còn worker và Beat
chờ web healthy. PostgreSQL, Redis, media và lịch Beat dùng named volume.

### Chạy toàn hệ thống bằng Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Mở TicketDesk tại <http://127.0.0.1:8000/> và Mailpit tại
<http://127.0.0.1:8025/>. Tạo tài khoản quản lý trong terminal khác:

```bash
docker compose exec web python manage.py createsuperuser
```

`.env.example` chỉ cung cấp giá trị mẫu để chạy trên máy cá nhân. Trước khi
đưa ứng dụng ra mạng hoặc dùng production, cần thay `DJANGO_SECRET_KEY` và
`DB_PASSWORD`, đặt `ALLOWED_HOSTS`, đồng thời cấu hình SMTP thật bằng
`COMPOSE_EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` và `DEFAULT_FROM_EMAIL`.
Không commit `.env` hoặc secret thật. `docker compose down` giữ dữ liệu trong
volume; chỉ dùng `docker compose down -v` khi chủ động muốn xóa dữ liệu local.
Nếu các cổng mặc định đang được ứng dụng khác sử dụng, chỉnh `APP_HOST_PORT`,
`POSTGRES_HOST_PORT`, `REDIS_HOST_PORT` và các cổng Mailpit trong `.env`.

### CI và GitHub Container Registry

GitHub Actions chạy lint, format, mypy, test và kiểm tra migration trên mỗi PR;
PostgreSQL 16 là database thật của bộ test CI qua `config.settings.ci`. PR còn
build thử Docker image nhưng không publish. Khi push vào `main` hoặc `develop`,
workflow build và đẩy image lên GHCR với tag theo tên nhánh và commit SHA dài,
không phụ thuộc tag `latest`. Quyền publish dùng `GITHUB_TOKEN` của workflow;
visibility của package GHCR cần được đặt phù hợp trong GitHub Packages.

Kiểm tra tương đương tại local:

```bash
uv sync --locked --all-groups
uv run ruff check apps config src tests manage.py
uv run ruff format --check apps config manage.py
uv run mypy apps/tickets/api apps/tickets/services.py apps/tickets/models.py apps/accounts/models.py
uv run pytest
uv run python manage.py makemigrations --check --dry-run
docker compose build
```

## Deploy và vận hành — Tuần 11

`render.yaml` khai báo demo miễn phí trên Render gồm web Docker, PostgreSQL và
Key Value. Web có endpoint `/healthz/` kiểm tra kết nối database, tự migrate
trước khi chạy Gunicorn và bật HTTPS redirect/secure cookies. Nếu cấu hình
`SENTRY_DSN` trong Render Dashboard, ứng dụng gửi exception tới Sentry.

Đây chỉ là môi trường demo: Free PostgreSQL hết hạn sau 30 ngày và không có
backup do Render quản lý; filesystem upload/export và Redis Key Value không bền
vững; web có thể spin down. Không có worker/Beat trên free plan nên tác vụ
Celery chạy đồng bộ, email bị bỏ qua và lịch nhắc không chạy. Không dùng dữ
liệu thật. Hướng dẫn tạo Blueprint, tài khoản quản lý, backup/restore và
rollback nằm tại [`docs/deploy/render-free-demo.md`](docs/deploy/render-free-demo.md).

## Tác vụ nền và tích hợp — Tuần 8

TicketDesk sử dụng Celery với Redis để gửi email sau khi ticket đổi trạng thái,
nhắc ticket quá hạn hằng ngày và xuất báo cáo Excel ở worker nền. Dashboard
thống kê được cache trong Redis 5 phút; thay đổi ticket sẽ xóa cache sau khi
transaction commit. Log từ `apps.tickets` được ghi theo JSON để dễ thu thập và
truy vấn.

### Khởi động Redis và Mailpit

Các dịch vụ phát triển được khai báo trong Docker Compose. Redis dùng database
0 làm broker và database 1 cho cache; Mailpit nhận SMTP local và hiển thị thư
tại giao diện web:

```bash
cp .env.example .env
uv sync
docker compose up -d --wait db redis mailpit
uv run python manage.py migrate
uv run python manage.py runserver
```

Trong WSL chưa tích hợp Docker CLI, có thể thay `docker compose` bằng
`docker.exe compose`. Mở Mailpit tại <http://127.0.0.1:8025/>.

### Chạy worker và lịch nhắc

Mở các terminal riêng trong thư mục dự án:

```bash
uv run celery -A config worker -l info
uv run celery -A config beat -l info
```

Worker xử lý email thông báo và báo cáo nền. Celery Beat lên lịch nhắc ticket
đang mở đã quá hạn xử lý (3 ngày) lúc 08:00 theo múi giờ `Asia/Ho_Chi_Minh`.
Thư thông báo được gửi sau khi transaction cập nhật ticket commit thành công.

### Xuất báo cáo Excel và cache

Đăng nhập bằng tài khoản `manager`, mở `/reports/` rồi chọn **Xuất Excel**.
Trang trạng thái cập nhật tự động và chỉ người tạo yêu cầu mới tải được tệp
`.xlsx`. Báo cáo đọc dữ liệu theo batch; các nội dung ô có thể bị Excel hiểu
nhầm là công thức được escape trước khi ghi file.

Dashboard được cache tối đa 300 giây. Tạo, cập nhật, xóa ticket hoặc chạy lệnh
seed sẽ lên lịch xóa cache sau commit. Môi trường test thay Redis bằng cache
in-memory, chạy Celery eager và dùng email backend in-memory.

### Kiểm tra Tuần 8

```bash
uv run pytest
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run ruff check .
uv run ruff format --check apps/accounts apps/tickets config manage.py
```

### Kiểm tra tương tác frontend

```bash
uv run pytest apps/tickets/tests/test_views.py
```

Test xác nhận full page và HTMX partial, tìm kiếm, cập nhật trạng thái manager,
validation input, phân quyền và cấu hình CSRF header.

## Báo cáo Tuần 5 — ORM nâng cao và PostgreSQL

### Mục tiêu

- Chuyển môi trường phát triển của TicketDesk từ SQLite sang PostgreSQL.
- Dùng Django ORM để lọc, nhóm, tổng hợp và sắp xếp dữ liệu.
- Tạo trang thống kê ticket theo trạng thái và nhân viên xử lý.
- Tạo dữ liệu thử nghiệm lớn và dùng công cụ profiling để tìm điểm nghẽn.
- Tối ưu truy vấn quan hệ, thêm index và bảo vệ cập nhật nghiệp vụ bằng
  transaction.

### Nội dung đã thực hiện

- PostgreSQL 16 là database mặc định cho dev và production; cấu hình kết nối
  bằng `DATABASE_URL`, nạp biến local từ `.env`.
- SQLite in-memory chỉ dùng cho bộ test nhanh.
- Thêm Docker Compose tối giản cho PostgreSQL cùng health check và volume bền
  vững.
- Trang `/reports/` chỉ dành cho quản lý; số liệu được tính trực tiếp ở
  database bằng `Count`, `Q`, `annotate` và `order_by(F(...))`.
- Danh sách ticket hỗ trợ lọc kết hợp theo trạng thái, mức ưu tiên và từ khóa
  trong tiêu đề/mô tả.
- Thêm lệnh `seed_tickets` tạo dữ liệu theo batch 1.000 bản ghi; mặc định tạo
  10.000 ticket.
- Thêm index cho các đường truy vấn lọc trạng thái/ngày tạo và nhân viên/trạng
  thái.
- Tối ưu danh sách và trang admin bằng `select_related` để lấy Category,
  người tạo và người xử lý cùng truy vấn ticket.
- Dùng `transaction.atomic` và `select_for_update` khi cập nhật/phân công;
  ticket đã đóng không thể bị phân công, tài khoản nhận việc phải là agent
  đang hoạt động.
- Tách form của agent và manager để nhân viên không tự chuyển ticket cho người
  khác.
- Thêm Django Debug Toolbar chỉ trong dev và các test kiểm tra giới hạn truy
  vấn.

### Đối chiếu đầu ra giáo trình

| Đầu ra Tuần 5 | Kết quả |
|---|---|
| TicketDesk chạy trên PostgreSQL | Đã chạy và kiểm thử trên PostgreSQL 16.16 trong Docker |
| Thống kê theo trạng thái và người xử lý | Hoàn thành |
| Seed khoảng 10.000 ticket | Hoàn thành bằng management command |
| Tìm và xử lý truy vấn N+1 | Danh sách/admin dùng `select_related`; test giới hạn truy vấn; đo trực tiếp 20 ticket: 48 truy vấn trước tối ưu và 1 sau |
| Index và đo kế hoạch truy vấn | Đã thêm index; `EXPLAIN ANALYZE` xác nhận dùng `ticket_status_created_idx` |
| Cập nhật nghiệp vụ an toàn | `atomic`, khóa dòng và test trường hợp ticket đã đóng |

### Kết quả đo và giới hạn môi trường

Đo trên PostgreSQL 16.16 với 10.002 ticket đã nạp, sử dụng Django development
settings và Django Test Client. Sau một request khởi động, mỗi trang được gọi
100 lần:

| Trang | Median | p95 | Tổng SQL tối đa | Query bảng ticket |
|---|---:|---:|---:|---:|
| Danh sách `/` | 45,55 ms | 72,56 ms | 4 | 2 |
| Dashboard `/reports/` | 30,93 ms | 50,91 ms | 5 | 3 |

Đây là số đo local bằng Test Client, không đại diện cho thời gian phản hồi qua
mạng hoặc môi trường production. `EXPLAIN (ANALYZE, BUFFERS)` cho truy vấn
ticket mới nhất theo trạng thái sử dụng `ticket_status_created_idx`, với
execution time 0,042 ms và 4 shared-buffer hits trong lần đo này. Kết quả phụ
thuộc vào môi trường và cache.

Đối chiếu riêng 20 dòng ticket có truy cập Category/người tạo/người xử lý:
truy vấn tuần tự không `select_related` phát sinh 48 SQL queries; queryset tối
ưu phát sinh 1. Dashboard tổng hợp workload của toàn bộ agent trong một truy
vấn aggregate, không tăng số query theo số agent.

## Công nghệ và cấu trúc

- Python 3.12, Django 5.2, PostgreSQL 16, psycopg 3, `uv`.
- `apps/accounts/`: custom User và vai trò.
- `apps/tickets/`: model, form, ORM service, views, tests và seed command.
- `config/settings/`: cấu hình theo môi trường; `test.py` dùng SQLite in-memory.
- `docker-compose.yml`: database PostgreSQL cho môi trường phát triển.
- `static/`, `templates/`: giao diện TicketDesk.
- `docs/`: tài liệu yêu cầu, thiết kế và API đã xây dựng ở các tuần trước.
- `src/sales_report/`: bài CLI đọc CSV từ Tuần 1.

## Chạy local với PostgreSQL

### 1. Cấu hình môi trường

```bash
cp .env.example .env
uv sync
```

`.env` dành cho local và không được commit. Các giá trị mẫu trong `.env.example`
chỉ dùng trên máy phát triển, không dùng khi triển khai production.

### 2. Bật PostgreSQL

Đảm bảo Docker Desktop đã chạy. Trong WSL, bật WSL Integration cho distro đang
dùng để gọi `docker`; nếu Docker Desktop có sẵn CLI Windows nhưng chưa bật
integration, có thể gọi `docker.exe` trực tiếp:

```bash
docker compose up -d --wait db
# WSL chưa tích hợp Docker CLI:
docker.exe compose up -d --wait db
```

Database dùng port `5432` và volume `ticketdesk_pgdata`, nên dữ liệu vẫn còn
khi container được khởi động lại.

### 3. Tạo schema và tài khoản quản trị

```bash
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Truy cập TicketDesk tại <http://127.0.0.1:8000/> và admin tại
<http://127.0.0.1:8000/admin/>. Trong admin, đặt vai trò `manager` cho tài
khoản quản trị; tạo ít nhất một tài khoản `customer` và một `agent` đang hoạt
động trước khi tạo dữ liệu seed.

### 4. Tạo 10.000 ticket mẫu

```bash
uv run python manage.py seed_tickets
```

Hoặc chọn số lượng và seed ngẫu nhiên:

```bash
uv run python manage.py seed_tickets --count 10000 --seed 42
```

Mỗi lần chạy lệnh sẽ thêm số ticket mới được chỉ định; lệnh không xóa dữ liệu
hiện có. Tạo tài khoản `customer` và `agent` trước, nếu thiếu lệnh sẽ báo lỗi
rõ ràng.

## Chuyển dữ liệu local cũ từ SQLite (nếu cần)

Lệnh dưới đây xuất database SQLite cũ sang fixture local rồi nạp vào
PostgreSQL. Fixture có thể chứa dữ liệu người dùng, không commit file này.

```bash
DATABASE_URL=sqlite:////duong-dan-tuyet-doi/sales_report/db.sqlite3 \
  uv run python manage.py dumpdata \
  --natural-foreign --natural-primary \
  --exclude contenttypes --exclude auth.permission --indent 2 \
  > data/ticketdesk-sqlite-export.json

docker compose up -d --wait db
uv run python manage.py migrate
uv run python manage.py loaddata data/ticketdesk-sqlite-export.json
```

Thay `/duong-dan-tuyet-doi/sales_report` bằng đường dẫn repo trên máy của bạn.
Hãy kiểm tra dữ liệu đã chuyển trước khi xóa hoặc dọn database SQLite cũ.

## Trang thống kê và profiling

- Đăng nhập bằng tài khoản `manager`, mở <http://127.0.0.1:8000/reports/>.
- Khi chạy settings dev, Django Debug Toolbar có tại
  <http://127.0.0.1:8000/__debug__/>.
- Xem kế hoạch truy vấn PostgreSQL bằng `psql`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title, status, created_at
FROM tickets_ticket
WHERE status = 'new'
ORDER BY created_at DESC
LIMIT 20;
```

Mở client bằng `docker compose exec db psql -U ticketdesk -d ticketdesk` (hoặc
`docker.exe compose ...` trong WSL chưa tích hợp), sau đó chạy câu SQL trên.
So sánh thời gian và kế hoạch trước/sau thay đổi trên cùng database có dữ liệu
seed; tránh kết luận hiệu năng chỉ từ số index hoặc số dòng.

## Kiểm tra

Test suite dùng SQLite in-memory, không cần bật Docker:

```bash
DJANGO_SETTINGS_MODULE=config.settings.test uv run python manage.py test
uv run pytest
uv run ruff check .
uv run ruff format --check apps/accounts apps/tickets config manage.py
DJANGO_SETTINGS_MODULE=config.settings.test \
  uv run python manage.py makemigrations --check --dry-run
```

Kiểm tra settings dev mà không cần truy vấn database:

```bash
uv run python manage.py check
```

Chạy toàn bộ Django test suite trên PostgreSQL đang bật:

```bash
uv run python manage.py test --settings=config.settings.dev
```

## Sales Report CLI — Tuần 1

Đọc `data/sales.csv` và in báo cáo doanh số:

```bash
uv run sales-report
```

## REST API — Tuần 6

TicketDesk cung cấp API REST dùng Django REST Framework, JWT, lọc/tìm kiếm/
phân trang, phân quyền theo vai trò, OpenAPI và Swagger UI. Chi tiết endpoint,
payload và quyền truy cập xem tại [`docs/api/ticketdesk-api.md`](docs/api/ticketdesk-api.md).

Sau khi chạy server và migrate:

```bash
uv run python manage.py migrate
uv run python manage.py runserver
```

- Swagger UI: <http://127.0.0.1:8000/api/docs/>
- OpenAPI JSON: <http://127.0.0.1:8000/api/schema/>
- Đăng nhập lấy JWT: `POST /api/auth/login/`; gửi access token qua header
  `Authorization: Bearer <access_token>`.
- Refresh: `POST /api/auth/refresh/`; logout thu hồi refresh token tại
  `POST /api/auth/logout/`.
- Access token hết hạn sau 5 phút; refresh token sau 1 ngày. API đăng nhập bị
  giới hạn tốc độ; dữ liệu nghiệp vụ luôn yêu cầu xác thực.

### Dùng Bruno

Mở collection tại [`docs/bruno/TicketDesk`](docs/bruno/TicketDesk), chọn môi
trường `Local`, điền username/password của tài khoản dev và chạy `Login`.
Collection lưu access/refresh token từ phản hồi đăng nhập. Cần tạo trước các
tài khoản manager, agent và customer, cùng ít nhất một danh mục; biến
`ticketId`, `categoryId`, `agentId` trong môi trường có thể chỉnh theo dữ liệu
local. Không lưu mật khẩu hay token thật vào collection.

### Kiểm thử API và migration

```bash
DJANGO_SETTINGS_MODULE=config.settings.test \
  uv run python manage.py test apps.tickets.tests.test_api
DJANGO_SETTINGS_MODULE=config.settings.test \
  uv run python manage.py makemigrations --check --dry-run
uv run python manage.py spectacular --validate --file /tmp/ticketdesk-openapi.yaml
```

## Testing và chất lượng code — Tuần 7

Test suite dùng pytest-django, factory_boy và Faker để chạy các test CLI, model,
service và API cùng một lệnh. Database test được cấu hình riêng bằng SQLite
in-memory; không cần Docker để chạy nhanh bộ test.

```bash
uv run pytest
uv run pytest --cov-report=html
uv run mypy apps/tickets/api apps/tickets/services.py \
  apps/tickets/models.py apps/accounts/models.py
uv run ruff check .
uv run ruff format --check apps/accounts apps/tickets config manage.py
pre-commit run --all-files
```

Mặc định pytest thu coverage theo nhánh cho API, model và service TicketDesk,
hiển thị dòng chưa được kiểm thử và yêu cầu tối thiểu 70%. Các factory dùng
`UserFactory`, `AgentFactory`, `ManagerFactory`, `CategoryFactory` và
`TicketFactory` tại `apps/tickets/tests/factories.py`; test API bao phủ
authentication, quyền/queryset, CRUD, validation, action, comments và
attachments.
