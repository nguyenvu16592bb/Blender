# Nạp bài mẫu 45s + 72 clip đã sửa vào studio.html — README-45S-72

Ngày: 2026-12-05. Vòng Blender/studio.html, đội 4/5. KHÔNG đẩy GitHub, KHÔNG giao
file/link cho user. File này chỉ ghi CÁCH NẠP + dữ liệu đã kiểm; việc sửa
`studio.html` thuộc đội tích hợp (xem `../integration/CPMUSE-SPEC.md`).

## 0. GHI RÕ NGUỒN MOTION — ĐỌC TRƯỚC

- **Cả 72 clip + bài 45s đều là PROCEDURAL** (Claude Pro: key pose → IK → nội
  suy; bài 45s nối 30 đoạn bằng NLA crossfade rồi bake). **KHÔNG phải mocap.**
  Không ghi thành mocap ở bất cứ UI, tên clip, manifest hay báo cáo nào.
- **Ngón tay là procedural-overlay** (keyframe từ bảng góc chuẩn tay người thật
  `hand-real-analysis/team-a-anatomy/hand_forms.json`). Không bao giờ ghi
  thành mocap tay. (Nguồn: MANIFEST 45s §0, DESIGN.md §0, SYNTHESIS.md §2.)
- **KHÔNG dùng BVH bài 45s** (`TieuHongQuyen_45s.bvh`): file đủ 1.350 frame /
  31 joints / 96 kênh NHƯNG **lỗi chân hệ thống** — 285 lần chân nhảy >100 mm/
  frame, tệ nhất 844,8 mm tại f765; 635 frame bàn chân >25 cm trong khi hông
  <60 cm. Nguyên nhân: BVH không lưu rest twist, exporter tính rotation theo
  rest twist của rig gộp nhưng importer suy rest twist từ offset theo quy ước
  roll riêng (MANIFEST §6). Chỉ dùng **GLB** (và FBX kèm theo để đối chiếu).

## 1. FILE DÙNG — ĐÃ KIỂM BẰNG CÁCH ĐỌC JSON CHUNK GLB (không cần trình duyệt)

| File | Dung lượng | md5 | Animations đếm được | Xương (skin joints) |
|---|---|---|---|---|
| `claudepro-72tl/fix-mesh/fixed_final.glb` | 7.648.864 B | `a1fc0d2f7eb46fb8492a7cffbba117ab` | **72** | **34** |
| `claudepro-72tl/forms45s/sample-tieu-hong-quyen/TieuHongQuyen_45s.glb` | 2.515.320 B | `6e307b3ff3e678687934443a93ba2b32` | **1** (`TieuHongQuyen_45s`) | **65** |

- Kiểm bằng script: đọc GLB JSON chunk, đếm `animations[]`, lấy duration =
  max accessor `max` của sampler input (đo thật, không tin tên file).
  Kết quả khớp báo cáo gốc: 72 clip / 34 xương; bài 45s = **45,000 s =
  1.350 frame @30fps**, 195 channels.
- File KHÔNG dùng: `TieuHongQuyen_45s.bvh` (lỗi chân, §0);
  `TieuHongQuyen_45s.fbx` (6.769.900 B, md5 `3056e6ad…`) chỉ để đối chiếu khi
  cần tham chiếu đúng (xem §5 lỗi còn tồn); file gộp
  `hoathuongTL_merged_allfixes.fbx` (48.154.396 B, 65 xương, 80 clip) là
  nguồn retarget đã bake sẵn vào bài 45s — không cần nạp lại để phát bài này.
- Lưu ý GLTFLoader r128: trang dùng `three@0.128.0/examples/js/loaders/
  GLTFLoader.js` (studio.html dòng 18). GLB trên là GLB chuẩn (đọc được JSON
  chunk + BIN); việc phát thật trên trình duyệt vẫn cần đội tích hợp kiểm
  (chưa chạy trình duyệt thật trong vòng này — xem §6).

## 2. ĐƯỜNG NẠP — ĐƯỜNG IMPORT DUY NHẤT (audit §6.3)

