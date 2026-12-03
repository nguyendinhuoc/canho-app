"""Luồng thuê căn đầu-cuối qua giao diện web và các trường hợp lỗi (TC-CT-xx)."""
import re
import sqlite3
from datetime import date, timedelta

import pytest

from app import db
from app.services import LoiNghiepVu, cho_thue

MAI = (date.today() + timedelta(days=3)).isoformat() + "T18:30"
BAT_DAU = (date.today() + timedelta(days=10)).isoformat()
KET_THUC = (date.today() + timedelta(days=375)).isoformat()


def id_can(conn, ma):
    return conn.execute("SELECT id FROM can_ho WHERE ma_can_ho=?", (ma,)).fetchone()[0]


def gui_yeu_cau(client, conn, ma_can="CH-303", ho_ten="Trần Văn Khách", sdt="0911000111"):
    r = client.post(f"/can-ho/{id_can(conn, ma_can)}/hen-xem",
                    data={"ho_ten": ho_ten, "so_dien_thoai": sdt, "email": "khach.demo@example.com", "thoi_gian": MAI, "ghi_chu": "Xem buổi tối"})
    assert r.status_code == 302
    return r.headers["Location"].rsplit("/", 1)[1]           # mã tra cứu


def chot(client, conn, ma_tra_cuu, **them):
    yc_id = conn.execute("SELECT id FROM yeu_cau_thue WHERE ma_tra_cuu=?", (ma_tra_cuu,)).fetchone()[0]
    du_lieu = {"ben_a_ten": "Công ty Minh An", "ben_a_so_giay_to": "0101234567", "ben_a_dia_chi": "Hà Đông, Hà Nội",
               "ben_a_dien_thoai": "0243000000", "dia_chi_can_ho": "Căn 303, Tòa B", "ngay_bat_dau": BAT_DAU,
               "ngay_ket_thuc": KET_THUC, "gia_thue": "3.600.000", "tien_coc": "3600000", "han_thanh_toan": "5",
               "phi_Dien": "3800", "phi_Nuoc": "25000", "phi_CoDinh": "150000"}
    du_lieu.update(them)
    return yc_id, client.post(f"/quan-ly/yeu-cau-thue/{yc_id}/chot", data=du_lieu)


BEN_B = {"ben_b_ho_ten": "Trần Văn Khách", "ben_b_so_giay_to": "001203004567", "ben_b_ngay_cap": "2021-05-10",
         "ben_b_noi_cap": "Cục Cảnh sát QLHC về TTXH", "ben_b_dia_chi": "Số 1 Trần Phú, Hà Đông, Hà Nội"}


