"""Chức năng người quản lý: yêu cầu thuê căn, căn hộ, khách thuê, hợp đồng, điện nước, chuyển khoản, dashboard."""
import functools
from datetime import date

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from ..db import get_db
from ..services import LoiNghiepVu, LoiNhapLieu, bao_cao, cho_thue, dien_nuoc, finance
from ..services import dien_nuoc_hoa_don as dnhd
from ..services import ho_so, ho_so_thue, hoa_don_thang, thong_bao
from ..services.phan_quyen import ds_toa, sql_toa, yeu_cau_quan_ly
from .auth import can_dang_nhap

bp = Blueprint("quan_ly", __name__, url_prefix="/quan-ly")


def chi_quan_ly(view):
    @can_dang_nhap
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        yeu_cau_quan_ly(g.tk)              # khách thuê → 403
        return view(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------- Yêu cầu thuê căn
@bp.route("/yeu-cau-thue")
@chi_quan_ly
def yeu_cau_thue():
    loc = request.args.get("trang_thai", "mo")
    return render_template("ql_yeu_cau_ds.html", ds=cho_thue.danh_sach_yeu_cau(get_db(), g.tk, loc), loc=loc)


@bp.route("/yeu-cau-thue/<int:yc_id>")
@chi_quan_ly
def chi_tiet_yeu_cau(yc_id):
    conn = get_db()
    yc = cho_thue.lay_yeu_cau(conn, g.tk, yc_id)
    hs = conn.execute("SELECT * FROM ho_so_thue WHERE yeu_cau_thue_id=?", (yc_id,)).fetchone()
    return render_template("ql_yeu_cau_ct.html", yc=yc, loi={}, ho_so=hs, ds_thong_bao=thong_bao.cua_yeu_cau(conn, yc_id),
                           link_maps=thong_bao.link_maps(yc["can_ho"]["dia_chi_toa"]))


@bp.route("/yeu-cau-thue/<int:yc_id>/ket-qua", methods=("POST",))
@chi_quan_ly
def ket_qua_xem(yc_id):
    kq = request.form.get("ket_qua", "")
    try:
        ho_so_thue.ghi_ket_qua_xem(get_db(), g.tk, yc_id, kq, request.form.get("ly_do", ""),
                                   duong_dan_ho_so=lambda ma: url_for("cong_khai.ho_so", ma=ma, _external=True))
        flash({"DongYThue": "Đã ghi nhận khách đồng ý thuê và mở hồ sơ. Link điền hồ sơ đã lưu trong thông báo gửi khách.",
               "KhongThue": "Đã ghi nhận khách không thuê.", "DaHuy": "Đã hủy lịch xem."}.get(kq, "Đã lưu."), "ok")
    except LoiNhapLieu as e:
        flash(next(iter(e.loi.values())), "loi")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.chi_tiet_yeu_cau", yc_id=yc_id))


@bp.route("/thong-bao")
@chi_quan_ly
def thong_bao_ds():
    loai = request.args.get("loai", "")
    return render_template("ql_thong_bao.html", ds=thong_bao.cua_quan_ly(get_db(), g.tk, loai), loai=loai)


@bp.route("/yeu-cau-thue/<int:yc_id>/hen-lich", methods=("POST",))
@chi_quan_ly
def hen_lich(yc_id):
    try:
        cho_thue.hen_lich(get_db(), g.tk, yc_id, request.form.get("lich_hen", ""))
        flash("Đã xác nhận lịch xem. Thông báo có mã phòng, thời gian, địa chỉ và link Google Maps đã được lưu để khách xem "
              "trên trang tra cứu (chưa cấu hình email nên chưa gửi email).", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep if not isinstance(e, LoiNhapLieu) else next(iter(e.loi.values())), "loi")
    return redirect(url_for("quan_ly.chi_tiet_yeu_cau", yc_id=yc_id))


@bp.route("/yeu-cau-thue/<int:yc_id>/chot", methods=("GET", "POST"))
@chi_quan_ly
def chot_can(yc_id):
    conn = get_db()
    yc = cho_thue.lay_yeu_cau(conn, g.tk, yc_id)
    loi = {}
    if request.method == "POST":
        try:
            hd_id = cho_thue.chot_can(conn, g.tk, yc_id, request.form.to_dict())
            flash("Đã chốt căn và giữ chỗ. Gửi mã tra cứu cho khách để điền thông tin Bên B.", "ok")
            return redirect(url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))
        except LoiNhapLieu as e:
            loi = e.loi
            flash(e.thong_diep, "loi")
        except LoiNghiepVu as e:
            flash(e.thong_diep, "loi")
            return redirect(url_for("quan_ly.chi_tiet_yeu_cau", yc_id=yc_id))
        f = request.form.to_dict()
    else:
        ch = yc["can_ho"]
        mau = conn.execute("""SELECT * FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id WHERE c.toa_nha=? AND h.ben_a_ten IS NOT NULL
                              ORDER BY h.id DESC LIMIT 1""", (ch["toa_nha"],)).fetchone()
        f = {"ben_a_ten": mau["ben_a_ten"] if mau else "", "ben_a_so_giay_to": mau["ben_a_so_giay_to"] if mau else "",
             "ben_a_dia_chi": mau["ben_a_dia_chi"] if mau else "", "ben_a_dien_thoai": mau["ben_a_dien_thoai"] if mau else "",
             "dia_chi_can_ho": f"Căn {ch['so_can_ho']}, {ch['ten_toa']}, {ch['dia_chi_toa']}",
             "gia_thue": ch["gia_niem_yet"], "tien_coc": ch["gia_niem_yet"], "han_thanh_toan": 5,
             "phi_Dien": 3800, "phi_Nuoc": 25000, "phi_CoDinh": 150000}
    return render_template("ql_chot_can.html", yc=yc, f=f, loi=loi)


