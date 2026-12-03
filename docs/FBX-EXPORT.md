# Chuẩn xuất FBX của mình (RigClaude) — Blender 5.1.2, FBX 7400

> **Ghi rõ ngay từ đầu: đây là chuẩn xuất FBX CỦA MÌNH, KHÔNG phải copy từ
> Claude Pro.** Claude Pro trong cuộc trò chuyện được share **CHƯA TỪNG xuất
> FBX thành công** (máy họ không có Blender — nhắc lại 3 lần), không có file
> .fbx kết quả nào, không nêu phiên bản FBX, trục, đơn vị, bake hay không; bảng
> thiết lập xuất FBX trong rigclaude.html không đọc được từ link share. Nghĩa
> là **không có chuẩn FBX của Claude Pro để làm giống** — cách dưới đây là
> cách mình xuất bằng Blender thật trên VM, đã đo + kiểm chứng bằng
> `validate-fbx` + import lại.

## 1. Chuỗi công cụ

| Mục | Giá trị thật |
|---|---|
| Blender | **5.1.2** thật trên VM: `~/workspace/blender/blender-5.1.2-linux-x64/blender` (headless, không GPU) |
| Lệnh | `python3 scripts/rigclaude.py fbx in.glb out.fbx [--blender PATH] [--decimate 1.0]` hoặc `rigclaude.py all in.glb out/ [--blender PATH]` (analyze → fix → optimize → fbx) |
| Đầu vào | GLB (đã qua `fix`/`optimize` hoặc file gốc) — import bằng `bpy.ops.import_scene.gltf`. Nếu clip là root-motion (nhân vật đi khỏi gốc), chạy trước `python3 scripts/rigclaude.py rootextract in.glb in_root.glb` để tách chuyển động XZ ra root bone riêng rồi mới xuất FBX (xem H.12.4 trong `RIGCLAUDE-TEST-GUIDE.md`) |
| Đầu ra | FBX binary, **phiên bản 7400** (đo thật bằng `validate-fbx`, xem §4) |

## 2. Thiết lập xuất (đọc đúng từ `BLENDER_SCRIPT` trong `scripts/rigclaude.py`)

```python
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
# vertex group: giới hạn tối đa 4 xương/đỉnh + chuẩn hóa lại
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.export_scene.fbx(
    filepath=dst, use_selection=False, object_types={"ARMATURE", "MESH"},
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
    axis_forward="-Z", axis_up="Y",
    use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=False,
    add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
    use_armature_deform_only=True,
    bake_anim=True, bake_anim_use_all_bones=True,
    bake_anim_use_nla_strips=False, bake_anim_use_all_actions=True,
    bake_anim_force_startend_keying=True, bake_anim_step=1.0,
    bake_anim_simplify_factor=1.0,
    path_mode="COPY", embed_textures=True)
```

Giải thích từng nhóm thiết lập (vì sao chọn như vậy):

- **Trục:** `axis_forward="-Z", axis_up="Y"` — chuẩn FBX của Blender (Y up,
  mặt −Z). GLB gốc cũng Y up, mặt +Z nên import glTF vào Blender rồi xuất
  FBX giữ nguyên hướng nhân vật, không cần xoay tay.
- **Đơn vị:** `apply_unit_scale=True` + `apply_scale_options="FBX_SCALE_ALL"`
  — Blender làm việc bằng mét, FBX ghi theo đơn vị cm của nó nhưng scale
  được áp cho toàn scene nên nhân vật ra đúng chiều cao mét khi đọc lại.
  **Lưu ý:** file FBX Mixamo gốc dùng cm — trang `phân tích.html` phát hiện
  FBX cm bằng cách: nếu chiều cao đo được H > 10 m thì nghi là cm và chia
  100 (sửa B5). File FBX do mình xuất KHÔNG gặp vấn đề này vì scale đã áp
  đúng lúc xuất.
