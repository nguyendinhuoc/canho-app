"""Kiểm thử đăng nhập, đăng xuất (UC-TK-01, UC-TK-02; FR-TK-01, FR-TK-02)."""


def test_TC_TK_01_dang_nhap_dung(login, client):
    """TC-TK-01: tài khoản hợp lệ đăng nhập và vào được trang chủ."""
    r = login("ql01")
    assert r.status_code == 302
    assert "Xin chào" in client.get("/").get_data(as_text=True)


def test_TC_TK_02_sai_mat_khau(login):
    """TC-TK-02: sai mật khẩu bị từ chối, thông báo không tiết lộ tài khoản nào sai."""
    r = login("ql01", "sai-mat-khau")
    assert r.status_code == 200
    assert "Tên đăng nhập hoặc mật khẩu không đúng" in r.get_data(as_text=True)


def test_TC_TK_03_chua_dang_nhap_bi_chuyen_huong(client):
    """TC-TK-03: truy cập chức năng cần đăng nhập khi chưa đăng nhập -> chuyển về trang đăng nhập."""
    r = client.get("/hoa-don/")
    assert r.status_code == 302 and "/dang-nhap" in r.headers["Location"]


def test_TC_TK_04_dang_xuat(login, client):
    """TC-TK-04: sau khi đăng xuất không truy cập được chức năng cần đăng nhập."""
    login("kt01")
    client.post("/dang-xuat")
    assert client.get("/hoa-don/").status_code == 302


def test_TC_TK_05_tai_khoan_bi_khoa(login, conn):
    """TC-TK-05: tài khoản bị khóa không đăng nhập được."""
    conn.execute("UPDATE tai_khoan SET trang_thai=0 WHERE ten_dang_nhap='kt02'")
    r = login("kt02")
    assert "Tài khoản đã bị khóa" in r.get_data(as_text=True)


def test_TC_TK_06_mat_khau_duoc_ma_hoa(conn):
    """TC-TK-06: mật khẩu không lưu dạng rõ (NFR-BM-01)."""
    mk = conn.execute("SELECT mat_khau_ma_hoa FROM tai_khoan WHERE ten_dang_nhap='ql01'").fetchone()[0]
    assert "Matkhau@123" not in mk and mk.startswith(("scrypt:", "pbkdf2:"))
