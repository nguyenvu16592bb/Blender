# Cách test file GLB/FBX để kiểm thử + sửa lỗi (RigClaude)

Bộ test + sửa rig/animation cho file GLB đã rig: `scripts/rigclaude.py`
(phân tích / sửa / tối ưu / xuất FBX) và `scripts/rigclaude_test.py`
(bộ test 718 luật chẩn đoán trên 43 nhóm S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E/N/O/J/B/S1/G1/U1/R1/A1/C1/P1/S2/G2/U2/R2/A2/P2/C2/VR/KF/VH/PH — xem Phụ lục F + H.10 + H.11 + H.12 + H.14). Chạy được 2 cách: trong trình duyệt
(Pyodide, trang `RigPython.html`) hoặc nhờ Muse chạy hộ trên máy chủ.

## 0. Hai cách chạy

### Cách 1 — Chạy trong trình duyệt (RigPython.html)

Mở `RigPython.html` qua HTTP (GitHub Pages hoặc `python -m http.server`),
không mở bằng `file://`. Trang tự nạp Pyodide v0.26.4 (CDN jsDelivr) +
`scripts/rigclaude.py` + `scripts/rigclaude_test.py`, rồi bấm
**Auto Test Pro** để chạy 39 nhóm (456 luật) ngay trong trình duyệt —
loader Pyodide hiện chỉ nạp 5 file `.py` (`rigclaude_test` + ext/ext2/ext3),
chưa nạp ext4/ext5/ext6/ext7 (xem H.14.6); đủ 43 nhóm/718 luật cần chạy
bằng CPython (cách 2).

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
Test giúp file boss1 này: chạy rigclaude_test.py đủ 43 nhóm (cấu trúc/hình học/rig/animation/hiệu năng/vết rách/tay-chân/FBX/ca tự sinh/chân/dáng đi/biến dạng chi dưới/tay/giật/chuyển clip/position/secondary/retarget/tay xuyên thân khi xoay/đá/biến dạng chân trái/lỗi mesh/chuyển động/tư thế/tải trọng/hoạt ảnh mở rộng/vật lý chuyển động/cấu trúc-hình học-UV-rig-animation-tương thích-hiệu năng mở rộng ext + định dạng-hình học-texture-rig-animation-hiệu năng-nền tảng ext2),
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

## 6b. Xuất file đã sửa — GLB / FBX (trong trình duyệt, xuyên suốt quá trình)

Luồng test → sửa → test lại → xuất khép kín trong trình duyệt, không cần
chạy lệnh tay:

**`RigPython.html` — sửa bằng Python thật (Pyodide):**
- Mục 05: nút **"Chạy fix trong trình duyệt (Pyodide)"** chạy đúng chuỗi của
  lệnh `fix` (§5): `fix_weights` (rebuild, smooth 6, power 4.0) →
  `fix_structure` → `fix_animation` (plant + ground + hinge), lưu
  `<tên>_fixed.glb`, kiểm magic `glTF` + size > 0 mới nhận. Chậm ~5× CPython
  (fix_weights trên boss1 v4: 4,7 s; `fix_animation` nhiều clip lâu hơn nhiều),
  không hủy được giữa bước — để trang chạy, không đóng tab.
- Nút **"Tải GLB đã sửa"** (mục 05 + mục 08 APG) tải đúng file `<tên>_fixed.glb`
  vừa sửa; nút **"Nạp file đã sửa vào mục 02 và chạy test lại"** nạp lại file
  đã sửa rồi chạy Auto Test Pro — bảng so sánh trước/sau (mục 05) hiện điểm
  trước → sau.
- Nút **"Xuất FBX"** (mục 05 + mục 08): mở modal hiện câu lệnh chính xác
  `python3 rigclaude.py fbx <tên>_fixed.glb <tên>.fbx` + nút Copy + nút tải
  GLB đã sửa + hướng dẫn gửi cho Muse chạy hộ (mục 10). **FBX không chạy
  được trong trình duyệt** — cần Blender thật trên máy hoặc gửi GLB đã sửa
  cho Muse (xem `docs/FBX-EXPORT.md`).

**`phân tích.html` — sửa trong trình duyệt (GLTFExporter):**
- Nút **"Xuất GLB đã sửa" / "Xuất FBX"** ở 3 chỗ dùng chung một trạng thái
  (mục 06 sửa lỗi, panel Auto Gen AI mục 03b, mục 07 báo cáo): file GLB xuất
  ra là `<tên>_fixed_pt.glb` (hậu tố `_pt` = xuất qua GLTFExporter trong
  trình duyệt — khác `_fixed.glb` của `rigclaude.py fix`, đừng nhầm 2 loại
  file). Modal FBX giống bên `RigPython.html`. **FBX ASCII nhanh trong trình
  duyệt đã BỎ** (writer trong `studio.html` chưa từng kiểm nhập bằng
  Blender/Mixamo thật — chỉ kiểm cấu trúc) — xem `docs/PHAN-TICH.md` §06(c).

**Nhật ký xuất (cả 2 trang):** mỗi lần xuất ghi {tên file, định dạng
(`GLB` / `FBX-lệnh`), kích thước, điểm lúc xuất, lệnh `fbx` đã dùng} — hiện
trong báo cáo HTML/JSON (key `exports`) + cột "Đã xuất" ở bảng lịch sử.
Nút xuất luôn dùng file đã sửa **mới nhất** (sau lần sửa/kiểm lại cuối cùng). Cột "Đã xuất" ở bảng lịch sử (mục 07, RigPython.html) suy ra từ nhật ký xuất theo **tên file**: khớp chính xác trước; chỉ khi file đã xuất chưa có dòng lịch sử khớp chính xác thì mới khớp theo tên gốc chuẩn hóa (bỏ hậu tố `_fixed` / `_fixed_pt` / `_opt` / `_clean`) — nên sau khi test lại file đã sửa, nhãn "Đã xuất" chỉ hiện ở dòng file đã xuất, dòng file gốc trở về "—". Các mục `exports` cũ gắn sai dòng (bản trước 2026-12-03) bị bỏ qua khi render. Modal FBX của RigPython.html nay có mục (A) FBX chuẩn + (B) giải thích vì sao không có nút xuất FBX trực tiếp, với nhãn đỏ giống hệt phân tích.html.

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

## Phụ lục A — Bảng tra cứu toàn bộ ca test (43 nhóm S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E/N/O/J/B/S1/G1/U1/R1/A1/C1/P1/S2/G2/U2/R2/A2/P2/C2/VR/KF/VH/PH)

Phần chính của guide (mục 2) mô tả 5 nhóm gốc S/G/R/A/P. Vòng mở rộng 1 thêm 4 nhóm T/H/F/X; vòng mở rộng 2 thêm 6 nhóm L/W/D/M/V/C; vòng mở rộng 3 thêm 3 nhóm U/Q/K; vòng mở rộng 4 (gấp) thêm 2 nhóm Y/Z; vòng mở rộng 5 thêm 1 nhóm E (Mesh); đợt 2 phân tích.html thêm 4 nhóm N/O/J/B (chuyển động/tư thế/tải trọng/hoạt ảnh mở rộng); vòng 6 thêm 14 nhóm ext/ext2 (S1/G1/U1/R1/A1/C1/P1 + S2/G2/U2/R2/A2/P2/C2) và nối file ext3 thật của Claude Pro (18 luật, dùng chung nhóm gốc S/R/A/P/C — S3/R3/A3/P3/C3 chỉ là tên mục trong file thật); gộp 2 đợt thêm 3 nhóm VR/KF/VH (VRM, face/morph, VRM humanoid); đợt 3 thêm 1 nhóm PH (60 luật vật lý chuyển động, xem H.14) — tổng 43 nhóm. Bảng này chưa liệt kê từng ca VR/KF/VH/PH — chi tiết 4 nhóm mới: xem Phụ lục H.10/H.11/H.12/H.14. Điểm mới có trọng số (xem mục "Điểm và ngưỡng" — điểm cũ chỉ S/G/R/A/P, điểm mới = S 0,09 · G 0,09 · R 0,09 · A 0,10 · P 0,04 · T 0,05 · H 0,05 · X 0,05 · L 0,05 · W 0,04 · D 0,04 · M 0,05 · V 0,03 · C 0,03 · U 0,06 · Q 0,04 · K 0,04 · Y 0,02 · Z 0,02 · E 0,02 · N 0,04 · O 0,04 · J 0,03 · B 0,03 · S1/G1/U1/R1/A1/C1/P1/S2/G2/U2/R2/A2/P2/C2/VR/KF/VH/PH mỗi nhóm 0,01; khi nhóm F áp dụng, F lấy 0,08 và các nhóm khác ×0,92). Chi tiết 12 nhóm mới: xem Phụ lục E; chi tiết 4 nhóm N/O/J/B: xem Phụ lục G; chi tiết 14 nhóm ext/ext2 + ext3: xem Phụ lục H.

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

### N — Chuyển động

Đo tốc độ/gia tốc/jerk từng khớp trên mẫu @30 fps (góc từng khớp so với nghỉ + vị trí world từng khớp), 9 mục/clip. Trọng số 0,04.

| Ca test | Nội dung | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------|
| `N.joint_speed` | Khớp xoay quá nhanh (> 450°/giây) — key thưa hoặc mocap lỗi, nhìn như giật. | Khớp xoay quá nhanh (> 450°/giây) — key thưa hoặc mocap lỗi, nhìn như giật. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.foot_speed` | Bàn chân di chuyển quá nhanh (> 2.500 mm/giây) — bước chân không khớp tốc độ thân. | Bàn chân di chuyển quá nhanh (> 2.500 mm/giây) — bước chân không khớp tốc độ thân. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.joint_accel` | Gia tốc góc khớp quá lớn (> 15.000°/s²) — khớp tăng tốc đột ngột, chuyển động không tự nhiên. | Gia tốc góc khớp quá lớn (> 15.000°/s²) — khớp tăng tốc đột ngột, chuyển động không tự nhiên. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.joint_jerk` | Jerk góc quá lớn (> 500.000°/s³) — gia tốc đổi chiều liên tiếp trong vài frame, key nhiễu. | Jerk góc quá lớn (> 500.000°/s³) — gia tốc đổi chiều liên tiếp trong vài frame, key nhiễu. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.knee_range_asym` | Biên độ gập gối 2 chân lệch nhau > 15° lúc Walk/Run — dáng đi khập khiễng. | Biên độ gập gối 2 chân lệch nhau > 15° lúc Walk/Run — dáng đi khập khiễng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.cadence_dev` | Nhịp bước lệch khỏi dải chuẩn (Walk 90–130, Run 150–190 bước/phút) > 20 bước/phút — đi/chạy quá chậm hoặc quá vội. | Nhịp bước lệch khỏi dải chuẩn (Walk 90–130, Run 150–190 bước/phút) > 20 bước/phút — đi/chạy quá chậm hoặc quá vội. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.root_vs_step` | Hips vẫn trôi trong khi cả 2 chân đang chạm đất — root motion không khớp bước chân, nhân vật trượt. | Hips vẫn trôi trong khi cả 2 chân đang chạm đất — root motion không khớp bước chân, nhân vật trượt. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.hand_speed_asym` | Tốc độ 2 tay lệch nhau > 30% — 1 tay vung mạnh, 1 tay đơ. | Tốc độ 2 tay lệch nhau > 30% — 1 tay vung mạnh, 1 tay đơ. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.hips_accel` | Gia tốc Hips quá lớn (> 30 m/s² ≈ 3g) — hông giật mạnh, clip có thể bị key lỗi. | Gia tốc Hips quá lớn (> 30 m/s² ≈ 3g) — hông giật mạnh, clip có thể bị key lỗi. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `N.` | Chuyển động bất thường theo số đo nhóm N — xem chi tiết từng mục. | Chuyển động bất thường theo số đo nhóm N — xem chi tiết từng mục. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
### O — Tư thế

Tư thế nghỉ đo trên pose đã dừng mọi action (so với T-pose chuẩn); cân bằng đo trên từng clip đứng/thở. Trọng số 0,04.

| Ca test | Nội dung | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------|
| `O.rest_knee` | Gối gập sẵn > 10° ở tư thế nghỉ — tư thế nghỉ không trung tính, clip nào cũng bắt đầu từ chân hơi chùng. | Gối gập sẵn > 10° ở tư thế nghỉ — tư thế nghỉ không trung tính, clip nào cũng bắt đầu từ chân hơi chùng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.rest_elbow` | Khuỷu gập sẵn > 15° ở tư thế nghỉ — tay nghỉ không buông thẳng tự nhiên. | Khuỷu gập sẵn > 15° ở tư thế nghỉ — tay nghỉ không buông thẳng tự nhiên. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.rest_spine` | Cột sống nghiêng > 12° ở tư thế nghỉ — nhân vật đứng gù/còng sẵn. | Cột sống nghiêng > 12° ở tư thế nghỉ — nhân vật đứng gù/còng sẵn. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.rest_head` | Đầu nghiêng > 10° ở tư thế nghỉ — đầu không thẳng trục cột sống. | Đầu nghiêng > 10° ở tư thế nghỉ — đầu không thẳng trục cột sống. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.rest_shoulder_hip` | Vai hoặc hông lệch cao độ 2 bên > 20 mm ở tư thế nghỉ — khung xương nghỉ đã lệch. | Vai hoặc hông lệch cao độ 2 bên > 20 mm ở tư thế nghỉ — khung xương nghỉ đã lệch. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.rest_arm_sym` | Tay trái/phải không đối xứng ở tư thế nghỉ (lệch gương > 30 mm) — 1 tay đặt sai. | Tay trái/phải không đối xứng ở tư thế nghỉ (lệch gương > 30 mm) — 1 tay đặt sai. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.balance_rest` | Trọng tâm lúc nghỉ lệch khỏi đoạn nối 2 bàn chân > 50 mm — đứng đã mất thăng bằng. | Trọng tâm lúc nghỉ lệch khỏi đoạn nối 2 bàn chân > 50 mm — đứng đã mất thăng bằng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.balance_clip` | Trọng tâm lệch khỏi đoạn nối 2 bàn chân > 50 mm trong clip đứng yên — nhân vật như sắp ngã. | Trọng tâm lệch khỏi đoạn nối 2 bàn chân > 50 mm trong clip đứng yên — nhân vật như sắp ngã. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.spine_bend` | Cột sống cong > 30° trong clip — cúi/gập quá mức, áo choàng và thân dễ biến dạng. | Cột sống cong > 30° trong clip — cúi/gập quá mức, áo choàng và thân dễ biến dạng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.shoulder_tilt` | Vai lệch cao độ 2 bên > 50 mm trong clip — thân nghiêng lệch khi cử động. | Vai lệch cao độ 2 bên > 50 mm trong clip — thân nghiêng lệch khi cử động. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `O.` | Tư thế bất thường theo số đo nhóm O — xem chi tiết từng mục. | Tư thế bất thường theo số đo nhóm O — xem chi tiết từng mục. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
### J — Tải trọng

Ước tính tải từ vị trí trọng tâm (Hips XZ) so với 2 bàn chân — công thức xem Phụ lục G. Trọng số 0,03.

| Ca test | Nội dung | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------|
| `J.load_split` | Chênh tải 2 chân > 30 điểm % lúc cả 2 chân chạm đất — gần như toàn bộ trọng lượng dồn 1 chân. | Chênh tải 2 chân > 30 điểm % lúc cả 2 chân chạm đất — gần như toàn bộ trọng lượng dồn 1 chân. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.load_leg_max` | 1 chân chịu > 70% tải lúc cả 2 chân chạm đất — chân đó quá tải. | 1 chân chịu > 70% tải lúc cả 2 chân chạm đất — chân đó quá tải. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.knee_load` | Chỉ số tải gối > 0,5 (share × sin(góc gập)) — gối vừa gập sâu vừa chịu nhiều tải, dễ đau gối khi diễn lâu. | Chỉ số tải gối > 0,5 (share × sin(góc gập)) — gối vừa gập sâu vừa chịu nhiều tải, dễ đau gối khi diễn lâu. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.knee_joint_max` | Có khớp (gối/hông) chịu tải vượt ngưỡng — khớp đó là điểm yếu của tư thế này. | Có khớp (gối/hông) chịu tải vượt ngưỡng — khớp đó là điểm yếu của tư thế này. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.deep_stance` | Giữ gối gập > 90° khi chân chạm đất quá 1 giây — tấn sâu quá tải gối. | Giữ gối gập > 90° khi chân chạm đất quá 1 giây — tấn sâu quá tải gối. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.land_shock` | Sốc đáp > 20 m/s² khi chân chạm đất — đáp cứng, khớp chịu xung lực lớn. | Sốc đáp > 20 m/s² khi chân chạm đất — đáp cứng, khớp chịu xung lực lớn. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.com_out` | Trọng tâm lệch khỏi điểm giữa 2 chân > 15% chiều cao — thân đổ ra ngoài đế chân. | Trọng tâm lệch khỏi điểm giữa 2 chân > 15% chiều cao — thân đổ ra ngoài đế chân. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.load_shift` | Tải chuyển từ chân này sang chân kia quá nhanh (> 200%/giây) — trọng tâm đảo đột ngột, như vấp. | Tải chuyển từ chân này sang chân kia quá nhanh (> 200%/giây) — trọng tâm đảo đột ngột, như vấp. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.double_support` | Clip đứng yên mà gần như không có frame nào cả 2 chân cùng chạm đất — chân lơ lửng, trọng tâm không có đế đỡ. | Clip đứng yên mà gần như không có frame nào cả 2 chân cùng chạm đất — chân lơ lửng, trọng tâm không có đế đỡ. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `J.` | Tải trọng bất thường theo số đo nhóm J — xem chi tiết từng mục. | Tải trọng bất thường theo số đo nhóm J — xem chi tiết từng mục. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
### B — Hoạt ảnh mở rộng

Loop, mở đầu/kết thúc clip, Idle đứng im, clip trùng, tốc độ vượt mức người thật. Trọng số 0,03.

| Ca test | Nội dung | Ngưỡng (WARN / FAIL) | Lệnh sửa |
|---------|----------|----------------------|----------|
| `B.loop_feet` | Bàn chân đầu–cuối clip loop lệch > 50 mm — loop không khép, chạy lặp sẽ giật 1 cái mỗi vòng. | Bàn chân đầu–cuối clip loop lệch > 50 mm — loop không khép, chạy lặp sẽ giật 1 cái mỗi vòng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.clip_start` | Clip mở đầu đột ngột: khớp đã chạy > 1.500 mm/giây trong 0,2 s đầu — bật clip lên là giật. | Clip mở đầu đột ngột: khớp đã chạy > 1.500 mm/giây trong 0,2 s đầu — bật clip lên là giật. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.clip_end` | Clip kết thúc đột ngột: khớp vẫn chạy > 1.500 mm/giây trong 0,2 s cuối — dừng clip là giật. | Clip kết thúc đột ngột: khớp vẫn chạy > 1.500 mm/giây trong 0,2 s cuối — dừng clip là giật. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.idle_still` | Clip Idle nhưng Hips bob < 10 mm — đứng im gần như tuyệt đối, không phải idle thở, nhìn như tượng. | Clip Idle nhưng Hips bob < 10 mm — đứng im gần như tuyệt đối, không phải idle thở, nhìn như tượng. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.clip_dup` | 2 clip trùng nhau (tư thế đầu + cuối lệch < 20 mm, thời lượng gần bằng nhau) — 1 clip thừa. | 2 clip trùng nhau (tư thế đầu + cuối lệch < 20 mm, thời lượng gần bằng nhau) — 1 clip thừa. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.joint_speed_human` | Tay/chân chạy > 8.000 mm/giây — nhanh hơn mức thường thấy, có thể clip bị tua nhanh; trên 15.000 mm/giây thì vượt cả cú đá xoáy mạnh nhất của người thật. | Tay/chân chạy > 8.000 mm/giây — nhanh hơn mức thường thấy, có thể clip bị tua nhanh; trên 15.000 mm/giây thì vượt cả cú đá xoáy mạnh nhất của người thật. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.clip_static` | Clip (không phải Idle) mà khớp di chuyển tối đa < 50 mm cả clip — clip gần như tĩnh, thừa. | Clip (không phải Idle) mà khớp di chuyển tối đa < 50 mm cả clip — clip gần như tĩnh, thừa. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.short_clips` | Có clip ngắn hơn 0,5 giây — quá ngắn để dùng làm animation hoàn chỉnh. | Có clip ngắn hơn 0,5 giây — quá ngắn để dùng làm animation hoàn chỉnh. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
| `B.` | Hoạt ảnh bất thường theo số đo nhóm B — xem chi tiết từng mục. | Hoạt ảnh bất thường theo số đo nhóm B — xem chi tiết từng mục. | `python3 rigclaude.py fix {f} {f}_fixed.glb` (sửa animation/rig theo chẩn đoán từng mục; xem `fix` trong Phụ lục B) |
### Ngưỡng theo loại nhân vật (`--type`)

| Loại | strain/flip/xuyên thân/gập ngược | ROM | Nhóm H |
|------|-----------------------------------|-----|--------|
| `biped` (mặc định) | ×1,0 | ×1,0 | tay/chân riêng |
| `monster` | ×1,5 | ×1,2 | tay/chân riêng |
| `quadruped` | như biped | như biped | tách fore (chân trước = tay) / hind (chân sau): `H.elbow_fore`, `H.knee_hind`, `H.ankle_walk_fore/hind` |

## Phụ lục B — Toàn bộ luật chẩn đoán (456 luật: 347 GEN_* + 15 BOSS_* + 31 ext + 45 ext2 + 18 ext3)

Mỗi mục FAIL/WARN trong report JSON đều có trường `diagnosis` {rule, cause, fix, priority} — chẩn đoán là **rule-based theo số đo, chạy hoàn toàn trong trình duyệt, KHÔNG gọi API AI, KHÔNG cần key**. Luật `BOSS_*` được thử trước (chỉ kích hoạt khi số đo vượt ngưỡng nhận diện ghi trong bảng), rồi luật chung theo tiền tố id dài nhất. Ưu tiên: P0 = sửa trước (vỡ hình thấy ngay / sai cấu trúc), P1 = sửa sau đó, P2 = sửa sau cùng. `{f}` trong lệnh sửa là tên file GLB thật. Bảng dưới trích đúng từ `DIAG_RULES` + `BOSS_RULES` trong `scripts/rigclaude_test.py` — 72 luật gốc (67 GEN_* + 5 BOSS_*) cộng 81 luật vòng 2 (75 GEN_* nhóm L/W/D/M/V/C + 6 HT2_*), 56 luật vòng 3 (54 GEN_* nhóm U/Q/K + 2 HT2_*, đã trừ 3 luật trùng) và 16 luật vòng 4 (14 GEN_* nhóm Y/Z + 2 HT2_*) và 22 luật vòng 5 (22 GEN_* nhóm E) và 52 luật đợt 1+2 phân tích.html (12 GEN_* nhóm PT + 40 GEN_* nhóm N/O/J/B) và 78 luật vòng 6 (2 GEN_* mới `G.texel_density`/`W.float_run` + 30 luật ext trong `DIAG_RULES_EXT` + 28 luật ext2 trong `DIAG_RULES_EXT2` + 18 luật ext3 thật trong `DIAG_RULES_EXT3`) và 70 luật vòng 7 (13 `GEN_*` blender-skills + 40 `GEN_*` Khronos nhóm S/G/R + 1 `GEN_U1_image_npot` + 16 `GEN_S2_glb_*` container), tổng **456 luật**. Luật vòng 2–5: xem Phụ lục F (bảng đầy đủ theo nhóm); luật N/O/J/B: xem Phụ lục F vòng 6 + Phụ lục G; luật ext/ext2/ext3: xem Phụ lục H.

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

Ghi chú `fix_animation` (từ 2026-12-03): bước collide chỉ giữ cú xoay khi đo lại thấy tỉ lệ xuyên thân của tay đó giảm (kiểm chứng + hoàn tác); clip khép vòng lặp được giữ khép bằng trộn mượt khung cuối về khung đầu; clip LOCO chỉ chặn lún khớp cổ chân, không cộng sink của mesh bàn chân. Trước sửa này, collide làm điểm tụt (fix4 79/68 → 73/66); sau sửa fix4 79/69 → 81/70, fix lần 2 không đổi điểm (idempotent).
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

Vòng 2 thêm 18 lệnh, vòng 3 thêm 11 lệnh, vòng 4 thêm 2 lệnh, vòng 5 thêm 3 lệnh mesh, vòng 6 thêm 5 lệnh (motion/bonename/loopseam/toescrape/propclear), vòng 7 thêm 1 lệnh (stress), đợt 2 gộp luật BAS thêm 1 lệnh (`rootextract`, xem H.12.4), vòng Fix Rounds thêm 1 lệnh (`fix-rounds`, xem H.15) — tổng `rigclaude.py` có **59 lệnh** (17 cũ + 42 mới).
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


## Phụ lục F — 372 luật chẩn đoán mới (vòng 2 + vòng 3 + vòng 4 + vòng 5 + đợt 2 + vòng 6 + vòng 7)

Vòng 2 thêm 81 luật (75 `GEN_*` nhóm L/W/D/M/V/C + 6 `HT2_*`); vòng 3 thêm 56 luật
(54 `GEN_*` nhóm U/Q/K + 2 `HT2_*` — đã trừ 3 luật trùng `L.toe_sink`/`W.stride_walk`/`C.pop_wrist`);
vòng 4 thêm 16 luật (14 `GEN_*` nhóm Y/Z + 2 `HT2_*`); vòng 5 thêm 22 luật (22 `GEN_*` nhóm E); đợt 2 phân tích.html thêm 40 luật (36 `GEN_*` nhóm N/O/J/B + 4 luật fallback chung `GEN_N`/`GEN_O`/`GEN_J`/`GEN_B`) — cộng 12 luật `GEN_PT_*` đợt 1; vòng 6 thêm 78 luật (2 `GEN_*` mới `G.texel_density`/`W.float_run` + 30 luật ext + 28 luật ext2 + 18 luật ext3 thật); vòng 7 thêm 70 luật (13 `GEN_*` blender-skills + 40 `GEN_*` Khronos nhóm S/G/R + 1 `GEN_U1_image_npot` + 16 `GEN_S2_glb_*` container). Tổng 456 luật (347 GEN_* + 15 BOSS_* + 31 ext + 45 ext2 + 18 ext3). Mỗi luật đều có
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

### Đợt 2 phân tích.html — nhóm N/O/J/B (40 luật)

