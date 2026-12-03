"""Hồ sơ căn hộ và khách thuê: thêm, sửa, xóa căn hộ; sửa thông tin khách thuê (UC-CH-01..04, UC-KT-02).

Phạm vi: người quản lý chỉ thao tác trên căn thuộc tòa được cấp; khách thuê chỉ sửa được khi có hợp đồng ở căn trong phạm vi.
Trạng thái căn (Trống/Đang giữ/Đang thuê) do luồng hợp đồng điều khiển, không sửa ở đây.
"""
import re
import sqlite3

from . import LoiNghiepVu, LoiNhapLieu
from .phan_quyen import ds_toa, kiem_tra_can_ho, sql_toa, yeu_cau_quan_ly

MA_CAN = re.compile(r"^CH-[A-Z0-9]{2,6}$")
SDT = re.compile(r"^0\d{9}$")
SO_GIAY_TO = re.compile(r"^(\d{9}|\d{12})$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _so(gia_tri, kieu=int):
    try:
        return kieu(str(gia_tri).replace(".", "").replace(",", ".").strip()) if kieu is float else kieu(str(gia_tri).replace(".", "").strip())
    except (TypeError, ValueError):
        return None


def _kiem_tra_can(f: dict, tk) -> tuple[dict, dict]:
    g = {k: (f.get(k) or "").strip() for k in ("ma_can_ho", "so_can_ho", "toa_nha", "loai", "tien_nghi", "mo_ta")}
    g["ma_can_ho"] = g["ma_can_ho"].upper()
    loi = {}
    if not MA_CAN.match(g["ma_can_ho"]):
        loi["ma_can_ho"] = "Mã căn dạng CH-xxx (chữ in hoa hoặc số), ví dụ CH-405"
    if not g["so_can_ho"]:
        loi["so_can_ho"] = "Nhập số căn"
    if g["toa_nha"] not in ds_toa(tk):
        loi["toa_nha"] = "Chọn tòa trong phạm vi quản lý"
    tang = _so(f.get("tang"))
    if tang is None or not 0 <= tang <= 99:
        loi["tang"] = "Tầng là số nguyên từ 0 đến 99"
    dt = _so(f.get("dien_tich"), float)
    if dt is None or not 0 < dt <= 1000:
        loi["dien_tich"] = "Diện tích là số lớn hơn 0 (m²)"
    gia = _so(f.get("gia_niem_yet"))
    if gia is None or gia <= 0:
        loi["gia_niem_yet"] = "Giá niêm yết là số nguyên lớn hơn 0 (đồng/tháng)"
    g.update(tang=tang, dien_tich=dt, gia_niem_yet=gia)
    return g, loi


def them_can_ho(conn: sqlite3.Connection, tk, f: dict) -> int:
    yeu_cau_quan_ly(tk)
    g, loi = _kiem_tra_can(f, tk)
    if not loi and conn.execute("SELECT 1 FROM can_ho WHERE ma_can_ho=?", (g["ma_can_ho"],)).fetchone():
        loi["ma_can_ho"] = "Mã căn đã tồn tại"
    if loi:
        raise LoiNhapLieu(loi)
    return conn.execute("""INSERT INTO can_ho(ma_can_ho, so_can_ho, toa_nha, tang, dien_tich, gia_niem_yet, trang_thai,
                           loai, tien_nghi, mo_ta, anh) VALUES (?,?,?,?,?,?, 'Trong', ?,?,?, 'can_ho/mac_dinh.svg')""",
                        (g["ma_can_ho"], g["so_can_ho"], g["toa_nha"], g["tang"], g["dien_tich"], g["gia_niem_yet"],
                         g["loai"] or None, g["tien_nghi"] or None, g["mo_ta"] or None)).lastrowid


def lay_can_ho(conn, tk, can_ho_id: int) -> dict:
    yeu_cau_quan_ly(tk)
    kiem_tra_can_ho(conn, tk, can_ho_id)
    ch = dict(conn.execute("SELECT * FROM can_ho WHERE id=?", (can_ho_id,)).fetchone())
    ch["co_lich_su"] = bool(conn.execute("""SELECT 1 FROM hop_dong WHERE can_ho_id=? UNION SELECT 1 FROM yeu_cau_thue WHERE can_ho_id=?
                                            UNION SELECT 1 FROM yeu_cau_sua_chua WHERE can_ho_id=?""",
                                         (can_ho_id, can_ho_id, can_ho_id)).fetchone())
    return ch


def sua_can_ho(conn: sqlite3.Connection, tk, can_ho_id: int, f: dict) -> None:
    """Sửa thông tin mô tả và giá niêm yết. Mã căn và tòa chỉ đổi được khi căn chưa có lịch sử giao dịch."""
    ch = lay_can_ho(conn, tk, can_ho_id)
    g, loi = _kiem_tra_can(f, tk)
    if ch["co_lich_su"] and (g["ma_can_ho"] != ch["ma_can_ho"] or g["toa_nha"] != ch["toa_nha"]):
        loi["ma_can_ho"] = "Căn đã có hợp đồng/yêu cầu – không đổi mã căn hoặc tòa"
    elif not loi and conn.execute("SELECT 1 FROM can_ho WHERE ma_can_ho=? AND id!=?", (g["ma_can_ho"], can_ho_id)).fetchone():
        loi["ma_can_ho"] = "Mã căn đã tồn tại"
    if loi:
        raise LoiNhapLieu(loi)
    conn.execute("""UPDATE can_ho SET ma_can_ho=?, so_can_ho=?, toa_nha=?, tang=?, dien_tich=?, gia_niem_yet=?,
                    loai=?, tien_nghi=?, mo_ta=? WHERE id=?""",
                 (g["ma_can_ho"], g["so_can_ho"], g["toa_nha"], g["tang"], g["dien_tich"], g["gia_niem_yet"],
                  g["loai"] or None, g["tien_nghi"] or None, g["mo_ta"] or None, can_ho_id))


def xoa_can_ho(conn: sqlite3.Connection, tk, can_ho_id: int) -> None:
    """Chỉ xóa căn nhập nhầm: chưa từng có hợp đồng, yêu cầu xem, yêu cầu sửa chữa, chỉ số điện nước."""
    ch = lay_can_ho(conn, tk, can_ho_id)
    if ch["co_lich_su"] or conn.execute("SELECT 1 FROM chi_so_dien_nuoc WHERE can_ho_id=?", (can_ho_id,)).fetchone():
        raise LoiNghiepVu("Căn đã có lịch sử giao dịch – không xóa được (chuyển sang Bảo trì nếu tạm ngừng cho thuê)", "CH-04")
    conn.execute("DELETE FROM can_ho WHERE id=?", (can_ho_id,))


def lay_khach(conn, tk, kh_id: int) -> dict:
    yeu_cau_quan_ly(tk)
    dk, ts = sql_toa(tk)
    kh = conn.execute(f"""SELECT k.* FROM khach_thue k WHERE k.id=? AND EXISTS (
                            SELECT 1 FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id WHERE h.khach_thue_id=k.id AND {dk})""",
                      (kh_id, *ts)).fetchone()
    if kh is None:
        from . import KhongCoQuyen
        raise KhongCoQuyen("Khách thuê ngoài phạm vi quản lý")
    kh = dict(kh)
    kh["hop_dong"] = [dict(r) for r in conn.execute(f"""SELECT h.id, h.ma_hop_dong, h.trang_thai, h.ngay_bat_dau, h.ngay_ket_thuc, c.ma_can_ho
                       FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id WHERE h.khach_thue_id=? AND {dk} ORDER BY h.id DESC""",
                                                    (kh_id, *ts))]
    return kh


def sua_khach(conn: sqlite3.Connection, tk, kh_id: int, f: dict) -> None:
    """Cập nhật liên lạc và giấy tờ. Hợp đồng đã ký giữ nguyên thông tin Bên B tại thời điểm ký."""
    lay_khach(conn, tk, kh_id)
    g = {k: (f.get(k) or "").strip() for k in ("ho_ten", "so_giay_to", "ngay_cap", "noi_cap", "so_dien_thoai", "email", "dia_chi", "ngay_sinh")}
    loi = {}
    if len(g["ho_ten"]) < 2:
        loi["ho_ten"] = "Nhập họ tên đầy đủ"
    if not SO_GIAY_TO.match(g["so_giay_to"]):
        loi["so_giay_to"] = "CMND 9 số hoặc CCCD 12 số (giữ số 0 ở đầu)"
    elif conn.execute("SELECT 1 FROM khach_thue WHERE so_giay_to=? AND id!=?", (g["so_giay_to"], kh_id)).fetchone():
        loi["so_giay_to"] = "Số giấy tờ đã thuộc khách khác"
    if not SDT.match(g["so_dien_thoai"]):
        loi["so_dien_thoai"] = "Số điện thoại gồm 10 chữ số, bắt đầu bằng 0"
    if g["email"] and not EMAIL.match(g["email"]):
        loi["email"] = "Email không hợp lệ"
    if len(g["dia_chi"]) < 5:
        loi["dia_chi"] = "Nhập địa chỉ thường trú"
    if loi:
        raise LoiNhapLieu(loi)
    conn.execute("""UPDATE khach_thue SET ho_ten=?, so_giay_to=?, ngay_cap=?, noi_cap=?, so_dien_thoai=?, email=?, dia_chi=?,
                    ngay_sinh=? WHERE id=?""",
                 (g["ho_ten"], g["so_giay_to"], g["ngay_cap"] or None, g["noi_cap"] or None, g["so_dien_thoai"],
                  g["email"] or None, g["dia_chi"], g["ngay_sinh"] or None, kh_id))
