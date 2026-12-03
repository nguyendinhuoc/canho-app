"""UC-DN-01 / UC-HDA-01: ghi chỉ số điện nước, cấu hình phí theo hợp đồng/kỳ, lập hóa đơn tháng (QD-01..QD-08).

Lõi nghiệp vụ do Bùi Phương Minh xây dựng (nhánh feature/finance), được tích hợp với luồng thuê căn:
- phạm vi nhiều tòa của người quản lý (kiem_tra_can_ho / sql_toa);
- trạng thái hợp đồng Nhap/ChoKy/HieuLuc/DaKetThuc/DaHuy – chỉ hợp đồng đã ký (HieuLuc, DaKetThuc) được lập hóa đơn;
- khi kỳ chưa có cấu hình phí, dùng đơn giá đã thỏa thuận trong hợp đồng (bảng phi_hop_dong) và ghi lại
  nguồn 'TheoHopDong' cùng người lập – không tự gán giá mẫu.
Mọi hàm ghi dùng BEGIN IMMEDIATE / COMMIT / ROLLBACK; quyền được kiểm tra ở tầng service.
"""
import calendar
import re
from datetime import date, timedelta
from decimal import Decimal

from . import LoiNghiepVu
from .phan_quyen import kiem_tra_can_ho, yeu_cau_quan_ly
from .tinh_phi import LoiTinhPhi, _chi_so, _tien, tinh_phi_ky

DA_KY = ("HieuLuc", "DaKetThuc")


def ky_bien(ky):
    """Ngày đầu và ngày cuối của kỳ MM/YYYY."""
    if not isinstance(ky, str) or not re.fullmatch(r"(?:0[1-9]|1[0-2])/\d{4}", ky):
        raise LoiNghiepVu("Kỳ phải ở dạng MM/YYYY", "DN-01")
    thang, nam = map(int, ky.split("/"))
    if not 1 <= nam <= 9999:
        raise LoiNghiepVu("Năm không hợp lệ", "DN-01")
    return date(nam, thang, 1), date(nam, thang, calendar.monthrange(nam, thang)[1])


def _ngay(ngay, ten):
    if not isinstance(ngay, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ngay):
        raise LoiNghiepVu(f"{ten} phải theo YYYY-MM-DD", "DL")
    try:
        return date.fromisoformat(ngay)
    except ValueError as e:
        raise LoiNghiepVu(f"{ten} không hợp lệ", "DL") from e


def _so(gia_tri, ten, *, duong=False):
    try:
        return int(_tien(gia_tri, ten, duong=duong))
    except LoiTinhPhi as e:
        raise LoiNghiepVu(str(e), "DL") from e


def _chiso(gia_tri, ten):
    try:
        return _chi_so(gia_tri, ten)
    except LoiTinhPhi as e:
        raise LoiNghiepVu(str(e), "DN-02") from e


def _bat_dau(conn):
    if conn.in_transaction:
        raise RuntimeError("Kết nối phải ở chế độ autocommit (isolation_level=None)")
    conn.execute("BEGIN IMMEDIATE")


def _so_luu(d: Decimal):
    """Lưu số nguyên dưới dạng INTEGER để hiển thị gọn; số lẻ giữ REAL."""
    return int(d) if d == d.to_integral_value() else float(d)