@bp.route("/yeu-cau-thue/<int:yc_id>/huy", methods=("POST",))
@chi_quan_ly
def huy_yeu_cau(yc_id):
    try:
        cho_thue.huy_yeu_cau(get_db(), g.tk, yc_id, request.form.get("ly_do", ""))
        flash("Đã hủy. Nếu căn đang được giữ, căn đã trở lại danh sách căn trống.", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep if not isinstance(e, LoiNhapLieu) else "Nhập lý do hủy", "loi")
    return redirect(url_for("quan_ly.chi_tiet_yeu_cau", yc_id=yc_id))


# ---------------------------------------------------------------- Căn hộ, khách thuê
@bp.route("/can-ho")
@chi_quan_ly
def can_ho():
    a = request.args
    dk, ts = sql_toa(g.tk, toa=a.get("toa", ""))
    sql = f"""SELECT c.*, h.id AS hop_dong_id, h.ma_hop_dong, h.trang_thai AS tt_hd, COALESCE(k.ho_ten, h.ben_b_ho_ten) AS ten_khach
              FROM can_ho c LEFT JOIN hop_dong h ON h.can_ho_id=c.id AND h.trang_thai IN ('Nhap','ChoKy','HieuLuc')
              LEFT JOIN khach_thue k ON k.id=h.khach_thue_id WHERE {dk}"""
    if a.get("trang_thai"):
        sql += " AND c.trang_thai=?"; ts.append(a["trang_thai"])
    ds = get_db().execute(sql + " ORDER BY c.ma_can_ho", ts).fetchall()
    return render_template("ql_can_ho.html", ds=ds, loc=a, ds_toa=ds_toa(g.tk))


