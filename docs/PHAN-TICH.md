# Phân tích GLB/FBX — Hướng dẫn dùng trang `phân tích.html`

Trang phân tích rig + animation: nạp GLB/FBX → xem trong viewer 3D → đo thật 11 nhóm,
chấm điểm 0–100 → đối chiếu với bộ test Python thật → chụp ảnh frame → quay video webm →
sửa lỗi thật trên bản sao → xuất báo cáo HTML 1 file. Chạy hoàn toàn trong trình duyệt,
không gửi file đi đâu, không cần cài Python (chỉ phần Python mới cần mạng CDN).

> **Tên file có dấu + khoảng trắng đúng như user đặt:** `phân tích.html`.
> Mọi href trong repo dùng URL-encode: `ph%C3%A2n%20t%C3%ADch.html`.

## Mở trang

- Trên điện thoại: mở qua GitHub Pages sau khi đẩy, ví dụ
  `https://nguyenvu16592bb.github.io/Blender/ph%C3%A2n%20t%C3%ADch.html`
  (cần tải lại cứng nếu trình duyệt cache bản cũ).
- Trên máy: `python -m http.server` trong thư mục repo rồi mở
  `http://localhost:8000/ph%C3%A2n%20t%C3%ADch.html`.
- Mở bằng `file://` vẫn chạy được phần JS + viewer, nhưng **không** tải được
  file mẫu (`fetch` tương đối bị chặn) và **không** tải được `scripts/*.py`
  cho phần Python — dùng nút chọn file thủ công thay cho nút mẫu.

## 01 — Nạp file

- Kéo-thả hoặc chọn file `.glb` / `.fbx`.
- GLB: qua `GLTFLoader` r128. File GLB nén meshopt (`EXT_meshopt_compression`,
  gltfpack) được **giải nén tự động trước khi nạp** bằng MeshoptDecoder
  (CDN jsdelivr meshoptimizer@0.25) + dequantize normal BYTE sang float32 +
  tính lại min/max POSITION — cùng logic với `studio.html` v5.2b. Nếu CDN
  không tải được hoặc decode lỗi, trang báo lỗi thật, không báo thành công giả.
- FBX: qua `FBXLoader` r128. FBX 7500+ hoặc FBX nhị phân lạ có thể lỗi —
  trang báo lỗi thật kèm lý do. File FBX không có JSON glTF nên nhóm (a)
  cấu trúc file và nhóm (c) UV báo "không áp dụng".
- Nút "Nạp file mẫu" (3 file, đường dẫn tương đối `../hoathuong2-4clips-work/...`,
  `../lenhhosung-4clips-work/...`, `../hoathuong2-15clips-work/...`):
  GLB mẫu **không copy vào repo** (chỉ đẩy text). Khi mở qua Pages, nút mẫu
  chỉ chạy nếu các thư mục mẫu nằm cạnh repo trên cùng máy chủ — thường thì
  **không chạy được trên Pages**, hãy dùng nút chọn file thủ công.
- Thông tin file hiện ngay: dung lượng, số mesh/verts/tris, xương, clip
  (tên + thời lượng), texture (số ảnh), chiều cao (m).

## 02 — Viewer

Three.js r128, OrbitControls, lưới đất, toggle hiện skeleton / wireframe,
phát clip (play/pause, slider frame, tốc độ 0,25×–2×), chọn clip.
`preserveDrawingBuffer: true` để chụp ảnh đúng frame đang xem.

## 03 — Phân tích tất cả (11 nhóm, điểm 0–100)

Bấm **"Phân tích tất cả (JS)"** — đo thật trên scene/buffer đã nạp, có thanh
tiến trình thật (% + nhóm đang đo + thời gian đã chạy) và nút **Hủy** có tác
dụng thật (dừng giữa các nhóm).

Trọng số: (a) Cấu trúc 12 · (b) Hình học 12 · (c) UV/texture 8 · (d) Rig/skin 12 ·
(e) Animation vỡ hình 18 · (f) Hiệu năng 8 · (g) Tương thích engine 8 · (h) Chuyển động 8 ·
(i) Tư thế 6 · (j) Tải trọng 4 · (k) Hoạt ảnh mở rộng 4 = 100.
Mỗi mục: PASS = 1, WARN = 0,5, FAIL = 0, INFO không tính điểm.

