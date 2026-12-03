# CNPM-PSE.G202 – Quản lý cho thuê căn hộ dịch vụ

Ứng dụng web phục vụ bài tập lớn Công nghệ phần mềm, đề tài “Quản lý cho thuê căn hộ dịch vụ của cá nhân/tổ chức”.

**Công nghệ thực tế trong repo:** Python 3.10+, Flask 3.0 (Jinja2, render phía máy chủ), SQLite 3 với migration có đánh số
phiên bản, fpdf2 (PDF hợp đồng, font DejaVu Sans đóng gói để hiển thị đủ dấu tiếng Việt), segno (mã QR SVG), openpyxl
(đọc bộ dữ liệu Excel khi seed), pytest. Bộ React/Vite, Node.js/Express, PostgreSQL, Puppeteer từng được đề xuất trong báo
cáo nhưng **không** có trong mã nguồn; bản này tiếp tục trên Flask/SQLite sẵn có.

## Ba nhóm người dùng

- **Khách chưa thuê** (không cần tài khoản): Xem phòng → Đặt lịch → Điền hồ sơ → Xem PDF → Ký.
  - Xem phòng đang mở: lọc theo tòa, loại phòng, khoảng giá; mỗi phòng hiện tòa, mã, tầng, diện tích, loại, giá thuê,
    số tháng cọc và tiền cọc; địa chỉ kèm nút **Mở Google Maps**.
  - Đặt lịch xem (họ tên, điện thoại, email, thời gian) và nhận mã tra cứu.
  - Sau khi quản lý ghi “Đã xem – đồng ý thuê”, mở hồ sơ qua link riêng, đọc điều khoản, tích đồng ý.
  - Xem, tải, in PDF hợp đồng.
- **Khách đang thuê** (tài khoản cấp khi quản lý xác nhận đã ký): xem hợp đồng (PDF), căn hộ, thông báo hóa đơn, chi tiết
  hóa đơn, nút **Thanh toán** mở mã QR, theo dõi trạng thái thanh toán; gửi yêu cầu sửa chữa.
- **Quản lý tòa** (mỗi người một tòa, kiểm tra phạm vi ở backend cho cả đọc và ghi):
  - Lịch xem & hồ sơ: xác nhận/đổi lịch (tạo thông báo có link Maps) và ghi kết quả xem.
  - Hợp đồng: xác nhận đã ký, ghi nhận thu cọc riêng.
  - Lập hóa đơn tháng (nháp → phát hành), hóa đơn theo kỳ/trạng thái, đối soát thanh toán.
  - Thông báo đã tạo; phòng, khách, sửa chữa, dashboard.

## Cài đặt

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Cơ sở dữ liệu: migrate và seed demo

Bộ dữ liệu nguồn: [data/Bo_du_lieu_quan_ly_can_ho.xlsx](data/Bo_du_lieu_quan_ly_can_ho.xlsx). Nội dung:

- 3 tòa: A 8 tầng × 5 phòng, B 24 × 20, C 12 × 6, tổng **592 phòng**.
- 9 loại phòng, 3 quản lý, 8 khách, 8 lịch xem, 4 hồ sơ, 4 hợp đồng.

Mã liên kết được giữ nguyên: mã phòng, KHnn, LXnn, HSnn, HDnn, QLnn.

| Lệnh | Tác dụng |
|---|---|
| `flask --app app init-db` | **Xóa** và tạo lại CSDL: lược đồ, migration 1–3, bộ dữ liệu Excel, 3 hóa đơn demo, 1 yêu cầu sửa chữa |
| `flask --app app seed-demo` | Nạp/cập nhật bộ dữ liệu vào CSDL đang có. Chạy lại **không sinh trùng** (tìm theo mã) |
| `flask --app app migrate` | Nâng CSDL cũ lên phiên bản mới nhất (**3**), giữ dữ liệu |
| `flask --app app init-db --bo-cu` | Bộ dữ liệu mẫu cũ (CH-101…, kt01…), dùng cho bộ kiểm thử hồi quy |

Trên Windows thay `.venv/bin/flask` bằng `.venv\Scripts\flask`. Lệnh `init-db` in số phòng theo tòa
(`A=40, B=480, C=72 – tổng 592`).

## Khởi động

```bash
.venv/bin/flask --app app init-db
.venv/bin/flask --app app run --host 0.0.0.0 --port 5050
```

- Trên máy tính, mở http://localhost:5050.
- Trên điện thoại cùng mạng, mở http://<IP máy>:5050. Trên macOS, cổng 5000 thường bị AirPlay chiếm.

