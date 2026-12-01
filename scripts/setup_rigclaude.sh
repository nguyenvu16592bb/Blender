#!/usr/bin/env bash
# RigClaude — cài 1 lệnh.
# Chạy bằng:  bash setup_rigclaude.sh     (đứng trong thư mục chứa file này, tức scripts/)
# Làm: tạo venv .venv (dùng lại nếu đã có) -> pip install -r requirements.txt
#      -> kiểm tra import từng lib, in PASS/FAIL + phiên bản.
set -u
cd "$(dirname "$0")"

PY=python3
if ! command -v "$PY" >/dev/null 2>&1; then echo "FAIL: không tìm thấy python3"; exit 1; fi
echo "Python: $($PY --version 2>&1)"

if [ ! -d .venv ]; then
  echo "[1/3] Tạo venv .venv ..."
  "$PY" -m venv .venv || { echo "FAIL: tạo venv thất bại (cần gói python3-venv)"; exit 1; }
else
  echo "[1/3] Dùng lại venv .venv đã có"
fi

echo "[2/3] Cài requirements.txt ..."
.venv/bin/pip install --upgrade pip -q 2>&1 | tail -2
.venv/bin/pip install -r requirements.txt || { echo "FAIL: pip install thất bại"; exit 1; }

echo "[3/3] Kiểm tra import từng lib:"
# rigclaude.py nằm cùng thư mục scripts/ với file này.
RIGCLAUDE_DIR="$(cd "$(dirname "$0")" && pwd)" .venv/bin/python - <<'EOF'
import importlib, os, sys
sys.path.insert(0, os.environ['RIGCLAUDE_DIR'])
libs = [
    ("numpy", True),      # bắt buộc
    ("scipy", False),     # tùy chọn
    ("PIL", False),       # tùy chọn (Pillow)
    ("matplotlib", False),# tùy chọn
]
ok_req = True
for name, required in libs:
    try:
        m = importlib.import_module(name)
        v = getattr(m, "__version__", "?")
        print(f"PASS  {name:<11} {v}  ({'BAT BUOC' if required else 'tuy chon'})")
    except Exception as e:
        print(f"FAIL  {name:<11} không import được: {e}  ({'BAT BUOC' if required else 'tuy chon'})")
        if required:
            ok_req = False
try:
    import rigclaude as rc
    print("PASS  rigclaude (import ok)")
except Exception as e:
    print(f"FAIL  rigclaude: {e}")
    ok_req = False
print("KET QUA: " + ("OK — du lib bat buoc, san sang chay." if ok_req else "THIEU lib bat buoc — xem FAIL o tren."))
EOF