| Nhóm | Đo thật bằng gì | Ngưỡng chính |
|---|---|---|
| (a) Cấu trúc file | Đọc JSON glTF trực tiếp | kênh trùng = FAIL; node rỗng thừa = WARN (chỉ tính node đồng thời: không mesh/skin/camera/con, KHÔNG phải joint của skin nào, KHÔNG được animation channel trỏ tới, KHÔNG nằm trong scene.nodes, KHÔNG phải skin.skeleton; xương cuối là joint thì giữ lại, không tính là rác); tên node/clip trùng; clip ≤ 1 keyframe; key STEP; xương scale ≠ 1; material thừa; texture > 2048px; index 32-bit |
| (b) Hình học/topology | Đọc accessor POSITION/NORMAL/indices thật | tam giác trùng/suy biến = FAIL; non-manifold = FAIL; cạnh hở > 100 = WARN; tam giác mảnh tỉ lệ > 20; normal ngược winding; mảnh bay xa bbox; z-fighting; ACMR (cache 32) > 1,0 = WARN |
| (c) UV/texture | Đọc TEXCOORD_0 + diện tích UV/3D thật | phủ UV < 90% = WARN; UV chồng > 50 cặp = WARN; texel < 8 texel/cm (texture 1024) = WARN; UV lật gương hệ thống (>90% hoặc <10% mặt UV âm mới cảnh báo — ~50% là đảo mirror trái/phải bình thường); normal map thiếu TANGENT |
| (d) Rig/skin | SkinIndex/SkinWeight + vị trí khớp world thật | weight mirror lệch > 0,3; weight nhảy > 0,5 giữa đỉnh kề; tổng weight < 0,9; khớp L/R lệch > 2% chiều cao; khớp cách mặt mesh > 12% chiều cao; gối/khuỷu nghỉ < 170°; xương L/R lệch dài > 5%; thiếu Root |
| (e) Animation vỡ hình | Sample pose thật qua `THREE.AnimationMixer` @15 fps, từng clip từng frame | gối gập ngược; chân trượt khi chạm đất; chân lún < y=0; chân lơ lửng > 5% chiều cao; cổ tay trong bán kính thân 8% chiều cao; jerk > 8 m/s²; pop > 0,35 m/s/frame; trọng tâm lệch > 25% chiều cao; tương quan tay–chân cùng bên dương = vung cùng chiều; bàn chân nghiêng > 25° khi chạm đất; Hips > 75% chiều cao; xương co giãn > 5%; loop đầu–cuối > 5% chiều cao; Idle bob < 5 mm; clip trùng tư thế đầu < 5 mm; prop gắn tay chạm đất |
| (f) Hiệu năng | Dung lượng + verts/tris + texture thật | file > 5 MB = FAIL; GPU ước tính > 256 MB = FAIL; gzip ước tính > 1 MB = WARN; keyframe > 200.000 = WARN |
| (g) Tương thích engine | Tên xương + tris thật | Unity Humanoid đủ 15 xương (chấp nhận cả tên Mixamo LeftUpLeg/LeftLeg/LeftArm); Unreal cần Root; VRChat > 70.000 tris = WARN; Roblox > 20.000 tris/mesh = FAIL |
| (h) Chuyển động | Sample pose thật qua `THREE.AnimationMixer` @15 fps, từng clip | tốc độ góc > 750°/s = FAIL (> 450 WARN); tốc độ bàn chân > 5.000 mm/s = FAIL (> 2.500 WARN); gia tốc góc > 30.000°/s² = FAIL; jerk > 1.000.000°/s³ = FAIL; đối xứng gối L/R > 30° = FAIL; lệch nhịp > 50 bước/phút = FAIL; root motion trôi > 30% frame khi cả 2 chân chạm đất = FAIL |
| (i) Tư thế | Tư thế nghỉ (dừng mọi action) + sample từng clip | gối nghỉ > 25° = FAIL; khuỷu nghỉ > 30° = FAIL; cột sống nghiêng nghỉ > 20° = FAIL; đầu nghiêng nghỉ > 20° = FAIL; vai lệch cao độ > 100 mm = FAIL; trọng tâm nghỉ lệch khỏi đoạn 2 bàn chân > 100 mm = FAIL; cột sống gập > 50° = FAIL |
| (j) Tải trọng | Vị trí trọng tâm (Hips XZ) so với 2 bàn chân, từng frame | chênh tải 2 chân > 50 điểm % = FAIL (> 30 WARN); chân chịu tải tối đa > 85% = FAIL; chỉ số tải gối > 0,75 = FAIL; tấn sâu > 3,0 s = FAIL; sốc đáp (gia tốc Hips khi chạm đất) > 40 m/s² = FAIL; trọng tâm lệch khỏi đế chân > 0,25 × chiều cao = FAIL |
| (k) Hoạt ảnh mở rộng | Sample pose @15 fps, từng clip | loop đầu–cuối > 150 mm = FAIL; clip mở đầu/kết thúc > 3.000 mm/s = FAIL; Idle bob < 5 mm = FAIL (đứng im); clip trùng tư thế đầu + cuối < 20 mm và thời lượng chênh < 20% = FAIL; tốc độ khớp > 15.000 mm/s = FAIL |