```
Menu File → Import GLB/GLTF/FBX (studio.html dòng 246/250/254)
  → triggerModelImport (3690) → loadExternal3DFile (3693, onLoaded)
  → GLTFLoader/FBXLoader r128 → importedRoot + importedActions
  → v53RegisterImportedClips (11049) → v53ImportedClips (10996)
  → v53AllClipRows (11172) → Animation Table + dropdown #v56-bar-clip
  → phát bằng THREE.AnimationMixer thật (loadPresetAnimation / v53PlayRowKey /
     v53BlendToClip, mixer — xem panel Hoạt ảnh dòng 1244)
```

- **KHÔNG đi đường procedural:** 102 clip Motion Library dùng chung
  `state.endFrame = 60` @30fps = 2,0 s và evaluator sin/cos
  (`evaluateV5ClipAtFrame` 6544) — không đọc keyframe, không clip nào có
  frame/fps riêng. Bài 45s = 1.350f vượt 22,5 lần; 72 clip có độ dài riêng
  1,3–4,8 s (bảng §3). Muốn phát trong Motion Library phải thêm loại clip
  "keyframed" mới — ngoài phạm vi vòng này; đường import là đủ.
- **Thứ tự nạp:** nạp `fixed_final.glb` TRƯỚC (72 clip), rồi nạp
  `TieuHongQuyen_45s.glb` (1 clip). Mỗi file nạp sẽ `clearActiveCharacters()`
  (onLoaded, dòng ~3696) — model hiển thị là file nạp SAU CÙNG; 72 clip vẫn
  còn trong `v53ImportedClips` nhưng chỉ phát được khi model của nó đang
  load (`v53PlayImported` báo nếu `modelName` khác `state.activeModelName`).
  Muốn phát cả 2 bộ trong cùng phiên thì phát 72 clip trước rồi mới nạp bài
  45s, hoặc đội tích hợp làm thêm nút giữ 2 model (xem SPEC §6).
- **Thời lượng hiển thị:** `v53ImportedClips[key].duration = clip.duration`
  (giây, từ GLTFLoader) và `frames = round(duration × state.fps)` (11049+).
  Không dùng `endFrame` toàn cục cho clip import.

## 3. BẢNG 72 CLIP — ĐO THẬT TỪ GLB (duration = max sampler input; frames @30fps)

Tổng: 72 clip, 3.975 frame, mỗi clip 102 channels (34 xương × 3). Độ dài KHÔNG
đều: ngắn nhất 1,3 s (`41/42_leopard_fist`), dài nhất 4,8 s (`71_xiaohong_2`).