def test_TC_CT_01_luong_day_du(app, client, conn, login):
    """xem căn → yêu cầu → chốt → tra cứu + Bên B → xem/in → xác nhận ký → cấp tài khoản → khách đăng nhập
    → xem hóa đơn → gửi sửa chữa → quản lý xử lý → dashboard."""
    # 1. Khách chưa đăng nhập xem căn trống
    trang = client.get("/").get_data(as_text=True)
    assert "CH-303" in trang and "đặt lịch" in trang and "Cọc 1 tháng" in trang      # danh sách mới: giá + tiền cọc, nút đặt lịch
    assert "CH-101" not in trang                                     # căn đang thuê không hiện

    # 2. Gửi yêu cầu xem: nhận mã tra cứu, căn vẫn Trống
    ma = gui_yeu_cau(client, conn)
    assert re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", ma)
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE ma_can_ho='CH-303'").fetchone()[0] == "Trong"
    assert ma in client.get(f"/tra-cuu/{ma}").get_data(as_text=True)
    assert "CH-303" in client.get("/can-ho").get_data(as_text=True)

    # 3. Quản lý tòa B xác nhận lịch rồi chốt căn → căn Đang giữ, rời danh sách công khai
    login("ql02")
    yc_id = conn.execute("SELECT id FROM yeu_cau_thue WHERE ma_tra_cuu=?", (ma,)).fetchone()[0]
    client.post(f"/quan-ly/yeu-cau-thue/{yc_id}/hen-lich", data={"lich_hen": MAI})
    assert conn.execute("SELECT trang_thai FROM yeu_cau_thue WHERE id=?", (yc_id,)).fetchone()[0] == "DaHenLich"
    _, r = chot(client, conn, ma)
    assert r.status_code == 302
    hd_id = int(r.headers["Location"].rsplit("/", 1)[1])
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE ma_can_ho='CH-303'").fetchone()[0] == "DangGiu"
    client.post("/dang-xuat")
    assert "CH-303" not in client.get("/can-ho").get_data(as_text=True)

    # 4. Khách tra cứu bằng mã (không phân biệt hoa thường, bỏ gạch) và điền Bên B (giữ số 0 đầu)
    r = client.get("/tra-cuu", query_string={"ma": ma.lower().replace("-", "")})
    assert r.status_code == 302 and ma in r.headers["Location"]
    trang = client.get(f"/tra-cuu/{ma}/ben-b").get_data(as_text=True)
    assert "Công ty Minh An" in trang and "Chỉ đọc" in trang and "3.600.000 đ" in trang
    r = client.post(f"/tra-cuu/{ma}/ben-b", data=BEN_B)
    assert r.status_code == 302
    hd = conn.execute("SELECT * FROM hop_dong WHERE id=?", (hd_id,)).fetchone()
    assert hd["trang_thai"] == "ChoKy" and hd["ben_b_so_giay_to"] == "001203004567"

    # 5. Xem / in hợp đồng: đủ các mục, không kích hoạt hợp đồng
    trang = client.get(f"/tra-cuu/{ma}/hop-dong").get_data(as_text=True)
    for muc in ("Điều 1. Thông tin hai bên", "Điều 2. Nội dung thuê", "Điều 4. Tiền đặt cọc", "Điều 5. Thanh toán",
                "Trách nhiệm của Bên A", "Trách nhiệm của Bên B", "Điều khoản thực hiện", "Bảng gia hạn", "ĐẠI DIỆN BÊN A",
                "In / Lưu PDF", "BẢN XEM TRƯỚC – CHƯA KÝ", "001203004567", "size: A4"):
        assert muc in trang, muc
    assert conn.execute("SELECT trang_thai FROM hop_dong WHERE id=?", (hd_id,)).fetchone()[0] == "ChoKy"

    # 6. Quản lý xác nhận ký → hợp đồng hiệu lực, căn Đang thuê, cấp tài khoản mật khẩu tạm
    login("ql02")
    r = client.post(f"/quan-ly/hop-dong/{hd_id}/xac-nhan-ky", data={"ngay_ky": date.today().isoformat()}, follow_redirects=True)
    trang = r.get_data(as_text=True)
    m = re.search(r"tài khoản khách thuê: (\w+) – mật khẩu tạm: ([A-Z2-9]{4}-[A-Z2-9]{4})", trang)
    assert m, trang[:2000]
    ten, mk_tam = m.groups()
    hd = conn.execute("SELECT * FROM hop_dong WHERE id=?", (hd_id,)).fetchone()
    assert hd["trang_thai"] == "HieuLuc" and hd["khach_thue_id"]
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE ma_can_ho='CH-303'").fetchone()[0] == "DangThue"
    tk = conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap=?", (ten,)).fetchone()
    assert tk["khach_thue_id"] == hd["khach_thue_id"] and tk["phai_doi_mat_khau"] == 1
    assert mk_tam not in tk["mat_khau_ma_hoa"] and tk["mat_khau_ma_hoa"].startswith(("scrypt:", "pbkdf2:"))
    assert "BẢN XEM TRƯỚC" not in client.get(f"/quan-ly/hop-dong/{hd_id}/in").get_data(as_text=True)
    client.post("/dang-xuat")

    # 7. Khách đăng nhập bằng mật khẩu tạm → bắt buộc đổi mật khẩu
    login(ten, mk_tam)
    r = client.get("/")
    assert r.status_code == 302 and "/doi-mat-khau" in r.headers["Location"]
    client.post("/doi-mat-khau", data={"mat_khau_cu": mk_tam, "mat_khau_moi": "MatKhauMoi1", "nhap_lai": "MatKhauMoi1"})
    assert conn.execute("SELECT phai_doi_mat_khau FROM tai_khoan WHERE ten_dang_nhap=?", (ten,)).fetchone()[0] == 0
    trang = client.get("/").get_data(as_text=True)
    assert "Xin chào, Trần Văn Khách" in trang and "CH-303" in trang

    # 8. Quản lý ghi chỉ số, lập hóa đơn; khách xem hóa đơn, báo chuyển khoản
    client.post("/dang-xuat")
    login("ql02")
    ky = "11/2026"
    ch = id_can(conn, "CH-303")
    # Hợp đồng bắt đầu sau hôm nay nên chưa có kỳ nào để lập hóa đơn; giả lập hợp đồng bắt đầu giữa kỳ 11/2026
    # để kiểm tra luồng và cách tính theo số ngày thuê (16/11 → 30/11 = 15/30 ngày).
    assert "CH-303" not in client.get(f"/quan-ly/dien-nuoc?ky={ky}").get_data(as_text=True)
    conn.execute("UPDATE hop_dong SET ngay_bat_dau='2026-11-16' WHERE id=?", (hd_id,))
    du_lieu = {"can_ho_id": ch, "ky": ky, "dien_cu": 100, "dien_moi": 180, "nuoc_cu": 10, "nuoc_moi": 15}
    trang = client.post("/quan-ly/dien-nuoc/ghi", data={**du_lieu, "cung_cong_to": "1"}, follow_redirects=True).get_data(as_text=True)
    assert "Kỳ đầu phải ghi chú" in trang                                  # QD-02: kỳ đầu cần căn cứ
    trang = client.post("/quan-ly/dien-nuoc/ghi", data={**du_lieu, "ghi_chu": "Biên bản bàn giao"}, follow_redirects=True).get_data(as_text=True)
    assert "cùng công tơ" in trang                                         # QD-02: phải xác nhận cùng công tơ
    client.post("/quan-ly/dien-nuoc/ghi", data={**du_lieu, "ghi_chu": "Biên bản bàn giao", "cung_cong_to": "1"})
    r = client.post("/quan-ly/dien-nuoc/lap-hoa-don", data={"hop_dong_id": hd_id, "ky": ky})
    assert r.status_code == 302
    hoa_don = conn.execute("SELECT * FROM hoa_don WHERE hop_dong_id=?", (hd_id,)).fetchone()
    dong = {r["khoan_muc"]: r["thanh_tien"] for r in conn.execute("SELECT * FROM chi_tiet_hoa_don WHERE hoa_don_id=?", (hoa_don["id"],))}
    assert dong == {"TienThue": 1_800_000, "Dien": 304_000, "Nuoc": 125_000, "DichVuKhac": 75_000}
    assert hoa_don["tong_tien"] == 2_304_000 == sum(dong.values())
    nguon = conn.execute("SELECT * FROM nguon_lap_hoa_don WHERE hoa_don_id=?", (hoa_don["id"],)).fetchone()
    assert (nguon["tu_ngay"], nguon["den_ngay"], nguon["so_ngay_thue"]) == ("2026-11-16", "2026-11-30", 15)
    client.post("/dang-xuat")
    login(ten, "MatKhauMoi1")
    trang = client.get(f"/hoa-don/{hoa_don['id']}").get_data(as_text=True)
    assert "Tiền điện" in trang and "QR demo" in trang and ">Thanh toán<" in trang and "2.304.000 đ" in trang
    client.post(f"/hoa-don/{hoa_don['id']}/bao-chuyen-khoan", data={"so_tien": "2000000", "ngay": date.today().isoformat()})
    trang = client.get(f"/hoa-don/{hoa_don['id']}").get_data(as_text=True)
    assert "Chờ xác nhận" in trang
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (hoa_don["id"],)).fetchone()[0] == 0   # chưa đổi số đã trả

    # 9. Khách gửi sửa chữa
    r = client.post("/sua-chua/moi", data={"can_ho_id": ch, "tieu_de": "Vòi sen yếu", "noi_dung": "Vòi sen phòng tắm chảy rất yếu"})
    assert r.status_code == 302
    sc_id = int(r.headers["Location"].rsplit("/", 1)[1])

    # 10. Quản lý xác nhận chuyển khoản, xử lý sửa chữa, xem dashboard
    client.post("/dang-xuat")
    login("ql02")
    bao = conn.execute("SELECT id FROM bao_chuyen_khoan WHERE hoa_don_id=?", (hoa_don["id"],)).fetchone()[0]
    client.post(f"/quan-ly/chuyen-khoan/{bao}", data={"ket_qua": "dong_y"})
    assert conn.execute("SELECT SUM(so_tien) FROM thanh_toan WHERE hoa_don_id=?", (hoa_don["id"],)).fetchone()[0] == 2_000_000
    assert conn.execute("SELECT trang_thai FROM hoa_don WHERE id=?", (hoa_don["id"],)).fetchone()[0] == "MotPhan"
    client.post(f"/sua-chua/{sc_id}/trang-thai", data={"trang_thai_moi": "DaTiepNhan"})
    assert conn.execute("SELECT trang_thai FROM yeu_cau_sua_chua WHERE id=?", (sc_id,)).fetchone()[0] == "DaTiepNhan"
    trang = client.get("/quan-ly/dashboard", query_string={"ky": ky}).get_data(as_text=True)
    assert "2.304.000 đ" in trang and "2.000.000 đ" in trang and "304.000 đ" in trang
    assert "Tỷ lệ lấp đầy" in trang and "hiện tại" in trang