### Điểm Python vs điểm JS — đọc sao cho đúng

- **Điểm JS** (Three.js): nhanh, chạy offline, đo trên scene đã nạp. Không có
  raycast khe nách/chân chi tiết như nhóm T Python, không đo giãn/lật bề mặt
  từng tam giác như nhóm A Python.
- **Điểm Python** (nút "Chạy bộ test Python thật"): chạy `rigclaude_test.py`
  thật bằng Pyodide v0.26.4 (copy đúng pattern `RigPython.html`: `loadPyodide`
  → `loadPackage numpy/scipy/pillow/matplotlib` → fetch `scripts/rigclaude.py` +
  `scripts/rigclaude_test.py` + `rigclaude_test_ext.py` + `rigclaude_test_ext2.py` + `rigclaude_test_ext3.py` tương đối → ghi vào Pyodide FS → chạy driver
  từng nhóm S/G/R/A/P/T/H/F/X/L/W/D/M/V/C/U/Q/K/Y/Z/E/N/O/J/B/S1/G1/U1/R1/A1/C1/P1/S2/G2/U2/R2/A2/P2/C2, tiến độ thật theo nhóm).
  Đây là **điểm chuẩn** (43 nhóm, **718 luật**: 347 GEN + 15 BOSS + 31 ext + 45 ext2 + 18 ext3 + 96 ext4 + 71 ext5 + 35 ext6 + 60 ext7), nhưng chậm
  (~5× CPython) và cần mạng CDN (hoặc `?pyodideBase=<bundle local>`).
  Lưu ý: trong trình duyệt, loader Pyodide hiện chỉ nạp 5 file `.py`
  (`rigclaude_test` + ext/ext2/ext3) nên chạy 39 nhóm/456 luật; đủ 43 nhóm/
  718 luật cần chạy bằng CPython hoặc nạp thêm ext4/ext5/ext6/ext7 (xem guide H.14.6).
- Hai điểm khác nhau là **bình thường** — trang hiển thị song song và ghi rõ
  nguồn từng điểm. Nếu Pyodide/CDN không tải được, trang báo rõ và phần JS
  vẫn chạy được.

### Luật chẩn đoán — 718 luật

