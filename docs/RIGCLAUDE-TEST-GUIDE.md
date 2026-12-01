# Cách test file GLB/FBX để kiểm thử + sửa lỗi (RigClaude)

Bộ test + sửa rig/animation cho file GLB đã rig: `scripts/rigclaude.py`
(phân tích / sửa / tối ưu / xuất FBX) và `scripts/rigclaude_test.py`
(bộ test 200+ mục, 5 nhóm S/G/R/A/P). Chạy được 2 cách: trong trình duyệt
(Pyodide, trang `RigPython.html`) hoặc nhờ Muse chạy hộ trên máy chủ.

## 0. Hai cách chạy

### Cách 1 — Chạy trong trình duyệt (RigPython.html)

Mở `RigPython.html` qua HTTP (GitHub Pages hoặc `python -m http.server`),
không mở bằng `file://`. Trang tự nạp Pyodide v0.26.4 (CDN jsDelivr) +
`scripts/rigclaude.py` + `scripts/rigclaude_test.py`, rồi bấm
**Auto Test Pro** để chạy đủ 5 nhóm ngay trong trình duyệt.

Đã kiểm chứng thật: Pyodide v0.26.4, Python 3.12.1, numpy 1.26.4 /
scipy 1.12.0 / Pillow 10.2.0 / matplotlib 3.5.2 đều nạp OK; full suite
trên boss1 v4 cho **89/100, 6 FAIL, 25 WARN, 219 mục, 3 ảnh — khớp 100%
CPython**. Thời gian thật: analyze 43 s, full suite ~5,3 phút (chậm ~5×
CPython), optimize 4,3 s, fix_weights 4,7 s.

Giới hạn của cách 1: **xuất FBX KHÔNG chạy được trong Pyodide**
(cần Blender thật) — muốn xuất FBX thì dùng cách 2. Giới hạn dung lượng
GLB chưa đo được (chỉ biết file v4 3,4 MB chạy được).

### Cách 2 — Nhờ Muse chạy hộ trên máy chủ

Gửi file GLB vào khung chat Muse kèm 1 dòng (mẫu trong `RigPython.html`,
mục 09), ví dụ:

```text
Test giúp file boss1 này: chạy rigclaude_test.py đủ 5 nhóm (cấu trúc/hình học/rig/animation/hiệu năng),
rồi sửa các lỗi FAIL bằng rigclaude.py fix và tối ưu dung lượng bằng optimize, trả lại file GLB đã sửa + báo cáo.
```

Cách này chạy **đầy đủ** mọi tính năng, kể cả xuất FBX qua Blender.

## 1. Kiểm cấu trúc bằng Khronos glTF-Validator

Trước khi chạy bộ test RigClaude, kiểm file có hợp lệ glTF không:

```bash
# Cài 1 lần (cần Node.js)
npm install -g @gltf-transform/cli
# Kiểm 1 file
gltf-transform validate boss1.glb
```

Số đo thật trên boss1: file **v4: 0 lỗi**; file **v2: 924 lỗi
`ANIMATION_DUPLICATE_TARGETS`** (kênh animation bị khai báo 2 lần —
lỗi này `rigclaude.py fix` sửa được, xem mục 5).

## 2. Chạy bộ test 5 nhóm + đọc kết quả

```bash
# Cài lib 1 lần (Python tối thiểu 3.9; numpy BẮT BUỘC, còn lại tùy chọn)
pip install -r scripts/requirements.txt
# hoặc 1 lệnh: tạo venv + cài + kiểm tra import
bash scripts/setup_rigclaude.sh

# Chạy test 1 file, xuất báo cáo HTML + JSON
python scripts/rigclaude_test.py boss1.glb --html test.html --json test.json
# Chỉ xem bệnh nhanh (không xuất báo cáo)
python scripts/rigclaude.py analyze boss1.glb --json report.json
```

### 5 nhóm kiểm tra

| Nhóm | Nội dung |
|------|----------|
| **S** — Cấu trúc glTF | buffer/accessor đúng biên, min/max POSITION, kiểu dữ liệu, index, NaN, normal/quaternion đơn vị, JOINTS/WEIGHTS, IBM, skin chung gốc, **kênh animation trùng**, extension, MIME ảnh |
| **G** — Hình học | tam giác suy biến/trùng, non-manifold, lỗ hở, winding, normal lật, đỉnh lơ lửng, mảnh rời, UV, độ đều texel, đơn vị (m), gốc tọa độ, hướng nhìn +Z |
| **R** — Rig/skin | đủ 15 xương humanoid, xương non-human, đối xứng L/R, số xương, xương dài 0, scale ≠ 1, weight thiếu/>4/không chuẩn hoá, seam lệch weight, gán nhầm xa, mảnh rời skin sai, bind pose, tư thế nghỉ, xương gốc |
| **A** — Animation (từng clip) | khe seam, giãn/co, lật tam giác, xuyên đất, trượt chân, gối/khuỷu gập ngược, bẻ ngang, tay xuyên thân, giật, xương co giãn, biên độ khớp, quaternion đổi dấu, loop, trôi gốc |
| **P** — Hiệu năng | dung lượng, tam giác, ngân sách mobile, draw call, material, bộ nhớ texture GPU, texture không lũy thừa 2, doubleSided, byte/đỉnh, keyframe |

### Điểm và ngưỡng

Điểm = (PASS + ½·WARN) / (PASS + WARN + 2·FAIL) × 100. INFO không tính điểm.

| Chỉ số | WARN | FAIL |
|--------|------|------|
| A.gap (khe seam / chiều cao) | 0,05% | 0,5% |
| A.strain (giãn bề mặt) | 3% | 8% |
| A.flip (lật tam giác) | 1% | 3% |
| A.ground (xuyên đất) | 2% | 5% |
| A.slide (trượt chân) | 3% | 8% |
| A.hyper (gối/khuỷu gập ngược) | 10° | 25° |
| A.penetration (tay xuyên thân) | 3% | 10% |
| A.pop (giật) | 25° | 60° (độ/frame @30fps) |
| A.bonelen (xương co/giãn) | 2% | 10% |
| A.loop (loop tư thế) | 0,5% | 2% |
| A.drift (trôi gốc) | 2% | 10% |
| A.offaxis (gối/khuỷu bẻ ngang) | 35° | 60° |
| A.rom (biên độ khớp) | 1,0× | 1,3× |
| R.misassigned (gán nhầm xương xa) | 10% | 25% |
| R.seam / R.unweighted / R.islands | > 0 là FAIL ngay | |
| P.size (dung lượng) | 20 MB | 100 MB |
| P.tris (tam giác) | 100k | 1M |

Giới hạn biên độ khớp (A.rom): cột sống/ngực 45°, cổ 60°, đầu 70°,
vai 30°, tay trên 150°, cẳng tay 145°, bàn tay 80°, đùi 120°,
cẳng chân 140°, bàn chân 60°, ngón chân 45°.

### Kết quả thật trên boss1 (để đối chiếu)

| File | Điểm | PASS / WARN / FAIL | Ghi chú |
|------|------|--------------------|---------|
| `boss1_rigged_v2.glb` (gốc) | 63/100 | 133 / 42 / 35 (220 mục) | 924 lỗi validator, seam lệch 8409/10459 đỉnh |
| `boss1_rigged_v4_fixed.glb` | 89/100 | 178 / 25 / 6 (219 mục) | 6 FAIL còn lại đều nhóm A (xem mục 6) |
| `boss1_rigged_v4_opt.glb` | 89/100 | 179 / 25 / 6 (220 mục) | Nhẹ hơn v4_fixed 36% (3,45 MB → 2,20 MB), keyframe 11.043 → 4.689 |
| `boss1_rigged_v4_opt_sharp.glb` (2 primitive, lượng tử hoá) | 89/100 | 179 / 25 / 6 (220 mục) | File từng OOM — đã sửa, xem "Fix OOM" dưới |

Chạy `fix` trên bản sao v2: **63 → 87**. Chạy lại `fix` trên v4:
**89 → 90** (chỉ cải thiện biên — 6 FAIL còn lại không sửa được bằng script).

## 3. Kiểm FBX bằng import lại Blender

Xuất FBX (chỉ chạy trên máy có Blender thật — dùng cách 2, hoặc chạy
lệnh dưới trên máy bạn):

```bash
python scripts/rigclaude.py fbx boss1_fixed.glb boss1.fbx --blender "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
# Làm hết 1 lệnh: phân tích → sửa → tối ưu → FBX
python scripts/rigclaude.py all boss1.glb out/ --blender "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
```