| # | Tên clip | Dài | Frame | Ch. | # | Tên clip | Dài | Frame | Ch. |
|---|---|---|---|---|---|---|---|---|---|
| 01 | `01_salute` | 2.6 s | 78 | 102 | 37 | `37_black_tiger_heart_R` | 1.6 s | 48 | 102 |
| 02 | `02_open_horse` | 2.4 s | 72 | 102 | 38 | `38_black_tiger_heart_L` | 1.6 s | 48 | 102 |
| 03 | `03_horse_punches` | 2.0 s | 60 | 102 | 39 | `39_twin_peaks` | 1.7 s | 51 | 102 |
| 04 | `04_bow_punch_R` | 1.6 s | 48 | 102 | 40 | `40_double_push` | 1.8 s | 54 | 102 |
| 05 | `05_bow_punch_L` | 1.6 s | 48 | 102 | 41 | `41_leopard_fist_R` | 1.3 s | 39 | 102 |
| 06 | `06_bow_palm_R` | 1.6 s | 48 | 102 | 42 | `42_leopard_fist_L` | 1.3 s | 39 | 102 |
| 07 | `07_bow_palm_L` | 1.6 s | 48 | 102 | 43 | `43_dragon_claw_R` | 1.8 s | 54 | 102 |
| 08 | `08_bow_high_punch_R` | 1.6 s | 48 | 102 | 44 | `44_dragon_claw_L` | 1.8 s | 54 | 102 |
| 09 | `09_bow_high_punch_L` | 1.6 s | 48 | 102 | 45 | `45_cat_guard_L` | 2.0 s | 60 | 102 |
| 10 | `10_horse_low_punch_R` | 1.6 s | 48 | 102 | 46 | `46_cat_guard_R` | 2.0 s | 60 | 102 |
| 11 | `11_horse_low_punch_L` | 1.6 s | 48 | 102 | 47 | `47_drop_palm_L` | 2.2 s | 66 | 102 |
| 12 | `12_uppercut_R` | 1.6 s | 48 | 102 | 48 | `48_drop_palm_R` | 2.2 s | 66 | 102 |
| 13 | `13_uppercut_L` | 1.6 s | 48 | 102 | 49 | `49_front_snap_kick_L` | 1.6 s | 48 | 102 |
| 14 | `14_hook_punch_R` | 1.6 s | 48 | 102 | 50 | `50_front_snap_kick_R` | 1.6 s | 48 | 102 |
| 15 | `15_hook_punch_L` | 1.6 s | 48 | 102 | 51 | `51_push_kick_L` | 1.6 s | 48 | 102 |
| 16 | `16_knife_hand_R` | 1.6 s | 48 | 102 | 52 | `52_push_kick_R` | 1.6 s | 48 | 102 |
| 17 | `17_knife_hand_L` | 1.6 s | 48 | 102 | 53 | `53_roundhouse_kick_L` | 1.6 s | 48 | 102 |
| 18 | `18_elbow_R` | 1.6 s | 48 | 102 | 54 | `54_roundhouse_kick_R` | 1.6 s | 48 | 102 |
| 19 | `19_elbow_L` | 1.6 s | 48 | 102 | 55 | `55_side_kick_L` | 1.6 s | 48 | 102 |
| 20 | `20_snake_spear_R` | 1.6 s | 48 | 102 | 56 | `56_side_kick_R` | 1.6 s | 48 | 102 |
| 21 | `21_snake_spear_L` | 1.6 s | 48 | 102 | 57 | `57_hook_kick_L` | 1.6 s | 48 | 102 |
| 22 | `22_upblock_punch_R` | 1.7 s | 51 | 102 | 58 | `58_hook_kick_R` | 1.6 s | 48 | 102 |
| 23 | `23_upblock_punch_L` | 1.7 s | 51 | 102 | 59 | `59_sweep_L` | 2.4 s | 72 | 102 |
| 24 | `24_inner_block_R` | 1.6 s | 48 | 102 | 60 | `60_sweep_R` | 2.4 s | 72 | 102 |
| 25 | `25_inner_block_L` | 1.6 s | 48 | 102 | 61 | `61_knee_strike_L` | 1.5 s | 45 | 102 |
| 26 | `26_outer_block_R` | 1.6 s | 48 | 102 | 62 | `62_knee_strike_R` | 1.5 s | 45 | 102 |
| 27 | `27_outer_block_L` | 1.6 s | 48 | 102 | 63 | `63_high_swing_kick_L` | 1.4 s | 42 | 102 |
| 28 | `28_low_block_R` | 1.6 s | 48 | 102 | 64 | `64_high_swing_kick_R` | 1.4 s | 42 | 102 |
| 29 | `29_low_block_L` | 1.6 s | 48 | 102 | 65 | `65_spin_back_kick_L` | 1.8 s | 54 | 102 |
| 30 | `30_tiger_claw_R` | 1.7 s | 51 | 102 | 66 | `66_spin_back_kick_R` | 1.8 s | 54 | 102 |
| 31 | `31_tiger_claw_L` | 1.7 s | 51 | 102 | 67 | `67_triple_punch` | 1.8 s | 54 | 102 |
| 32 | `32_crane_wings` | 2.4 s | 72 | 102 | 68 | `68_block_punch_kick_R` | 2.5 s | 75 | 102 |
| 33 | `33_crane_beak_L` | 1.8 s | 54 | 102 | 69 | `69_block_punch_kick_L` | 2.5 s | 75 | 102 |
| 34 | `34_crane_beak_R` | 1.8 s | 54 | 102 | 70 | `70_xiaohong_1` | 4.6 s | 138 | 102 |
| 35 | `35_golden_rooster_L` | 2.0 s | 60 | 102 | 71 | `71_xiaohong_2` | 4.8 s | 144 | 102 |
| 36 | `36_golden_rooster_R` | 2.0 s | 60 | 102 | 72 | `72_closing` | 2.6 s | 78 | 102 |

