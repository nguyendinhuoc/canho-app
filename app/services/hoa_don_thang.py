"""Hóa đơn hằng tháng gồm tiền phòng + tiền điện: xem trước → lưu nháp → phát hành (gửi thông báo cho khách).

- Điện tiêu thụ = chỉ số cuối kỳ − chỉ số đầu kỳ; tiền điện = kWh × đơn giá; tổng = tiền phòng + tiền điện.
- Tiền phòng lấy theo giá thuê của hợp đồng đang hiệu lực; giá thuê, chỉ số, đơn giá đã dùng lưu ngay trên hóa đơn.
- Từ chối: chỉ số cuối < đầu, số âm, hợp đồng không hiệu lực/ngoài phạm vi, hóa đơn trùng hợp đồng trong cùng kỳ.
- Hóa đơn nháp chỉ người quản lý thấy, sửa/xóa được; đã phát hành thì khóa (trigger m003) và khách mới thấy.
"""
import sqlite3
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import LoiNghiepVu, LoiNhapLieu, thong_bao
from .cho_thue import _ngay, _so, xem_hop_dong
from .phan_quyen import sql_toa, yeu_cau_quan_ly
from ..db import now

TRANG_THAI_PHAT_HANH = {"Nhap": "Nháp", "DaPhatHanh": "Đã phát hành"}


def chuan_ky(ky: str) -> str | None:
    """Nhận 'MM/YYYY' hoặc 'YYYY-MM' (ô chọn tháng) → 'MM/YYYY'."""
    ky = (ky or "").strip()
    try:
        if len(ky) == 7 and ky[4] == "-":
            return f"{int(ky[5:]):02d}/{int(ky[:4])}" if 1 <= int(ky[5:]) <= 12 else None
        if len(ky) == 7 and ky[2] == "/":
            return ky if 1 <= int(ky[:2]) <= 12 and int(ky[3:]) > 2000 else None
    except ValueError:
        return None
    return None


