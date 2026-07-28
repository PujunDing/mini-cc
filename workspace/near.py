"""near.py — 附近生活助手入口脚本.

用法:
    python near.py nearby -a "北京市海淀区中关村" -t 咖啡
    python near.py route -f "北京西站" -t "天安门" -m driving --poi 餐厅
    python near.py serve
"""

import sys

from src.cli import run

if __name__ == "__main__":
    sys.exit(run())