def test_TC_CT_02_sai_ma_tra_cuu(client):
    r = client.get("/tra-cuu", query_string={"ma": "ABCD-EFGH-JKLM"})
    assert r.status_code == 200 and "Không tìm thấy yêu cầu" in r.get_data(as_text=True)
    assert client.get("/tra-cuu/ABCD-EFGH-JKLM").status_code == 404
    assert client.get("/tra-cuu/ABCD-EFGH-JKLM/ben-b").status_code == 404
    assert client.get("/tra-cuu/ABCD-EFGH-JKLM/hop-dong").status_code == 404


def test_TC_CT_03_hai_khach_chot_cung_mot_can(client, conn, login):
    ma1 = gui_yeu_cau(client, conn, ho_ten="Khách Một", sdt="0911000001")
    ma2 = gui_yeu_cau(client, conn, ho_ten="Khách Hai", sdt="0911000002")
    login("ql02")
    _, r1 = chot(client, conn, ma1)
    assert r1.status_code == 302
    yc2, r2 = chot(client, conn, ma2)
    assert "/chot" not in r2.headers["Location"]
    assert "không còn trống" in client.get(r2.headers["Location"]).get_data(as_text=True)
    assert conn.execute("SELECT COUNT(*) FROM hop_dong WHERE can_ho_id=? AND trang_thai IN ('Nhap','ChoKy')",
                        (id_can(conn, "CH-303"),)).fetchone()[0] == 1
    # Tầng dữ liệu cũng chặn: không thể có hai hợp đồng đang giữ cùng một căn
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("""INSERT INTO hop_dong(ma_hop_dong, can_ho_id, ngay_lap, ngay_bat_dau, ngay_ket_thuc, gia_thue, tien_coc,
                        han_thanh_toan, trang_thai) VALUES ('HD-X', ?, '2026-12-01', '2027-01-01', '2027-12-31', 1, 0, 5, 'Nhap')""",
                     (id_can(conn, "CH-303"),))