@bp.route("/can-ho/<int:can_ho_id>/trang-thai", methods=("POST",))
@chi_quan_ly
def doi_trang_thai_can(can_ho_id):
    try:
        cho_thue.doi_trang_thai_can(get_db(), g.tk, can_ho_id, request.form.get("trang_thai", ""))
        flash("Đã cập nhật trạng thái căn hộ", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.can_ho"))


@bp.route("/can-ho/moi", methods=("GET", "POST"))
@chi_quan_ly
def them_can_ho():
    loi, f = {}, request.form
    if request.method == "POST":
        try:
            ho_so.them_can_ho(get_db(), g.tk, f)
            flash(f"Đã thêm căn {f.get('ma_can_ho', '').strip().upper()} – trạng thái Trống", "ok")
            return redirect(url_for("quan_ly.can_ho"))
        except LoiNhapLieu as e:
            loi = e.loi
            flash("Vui lòng kiểm tra lại các trường được đánh dấu", "loi")
    return render_template("ql_can_ho_form.html", ch=None, f=f, loi=loi, ds_toa=ds_toa(g.tk))


@bp.route("/can-ho/<int:can_ho_id>/sua", methods=("GET", "POST"))
@chi_quan_ly
def sua_can_ho(can_ho_id):
    conn = get_db()
    ch = ho_so.lay_can_ho(conn, g.tk, can_ho_id)
    loi, f = {}, (request.form if request.method == "POST" else ch)
    if request.method == "POST":
        try:
            ho_so.sua_can_ho(conn, g.tk, can_ho_id, request.form)
            flash("Đã lưu thông tin căn hộ", "ok")
            return redirect(url_for("quan_ly.can_ho"))
        except LoiNhapLieu as e:
            loi = e.loi
            flash("Vui lòng kiểm tra lại các trường được đánh dấu", "loi")
    return render_template("ql_can_ho_form.html", ch=ch, f=f, loi=loi, ds_toa=ds_toa(g.tk))


@bp.route("/can-ho/<int:can_ho_id>/xoa", methods=("POST",))
@chi_quan_ly
def xoa_can_ho(can_ho_id):
    try:
        ho_so.xoa_can_ho(get_db(), g.tk, can_ho_id)
        flash("Đã xóa căn hộ", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.can_ho"))


@bp.route("/khach-thue/<int:kh_id>", methods=("GET", "POST"))
@chi_quan_ly
def sua_khach(kh_id):
    conn = get_db()
    kh = ho_so.lay_khach(conn, g.tk, kh_id)
    loi, f = {}, (request.form if request.method == "POST" else kh)
    if request.method == "POST":
        try:
            ho_so.sua_khach(conn, g.tk, kh_id, request.form)
            flash("Đã cập nhật thông tin khách thuê", "ok")
            return redirect(url_for("quan_ly.sua_khach", kh_id=kh_id))
        except LoiNhapLieu as e:
            loi = e.loi
            flash("Vui lòng kiểm tra lại các trường được đánh dấu", "loi")
    return render_template("ql_khach_thue_form.html", kh=kh, f=f, loi=loi)


@bp.route("/khach-thue")
@chi_quan_ly
def khach_thue():
    dk, ts = sql_toa(g.tk)
    ds = get_db().execute(f"""SELECT k.*, t.ten_dang_nhap, t.phai_doi_mat_khau,
            GROUP_CONCAT(CASE WHEN h.trang_thai='HieuLuc' THEN c.ma_can_ho END) AS can_dang_thue,
            MAX(CASE WHEN h.trang_thai='HieuLuc' THEN 1 ELSE 0 END) AS dang_thue
        FROM khach_thue k JOIN hop_dong h ON h.khach_thue_id=k.id JOIN can_ho c ON c.id=h.can_ho_id
        LEFT JOIN tai_khoan t ON t.khach_thue_id=k.id
        WHERE {dk} GROUP BY k.id ORDER BY dang_thue DESC, k.ma_khach""", ts).fetchall()
    return render_template("ql_khach_thue.html", ds=ds)


# ---------------------------------------------------------------- Hợp đồng
@bp.route("/hop-dong")
@chi_quan_ly
def hop_dong():
    loc = request.args.get("trang_thai", "")
    return render_template("ql_hop_dong_ds.html", ds=cho_thue.danh_sach_hop_dong(get_db(), g.tk, loc), loc=loc)


@bp.route("/hop-dong/<int:hd_id>")
@chi_quan_ly
def chi_tiet_hop_dong(hd_id, loi=None, f=None):
    conn = get_db()
    hd = cho_thue.xem_hop_dong(conn, g.tk, hd_id)
    yc = conn.execute("SELECT * FROM yeu_cau_thue WHERE id=?", (hd["yeu_cau_thue_id"],)).fetchone() if hd["yeu_cau_thue_id"] else None
    hoa_don = [r for r in finance.danh_sach_hoa_don(conn, g.tk) if r["ma_hop_dong"] == hd["ma_hop_dong"]]
    ket_thuc = conn.execute("""SELECT k.*, t.ten_dang_nhap FROM ket_thuc_hop_dong k JOIN tai_khoan t ON t.id=k.nguoi_xac_nhan
                               WHERE k.hop_dong_id=?""", (hd_id,)).fetchone()
    return render_template("ql_hop_dong_ct.html", hd=hd, yc=yc, hoa_don=hoa_don, loi=loi or {}, f=f or {},
                           lich_su=cho_thue.lich_su_hop_dong(conn, hd_id), ket_thuc=ket_thuc,
                           nguoi_ky=conn.execute("SELECT ten_dang_nhap, ho_ten FROM tai_khoan WHERE id=?", (hd["nguoi_xac_nhan_ky"],)).fetchone()
                           if hd.get("nguoi_xac_nhan_ky") else None,
                           cong_no=sum(h["cong_no"] for h in hoa_don))


@bp.route("/hop-dong/<int:hd_id>/in")
@chi_quan_ly
def in_hop_dong(hd_id):
    hd = cho_thue.xem_hop_dong(get_db(), g.tk, hd_id)
    return render_template("hop_dong_in.html", hd=hd, quay_lai=url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))


@bp.route("/hop-dong/<int:hd_id>/xac-nhan-ky", methods=("POST",))
@chi_quan_ly
def xac_nhan_ky(hd_id):
    try:
        kq = cho_thue.xac_nhan_da_ky(get_db(), g.tk, hd_id, request.form.get("ngay_ky", ""))
        if kq["da_xac_nhan_truoc"]:
            flash(f"Hợp đồng đã được xác nhận trước đó – không tạo thêm khách thuê hay tài khoản (tài khoản: {kq['ten_dang_nhap']}).", "tin")
        elif kq["mat_khau_tam"]:
            flash(f"Hợp đồng đã có hiệu lực. Đã cấp tài khoản khách thuê: {kq['ten_dang_nhap']} – mật khẩu tạm: {kq['mat_khau_tam']}. "
                  "Mật khẩu chỉ hiển thị một lần; khách phải đổi khi đăng nhập lần đầu.", "ok")
        else:
            flash(f"Hợp đồng đã có hiệu lực. Khách đã có tài khoản {kq['ten_dang_nhap']} – dùng lại tài khoản này.", "ok")
    except LoiNhapLieu as e:
        flash(next(iter(e.loi.values())), "loi")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))