- **Bake animation:** `bake_anim=True`, bake **mọi xương**
  (`bake_anim_use_all_bones=True`), bake **mọi action**
  (`bake_anim_use_all_actions=True`, `use_nla_strips=False`) — mỗi action
  trong Blender thành **một AnimationStack riêng** trong FBX (xem §4: 4 clip
  → 4 stack + 4 take). `bake_anim_step=1.0` (bake từng frame, không bỏ frame),
  `simplify_factor=1.0` (không lược key — key đã được `optimize` giảm trước
  đó nếu cần), `force_startend_keying=True` (ép key ở frame đầu/cuối để
  vòng lặp không mất điểm nối).
- **Xương:** `add_leaf_bones=False` (không thêm xương lá giả — giữ đúng số
  xương gốc), `primary_bone_axis="Y"`, `secondary_bone_axis="X"`,
  `use_armature_deform_only=True` (chỉ xuất xương deform — xương control/IK
  không lọt vào FBX).
- **Mesh:** `use_mesh_modifiers=True` (áp modifier, kể cả Decimate khi dùng
  `--decimate < 1.0`), `mesh_smooth_type="FACE"`, `use_tspace=False`
  (không xuất tangent space — engine tự sinh khi cần).
- **Texture:** `path_mode="COPY", embed_textures=True` — texture nhúng trong
  file FBX, không cần file ngoài đi kèm.
- **Vertex group:** giới hạn 4 xương/đỉnh + chuẩn hóa — khớp giới hạn GPU
  (4 xương/đỉnh) và ngưỡng `R.influences` của bộ test.

## 3. Cách chạy (VM, không cần PC của user)

```bash
cd ~/workspace/Blender/scripts
# Xuất FBX từ 1 file GLB:
python3 rigclaude.py fbx ../../hoathuong2-4clips-work/hoathuong2_rigged_4clips_fix4.glb out.fbx \
  --blender ~/workspace/blender/blender-5.1.2-linux-x64/blender
# Pipeline đầy đủ (analyze → fix → optimize → fbx):
python3 rigclaude.py all ../../hoathuong2-4clips-work/hoathuong2_rigged_4clips_fix4.glb out/ \
  --blender ~/workspace/blender/blender-5.1.2-linux-x64/blender
```

`export_fbx()` chạy Blender nền (`blender -b --factory-startup -P <script>`),
kiểm tra chuỗi `RIGCLAUDE_FBX_OK` trong stdout — không có chuỗi này thì báo
thất bại, không tạo file giả. Nếu không tìm thấy Blender: báo rõ "Không tìm
thấy Blender" và dừng (không tạo file giả, không bịa kết quả).

### Cách chạy từ trình duyệt (nút "Xuất FBX")

