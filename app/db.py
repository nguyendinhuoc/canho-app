"""Kết nối SQLite và khởi tạo dữ liệu mẫu."""
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = Path(__file__).with_name("schema.sql")

# Mật khẩu thử nghiệm dùng chung cho mọi tài khoản mẫu (chỉ dùng trên máy phát triển).
MAT_KHAU_MAU = "Matkhau@123"


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def init_db(conn: sqlite3.Connection, with_demo_payments: bool = False) -> None:
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    seed(conn, with_demo_payments)


def seed(conn: sqlite3.Connection, with_demo_payments: bool) -> None:
    """Dữ liệu giả lập dựa trên bộ dữ liệu mẫu tài chính kỳ 10/2026 của nhóm (N6)."""
    khach = [
        ("KT-01", "Nguyễn Văn A", "1998-04-12", "001098000001", "0900000001", "Hà Nội"),
        ("KT-02", "Trần Thị B", "2000-08-23", "001200000002", "0900000002", "Hà Nội"),
        ("KT-03", "Lê Minh C", "1995-01-30", "001095000003", "0900000003", "Hà Nam"),
        ("KT-04", "Phạm Thu D", "1997-11-05", "001197000004", "0900000004", "Nam Định"),
        ("KT-05", "Hoàng Quốc E", "1993-06-18", "001093000005", "0900000005", "Hà Nội"),
        ("KT-06", "Đỗ Lan F", "2001-02-14", "001201000006", "0900000006", "Thái Bình"),
        ("KT-07", "Vũ Hữu G", "1990-09-09", "001090000007", "0900000007", "Hà Nội"),
    ]
    for k in khach:
        conn.execute("INSERT INTO khach_thue(ma_khach, ho_ten, ngay_sinh, so_giay_to, so_dien_thoai, dia_chi)"
                     " VALUES (?,?,?,?,?,?)", k)
    can_ho = [  # mã, số, tòa, tầng, diện tích, giá niêm yết, trạng thái
        ("CH-101", "101", "A", 1, 32, 4_500_000, "DangThue"),
        ("CH-102", "102", "A", 1, 22, 2_400_000, "DangThue"),
        ("CH-201", "201", "A", 2, 28, 3_800_000, "DangThue"),
        ("CH-202", "202", "A", 2, 38, 5_200_000, "DangThue"),
        ("CH-301", "301", "B", 3, 30, 4_000_000, "DangThue"),
        ("CH-302", "302", "B", 3, 27, 3_600_000, "DangThue"),
        ("CH-303", "303", "B", 3, 27, 3_600_000, "Trong"),
    ]
    for c in can_ho:
        conn.execute("INSERT INTO can_ho(ma_can_ho, so_can_ho, toa_nha, tang, dien_tich, gia_niem_yet, trang_thai)"
                     " VALUES (?,?,?,?,?,?,?)", c)
    pw = generate_password_hash(MAT_KHAU_MAU)
    conn.execute("INSERT INTO tai_khoan(ten_dang_nhap, mat_khau_ma_hoa, vai_tro, pham_vi) VALUES ('ql01', ?, 'QuanLy', 'A')", (pw,))
    conn.execute("INSERT INTO tai_khoan(ten_dang_nhap, mat_khau_ma_hoa, vai_tro, pham_vi) VALUES ('ql02', ?, 'QuanLy', 'B')", (pw,))
    for i in range(1, 8):
        conn.execute("INSERT INTO tai_khoan(ten_dang_nhap, mat_khau_ma_hoa, vai_tro, khach_thue_id) VALUES (?, ?, 'KhachThue', ?)",
                     (f"kt0{i}", pw, i))
    hop_dong = [  # mã, căn hộ, khách, bắt đầu, kết thúc, giá thuê, cọc, trạng thái
        ("HD-2026-01", 1, 1, "2026-03-01", "2027-02-28", 4_500_000, 4_500_000, "HieuLuc"),
        ("HD-2026-02", 2, 2, "2026-05-01", "2027-04-30", 2_400_000, 2_400_000, "HieuLuc"),
        ("HD-2026-03", 3, 3, "2026-06-01", "2027-05-31", 3_800_000, 3_800_000, "HieuLuc"),
        ("HD-2026-04", 4, 4, "2026-07-01", "2027-06-30", 5_200_000, 5_200_000, "HieuLuc"),
        ("HD-2026-05", 5, 5, "2026-08-01", "2027-07-31", 4_000_000, 4_000_000, "HieuLuc"),
        ("HD-2026-06", 6, 6, "2026-09-01", "2027-08-31", 3_600_000, 3_600_000, "HieuLuc"),
        ("HD-2025-09", 1, 7, "2025-03-01", "2026-02-28", 4_300_000, 4_300_000, "DaKetThuc"),
    ]
    for h in hop_dong:
        conn.execute("INSERT INTO hop_dong(ma_hop_dong, can_ho_id, khach_thue_id, ngay_lap, ngay_bat_dau, ngay_ket_thuc,"
                     " gia_thue, tien_coc, han_thanh_toan, trang_thai) VALUES (?,?,?,?,?,?,?,?,5,?)",
                     (h[0], h[1], h[2], h[3], h[3], h[4], h[5], h[6], h[7]))
    # Hóa đơn kỳ 10/2026 (Bảng 4 bộ dữ liệu mẫu): (mã, hợp đồng, thuê, kWh, đơn giá điện, m3, đơn giá nước, phí DV)
    hoa_don = [
        ("HDN-202610-101", 1, 4_500_000, 150, 3_800, 8, 25_000, 200_000),
        ("HDN-202610-102", 2, 2_400_000, 100, 3_500, 6, 25_000, 100_000),
        ("HDN-202610-201", 3, 3_800_000, 100, 3_800, 8, 25_000, 120_000),
        ("HDN-202610-202", 4, 5_200_000, 200, 4_000, 10, 25_000, 300_000),
        ("HDN-202610-301", 5, 4_000_000, 133, 3_800, 7, 25_000, 150_000),
    ]
    for ma, hd, thue, kwh, dgd, m3, dgn, dv in hoa_don:
        tong = thue + kwh * dgd + m3 * dgn + dv
        cur = conn.execute("INSERT INTO hoa_don(ma_hoa_don, hop_dong_id, ky, ngay_lap, han_thanh_toan, tong_tien)"
                           " VALUES (?,?,'10/2026','2026-11-01','2026-11-05',?)", (ma, hd, tong))
        hid = cur.lastrowid
        for km, sl, dg in (("TienThue", 1, thue), ("Dien", kwh, dgd), ("Nuoc", m3, dgn), ("DichVuKhac", 1, dv)):
            conn.execute("INSERT INTO chi_tiet_hoa_don(hoa_don_id, khoan_muc, so_luong, don_gia, thanh_tien) VALUES (?,?,?,?,?)",
                         (hid, km, sl, dg, int(sl * dg)))
    # Hóa đơn cũ của hợp đồng đã kết thúc (phục vụ PQ-08), đã thanh toán đủ
    cur = conn.execute("INSERT INTO hoa_don(ma_hoa_don, hop_dong_id, ky, ngay_lap, han_thanh_toan, tong_tien, trang_thai)"
                       " VALUES ('HDN-202602-101', 7, '02/2026', '2026-03-01', '2026-03-05', 4300000, 'DaThanhToan')")
    conn.execute("INSERT INTO chi_tiet_hoa_don(hoa_don_id, khoan_muc, so_luong, don_gia, thanh_tien) VALUES (?, 'TienThue', 1, 4300000, 4300000)",
                 (cur.lastrowid,))
    conn.execute("INSERT INTO thanh_toan(hoa_don_id, ngay_thanh_toan, so_tien, phuong_thuc, nguoi_ghi_nhan, thoi_diem_ghi)"
                 " VALUES (?, '2026-03-03', 4300000, 'ChuyenKhoan', 1, ?)", (cur.lastrowid, now()))
    if with_demo_payments:
        from .services import finance
        demo = [("HDN-202610-101", "2026-11-03", 5_470_000, "ChuyenKhoan"), ("HDN-202610-102", "2026-11-02", 1_000_000, "ChuyenKhoan"),
                ("HDN-202610-102", "2026-11-08", 500_000, "TienMat"), ("HDN-202610-201", "2026-11-01", 2_500_000, "ChuyenKhoan"),
                ("HDN-202610-201", "2026-11-05", 1_500_000, "ChuyenKhoan"), ("HDN-202610-201", "2026-11-10", 500_000, "ChuyenKhoan")]
        ql01 = conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap='ql01'").fetchone()
        for ma, ngay, tien, pt in demo:
            hid = conn.execute("SELECT id FROM hoa_don WHERE ma_hoa_don=?", (ma,)).fetchone()[0]
            finance.ghi_nhan_thanh_toan(conn, ql01, hid, tien, ngay, pt)
        ql02 = conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap='ql02'").fetchone()
        hid = conn.execute("SELECT id FROM hoa_don WHERE ma_hoa_don='HDN-202610-301'").fetchone()[0]
        for ngay, tien, pt in (("2026-11-02", 2_000_000, "ChuyenKhoan"), ("2026-11-06", 1_500_000, "ChuyenKhoan"), ("2026-11-12", 1_000_000, "TienMat")):
            finance.ghi_nhan_thanh_toan(conn, ql02, hid, tien, ngay, pt)
        from .services import repair
        kt01 = conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap='kt01'").fetchone()
        kt02 = conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap='kt02'").fetchone()
        y1 = repair.tao_yeu_cau(conn, kt01, 1, "Vòi nước bồn rửa rò rỉ", "Vòi nước bồn rửa nhỏ giọt liên tục cả ngày", "Gap",
                                "Sau 18h các ngày trong tuần", anh=[("minh-hoa-voi-nuoc.jpg", 0)])
        repair.chuyen_trang_thai(conn, ql01, y1["id"], "DaTiepNhan")
        repair.phan_loai(conn, ql01, y1["id"], "Gap", "Thợ quen")
        repair.chuyen_trang_thai(conn, ql01, y1["id"], "DangXuLy")
        repair.chuyen_trang_thai(conn, ql01, y1["id"], "ChoXacNhan", ket_qua="Thay vòi nước mới", chi_phi=150_000, ben_chiu="ChuNha")
        repair.tao_yeu_cau(conn, ql01, 2, "Bóng đèn phòng ngủ hỏng", "Khách gọi điện báo bóng đèn phòng ngủ không sáng", nguon="DienThoai")
        repair.tao_yeu_cau(conn, kt02, 2, "Điều hòa chảy nước", "Điều hòa chảy nước xuống sàn khi bật chế độ lạnh")