Kiểm lại: **import file FBX vừa xuất trở lại vào Blender** và xem
skeleton + animation có đủ không. Lưu ý: Blender 4.x/5.x xuất
**FBX 7400, không phải 7300** — file FBX 7300 cũ (ví dụ một số file
Mixamo/Unity cũ) có thể thiếu tính năng mới; nếu import báo lỗi
version thì xuất lại bằng Blender mới thay vì dùng file cũ.

Chưa kiểm: FBX xuất ra chưa thử import vào Mixamo/Unity — cần thử
trước khi dùng cho sản phẩm thật.

## 4. Kiểm bằng mắt trên trình duyệt + điện thoại

1. Mở trang studio / viewer qua **GitHub Pages** trên trình duyệt máy
   tính: nạp file GLB, phát từng clip, xem khớp tay/chân ở các pose
   gập sâu (ngồi, ngã, đấm, đá).
2. Mở lại đúng trang đó trên **điện thoại thật** (không dùng localhost
   hay máy tính để kết luận): kiểm cùng các clip, xem có giật/lag/khác
   hình không.
3. So với ảnh frame lỗi nặng nhất trong báo cáo HTML của bộ test
   (`test.html` — mục "Frame vỡ nặng nhất").

## 5. Sửa bằng rigclaude.py fix / optimize

```bash
# Sửa skin weights + cấu trúc + animation (mặc định rebuild)
python scripts/rigclaude.py fix in.glb fixed.glb
# Chỉ hàn seam, không tính lại weight
python scripts/rigclaude.py fix in.glb fixed.glb --mode weld --smooth 1
# Khóa đuôi/váy vào 1 xương (ví dụ đuôi boss1 khóa theo Hips)
python scripts/rigclaude.py all boss1_rigged_v2.glb out/ --lock "Hips:z<-0.135,y<0.39"
# Tối ưu dung lượng (giảm keyframe, lượng tử hoá đỉnh, nén texture)
python scripts/rigclaude.py optimize fixed.glb opt.glb
# Tắt từng bước sửa animation khi cần: --no-plant --no-hinge --no-ground --no-anim-fix
```

Số đo thật của lệnh `fix` trên boss1 v2 (log `fix`): bỏ 924 kênh trùng,
khoá chân 1.069 frame, lật gối/khuỷu 1.649 frame, gỡ tay xuyên thân
547 frame (3 lượt), sửa 314 normal lật, hàn 25.053 đỉnh.

## 6. Kiểm lại sau sửa

```bash
# Test lại file đã sửa, so với lần trước (bảng 2 cột có sẵn trong RigPython.html, mục 05)
python scripts/rigclaude_test.py boss1_fixed.glb boss1.glb --html test_after.html --json test_after.json
```

Lặp lại vòng test → sửa → test lại cho đến khi hết FAIL sửa được.
Lịch sử các lần test lưu trong `RigPython.html` (mục 07, localStorage)
để thấy lỗi giảm dần.

### Giới hạn phải nhớ

- **Test tự động không thay được mắt người** xem khớp tay/chân.
  Bài học v8/v9 UniRig: đo số đạt (tay/chân đi đủ xa, test PASS) mà
  mắt vẫn thấy biến dạng khớp — luôn kiểm bằng mắt sau khi sửa (mục 4).
- **6 FAIL còn lại trên boss1 v4 không sửa được bằng script:**
  Death strain 13,69%, Death flip 5,39%, Crouch strain 8,11%,
  Sit strain 8,06%, Run flip 3,17%, Kick ROM 1,65× (cổ chân 99°,
  giới hạn 60°). Nguyên nhân: khớp xoay quá đà trên thân to bè, vượt
  giới hạn của Linear Blend Skinning — cần xương phụ (twist/corrective),
  blend shape sửa dáng, hoặc giảm biên độ khớp trong Blender.
- Venv chỉ-numpy vẫn chạy đủ suite (88/100 trên v4, 2 mục P thành
  INFO) nhưng chậm (19m39s, knn brute-force) và optimize bỏ qua nén
  texture (+269 KB).

## Phụ lục: các patch so với bản gốc + fix OOM

File trong repo là **bản patched** (đã kiểm chứng bằng venv sạch,
venv chỉ-numpy và Pyodide):

- `scipy` thiếu: `weld_ids` dùng lưới numpy, `graph_dijkstra` dùng
  heapq, `knn` dùng brute-force numpy — có WARN rõ, kết quả tương
  đương. Sửa cả lỗi tiềm ẩn: nếu `import scipy.sparse` được nhưng
  `cKDTree` lỗi thì bản gốc để `_KD` chưa định nghĩa → NameError.
- `Pillow` thiếu: `optimize` báo WARN khi bỏ qua nén texture (bản gốc
  bỏ qua lặng lẽ); `check_perf` báo P.texmem/P.npot là INFO "bỏ qua"
  thay vì PASS giả 0 MB.
- `matplotlib` thiếu: báo WARN thay vì mất lặng ảnh minh họa.
- **Fix OOM trong `dequantize_view` (2026-12-01):** tính ma trận D
  **một lần từ IBM gốc, trước khi chạm vào bất kỳ accessor nào**.
  Bản cũ tính lại D sau mỗi primitive, nhưng IBM đã bị ghi đè bằng
  IBM đã giải lượng tử sau primitive đầu → D thành ma trận đơn vị,
  primitive thứ 2 giữ nguyên số int thô (±5.898 m) rồi nổ RAM
  (exit 137) trên file nhiều primitive đã lượng tử
  (`boss1_rigged_v4_opt_sharp.glb`). Sau fix: file sharp chạy hết
  suite **89/100, 179/25/6, 220 mục** (khớp 100% kết quả wrapper tạm),
  mức dequantize đo trực tiếp: prim0 max 1,0000 m, prim1 max 0,3500 m
  (tấm apron, đúng đơn vị mét). 3 file còn lại chạy lại cũng giống hệt
  tester: v4_fixed 89/178/25/6 (219 mục), v4_opt 89/179/25/6 (220 mục),
  v2 63/133/42/35 (220 mục).

## Phụ lục A — Bảng tra cứu toàn bộ ca test (9 nhóm S/G/R/A/P/T/H/F/X)

Phần chính của guide (mục 2) mô tả 5 nhóm gốc S/G/R/A/P. Vòng mở rộng thêm 4 nhóm T/H/F/X và điểm mới có trọng số (xem mục "Điểm và ngưỡng" — điểm cũ chỉ S/G/R/A/P, điểm mới = S 0,13 · G 0,13 · R 0,17 · A 0,22 · P 0,05 · T 0,09 · H 0,09 · X 0,12; khi nhóm F áp dụng, F lấy 0,08 và các nhóm khác ×0,92).

Số mục đo thật trên boss1 (mặc định `--type biped`, không `--fbx`): **v4_fixed 330 mục** (S 2 / G 14 / R 15 / A 177 / P 11 / T 4 / H 6 / F 1 / X 100), **v4_opt 331 mục** (S 3 — thêm mục `S.quant` INFO vì file đã lượng tử hoá), **v2 331 mục**, **v4_opt_sharp 334 mục** (X.region 12 thay vì 9 vì file có 2 primitive). Chạy kèm `--fbx file.fbx`: F có 6 mục thật thay vì 1 mục `F.na` INFO nên tổng là **335 mục** trên v4_fixed — điểm cũ vẫn 89, điểm mới vẫn 96.

Nhóm A có 15 loại chỉ số × 14 clip = 177 mục (riêng `A.loop`/`A.loopvel`/`A.drift` chỉ áp dụng cho 3 clip loop Idle/Run/Walk nên mỗi loại 3 mục). Nhóm X có 100 ca trên boss1 v4: `X.bone.*` 21 ca (1 ca/xương, kể cả `X.bone.fingers` INFO vì rig 22 khớp không có xương ngón), `X.clip.*` 70 ca (14 clip × 5 ca twist/hyper/handpen/ankle/stretch), `X.region.*` 9 ca (6 khe nách L/R × rest/Attack_Punch/Attack_Slash + 3 khe chân y=0,12/0,16/0,20 m). Số ca X thay đổi theo model (số xương, số clip, có/không có tấm che).

### S — Cấu trúc glTF

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `S.tangent` | Normal map không kèm TANGENT | 1 | normal map không kèm TANGENT là WARN | Xuất lại từ Blender với Export Tangents bật (không cần sửa). |
| `S.valid` | Cấu trúc glTF hợp lệ (buffer, accessor, index, skin, animation, ảnh) | 1 | mọi kiểm tra cấu trúc đều PASS | — |

