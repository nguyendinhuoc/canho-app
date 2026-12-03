"""Kiểm thử bản tích hợp (TC-TH-xx): CRUD căn hộ/khách thuê, kết thúc hợp đồng, nhật ký hợp đồng,
ràng buộc CSDL của migration 2, tải ảnh an toàn, truy cập trái quyền, CSRF trên các chức năng mới."""
import io
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.services import KhongCoQuyen, LoiNghiepVu, LoiNhapLieu, cho_thue, finance, ho_so

CAN_MOI = {"ma_can_ho": "ch-405", "so_can_ho": "405", "toa_nha": "A", "tang": "4", "dien_tich": "32,5",
           "gia_niem_yet": "4.200.000", "loai": "Studio", "tien_nghi": "Điều hòa; Wifi", "mo_ta": "Căn góc"}


def id_can(conn, ma):
    return conn.execute("SELECT id FROM can_ho WHERE ma_can_ho=?", (ma,)).fetchone()[0]


def id_hd(conn, ma):
    return conn.execute("SELECT id FROM hop_dong WHERE ma_hop_dong=?", (ma,)).fetchone()[0]


# ------------------------------------------------------------------ Căn hộ
def test_TC_TH_01_them_can_ho_va_hien_cong_khai(client, conn, login):
    login("ql01")
    r = client.post("/quan-ly/can-ho/moi", data=CAN_MOI)
    assert r.status_code == 302
    ch = conn.execute("SELECT * FROM can_ho WHERE ma_can_ho='CH-405'").fetchone()
    assert (ch["trang_thai"], ch["dien_tich"], ch["gia_niem_yet"]) == ("Trong", 32.5, 4_200_000)
    client.post("/dang-xuat")
    assert "CH-405" in client.get("/can-ho").get_data(as_text=True)


def test_TC_TH_02_them_can_ho_du_lieu_sai(conn, tk):
    with pytest.raises(LoiNhapLieu) as e:
        ho_so.them_can_ho(conn, tk("ql01"), {**CAN_MOI, "ma_can_ho": "405", "gia_niem_yet": "0", "dien_tich": "-1", "tang": "x"})
    assert set(e.value.loi) == {"ma_can_ho", "gia_niem_yet", "dien_tich", "tang"}
    with pytest.raises(LoiNhapLieu) as e:                              # tòa ngoài phạm vi
        ho_so.them_can_ho(conn, tk("ql01"), {**CAN_MOI, "toa_nha": "B"})
    assert "toa_nha" in e.value.loi
    with pytest.raises(LoiNhapLieu) as e:                              # mã trùng
        ho_so.them_can_ho(conn, tk("ql01"), {**CAN_MOI, "ma_can_ho": "CH-101"})
    assert "đã tồn tại" in e.value.loi["ma_can_ho"]
    with pytest.raises(KhongCoQuyen):
        ho_so.them_can_ho(conn, tk("kt01"), CAN_MOI)


def test_TC_TH_03_sua_va_xoa_can_ho(conn, tk):
    ql = tk("ql01")
    moi = ho_so.them_can_ho(conn, ql, CAN_MOI)
    ho_so.sua_can_ho(conn, ql, moi, {**CAN_MOI, "ma_can_ho": "CH-406", "gia_niem_yet": "4500000"})
    assert conn.execute("SELECT ma_can_ho, gia_niem_yet FROM can_ho WHERE id=?", (moi,)).fetchone()[:] == ("CH-406", 4_500_000)
    ho_so.xoa_can_ho(conn, ql, moi)
    assert conn.execute("SELECT 1 FROM can_ho WHERE id=?", (moi,)).fetchone() is None
    # Căn đã có hợp đồng: sửa giá được, không đổi mã/tòa, không xóa
    ch1 = ho_so.lay_can_ho(conn, ql, 1)
    goc = {k: ch1[k] for k in ("ma_can_ho", "so_can_ho", "toa_nha", "tang", "dien_tich", "loai", "tien_nghi", "mo_ta")}
    ho_so.sua_can_ho(conn, ql, 1, {**goc, "dien_tich": str(ch1["dien_tich"]), "gia_niem_yet": "5000000"})
    with pytest.raises(LoiNhapLieu):
        ho_so.sua_can_ho(conn, ql, 1, {**goc, "ma_can_ho": "CH-199", "dien_tich": "30", "gia_niem_yet": "5000000"})
    with pytest.raises(LoiNghiepVu):
        ho_so.xoa_can_ho(conn, ql, 1)
    with pytest.raises(KhongCoQuyen):                                  # căn tòa B
        ho_so.lay_can_ho(conn, ql, id_can(conn, "CH-301"))


