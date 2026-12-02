# Cách test file GLB/FBX để kiểm thử + sửa lỗi (RigClaude)

Bộ test + sửa rig/animation cho file GLB đã rig: `scripts/rigclaude.py`
(phân tích / sửa / tối ưu / xuất FBX) và `scripts/rigclaude_test.py`
(bộ test 463 mục trên file Hòa Thượng 2 (15 clip), 21 nhóm S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E). Chạy được 2 cách: trong trình duyệt
(Pyodide, trang `RigPython.html`) hoặc nhờ Muse chạy hộ trên máy chủ.

## 0. Hai cách chạy

### Cách 1 — Chạy trong trình duyệt (RigPython.html)

Mở `RigPython.html` qua HTTP (GitHub Pages hoặc `python -m http.server`),
không mở bằng `file://`. Trang tự nạp Pyodide v0.26.4 (CDN jsDelivr) +
`scripts/rigclaude.py` + `scripts/rigclaude_test.py`, rồi bấm
**Auto Test Pro** để chạy đủ 21 nhóm ngay trong trình duyệt.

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
Test giúp file boss1 này: chạy rigclaude_test.py đủ 21 nhóm (cấu trúc/hình học/rig/animation/hiệu năng/vết rách/tay-chân/FBX/ca tự sinh/chân/dáng đi/biến dạng chi dưới/tay/giật/chuyển clip/position/secondary/retarget/tay xuyên thân khi xoay/đá/biến dạng chân trái/lỗi mesh),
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

## Phụ lục A — Bảng tra cứu toàn bộ ca test (21 nhóm S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E)

Phần chính của guide (mục 2) mô tả 5 nhóm gốc S/G/R/A/P. Vòng mở rộng 1 thêm 4 nhóm T/H/F/X; vòng mở rộng 2 thêm 6 nhóm L/W/D/M/V/C; vòng mở rộng 3 thêm 3 nhóm U/Q/K; vòng mở rộng 4 (gấp) thêm 2 nhóm Y/Z; vòng mở rộng 5 thêm 1 nhóm E (Mesh) — tổng 21 nhóm. Điểm mới có trọng số (xem mục "Điểm và ngưỡng" — điểm cũ chỉ S/G/R/A/P, điểm mới = S 0,09 · G 0,09 · R 0,09 · A 0,10 · P 0,04 · T 0,05 · H 0,05 · X 0,05 · L 0,05 · W 0,04 · D 0,04 · M 0,05 · V 0,03 · C 0,03 · U 0,06 · Q 0,04 · K 0,04 · Y 0,02 · Z 0,02 · E 0,02; khi nhóm F áp dụng, F lấy 0,08 và các nhóm khác ×0,92). Chi tiết 12 nhóm mới: xem Phụ lục E.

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

## Phụ lục B — Toàn bộ luật chẩn đoán (247 luật: 232 GEN_* + 15 BOSS_*)

