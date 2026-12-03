# Kế hoạch kiểm thử, ma trận truy vết và kết quả – CNPM-PSE.G202

## 1. Phạm vi và môi trường

- **Đối tượng**: ứng dụng `canho-app` trên nhánh `tich-hop/hoan-thien`: Flask 3.0.3, SQLite 3.40, Python 3.10.
- **Mức kiểm thử**:
  - Đơn vị: service, lõi tính phí.
  - Tích hợp: service với CSDL, gồm trigger và migration.
  - Hệ thống: qua Flask test client, có CSRF thật và phiên đăng nhập.
- **Dữ liệu**: mỗi ca kiểm thử dùng một CSDL tạm, tạo bằng `init_db`. Không ca nào chạm vào `instance/canho.sqlite3`.
  - Các tệp kiểm thử cũ dùng bộ dữ liệu mẫu cũ (`bo_du_lieu="cu"`).
  - `test_pse.py` dùng bộ dữ liệu `data/Bo_du_lieu_quan_ly_can_ho.xlsx` (592 phòng).
- **Tiêu chí đạt**:
  - 100% ca cốt lõi đạt, không có lỗi nghiêm trọng còn mở.
  - Độ bao phủ dòng lệnh của `app/` ≥ 80%.
- **Chạy**:
  ```bash
  .venv/bin/pytest -v --cov=app --cov-report=term-missing
  ```
  Trên Windows: `.venv\Scripts\pytest -v --cov=app`.

## 2. Bộ kiểm thử

| Tệp | Số hàm / số ca | Nhóm | Nguồn |
|---|---|---|---|
| `test_tai_khoan.py` | 6 / 6 | TC-TK – đăng nhập, đăng xuất, khóa tài khoản, băm mật khẩu | Bản ZIP gốc |
| `test_phan_quyen.py` | 9 / 9 | PQ-01..09 – ma trận quyền | Bản ZIP gốc |
| `test_thanh_toan.py` | 13 / 13 | DC-01..12, TC-TT – thanh toán nhiều lần, công nợ, báo cáo | Bản ZIP gốc |
| `test_sua_chua.py` | 16 / 16 | TC-SC-01..16 – vòng đời yêu cầu sửa chữa | Bản ZIP gốc (cập nhật TC-SC-16 cho kiểm tra chữ ký ảnh) |
| `test_bao_mat_bo_sung.py` | 7 / 7 | CSRF, chuyển hướng an toàn, cookie, cache, khóa tài khoản đang đăng nhập | Thanh |
| `test_tinh_phi.py` | 5 / 5 | Lõi tính phí QD-01..05, làm tròn | Minh |
| `test_dien_nuoc_hoa_don.py` | 14 / 14 | Ghi chỉ số, cấu hình phí, lập hóa đơn, khóa nguồn | Minh (chuyển sang CSDL tích hợp) |
| `test_qd09.py` | 5 / 5 | Chống ghi nhận thanh toán trùng | Minh |
| `test_cho_thue.py` | 18 / 31 | TC-CT-01..18 – luồng thuê căn đầu–cuối và ngoại lệ | Bản thuê căn |
| `test_migrate.py` | 4 / 4 | TC-MG-01..04 – migration giữ dữ liệu, nâng v1 → v3 | Bản thuê căn + tích hợp |
| `test_tich_hop.py` | 16 / 46 | TC-TH-01..16 – CRUD, kết thúc hợp đồng, toàn vẹn CSDL, ảnh an toàn, trái quyền, CSRF | Tích hợp |
| `test_pse.py` | 16 / 16 | TC-PSE-01..16 – bộ dữ liệu 592 phòng, đặt lịch + Maps, hồ sơ, điều khoản, PDF, xác nhận ký, cọc, hóa đơn tháng, QR, đối soát, cách ly tòa | CNPM-PSE.G202 |
| **Tổng** | **129 / 173** | | |

53 ca của bản ZIP gốc (TC-TK, PQ, DC/TC-TT, TC-SC) đã chạy lại trên bản tích hợp và đều đạt.