# ------------------------------------------------------------------ Khách thuê
def test_TC_TH_04_sua_khach_thue(client, conn, login, tk):
    ql = tk("ql01")
    kh = ho_so.lay_khach(conn, ql, 1)
    du_lieu = {k: kh[k] or "" for k in ("ho_ten", "so_giay_to", "ngay_cap", "noi_cap", "so_dien_thoai", "email", "dia_chi", "ngay_sinh")}
    with pytest.raises(LoiNhapLieu) as e:
        giay_to_khach_khac = conn.execute("SELECT so_giay_to FROM khach_thue WHERE id=2").fetchone()[0]
        ho_so.sua_khach(conn, ql, 1, {**du_lieu, "so_dien_thoai": "12345", "so_giay_to": giay_to_khach_khac, "email": "sai"})
    assert set(e.value.loi) == {"so_dien_thoai", "so_giay_to", "email"}
    login("ql01")
    r = client.post("/quan-ly/khach-thue/1", data={**du_lieu, "so_dien_thoai": "0987654321"})
    assert r.status_code == 302
    assert conn.execute("SELECT so_dien_thoai FROM khach_thue WHERE id=1").fetchone()[0] == "0987654321"
    with pytest.raises(KhongCoQuyen):                                  # khách tòa A, người quản lý tòa B
        ho_so.lay_khach(conn, tk("ql02"), 1)


# ------------------------------------------------------------------ Kết thúc hợp đồng, nhật ký
def test_TC_TH_05_ket_thuc_hop_dong(client, conn, login, tk):
    hd_id = id_hd(conn, "HD-2026-02")
    hd = cho_thue.lay_hop_dong(conn, hd_id)
    with pytest.raises(LoiNhapLieu) as e:
        cho_thue.ket_thuc_hop_dong(conn, tk("ql01"), hd_id, "2020-01-01", "", False, hd["tien_coc"] + 1)
    assert set(e.value.loi) == {"ngay_thuc_te", "ly_do", "tien_coc_hoan"}
    with pytest.raises(KhongCoQuyen):
        cho_thue.ket_thuc_hop_dong(conn, tk("ql02"), hd_id, date.today().isoformat(), "Trả căn", False, 0)
    login("ql01")
    r = client.post(f"/quan-ly/hop-dong/{hd_id}/ket-thuc", data={"ngay_thuc_te": date.today().isoformat(), "ly_do": "Khách chuyển công tác",
                                                                "can_sua_chua": "1", "tien_coc_hoan": "1000000"})
    assert r.status_code == 302
    assert conn.execute("SELECT trang_thai FROM hop_dong WHERE id=?", (hd_id,)).fetchone()[0] == "DaKetThuc"
    assert conn.execute("SELECT trang_thai FROM can_ho WHERE id=?", (hd["can_ho_id"],)).fetchone()[0] == "DangSuaChua"
    bb = conn.execute("SELECT * FROM ket_thuc_hop_dong WHERE hop_dong_id=?", (hd_id,)).fetchone()
    assert (bb["tien_coc_hoan"], bb["can_sua_chua"]) == (1_000_000, 1)
    trang = client.get(f"/quan-ly/hop-dong/{hd_id}").get_data(as_text=True)
    assert "Biên bản kết thúc" in trang and "Khách chuyển công tác" in trang
    with pytest.raises(LoiNghiepVu):                                   # kết thúc lần hai
        cho_thue.ket_thuc_hop_dong(conn, tk("ql01"), hd_id, date.today().isoformat(), "Lặp", False, 0)
    # Khách hết hợp đồng: vẫn xem hóa đơn/lịch sử, không gửi yêu cầu sửa chữa mới
    client.post("/dang-xuat")
    login("kt02")
    assert client.get("/hoa-don/").status_code == 200
    assert client.get("/sua-chua/").status_code == 200
    assert client.get("/sua-chua/moi").status_code == 403


