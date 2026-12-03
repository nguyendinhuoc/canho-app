# Phân hệ Sửa chữa – checklist đối chiếu, kịch bản demo, nội dung Chương 5

Phụ trách: Nguyễn Tuyết Mai (R&I – Sửa chữa). Tài liệu này phục vụ bốn đầu việc trong bảng phân công:

- Thiết kế: checklist nghiệp vụ và xác nhận phạm vi.
- Xây dựng: hoàn thiện luồng sửa chữa.
- Kiểm thử: sửa lỗi và tự kiểm tra.
- Nghiệm thu: kịch bản demo và nội dung Chương 5.

## 1. Checklist đối chiếu routes/services với SRS

Kết quả ghi theo mã nguồn ở nhánh `tich-hop/hoan-thien`.

| # | Yêu cầu | Vị trí trong mã | Kết quả |
|---|---|---|---|
| 1 | Khách thuê gửi yêu cầu cho căn đang thuê (tiêu đề ≤ 100, mô tả 10–1000 ký tự, ưu tiên) | `services/repair.py::tao_yeu_cau` | Đạt (TC-SC-01, 02) |
| 2 | Người quản lý ghi nhận thay khách, bắt buộc nguồn tiếp nhận | `tao_yeu_cau` nhánh quản lý | Đạt (TC-SC-05, 06) |
| 3 | Cảnh báo trùng yêu cầu đang mở | `tao_yeu_cau` (EX-SC-02) | Đạt (TC-SC-04) |
| 4 | Bảng chuyển trạng thái, đúng vai trò | `CHUYEN`, `chuyen_trang_thai` | Đạt (TC-SC-07, 08, 10) |
| 5 | Từ chối/hủy bắt buộc lý do | `chuyen_trang_thai` | Đạt (TC-SC-09) |
| 6 | Hoàn tất xử lý bắt buộc kết quả; chi phí > 0 thì bắt buộc bên chịu (Chủ nhà/Khách thuê) | `chuyen_trang_thai` | Đạt (TC-SC-11) |
| 7 | Khách xác nhận hoàn thành hoặc phản hồi chưa đạt (quay về Đang xử lý) | `CHUYEN` | Đạt (TC-SC-12, 13) |
| 8 | Lịch sử xử lý: mọi lần chuyển trạng thái, người thực hiện, thời điểm | `lich_su_xu_ly`, `sc_lich_su.html` | Đạt (TC-SC-15) |
| 9 | Cập nhật đồng thời không ghi đè (phiên bản) | `phien_ban` | Đạt (TC-SC-14) |
| 10 | Phạm vi dữ liệu: khách chỉ yêu cầu của mình; quản lý theo tòa (kể cả nhiều tòa) | `lay_yeu_cau`, `danh_sach`, `sql_toa` | Đạt (TC-SC-15, TC-TH-13) |
| 11 | Khách hết hợp đồng: xem lịch sử, không gửi yêu cầu mới | `kiem_tra_can_ho(..., can_hop_dong_hieu_luc=True)`, route `tao_moi` (Thanh) | Đạt (PQ-06, TC-TH-05) |
| 12 | Ảnh: JPG/PNG, ≤ 5 tệp, ≤ 5 MB/tệp | `kiem_tra_anh` | Đạt (TC-SC-03) |
| 13 | Ảnh: kiểm tra nội dung thật, không tin đuôi tệp | `kiem_tra_noi_dung_anh` (mới) | Đạt (TC-TH-10) |
| 14 | Ảnh: tên lưu ngẫu nhiên; không để tệp mồ côi khi lỗi | route `tao_moi` (mới) | Đạt (TC-TH-10) |
| 15 | Ảnh: chỉ người có quyền xem được, không phục vụ thư mục công khai | route `xem_anh` (mới), `nosniff` | Đạt (TC-TH-11) |
| 16 | CSRF trên mọi biểu mẫu sửa chữa | Thanh – CSRF toàn cục | Đạt |
| 17 | Hết hợp đồng mà căn cần sửa → căn chuyển Bảo trì | `ket_thuc_hop_dong(can_sua_chua=True)` (mới) | Đạt (TC-TH-05) |

### Phạm vi cần nhóm xác nhận lại

Các mục dưới đây là cách hệ thống đang làm. Phần “Cần xác nhận” là câu hỏi cho nhóm, chưa phải kết quả khảo sát.

- **Chi phí sửa chữa** chỉ được ghi nhận trên yêu cầu (số tiền và bên chịu).
  - Hệ thống không tự đưa chi phí do khách chịu vào hóa đơn tháng.
  - Cần xác nhận: có đưa vào hóa đơn không, và đưa vào kỳ nào?