def test_TC_CT_04_hop_dong_trung_thoi_gian(conn, tk):
    ch = id_can(conn, "CH-101")       # đang có HD-2026-01 tới 28/02/2027
    with pytest.raises(LoiNghiepVu) as e:
        cho_thue.kiem_tra_trung_thoi_gian(conn, ch, "2027-01-01", "2027-12-31")
    assert e.value.ma == "CT-04"
    cho_thue.kiem_tra_trung_thoi_gian(conn, ch, "2027-03-01", "2028-02-28")     # nối tiếp: hợp lệ


def test_TC_CT_05_huy_giu_can_tra_lai_danh_sach(client, conn, login):
    ma = gui_yeu_cau(client, conn)
    login("ql02")
    yc_id, _ = chot(client, conn, ma)
    client.post(f"/quan-ly/yeu-cau-thue/{yc_id}/huy", data={"ly_do": "Khách đổi ý"})
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE ma_can_ho='CH-303'").fetchone()[0] == "Trong"
    assert conn.execute("SELECT trang_thai FROM hop_dong WHERE yeu_cau_thue_id=?", (yc_id,)).fetchone()[0] == "DaHuy"
    client.post("/dang-xuat")
    assert "CH-303" in client.get("/can-ho").get_data(as_text=True)


def test_TC_CT_06_thieu_thong_tin_ben_b(client, conn, login):
    ma = gui_yeu_cau(client, conn)
    login("ql02")
    _, r = chot(client, conn, ma)
    hd_id = int(r.headers["Location"].rsplit("/", 1)[1])
    client.post("/dang-xuat")
    r = client.post(f"/tra-cuu/{ma}/ben-b", data={**BEN_B, "ben_b_so_giay_to": "12345", "ben_b_noi_cap": ""})
    trang = r.get_data(as_text=True)
    assert r.status_code == 200
    assert 'id="ben_b_so_giay_to-loi"' in trang and 'id="ben_b_noi_cap-loi"' in trang     # lỗi ngay cạnh trường
    assert conn.execute("SELECT trang_thai FROM hop_dong WHERE id=?", (hd_id,)).fetchone()[0] == "Nhap"
    # Chưa có Bên B → không thể xác nhận ký
    login("ql02")
    trang = client.post(f"/quan-ly/hop-dong/{hd_id}/xac-nhan-ky", data={"ngay_ky": date.today().isoformat()},
                        follow_redirects=True).get_data(as_text=True)
    assert "chưa đủ thông tin Bên B" in trang
    assert conn.execute("SELECT trang_thai FROM hop_dong WHERE id=?", (hd_id,)).fetchone()[0] == "Nhap"