Kết quả sửa của bộ 72 (BAO-CAO-FIX.md, đo trên file này): NẶNG 8 → **0**,
cổ chân 9 → **2**, pop 4 → **3**; xuyên thịt gated trung vị 0,0%,
max-median **2,94%** (thước capsule của suite vẫn báo ~49,1% — thổi phồng,
xem §5); điểm RigClaude legacy/mới 72/68 → **67/64** (giảm do A.flip
26 → 44 clip — tay duỗi hết cỡ lật tam giác nhiều hơn). Tay vẫn mitten (chỉ
ngón trỏ + cái tách riêng): nắm đấm ↔ bàn tay xòe chỉ phân biệt bằng hướng
ngón trỏ.

## 4. BÀI 45S — CẤU TRÚC ĐÃ BAKE SẴN (không cần nối lại trong trang)

- 1 clip duy nhất `TieuHongQuyen_45s`, 45,000 s = **1.350 frame @30fps**,
  195 channels, 65 xương. Frame 1 = đứng thở (không Mã bộ); frame 1350 =
  đứng thở thu thức (không Mã bộ). Đánh từ frame 1.
- Bên trong file đã bake sẵn: **30 đoạn, 29 crossfade × 12 frame**
  (tổng đoạn 1.698f − 348f = 1.350f). Trang chỉ cần phát 1 clip này bằng
  mixer — KHÔNG nối đoạn, KHÔNG áp crossfade runtime cho bài này.
- Crossfade 12f = **400 ms** @30fps. Khi phát NỐI TIẾP các clip 72 (hàng đợi
  phát nối tiếp, panel Hoạt ảnh) thì đặt blend = 400 ms (ô `#v53-blend-ms`
  dòng 1144 / `#v56-blend-ms` dòng 1281, mặc định 300 ms) qua
  `v53BlendToClip(key, 400)` (dòng 11140) để khớp đúng 12f của thiết kế bài.
  Cắt cứng Idle→Walk đã đo lệch 70,7 mm (ghi trong trang dòng 2813) — không
  cắt cứng khi phát nối tiếp.
- Bảng 30 đoạn (MANIFEST §2 — frame là frame trong BÀI, đã bake):

| # | Đoạn (clip nguồn) | Form frame | Tay T / P | Nội dung |
|---|---|---|---|---|
| 1 | Idle | 1–33 | xòe / xòe | Mở đầu: đứng thở, tay buông |
| 2 | 04_bow_punch_R | 22–68 | thủ / nắm | Cung bộ xung quyền P |
| 3 | 05_bow_punch_L | 57–103 | nắm / thủ | Cung bộ xung quyền T |
| 4 | 06_bow_palm_R | 92–138 | thủ / chưởng | Cung bộ đẩy chưởng P |
| 5 | 07_bow_palm_L | 127–173 | chưởng / thủ | Cung bộ đẩy chưởng T |
| 6 | 12_uppercut_R | 162–208 | thủ / nắm | Thượng câu quyền P |
| 7 | 13_uppercut_L | 197–243 | nắm / thủ | Thượng câu quyền T |
| 8 | 14_hook_punch_R | 232–278 | thủ / nắm | Hoành câu quyền P |
| 9 | 15_hook_punch_L | 267–313 | nắm / thủ | Hoành câu quyền T |
| 10 | 16_knife_hand_R | 302–348 | thủ / đao | Thủ đao chém P |
| 11 | 17_knife_hand_L | 337–383 | đao / thủ | Thủ đao chém T |
| 12 | 30_tiger_claw_R | 372–419 | thủ / hổ trảo | Mãnh hổ hạ sơn P |
| 13 | 31_tiger_claw_L | 408–455 | hổ trảo / thủ | Mãnh hổ hạ sơn T |
| 14 | 43_dragon_claw_R | 444–494 | thủ / long trảo | Thanh long xuất thủy P |
| 15 | 44_dragon_claw_L | 483–533 | long trảo / thủ | Thanh long xuất thủy T |
| 16 | 67_triple_punch | 522–571 | nắm / nắm | Tam liên quyền |
| 17 | 40_double_push | 560–609 | chưởng / chưởng | Thôi song chưởng |
| 18 | 39_twin_peaks | 598–645 | nắm / nắm | Song phong quán nhĩ |
| 19 | 70_xiaohong_1 | 634–764 | theo phase* | Tiểu Hồng — khai môn (CHỦ ĐẠO) |
| 20 | 71_xiaohong_2 | 753–889 | theo phase* | Tiểu Hồng — hổ hạc (CHỦ ĐẠO) |
| 21 | 32_crane_wings | 878–942 | phật chưởng / phật chưởng | Bạch hạc lượng xí |
| 22 | 35_golden_rooster_L | 931–985 | thủ / thủ | Kim kê độc lập T |
| 23 | 36_golden_rooster_R | 974–1028 | thủ / thủ | Kim kê độc lập P |
| 24 | 49_front_snap_kick_L | 1017–1062 | nắm / nắm | Đạn thoái T |
| 25 | 50_front_snap_kick_R | 1051–1096 | nắm / nắm | Đạn thoái P |
| 26 | 59_sweep_L | 1085–1149 | thủ / thủ | Tảo thoái T |
| 27 | 61_knee_strike_L | 1138–1179 | nắm / nắm | Tất kích T |
| 28 | 68_block_punch_kick_R | 1168–1235 | thủ / nắm | Gạt–đấm–đá liên hoàn P |
| 29 | 69_block_punch_kick_L | 1224–1291 | nắm / thủ | Gạt–đấm–đá liên hoàn T |
| 30 | 72_closing | 1280–1350 | phật chưởng / phật chưởng | Thu thức: đứng thở |