Mỗi mục FAIL/WARN trong report JSON đều có trường `diagnosis` {rule, cause, fix, priority} — chẩn đoán là **rule-based theo số đo, chạy hoàn toàn trong trình duyệt, KHÔNG gọi API AI, KHÔNG cần key**. Luật `BOSS_*` được thử trước (chỉ kích hoạt khi số đo vượt ngưỡng nhận diện ghi trong bảng), rồi luật chung theo tiền tố id dài nhất. Ưu tiên: P0 = sửa trước (vỡ hình thấy ngay / sai cấu trúc), P1 = sửa sau đó, P2 = sửa sau cùng. `{f}` trong lệnh sửa là tên file GLB thật. Bảng dưới trích đúng từ `DIAG_RULES` + `BOSS_RULES` trong `scripts/rigclaude_test.py` — 72 luật gốc (67 GEN_* + 5 BOSS_*) cộng 81 luật vòng 2 (75 GEN_* nhóm L/W/D/M/V/C + 6 HT2_*), 56 luật vòng 3 (54 GEN_* nhóm U/Q/K + 2 HT2_*, đã trừ 3 luật trùng) và 16 luật vòng 4 (14 GEN_* nhóm Y/Z + 2 HT2_*) và 22 luật vòng 5 (22 GEN_* nhóm E), tổng **247 luật**. Luật vòng 2–5: xem Phụ lục F (bảng đầy đủ theo nhóm).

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
| `HT2_LEFT_SLIDE` | L | P0 sửa trước | chân trái trượt ≥ 40%H ở file Hòa Thượng 2 (ThatThapNhiQuyenPhap L 54,9%) | Chân trái Hòa Thượng 2 trượt: clip tại chỗ nhưng chân trái không plant, trượt gấp 1,6× chân phải (DichCanKinh L 0,390 m vs R 0,242 m). | `python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái)` |
| `HT2_WRIST_STIFF` | M | P0 sửa trước | ≥ 10 (clip, bên) tay đơ ở file Hòa Thượng 2 (18/30: xoắn cổ tay 0,0° cả 12 clip procedural) | Tay đơ cứng Hòa Thượng 2: 12 clip procedural không có key xoay cổ tay độc lập — bàn tay quay như khối cứng theo cẳng tay. | `Thêm key xoay cổ tay (Hand) vào clip procedural trong Blender; kiểm bằng python3 rigclaude.py wrist {f}` |
| `HT2_CLIP_POP` | C | P0 sửa trước | pop chuyển clip ≥ 1000 mm ở file Hòa Thượng 2 (Death→DichCanKinh 1.630 mm) | Pop chuyển clip Hòa Thượng 2: tư thế kết thúc khác hẳn tư thế bắt đầu (Death gục xuống, _FBX T-pose). | `python3 rigclaude.py clipdiff --all {f}  rồi thêm crossfade 0,25 s giữa các clip trong game` |
| `HT2_FBX_POP` | V | P0 sửa trước | pop góc ≥ 40°/frame ở file Hòa Thượng 2 (LaHanThapBatMon RightForeArm 52°) | Giật interpolation Hòa Thượng 2: key mocap _FBX nhảy 52° trong 1 frame ở cẳng tay phải. | `python3 rigclaude.py interp {f}  rồi làm mượt key RightForeArm (Blender Graph Editor > Smooth Keys)` |
| `HT2_ELBOW_WALK` | M | P0 sửa trước | biên độ khuỷu Walk ≤ 10° ở file Hòa Thượng 2 (3,9°) | Tay treo cứng lúc Walk Hòa Thượng 2: khuỷu gần như không gập/duỗi theo nhịp bước. | `Thêm vung tay vào clip Walk gốc (khuỷu gập/duỗi ~40° theo nhịp bước)` |
| `HT2_DEATH_POP` | C | P0 sửa trước | pop procedural↔procedural ≥ 1000 mm ở file Hòa Thượng 2 (Death→DichCanKinh 1.630 mm, đầu gục xuống) | Death Hòa Thượng 2 kết thúc ở tư thế gục xuống, clip sau bắt đầu đứng thẳng — đầu lệch 1.630 mm. | `Sửa tư thế kết thúc Death về tư thế gốc, hoặc thêm crossfade riêng cho chuyển Death→clip đứng` |
| `HT2_HIPS_UNIT` | U | P0 sửa trước | biên độ Hips y mọi clip ≥ 1,5×H ở file Hòa Thượng 2 (lỗi ×100 vòng 15 clip: 0,462 cm đọc thành 0,462 m) | Lỗi position Hòa Thượng 2: Hips lệch đơn vị ×100 — nhân vật bay lên hàng chục mét. | `python3 rigclaude.py posfix {f} --apply {f}_posfix.glb  (chia 100 translation của Hips)` |
| `HT2_LOOP_IDLE` | U | P0 sửa trước | lệch đầu–cuối clip Idle ≥ 50 mm ở file Hòa Thượng 2 | Loop Idle Hòa Thượng 2 không khép: chạy lặp sẽ giật 1 cái mỗi vòng. | `python3 rigclaude.py loopfix {f} --apply {f}_loopfix.glb  (nối 5 frame cuối về tư thế đầu)` |
| `GEN_Y_arm_pen_L` | Y | P0 sửa trước | mật độ đỉnh thân quanh cổ tay ≥ 25/1000 = FAIL, ≥ 15/1000 = WARN | Tay trái xuyên vào thân khi xoay/đá — cổ tay trái nằm trong khối thân (ToanPhongCuoc L 33,5 đỉnh/1000, nghỉ = 0). | `python3 rigclaude.py armpen {f}  (xem clip/frame nào xuyên) rồi kéo tay ra khỏi thân trong clip xoay đó (Blender: key Hand/Arm xa trục thân hơn khi xoay)` |
| `GEN_Y_arm_pen_R` | Y | P0 sửa trước | mật độ đỉnh thân quanh cổ tay ≥ 25/1000 = FAIL, ≥ 15/1000 = WARN | Tay phải xuyên vào thân khi xoay/đá — cổ tay phải nằm trong khối thân (ToanPhongCuoc R 32,0 đỉnh/1000, nghỉ = 0). | `python3 rigclaude.py armpen {f}  (xem clip/frame nào xuyên) rồi kéo tay ra khỏi thân trong clip xoay đó (Blender: key Hand/Arm xa trục thân hơn khi xoay)` |
| `GEN_Y_arm_pen_frames` | Y | P0 sửa trước | tỉ lệ frame cổ tay trong thân > 20% = FAIL, > 10% = WARN | Nhiều frame cổ tay nằm trong thân — tay xuyên thân kéo dài cả đoạn xoay/đá, không chỉ 1 frame chạm áo (ToanPhongCuoc 29–32% frame). | `python3 rigclaude.py armpen {f}  rồi sửa toàn bộ đoạn tay xuyên trong clip xoay (kéo quỹ đạo tay ra ngoài vòng thân)` |
| `GEN_Y_arm_pen_spin` | Y | P0 sửa trước | mật độ đỉnh thân quanh cổ tay trong clip xoay/đá ≥ 25/1000 = FAIL, ≥ 15/1000 = WARN | Tay xuyên thân đúng lúc xoay 360°/đá cao — tay vung theo quán tính xuyên qua thân khi hông xoay nhanh (ToanPhongCuoc xoay 356,7°). | `python3 rigclaude.py armpen {f}  rồi thêm key trung gian cho tay ở giữa cú xoay (tay ôm sát trước ngực hoặc dang ra ngoài, không để tay quét ngang thân)` |
| `GEN_Y_forearm_pen_spin` | Y | P0 sửa trước | cẳng tay trong clip xoay tới đỉnh thân < 40 mm = FAIL, < 60 mm = WARN | Cẳng tay lún sâu vào vùng thân trong clip xoay/đá — điểm giữa cẳng tay tới đỉnh thân gần nhất chỉ 10 mm (ToanPhongCuoc R), tức cẳng tay chạm hẳn vào khối thân khi xoay. | `python3 rigclaude.py armpen {f}  rồi chỉnh khuỷu ra ngoài khi xoay/đá (khuỷu không ép sát sườn trong lúc xoay)` |
| `GEN_Y_` | Y | P1 sửa sau đó | tay xuyên thân khi xoay/đá — xem nhóm Y | Tay xuyên vào thân khi xoay/đá — xem chi tiết từng mục nhóm Y (mật độ đỉnh thân quanh cổ tay, tỉ lệ frame, cẳng tay). | `python3 rigclaude.py armpen {f}  (đo tay xuyên thân từng clip/từng frame)` |
| `GEN_Z_knee_asym` | Z | P0 sửa trước | chênh gối L/R ≥ 25° = FAIL, ≥ 15° = WARN | Gối trái gập sâu hơn gối phải nhiều — chân trái chịu tải/xoắn lệch (ToanPhongCuoc L 124,1° vs R 92,8°, chênh 31,4°). | `python3 rigclaude.py legasym {f}  rồi kẹp góc gập gối trái trong clip đó (Blender Graph Editor: clamp key LowerLeg trái về gần biên độ phải)` |
| `GEN_Z_slide_asym` | Z | P0 sửa trước | chênh trượt L/R ≥ 10%H = FAIL, ≥ 5%H = WARN | Chân trái trượt khi làm trụ, chân phải gần như không trượt — chân trái không plant trong lúc xoay (ToanPhongCuoc L 0,586 m vs R 0,015 m, chênh 28,6%H). | `python3 rigclaude.py legasym {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái trong clip xoay)` |
| `GEN_Z_lift_asym` | Z | P1 sửa sau đó | chênh nhấc L/R ≥ 0,10 m = FAIL, ≥ 0,05 m = WARN | 2 chân nhấc cao thấp khác nhau nhiều — đá lệch biên độ (ToanPhongCuoc L 0,511 m vs R 0,815 m, chênh 0,304 m). | `python3 rigclaude.py legasym {f}  rồi cân lại biên độ đá 2 chân trong clip đó (key Foot trái/phải)` |
| `GEN_Z_ankle_twist_asym` | Z | P1 sửa sau đó | chênh xoắn cổ chân L/R ≥ 20° = FAIL, ≥ 10° = WARN | Cổ chân trái xoắn lệch so với phải — bàn chân trái vặn khi đá/trụ. | `python3 rigclaude.py legasym {f}  rồi kiểm key Foot trái trong clip đó (xoắn cổ chân quá mức gây vặn bàn chân)` |
| `GEN_Z_weight_asym` | Z | P0 sửa trước | chênh đỉnh chân L/R ≥ 40% = FAIL, ≥ 20% = WARN | Weight lệch hẳn sang chân trái — số đỉnh chân trái chiếm ưu thế gấp 2,6× chân phải (2.288 vs 870), áo/vạt váy bị gán nhầm sang chân trái. | `Blender Weight Paint: cân lại weight vùng vạt áo/háng giữa 2 chân (hoặc gán vạt áo về Hips), rồi xuất lại GLB` |
| `GEN_Z_knee_flex_L` | Z | P1 sửa sau đó | gối trái gập ≥ 140° = FAIL, ≥ 120° = WARN | Gối trái gập sâu khi làm trụ xoay — gần giới hạn giải phẫu 140° (ToanPhongCuoc 124,1°), chân trụ gập quá sâu dễ biến dạng LBS vùng gối. | `python3 rigclaude.py legasym {f}  rồi hạ biên độ gập gối trái trong clip xoay (giữ chân trụ thẳng hơn khi xoay)` |
| `GEN_Z_leg_bonelen_LR` | Z | P1 sửa sau đó | chênh dài xương chân L/R ≥ 20 mm = FAIL, ≥ 10 mm = WARN | Xương chân trái/phải dài khác nhau lúc nghỉ — 2 chân dài ngắn khác nhau, dáng đi khập khiễng. | `Kiểm lại rig lúc nghỉ (Blender Edit Mode: đo dài xương 2 chân); nếu do xuất FBX, xuất lại với cùng scale 2 bên` |
| `GEN_Z_` | Z | P1 sửa sau đó | biến dạng chân trái — xem nhóm Z | Biến dạng chân trái — xem chi tiết từng mục nhóm Z (gối/trượt/nhấc/xoắn/weight). | `python3 rigclaude.py legasym {f}  (so sánh chi tiết chân trái vs phải)` |
| `HT2_ARM_PEN_SPIN` | Y | P0 sửa trước | mật độ đỉnh thân quanh cổ tay trong clip xoay/đá ≥ 25/1000 ở file Hòa Thượng 2 (ToanPhongCuoc 33,5/1000) | Tay xuyên thân khi xoay 360° Hòa Thượng 2: tay vung theo quán tính xuyên qua thân lúc Toàn Phong Cước xoay (cổ tay nằm trong khối thân 29–32% frame). | `python3 rigclaude.py armpen {f}  rồi thêm key trung gian cho tay ở giữa cú xoay (tay ôm sát trước ngực hoặc dang ra ngoài)` |
| `HT2_LEG_L_DEFORM` | Z | P0 sửa trước | chênh trượt chân L/R ≥ 10%H ở file Hòa Thượng 2 (ToanPhongCuoc L 0,586 m vs R 0,015 m, chênh 28,6%H) | Biến dạng chân trái Hòa Thượng 2: chân trái làm trụ xoay nhưng trượt 0,586 m (gấp 39× chân phải) + gối gập 124,1° vs 92,8° — chân trụ sụp/trượt khi xoay. | `python3 rigclaude.py legasym {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái trong clip xoay); kiểm lại Z.knee_asym` |
| `GEN_E_dup_verts` | E | P1 sửa sau đó | >50% FAIL / >30% WARN | Đỉnh trùng vị trí chưa hàn — mesh xuất từ Blender/Tripo tách đỉnh ở UV seam/hard edge (HT2: 52,0% đỉnh trùng, 7.768/14.948). File nặng gấp đôi số đỉnh cần thiết, skin/lod chậm. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_dup_verts_uv` | E | P1 sửa sau đó | >500 FAIL / >100 WARN | Đỉnh thừa thật — trùng cả vị trí lẫn UV (LHS: 592; ThanDieu: 851). Thừa 100%, không mang chi tiết nào. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_dup_tris` | E | P0 sửa trước | >10 FAIL / >0 WARN | Tam giác trùng (cùng 3 đỉnh sau khi hàn) — mặt đúp che lỗ hở bên dưới (HT2: 2; ThanDieu: 196). Xóa 1 cái sẽ lộ lỗ, cần vá sau. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_degen` | E | P0 sửa trước | >100 FAIL / >0 WARN | Mặt suy biến (diện tích ≈ 0) — normal không xác định, gây sọc đen/vệt sáng khi render (ThanDieu: 2.347 mặt diện tích đúng 0). | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_degen_weld` | E | P0 sửa trước | >100 FAIL / >0 WARN | Mặt sụp đổ sau khi hàn — tam giác có 2 đỉnh trùng nhau (ThanDieu: 2.347). Rác từ lúc xuất/convert, không có hình học thật. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_boundary_raw` | E | P2 sửa sau cùng | >20.000 FAIL / >10.000 WARN | Cạnh biên THÔ quá nhiều (boss1 12_sgyz: 24.326; HT2: 13.580) — mesh chưa hàn, gồm UV seam (bình thường) + lỗ hở thật. Cần xem số SAU HÀN mới biết lỗ thật. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_boundary_weld` | E | P1 sửa sau đó | >2% FAIL / >1% WARN | Lỗ hở thật sau khi hàn — cạnh biên còn lại sau khi đã hàn hết UV seam (boss1 v4_fixed: 52). Nhìn xuyên vào trong ở góc khuất. | Đóng lỗ hở trong Blender (Edit Mode > Select Boundary Loop > Fill), rồi xuất lại |
| `GEN_E_nonman_raw` | E | P1 sửa sau đó | >50 FAIL / >0 WARN | Cạnh non-manifold THÔ — cạnh thuộc > 2 tam giác (ThanDieu: 124). Vùng mesh chồng đúp, boolean/subdivide sẽ lỗi. | Sửa cạnh non-manifold trong Blender (Merge by Distance + Fill Holes), rồi xuất lại |
| `GEN_E_nonman_weld` | E | P0 sửa trước | >20 FAIL / >0 WARN | Cạnh non-manifold SAU HÀN — cạnh thuộc > 2 tam giác ngay cả sau khi hàn (HT2: 5; ThanDieu: 378). Mesh chồng đúp thật, không phải do đỉnh chưa hàn. | Sửa cạnh non-manifold trong Blender (Merge by Distance + Fill Holes), rồi xuất lại |
| `GEN_E_isolated` | E | P1 sửa sau đó | >10 FAIL / >0 WARN | Đỉnh cô lập không thuộc tam giác nào — rác từ lúc xuất, làm tăng dung lượng vô ích. | Xóa đỉnh cô lập trong Blender (Edit Mode > Select > Loose Geometry > Delete), rồi xuất lại |
| `GEN_E_islands_raw` | E | P2 sửa sau cùng | >500 FAIL / >100 WARN | Số đảo THÔ quá nhiều (boss1 12_sgyz: 1.781; HT2: 1.003) — mesh vỡ thành nhiều mảnh theo chỉ số thô, chủ yếu do đỉnh chưa hàn (UV seam tách mảnh). | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_islands_weld` | E | P2 sửa sau cùng | >20 FAIL / >5 WARN | Mảnh rời thật sau khi hàn — nhiều hơn 5 mảnh rời độc lập (thân + phụ kiện rời là bình thường, quá nhiều là mesh vỡ). | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_inv_normals` | E | P1 sửa sau đó | >200 FAIL / >50 WARN | Mặt có normal ngược hướng hình học (ThanDieu: 394; boss1 12_sgyz: 136) — vùng đó tối/sáng sai, có thể do lật mặt khi xuất. | Tính lại pháp tuyến trong Blender (Mesh > Normals > Recalculate Outside), rồi xuất lại |
| `GEN_E_winding` | E | P0 sửa trước | >50 FAIL / >0 WARN | Chiều mặt (winding) không nhất quán — cạnh chung được 2 tam giác duyệt cùng chiều, 1 mặt bị lật (HT2: 10 — khớp số liệu cũ; ThanDieu: 721). Nhìn từ ngoài sẽ trong suốt. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
| `GEN_E_selfx` | E | P0 sửa trước | >10 FAIL / >0 WARN | Tam giác tự cắt nhau (xuyên sâu > 0,5 mm) — 2 vùng mesh xuyên qua nhau (vd. áo xuyên vào thân), thấy rõ khi nhân vật cử động. | Sửa vùng tự cắt trong Blender (di chuyển đỉnh/tách mặt chồng), rồi xuất lại |
| `GEN_E_uv_missing` | E | P2 sửa sau cùng | >100 FAIL / >0 WARN | Tam giác không có UV — thuộc primitive không có TEXCOORD_0, vùng đó không có texture (hiện màu trơn). | Gán UV trong Blender (Smart UV Project) cho mặt thiếu UV, rồi xuất lại |
| `GEN_E_uv_out` | E | P2 sửa sau cùng | >100 FAIL / >0 WARN | UV ngoài [0,1] — chỉ lỗi nếu texture không lặp (wrap); nếu texture lặp thì vô hại. | Scale UV về trong [0,1] trong Blender (UV Editor > Pack Islands), rồi xuất lại |
| `GEN_E_uv_zero` | E | P2 sửa sau cùng | >100 FAIL / >10 WARN | Tam giác UV diện tích 0 — texture bị kéo thành vệt ở vùng đó (boss1: 17; ThanDieu: 14). | Sửa UV diện tích 0 trong Blender (UV Editor > Pack Islands / Unwrap lại), rồi xuất lại |
| `GEN_E_uv_overlap` | E | P1 sửa sau đó | >500 FAIL / >100 WARN | Tam giác UV chồng nhau từng phần (boss1 v4_fixed: 432; ThanDieu: 543) — 2 vùng khác nhau xài chung vùng texture, vẽ chi tiết sẽ lem sang nhau. (Mirror giống hệt nhau đã loại.) | Trải lại UV trong Blender (UV Editor > Pack Islands, chừa margin), rồi xuất lại |
| `GEN_E_aspect` | E | P1 sửa sau đó | >3% FAIL / >1% WARN | Tam giác quá dài/mảnh (tỉ lệ cạnh > 20) — shading sọc, mô phỏng vải/khăn lỗi (ThanDieu từng có 2.278 nhưng toàn là mặt suy biến, đã tách riêng sang E.degen). | Retopo/simplify vùng tam giác mảnh trong Blender, rồi xuất lại |
| `GEN_E_texel` | E | P2 sửa sau cùng | >4,0 FAIL / >2,0 WARN | Mật độ texel không đều giữa các primitive — vùng nét gấp nhiều lần vùng khác (chỉ phân biệt khi file có nhiều mesh/prim). | Trải lại UV / đồng nhất kích thước texture các vùng trong Blender, rồi xuất lại |
| `GEN_E_` | E | P1 sửa sau đó | theo ngưỡng nhóm E | Lỗi mesh (đỉnh/mặt/cạnh/UV/tự cắt) — xem chi tiết từng mục nhóm E. | `python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng/suy biến + tính lại pháp tuyến; đo lại bằng `python3 rigclaude.py meshcheck {f}_meshfix.glb`) |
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
## Phụ lục D — 34 lệnh mới (vòng 2 + vòng 3 + vòng 4 + vòng 5)

Vòng 2 thêm 18 lệnh, vòng 3 thêm 11 lệnh, vòng 4 thêm 2 lệnh, vòng 5 thêm 3 lệnh mesh — tổng `rigclaude.py` có **51 lệnh** (17 cũ + 34 mới).
Mỗi lệnh đều chạy thật trên file Hòa Thượng 2 (`hoathuong2_rigged_15clips.glb`, 15 clip, 33 xương,
cao 1,998 m). Số đo dưới đây là kết quả thật.

### Vòng 2 — chân/dáng đi + tay/chuyển động (18 lệnh)

| Lệnh | Đo được trên file Hòa Thượng 2 (15 clip) |
|------|------------------------------------------|
| `legfix` | Tổng trượt L 4,534 m / R 4,504 m; `--apply` → L 0,833 m / R 1,093 m |
| `legcompare` | Tư thế nghỉ đối xứng tuyệt đối 0,0 mm; gối max L 54,5° vs R 74,1° (NguHinhQuyen) |
| `footslide` | Trượt từng clip/bên: ThatThapNhi L 1,096–1,128 m vs R 0,932–0,947 m |
| `footplant` | Mắt cá nghỉ 0,122 m; ngón chân không chìm dưới đất; nhấc chân L 0,145 m vs R 0,280 m (NguHinhQuyen) |
| `gait` | Walk sải 0,645 m (32,3%H), nhịp 96 bước/phút; Run sải 0,666 m (33,4%H), nhịp 120/phút |
| `symmetry` | Gương nghỉ 0,0 mm; Hips lệch khỏi trục giữa 2 đùi 6,6 mm |
| `pose-diff` | Tự so với chính mình = 0,0 mm (sanity check) |
| `batch-test` | Chạy test hàng loạt nhiều file, bảng điểm so sánh |
| `clipstats` | Hông bob Walk 0,033 m / Run 0,024 m; gối max từng clip |
| `bonelen` | Xương không co/giãn: 0,00% mọi clip |
| `armfix` | Tay đơ 18 (clip, bên); khuỷu Walk biên độ 3,9°; `--apply` chạy fix_animation |
| `armcompare` | Chênh vung vai L/R lớn nhất 11,1° (procedural) |
| `wrist` | Xoắn cổ tay 0,0° cả 12 clip procedural; 28–37° ở 3 clip `_FBX` |
| `elbow` | Khuỷu lệch ngang tới 64,8° (Chưởng R); gập ngược 0° |
| `shoulder` | Tốc độ tay max 15,47 m/s (Thủ R) |
| `jointtravel` | Khớp đơ nhất / bận nhất từng clip (tay đơ đi <0,05 m) |
| `interp` | Pop max 52,4°/frame (Môn, RightForeArm); procedural ≤13,1° |
| `clipdiff` | Pop chuyển clip max 1.630 mm (Death→DichCanKinh); 8/15 cặp = 0 mm |

### Vòng 3 — mượt mà/secondary/position/retarget (11 lệnh)

| Lệnh | Đo được trên file Hòa Thượng 2 (15 clip) |
|------|------------------------------------------|
| `smooth` | Pop _FBX 52,4°→22,8° (−56%), 43,6°→19,2°, 30,4°→13,4° (cửa sổ 3 key); procedural giảm 0–8% |
| `secondary` | Jitter tay max 49,9 mm (Thủ R, _FBX) vs procedural 1,3–13,5 mm; overshoot max 0,293 m (ThatThapNhi); trễ tay–vai max 12 frame |
| `retarget-check` | Phủ Mixamo 24/30 = 80% (thiếu 6 xương ngón Thumb/Middle; thừa Index2–4); phủ CMU theo vai trò 100% (31/31); độ sâu hierarchy max 11 |
| `posfix` | File 15 clip: KHÔNG lỗi (Hips nghỉ 0,738 m = 36,9%H, biên độ 0,309 m). File lỗi ×100 giả: Hips đi 30,86 m (1544%H) → `--apply` chia 100 → kiểm lại sạch 0,309 m |
| `export-report` | Báo cáo tổng hợp 4 file (15 clip / legarmfix / 12 clip / 4 clip): JSON + HTML |
| `compare-rig` | 15 clip vs 12 clip: cùng 33 khớp, tư thế nghỉ lệch 0 mm; clip chỉ A có: Block/Death/Hit + 3 `_FBX` |
| `weight-map` | 0 đỉnh 0 weight; 0 đỉnh >4 ảnh hưởng; Head chiếm nhiều đỉnh nhất 2.653 |
| `fix-report` | Gom FAIL/WARN theo P0/P1/P2 từ chẩn đoán (chạy rigclaude_test fps=5) |
| `loopfix` | Idle/Run/Walk lệch đầu–cuối 0 mm (đã khép). File loop hỏng giả (Idle lệch 292 mm) → `--apply` → 0 mm |
| `keyframes` | Mật độ key/giây từng clip, key thừa (<0,1°), timestamp trùng |
| `rootmotion` | Hips đi/dịch ròng/trôi/tốc độ/bob từng clip; clip tại chỗ dịch ròng ≈ 0 |

### Vòng 4 — gấp: tay xuyên thân + chân trái file 4 clip (2 lệnh)

| Lệnh | Đo được trên file Hòa Thượng 2 (4 clip) |
|------|------------------------------------------|
| `armpen` | ToanPhongCuoc: mật độ tay xuyên thân L 33,5 / R 32,0 (FAIL); frame xuyên 11% L / 8% R; cẳng tay trong clip xoay R 10 mm; yaw hông 368°; Idle/Walk/Run ≤13,8 (PASS) |
| `legasym` | ToanPhongCuoc: gối L 124,1° vs R 92,8° (chênh 31,4°); trượt L 0,586 m vs R 0,015 m (chênh 28,6%H); nhấc L 0,511 m vs R 0,815 m; đỉnh chân L 2.288 vs R 870 (chênh 44,9%); dài xương L/R 0,0 mm |

### Vòng 5 — mesh (3 lệnh)

| Lệnh | Đo được trên file Hòa Thượng 2 (15 clip) |
|------|------------------------------------------|
| `meshcheck` | 21 mục, 6,0 s: 2 FAIL (dup_verts 52,0%, islands_raw 1.003) + 4 WARN (dup_tris 2, boundary_raw 13.580, nonman_weld 5, winding 10) + 15 PASS; selfx 0 (đã kiểm 85.090/2.855.659 cặp, xuyên >0,5 mm) — khớp 100% với nhóm E của full suite |
| `meshfix` | Bản sao `ht2_meshfix.glb` (2.481.316 B, −14%): verts 14.948 → 7.180 (−7.768 đỉnh trùng), tris 14.500 → 14.498 (−2 mặt trùng), dup_verts 7.768 → 0, dup_tris 2 → 0, đảo thô 1.003 → 1, cạnh biên thô 13.580 → 4, winding 10 → 8, nonmanifold sau hàn 5 → 5 (không sửa non-manifold); 4 cạnh biên còn lại là lỗ thật bị mặt đúp che trước đó — xóa mặt trùng lộ lỗ, không phải lỗi mới. **HỒI QUY PHẢI NÓI RÕ:** `meshfix` làm hỏng 2 mục E khác — uv_overlap 15 → **26.194 FAIL** (hàn giữ 1 UV đại diện làm sập UV ở đường seam; mesh này có 13.580 cạnh biên seam) và inv_normals 34 → **206 FAIL** (tính lại pháp tuyến lộ vùng winding lẫn); nonman_raw 0 → 5 WARN; G.holes 0 → 2 lỗ, G.texel 0,23 → 4,70 WARN. Bù lại: R.seam FAIL → PASS, T.apron_texel WARN → PASS, A.gap WARN → PASS, G.duplicate WARN → PASS, P.splitverts 52% → 0%. Tổng: FAIL 38 → 37, WARN 43 → 35, điểm cũ 63 → 65, điểm E 74 → 76 (chỉ +2 — meshfix hiện chỉ an toàn cho bước hàn/xóa mặt trùng khi mesh không có UV seam dày; vòng sau phải giữ UV theo đỉnh gốc + không tính lại normal khi winding còn lẫn) |
| `mesh-report` | Bảng so sánh 6 file (8,0 s, không đo selfx/UV-overlap): HT2 15/4 clip giống nhau (dupV 52,0%, dupT 2, nonmanW 5, boundW 0, đảo thô 1.003, invN 34, wind 10, aspect 0,30%); boss1 v4_fixed (dupV 35,7%, boundW 52, đảo thô 1.819, invN 18); 12_sgyz (dupV 35,6%, boundW 0, đảo thô 1.781, invN 136); Lệnh Hồ Sung (dupV 24,4%, đảo thô 544, invN 19); Thần Điêu (dupT 319, nonmanW 2.350, boundW 367, đảo thô 934, invN 394, wind 4.644 — các số này tính trước khi lọc mặt suy biến, xem chú thích nhóm E) |

## Phụ lục E — 12 nhóm test mới (vòng 2 + vòng 3 + vòng 4 + vòng 5)

| Nhóm | Nội dung | Mục trên file 15 clip | Điểm file 15 clip cũ |
|------|----------|----------------------|---------------------|
| L | Chân: gối/cổ chân/bàn chân, đối xứng 2 chân, trượt từng bên | 16 | 72 |
| W | Dáng đi: sải, nhịp, trượt Walk/Run, chạm đất, hông bob | 11 | 91 |
| D | Biến dạng chi dưới: xoắn cẳng, gối gập max, chân xuyên thân | 10 | 80 |
| M | Tay: tay đơ, cổ tay, biên độ khuỷu/vai, tốc độ tay | 10 | 32 |
| V | Interpolation/giật: pop/jerk góc, mật độ key | 6 | 33 |
| C | Chuyển clip: pop khớp/cổ tay/hông khi đổi clip | 6 | 9 |
| U | Position/đơn vị: Hips ×100, lật ngược, trôi root, loop không khép | 8 | 72 |
| Q | Secondary motion: jitter cấp frame, overshoot, trễ tay–vai/hông–ngực | 11 | 5 |
| K | Retarget readiness: phủ Mixamo/CMU, vai trò lõi, cặp L/R, ngón tay | 8 | 88 |
| Y | Tay xuyên thân khi xoay/đá: mật độ đỉnh thân quanh cổ tay, tỉ lệ frame, cẳng tay trong clip xoay | 5 | 0 |
| Z | Biến dạng chân trái: đối chiếu L/R gối/cổ chân/nhấc/trượt/weight/dài xương | 7 | 39 |
| E | Mesh: đỉnh trùng/mặt trùng/non-manifold/lỗ hở/mặt suy biến/pháp tuyến/tự cắt/UV/tỉ lệ | 21 | 74 |

Ngưỡng chính nhóm U/Q/K (xem `TH_U`/`TH_Q`/`TH_K` trong `scripts/rigclaude_test.py`):
- U: Hips nghỉ lệch 50%H >0,35 = FAIL; biên độ Hips >1,5×H = FAIL (lỗi ×100); mesh chìm >0,05 m = FAIL;
  AABB Z/Y >1,5 = FAIL; trôi clip tại chỗ >10%H = FAIL; lệch đầu–cuối loop >250 mm = FAIL;
  đầu clip lệch nghỉ >250 mm = FAIL.
- Q: jitter tay/chân RMS >20 mm = FAIL, >8 mm = WARN; overshoot >0,30 m = FAIL; trễ tay–vai
  hoặc hông–ngực >10 frame = FAIL; jitter _FBX >30 mm = FAIL; hiệu cấp 2 lớn nhất >60 mm = FAIL.
- K: phủ Mixamo/CMU <70% = FAIL, <90% = WARN; thiếu ≥3 vai trò lõi = FAIL; xương thừa >20 = FAIL;
  độ sâu hierarchy >15 = FAIL; xương lẻ L/R ≥3 = FAIL; không có ngón tay = WARN.

Điểm nhóm mới bắt được lỗi thật trên file 15 clip cũ: U.clip_start_rest FAIL 835 mm (clip _FBX
bắt đầu T-pose); Q.hand_jitter FAIL 49,9 mm + Q.jitter_peak FAIL 515,5 mm (key _FBX nhảy 1 frame);
Q.hand_lag FAIL 12 frame; K.mixamo_cov WARN 80% (thiếu 6 xương ngón).

Ngưỡng chính nhóm Y/Z (xem `TH_Y`/`TH_Z` trong `scripts/rigclaude_test.py`):
- Y: mật độ đỉnh thân quanh cổ tay ≥25/1000 = FAIL, ≥15 = WARN; tỉ lệ frame xuyên >20% = FAIL,
  >10% = WARN; cẳng tay trong clip xoay tới đỉnh thân <40 mm = FAIL, <60 mm = WARN. Yaw hông đo từ
  kênh xoay local của Hips (yaw world sai khi thân nghiêng: ToanPhongCuoc world 780°, local 368°).
- Z: chênh gối L/R ≥25° = FAIL; chênh trượt L/R ≥10%H = FAIL; chênh nhấc ≥0,10 m = FAIL;
  chênh xoắn cổ chân ≥20° = FAIL; chênh đỉnh chân L/R ≥40% = FAIL; gối trái gập ≥140° = FAIL;
  chênh dài xương ≥20 mm = FAIL.

Điểm nhóm mới bắt được lỗi thật trên file 4 clip cũ (Y 6, Z 23): Y.arm_pen_L/R FAIL 33,5/32,0
(ToanPhongCuoc, luật HT2_ARM_PEN_SPIN kích hoạt), Y.forearm_pen_spin FAIL 10 mm;
Z.slide_asym FAIL 28,6% (luật HT2_LEG_L_DEFORM kích hoạt), Z.knee_asym FAIL 31,4°,
Z.lift_asym FAIL 0,304 m, Z.weight_asym FAIL 44,9%. File fix1 của Track C CHƯA hết lỗi:
Y 0 (tay xuyên R 63,3, frame xuyên 24%), Z 23 (trượt trái 35,3%, nhấc chênh 0,383 m).
Nhóm Y/Z cũng bắt lỗi trên file 15 clip cũ (Y 0: tay xuyên Chưởng 107,6, frame xuyên 46%;
Z 39) và file 12 clip cũ (Y 43, Z 44).
Ngưỡng chính nhóm E (xem `MESH_TH` trong `scripts/rigclaude_test.py` — đồng bộ 21/21 với
`meshcheck` trong `rigclaude.py`, cùng hàm đo lõi `mesh_stats_arrays()` nên CLI và test suite
khớp 100%): dup_verts >50% FAIL / >30% WARN; dup_verts_uv >500 / >100; dup_tris >10 / >0;
degen/degen_weld >100 / >0; boundary_raw >20.000 / >10.000; boundary_weld >2% / >1%;
nonman_raw >50 / >0; nonman_weld >20 / >0; isolated >10 / >0; islands_raw >500 / >100;
islands_weld >20 / >5; inv_normals >200 / >50; winding >50 / >0; selfx >10 / >0;
uv_missing >100 / >0; uv_out >100 / >0; uv_zero >100 / >10; uv_overlap >500 / >100;
aspect >3% / >1%; texel_ratio >4,0 / >2,0. Phân biệt THÔ (chưa hàn — phản ánh file xuất ra
sao, gồm UV seam) vs SAU HÀN (lỗi topology thật); một lỗi chỉ đếm 1 lần — mặt suy biến chỉ đếm
ở degen/degen_weld, loại khỏi cạnh/đảo/aspect/UV-overlap/selfx (Thần Điêu nonman_weld 2.350 →
378, winding 4.644 → 721, dup_tris 328 → 196 sau khi lọc). Self-intersection chỉ đếm xuyên
sâu >0,5 mm (không lọc thì toàn tiếp xúc điểm/cạnh do đỉnh trùng: 3.611 cặp giả trên HT2).
Weld eps = 1e-5 × max(1,0, cao) — giống SkinMesh; file lượng tử hóa (KHR_mesh_quantization)
được giải lượng tử về float trước khi đo.

Điểm nhóm E bắt được lỗi thật (full suite vòng 5, fps 15): file 15 clip E=74
(FAIL dup_verts 52,0% + islands_raw 1.003; WARN dup_tris 2, boundary_raw 13.580, nonman_weld 5,
winding 10 — đúng số liệu đã biết 2 tam giác trùng / 5 non-manifold / 10 winding, nhưng chỉ
khi đo trên mesh ĐÃ HÀN); file 4 clip E=74 (cùng mesh, cùng 6 mục xấu);
boss1 v4_fixed E=74 (FAIL boundary_raw 24.498 + islands_raw 1.819 —
khớp đúng số liệu đã biết 24.326 boundary / 1.781 đảo của bản 12_sgyz; WARN dup_verts 35,7%,
dup_verts_uv 156, uv_zero 17, uv_overlap 432); boss1 12_sgyz E=76;
Lệnh Hồ Sung E=80 (đảo thô 544 — số 708 trong
nhiệm vụ KHÔNG tái hiện trên file GLB hiện có, có thể đo trên biến thể file khác; dup_verts_uv 592 FAIL);
Thần Điêu E=31 — mesh bẩn nhất: dup_tris 196,
degen 2347, nonman_weld 378, winding 721,
inv_normals 394, uv_overlap 543 (số 625 đảo trong nhiệm vụ
KHÔNG tái hiện: đảo thô 1814 trên file GLB này). Sau `meshfix`, file HT2
E 74 → 76 — chỉ +2 (xem hồi quy bên dưới: sửa được 4 mục nhưng làm hỏng 2 mục E khác).
File legarmfix/12 clip cùng mesh HT2 nên E=74.
**Hồi quy meshfix (đo thật, full suite):** sau `meshfix`, E chỉ 74 → 76
(+2 — sửa được dup_verts FAIL → PASS, islands_raw FAIL → PASS, dup_tris + boundary_raw WARN → PASS) nhưng
làm hỏng uv_overlap 15 → 26.194 FAIL và inv_normals 34 → 206 FAIL, nonman_raw 0 → 5 WARN,
G.holes 0 → 2 lỗ (4 cạnh biên thật), G.texel 0,23 → 4,70 WARN; bù lại R.seam FAIL → PASS,
T.apron_texel WARN → PASS, A.gap WARN → PASS, G.duplicate WARN → PASS, P.splitverts 52% → 0%.
Tổng file meshfix: FAIL 38 → 37, WARN 43 → 35, điểm cũ 63 → 65, chẩn đoán phủ 173/173.
Kết luận: `meshfix` vòng 5 chỉ an toàn cho bước hàn/xóa mặt trùng khi mesh không có UV seam dày;
vòng sau phải giữ UV theo đỉnh gốc (không gộp UV seam) và không tính lại normal khi winding còn lẫn.


## Phụ lục F — 175 luật chẩn đoán mới (vòng 2 + vòng 3 + vòng 4 + vòng 5)

Vòng 2 thêm 81 luật (75 `GEN_*` nhóm L/W/D/M/V/C + 6 `HT2_*`); vòng 3 thêm 56 luật
(54 `GEN_*` nhóm U/Q/K + 2 `HT2_*` — đã trừ 3 luật trùng `L.toe_sink`/`W.stride_walk`/`C.pop_wrist`);
vòng 4 thêm 16 luật (14 `GEN_*` nhóm Y/Z + 2 `HT2_*`); vòng 5 thêm 22 luật (22 `GEN_*` nhóm E). Tổng 247 luật (232 GEN_* + 15 BOSS_*). Mỗi luật đều có
`diagnosis` {rule, cause, fix, priority} và khớp theo tiền tố id dài nhất trong `diagnose()`.

### Vòng 3 — nhóm U (18 luật)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_U_hips_rest_y` | U.hips_rest_y | lệch 50%H >0,35 FAIL / >0,20 WARN |
| `GEN_U_hips_range` | U.hips_range | >1,5×H FAIL / >0,5×H WARN (lỗi ×100) |
| `GEN_U_ground_rest` | U.ground_rest | chìm >0,05 m FAIL / >0,01 m WARN |
| `GEN_U_up_axis` | U.up_axis | Z/Y >1,5 FAIL / >1,2 WARN |
| `GEN_U_root_drift` | U.root_drift | trôi >10%H FAIL / >2%H WARN |
| `GEN_U_loop_close` | U.loop_close | >250 mm FAIL / >50 mm WARN |
| `GEN_U_clip_start_rest` | U.clip_start_rest | >250 mm FAIL / >100 mm WARN |
| `GEN_U_hips_bob_range` | U.hips_bob_range | >30%H FAIL / >15%H WARN |
| `GEN_U_hips_rest`, `GEN_U_hips`, `GEN_U_ground`, `GEN_U_loop`, `GEN_U_clip_start`, `GEN_U_clip`, `GEN_U_bob`, `GEN_U_up`, `GEN_U_root`, `GEN_U_` | các mục U (luật chung theo tiền tố) | theo ngưỡng nhóm U |