### G — Hình học

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `G.degenerate` | Tam giác suy biến (diện tích ≈ 0) | 1 | diện tích ≈ 0 là FAIL | Blender: Mesh > Clean Up > Degenerate Dissolve. |
| `G.duplicate` | Tam giác trùng lặp | 1 | tam giác trùng là FAIL | Blender: Mesh > Clean Up > Merge By Distance. |
| `G.facing` | Nhân vật nhìn về +Z (chuẩn glTF) | 1 | nhìn về +Z là PASS | Xoay root 180° quanh Y rồi Apply Rotation nếu sai. |
| `G.holes` | Lỗ hở (vòng cạnh biên) | 1 | có vòng cạnh biên là FAIL | Blender: Select Boundary Loop > Fill. |
| `G.islands` | Số mảnh mesh rời | 1 | > 0 mảnh rời là WARN | Kiểm mảnh rời có phải giáp/phụ kiện không; nếu là mảnh thừa thì xoá. |
| `G.loose` | Đỉnh lơ lửng (không thuộc tam giác) | 1 | đỉnh lơ lửng là FAIL | Blender: Mesh > Clean Up > Delete Loose. |
| `G.nonmanifold` | Cạnh non-manifold (>2 mặt chung) | 1 | cạnh > 2 mặt chung là FAIL | Blender: Select Non-Manifold, sửa topology tay. |
| `G.normals` | Normal đỉnh ngược hướng mặt | 1 | normal ngược hướng mặt là FAIL | Blender: Recalculate Outside (Shift+N). |
| `G.origin` | Gốc toạ độ dưới chân, giữa thân | 1 | gốc dưới chân, giữa thân là PASS | Blender: Set Origin > Origin to 3D Cursor ở mặt đất. |
| `G.scale` | Chiều cao (đơn vị glTF = mét) | 1 | chiều cao ngoài 0,3–10 m là WARN/FAIL | Xuất lại với đơn vị mét (Metric, Scale 1.0). |
| `G.texel` | Độ đều mật độ texel (p95−p5, log) | 1 | p95−p5 mật độ texel (log) quá lớn là WARN | Blender UV Editor: Average Islands Scale, rồi Pack Islands. |
| `G.uv_range` | UV ngoài [0,1] | 1 | UV ngoài [0,1] là WARN | Kiểm UV Editor — UV ngoài khung chỉ đúng khi texture lặp (Repeat). |
| `G.uv_zero` | Tam giác UV diện tích 0 (texture bị kéo) | 1 | tam giác UV diện tích 0 là FAIL | Blender UV Editor: unwrap lại vùng đó. |
| `G.winding` | Chiều mặt (winding) không nhất quán | 1 | chiều mặt không nhất quán là FAIL | Blender: Recalculate Normals (Shift+N). |

### R — Rig/skin

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `R.bindpose` | Tư thế nghỉ khớp bind pose (lệch / H) | 1 | tư thế nghỉ lệch bind pose là WARN/FAIL | Blender: Clear Transform, Apply Pose as Rest Pose. |
| `R.bones` | Số xương (GPU skinning mobile ≤ 75) | 1 | > 75 xương là WARN (mobile) | Giữ bản PC riêng; bản mobile gộp/bỏ xương phụ. |
| `R.humanoid` | Đủ xương humanoid để retarget (Mixamo/Unity/3dlabtools) | 1 | thiếu xương humanoid là FAIL | Rig lại đủ 15 xương humanoid rồi chạy `rigclaude.py fix`. |
| `R.influences` | Số xương ảnh hưởng tối đa / đỉnh | 1 | > 4 xương/đỉnh là FAIL | `python3 rigclaude.py fix in.glb fixed.glb --mode rebuild` (giới hạn 4 influences). |
| `R.islands` | Mảnh rời skin khác xương với thân bên cạnh | 1 | > 0 mảnh rời skin sai là FAIL ngay | `python3 rigclaude.py fix in.glb fixed.glb --mode rebuild` (gán lại theo thân gần nhất). |
| `R.joint_scale` | Khớp có scale ≠ 1 ở tư thế nghỉ | 1 | khớp scale ≠ 1 ở tư thế nghỉ là WARN | Blender: Apply Scale cho armature, xuất lại. |
| `R.misassigned` | Đỉnh gán vào xương ở xa (không thuộc 3 xương gần nhất) | 1 | WARN 10% / FAIL 25% đỉnh gán nhầm xa | `python3 rigclaude.py fix in.glb fixed.glb --mode rebuild --smooth 6`. |
| `R.nonhuman` | Xương non-human (đuôi, hàm) | 1 | xương non-human là INFO | Không cần sửa — đuôi/hàm không có xương sẽ đi cứng theo thân. |
| `R.restpose` | Tư thế nghỉ của tay | 1 | tay nghỉ không ở tư thế T/A là WARN | Đặt lại tư thế nghỉ trong Blender, Apply Pose as Rest Pose. |
| `R.root` | Xương gốc ở mặt đất, giữa chân | 1 | xương gốc không ở mặt đất/giữa chân là WARN | Đặt root về (0,0,0) dưới chân trong Blender. |
| `R.seam` | Đỉnh trùng vị trí nhưng lệch weight (gây khe) | 1 | > 0 đỉnh lệch weight là FAIL ngay | `python3 rigclaude.py fix in.glb fixed.glb --mode weld`. |
| `R.symmetry` | Đối xứng trái/phải của khớp (lệch / H) | 1 | khớp trái/phải lệch là WARN | Blender: Armature > Symmetrize, xuất lại. |
| `R.unused_joints` | Xương không có đỉnh | 1 | xương không có đỉnh là INFO | Xoá xương thừa trong Blender nếu không dùng. |
| `R.unweighted` | Đỉnh không có weight | 1 | > 0 đỉnh không weight là FAIL ngay | `python3 rigclaude.py fix in.glb fixed.glb --mode rebuild`. |
| `R.zero_len` | Xương dài 0 (trùng khớp cha) | 1 | xương dài 0 là FAIL | Xoá/gộp xương trùng khớp cha trong Blender. |

### A — Animation (từng clip)

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `A.bonelen` | Xương bị co/giãn chiều dài | 14 | WARN 2% / FAIL 10% xương co/giãn | Xoá scale key của xương đó trong clip gốc (Graph Editor > Scale). |
| `A.drift` | Trôi gốc (hông) trong loop tại chỗ / H | 3 | WARN 2% / FAIL 10% trôi gốc | Blender: tách root motion (Hips XZ về 0) hoặc đánh dấu clip root-motion. |
| `A.flip` | Diện tích tam giác bị lật (gập xuyên/kẹo xoắn) | 14 | WARN 1% / FAIL 3% diện tích lật | Giảm góc gập/xoắn trong Blender, hoặc thêm xương twist; `fix` chỉ cải thiện biên. |
| `A.gap` | Khe seam lớn nhất / H | 14 | WARN 0,05% / FAIL 0,5% chiều cao | `python3 rigclaude.py fix in.glb fixed.glb --mode weld --smooth 6`. |
| `A.ground` | Xuyên xuống đất / H | 14 | WARN 2% / FAIL 5% frame xuyên đất | `python3 rigclaude.py fix in.glb fixed.glb` (ground + plant). |
| `A.hyper` | Gối/khuỷu gập ngược chiều (độ) | 14 | WARN 10° / FAIL 25° gập ngược | `python3 rigclaude.py fix in.glb fixed.glb` (hinge). |
| `A.loop` | Loop: tư thế frame đầu ≠ cuối / H | 3 | WARN 0,5% / FAIL 2% loop tư thế | Blender: copy pose frame đầu sang frame cuối, hoặc cắt đúng 1 chu kỳ. |
| `A.loopvel` | Loop: vận tốc đầu ≠ cuối (H/s) | 3 | WARN/FAIL theo vận tốc đầu ≠ cuối | Blender: làm mượt vận tốc đầu/cuối clip (Graph Editor). |
| `A.offaxis` | Gối/khuỷu bị bẻ ngang khỏi mặt phẳng bản lề (độ) | 14 | WARN 35° / FAIL 60° bẻ ngang | `python3 rigclaude.py fix in.glb fixed.glb` (hinge). |
| `A.penetration` | Tay/chân xuyên vào thân (% đỉnh của chi nằm trong thân) | 14 | WARN 3% / FAIL 10% tay xuyên thân | `python3 rigclaude.py fix in.glb fixed.glb` (collide). |
| `A.pop` | Giật: đổi vận tốc góc trong 1 frame (độ/frame @30fps) | 14 | WARN 25° / FAIL 60° (độ/frame @30fps) | `python3 rigclaude.py fix in.glb fixed.glb`; nếu còn, Smooth Keys trong Blender. |
| `A.qflip` | Quaternion đổi dấu giữa 2 key | 14 | đổi dấu quaternion giữa 2 key là WARN | Blender Graph Editor: Key > Discontinuity (Euler) Filter. |
| `A.rom` | Biên độ khớp so với giới hạn hợp lý (×) | 14 | WARN 1,0× / FAIL 1,3× giới hạn biên độ khớp | Giảm biên độ key đó trong Blender; `fix` kẹp ROM chỉ cải thiện biên. |
| `A.slide` | Trượt chân khi đang chạm đất / H | 14 | WARN 3% / FAIL 8% trượt chân | `python3 rigclaude.py fix in.glb fixed.glb` (plant chân bằng IK). |
| `A.strain` | Diện tích bị giãn >2× hoặc co <½ | 14 | WARN 3% / FAIL 8% diện tích giãn | Giảm biên độ khớp, hoặc thêm xương twist/corrective; `fix` chỉ cải thiện biên. |