Mỗi FAIL/WARN đều có chẩn đoán `{rule, cause, fix, priority}` map vào luật thật
trong `scripts/rigclaude_test.py` + `rigclaude_test_ext.py` + `rigclaude_test_ext2.py` + `rigclaude_test_ext3.py` (232 GEN gốc + 15 BOSS + **12 luật mới
`GEN_PT_*` do trang này thêm**: `GEN_PT_ACMR`, `GEN_PT_TEXEL_DENSITY`,
`GEN_PT_UV_MIRROR`, `GEN_PT_PROP_CLEAR`, `GEN_PT_FOOT_TILT`, `GEN_PT_BALANCE`,
`GEN_PT_IDLE_STILL`, `GEN_PT_CLIP_DUP`, `GEN_PT_GPU_MEM`, `GEN_PT_GZIP`,
`GEN_PT_KEY_REDUNDANT`, `GEN_PT_STEP_KEY`) + **40 luật mới `GEN_N/O/J/B_*`
đợt 2** (9 `GEN_N_*` chuyển động, 10 `GEN_O_*` tư thế, 9 `GEN_J_*` tải trọng,
8 `GEN_B_*` hoạt ảnh mở rộng + 4 luật fallback chung `GEN_N`/`GEN_O`/`GEN_J`/`GEN_B`)
+ **87 luật vòng 6** (2 `GEN_*` mới `G.texel_density`/`W.float_run` + 30 luật ext
`GEN_S1/G1/U1/R1/A1/C1/P1_*` + 28 luật ext2 `GEN_S2/G2/U2/R2/A2/P2/C2_*` + 18 luật
ext3 thật trong file `rigclaude_test_ext3.py` của Claude Pro + 9 luật axis-foundry
`GEN_S_rig_structure`/`GEN_G_mesh_quality`/`GEN_R_bone_dominance`/`GEN_R_bone_coverage`/
`GEN_R_sym_influence`/`GEN_R_weight_quality`/`GEN_R_humanoid_chain`/`GEN_P_vertex_count`/
`GEN_C2_platform_bones`)
+ **70 luật vòng 7** (13 `GEN_*` blender-skills: root/armature/constraint/weight/roll/mirror/loop pop-kink-dip/profile + 57 luật Khronos glTF-Validator: 40 `GEN_*` nhóm S/G/R + 1 `GEN_U1_image_npot` + 16 `GEN_S2_glb_*` container; chi tiết bảng đối chiếu 170 mã xem Phụ lục H trong `docs/RIGCLAUDE-TEST-GUIDE.md`).
Đếm lại bằng AST: `DIAG_RULES` 347 + `BOSS_RULES` 15 + `DIAG_RULES_EXT` 31 +
`DIAG_RULES_EXT2` 45 + `DIAG_RULES_EXT3` 18 = **456** — vượt mục tiêu 304 luật
152 luật (mục tiêu tổng do user giữ lại từ tin nhắn 06:02; ext3 thật chỉ đóng góp
18 luật, con số 304 KHÔNG phải số luật của riêng ext3).

### Công thức tải trọng (nhóm j / J)

Mô hình đơn giản, ghi rõ để kiểm lại được — không bịa vật lý phức tạp:

- Tải mỗi chân ≈ tỉ lệ nghịch khoảng cách ngang từ trọng tâm (Hips XZ) tới bàn chân:
  `share_L = d_R / (d_L + d_R)`, `d` = khoảng cách XZ Hips → bàn chân. Trọng tâm càng gần
  chân nào thì chân đó chịu càng nhiều; chênh tải = `|share_L − share_R| × 100` điểm %.
- Chỉ số tải khớp (gối/khuỷu/hông) = share chân × sin(góc gập khớp).
- Sốc đáp ≈ gia tốc dọc Hips khi chân vừa chạm đất (frame chân chuyển từ lơ lửng → chạm đất).
- Gập hông dùng proxy góc đùi so với thẳng đứng xuống (mẫu 15 fps không có chest).

### 03b — Auto Gen AI (tự sinh ca kiểm tra theo đúng model đang mở)

Nút **"Auto Gen AI"** (mục 03b, theo mẫu mục 08 "Auto Test Pro Gen AI" của
`RigPython.html`): tự sinh bộ kiểm tra rig/animation RIÊNG cho file đang mở
theo đúng số đo thật của file đó — mỗi xương × 1 ca (độ dài xương qua khoảng
cách tới xương cha + có key animation không + số đỉnh ảnh hưởng), mỗi clip × 8 ca
(từ số đo chuyển động/tư thế/tải trọng/hoạt ảnh của clip đó), mỗi vùng mesh × 1 ca.
Số ca ghi rõ theo file thật (ví dụ fix4: 33 xương + 4 clip × 8 + vùng mesh).
Chạy toàn bộ bằng nút **"Chạy tất cả ca Auto Gen"** (thanh tiến trình thật +
nút Hủy), chẩn đoán rule-based theo số đo (map vào luật `GEN_N/O/J/B_*` thật),
cho bật/tắt từng ca (checkbox — chỉ lọc hiển thị và xuất báo cáo), xuất báo
cáo JSON/HTML.

> **Rule-based theo số đo, chạy hoàn toàn trong trình duyệt, KHÔNG gọi API AI,
> KHÔNG cần key.** Các ca Auto Gen bao phủ 3 chủ đề mới: chuyển động (nhóm h/N),
> tư thế (nhóm i/O), tải trọng (nhóm j/J) + hoạt ảnh mở rộng (nhóm k/B).
>
> Nút **"Xuất GLB đã sửa" / "Xuất FBX"** cũng có trong panel này (cùng trạng
> thái file đã sửa với mục 06 và 07 — xem §06(c)): sửa lỗi theo gợi ý của ca
> Auto Gen xong thì xuất ngay tại đây, không cần cuộn về mục 06.