## Cấu hình môi trường

Đặt bằng biến môi trường, hoặc trong `instance/config.py`. Thư mục `instance/` không được commit.

| Biến | Ý nghĩa |
|---|---|
| `SECRET_KEY` | Khóa phiên. Không đặt thì mỗi lần khởi động sinh khóa ngẫu nhiên |
| `CANHO_DATABASE` | Đường dẫn CSDL khác (mặc định `instance/canho.sqlite3`) |
| `SESSION_COOKIE_SECURE=1` | Khi chạy sau HTTPS |
| `CANHO_BANK_BIN`, `CANHO_BANK_ACCOUNT`, `CANHO_BANK_ACCOUNT_NAME`, `CANHO_BANK_NAME` | Tài khoản nhận chuyển khoản cho mã VietQR. Thiếu một trong ba biến đầu thì chạy **chế độ QR demo** |

Trong `instance/config.py` dùng các khóa `BANK_BIN`, `BANK_ACCOUNT`, `BANK_ACCOUNT_NAME`, `BANK_NAME`, không có tiền tố
`CANHO_`.

## Tài khoản demo

Mật khẩu chung `Matkhau@123`, chỉ dùng trên máy phát triển. Mật khẩu được lưu dạng băm.

| Tài khoản | Vai trò | Phạm vi / dữ liệu |
|---|---|---|
| ql01 | Quản lý tòa A (QL01) | 34 Trần Phú, Hà Đông, Hà Nội |
| ql02 | Quản lý tòa B (QL02) | 54 Nguyễn Chí Thanh, Đống Đa, Hà Nội |
| ql03 | Quản lý tòa C (QL03) | 18 Phạm Hùng, Nam Từ Liêm, Hà Nội |
| kh01 | Khách đang thuê KH01 | Phòng A-0101, HD01. Hóa đơn 12/2026 **đã thanh toán** |
| kh04 | Khách đang thuê KH04 | Phòng C-0105, HD04. Hóa đơn 12/2026 **quá hạn** |
| kh07 | Khách đang thuê KH07 | Phòng B-0117, HD07. Hóa đơn 12/2026 **chưa thanh toán** |

- Khách KH02 có hợp đồng HD02 (phòng B-0109) đang **Chờ ký**. Khi quản lý ql02 xác nhận đã ký, hệ thống cấp tài khoản
  `kh02` và hiện mật khẩu tạm một lần.
- Địa chỉ gán cho tòa, giá thuê, tên khách, mã giấy tờ `ID-DEMO-…`, email `example.com` và số điện thoại che số đều là
  dữ liệu giả lập.
- Ba hóa đơn kỳ 12/2026 không có trong file Excel. Chúng được tạo thêm làm demo cho ba tình huống thanh toán.

## Nơi lưu PDF và cách giữ đúng nội dung

- Khi khách tích “Tôi đồng ý với các điều khoản của hợp đồng” và gửi, backend làm các việc sau:
  - Kiểm tra lại dữ liệu.
  - Lưu phiên bản điều khoản (`v1.0`) và thời điểm đồng ý.
  - Lập hợp đồng **Chờ ký**, lưu giá thuê, số tháng cọc và tiền cọc tại thời điểm đó.
  - Tạo PDF tại `instance/hop_dong_pdf/HopDong_<mã HĐ>_<mã phòng>.pdf` và lưu mã SHA-256 trong bảng `hop_dong`.
- Nội dung PDF lấy từ các cột đã khóa của hợp đồng (trigger `trg_hop_dong_khoa_dieu_khoan`). Ngày tạo PDF cố định bằng thời
  điểm đồng ý. Vì vậy tải lại, hoặc tạo lại khi tệp bị mất, vẫn ra đúng bản đã lập (cùng SHA-256).
- Bốn hợp đồng trong bộ dữ liệu được tạo PDF ở lần tải đầu tiên, khớp mã SHA-256 đã lưu khi seed.
- Ai tải được PDF:
  - Khách chưa có tài khoản: qua link hồ sơ riêng.
  - Khách đang thuê: ở mục Hợp đồng.
  - Quản lý: chỉ hợp đồng thuộc tòa của mình.

## Thông báo

Chưa cấu hình máy chủ email, nên mỗi thông báo được **lưu trong ứng dụng** với trạng thái “Đã lưu trong ứng dụng (chưa gửi
email)”. Hệ thống chỉ ghi “Đã gửi email” khi có kết quả gửi thật.