### P — Hiệu năng

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `P.animkeys` | Tổng keyframe | 1 | INFO — tổng keyframe | `python3 rigclaude.py optimize in.glb opt.glb` để giảm keyframe. |
| `P.doublesided` | Material 2 mặt (doubleSided) | 1 | INFO — material 2 mặt tốn fill-rate | Tắt doubleSided cho material không cần (tóc/lá/vải mỏng mới cần). |
| `P.drawcalls` | Draw call (primitive) | 1 | nhiều primitive là WARN | Gộp material/primitive trùng trong Blender (Join + 1 material). |
| `P.materials` | Số material | 1 | nhiều material là WARN | Gộp material trùng trong Blender. |
| `P.npot` | Texture không phải lũy thừa 2 | 1 | texture không lũy thừa 2 là WARN | `python3 rigclaude.py optimize in.glb opt.glb --tex 1024`. |
| `P.size` | Dung lượng file (3dlabtools tối đa 100 MB) | 1 | WARN 20 MB / FAIL 100 MB | `python3 rigclaude.py optimize in.glb opt.glb --tex 1024 --jpeg-q 85`. |
| `P.splitverts` | Đỉnh bị nhân bản do seam | 1 | INFO — đỉnh nhân bản do seam (bình thường 10–40%) | — |
| `P.texmem` | Bộ nhớ GPU của texture (RGBA + mipmap) | 1 | texture chiếm nhiều bộ nhớ GPU là WARN | `python3 rigclaude.py optimize in.glb opt.glb --tex 1024 --jpeg-q 85`. |
| `P.tris` | Tam giác (boss PC/console ≤ 100k, giới hạn 3dlabtools 1M) | 1 | WARN 100k / FAIL 1M tam giác | Blender: Decimate (Collapse 0.5) cho bản mobile. |
| `P.tris_mobile` | Ngân sách mobile (≤ 30k tam giác cho boss) | 1 | INFO — ngân sách mobile ≤ 30k tam giác cho boss | Dùng LOD (`rigclaude.py lod`) hoặc `--decimate 0.5` khi xuất FBX. |
| `P.vtxbytes` | Byte / đỉnh | 1 | INFO — byte/đỉnh (~24 B sau lượng tử hoá) | `python3 rigclaude.py optimize in.glb opt.glb` (lượng tử hoá đỉnh). |

### T — Vết rách/khe hở (raycast)

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `T.apron_cover` | Tấm che phủ kín khe chân | 1 | WARN 0,80 / FAIL 0,50 tỉ lệ tia bị tấm che chặn | Blender: kéo rộng tấm che (x ±0,09 m, phủ z 0,35→0,05 m), weight Hips. |
| `T.apron_texel` | Mật độ texel UV của tấm che | 1 | WARN 100 / FAIL 50 texel (cạnh texel tấm che) | Blender UV Editor: phóng to đảo UV tấm che lên ≥100×100 texel, hoặc `optimize --tex 2048`. |
| `T.seam_armpit` | Tia xuyên khe nách lúc nghỉ (mỗi bên /20) | 1 | WARN 5 / FAIL 10 tia xuyên khe nách (mỗi bên /20) | Vá gusset nách rồi `python3 rigclaude.py fix in.glb fixed.glb --mode weld`. |
| `T.seam_legs` | Tia xuyên khe giữa 2 chân (mặt trước, /21) | 1 | WARN 14 / FAIL 18 tia xuyên khe chân (21 tia) | Thêm tấm che apron phủ khe háng, weight Hips; hoặc khép chân lúc nghỉ. |

### H — Tay/chân

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `H.ankle_walk` | Mắt cá thấp nhất lúc Walk | 1 | mắt cá Walk ngoài 0,02–0,09 m là WARN, > 0,15 m là FAIL | `python3 rigclaude.py fix in.glb fixed.glb` (plant + ground cho clip Walk). |
| `H.elbow` | Khuỷu gập ngược (độ) | 1 | WARN 10° / FAIL 25° khuỷu gập ngược | `python3 rigclaude.py fix in.glb fixed.glb` (hinge). |
| `H.hand_body` | Bàn tay xuyên thân lớn nhất (capsule) / H | 1 | WARN 0,01 / FAIL 0,03 tỉ lệ tay xuyên thân | `python3 rigclaude.py fix in.glb fixed.glb` (collide). |
| `H.knee` | Gối gập ngược (độ) | 1 | WARN 10° / FAIL 25° gối gập ngược | `python3 rigclaude.py fix in.glb fixed.glb` (hinge). |
| `H.palm_rest` | Lòng bàn tay lệch khỏi hướng vào đùi lúc nghỉ | 1 | WARN 35° / FAIL 60° lòng bàn tay lúc nghỉ | Blender: xoay Hand cho lòng bàn tay hướng vào đùi, Apply Pose as Rest Pose. |
| `H.wrist_twist` | Biên độ xoắn cổ tay lớn nhất (1 clip) | 1 | WARN 25° / FAIL 45° xoắn cổ tay | `python3 rigclaude.py fix in.glb fixed.glb` (kẹp twist cổ tay). |

### F — FBX

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `F.na` | Kiểm FBX | 1 | INFO — không áp dụng khi input là .glb | Chạy `python3 rigclaude_test.py file.glb --fbx file.fbx` để kiểm FBX thật (6 mục F.magic/F.version/F.bones/F.actions/F.weights/F.names). |

### X — Auto Test Pro Gen (ca tự sinh)

| Ca test | Nội dung | Số mục trên boss1 v4 | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------------------|----------|
| `X.bone.chest` | Xương Chest xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.fingers` | Xương ngón tay | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.foot_L` | Xương Foot.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.foot_R` | Xương Foot.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.hand_L` | Xương Hand.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.hand_R` | Xương Hand.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.head` | Xương Head xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.lowerarm_L` | Xương LowerArm.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.lowerarm_R` | Xương LowerArm.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.lowerleg_L` | Xương LowerLeg.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.lowerleg_R` | Xương LowerLeg.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.neck` | Xương Neck xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.shoulder_L` | Xương Shoulder.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.shoulder_R` | Xương Shoulder.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.spine` | Xương Spine xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.toe_L` | Xương Toe.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.toe_R` | Xương Toe.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.upperarm_L` | Xương UpperArm.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.upperarm_R` | Xương UpperArm.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.upperleg_L` | Xương UpperLeg.L xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.bone.upperleg_R` | Xương UpperLeg.R xoay lớn nhất / giới hạn | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Punch.ankle` | [Attack_Punch] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Punch.handpen` | [Attack_Punch] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Punch.hyper` | [Attack_Punch] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Punch.stretch` | [Attack_Punch] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Punch.twist` | [Attack_Punch] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Slash.ankle` | [Attack_Slash] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Slash.handpen` | [Attack_Slash] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Slash.hyper` | [Attack_Slash] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Slash.stretch` | [Attack_Slash] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Attack_Slash.twist` | [Attack_Slash] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Cast.ankle` | [Cast] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Cast.handpen` | [Cast] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Cast.hyper` | [Cast] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Cast.stretch` | [Cast] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Cast.twist` | [Cast] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Crouch.ankle` | [Crouch] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Crouch.handpen` | [Crouch] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Crouch.hyper` | [Crouch] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Crouch.stretch` | [Crouch] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Crouch.twist` | [Crouch] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Death.ankle` | [Death] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Death.handpen` | [Death] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Death.hyper` | [Death] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Death.stretch` | [Death] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Death.twist` | [Death] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Hit.ankle` | [Hit] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Hit.handpen` | [Hit] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Hit.hyper` | [Hit] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Hit.stretch` | [Hit] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Hit.twist` | [Hit] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Idle.ankle` | [Idle] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Idle.handpen` | [Idle] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Idle.hyper` | [Idle] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Idle.stretch` | [Idle] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Idle.twist` | [Idle] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Jump.ankle` | [Jump] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Jump.handpen` | [Jump] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Jump.hyper` | [Jump] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Jump.stretch` | [Jump] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Jump.twist` | [Jump] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Kick.ankle` | [Kick] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Kick.handpen` | [Kick] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Kick.hyper` | [Kick] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Kick.stretch` | [Kick] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Kick.twist` | [Kick] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Run.ankle` | [Run] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Run.handpen` | [Run] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Run.hyper` | [Run] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Run.stretch` | [Run] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Run.twist` | [Run] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Sit.ankle` | [Sit] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Sit.handpen` | [Sit] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Sit.hyper` | [Sit] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Sit.stretch` | [Sit] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Sit.twist` | [Sit] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Taunt.ankle` | [Taunt] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Taunt.handpen` | [Taunt] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Taunt.hyper` | [Taunt] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Taunt.stretch` | [Taunt] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Taunt.twist` | [Taunt] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Walk.ankle` | [Walk] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Walk.handpen` | [Walk] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Walk.hyper` | [Walk] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Walk.stretch` | [Walk] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Walk.twist` | [Walk] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Wave.ankle` | [Wave] Mắt cá thấp nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Wave.handpen` | [Wave] Tay xuyên thân (capsule) / H | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Wave.hyper` | [Wave] Gối/khuỷu gập ngược | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Wave.stretch` | [Wave] Xương co/giãn lớn nhất | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.clip.Wave.twist` | [Wave] Biên độ xoắn cổ tay trong clip | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_L_Attack_Punch` | Khe nách L (Attack_Punch) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_L_Attack_Slash` | Khe nách L (Attack_Slash) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_L_rest` | Khe nách L (rest) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_R_Attack_Punch` | Khe nách R (Attack_Punch) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_R_Attack_Slash` | Khe nách R (Attack_Slash) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.armpit_R_rest` | Khe nách R (rest) | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.legs_y0.12` | Khe chân mức y=0.12 m | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.legs_y0.16` | Khe chân mức y=0.16 m | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |
| `X.region.legs_y0.20` | Khe chân mức y=0.20 m | 1 | theo bảng ngưỡng mục 2 / mục 4 của RigPython.html | `python3 rigclaude.py fix in.glb fixed.glb` |

