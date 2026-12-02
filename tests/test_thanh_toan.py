"""Kiểm thử thanh toán nhiều lần và công nợ theo bộ dữ liệu đối chiếu DC-01 … DC-12 (FR-TT-01..03, FR-BC-01, NFR-DL-01)."""
import pytest

from app.services import KhongCoQuyen, LoiNghiepVu
from app.services import finance as F


def test_DC_01_thanh_toan_du_mot_lan(conn, tk, hd):
    th = F.ghi_nhan_thanh_toan(conn, tk("ql01"), hd("HDN-202610-101"), 5_470_000, "2026-11-03", "ChuyenKhoan")
    assert th == {"phai_thu": 5_470_000, "thuc_thu": 5_470_000, "cong_no": 0}
    assert conn.execute("SELECT trang_thai FROM hoa_don WHERE id=?", (hd("HDN-202610-101"),)).fetchone()[0] == "DaThanhToan"


def test_DC_02_DC_03_thanh_toan_hai_lan(conn, tk, hd):
    h = hd("HDN-202610-102")
    th = F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 1_000_000, "2026-11-02", "ChuyenKhoan")
    assert th["cong_no"] == 2_000_000
    th = F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 500_000, "2026-11-08", "TienMat")
    assert (th["thuc_thu"], th["cong_no"]) == (1_500_000, 1_500_000)
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (h,)).fetchone()[0] == 2   # lưu riêng từng lần
    assert conn.execute("SELECT trang_thai FROM hoa_don WHERE id=?", (h,)).fetchone()[0] == "MotPhan"


def _dua_201_ve_con_500k(conn, tk, hd):
    h = hd("HDN-202610-201")
    F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 2_500_000, "2026-11-01", "ChuyenKhoan")
    F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 1_500_000, "2026-11-05", "ChuyenKhoan")
    return h


def test_DC_04_hai_lan_thu_con_500k(conn, tk, hd):
    h = _dua_201_ve_con_500k(conn, tk, hd)
    assert F.tong_hop(conn, h)["cong_no"] == 500_000


def test_DC_05_chuyen_thua_bi_tu_choi(conn, tk, hd):
    h = _dua_201_ve_con_500k(conn, tk, hd)
    with pytest.raises(LoiNghiepVu) as e:
        F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 600_000, "2026-11-10", "ChuyenKhoan")
    assert e.value.ma == "QT-08"
    assert F.tong_hop(conn, h)["cong_no"] == 500_000                 # giữ nguyên công nợ
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (h,)).fetchone()[0] == 2


def test_DC_06_nhap_dung_so_con_lai(conn, tk, hd):
    h = _dua_201_ve_con_500k(conn, tk, hd)
    th = F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 500_000, "2026-11-10", "ChuyenKhoan", "Đã hoàn 100.000 đ ngoài hệ thống")
    assert th["cong_no"] == 0


def test_DC_07_hoa_don_da_thu_du(conn, tk, hd):
    h = _dua_201_ve_con_500k(conn, tk, hd)
    F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 500_000, "2026-11-10", "ChuyenKhoan")
    with pytest.raises(LoiNghiepVu) as e:
        F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 100_000, "2026-11-11", "TienMat")
    assert e.value.ma == "LT-06"


@pytest.mark.parametrize("so_tien,ngay", [(0, "2026-11-09"), (-200_000, "2026-11-09"), (100_000, ""), ("abc", "2026-11-09")])
def test_DC_08_du_lieu_khong_hop_le(conn, tk, hd, so_tien, ngay):
    h = hd("HDN-202610-202")
    with pytest.raises(LoiNghiepVu):
        F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, so_tien, ngay, "TienMat")
    assert F.tong_hop(conn, h) == {"phai_thu": 6_550_000, "thuc_thu": 0, "cong_no": 6_550_000}


def test_DC_09_ba_lan_thu_so_le(conn, tk, hd):
    h = hd("HDN-202610-301")
    for tien in (2_000_000, 1_500_000, 1_000_000):
        F.ghi_nhan_thanh_toan(conn, tk("ql02"), h, tien, "2026-11-12", "ChuyenKhoan")
    assert F.tong_hop(conn, h) == {"phai_thu": 4_830_400, "thuc_thu": 4_500_000, "cong_no": 330_400}