| Thông báo | Nội dung | Ai xem, ở đâu |
|---|---|---|
| Xác nhận lịch xem | Mã phòng, thời gian, địa chỉ và link `https://www.google.com/maps/search/?api=1&query=<địa chỉ URL-encode>` bấm được | Khách: trang Tra cứu. Quản lý: menu **Thông báo đã tạo** |
| Mời điền hồ sơ | Link hồ sơ riêng, gắn với hồ sơ quản lý đã cho phép | Khách: trang Tra cứu |
| Hóa đơn phát hành, đã nhận thanh toán | — | Khách đang thuê: trang chủ cổng khách |

## Chế độ thanh toán

Hóa đơn hằng tháng gồm hai khoản:

- Tiền phòng, lấy theo hợp đồng còn hiệu lực.
- Tiền điện = (chỉ số cuối kỳ − chỉ số đầu kỳ) × đơn giá điện.

Quản lý **xem trước** bảng tính, **lưu nháp** (khách chưa thấy), rồi **phát hành** (hóa đơn bị khóa, khách nhận thông báo).
Hệ thống từ chối các trường hợp sau:

- Chỉ số cuối kỳ nhỏ hơn đầu kỳ.
- Số âm.
- Hóa đơn trùng hợp đồng trong cùng kỳ.

Nút **Thanh toán** mở hộp thoại QR. Hộp thoại có số tiền còn phải trả và nội dung chuyển khoản duy nhất theo hóa đơn
(ví dụ `PSE 202612 B0117`), kèm nút sao chép.

- **QR thật (VietQR)**: khi đã cấu hình tài khoản nhận, QR theo chuẩn EMVCo/Napas có sẵn số tiền và nội dung. Máy demo đã
  đặt tài khoản nhận trong `instance/config.py`.
- **QR demo**: khi chưa cấu hình, QR chỉ chứa dòng chữ “QR DEMO – KHÔNG CHUYỂN KHOẢN” và có nhãn **QR demo**. Quản lý có
  thêm nút **Ghi nhận thanh toán mẫu (QR demo)** để trình bày trọn luồng.
- Mở QR **không** đổi trạng thái hóa đơn. Hóa đơn chỉ thành “Đã thanh toán” khi quản lý đúng tòa **đối soát** sao kê và
  nhập mã giao dịch.
- Hệ thống lưu thời điểm, mã giao dịch và nguồn xác nhận. Mỗi mã giao dịch chỉ ghi nhận một lần: gửi lại không cộng thêm
  tiền, dùng cho hóa đơn khác thì bị từ chối.
- **Chưa có**: webhook tự động từ ngân hàng hoặc cổng thanh toán. Cần hợp đồng dịch vụ với nhà cung cấp (ví dụ API sao kê
  hoặc cổng thanh toán) và khóa bí mật đặt trong biến môi trường.

## Kịch bản demo nhanh (khoảng 10 phút)

1. Không đăng nhập, mở trang chủ (588 phòng trống).
   - Lọc **Tòa A**: 39 phòng phù hợp, xem tiền cọc.
   - Mở **A-0102**, bấm **Mở Google Maps**.
   - Đặt lịch, có email. Ghi lại mã tra cứu.
2. Đăng nhập `ql01`, vào **Lịch xem & hồ sơ**, mở lịch vừa đặt.
   - Bấm **Xác nhận lịch**.
   - Vào **Thông báo đã tạo**: tin nhắn có mã phòng, giờ, địa chỉ, link Maps.
   - Ghi kết quả **Đã xem – đồng ý thuê**. Hệ thống sinh link hồ sơ.
3. Đăng xuất. Mở trang **Tra cứu** bằng mã, bấm **Điền hồ sơ thuê**.
   - Các ô phòng, địa chỉ, diện tích, giá, cọc được tự điền.
   - Nhập thông tin người thuê, đọc điều khoản, tích **Tôi đồng ý…**, gửi.
   - Xem, tải, in PDF tiếng Việt. Hợp đồng ở trạng thái Chờ ký.
4. Đăng nhập `ql01`, mở hợp đồng, bấm **Xác nhận đã ký**.
   - Hợp đồng thành Đã ký, khách thành Đang thuê, phòng thành Đã cho thuê.
   - Màn hình hiện tài khoản và mật khẩu tạm của khách.
   - Ghi nhận thu cọc riêng.
5. Vào **Lập hóa đơn tháng**, chọn kỳ và khách.
   - Chỉ số đầu kỳ được gợi ý sẵn.
   - Bấm **Tính và xem trước**, **Lưu nháp**, rồi **Phát hành & gửi khách**.