| Luật | Nhóm | Ưu tiên | Ngưỡng / điều kiện |
|------|------|---------|-------------------|
| `GEN_N_joint_speed` | N | P1 sửa sau đó | Khớp xoay quá nhanh (> 450°/giây) — key thưa hoặc mocap lỗi, nhìn như giật. |
| `GEN_N_foot_speed` | N | P1 sửa sau đó | Bàn chân di chuyển quá nhanh (> 2.500 mm/giây) — bước chân không khớp tốc độ thân. |
| `GEN_N_joint_accel` | N | P1 sửa sau đó | Gia tốc góc khớp quá lớn (> 15.000°/s²) — khớp tăng tốc đột ngột, chuyển động không tự nhiên. |
| `GEN_N_joint_jerk` | N | P1 sửa sau đó | Jerk góc quá lớn (> 500.000°/s³) — gia tốc đổi chiều liên tiếp trong vài frame, key nhiễu. |
| `GEN_N_knee_range_asym` | N | P1 sửa sau đó | Biên độ gập gối 2 chân lệch nhau > 15° lúc Walk/Run — dáng đi khập khiễng. |
| `GEN_N_cadence_dev` | N | P2 sửa sau cùng | Nhịp bước lệch khỏi dải chuẩn (Walk 90–130, Run 150–190 bước/phút) > 20 bước/phút — đi/chạy quá chậm hoặc quá vội. |
| `GEN_N_root_vs_step` | N | P1 sửa sau đó | Hips vẫn trôi trong khi cả 2 chân đang chạm đất — root motion không khớp bước chân, nhân vật trượt. |
| `GEN_N_hand_speed_asym` | N | P1 sửa sau đó | Tốc độ 2 tay lệch nhau > 30% — 1 tay vung mạnh, 1 tay đơ. |
| `GEN_N_hips_accel` | N | P1 sửa sau đó | Gia tốc Hips quá lớn (> 30 m/s² ≈ 3g) — hông giật mạnh, clip có thể bị key lỗi. |
| `GEN_N` | N | P2 sửa sau cùng | Chuyển động bất thường theo số đo nhóm N — xem chi tiết từng mục. |
| `GEN_O_rest_knee` | O | P1 sửa sau đó | Gối gập sẵn > 10° ở tư thế nghỉ — tư thế nghỉ không trung tính, clip nào cũng bắt đầu từ chân hơi chùng. |
| `GEN_O_rest_elbow` | O | P2 sửa sau cùng | Khuỷu gập sẵn > 15° ở tư thế nghỉ — tay nghỉ không buông thẳng tự nhiên. |
| `GEN_O_rest_spine` | O | P1 sửa sau đó | Cột sống nghiêng > 12° ở tư thế nghỉ — nhân vật đứng gù/còng sẵn. |
| `GEN_O_rest_head` | O | P2 sửa sau cùng | Đầu nghiêng > 10° ở tư thế nghỉ — đầu không thẳng trục cột sống. |
| `GEN_O_rest_shoulder_hip` | O | P1 sửa sau đó | Vai hoặc hông lệch cao độ 2 bên > 20 mm ở tư thế nghỉ — khung xương nghỉ đã lệch. |
| `GEN_O_rest_arm_sym` | O | P1 sửa sau đó | Tay trái/phải không đối xứng ở tư thế nghỉ (lệch gương > 30 mm) — 1 tay đặt sai. |
| `GEN_O_balance_rest` | O | P1 sửa sau đó | Trọng tâm lúc nghỉ lệch khỏi đoạn nối 2 bàn chân > 50 mm — đứng đã mất thăng bằng. |
| `GEN_O_balance_clip` | O | P1 sửa sau đó | Trọng tâm lệch khỏi đoạn nối 2 bàn chân > 50 mm trong clip đứng yên — nhân vật như sắp ngã. |
| `GEN_O_spine_bend` | O | P1 sửa sau đó | Cột sống cong > 30° trong clip — cúi/gập quá mức, áo choàng và thân dễ biến dạng. |
| `GEN_O_shoulder_tilt` | O | P2 sửa sau cùng | Vai lệch cao độ 2 bên > 50 mm trong clip — thân nghiêng lệch khi cử động. |
| `GEN_O` | O | P2 sửa sau cùng | Tư thế bất thường theo số đo nhóm O — xem chi tiết từng mục. |
| `GEN_J_load_split` | J | P1 sửa sau đó | Chênh tải 2 chân > 30 điểm % lúc cả 2 chân chạm đất — gần như toàn bộ trọng lượng dồn 1 chân. |
| `GEN_J_load_leg_max` | J | P1 sửa sau đó | 1 chân chịu > 70% tải lúc cả 2 chân chạm đất — chân đó quá tải. |
| `GEN_J_knee_load` | J | P1 sửa sau đó | Chỉ số tải gối > 0,5 (share × sin(góc gập)) — gối vừa gập sâu vừa chịu nhiều tải, dễ đau gối khi diễn lâu. |
| `GEN_J_knee_joint_max` | J | P1 sửa sau đó | Có khớp (gối/hông) chịu tải vượt ngưỡng — khớp đó là điểm yếu của tư thế này. |
| `GEN_J_deep_stance` | J | P1 sửa sau đó | Giữ gối gập > 90° khi chân chạm đất quá 1 giây — tấn sâu quá tải gối. |
| `GEN_J_land_shock` | J | P1 sửa sau đó | Sốc đáp > 20 m/s² khi chân chạm đất — đáp cứng, khớp chịu xung lực lớn. |
| `GEN_J_com_out` | J | P1 sửa sau đó | Trọng tâm lệch khỏi điểm giữa 2 chân > 15% chiều cao — thân đổ ra ngoài đế chân. |
| `GEN_J_load_shift` | J | P1 sửa sau đó | Tải chuyển từ chân này sang chân kia quá nhanh (> 200%/giây) — trọng tâm đảo đột ngột, như vấp. |
| `GEN_J_double_support` | J | P0 sửa trước | Clip đứng yên mà gần như không có frame nào cả 2 chân cùng chạm đất — chân lơ lửng, trọng tâm không có đế đỡ. |
| `GEN_J` | J | P2 sửa sau cùng | Tải trọng bất thường theo số đo nhóm J — xem chi tiết từng mục. |
| `GEN_B_loop_feet` | B | P1 sửa sau đó | Bàn chân đầu–cuối clip loop lệch > 50 mm — loop không khép, chạy lặp sẽ giật 1 cái mỗi vòng. |
| `GEN_B_clip_start` | B | P1 sửa sau đó | Clip mở đầu đột ngột: khớp đã chạy > 1.500 mm/giây trong 0,2 s đầu — bật clip lên là giật. |
| `GEN_B_clip_end` | B | P1 sửa sau đó | Clip kết thúc đột ngột: khớp vẫn chạy > 1.500 mm/giây trong 0,2 s cuối — dừng clip là giật. |
| `GEN_B_idle_still` | B | P2 sửa sau cùng | Clip Idle nhưng Hips bob < 10 mm — đứng im gần như tuyệt đối, không phải idle thở, nhìn như tượng. |
| `GEN_B_clip_dup` | B | P2 sửa sau cùng | 2 clip trùng nhau (tư thế đầu + cuối lệch < 20 mm, thời lượng gần bằng nhau) — 1 clip thừa. |
| `GEN_B_joint_speed_human` | B | P1 sửa sau đó | Tay/chân chạy > 8.000 mm/giây — nhanh hơn mức thường thấy, có thể clip bị tua nhanh; trên 15.000 mm/giây thì vượt cả cú đá xoáy mạnh nhất của người thật. |
| `GEN_B_clip_static` | B | P2 sửa sau cùng | Clip (không phải Idle) mà khớp di chuyển tối đa < 50 mm cả clip — clip gần như tĩnh, thừa. |
| `GEN_B_short_clips` | B | P2 sửa sau cùng | Có clip ngắn hơn 0,5 giây — quá ngắn để dùng làm animation hoàn chỉnh. |
| `GEN_B` | B | P2 sửa sau cùng | Hoạt ảnh bất thường theo số đo nhóm B — xem chi tiết từng mục. |

## Phụ lục G — Nhóm kiểm tra mới N/O/J/B (đợt 2 phân tích.html)

4 nhóm mới, 36 mục kiểm tra (N 9 + O 10 + J 9 + B 8), 40 luật `GEN_N/O/J/B_*`
(36 luật riêng + 4 luật fallback chung `GEN_N`/`GEN_O`/`GEN_J`/`GEN_B`), cùng
ngưỡng với 4 nhóm JS (h/i/j/k) trong `phân tích.html` — 2 bên khớp nhau.
Trọng số điểm mới: N 0,04 · O 0,04 · J 0,03 · B 0,03.

### Công thức tải trọng (nhóm J) — mô hình đơn giản, ghi rõ để kiểm lại được

- Tải mỗi chân ≈ tỉ lệ nghịch khoảng cách ngang từ trọng tâm (Hips XZ) tới bàn
  chân: `share_L = d_R / (d_L + d_R)`, `d` = khoảng cách XZ Hips → bàn chân.
  Trọng tâm càng gần chân nào thì chân đó chịu càng nhiều.
  Chênh tải = `|share_L − share_R| × 100` điểm %.
- Chỉ số tải khớp = share chân × sin(góc gập khớp) — khớp nào chịu tải lớn nhất
  là khớp có chỉ số này cao nhất (gối/khuỷu/hông).
- Sốc đáp ≈ gia tốc dọc Hips khi chân vừa chạm đất (frame chân chuyển từ lơ
  lửng → chạm đất).
- Tấn sâu: gối gập > 90° trong lúc chân chạm đất, đo thời gian giữ liên tục.
- Gập hông dùng proxy góc đùi so với thẳng đứng xuống (mẫu 15 fps không có
  chest); `J.double_support` và `O.balance_clip` chỉ chấm clip Idle/đứng/thở
  (clip đá/xoay lệch trọng tâm là cố ý, không phải lỗi).

### Kết quả đo thật trên 2 file mẫu 4 clip (full suite, `--json --html --images 0`)

| File | Điểm cũ (S/G/R/A/P) | Điểm mới 21 nhóm | Điểm mới 25 nhóm | Điểm mới 39 nhóm (full3, 456 luật) | N | O | J | B |
|------|--------------------:|-----------------:|-----------------:|----------------------------------:|---:|---:|---:|---:|
| Hòa Thượng 2 fix4 (33 xương, 4 clip) | 71 | 63 | **64** | **68** (legacy 79) | 41 | 100 | 64 | 50 |
| Lệnh Hồ Sung 4 clip (41 xương, 4 clip) | 66 | 70 | **69** | **73** (legacy 74) | 65 | 73 | 50 | 55 |
| boss1 v4_fixed (22 xương) | — | — | — | **78** (legacy 91) | — | — | — | — |

Lỗi thật nhóm mới bắt được (đã chạy thật, không bịa): fix4 — tốc độ góc
1.509°/s FAIL, gia tốc 45.284°/s² FAIL, jerk 1.120.933°/s³ FAIL, tốc độ bàn
chân 3.458 mm/s WARN, clip mở đầu 5.089 mm/s FAIL, Idle đứng im 0,0 mm FAIL,
tốc độ tay/chân 10.570 mm/s WARN, chỉ số tải gối 0,78 FAIL
(gối R @ ToanPhongCuoc). LHS — root motion trôi 52% frame FAIL, lệch nhịp
29 bước/phút WARN (Run_FBX 121 vs chuẩn 150–190), trọng tâm Idle_FBX lệch
105 mm FAIL, chênh tải 68 điểm % FAIL (DocCo), chân chịu tải tối đa 84% WARN,
loop Run_FBX lệch 617 mm FAIL, Idle_FBX bob 3,3 mm FAIL, double-support 0%
FAIL (Idle_FBX không có frame nào cả 2 chân cùng chạm đất — chân lơ lửng).

Lưu ý hiệu chuẩn: `N.cadence` chỉ chấm clip di chuyển ≥ 1,5 s (clip Walk
1 s của LHS chỉ bắt được 1 bước nên nhịp đo 60 là artefact, không chấm);
`TH_B.speed` WARN/FAIL 8.000/15.000 mm/s — chân đá xoáy 10.570 mm/s là mức
người thật plaus được nên không đặt ngưỡng 6.000/10.000 như bản nháp đầu.


## Phụ lục H — Nhóm mở rộng ext/ext2/ext3 + optimize/FBX + đối chiếu 3 bộ kiểm thử ngoài

### H.1 — Tổng số luật cuối cùng (đếm bằng AST, không đếm bằng mắt)

| File | Luật |
|------|-----:|
| `scripts/rigclaude_test.py` — `DIAG_RULES` (GEN_*) | 347 |
| `scripts/rigclaude_test.py` — `BOSS_RULES` | 15 |
| `scripts/rigclaude_test_ext.py` — `DIAG_RULES_EXT` | 31 |
| `scripts/rigclaude_test_ext2.py` — `DIAG_RULES_EXT2` | 45 |
| `scripts/rigclaude_test_ext3.py` — file thật Claude Pro, 18 luật (`R.add` + `R.grade`) | 18 |
| `scripts/rigclaude_test_ext4.py` — `DIAG_RULES_EXT4` (đợt 1a: animationsight 14 + VRM 56 + assimp 12 + trimesh 14) | 96 |
| `scripts/rigclaude_test_ext5.py` — `DIAG_RULES_EXT5` (đợt 1b: cgltf 7 + 3d-animator 35 + glTF-Transform 2 + meshoptimizer 1 + VRM-H/UVRM 26) | 71 |
| `scripts/rigclaude_test_ext6.py` — `DIAG_RULES_EXT6` (đợt 2: BAS 35, EL4CTEO/blender-skills MIT — xem H.12) | 35 |
| `scripts/rigclaude_test_ext7.py` — `DIAG_RULES_EXT7` (đợt 3: PHYS-01..60, vật lý chuyển động, nhóm mới PH — xem H.14) | 60 |
| **Tổng** | **718** |

Số học: 347 + 15 + 31 + 45 + 18 + 96 + 71 + 35 + 60 = **718 luật**, 43 nhóm (đợt 3 thêm nhóm mới `PH`, trọng số 0,01; 0 lệnh mới — vẫn 58 lệnh `rigclaude.py --help`), 58 lệnh (lệnh mới đợt 2 là `rootextract`, xem Phụ lục D + H.12.4).

**Ghi chú về con số nhóm theo JSON (kiểm chứng vòng gộp, 2026-12-03; cập nhật đợt 3):** 43 là số nhóm trong `ALL_GROUPS` của `rigclaude_test.py` (danh sách đầy đủ các nhóm điểm bộ test có thể chấm). JSON kết quả của từng file mẫu trong vòng này báo **40 nhóm có điểm** (hợp cả 5 file vẫn 40) — 3 nhóm còn lại không chấm trên file thường: `F` chỉ khi nội dung FBX áp dụng, `VR` chỉ khi file có extension VRM (mọi mục `GEN_VR_*` trên 5 file mẫu đều INFO), `KF` chỉ khi có morph/face để đo (mọi mục `GEN_KF_*` trên 5 file mẫu đều INFO, không vào `group_scores`). Nhóm `PH` (đợt 3) chấm được trên cả 5 file mẫu (PH 44–58). 51 prefix id khác nhau trong `count_ast.out` là **tiền tố id luật** (`GEN_xx`/`X.*` — vd `BAS`, `CG`, `GT`, `MO`, `PT`, `TM`, `3A`, `AI`, `AS` gộp chung vào các nhóm điểm đã có như G/U1/C/KF), **không phải nhóm điểm** — không dùng 51 làm số nhóm.

**Ghi chú về con số 304 (user giữ lại, tin 06:02 + nhắc lại 06:18/06:20):** 304 là số user đưa lúc 06:02 khi nói ext3 có "304 luật mới" — đếm thật trên file ext3 thật (216 dòng, md5 `6cb11b6e2d78503e6298d7735a61a0ab`) chỉ có **18 luật**, số 304 **chưa xác minh được từ file** và **KHÔNG dùng làm số luật của riêng ext3**. 304 được giữ làm **mục tiêu tổng số luật thật của cả bộ 5 file** — và đã đạt/vượt: tổng thật **456 luật, vượt mục tiêu 304 là 152 luật**. Không ghi 304 là số luật thật ở bất kỳ chỗ nào khác ngoài mục này.

### H.2 — ext/ext2/ext3 (vòng 6)

- **ext (`rigclaude_test_ext.py`, 31 luật, 7 nhóm S1/G1/U1/R1/A1/C1/P1):** cấu trúc file mở rộng (chunk JSON/BIN, node rỗng thừa theo định nghĩa an toàn — không mesh/skin/camera/con, không phải joint, không được animation trỏ tới, không nằm trong scene.nodes, không phải skin.skeleton; xương cuối là joint được giữ lại, STEP), hình học mở rộng (tam giác tí hon/khổng lồ, cạnh dài, số mesh), UV mở rộng (phủ UV, UV mirror, seam UV, material thiếu texture, ảnh NPOT), rig mở rộng (weight chéo, bind vs rest, influence trung bình, xương độ dài 0), animation mở rộng (mật độ key, phủ track, trộn nội suy, key trùng), tương thích (glTF version, extension lạ, morph, xương/skin, số material), hiệu năng (draw call, byte animation/texture, đỉnh/draw call).
- **ext2 (`rigclaude_test_ext2.py`, 45 luật, 7 nhóm S2/G2/U2/R2/A2/P2/C2):** định dạng file (chunk GLB/header, URI ngoài, object không dùng, index 32-bit thừa, số node, 16 mã container GLB Khronos), hình học (mảnh rác, z-fighting, đỉnh gai nhọn), texture (viền đảo UV, normal map cần TANGENT, độ sáng nền, kích thước texture), rig (gối/khuỷu gập sẵn, weight đối xứng, tổng weight, xương twist, khớp xẹp, tư thế cực đoan ngoài ROM, Idle trôi gốc), animation (khớp bị xẹp, clip mở/kết đột ngột, Idle đứng im, clip trùng nhau), hiệu năng (gzip thật, bộ nhớ GPU, bộ nhớ animation), nền tảng (VRChat/Roblox 20.000 tris + 4 xương/đỉnh — **INFO + ghi rõ "chưa xác minh"**, Unity Humanoid, prop-clearance C2.prop_ground/C2.prop_body).
- **ext3 (`rigclaude_test_ext3.py`, file thật của Claude Pro — DÙNG NGUYÊN, không viết lại, 18 luật):** `S.name_ascii`, `S.name_chars`, `S.anim_nonjoint`, `S.anim_neg_time`, `S.anim_span`, `C.name_len`, `R.ibm_shear`, `R.weight_tiny8`, `R.roll_chain`, `A.toe_drag`, `A.limp`, `A.head_wobble`, `A.stiff_spine`, `A.loop_acc`, `A.capsule`, `A.prop_spin`, `P.joints_per_prim`, `C.rest_pose_type`. 4 hàm `check_struct3` (S3), `check_rig3` (R3), `check_anim3` (A3), `check_perf3` (P3+C3). `rigclaude_test.py` import + gọi 4 hàm trong `run()` (thiếu file thì ghi INFO, không hỏng lần chạy). 7 luật A3 chạy theo từng clip nên số mục kiểm nhân lên theo số clip — báo cáo số mục thực tế, không gộp thành "luật".

### H.3 — Optimize/fix theo công thức GLB Claude Pro + chuẩn FBX của mình

- **Optimize:** KHR_mesh_quantization BẬT mặc định (`--no-quantize` để tắt khi engine báo lỗi), mục tiêu nén đỉnh 56 → 24 byte/đỉnh (đo thật: fix4 52,0 → 21,0 B/đỉnh, 1,61 → 0,83 MB −48%; LHS 52,2 → 21,2 B/đỉnh, 1,30 → 0,94 MB), `--tex N` downscale texture về cạnh N, `--drop-clip <tên>` bỏ clip theo tên, `--symmetrize` **mặc định TẮT** (làm đối xứng weight khiến mesh biến dạng nặng hơn). KHÔNG dùng meshopt.
- **Fix:** chỉ làm lại skin weights — KHÔNG động mesh/UV/texture/animation. Cờ `--weights-only`, `--symmetrize` (mặc định TẮT), `--lock` cho vùng không xương (đuôi/áo choàng — cần tra tọa độ trong Blender, không tự đoán tọa độ).
- **Hồi quy đã bắt:** `fix_animation` sửa keyframe mà không nối lại vòng lặp → loop pop hỏng cả 3 clip loop của fix4 (Idle 0° → 10,71°, Run 0° → 64,67°, Walk 0° → 29,84°). Mitigation đã kiểm chứng: `loopfix --apply` sau `fix` → lệch đầu-cuối về 0 mm, loopseam 1,0×/0,5×/0,2× PASS. Pipeline khuyến nghị: `fix` → `loopfix` → `optimize` (hoặc `--no-anim-fix`).
- **FBX:** Claude Pro **CHƯA TỪNG xuất FBX thành công** (máy họ không có Blender — nhắc 3 lần), không có file .fbx nào, không nêu phiên bản/trục/đơn vị/bake — **KHÔNG có chuẩn FBX để copy**. Chuẩn FBX là của mình, xem `docs/FBX-EXPORT.md` (Blender 5.1.2 thật trên VM, FBX 7400, validate-fbx HỢP LỆ: 33 xương, 4 clip, 33 cluster skin).

### H.4 — Điểm full suite cuối (full3, 39 nhóm, 456 luật, `--json --html --images 0`, 3m16s)

| File | Điểm cũ (legacy) | Điểm mới 39 nhóm | FAIL / WARN | Mục |
|------|-----------------:|-----------------:|------------:|----:|
| Hòa Thượng 2 fix4 (33 xương, 4 clip) | 79 | **68** | 15 / 24 | 483 |
| Lệnh Hồ Sung 4 clip (41 xương, 4 clip) | 74 | **73** | 19 / 32 | 482 |
| boss1 v4_fixed (22 xương) | 91 | **78** | 7 / 31 | 665 |

Lưu ý: điểm legacy TĂNG so với full2 (fix4 71→79, LHS 66→74) vì 57 luật mới thêm vào nhóm legacy S/G/R đa số PASS, làm loãng công thức legacy — KHÔNG phải file tốt lên. Điểm score_new (68/73/78) mới là điểm so sánh được trên 39 nhóm.

### H.5 — Đối chiếu axis-foundry v0.3.0 (MIT, github.com/lastmanupinc-hub/AXIS-Foundry)

Bộ này có **38 luật** (37 hàm `rule_*` trong `engine/axis_foundry/validation/validator.py` + 1 grade weight_quality từ `weight_quality.py`; `ALL_RULES` chỉ liệt kê 15 luật chạy theo thứ tự, còn lại là luật deform/export/platform/provenance). Logic đo được **viết lại trên dữ liệu GLB của mình bằng numpy, KHÔNG import code của họ**.

| Luật axis-foundry | Trạng thái trong bộ mình | Ghi chú |
|---|---|---|
| `deform_no_single_bone_dominance` (>90% đỉnh) | Gộp mới → `GEN_R_bone_dominance` | WARN nếu 1 xương >90% đỉnh |
| `deform_bone_coverage` (≥20% xương có ảnh hưởng) | Gộp mới → `GEN_R_bone_coverage` | WARN nếu <20%; liệt kê xương chết |
| `deform_symmetric_influence` (>5:1 theo số đỉnh) | Gộp mới → `GEN_R_sym_influence` | 6 cặp tay/chân; khác với đối xứng weight |
| `export_vertex_count_reasonable` (0→FAIL, >500k→WARN) | Gộp mới → `GEN_P_vertex_count` | mobile/VR <100k, desktop ~300k |
| `export_mesh_quality_grade` (A–F) | Gộp mới → `GEN_G_mesh_quality` | manifold 15% + kín nước 10% + normal 25% + aspect 25% + cô lập 25%; D=WARN, F=FAIL |
| `weight_quality_grade` (A–F, 5 điểm con) | Gộp mới → `GEN_R_weight_quality` | chuẩn hóa/influence/phủ/entropy/đối xứng, mỗi 20% |
| `platform_supported` + `retarget_mapping_valid` (Unity/Unreal/Godot ≥17, Roblox ≥6 + humanoid bắt buộc) | Gộp mới → `GEN_C2_platform_bones` (nhóm C2, không phải C — C local là chuyển clip, C2 mới là nhóm nền tảng) | FAIL nếu thiếu xương; GLB không có object retarget riêng — dùng phép map tên xương sang tên chuẩn AXIS làm mapping |
| `rig_single_root`, `rig_root_bone_exists`, `rig_bone_count_matches`, `rig_bone_parents_valid`, `rig_no_duplicate_bones` | Gộp mới → `GEN_S_rig_structure` | FAIL nếu không đúng 1 root / root không tồn tại / trùng tên / trùng chỉ số khớp / vòng lặp parent |
| `humanoid_required_bones_present`, `humanoid_bone_hierarchy` | Gộp mới → `GEN_R_humanoid_chain` | 20 xương bắt buộc AXIS + chuỗi Hips→Spine→Chest→Neck→Head… |
| `deform_weights_normalized` | Đã có (`R.weights` + `GEN_R_weights_non_normalized`) | Không gộp trùng |
| `deform_no_unweighted_vertices` | Đã có (`R.unweighted`) | Không gộp trùng |
| `deform_max_influences_respected` | Đã có (`R.influences`, tối đa 4 xương/đỉnh) | Không gộp trùng |
| `export_mesh_manifold` | Đã có (`G.nonmanifold` + thành phần trong `GEN_G_mesh_quality`) | Không gộp trùng |
| `export_mesh_has_normals`, `export_mesh_has_uvs`, `export_materials_present`, `mesh_has_geometry`, `rig_has_bones` | Đã có (nhóm S/G) | Không gộp trùng |
| `materials_count_matches`, `max_vertex_count`, `min_bone_coverage_ratio` | Đã có (dạng khác trong nhóm S/P) | Không gộp trùng |
| `rig_hash_present`, `export_rig_hash_present`, `export_skinning_hash_present`, `export_skinning_present`, `export_stage_check` | Không gộp | Kiểm hash/stage của hệ thống contract riêng — file GLB không có hash đó |
| `contract_has_identity`, `contract_stage_is_set`, `contract_stage_progression` | Không gộp | Kiểm contract pipeline, không phải kiểm file GLB |
| `provenance_*` (7 luật: source hash, pipeline steps, chain intact, tool versions, build timestamp…) | Không gộp | Kiểm hệ thống provenance của riêng axis-foundry, không phải kiểm file GLB |

Kết quả chạy thử 9 luật mới trên 3 file mẫu: fix4 — dominance Hips 28,8% PASS, coverage 84,8% PASS, sym PASS, verts 14.948 PASS, **mesh_quality 0,584 grade D → WARN**, weight_quality 0,944 grade A PASS, platform 20/20 PASS, rig_structure PASS, chain 20/20 PASS. LHS — dominance Head 46,6% PASS, coverage 82,9% PASS, sym PASS, verts 14.310 PASS, **mesh_quality 0,594 grade D → WARN**, weight_quality 0,925 grade A PASS, platform 20/20 PASS, chain 20/20 PASS. boss1 — dominance Chest 39,8% PASS, coverage 95,5% PASS, sym ~1,00 PASS, verts 38.956 PASS, mesh_quality 0,799 grade B PASS, weight_quality 0,976 grade A PASS, **platform FAIL (thiếu Spine2, 19/20)**, **humanoid_chain 19/20 FAIL (thiếu Spine2 — boss1 chỉ có Spine + Chest; Unity thực tế chỉ cần Spine+Chest nên FAIL này là theo chuẩn 20 xương AXIS, đã ghi rõ trong detail)**.

### H.6 — Đối chiếu EL4CTEO/blender-skills (MIT, github.com/EL4CTEO/blender-skills, Blender 5.3)