def _so_thuc(gia_tri):
    try:
        return float(str(gia_tri).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def hop_dong_lap_duoc(conn, tk) -> list:
    """Khách đang thuê (hợp đồng hiệu lực) thuộc các tòa trong phạm vi."""
    yeu_cau_quan_ly(tk)
    dk, ts = sql_toa(tk)
    return [dict(r) for r in conn.execute(f"""SELECT h.id, h.ma_hop_dong, h.gia_thue, c.ma_can_ho, c.toa_nha, k.ma_khach, k.ho_ten
                                             FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id JOIN khach_thue k ON k.id=h.khach_thue_id
                                             WHERE h.trang_thai='HieuLuc' AND {dk} ORDER BY c.ma_can_ho""", ts)]


def goi_y(conn, tk, hop_dong_id: int) -> dict:
    """Gợi ý chỉ số đầu kỳ = chỉ số cuối kỳ của hóa đơn gần nhất của phòng; đơn giá điện theo hợp đồng."""
    hd = xem_hop_dong(conn, tk, hop_dong_id)
    truoc = conn.execute("""SELECT hd.chi_so_dien_cuoi, hd.ky FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id
                            WHERE h.can_ho_id=? AND hd.chi_so_dien_cuoi IS NOT NULL
                            ORDER BY substr(hd.ky,4)||substr(hd.ky,1,2) DESC LIMIT 1""", (hd["can_ho_id"],)).fetchone()
    if truoc is None:                                   # dữ liệu cũ: chỉ số trong bảng điện nước
        cs = conn.execute("SELECT dien_moi AS chi_so_dien_cuoi, ky FROM chi_so_dien_nuoc WHERE can_ho_id=? ORDER BY ky_so DESC LIMIT 1",
                          (hd["can_ho_id"],)).fetchone()
        truoc = cs
    dien = next((p["don_gia"] for p in hd["phi"] if p["loai"] == "Dien"), 3_800)
    return {"hop_dong": hd, "chi_so_dau": truoc["chi_so_dien_cuoi"] if truoc else None, "ky_truoc": truoc["ky"] if truoc else None,
            "don_gia_dien": dien}


def tinh(gia_thue: int, chi_so_dau, chi_so_cuoi, don_gia_dien) -> dict:
    dau, cuoi, dg = _so_thuc(chi_so_dau), _so_thuc(chi_so_cuoi), _so(don_gia_dien)
    loi = {}
    if dau is None or dau < 0:
        loi["chi_so_dau"] = "Chỉ số đầu kỳ phải là số không âm"
    if cuoi is None or cuoi < 0:
        loi["chi_so_cuoi"] = "Chỉ số cuối kỳ phải là số không âm"
    elif dau is not None and cuoi < dau:
        loi["chi_so_cuoi"] = "Chỉ số cuối kỳ không được nhỏ hơn chỉ số đầu kỳ"
    if dg is None or dg < 0:
        loi["don_gia_dien"] = "Đơn giá điện phải là số nguyên không âm"
    if loi:
        raise LoiNhapLieu(loi)
    kwh = Decimal(str(cuoi)) - Decimal(str(dau))
    tien_dien = int((kwh * dg).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {"chi_so_dau": dau, "chi_so_cuoi": cuoi, "kwh": float(kwh), "don_gia_dien": dg, "tien_phong": gia_thue,
            "tien_dien": tien_dien, "tong": gia_thue + tien_dien}


def xem_truoc(conn, tk, f: dict) -> dict:
    """Bảng tính trước khi lưu. f: hop_dong_id, ky, chi_so_dau, chi_so_cuoi, don_gia_dien, han_thanh_toan."""
    hd_id = _so(f.get("hop_dong_id"))
    if not hd_id:
        raise LoiNhapLieu({"hop_dong_id": "Chọn khách đang thuê"})
    hd = xem_hop_dong(conn, tk, hd_id)
    loi = {}
    if hd["trang_thai"] != "HieuLuc":
        loi["hop_dong_id"] = "Chỉ lập hóa đơn cho hợp đồng đang hiệu lực"
    ky = chuan_ky(f.get("ky"))
    if not ky:
        loi["ky"] = "Chọn kỳ hóa đơn"
    han = _ngay(f.get("han_thanh_toan"))
    if not han:
        loi["han_thanh_toan"] = "Chọn hạn thanh toán"
    try:
        bt = tinh(hd["gia_thue"], f.get("chi_so_dau"), f.get("chi_so_cuoi"), f.get("don_gia_dien"))
    except LoiNhapLieu as e:
        loi.update(e.loi)
        bt = None
    if loi:
        raise LoiNhapLieu(loi)
    return {**bt, "hop_dong": hd, "ky": ky, "han_thanh_toan": han.isoformat(),
            "ma_hoa_don": f"HDN-{ky[3:]}{ky[:2]}-{hd['ma_can_ho']}", "noi_dung_ck": f"PSE {ky[3:]}{ky[:2]} {hd['ma_can_ho'].replace('-', '')}"}


def _ghi_dong(conn, hoa_don_id: int, bt: dict) -> None:
    conn.execute("""INSERT INTO chi_tiet_hoa_don(hoa_don_id, khoan_muc, so_luong, don_gia, thanh_tien, mo_ta)
                    VALUES (?, 'TienThue', 1, ?, ?, 'Tiền phòng')""", (hoa_don_id, bt["tien_phong"], bt["tien_phong"]))
    conn.execute("""INSERT INTO chi_tiet_hoa_don(hoa_don_id, khoan_muc, so_luong, don_gia, thanh_tien, mo_ta)
                    VALUES (?, 'Dien', ?, ?, ?, ?)""",
                 (hoa_don_id, bt["kwh"], bt["don_gia_dien"], bt["tien_dien"],
                  f"Tiền điện ({bt['chi_so_cuoi']:g} − {bt['chi_so_dau']:g} kWh)"))


def luu_nhap(conn: sqlite3.Connection, tk, f: dict, hoa_don_id: int | None = None) -> int:
    """Tạo hoặc cập nhật hóa đơn nháp. Một hợp đồng chỉ có một hóa đơn trong một kỳ."""
    bt = xem_truoc(conn, tk, f)
    hd = bt["hop_dong"]
    conn.execute("BEGIN IMMEDIATE")
    try:
        trung = conn.execute("SELECT id, ma_hoa_don FROM hoa_don WHERE hop_dong_id=? AND ky=? AND id IS NOT ?",
                             (hd["id"], bt["ky"], hoa_don_id)).fetchone()
        if trung:
            raise LoiNghiepVu(f"Hợp đồng {hd['ma_hop_dong']} đã có hóa đơn {trung['ma_hoa_don']} kỳ {bt['ky']}", "EX-TC-06")
        if hoa_don_id:
            cu = conn.execute("SELECT * FROM hoa_don WHERE id=?", (hoa_don_id,)).fetchone()
            if cu is None or cu["trang_thai_phat_hanh"] != "Nhap" or cu["hop_dong_id"] != hd["id"]:
                raise LoiNghiepVu("Chỉ sửa được hóa đơn nháp của chính hợp đồng này", "HDA-02")
            conn.execute("DELETE FROM chi_tiet_hoa_don WHERE hoa_don_id=?", (hoa_don_id,))
            conn.execute("""UPDATE hoa_don SET ky=?, ma_hoa_don=?, ngay_lap=?, han_thanh_toan=?, tong_tien=?, chi_so_dien_dau=?,
                            chi_so_dien_cuoi=?, don_gia_dien=?, gia_thue_ap_dung=?, noi_dung_ck=? WHERE id=?""",
                         (bt["ky"], bt["ma_hoa_don"], date.today().isoformat(), bt["han_thanh_toan"], bt["tong"], bt["chi_so_dau"],
                          bt["chi_so_cuoi"], bt["don_gia_dien"], bt["tien_phong"], bt["noi_dung_ck"], hoa_don_id))
        else:
            hoa_don_id = conn.execute("""INSERT INTO hoa_don(ma_hoa_don, hop_dong_id, ky, ngay_lap, han_thanh_toan, tong_tien,
                                         trang_thai_phat_hanh, chi_so_dien_dau, chi_so_dien_cuoi, don_gia_dien, gia_thue_ap_dung,
                                         noi_dung_ck) VALUES (?,?,?,?,?,?, 'Nhap', ?,?,?,?,?)""",
                                      (bt["ma_hoa_don"], hd["id"], bt["ky"], date.today().isoformat(), bt["han_thanh_toan"], bt["tong"],
                                       bt["chi_so_dau"], bt["chi_so_cuoi"], bt["don_gia_dien"], bt["tien_phong"],
                                       bt["noi_dung_ck"])).lastrowid
        _ghi_dong(conn, hoa_don_id, bt)
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        raise LoiNghiepVu(f"Không lưu được hóa đơn: {e}", "HDA-01")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return hoa_don_id


def _hoa_don_quan_ly(conn, tk, hoa_don_id):
    from .phan_quyen import kiem_tra_hoa_don
    yeu_cau_quan_ly(tk)
    return kiem_tra_hoa_don(conn, tk, hoa_don_id)


def xoa_nhap(conn, tk, hoa_don_id: int) -> None:
    h = _hoa_don_quan_ly(conn, tk, hoa_don_id)
    if h["trang_thai_phat_hanh"] != "Nhap":
        raise LoiNghiepVu("Hóa đơn đã phát hành không xóa được", "HDA-02")
    conn.execute("DELETE FROM hoa_don WHERE id=? AND trang_thai_phat_hanh='Nhap'", (hoa_don_id,))


def phat_hanh(conn: sqlite3.Connection, tk, hoa_don_id: int, lien_ket: str | None = None) -> bool:
    """Phát hành và gửi thông báo trên cổng khách. Bấm lặp lại không tạo thông báo thứ hai. Trả về True nếu vừa phát hành."""
    h = _hoa_don_quan_ly(conn, tk, hoa_don_id)
    if h["trang_thai_phat_hanh"] == "DaPhatHanh":
        return False
    conn.execute("BEGIN IMMEDIATE")
    try:
        n = conn.execute("""UPDATE hoa_don SET trang_thai_phat_hanh='DaPhatHanh', ngay_phat_hanh=?, nguoi_phat_hanh=?
                            WHERE id=? AND trang_thai_phat_hanh='Nhap'""", (date.today().isoformat(), tk["id"], hoa_don_id)).rowcount
        if n == 1:
            hd = conn.execute("SELECT * FROM hoa_don WHERE id=?", (hoa_don_id,)).fetchone()
            kh = conn.execute("SELECT k.id, k.ho_ten, k.email FROM khach_thue k JOIN hop_dong h ON h.khach_thue_id=k.id WHERE h.id=?",
                              (hd["hop_dong_id"],)).fetchone()
            thong_bao.tao(conn, loai="HoaDon", khach_thue_id=kh["id"], hoa_don_id=hoa_don_id, nguoi_nhan=kh["ho_ten"],
                          dia_chi_nhan=kh["email"], tieu_de=f"Hóa đơn {hd['ma_hoa_don']} kỳ {hd['ky']}",
                          noi_dung=f"Hóa đơn kỳ {hd['ky']}: tổng phải trả {hd['tong_tien']:,} đ, hạn thanh toán "
                                   f"{date.fromisoformat(hd['han_thanh_toan']):%d/%m/%Y}. Mở mục Hóa đơn và bấm “Thanh toán” để lấy mã QR."
                                   .replace(",", "."), lien_ket=lien_ket, nguoi_tao=tk["id"])
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return n == 1


def trang_thai_hien_thi(h: dict, hom_nay: str | None = None) -> str:
    """Nhap / ChuaThanhToan / MotPhan / DaThanhToan / QuaHan (còn nợ và đã qua hạn)."""
    if h.get("trang_thai_phat_hanh") == "Nhap":
        return "Nhap"
    if h["trang_thai"] != "DaThanhToan" and h["han_thanh_toan"] < (hom_nay or date.today().isoformat()):
        return "QuaHan"
    return h["trang_thai"]


def han_mac_dinh() -> str:
    return (date.today() + timedelta(days=7)).isoformat()