### Vòng 3 — nhóm Q (17 luật)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_Q_hand_jitter`, `GEN_Q_hand_jitter_L`, `GEN_Q_hand_jitter_R` | Q.hand_jitter(_L/_R) | >20 mm FAIL / >8 mm WARN |
| `GEN_Q_foot_jitter`, `GEN_Q_foot_jitter_L`, `GEN_Q_foot_jitter_R` | Q.foot_jitter(_L/_R) | >20 mm FAIL / >8 mm WARN |
| `GEN_Q_overshoot` | Q.overshoot | >0,30 m FAIL / >0,15 m WARN |
| `GEN_Q_hand_lag` | Q.hand_lag | >10 frame FAIL / >5 frame WARN |
| `GEN_Q_hip_chest_lag` | Q.hip_chest_lag | >10 frame FAIL / >5 frame WARN |
| `GEN_Q_jitter_fbx` | Q.jitter_fbx | >30 mm FAIL / >15 mm WARN |
| `GEN_Q_jitter_peak` | Q.jitter_peak | >60 mm FAIL / >30 mm WARN |
| `GEN_Q_hand`, `GEN_Q_foot`, `GEN_Q_jitter`, `GEN_Q_hip_chest`, `GEN_Q_hip`, `GEN_Q_` | các mục Q (luật chung) | theo ngưỡng nhóm Q |