### X — Ca tự sinh (mẫu — số lượng theo model)

| Mẫu ca test | Nội dung | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|-------------|----------|----------------------|----------|
| `X.bone.<role>` | Xương `<role>` xoay lớn nhất / giới hạn ROM (1 ca/xương) | WARN 1,0× / FAIL 1,3× giới hạn ROM | `python3 rigclaude.py fix in.glb fixed.glb` (kẹp ROM của xương đó) |
| `X.clip.<clip>.twist` | Biên độ xoắn cổ tay trong clip | WARN 25° / FAIL 45° | `python3 rigclaude.py fix in.glb fixed.glb` (kẹp twist cổ tay) |
| `X.clip.<clip>.hyper` | Gối/khuỷu gập ngược trong clip | WARN 10° / FAIL 25° | `python3 rigclaude.py fix in.glb fixed.glb` (hinge) |
| `X.clip.<clip>.handpen` | Tay xuyên thân (capsule) trong clip | WARN 0,01 / FAIL 0,03 | `python3 rigclaude.py fix in.glb fixed.glb` (collide) |
| `X.clip.<clip>.ankle` | Mắt cá thấp nhất trong clip | ngoài 0,02–0,09 m là WARN, > 0,15 m là FAIL | `python3 rigclaude.py fix in.glb fixed.glb` (plant + ground) |
| `X.clip.<clip>.stretch` | Xương co/giãn lớn nhất trong clip | WARN 2% / FAIL 10% | Xoá scale key trong clip gốc |
| `X.region.armpit_<L\|R>_<pose>` | Khe nách từng bên × từng tư thế (rest/Attack_*) | WARN 5 / FAIL 10 tia (mỗi bên /20) | Vá gusset nách rồi `fix --mode weld` |
| `X.region.legs_y<0.12\|0.16\|0.20>` | Khe chân từng mức y | WARN 5 / FAIL 6 tia (mỗi mức) | Thêm tấm che apron, weight Hips |
| `X.region.apron_y<...>` | Tấm che phủ khe chân từng mức y (chỉ khi có tấm che) | WARN 0,80 / FAIL 0,50 | Kéo rộng tấm che trong Blender |

### Ngưỡng theo loại nhân vật (`--type`)

| Loại | strain/flip/xuyên thân/gập ngược | ROM | Nhóm H |
|------|-----------------------------------|-----|--------|
| `biped` (mặc định) | ×1,0 | ×1,0 | tay/chân riêng |
| `monster` | ×1,5 | ×1,2 | tay/chân riêng |
| `quadruped` | như biped | như biped | tách fore (chân trước = tay) / hind (chân sau): `H.elbow_fore`, `H.knee_hind`, `H.ankle_walk_fore/hind` |

## Phụ lục B — Toàn bộ luật chẩn đoán (72 luật: 67 GEN_* + 5 BOSS_*)

Mỗi mục FAIL/WARN trong report JSON đều có trường `diagnosis` {rule, cause, fix, priority} — chẩn đoán là **rule-based theo số đo, chạy hoàn toàn trong trình duyệt, KHÔNG gọi API AI, KHÔNG cần key**. Luật `BOSS_*` được thử trước (chỉ kích hoạt khi số đo vượt ngưỡng nhận diện ghi trong bảng), rồi luật chung theo tiền tố id dài nhất. Ưu tiên: P0 = sửa trước (vỡ hình thấy ngay / sai cấu trúc), P1 = sửa sau đó, P2 = sửa sau cùng. `{f}` trong lệnh sửa là tên file GLB thật. Bảng dưới trích đúng từ `DIAG_RULES` + `BOSS_RULES` trong `scripts/rigclaude_test.py`.