4 script: `skills/blender-asset-qa/scripts/qa_check.py` (434 dòng), `skills/blender-character-rigging/scripts/rig_check.py` (186 dòng), `skills/blender-character-rigging/scripts/stress_poses.py` (131 dòng), `skills/blender-animation/scripts/loop_check.py` (126 dòng). Script của họ chạy TRONG Blender (bpy) — bộ mình đo trên file GLB bằng numpy, nên **viết lại logic đo trên dữ liệu GLB, không import code họ**.

| Mục blender-skills | Trạng thái trong bộ mình | Ghi chú |
|---|---|---|
| Root bone không ở gốc (>1e-3 m) → WARN | Gộp mới → `GEN_R_root_origin` | Đo XZ khi root là Hips (Y là chiều cao hông) + kiểm thêm node armature |
| Transform armature chưa apply (scale/lệch xoay >1e-4) → ERROR | Gộp mới → `GEN_S_armature_transform` | Kiểm ở cấp object/armature, khác luật "xương có scale" |
| Xương deform còn constraint đang bật → WARN | Gộp mới → `GEN_R_deform_constraint` | GLB không lưu constraint — chỉ đo gián tiếp qua tên xương control/IK còn sót; ghi rõ giới hạn |
| Weight trên xương root → ERROR (Roblox) | Gộp mới → `GEN_R_weight_root` | Chỉ tính root không phải Hips |
| Weight trên xương non-deform | Gộp mới → `GEN_R_weight_nondeform` | Non-deform ≈ root + xương `*_End` |
| Vertex group mồ côi (orphan) | Gộp mới → `GEN_R_orphan_groups` | Nhóm không có xương tương ứng |
| Roll mirror lệch (trục Z, >0.05) → WARN | Gộp mới → `GEN_R_roll_mirror` | Dùng cột Z của bind matrix |
| Xương L/R không có bạn mirror → WARN | Gộp mới → `GEN_R_mirror_mate` | Tên mirror qua .L/.R, _L/_R, Left/Right |
| Bất đối xứng weight từng đỉnh mirror (KD-tree, mẫu 1/2000, sai số vị trí 1e-3, chênh >0,1) | Gộp mới → `GEN_R_mirror_weight` | Mạnh hơn luật đối xứng đếm influence |
| >300 xương deform → WARN | Gộp mới → `GEN_R_deform_count` | Deform ≈ xương có ảnh hưởng (GLB không lưu cờ use_deform) |
| Stress pose QA_Stress (6 pose cực đoan) | Gộp mới → lệnh `stress` trong `rigclaude.py` | FK từ rest pose + skinning LBS; ngưỡng stress là của mình (script gốc không có ngưỡng số) |
| Loop pop từng xương (>0,5° hoặc >0,001 m) + phân loại kink/dip + root-motion | Gộp mới → `GEN_A_loop_pop`, `GEN_A_loop_kink`, `GEN_A_loop_dip` | Vận tốc góc có dấu qua 4 bước quanh điểm nối; bỏ qua di chuyển X/Y của root |
| Profile game/render/print/roblox (mức ERROR/WARN khác nhau theo mục đích) | Gộp mới → cờ `--profile` trong `rigclaude_test.py` | Mặc định None = giữ mức cũ; ngons: GLB luôn triangulated nên KHÔNG áp dụng được |
| Mặt suy biến <1e-10; cạnh dài 0 <1e-7; đỉnh trùng trong 1e-5 (KD-tree) | Đã có (chuẩn hóa ngưỡng theo qa_check.py) | Áp cho `G.degenerate`, `G.duplicate`, `G.loose` |
| Roblox 20.000 tam giác | Đã có (`C2.roblox_tris`) | Đối chiếu khớp |
| `qa_check.py` flag `zf` (z-fighting), `fl`/`inv`/`inc` (normal), `nm` (non-manifold), `bd` (boundary), `dg` (degenerate), `dup` (duplicate), `ng` (ngons), `sc` (scale), `uv` (UV overlap >5%), `wt` (weight), `mt` (material) | Đã có phần lớn (nhóm G/U/R) | Ngons không áp dụng trên GLB triangulated; UV overlap đã có ở U1 |

Kết quả chạy thử trên 3 file mẫu: fix4 — armature PASS, **root_origin WARN 59,4 mm**, orphan WARN 2 xương trống, roll PASS, mirror_mate PASS, mirror_weight PASS 0/4 (chỉ 4/1150 đỉnh mẫu có bạn mirror — độ phủ thấp), deform_count PASS 28 xương; loop Idle sạch, **Run kink 6 xương**, **Walk kink 10 xương**, pop 0. LHS — armature PASS, **root_origin WARN 112,0 mm**, **orphan WARN 4 xương trống**, **roll_mirror WARN 4 cặp** (đùi phải roll lệch ~32° so với trái — lỗi thật), mirror_mate PASS, **mirror_weight WARN 2/10**; loop **Idle_FBX pop 41 xương (worst 3,66°)**, **Run_FBX pop 41 xương (worst 95,55°, 727,6 mm), kink 41 (146,96°)** — clip KHÔNG khép vòng (Hips lệch 32,42° ở điểm nối). boss1 — mọi luật R mới PASS trừ **mirror_weight WARN 15/113**; loops sạch hết. Stress pose (sau sửa 2 bug: role forearm→lowerarm, max stretch dùng p99.9): fix4 f1 PASS, f10–f50 FAIL (p99.9 giãn 242–1576% — artefact LBS candy-wrap ở pose cực đoan, không phải lỗi đo); LHS f1 PASS, f10–f50 FAIL (104–632%); boss1 f1 PASS, f10–f50 FAIL (398–793%).

### H.7 — Đối chiếu Khronos glTF-Validator (Apache-2.0, github.com/KhronosGroup/glTF-Validator, Dart)

**Ground truth đếm từ `lib/src/errors.dart` (KHÔNG dùng số trong tin/catalog): tổng 170 mã** (DataError 33, IoError 1, SchemaError 16, SemanticError 53, LinkError 51, GlbError 16) — tin nói 171/SemanticError 54 là SAI (53 thật). **Catalog file `~/workspace/gltf-validator-study/ISSUE-CATALOG.md` chỉ liệt kê 142/170 — thiếu 28 mã** (gồm `ACCESSOR_ANIMATION_SAMPLER_OUTPUT_NON_NORMALIZED_QUATERNION`, `ANIMATION_SAMPLER_INPUT_ACCESSOR_WITHOUT_BOUNDS`, `ANIMATION_SAMPLER_INPUT_ACCESSOR_INVALID_FORMAT`, `ANIMATION_SAMPLER_OUTPUT_ACCESSOR_INVALID_COUNT`, `MESH_PRIMITIVE_TANGENT_WITHOUT_NORMAL`, `MESH_PRIMITIVE_JOINTS_WEIGHTS_MISMATCH`, `MESH_PRIMITIVE_POSITION_ACCESSOR_WITHOUT_BOUNDS`, `NODE_LOOP`, `DUPLICATE_ELEMENTS`, `EMPTY_ENTITY`, `IO_ERROR`, …). Bảng dưới dùng 170 mã thật từ errors.dart.

**3 đính chính quan trọng (đọc từ source Dart, khác suy đoán ban đầu):**
1. `ACCESSOR_MIN/MAX_MISMATCH` chỉ được KHAI BÁO trong errors.dart, **bản này KHÔNG có checker nào phát ra** — JSON ghi số thập phân làm tròn (vd 0.04166667 = 1/24) trong khi dữ liệu là float32 nên lệch ~1e-9..6e-8 là làm tròn bình thường. Luật mình dùng dung sai 1e-6 tương đối, chỉ FAIL khi lệch thật.
2. `ACCESSOR_INVALID_IBM` thật là kiểm **hàng cuối ma trận IBM = (0,0,0,1)** — KHÔNG phải "không khả nghịch / det≈0" như tin dặn.
3. Ngưỡng tổng weight `0.0039216` (1/255) chỉ là hằng **KHÔNG DÙNG trong bản này** (chỉ khai báo ở errors.dart:44, không chỗ nào gọi) — ngưỡng thật là float32 **2e-7/xương** (cộng từng bước doubleToSingle). `docs/validation.schema.json` là schema của **BÁO CÁO validator** (info/issues/mimeType/uri/validatedAt/validatorVersion), **KHÔNG phải schema glTF** — mục kiểm schema làm bằng tay 5 mã hay gặp. `IMAGE_NPOT_DIMENSIONS` được khai báo nhưng bản này KHÔNG phát ra ở đâu — luật mình làm theo ý nghĩa tên mã (WARN, vì NPOT mất mipmapping trên WebGL1/GPU cũ, user chạy trên điện thoại).

**Validator chính thức đã chạy** (`@gltf-transform/cli validate` 4.5.1): cả 3 file **0 error**. boss1: 1 warning `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE`. fix4: warnings `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` + `NODE_SKINNED_MESH_NON_ROOT`; info `NODE_EMPTY`. LHS: warnings `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` + `NODE_SKINNED_MESH_NON_ROOT`; info `UNUSED_OBJECT` ×3 + `NODE_EMPTY`. Luật min/max của mình PASS cả 3 file như validator (lệch làm tròn float32 lớn nhất 6,4e-08 < dung sai 1e-6).

**Thống kê bảng đối chiếu: 170 mã — gộp mới 57 (trong đó 3 đo lại đúng chuẩn từ luật cũ: `ACCESSOR_WEIGHTS_NON_NORMALIZED`, `ACCESSOR_JOINTS_INDEX_OOB`, `NODE_SKINNED_MESH_NON_ROOT`), đã có 4 (chỉ đối chiếu), gộp một phần 2, không gộp 107.** Mức độ (Error/Warning/Information/Hint) lấy đúng từ errors.dart; map sang bộ mình: Error→FAIL, Warning→WARN, Information→INFO, Hint→INFO.