def test_DC_10_khach_xem_khop_quan_ly(conn, tk, hd):
    h = hd("HDN-202610-102")
    for tien in (1_000_000, 500_000):
        F.ghi_nhan_thanh_toan(conn, tk("ql01"), h, tien, "2026-11-08", "TienMat")
    ct_kt, ct_ql = F.chi_tiet_hoa_don(conn, tk("kt02"), h), F.chi_tiet_hoa_don(conn, tk("ql01"), h)
    assert [t["so_tien"] for t in ct_kt["thanh_toan"]] == [1_000_000, 500_000]
    assert (ct_kt["thuc_thu"], ct_kt["cong_no"]) == (ct_ql["thuc_thu"], ct_ql["cong_no"]) == (1_500_000, 1_500_000)


def test_DC_11_truy_cap_trai_quyen(conn, tk, hd):
    h = hd("HDN-202610-102")
    with pytest.raises(KhongCoQuyen):
        F.chi_tiet_hoa_don(conn, tk("kt01"), h)                       # khách khác xem hóa đơn
    with pytest.raises(KhongCoQuyen):
        F.ghi_nhan_thanh_toan(conn, tk("kt02"), h, 100_000, "2026-11-09", "TienMat")   # khách gọi ghi thanh toán


def test_DC_12_bao_cao_ky_khop_bo_du_lieu(conn, tk, hd):
    """Áp dụng toàn bộ 9 lần thu hợp lệ của bộ dữ liệu; tổng hai phạm vi A và B phải khớp Bảng 6."""
    a, b = tk("ql01"), tk("ql02")
    for ma, tien in [("HDN-202610-101", 5_470_000), ("HDN-202610-102", 1_000_000), ("HDN-202610-102", 500_000),
                     ("HDN-202610-201", 2_500_000), ("HDN-202610-201", 1_500_000), ("HDN-202610-201", 500_000)]:
        F.ghi_nhan_thanh_toan(conn, a, hd(ma), tien, "2026-11-10", "ChuyenKhoan")
    for tien in (2_000_000, 1_500_000, 1_000_000):
        F.ghi_nhan_thanh_toan(conn, b, hd("HDN-202610-301"), tien, "2026-11-12", "ChuyenKhoan")
    ra, rb = F.bao_cao_ky(conn, a, "10/2026"), F.bao_cao_ky(conn, b, "10/2026")
    assert ra["phai_thu"] + rb["phai_thu"] == 24_350_400
    assert ra["thuc_thu"] + rb["thuc_thu"] == 15_970_000
    assert ra["cong_no"] + rb["cong_no"] == 8_380_400
    for r in (ra, rb):                                                 # bất biến P = T + C
        assert r["phai_thu"] == r["thuc_thu"] + r["cong_no"]


def test_TC_TT_13_giao_dien_ghi_nhan_thanh_toan(login, client, hd):
    """Kiểm thử tích hợp qua giao diện web: người quản lý ghi nhận, khách thuê xem lịch sử."""
    login("ql01")
    h = hd("HDN-202610-102")
    r = client.post(f"/hoa-don/{h}/thanh-toan", data={"so_tien": "1.000.000", "ngay": "2026-11-02", "phuong_thuc": "ChuyenKhoan"},
                    follow_redirects=True)
    assert "Ghi nhận thanh toán thành công" in r.get_data(as_text=True)
    client.post("/dang-xuat")
    login("kt02")
    trang = client.get(f"/hoa-don/{h}").get_data(as_text=True)
    assert "1.000.000 đ" in trang and "2.000.000 đ" in trang and "Ghi nhận thanh toán" not in trang


def test_TC_TT_14_khoi_tao_du_lieu_minh_hoa(tmp_path):
    """Hồi quy lỗi L-01: khởi tạo CSDL kèm các lần thanh toán minh họa (lệnh flask init-db)."""
    import sqlite3
    from app.db import init_db
    c = sqlite3.connect(tmp_path / "demo.sqlite3", isolation_level=None)
    init_db(c, with_demo_payments=True)
    tong = c.execute("SELECT SUM(so_tien) FROM thanh_toan t JOIN hoa_don h ON h.id=t.hoa_don_id WHERE h.ky='10/2026'").fetchone()[0]
    assert tong == 15_970_000
    c.close()