## 04 — Chụp ảnh frame

- Chọn clip + frame (slider, nhập số, nút prev/next) → **"Chụp frame này"**
  (`canvas.toDataURL`, render đúng frame đó) → hiện ảnh ngay trong trang →
  tải PNG.
- **Chụp loạt**: mỗi N frame 1 ảnh (mặc định 10 frame, tối đa 12 ảnh/clip) →
  lưới ảnh → tải từng ảnh hoặc tải tất cả (lần lượt, cách nhau 400 ms).
- **So sánh trước/sau**: chọn 2 ảnh đã chụp → ghost overlay (ảnh 2 mờ 50%
  chồng lên ảnh 1) hoặc ảnh cạnh nhau → tải ảnh đã ghép.

## 05 — Quay video animation

`MediaRecorder` quay canvas khi phát clip (webm; kiểm
`MediaRecorder.isTypeSupported`, thử vp9 → vp8 → webm mặc định). Chọn độ phân
giải quay 480p/720p, nút Bắt đầu/Dừng, hiện thời lượng + dung lượng sau quay,
tải video `.webm`. **Video chỉ để xem lại, không phải FBX** — muốn file `.fbx`
phải xuất lại từ Blender.

## 06 — Sửa lỗi

### (a) Sửa được trong trình duyệt — sửa thật trên BẢN SAO (file gốc không động)

| Lỗi | Sửa thật như thế nào |
|---|---|
| Kênh animation trùng | Bỏ kênh trùng khỏi JSON glTF bản sao (giữ kênh cuối) + bỏ track trùng trong clip THREE |
| Node rỗng thừa | Bỏ node rỗng thừa (định nghĩa an toàn) khỏi JSON bản sao + gỡ node tương ứng khỏi scene, remap chỉ số |
| Material không dùng | Bỏ material thừa + remap index, bản sao |
| Normal lật | `computeVertexNormals()` lại cho mesh trong scene |
| Giật / rung keyframe | Trung bình trượt 3 điểm trên values của track |
| Loop không khép | Copy frame đầu sang frame cuối mọi track |
| Chân lún / lơ lửng | Nâng key Hips Y khi chân lún/lơ lửng (sửa thô — kiểm bằng mắt sau khi đo lại) |

Sau sửa: **tải GLB đã sửa** (`GLTFExporter` r128, binary) + **đo lại điểm
trước/sau** — trang hiện bảng so sánh điểm JS trước → sau. File xuất ra được hậu xử lý: khôi phục tên xương gốc có ':' (GLTFLoader r128 đã strip), gỡ node 'Scene' thừa, gộp accessor thời gian animation trùng nhau (396 → 4 cái dùng chung), xuất ở tư thế nghỉ (bind pose). Điểm trước sửa được ghi ở mọi nút sửa (lẻ + 'Sửa hết'), không riêng nút 'Sửa hết'.

### (c) Xuất file đã sửa — GLB / FBX (dùng chung một trạng thái)

Nút xuất có ở **3 chỗ, dùng chung một trạng thái file đã sửa**
(`state.fixedBlob` / `state.fixedName` / `state.fixedApplied` — bytes GLB mới
nhất trong bộ nhớ, cập nhật sau mỗi lần sửa, kể cả sửa theo gợi ý Auto Gen AI):
**(a)** mục 06 cạnh nút sửa, **(b)** panel Auto Gen AI mục 03b,
**(c)** mục 07 cạnh các nút xuất báo cáo. Nút nào bấm cũng xuất đúng bản mới
nhất (sau lần sửa/kiểm lại cuối cùng), không dùng bản cũ. Cạnh mỗi nút hiện
tên file + kích thước + điểm JS trước → sau.

