"""Chức năng khách thuê: căn hộ của tôi, hợp đồng của tôi (xem, in, lịch sử gia hạn)."""
from flask import Blueprint, g, render_template, request, url_for

from ..db import get_db
from ..services import KhongCoQuyen, cho_thue
from ..services.phan_quyen import la_khach
from .auth import can_dang_nhap

bp = Blueprint("khach", __name__, url_prefix="/khach")


def _chi_khach():
    if not la_khach(g.tk):
        raise KhongCoQuyen("Chức năng dành cho khách thuê")


@bp.route("/can-ho")
@can_dang_nhap
def can_ho():
    _chi_khach()
    conn = get_db()
    ds = []
    for hd in cho_thue.danh_sach_hop_dong(conn, g.tk, "HieuLuc"):
        hd = cho_thue.xem_hop_dong(conn, g.tk, hd["id"])
        ds.append(hd)
    return render_template("kh_can_ho.html", ds=ds)


@bp.route("/hop-dong")
@can_dang_nhap
def hop_dong():
    _chi_khach()
    conn = get_db()
    ds = [cho_thue.xem_hop_dong(conn, g.tk, h["id"]) for h in cho_thue.danh_sach_hop_dong(conn, g.tk)]
    return render_template("kh_hop_dong.html", ds=ds)


@bp.route("/hop-dong/<int:hd_id>/in")
@can_dang_nhap
def in_hop_dong(hd_id):
    _chi_khach()
    hd = cho_thue.xem_hop_dong(get_db(), g.tk, hd_id)        # chỉ hợp đồng của chính khách → ngược lại 403
    return render_template("hop_dong_in.html", hd=hd, quay_lai=url_for("khach.hop_dong"))


@bp.route("/hop-dong/<int:hd_id>/pdf")
@can_dang_nhap
def pdf_hop_dong(hd_id):
    _chi_khach()
    from ..services import ho_so_thue
    from .cong_khai import tra_pdf
    return tra_pdf(ho_so_thue.kiem_tra_tai_pdf(get_db(), g.tk, hd_id), request.args.get("tai") == "1")