@bp.route("/hop-dong/<int:hd_id>/ket-thuc", methods=("POST",))
@chi_quan_ly
def ket_thuc(hd_id):
    f = request.form
    try:
        cho_thue.ket_thuc_hop_dong(get_db(), g.tk, hd_id, f.get("ngay_thuc_te", ""), f.get("ly_do", ""),
                                   f.get("can_sua_chua") == "1", f.get("tien_coc_hoan", "0"))
        flash("Đã kết thúc hợp đồng. Căn hộ " + ("chuyển sang Bảo trì." if f.get("can_sua_chua") == "1" else "trở lại Trống."), "ok")
    except LoiNhapLieu as e:
        flash("Vui lòng kiểm tra lại biên bản kết thúc", "loi")
        return chi_tiet_hop_dong(hd_id, loi=e.loi, f=f), 400
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))


@bp.route("/hop-dong/<int:hd_id>/gia-han", methods=("POST",))
@chi_quan_ly
def gia_han(hd_id):
    f = request.form
    try:
        cho_thue.gia_han(get_db(), g.tk, hd_id, f.get("den_ngay", ""), f.get("gia_thue"), f.get("ghi_chu", ""))
        flash("Đã gia hạn hợp đồng", "ok")
    except LoiNhapLieu as e:
        flash("; ".join(e.loi.values()), "loi")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))