| Mã Khronos | Nhóm | Mức | Trạng thái |
|---|---|---|---|
| `ACCESSOR_ANIMATION_INPUT_NEGATIVE` | DataError | Error | Đã có: ext3 `S.anim_neg_time` (thời gian key âm) |
| `ACCESSOR_ANIMATION_INPUT_NON_INCREASING` | DataError | Error | Gộp mới → `GEN_S_anim_input_non_increasing` |
| `ACCESSOR_ANIMATION_SAMPLER_OUTPUT_NON_NORMALIZED_QUATERNION` | DataError | Error | Gộp mới → `GEN_S_quat_non_unit` |
| `ACCESSOR_ELEMENT_OUT_OF_MAX_BOUND` | DataError | Error | Gộp một phần: đếm phần tử ngoài biên trong detail của `GEN_S_accessor_max_mismatch` (không tách luật riêng) |
| `ACCESSOR_ELEMENT_OUT_OF_MIN_BOUND` | DataError | Error | Gộp một phần: đếm phần tử ngoài biên trong detail của `GEN_S_accessor_min_mismatch` (không tách luật riêng) |
| `ACCESSOR_INDEX_OOB` | DataError | Error | Gộp mới → `GEN_S_index_oob` |
| `ACCESSOR_INDEX_PRIMITIVE_RESTART` | DataError | Error | Gộp mới → `GEN_S_index_primitive_restart` |
| `ACCESSOR_INDEX_TRIANGLE_DEGENERATE` | DataError | Information | Gộp mới → `GEN_S_index_triangle_degenerate` |
| `ACCESSOR_INVALID_FLOAT` | DataError | Error | Gộp mới → `GEN_S_invalid_float` |
| `ACCESSOR_INVALID_IBM` | DataError | Error | Gộp mới → `GEN_S_accessor_invalid_ibm` |
| `ACCESSOR_INVALID_SIGN` | DataError | Error | Gộp mới → `GEN_S_invalid_sign` |
| `ACCESSOR_JOINTS_INDEX_DUPLICATE` | DataError | Error | Gộp mới → `GEN_R_joints_index_duplicate` |
| `ACCESSOR_JOINTS_INDEX_OOB` | DataError | Error | Gộp mới → `GEN_R_joints_index_oob` — Đã có (cũ `S.ACCESSOR_JOINTS_INDEX`) — nay có thêm `GEN_R_joints_index_oob` đo theo số khớp skin nhỏ nhất |
| `ACCESSOR_JOINTS_USED_ZERO_WEIGHT` | DataError | Warning | Gộp mới → `GEN_R_joints_used_zero_weight` |
| `ACCESSOR_MAX_MISMATCH` | DataError | Error | Gộp mới → `GEN_S_accessor_max_mismatch` |
| `ACCESSOR_MIN_MISMATCH` | DataError | Error | Gộp mới → `GEN_S_accessor_min_mismatch` |
| `ACCESSOR_NON_CLAMPED` | DataError | Error | Gộp mới → `GEN_S_non_clamped` |
| `ACCESSOR_SPARSE_INDEX_OOB` | DataError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_SPARSE_INDICES_NON_INCREASING` | DataError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_VECTOR3_NON_UNIT` | DataError | Error | Gộp mới → `GEN_S_vec3_non_unit` |
| `ACCESSOR_WEIGHTS_NEGATIVE` | DataError | Error | Gộp mới → `GEN_R_weights_negative` |
| `ACCESSOR_WEIGHTS_NON_NORMALIZED` | DataError | Error | Gộp mới → `GEN_R_weights_non_normalized` — Đã có (cũ `S.ACCESSOR_WEIGHTS_NON_NORMALIZED`, ngưỡng khác) — nay có thêm `GEN_R_weights_non_normalized` đo đúng ngưỡng Khronos (2e-7/xương) |
| `BUFFER_BYTE_LENGTH_MISMATCH` | DataError | Error | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `BUFFER_GLB_CHUNK_TOO_BIG` | DataError | Warning | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `DATA_URI_GLB` | DataError | Warning | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `IMAGE_DATA_INVALID` | DataError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `IMAGE_FEATURES_UNSUPPORTED` | DataError | Warning | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `IMAGE_MIME_TYPE_INVALID` | DataError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `IMAGE_NON_ENABLED_MIME_TYPE` | DataError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `IMAGE_NPOT_DIMENSIONS` | DataError | Information | Gộp mới → `GEN_U1_image_npot` |
| `IMAGE_UNEXPECTED_EOS` | DataError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `IMAGE_UNRECOGNIZED_FORMAT` | DataError | Warning | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `URI_GLB` | DataError | Information | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `GLB_CHUNK_LENGTH_UNALIGNED` | GlbError | Error | Gộp mới → `GEN_S2_glb_chunk_length_unaligned` |
| `GLB_CHUNK_TOO_BIG` | GlbError | Error | Gộp mới → `GEN_S2_glb_chunk_too_big` |
| `GLB_DUPLICATE_CHUNK` | GlbError | Error | Gộp mới → `GEN_S2_glb_duplicate_chunk` |
| `GLB_EMPTY_BIN_CHUNK` | GlbError | Information | Gộp mới → `GEN_S2_glb_empty_bin_chunk` |
| `GLB_EMPTY_CHUNK` | GlbError | Error | Gộp mới → `GEN_S2_glb_empty_chunk` |
| `GLB_EXTRA_DATA` | GlbError | Warning | Gộp mới → `GEN_S2_glb_extra_data` |
| `GLB_INVALID_MAGIC` | GlbError | Error | Gộp mới → `GEN_S2_glb_invalid_magic` |
| `GLB_INVALID_VERSION` | GlbError | Error | Gộp mới → `GEN_S2_glb_invalid_version` |
| `GLB_LENGTH_MISMATCH` | GlbError | Error | Gộp mới → `GEN_S2_glb_length_mismatch` |
| `GLB_LENGTH_TOO_SMALL` | GlbError | Error | Gộp mới → `GEN_S2_glb_length_too_small` |
| `GLB_UNEXPECTED_BIN_CHUNK` | GlbError | Error | Gộp mới → `GEN_S2_glb_unexpected_bin_chunk` |
| `GLB_UNEXPECTED_END_OF_CHUNK_DATA` | GlbError | Error | Gộp mới → `GEN_S2_glb_unexpected_end_of_chunk_data` |
| `GLB_UNEXPECTED_END_OF_CHUNK_HEADER` | GlbError | Error | Gộp mới → `GEN_S2_glb_unexpected_end_of_chunk_header` |
| `GLB_UNEXPECTED_END_OF_HEADER` | GlbError | Error | Gộp mới → `GEN_S2_glb_unexpected_end_of_header` |
| `GLB_UNEXPECTED_FIRST_CHUNK` | GlbError | Error | Gộp mới → `GEN_S2_glb_unexpected_first_chunk` |
| `GLB_UNKNOWN_CHUNK_TYPE` | GlbError | Warning | Gộp mới → `GEN_S2_glb_unknown_chunk_type` |
| `IO_ERROR` | IoError | Error | Không gộp: lỗi đọc file/JSON hỏng — loader từ chối trước khi chạy test, không phải luật chẩn đoán. |
| `ACCESSOR_SMALL_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_TOO_LONG` | LinkError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_TOTAL_OFFSET_ALIGNMENT` | LinkError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_USAGE_OVERRIDE` | LinkError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ANIMATION_CHANNEL_TARGET_NODE_MATRIX` | LinkError | Error | Không gộp: kiểm target/sampler animation — target node skin/matrix hiếm gặp ở file rig. |
| `ANIMATION_CHANNEL_TARGET_NODE_WEIGHTS_NO_MORPHS` | LinkError | Error | Không gộp: kiểm target/sampler animation — target node skin/matrix hiếm gặp ở file rig. |
| `ANIMATION_DUPLICATE_TARGETS` | LinkError | Error | Đã có: `S.ANIMATION_DUPLICATE_TARGETS` (v2 có 924 mục) |
| `ANIMATION_SAMPLER_ACCESSOR_WITH_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `ANIMATION_SAMPLER_INPUT_ACCESSOR_INVALID_FORMAT` | LinkError | Error | Gộp mới → `GEN_S_anim_input_invalid_format` |
| `ANIMATION_SAMPLER_INPUT_ACCESSOR_TOO_FEW_ELEMENTS` | LinkError | Error | Không gộp: kiểm target/sampler animation — target node skin/matrix hiếm gặp ở file rig. |
| `ANIMATION_SAMPLER_INPUT_ACCESSOR_WITHOUT_BOUNDS` | LinkError | Error | Gộp mới → `GEN_S_anim_input_without_bounds` |
| `ANIMATION_SAMPLER_OUTPUT_ACCESSOR_INVALID_COUNT` | LinkError | Error | Gộp mới → `GEN_S_anim_output_invalid_count` |
| `ANIMATION_SAMPLER_OUTPUT_ACCESSOR_INVALID_FORMAT` | LinkError | Error | Gộp mới → `GEN_S_anim_output_invalid_format` |
| `BUFFER_MISSING_GLB_DATA` | LinkError | Error | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `BUFFER_VIEW_TARGET_MISSING` | LinkError | Hint | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `BUFFER_VIEW_TARGET_OVERRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `BUFFER_VIEW_TOO_LONG` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `IMAGE_BUFFER_VIEW_WITH_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `INCOMPLETE_EXTENSION_SUPPORT` | LinkError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `INVALID_IBM_ACCESSOR_COUNT` | LinkError | Error | Gộp mới → `GEN_S_skin_ibm_count` |
| `KHR_MATERIALS_VARIANTS_NON_UNIQUE_VARIANT` | LinkError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `MESH_PRIMITIVE_ACCESSOR_UNALIGNED` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_ACCESSOR_WITHOUT_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_ATTRIBUTES_ACCESSOR_INVALID_FORMAT` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_ATTRIBUTES_ACCESSOR_UNSIGNED_INT` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` | LinkError | Warning | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_INCOMPATIBLE_MODE` | LinkError | Warning | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_INDICES_ACCESSOR_INVALID_FORMAT` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_INDICES_ACCESSOR_WITH_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `MESH_PRIMITIVE_MORPH_TARGET_INVALID_ATTRIBUTE_COUNT` | LinkError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_MORPH_TARGET_NO_BASE_ACCESSOR` | LinkError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_NO_TANGENT_SPACE` | LinkError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_POSITION_ACCESSOR_WITHOUT_BOUNDS` | LinkError | Error | Gộp mới → `GEN_S_mesh_position_without_bounds` |
| `MESH_PRIMITIVE_TOO_FEW_TEXCOORDS` | LinkError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_UNEQUAL_ACCESSOR_COUNT` | LinkError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `NODE_LOOP` | LinkError | Error | Gộp mới → `GEN_S_node_loop` |
| `NODE_PARENT_OVERRIDE` | LinkError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_SKINNED_MESH_WITHOUT_SKIN` | LinkError | Warning | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_SKIN_WITH_NON_SKINNED_MESH` | LinkError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_WEIGHTS_INVALID` | LinkError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `SCENE_NON_ROOT_NODE` | LinkError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `SKIN_IBM_ACCESSOR_WITH_BYTESTRIDE` | LinkError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `SKIN_IBM_INVALID_FORMAT` | LinkError | Error | Gộp mới → `GEN_S_skin_ibm_format` |
| `TEXTURE_INVALID_IMAGE_MIME_TYPE` | LinkError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `UNDECLARED_EXTENSION` | LinkError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `UNEXPECTED_EXTENSION_OBJECT` | LinkError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `UNRESOLVED_REFERENCE` | LinkError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `UNSUPPORTED_EXTENSION` | LinkError | Information | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `UNUSED_MESH_TANGENT` | LinkError | Information | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `UNUSED_MESH_WEIGHTS` | LinkError | Information | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `UNUSED_OBJECT` | LinkError | Information | Đã có: `S.unused` (accessor không dùng) |
| `ARRAY_LENGTH_NOT_IN_LIST` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `ARRAY_TYPE_MISMATCH` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `DUPLICATE_ELEMENTS` | SchemaError | Error | Gộp mới → `GEN_S_schema_duplicate_elements` |
| `EMPTY_ENTITY` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `INVALID_INDEX` | SchemaError | Error | Gộp mới → `GEN_S_schema_invalid_index` |
| `INVALID_JSON` | SchemaError | Error | Không gộp: lỗi đọc file/JSON hỏng — loader từ chối trước khi chạy test, không phải luật chẩn đoán. |
| `INVALID_URI` | SchemaError | Error | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `ONE_OF_MISMATCH` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `PATTERN_MISMATCH` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `TYPE_MISMATCH` | SchemaError | Error | Gộp mới → `GEN_S_schema_type_mismatch` |
| `UNDEFINED_PROPERTY` | SchemaError | Error | Gộp mới → `GEN_S_schema_undefined_property` |
| `UNEXPECTED_PROPERTY` | SchemaError | Warning | Gộp mới → `GEN_S_schema_unexpected_property` |
| `UNSATISFIED_DEPENDENCY` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `VALUE_MULTIPLE_OF` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `VALUE_NOT_IN_LIST` | SchemaError | Warning | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `VALUE_NOT_IN_RANGE` | SchemaError | Error | Không gộp: kiểm schema chi tiết — chỉ gộp 5 mã hay gặp (TYPE/UNEXPECTED/INVALID_INDEX/DUPLICATE/UNDEFINED); các mã này cần schema glTF đầy đủ, chưa implement. |
| `ACCESSOR_MATRIX_ALIGNMENT` | SemanticError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_NORMALIZED_INVALID` | SemanticError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_OFFSET_ALIGNMENT` | SemanticError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ACCESSOR_SPARSE_COUNT_OUT_OF_RANGE` | SemanticError | Error | Không gộp: kiểm layout/sparse accessor — file mẫu không dùng sparse, file xuất Blender đã đúng alignment. |
| `ANIMATION_CHANNEL_TARGET_NODE_SKIN` | SemanticError | Warning | Không gộp: kiểm target/sampler animation — target node skin/matrix hiếm gặp ở file rig. |
| `ASSET_MIN_VERSION_GREATER_THAN_VERSION` | SemanticError | Error | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `BUFFER_DATA_URI_MIME_TYPE_INVALID` | SemanticError | Error | Không gộp: cần giải mã ảnh đầy đủ — bộ local chỉ đọc header ảnh (`image_px_size`: kích thước/NPOT). |
| `BUFFER_VIEW_INVALID_BYTE_STRIDE` | SemanticError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `BUFFER_VIEW_TOO_BIG_BYTE_STRIDE` | SemanticError | Error | Không gộp: kiểm stride/alignment/format accessor — file xuất Blender đã chuẩn. |
| `CAMERA_XMAG_YMAG_NEGATIVE` | SemanticError | Warning | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `CAMERA_XMAG_YMAG_ZERO` | SemanticError | Error | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `CAMERA_YFOV_GEQUAL_PI` | SemanticError | Warning | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `CAMERA_ZFAR_LEQUAL_ZNEAR` | SemanticError | Error | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `EXTRA_PROPERTY` | SemanticError | Information | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `INVALID_EXTENSION_NAME_FORMAT` | SemanticError | Warning | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `INVALID_GL_VALUE` | SemanticError | Error | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `KHR_ANIMATION_POINTER_ANIMATION_CHANNEL_TARGET_NODE` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_ANIMATION_POINTER_ANIMATION_CHANNEL_TARGET_PATH` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_LIGHTS_PUNCTUAL_LIGHT_SPOT_ANGLES` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_ANISOTROPY_ANISOTROPY_TEXTURE_TEXCOORD` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_CLEARCOAT_CLEARCOAT_NORMAL_TEXTURE_TEXCOORD` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_DISPERSION_NO_VOLUME` | SemanticError | Warning | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_EMISSIVE_STRENGTH_ZERO_FACTOR` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_IRIDESCENCE_THICKNESS_RANGE_WITHOUT_TEXTURE` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_IRIDESCENCE_THICKNESS_TEXTURE_UNUSED` | SemanticError | Error | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_VOLUME_DOUBLE_SIDED` | SemanticError | Warning | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `KHR_MATERIALS_VOLUME_NO_TRANSMISSION` | SemanticError | Warning | Không gộp: chỉ áp dụng khi file dùng extension KHR tương ứng — file mẫu không dùng. |
| `MATERIAL_ALPHA_CUTOFF_INVALID_MODE` | SemanticError | Warning | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `MESH_INVALID_WEIGHTS_COUNT` | SemanticError | Error | Gộp mới → `GEN_G_mesh_invalid_weights_count` |
| `MESH_PRIMITIVES_UNEQUAL_TARGETS_COUNT` | SemanticError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_INDEXED_SEMANTIC_CONTINUITY` | SemanticError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_INVALID_ATTRIBUTE` | SemanticError | Error | Không gộp: kiểm primitive/morph — file mẫu không dùng morph; tangent tự sinh chỉ là cảnh báo, không phải lỗi file. |
| `MESH_PRIMITIVE_JOINTS_WEIGHTS_MISMATCH` | SemanticError | Error | Gộp mới → `GEN_R_mesh_joints_weights_mismatch` |
| `MESH_PRIMITIVE_NO_POSITION` | SemanticError | Warning | Gộp mới → `GEN_G_mesh_no_position` |
| `MESH_PRIMITIVE_TANGENT_WITHOUT_NORMAL` | SemanticError | Error | Gộp mới → `GEN_G_mesh_tangent_without_normal` |
| `MULTIPLE_EXTENSIONS` | SemanticError | Warning | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `NODE_EMPTY` | SemanticError | Information | Đã có: `GEN_S1_node_empty` (ext1 — node rỗng THỪA theo định nghĩa an toàn; xương cuối là joint và node gốc scene không tính là rỗng; fix4 = 0 node) |
| `NODE_MATRIX_DEFAULT` | SemanticError | Information | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_MATRIX_NON_TRS` | SemanticError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_MATRIX_TRS` | SemanticError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NODE_SKINNED_MESH_LOCAL_TRANSFORMS` | SemanticError | Warning | Gộp mới → `GEN_R_skinned_mesh_local_transforms` |
| `NODE_SKINNED_MESH_NON_ROOT` | SemanticError | Information | Gộp mới → `GEN_R_skinned_mesh_non_root` — Đã có (cũ `S.NODE_SKINNED_MESH_NON_ROOT`, đo lẫn parent-transforms) — nay tách thành 3 luật R mới đúng nghĩa Khronos |
| `NODE_SKINNED_MESH_PARENT_TRANSFORMS` | SemanticError | Warning | Gộp mới → `GEN_R_skinned_mesh_parent_transforms` |
| `NODE_SKIN_NO_SCENE` | SemanticError | Error | Không gộp: kiểm node/scene — file mẫu không gặp. |
| `NON_OBJECT_EXTRAS` | SemanticError | Information | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `NON_RELATIVE_URI` | SemanticError | Warning | Không gộp: file mẫu là GLB tự chứa, không URI/buffer ngoài; loader đã từ chối file hỏng trước khi test. |
| `NON_REQUIRED_EXTENSION` | SemanticError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |
| `ROTATION_NON_UNIT` | SemanticError | Error | Gộp mới → `GEN_S_node_rotation_non_unit` |
| `SKIN_NO_COMMON_ROOT` | SemanticError | Error | Gộp mới → `GEN_R_skin_no_common_root` |
| `SKIN_SKELETON_INVALID` | SemanticError | Error | Gộp mới → `GEN_R_skin_skeleton_invalid` |
| `UNKNOWN_ASSET_MAJOR_VERSION` | SemanticError | Error | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `UNKNOWN_ASSET_MINOR_VERSION` | SemanticError | Warning | Không gộp: kiểm camera/material/version asset — file rig không có camera; asset version đã là 2.0. |
| `UNUSED_EXTENSION_REQUIRED` | SemanticError | Error | Không gộp: kiểm khai báo extension/tham chiếu — file mẫu không dùng extension lạ. |

### H.8 — Ghi chú đồng bộ số liệu

- Lệnh: `rigclaude.py --help` 57 = `add_parser` 57 = CMDS_GEN 57 = cmdPick 57 option = bảng lệnh 57 dòng (RigPython.html).
- Nhóm: 40 mã (25 gốc S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E/N/O/J/B + 7 ext1 S1/G1/U1/R1/A1/C1/P1 + 7 ext2 S2/G2/U2/R2/A2/P2/C2 + VR). GROUP_WEIGHTS có 39 key — nhóm F KHÔNG có key vì lấy trọng số động F_WEIGHT 0,08 khi `fbx_applies` (đúng thiết kế).
- Luật: 552 = 347 GEN + 15 BOSS + 31 ext + 45 ext2 + 18 ext3 + 96 ext4 (đếm bằng AST qua `gen_diag_all.py`).
- Các ghi chú lịch sử giữ nguyên có chủ đích: rigclaude.html "(vòng 5 đo: 21 nhóm, 247 luật)", RigPython.html dòng 147/306 ("~82 s cho đủ 21 nhóm… 25 nhóm đợt 2 chưa đo lại thời gian").

### H.9 — Vòng sửa crash đa-primitive + 2 FAIL mới sau fix (2026-12-03, chưa đẩy)

**1. Crash `check_geometry` trên mesh đa-primitive — ĐÃ SỬA.**
- Triệu chứng: `IndexError: index -14228 ... size 144` tại `rigclaude_test.py:2753` khi test `boss1_rigged_v4_opt_sharp.glb` (2 primitive) và `sharp2` (3 primitive).
- Nguyên nhân thật (không phải chẩn đoán cũ "trừ offset sai"): đếm số tam giác sai — code kiểm `'indices' in at` với `at = primitive['attributes']` (không bao giờ chứa `'indices'`) nên `ntri` rơi về số đỉnh//3 thay vì số index//3; `tri_off` lệch dần, lát cắt `F` rơi sang primitive trước, trừ offset → chỉ số âm → crash. Lỗi này còn làm bộ test đo thiếu lặng lẽ ~74% số tam giác ở 3 luật UV ngay cả trên file 1 primitive.
- Sửa (3 chỗ, cùng mẫu — kiểm `'indices' in p` với `p = primitive`, đọc `glb.acc(p['indices'])`, giữ nguyên ngưỡng/logic): `check_geometry` (`G.texel_density`, rigclaude_test.py ~2729), `check_uv_ext` (ext.py ~269), `check_uv2_ext` (ext2.py ~468). Rà 140 hàm `def` trong 4 file test — các hàm còn lại đúng hoặc không lập chỉ số theo primitive. Không bắt `IndexError` cho qua, không bỏ qua file đa-primitive.
- Kết quả: sharp/sharp2 chạy hết full suite, **91/78** (legacy/mới), 669/671 items, 7 FAIL / 31 WARN; 3 file baseline không đổi điểm (v4_fixed 91/78, fix4 79/69, LHS 74/73). 3 giá trị UV baseline đổi theo hướng đúng hơn (coverage boss1 32,5%→99,8%) mà status không đổi.

**2. Hai FAIL mới sau `fix` trên fix4 — ĐÃ SỬA (chỉ sửa `rigclaude.py`, ngưỡng không động).**
- Ngưỡng (trong code test, không đổi): `N.foot_speed_max` WARN 2500 / **FAIL 5000 mm/s**; `Q.jitter_fbx` WARN 15 / **FAIL 30 mm**.
- (a) `N.foot_speed_max` 3.458 (WARN) → 5.960 (FAIL) → **3.686 (WARN)**. Thủ phạm đo bằng ablation: bước plant — riêng clip `ToanPhongCuoc_FBX`, chân L, khung 182: trọng số khóa `w` rơi 0,988→0,356 trong 1 khung trong khi điểm khóa cũ cách vị trí thật ~200 mm → bàn chân nhảy 198,7 mm/khung. Sửa: kẹp tốc độ dịch target IK `|Δtarget| ≤ 120 mm/khung` (`_PLANT_VMAX = 0.12` = 3600 mm/s); chuyển động gốc (tối đa ~94 mm/khung) không bị chạm. Đã thử rồi bỏ slew-limit `|dw|` (không giảm thêm đỉnh, còn làm xoắn cổ chân tăng).
- (b) `Q.jitter_fbx` 25,5 (WARN) → 39,8 (FAIL) → **27,2 (WARN)**. Thủ phạm: bước collide (1 lượt 25,5→34,2; 3 lượt →39,8; góc xoay theo độ sâu xuyên p90 từng khung rất nhiễu + bật/tắt theo khung). Sửa trong `_fix_animation_pass`: chỉ giữ đoạn xuyên ≥3 khung, lấp khoảng tắt <3 khung; làm mượt Gaussian thay cho `_envelope` giãn đỉnh; gain collide 1,3→**1,0**; kiểm chứng jitter trong bước verify (hàm `_hand_jitter`): chỉ giữ collide khi pen giảm >0,002 VÀ jitter tay không tăng quá max(2 mm, 15%), nếu không hoàn tác về pose chỉ-IK.
- Điểm sau vòng này: fix4 **81/71** (vòng trước 81/70), 13 FAIL / 22 WARN; nhóm N 33→41, Q 14→18, D 75, J 55 không đổi. Fix lần 2 idempotent (81/71, 13 FAIL). boss1 fixed 89/76 → **88/76** (11 FAIL); LHS 74/73 → **78/76** (19→15 FAIL, Y 0→100, L 63→88).
- Đánh đổi còn lại (ghi rõ, không giấu): fix4 `Y.arm_pen_frames` PASS 8% → **FAIL 21%** (ngưỡng 20%, vượt ~1 khung mẫu @5fps; file gốc đã FAIL 24% nên vẫn tốt hơn gốc); LHS `A.toe_drag` 1 clip WARN 42% → **FAIL 58%**; boss1 nhóm Y 100→80, `A.penetration` 1 clip PASS→WARN 5,5%. `Q.jitter_peak` fix4 vẫn FAIL (319,9 mm) — key lỗi đơn lẻ của mocap gốc, ngoài phạm vi vòng này.

### H.10 — Đợt 1a: gộp 96 luật mới (animationsight + VRM validator + assimp + trimesh, 2026-12-03, chưa đẩy)

File mới `scripts/rigclaude_test_ext4.py` (`DIAG_RULES_EXT4`, 96 luật; `check_ext4()` gọi trong `run()`; thiếu file thì INFO như ext/ext2/ext3). Nhóm mới **VR** (VRM, trọng số 0,01 như các nhóm ext khác) — nhóm `V` đã có (Interpolation/giật) nên không dùng lại được. Các luật còn lại dùng lại chữ nhóm lõi (A/B/G/E/L/N/O/J/R/S/U/W). Logic đo **viết lại bằng Python/numpy trên dữ liệu GLB, KHÔNG import/copy code của họ**. Số tổng sau đợt này: **552 luật, 40 nhóm** (đếm bằng AST).

Attribution + license từng nguồn (ghi trong merge list ở `~/workspace/<tên>-study/MERGE-LIST.md`):

| Nguồn | Luật gộp | License | Ghi chú |
|---|---|---|---|
| animationsight (lõi animation, ưu tiên cao nhất) | 14/14 (`GEN_AS_*`) | MIT | COM bằng khối lượng đoạn Dempster; mẫu @30fps dùng chung `_motion_samples` |
| VRM validator (VRM 1.0) | 56/56 (`GEN_VR_vrm01..56`, nhóm VR) | Apache-2.0 | Chỉ chạy trên file có `VRMC_vrm` trong `extensionsUsed` (theo nội dung, không theo đuôi `.vrm`); file không phải VRM → 56 INFO "không áp dụng" |
| assimp ValidateDataStructure | 12/19 (`GEN_AI_*`) | BSD | 7 luật trùng đã có thì bỏ (xem dưới) |
| trimesh | 14 mục (`GEN_TM_*`) | MIT | Tính trên mesh đã weld (`sm.Pw/Fw`); volume chỉ tin khi component kín nước |

**Luật trùng đã bỏ (ghi rõ trùng với luật nào):** assimp M04, M07 (key time không tăng) = `GEN_S_anim_input_non_increasing` (quét mọi sampler kể cả weights/morph); M08 (xương 0 weight) = `R.unused_joints` (INFO — assimp WARN, giữ INFO cũ); M10 (trùng tên xương trong mesh) = `GEN_S_rig_structure`; M14 (UV NaN/Inf) = `GEN_S_accessor_invalid_float`; M16 (normal độ dài 0) = `GEN_S_accessor_vec3_non_unit` (|n|=0 lệch 1 > 0,00674); M17 phần NaN/Inf = `GEN_S_accessor_invalid_float` (chỉ giữ "mọi tangent giống hệt nhau"); M19 (material có texture mà mesh thiếu UV) = `E.uv_missing`; trimesh M04 (winding đo riêng) = `E.winding` + `G.winding` (cùng đếm cạnh chung cùng chiều); trimesh M06 phần NaN/Inf = `GEN_S_accessor_invalid_float` (chỉ giữ degree 1–2).

#### H.10.1 — animationsight, 14 luật (`GEN_AS_*`)

| Luật | Đo bằng gì | Ngưỡng / verdict |
|---|---|---|
| `ground_pen` | Khớp chìm dưới sàn (sàn = p10 điểm thấp nhất mỗi frame) | FAIL nếu sâu > 5 mm |
| `foot_slide_abs` | Chân planted (cao < ngưỡng tiếp xúc VÀ tốc độ < 120 mm/s) mà trôi ngang | WARN nếu tổng trượt > 50 mm (peak > 50 mm/s) |
| `contact_def` | Đếm event plant/lift từng chân | INFO |
| `motion_pop` | Spike gia tốc 1 frame: robust z > 12 VÀ ≥ 4× vùng lân cận (cửa sổ f−6..f−3, f+4..f+7) | WARN; ≥ 4 khớp cùng dính = pose snap, ít hơn = joint pop |
| `ballistics` | Fit parabola cho COM ở đoạn bay ≥ 5 frame, tỉ lệ r = g_fit/g | WARN nếu r < 0,75 (floaty) hoặc r > 1,3 (heavy) |
| `root_on_rails` | Đoạn bay ≥ 5 frame mà COM không rơi | WARN nếu r ≤ 0 hoặc (|r| < 0,09 VÀ biên độ dọc < 0,5× độ rơi kỳ vọng); kiểm TRƯỚC ballistics để không gán nhầm floaty |
| `loop_seam_rel` | Gap cuối–đầu clip (đã trừ root travel) so với bước frame điển hình (median max step từng frame) | WARN nếu gap > 2× bước điển hình |
| `com_dempster` | COM bằng khối lượng đoạn Dempster (longest-name-match) | INFO |
| `floor_p10` | Sàn suy luận p10 | INFO |
| `balance_support` | Khoảng cách COM tới đế đỡ (1 điểm / đoạn 2 điểm); tách frame airborne | INFO (không đặt ngưỡng — walk sạch đã 173,8 mm) |
| `angular_geodesic` | Tốc độ góc geodesic 2·acos(\|dot(q1,q2)\|) qua `rig.sample` | INFO (không ngưỡng) |
| `com_height_guard` | COM mean / chiều cao nhân vật | WARN ngoài [0,45; 0,65]×H (ngưỡng đề xuất, suy từ COM người thật 900–1100 mm trên người 1,7 m) |
| `oneshot_flag` | GLB có khai báo intent oneshot không | INFO (auto nếu không khai báo) |
| `com_weights_unknown` | Số khớp match bảng Dempster | WARN nếu match < max(3, nJ/4) → COM dùng trọng số đều |

#### H.10.2 — VRM validator, 56 luật (`GEN_VR_vrm01..56`, nhóm VR)

vrm01 thiếu extension `VRMC_vrm`; vrm02 primitive có TANGENT; vrm03 `specVersion` VRMC_vrm = "1.0"; vrm04 meta + humanoid bắt buộc; vrm05 meta.name không rỗng; vrm06 meta.authors ≥ 1 (trùng → WARN); vrm07 meta.licenseUrl = `https://vrm.dev/licenses/1.0/` (thiếu → Error, sai → Warning); vrm08 avatarPermission ∈ {onlyAuthor, onlySeparatelyLicensedPerson, everyone}; vrm09 commercialUsage ∈ {personalNonProfit, personalProfit, corporation}; vrm10 creditNotation ∈ {required, unnecessary}; vrm11 modification ∈ {prohibited, allowModification, allowModificationRedistribution}; vrm12 thumbnail chỉ JPEG/PNG (đọc mime từ byte ảnh thật, bufferView hoặc data URI); vrm13 thumbnail nên 1024×1024 (Warning); vrm14 thumbnailImage trỏ image không tồn tại; **vrm15 thiếu slot bắt buộc VRM 1.0 (15 slot) = Error cho mỗi slot thiếu** (sửa sai: trước đây WARN); vrm16 tên slot lạ (chỉ 55 tên chuẩn); vrm17 humanBone trỏ node không tồn tại; vrm18 2 slot chung 1 node; vrm19 hierarchy cha-con sai theo spec (neck←upperChest, shoulder←upperChest; SPEC-ONLY, validator gốc không kiểm); vrm20 scale xương ≤ 0 (SPEC-ONLY); vrm21 preset expression lạ (18 tên chuẩn); vrm22 overrideBlink/LookAt/Mouth ∈ {none, block, blend}; vrm23 MorphTargetBind trỏ node không mesh / index vượt; vrm24 MorphTargetBind thiếu weight hoặc weight không phải số; vrm25 MaterialColorBind sai material / targetValue ≠ 4 số; vrm26 TextureTransformBind sai material / scale-offset ≠ 2 số; vrm27 lookAt.type ∈ {bone, expression}; vrm28 offsetFromHeadBone ≠ 3 số (Error); vrm29 rangeMap inputMaxValue/outputScale phải là số; vrm30 MeshAnnotation node không tồn tại (Error) / type lạ; vrm31 specVersion VRMC_springBone = "1.0"; vrm32 spring 0 joint; vrm33 spring joint trỏ node không tồn tại; vrm34 hitRadius/stiffness/gravityPower < 0; vrm35 dragForce ngoài [0, 1]; vrm36 gravityDir ≠ 3 số; vrm37 spring center trỏ node không tồn tại; vrm38 colliderGroups trỏ group không tồn tại / trùng; vrm39 collider shape ∈ {sphere, capsule}; vrm40 collider thiếu node / node không tồn tại; vrm41 sphere/capsule thiếu offset/radius/tail hoặc sai độ dài; vrm42 ColliderGroup colliders thiếu/rỗng/không tồn tại/trùng; vrm43 specVersion VRMC_materials_mtoon = "1.0"; vrm44 renderQueueOffsetNumber ngoài [−9, 9]; vrm45 shade/matcap/rim/outline color factor ≠ 3 số; vrm46 rimLightingMixFactor ngoài [0, 1]; vrm47 parametricRimFresnelPowerFactor < 0; vrm48 outlineWidthMode ∈ {none, worldCoordinates, screenCoordinates}; vrm49 texture MToon trỏ texture không tồn tại; vrm50 specVersion VRMC_node_constraint = "1.0" + constraint bắt buộc; vrm51 constraint đúng 1 loại {roll, aim, rotation}; vrm52 rollAxis ∈ {X,Y,Z}, aimAxis ∈ {PositiveX, NegativeX, PositiveY, NegativeY, PositiveZ, NegativeZ}; vrm53 weight ngoài [0, 1]; vrm54 source thiếu / không tồn tại; vrm55 `KHR_texture_transform.rotation` ≠ 0 trong file VRM; vrm56 `KHR_texture_transform.texCoord` được đặt trong file VRM. **Khác upstream có chủ ý:** vrm55/56 chỉ chạy trên file VRM (upstream nổ trên mọi file có `KHR_texture_transform`).

#### H.10.3 — assimp, 12 luật (`GEN_AI_*`)

`anim_empty` (animation 0 channel → Error); `channel_empty` (sampler 0 key → Error); `key_beyond_duration` (key > duration + 0,001 s — trên GLB luôn PASS vì duration suy ra từ key, chỉ là guard); `morph_channel_empty` (morph 0 key → Warning, khác nodeAnim rỗng là Error); `morph_key_beyond_duration` (guard như trên); `weight_vertex_oob` (số phần tử JOINTS_0/WEIGHTS_0 ≠ số POSITION); `face_empty` (primitive TRIANGLES 0 tam giác); `color_gap` (có COLOR_n mà thiếu COLOR_{n−1} — hạ Error → Warning vì glTF khoan dung hơn); `mesh_point` (mọi đỉnh được face tham chiếu đều bằng nhau chính xác); `uv_constant` (mọi UV 1 set giống hệt nhau → Warning); `tangent_identical` (mọi tangent giống hệt nhau); `static_track` (mọi key giống hệt nhau, so sánh chính xác epsilon 0,0 — KHÔNG copy quirk boolean-epsilon Q5 và AND-compare Q6 của assimp → Warning, gọn về 1 key).

#### H.10.4 — trimesh, 14 mục (`GEN_TM_*`)

Euler χ = V − E + F theo từng component (mesh kín genus 0 → χ = 2; χ lẻ → chắc chắn non-manifold → FAIL); volume có dấu (chỉ tin khi component kín nước, không thì WARN "không đo được", không FAIL oan; volume < 0 → normal lật vào trong); watertight2 (mọi cạnh đúng 2 lần: dùng 1 lần = biên/lỗ, ≥ 3 lần = non-manifold → FAIL); `unref_verts` (đỉnh không face tham chiếu: > 0 → WARN, > 1% → FAIL); `broken_faces` (mặt kề ≠ 3 mặt → FAIL); `vertex_degree` (đỉnh degree 1–2 trên mesh kín → INFO/WARN); `vertex_defect` (defect 2π − Σ góc mặt: |defect| > π → WARN; Σ defect ≠ 2πχ theo Gauss–Bonnet chỉ khi kín nước → FAIL); `skinny_tri` (chiều cao min = 2·diện tích/|cạnh| < 1e-8 → FAIL; góc trong nhỏ nhất < 1° → WARN, ngưỡng đề xuất); `dihedral` (góc nhị diện 2 mặt kề > 150° → WARN, ngưỡng đề xuất); `center_mass` (NaN/Inf → FAIL; |volume| < 1e-13 → WARN); `centroid` (‖centroid − center_mass‖ > 10% đường chéo AABB trên mesh kín → WARN); `body_count` (số body kề-đỉnh ≠ số body kề-mặt → WARN, ngưỡng đề xuất); `facets` (nhóm mặt đồng phẳng (R/span)² > 5000 ⇔ θ < ~0,405° → INFO); `mesh_scale` (đường chéo AABB, chỉ báo số — INFO).

#### H.10.5 — 3 sửa sai (làm trong đợt này)

1. **Godot min bones 15 → 17:** `_AXIS_PLATFORM_MIN` trong `rigclaude_test.py` (`'godot': 17`) và tuple `('godot', 17)` trong `check_compat2_ext` (`rigclaude_test_ext2.py`); cause text `GEN_C2_platform_bones` sửa thành "Unity/Unreal ≥ 15, Godot ≥ 17, Roblox ≥ 6"; GUIDE dòng 1204 + PHAN-TICH.md dòng 247 sửa theo.
2. **VRM thiếu slot bắt buộc = Error:** thể hiện trong `GEN_VR_vrm15` (1 Error mỗi slot thiếu trong 15 slot). Không có luật VRM slot nào trước đó để sửa.
3. **Docs Godot "54 bones" là ghi sai (code có 56):** câu đó nằm trong `~/workspace/vrm-humanoid-study/MERGE-LIST-HUMANOID.md` §6.3 (docs 4.4 ghi "54 bones", stable ghi "56 bones", code 4.3 có đúng 56 xương kể cả Root); grep không thấy chuỗi "54 bones" trong `~/workspace/Blender/docs/` nên không có gì để sửa trong docs repo — ghi chú ở đây để đợt 1b (VRM-H) đối chiếu: **Godot Humanoid = 56 xương, không phải 54**.

#### H.10.6 — Hiệu chỉnh tìm ra khi chạy file thật (3 bug + 1 detail, không hạ ngưỡng luật cũ)

- **(B1) `face_of_edge` dùng `np.repeat` thay vì `np.tile`:** `np.concatenate` xếp [0,1] của mọi mặt trước rồi [1,2], [2,0] nên face id phải là tile (0..nF−1 × 3); dùng repeat gán sai mặt cho cạnh → cặp mặt kề sai → góc nhị diện ngẫu nhiên (median ~104° trên cả hình cầu tổng hợp). Sửa ở `_tri_geom` + `check_trimesh` (dùng chung `edge_comp_counts` đã tính đúng). Sau sửa: hình cầu median 6,8° (đúng ~9°), fix4 median 16,1°, >150° từ 1527 → 145 cặp.
- **(B2) Khớp tiếp xúc phải ưu tiên toe, không dùng ankle:** ankle Mixamo nghỉ cao ~12 cm nên với mốc 30 mm chân không bao giờ "planted" (Idle bị đọc thành đoạn bay ~2,5 s → root-on-rails báo sai; foot-slide không bao giờ nổ). `_foot_keys` giờ ưu tiên ToeBase, chỉ dùng Foot khi không có Toe.
- **(B3) Ngưỡng tiếp xúc theo từng rig + cross-check cao độ nghỉ:** toe boss1 nghỉ 30 mm (Mixamo ~11 mm) nên mốc tuyệt đối 30 mm làm clip đứng yên của boss1 (Attack_Slash: toe đứng yên 0,030 m trong 39/39 frame) bị tính là bay. Giờ ngưỡng mỗi bên `cth = max(30 mm, rest_y + 15 mm)`; bay chỉ khi toe vừa > floor+cth vừa > rest_y+20 mm (chống floor bị kéo xuống khi toe-end chìm — LHS DocCoCuuKiem floor −69 mm); planted khi thỏa 1 trong 2 (kèm tốc độ < 120 mm/s). Sau sửa: root-on-rails sai ở Attack_Slash và DocCoCuuKiem đều hết; Run của fix4 (bay thật, đã xác minh) vẫn báo.
- **(B4) Detail PASS của `GEN_AS_com_height_guard` báo 0,00×H:** chỉ track ratio khi vượt ngưỡng nên lúc PASS in giá trị mặc định 0. Giờ track thêm ratio xa tâm 0,55 nhất để báo PASS đúng (vd fix4 ~0,53×H).
- **Ngưỡng đề xuất giữ nguyên sau hiệu chỉnh** (không nổ ồ ạt trên 5 file mẫu): foot-slide WARN 50 mm tổng trượt; pop z > 12 + 4× lân cận; dihedral > 150°; skinny < 1°; unreferenced > 1% FAIL; vertex-defect |defect| > π; COM guard [0,45; 0,65]×H. Không luật cũ nào bị hạ ngưỡng.

#### H.10.7 — Kiểm chứng đợt 1a (full suite, `--json --images 0`, bằng chứng `~/workspace/.shot-merge-wave1a/`)

| File | Trước (legacy/mới) | Sau (legacy/mới) | FAIL / WARN sau | Luật mới nổ (đã xác minh từng cái) |
|------|-------------------:|-----------------:|----------------:|-----------------------------------|
| boss1 v4_fixed | 91 / 78 | **89 / 77** | 9 / 37 | 12: static_track, ballistics (Jump floaty r=0,21 — thật), com_height_guard (Death 0,43×H — clip nằm chết, thật), motion_pop (Idle f86/Death f23 — thật), root_on_rails (Taunt f35 — xem giới hạn), euler χ=−36/1/1/1 (thật), watertight2 52 biên (thật), broken_faces 46 (thật), dihedral 164 cặp, skinny 47, vertex_defect 177, volume WARN |
| boss1 sharp | 91 / 78 | **89 / 77** | 9 / 37 | 12, như v4_fixed (vertex_defect 185) |
| boss1 sharp2 | 91 / 78 | **89 / 77** | 9 / 37 | 12, như v4_fixed (vertex_defect 185) |
| HT2 fix4 | 79 / 69 | **78 / 68** | 17 / 29 | 12: ground_pen 13,0 mm/19 frame (thật), motion_pop (ToanPhongCuoc f1 + Walk f10/f29 — thật), root_on_rails Run f4 (bay 24/31 frame, COM không theo parabola — thật), static_track 42 track, euler χ=−65 (đã tính độc lập V=7180/E=21745/F=14500, mesh pinch nặng — thật), watertight2 5 non-manifold, broken_faces 20, body_count, dihedral 145 cặp, skinny 66, vertex_defect 39, volume WARN |
| LHS 4 clip | 74 / 73 | **73 / 72** | 21 / 39 | 13: ground_pen 45,1 mm/28 frame (LeftToe_End chìm — thật), foot_slide 69,3 mm/23 frame (thật, chỉ thấy sau khi sửa planted), loop_seam Idle 18,5 mm/11,65× (thật), ballistics Run f0 floaty r=0,44 (thật — chân không chạm đất), root_on_rails Run f18 (đoạn bay 59 frame/1,93 s, chân không chạm đất — thật), com_height_guard DocCoCuuKiem 0,40×H (tấn sâu — thật), euler χ=−2 genus 2 (thật), watertight2 2 non-manifold, broken_faces, dihedral 84 cặp, skinny 43, vertex_defect 16, volume WARN |