def ghi_chi_so(conn, tk, *, can_ho_id, ky, dien_cu, dien_moi, nuoc_cu, nuoc_moi,
               ngay_ghi, ghi_chu="", xac_nhan_cung_cong_to=False, cho_phep_sua=False):
    """Ghi một cặp điện + nước cho mỗi căn hộ/kỳ; kiểm tra nối tiếp với kỳ trước.

    cho_phep_sua=True: sửa chỉ số đã ghi khi kỳ đó chưa lập hóa đơn (sửa lỗi nhập). Sau khi lập hóa đơn,
    trigger trg_chi_so_khoa_sua chặn mọi thay đổi.
    """
    yeu_cau_quan_ly(tk)
    dau, cuoi = ky_bien(ky)
    if _ngay(ngay_ghi, "Ngày chốt chỉ số") != cuoi:
        raise LoiNghiepVu("Theo QD-01, ngày chốt chỉ số phải là ngày cuối kỳ", "QD-01")
    if not xac_nhan_cung_cong_to:
        raise LoiNghiepVu("Cần xác nhận chỉ số trên cùng công tơ; nếu thay công tơ phải đối chiếu thủ công", "QD-02")
    dc, dm, nc, nm = (_chiso(dien_cu, "Điện cũ"), _chiso(dien_moi, "Điện mới"),
                      _chiso(nuoc_cu, "Nước cũ"), _chiso(nuoc_moi, "Nước mới"))
    if dm < dc or nm < nc:
        raise LoiNghiepVu("Chỉ số mới không được nhỏ hơn chỉ số cũ", "DN-02")
    ghi_chu = (ghi_chu or "").strip()
    _bat_dau(conn)
    try:
        can_ho_id = int(can_ho_id)
        kiem_tra_can_ho(conn, tk, can_ho_id)
        da_co = conn.execute("SELECT id FROM chi_so_dien_nuoc WHERE can_ho_id=? AND ky=?", (can_ho_id, ky)).fetchone()
        if da_co and not cho_phep_sua:
            raise LoiNghiepVu("Đã có chỉ số cho căn hộ và kỳ này", "DN-02")
        if conn.execute("""SELECT 1 FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id
                           WHERE h.can_ho_id=? AND hd.ky=?""", (can_ho_id, ky)).fetchone():
            raise LoiNghiepVu("Kỳ này đã lập hóa đơn – không sửa chỉ số", "DN-01")
        ky_truoc = (dau - timedelta(days=1)).strftime("%m/%Y")
        hang_truoc = conn.execute("SELECT dien_moi, nuoc_moi FROM chi_so_dien_nuoc WHERE can_ho_id=? AND ky=?",
                                  (can_ho_id, ky_truoc)).fetchone()
        lich_su = conn.execute("SELECT 1 FROM chi_so_dien_nuoc WHERE can_ho_id=? AND ky!=?", (can_ho_id, ky)).fetchone()
        if hang_truoc is not None:
            if dc != Decimal(str(hang_truoc["dien_moi"])) or nc != Decimal(str(hang_truoc["nuoc_moi"])):
                raise LoiNghiepVu(f"Chỉ số cũ phải bằng chỉ số mới của kỳ trước ({ky_truoc}: điện "
                                  f"{hang_truoc['dien_moi']:g}, nước {hang_truoc['nuoc_moi']:g}); "
                                  "không tự suy đoán thay công tơ", "QD-02")
        elif lich_su:
            raise LoiNghiepVu("Thiếu chỉ số kỳ liền trước hoặc đang nhập ngược kỳ; cần đối chiếu trước", "QD-02")
        elif not ghi_chu:
            raise LoiNghiepVu("Kỳ đầu phải ghi chú căn cứ chỉ số bàn giao", "QD-02")
        gia_tri = (_so_luu(dc), _so_luu(dm), _so_luu(nc), _so_luu(nm), ngay_ghi, tk["id"], ghi_chu or None)
        if da_co:
            conn.execute("""UPDATE chi_so_dien_nuoc SET dien_cu=?, dien_moi=?, nuoc_cu=?, nuoc_moi=?, ngay_ghi=?,
                            nguoi_ghi=?, ghi_chu=? WHERE id=?""", (*gia_tri, da_co["id"]))
            kq = da_co["id"]
        else:
            kq = conn.execute("""INSERT INTO chi_so_dien_nuoc
                (can_ho_id, ky, dien_cu, dien_moi, nuoc_cu, nuoc_moi, ngay_ghi, nguoi_ghi, ghi_chu)
                VALUES (?,?,?,?,?,?,?,?,?)""", (can_ho_id, ky, *gia_tri)).lastrowid
        conn.execute("COMMIT")
        return kq
    except Exception:
        conn.execute("ROLLBACK")
        raise


def _chen_cau_hinh(conn, tk, hop_dong_id, ky, d, n, p, nguon):
    if conn.execute("SELECT 1 FROM cau_hinh_phi_ky WHERE hop_dong_id=? AND ky=?", (hop_dong_id, ky)).fetchone():
        raise LoiNghiepVu("Đã có cấu hình phí của hợp đồng/kỳ; không tự ghi đè", "QD-03")
    return conn.execute("""INSERT INTO cau_hinh_phi_ky
         (hop_dong_id, ky, don_gia_dien, don_gia_nuoc, phi_dich_vu, nguon, nguoi_xac_nhan)
         VALUES (?,?,?,?,?,?,?)""", (hop_dong_id, ky, d, n, p, nguon, tk["id"])).lastrowid