## 3. Ma trận truy vết (RTM) – yêu cầu → ca kiểm thử

| Mã yêu cầu | Nội dung | Ca kiểm thử |
|---|---|---|
| FR-TK-01/02 | Đăng nhập, đăng xuất, khóa tài khoản | TC-TK-01..05, `test_khoa_tai_khoan_dang_dang_nhap` |
| NFR-BM | Băm mật khẩu, CSRF, phiên, chuyển hướng an toàn, no-store | TC-TK-06, `test_csrf_*`, `test_chuyen_huong_khong_an_toan`, `test_cache_va_cookie`, TC-TH-14 |
| PQ (ma trận quyền) | Khách chỉ dữ liệu của mình; quản lý theo tòa | PQ-01..09, DC-11, TC-TH-12, TC-TH-13, TC-TH-11 |
| UC-CH | Xem, thêm, sửa, xóa căn hộ; đổi trạng thái Trống ↔ Bảo trì | TC-TH-01..03, TC-CT-17/18 |
| UC-KT | Hồ sơ khách thuê, cấp tài khoản khi ký | TC-TH-04, TC-CT-01, TC-CT-0x (cấp tài khoản) |
| UC-HD | Hẹn xem → chốt → Bên B → ký → gia hạn → kết thúc; không trùng hợp đồng hiệu lực | TC-CT-01..15, TC-CT-16, TC-TH-05, TC-TH-06 |
| FR-DN-01/02 | Ghi chỉ số; số mới ≥ số cũ; nối tiếp kỳ; không trùng kỳ | `test_chi_so_*`, `test_noi_tiep_*`, `test_ky_dau_*`, TC-CT-16 |
| FR-HDA-01 | Lập hóa đơn tách dòng, theo ngày thuê, một hóa đơn/căn/kỳ, nguồn bất biến | `test_lap_hoa_don_*`, `test_block_khi_2_hop_dong_*`, TC-TH-09, TC-CT-01 |
| QD-01..07 | Quy tắc tính phí, làm tròn | `test_tinh_phi.py`, `test_chua_duoc_lap_truoc_ngay_dau_thang_sau` |
| FR-TT-01..03, QT-08 | Thanh toán nhiều lần, không vượt công nợ, báo chuyển khoản | DC-01..10, TC-CT (báo/xác nhận chuyển khoản) |
| QD-09 | Không ghi nhận trùng khi gửi lại biểu mẫu | `test_qd09.py`, TC-TH-08 |
| Toàn vẹn tài chính | Hóa đơn đã thu không sửa/xóa; số tiền nguyên; ngày có thật | TC-TH-07, `test_hoa_don_da_phat_hanh_khoa_nguon`, TC-TH-06 |
| FR-BC-01 | Báo cáo/dashboard khớp dữ liệu | DC-12, TC-CT-01 (bước 10) |
| FR-SC-01..16 | Gửi, tiếp nhận, xử lý, xác nhận, hủy/từ chối, lịch sử, chi phí – bên chịu | TC-SC-01..16 |
| FR-SC (ảnh) | Ảnh JPG/PNG ≤ 5 MB, ≤ 5 tệp, đúng chữ ký tệp, xem theo quyền | TC-SC-03, TC-TH-10, TC-TH-11 |
| QT-SC-02 | Khách hết hợp đồng không gửi yêu cầu mới | PQ-06, TC-TH-05 |
| Dữ liệu | Migration giữ dữ liệu, chạy lại an toàn | TC-MG-01..04 |
| PSE-DL | 3 tòa, 592 phòng (A 8×5, B 24×20, C 12×6), giá/cọc theo loại; seed chạy lại không trùng; giữ mã liên kết | TC-PSE-01..03 |
| PSE-PHONG | Danh sách phòng: lọc tòa, loại, khoảng giá; phân trang; hiện tiền cọc | TC-PSE-04 |
| PSE-LICH | Đặt lịch có email; xác nhận lịch tạo thông báo có link Google Maps đúng định dạng, lưu trong ứng dụng (không ghi “đã gửi email”) | TC-PSE-05 |
| PSE-KQ | Kết quả xem: đồng ý thuê / không thuê / hủy; chỉ “đồng ý thuê” mới mở hồ sơ | TC-PSE-06 |
| PSE-HS | Hồ sơ qua mã truy cập riêng; tích đồng ý điều khoản; lưu phiên bản + thời điểm; PDF tiếng Việt “Chờ ký”; tải lại ra cùng nội dung | TC-PSE-07, TC-PSE-08, TC-PSE-16 |
| PSE-KY | Quản lý xác nhận đã ký (lưu người, thời điểm) → HĐ Đã ký, khách Đang thuê, phòng Đã cho thuê; cấp tài khoản không trùng; không trùng hợp đồng | TC-PSE-09, TC-PSE-10 |
| PSE-COC | Trạng thái tiền cọc theo dõi riêng | TC-PSE-09 |
| PSE-HDT | Hóa đơn = tiền phòng + (cuối − đầu) × đơn giá; gợi ý chỉ số; từ chối số âm/giảm/trùng kỳ; nháp → phát hành → thông báo | TC-PSE-11, TC-PSE-12 |
| PSE-QR | QR đúng số tiền, nội dung duy nhất; QR demo khi chưa cấu hình; VietQR từ cấu hình; chỉ đối soát mới thành Đã thanh toán; không ghi trùng mã giao dịch | TC-PSE-13, TC-PSE-14 |
| PSE-PQ | QL01/02/03 chỉ đọc/ghi tòa A/B/C | TC-PSE-15 |