**Không crash file nào. 0 luật cũ đổi status trên cả 5 file** (đối chiếu từng rule id với JSON baseline vòng crash-fix `~/workspace/.shot-crashfix/postfix_*.json`; 0 đổi, 0 mất). Điểm legacy giảm nhẹ (91→89, 79→78, 74→73) hoàn toàn do luật MỚI rơi vào nhóm legacy (A/G) và nổ — không phải luật cũ đổi. 56 luật VRM không nổ trên file nào (cả 5 file đều không phải VRM → INFO); các luật assimp còn lại PASS hết trên 5 file; foot_slide PASS trên 4/5 file (chỉ LHS WARN).

**Giới hạn còn lại (ghi rõ, không giấu):**
- `GEN_AS_root_on_rails` ở boss1 Taunt f35 (6 frame, COM chỉ dao động 2 mm, ToeBase lên 53 mm): nhiều khả năng là nhón gót (heel-raise — ToeBase lên trong khi đầu ngón chân vẫn chạm đất) chứ không phải bay; boss1 không có khớp Toe_End nên không phân biệt được — WARN là mức đúng, cần xem clip để kết luận.
- `GEN_AS_com_height_guard` nổ WARN trên clip nhân vật cố tình thấp (Death 0,43×H, DocCoCuuKiem tấn sâu 0,40×H) — đo đúng, nhưng ngữ nghĩa "sai scale" không áp cho clip nằm/chết/tấn sâu.
- Sàn suy luận p10 có thể bị kéo xuống khi toe-end chìm (LHS DocCoCuuKiem: floor −69 mm) → `GEN_AS_ground_pen` báo thiếu (45 mm thay vì ~85 mm so với chỗ chân thường đậu) nhưng vẫn FAIL đúng hướng bảo thủ; M6 đã được bảo vệ bằng cross-check cao độ nghỉ (H.10.6 B3).
- `GEN_AS_motion_pop` ở frame 1 clip (ToanPhongCuoc f1) có thể là artifact biên (gradient một phía ở đầu clip) — vẫn WARN, xem chi tiết để quyết.
- VRM 56 luật chưa từng chạy trên file VRM thật (không có file mẫu VRM) — chỉ mới kiểm đường INFO trên file không phải VRM; cần 1 file `.vrm` thật để kiểm đường FAIL/WARN trước khi tin hoàn toàn.

#### H.11 — Đợt 1b: 71 luật ext5 (`scripts/rigclaude_test_ext5.py`, nhóm mới KF + VH)

Gộp phần 2 của đợt 1 (đợt 1a xong ở H.10): cgltf 7 + 3d-animator 35 + glTF-Transform 2 + meshoptimizer 1 + VRM-H 21 + UVRM 5 = **71 luật mới, tổng 552 + 71 = 623 luật / 42 nhóm**. Không import/copy code nguồn — tự viết lại logic bằng Python/numpy. Nhóm `K` đã tồn tại ("Retarget readiness") nên face/lip-sync dùng nhóm mới `KF`; VRM-H/UVRM dùng nhóm mới `VH` (5 luật VRM-H generic đặt nhóm `R` hiện có, H-11 đặt nhóm `C`). 7 luật trùng đã bỏ: cgltf M8 (= `GEN_S_anim_output_invalid_count`), VRM-H-13 (đã làm ở H.10.5), UVRM-05/06/08/09 (= luật đã có), UVRM-07 (GLB không có cờ active/inactive như Unity — N/A).

**Attribution + license:** cgltf meshopt — MIT (KhronosGroup/cgltf); 3d-animator — MIT; glTF-Transform inspect — MIT (donmccurdy/glTF-Transform); meshoptimizer/gltfpack — MIT (zeux/meshoptimizer); VRM-H theo spec VRM (CC0-1.0) + three-vrm (MIT) + Godot (MIT); UVRM theo UniVRM (MIT).

##### H.11.1 — cgltf meshopt, 7 luật (`GEN_CG_*`, nhóm S)

| Luật | Đo bằng gì | Ngưỡng |
|------|-----------|--------|
| `GEN_CG_meshopt_buffer` | `EXT_meshopt_compression` có tồn tại + buffer hợp lệ không | thiếu extension → INFO (không áp dụng) |
| `GEN_CG_meshopt_stride` | stride bufferView khớp mode (TRIANGLES: bội của 3) | sai → FAIL |
| `GEN_CG_meshopt_mode` | mode trong {TRIANGLES, TRIANGLE_STRIP, TRIANGLE_FAN} | ngoài enum → FAIL |
| `GEN_CG_meshopt_index_stride` | index stride 2/4 byte | khác → FAIL |
| `GEN_CG_meshopt_filter` | filter khớp stride (OCTAHEDRAL chỉ cho NORMAL 8-bit…) | sai → WARN |
| `GEN_CG_morph_weights_count` | `mesh.weights` == số morph target | lệch → FAIL |
| `GEN_CG_node_weights_count` | `node.weights` == số morph target | lệch → FAIL |

##### H.11.2 — 3d-animator, 35 luật (`GEN_3A_*` nhóm D/A/W/B/R/H/O/L/E + `GEN_KF_*` nhóm KF)

Face/lip-sync (nhóm KF, 13 luật — đo trên curve morph/weight, không cần ảnh):

| Luật | Đo bằng gì | Ngưỡng |
|------|-----------|--------|
| `GEN_KF_pp_closure` | khép môi (mouthClose) khi phát âm P/B/M — proxy: khả năng khép môi chung qua jaw/mouthClose | không khép được → WARN |
| `GEN_KF_jaw_chatter` | jaw rung (đổi dấu vận tốc liên tục) | rung → WARN |
| `GEN_KF_curve_range` | biên độ curve morph trong [0, 1] | ngoài → FAIL |
| `GEN_KF_max_jaw` | jaw max khi há to | > 1,0 → WARN |
| `GEN_KF_blink_count` | số lần chớp mắt (blink curve) | 0 lần trong clip dài → INFO |
| `GEN_KF_pp_jaw_clamp` / `GEN_KF_ff_jaw_clamp` | jaw kẹp khi phát âm P/F | jaw ≥ 0,9 lúc mouthClose → WARN |
| `GEN_KF_identity_ssim` / `GEN_KF_identity_landmark` / `GEN_KF_identity_blink` | giữ khuôn mặt (SSIM/landmark/blink-diff) — **INFO-only: cần ảnh gốc + render + MediaPipe, GLB không có** | — |
| `GEN_KF_dead_channel` | kênh morph/weight chết (hằng 0 cả clip) | chết → WARN |
| `GEN_KF_auto_gain` | auto-gain curve (biên độ tự động) | ngoài band → WARN |
| `GEN_KF_gaze_probe` | hướng nhìn (eyeLook) lúc nghỉ | lệch > 30° → WARN |

Mesh + animation (nhóm D/A/W/B/R/H/O/L/E, 22 luật):

| Luật | Đo bằng gì | Ngưỡng (sau hiệu chỉnh — xem H.11.6) |
|------|-----------|--------------------------------------|
| `GEN_3A_mesh_fold` / `GEN_3A_mesh_tilt` / `GEN_3A_mesh_sliver` | tam giác gập (dot < 0) / nghiêng (dot < 0,5) / dẹt (q < 0,1) khi áp shape key | > gate max(2×base, 2) → FAIL |
| `GEN_3A_combo_extremes` | tổng defect khi áp combo scream/sob/halfblink/wide | > gate → FAIL |
| `GEN_3A_self_intersection` | capsule forearm/hand vs chain khác lúc nghỉ (slack 35%) | giao nhau → FAIL |
| `GEN_3A_foot_contact` | slide median chân trong lúc contact (≥ 10 frame, ≥ 5%) | > 250 mm/s FAIL / > 100 mm/s WARN |
| `GEN_3A_hand_contact` | signed distance tay → mesh torso (KD-tree, hệ local hông), plateau ≥ 5 frame trong 12 cm | xuyên > 30 mm hoặc gap > 25 mm → FAIL; xuyên > 10 mm hoặc gap > 15 mm → WARN |
| `GEN_3A_footstep_sync` | step event trong animation extras vs frame contact | **INFO-only: GLB không có kênh step-event** |
| `GEN_3A_weapon_in_body` | node vũ khí (sword/blade/kiếm/gậy) chạm thân | **INFO-only: cần định nghĩa lưỡi theo mesh** |
| `GEN_3A_playback_rate` | rate = tốc độ đích / natural speed | **INFO-only: cần tốc độ đích** |
| `GEN_3A_cadence_autocorr` | nhịp bước bằng autocorrelation cao độ bàn chân | INFO (peak > 0,3×ac[0], chu kỳ 0,4–2,5 s) |
| `GEN_3A_natural_speed` | tốc độ tự nhiên (median cửa sổ 1 s) | INFO |
| `GEN_3A_bake_check` | toe heights SO VỚI REST: walk min, idle range, run flight max | walk [−2, +15] mm PASS / [−20, +40] WARN / else FAIL; idle ≤ 15 PASS / ≤ 80 WARN / else FAIL; run [220, 360] PASS / [120, 480] WARN / else FAIL |
| `GEN_3A_effector_pop` | 1 frame nhanh > 3× frame kề và > 0,5 m/s — gom chuỗi liên tiếp thành 1 event, chuỗi ≥ 2 frame là chuyển động nhanh thật, không tính | ≥ 3 pop FAIL / 1–2 WARN |
| `GEN_3A_angular_pop` | vận tốc góc WORLD hips/spine/chest/head (15 fps) — pop = spike > 200°/s và > 3× frame kề (xoay liên tục không phải pop) | ≥ 3 pop FAIL / 1–2 WARN |
| `GEN_3A_retarget_check` | dot hướng xương + hinge khuỷu/gối nguồn vs đích | **INFO-only: cần cặp source/target** |
| `GEN_3A_ik_reach` | chi duỗi max / (upper + lower lúc nghỉ) | > 1,02 FAIL (giãn xương thật) / > 1,005 WARN |
| `GEN_3A_elbow_hinge` | trục swing của rotation tương đối ForeArm vs UpperArm sau khi tách twist quanh trục dọc cẳng tay (swing-twist decomposition), so với lúc nghỉ | > 70° FAIL / > 15° WARN; swing lúc nghỉ < 10° → INFO (tay thẳng, không có trục hinge để so) |
| `GEN_3A_forearm_twist` | xoắn cẳng tay vs mid-prone lúc nghỉ (wrap về (−180, 180]) | ngoài −120°…+150° FAIL / ngoài −75°…+100° WARN |
| `GEN_3A_pose_probe` | hông % chiều dài chân + facing lúc nghỉ | hông < 87% hoặc facing > 50° → WARN |
| `GEN_3A_leg_probe` | knee flex / foot yaw / ankle width lúc nghỉ | INFO (không ngưỡng cứng) |
| `GEN_3A_subdiv_exactness` | mesh sau Catmull-Clark vs gốc (tol 1e-5 × bbox diag) | **INFO-only: cần mesh sau subdivision** |

##### H.11.3 — glTF-Transform VRAM, 2 luật (`GEN_GT_*`, nhóm P)

| Luật | Đo bằng gì | Ngưỡng |
|------|-----------|--------|
| `GEN_GT_vram_texture` | VRAM texture ước theo glTF-Transform (mipmaps ×~1,33, RGB8 mở rộng thành RGBA8 trên GPU) | > 512 MB desktop / > 256 MB mobile → WARN |
| `GEN_GT_keyframe_density` | keyframe/giây từng clip | > 60/s → WARN |

**Đợt 2 (BAS-38) gộp chung phần VRAM vào 2 luật này, KHÔNG đếm 2 lần** (id đã chốt: `GEN_GT_vram_texture`, `GEN_GT_keyframe_density`).

##### H.11.4 — meshoptimizer, 1 luật (`GEN_MO_*`, nhóm U)

| Luật | Đo bằng gì | Ngưỡng |
|------|-----------|--------|
| `GEN_MO_image_name_collision` | 2 image URI khác nhau nhưng cùng basename | trùng → WARN (ghi đè khi xuất/gộp) |

##### H.11.5 — VRM humanoid, 26 luật (`GEN_VH_*` nhóm VH/R/C + `GEN_VH_uvrm*`)

12 luật đã xác minh theo spec + 8 luật ngưỡng ĐỀ XUẤT (hiệu chỉnh ở H.11.6) + 5 luật UVRM ngưỡng thật từ UniVRM. **T-pose (H-14–H-18, H-19, UVRM-01–04) chỉ chạy khi file có extension VRM** (`VRMC_vrm`/`VRM` trong extensionsUsed/Required); file thường → INFO skip (tránh FAIL oan tay buông Mixamo).

| Luật | Đo bằng gì | Ngưỡng |
|------|-----------|--------|
| `GEN_VH_h01_hierarchy` | cha-con theo parent map VRM 1.0 (neck←upperChest, shoulder←upperChest…) | sai → FAIL |
| `GEN_VH_h02_scale_pos` | scale xương humanoid > 0 (spec cấm scale 0) | ≤ 0 → FAIL |
| `GEN_VH_h03_scale_uniform` | scale node đồng nhất dương | lệch tương đối > 1e-3 (ĐỀ XUẤT) → FAIL |
| `GEN_VH_h04_in_skin` | xương humanoid có trong skin.joints | thiếu → FAIL |
| `GEN_VH_h05_bone_len` | độ dài xương humanoid | ≤ 1e-4 m (ĐỀ XUẤT) → FAIL |
| `GEN_VH_h06_symmetry` | lệch độ dài xương trái/phải | ≤ 5% PASS / 5–15% WARN / > 15% FAIL (ĐỀ XUẤT) |
| `GEN_VH_h07_chain_complete` | chuỗi chi đủ mắt xích giữa | thiếu → FAIL |
| `GEN_VH_h08_upperchest` | upperChest chỉ tồn tại khi có chest | sai → FAIL |
| `GEN_VH_h09_finger_chain` | chuỗi ngón đủ 3 đốt | thiếu → FAIL |
| `GEN_VH_h10_hips_top` | hips là xương cao nhất của chuỗi chân (không có cha humanoid) | sai → FAIL |
| `GEN_VH_h11_godot_17` (nhóm C) | Godot cần đủ 17 xương humanoid | thiếu → FAIL |
| `GEN_VH_h12_vrm0x_17` | VRM 0.x cần đủ 17 xương bắt buộc | thiếu → FAIL |
| `GEN_VH_h14_tpose_arms` | T-pose tay ngang (góc cánh tay vs ngang) | > 45° FAIL / > 20° WARN (ĐỀ XUẤT; UniVRM dùng dot ≥ 0,8) |
| `GEN_VH_h15_tpose_feet` | T-pose chân thẳng đứng | > 20° (ĐỀ XUẤT) → WARN |
| `GEN_VH_h16_tpose_upright` | T-pose thân thẳng đứng | > 2–3% chiều cao (ĐỀ XUẤT) → WARN |
| `GEN_VH_h17_tpose_hands` | T-pose bàn tay ngang | > 25° (ĐỀ XUẤT) → WARN |
| `GEN_VH_h18_tpose_fingers` | T-pose ngón tay duỗi | > 25° (ĐỀ XUẤT) → WARN |
| `GEN_VH_h19_feet_ground` | chân chạm đất lúc T-pose | |minY| > 5 mm (ĐỀ XUẤT) → WARN |
| `GEN_VH_uvrm01_facing` | mặt hướng +Z (dot ≥ 0,8 — ngưỡng THẬT UniVRM) | < 0,8 → FAIL |
| `GEN_VH_uvrm02_tpose_dot` | T-pose tay ngang dot ≥ 0,8 mỗi bên (ngưỡng THẬT UniVRM) | < 0,8 → FAIL |
| `GEN_VH_uvrm03_posefreeze` | node có rotation/scale lạ → cần PoseFreeze | có → WARN |
| `GEN_VH_uvrm04_jaw` | có xương Jaw | có → WARN |
| `GEN_VH_uvrm10_name_chars` | tên material/texture/mesh > 64 ký tự (đếm KÝ TỰ — khác ext3 `C.name_len` đếm byte > 63) | > 64 → FAIL |
| `GEN_VH_h20_name_map` (nhóm R) | tên xương map được sang slot VRM | không map được → INFO (xương phụ là hợp lệ) |
| `GEN_VH_h21_required_weight` (nhóm R) | xương bắt buộc có weight | thiếu → FAIL |
| `GEN_VH_h22_slot_unique` (nhóm R) | mỗi slot VRM chỉ 1 xương | trùng → FAIL |

##### H.11.6 — Hiệu chỉnh tìm ra khi chạy file thật (6 bug đo sai + probe hiệu chỉnh)

Probe chẩn đoán `~/workspace/.shot-merge-wave1b/probe_calib.py` đo trước trên 5 file mẫu, rồi sửa:

- **(C1) D5 phân loại chain bằng substring tên thô sai:** `LeftArm` (Mixamo) không chứa 'upperarm' → bị xếp 'torso'; cặp `LeftForeArm vs LeftArm` (kề nhau, chung đầu mút → khoảng cách 0 theo cấu tạo) không bị loại. Sửa: phân loại bằng roles/slot map; loại cặp cha-con/chung khớp. **Guard capsule:** bán kính > 0,75× độ dài đoạn = áo choàng phồng → bỏ qua đoạn đó (fix4 spine r55 392 mm / đoạn 118 mm = 3,32; hand 237 mm / 66 mm = 3,58; boss1 lowerarm 74 mm / 186 mm = 0,40 vẫn tin được).
- **(C2) A2 capsule torso phình do áo choàng:** torso radius 392 mm → xuyên giả 217 mm (fix4) / 404 mm (lhs). Sửa: triển khai lại đúng merge list — signed distance tới mesh torso đã bake bằng KD-tree trên đỉnh torso trong hệ local của hông (scipy `cKDTree`, fallback brute-force theo chunk).
- **(C3) H1 đo sai khung tham chiếu — và cả 2 cách đo mặt phẳng đều bị nhiễu bởi pronation:** so hướng gập với lúc nghỉ trong hệ world → tay giơ cao (Wave/Attack) xoay cả cánh tay làm lệch > 70° giả. Thử hệ local upper-arm + guard flex > 20°: vẫn FAIL 70,3° (Attack_Punch tay L). Thử pháp tuyến mặt phẳng gập S-E-W trong hệ local upper-arm: 58–90° trên cả 3 file (kể cả Run — cổ tay xoay quanh trục dọc cẳng tay làm mặt phẳng gap xoay theo). Thử trục rotation tương đối ForeArm vs UpperArm: vẫn 80,6° (trộn cả twist). Sửa cuối: **swing-twist decomposition** — tách twist quanh trục dọc cẳng tay, chỉ so trục swing (trục hinge thật) với lúc nghỉ; ngưỡng merge list giữ nguyên (> 15° WARN / > 70° FAIL). Đo thật: boss1 40,7°/39,5° (WARN), lhs 64,6°/38,4° (WARN), fix4 không đo được (swing lúc nghỉ < 10° → INFO, tay thẳng lúc nghỉ nên không có trục hinge để so).
- **(C4) B1 sai định nghĩa:** so toe min với floor p5 (luôn âm → WARN giả Walk −6 mm). Sửa: so với rest toe Y (walk min −2..+15 mm; idle range ~10 mm; run flight 250–320 mm). Đo thật: boss1 Run chỉ lên 39 mm (không có flight thật), fix4 Run 206 mm, lhs Run 302 mm, lhs Idle range 71 mm.
- **(C5) B2 đếm trùng frame liên tiếp:** Attack_Punch foot_R f14+f15 nhanh 2 frame liền = bước nhanh thật, không phải pop 1 frame. Sửa: gom chuỗi liên tiếp thành 1 event, chỉ event dài 1 frame mới tính là pop (boss1: Kick f6 = 1 pop; fix4: tay L/R f2 = 2 pop ở đầu clip ToanPhongCuoc — clip bắt đầu giữa chừng, thật).
- **(C6) B3 dùng đạo hàm góc local so với nghỉ → đánh giá thấp; vận tốc góc world tuyệt đối thì báo sai khi nhân vật xoay liên tục** (ToanPhongCuoc head 376°/s, Attack_Punch head 573°/s — xoay người, không phải pop). Sửa: vận tốc góc world (15 fps) + pop = spike > 200°/s VÀ > 3× median frame kề.
- **(C7) H2 twist không wrap:** `2*atan2` trả (−360, 360] nên rest twist −360° làm lệch mọi rel (fix4 tay L: 100% frame > 100° giả). Sửa: wrap về (−180, 180] ngay khi tính.
- **(C8) A1 slide median trên quá ít frame contact:** boss1 Walk chỉ 3 frame contact → median 107 mm/s nhiễu. Sửa: chỉ tính khi ≥ 10 frame contact và ≥ 5%; ngưỡng FAIL > 250 mm/s / WARN > 100 mm/s (lhs DocCoCuuKiem 151 mm/s → WARN; fix4 ToanPhongCuoc 116 mm/s → WARN).
- **(C9) R2 tiêu chí "frac > 30% frame > 0,985" là false positive:** tay Walk của lhs thẳng gần hết clip (max 0,991, 100% frame > 0,985) là đúng tư thế đi bộ; ToanPhongCuoc tay R 76% > 0,985 là thế võ giữ tay duỗi. Sửa: chỉ chấm theo max vượt cực đại giải phẫu (> 1,02 FAIL / > 1,005 WARN); frac chỉ ghi vào detail tham khảo.
- **(C10) D5 ngón tay bị tính là chain riêng:** `LeftHandThumb1` không có trong roles → chain 'other' → cặp `LeftForeArm vs LeftHandThumb1` (kề nhau qua bàn tay, d = 81 mm < ngưỡng 101 mm) báo FAIL giả trên lhs. Sửa: ngón tay thừa hưởng chain của tổ tiên gần nhất (tối 4 cấp) — ngón tay thuộc tay.
- **(C11) H2 twist 179° ở biên clip là giật đầu/cuối, không phải xoắn thật:** fix4 ToanPhongCuoc tay L 179° ở f1, tay R 177° ở f1, cùng lúc B2 thấy pop tay 7–8 m/s ở f2; cuối clip f186–188 cũng ±150–167°. Probe continuity (đổi dấu quaternion cho liên tục) không đổi gì → không phải artifact double-cover. Sửa: bỏ 2 frame đầu/cuối mỗi clip khi tính max twist; giữa clip fix4 còn ~108° (f129–130, 2 frame liên tiếp — xoắn thật lúc xoay tay trong bài quyền) → WARN.
- **Ngưỡng đề xuất giữ nguyên sau hiệu chỉnh** (không nổ ồ ạt trên 5 file mẫu): H03 1e-3; H05 1e-4 m; H06 5%/15%; H14 20°/45°; H15 20°; H16 2%/3% chiều cao; H17/H18 25°; H19 5 mm. Không luật cũ nào bị hạ ngưỡng.

##### H.11.7 — Kiểm chứng đợt 1b (full suite, `--json --images 0`, mỗi file 1 process riêng, bằng chứng `~/workspace/.shot-merge-wave1b/`)

> ⚠️ Crash ext4 không xác định khi chạy nhiều file chung 1 process (xem H.11.8) — đợt 1b chạy mỗi file 1 process riêng để tránh.

| File | Trước đợt 1b (legacy/mới) | Sau đợt 1b (legacy/mới) | FAIL / WARN sau | Luật mới nổ (đã xác minh từng cái) |
|------|--------------------------:|------------------------:|----------------:|-----------------------------------|
| boss1 v4_fixed | 89 / 77 | **90 / 77** | 9 / 37 | 3: B1 FAIL (Run toe flight 39 mm — không có flight thật; Walk toe min −13 mm), B2 WARN (1 pop Kick foot_R f6, 0,99 m/s vs kề 0,29), H1 WARN (trục swing 40,7° Attack_Punch tay L) |
| boss1 sharp | 89 / 77 | **90 / 77** | 9 / 37 | 3, như v4_fixed |
| boss1 sharp2 | 89 / 77 | **90 / 77** | 9 / 37 | 3, như v4_fixed |
| HT2 fix4 | 78 / 68 | **78 / 68** | 17 / 30 | 4: A1 WARN (ToanPhongCuoc slide 116 mm/s), B1 WARN (Run 206 mm), B2 WARN (2 pop tay f2 đầu clip, 7,9/7,3 m/s — clip bắt đầu giữa chừng, thật), H2 FAIL (twist 177° Idle tay R — offset tĩnh, xem giới hạn) |
| LHS 4 clip | 73 / 72 | **74 / 73** | 21 / 40 | 3: A1 WARN (DocCoCuuKiem slide 151 mm/s), B1 WARN (Idle toe range 71 mm; Walk toe min −5 mm), H1 WARN (trục swing 64,6° DocCoCuuKiem tay L) |

**0 luật cũ đổi status** trên cả 5 file (đối chiếu từng rule id với JSON baseline đợt 1a `~/workspace/.shot-merge-wave1a/*_new.json` bằng `compare_1b.py`; 0 đổi, 0 mất). Điểm legacy TĂNG nhẹ (boss1 89→90, lhs 73→74) vì luật MỚI PASS rơi vào nhóm legacy làm tăng trung bình nhóm — cùng cơ chế đợt 1a ghi ở H.10.7 nhưng ngược chiều (đợt 1a luật mới nổ làm legacy giảm). Điểm mới: boss1 77 giữ nguyên, fix4 68 giữ nguyên, lhs 72→73 (D5 FAIL→PASS sau sửa C10). Lưu ý: JSON boss1 (v4/sharp/sharp2) chạy với code trước 2 sửa cuối C10/C11 — 2 sửa đó chứng minh được không làm tệ đi các file boss1 (không có xương ngón tay nên D5 không đổi; H2 bỏ frame biên chỉ làm max giảm), nên số liệu boss1 giữ nguyên giá trị.

**Giới hạn còn lại (ghi rõ, không giấu):**
- Luật VRM-H/UVRM chưa từng chạy trên file `.vrm` thật (không có file mẫu VRM) — đường T-pose/facing chỉ mới kiểm INFO-skip trên file không phải VRM; cần 1 file VRM thật để kiểm đường FAIL/WARN.
- K8/K9/K10 (SSIM/landmark/blink-diff), A3 (footstep-sync), R1 (retarget), E1 (subdiv) là INFO-only vì thiếu dữ liệu nguồn (ảnh gốc, clip nguồn, mesh sau subdivision) — không đo được từ GLB đơn.
- A2 signed distance dùng đỉnh gần nhất + pháp tuyến đỉnh đó (xấp xỉ bề mặt thật vài mm) và giả định mesh node không có transform riêng (đúng với file Mixamo/UniRig).
- H2 FAIL 177° ở fix4 là **offset tĩnh, không phải xoắn khi chuyển động**: Idle/Run/Walk tay L −177° / tay R +177° hằng số mọi frame; chỉ ToanPhongCuoc (upload FBX) dao động quanh ~0°. Tức clip procedural pose tay lệch ~180° so với bind trong khi clip upload khớp bind — nhiều khả năng quy ước roll tay của bộ sinh procedural khác bind; trên bàn tay mitten gần như không thấy bằng mắt. Cần kiểm bằng mắt xem lòng bàn tay Idle có úp ngược không trước khi kết luận tay sai thật.
- B1 FAIL ở boss1 Run (toe chỉ lên 39 mm) là đúng theo band merge list (250–320 mm) nhưng cần nhớ boss1 Run là run-tại-chỗ, không có flight phase thật — FAIL này nói "clip Run không giống chạy thật" chứ không hẳn là lỗi bake.