def test_TC_CT_07_in_truoc_khi_ky_khong_kich_hoat(client, conn, login):
    ma = gui_yeu_cau(client, conn)
    login("ql02")
    _, r = chot(client, conn, ma)
    hd_id = int(r.headers["Location"].rsplit("/", 1)[1])
    client.post("/dang-xuat")
    client.post(f"/tra-cuu/{ma}/ben-b", data=BEN_B)
    for _ in range(3):
        assert client.get(f"/tra-cuu/{ma}/hop-dong").status_code == 200
    assert conn.execute("SELECT trang_thai, ngay_ky FROM hop_dong WHERE id=?", (hd_id,)).fetchone()[:] == ("ChoKy", None)
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE ma_can_ho='CH-303'").fetchone()[0] == "DangGiu"
    assert conn.execute("SELECT COUNT(*) FROM tai_khoan WHERE khach_thue_id IN (SELECT id FROM khach_thue WHERE so_giay_to=?)",
                        (BEN_B["ben_b_so_giay_to"],)).fetchone()[0] == 0


def test_TC_CT_08_xac_nhan_ky_hai_lan_khong_tao_trung(client, conn, login):
    ma = gui_yeu_cau(client, conn)
    login("ql02")
    _, r = chot(client, conn, ma)
    hd_id = int(r.headers["Location"].rsplit("/", 1)[1])
    client.post("/dang-xuat")
    client.post(f"/tra-cuu/{ma}/ben-b", data=BEN_B)
    login("ql02")
    truoc_k = conn.execute("SELECT COUNT(*) FROM khach_thue").fetchone()[0]
    truoc_t = conn.execute("SELECT COUNT(*) FROM tai_khoan").fetchone()[0]
    client.post(f"/quan-ly/hop-dong/{hd_id}/xac-nhan-ky", data={"ngay_ky": date.today().isoformat()})
    trang = client.post(f"/quan-ly/hop-dong/{hd_id}/xac-nhan-ky", data={"ngay_ky": date.today().isoformat()},
                        follow_redirects=True).get_data(as_text=True)
    assert "đã được xác nhận trước đó" in trang
    # Mã khách được tạo từ lúc đặt lịch (Chưa thuê); xác nhận ký chỉ điền giấy tờ vào đúng bản ghi đó, bấm lại không tạo thêm
    assert conn.execute("SELECT COUNT(*) FROM khach_thue").fetchone()[0] == truoc_k
    assert conn.execute("SELECT COUNT(*) FROM tai_khoan").fetchone()[0] == truoc_t + 1


def test_TC_CT_09_khach_cu_thue_lai_dung_lai_ho_so(app, conn, tk):
    """Khách đã có hồ sơ (cùng số CCCD) thuê thêm: không tạo khách/tài khoản mới."""
    ma = cho_thue.tao_yeu_cau_xem(conn, id_can(conn, "CH-303"), "Vũ Hữu G", "0900000007", MAI)
    yc = cho_thue.tra_cuu(conn, ma)
    ql = tk("ql02")
    hd_id = cho_thue.chot_can(conn, ql, yc["id"], {"ben_a_ten": "A", "ben_a_so_giay_to": "1", "ben_a_dia_chi": "HN",
                                                  "ben_a_dien_thoai": "1", "dia_chi_can_ho": "B303", "ngay_bat_dau": BAT_DAU,
                                                  "ngay_ket_thuc": KET_THUC, "gia_thue": 3600000, "tien_coc": 0, "han_thanh_toan": 5,
                                                  "phi_Dien": 0, "phi_Nuoc": 0, "phi_CoDinh": 0})
    cho_thue.luu_ben_b(conn, ma, {**BEN_B, "ben_b_ho_ten": "Vũ Hữu G", "ben_b_so_giay_to": "001090000007"})
    kq = cho_thue.xac_nhan_da_ky(conn, ql, hd_id, date.today().isoformat())
    assert kq["ten_dang_nhap"] == "kt07" and kq["mat_khau_tam"] is None
    assert conn.execute("SELECT COUNT(*) FROM khach_thue WHERE so_giay_to='001090000007'").fetchone()[0] == 1