def test_TC_TH_06_nhat_ky_hop_dong_va_trigger_vong_doi(conn, tk):
    hd_id = id_hd(conn, "HD-2026-01")
    cho_thue.gia_han(conn, tk("ql01"), hd_id, "2028-12-31", 4_800_000, "Gia hạn 1 năm")
    ls = cho_thue.lich_su_hop_dong(conn, hd_id)
    assert [l["su_kien"] for l in ls] == ["GiaHan"] and ls[0]["ngay_ket_thuc_moi"] == "2028-12-31"
    with pytest.raises(sqlite3.IntegrityError):                        # nhật ký chỉ ghi thêm
        conn.execute("DELETE FROM lich_su_hop_dong")
    with pytest.raises(sqlite3.IntegrityError):                        # không kết thúc khi chưa có biên bản
        conn.execute("UPDATE hop_dong SET trang_thai='DaKetThuc' WHERE id=?", (hd_id,))
    with pytest.raises(sqlite3.IntegrityError):                        # không quay lại trạng thái cũ
        conn.execute("UPDATE hop_dong SET trang_thai='Nhap' WHERE id=?", (hd_id,))
    with pytest.raises(sqlite3.IntegrityError):                        # căn đang thuê không được về Trống
        conn.execute("UPDATE can_ho SET trang_thai='Trong' WHERE id=1")
    with pytest.raises(sqlite3.IntegrityError):                        # ngày không có thật
        conn.execute("UPDATE hop_dong SET ngay_ket_thuc='2029-02-30' WHERE id=?", (hd_id,))


# ------------------------------------------------------------------ Tài chính: toàn vẹn
def test_TC_TH_07_hoa_don_da_thu_khong_sua_khong_xoa(conn, tk, hd):
    h = hd("HDN-202610-102")
    finance.ghi_nhan_thanh_toan(conn, tk("ql01"), h, 100_000, "2026-11-02", "TienMat")
    for sql in ("UPDATE hoa_don SET tong_tien=1 WHERE id=?", "DELETE FROM hoa_don WHERE id=?",
                "UPDATE chi_tiet_hoa_don SET thanh_tien=1 WHERE hoa_don_id=?", "DELETE FROM chi_tiet_hoa_don WHERE hoa_don_id=?"):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql, (h,))
    with pytest.raises(sqlite3.IntegrityError):                        # số tiền phải là số nguyên
        conn.execute("INSERT INTO thanh_toan(hoa_don_id, ngay_thanh_toan, so_tien, phuong_thuc, nguoi_ghi_nhan, thoi_diem_ghi)"
                     " VALUES (?, '2026-11-03', 10.5, 'TienMat', 1, 'x')", (h,))


def test_TC_TH_08_thanh_toan_qua_giao_dien_khong_ghi_trung(client, conn, login, hd):
    """QD-09 ở tầng giao diện: gửi lại cùng biểu mẫu (bấm hai lần, tải lại trang) chỉ ghi một lần."""
    login("ql01")
    h = hd("HDN-202610-102")
    du_lieu = {"so_tien": "200000", "ngay": "2026-11-05", "phuong_thuc": "TienMat", "ma_yeu_cau": "ma-yeu-cau-bieu-mau-0001"}
    client.post(f"/hoa-don/{h}/thanh-toan", data=du_lieu)
    client.post(f"/hoa-don/{h}/thanh-toan", data=du_lieu)
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (h,)).fetchone()[0] == 1
    assert 'name="ma_yeu_cau"' in client.get(f"/hoa-don/{h}").get_data(as_text=True)