def ghi_cau_hinh_phi(conn, tk, *, hop_dong_id, ky, don_gia_dien, don_gia_nuoc, phi_dich_vu):
    """Đơn giá riêng cho một hợp đồng/kỳ (ví dụ giá điện thay đổi giữa hợp đồng); không ghi đè."""
    yeu_cau_quan_ly(tk)
    ky_bien(ky)
    d = _so(don_gia_dien, "Đơn giá điện")
    n = _so(don_gia_nuoc, "Đơn giá nước")
    p = _so(phi_dich_vu, "Phí dịch vụ")
    _bat_dau(conn)
    try:
        hop = conn.execute("SELECT can_ho_id, trang_thai FROM hop_dong WHERE id=?", (hop_dong_id,)).fetchone()
        if hop is None:
            raise LoiNghiepVu("Không tìm thấy hợp đồng", "HD-01")
        kiem_tra_can_ho(conn, tk, hop["can_ho_id"])
        if hop["trang_thai"] not in DA_KY:
            raise LoiNghiepVu("Chỉ cấu hình phí cho hợp đồng đã ký", "HD-01")
        kq = _chen_cau_hinh(conn, tk, hop_dong_id, ky, d, n, p, "NhapTay")
        conn.execute("COMMIT")
        return kq
    except Exception:
        conn.execute("ROLLBACK")
        raise


def _phi_theo_hop_dong(conn, hop_dong_id):
    """Đơn giá đã thỏa thuận trong hợp đồng: điện, nước, tổng phí cố định/tháng và tên các khoản phí cố định."""
    phi = conn.execute("SELECT loai, ten, don_gia FROM phi_hop_dong WHERE hop_dong_id=? ORDER BY id", (hop_dong_id,)).fetchall()
    if not phi:
        return None
    d = next((r["don_gia"] for r in phi if r["loai"] == "Dien"), 0)
    n = next((r["don_gia"] for r in phi if r["loai"] == "Nuoc"), 0)
    co_dinh = [r for r in phi if r["loai"] == "CoDinh"]
    return d, n, sum(r["don_gia"] for r in co_dinh), [r["ten"] for r in co_dinh]


