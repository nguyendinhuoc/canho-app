"""Kiểm thử chống nhập trùng thanh toán theo khóa yêu cầu (QD-09)."""
import pytest
from app.services import LoiNghiepVu
from app.services import finance as F


@pytest.fixture
def db_qd09(conn):
    # Bảng khoa_ghi_nhan_thanh_toan và trigger trg_khoa_thu_khop (MIG-001) nay nằm trong migration 2.
    assert conn.execute("SELECT 1 FROM sqlite_master WHERE name='khoa_ghi_nhan_thanh_toan'").fetchone()
    return conn


def test_qd09_gui_hai_lan_chi_ghi_mot_lan(db_qd09, tk, hd):
    h = hd('HDN-202610-102')
    key = 'same-request-token-001'
    kw = dict(so_tien=1_000_000, ngay='2026-11-02', phuong_thuc='ChuyenKhoan', ma_yeu_cau=key)
    a = F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, **kw)
    b = F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, **kw)
    assert a == b == {'phai_thu': 3_000_000, 'thuc_thu': 1_000_000, 'cong_no': 2_000_000}
    assert db_qd09.execute('SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?', (h,)).fetchone()[0] == 1
    assert db_qd09.execute('SELECT COUNT(*) FROM khoa_ghi_nhan_thanh_toan').fetchone()[0] == 1


def test_qd09_gui_lai_sau_khi_thu_du_khong_tao_giao_dich(db_qd09, tk, hd):
    h = hd('HDN-202610-102')
    key = 'same-request-token-002'
    kw = dict(so_tien=3_000_000, ngay='2026-11-02', phuong_thuc='TienMat', ma_yeu_cau=key)
    F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, **kw)
    assert F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, **kw)['cong_no'] == 0
    assert db_qd09.execute('SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?', (h,)).fetchone()[0] == 1


def test_qd09_khong_dung_token_cu_cho_so_tien_moi(db_qd09, tk, hd):
    h = hd('HDN-202610-102')
    key = 'same-request-token-003'
    F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, 1_000_000, '2026-11-02', 'TienMat', ma_yeu_cau=key)
    with pytest.raises(LoiNghiepVu) as e:
        F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, 500_000, '2026-11-02', 'TienMat', ma_yeu_cau=key)
    assert e.value.ma == 'QD-09'
    assert db_qd09.execute('SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?', (h,)).fetchone()[0] == 1


def test_qd09_token_yeu_cau_migration(conn, tk, hd):
    conn.execute("DROP TABLE khoa_ghi_nhan_thanh_toan")          # giả lập CSDL chưa migrate
    with pytest.raises(LoiNghiepVu) as e:
        F.ghi_nhan_thanh_toan(conn, tk('ql01'), hd('HDN-202610-102'), 100_000, '2026-11-02', 'TienMat', ma_yeu_cau='token-when-no-migration-001')
    assert e.value.ma == 'QD-09'


def test_qd09_hai_token_khac_nhau_la_hai_lan_thu(db_qd09, tk, hd):
    h = hd('HDN-202610-102')
    F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, 1_000_000, '2026-11-02', 'ChuyenKhoan', ma_yeu_cau='different-token-first-001')
    F.ghi_nhan_thanh_toan(db_qd09, tk('ql01'), h, 500_000, '2026-11-03', 'ChuyenKhoan', ma_yeu_cau='different-token-next-002')
    assert F.tong_hop(db_qd09, h)['cong_no'] == 1_500_000
    assert db_qd09.execute('SELECT COUNT(*) FROM thanh_toan WHERE hoa_don_id=?', (h,)).fetchone()[0] == 2
