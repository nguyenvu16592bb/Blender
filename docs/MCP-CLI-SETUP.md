# Blender MCP Bridge — Cài đặt bằng dòng lệnh (Muse CLI)

> Kiểm chứng trên máy Muse ngày 2026-12-01 ~16:54 +07. Máy này KHÔNG có
> sẵn binary `Muse` CLI, nên lệnh `mcp add` không chạy được tại chỗ — nhưng
> đường chạy MCP server đã kiểm chứng OK bằng stdio (xem mục Kiểm chứng).

## Đường dẫn thật trên máy này

| Thứ | Đường dẫn |
|---|---|
| Python (venv riêng) | `/home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python` |
| MCP server | chạy dạng module: `python -m blender_mcp` (file gốc `src/blender_mcp/server.py`) |
| Blender | `~/workspace/blender/blender-5.1.2-linux-x64/blender` (5.1.2) |
| Add-on | `~/.config/blender/5.1/scripts/addons/blender_mcp_addon.py` |
| Cổng Blender | `127.0.0.1:9876` (TCP socket, không auth) |

Lưu ý: **không có file `blender_mcp_server.py`** — server chạy bằng module
`-m blender_mcp`, không phải bằng đường dẫn file `.py`.

## Lệnh đăng ký MCP server (máy có Muse CLI / Claude Code CLI)

```bash
# Muse CLI (nếu máy đã cài CLI tên `muse`):
muse mcp add blender -- /home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python -m blender_mcp

# Claude Code CLI (cùng cú pháp, tên lệnh khác):
claude mcp add blender -- /home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python -m blender_mcp
```

Chạy lệnh trên trong thư mục trial để server tìm đúng gói:

```bash
cd ~/workspace/mcp-for-blender-trial
```

## Chạy Blender trước khi dùng tool

MCP server chỉ là cầu nối — Blender phải đang mở với add-on chạy server:

```bash
# Trên máy Muse (VM): Blender GUI dưới Xvfb, KHÔNG dùng `blender -b`
# (add-on tự chặn chế độ nền vì timer không chạy).
export XDG_RUNTIME_DIR=/tmp/xdg-runtime WAYLAND_DISPLAY=
xvfb-run -a ~/workspace/blender/blender-5.1.2-linux-x64/blender \
  --python ~/workspace/mcp-for-blender-trial/start_blender_server.py
```

Trong Blender: 3D Viewport → sidebar → MCP for Blender → Connect to MCP
server (cổng 9876). Trên PC của user: cài Blender + add-on
mcp-for-blender, bật add-on, Start MCP Server, cùng mạng LAN với máy chạy
Muse CLI rồi nhập IP máy Blender vào host/port.

## Kiểm chứng (đã chạy thật 2026-12-01 ~16:54)

Khởi động server bằng stdio, gửi MCP `initialize` + `tools/list`:

- `INITIALIZE OK` — server `MCP for Blender` v1.30.0.
- `TOOLS LIST (12)`: get_addon_status, disable_telemetry, get_scene_info,
  execute_blender_code, record_trajectory_feedback, look, generate_3d,
  generate_gaussian_world, generate_image, generate_video, search_assets,
  import_asset.
- Cảnh báo đúng như dự kiến khi Blender chưa mở: `Failed to connect to
  Blender: [Errno 111] Connection refused` ở `localhost:9876` — server vẫn
  chạy, chỉ các lệnh gọi Blender mới cần Blender đang mở.

Kiểm chứng đầy đủ hơn (tạo cube + rig, nhập GLB thật 21 xương, chạy
template Python qua MCP, kiểm lại bằng Blender headless): xem
`TRIAL-REPORT.md` trong `~/workspace/mcp-for-blender-trial/` và mục v5.4
trong `README.md`.

## Giới hạn thật

- Trang GitHub Pages trên điện thoại KHÔNG gọi trực tiếp được MCP trên máy
  khác — cần CLI/cầu nối hoặc cùng mạng LAN + IP máy Blender.
- Repo `SSobol77/blender-3d-plugin` chưa thử, không chạy code của nó.
- `get_addon_status` lỗi đã biết: `No module named 'blender_mcp.config'`
  (checkout thiếu file, không ảnh hưởng tool chính).
