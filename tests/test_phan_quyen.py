"""Kiểm thử phân quyền PQ-01 … PQ-08 (FR-PQ-01, NFR-BM-01) – qua giao diện web, kể cả truy cập trực tiếp bằng URL."""


def test_PQ_01_khach_xem_hoa_don_cua_minh(login, client, hd):
    login("kt01")
    assert client.get(f"/hoa-don/{hd('HDN-202610-101')}").status_code == 200


def test_PQ_02_khach_xem_hoa_don_khach_khac(login, client, hd):
    login("kt01")
    r = client.get(f"/hoa-don/{hd('HDN-202610-102')}")
    assert r.status_code == 403 and "HDN-202610-102" not in r.get_data(as_text=True)


def test_PQ_03_khach_cap_nhat_tien_da_thanh_toan(login, client, hd, conn):
    login("kt02")
    h = hd("HDN-202610-102")
    r = client.post(f"/hoa-don/{h}/thanh-toan", data={"so_tien": "100000", "ngay": "2026-11-09", "phuong_thuc": "TienMat"})
    assert r.status_code == 403
    assert conn.execute("SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?", (h,)).fetchone()[0] == 0


def test_PQ_04_quan_ly_trong_pham_vi(login, client, hd):
    login("ql01")
    r = client.post(f"/hoa-don/{hd('HDN-202610-101')}/thanh-toan",
                    data={"so_tien": "5470000", "ngay": "2026-11-03", "phuong_thuc": "ChuyenKhoan"}, follow_redirects=True)
    assert "Ghi nhận thanh toán thành công" in r.get_data(as_text=True)


def test_PQ_05_khach_gui_yeu_cau_can_ho_dang_thue(login, client):
    login("kt01")
    r = client.post("/sua-chua/moi", data={"can_ho_id": 1, "tieu_de": "Vòi nước rò rỉ", "noi_dung": "Vòi bồn rửa nhỏ giọt liên tục"},
                    follow_redirects=True)
    assert "trạng thái Chờ tiếp nhận" in r.get_data(as_text=True)


def test_PQ_06_khach_het_hop_dong_khong_gui_duoc(login, client, conn):
    """kt07 từng thuê CH-101 (hợp đồng đã kết thúc)."""
    login("kt07")
    r = client.post("/sua-chua/moi", data={"can_ho_id": 1, "tieu_de": "Điều hòa hỏng", "noi_dung": "Điều hòa không chạy từ hôm qua"})
    assert r.status_code == 403
    assert conn.execute("SELECT COUNT(*) FROM yeu_cau_sua_chua").fetchone()[0] == 0


def test_PQ_07_quan_ly_ngoai_pham_vi(login, client, hd):
    login("ql02")                                      # phạm vi tòa B, hóa đơn 101 thuộc tòa A
    assert client.get(f"/hoa-don/{hd('HDN-202610-101')}").status_code == 403
    assert "HDN-202610-101" not in client.get("/hoa-don/").get_data(as_text=True)


def test_PQ_08_khach_xem_lich_su_hop_dong_da_ket_thuc(login, client, hd):
    login("kt07")
    r = client.get(f"/hoa-don/{hd('HDN-202602-101')}")
    assert r.status_code == 200 and "Ghi nhận thanh toán" not in r.get_data(as_text=True)


def test_PQ_09_khach_khong_xem_bao_cao(login, client):
    login("kt01")
    assert client.get("/hoa-don/bao-cao").status_code == 403