# ---------------------------------------------------------------- Điện nước & dịch vụ
@bp.route("/dien-nuoc", endpoint="dien_nuoc")
@chi_quan_ly
def dien_nuoc_ds():
    ky = request.args.get("ky") or dien_nuoc.ky_hien_tai()
    try:
        ds = dien_nuoc.danh_sach(get_db(), g.tk, ky)
    except LoiNhapLieu:
        flash("Kỳ có dạng MM/YYYY", "loi")
        ky = dien_nuoc.ky_hien_tai()
        ds = dien_nuoc.danh_sach(get_db(), g.tk, ky)
    return render_template("ql_dien_nuoc.html", ds=ds, ky=ky)



@bp.route("/dien-nuoc/ghi", methods=("POST",))
@chi_quan_ly
def ghi_chi_so():
    f = request.form
    ky = f.get("ky", "")
    try:
        dnhd.ghi_chi_so(get_db(), g.tk, can_ho_id=f.get("can_ho_id", type=int) or 0, ky=ky,
                        dien_cu=f.get("dien_cu"), dien_moi=f.get("dien_moi"), nuoc_cu=f.get("nuoc_cu"), nuoc_moi=f.get("nuoc_moi"),
                        ngay_ghi=dien_nuoc.ngay_cuoi_ky(ky), ghi_chu=f.get("ghi_chu", ""),
                        xac_nhan_cung_cong_to=f.get("cung_cong_to") == "1", cho_phep_sua=True)
        flash("Đã lưu chỉ số", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.dien_nuoc", ky=ky))


@bp.route("/dien-nuoc/lap-hoa-don", methods=("POST",))
@chi_quan_ly
def lap_hoa_don():
    f = request.form
    try:
        kq = dnhd.lap_hoa_don(get_db(), g.tk, hop_dong_id=f.get("hop_dong_id", type=int) or 0, ky=f.get("ky", ""),
                              ngay_lap=date.today().isoformat())
        flash(f"Đã lập hóa đơn {kq['ma_hoa_don']}", "ok")
        return redirect(url_for("finance.chi_tiet", hd_id=kq["id"]))
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.dien_nuoc", ky=f.get("ky", "")))


@bp.route("/dien-nuoc/don-gia", methods=("GET", "POST"))
@chi_quan_ly
def don_gia_ky():
    """Cấu hình đơn giá riêng cho hợp đồng/kỳ (khi khác đơn giá trong hợp đồng)."""
    conn = get_db()
    ky = request.values.get("ky") or dien_nuoc.ky_hien_tai()
    if request.method == "POST":
        f = request.form
        try:
            dnhd.ghi_cau_hinh_phi(conn, g.tk, hop_dong_id=f.get("hop_dong_id", type=int) or 0, ky=ky,
                                  don_gia_dien=f.get("don_gia_dien"), don_gia_nuoc=f.get("don_gia_nuoc"),
                                  phi_dich_vu=f.get("phi_dich_vu"))
            flash(f"Đã lưu đơn giá kỳ {ky}", "ok")
            return redirect(url_for("quan_ly.don_gia_ky", ky=ky))
        except LoiNghiepVu as e:
            flash(e.thong_diep, "loi")
    dk, ts = sql_toa(g.tk)
    hop_dong = conn.execute(f"""SELECT h.id, h.ma_hop_dong, c.ma_can_ho, h.trang_thai FROM hop_dong h JOIN can_ho c ON c.id=h.can_ho_id
                               WHERE {dk} AND h.trang_thai IN ('HieuLuc','DaKetThuc') ORDER BY h.trang_thai DESC, c.ma_can_ho""", ts).fetchall()
    cau_hinh = conn.execute(f"""SELECT p.*, h.ma_hop_dong, c.ma_can_ho, t.ten_dang_nhap FROM cau_hinh_phi_ky p
                               JOIN hop_dong h ON h.id=p.hop_dong_id JOIN can_ho c ON c.id=h.can_ho_id
                               JOIN tai_khoan t ON t.id=p.nguoi_xac_nhan WHERE {dk}
                               ORDER BY substr(p.ky,4)||substr(p.ky,1,2) DESC, c.ma_can_ho LIMIT 60""", ts).fetchall()
    return render_template("ql_don_gia_ky.html", ky=ky, hop_dong=hop_dong, cau_hinh=cau_hinh, f=request.form)


# ---------------------------------------------------------------- Chuyển khoản, dashboard
@bp.route("/chuyen-khoan/<int:bao_id>", methods=("POST",))
@chi_quan_ly
def xu_ly_chuyen_khoan(bao_id):
    f = request.form
    try:
        finance.xu_ly_chuyen_khoan(get_db(), g.tk, bao_id, f.get("ket_qua") == "dong_y", f.get("ly_do", ""))
        flash("Đã xác nhận – số đã trả của hóa đơn được cập nhật" if f.get("ket_qua") == "dong_y" else "Đã từ chối báo chuyển khoản", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(request.form.get("tro_ve") if (request.form.get("tro_ve") or "").startswith("/") else url_for("finance.danh_sach"))


@bp.route("/dashboard")
@chi_quan_ly
def dashboard():
    a = request.args
    try:
        d = bao_cao.dashboard(get_db(), g.tk, a.get("toa", ""), a.get("ky", ""))
    except LoiNhapLieu:
        flash("Kỳ có dạng MM/YYYY", "loi")
        d = bao_cao.dashboard(get_db(), g.tk, a.get("toa", ""), "")
    return render_template("ql_dashboard.html", d=d)


@bp.route("/hop-dong/<int:hd_id>/pdf")
@chi_quan_ly
def pdf_hop_dong(hd_id):
    from .cong_khai import tra_pdf
    hd = ho_so_thue.kiem_tra_tai_pdf(get_db(), g.tk, hd_id)
    return tra_pdf(hd, request.args.get("tai") == "1")


@bp.route("/hop-dong/<int:hd_id>/thu-coc", methods=("POST",))
@chi_quan_ly
def thu_coc(hd_id):
    try:
        ho_so_thue.ghi_nhan_thu_coc(get_db(), g.tk, hd_id, request.form.get("ngay_thu_coc", ""))
        flash("Đã ghi nhận thu tiền cọc.", "ok")
    except LoiNhapLieu as e:
        flash(next(iter(e.loi.values())), "loi")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("quan_ly.chi_tiet_hop_dong", hd_id=hd_id))


# ---------------------------------------------------------------- Hóa đơn tháng: tiền phòng + tiền điện
@bp.route("/hoa-don-thang", methods=("GET", "POST"))
@bp.route("/hoa-don-thang/<int:hoa_don_id>", methods=("GET", "POST"))
@chi_quan_ly
def hoa_don_thang_form(hoa_don_id=None):
    conn = get_db()
    ds_hd = hoa_don_thang.hop_dong_lap_duoc(conn, g.tk)
    loi, bang = {}, None
    nhap = None
    if hoa_don_id:
        from ..services.phan_quyen import kiem_tra_hoa_don
        nhap = dict(kiem_tra_hoa_don(conn, g.tk, hoa_don_id))
        if nhap["trang_thai_phat_hanh"] != "Nhap":
            return redirect(url_for("finance.chi_tiet", hd_id=hoa_don_id))
    if request.method == "POST":
        f = request.form.to_dict()
        try:
            if f.get("hanh_dong") == "luu":
                hid = hoa_don_thang.luu_nhap(conn, g.tk, f, hoa_don_id)
                flash("Đã lưu hóa đơn nháp. Kiểm tra lại rồi bấm Phát hành để gửi khách.", "ok")
                return redirect(url_for("finance.chi_tiet", hd_id=hid))
            bang = hoa_don_thang.xem_truoc(conn, g.tk, f)
        except LoiNhapLieu as e:
            loi = e.loi
            flash(e.thong_diep, "loi")
        except LoiNghiepVu as e:
            flash(e.thong_diep, "loi")
    else:
        if nhap:
            f = {"hop_dong_id": nhap["hop_dong_id"], "ky": nhap["ky"], "chi_so_dau": f"{nhap['chi_so_dien_dau']:g}",
                 "chi_so_cuoi": f"{nhap['chi_so_dien_cuoi']:g}", "don_gia_dien": nhap["don_gia_dien"], "han_thanh_toan": nhap["han_thanh_toan"]}
        else:
            f = {"ky": request.args.get("ky") or date.today().strftime("%m/%Y"), "hop_dong_id": request.args.get("hop_dong_id", ""),
                 "han_thanh_toan": hoa_don_thang.han_mac_dinh()}
            if f["hop_dong_id"]:
                try:
                    gy = hoa_don_thang.goi_y(conn, g.tk, int(f["hop_dong_id"]))
                    f["don_gia_dien"] = gy["don_gia_dien"]
                    if gy["chi_so_dau"] is not None:
                        f["chi_so_dau"] = f"{gy['chi_so_dau']:g}"
                        flash(f"Gợi ý chỉ số đầu kỳ = chỉ số cuối kỳ {gy['ky_truoc']} ({gy['chi_so_dau']:g}).", "tin")
                except (ValueError, LoiNghiepVu):
                    pass
    ky_chon = hoa_don_thang.chuan_ky(f.get("ky", "")) or ""
    return render_template("ql_hoa_don_thang.html", ds_hd=ds_hd, f=f, loi=loi, bang=bang, nhap=nhap,
                           ky_input=f"{ky_chon[3:]}-{ky_chon[:2]}" if ky_chon else "")


@bp.route("/hoa-don-thang/<int:hoa_don_id>/phat-hanh", methods=("POST",))
@chi_quan_ly
def phat_hanh_hoa_don(hoa_don_id):
    try:
        moi = hoa_don_thang.phat_hanh(get_db(), g.tk, hoa_don_id, lien_ket=url_for("finance.chi_tiet", hd_id=hoa_don_id))
        flash("Đã phát hành hóa đơn và gửi thông báo trên cổng khách đang thuê." if moi else "Hóa đơn đã phát hành trước đó.", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
    return redirect(url_for("finance.chi_tiet", hd_id=hoa_don_id))


@bp.route("/hoa-don-thang/<int:hoa_don_id>/xoa", methods=("POST",))
@chi_quan_ly
def xoa_hoa_don_nhap(hoa_don_id):
    try:
        hoa_don_thang.xoa_nhap(get_db(), g.tk, hoa_don_id)
        flash("Đã xóa hóa đơn nháp.", "ok")
    except LoiNghiepVu as e:
        flash(e.thong_diep, "loi")
        return redirect(url_for("finance.chi_tiet", hd_id=hoa_don_id))
    return redirect(url_for("finance.danh_sach"))
