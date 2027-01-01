"""支持 `python -m desktop_drawer` 直接启动应用。"""

from __future__ import annotations

from desktop_drawer.app import main

if __name__ == "__main__":
    raise SystemExit(main())