- **Xuất GLB đã sửa** — tải file `<tên>_fixed_pt.glb` thật (xuất lại từ scene
  bằng `GLTFExporter`, kiểm magic `glTF` + size > 0 trước khi báo thành công; file xuất ra được hậu xử lý như mô tả ở §06(a) — khôi phục tên ':', gỡ node Scene thừa, gộp accessor, xuất ở tư thế nghỉ).
  Chưa sửa lỗi nào thì nút hiện rõ "Chưa có file đã sửa — hãy sửa ít nhất 1 lỗi
  trước (mục 06)"; bấm lúc này chỉ hiện hướng dẫn, KHÔNG tải file gốc gắn tên
  `_fixed` gây hiểu lầm. Hậu tố `_fixed_pt` (khác `_fixed.glb` của
  `rigclaude.py fix` / `RigPython.html` — xem dưới) để phân biệt file xuất qua
  GLTFExporter trong trình duyệt với file sửa bằng Python thật.
- **Xuất FBX** — mở modal với 2 phần:
  - **(A) FBX chuẩn (khuyên dùng)** — đường duy nhất cho file FBX nhập được
    thật: modal hiện câu lệnh chính xác
    `python3 rigclaude.py fbx <tên GLB đã sửa> <tên>.fbx` (FBX 7400 qua
    Blender 5.1.2, xem `docs/FBX-EXPORT.md`) + nút Copy lệnh + nút "Tải GLB đã
    sửa" (gửi kèm) + hướng dẫn "Gửi file cho Muse chạy hộ"
    (`RigPython.html` — mục 10). Ghi chú `--blender <đường dẫn Blender 5.1>`
    chỉ cần khi Blender không ở PATH.
  - **(B) FBX ASCII nhanh trong trình duyệt — ĐÃ BỎ, không làm nút này.**
    Lý do ghi rõ bằng nhãn đỏ trong modal: trình duyệt không có writer FBX
    thật; writer `v52BuildFBXAsciiFull` trong `studio.html` gắn chặt với cấu
    trúc scene của studio, và bản thân nó chưa từng được kiểm nhập bằng
    Blender/Mixamo thật — chỉ kiểm cấu trúc — nên không đưa vào đây làm nút
    xuất. Không có nút FBX giả nào trong trang.
- **Nhật ký xuất:** mỗi lần xuất ghi 1 mục {tên file, định dạng
  (`GLB` / `FBX-lệnh`), kích thước, điểm lúc xuất, lệnh `fbx` đã dùng} vào
  báo cáo HTML (mục "File đã xuất") + báo cáo JSON (key `exports`) + cột
  "Đã xuất" trong lịch sử localStorage (mục 07). Nạp file mới thì trạng thái
  xuất reset (file cũ không còn là "mới nhất"), nhưng lịch sử cũ vẫn giữ
  trường `exports` của nó.

### (b) Sửa không được trong trình duyệt — sinh lệnh `rigclaude.py` thật

Bấm nút "Sinh lệnh rigclaude.py" ở từng lỗi: trang sinh đúng lệnh kèm tên file
thật, ví dụ `python3 rigclaude.py fix file.glb file_fixed.glb`,
`meshfix`, `optimize --tex 1024`, `posfix --apply`, `loopfix --apply`,
`armfix`, `gait`, `smooth --apply`. Copy lệnh rồi chạy trên máy có Python,
hoặc gửi file GLB cho Muse chạy hộ (xem `RigPython.html` — mục 10).

**Fix Rounds — sửa theo từng vòng chuyên biệt (CLI, 2026-12-03, engine v1.1, chưa đẩy):**
lệnh mới `python3 rigclaude.py fix-rounds in.glb out.glb [--rounds R1,R4,R5 | --all]`
(xem `docs/FIX-ROUNDS.md`): mỗi vòng chỉ sửa 1 loại lỗi, đo lại bằng bộ test
đầy đủ sau mỗi vòng, vòng nào sinh FAIL mới hoặc làm nhóm tụt > 5 điểm thì
tự hoàn lại vòng đó. `--list` liệt kê 14 vòng; `--dry-run` chỉ đo + báo vòng
nào sẽ chạy. Khác `fix` chung ở chỗ `fix` sửa một lượt tất cả, không kiểm hồi
quy. V1.1 sửa nguyên nhân gốc khiến 0/14 vòng được giữ ở 2A: dequantize file
KHR_mesh_quantization trước khi sửa (trước đây đo sai chiều cao 65.534 m),
`_write_clip` chỉ ghi kênh đổi thật (hết phạt P1 −12 vô cớ), miễn veto tụt
nhóm cho nhóm micro (weight 0.01), sửa crash R3 + guard `IndexError` ở
`G.texel`. Trên HT2 v2.1 (baseline 88/68), `--all` cuối: **88/69 — mục tiêu
≥ 70 KHÔNG ĐẠT, thiếu 1 điểm** (R12 + R7 giữ được nhưng cải thiện chồng lấn
nhau; R1 bị chặn bởi `Q.hand_jitter` 20,4 mm). R4/R5/R8/R13/R14 hoàn lại có
lý do, R3/R9/R10 không tác dụng, R11 mitten không sửa ngón — xem bảng thật
ở `docs/FIX-ROUNDS.md` §9.4. UI checkbox từng vòng trong
`RigPython.html` do đội UI làm riêng (đang làm song song) — trang
`phân tích.html` này chỉ chẩn đoán, không thêm UI sửa ở đây.

