"""Tầng nghiệp vụ: chứa toàn bộ quy tắc (QT-xx, EX-xx), độc lập với giao diện web."""


class LoiNghiepVu(Exception):
    """Vi phạm quy tắc nghiệp vụ hoặc dữ liệu đầu vào không hợp lệ (FR-DL-01)."""

    def __init__(self, thong_diep: str, ma: str = ""):
        super().__init__(thong_diep)
        self.thong_diep = thong_diep
        self.ma = ma


class KhongCoQuyen(Exception):
    """Truy cập hoặc thao tác ngoài vai trò, phạm vi dữ liệu (FR-PQ-01, NFR-BM-01)."""


class LoiNhapLieu(LoiNghiepVu):
    """Lỗi nhập liệu theo từng trường – giao diện hiển thị ngay cạnh trường tương ứng."""

    def __init__(self, loi: dict):
        super().__init__("Vui lòng kiểm tra lại các trường được đánh dấu", "DL")
        self.loi = loi