### Vòng 3 — nhóm K (16 luật) + bổ sung nhóm cũ (3 luật — đã trừ 3 luật trùng)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_K_mixamo_cov` | K.mixamo_cov | <70% FAIL / <90% WARN |
| `GEN_K_cmu_cov` | K.cmu_cov | <70% FAIL / <90% WARN |
| `GEN_K_missing_core` | K.missing_core | ≥3 FAIL / ≥1 WARN |
| `GEN_K_extra_bones` | K.extra_bones | >20 FAIL / >10 WARN |
| `GEN_K_hierarchy_depth` | K.hierarchy_depth | >15 FAIL / >12 WARN |
| `GEN_K_name_pairs` | K.name_pairs | ≥3 FAIL / ≥1 WARN |
| `GEN_K_fingers` | K.fingers | không có ngón = WARN |
| `GEN_K_retarget_ready` | K.retarget_ready | Mixamo <90% hoặc thiếu lõi/ngón = WARN |
| `GEN_K_mixamo`, `GEN_K_cmu`, `GEN_K_missing`, `GEN_K_extra`, `GEN_K_hierarchy`, `GEN_K_name`, `GEN_K_finger`, `GEN_K_` | các mục K (luật chung) | theo ngưỡng nhóm K |
| `GEN_W_contact_walk_L` | W.contact_walk_L | chạm đất <40% FAIL / <50% WARN |
| `GEN_D_knee_flex_max` | D.knee_flex_max | gập >1,3×140° FAIL |
| `GEN_M_elbow_flex_max` | M.elbow_flex_max | gập >1,2×145° FAIL |

