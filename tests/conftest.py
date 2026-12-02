import sqlite3

import pytest

from app import create_app, db


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite3"),
                      "UPLOAD_FOLDER": str(tmp_path / "uploads"), "SECRET_KEY": "test"})
    conn = sqlite3.connect(app.config["DATABASE"], isolation_level=None)
    db.init_db(conn, with_demo_payments=False)
    conn.close()
    return app


@pytest.fixture
def conn(app):
    c = sqlite3.connect(app.config["DATABASE"], isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    yield c
    c.close()


@pytest.fixture
def tk(conn):
    """tk('ql01') -> bản ghi tài khoản."""
    return lambda ten: conn.execute("SELECT * FROM tai_khoan WHERE ten_dang_nhap=?", (ten,)).fetchone()


@pytest.fixture
def hd(conn):
    """hd('HDN-202610-101') -> id hóa đơn."""
    return lambda ma: conn.execute("SELECT id FROM hoa_don WHERE ma_hoa_don=?", (ma,)).fetchone()[0]


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    def _login(ten, mk=db.MAT_KHAU_MAU):
        return client.post("/dang-nhap", data={"ten_dang_nhap": ten, "mat_khau": mk})
    return _login