6. Đăng nhập tài khoản khách, mở **Hóa đơn** và bấm **Thanh toán**.
   - Hộp thoại hiện QR đúng số tiền, có nút sao chép nội dung.
   - Hóa đơn vẫn “Chưa thanh toán”.
7. Đăng nhập quản lý, mở hóa đơn, **Đối soát giao dịch** (hoặc **Ghi nhận thanh toán mẫu** ở chế độ demo).
   - Hóa đơn thành Đã thanh toán, khách thấy mã giao dịch và không còn nút Thanh toán.
8. Kiểm tra cách ly dữ liệu: `ql01` mở link hợp đồng hoặc hóa đơn của tòa B, C nhận **403**.

Kịch bản demo phân hệ sửa chữa: [docs/SUA_CHUA_checklist_demo.md](docs/SUA_CHUA_checklist_demo.md).

## Kiểm thử

```bash
.venv/bin/pytest -v --cov=app --cov-report=term-missing
```

- Kết quả lần chạy gần nhất: **173/173 ca đạt**, độ bao phủ 87%
  ([reports/ket-qua-kiem-thu-v4.txt](reports/ket-qua-kiem-thu-v4.txt)).
- Kế hoạch kiểm thử và RTM: [docs/KE_HOACH_KIEM_THU_RTM.md](docs/KE_HOACH_KIEM_THU_RTM.md).

| Tệp | Nội dung |
|---|---|
| `tests/test_pse.py` | Bộ dữ liệu 592 phòng, seed chạy lại, lọc/phân trang, đặt lịch, link Maps, hồ sơ, điều khoản, PDF tiếng Việt, xác nhận ký, cọc, hóa đơn nháp/phát hành, QR demo và VietQR, đối soát chống ghi trùng, cách ly tòa (TC-PSE-01 … 16) |
| `tests/test_cho_thue.py` | Luồng thuê căn cũ đầu–cuối và ngoại lệ (TC-CT-01 … 18) |
| `tests/test_tich_hop.py` | CRUD căn hộ/khách, kết thúc hợp đồng, toàn vẹn CSDL, ảnh an toàn, trái quyền, CSRF (TC-TH-01 … 16) |
| `tests/test_migrate.py` | Migration giữ dữ liệu, chạy lại an toàn, nâng cấp v1 → v3 |
| `tests/test_dien_nuoc_hoa_don.py`, `test_tinh_phi.py`, `test_qd09.py` | Điện nước, tính phí, chống ghi trùng thanh toán |
| `tests/test_bao_mat_bo_sung.py`, `test_tai_khoan.py`, `test_phan_quyen.py`, `test_thanh_toan.py`, `test_sua_chua.py` | Bảo mật, 53 ca của bản ZIP gốc |

Các tệp kiểm thử cũ chạy trên bộ dữ liệu mẫu cũ để giữ nguyên kịch bản đã duyệt. `test_pse.py` chạy trên bộ dữ liệu
Excel.

## Cấu trúc

```
app/
  __init__.py            tạo ứng dụng, cấu hình, bộ lọc, lệnh init-db / seed-demo / migrate
  schema.sql, migrate.py lược đồ gốc và migration 1–3 (m003: loại phòng, hồ sơ thuê, thông báo, cọc, PDF, hóa đơn nháp, mã giao dịch)
  seed_pse.py            nạp bộ dữ liệu Excel (chạy lại không trùng) + hóa đơn demo
  db.py                  kết nối SQLite, dữ liệu mẫu cũ
  fonts/                 DejaVu Sans cho PDF tiếng Việt (giấy phép trong LICENSE-DejaVu.txt)
  services/
    cho_thue.py          tìm phòng, đặt lịch, xác nhận lịch, xác nhận ký, gia hạn, kết thúc
    ho_so_thue.py        kết quả xem phòng, hồ sơ qua mã truy cập, đồng ý điều khoản → hợp đồng Chờ ký, thu cọc
    hop_dong_pdf.py      điều khoản có phiên bản, tạo/đọc PDF hợp đồng
    thong_bao.py         thông báo trong ứng dụng, link Google Maps
    hoa_don_thang.py     hóa đơn tiền phòng + điện: xem trước, nháp, phát hành
    thanh_toan_qr.py     QR demo / VietQR, đối soát giao dịch chống ghi trùng
    finance.py, phan_quyen.py, repair.py, …
  routes/                cong_khai, auth, quan_ly, khach, finance, repair
  templates/, static/    giao diện tiếng Việt, responsive
data/                    bộ dữ liệu nguồn .xlsx
tests/, docs/, reports/, scripts/
```