| Luật | Nhóm | Ưu tiên | Ngưỡng / điều kiện | Nguyên nhân | Lệnh sửa |
|------|------|---------|-------------------|-------------|----------|
| `GEN_S_ANIMATION_DUPLICATE_TARGETS` | S | P0 sửa trước | có 2 channel cùng path/node trong 1 clip là FAIL | Một node có 2 channel cùng path trong 1 clip (thường do xuất FBX→glTF trùng key, v2 có 924 mục). Engine chỉ lấy channel sau, animation sai. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure gộp channel trùng; rồi kiểm lại bằng rigclaude_test.py)` |
| `GEN_S_NODE_SKINNED_MESH_NON_ROOT` | S | P0 sửa trước | mesh skin có node cha có transform là FAIL | Node mesh skin nằm dưới node cha có transform — transform của cha bị bỏ qua khi skin, mesh lệch khỏi skeleton. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure đưa mesh về gốc scene)` |
| `GEN_S_ACCESSOR_WEIGHTS_NON_NORMALIZED` | S | P0 sửa trước | tổng weight / đỉnh ≠ 1 là FAIL | Tổng weight / đỉnh ≠ 1 — đỉnh phình/xẹp khi skin. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild  (chuẩn hoá lại weight)` |
| `GEN_S_ACCESSOR_JOINTS_INDEX` | S | P0 sửa trước | chỉ số xương vượt số khớp là FAIL | Chỉ số xương trong JOINTS vượt số khớp của skin (hoặc trùng lặp) — đỉnh skin vào xương sai/không tồn tại. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild` |
| `GEN_S_tangent` | S | P2 sửa sau cùng | normal map không kèm TANGENT là WARN | Normal map không kèm TANGENT — engine tự sinh, thường vô hại. | `Không cần sửa (INFO). Muốn hết cảnh báo: xuất lại từ Blender với Export Tangents bật.` |
| `GEN_S_ext` | S | P2 sửa sau cùng | extension lạ là WARN | Extension glTF lạ, engine đích có thể không đọc được. | `Xuất lại không dùng extension đó, hoặc kiểm engine đích có hỗ trợ không.` |
| `GEN_S` | S | P0 sửa trước | theo luật glTF-Validator | Lỗi cấu trúc glTF theo luật glTF-Validator (buffer/accessor/index/skin/animation). | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure); nếu còn lỗi, xuất lại file từ Blender.` |
| `GEN_G_holes` | G | P2 sửa sau cùng | có vòng cạnh biên là FAIL | Mesh có lỗ hở (vòng cạnh biên) — nhìn xuyên vào trong ở góc khuất. | `Đóng lỗ trong Blender (Edit Mode > Select > Select Loops > Select Boundary Loop > Fill), rồi xuất lại.` |
| `GEN_G_normals` | G | P1 sửa sau đó | normal đỉnh ngược hướng mặt là FAIL | Normal đỉnh ngược hướng mặt — vùng đó tối/sáng sai, có thể do lật mặt. | `Blender: Edit Mode > Mesh > Normals > Recalculate Outside (Shift+N).` |
| `GEN_G_winding` | G | P1 sửa sau đó | winding không nhất quán là FAIL | Chiều mặt (winding) không nhất quán — một mặt bị lật, nhìn từ ngoài sẽ trong suốt. | `Blender: Recalculate Normals (Shift+N); mặt nào vẫn lật thì Flip Normals tay.` |
| `GEN_G_uv_zero` | G | P1 sửa sau đó | tam giác UV diện tích 0 là FAIL | Tam giác có UV diện tích 0 — texture bị kéo thành vệt ở vùng đó. | `Blender UV Editor: unwrap lại vùng đó (Smart UV Project hoặc Unwrap), tránh đảo UV chồng lên 1 điểm.` |
| `GEN_G_texel` | G | P2 sửa sau cùng | mật độ texel lệch >10× là WARN | Mật độ texel không đều — vùng nét gấp 10 lần vùng khác, nhìn chỗ mờ chỗ nét. | `Blender UV Editor: cân lại tỉ lệ các đảo UV (Average Islands Scale), rồi Pack Islands.` |
| `GEN_G_scale` | G | P1 sửa sau đó | chiều cao ngoài 0,3–10 m là WARN/FAIL | Chiều cao ngoài 0,3–10 m — thường sai đơn vị (cm/inch) khi xuất. | `Xuất lại với đơn vị mét (Blender Scene Unit = Metric, Scale 1.0).` |
| `GEN_G_origin` | G | P1 sửa sau đó | gốc không ở dưới chân/giữa thân là WARN | Gốc toạ độ không ở dưới chân/giữa thân — nhân vật lơ lửng hoặc lệch khi đặt xuống đất. | `Blender: đặt gốc về (0,0,0) dưới chân (Object > Set Origin > Origin to 3D Cursor ở mặt đất).` |
| `GEN_G_facing` | G | P1 sửa sau đó | hướng nhìn +Z sai là WARN | Nhân vật quay lưng (+Z sai) — retarget/animation sẽ đi giật lùi. | `Xoay root 180° quanh Y trong Blender rồi Apply Rotation, xuất lại.` |
| `GEN_G` | G | P1 sửa sau đó | tam giác suy biến/trùng, non-manifold, đỉnh lơ lửng là FAIL | Lỗi hình học (tam giác suy biến/trùng, non-manifold, đỉnh lơ lửng, UV). | `Blender: Mesh > Clean Up > Merge By Distance + Delete Loose + Degenerate Dissolve, rồi xuất lại.` |
| `GEN_R_humanoid` | R | P0 sửa trước | thiếu xương humanoid bắt buộc là FAIL | Thiếu xương humanoid bắt buộc — không retarget được clip Mixamo/Unity. | `Rig lại cho đủ 15 xương humanoid (Hips/Spine/Head/2 tay/2 chân) rồi chạy rigclaude.py fix.` |
| `GEN_R_seam` | R | P0 sửa trước | >0 đỉnh lệch weight là FAIL ngay | Đỉnh trùng vị trí nhưng lệch weight — khe rách mở ra khi khớp gập (v2: 8409/10459 đỉnh lệch tới 99,6%). | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld  (weld đỉnh trùng + đồng bộ weight)` |
| `GEN_R_misassigned` | R | P0 sửa trước | WARN 10% / FAIL 25% đỉnh gán nhầm xa | Đỉnh gán vào xương ở xa (vd. đùi gán vào Hips) — kéo giãn như cao su khi chuyển động. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild --smooth 6  (tính lại weight theo khoảng cách xương)` |
| `GEN_R_islands` | R | P0 sửa trước | >0 mảnh rời skin sai là FAIL ngay | Mảnh rời skin khác xương với thân bên cạnh — mảnh đó bay ra/bị bỏ lại khi thân chuyển động. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild  (gán lại mảnh rời theo xương thân gần nhất)` |
| `GEN_R_unweighted` | R | P0 sửa trước | >0 đỉnh không weight là FAIL ngay | Đỉnh không có weight — đỉnh đó đứng yên trong khi mesh chuyển động, gây rách. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild` |
| `GEN_R_bindpose` | R | P1 sửa sau đó | tư thế nghỉ lệch bind pose là WARN/FAIL | Tư thế nghỉ lệch bind pose — mesh nghỉ đã bị biến dạng sẵn. | `Blender: Pose Mode > Pose > Clear Transform, rồi Apply Pose as Rest Pose; xuất lại.` |
| `GEN_R_symmetry` | R | P2 sửa sau cùng | khớp trái/phải lệch là WARN | Khớp trái/phải lệch nhau — animation đối xứng sẽ lệch 1 bên. | `Blender: symmetrize armature (Armature > Symmetrize) rồi xuất lại.` |
| `GEN_R` | R | P1 sửa sau đó | số xương, xương dài 0, scale khớp là WARN/FAIL | Lỗi rig/skin (số xương, xương dài 0, scale khớp, xương thừa). | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild` |
| `GEN_A_gap` | A | P0 sửa trước | WARN 0,05% / FAIL 0,5% chiều cao | Khe seam mở lớn khi chạy clip — weight ở biên seam lệch (xem thêm R.seam). | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld --smooth 6` |
| `GEN_A_strain` | A | P1 sửa sau đó | WARN 3% / FAIL 8% diện tích giãn | Diện tích giãn >2×/co <½ — khớp xoay quá đà so với giới hạn LBS (ống trụ weight lý tưởng gập 90° đã có 2–3%). | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp biên độ khớp); nếu vẫn FAIL, giảm biên độ clip gốc hoặc thêm xương twist/corrective.` |
| `GEN_A_flip` | A | P1 sửa sau đó | WARN 1% / FAIL 3% diện tích lật | Tam giác bị lật (gập xuyên/kẹo xoắn) — khớp gập quá sâu hoặc xoắn trục. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp hinge + collide); nếu vẫn FAIL, thêm xương twist ở cẳng tay/cẳng chân.` |
| `GEN_A_ground` | A | P1 sửa sau đó | WARN 2% / FAIL 5% frame xuyên đất | Mesh xuyên xuống đất trong clip — root motion hoặc key Y của Hips thấp quá. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation --no-plant bỏ qua thì thử lại với ground: mặc định đã bật ground)` |
| `GEN_A_slide` | A | P1 sửa sau đó | WARN 3% / FAIL 8% trượt chân | Bàn chân trượt khi đang chạm đất — clip tại chỗ nhưng chân không được plant. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân: IK giữ bàn chân khi chạm đất)` |
| `GEN_A_hyper` | A | P0 sửa trước | WARN 10 do / FAIL 25 do gập ngược | Gối/khuỷu gập ngược chiều — hinge bị kẹp sai hướng hoặc key animation đảo chiều. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge: kẹp góc gập về đúng chiều)` |
| `GEN_A_offaxis` | A | P1 sửa sau đó | WARN 35 do / FAIL 60 do bẻ ngang | Gối/khuỷu bị bẻ ngang khỏi mặt phẳng bản lề — khớp bản lề xoay cả 3 trục. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge); kiểm lại trục gập của xương đó trong Blender.` |
| `GEN_A_penetration` | A | P1 sửa sau đó | WARN 3% / FAIL 10% tay xuyên thân | Tay/chân xuyên vào thân — không có va chạm (collision) khi retarget. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide: đẩy chi ra khỏi thân)` |
| `GEN_A_pop` | A | P2 sửa sau cùng | WARN 25 do / FAIL 60 do (do/frame @30fps) | Giật: vận tốc góc đổi đột ngột trong 1 frame — key thưa hoặc key lỗi. | `Blender Graph Editor: làm mượt key (Smooth Keys) quanh frame đó, hoặc chạy rigclaude.py optimize --anim-tol 0.5 để dày key lại.` |
| `GEN_A_bonelen` | A | P1 sửa sau đó | WARN 2% / FAIL 10% xương co/giãn | Xương co/giãn chiều dài trong clip — scale key hoặc retarget sai tỉ lệ xương. | `Xoá scale key của xương đó trong clip gốc (Blender Graph Editor > Scale), xuất lại.` |
| `GEN_A_rom` | A | P1 sửa sau đó | WARN 1,0x / FAIL 1,3x giới hạn biên độ khớp | Khớp xoay vượt giới hạn hợp lý theo vai trò xương — nguyên nhân chính gây giãn/lật bề mặt. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM); nếu clip gốc cố tình xoay quá, giảm biên độ key đó.` |
| `GEN_A_qflip` | A | P2 sửa sau cùng | đổi dấu quaternion giữa 2 key là WARN | Quaternion đổi dấu giữa 2 key — engine tự viết có thể nội suy xoay 360°. | `Blender Graph Editor: chọn key rotation > Key > Discontinuity (Euler) Filter, hoặc để engine tự đi đường ngắn (Unity/three.js đã tự xử).` |
| `GEN_A_loop` | A | P2 sửa sau cùng | WARN 0,5% / FAIL 2% loop tư thế | Loop không khép: tư thế/vận tốc đầu ≠ cuối — nối clip sẽ khựng. | `Blender: copy pose frame đầu sang frame cuối (Pose > Copy/Paste Pose), hoặc cắt clip về đúng 1 chu kỳ.` |
| `GEN_A_drift` | A | P2 sửa sau cùng | WARN 2% / FAIL 10% trôi gốc | Hông trôi trong loop tại chỗ — root motion chưa tách khỏi clip tại chỗ. | `Blender: tách root motion (Hips XZ về 0 ở mọi frame) hoặc đánh dấu clip là root-motion trong engine.` |
| `GEN_A` | A | P1 sửa sau đó | theo bảng ngưỡng mục 04 | Lỗi animation (xem chi tiết từng mục). | `python3 rigclaude.py fix {f} {f}_fixed.glb` |
| `GEN_P_size` | P | P2 sửa sau cùng | WARN 20 MB / FAIL 100 MB | File quá nặng cho giới hạn 100 MB của 3dlabtools / tải chậm trên điện thoại. | `python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85` |
| `GEN_P_tris` | P | P2 sửa sau cùng | WARN 100k / FAIL 1M tam giác | Quá nhiều tam giác — nặng GPU, nhất là trên điện thoại. | `Blender: Decimate (Collapse 0.5) cho bản mobile, giữ bản PC riêng.` |
| `GEN_P_drawcalls` | P | P2 sửa sau cùng | nhiều primitive/material là WARN | Nhiều primitive/material — mỗi cái là 1 draw call. | `Gộp material/primitive trùng trong Blender (Join + 1 material) rồi xuất lại.` |
| `GEN_P_texmem` | P | P2 sửa sau cùng | texture chiếm nhiều bộ nhớ GPU là WARN | Texture chiếm nhiều bộ nhớ GPU (RGBA + mipmap). | `python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85` |
| `GEN_P_npot` | P | P2 sửa sau cùng | texture không phải lũy thừa 2 là WARN | Texture không phải luỹ thừa 2 — một số GPU mobile không mip-map được, chậm hơn. | `python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024  (resize về 1024/512)` |
| `GEN_P` | P | P2 sửa sau cùng | vượt ngân sách hiệu năng | Vượt ngân sách hiệu năng. | `python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85` |
| `GEN_T_seam_armpit` | T | P0 sửa trước | WARN 5 / FAIL 10 tia xuyên khe nách (mỗi bên 20 tia) | Khe nách: tay và thân skin khác xương / không có gusset (miếng vá nách) — raycast xuyên qua khe khi tay giơ. | `Vá gusset: thêm tam giác nối nách–thân, weight chia đều UpperArm/Chest (xem BOSS_ARMPIT); rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld` |
| `GEN_T_seam_legs` | T | P0 sửa trước | WARN 14 / FAIL 18 tia xuyên khe chân (21 tia) | Khe giữa 2 chân hở — raycast mặt trước xuyên qua (khe thật, chưa có tấm che). | `Thêm tấm che (apron) phủ khe háng, weight Hips; hoặc khép chân lại trong tư thế nghỉ. Xem BOSS_LEGGAP.` |
| `GEN_T_apron_cover` | T | P0 sửa trước | WARN 0,80 / FAIL 0,50 tỉ lệ tia khe chân bị tấm che chặn | Tấm che không phủ kín khe chân — tấm quá hẹp/ngắn hoặc lệch vị trí. | `Blender: kéo rộng tấm che (x ±0,09 m, phủ z 0,35→0,05 m như tấm v2), weight Hips, xuất lại.` |
| `GEN_T_apron_texel` | T | P1 sửa sau đó | WARN 100 / FAIL 50 texel (cạnh texel tấm che) | UV tấm che quá nhỏ so với texture — tấm bị mờ (v4_opt: 41×41 texel cho tấm 0,18×0,30 m). | `Blender UV Editor: phóng to đảo UV của tấm che lên ≥100×100 texel (hoặc python3 rigclaude.py optimize {f} {f}_opt.glb --tex 2048 để tăng texture). Xem BOSS_APRON_BLUR.` |
| `GEN_T` | T | P1 sửa sau đó | raycast 20 tia/vung; vuot nguong la WARN/FAIL | Vết rách/khe hở đo bằng raycast. | `python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld` |
| `GEN_H_wrist_twist` | H | P1 sửa sau đó | WARN 25 do / FAIL 45 do xoắn cổ tay | Cổ tay xoắn quá mức so với tư thế nghỉ — key rotation của Hand bị xoắn trục. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ tay); kiểm key Hand trong clip đó.` |
| `GEN_H_elbow` | H | P0 sửa trước | WARN 10° / FAIL 25° khuỷu gập ngược | Khuỷu gập ngược / gập sai hướng — xem A.hyper. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)` |
| `GEN_H_knee` | H | P0 sửa trước | WARN 10° / FAIL 25° gối gập ngược | Gối gập ngược / gập sai hướng — xem A.hyper. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)` |
| `GEN_H_hand_body` | H | P1 sửa sau đó | WARN 0,01 / FAIL 0,03 ti le tay xuyên thân | Bàn tay xuyên thân — capsule tay và thân chồng nhau, không có collision. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide)` |
| `GEN_H_palm_rest` | H | P2 sửa sau cùng | WARN 35 do / FAIL 60 do lòng bàn tay lúc nghỉ | Lòng bàn tay lúc nghỉ không hướng vào đùi — bind pose của Hand sai hướng. | `Blender: Pose Mode xoay Hand cho lòng bàn tay hướng vào đùi, Apply Pose as Rest Pose, xuất lại.` |
| `GEN_H_ankle_walk` | H | P0 sửa trước | mắt cá Walk ngoài 0,02–0,09 m là WARN (quá cao), >0,15 m là FAIL | Mắt cá Walk không chạm đất — chân lơ lửng (min quá cao) hoặc cắm xuống đất (min quá thấp). | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant + ground: giữ bàn chân chạm đất khi Walk). Xem BOSS_ANKLE_WALK.` |
| `GEN_H` | H | P1 sửa sau đó | xoắn/gập/xuyên/hướng bàn tay/mắt cá vượt ngưỡng | Lỗi tay/chân (xoắn/gập/xuyên/hướng bàn tay/mắt cá). | `python3 rigclaude.py fix {f} {f}_fixed.glb` |
| `GEN_F_magic` | F | P0 sửa trước | magic không phải FBX binary là FAIL | File không phải FBX binary (magic sai) — có thể là FBX ASCII hoặc file khác. | `Xuất lại FBX binary từ Blender (FBX 7.4 binary), không dùng FBX ASCII.` |
| `GEN_F_bones` | F | P0 sửa trước | quá ít xương LimbNode là FAIL | Quá ít xương LimbNode — rig thiếu xương hoặc xuất FBX mất skeleton. | `Xuất lại FBX kèm Armature (Blender FBX Export > Armature bật, Add Leaf Bones tắt nếu không cần).` |
| `GEN_F_actions` | F | P1 sửa sau đó | không có AnimationStack là FAIL | FBX không có AnimationStack — không có clip nào trong file. | `Xuất lại FBX với Bake Animation bật (NLA Strips / All Actions).` |
| `GEN_F_weights` | F | P0 sửa trước | cluster skin không có weight là FAIL | Cluster skin không có weight — mesh chưa skin hoặc weight bị mất khi xuất. | `Blender: kiểm Weight Paint > 0 rồi xuất lại FBX với Skinning bật.` |
| `GEN_F_names` | F | P0 sửa trước | tên xương chứa '/' / khoảng trắng / ký tự không-ASCII là FAIL | Tên xương chứa '/' / khoảng trắng / ký tự không-ASCII — GLTFExporter/Unity bỏ animation của xương đó. | `Blender Outliner: đổi tên xương chỉ dùng [A-Za-z0-9_.-] (bỏ /, khoảng trắng, dấu tiếng Việt), xuất lại.` |
| `GEN_F` | F | P1 sửa sau đó | lỗi file FBX | Lỗi file FBX. | `Xuất lại FBX binary 7400 từ Blender với Armature + Skinning + Bake Animation.` |
| `GEN_X_bone` | X | P1 sửa sau đó | góc xoay xương / giới hạn ROM WARN 1,0× / FAIL 1,3× | Xương này xoay vượt giới hạn vai trò của nó trong ít nhất 1 clip — khớp xoay quá đà, gây giãn/lật vùng skin của nó. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM của xương này); kiểm key của xương trong clip có giá trị lớn nhất.` |
| `GEN_X_clip` | X | P1 sửa sau đó | 5 ca/clip: xoắn cổ tay 25/45°, gập ngược 10/25°, tay xuyên thân 0,01/0,03, mắt cá 0,02–0,09 m, co/giãn xương 2/10% | Clip này có 1 chỉ số tự sinh vượt ngưỡng (xoắn cổ tay / gập ngược / tay xuyên thân / mắt cá / co giãn xương). | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation: hinge + collide + plant + ground)` |
| `GEN_X_region` | X | P0 sửa trước | khe nách WARN 5/FAIL 10 tia; khe chân WARN 5/FAIL 6 tia (mỗi mức y) | Vùng mesh này (nách/khe chân/tấm che) còn khe hở đo bằng raycast. | `Vá gusset/tấm che cho vùng đó rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld` |
| `GEN_X` | X | P1 sửa sau đó | ca tự sinh vượt ngưỡng của nhóm gốc (T/H/A) | Ca test tự sinh (APG) vượt ngưỡng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` |
| `BOSS_ARMPIT` | T | P0 sửa trước | số tia xuyên khe nách lúc nghỉ ≥ 6/20 (v2 gốc: Punch 15/20, Slash 15/20; sau vá gusset: Punch 12/6, Slash 5/8) | Rách nách boss1: nách không có gusset, weight UpperArm/Chest không chia đều nên tay giơ là hở khe. | `Vá gusset nách (thêm tam giác nối nách–thân, weight UpperArm/Chest 50/50) rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld` |
| `BOSS_LEGGAP` | T | P0 sửa trước | số tia xuyên khe chân ≥ 14/21 (3 mức y=0,12/0,16/0,20 m) | Khe chân boss1 hở: 2 chân tách nhau, không có tấm che phủ khe háng. | `Thêm tấm che apron (x ±0,09 m, z 0,35→0,05 m, weight Hips) như tấm v2, rồi kiểm lại T.apron_cover` |
| `BOSS_APRON_BLUR` | T | P1 sửa sau đó | cạnh texel tấm che < 100×100 (v4_opt chỉ 41×41 texel cho tấm 0,18×0,30 m trên texture 1024²) | Mờ apron boss1: đảo UV của tấm che chỉ chiếm 0,16% texture 1024² nên texture bị kéo mờ. | `Blender UV Editor: phóng to đảo UV tấm che lên ≥100×100 texel, hoặc python3 rigclaude.py optimize {f} {f}_opt.glb --tex 2048` |
| `BOSS_ATTACK_HAND` | H | P1 sửa sau đó | xoắn cổ tay trong clip Attack_* ≥ 25° (WARN) / ≥ 45° (FAIL) | Tay Attack biến dạng boss1: key Hand trong Attack_Punch/Attack_Slash xoắn trục quá mức, cổ tay vặn khi đấm/chém. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ tay); kiểm key Hand.L/Hand.R trong clip Attack đó` |
| `BOSS_ANKLE_WALK` | H | P0 sửa trước | mắt cá thấp nhất lúc Walk ngoài khoảng 0,02–0,09 m (chuẩn v2: 0,055 m cả 2 chân) | Mắt cá Walk không chạm đất boss1: bàn chân lơ lửng hoặc cắm đất, plant/ground của clip Walk chưa đúng. | `python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant + ground cho clip Walk)` |

