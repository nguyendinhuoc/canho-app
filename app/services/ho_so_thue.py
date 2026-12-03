"""Luồng thuê của bộ dữ liệu CNPM-PSE.G202: kết quả xem phòng → hồ sơ thuê (mã truy cập riêng) → đồng ý điều khoản
→ PDF hợp đồng (Chờ ký) → quản lý xác nhận đã ký (cho_thue.xac_nhan_da_ky) → khách Đang thuê, phòng Đã cho thuê.

Quy tắc:
- Chỉ kết quả “Đã xem – đồng ý thuê” mới mở hồ sơ. Lịch chưa xem, đã hủy hoặc khách không thuê không lập hợp đồng.
- Form hồ sơ chỉ mở được bằng mã truy cập ngẫu nhiên (~190 bit) gắn với đúng hồ sơ quản lý đã cho phép.
- Giá thuê, số tháng cọc, tiền cọc lấy từ dữ liệu phòng tại thời điểm lập hợp đồng và lưu trên hợp đồng.
- Gửi đồng ý nhiều lần không tạo trùng hợp đồng (ràng buộc duy nhất hop_dong.ho_so_thue_id).
- Trạng thái thu cọc tách riêng: đồng ý điều khoản hay xác nhận ký đều không tự ghi “đã thu cọc”.
"""
import calendar
import re
import secrets
import sqlite3
from datetime import date, timedelta

from . import KhongCoQuyen, LoiNghiepVu, LoiNhapLieu
from . import thong_bao
from .cho_thue import SDT, SO_GIAY_TO, _ngay, _so, ghi_lich_su, kiem_tra_trung_thoi_gian, lay_hop_dong, xem_hop_dong
from .hop_dong_pdf import PHIEN_BAN_DIEU_KHOAN, ghi_pdf
from .phan_quyen import trong_pham_vi, yeu_cau_quan_ly
from ..db import now
from ..migrate import BEN_A_MAC_DINH

TRANG_THAI_HO_SO = {"ChoDien": "Chờ khách điền", "DaDien": "Đã điền – chờ đồng ý điều khoản", "DaDongY": "Đã đồng ý điều khoản",
                    "DaXacNhanKy": "Đã xác nhận ký", "DaHuy": "Đã hủy"}
