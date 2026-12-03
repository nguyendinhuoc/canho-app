"""Đăng nhập, đăng xuất, trang chủ theo vai trò (UC-TK-01, UC-TK-02, FR-TK-01, FR-TK-02)."""
import functools
from urllib.parse import urlsplit, unquote

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db
from ..services import LoiNghiepVu, bao_cao, cho_thue, finance, repair
from ..services.phan_quyen import la_khach, la_quan_ly

bp = Blueprint("auth", __name__)


@bp.before_app_request
def nap_tai_khoan():
    tk_id = session.get("tk_id")
    g.tk = get_db().execute("SELECT * FROM tai_khoan WHERE id=? AND trang_thai=1", (tk_id,)).fetchone() if tk_id else None
    # Mật khẩu tạm cấp khi ký hợp đồng: bắt buộc đổi trước khi dùng chức năng khác
    if g.tk is not None and g.tk["phai_doi_mat_khau"] and request.endpoint not in ("auth.doi_mat_khau", "auth.dang_xuat", "static"):
        return redirect(url_for("auth.doi_mat_khau"))


def can_dang_nhap(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not (la_quan_ly(g.tk) or la_khach(g.tk)):
            session.clear() if g.tk is not None else None
            return redirect(url_for("auth.dang_nhap", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def dich_an_toan(dich):
    decoded = unquote(dich)
    if not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded:
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in decoded):
        return False
    try:
        p = urlsplit(decoded)
        return not p.scheme and not p.netloc
    except ValueError:
        return False


@bp.route("/dang-nhap", methods=("GET", "POST"))
def dang_nhap():
    if request.method == "POST":
        ten = request.form.get("ten_dang_nhap", "").strip()
        mk = request.form.get("mat_khau", "")
        tk = get_db().execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap=?", (ten,)).fetchone()
        if not ten or not mk:
            flash("Vui lòng nhập tên đăng nhập và mật khẩu", "loi")
        elif tk is None or not check_password_hash(tk["mat_khau_ma_hoa"], mk):
            flash("Tên đăng nhập hoặc mật khẩu không đúng", "loi")
        elif not tk["trang_thai"]:
            flash("Tài khoản đã bị khóa", "loi")
        else:
            session.clear()
            session["tk_id"] = tk["id"]
            session.permanent = True
            dich = request.args.get("next", "")
            return redirect(dich if dich_an_toan(dich) else url_for("auth.trang_chu"))
    return render_template("dang_nhap.html")


@bp.route("/dang-xuat", methods=("POST",))
@can_dang_nhap
def dang_xuat():
    session.clear()
    return redirect(url_for("auth.dang_nhap"))


@bp.route("/")
def trang_chu():
    if g.tk is None:
        from .cong_khai import trang_can_trong
        return trang_can_trong()
    conn = get_db()
    if la_quan_ly(g.tk):
        return render_template("ql_tong_quan.html", viec=bao_cao.viec_can_lam(conn, g.tk))
    kh = conn.execute("SELECT * FROM khach_thue WHERE id=?", (g.tk["khach_thue_id"],)).fetchone()
    hop_dong = cho_thue.danh_sach_hop_dong(conn, g.tk, "HieuLuc")
    hoa_don = finance.danh_sach_hoa_don(conn, g.tk)
    yeu_cau = repair.danh_sach(conn, g.tk)
    from ..services import thong_bao
    return render_template("kh_trang_chu.html", kh=kh, hop_dong=hop_dong, hoa_don=hoa_don,
                           ds_thong_bao=thong_bao.cua_khach(conn, kh["id"])[:5],
                           moi_nhat=hoa_don[0] if hoa_don else None, cong_no=sum(h["cong_no"] for h in hoa_don),
                           sc_mo=[y for y in yeu_cau if y["trang_thai"] not in repair.KET_THUC])


@bp.route("/doi-mat-khau", methods=("GET", "POST"))
@can_dang_nhap
def doi_mat_khau():
    loi = {}
    if request.method == "POST":
        f = request.form
        if not check_password_hash(g.tk["mat_khau_ma_hoa"], f.get("mat_khau_cu", "")):
            loi["mat_khau_cu"] = "Mật khẩu hiện tại không đúng"
        moi = f.get("mat_khau_moi", "")
        if len(moi) < 8 or moi.isdigit() or moi.isalpha():
            loi["mat_khau_moi"] = "Tối thiểu 8 ký tự, gồm cả chữ và số"
        elif moi == f.get("mat_khau_cu"):
            loi["mat_khau_moi"] = "Mật khẩu mới phải khác mật khẩu cũ"
        if f.get("nhap_lai") != moi:
            loi["nhap_lai"] = "Hai lần nhập không khớp"
        if not loi:
            get_db().execute("UPDATE tai_khoan SET mat_khau_ma_hoa=?, phai_doi_mat_khau=0 WHERE id=?",
                             (generate_password_hash(moi), g.tk["id"]))
            flash("Đã đổi mật khẩu", "ok")
            return redirect(url_for("auth.trang_chu"))
        flash("Vui lòng kiểm tra lại các trường được đánh dấu", "loi")
    return render_template("doi_mat_khau.html", loi=loi)
