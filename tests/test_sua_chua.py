"""Kiểm thử yêu cầu sửa chữa (UC-SC-01 … UC-SC-10; QT-SC-xx; EX-SC-xx)."""
import io

import pytest

from app.services import KhongCoQuyen, LoiNghiepVu
from app.services import repair as R

MO_TA = "Vòi nước bồn rửa bị rò rỉ liên tục"


def _tao(conn, tk, **kw):
    return R.tao_yeu_cau(conn, tk("kt01"), kw.pop("can_ho_id", 1), kw.pop("tieu_de", "Vòi nước rò rỉ"), kw.pop("noi_dung", MO_TA), **kw)


def test_TC_SC_01_khach_gui_yeu_cau(conn, tk):
    yc = _tao(conn, tk, muc_uu_tien="Gap", anh=[("vo-nuoc.jpg", 300_000)])
    assert yc["trang_thai"] == "ChoTiepNhan" and yc["ma_yeu_cau"].startswith("YC-")
    assert yc["nguon_tiep_nhan"] == "Web" and len(yc["anh"]) == 1
    assert [l["trang_thai_moi"] for l in yc["lich_su"]] == ["ChoTiepNhan"]


@pytest.mark.parametrize("tieu_de,noi_dung", [("", MO_TA), ("Vòi nước", ""), ("Vòi nước", "ngắn")])
def test_TC_SC_02_thieu_du_lieu(conn, tk, tieu_de, noi_dung):
    with pytest.raises(LoiNghiepVu) as e:
        _tao(conn, tk, tieu_de=tieu_de, noi_dung=noi_dung)
    assert e.value.ma == "EX-SC-01"


@pytest.mark.parametrize("anh", [[("a.pdf", 1000)], [("a.png", 6 * 1024 * 1024)], [(f"{i}.png", 10) for i in range(6)]])
def test_TC_SC_03_anh_khong_hop_le(conn, tk, anh):
    with pytest.raises(LoiNghiepVu):
        _tao(conn, tk, anh=anh)


def test_TC_SC_04_canh_bao_trung(conn, tk):
    _tao(conn, tk)
    with pytest.raises(LoiNghiepVu) as e:
        _tao(conn, tk)
    assert e.value.ma == "EX-SC-02"
    assert _tao(conn, tk, xac_nhan_trung=True)["trang_thai"] == "ChoTiepNhan"   # không tự động xóa, người dùng xác nhận


def test_TC_SC_05_quan_ly_ghi_nhan_thay(conn, tk):
    yc = R.tao_yeu_cau(conn, tk("ql01"), 2, "Bóng đèn hỏng", "Bóng đèn phòng ngủ không sáng", nguon="DienThoai")
    assert yc["trang_thai"] == "ChoTiepNhan" and yc["nguon_tiep_nhan"] == "DienThoai"
    assert yc["khach_thue_id"] == 2 and yc["nguoi_tao"] == tk("ql01")["id"]


def test_TC_SC_06_ghi_nhan_thay_can_ho_khong_hop_le(conn, tk):
    with pytest.raises(LoiNghiepVu):
        R.tao_yeu_cau(conn, tk("ql02"), 7, "Ổ cắm hỏng", "Ổ cắm cạnh giường bị cháy", nguon="DienThoai")   # CH-303 đang trống
    with pytest.raises(KhongCoQuyen):
        R.tao_yeu_cau(conn, tk("ql02"), 1, "Ổ cắm hỏng", "Ổ cắm cạnh giường bị cháy", nguon="DienThoai")   # ngoài phạm vi
    with pytest.raises(LoiNghiepVu):
        R.tao_yeu_cau(conn, tk("ql01"), 1, "Ổ cắm hỏng", "Ổ cắm cạnh giường bị cháy", nguon="Web")         # thiếu nguồn


def test_TC_SC_07_luong_chinh_den_hoan_thanh(conn, tk):
    ql, kt = tk("ql01"), tk("kt01")
    yc = _tao(conn, tk)
    R.phan_loai(conn, ql, yc["id"], "Gap", "Thợ quen anh Bình")
    R.chuyen_trang_thai(conn, ql, yc["id"], "DaTiepNhan")
    R.chuyen_trang_thai(conn, ql, yc["id"], "DangXuLy")
    R.chuyen_trang_thai(conn, ql, yc["id"], "ChoXacNhan", ket_qua="Thay vòi mới", chi_phi=150_000, ben_chiu="ChuNha")
    yc = R.chuyen_trang_thai(conn, kt, yc["id"], "HoanThanh")
    assert yc["trang_thai"] == "HoanThanh" and yc["chi_phi"] == 150_000 and yc["muc_uu_tien"] == "Gap"
    ls = yc["lich_su"]
    assert [(l["trang_thai_cu"], l["trang_thai_moi"]) for l in ls] == [
        (None, "ChoTiepNhan"), ("ChoTiepNhan", "DaTiepNhan"), ("DaTiepNhan", "DangXuLy"),
        ("DangXuLy", "ChoXacNhan"), ("ChoXacNhan", "HoanThanh")]
    assert all(l["nguoi_thuc_hien"] and l["thoi_diem"] for l in ls)    # QT-SC-09


@pytest.mark.parametrize("dich", ["ChoXacNhan", "HoanThanh", "DangXuLy"])
def test_TC_SC_08_chuyen_trang_thai_sai_quy_tac(conn, tk, dich):
    yc = _tao(conn, tk)
    with pytest.raises(LoiNghiepVu) as e:
        R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], dich, ket_qua="x")
    assert e.value.ma == "QT-SC-05"


