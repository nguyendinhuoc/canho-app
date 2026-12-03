"""Sinh ảnh minh họa (SVG) cho các căn hộ mẫu. Đây không phải ảnh chụp thật – giao diện luôn ghi nhãn “Ảnh minh họa”.
Chạy: .venv/bin/python scripts/tao_anh_minh_hoa.py
"""
from pathlib import Path

RA = Path(__file__).resolve().parents[1] / "app" / "static" / "can_ho"
BANG_MAU = [  # tường, sàn, điểm nhấn
    ("#dcebea", "#c9a97f", "#0f6466"), ("#efe6da", "#b8936a", "#3b6e8f"), ("#e4ecf3", "#a98b6b", "#5b7f3a"),
    ("#f1e9e1", "#c2a07a", "#8a4f3d"), ("#e7efe6", "#b49674", "#2f6f6a"),
]


def ve(ma: str, i: int, rong_cua_so: bool) -> str:
    tuong, san, nhan = BANG_MAU[i % len(BANG_MAU)]
    cua_so = 150 if rong_cua_so else 110
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 300" role="img" aria-label="Ảnh minh họa căn {ma}">
  <rect width="480" height="300" fill="{tuong}"/>
  <polygon points="0,220 480,220 480,300 0,300" fill="{san}"/>
  <g stroke="#a07c56" stroke-width="1" opacity=".35">{''.join(f'<line x1="{x}" y1="220" x2="{x - 40}" y2="300"/>' for x in range(40, 520, 60))}</g>
  <rect x="{300 - cua_so // 2}" y="46" width="{cua_so}" height="110" rx="4" fill="#fdfefe" stroke="#ffffff" stroke-width="6"/>
  <rect x="{300 - cua_so // 2 + 6}" y="52" width="{cua_so - 12}" height="98" fill="#bfe0ef"/>
  <line x1="300" y1="52" x2="300" y2="150" stroke="#ffffff" stroke-width="4"/>
  <circle cx="{300 + cua_so // 4}" cy="78" r="12" fill="#fff3c4"/>
  <rect x="40" y="170" width="190" height="56" rx="8" fill="#ffffff"/>
  <rect x="40" y="150" width="24" height="76" rx="6" fill="{nhan}"/>
  <rect x="70" y="160" width="60" height="22" rx="8" fill="#f4f4f4"/>
  <rect x="120" y="184" width="110" height="10" rx="4" fill="{nhan}" opacity=".85"/>
  <rect x="380" y="150" width="60" height="76" rx="4" fill="#ffffff" stroke="#d9d9d9"/>
  <line x1="410" y1="150" x2="410" y2="226" stroke="#d9d9d9"/>
  <rect x="246" y="196" width="40" height="30" rx="3" fill="{nhan}" opacity=".6"/>
  <path d="M266 196 q-18 -30 0 -48 q18 18 0 48" fill="#5f9a55"/>
  <rect x="150" y="60" width="70" height="46" rx="3" fill="#ffffff" stroke="{nhan}" stroke-width="3"/>
</svg>
"""


if __name__ == "__main__":
    RA.mkdir(parents=True, exist_ok=True)
    ds = ["CH-101", "CH-102", "CH-201", "CH-202", "CH-203", "CH-301", "CH-302", "CH-303", "CH-304", "CH-C01"]
    for i, ma in enumerate(ds):
        (RA / f"{ma.lower().replace('-', '')}.svg").write_text(ve(ma, i, i % 2 == 0), encoding="utf-8")
    (RA / "mac_dinh.svg").write_text(ve("căn hộ", 0, True), encoding="utf-8")
    print("Đã tạo", len(ds) + 1, "ảnh minh họa trong", RA)