## 07 — Báo cáo + lịch sử

- **Xuất báo cáo HTML**: 1 file duy nhất, mở offline được, CSS inline: điểm
  tổng + điểm nhóm, bảng lỗi đầy đủ, ảnh frame đã chụp (nhúng base64, tối đa
  6 ảnh đầu), lệnh sửa đã dùng, bảng trước/sau.
- **Xuất báo cáo JSON** (nút "Tải báo cáo JSON"): đúng format `rigclaude_test.py`
  `to_json` — keys: `file, score, score_legacy, score_new, fails, warns,
  group_scores, diagnosis_rules, diagnosis_coverage, meta, items, clips`
  (mỗi item có `diagnosis` {rule, cause, fix, priority}); thêm trường `python`
  chứa điểm/items Python nếu đã chạy bộ test Python.
- **Xuất báo cáo HTML của Python** (nút "Tải báo cáo HTML (Python)"): HTML 1 file
  do `rigclaude_test.py --html` sinh ra (cùng nội dung như chạy trên server),
  chỉ bật sau khi chạy bộ test Python xong trong trang.
- **Tải script/luật** (mục 07): nút tải `scripts/rigclaude.py` +
  `scripts/rigclaude_test.py` (fetch đường dẫn tương đối — mở bằng `file://`
  bị chặn, dùng qua HTTP/Pages) và nút tải bảng luật `scripts/diagnosis_rules.json`
  (718 luật: 347 GEN + 15 BOSS + 31 ext + 45 ext2 + 18 ext3 + 96 ext4 + 71 ext5 + 35 ext6 + 60 ext7, sinh bằng AST từ các file `scripts/rigclaude_test*.py`).
- **Lịch sử**: lưu vào localStorage (tên file, ngày, điểm JS, điểm Python,
  số lỗi) — xem/xóa trong trang. Mở bằng `file://` có thể bị chặn localStorage.
  Bảng lịch sử có thêm cột **"Đã xuất"** (tên file + số lần xuất — xem §06(c));
  mục lịch sử cũ không có trường này hiện "—".

## Vòng 7 — Đối chiếu 3 bộ kiểm thử ngoài + optimize/FBX