def test_TC_SC_09_tu_choi_huy_bat_buoc_ly_do(conn, tk):
    yc = _tao(conn, tk)
    with pytest.raises(LoiNghiepVu):
        R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], "TuChoi")
    yc = R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], "TuChoi", "Hư hỏng do khách tự lắp đặt thiết bị")
    assert yc["trang_thai"] == "TuChoi"
    with pytest.raises(LoiNghiepVu):                                  # trạng thái kết thúc không đổi được
        R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], "DaTiepNhan")


def test_TC_SC_10_khach_khong_cap_nhat_trang_thai(conn, tk):
    yc = _tao(conn, tk)
    with pytest.raises(KhongCoQuyen):
        R.chuyen_trang_thai(conn, tk("kt01"), yc["id"], "DaTiepNhan")


def _den_cho_xac_nhan(conn, tk):
    ql = tk("ql01")
    yc = _tao(conn, tk)
    for s in ("DaTiepNhan", "DangXuLy"):
        R.chuyen_trang_thai(conn, ql, yc["id"], s)
    return R.chuyen_trang_thai(conn, ql, yc["id"], "ChoXacNhan", ket_qua="Đã thay gioăng")


def test_TC_SC_11_ket_qua_va_chi_phi(conn, tk):
    ql = tk("ql01")
    yc = _tao(conn, tk)
    for s in ("DaTiepNhan", "DangXuLy"):
        R.chuyen_trang_thai(conn, ql, yc["id"], s)
    for kw in ({"ket_qua": ""}, {"ket_qua": "Xong", "chi_phi": -1}, {"ket_qua": "Xong", "chi_phi": 200_000}):
        with pytest.raises(LoiNghiepVu):
            R.chuyen_trang_thai(conn, ql, yc["id"], "ChoXacNhan", **kw)
    yc = R.chuyen_trang_thai(conn, ql, yc["id"], "ChoXacNhan", ket_qua="Xong", chi_phi=200_000, ben_chiu="KhachThue")
    assert (yc["chi_phi"], yc["ben_chiu_chi_phi"]) == (200_000, "KhachThue")


def test_TC_SC_12_khach_phan_hoi_chua_dat(conn, tk):
    yc = _den_cho_xac_nhan(conn, tk)
    with pytest.raises(LoiNghiepVu):
        R.chuyen_trang_thai(conn, tk("kt01"), yc["id"], "DangXuLy")                 # thiếu nội dung phản hồi
    yc = R.chuyen_trang_thai(conn, tk("kt01"), yc["id"], "DangXuLy", "Vòi vẫn còn rò")
    assert yc["trang_thai"] == "DangXuLy" and yc["lich_su"][-1]["noi_dung"] == "Vòi vẫn còn rò"


def test_TC_SC_13_khach_khac_khong_xac_nhan(conn, tk):
    yc = _den_cho_xac_nhan(conn, tk)
    with pytest.raises(KhongCoQuyen):
        R.chuyen_trang_thai(conn, tk("kt02"), yc["id"], "HoanThanh")


def test_TC_SC_14_cap_nhat_dong_thoi(conn, tk):
    yc = _tao(conn, tk)
    pb = yc["phien_ban"]
    R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], "DaTiepNhan", phien_ban=pb)
    with pytest.raises(LoiNghiepVu) as e:
        R.chuyen_trang_thai(conn, tk("ql01"), yc["id"], "DangXuLy", phien_ban=pb)   # phiên bản cũ
    assert e.value.ma == "EX-SC-11"


def test_TC_SC_15_danh_sach_va_lich_su_theo_quyen(conn, tk):
    _tao(conn, tk)
    R.tao_yeu_cau(conn, tk("kt02"), 2, "Bóng đèn hỏng", "Bóng đèn phòng ngủ không sáng")
    assert len(R.danh_sach(conn, tk("kt01"))) == 1
    assert len(R.danh_sach(conn, tk("ql01"))) == 2 and len(R.danh_sach(conn, tk("ql02"))) == 0
    assert len(R.lich_su_can_ho(conn, tk("ql01"), 1)) == 1
    with pytest.raises(KhongCoQuyen):
        R.lich_su_can_ho(conn, tk("kt01"), 1)
    with pytest.raises(KhongCoQuyen):
        R.lay_yeu_cau(conn, tk("kt02"), 1)


def test_TC_SC_16_giao_dien_gui_kem_anh_va_cap_nhat(login, client):
    login("kt01")
    r = client.post("/sua-chua/moi", data={"can_ho_id": "1", "tieu_de": "Điều hòa chảy nước", "noi_dung": "Điều hòa chảy nước xuống sàn",
                                           "muc_uu_tien": "Gap", "anh": (io.BytesIO(b"\x89PNG\r\n\x1a\n demo"), "dieu-hoa.png")},
                    content_type="multipart/form-data", follow_redirects=True)
    trang = r.get_data(as_text=True)
    assert "Chờ tiếp nhận" in trang and "Ảnh đính kèm (1)" in trang
    client.post("/dang-xuat")
    login("ql01")
    r = client.post("/sua-chua/1/trang-thai", data={"trang_thai_moi": "DaTiepNhan", "phien_ban": "1"}, follow_redirects=True)
    assert "Đã cập nhật trạng thái" in r.get_data(as_text=True)