## 4. Kết quả lần chạy ngày 03/12/2026

- **173/173 ca đạt**, 0 lỗi (lần chạy trước: 157/157).
- Độ bao phủ dòng lệnh của `app/`: 87%.
- Log đầy đủ: `reports/ket-qua-kiem-thu-v4.txt`.

Phần có độ bao phủ thấp nhất là `routes/quan_ly.py` (78%), `services/cho_thue.py` (78%) và `services/hoa_don_thang.py` (79%). Các dòng chưa chạy chủ yếu là nhánh báo lỗi nhập liệu của biểu mẫu.

### Lỗi phát hiện và đã sửa trong quá trình tích hợp

| Mã | Mô tả | Xử lý |
|---|---|---|
| TH-01 | Ứng dụng đang chạy mã cũ nhưng nạp template mới → lỗi 500 (`csrf_token` undefined) trên trang hóa đơn | Khởi động lại ứng dụng sau khi gộp; không phải lỗi mã |
| TH-02 | Kiểm thử của nhánh tài chính lỗi mã hóa tiếng Việt → `match=` không bao giờ khớp | Sửa mã hóa tệp |
| TH-03 | Ảnh được ghi ra đĩa trước khi tạo yêu cầu; yêu cầu lỗi để lại tệp mồ côi | Xóa tệp khi tạo yêu cầu thất bại (TC-TH-10) |
| TH-04 | Chỉ kiểm tra phần mở rộng tệp ảnh, tệp giả mạo đuôi `.png` vẫn lọt | Kiểm tra chữ ký tệp (TC-TH-10) |
| TH-05 | Ảnh đính kèm không xem được | Thêm route xem ảnh có kiểm tra quyền (TC-TH-11) |

## 5. Ngoài phạm vi lần chạy này

- Kiểm thử thủ công trên Windows, Safari iOS và Chrome Android.
- Kiểm thử hiệu năng.
- Kiểm thử đồng thời bằng nhiều tiến trình thật. Hiện chỉ dựa vào `BEGIN IMMEDIATE` và ràng buộc của CSDL.
- Gửi email thật (chưa cấu hình SMTP) và webhook ngân hàng/cổng thanh toán (chưa có nhà cung cấp). Chuyển khoản thật bằng mã VietQR chỉ kiểm tra cấu trúc payload, không chuyển tiền.