Không cần gõ lệnh tay: sau khi sửa file trong `RigPython.html` (nút "Chạy fix
trong trình duyệt (Pyodide)" — file `<tên>_fixed.glb`) hoặc trong
`phân tích.html` (sửa trong trình duyệt — file `<tên>_fixed_pt.glb`), bấm nút
**"Xuất FBX"** (có ở mục 05 + mục 08 APG của `RigPython.html`, và ở mục 06 /
03b / 07 của `phân tích.html`): modal hiện đúng câu lệnh
`python3 rigclaude.py fbx <tên GLB đã sửa> <tên>.fbx` cho file đang giữ trong
bộ nhớ + nút tải GLB đã sửa để gửi kèm cho Muse chạy hộ (mục 10
`RigPython.html`). **Trình duyệt không xuất FBX trực tiếp được** — FBX ASCII
nhanh trong trình duyệt đã bỏ (writer trong `studio.html` chưa từng kiểm nhập
bằng Blender/Mixamo thật — chỉ kiểm cấu trúc); đường duy nhất cho file FBX
nhập được thật là lệnh `fbx` trên đây.

## 4. Kết quả đo thật — file Hòa Thượng 2 fix4 qua `rigclaude.py all`

Chạy thật trên VM: **56,2 s** cho toàn pipeline (so với ~9 s của Claude Pro
trên máy họ — máy họ mạnh hơn; thời gian này là của VM không GPU).

| File | Dung lượng |
|---|---|
| Gốc `hoathuong2_rigged_4clips_fix4.glb` | 1,61 MB |
| Sau `fix` | 1,63 MB (1.631.448 B) |
| Sau `optimize` | 0,85 MB (851.372 B), 52,0 → 21,0 B/đỉnh |
| **FBX xuất ra** | **1,92 MB (1.921.212 B)** |

### `validate-fbx` trên file FBX xuất ra — HỢP LỆ

Lệnh: `python3 rigclaude.py validate-fbx out.fbx` (parser FBX binary thuần
Python trong `rigclaude.py`, không cần Blender — xem `cmd_validate_fbx`).
Kết quả thật:

- Magic Kaydara FBX Binary: PASS
- Version FBX **7400**: PASS (7000 ≤ ver < 8000)
- Đủ node gốc: FBXHeaderExtension / Documents / Definitions / Objects /
  Connections / Takes
- **36 Model, 33 xương (LimbNode), 2 mesh**
- **4 AnimationStack** (`Armature.001|Idle`, `Run`, `ToanPhongCuoc_FBX`,
  `Walk`) + **4 take**
- Skin weights: **33 cluster / 55.349 chỉ số đỉnh / 55.349 trọng số**
  (số chỉ số = số trọng số, không lệch)
- **33 tên xương sạch** (không ký tự lạ)

## 5. Cách kiểm chứng file FBX (làm theo thứ tự)

1. **`validate-fbx`** (nhanh, không cần Blender):
   `python3 rigclaude.py validate-fbx file.fbx` — phải PASS hết các mục
   trên (magic, version 7400, đủ node gốc, đủ xương/mesh/stack/take, số
   index = số weight, tên xương sạch).
2. **Import lại vào scene trống** (Blender 5.1.2 headless trên VM):
   `blender -b --factory-startup -P <script import fbx>` — kiểm số xương
   (33 với fix4 / 41 với LHS) + đủ clip (4 clip) + nhân vật đứng đúng chiều
   cao (~1,998 m với fix4, không phải 180 m — xem lưu ý cm ở §2).
3. **Chạy `rigclaude_test.py` trên file GLB gốc** (FBX không test trực tiếp
   được — test chạy trên GLB; FBX chỉ kiểm bằng validate-fbx + import lại):
   `python3 rigclaude_test.py --json out.json --html out.html file.glb`
   — điểm full suite cuối (42 nhóm, 658 luật): fix4 69, LHS 73, boss1 77.
4. **Chuyển FBX → GLB để test lại nếu cần** (Blender headless):
   đã dùng trong vòng này cho file gốc LHS (`fbx2glb.py`): import FBX rồi
   xuất GLB — lưu ý Blender đặt tên clip dạng UUID
   (`'Armature|... Retarget|Base Layer'`) nên phải đổi tên action thành
   Idle/Run lúc convert thì `LOOP_RE` mới khớp.

## 6. Giới hạn đã biết

- **Claude Pro không có chuẩn FBX để đối chiếu** (xem đầu file) — mọi số
  trên là của mình, đo thật, không mượn số của họ.
- File FBX Mixamo gốc dùng cm + nhân vật nằm dọc trục Z (LHS: cao 1,999 m
  dọc Z, chỉ 0,862 m dọc Y) — đó là đặc điểm của file gốc, không phải của
  file do mình xuất.
- `validate-fbx` chỉ kiểm cấu trúc container + đếm (magic/version/node/
  stack/skin) — không kiểm chất lượng animation (góc khớp, loop, trượt
  chân); chất lượng animation kiểm bằng `rigclaude_test.py` trên GLB.
- Thời gian `all` trên VM (~56 s) chậm hơn máy Claude Pro (~9 s) — do VM
  không GPU; không phải lỗi pipeline.
