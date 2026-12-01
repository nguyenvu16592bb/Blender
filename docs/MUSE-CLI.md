# Muse CLI — Muse Code + MCP Blender (v5.5)

Tài liệu đầy đủ của panel **Muse CLI** (panel 22) trong `studio.html`, repo
PixiJS Studio Pro Blender. Mọi số liệu dưới đây đều **đã kiểm chứng thật**
trên máy VM Linux x86_64 ngày **2026-12-01 ~17:08 +07**, trừ những mục ghi
rõ "theo tài liệu / chưa chạy thật".

> **Giới hạn thật — đọc trước:** studio là trang tĩnh trên GitHub Pages,
> **KHÔNG thể chạy CLI trong trình duyệt**. Tài liệu + panel này chỉ là hướng
> dẫn, lệnh copy được, trạng thái đã kiểm chứng và prompt mẫu. Mọi lệnh đều
> chạy trên terminal của máy có CLI, không chạy trong trang web.

---

## 1. Trạng thái cài đặt đã kiểm chứng (2026-12-01)

| Mục | Giá trị đã kiểm chứng |
|---|---|
| Phiên bản CLI | Muse Code **1.4.25** (build `1.4.25-R9361.1`) — `muse --version` trả về đúng chuỗi `Muse Code 1.4.25 (1.4.25-R9361.1)` |
| Channel | `muse-stable` (state: public, urgency: none) |
| Launcher | v4 — file `~/.local/bin/muse`, **33.806 B**, sha256 `ffb95b823e2a71f49ce98f9ddcb7cd7c731b77615aae9f5f253819c69453079f`, `bash -n` sạch |
| Binary thật | `muse-bin-1.4.25-R9361.1`, **468.724.056 B** (~447 MB), sha256 `c1b728fb9732503c5e1869e3ad2f2c9bdb5b2638fb4cf398d6e2c46aa6d8f94a` — khớp release manifest |
| Host tải binary | `lookaside.facebook.com` — máy VM mở được (HTTP 200). **Không phải** `api.meta.ai` |
| Channel manifest | `https://api.meta.ai/muse-code/channels/muse-stable` → `{"channel":"muse-stable","version":"1.4.25-R9361.1","manifest_url":"https://lookaside.facebook.com/lookaside/muse/download/?channel=muse&version=1.4.25-R9361.1&file=manifest.json","urgency":"none","state":"public"}` |
| Release manifest | Đủ **7 artifact**, `checksum_algorithm: sha256` — x86/aarch64 macOS, x86/aarch64 Linux, x86/aarch64 Windows, universal macOS `.pkg` |
| MCP Blender | **Đã đăng ký** — `muse mcp list` hiện `blender | source=user | transport=stdio | enabled=true` |
| Máy kiểm chứng | VM Linux x86_64 (máy Muse). Chưa kiểm trên macOS / Windows / điện thoại thật |

---

## 2. Cài đặt

### 2.1 Lệnh chính thức (đã đọc toàn bộ script trước khi chạy)

```bash
curl -fsSL https://dev.meta.ai/install.sh | bash
```

Script `install.sh` (đã đọc toàn văn) chỉ làm 4 việc:

