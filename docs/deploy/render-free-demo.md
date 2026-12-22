# TicketDesk trên Render Free (demo)

Blueprint này dựng một web service Docker, PostgreSQL và Key Value miễn phí.
Đây là môi trường demo/học tập, không phải production:

- Free web service có thể ngủ sau 15 phút không có request và filesystem là
  ephemeral. File đính kèm và Excel export có thể mất sau restart, spin-down
  hoặc deploy.
- Free PostgreSQL có giới hạn 1 GB, hết hạn 30 ngày sau khi tạo và không có
  backup/snapshot do Render quản lý. Hãy tải backup ra nơi an toàn và nâng cấp
  hoặc chuyển database trước ngày hết hạn.
- Free Key Value chỉ lưu trong bộ nhớ; cache có thể mất khi restart. Blueprint
  không dùng nó làm worker queue.
- Worker và Beat không nằm trong blueprint free. Tác vụ Celery chạy đồng bộ
  trong tiến trình web; email được bỏ qua; lịch nhắc ticket quá hạn không chạy.
- Không sử dụng dữ liệu thật, thông tin cá nhân nhạy cảm hoặc file quan trọng.

Render xác nhận các giới hạn này trong tài liệu [Free instances](https://render.com/docs/free),
[Disks](https://render.com/docs/disks), [Key Value](https://render.com/docs/key-value)
và [Postgres](https://render.com/docs/postgresql).

## Tạo Blueprint

1. Push nhánh chứa `render.yaml` lên GitHub.
2. Trong Render Dashboard, vào **Blueprints → New Blueprint Instance**, kết nối
   repository và chọn nhánh Tuần 11.
3. Rà soát trước khi bấm **Apply**: phải thấy cả ba tài nguyên ở plan `free`,
   cùng region `Oregon`; không đổi sang plan tính phí nếu chưa được chấp thuận.
4. Chờ web service deploy, migration hoàn tất và health check `/healthz/` trả
   `200`.
5. Render tự cấp `DJANGO_SECRET_KEY`; hostname `onrender.com` được lấy từ
   `RENDER_EXTERNAL_HOSTNAME`. HTTPS redirect và secure cookie đã bật.

Blueprint không tạo worker trả phí. Tác vụ email dùng Dummy backend. `SENTRY_DSN`
để trống mặc định; nếu có Sentry project, thêm DSN trong Environment của web
service để bật báo cáo lỗi. Không đưa DSN vào Git.

## Tạo tài khoản quản lý

Free web services không hỗ trợ Shell/one-off jobs. Để tạo manager, lấy
**External Database URL** từ Render, kết nối từ máy local rồi chạy lệnh
`createsuperuser`. Nhập URL bằng prompt ẩn, không ghi trực tiếp secret vào shell
history:

Blueprint để PostgreSQL `ipAllowList: []` nhằm khóa kết nối ngoài mặc định.
Trong Dashboard, tạm thêm IP public hiện tại của máy vào database allow list
trước khi chạy lệnh; gỡ IP sau khi xong.

```bash
read -rsp "Render external DATABASE_URL: " DATABASE_URL
echo
export DATABASE_URL
export DJANGO_SETTINGS_MODULE=config.settings.prod
export DJANGO_SECRET_KEY=temporary-management-command-key
export ALLOWED_HOSTS=ticketdesk-demo.onrender.com
export REDIS_URL=redis://localhost:6379/0
export REDIS_CACHE_URL=redis://localhost:6379/0
uv run python manage.py createsuperuser
unset DATABASE_URL DJANGO_SETTINGS_MODULE DJANGO_SECRET_KEY ALLOWED_HOSTS
unset REDIS_URL REDIS_CACHE_URL
```

Thay `ticketdesk-demo.onrender.com` bằng `RENDER_EXTERNAL_HOSTNAME` thực tế nếu
Render đã thêm hậu tố. Không lưu External Database URL sau khi hoàn tất.

## Backup và khôi phục

Render Free Postgres không có backup do Render quản lý. Cài PostgreSQL client
(`pg_dump`, `pg_restore`) local, rồi dùng **External Database URL**:

```bash
read -rsp "Render external DATABASE_URL: " DATABASE_URL
echo
export DATABASE_URL
./scripts/backup_postgres.sh
unset DATABASE_URL
```

Script tạo custom-format dump với quyền file hạn chế và kiểm tra archive index.
Lưu bản dump ở nơi khác với Render; thư mục `backups/` được Git ignore.

Khôi phục là thao tác ghi đè, chỉ thử trên database tạm đã xác nhận:

```bash
read -rsp "Target DATABASE_URL (disposable database): " RESTORE_DATABASE_URL
echo
export RESTORE_DATABASE_URL
./scripts/restore_postgres.sh backups/ticketdesk-YYYYMMDDTHHMMSSZ.dump ticketdesk_restore_test
unset RESTORE_DATABASE_URL
```

Tên database ở tham số cuối phải đúng với database trong URL. Sau khi restore,
kiểm tra dữ liệu bằng truy vấn/ứng dụng và ghi lại thời gian hoàn tất; không
diễn tập ghi đè trực tiếp database demo đang dùng.

## Theo dõi, deploy và rollback

- Mở Render Dashboard → web service → **Logs** để xem log JSON của nghiệp vụ và
  log Gunicorn. `/healthz/` chạy `SELECT 1` để kiểm tra kết nối database.
- Mỗi commit mới trên nhánh đã kết nối sẽ tự deploy. Migrations chạy trong start
  script vì Render Free không có pre-deploy command. Chỉ đưa migration tương
  thích ngược vào nhánh deploy; không xóa/đổi cột đang được code cũ sử dụng
  trong cùng một lần deploy.
- Nếu bản deploy mới lỗi, dùng **Rollback** trong Render Dashboard để quay về
  deploy trước. Rollback code không khôi phục schema hoặc file upload; backup
  database phải được xử lý riêng.
- Free web service có thể ngủ; request đầu sau khi ngủ sẽ chậm. Đây không phải
  cam kết uptime.

Để vận hành production, chuyển sang PostgreSQL có backup/retention, persistent
object storage cho media, Key Value có persistence, worker/Beat riêng, email
provider thật, Sentry/uptime alerts và quy trình restore đã diễn tập. Việc nâng
cấp cần xem giá và xác nhận trong Render Dashboard trước khi áp dụng.
