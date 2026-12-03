"""Bảng điện nước theo kỳ cho người quản lý. Ghi chỉ số, cấu hình phí, lập hóa đơn: xem dien_nuoc_hoa_don.py."""
import re
import sqlite3
from datetime import date

from . import LoiNghiepVu, LoiNhapLieu
from .phan_quyen import sql_toa, yeu_cau_quan_ly


KY = re.compile(r"^(0[1-9]|1[0-2])/(\d{4})$")


def ky_so(ky: str) -> int:
    m = KY.match(ky or "")
    if not m:
        raise LoiNhapLieu({"ky": "Kỳ có dạng MM/YYYY, ví dụ 11/2026"})
    return int(m.group(2)) * 100 + int(m.group(1))


def ky_truoc(ky: str) -> str:
    s = ky_so(ky)
    nam, thang = divmod(s, 100)
    return f"12/{nam - 1}" if thang == 1 else f"{thang - 1:02d}/{nam}"


def ky_hien_tai() -> str:
    """Kỳ cần ghi chỉ số: tháng vừa kết thúc."""
    d = date.today()
    return f"12/{d.year - 1}" if d.month == 1 else f"{d.month - 1:02d}/{d.year}"


def danh_sach(conn: sqlite3.Connection, tk, ky: str) -> list:
    """Các căn đang thuê trong phạm vi, kèm chỉ số kỳ này, chỉ số kỳ trước (để gợi ý số cũ) và hóa đơn kỳ (nếu đã lập)."""
    yeu_cau_quan_ly(tk)
    s = ky_so(ky)
    dk, ts = sql_toa(tk)
    rows = conn.execute(f"""SELECT c.id AS can_ho_id, c.ma_can_ho, c.toa_nha, h.id AS hop_dong_id, h.ma_hop_dong,
            k.ho_ten, cs.id AS cs_id, cs.dien_cu, cs.dien_moi, cs.nuoc_cu, cs.nuoc_moi,
            (SELECT dien_moi FROM chi_so_dien_nuoc p WHERE p.can_ho_id=c.id AND p.ky_so < ? ORDER BY p.ky_so DESC LIMIT 1) AS dien_truoc,
            (SELECT nuoc_moi FROM chi_so_dien_nuoc p WHERE p.can_ho_id=c.id AND p.ky_so < ? ORDER BY p.ky_so DESC LIMIT 1) AS nuoc_truoc,
            cs.ghi_chu, hd.id AS hoa_don_id, hd.ma_hoa_don,
            (SELECT 1 FROM chi_so_dien_nuoc p WHERE p.can_ho_id=c.id AND p.ky_so < ?) AS co_lich_su
        FROM can_ho c JOIN hop_dong h ON h.can_ho_id=c.id AND h.trang_thai='HieuLuc' JOIN khach_thue k ON k.id=h.khach_thue_id
        LEFT JOIN chi_so_dien_nuoc cs ON cs.can_ho_id=c.id AND cs.ky=?
        LEFT JOIN hoa_don hd ON hd.hop_dong_id=h.id AND hd.ky=?
        WHERE {dk} AND h.ngay_bat_dau <= ? ORDER BY c.ma_can_ho""", (s, s, s, ky, ky, *ts, ngay_cuoi_ky(ky))).fetchall()
    return [dict(r) for r in rows]


def ngay_cuoi_ky(ky: str) -> str:
    from .dien_nuoc_hoa_don import ky_bien
    return ky_bien(ky)[1].isoformat()