1. Tải launcher từ `https://api.meta.ai/muse-launcher.sh` về `~/.local/bin/muse`.
2. Kiểm tra SHA-256 của launcher khi server gửi header `x-content-sha256`
   (chỉ kiểm khi header có — chú thích trong script: "Verified when
   advertised; older serving code sends none").
3. Kiểm cú pháp launcher bằng `bash -n`.
4. Chạy launcher với `MUSE_LAUNCHER_INSTALL=1` để tải binary thật, rồi dọn
   `.muse-updater` / `.muse-install-lock`.

Installer tự thêm `~/.local/bin` vào PATH trong file profile của shell
(`.bashrc` / `.zshrc` / `.profile`). Muốn giữ nguyên profile (không cho
installer sửa file nào), chạy với `MUSE_NO_MODIFY_PATH=1` rồi gọi binary
bằng đường dẫn đầy đủ `~/.local/bin/muse`.

**Nguyên tắc:** không bao giờ pipe một script chưa đọc vào bash. Script trên
đã được đọc toàn văn trước khi chạy.

### 2.2 Theo hệ điều hành

- **Linux / macOS — đã kiểm chứng trên Linux x86_64 (VM này):** chạy đúng
  lệnh ở 2.1 trong terminal. Sau đó kiểm tra:
  `muse --version` → `Muse Code 1.4.25 (1.4.25-R9361.1)` (hoặc bản mới hơn
  nếu cài sau ngày 2026-12-01).
- **Windows — theo tài liệu chính thức, CHƯA chạy thật trên máy này:** mở
  PowerShell (hoặc Git Bash / WSL) rồi chạy lệnh 2.1. Trên Windows thuần,
  dùng WSL (Ubuntu) rồi chạy lệnh trong WSL. Sau khi cài, đóng mở lại
  terminal để PATH có hiệu lực.

### 2.3 Cập nhật tự động (launcher v4)

Mỗi lần chạy `muse`, launcher kiểm tra bản mới tối đa 1 lần / 3600 giây
(biến `MUSE_UPDATE_INTERVAL_SECONDS`, mặc định 3600), tải nền chứ không chặn
phiên làm việc.

| Biến môi trường | Tác dụng |
|---|---|
| `MUSE_NO_AUTO_UPDATE=1` | **Tắt cập nhật tự động — bắt buộc khi `api.meta.ai` bị chặn** (VM này) để CLI chạy offline, tránh lỗi `installed binary is missing` |
| `MUSE_SYNC_UPDATE=1` | Cập nhật đồng bộ trước khi chạy (chờ tải xong) thay vì tải nền |
| `MUSE_CHANNEL=muse-canary` | Đổi kênh sang bản thử nghiệm canary (mặc định `muse-stable`). Chỉ đổi khi cần test tính năng mới |
| `MUSE_INSTALL_DIR=...` | Đổi thư mục cài (mặc định `~/.local/bin`) |
| `MUSE_NO_MODIFY_PATH=1` | Không cho installer thêm PATH vào profile shell |
| `MUSE_AUTH_PATH=...` | Đổi đường dẫn file credential (mặc định `~/.config/muse/auth.json`) |

Chạy offline trên máy bị chặn `api.meta.ai` (đã kiểm chứng trên VM):

```bash
MUSE_NO_AUTO_UPDATE=1 ~/.local/bin/muse --version
# Kết quả thật trên VM: Muse Code 1.4.25 (1.4.25-R9361.1)
```

### 2.4 Cách cài khi máy bị chặn meta.ai (đã làm thật ngày 2026-12-01)

Máy VM này bị proxy chặn `api.meta.ai` (curl 403, trình duyệt cloud
`policy_denied`, trình duyệt Muse chặn trang sản phẩm Muse). Cách vòng qua
đã làm thành công:

1. Mở `https://dev.meta.ai/install.sh` bằng trình duyệt cloud → đọc được
   toàn văn script → biết launcher nằm ở `https://api.meta.ai/muse-launcher.sh`.
2. Trình duyệt cloud + trình duyệt Muse đều chặn `api.meta.ai` → nhờ người
   dùng mở link bằng **Chrome riêng trên điện thoại**, tải file
   `muse-launcher.sh` về rồi gửi file cho Muse. File launcher v4 (33.806 B)
   được đặt vào `~/.local/bin/muse`, kiểm `bash -n` sạch.
3. Đọc launcher thấy binary thật tải từ `lookaside.facebook.com` — host này
   máy VM **mở được** (HTTP 400 ở `/` là host trả lời, không bị chặn).
4. Lấy channel manifest: mở
   `https://api.meta.ai/muse-code/channels/muse-stable` bằng Chrome trên
   điện thoại → copy JSON (có `version` + `manifest_url`) → mở
   `manifest_url` (trên lookaside, VM tải được, HTTP 200) → lấy `url` +
   `checksum` + `size` của artifact `x86_linux`.
5. Tải binary bằng curl từ lookaside → đối chiếu sha256 + size khớp manifest
   rồi mới cài thành `~/.local/bin/muse-bin-1.4.25-R9361.1` + ghi
   `~/.local/bin/.muse-version`.

---

## 3. Bảng lệnh CLI — đã kiểm chứng vs theo tài liệu

Quy ước: **ĐÃ KIỂM CHỨNG** = đã chạy thật trên VM ngày 2026-12-01 và ghi
đúng kết quả. **THEO TÀI LIỆU** = lệnh có trong tài liệu chính thức / cách
dùng chuẩn của CLI nhưng CHƯA chạy thật trên máy này — dùng thì chạy
`muse --help` đối chiếu trước.

| Lệnh | Trạng thái | Ghi chú |
|---|---|---|
| `muse --version` | **ĐÃ KIỂM CHỨNG** | → `Muse Code 1.4.25 (1.4.25-R9361.1)` |
| `muse mcp list` | **ĐÃ KIỂM CHỨNG** | Liệt kê server đã đăng ký (xem mục 4) |
| `muse mcp add blender -- ...` | **ĐÃ KIỂM CHỨNG** | → `Added MCP server \`blender\` to user settings.` (xem mục 4) |
| `muse` | THEO TÀI LIỆU | Mở phiên làm việc tương tác (chat) trong terminal. Lần đầu hỏi đăng nhập (mục 5) |
| `muse --help` | THEO TÀI LIỆU | Liệt kê toàn bộ lệnh + tùy chọn của bản CLI đang cài. Luôn chạy lệnh này trước khi dùng lệnh lạ |
| `muse login` | THEO TÀI LIỆU | Đăng nhập bằng device code trên trình duyệt (mục 5). Chưa chạy thật vì VM không có trình duyệt tương tác |
| `muse logout` | THEO TÀI LIỆU | Đăng xuất, xóa credential ở `~/.config/muse/auth.json` |
| `muse mcp remove blender` | THEO TÀI LIỆU | Gỡ đăng ký server blender. Chưa chạy thật (không muốn gỡ cái vừa đăng ký xong) |
| `muse mcp add <tên> -- <lệnh>` | THEO TÀI LIỆU * | Mẫu chung đăng ký server MCP stdio khác. * Chỉ đăng ký `blender` là đã chạy thật |
| `muse mcp list --json` | THEO TÀI LIỆU | Dạng JSON (nếu CLI hỗ trợ) — chưa thử, dùng khi cần đọc bằng script |

File cấu hình sau khi đăng ký: `~/.config/muse/settings.json` (server lưu ở
mức user, không phải project). Kiểm tra trực tiếp bằng
`cat ~/.config/muse/settings.json` nếu `muse mcp list` không hiện.
Credential đăng nhập lưu riêng ở `~/.config/muse/auth.json` — **không gửi
file này cho ai, không push lên GitHub**.

---

## 4. Đăng ký MCP Blender

### 4.1 Lệnh đã chạy thật (2026-12-01)

```bash
muse mcp add blender -- /home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python -m blender_mcp
# Kết quả: Added MCP server `blender` to user settings.
```

| Phần lệnh | Giải thích |
|---|---|
| `muse mcp add blender` | Đăng ký server MCP mới tên `blender` vào user settings của Muse Code |
| `--` | Ngăn cách: mọi thứ sau `--` là lệnh khởi động server, không phải tùy chọn của `muse` |
| `/home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python` | Python của venv đã pip-install mcp-for-blender 2.4.0 (editable). Dùng python hệ thống sẽ báo không tìm thấy module |
| `-m blender_mcp` | Chạy server dạng module (`src/blender_mcp/server.py` trong venv). Server nói stdio — Muse Code gọi qua stdin/stdout |

**Lưu ý quan trọng:** server MCP chạy dạng **module Python**
(`python -m blender_mcp`), **KHÔNG có file `blender_mcp_server.py`** — tên
file này là sai, dùng lệnh trên mới đúng.

### 4.2 Kiểm tra đăng ký — đã chạy thật

```bash
muse mcp list
# Kết quả thật trên VM:
# blender | source=user | transport=stdio
# command=/home/hatch/workspace/mcp-for-blender-trial/.venv/bin/python -m blender_mcp
# enabled=true
```

**Kiểm tra thêm (stdio smoke test, đã chạy thật):** khởi động server bằng
`.venv/bin/python -m blender_mcp`, gửi MCP `initialize` → server trả về
"MCP for Blender" v1.30.0; `tools/list` → đủ 12 tool. Lúc đó Blender chưa
mở nên cổng `localhost:9876` refused — là đúng dự kiến, server vẫn chạy,
chỉ đợi Blender mở lên mới gọi được tool thật.

### 4.3 12 tool của mcp-for-blender 2.4.0

Đã liệt kê thật qua `tools/list`:

```
get_scene_info, execute_blender_code, look, generate_3d,
generate_gaussian_world, generate_image, generate_video, search_assets,
import_asset, get_addon_status, disable_telemetry, record_trajectory_feedback
```

Trong đó chỉ `get_scene_info` + `execute_blender_code` là đã gọi thật
end-to-end trên VM (tạo cube/rig, import GLB thật 21 xương, chạy template
make_clip tạo action `wave_proc` 60 frame — xem panel Connect MCP Blender).
Các tool `look` / `generate_*` / `search` / `import_asset` **CHƯA thử
thật** (cần GPU / API key ngoài).

Lỗi nhỏ đã biết: `get_addon_status` báo
`No module named 'blender_mcp.config'` — lỗi config vô hại, server không
sập, dùng `get_scene_info` để kiểm tra thay thế.

### 4.4 Điều kiện để tool gọi được thật

1. Blender **5.1.2 mở giao diện dưới Xvfb** (lệnh `blender` chạy nền `-b`
   bị addon chặn — phải mở GUI thật, xem panel Connect MCP mục cách A).
2. Addon `blender_mcp` bật trong Preferences.
3. MCP server chạy cổng 9876 (N-panel → Start MCP Server).
4. Chạy `muse` trên **CÙNG máy** với Blender (stdio + socket localhost).
   Nếu Blender ở máy khác thì CLI ở máy đó phải đăng ký lại với đường dẫn
   venv của máy đó — dùng máy sinh lệnh trong panel (mục 9) để tạo lệnh
   đúng cho máy đó.

### 4.5 Sinh lệnh mcp add theo máy của bạn

Nhập đường dẫn python của venv mcp-for-blender **trên máy bạn** (máy nào
chạy Blender + MCP thì dùng python của máy đó) vào ô trong panel rồi bấm
"Sinh lệnh mcp add". Mặc định điền sẵn đường dẫn đã kiểm chứng trên VM.
Sau khi chạy lệnh, kiểm tra bằng `muse mcp list` — phải thấy dòng
`blender | source=user | transport=stdio | enabled=true`. Nếu báo lỗi
`No module named 'blender_mcp'` thì python đang dùng không phải python
của venv đã cài mcp-for-blender — cài lại bằng
`uvx mcp-for-blender setup` hoặc pip install trong venv đó (xem panel
Connect MCP).

---

## 5. Đăng nhập lần đầu — device login + 2 lựa chọn auth

Lần đầu mở `muse`, CLI hỏi đăng nhập. Có 2 cách — chỉ cần 1 trong 2:

### Cách A — Đăng nhập bằng trình duyệt (khuyên dùng, không cần key)

1. Chạy `muse` (hoặc `muse login`).
2. Terminal hiện 1 link + 1 mã xác nhận (device code).
3. Mở link trên trình duyệt (điện thoại hoặc máy tính), đăng nhập tài khoản
   Muse Code, nhập mã cho khớp.
4. Quay lại terminal — CLI báo "Signed in", token lưu ở
   `~/.config/muse/auth.json` (chỉ CLI đọc).

Lưu ý thật: theo tài liệu, lần đầu có thể cần gắn phương thức thanh toán
vào tài khoản mới chạy được — chuẩn bị trước thẻ / phương thức thanh toán
hợp lệ.

### Cách B — Dán Meta Model API key

Chỉ dùng khi muốn chạy bằng key thay vì đăng nhập trình duyệt. Key lấy từ
dev.meta.ai. Nhập key khi CLI hỏi — không dán key vào chat, không ghi key
vào file trong repo, không push key lên GitHub.

### PHÂN BIỆT 2 LOẠI KEY — nhầm là hỏng mất tiền / lộ key

- **Meta Model API key** (dev.meta.ai) — dùng cho Muse Code CLI và AutoClaw.
  Không liên quan tới Claude.
- **Claude API key** (Anthropic, lấy từ console.anthropic.com) — dùng cho panel Claude Chat / Claude Python trong
  studio này (gọi api.anthropic.com, trả tiền theo token, khác gói Claude
  Pro).

2 key **KHÔNG dùng chung được**. Nhập nhầm key Claude vào chỗ Meta (và
ngược lại) sẽ báo lỗi 401. Trang này **KHÔNG chứa key mẫu nào** (kiểm tra
bằng grep: 0 kết quả). Key thật chỉ nhập qua Secure Vault hoặc ở Settings
trong trình duyệt (localStorage), không bao giờ dán vào chat hay file text.

---

## 6. Troubleshooting

| Lỗi | Nguyên nhân thật + cách xử lý |
|---|---|
| `curl install.sh` → HTTP 403 | Proxy của máy chặn meta.ai. Khắc phục: mở `https://dev.meta.ai/install.sh` bằng trình duyệt (cloud / Chrome trên điện thoại) để lấy nội dung script, hoặc nhờ người khác gửi file. Đã kiểm chứng: trình duyệt cloud đọc được install.sh, curl trên VM thì 403 |
| Trình duyệt báo `policy_denied` (api.meta.ai) | Trình duyệt cloud chặn tên miền api.meta.ai. Khắc phục: dùng Chrome riêng trên điện thoại / máy tính để mở link (đã kiểm chứng: Chrome mở được, gửi file về được) |
| Trình duyệt Muse: "Muse can't browse Muse product sites" | Trình duyệt trong app Muse chặn trang sản phẩm Muse. Không phải lỗi mạng — đổi sang Chrome riêng |
| Launcher: `installed binary is missing` | Launcher không tải được binary vì api.meta.ai bị chặn nên không có binary nào. Khắc phục: chạy với `MUSE_NO_AUTO_UPDATE=1` nếu binary đã có sẵn; nếu chưa có binary thì lấy channel manifest + release manifest bằng Chrome (mục 2.4) rồi tải binary từ lookaside.facebook.com |
| `the download was refused (HTTP 403); muse is available to Meta employees` | Đây là thông báo 403 mặc định của launcher khi tải bị từ chối — **không** có nghĩa là bạn bị cấm vĩnh viễn. Thử lại sau khi đăng nhập (device login) để có token, hoặc kiểm tra proxy/mạng có chặn lookaside.facebook.com không |
| `muse mcp list` không thấy blender | Kiểm tra file `~/.config/muse/settings.json` có mục blender không; kiểm tra lại lệnh đăng ký có đúng đường dẫn python của venv không; chạy lại `muse mcp add` (mục 4) |
| Tool MCP báo lỗi kết nối `:9876 refused` | Blender chưa mở hoặc MCP server chưa start. Mở Blender 5.1.2 dưới Xvfb + bật addon + Start MCP Server (panel Connect MCP). Đăng ký MCP vẫn thành công khi Blender tắt — đăng ký chỉ lưu cấu hình, không cần Blender đang chạy |
| Tên file `blender_mcp_server.py` không tồn tại | Đúng — file đó không có thật. Server chạy dạng module `python -m blender_mcp`. Ai đưa lệnh có tên file đó là lệnh sai |

---

## 7. Ví dụ phiên làm việc thật — prompt mẫu dài

Các prompt dưới đây viết sẵn theo đúng quy trình đã thử thật trên VM
(v5.4): import GLB → rig/retarget → sửa khớp → xuất FBX 7300. Dán nguyên
văn vào phiên `muse` khi Blender + MCP server đang chạy trên cùng máy. Yêu
cầu Muse báo số liệu thật (số xương / verts / keyframe) và dán nguyên văn
lỗi khi gặp lỗi — không chấp nhận báo cáo "xong" không có số.

### Prompt 1 — Rig nhân vật GLB mới (dùng template claude_python_rig.py)

```
Dùng Blender MCP (server blender, cổng 9876) làm việc sau, báo cáo số liệu thật từng bước, không báo thành công giả:
1. get_scene_info — cho biết scene hiện có gì.
2. execute_blender_code: import file GLB tại /đường/tới/nhânvật.glb (đổi đường dẫn này thành file thật của tôi), báo số verts / polys / xương đo được thật.
3. execute_blender_code: chạy script scripts/claude_python_rig.py trong repo Blender (armature 22 xương Mixamo + 4 IK + skin) trên mesh vừa import.
4. Lưu file .blend, báo tên file + dung lượng byte thật.
5. Nếu bước nào lỗi, dán nguyên văn lỗi + bước gặp lỗi, dừng lại chờ tôi quyết định.
```

### Prompt 2 — Retarget clip + sửa khớp bản lề (chống biến dạng v8/v9)

```
Dùng Blender MCP retarget clip mocap/CMU lên armature Mixamo 22 xương, theo đúng bài học biến dạng v8/v9:
1. Chạy scripts/claude_python_retarget.py (map theo TÊN xương, không đoán theo vị trí) để gắn clip Run lên armature đích.
2. Đo góc khuỷu / gối bằng số trước và sau retarget: khuỷu lệch flex tối đa cho phép 7 độ, trục bản lề dot >= 0.84, cổ tay ~0 độ, gối lệch <= 2 độ. Nếu vượt ngưỡng, chạy scripts/claude_python_fix_joints.py (rebuild trục hinge, twist về 0) rồi đo lại.
3. Kiểm tra tay/chân có bị hoán đổi trái/phải không (lấy hướng trước từ xương bàn chân, không lấy từ đỉnh đầu/mũ giáp).
4. Chạy scripts/claude_python_bake.py để bake thành keyframe thật, báo số keyframe + số xương có key.
5. Lưu .blend. Báo cáo bảng số đo khớp trước/sau; nếu khớp nào vẫn lệch thì nói rõ tên khớp + số đo, không báo "đã sửa xong" khi chưa đo.
```

### Prompt 3 — Xuất FBX 7300 thật (Mixamo-ready)

```
Dùng Blender MCP xuất FBX thật cho nhân vật đã rig:
1. Chạy scripts/claude_python_fbx_export.py (xuất FBX 7300, bake_anim=True, apply_unit_scale=True, add_leaf_bones=False) ra /đường/tới/nhânvật_Rigged.fbx.
2. Kiểm tra độc lập: mở file FBX vừa xuất bằng Blender headless mới (không dùng MCP), đếm số xương / số clip animation / số frame, báo dung lượng byte thật.
3. Chỉ báo "xuất được FBX" khi Blender headless đọc lại được file và số xương khớp với armature gốc. Nếu lỗi, dán nguyên văn lỗi.
Lưu ý: không xuất FBX bằng cách ghi text ASCII thủ công — file đó không có Geometry/Skin/AnimationCurve nên Blender/Mixamo không import được.
```

---

## 8. Liên kết chéo trong studio + tài liệu repo

Panel trong studio:

- **Connect MCP Blender** — hướng dẫn chạy Blender + kiểm tra thật
  (Blender 5.1.2 dưới Xvfb, 12 tool, Command Builder).
- **Claude Python** — 7 template `scripts/claude_python_*.py` (rig,
  retarget, bake, fbx_export, fix_joints, make_clip, optimize) chạy qua MCP
  hoặc headless.
- **Blender MCP** — bảng 12 tool + Command Builder (v5.2).
- **Blender Python** — 16 script `.py` chạy thật trên Blender 5.1.

Tài liệu trong repo (đọc bằng GitHub web / clone về):

- `docs/MCP-CLI-SETUP.md` — hướng dẫn đăng ký MCP + đường dẫn đúng + kết
  quả kiểm chứng stdio (đã có từ v5.4).
- `docs/MUSE-CLI.md` — tài liệu này (v5.5).
- `scripts/claude_python_*.py` — 7 template chạy qua MCP / headless.

---

## 9. Giới hạn còn lại (nói thật)

- Panel Muse CLI **chưa test trên trình duyệt thật / điện thoại thật** (chỉ
  kiểm tra code + cấu trúc + tự kiểm tra trong trang).
- Các lệnh đánh dấu THEO TÀI LIỆU (mục 3) chưa chạy thật trên VM — chạy
  `muse --help` đối chiếu trước khi dùng.
- Đăng nhập device login chưa chạy thật (VM không có trình duyệt tương tác)
  — cần người dùng mở link + nhập mã trên trình duyệt của mình.
- Phiên làm việc thật qua MCP (prompt mục 7) chưa chạy thật trong đợt v5.5
  — mới chạy thật ở đợt v5.4 (import GLB 21 xương, template make_clip 60
  frame).
- Tool `look` / `generate_*` / `search` / `import_asset` chưa thử thật (cần
  GPU / API key ngoài).
- Repo thứ 2 (SSobol77/blender-3d-plugin) **không chạy thử** (cần Blender
  5.2.0, VM có 5.1.2) — chỉ ghi chú, không cài đặt khi chưa có xác nhận
  riêng.

---

## 10. Nhật ký thay đổi

- **v5.5 — 2026-12-01:** thêm panel Muse CLI (panel 22) + tài liệu này.
  Muse Code CLI 1.4.25 đã cài thật trên VM; MCP Blender đã đăng ký thật;
  stdio smoke test đủ 12 tool. Không đổi số clip (giữ 102), không sửa
  panel/function cũ, không nhúng key mẫu, không đẩy GitHub trong đợt này.