def test_TC_CT_10_dang_nhap_truoc_khi_co_tai_khoan(client, conn, login):
    ma = gui_yeu_cau(client, conn)
    r = login("tranvankhach")
    assert "Tên đăng nhập hoặc mật khẩu không đúng" in r.get_data(as_text=True)
    r = login(ma)
    assert "Tên đăng nhập hoặc mật khẩu không đúng" in r.get_data(as_text=True)


def test_TC_CT_11_khach_truy_cap_ho_so_nguoi_khac(client, conn, login, hd):
    login("kt01")
    hd_khac = conn.execute("SELECT id FROM hop_dong WHERE ma_hop_dong='HD-2026-02'").fetchone()[0]
    assert client.get(f"/khach/hop-dong/{hd_khac}/in").status_code == 403
    assert client.get(f"/hoa-don/{hd('HDN-202610-102')}").status_code == 403
    r = client.post(f"/hoa-don/{hd('HDN-202610-102')}/bao-chuyen-khoan", data={"so_tien": "1000", "ngay": date.today().isoformat()})
    assert r.status_code == 403
    assert conn.execute("SELECT COUNT(*) FROM bao_chuyen_khoan").fetchone()[0] == 0
    assert client.get("/quan-ly/hop-dong").status_code == 403
    assert client.get("/quan-ly/dashboard").status_code == 403
    trang = client.get("/khach/hop-dong").get_data(as_text=True)
    assert "HD-2026-01" in trang and "HD-2026-02" not in trang


def test_TC_CT_12_quan_ly_ngoai_pham_vi(client, conn, login):
    ma = gui_yeu_cau(client, conn)              # CH-303 thuộc tòa B
    yc_id = conn.execute("SELECT id FROM yeu_cau_thue WHERE ma_tra_cuu=?", (ma,)).fetchone()[0]
    login("ql01")                               # chỉ quản lý tòa A
    assert client.get(f"/quan-ly/yeu-cau-thue/{yc_id}").status_code == 403
    _, r = chot(client, conn, ma)
    assert r.status_code == 403
    assert ma not in client.get("/quan-ly/yeu-cau-thue").get_data(as_text=True)


def test_TC_CT_13_quan_ly_nhieu_toa(client, conn, login):
    login("ql03")                               # phạm vi B,C
    trang = client.get("/quan-ly/can-ho").get_data(as_text=True)
    assert "CH-301" in trang and "CH-C01" in trang and "CH-101" not in trang
    trang = client.get("/quan-ly/dashboard").get_data(as_text=True)
    assert "B, C" in trang


def test_TC_CT_14_chuyen_khoan_tu_choi_va_vuot_so_no(client, conn, login, hd):
    h = hd("HDN-202610-101")                    # 5.470.000
    login("kt01")
    trang = client.post(f"/hoa-don/{h}/bao-chuyen-khoan", data={"so_tien": "9000000", "ngay": date.today().isoformat()},
                        follow_redirects=True).get_data(as_text=True)
    assert "vượt số còn phải trả" in trang
    client.post(f"/hoa-don/{h}/bao-chuyen-khoan", data={"so_tien": "1000000", "ngay": date.today().isoformat()})
    client.post("/dang-xuat")
    login("ql01")
    bao = conn.execute("SELECT id FROM bao_chuyen_khoan").fetchone()[0]
    trang = client.post(f"/quan-ly/chuyen-khoan/{bao}", data={"ket_qua": "tu_choi"}, follow_redirects=True).get_data(as_text=True)
    assert "Phải nhập lý do" in trang
    client.post(f"/quan-ly/chuyen-khoan/{bao}", data={"ket_qua": "tu_choi", "ly_do": "Không thấy trên sao kê"})
    client.post(f"/quan-ly/chuyen-khoan/{bao}", data={"ket_qua": "dong_y"})       # đã xử lý → không ghi thêm
    assert conn.execute("SELECT trang_thai FROM bao_chuyen_khoan WHERE id=?", (bao,)).fetchone()[0] == "TuChoi"
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (h,)).fetchone()[0] == 0


