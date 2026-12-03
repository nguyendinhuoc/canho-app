"""Tổng quan việc cần làm và dashboard báo cáo – tính trực tiếp từ dữ liệu, trong phạm vi tòa nhà của người quản lý."""
import sqlite3
from datetime import date, timedelta

from .dien_nuoc import ky_so
from .phan_quyen import ds_toa, sql_toa, yeu_cau_quan_ly

SAP_HET_HAN_NGAY = 60


def viec_can_lam(conn: sqlite3.Connection, tk) -> dict:
    yeu_cau_quan_ly(tk)
    hom_nay = date.today()
    dk, ts = sql_toa(tk)
    q = lambda sql, *a: [dict(r) for r in conn.execute(sql.format(dk=dk), (*ts, *a))]
    return {
        "hen_xem": q("""SELECT y.*, c.ma_can_ho FROM yeu_cau_thue y JOIN can_ho c ON c.id=y.can_ho_id
                        WHERE {dk} AND y.trang_thai IN ('ChoXacNhan','DaHenLich') ORDER BY COALESCE(y.lich_hen, y.thoi_gian_muon)"""),
        "cho_ky": q("""SELECT h.*, c.ma_can_ho FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id
                       WHERE {dk} AND h.trang_thai IN ('Nhap','ChoKy') ORDER BY h.trang_thai DESC, h.id"""),
        "sap_het_han": q("""SELECT h.*, c.ma_can_ho, k.ho_ten FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id
                            JOIN khach_thue k ON k.id=h.khach_thue_id
                            WHERE {dk} AND h.trang_thai='HieuLuc' AND h.ngay_ket_thuc <= ? ORDER BY h.ngay_ket_thuc""",
                         (hom_nay + timedelta(days=SAP_HET_HAN_NGAY)).isoformat()),
        "qua_han": q("""SELECT hd.*, c.ma_can_ho, hd.tong_tien - COALESCE((SELECT SUM(so_tien) FROM thanh_toan t WHERE t.hoa_don_id=hd.id),0) AS cong_no
                        FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                        WHERE {dk} AND hd.trang_thai!='DaThanhToan' AND hd.han_thanh_toan < ? ORDER BY hd.han_thanh_toan""",
                     hom_nay.isoformat()),
        "chuyen_khoan": q("""SELECT b.*, hd.ma_hoa_don, c.ma_can_ho FROM bao_chuyen_khoan b JOIN hoa_don hd ON hd.id=b.hoa_don_id
                             JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                             WHERE {dk} AND b.trang_thai='ChoXacNhan' ORDER BY b.id"""),
        "sua_chua": q("""SELECT y.*, c.ma_can_ho FROM yeu_cau_sua_chua y JOIN can_ho c ON c.id=y.can_ho_id
                         WHERE {dk} AND y.trang_thai NOT IN ('HoanThanh','TuChoi','DaHuy')
                         ORDER BY CASE y.muc_uu_tien WHEN 'Gap' THEN 0 ELSE 1 END, y.ngay_gui"""),
    }