- **axis-foundry v0.3.0** (MIT, github.com/lastmanupinc-hub/AXIS-Foundry, 38 luật): gộp 9 luật viết lại trên GLB — `GEN_R_bone_dominance` (>90% đỉnh), `GEN_R_bone_coverage` (≥20% xương có ảnh hưởng), `GEN_R_sym_influence` (>5:1 theo số đỉnh), `GEN_P_vertex_count` (0→FAIL, >500k→WARN), `GEN_G_mesh_quality` (grade A–F), `GEN_R_weight_quality` (grade A–F, 5 điểm con), `GEN_C2_platform_bones` (Unity/Unreal/Godot ≥17 xương, Roblox ≥6 + humanoid bắt buộc 20), `GEN_S_rig_structure` (đúng 1 root), `GEN_R_humanoid_chain` (20 xương + chuỗi phân cấp). KHÔNG gộp 7 luật provenance (kiểm hệ thống contract riêng, không phải kiểm file GLB). Kết quả chạy thử: fix4/LHS mesh_quality grade D → WARN (0,584/0,594); boss1 platform/chain FAIL vì thiếu Spine2 (19/20 — theo chuẩn AXIS; Unity thực tế chỉ cần Spine+Chest).
- **EL4CTEO/blender-skills** (MIT, github.com/EL4CTEO/blender-skills, Blender 5.3): gộp 13 luật + lệnh `stress` (6 pose cực đoan f10/f20/f30/f40/f50) + cờ `--profile` (game/render/print/roblox) + ngưỡng qa_check.py (mặt suy biến <1e-10, cạnh 0 <1e-7, đỉnh trùng 1e-5, >300 xương deform → WARN). Kết quả chạy thử: LHS loop Idle_FBX pop 41 xương (3,66°), Run_FBX pop 41 xương (95,55°) — clip KHÔNG khép vòng, Hips lệch 32,42° ở điểm nối; roll_mirror WARN 4 cặp (đùi phải lệch ~32°); root_origin WARN (fix4 59,4 mm, LHS 112,0 mm).
- **Khronos glTF-Validator** (Apache-2.0, github.com/KhronosGroup/glTF-Validator, Dart): gộp 57 luật từ **170 mã thật đếm từ `lib/src/errors.dart`** (DataError 33, IoError 1, SchemaError 16, SemanticError 53, LinkError 51, GlbError 16) — tin nói 171/SemanticError 54 là SAI; catalog chỉ liệt kê 142/170. Ngưỡng đúng của họ: Vec3 0.00674, Vec4 0.00769, tổng weight 2e-7/xương (hằng 0.0039216 chỉ khai báo, không dùng). Đính chính: `ACCESSOR_INVALID_IBM` là hàng cuối ma trận = (0,0,0,1), không phải det≈0; `ACCESSOR_MIN/MAX_MISMATCH` không được phát ra trong bản validator này (luật mình dùng dung sai 1e-6 tương đối). Validator chính thức (`@gltf-transform/cli validate` 4.5.1): cả 3 file mẫu **0 error** (boss1: 1 warning tangent tự sinh; fix4/LHS: warning tangent + NODE_SKINNED_MESH_NON_ROOT, info NODE_EMPTY).
- **Optimize/fix theo công thức GLB Claude Pro:** KHR_mesh_quantization BẬT mặc định, nén đỉnh 56 → 24 B/đỉnh (đo thật fix4 52,0 → 21,0 B/đỉnh, 1,61 → 0,83 MB −48%), `--tex N`, `--drop-clip <tên>`, `--symmetrize` mặc định TẮT. Fix chỉ làm lại skin weights. **Hồi quy đã bắt:** `fix` làm hỏng loop (Idle 0° → 10,71°, Run 0° → 64,67°) — chạy `loopfix --apply` sau `fix` rồi mới `optimize`. **FBX:** Claude Pro chưa từng xuất FBX thành công — chuẩn FBX là của mình, xem `docs/FBX-EXPORT.md` (Blender 5.1.2, FBX 7400, validate-fbx HỢP LỆ).

## Liên kết 2 chiều

- `studio.html` (header, cạnh link RigPython) → `phân tích.html`
- `RigPython.html` (nav) → `phân tích.html`
- `rigclaude.html` (nav) → `phân tích.html`
- `phân tích.html` (header) → cả 3 trang trên + `docs/PHAN-TICH.md`.

## Giới hạn đã biết

1. Điểm JS không thay thế điểm Python (xem bảng trên).
2. FBX 7500+ hoặc FBX nhị phân lạ có thể không nạp được qua FBXLoader r128.
3. Video .webm chỉ để xem lại, không phải FBX.
4. GLB đã sửa xuất bằng GLTFExporter r128 — kiểm lại bằng Blender trước khi
   dùng làm file chính.
5. Sửa "khóa chân chạm đất" trong trình duyệt là sửa thô trên key Hips —
   sửa triệt để cần `rigclaude.py fix` (plant + ground) trên máy.
6. Chưa kiểm trên trình duyệt thật / điện thoại thật trong vòng build này —
   cần vòng kiểm chứng Playwright + test trên TECNO SPARK 20.
7. Ước tính gzip ở nhóm (f) là ước tính (BIN ~35% + JSON nén thêm), không phải
   gzip thật — muốn số thật: nén file bằng gzip trên máy rồi đo.
8. Mục "texture nền quá sáng/tối" ở nhóm (c) báo INFO "chưa đo pixel" — trang JS
   không decode pixel texture; độ sáng thật đo bằng Pillow khi chạy Python.
