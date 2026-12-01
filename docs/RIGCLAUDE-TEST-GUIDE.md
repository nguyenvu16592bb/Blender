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

## Tài liệu liên quan

- `rigclaude.html` — lý thuyết, công thức, số liệu Boss1 đầy đủ.
- `RigPython.html` — chạy test/sửa ngay trong trình duyệt.
- `rigclaude_test_report.html` — báo cáo test đầy đủ (ma trận clip ×
  chỉ số, ảnh frame vỡ nặng nhất): v2 63, v4_fixed 89, v4_opt 89.
- `studio.html` — Studio chính (link RigClaude ở header).