##### H.11.8 — Crash ext4 không xác định khi chạy nhiều file chung 1 process (bug có sẵn, không phải do ext5)

Hiện tượng: chạy 4 file qua CLI `python3 rigclaude_test.py f1 f2 f3 f4 --json ... --images 0` → ext4 CRASH ở file thứ 3 (fix4, `X.ext4` INFO 'lỗi khi chạy', detail `'26'`) và file thứ 4 (lhs, detail `'34'`); ext4 mất hẳn (~93 items biến mất; fix4 còn 557 items thay vì 650). Chạy lại lần 2 tái hiện y hệt. Nhưng chạy qua `T.run()` trực tiếp (2–3 file), qua `T.main()` bọc traceback (3 file), và **lần chạy instrumented 4-file qua `T.main()` (cùng argv, `/tmp/instr.log` + `/tmp/instr.json`) đều KHÔNG crash** — cả 4 file đủ items (836/838/650/649), AS 14 / AI 12 / VR 56 / TM 14 đầy đủ, `X.ext4` trống. Log `_motion_samples` cho thấy `id()` CÓ tái sử dụng (sharp2/fix4/lhs chung 1 id) nhưng cache clear đúng mỗi file (lần gọi đầu mỗi file đều miss, số khớp đúng 22/22/33/41) — **giả thuyết stale `_motion_samples` BỊ BÁC BỎ đối với đường `T.main()`**. CLI (`__main__` → `main()`) và `T.main()` là CÙNG code path (`run()` clear `_MOTION_CACHE` ở dòng 5962), nên crash là **không xác định** (phụ thuộc cấp phát bộ nhớ/GC — có thể là 1 cache khác trong ext4 key theo `id()` mà không được clear mỗi file) chứ không phải lỗi ext5 (ext5 chạy SAU ext4 trong `run()`). Workaround đứng vững: chạy mỗi file 1 process riêng. Follow-up đề xuất: chạy lại lệnh CLI 4-file với wrapper log như instrumented (cần chèn qua `sitecustomize` hoặc cờ tạm) để bắt traceback thật khi crash tái hiện; rà soát ext4 xem có module-level cache nào key theo `id()` mà không clear mỗi file không.

#### H.12 — Đợt 2: 35 luật BAS (`scripts/rigclaude_test_ext6.py`, 2026-12-03, chưa đẩy)

Gộp phần cuối đợt 1 (đợt 1a xong ở H.10, đợt 1b xong ở H.11): 38 luật BAS từ
EL4CTEO/blender-skills v1.4.0 (MIT, commit `e21818b3`) + 1 lệnh fix mới `rootextract`
(57 → 58 lệnh). Không import/copy code nguồn — tự viết lại logic bằng Python/numpy
trên dữ liệu GLB. Tổng **623 + 35 = 658 luật / 42 nhóm** (không thêm nhóm mới — 5 luật
morph tĩnh dùng nhóm `KF` có sẵn, KF14–KF18; nhóm `K` đã tồn tại nên KHÔNG tạo nhóm `K` mới).

##### H.12.1 — 35 luật mới (`GEN_BAS_*` + `GEN_KF_morph_*`)

| BAS | Luật mới | Nhóm | Đo bằng gì | Ngưỡng (sau hiệu chỉnh — xem H.12.3) |
|-----|----------|------|------------|--------------------------------------|
| 01 | `GEN_BAS_floating_near` | G | Island nhỏ gần thân nhưng không chạm (khoảng cách bề mặt island–thân, island ≤ 5% H) | WARN nếu khoảng cách ≤ 2 mm (giữ đề xuất) |
| 02 | `GEN_BAS_inside_out` | G | Island kín có signed volume âm | FAIL nếu volume < −1e-9 (ưu tiên số 1 merge list) |
| 04 | `GEN_BAS_wire_edges` | G | Cạnh stray 0 mặt (primitive LINE/LINE_LOOP/LINE_STRIP) | WARN nếu > 0 cạnh |
| 05 | `GEN_BAS_loose_verts` | G | Đỉnh không được index nào trỏ tới (mọi mesh) | WARN nếu > 0 đỉnh |
| 06 | `GEN_BAS_ground_z` | G | Asset tĩnh không chạm đất: |minY lúc nghỉ| (Y-up GLB = Z Blender) | WARN nếu > 2 mm (giữ đề xuất) |
| 07 | `GEN_BAS_back_to_back` | G | Cặp tam giác cùng tâm, pháp tuyến ngược (dot ≈ −1) | WARN nếu ≥ 1 cặp |
| 08 | `GEN_BAS_enclosed_part` | G | Island nằm kín trong island khác (ray từ đỉnh island, chỉ đếm hit island KHÁC) | INFO nếu có (không FAIL — mảnh trong thường là chi tiết thật) |
| 09 | `GEN_BAS_inner_open_verts` | G | Đỉnh biên trong (boundary loop) KHÔNG ở biên ngoài mesh | WARN nếu loop có đường chéo bbox < 5% H (cổng mới, xem H.12.3) |
| 10 | `GEN_BAS_negative_scale` | S | Node có det(ma trận world) < 0 | FAIL nếu det < 0 (ưu tiên số 1 merge list) |
| 13 | `GEN_BAS_uv1_overlap` | U1 | UV1 (TEXCOORD_1) chồng nhau giữa các mặt | WARN nếu tỉ lệ chồng > 5% (INFO-skip khi không có UV1) |
| 14 | `GEN_BAS_texel_spread` | G | Chênh mật độ texel giữa các UV island (max/min) | WARN > 2,5× / FAIL > 4,0× (giữ đề xuất) |
| 15 | `GEN_BAS_texel_consistency` | G | Chênh mật độ texel giữa các mesh | WARN nếu mesh lệch > 50% so với trung vị |
| 16 | `GEN_BAS_image_colorspace` | S | 1 ảnh vừa làm màu (baseColor) vừa làm data (normal/roughness/metallic) | FAIL nếu trùng (ưu tiên số 1 merge list) |
| 17 | `GEN_BAS_image_missing_uri` | S | Ảnh trỏ URI ngoài/thiếu file (image.uri không embed, không có bufferView) | WARN nếu có |
| 18 | `GEN_BAS_material_empty_slot` | S | Material có slot texture trống (texture index trỏ tới texture không có image) | WARN nếu có |
| 19 | `GEN_BAS_material_unused_slot` | S | Material khai báo texture nhưng mesh không dùng (không có TEXCOORD tương ứng) | WARN nếu có |
| 20 | `GEN_BAS_unused_objects` | S | Node/material/texture không được scene/mesh/animation trỏ tới | INFO nếu có |
| 21 | `GEN_BAS_default_name` | S | Tên mặc định Blender (`Armature`, `Cube`, `Material`, `Node`, …) | WARN nếu có |
| 22 | `GEN_BAS_name_dup_suffix` | S | Tên có hậu tố `.NNN` (trùng tên khi import) | WARN nếu có |
| 23 | `GEN_BAS_origin_far` | S | Gốc node cách tâm mesh > 50% H (origin lệch xa) | WARN nếu có |
| 24 | `GEN_BAS_shared_mesh` | S | 2+ node dùng chung 1 mesh (instance) | INFO nếu có (không WARN — instance là hợp lệ) |
| 25 | `GEN_BAS_zero_length_bone` | R | Xương dài < 1e-5 m (rest pose) | FAIL nếu có (ưu tiên số 1 merge list) |
| 26 | `GEN_BAS_profile_r15_missing` | R | Thiếu xương bắt buộc Roblox R15 (chỉ khi `--profile roblox`) | FAIL nếu thiếu; không dùng profile roblox → INFO |
| 27 | `GEN_BAS_profile_unreal_missing` | R | Thiếu xương bắt buộc Unreal | INFO-only — CLI chỉ có profile game/render/print/roblox, không có profile `unreal` nên luật không bao giờ nổ; ghi rõ giới hạn này trong detail |
| 28 | `GEN_BAS_retarget_map` | R | Phủ 10 bộ phận lõi (đầu/thân/tay/chân L/R…) sau chuẩn hoá tên (`mixamorig:`, `DEF-`, `ORG-`, `CC_BASE_`, `Bip01`, `B_`, `bn_`, hậu tố `.NNN`) | WARN nếu thiếu bộ phận |
| 29 | `GEN_KF_morph_zero` | KF | Morph target toàn 0 (không biến dạng) | WARN nếu có (KF14) |
| 30 | `GEN_KF_arkit_missing` | KF | Thiếu morph ARKit 52 blendshape | INFO nếu thiếu (KF15) |
| 31 | `GEN_KF_viseme_missing` | KF | Thiếu viseme cơ bản (a/e/i/o/u…) | INFO nếu thiếu (KF16) |
| 32 | `GEN_KF_morph_mirror` | KF | Morph L/R không đối xứng (tên `_L`/`_R` lệch giá trị) | WARN nếu có (KF17) |
| 33 | `GEN_KF_morph_garment_match` | KF | Morph áo không khớp morph thân (tên morph garment không có trên body) | WARN nếu có (KF18) |
| 34 | `GEN_BAS_garment_poke` | Y | Đỉnh áo xuyên ra ngoài thân (đo theo bề mặt skin, > 0,5% đỉnh áo) | WARN nếu > 0,5% — **chưa hiệu chỉnh được** (xem H.12.3) |
| 35 | `GEN_BAS_static_clip` | A | Clip animation không đổi giá trị nào (toàn key trùng) | WARN nếu có |
| 36 | `GEN_BAS_anim_foreign_target` | S | Channel animation trỏ tới node không phải joint / không tồn tại | WARN nếu có |
| 37 | `GEN_BAS_lod_chain` | C | Chuỗi LOD không liên tục (LOD1/LOD2 thiếu hoặc tỉ lệ tris không giảm dần) | WARN nếu có |
| 38 | `GEN_BAS_budget_platform` | P | Vượt ngân sách nền tảng (mobile 15k tris/2 mat/1024px/50 bones; web 30k/2/2048/100; vr 50k/4/2048/100; console 100k/8/4096/150; pc 200k/16/4096/200) | WARN nếu vượt ngân sách web trở xuống; **phần VRAM của BAS-38 gộp chung vào 2 luật `GEN_GT_*` đã có (xem H.12.2), không tạo luật VRAM mới, không đếm 2 lần** |

3 luật trùng đã bỏ (đo thật bằng nhau trên 5 file mẫu — xem H.12.5): BAS-03 `GEN_G_inconsistent_normals` = `E.winding` (fix4: 10 = 10, lhs: 4 = 4, v4: 0 = 0); BAS-11 `GEN_U1_uv_oob` = `E.uv_out` (cùng số đỉnh UV ngoài [0,1]); BAS-12 `GEN_U1_uv_zero_area_pct` = `E.uv_zero` (v4: 17 tris cả hai — khung % của BAS-12 cho PASS trong khi `E.uv_zero` cho WARN, mâu thuẫn nên giữ luật cũ).

##### H.12.2 — VRAM của BAS-38 gộp chung vào 2 luật `GEN_GT_*` đã có

`check_gltf_transform` trong `rigclaude_test_ext5.py`: thêm `bas_vram += w*h*3*4/3` cho mỗi texture (công thức BAS `mesh_stats.py`: `w*h*bpp*4/3`, bpp=3 RGB8) và thêm vào detail của `GEN_GT_vram_texture` dòng `— BAS-38 gộp chung (mesh_stats.py w*h*bpp*4/3, bpp=3): ~X MB`. Status/value của 2 luật KHÔNG đổi (fix4: value `tổng ~2.7 MB`, detail thêm `~2.0 MB` theo công thức BAS). Không tạo luật VRAM mới, không đếm 2 lần.

##### H.12.3 — Hiệu chỉnh ngưỡng đề xuất bằng file thật (5 ngưỡng BAS + 1 cổng mới)

| Ngưỡng | Đề xuất | Sau hiệu chỉnh | Bằng chứng trên 5 file mẫu |
|--------|---------|---------------|---------------------------|
| BAS-01 floating-near 2 mm | 2 mm | **GIỮ 2 mm** | Island nhỏ gần nhất trên boss1 cách thân 2,75 mm → PASS cả 5 file |
| BAS-06 ground | \|minY\| > 2 mm | **GIỮ 2 mm** | lhs minY −2,8 mm → WARN (chân chìm 2,8 mm dưới đất — đúng); 4 file còn lại 0,0 mm → PASS |
| BAS-12 zero-area % | % diện tích 0 | **BỎ LUẬT** (trùng `E.uv_zero`, xem H.12.1) | Khung % cho PASS trong khi `E.uv_zero` cho WARN trên cùng 17 tris — mâu thuẫn |
| BAS-14 texel spread | WARN > 2,5× / FAIL > 4× | **GIỮ** | v4 spread 3,06× → WARN (tay mật độ texel ~3× thấp hơn thân); sharp/sharp2 27,66× → FAIL (island tạp dề 3,992 vs thân 0,442 — khớp `E.texel` FAIL 9,13 đã có trên sharp) |
| BAS-34 garment poke | > 0,5% đỉnh áo | **GIỮ đề xuất, CHƯA hiệu chỉnh được** | Cả 5 file mẫu chỉ có 1 skinned mesh → luật luôn INFO-skip; cần file có áo + thân tách riêng để hiệu chỉnh thật |
| BAS-09 cổng mới (không phải ngưỡng đề xuất) | Đếm mọi đỉnh biên trong | **Thêm cổng: loop có đường chéo bbox < 5% chiều cao** (`BAS09_LOOP_MAX_FRAC = 0.05`) | boss1 có 52 đỉnh biên trong theo test thô của kit_check, nhưng chúng tạo thành 3 loop LỚN (17–25% H: gấu áo choàng/cổ tay áo) — đếm thô sẽ ERROR file tốt. Có cổng: 0 lỗ nhỏ → PASS cả 5 file |

Không hạ ngưỡng luật cũ nào để "pass". BAS-06 khác `GEN_VH_h19_feet_ground` (chỉ VRM, 5 mm, INFO trên file không phải VRM) nên không trùng.

##### H.12.4 — Lệnh mới `rootextract` (58 lệnh)

`python3 scripts/rigclaude.py rootextract in.glb out.glb [--json report.json]` — tách root motion ra root bone (lệnh `rootmotion` hiện chỉ đo, chưa sửa). Theo mẫu `bake_action.py --root-motion xy` của EL4CTEO/blender-skills (viết lại): chuyển động XZ của Hips sang root bone; Hips giữ Y + xoay; clip thành in-place, root mang chuyển động.

- **Đường A** (đã có root bone trên Hips, vd boss1 node `Root` 21): chuyển XZ vào kênh translation của root (thay kênh cũ); root cũ có chuyển động sẵn thì resample lên thời gian của Hips rồi cộng dồn.
- **Đường B** (không có root, vd Mixamo Hips là joint 0): tạo node mới `Root` (hoặc `RootMotion` nếu tên đã dùng) tại hình chiếu mặt đất của Hips lúc nghỉ `(Tx, 0, Tz)`, reparent Hips xuống dưới, Hips local rest thành `(0, Ty, 0)`, thêm joint vào skin + mở rộng `inverseBindMatrices` (hàng mới = `inv(bind_world)` flatten column-major), cập nhật `skin.skeleton` nếu trước đó là Hips. Root đặt ở hình chiếu mặt đất (KHÔNG đặt ở vị trí nghỉ của Hips) để xương Root→Hips có độ dài khác 0.

3 bug thật tìm ra khi kiểm lệnh (đều đã sửa trong `rigclaude.py`):
1. **Accessor output dùng chung giữa các clip** — boss1 các clip chia sẻ accessor output (vd accessor 11 cho Hips translation ở 4 clip); sửa naive làm hỏng clip sau. Sửa: snapshot toàn bộ mảng input/output của sampler trước khi sửa; `_set_sampler_output` tạo accessor mới qua `new_acc` khi output accessor dùng bởi > 1 sampler.
2. **Kênh root cũ khác thời gian** — bản đầu bỏ qua cập nhật root nhưng đã zero XZ của Hips (hips world lệch đúng 20 mm = Hips rest Z). Sửa: xử lý root TRƯỚC (xóa kênh root cũ, thay bằng kênh mới trên thời gian Hips); chỉ sửa Hips sau khi root xong.
3. **Đường B đếm đôi** — bản đầu đặt Root ở vị trí nghỉ của Hips rồi cộng thêm `root_rest` vào kênh root (world Z nhân đôi tới −1,4755 m, hips world lệch 737,7 mm) và tạo xương Root→Hips dài 0 (bị `R.zero_len`, `GEN_R1_bone_len_zero`, `GEN_BAS_zero_length_bone` bắt). Sửa: root ở hình chiếu mặt đất + `root_base = (0,0,0)` cho đường B; đồng thời kiểm re-parse so với `n_joints_before` (chụp trước khi sửa — `rig.joints` và `sk['joints']` là cùng list object nên so với `len(rig.joints)` sau khi sửa là sai).

Kết quả kiểm lệnh thật (script `verify_rootextract.py`, `verify_rootextract_fix4.py` trong `~/workspace/.shot-merge-wave2/`):
- boss1 v4 (đường A): vị trí world của hips trước/sau giống hệt tới 0,0000 mm trên cả 14 clip (nhiễu float32 tối đa 2,25e-07 mm); kênh Root giờ mang XZ (Walk root X −0..0,006, Z 0,02..0,0206); 22 joints, 14 clip, parse lại OK.
- fix4 (đường B): hips world diff 0,0 mm cả 4 clip; joints 33→34, node `Root` 36 mới tại `[0,0066, 0, −0,7377]`; Hips local XZ = 0, Root mang XZ; full suite trên file rootextract cho **79/68, F17/W33 — giống hệt file fix4 gốc đợt 2 (code 32 luật), 0 luật đổi status**.
- Lưu ý: `cmd_rootmotion` đo chuyển động Hips WORLD nên trước/sau rootextract giống hệt nhau theo thiết kế — việc chuyển được chứng minh bằng kiểm mức kênh (Hips local XZ = 0, Root XZ = XZ cũ của Hips), không phải bằng rootmotion.

##### H.12.5 — Kiểm chứng đợt 2 (full suite, `--json --images 0`, mỗi file 1 process riêng, bằng chứng `~/workspace/.shot-merge-wave2/`)

> ⚠️ Vẫn chạy mỗi file 1 process riêng (crash ext4 không xác định khi chạy nhiều file chung 1 process, xem H.11.8). Cả 5 file EXIT 0, không crash.

| File | Trước đợt 2 (legacy/mới) | Sau đợt 2 (legacy/mới) | FAIL / WARN sau | Luật mới nổ (đã xác minh từng cái — true positive) |
|------|-------------------------:|-----------------------:|----------------:|---------------------------------------------------|
| boss1 v4_fixed | 90 / 77 | **90 / 77** | 9 / 40 | 3 WARN: texel_spread 3,06× (tay texel thấp hơn thân ~3×); name_dup_suffix (material `tripo_mat_….003`); budget_platform (50.120 tris > web 30k) |
| boss1 sharp | 90 / 77 | **89 / 77** | 10 / 39 | 3: texel_spread **FAIL 27,66×** (island tạp dề 3,992 vs thân 0,442 — khớp `E.texel` FAIL 9,13 đã có); name_dup_suffix; budget_platform |
| boss1 sharp2 | 90 / 77 | **89 / 77** | 10 / 39 | 3, như sharp (3 material thay vì 2) |
| HT2 fix4 | 78 / 68 | **80 / 69** | 17 / 33 | 3 WARN: back_to_back 2 cặp (tris 7439×7441, 14214×14215, ~0,01–0,09 mm²); default_name (`Armature`, `Armature.001`, `Material`); name_dup_suffix (`Armature.001`) |
| LHS 4 clip | 74 / 73 | **75 / 73** | 21 / 45 | 5 WARN: ground_z minY −2,8 mm (chân chìm 2,8 mm); texel_consistency (kiếm 3,037 vs thân 0,286, ~10× — đúng, prop khác thân); default_name (`Armature`, `Armature.001`, `Cube`, `Material`); name_dup_suffix; budget_platform (4 mat > web 2) |

**0 luật cũ đổi status** trên cả 5 file (đối chiếu từng rule id với JSON baseline đợt 1b `~/workspace/.shot-merge-wave1b/*_1b.json` bằng `compare_2.py`; 0 đổi, 0 mất). Tổng 17 lần luật mới nổ, tất cả true positive (kể cả texel_consistency WARN trên LHS — kiếm là prop, mật độ texel khác thân là thật; ghi là borderline trong báo cáo đợt 2).

Điểm legacy đổi (boss1 sharp/sharp2 90→89, fix4 78→80, lhs 74→75) KHÔNG phải do luật cũ đổi — mà do luật MỚI rơi vào nhóm legacy (S/G/R/A/P) làm thay đổi trung bình nhóm: FAIL mới (texel_spread FAIL nhóm G) kéo sharp xuống 89; PASS mới kéo fix4/lhs lên. Cùng cơ chế đợt 1b ghi ở H.11.7. Điểm mới: fix4 68→69 (PASS mới ở nhóm mới), còn lại giữ nguyên.

Đếm luật (script `count_ast.py` trong `~/workspace/.shot-merge-wave2/`): AST string-literal cho ext6 = **35** đúng số luật mới; đối chiếu JSON: union id 1b = 673 → đợt 2 = **708 (+35 đúng, 0 id cũ mất)**; `diagnosis_rules` trong JSON fix4 = **658**. Lưu ý thành thật về đếm AST: heuristic string-literal đếm thừa ở `rigclaude_test.py` (411 vs 362 — literal per-side/per-clip vd `L.knee_hyper_L`/`_R` đếm riêng) và thừa 2 ở ext5 (73 vs 71) nên tổng tuyệt đối báo theo baseline 1b (623) + delta đã xác minh (+35) = **658**, không ép số. `diagnosis_coverage` 149/149.

**Giới hạn còn lại (ghi rõ, không giấu):**
- BAS-27 INFO-only vĩnh viễn cho tới khi CLI có profile `unreal` (hiện chỉ có game/render/print/roblox).
- BAS-34 chưa hiệu chỉnh được (cần file có áo + thân tách riêng; cả 5 file mẫu chỉ có 1 skinned mesh).
- BAS-08 chỉ INFO (mảnh trong thường là chi tiết thật, không FAIL).
- BAS-15 WARN trên LHS là prop-vs-body (kiếm vs thân) — đúng số đo nhưng không hẳn là lỗi cần sửa.
- `rootextract` chỉ tách XZ (theo `bake_action.py --root-motion xy`); chuyển động Y của root (nhảy) vẫn ở Hips theo thiết kế.

#### H.13 — Giới hạn đã biết của bộ đo (không phải luật mới — chỉ ghi vào docs, KHÔNG sửa code đo, KHÔNG đổi ngưỡng trong vòng này)

Đội kiểm thử độc lập đã chứng minh 3 artifact bằng đo thật trên file `tripo_rigged_5clips.glb` (rig Mixamo 65 xương, cao 0,998 m). Bằng chứng đầy đủ: `~/workspace/tripo-mcp-work/TEST-REPORT.md` (§5, §5.1, §5.5; script đo riêng `~/workspace/.shot-tripo-test/itest_*.py`, `fbx_*.py`). Các FAIL dưới đây là **sai số của thước đo, không phải lỗi của file** — khi gặp lại trên file khác, đối chiếu với 3 mục này trước khi kết luận file lỗi. Vòng gộp 2 đợt (1a/1b/2) KHÔNG chạm code của 3 nhóm rule này (kiểm lại: hardcode trục X ở `R.symmetry`/`GEN_R2_weight_sym`/`GEN_R1_weight_cross` và pattern tên clip ở `M.hand_travel_min` vẫn còn nguyên trong code; các hiệu chỉnh đợt 1b C1–C11 không liệt kê chúng).

##### H.13.1 — Trục mirror sai: rule hardcode trục X, trục ngang của file là Z

- Rule liên quan: `R.symmetry` (`scripts/rigclaude_test.py`, mirror `* [-1, 1, 1]`), `GEN_R2_weight_sym` (`scripts/rigclaude_test_ext2.py`, pairing theo `P[:, 0]`), `GEN_R1_weight_cross` (`scripts/rigclaude_test_ext.py`, `sm.P[:, 0]`).
- Trên GLB này, trục ngang là **Z** (centroid đỉnh: LeftHand z = −0,319, RightHand z = +0,321; LeftArm z = −0,164, RightArm z = +0,166), không phải X.
- Đo đúng trục Z: cosine weight **0,981 (mean) / 0,999 (median)** trên **17.126 cặp** (rule báo 0,29); cross-weight **0,5%** (rule báo 10%); đối xứng khớp thật lệch max **19,3 mm** = 1,9% chiều cao (**đạt ngưỡng PASS 2%**) trong khi rule báo 59% (`R.symmetry` 59,07% FAIL).
- Hướng sửa (vòng sau, không làm trong vòng này): đo trục mirror theo đúng trục ngang của từng file (hoặc đo cả 2 trục rồi lấy trục đúng), không hardcode trục X.

##### H.13.2 — Hinge sai hiệu chuẩn ở tư thế nghỉ (lấy 0° tuyệt đối làm chuẩn)

- Ở tư thế nghỉ, khuỷu gập trước **39,2°/37,3°** (góc 3D, thấy rõ bằng mắt) nhưng rule đọc θ = **−27°/−29°** → các FAIL sau đều là artifact: `H.elbow 170°`, `H.knee 126°`, `L.knee_hyper_L 127°`, `A.offaxis 60°`, `GEN_R2_elbow_rest −27°`, `M.elbow_range_walk 0,4°` (góc khuỷu Walk thật đổi **23,1°** trong 3D).
- Nguyên nhân: trục "forward" của phương pháp hinge (`Ru0ᵀ·[0,0,±1]`) không phải hướng trước giải phẫu của xương Mixamo/Blender này — mặt phẳng hinge lệch ~27–29° ngay từ rest, lệch khác nhau 2 bên.
- Hướng sửa (vòng sau, không làm trong vòng này): góc hinge cần hiệu chuẩn theo tư thế nghỉ thực tế của rig (rest angle), không lấy 0° tuyệt đối làm chuẩn; phương pháp đo đúng là tham chiếu thân + mặt phẳng nghỉ (đã dùng ở vòng sửa Không Kiến).

##### H.13.3 — `M.hand_travel_min` 0,000 m là artifact (không khớp tên clip)