### Vòng 3 — 2 luật HT2_* mới (chỉ kích hoạt khi tên file chứa `hoathuong2`)

| Luật | Áp dụng | Điều kiện kích hoạt |
|------|---------|-------------------|
| `HT2_HIPS_UNIT` | U.hips_range | biên độ Hips ≥1,5×H (lỗi ×100 vòng 15 clip) — đã kiểm trên file lỗi ×100 giả: kích hoạt đúng |
| `HT2_LOOP_IDLE` | U.loop_close | lệch đầu–cuối Idle ≥50 mm — đã kiểm trên file loop hỏng giả (292 mm): kích hoạt đúng |

### Vòng 4 — nhóm Y (6 luật)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_Y_arm_pen_L` | Y.arm_pen_L | mật độ ≥25/1000 FAIL / ≥15 WARN |
| `GEN_Y_arm_pen_R` | Y.arm_pen_R | mật độ ≥25/1000 FAIL / ≥15 WARN |
| `GEN_Y_arm_pen_frames` | Y.arm_pen_frames | >20% FAIL / >10% WARN |
| `GEN_Y_arm_pen_spin` | Y.arm_pen_spin | mật độ ≥25/1000 FAIL / ≥15 WARN |
| `GEN_Y_forearm_pen_spin` | Y.forearm_pen_spin | <40 mm FAIL / <60 mm WARN (chỉ clip xoay/đá) |
| `GEN_Y_` | các mục Y (luật chung) | theo ngưỡng nhóm Y |