## Phụ lục C — 12 lệnh mới của rigclaude.py (ví dụ thật trên file boss1)

Cú pháp lấy đúng từ `python3 scripts/rigclaude.py --help` và `--help` từng lệnh. Tất cả 12 lệnh đã chạy thử exit 0 trên `boss1_rigged_v4_opt.glb` (2.202.416 B, 14 clip, 22 khớp) ngày 2026-12-01.

### `diff` — So sánh 2 GLB: xương/clip/texture/kích thước/điểm test

```bash
python3 scripts/rigclaude.py diff boss1_rigged_v4_fixed.glb boss1_rigged_v4_opt.glb
```

Chạy cả 2 file qua bộ test (~40 s/file) rồi in bảng so sánh: kích thước 3.445.204 → 2.202.416 B, 22 khớp, 14 clip, số key từng clip (Idle 1.608 → 301 key).

### `clean` — Xoá node/material/texture/animation không dùng, gộp material trùng

```bash
python3 scripts/rigclaude.py clean boss1_rigged_v4_opt.glb boss1_clean.glb
```

Ra file 2.202.436 B (gần bằng gốc vì file boss1 đã sạch — không có node/material thừa để xoá).

### `split` — Tách từng clip thành 1 GLB riêng

```bash
python3 scripts/rigclaude.py split boss1_rigged_v4_opt.glb split_out/
```