- Rule chỉ xét clip tên khớp `block|hit|quyen|phap|kinh` (`scripts/rigclaude_test.py`, `re.search(r'block|hit|quyen|phap|kinh', n, re.I)`, `min(..., default=0.0)`) — không clip nào trong 5 clip khớp (kể cả `Attack`) nên mặc định 0.
- Tay Attack thật đi **0,359 m (L) / 0,959 m (R)**, vượt xa ngưỡng 0,15 m — tay có ra đòn, rule báo sai.
- Hướng sửa (vòng sau, không làm trong vòng này): mở rộng khớp tên (ít nhất gồm `Attack`) hoặc đo mọi clip thay vì mặc định 0 khi không khớp tên.

#### H.14 — Đợt 3: 60 luật vật lý chuyển động (`scripts/rigclaude_test_ext7.py`, nhóm mới PH, 2026-12-03, chưa đẩy)

Gộp 3 mảng của 3 đội (A+B: PHYS-01..20, C+D: PHYS-21..40, E+F: PHYS-41..60) thành
1 file `scripts/rigclaude_test_ext7.py` (4.945 dòng): 1 `DIAG_RULES_EXT7` = 60 dict
(id `GEN_PH_*`, không trùng nhau và không trùng 658 luật cũ), 1 hàm
`check_physics(glb, sm, rig, R, roles, seg, dom)` gọi 3 hàm con theo thứ tự
AB → CD → EF (PHYS-54 composite tính cuối, đọc các mục PH đã có trong `R`).
Helper trùng gộp về 1 bản dùng chung tiền tố `ph_` (COM de Leva + Savitzky-Golay +
floor p10 + contact + bảng tỉ lệ Winter); helper chỉ 1 mảng dùng giữ nguyên tiền tố
mảng đó. Nhóm điểm mới `PH` (trọng số 0,01, thêm vào `ALL_GROUPS` + `GROUP_WEIGHTS`
+ `GROUP_TITLES` + EPILOG). Tổng **658 + 60 = 718 luật / 43 nhóm**, **0 lệnh mới**
(`rigclaude.py --help` vẫn **58 lệnh**; `rigclaude.py` không chạm trong vòng này).
`py_compile` OK; đếm bằng AST: 347 + 15 + 31 + 45 + 18 + 96 + 71 + 35 + 60 = **718**.

##### H.14.1 — Nguồn + attribution + license

- animationsight (MIT) + human-model-generator (BSD-3) + MDM (MIT): chỉ trích dẫn
  ý tưởng/công thức từ tài liệu của các dự án này, **không copy code**.
- VRM Consortium, VRMC_springBone spec + Physical_AI: chỉ trích dẫn công thức
  Verlet re-sim (inertia, stiffness, gravity, giữ độ dài xương, đẩy khỏi
  collider) — **không có file LICENSE, không copy code**.
- Paper: Herr & Popovic (2008) "Angular momentum in human walking", J Exp Biol
  211:467–481 (CMP/WBAM); Perry & Burnfield, "Gait Analysis" (stance 60% /
  swing 40% / double support 20%, cadence 90–120 bước/phút, GRF hình M 2 đỉnh
  ~110% BW); de Leva (1996) J Biomech 29(9):1223–30 (bảng khối lượng + vị trí
  COM đoạn); Winter (2009) Table 4.1 + scaleLink (đối chiếu tỉ lệ cơ thể);
  Cavagna et al. (1977) (energy recovery R ~60–70% lúc đi bộ); Alexander (1976)
  (Froude number, chuyển đi → chạy ~0,5); Yuan et al. (2023) PhysDiff, ICCV,
  arXiv:2212.02500, Appendix A (cách báo cáo theo mm + định nghĩa
  float/penetration — chỉ đối chiếu).
- Hạ tầng đo kế thừa (KHÔNG viết lại): sàn `GEN_AS_floor_p10`, tiếp xúc
  `GEN_AS_contact_def` (planted: cao < 30 mm VÀ tốc độ < 120 mm/s; on_ground:
  chỉ theo cao độ), mẫu vị trí xương theo frame `_motion_samples`.
- Không import/copy code nguồn — tự viết lại logic bằng Python/numpy trên dữ liệu GLB.

##### H.14.2 — Bảng 60 luật (ngưỡng CUỐI CÙNG sau hiệu chỉnh — xem H.14.3)