\* Phase tay trong 70/71 đo từ độ cong ngón trỏ nguồn (MANIFEST §2);
chuyển hình tay 3–8 frame. Hình tay overlay: nắm = Hand_Fist; chưởng/phật
chưởng/xòe = Hand_Extend; thủ = slerp(Extend, Flex, 0,45); hổ trảo =
slerp(Extend, Fist, 0,55); long trảo = slerp(Extend, Fist, 0,65).
137 sự kiện đổi hình tay; 40 xương ngón ghi đè toàn bài.

## 5. CHUẨN HÓA TÊN CLIP — BẮT BUỘC TẠI `v53RegisterImportedClips` (11049)

- Hàm mới trong `studio64-control.js`: `Studio64.normalizeClipName(rawName,
  fallback)` — bỏ prefix theo thứ tự: lấy đoạn sau `|` cuối cùng → bỏ
  `mixamorig:` → bỏ hậu tố `.001`/`.002` của Blender.
- Ví dụ đo thật (test Node 30/30 PASS):
  `Armature.001|Armature.001|04_bow_punch_R` → `04_bow_punch_R`;
  `Armature.001|Scene` → `Scene`; `01_salute` → `01_salute` (giữ nguyên).
- Riêng clip FBX bài 45s có tên `Armature.001|Scene` (range 2–1351, lệch
  1-based chuẩn FBX): sau chuẩn hóa thành `Scene` thì đội tích hợp PHẢI đổi
  tên hiển thị thành `TieuHongQuyen_45s` theo tên file (vì `Scene` không nói
  lên bài gì). Clip GLB bài 45s đã tên đúng `TieuHongQuyen_45s` — không đổi.
- Tên clip trong Animation Table + dropdown `#v56-bar-clip` phải là tên ĐÃ
  chuẩn hóa (không còn prefix dài `Armature.001|…` như audit §6.3 đã nêu).
- Lưu ý: `v53RegisterImportedClips` hiện tách bone từ track name bằng
  `tr.name.split('.')[0]` — với track `mixamorig:LeftArm.quaternion` thì
  bone = `mixamorig:LeftArm` (đúng); với track `Armature.001|…` thì cần
  `Studio64.findBone` đã xử lý prefix (xem SPEC §5).

## 6. LỖI CÒN TỒN — GHI RÕ, KHÔNG GIẤU (đội tích hợp + user cần biết)

1. **BVH bài 45s lỗi chân** (§0) — không dùng để retarget/chuyển động.
   Cần vòng riêng viết lại exporter BVH khớp rest twist của importer.