TRANG_THAI_COC = {"ChuaThu": "Chưa thu cọc", "DaThu": "Đã thu cọc", None: "Chưa theo dõi"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DON_GIA_DIEN_MAC_DINH = 3_800


def ma_tiep_theo(conn, bang: str, cot: str, tien_to: str, do_dai: int = 2) -> str:
    """KH09, LX09, HS09, HD09… – lấy số lớn nhất theo mẫu tiền tố + chữ số."""
    so = [int(r[0][len(tien_to):]) for r in conn.execute(f"SELECT {cot} FROM {bang} WHERE {cot} LIKE ?", (tien_to + "%",))
          if r[0] and r[0][len(tien_to):].isdigit()]
    return f"{tien_to}{(max(so) if so else 0) + 1:0{do_dai}d}"


def cong_thang(d: date, so_thang: int) -> date:
    thang = d.month - 1 + so_thang
    nam, thang = d.year + thang // 12, thang % 12 + 1
    return date(nam, thang, min(d.day, calendar.monthrange(nam, thang)[1]))


def ngay_ket_thuc(bat_dau: date, so_thang: int) -> date:
    return cong_thang(bat_dau, so_thang) - timedelta(days=1)


def thong_tin_phong(conn, can_ho_id: int) -> dict:
    ch = conn.execute("""SELECT c.*, t.ten AS ten_toa, t.dia_chi AS dia_chi_toa, lp.ten AS ten_loai
                         FROM can_ho c JOIN toa_nha t ON t.ma=c.toa_nha LEFT JOIN loai_phong lp ON lp.ma=c.ma_loai
                         WHERE c.id=?""", (can_ho_id,)).fetchone()
    kq = dict(ch)
    kq["so_thang_coc"] = kq["so_thang_coc"] or 1
    kq["tien_coc"] = kq["gia_niem_yet"] * kq["so_thang_coc"]
    kq["link_maps"] = thong_bao.link_maps(kq["dia_chi_toa"])
    return kq


# ----------------------------------------------------------------- Quản lý ghi kết quả xem phòng
KET_QUA_XEM = {"DongYThue": "Đã xem – đồng ý thuê", "KhongThue": "Đã xem – không thuê", "DaHuy": "Đã hủy"}


def ghi_ket_qua_xem(conn: sqlite3.Connection, tk, yc_id: int, ket_qua: str, ly_do: str = "", duong_dan_ho_so=None) -> int | None:
    """Trả về id hồ sơ khi khách đồng ý thuê. `duong_dan_ho_so(ma_truy_cap)` tạo link đưa vào thông báo."""
    from .cho_thue import _yeu_cau_trong_pham_vi, huy_yeu_cau
    yc = _yeu_cau_trong_pham_vi(conn, tk, yc_id)
    if ket_qua not in KET_QUA_XEM:
        raise LoiNhapLieu({"ket_qua": "Chọn kết quả xem phòng"})
    if ket_qua == "DaHuy":
        huy_yeu_cau(conn, tk, yc_id, ly_do or "Khách hủy lịch xem")
        return None
    if yc["trang_thai"] == "DongYThue" and ket_qua == "DongYThue":
        return conn.execute("SELECT id FROM ho_so_thue WHERE yeu_cau_thue_id=?", (yc_id,)).fetchone()[0]   # bấm lặp lại
    if yc["trang_thai"] != "DaHenLich":
        raise LoiNghiepVu("Chỉ ghi kết quả cho lịch xem đã được xác nhận và chưa có kết quả", "CT-02")
    conn.execute("BEGIN IMMEDIATE")
    try:
        if conn.execute("SELECT trang_thai FROM yeu_cau_thue WHERE id=?", (yc_id,)).fetchone()[0] != "DaHenLich":
            raise LoiNghiepVu("Lịch xem vừa được cập nhật bởi người khác", "CT-02")
        hs_id = None
        if ket_qua == "KhongThue":
            conn.execute("""UPDATE yeu_cau_thue SET trang_thai='KhongThue', ly_do_huy=?, thoi_diem_ket_qua=?, nguoi_ghi_ket_qua=?
                            WHERE id=?""", ((ly_do or "").strip() or None, now(), tk["id"], yc_id))
        else:
            if conn.execute("SELECT trang_thai FROM can_ho WHERE id=?", (yc["can_ho_id"],)).fetchone()[0] != "Trong":
                raise LoiNghiepVu("Phòng không còn trống – không mở hồ sơ thuê cho lịch này", "CT-03")
            khach_id = yc["khach_thue_id"] or _tao_khach(conn, yc["ho_ten"], yc["so_dien_thoai"], yc["email"])
            ma_truy_cap = secrets.token_urlsafe(24)
            hs_id = conn.execute("""INSERT INTO ho_so_thue(ma_ho_so, yeu_cau_thue_id, khach_thue_id, can_ho_id, ma_truy_cap, ho_ten,
                                    so_dien_thoai, email, nguoi_cho_phep, ngay_tao) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                                 (ma_tiep_theo(conn, "ho_so_thue", "ma_ho_so", "HS"), yc_id, khach_id, yc["can_ho_id"], ma_truy_cap,
                                  yc["ho_ten"], yc["so_dien_thoai"], yc["email"], tk["id"], now())).lastrowid
            conn.execute("""UPDATE yeu_cau_thue SET trang_thai='DongYThue', khach_thue_id=?, thoi_diem_ket_qua=?, nguoi_ghi_ket_qua=?
                            WHERE id=?""", (khach_id, now(), tk["id"], yc_id))
            lien_ket = duong_dan_ho_so(ma_truy_cap) if duong_dan_ho_so else f"/ho-so/{ma_truy_cap}"
            thong_bao.tao(conn, loai="HoSo", yeu_cau_thue_id=yc_id, khach_thue_id=khach_id, nguoi_nhan=yc["ho_ten"],
                          dia_chi_nhan=yc["email"] or yc["so_dien_thoai"], tieu_de=f"Mời điền hồ sơ thuê phòng {yc['ma_can_ho']}",
                          noi_dung=f"Cảm ơn bạn đã xem phòng {yc['ma_can_ho']}. Mời bạn điền hồ sơ thuê, đọc điều khoản và xác nhận "
                                   f"tại đường dẫn riêng: {lien_ket}", lien_ket=lien_ket, nguoi_tao=tk["id"])
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return hs_id


def _tao_khach(conn, ho_ten, sdt, email) -> int:
    return conn.execute("INSERT INTO khach_thue(ma_khach, ho_ten, so_dien_thoai, email, trang_thai) VALUES (?,?,?,?, 'ChuaThue')",
                        (ma_tiep_theo(conn, "khach_thue", "ma_khach", "KH"), ho_ten, sdt, email)).lastrowid


# ----------------------------------------------------------------- Khách điền hồ sơ qua mã truy cập
def lay_ho_so(conn: sqlite3.Connection, ma_truy_cap: str) -> dict | None:
    if not ma_truy_cap or not re.fullmatch(r"[A-Za-z0-9_-]{24,64}", ma_truy_cap):
        return None
    hs = conn.execute("""SELECT hs.*, y.ma_lich, y.ma_tra_cuu, y.lich_hen, k.ma_khach FROM ho_so_thue hs
                         JOIN yeu_cau_thue y ON y.id=hs.yeu_cau_thue_id JOIN khach_thue k ON k.id=hs.khach_thue_id
                         WHERE hs.ma_truy_cap=?""", (ma_truy_cap,)).fetchone()
    if hs is None:
        return None
    kq = dict(hs)
    kq["phong"] = thong_tin_phong(conn, hs["can_ho_id"])
    kq["hop_dong"] = lay_hop_dong(conn, hs["hop_dong_id"]) if hs["hop_dong_id"] else None
    if kq["hop_dong"]:                       # đã lập hợp đồng: hiển thị giá/cọc đã chốt trên hợp đồng
        kq["phong"].update(gia_niem_yet=kq["hop_dong"]["gia_thue"], so_thang_coc=kq["hop_dong"]["so_thang_coc"],
                           tien_coc=kq["hop_dong"]["tien_coc"])
    return kq


def kiem_tra_ho_so(f: dict) -> tuple[dict, dict]:
    g = {k: ("" if f.get(k) is None else str(f.get(k))).strip() for k in ("ho_ten", "ngay_sinh", "so_giay_to", "ngay_cap", "noi_cap", "dia_chi",
                                                "so_dien_thoai", "email", "so_nguoi_o", "ngay_bat_dau", "thoi_han_thang")}
    g["so_dien_thoai"] = re.sub(r"[\s.]", "", g["so_dien_thoai"])
    loi, hom_nay = {}, date.today()
    if len(g["ho_ten"]) < 2:
        loi["ho_ten"] = "Nhập họ tên đầy đủ"
    ns = _ngay(g["ngay_sinh"])
    if not ns:
        loi["ngay_sinh"] = "Chọn ngày sinh"
    elif cong_thang(ns, 18 * 12) > hom_nay:
        loi["ngay_sinh"] = "Người đứng tên hợp đồng phải đủ 18 tuổi"
    if not SO_GIAY_TO.match(g["so_giay_to"]):
        loi["so_giay_to"] = "CMND 9 chữ số hoặc CCCD 12 chữ số (giữ nguyên số 0 ở đầu)"
    nc = _ngay(g["ngay_cap"])
    if not nc:
        loi["ngay_cap"] = "Chọn ngày cấp"
    elif nc > hom_nay or (ns and nc < ns):
        loi["ngay_cap"] = "Ngày cấp không hợp lệ"
    if not g["noi_cap"]:
        loi["noi_cap"] = "Nhập nơi cấp"
    if len(g["dia_chi"]) < 5:
        loi["dia_chi"] = "Nhập địa chỉ thường trú"
    if not SDT.match(g["so_dien_thoai"]):
        loi["so_dien_thoai"] = "Số điện thoại gồm 10 chữ số, bắt đầu bằng 0"
    if not EMAIL.match(g["email"]):
        loi["email"] = "Email không hợp lệ"
    so_nguoi = _so(g["so_nguoi_o"])
    if not so_nguoi or not 1 <= so_nguoi <= 10:
        loi["so_nguoi_o"] = "Số người ở từ 1 đến 10"
    bd = _ngay(g["ngay_bat_dau"])
    if not bd:
        loi["ngay_bat_dau"] = "Chọn ngày bắt đầu thuê"
    elif bd < hom_nay:
        loi["ngay_bat_dau"] = "Ngày bắt đầu không được trước hôm nay"
    th = _so(g["thoi_han_thang"])
    if not th or not 1 <= th <= 60:
        loi["thoi_han_thang"] = "Thời hạn thuê từ 1 đến 60 tháng"
    g.update(so_nguoi_o=so_nguoi, thoi_han_thang=th)
    return g, loi


def luu_ho_so(conn: sqlite3.Connection, ma_truy_cap: str, f: dict) -> dict:
    hs = lay_ho_so(conn, ma_truy_cap)
    if hs is None:
        raise LoiNghiepVu("Đường dẫn hồ sơ không đúng hoặc đã hết hiệu lực", "HS-01")
    if hs["trang_thai"] not in ("ChoDien", "DaDien"):
        raise LoiNghiepVu("Hồ sơ đã đồng ý điều khoản – không sửa được nữa", "HS-02")
    g, loi = kiem_tra_ho_so(f)
    if loi:
        raise LoiNhapLieu(loi)
    conn.execute("""UPDATE ho_so_thue SET ho_ten=?, ngay_sinh=?, so_giay_to=?, ngay_cap=?, noi_cap=?, dia_chi=?, so_dien_thoai=?,
                    email=?, so_nguoi_o=?, ngay_bat_dau=?, thoi_han_thang=?, trang_thai='DaDien'
                    WHERE id=? AND trang_thai IN ('ChoDien','DaDien')""",
                 (g["ho_ten"], g["ngay_sinh"], g["so_giay_to"], g["ngay_cap"], g["noi_cap"], g["dia_chi"], g["so_dien_thoai"],
                  g["email"], g["so_nguoi_o"], g["ngay_bat_dau"], g["thoi_han_thang"], hs["id"]))
    return lay_ho_so(conn, ma_truy_cap)


def dong_y_dieu_khoan(conn: sqlite3.Connection, ma_truy_cap: str, dong_y: bool, phien_ban: str, instance_path: str) -> int:
    """Khách tích “Tôi đồng ý…” và gửi: kiểm tra lại dữ liệu, lưu phiên bản điều khoản + thời điểm đồng ý,
    lập hợp đồng Chờ ký, tạo PDF. Gửi lặp lại trả về hợp đồng đã lập. Trả về id hợp đồng."""
    hs = lay_ho_so(conn, ma_truy_cap)
    if hs is None:
        raise LoiNghiepVu("Đường dẫn hồ sơ không đúng hoặc đã hết hiệu lực", "HS-01")
    if hs["hop_dong_id"]:
        return hs["hop_dong_id"]
    if hs["trang_thai"] != "DaDien":
        raise LoiNghiepVu("Hãy điền và lưu hồ sơ trước khi xác nhận điều khoản", "HS-03")
    if not dong_y:
        raise LoiNhapLieu({"dong_y": "Bạn cần tích chọn “Tôi đồng ý với các điều khoản của hợp đồng”"})
    if phien_ban != PHIEN_BAN_DIEU_KHOAN:
        raise LoiNghiepVu("Điều khoản đã được cập nhật – vui lòng tải lại trang và đọc bản mới", "HS-04")
    g, loi = kiem_tra_ho_so(hs)                       # kiểm tra lại ở máy chủ, không tin dữ liệu đã lưu từ trước
    if loi:
        raise LoiNhapLieu(loi)
    ph = hs["phong"]
    bd = date.fromisoformat(g["ngay_bat_dau"])
    kt = ngay_ket_thuc(bd, g["thoi_han_thang"])
    thoi_diem = now()
    conn.execute("BEGIN IMMEDIATE")
    try:
        hien = conn.execute("SELECT trang_thai, hop_dong_id FROM ho_so_thue WHERE id=?", (hs["id"],)).fetchone()
        if hien["hop_dong_id"]:
            conn.execute("COMMIT")
            return hien["hop_dong_id"]
        if conn.execute("SELECT trang_thai FROM can_ho WHERE id=?", (ph["id"],)).fetchone()[0] != "Trong":
            raise LoiNghiepVu("Phòng vừa được giữ hoặc cho thuê – vui lòng liên hệ người quản lý", "CT-03")
        kiem_tra_trung_thoi_gian(conn, ph["id"], bd.isoformat(), kt.isoformat())
        ma = ma_tiep_theo(conn, "hop_dong", "ma_hop_dong", "HD")
        hd_id = conn.execute("""INSERT INTO hop_dong(ma_hop_dong, can_ho_id, khach_thue_id, ngay_lap, ngay_bat_dau, ngay_ket_thuc,
                                gia_thue, tien_coc, so_thang_coc, han_thanh_toan, trang_thai, ben_a_ten, ben_a_so_giay_to, ben_a_dia_chi,
                                ben_a_dien_thoai, dia_chi_can_ho, ben_b_ho_ten, ben_b_so_giay_to, ben_b_ngay_cap, ben_b_noi_cap,
                                ben_b_dia_chi, ben_b_dien_thoai, ben_b_ngay_sinh, ben_b_email, so_nguoi_o, yeu_cau_thue_id,
                                ho_so_thue_id, dieu_khoan_phien_ban, thoi_diem_dong_y, trang_thai_coc, ten_pdf)
                                VALUES (?,?,?,?,?,?,?,?,?,5,'ChoKy',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ChuaThu',?)""",
                             (ma, ph["id"], hs["khach_thue_id"], date.today().isoformat(), bd.isoformat(), kt.isoformat(),
                              ph["gia_niem_yet"], ph["tien_coc"], ph["so_thang_coc"], *BEN_A_MAC_DINH,
                              f"Phòng {ph['ma_can_ho']}, {ph['ten_toa']}, {ph['dia_chi_toa']}", g["ho_ten"], g["so_giay_to"],
                              g["ngay_cap"], g["noi_cap"], g["dia_chi"], g["so_dien_thoai"], g["ngay_sinh"], g["email"],
                              g["so_nguoi_o"], hs["yeu_cau_thue_id"], hs["id"], phien_ban, thoi_diem,
                              f"HopDong_{ma}_{ph['ma_can_ho']}.pdf")).lastrowid
        conn.execute("INSERT INTO phi_hop_dong(hop_dong_id, loai, ten, don_gia, don_vi) VALUES (?, 'Dien', 'Tiền điện', ?, 'kWh')",
                     (hd_id, DON_GIA_DIEN_MAC_DINH))
        conn.execute("UPDATE can_ho SET trang_thai='DangGiu' WHERE id=?", (ph["id"],))
        conn.execute("UPDATE yeu_cau_thue SET trang_thai='ChoKy', hop_dong_id=? WHERE id=?", (hd_id, hs["yeu_cau_thue_id"]))
        conn.execute("""UPDATE ho_so_thue SET trang_thai='DaDongY', dieu_khoan_phien_ban=?, thoi_diem_dong_y=?, hop_dong_id=?
                        WHERE id=?""", (phien_ban, thoi_diem, hd_id, hs["id"]))
        conn.execute("UPDATE khach_thue SET ho_ten=?, so_dien_thoai=?, email=? WHERE id=?",
                     (g["ho_ten"], g["so_dien_thoai"], g["email"], hs["khach_thue_id"]))
        ghi_lich_su(conn, hd_id, "Tao", None, "ChoKy", f"Khách đồng ý điều khoản {phien_ban} qua hồ sơ {hs['ma_ho_so']}",
                    kt_moi=kt.isoformat())
        ten, sha = ghi_pdf(lay_hop_dong(conn, hd_id), instance_path)
        conn.execute("UPDATE hop_dong SET sha256_pdf=?, thoi_diem_tao_pdf=? WHERE id=?", (sha, now(), hd_id))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        raise LoiNghiepVu(f"Không lập được hợp đồng: {e}", "CT-04")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return hd_id


# ----------------------------------------------------------------- Tiền cọc (tách khỏi trạng thái ký và hóa đơn)
def ghi_nhan_thu_coc(conn: sqlite3.Connection, tk, hd_id: int, ngay: str) -> None:
    yeu_cau_quan_ly(tk)
    hd = xem_hop_dong(conn, tk, hd_id)
    if hd["trang_thai"] not in ("ChoKy", "HieuLuc"):
        raise LoiNghiepVu("Chỉ ghi nhận cọc cho hợp đồng chờ ký hoặc đang hiệu lực", "COC-01")
    if hd["trang_thai_coc"] == "DaThu":
        return
    d = _ngay(ngay)
    if not d or d > date.today():
        raise LoiNhapLieu({"ngay_thu_coc": "Ngày thu cọc không hợp lệ"})
    conn.execute("UPDATE hop_dong SET trang_thai_coc='DaThu', ngay_thu_coc=?, nguoi_ghi_coc=? WHERE id=? AND COALESCE(trang_thai_coc,'ChuaThu')='ChuaThu'",
                 (d.isoformat(), tk["id"], hd_id))


def kiem_tra_tai_pdf(conn, tk, hd_id: int) -> dict:
    """Quyền tải PDF cho người đã đăng nhập: quản lý đúng tòa hoặc khách của hợp đồng."""
    hd = lay_hop_dong(conn, hd_id)
    if hd is None or not hd.get("ten_pdf"):
        raise KhongCoQuyen("Không có PDF hợp đồng")
    if tk is not None and tk["vai_tro"] == "QuanLy" and trong_pham_vi(tk, hd["toa_nha"]):
        return hd
    if tk is not None and tk["vai_tro"] == "KhachThue" and hd["khach_thue_id"] == tk["khach_thue_id"]:
        return hd
    raise KhongCoQuyen("Không có quyền tải hợp đồng này")