def _thang(ky_s: int, lui: int) -> int:
    nam, thang = divmod(ky_s, 100)
    t = nam * 12 + thang - 1 - lui
    return (t // 12) * 100 + t % 12 + 1


def dashboard(conn: sqlite3.Connection, tk, toa: str = "", ky: str = "") -> dict:
    yeu_cau_quan_ly(tk)
    if toa and toa not in ds_toa(tk):
        toa = ""
    dk, ts = sql_toa(tk, toa=toa)
    if not ky:
        r = conn.execute(f"""SELECT MAX(substr(hd.ky,4)||substr(hd.ky,1,2)) FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id
                             JOIN can_ho c ON c.id=h.can_ho_id WHERE {dk}""", ts).fetchone()[0]
        ky = f"{r[4:]}/{r[:4]}" if r else f"{date.today().month:02d}/{date.today().year}"
    s = ky_so(ky)
    thang_iso = f"{s // 100}-{s % 100:02d}"

    # Căn hộ: số liệu hiện tại (không phụ thuộc kỳ)
    dem = {k: 0 for k in ("Trong", "DangThue", "DangGiu", "DangSuaChua")}
    for r in conn.execute(f"SELECT c.trang_thai, COUNT(*) FROM can_ho c WHERE {dk} GROUP BY c.trang_thai", ts):
        dem[r[0]] = r[1]
    tong_can = sum(dem.values())

    # Tài chính theo kỳ
    hd_ky = conn.execute(f"""SELECT COALESCE(SUM(hd.tong_tien),0),
                             COALESCE(SUM((SELECT COALESCE(SUM(so_tien),0) FROM thanh_toan t WHERE t.hoa_don_id=hd.id)),0)
                             FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                             WHERE {dk} AND hd.ky=?""", (*ts, ky)).fetchone()
    thu_trong_thang = conn.execute(f"""SELECT COALESCE(SUM(t.so_tien),0) FROM thanh_toan t JOIN hoa_don hd ON hd.id=t.hoa_don_id
                                      JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                                      WHERE {dk} AND substr(t.ngay_thanh_toan,1,7)=?""", (*ts, thang_iso)).fetchone()[0]

    # Biểu đồ 6 tháng: hóa đơn theo kỳ và tiền thu theo tháng thanh toán. Kéo tới tháng có thanh toán gần nhất
    # (không quá hôm nay) để thấy tiền thu của hóa đơn kỳ đã chọn, vì hóa đơn kỳ N thường được thu ở tháng N+1.
    tt_cuoi = conn.execute(f"""SELECT MAX(substr(t.ngay_thanh_toan,1,4)||substr(t.ngay_thanh_toan,6,2)) FROM thanh_toan t
                               JOIN hoa_don hd ON hd.id=t.hoa_don_id JOIN hop_dong h ON h.id=hd.hop_dong_id
                               JOIN can_ho c ON c.id=h.can_ho_id WHERE {dk}""", ts).fetchone()[0]
    cuoi = max(s, min(int(tt_cuoi or 0), _thang(s, -1)))
    chuoi = []
    for lui in range(5, -1, -1):
        m = _thang(cuoi, lui)
        k = f"{m % 100:02d}/{m // 100}"
        p = conn.execute(f"""SELECT COALESCE(SUM(hd.tong_tien),0) FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id
                             JOIN can_ho c ON c.id=h.can_ho_id WHERE {dk} AND hd.ky=?""", (*ts, k)).fetchone()[0]
        t = conn.execute(f"""SELECT COALESCE(SUM(t.so_tien),0) FROM thanh_toan t JOIN hoa_don hd ON hd.id=t.hoa_don_id
                             JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                             WHERE {dk} AND substr(t.ngay_thanh_toan,1,7)=?""", (*ts, f"{m // 100}-{m % 100:02d}")).fetchone()[0]
        chuoi.append({"ky": k, "hoa_don": p, "thuc_thu": t})

    cong_no = [dict(r) for r in conn.execute(f"""
        SELECT hd.id, hd.ma_hoa_don, hd.ky, hd.han_thanh_toan, hd.tong_tien, c.ma_can_ho, c.toa_nha, k.ho_ten,
               hd.tong_tien - COALESCE((SELECT SUM(so_tien) FROM thanh_toan t WHERE t.hoa_don_id=hd.id),0) AS cong_no
        FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id JOIN khach_thue k ON k.id=h.khach_thue_id
        WHERE {dk} AND hd.trang_thai!='DaThanhToan' ORDER BY hd.han_thanh_toan, c.ma_can_ho""", ts)]
    hom_nay = date.today().isoformat()
    for r in cong_no:
        r["qua_han"] = r["han_thanh_toan"] < hom_nay
    return {
        "toa": toa, "ky": ky, "ds_toa": ds_toa(tk), "hom_nay": date.today(),
        "dem": dem, "tong_can": tong_can,
        "lap_day": round(dem["DangThue"] * 100 / tong_can, 1) if tong_can else 0,
        "hoa_don_ky": hd_ky[0], "da_thu_ky": hd_ky[1], "cong_no_ky": hd_ky[0] - hd_ky[1],
        "thu_trong_thang": thu_trong_thang,
        "cong_no_tong": sum(r["cong_no"] for r in cong_no),
        "chuoi": chuoi, "bang_cong_no": cong_no,
    }