| PHYS | Luật | Ưu tiên | Đo bằng gì | Ngưỡng (sau hiệu chỉnh) |
|------|------|---------|------------|--------------------------|
| 01 | `GEN_PH_zmp_in_polygon` | high | ZMP dong ra ngoai support polygon (PHYS-01): ZMP ra ngoai = bat dau lat; nhan vat khong giu duoc thang bang dong khi chan cham dat… | ZMP ngoài polygon lúc double-support > 5% WARN, > 15% FAIL (chỉ chấm DS, clip Walk/Idle) |
| 02 | `GEN_PH_zmp_margin` | high | Du tru thang bang ZMP thap (PHYS-02): ZMP qua gan mep support polygon (min margin < 20 mm), chi can day nhe la nga. | biên ZMP min < 20 mm WARN, < 0 mm FAIL (lúc DS) |
| 03 | `GEN_PH_capture_point` | high | Capture Point nam ngoai de do (PHYS-03): nhan vat khong the dung lai ma khong buoc them — van toc COM day diem dung vuot khoi chan… | Capture Point ngoài polygon lúc DS > 10% WARN, > 25% FAIL |
| 04 | `GEN_PH_capture_next_step` | medium | Chan vung dat xuong xa Capture Point (PHYS-04): buoc hut > 100 mm, se phai buoc boi them moi dung duoc. | khoảng cách CP tới chân tiếp > 100 mm WARN, > 200 mm FAIL (chỉ clip di chuyển thật) |
| 05 | `GEN_PH_com_sway_idle` | medium | COM dao dong rong luc dung yen (PHYS-05): giu thang bang kem hoac key Idle nhieu (range COM > 30 mm). | COM dao động lúc đứng yên > 30 mm WARN, > 60 mm FAIL |
| 06 | `GEN_PH_com_height_bob` | medium | COM len xuong theo nhip di lech chuan gait (PHYS-06): bob qua it = di cung nhu robot, bob qua nhieu = nhun nhay. Do RANGE theo chu… | COM bob Walk 20–80 mm WARN / 10–120 mm FAIL; Run 40–140 / 20–200 mm (range theo chu kỳ) |
| 07 | `GEN_PH_step_width` | medium | Step width lech chuan (PHYS-07): 2 chan dat qua sat (cheo nhau) hoac qua dang deu mat thang bang ngang. | rộng bước ngoài 20–200 mm WARN, < 0 hoặc > 250 mm FAIL (hướng mặt = hướng mũi chân lúc DS) |
| 08 | `GEN_PH_com_projection_idle` | high | Hinh chieu COM ra ngoai de do luc dung yen (PHYS-08): tu the dung khong giu duoc neu khong buoc chan. | COM ngoài polygon lúc đứng yên > 0% WARN, > 5% FAIL (đoạn đứng ≥ 15 frame) |
| 09 | `GEN_PH_zmp_jump` | low | ZMP nhay dot ngot giua 2 frame (PHYS-09): tiep xuc doi dot ngot — chan "dich chuyen tuc thoi" hoac key loi. | ZMP nhảy > 300 mm/frame WARN, > 600 mm/frame FAIL |
| 10 | `GEN_PH_cmp_zmp` | low | Lech CMP-ZMP lon (PHYS-10): moment tong quanh COM khong ~0 — than dang xoay mat kiem soat, angular momentum khong duoc dieu tiet. | CMP–ZMP > 50 mm WARN, > 100 mm FAIL |
| 11 | `GEN_PH_stance_swing_ratio` | high | Ti le stance/swing lech chuan 60/40 (PHYS-11): lech nhieu = di khap khieng hoac chay gan nhan la di bo. | stance ngoài 50–70% WARN, 40–80% FAIL |
| 12 | `GEN_PH_double_support_ratio` | high | Double support luc di lech chuan 20% (PHYS-12): = 0% ma nhan la Walk thi thuc ra dang chay/nhay; qua dai = di do dam. | double-support ngoài 10–30% WARN, 5–40% FAIL (đo bằng onground) |
| 13 | `GEN_PH_float_consistency` | medium | Thoi gian bay moi sai luc chay khong deu (PHYS-13): luc dai luc ngan = nhip chay vo. | CV thời gian bay > 15% WARN, > 30% FAIL |
| 14 | `GEN_PH_foot_strike_angle` | medium | Goc ban chan luc heel-strike sai kieu tiep dat (PHYS-14): heel-first ~10-30 do mui ngua; flat-foot hoac toe-first luc di bo la sai… | góc strike (trừ góc nghỉ) ngoài 0–30° WARN, mean < −10° FAIL |
| 15 | `GEN_PH_cop_progression` | low | Tam ap luc (COP) khong chay tu got ra mui trong 1 stance (PHYS-15): ban chan khong lan — dung yen 1 cho hoac chay nguoc. | COP đi < 50% chiều dài bàn chân WARN, < 20% FAIL |
| 16 | `GEN_PH_step_symmetry` | high | Buoc L/R khong deu nhau (PHYS-16): step length hoac step time lech > 10% = khap khieng. | lệch bước L/R > 10% WARN, > 20% FAIL |
| 17 | `GEN_PH_cadence_step_velocity` | high | Van toc COM khong khop step_length x cadence/60 (PHYS-17): root truot so voi buoc chan — root di nhanh hon chan. | lệch step × cadence vs tốc độ COM > 15% WARN, > 30% FAIL (clip tại chỗ lệch ~95% là đúng — root motion do game cộng thêm) |
| 18 | `GEN_PH_grf_m_shape` | medium | Luc phan hoi doc (GRF proxy) khong co hinh M (PHYS-18): chi 1 dinh hoac phang = di khong co pha day; GRF < 0,5 BW giua stance = ch… | dạng M của GRF yếu (tỉ lệ đỉnh/hõm < 1,1) WARN; GRF lúc stance < 0,5 BW FAIL |
| 19 | `GEN_PH_swing_foot_clearance` | high | Ban chan vung nhac khong du cao hoac quet san (PHYS-19): min clearance < 5 mm = toe drag, < 0 mm = xuyen san luc swing. Chi do toe… | chân vung thấp < 5 mm WARN; cao độ vung Walk < 250 mm WARN |
| 20 | `GEN_PH_contact_rhythm` | medium | Nhip plant/lift khong deu (PHYS-20): plant luc nhanh luc cham = nhip vo, thuong do key tay. | CV nhịp tiếp xúc > 15% WARN, > 30% FAIL |
| 21 | `GEN_PH_wbam` | high | PHYS-21: Dong luong goc toan than (WBAM) chuan hoa vuot 0,05/0,10 khi di/chay — than xoay vang, tay chan khong triet tieu nhau (He… | WBAM > 0,05 WARN, > 0,10 FAIL (INFO khi chibi — COM tham khảo) |
| 22 | `GEN_PH_momentum_cancel` | medium | PHYS-22: Cac doan khong triet tieu dong luong goc lan nhau (ti le < 0,6/0,4) — 1 chi vung qua da, chi doi ben khong bu (Herr & Pop… | triệt tiêu động lượng < 0,6 WARN, < 0,4 FAIL (INFO khi chibi) |
| 23 | `GEN_PH_flight_horiz_momentum` | high | PHYS-23: Van toc ngang COM doi > 0,10/0,25 m/s trong 1 span bay — luc bay khong co luc ngang nen van toc ngang phai khong doi; doi… | đổi vận tốc ngang lúc bay > 0,10 m/s WARN, > 0,25 m/s FAIL (span bay nội, INFO khi chibi) |
| 24 | `GEN_PH_flight_apex_sym` | medium | PHYS-24: Thoi gian COM len toi dinh lech thoi gian roi xuong > 25%/40% — parabola bi bop meo 1 phia (thuong do key Hips tay). | lệch đối xứng bay > 25% WARN, > 40% FAIL (span bay nội, INFO khi chibi) |
| 25 | `GEN_PH_takeoff_vs_apex` | medium | PHYS-25: Van toc dung luc takeoff khong khop do cao dinh (v^2 = 2*g*h), lech > 25%/45% — nhay "bom" van toc giua chung (do truc ti… | lệch takeoff vs apex > 25% WARN, > 45% FAIL (span bay nội, INFO khi chibi) |
| 26 | `GEN_PH_landing_impact_bw` | high | PHYS-26: Luc dap uoc tinh theo body-weight vuot nguong theo loai clip (Walk 2 BW, Run 3,5 BW, Jump 5/8 BW) — dap cung, khop chiu x… | GRF lúc đáp Walk > 2 BW WARN / > 3 BW FAIL; Run 3,5/5 BW; Jump 5/8 BW |
| 27 | `GEN_PH_landing_knee_absorb` | medium | PHYS-27: Dap dat ma goi gap them < 15 deg (FAIL < 5 deg) trong 100 ms dau khi GRF > 3 BW — goi thang + GRF cao = dap cung gay dau… | gối gập lúc đáp < 15° WARN, < 5° FAIL (khi GRF > 3 BW) |
| 28 | `GEN_PH_energy_flight` | medium | PHYS-28: Co nang E = KE + PE troi > 10%/20% trong 1 span bay — luc bay chi co trong luc nen E phai bao toan; troi la key COM bi su… | mất năng lượng lúc bay > 10% WARN, > 20% FAIL (span bay nội, INFO khi chibi) |
| 29 | `GEN_PH_energy_recovery` | low | PHYS-29: Hieu suat trao doi KE<->PE khi di bo thap (R < 30%, FAIL < 15%) hoac KE/PE khong nguoc pha — di ton suc, than nhun vo ich… | hồi phục năng lượng < 30% WARN, < 15% FAIL (người ~60–70%; INFO khi chibi) |
| 30 | `GEN_PH_dl_dt_residual` | low | PHYS-30: Dao ham dong luong goc toan than lech moment ngoai (GRF proxy) > 50% — so lieu khong tu nhat (COM/khoi luong/gia toc mau… | dư mô-men góc > 50% là WARN (kiểm nhất quán nội bộ, không phải lỗi animation trực tiếp) |
| 31 | `GEN_PH_joint_moment_peak` | medium | PHYS-31 [DA HIEU CHINH 2026-12-03]: Moment rong uoc tinh o hong/goi/co chan vuot xa chuan sinh co hoc (tham chieu Winter/OpenSim:… | moment khớp Walk hip/knee/ankle WARN 2,0/2,0/2,5 — FAIL 3,5/3,5/4,0 Nm/kg; Run WARN 2,5/2,0/3,0 — FAIL 4,0/3,5/5,0 (CHỈ WARN TỐI ĐA) |
| 32 | `GEN_PH_joint_power_peak` | medium | PHYS-32 [DA HIEU CHINH 2026-12-03]: Cong suat khop uoc tinh vuot tham chieu (Walk WARN 5 / FAIL 8 W/kg; Run/Other WARN 10 / FAIL 1… | công suất khớp Walk WARN 5 / FAIL 8 W/kg; Run/Other WARN 10 / FAIL 15 W/kg (CHỈ WARN TỐI ĐA; τ_world · Δω_world) |
| 33 | `GEN_PH_joint_angvel_peak` | high | PHYS-33: Toc do goc toi da 1 khop vuot nguong theo khop/loai clip — khop quay nhanh phi ly (key loi hoac retarget sai ti le). Do b… | vận tốc góc (SG5) Walk upperleg 300/500, lowerleg 500/800, foot 500/800, upperarm 500/800, lowerarm 600/900, hand 600/900 deg/s; Run/Jump và Other cao hơn (xem H.14) |
| 34 | `GEN_PH_joint_angacc_peak` | medium | PHYS-34: Gia toc goc toi da 1 khop vuot nguong — tang toc dot ngot 1 khop (key loi cuc bo ma jerk toan cuc co the bo qua). Do bang… | gia tốc góc > 15000 deg/s² WARN, > 30000 FAIL |
| 35 | `GEN_PH_torque_spike` | low | PHYS-35: Torque nhay vot 1 frame (robust z > 12 tren dTau) — key loi trong mien luc ma vi tri/jerk co the khong thay. [UOC TINH bo… | spike moment ≥ 5 WARN, ≥ 20 FAIL (CHỈ WARN TỐI ĐA) |
| 36 | `GEN_PH_ankle_pushoff_timing` | medium | PHYS-36: Dinh moment/cong suat day co chan roi ngoai 40-70% chu ky di (FAIL ngoai 30-80%) — day sai thi (dinh som/muon). [UOC TINH… | đỉnh power cổ chân ngoài 55–100% stance WARN, < 35% FAIL (CHỈ WARN TỐI ĐA; đo theo stance) |
| 37 | `GEN_PH_knee_loading_flex` | high | PHYS-37: Sau heel-strike goi gap them < 5 deg (FAIL < 0 deg, goi duoi them) trong 0-12% chu ky — stiff-knee gait, di nhu chan go,… | gối gập lúc chịu tải < 5° WARN, < 0° FAIL |
| 38 | `GEN_PH_hip_extension_stance` | medium | PHYS-38: Hong khong duoi duoc o cuoi stance (extension < 0 deg, FAIL < -10 deg — hong gap suot stance) — di khom/xom, thieu buoc d… | hông duỗi cuối stance < 0° WARN, < −10° FAIL |
| 39 | `GEN_PH_ankle_rocker` | medium | PHYS-39: Co chan khong gap mu (dorsiflexion) ~10 deg o giua stance (max ngoai 0-20 deg, FAIL < -5 deg) — ban chan "dan" dat, than… | cổ chân ngoài 0–20° lúc giữa stance WARN, < −5° FAIL |
| 40 | `GEN_PH_torque_asym_lr` | medium | PHYS-40: Peak torque 2 ben lech nhau > 20% (FAIL > 35%) — khap khieng co luc (bien do goc van doi xung nen mat kho thay). [UOC TIN… | lệch moment L/R > 20% WARN, > 35% FAIL (CHỈ WARN TỐI ĐA) |
| 41 | `GEN_PH_secondary_lag` | high | PHYS-41: Vai/toc di SAU than qua muon (> 6 frame) hoac di TRUOC than (lag am) — sai nhan qua, chac chan la key tay. | lag chuỗi phụ > 6 frame WARN, > 12 frame FAIL (chỉ chấm khi có xương phụ; lag ở biên ±15 frame hoặc corr < 0,4 → INFO) |
| 42 | `GEN_PH_secondary_overshoot` | medium | PHYS-42: Sau khi than dung, vai/toc dao dong qua nhieu lan hoac lau tat (> 0,5 s) — thieu damping; hoac dung ngay = vai cung do. | overshoot > 3 WARN (chỉ chấm khi có xương phụ) |
| 43 | `GEN_PH_secondary_freq` | low | PHYS-43: Tan so dao dong rieng cua chuoi thu cap lech xa con lac f=(1/2pi)*sqrt(g/L) — stiffness sai so voi do dai chuoi. | lệch tần số tự do > 50% WARN, > 100% FAIL (chỉ chấm khi có xương phụ; H ngoài [0,5; 3,0] m → INFO) |
| 44 | `GEN_PH_springbone_params` | medium | PHYS-44: Tham so VRMC_springBone vo ly (stiffness/drag/gravityPower ngoai khoang, hitRadius <= 0, chuoi khong co collider) — runti… | thông số springBone ngoài khoảng VRM (stiffness 0–4, drag 0–1, gravity 0–2) là WARN |
| 45 | `GEN_PH_springbone_resim` | low | PHYS-45: Xuong phu da bake lech mo phong Verlet dung tham so trong file (mean > 10 deg) — clip bake bang solver khac / key tay. | lệch re-sim springBone mean > 10 mm WARN, > 25 mm FAIL (INFO — chưa có file VRM thật để đối chiếu) |
| 46 | `GEN_PH_garment_pen_time` | medium | PHYS-46: Mep ao xuyen than theo % thoi gian luc dong (> 3% frame) — loi dong luc vung manh, khac loi rig luc dung yen. | mép vải xuyên capsule thân/chân > 3% WARN, > 10% FAIL (capsule 3 đoạn) |
| 47 | `GEN_PH_secondary_amplitude` | high | PHYS-47: Than gia toc manh ma toc/duoi/vai gan nhu khong dong (chuoi chet, limb-dead phien ban vai) hoac than dung yen ma vai tu r… | biên độ phụ < 5% L lúc thân gia tốc mạnh WARN, < 1% FAIL; > 20% L lúc thân đứng yên WARN (chỉ chấm khi có xương phụ; H ngoài [0,5; 3,0] m → INFO) |
| 48 | `GEN_PH_secondary_phase` | low | PHYS-48: Vai/toc gan nhu cung pha voi than (phase lag < 30 deg) — vai bi skin cung theo than, khong co secondary that. | lệch pha chuỗi phụ > 30° WARN, < 5° FAIL (chỉ chấm khi có xương phụ) |
| 49 | `GEN_PH_com_jerk` | medium | PHYS-49: Jerk cua COM lon (RMS > 60 m/s^3 WARN, > 120 m/s^3 FAIL — nguong cu 5/10 sai ~10 lan) — trong tam giat trong khi tung kho… | COM jerk > 60 m/s³ WARN, > 120 m/s³ FAIL (đi bộ êm ~24–50 m/s³) |
| 50 | `GEN_PH_root_vs_com_travel` | medium | PHYS-50: Root bone XZ di lech COM XZ > 10% — root bone khong dai dien than (root bi keo tay). | lệch root vs COM > 10% WARN, > 25% FAIL (INFO khi clip tại chỗ) |
| 51 | `GEN_PH_froude_number` | medium | PHYS-51: So Froude Fr=v^2/(g*L_chan) mau thuan nhan clip: Walk ma Fr > 0,5 thuc ra dang chay; Run ma Fr < 0,25 thuc ra dang di. | Fr Walk > 0,5 WARN, > 0,8 FAIL; Run Fr < 0,25 WARN (clip tại chỗ Fr ~ 0 — root motion do game cộng thêm) |
| 52 | `GEN_PH_step_freq_pendulum` | low | PHYS-52: Tan so buoc lech xa tan so con lac tu nhien cua chan (1/2pi)*sqrt(g/L) — nhip bi ep bang key tay hoac chan sai ti le. | lệch tần số bước vs con lắc > 40% WARN, > 70% FAIL (chỉ clip Walk) |
| 53 | `GEN_PH_com_vz_landing` | medium | PHYS-53: Luc heel-strike, van toc dung COM |vz| > 0,5 m/s — cam xuong manh, roi tu do vao chan tru thay vi doi huong mem. | vận tốc đứng lúc đáp Walk/Run > 0,5 m/s WARN, > 1,0 FAIL; Jump > 3,0/6,0 m/s |
| 54 | `GEN_PH_physics_composite` | medium | PHYS-54: Diem vat ly tong hop (trung binh diem cac luat PHYS) thap — mang vat ly yeu nhat can uu tien sua. | điểm trung bình 60 luật PH < 60 WARN, < 40 FAIL |
| 55 | `GEN_PH_zmp_path_double_support` | low | PHYS-55: Khi doi chan, ZMP/COP khong chay muot tu got chan sau ra mui chan truoc (duong < 50% khoang cach 2 chan) hoac nhay coc >… | đường ZMP lúc DS < 50% khoảng cách 2 chân WARN; nhảy > 1 bàn chân FAIL |
| 56 | `GEN_PH_foot_progression_angle` | medium | PHYS-56: Ban chan luc di toe-out ngoai 0-15 deg (xoay vao trong < -10 deg hoac ra qua > 30 deg) — sai gait. | toe-out ngoài 0–15° WARN, < −10° hoặc > 30° FAIL (chỉ chấm clip có tốc độ COM TB > 0,2 m/s) |
| 57 | `GEN_PH_arm_leg_phase` | high | PHYS-57: Tay vung CUNG PHA voi chan cung ben thay vi NGUOC PHA 180 deg — di nhu robot / tay chan vung cung luc (loi da gap that o… | pha tay–chân cùng bên ngoài 150–210° WARN, 120–240° FAIL (ngược pha 180°; cặp cùng bên, unwrap góc) |
| 58 | `GEN_PH_head_stabilization` | medium | PHYS-58: Dau lac hon nguc (ti so van toc goc head/trunk > 1,1 WARN, > 1,6 FAIL) luc di/chay — thieu on dinh dau. | tỉ số dao động đầu/ngực > 1,1 WARN, > 1,6 FAIL |
| 59 | `GEN_PH_trunk_lean` | medium | PHYS-59: Than nghieng truoc qua nhieu luc di/chay (Walk ngoai -5..10 deg, Run ngoai 0..20 deg) — chui hoac phanh. | nghiêng thân Walk ngoài −5..10° WARN, −15..20° FAIL; Run ngoài 0..20° WARN, −10..30° FAIL |
| 60 | `GEN_PH_knee_valgus` | medium | PHYS-60: Goi sap vao trong > 20 mm so voi duong hong-mat ca luc single support — valgus dong, de dau goi. | gối lệch vào trong > 20 mm WARN, > 40 mm FAIL |

##### H.14.3 — Hiệu chỉnh ngưỡng (trước → sau, đo bằng file thật 2026-12-03)

File hiệu chỉnh: 5 file mẫu (boss1 v4_fixed, v4_opt_sharp, v4_opt_sharp2, Hòa Thượng 2
fix4, Lệnh Hồ Sung 4-clip) + clip mocap CMU `Run_FBX` của Tripo (mocap chạy thật,
`tripo_rigged_5clips.glb`) + RobotExpressive/CesiumMan làm tham chiếu sạch. Mọi clip
đi/chạy của user đều **tại chỗ** (COM net ~0,00 m) — các luật dưới đây đã tính tới
quy ước đó; luật nào nổ vì tại chỗ thì ghi rõ, không giấu.

| Luật | Trước (merge list / đội) | Sau (hiệu chỉnh) |
|------|--------------------------|------------------|
| 01/02/03 ZMP/Capture Point | Chấm mọi frame (FAIL cả mocap tốt lúc single-support: ξ trước chân trụ ~0,3 m là đi bộ bình thường) | Chỉ chấm frame **double-support** của clip Walk/Idle; thống kê single-support chỉ ghi detail. Ngưỡng giữ: 01 WARN > 5% / FAIL > 15%; 02 WARN min < 20 mm / FAIL < 0 mm; 03 WARN > 10% / FAIL > 25% (DS) |
| 04 | Không gate | Chỉ chấm clip **di chuyển thật** (COM net ≥ 0,3 m hoặc vận tốc TB ≥ 0,3 m/s), clip tại chỗ → INFO. Ngưỡng giữ 100/200 mm |
| 07 step width | Hướng mặt = hướng bước chân (sai 90° trên đi bộ tại chỗ: bước dọc X, mặt hướng +Z) | Hướng mặt = **hướng mũi chân trung bình (ankle→toe) lúc double-support**, fallback vận tốc COM, fallback +Z; đo lúc DS (onground). Ngưỡng giữ WARN ngoài 20–200 mm, FAIL < 0 hoặc > 250 mm |
| 08 | Mọi frame "đứng" (kể cả crouch lúc Jump) | Chỉ đoạn đứng yên **≥ 15 frame liên tiếp**; clip Idle hoặc ≥ 80% frame đứng yên. Ngưỡng giữ WARN > 0% / FAIL > 5% |
| 09 ZMP jump | WARN 150 / FAIL 300 mm/frame | **WARN 300 / FAIL 600 mm/frame** (150–200 mm/frame là chuyển tải bình thường lúc đổi chân; đo thật 116–293) |
| 11 | Dùng planted (chân trượt bị tính là không stance) | Không đủ chu kỳ thì dùng tỉ lệ **onground** cả clip. Ngưỡng giữ WARN 50–70% / FAIL 40–80% |
| 12 | Dùng planted (cửa tốc độ 120 mm/s giết mất DS ngắn: dsP 0,0–9,4% vs dsO 16,7–59,0%) | Dùng **onground**. Ngưỡng giữ WARN 10–30% / FAIL 5–40% |
| 14 strike | Góc tuyệt đối (mọi file đều −15..−32° vì khớp toe thấp hơn ankle lúc bàn chân phẳng → báo sai) | Góc strike **trừ góc nghỉ**. Ngưỡng giữ WARN ngoài 0–30°, FAIL mean < −10° (tương đối) |
| 16 | Cần ≥ 4 bước | Chỉ cần **≥ 2 bước** (1 mỗi hướng). Ngưỡng giữ 10/20% |
| 17/51 | — | **Giữ nguyên chấm điểm, không gate**: clip tại chỗ lệch 95% / Fr ~ 0 là đúng sự thật — step × cadence đo quãng đường chân "đáng lẽ" đi được, root motion phải do game cộng thêm (ghi rõ trong detail). Ngưỡng giữ 17: 15/30%; 51: Walk WARN > 0,5 / FAIL > 0,8, Run WARN < 0,25 |
| 20 | Mọi mẫu | Cần **≥ 4 stance duration** (không thì dùng CV step time nếu ≥ 3, không thì INFO). Ngưỡng giữ CV 15/30% |
| 23/24/25/28 | Span bay tính cả span chạm biên clip (CMU không chân → toàn clip thành 1 span bay giả, asym 100% FAIL cả Idle) | Chỉ tính span bay **nội** (`a > 0` và `e < n`). Ngưỡng giữ: 23 WARN > 0,10 / FAIL > 0,25 m/s; 24 WARN > 25% / FAIL > 40%; 25 WARN > 25% / FAIL > 45%; 28 WARN > 10% / FAIL > 20% |
| 26 landing | Merge list chỉ có FAIL Jump 8 BW; đội CD tự thêm FAIL Walk 3 / Run 5 BW | **Giữ** Walk WARN 2 / FAIL 3, Run 3,5/5, Jump 5/8 BW (đo thật: Walk/Run ~1,0–1,1 BW, Jump 1,6 BW — FAIL Walk/Run là mở rộng đề xuất, đã kiểm bằng file thật) |
| 31 moment | "Chưa chốt" | **Ngưỡng theo loại clip + CHỈ WARN TỐI ĐA**: Walk hip/knee/ankle WARN 2,0/2,0/2,5 — FAIL 3,5/3,5/4,0; Run WARN 2,5/2,0/3,0 — FAIL 4,0/3,5/5,0 Nm/kg (chuẩn OpenSim: knee ~0,5–1,0, ankle ~1,0–1,5 Nm/kg lúc đi) |
| 32 power | Trộn τ world với ω local (tỉ lệ sai dấu cổ chân **100% trên mọi file**) + tính cả pha đáp (phase 0,0–0,21) | Power = **τ_world · (ω_đoạn xa − ω_đoạn gần)** hệ world (tính trong `phc_build_bundles`); chỉ tính **peak** theo loại clip (Walk WARN 5 / FAIL 8, Run/Other WARN 10 / FAIL 15 W/kg — mocap chạy thật ~9 W/kg); tỉ lệ sai dấu chỉ ghi detail (công suất âm lúc 30–50% stance là hấp thu lệch tâm bình thường); **CHỈ WARN TỐI ĐA** |
| 33 angvel | Peak thô (nhạy spike: v4 Walk lowerleg_R thô 928, p99 711, p95 316) | **Làm mượt SG5 trước khi lấy peak + ngưỡng theo loại clip**: Walk bảng cũ; Run/Jump (500/800, 700/1100, 800/1200, 700/1100, 800/1200, 800/1200); Other (500/800, 800/1200, 1000/1500, 900/1400, 1300/2000, 900/1400) deg/s |
| 34 angacc | WARN 10000 / FAIL 20000 deg/s² (đặt tạm, không tham chiếu) | **WARN 15000 / FAIL 30000 deg/s²** (phân phối thật: mocap ~3–5k, attack ~10–22k) |
| 35 torque spike | WARN ≥ 1 / FAIL ≥ 4 spike | **WARN ≥ 5 / FAIL ≥ 20 + CHỈ WARN TỐI ĐA** (đếm cao trên mọi file: v4 10, fix4 45, lhs 51) |
| 36 push-off | Theo chu kỳ heel-strike → heel-strike, power cũ | Đo theo **STANCE** (strike → toe-off, cần stance ≥ 5 frame), power mới; PASS ≥ 0,55 / WARN 0,35–0,55 / FAIL < 0,35, **CHỈ WARN TỐI ĐA**; không có chu kỳ stance → INFO |
| 40 asym | — | Ngưỡng giữ WARN 20% / FAIL 35%, **CHỈ WARN TỐI ĐA** |
| 41/42/43/47/48 thứ cấp | Chấm cả mép vải skin cứng theo thân (lag ±15f, tần số = tần số bước, phase 0° đều là giả) | **Chỉ chấm khi có XƯƠNG PHỤ** (chuỗi thứ cấp thật); hem-only → INFO. Khi có chuỗi: 41 thêm gate |lag| = maxlag hoặc corr < 0,4 → INFO; 42 sửa hiển thị "settling nan s" → "không lắng trong 1 s" |
| 46 garment pen | Capsule 1 đoạn, bán kính p90 đỉnh thân (áo loe làm capsule rộng bằng áo: v4 99–100% FAIL oan) | **Capsule 3 đoạn** (chest→hips r = min(p90, 0,12H); hips→knee 2 bên r = 0,06H). Ngưỡng giữ WARN > 3% / FAIL > 10% frame lúc động. Khác `GEN_BAS_garment_poke` (skip file 1 mesh): ph46 KHÔNG skip vì capsule giải phẫu thay cho bán kính áo loe |
| 49 COM jerk | WARN 5 / FAIL 10 m/s³ (sai ~10 lần: đi bộ êm ~24–50 m/s³) | **WARN 60 / FAIL 120 m/s³**; **bỏ** hạ cấp INFO khi com_ref (jerk do nhiễu quỹ đạo, không do tỉ lệ khối lượng) |
| 52 | Chạy cả clip Run (v4 Run cadence 274/min → 191% FAIL oan) | **Chỉ clip Walk**. Ngưỡng giữ WARN > 40% / FAIL > 70% |
| 53 vz đáp | 1 ngưỡng cho mọi clip (gait 0,5/1,0 m/s không hợp clip Jump hoạt hình 8 m/s) | **Tách theo loại clip**: Walk/Run WARN 0,5 / FAIL 1,0 m/s; Jump WARN 3,0 / FAIL 6,0 m/s (v = √(2gh): nhảy 0,5 m → 3,1 m/s) |
| 56 toe-out | Gate từng frame | **Gate clip**: chỉ chấm clip có vận tốc COM TB > 0,2 m/s (clip tại chỗ hướng tiến không xác định — LHS −124° là rác). Ngưỡng giữ WARN ngoài 0–15°, FAIL < −10° hoặc > 30° |
| 57 arm-leg phase | Cặp **đối bên** (tay trái – chân phải) + kỳ vọng 180° — sai sinh cơ học | Đổi cặp thành **cùng bên** (tay trái – chân trái) + **unwrap góc** trước xcorr; giữ kỳ vọng 180° + ngưỡng WARN ngoài 150–210°, FAIL ngoài 120–240°. Mocap CMU thật: đối bên 0–14° (cùng pha), cùng bên 173–180° (ngược pha) |
| 58 head | WARN 1,0 / FAIL 1,5 (tỉ số = 1,00 trên 4 file vì đầu gắn cứng theo ngực) | **WARN 1,1 / FAIL 1,6** |
| 05/06/10/13/15/18/19/21/22/27/29/30/37/38/39/44/45/50/54/55/59/60 | — | **Giữ** (21/22/28/29/30: INFO khi chibi — xem H.14.5; 44/45: INFO — chưa có file VRM thật; 50: INFO khi clip tại chỗ; 54: WARN < 60 / FAIL < 40; 55: WARN đường ZMP < 50% khoảng cách 2 chân, FAIL nhảy > 1 bàn chân; 59: Walk WARN ngoài −5..10 / FAIL −15..20, Run WARN 0..20 / FAIL −10..30°; 60: WARN > 20 / FAIL > 40 mm) |

Bổ sung trong lúc gộp (không phải ngưỡng): (a) kiểm tỉ lệ Winter thống nhất — **bỏ cặp
neck→head** (khoảng cách neck→head joint ~4%H là độ dài cổ, không phải kích thước đầu
13%H) và bỏ cặp shoulder→lowerarm (cộng độ dài đòn), chỉ 5 link khớp thật
(upperarm 18,6% / forearm 14,6% / thigh 24,5% / shank 24,6% / foot 15,2%H), cặp kiểu
AB (upperarm→lowerarm); max_dev > 30% → chibi (COM de Leva chỉ tham khảo). (b) 1 bảng
de Leva chung (bản CD đầy đủ nhất, prox đoạn cánh tay trên = upperarm/khớp vai, KHÔNG
phải shoulder/xương đòn). (c) Unit guard: H ngoài [0,5; 3,0] m → thêm INFO
`GEN_PH_unit_guard` (không short-circuit — luật theo góc vẫn chạy). (d) Sửa 4 chuỗi
cause DIAG ghi số ngưỡng cũ (PHYS-31/32 còn nhãn `[CHUA CHOT]`, PHYS-49 ghi `> 5 m/s³`,
PHYS-58 ghi `> 1,0`) cho khớp số đã hiệu chỉnh — chỉ đổi chữ, không đổi status
(kiểm lại bằng probe: 0 diff trên 4 file).

##### H.14.4 — Kiểm chứng đợt 3 (full suite, `--json --images 0`, bằng chứng `~/workspace/.shot-physics-verify/`)

| File | Trước gộp (legacy/mới) | Sau gộp (legacy/mới) | Nhóm PH | Composite PH | Luật cũ đổi status |
|------|------------------------|----------------------|---------|--------------|--------------------|
| boss1 v4_fixed | 90/77 | 90/77 | 58 | 69/100 (35 luật) | 0 |
| boss1 v4_opt_sharp | 89/77 | 89/77 | 57 | 68/100 (34 luật) | 0 |
| boss1 v4_opt_sharp2 | 89/77 | 89/77 | 57 | 68/100 (34 luật) | 0 |
| Hòa Thượng 2 fix4 | 80/69 | 80/68 | 56 | 65/100 (34 luật) | 0 |
| Lệnh Hồ Sung 4-clip | 75/73 | 75/73 | 44 | 56/100 (35 luật) | 0 |

- **0 luật cũ đổi status trên cả 5 file** (so sánh multiset `(id, status)` từng mục,
  kể cả các mục `A.*` lặp theo clip; không mục cũ nào mất hay thêm). FAIL/WARN tổng
  không đổi trên 4 file (v4 9/40, sharp/sharp2 10/39, lhs 21/45); fix4 điểm mới
  69 → 68 là do nhóm PH (56/100) vào trung bình trọng số 0,01 — KHÔNG phải luật cũ
  đổi (0 luật cũ đổi status).
- Nhóm có điểm theo JSON: 39 → **40 nhóm** (PH chấm được trên cả 5 file; F/VR/KF
  vẫn không chấm trên file thường — xem H.1).
- Luật PH nổ trên file mẫu — đã xác minh từng cái (true positive, trừ khi ghi rõ):
  v4_fixed FAIL 7 (ph17 95% tại chỗ — đúng quy ước; ph06 Run bob 5,4 mm — đi cứng
  thật; ph14 −34° — forefoot strike thật; ph07 316 mm — rộng thật; ph23/25 span bay
  — Jump tại chỗ không có flight thật), WARN 8; fix4 FAIL 6 (ph12 DS 59,0% — đi lê
  thật; ph39 −30,7° — cổ chân gập thật; ph52 161% — cadence thật; ph07 477 mm),
  WARN 12; lhs FAIL 9 (ph46 18,8% — áo dài xuyên chân thật lúc mocap chạy;
  ph60 43 mm valgus; ph19 −0,3 mm; ph07 384 mm; ph13 CV 53,6% Run_FBX; ph23/25
  span bay; ph39 −14,2°), WARN 14. ph57 lhs **PASS 173°**
  sau sửa cặp cùng bên (mocap CMU thật). 5 luật thứ cấp → INFO trên cả 5 file
  (hem-only, xem H.14.5).
- False positive đã sửa trong vòng này (không còn nổ như bản đội gửi): ph32 FAIL
  → PASS (power sai khung), ph33 FAIL → WARN (SG5), ph34 FAIL → WARN, ph36 FAIL
  → WARN/PASS, ph41/42/43/47/48 FAIL → INFO (hem cứng), ph49 INFO → WARN (ngưỡng
  đúng), ph57 FAIL → PASS (cặp cùng bên), ph56 FAIL → INFO (gate tốc độ).
- Fix + idempotent (fix4): `rigclaude.py fix` rồi test lại: **80/68 → 81/70**
  (legacy +1, mới +2 so với sau gộp; so với trước gộp 80/69 cũng tăng cả 2),
  FAIL 17 → 15, WARN 33 → 32. Fix lần 2: **81/70 y hệt** (0 luật PH đổi status,
  FAIL/WARN y hệt) — idempotent. Nhóm PH sau fix 56 → 51 (5 luật đổi: ph23 WARN →
  FAIL dV ngang 0,18 → 0,39 m/s — fix làm đổi vận tốc ngang lúc bay tệ hơn, ghi rõ;
  ph06 PASS → WARN Run bob 40,0 mm — đúng ngưỡng biên; ph33 PASS → WARN — đổi khớp
  báo (lowerarm_L 1247 → upperarm_L 985 deg/s, vận tốc đỉnh thật ra GIẢM);
  ph31 PASS → WARN 2,82 Nm/kg; ph40 WARN → PASS 14% — fix cải thiện đối xứng).
  Luật cũ sau fix: FAIL→PASS ở L.slide_L, L.slide_asym, R.seam, R.weight_tiny8,
  Z.slide_asym, Z.weight_asym, Y.forearm_pen_spin, GEN_R2_weight_sym FAIL→WARN —
  đúng việc của lệnh fix.

##### H.14.5 — Giới hạn đã biết (không giấu)

- 5 luật thứ cấp (41/42/43/47/48) chỉ chấm khi có xương phụ thật; file áo váy skin
  cứng theo thân → INFO (không FAIL oan). Smoke test: Fox có đuôi thật — lag 11f WARN.
- PHYS-44/45: chỉ INFO — **chưa có file VRM có springBone + collider thật** để đối
  chiếu đường đo re-sim.
- Họ moment/power (31/32/35/36/40): **chỉ WARN tối đa, không FAIL** — ước tính xếp
  3 xấp xỉ (GRF proxy → phân bổ 2 chân → Newton–Euler + de Leva).
- PHYS-21/22/28/29/30 (+ PHYS-49 đã bỏ hạ cấp): **INFO khi tỉ lệ cơ thể lệch
  Winter > 30%** (chibi/quái) — COM de Leva chỉ tham khảo. fix4 có upperarm thật
  60,1 mm vs forearm 244,8 mm (hằng số cả 76 frame Idle — quirk rig thật, không
  phải lỗi đo) nên cờ com_ref của nó là đúng.
- PHYS-17/51: clip tại chỗ Fr ~ 0 / lệch 95% là **đúng quy ước** (root motion do
  game cộng thêm), không phải lỗi file.
- Unit guard: H ngoài [0,5; 3,0] m → INFO `GEN_PH_unit_guard` (RobotExpressive
  H = 0,00866 m, Fox H = 79,03 m — các luật theo mm/m/s² vô nghĩa ở đó; luật theo
  góc vẫn chạy).
- PHYS-57: cặp cùng bên mới đúng sinh cơ học (mocap CMU thật: cùng bên 173–180°,
  đối bên 0–14°); merge list §2.6 ghi lẫn cặp với kỳ vọng — đã sửa theo ý đồ
  (bắt tay vung cùng pha với chân cùng bên, lỗi monster2).
- Chưa hiệu chỉnh chắc chắn: PHYS-44/45 (không file VRM thật); FAIL Walk/Run của
  PHYS-26 là mở rộng đề xuất (đã kiểm bằng file thật, giữ); bảng ngưỡng theo loại
  clip của PHYS-33/34 dựa trên phân phối 5 file mẫu + CMU (chưa có quần thể lớn).
- 4 false positive đang mở (§3.2 merge list) **KHÔNG chạm** trong vòng này:
  `GEN_3A_forearm_twist`, `GEN_3A_bake_check`, `GEN_AS_com_height_guard`,
  `GEN_AS_root_on_rails` + bug `GEN_3A_forearm_twist`. Lưu ý: PHYS-23 đo trực tiếp
  dV ngang, KHÔNG dùng logic `GEN_AS_root_on_rails` (ghi rõ trong cause của luật).
- Đo trên Tripo: dùng `tripo_rigged_5clips.glb` (clip `Run_FBX` là mocap CMU thật
  retarget, đi tại chỗ — COM travel 0,03 m); file CMU GLB chuyển từ FBX không dùng
  được (skeleton tên chung `bone_0`…`bone_28`, không có vai trò ngữ nghĩa).

##### H.14.6 — Loader trình duyệt vẫn chưa nạp ext4–ext7 (mục mở, không làm trong vòng này)

- Loader Pyodide hiện nạp 5 file `.py` (`rigclaude_test` + ext/ext2/ext3) → trình
  duyệt chạy **39 nhóm/456 luật**; tiêu đề hiển thị 43 nhóm/718 luật là tổng đầy đủ
  khi chạy bằng CPython (cách 2). **Không sửa loader trong vòng này** (mục mở từ
  vòng 658, vẫn chưa làm — cần vòng riêng cập nhật loader + tái sinh bảng chẩn đoán).
- `scripts/diagnosis_rules.json` đã tái sinh đủ **718 luật** (AST, script
  `.phantich-build/expand2/gen_diag_all.py` — đã mở rộng đọc ext4/ext5/ext6/ext7 +
  thêm 60 chuỗi threshold PH) và bảng `DIAG_RULES_ALL` trong `RigPython.html` đủ
  718 entry. **Còn tồn:** 202 luật ext4/5/6 chưa có chuỗi threshold trong gen script
  (threshold để trống trong bảng HTML — không phải hồi quy: trước vòng này bảng chỉ
  có 456 entry, thiếu hẳn 262 luật; 60 luật PH đủ threshold).
- `phân tích.html` + `RigPython.html` + `docs/PHAN-TICH.md` đã cập nhật số hiển thị
  658 → 718, 42 → 43 nhóm, lệnh vẫn 58; ghi chú loader (39 nhóm/456 luật trong
  trình duyệt) đã ghi rõ ở cả 2 HTML + guide mục 0 + PHAN-TICH.md.

#### H.15 — Fix Rounds: lệnh mới `fix-rounds` (59 lệnh, engine v1.1, 2026-12-03, chưa đẩy)

- **Lệnh:** `python3 scripts/rigclaude.py fix-rounds in.glb out.glb [--rounds R1,R4,R5 | --all] [--include-warn] [--keep-regressed R1] [--fps 5] [--report report.md] [--json report.json] [--dry-run]`; `fix-rounds --list` liệt kê 14 vòng. Đếm lại bằng AST: **59 `add_parser`** (58 cũ + 1 mới); `fix-rounds` có 10 cờ + 2 positional. **Không đổi ngưỡng test** — nhưng có 1 sửa duy nhất trong `rigclaude_test.py`: guard mảng rỗng ở `check_geometry` (`G.texel`: `np.percentile` trên mảng `dens` rỗng → `IndexError` khi không có tam giác đo được; nay báo INFO "không đo được", không đổi ngưỡng). `diagnosis_rules.json` không đổi.
- **Engine v1.1:** `scripts/rigclaude_fix_rounds.py` (thuần Python/numpy, chạy được cả CLI lẫn Pyodide): mỗi vòng là 1 `FixRound` với 4 bước đo → sửa → đo lại → báo cáo; snapshot trước mỗi vòng (RAM nếu file ≤ 10 MB, file tạm nếu lớn hơn — quyết Q2); vòng nào vi phạm chuẩn giữ/hoàn lại (luật mục tiêu không cải thiện, hoặc sinh FAIL mới, hoặc nhóm tụt > 5 điểm — so theo khóa `(id, clip)`, 4 false positive đang mở không tính là hồi quy) thì tự hoàn lại phần sửa đó. Thứ tự chạy mặc định: R14 → R13 → R9 → R12 → R4 → R5 → R1 → R2 → R3 → R6 → R7 → R8 → R10 (R11 bất cứ lúc nào). Chi tiết thiết kế + bằng chứng `fix` chung trên HT2 v2.1: xem `docs/FIX-ROUNDS.md`.
- **Sửa v1.1 so với 2A (nguyên nhân gốc 0/14 vòng được giữ, đã chứng minh bằng số):** (1) **dequantize:** engine trước đây không gọi `dequantize_view()` nên file KHR_mesh_quantization bị đo sai chiều cao (65.534 m thay vì ~2 m) — mọi ngưỡng theo H đều sai, `lbs()` trộn ma trận mét với đỉnh int thô; nay dequantize trước khi dùng `SkinMesh` trong `_fix_animation_pass` (cả lệnh `fix` chung được hưởng) và trong `_dequantize()` của fix-rounds (R3/R10/R12/R14). KHÔNG strip `KHR_mesh_quantization` khỏi `extensionsUsed` (NORMAL vẫn BYTE — strip tạo FAIL `S.MESH_PRIMITIVE_ATTRIBUTE_INVALID_TYPE` mới). (2) **`_write_clip` chỉ ghi kênh đổi thật** (xoay > 1e-4 rad, dịch > 1e-6 m): trước đây ghi lại toàn clip 30 fps dù không đổi gì, `anim_bytes` 17,6% → 54,5% làm mọi vòng ghi-clip bị phạt P1 −12 vô cớ. (3) **Miễn trừ nhóm micro:** nhóm có weight 0.01 (`S1/G1/U1/R1/A1/C1/P1`, `S2/G2/U2/R2/A2/C2`, `VR/KF/VH/PH`) được miễn veto "nhóm tụt > 5" (P1 chỉ 4 luật nên 1 flip = 12 điểm); tiêu chí "không sinh FAIL mới" vẫn áp dụng cho mọi luật. (4) **Sửa crash R3** (`UnboundLocalError: 'ln'` — `rig.joints[ln]` ở vế phải phép gán phải là `rig.joints[lk]`). (5) **R1 v2:** làm mượt Gauss σ 2→3, giới hạn tốc độ vai 10°→7°/frame, taper về 0 ở 2 đầu clip khép vòng (5 frame), cân bằng vung vai L/R giữ `M.shoulder_asym` ≤ 19° (chỉ clip procedural; `_FBX` miễn theo định nghĩa test); **sửa bug khôi phục:** frame có vector đẩy ≈ 0 trước đây giữ nguyên xoay thô của collide thay vì khôi phục về pre — làm cân bằng asym và làm mượt vô tác dụng ở những frame đó. (6) **R7 v2:** cửa sổ trộn thích ứng theo độ lệch (lệch/40 mm, kẹp 5..30 frame), loại chuỗi chân khỏi blend, easing smoothstep; **sửa bug vòng lặp bị mất** khi sửa v2 (thân vòng trộn nằm sau `continue` nên không bao giờ chạy, file ra = file vào — `py_compile` không bắt được). (7) **R8 v2:** bỏ bước plant-lại-chân sau làm mượt (plant gây `V.pop_max` 40,9°→49,0° + 4 FAIL mới). (8) `apply_round`: vòng skipped nay đặt `detect_after = detect_before` (trước đây để `{}` hiện None).
- **Trạng thái triển khai thật từng vòng (v1.1, đo riêng từng vòng trên HT2 v2.1, baseline 88/68, fps=5):** R12 **GIỮ** (68→69, không FAIL mới); R7 v2 **GIỮ** (68→69, không FAIL mới; đã sửa bug vòng lặp bị mất khi sửa v2); R1 v2 hoàn lại sau cả 2 bug-fix (chỉ còn `Q.hand_jitter`×2: RMS tay `ToanPhongCuoc_FBX` L 19,8→20,4 mm; σ=5 không cứu được vì jitter thêm vào theo biến thiên lực đẩy, không phải tần số cao); R8 v2 hoàn lại (chỉ làm mượt: `V.pop_max` giữ 40,9° — pop là chuyển động nhanh thật, không phải glitch 1 frame — lại sinh `L.toe_sink` FAIL); R14 hoàn lại (Y +29 nhưng `A.flip@Run` WARN→FAIL ở cả 2 bộ tham số); R13 hoàn lại (weld theo POSITION sập UV seam: `E.uv_overlap` 65→26636, `E.inv_normals` 0→206); R4 hoàn lại (plant đúng H vẫn làm `A.slide` tệ hơn 23,9%→27,6% + 4 FAIL mới, `V.pop_max` 40,9°→51,9°); R5 không tác dụng (hinge lật 0 frame; mục tiêu thật `Z.knee_asym` 33° là lệch gối L/R ở tư thế đứng, không sửa được bằng hinge); R3 hết crash nhưng không luật mục tiêu nào nhúc nhích; R9/R10 không tác dụng (`A.ground` đã PASS, COM đã trong polygon đỡ mọi frame); R2/R6/R11 skipped (không có luật FAIL mục tiêu; R11 rig mitten — không sửa ngón, không bịa xương). R3 một phần như 2A (`H.palm_rest` là bind pose, cần rebind trong Blender). Kết quả `--all` cuối cùng: **88/69 (mục tiêu ≥ 70 KHÔNG ĐẠT, thiếu 1 điểm)** — xem `docs/FIX-ROUNDS.md` §9.4.4.
- **Lệch khỏi thiết kế (ghi rõ):** (1) R14 không thử `weld` trước (lý do ở trên); (2) R12 không tự động gọi `rootextract` cho clip di chuyển thật — `rootextract` là phép biến đổi toàn file, không phải sửa lỗi, chỉ zero-drift clip tại chỗ; (3) báo cáo JSON thêm trường `false_positive_watch` + trạng thái vòng `not_implemented` (thiết kế chỉ có kept/rolled_back/skipped) để báo cáo trung thực vòng chưa làm được; (4) đo cuối cùng dùng fps=5 như đo lại từng vòng (thiết kế §8 Q9 đề xuất fps=30 cho đo cuối — chưa làm, để chặng 3 quyết khi có số thời gian trên điện thoại).
- **Kết quả chạy thử nhanh trên HT2 v2.1:** xem báo cáo JSON trong thư mục làm việc của đội Fix Rounds (không đẩy lên GitHub); đội kiểm chứng chặng 3 đo chính thức.