### Vòng 4 — nhóm Z (8 luật)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_Z_knee_asym` | Z.knee_asym | chênh gối ≥25° FAIL / ≥15° WARN |
| `GEN_Z_slide_asym` | Z.slide_asym | chênh trượt ≥10%H FAIL / ≥5%H WARN |
| `GEN_Z_lift_asym` | Z.lift_asym | chênh nhấc ≥0,10 m FAIL / ≥0,05 m WARN |
| `GEN_Z_ankle_twist_asym` | Z.ankle_twist_asym | chênh xoắn ≥20° FAIL / ≥10° WARN |
| `GEN_Z_weight_asym` | Z.weight_asym | chênh đỉnh ≥40% FAIL / ≥20% WARN |
| `GEN_Z_knee_flex_L` | Z.knee_flex_L | gối trái ≥140° FAIL / ≥120° WARN |
| `GEN_Z_leg_bonelen_LR` | Z.leg_bonelen_LR | chênh dài xương ≥20 mm FAIL / ≥10 mm WARN |
| `GEN_Z_` | các mục Z (luật chung) | theo ngưỡng nhóm Z |

### Vòng 4 — 2 luật HT2_* mới (chỉ kích hoạt khi tên file chứa `hoathuong2`)

| Luật | Áp dụng | Điều kiện kích hoạt |
|------|---------|-------------------|
| `HT2_ARM_PEN_SPIN` | Y.arm_pen_spin | mật độ ≥25/1000 trong clip xoay/đá — đã kiểm trên file 4 clip cũ: kích hoạt đúng (ToanPhongCuoc 33,5); file fix1 vẫn kích hoạt (63,3) |
| `HT2_LEG_L_DEFORM` | Z.slide_asym | chênh trượt L/R ≥10%H — đã kiểm trên file 4 clip cũ: kích hoạt đúng (28,6%); file fix1 vẫn kích hoạt (35,3%) |