def test_TC_TH_09_don_gia_ky_va_lap_hoa_don(client, conn, login, tk):
    """Đơn giá nhập riêng cho kỳ được dùng thay đơn giá hợp đồng; đơn giá hợp đồng được ghi lại khi không nhập riêng."""
    ql = tk("ql01")
    from app.services import dien_nuoc_hoa_don as S
    hd1, hd2 = id_hd(conn, "HD-2026-01"), id_hd(conn, "HD-2026-02")
    login("ql01")
    client.post("/quan-ly/dien-nuoc/don-gia", data={"hop_dong_id": hd1, "ky": "11/2026", "don_gia_dien": "4000",
                                                    "don_gia_nuoc": "30000", "phi_dich_vu": "100000"})
    for can, hop in ((1, hd1), (2, hd2)):
        cu = conn.execute("SELECT dien_moi, nuoc_moi FROM chi_so_dien_nuoc WHERE can_ho_id=? AND ky='10/2026'", (can,)).fetchone()
        S.ghi_chi_so(conn, ql, can_ho_id=can, ky="11/2026", dien_cu=f"{cu[0]:g}", dien_moi=f"{cu[0] + 50:g}",
                     nuoc_cu=f"{cu[1]:g}", nuoc_moi=f"{cu[1] + 2:g}", ngay_ghi="2026-11-30", xac_nhan_cung_cong_to=True)
        client.post("/quan-ly/dien-nuoc/lap-hoa-don", data={"hop_dong_id": hop, "ky": "11/2026"})
    dong = lambda hop: {r[0]: r[1] for r in conn.execute("""SELECT c.khoan_muc, c.don_gia FROM chi_tiet_hoa_don c
                          JOIN hoa_don h ON h.id=c.hoa_don_id WHERE h.hop_dong_id=? AND h.ky='11/2026'""", (hop,))}
    assert dong(hd1)["Dien"] == 4000 and dong(hd1)["DichVuKhac"] == 100_000
    assert dong(hd2)["Dien"] == conn.execute("SELECT don_gia FROM phi_hop_dong WHERE hop_dong_id=? AND loai='Dien'", (hd2,)).fetchone()[0]
    nguon = {r[0]: r[1] for r in conn.execute("SELECT hop_dong_id, nguon FROM cau_hinh_phi_ky WHERE ky='11/2026'")}
    assert nguon == {hd1: "NhapTay", hd2: "TheoHopDong"}
    assert "HDN-202611-" in client.get("/quan-ly/dien-nuoc?ky=11/2026").get_data(as_text=True)


# ------------------------------------------------------------------ Tải ảnh an toàn
def test_TC_TH_10_anh_gia_mao_bi_tu_choi_va_khong_de_lai_tep(app, client, conn, login):
    login("kt01")
    r = client.post("/sua-chua/moi", data={"can_ho_id": "1", "tieu_de": "Ống nước", "noi_dung": "Ống nước dưới bồn rửa bị rò",
                                           "anh": (io.BytesIO(b"<?php echo 1; ?>"), "anh.png")}, content_type="multipart/form-data")
    assert "không phải ảnh JPG/PNG hợp lệ" in r.get_data(as_text=True)
    assert list(Path(app.config["UPLOAD_FOLDER"]).iterdir()) == []
    assert conn.execute("SELECT COUNT(*) FROM yeu_cau_sua_chua").fetchone()[0] == 0


def test_TC_TH_11_xem_anh_theo_quyen(client, conn, login):
    login("kt01")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    r = client.post("/sua-chua/moi", data={"can_ho_id": "1", "tieu_de": "Cửa sổ", "noi_dung": "Cửa sổ phòng ngủ bị kẹt bản lề",
                                           "anh": (io.BytesIO(png), "cua.png")}, content_type="multipart/form-data")
    yc_id = int(r.headers["Location"].rsplit("/", 1)[1])
    anh_id = conn.execute("SELECT id FROM anh_dinh_kem WHERE yeu_cau_id=?", (yc_id,)).fetchone()[0]
    r = client.get(f"/sua-chua/{yc_id}/anh/{anh_id}")
    assert r.status_code == 200 and r.data == png and r.headers["X-Content-Type-Options"] == "nosniff"
    client.post("/dang-xuat")
    login("kt02")
    assert client.get(f"/sua-chua/{yc_id}/anh/{anh_id}").status_code == 403
    client.post("/dang-xuat")
    login("ql02")
    assert client.get(f"/sua-chua/{yc_id}/anh/{anh_id}").status_code == 403
    client.post("/dang-xuat")
    assert client.get(f"/sua-chua/{yc_id}/anh/{anh_id}").status_code == 302          # chưa đăng nhập