Ra đúng 14 file, 1 file/clip: `boss1_rigged_v4_opt_Attack_Punch.glb`, `..._Run.glb`, …

### `merge` — Gộp clip từ nhiều GLB vào 1 rig (cùng skeleton)

```bash
python3 scripts/rigclaude.py merge boss1_rigged_v4_opt_Idle.glb boss1_rigged_v4_opt_Run.glb boss1_merged.glb
```

Ra file 1.814.396 B, 2 clip (Idle + Run mới thêm). Dừng ngay nếu skeleton lệch — không gộp bừa.

### `rename` — Đổi tên xương theo bảng Mixamo<->Humanoid

```bash
python3 scripts/rigclaude.py rename --map mixamo boss1_rigged_v4_opt.glb boss1_mixamo.glb
```

Đổi tên 21 xương, 1 xương không map được (giữ nguyên): `Head -> mixamorig:Head`, `Hand.L -> mixamorig:LeftHand`, `LowerArm.L -> mixamorig:LeftForeArm`, …

### `rescale` — Đổi chiều cao nhân vật về đúng mét

```bash
python3 scripts/rigclaude.py rescale --height 1.8 boss1_rigged_v4_opt.glb boss1_180.glb
```

Scale toàn bộ rig về đúng chiều cao 1,8 m (dùng khi file xuất sai đơn vị).

### `recenter` — Đưa gốc nhân vật về y=0 + giữa 2 chân

```bash
python3 scripts/rigclaude.py recenter boss1_rigged_v4_opt.glb boss1_centered.glb
```

Dời root về mặt đất (y=0) và giữa 2 chân — sửa lỗi nhân vật lơ lửng/lệch khi đặt xuống đất (xem `G.origin`).

### `mirror` — Lật animation trái<->phải, thêm clip *_Mirror

```bash
python3 scripts/rigclaude.py mirror boss1_rigged_v4_opt.glb boss1_mirrored.glb
```

Giữ 14 clip gốc + thêm 14 clip `*_Mirror`, ra file 2.654.956 B. Kiểm đối xứng L/R (168 mẫu): lệch trung bình 21,3 mm, tối đa 851,7 mm.

### `lod` — Sinh 3 mức LOD 100%/50%/25% tam giác

```bash
python3 scripts/rigclaude.py lod boss1_rigged_v4_opt.glb lod_out/
```

Ra 3 file: `boss1_rigged_v4_opt_LOD0_100pct.glb`, `LOD1_50pct.glb`, `LOD2_25pct.glb` (bản mobile dùng LOD1/LOD2).

### `validate-fbx` — Kiểm FBX binary nghiêm ngặt

```bash
python3 scripts/rigclaude.py validate-fbx boss1.fbx
```

Ví dụ trên file FBX vừa xuất bằng lệnh `fbx` (4.425.116 B): PASS magic Kaydara FBX Binary, version FBX 7400, đủ node gốc FBXHeaderExtension/Documents/Definitions/Objects/Connections/Takes.

### `thumb` — Render ảnh xem trước bằng Blender nền (tư thế nghỉ + giữa mỗi clip)

```bash
python3 scripts/rigclaude.py thumb boss1_rigged_v4_opt.glb thumbs/ --blender ~/workspace/blender/blender-5.1.2-linux-x64/blender
```

Ra 15 ảnh PNG: `rest.png` + 1 ảnh/clip (`Idle.png`, `Run.png`, …). Cần Blender thật nên không chạy được trong Pyodide.

### `report` — Báo cáo phân tích đầy đủ (analyze + điểm test)

```bash
python3 scripts/rigclaude.py report boss1_rigged_v4_opt.glb --json report.json --html report.html
```

Ra `report.json` 4.831 B + `report.html` 2.195 B (điểm test + phân tích, không render ảnh frame lỗi như `rigclaude_test.py --html`).
## Tài liệu liên quan

- `rigclaude.html` — lý thuyết, công thức, số liệu Boss1 đầy đủ.
- `RigPython.html` — chạy test/sửa ngay trong trình duyệt.
- `rigclaude_test_report.html` — báo cáo test đầy đủ (ma trận clip ×
  chỉ số, ảnh frame vỡ nặng nhất): v2 63, v4_fixed 89, v4_opt 89.
- `studio.html` — Studio chính (link RigClaude ở header).