### Vòng 5 — nhóm E (22 luật)

| Luật | Áp dụng | Ngưỡng |
|------|---------|--------|
| `GEN_E_dup_verts` | E.dup_verts | >50% FAIL / >30% WARN |
| `GEN_E_dup_verts_uv` | E.dup_verts_uv | >500 FAIL / >100 WARN |
| `GEN_E_dup_tris` | E.dup_tris | >10 FAIL / >0 WARN |
| `GEN_E_degen`, `GEN_E_degen_weld` | E.degen, E.degen_weld | >100 FAIL / >0 WARN |
| `GEN_E_boundary_raw` | E.boundary_raw | >20.000 FAIL / >10.000 WARN |
| `GEN_E_boundary_weld` | E.boundary_weld | >2% FAIL / >1% WARN |
| `GEN_E_nonman_raw`, `GEN_E_nonman_weld` | E.nonman_raw, E.nonman_weld | >50 / >20 FAIL, >0 WARN |
| `GEN_E_isolated` | E.isolated | >10 FAIL / >0 WARN |
| `GEN_E_islands_raw` | E.islands_raw | >500 FAIL / >100 WARN |
| `GEN_E_islands_weld` | E.islands_weld | >20 FAIL / >5 WARN |
| `GEN_E_inv_normals` | E.inv_normals | >200 FAIL / >50 WARN |
| `GEN_E_winding` | E.winding | >50 FAIL / >0 WARN |
| `GEN_E_selfx` | E.selfx | >10 FAIL / >0 WARN |
| `GEN_E_uv_missing`, `GEN_E_uv_out` | E.uv_missing, E.uv_out | >100 FAIL / >0 WARN |
| `GEN_E_uv_zero` | E.uv_zero | >100 FAIL / >10 WARN |
| `GEN_E_uv_overlap` | E.uv_overlap | >500 FAIL / >100 WARN |
| `GEN_E_aspect` | E.aspect | >3% FAIL / >1% WARN |
| `GEN_E_texel` | E.texel | >4,0 FAIL / >2,0 WARN |
| `GEN_E_` | các mục E (luật chung) | theo ngưỡng nhóm E |

