"""Đường dẫn của nhánh feature/finance (Minh) – giữ để tương thích liên kết cũ.

Sau khi tích hợp, giao diện ghi chỉ số, đơn giá theo kỳ và lập hóa đơn nằm trong trang
“Điện nước & dịch vụ” của người quản lý (routes/quan_ly.py), cùng dùng service dien_nuoc_hoa_don.
"""
from flask import Blueprint, redirect, url_for

from .auth import can_dang_nhap

bp = Blueprint("dien_nuoc_hoa_don", __name__)


@bp.route("/dien-nuoc")
@can_dang_nhap
def dien_nuoc():
    return redirect(url_for("quan_ly.dien_nuoc"))


@bp.route("/cau-hinh-phi")
@can_dang_nhap
def cau_hinh_phi():
    return redirect(url_for("quan_ly.don_gia_ky"))


@bp.route("/hoa-don/lap")
@can_dang_nhap
def lap():
    return redirect(url_for("quan_ly.dien_nuoc"))
