import sys
from pathlib import Path

PROJECT_ROOT = (
    Path(sys._MEIPASS)
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)

CHINESE_FONT = str(
    PROJECT_ROOT / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf"
)