def test_TC_CT_15_yeu_cau_xem_nhap_sai(client, conn):
    r = client.post(f"/can-ho/{id_can(conn, 'CH-303')}/hen-xem", data={"ho_ten": "", "so_dien_thoai": "123", "thoi_gian": ""})
    trang = r.get_data(as_text=True)
    assert r.status_code == 200
    for t in ("ho_ten-loi", "so_dien_thoai-loi", "thoi_gian-loi"):
        assert t in trang
    assert conn.execute("SELECT COUNT(*) FROM yeu_cau_thue").fetchone()[0] == 0
    # Căn không trống → không gửi được
    r = client.get(f"/can-ho/{id_can(conn, 'CH-101')}/hen-xem")
    assert r.status_code == 302


def test_TC_CT_16_gia_han_va_dien_nuoc(client, conn, login):
    login("ql01")
    hd_id = conn.execute("SELECT id FROM hop_dong WHERE ma_hop_dong='HD-2026-01'").fetchone()[0]
    client.post(f"/quan-ly/hop-dong/{hd_id}/gia-han", data={"den_ngay": "2028-02-29", "gia_thue": "4700000"})
    hd = conn.execute("SELECT * FROM hop_dong WHERE id=?", (hd_id,)).fetchone()
    assert hd["ngay_ket_thuc"] == "2028-02-29" and hd["gia_thue"] == 4_700_000
    assert "2.900.000" not in client.get(f"/quan-ly/hop-dong/{hd_id}/in").get_data(as_text=True)
    assert "29/02/2028" in client.get(f"/quan-ly/hop-dong/{hd_id}/in").get_data(as_text=True)
    # Chỉ số mới nhỏ hơn cũ bị từ chối; kỳ đã lập hóa đơn không sửa được
    trang = client.post("/quan-ly/dien-nuoc/ghi", data={"can_ho_id": 1, "ky": "11/2026", "dien_cu": 200, "dien_moi": 100,
                                                       "nuoc_cu": 1, "nuoc_moi": 2, "cung_cong_to": "1"}, follow_redirects=True).get_data(as_text=True)
    assert "không được nhỏ hơn chỉ số cũ" in trang
    trang = client.post("/quan-ly/dien-nuoc/ghi", data={"can_ho_id": 1, "ky": "10/2026", "dien_cu": 1, "dien_moi": 2,
                                                       "nuoc_cu": 1, "nuoc_moi": 2, "cung_cong_to": "1"}, follow_redirects=True).get_data(as_text=True)
    assert "đã lập hóa đơn" in trang


@pytest.mark.parametrize("url", ["/", "/can-ho", "/tra-cuu", "/dang-nhap"])
def test_TC_CT_17_trang_cong_khai(client, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("ten,urls", [
    ("ql01", ["/", "/quan-ly/yeu-cau-thue", "/quan-ly/can-ho", "/quan-ly/khach-thue", "/quan-ly/hop-dong", "/quan-ly/hop-dong/1",
              "/quan-ly/hop-dong/1/in", "/quan-ly/dien-nuoc", "/quan-ly/dien-nuoc?ky=10/2026", "/quan-ly/dien-nuoc/don-gia", "/hoa-don/", "/hoa-don/?loc=qua_han",
              "/hoa-don/1", "/hoa-don/bao-cao", "/sua-chua/", "/sua-chua/moi", "/quan-ly/dashboard", "/quan-ly/dashboard?toa=A&ky=11/2026",
              "/doi-mat-khau"]),
    ("kt01", ["/", "/khach/can-ho", "/khach/hop-dong", "/khach/hop-dong/1/in", "/hoa-don/", "/hoa-don/1", "/sua-chua/", "/sua-chua/moi"]),
])
def test_TC_CT_18_moi_trang_mo_duoc(client, login, ten, urls):
    login(ten)
    for u in urls:
        assert client.get(u).status_code == 200, u