- **Ảnh kết quả sửa chữa**: CSDL có loại `KetQua` nhưng giao diện mới chỉ cho tải ảnh sự cố.
  - Cần xác nhận: có bắt buộc ảnh sau khi sửa không?
- **Thời hạn xử lý theo mức ưu tiên**: hệ thống không tự cảnh báo quá hạn.
  - Cần xác nhận: số giờ hoặc ngày cho mức Gấp và Thường.

## 2. Kịch bản demo sửa chữa (khoảng 5 phút)

Chuẩn bị:

```bash
.venv/bin/flask --app app init-db
.venv/bin/flask --app app run --port 5050
```

Dữ liệu demo có sẵn ba yêu cầu sửa chữa.

| Bước | Vai trò | Thao tác | Kết quả cần thấy |
|---|---|---|---|
| 1 | kh01 (điện thoại) | Sửa chữa → Gửi yêu cầu mới, kèm 1 ảnh JPG thật, ưu tiên Gấp | Mã YC-…, trạng thái “Chờ tiếp nhận”, có link “Ảnh 1” |
| 2 | kh01 | Thử gửi tệp `.png` nhưng nội dung là văn bản | Báo “không phải ảnh JPG/PNG hợp lệ”, không tạo yêu cầu |
| 3 | ql01 | Tổng quan → mục Sửa chữa → mở yêu cầu → Tiếp nhận → phân loại, gán thợ → Bắt đầu xử lý | Lịch sử ghi từng bước, người thực hiện |
| 4 | ql01 | Hoàn tất: nhập kết quả, chi phí 150.000 đ, bên chịu Chủ nhà | Trạng thái “Chờ xác nhận” |
| 5 | kh01 | Mở yêu cầu → Phản hồi chưa đạt (nhập lý do) | Quay về “Đang xử lý” |
| 6 | ql01 → kh01 | Hoàn tất lại → khách “Xác nhận đã sửa xong” | “Hoàn thành”; lịch sử đủ các bước |
| 7 | ql02 | Mở đường dẫn yêu cầu của tòa A | 403 – ngoài phạm vi |
| 8 | ql01 | (làm cuối cùng) Kết thúc hợp đồng HD01 của kh01, tick “Căn cần sửa chữa” | Căn A-0101 chuyển Bảo trì; kh01 vẫn xem lịch sử, không còn nút gửi yêu cầu mới |

## 3. Nội dung Chương 5 – Kết quả xây dựng phân hệ Sửa chữa (bản nháp)

**5.x.1. Chức năng đã xây dựng.**

Phân hệ hiện thực UC-SC-01 đến UC-SC-10 trên nền Flask và SQLite, gồm:

- Khách thuê gửi yêu cầu kèm ảnh. Người quản lý tiếp nhận yêu cầu, hoặc ghi nhận thay khách gọi điện, nhắn tin, đến trực tiếp.
- Người quản lý phân loại mức ưu tiên và gán người sửa.
- Yêu cầu đi qua các trạng thái: Chờ tiếp nhận → Đã tiếp nhận → Đang xử lý → Chờ xác nhận → Hoàn thành. Nhánh Từ chối và Đã hủy bắt buộc nhập lý do.
- Khi khách phản hồi chưa đạt, yêu cầu quay lại Đang xử lý.
- Lịch sử xử lý được ghi theo từng yêu cầu và từng căn hộ.
- Chi phí và bên chịu chi phí được ghi khi hoàn tất xử lý.

**5.x.2. Bảo đảm quyền và dữ liệu.**

- Quyền được kiểm tra ở tầng service, không chỉ ẩn nút trên giao diện:
  - Khách chỉ thấy yêu cầu của mình và chỉ gửi được cho căn đang có hợp đồng hiệu lực.
  - Người quản lý chỉ thấy các tòa được cấp.
- Cập nhật đồng thời được chặn bằng số phiên bản của yêu cầu.
- Ảnh đính kèm:
  - Được kiểm tra số lượng, dung lượng, phần mở rộng và chữ ký tệp.
  - Được lưu với tên ngẫu nhiên và chỉ mở được qua đường dẫn có kiểm tra quyền.
  - Bị xóa ngay nếu yêu cầu không tạo được.

**5.x.3. Kiểm thử.**

- 16 ca TC-SC và các ca TC-TH-05, 10, 11, 13 đều đạt trong lần chạy ngày 03/12/2026.
- Toàn hệ thống có 157 ca đạt, độ bao phủ 88%.
- Chi tiết ở `docs/KE_HOACH_KIEM_THU_RTM.md`.

**5.x.4. Hạn chế.**

- Chưa đưa chi phí do khách chịu vào hóa đơn.
- Chưa có ảnh kết quả sau sửa chữa.
- Chưa cảnh báo quá hạn xử lý.
- Chưa gửi thông báo SMS hoặc email.