### Vòng 2 — 81 luật (tóm tắt, xem `DIAG_RULES`/`BOSS_RULES` trong code)

75 `GEN_*` nhóm L/W/D/M/V/C (mỗi mục nhóm mới có luật riêng + luật chung theo tiền tố, vd.
`GEN_L_slide_L`, `GEN_M_wrist_stiff`, `GEN_V_pop_max`, `GEN_C_pop_max`) và 6 `HT2_*`:
`HT2_LEFT_SLIDE` (trượt chân trái ≥40%H), `HT2_WRIST_STIFF` (≥10 cặp tay đơ),
`HT2_CLIP_POP` (pop chuyển clip ≥1000 mm), `HT2_FBX_POP` (pop góc ≥40°/frame),
`HT2_ELBOW_WALK` (biên độ khuỷu Walk ≤10°), `HT2_DEATH_POP` (pop procedural ≥1000 mm).

## Tài liệu liên quan

- `rigclaude.html` — lý thuyết, công thức, số liệu Boss1 đầy đủ.
- `RigPython.html` — chạy test/sửa ngay trong trình duyệt.
- `rigclaude_test_report.html` — báo cáo test đầy đủ (ma trận clip ×
  chỉ số, ảnh frame vỡ nặng nhất): v2 63, v4_fixed 89, v4_opt 89.
- `studio.html` — Studio chính (link RigClaude ở header).