def lap_hoa_don(conn, tk, *, hop_dong_id, ky, ngay_lap):
    """Phát hành hóa đơn và nguồn bất biến trong một giao dịch; không sửa hóa đơn cũ.

    Tiền thuê và phí dịch vụ tính theo số ngày thuê trong kỳ (QD-05); điện, nước theo chỉ số (QD-04);
    làm tròn đến đồng (QD-07). Mỗi căn hộ chỉ một hóa đơn/kỳ (QD-06).
    """
    yeu_cau_quan_ly(tk)
    dau, cuoi = ky_bien(ky)
    ngay = _ngay(ngay_lap, "Ngày lập")
    thang_sau = cuoi + timedelta(days=1)
    if ngay < thang_sau:
        raise LoiNghiepVu("Chỉ được lập hóa đơn từ ngày 01 tháng sau kỳ", "QD-01")
    if ngay > date.today():
        raise LoiNghiepVu("Ngày lập hóa đơn không được ở tương lai", "QD-01")
    _bat_dau(conn)
    try:
        hop = conn.execute("""SELECT h.*, c.ma_can_ho, c.so_can_ho FROM hop_dong h
            JOIN can_ho c ON c.id=h.can_ho_id WHERE h.id=?""", (hop_dong_id,)).fetchone()
        if hop is None or hop["trang_thai"] not in DA_KY:
            raise LoiNghiepVu("Hợp đồng chưa tồn tại hoặc chưa được ký", "HDA-01")
        kiem_tra_can_ho(conn, tk, hop["can_ho_id"])
        bd = max(dau, _ngay(hop["ngay_bat_dau"], "Ngày bắt đầu hợp đồng"))
        kt_hd = _ngay(hop["ngay_ket_thuc"], "Ngày kết thúc hợp đồng")
        kt_tt = conn.execute("SELECT ngay_thuc_te FROM ket_thuc_hop_dong WHERE hop_dong_id=?", (hop_dong_id,)).fetchone()
        if kt_tt:
            kt_hd = min(kt_hd, _ngay(kt_tt[0], "Ngày kết thúc thực tế"))
        kt = min(cuoi, kt_hd)
        if bd > kt:
            raise LoiNghiepVu("Hợp đồng không phát sinh thuê trong kỳ", "QD-06")
        if conn.execute("""SELECT COUNT(*) FROM hop_dong h WHERE h.can_ho_id=? AND h.id!=? AND h.trang_thai IN ('HieuLuc','DaKetThuc')
                           AND h.ngay_bat_dau<=? AND COALESCE((SELECT k.ngay_thuc_te FROM ket_thuc_hop_dong k
                                                              WHERE k.hop_dong_id=h.id), h.ngay_ket_thuc)>=?""",
                        (hop["can_ho_id"], hop_dong_id, cuoi.isoformat(), dau.isoformat())).fetchone()[0]:
            raise LoiNghiepVu("Có nhiều hợp đồng phát sinh trên cùng căn hộ/kỳ; chặn phân bổ tự động", "QD-06")
        if conn.execute("""SELECT 1 FROM hoa_don hd JOIN hop_dong h ON h.id=hd.hop_dong_id
                           WHERE h.can_ho_id=? AND hd.ky=?""", (hop["can_ho_id"], ky)).fetchone():
            raise LoiNghiepVu("Căn hộ đã có hóa đơn trong kỳ", "HDA-01")
        chi_so = conn.execute("SELECT * FROM chi_so_dien_nuoc WHERE can_ho_id=? AND ky=?", (hop["can_ho_id"], ky)).fetchone()
        gia = conn.execute("SELECT * FROM cau_hinh_phi_ky WHERE hop_dong_id=? AND ky=?", (hop_dong_id, ky)).fetchone()
        theo_hd = _phi_theo_hop_dong(conn, hop_dong_id)
        if gia is None and chi_so is not None and theo_hd is not None:
            # Đơn giá đã thỏa thuận và ký trong hợp đồng – ghi lại làm cấu hình phí của kỳ để đối soát
            gia_id = _chen_cau_hinh(conn, tk, hop_dong_id, ky, *theo_hd[:3], "TheoHopDong")
            gia = conn.execute("SELECT * FROM cau_hinh_phi_ky WHERE id=?", (gia_id,)).fetchone()
        if chi_so is None or gia is None:
            raise LoiNghiepVu("Chưa đủ chỉ số điện nước hoặc cấu hình phí của kỳ", "HDA-01")
        try:
            so = tinh_phi_ky(ky=ky, dien_cu=f"{chi_so['dien_cu']:g}", dien_moi=f"{chi_so['dien_moi']:g}",
                             nuoc_cu=f"{chi_so['nuoc_cu']:g}", nuoc_moi=f"{chi_so['nuoc_moi']:g}",
                             don_gia_dien=gia["don_gia_dien"], don_gia_nuoc=gia["don_gia_nuoc"],
                             gia_thue=hop["gia_thue"], phi_dich_vu=gia["phi_dich_vu"],
                             tu_ngay=bd.isoformat(), den_ngay=kt.isoformat())
        except LoiTinhPhi as e:
            raise LoiNghiepVu(str(e), "HDA-01") from e
        if so["tong_tien"] <= 0:
            raise LoiNghiepVu("Hóa đơn phải có số tiền dương", "HDA-01")
        han_ngay = min(int(hop["han_thanh_toan"]), calendar.monthrange(thang_sau.year, thang_sau.month)[1])
        han = date(thang_sau.year, thang_sau.month, han_ngay).isoformat()
        ma = f"HDN-{dau:%Y%m}-{hop['so_can_ho']}"
        hoa_don_id = conn.execute("""INSERT INTO hoa_don
            (ma_hoa_don, hop_dong_id, ky, ngay_lap, han_thanh_toan, tong_tien, trang_thai)
            VALUES (?,?,?,?,?,?,'ChuaThanhToan')""", (ma, hop_dong_id, ky, ngay.isoformat(), han, so["tong_tien"])).lastrowid
        ty_le = so["so_ngay_thue"] / so["so_ngay_thang"]
        ghi_chu_ngay = "" if ty_le == 1 else f" ({so['so_ngay_thue']}/{so['so_ngay_thang']} ngày)"
        ten_dv = ", ".join(theo_hd[3]) if theo_hd and theo_hd[3] and gia["nguon"] == "TheoHopDong" else "Phí dịch vụ"
        for ten, luong, don_gia, mo_ta in (
            ("TienThue", ty_le, hop["gia_thue"], "Tiền thuê" + ghi_chu_ngay),
            ("Dien", float(Decimal(so["dien_tieu_thu"])), gia["don_gia_dien"], "Tiền điện"),
            ("Nuoc", float(Decimal(so["nuoc_tieu_thu"])), gia["don_gia_nuoc"], "Tiền nước"),
            ("DichVuKhac", ty_le, gia["phi_dich_vu"], ten_dv + ghi_chu_ngay),
        ):
            conn.execute("""INSERT INTO chi_tiet_hoa_don (hoa_don_id, khoan_muc, so_luong, don_gia, thanh_tien, mo_ta)
                            VALUES (?,?,?,?,?,?)""", (hoa_don_id, ten, luong, don_gia, so["khoan"][ten], mo_ta))
        conn.execute("""INSERT INTO nguon_lap_hoa_don
            (hoa_don_id, chi_so_id, cau_hinh_phi_id, tu_ngay, den_ngay, so_ngay_thue, so_ngay_thang)
            VALUES (?,?,?,?,?,?,?)""", (hoa_don_id, chi_so["id"], gia["id"], so["tu_ngay"], so["den_ngay"],
                                       so["so_ngay_thue"], so["so_ngay_thang"]))
        conn.execute("COMMIT")
        return {"id": hoa_don_id, "ma_hoa_don": ma, "ky": ky, **so}
    except Exception:
        conn.execute("ROLLBACK")
        raise