2. **FBX bài 45s mất màu trên máy user** (MANIFEST §10.1, user báo
   2026-12-05 ~16:22): FBX chứa **0 texture nhúng** (0 Video/Texture object);
   2 texture duy nhất trỏ bằng **đường dẫn tuyệt đối trên máy Muse**
   (`.../work/merged_fixed.fbm/Material_map_0.jpg` + `Material_normalM...`)
   nên trình xem của user không tải được → nhân vật mất màu. Hướng sửa
   (vòng riêng): nhúng texture khi xuất (embed media) hoặc xuất kèm thư mục
   .fbm + đường dẫn tương đối. GLB không bị lỗi này (texture nhúng trong BIN).
3. **GLB tay bị biến dạng khi mở trên máy user** (MANIFEST §10.2, chưa đo
   lại bằng mắt trên trình xem của user): GLB tách verts ở UV seam khi xuất
   (16.370 verts thay vì 16.052) và **LeftHandThumb4 đọc ra 75,1 mm thay vì
   10,0 mm** (giới hạn format GLB với xương lá) + Middle4 phình thừa hưởng
   từ file gộp. Nghi nhất: độ dài xương lá ngón tay sai trong GLB làm tay
   biến dạng khi phát clip. Hướng sửa (vòng riêng): kiểm tay GLB bằng import
   lại + ảnh đối chiếu FBX/GLB cùng frame, sửa exporter GLB cho xương lá
   ngón tay (hoặc bake tư thế ngón về xương cha). FBX là tham chiếu đúng cho
   độ dài xương lá.
4. **Xoắn đùi +80–115°** trong các đoạn 70/71 (f695–697, f765–770, f794–805,
   f837–842, f867–868) và 68/69 (MANIFEST §5.1): lỗi retarget thừa hưởng; đã
   thử detwist → tạo pop biên 133–149°, tệ hơn — đã tắt detwist, giữ PIN
   chân. Đùi khuất dưới vạt áo nên không nhìn thấy khi xem ảnh, nhưng nó làm
   hỏng file BVH (§0).
5. **Pop lớn còn 42** (>60°/frame): vung tay nhanh 60–73°, xoắn đùi 79–105°,
   đá nhanh; pop tại mối nối tệ nhất 53,39° (f1017, LeftLeg).
6. **Chân chìm −29,0 mm tại f1229–1232** (đáp đất cú đá 68→69): 4 frame,
   chưa sửa hết (pin IK không giữ được frame đáp đất đá liên hoàn).
7. **Xuyên thịt còn 7,35–9,91%** ở 9 đoạn đã sửa (dưới 10% nhưng chưa về 0);
   thước thịt gated còn sàn nền 5,54% ở tư thế nghỉ (do áo rộng).
8. **Ngón út nắm tròn 124–126 mm khỏi lòng bàn tay, khe ngón cái P 38,9 mm**
   (lỗi thừa hưởng từ file gộp); **lật mặt (flip) hệ thống 75/80 clip** ở
   file gộp (cần corrective shape key khuỷu/vạt áo — vòng riêng).
9. **Chưa kiểm phát thật trên trình duyệt/điện thoại:** GLB mới chỉ đếm
   animation bằng cách đọc JSON chunk; `GLTFLoader` r128 phát thật + đo
   frame/time trên Pages vẫn cần đội tích hợp kiểm (SPEC §7).

## 7. KIỂM SAU KHI NẠP (đội tích hợp chạy)

- [ ] Nạp `fixed_final.glb`: Animation Table = 102 procedural + **72** import
  = 174 hàng; dropdown `#v56-bar-clip` ≥ 174 option (self-test dòng 10753
  hiện yêu cầu ≥102 — phải cập nhật ngưỡng, xem SPEC §6).
- [ ] Nạp `TieuHongQuyen_45s.glb`: 1 clip, duration 45,0 s, frames 1350;
  phát bằng mixer, frame 1 và 1350 đều đứng thở (không Mã bộ).
- [ ] Tên hiển thị đã chuẩn hóa (không còn `Armature.001|`).
- [ ] Blend nối tiếp 72 clip = 400 ms (12f), không cắt cứng.
- [ ] Đo thước xuyên gated trên clip import (`Studio64.measurePenetrationClip`)
  so với số MANIFEST §4 (9 đoạn đã sửa <10%).