# ------------------------------------------------------------------ Truy cập trái quyền, CSRF
@pytest.mark.parametrize("url", ["/quan-ly/can-ho", "/quan-ly/can-ho/moi", "/quan-ly/can-ho/1/sua", "/quan-ly/khach-thue/1",
                                 "/quan-ly/dien-nuoc", "/quan-ly/dien-nuoc/don-gia", "/quan-ly/hop-dong/1", "/quan-ly/dashboard"])
def test_TC_TH_12_khach_thue_khong_vao_trang_quan_ly(client, login, url):
    login("kt01")
    assert client.get(url).status_code == 403


@pytest.mark.parametrize("url", ["/quan-ly/can-ho/1/sua", "/quan-ly/khach-thue/1", "/quan-ly/hop-dong/1", "/hoa-don/1", "/sua-chua/1"])
def test_TC_TH_13_quan_ly_toa_khac_bi_chan(client, login, conn, tk, url):
    from app.services import repair
    repair.tao_yeu_cau(conn, tk("kt01"), 1, "Đèn hỏng", "Đèn phòng khách không sáng")
    login("ql02")
    assert client.get(url).status_code == 403


@pytest.mark.parametrize("url", ["/quan-ly/can-ho/moi", "/quan-ly/hop-dong/1/ket-thuc", "/quan-ly/dien-nuoc/ghi", "/quan-ly/dien-nuoc/don-gia"])
def test_TC_TH_14_csrf_chuc_nang_moi(client, login, conn, url):
    login("ql01")
    truoc = conn.execute("SELECT (SELECT COUNT(*) FROM can_ho) + (SELECT COUNT(*) FROM ket_thuc_hop_dong)"
                         " + (SELECT COUNT(*) FROM chi_so_dien_nuoc) + (SELECT COUNT(*) FROM cau_hinh_phi_ky)").fetchone()[0]
    assert client.post(url, data=CAN_MOI, without_csrf=True).status_code == 400
    assert conn.execute("SELECT (SELECT COUNT(*) FROM can_ho) + (SELECT COUNT(*) FROM ket_thuc_hop_dong)"
                        " + (SELECT COUNT(*) FROM chi_so_dien_nuoc) + (SELECT COUNT(*) FROM cau_hinh_phi_ky)").fetchone()[0] == truoc


@pytest.mark.parametrize("url", ["/dien-nuoc", "/cau-hinh-phi", "/hoa-don/lap"])
def test_TC_TH_15_duong_dan_cu_nhanh_tai_chinh(client, login, url):
    login("ql01")
    r = client.get(url)
    assert r.status_code == 302 and "/quan-ly/dien-nuoc" in r.headers["Location"]


@pytest.mark.parametrize("ten,urls", [
    ("ql01", ["/quan-ly/can-ho/moi", "/quan-ly/can-ho/1/sua", "/quan-ly/khach-thue/1", "/quan-ly/dien-nuoc/don-gia?ky=10/2026",
              "/quan-ly/hop-dong/7"]),
    ("ql03", ["/", "/quan-ly/can-ho", "/quan-ly/dien-nuoc", "/quan-ly/dashboard?toa=C"]),
])
def test_TC_TH_16_trang_moi_mo_duoc(client, login, ten, urls):
    login(ten)
    for u in urls:
        assert client.get(u).status_code in (200, 403), u
        if ten == "ql01" and u != "/quan-ly/hop-dong/7":
            assert client.get(u).status_code == 200, u
