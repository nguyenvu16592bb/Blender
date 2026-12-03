# Fix Rounds — sửa theo vòng chuyên biệt như AI

> **Tài liệu thiết kế — CHẶNG 1 (kiểm kê + thiết kế). Không phải code.**
> Repo: `nguyenvu16592bb/Blender` · Thư mục làm việc: `~/workspace/Blender`
> Bộ test đối chiếu: `scripts/rigclaude_test.py` + `rigclaude_test_ext.py` … `rigclaude_test_ext7.py`
> — **718 luật / 43 nhóm** (`scripts/diagnosis_rules.json`: `total: 718`).
> Ngày viết: 2026-12-03. Trạng thái: **chưa triển khai, chưa đẩy GitHub.**

## 0. Tóm tắt

Lệnh `fix` chung hiện tại sửa "một lượt tất cả": rebuild toàn bộ skin weights +
`fix_structure` + `fix_animation` (plant + ground + hinge + collide, collide 3 lượt).
Trên file mẫu Hòa Thượng 2 4-clip v2.1, `fix` chung cải thiện được tay xuyên thân
(nhóm Y 0 → 70) nhưng đồng thời sinh hồi quy nặng: gối gập ngược 0° → 180°,
`V.pop_max` 40,9° → 74,0°, nhóm D 68 → 40, H 30 → 18 (§2, số đếm lại từ JSON).

**Fix Rounds** thay "một lượt tất cả" bằng **nhiều vòng chuyên biệt, mỗi vòng = 1 loại lỗi**,
mỗi vòng chạy đúng 4 bước như AI làm tay:

```
đo (chỉ luật mục tiêu) → sửa (chỉ chạm lỗi mục tiêu) → đo lại (toàn bộ 718 luật)
→ báo cáo + HOÀN LẠI vòng đó nếu gây hồi quy
```

Nguyên tắc bất biến:

1. **Một vòng chỉ chạm đúng lỗi mục tiêu.** Không rebuild skin weights trong vòng
   animation; không sửa mọi khớp khi chỉ 1 khớp lỗi.
2. **Mọi vòng đều đo lại bằng bộ test đầy đủ sau khi sửa.** Không có vòng nào
   được "tin" là đúng chỉ vì thước đo riêng của nó PASS.
3. **Hồi quy → hoàn lại vòng đó, giữ các vòng khác.** Ngưỡng hồi quy mặc định:
   bất kỳ nhóm nào tụt **> 5 điểm**, hoặc sinh **FAIL mới** ở luật kề
   (luật cùng nhóm hoặc cùng khớp/clip với luật mục tiêu) → hoàn lại.
4. **Không sửa ngưỡng test, không sửa 4 false positive đang mở** (§6).
   Vòng sửa chỉ ĐỌC ngưỡng từ bộ test.
5. **Chạy được trên trình duyệt điện thoại** (Pyodide trong `RigPython.html`),
   không chỉ CLI. Mọi lần chạy lâu đều có % tiến độ + bước hiện tại + thời gian
   đã chạy/ETA + nút Hủy (theo chuẩn chung của dự án).

---

## 1. Kiểm kê lệnh sửa hiện có trong `scripts/rigclaude.py`

### 1.1 Xác minh số lệnh

- `python3 scripts/rigclaude.py --help` liệt kê **58 lệnh** (khớp con số 58 đã ghi).
- Đếm bằng AST: **58 `add_parser`** trong `main()` (dòng 5777–5909).
- Phân loại: **19 lệnh ghi file** (sửa/tạo file) + **39 lệnh chỉ đo/báo cáo**
  (không ghi file đã sửa; xem bảng 1.3).

### 1.2 Lệnh `fix` chung làm gì thật (dispatch ở `main`, ~dòng 5917)

```
fix = fix_weights(mode=rebuild, smooth=6, power=4.0, locks, exclude)
      [+ symmetrize_weights nếu --symmetrize]
      [+ fix_structure + fix_animation(plant, ground, hinge) nếu không --weights-only / --no-anim-fix]
```

Các thành phần:

| Thành phần | Hàm | Sửa gì | Cờ tắt |
|---|---|---|---|
| Skin weights | `fix_weights()` (dòng 796) | Làm lại **toàn bộ** JOINTS_0/WEIGHTS_0: hàn seam, tính lại weight theo khoảng cách geodesic (`w ∝ 1/(d_geo + ½·d_euclid)^power`), khóa vùng `--lock`, làm mượt, top-4 + chuẩn hóa Σw=1. KHÔNG động mesh/UV/texture/animation | `--weights-only` (chỉ làm bước này, bỏ 2 bước dưới) |
| Cấu trúc | `fix_structure()` (dòng 983) | Bỏ kênh animation trùng, chuẩn hóa quaternion (+ chống lật dấu), khóa kênh translation xương co/giãn > 1% về translation nghỉ, đưa mesh skin lên gốc scene, sửa normal lật, bỏ node rỗng thừa (`_drop_empty_nodes`) | (chạy cùng `--weights-only` = tắt) |
| Animation | `fix_animation()` (dòng 1158) → `_fix_animation_pass()` (dòng 1262) | 4 bước trong 1 lượt: **ground** (nâng hông khi thân xuyên dưới mặt đất nghỉ), **plant** (khóa bàn chân đang chạm đất ở clip đứng tại chỗ; clip di chuyển chỉ chặn lún), **hinge** (gối/khuỷu gập ngược → lật sang đúng phía, giữ vị trí bàn chân/bàn tay), **collide** (cẳng tay/bàn tay lún vào thân → đẩy bàn tay ra theo normal bề mặt thân rồi giải lại IK 2 xương giải tích, định lý cos). Collide chạy thêm tối đa 3 lượt (`collide_passes=3`). Sau collide, `_blend_loop_close()` trộn mượt khung cuối về khung đầu **chỉ với clip vốn đã khép kín** | `--no-anim-fix`, `--no-plant`, `--no-hinge`, `--no-ground` |

**Giới hạn đã biết của `fix` chung (đọc code + đo thật §2):**

- Không có công tắc nào tách riêng từng bước collide/plant/ground/hinge theo
  **loại lỗi** — chỉ tắt được cả bước. Muốn sửa riêng tay xuyên thân thì vẫn
  phải chạy cả plant + hinge (và ngược lại).
- `fix_weights` rebuild **mọi** weight mỗi lần chạy, kể cả khi chỉ cần sửa
  animation. Đây là nguồn hồi quy `A.strain` / `A.flip` ở §2
  (ToanPhongCuoc: strain 8,7% → 25,2%, flip 5,0% → 13,3%).
- `symmetrize` mặc định TẮT (đúng — help ghi rõ: làm đối xứng weight khiến mesh
  biến dạng nặng hơn khi model không thật sự đối xứng).
- Không chạy `rigclaude_test` trước/sau, không có cơ chế hoàn lại.
- Không sửa: cổ tay xoắn, hướng lòng bàn tay, key tay mới, pop chuyển clip,
  COM/ZMP, ngón tay, vải xuyên thân (xem §1.4).

### 1.3 Bảng kiểm kê toàn bộ 58 lệnh

Loại: **S** = ghi file đã sửa/tạo file · **Đ** = chỉ đo/báo cáo (không sửa file).
"Có kiểm hồi quy?" = lệnh có tự đo lại sau khi sửa không (chỉ tính đo lại
**đúng thước của nó**; không lệnh nào chạy toàn bộ 718 luật sau khi sửa).

| # | Lệnh | Loại | Hàm chính (dòng) | Sửa / đo gì | Đo bằng luật test nào (id cụ thể) | Có kiểm hồi quy? | Giới hạn đã biết / ghi chú |
|---|---|---|---|---|---|---|---|
| 1 | `analyze` | Đ | `analyze()` (652) | Phân tích skin/animation/cấu trúc, in báo cáo | — (tự đo, không map luật) | — | Chỉ đo |
| 2 | `fix` | S | `fix_weights` + `fix_structure` + `fix_animation` | Xem §1.2 | Toàn bộ gián tiếp (không chạy test) | **Không** | Nguồn hồi quy chính, xem §2 |
| 3 | `optimize` | S | `optimize()` (1665) + `reduce_keys()` (1618) | Bỏ key thừa (Douglas–Peucker, tol xoay 0,1°), downscale texture (`--tex` 1024), JPEG q85, lượng tử hóa KHR_mesh_quantization (56→24 B/đỉnh), `--drop-clip` | Nhóm P (hiệu năng) | Không | Bỏ key có thể xóa chính xác các chỉnh sửa nhỏ của vòng sửa — **chạy optimize sau cùng, không xen giữa các vòng** |
| 4 | `fbx` | S | `export_fbx()` (1830) | Xuất FBX qua Blender nền | Nhóm F | Không | **Cần Blender thật** — không chạy trong Pyodide/trình duyệt |
| 5 | `all` | S | dispatch `main` | analyze + fix + optimize + fbx | — | Không | Chỉ là chuỗi 4 lệnh trên; `--no-fbx`, `--skip-fix` |
| 6 | `diff` | Đ | `cmd_diff()` (1913) | So 2 GLB: xương/clip/texture/kích thước/điểm test | — | — | Chỉ đo |
| 7 | `clean` | S | `cmd_clean()` (1960) | Xóa node/material/texture/animation không dùng, gộp material trùng | Nhóm S (cấu trúc) | Không | Sửa cấu trúc, không sửa animation |
| 8 | `split` | S | `cmd_split()` (2103) | Tách từng clip thành 1 GLB riêng | — | Không | Tiện ích, không phải sửa lỗi |
| 9 | `merge` | S | `cmd_merge()` (2138) | Gộp clip từ nhiều GLB (cùng skeleton) | — | Không | Tiện ích |
| 10 | `rename` | S | `cmd_rename()` (2228) | Đổi tên xương Mixamo↔Humanoid | Nhóm K | Không | Tiện ích |
| 11 | `rescale` | S | `cmd_rescale()` (2253) | Đổi chiều cao về đúng mét | `U.hips_rest_y` | Không | Tiện ích |
| 12 | `recenter` | S | `cmd_recenter()` (2321) | Đưa gốc về y=0 + giữa 2 chân | `U.ground_rest` | Không | Tiện ích |
| 13 | `mirror` | S | `cmd_mirror()` (2419) | Lật animation L↔R, thêm clip `*_Mirror` | Nhóm Z | Không | Sinh clip mới, không sửa lỗi |
| 14 | `lod` | S | `cmd_lod()` (2603) | Sinh 3 mức LOD 100%/50%/25% | Nhóm P | Không | Tiện ích |
| 15 | `validate-fbx` | Đ | `cmd_validate_fbx()` (2749) | Kiểm FBX binary nghiêm ngặt | Nhóm F | — | Thuần Python, không cần Blender |
| 16 | `thumb` | S | `cmd_thumb()` (2882) | Render ảnh xem trước bằng Blender nền | — | — | **Cần Blender thật** |
| 17 | `report` | Đ | `cmd_report()` (2912) | Báo cáo analyze + điểm test | Toàn bộ 718 luật | — | Chỉ đo |
| 18 | `legfix` | S* | `cmd_legfix()` (3168) | Đo chân từng clip/bên; `--apply` chạy fix rồi đo lại | `A.slide`, `A.ground`, `A.hyper`, `L.*`, `Z.*` | Chỉ đo lại **trượt chân** (tổng slide L/R), không chạy test đầy đủ | *`--apply` chạy **toàn bộ** `fix_structure` + `fix_animation` (plant+ground+hinge+collide), KHÔNG phải chỉ sửa chân — tên lệnh gây hiểu lầm; vòng R4/R5 phải tách riêng từng bước này |
| 19 | `legcompare` | Đ | `cmd_legcompare()` (3210) | So 2 chân L/R (1 file hoặc 2 file) | `Z.*`, `L.*` | — | Chỉ đo |
| 20 | `footslide` | Đ | `cmd_footslide()` (3257) | Đo trượt chân từng clip × bên (chỉ khi bàn chân chạm đất) | `A.slide`, `W.slide_loco` | — | **Chỉ đo, không có `--apply`** |
| 21 | `footplant` | Đ | `cmd_footplant()` (3273) | Đo chân chạm đất / chìm / lơ lửng | `A.ground`, `L.ankle_*` | — | **Chỉ đo** |
| 22 | `gait` | Đ | `cmd_gait()` (3308) | Đo dáng đi: sải, nhịp, đối xứng, hông bob | Nhóm W, `GEN_PH_*` (gait) | — | Chỉ đo |
| 23 | `symmetry` | Đ | `cmd_symmetry()` (3348) | Đo đối xứng toàn thân (nghỉ + từng clip) | `L.rest_sym`, `Z.*`, `GEN_R2_*` | — | Chỉ đo |
| 24 | `pose-diff` | Đ | `cmd_posediff()` (3391) | So 2 tư thế | — | — | Chỉ đo |
| 25 | `batch-test` | Đ | `cmd_batchtest()` (3426) | Chạy `rigclaude_test` hàng loạt nhiều file | Toàn bộ 718 luật | — | Chỉ đo; **đây là khung đo lại mà engine vòng sửa sẽ dùng lại** |
| 26 | `clipstats` | Đ | `cmd_clipstats()` (3448) | Thống kê từng clip | Nhóm A/L/W | — | Chỉ đo |
| 27 | `bonelen` | Đ | `cmd_bonelen()` (3467) | Đo xương co/giãn so với nghỉ | `X.bone.*`, `A.strain` | — | Chỉ đo |
| 28 | `armfix` | S* | `cmd_armfix()` (3634) | Đo tay từng clip/bên; `--apply` chạy fix rồi đo lại | `H.*`, `M.*`, `Y.*` | Chỉ đo lại khuỷu ngược + xoắn cổ tay, không chạy test đầy đủ | *Giống `legfix`: `--apply` chạy **toàn bộ** `fix_animation`, không sửa riêng tay. Docstring tự ghi: "fix_animation không sinh key tay mới" — tay đơ (0 key Hand) **không sửa được bằng lệnh này** |
| 29 | `armcompare` | Đ | `cmd_armcompare()` (3670) | So 2 tay L/R | `M.*`, `H.*` | — | Chỉ đo |
| 30 | `wrist` | Đ | `cmd_wrist()` (3690) | Đo cổ tay: biên độ xoắn + số key xoay Hand (0 key = tay đơ). Ngưỡng: travel > 0,5 m + twist_range < 5° = FAIL (đơ), < 15° = WARN | `H.wrist_twist`, `M.*` | — | **Chỉ đo, không sửa** — không có logic gỡ xoắn cổ tay ở đâu trong file |
| 31 | `elbow` | Đ | `cmd_elbow()` (3714) | Đo khuỷu: gập max/min, biên độ, gập ngược, lệch ngang | `H.elbow`, `GEN_3A_elbow_hinge`, `D.knee_offaxis_max` (tương tự chân) | — | **Chỉ đo** |
| 32 | `shoulder` | Đ | `cmd_shoulder()` (3731) | Đo vai: góc vung + tốc độ tay | `M.*`, `N.joint_speed_max` | — | **Chỉ đo** |
| 33 | `jointtravel` | Đ | `cmd_jointtravel()` (3746) | Đo quãng di chuyển từng khớp × clip (khớp đơ = đi < 0,05 m) | `M.hand_travel_min`, `X.*` | — | Chỉ đo |
| 34 | `interp` | Đ | `cmd_interp()` (3775) | Đo interpolation giật: pop/jerk góc lớn nhất | `V.pop_max`, `V.jerk_max`, `Q.jitter_peak` | — | **Chỉ đo** (bản đo của R8) |
| 35 | `clipdiff` | Đ | `cmd_clipdiff()` (3809) | So 2 clip: lệch vị trí khớp khi chuyển clip (pop); `--all` = mọi cặp liên tiếp | `C.pop_max`, `C.pop_hip`, `C.pop_wrist` | — | **Chỉ đo** (bản đo của R7) |
| 36 | `smooth` | S* | `cmd_smooth()` (3901) | Làm mượt interpolation: trung bình trượt (cửa sổ `--window` 3) trên key xoay, đo pop/jerk trước/sau | `V.pop_max`, `V.jerk_max`, `V.pop_joint_count`, `Q.jitter_peak` | **Có — đo lại pop/jerk trước/sau trên cùng thước** (mẫu cho vòng R8) | *Áp cho **mọi** sampler xoay, kể cả bàn chân đã plant → có thể sinh lại trượt chân; không có bước plant lại sau khi mượt. Chỉ xoay, không động translation/plant |
| 37 | `secondary` | Đ | `cmd_secondary()` (3947) | Đo secondary: jitter cấp frame tay/chân, overshoot sau khi vai dừng, lag tay–vai, lag hông–ngực | `Q.hand_jitter`, `Q.hand_lag`, `Q.overshoot`, `Q.hip_chest_lag`, `Q.foot_jitter` | — | **Chỉ đo** — không có logic thêm secondary motion ở đâu trong file |
| 38 | `retarget-check` | Đ | `cmd_retargetcheck()` (4072) | Kiểm map xương trước retarget (Mixamo/CMU) | Nhóm K | — | Chỉ đo |
| 39 | `posfix` | S* | `cmd_posfix()` (4108) | Phát hiện + sửa lỗi position: Hips lệch đơn vị ×100, lật ngược, chìm đất | `U.hips_rest_y`, `U.hips_range`, `U.ground_rest`, `U.up_axis` | Không (chỉ in cờ) | *`--apply` **chỉ** chia 100 translation Hips khi phát hiện ×100. Các cờ lật ngược / chìm đất **phát hiện được nhưng không sửa** (không có code sửa cho 2 cờ này). Ngưỡng cờ: Hips nghỉ y/H ngoài 0,20–0,80; Hips range/H > 1,5; mesh thấp nhất < −0,05·H; AABB sâu Z > 1,5× cao Y |
| 40 | `export-report` | Đ | `cmd_exportreport()` (4170) | Báo cáo tổng hợp nhiều file (điểm test + so sánh) | Toàn bộ 718 luật | — | Chỉ đo |
| 41 | `compare-rig` | Đ | `cmd_comparerig()` (4204) | So 2 rig: xương thêm/bớt, chiều cao, tư thế nghỉ, tập clip | Nhóm K/S | — | Chỉ đo |
| 42 | `weight-map` | Đ | `cmd_weightmap()` (4234) | Bản đồ weight theo vùng (đỉnh chiếm ưu thế, đỉnh 0 weight) | Nhóm R | — | Chỉ đo |
| 43 | `fix-report` | Đ | `cmd_fixreport()` (4273) | Đề xuất sửa theo P0/P1/P2 (chạy `rigclaude_test` fps=5, gom chẩn đoán theo ưu tiên) | Toàn bộ 718 luật | — | Chỉ đo; **đây là điểm vào gợi ý vòng cho người dùng** — engine vòng sửa nên dùng lại thứ tự P0→P1→P2 này để gợi ý vòng nào chạy trước |
| 44 | `loopfix` | S* | `cmd_loopfix()` (4309) | Đo + sửa loop discontinuity: nối F frame cuối (`--frames` 5) về tư thế đầu clip (slerp xoay / lerp dịch) | `U.loop_close`, nhóm B (loop) | **Có — đo lại lệch đầu-cuối (mm) trên file mới** | *Chỉ xét clip khớp `LOOP_RE2` (Idle/Walk/Run…); ngưỡng PASS < 10 mm, WARN < 50 mm. Chỉ sửa khi lệch ≥ 10 mm. Không kiểm pop/jerk sau khi nối — nối vòng có thể sinh pop ở mối nối (vòng R6 phải kiểm `V.*`) |
| 45 | `keyframes` | Đ | `cmd_keyframes()` (4369) | Thống kê keyframe: mật độ, key thừa, timestamp trùng | `V.key_density`, `GEN_A1_key_density` | — | Chỉ đo |
| 46 | `rootmotion` | Đ | `cmd_rootmotion()` (4404) | Đo root motion: Hips đi, dịch ròng, trôi (net/travel), tốc độ max, bob, tiến dọc | `U.root_drift`, nhóm N | — | **Chỉ đo** (bản đo của R12) |
| 47 | `rootextract` | S | `cmd_rootextract()` (5645) + `_rootextract_apply_clip()` (5547) | Tách root motion ra root bone: Hips XZ → root, Hips chỉ giữ Y + xoay (hỗ trợ CUBICSPLINE, giữ chuyển động root cũ nếu có) | `U.root_drift` (đo Hips; sau tách drift chuyển sang root) | Không | **Đây là phép biến đổi, không phải sửa lỗi**: drift không biến mất mà chuyển sang root bone — đúng với clip di chuyển thật, sai nếu dùng cho clip tại chỗ. Bằng chứng: file fix4 sau rootextract giữ nguyên điểm 80/69 |
| 48 | `armpen` | Đ | `cmd_armpen()` (4471) | Đo tay xuyên thân từng clip × bên: mật độ đỉnh thân trong cầu 100 mm quanh cổ tay (/1000), tỉ lệ frame xuyên, cẳng tay min, yaw hông. Ngưỡng FAIL mật độ ≥ 25/1000, WARN ≥ 15/1000; frame xuyên = mật độ > 20/1000 | `Y.arm_pen_L`, `Y.arm_pen_R`, `Y.arm_pen_frames`, `Y.arm_pen_spin`, `Y.forearm_pen_spin` | — | **Chỉ đo, không có `--apply`** (bản đo của R1). Mẫu 5 fps, tối đa 3000 đỉnh thân |
| 49 | `legasym` | Đ | `cmd_legasym()` (4517) | So chân L/R: gối/cổ chân/nhấc/trượt từng clip + weight skin + dài xương lúc nghỉ | `Z.knee_asym`, `Z.lift_asym`, `Z.slide_asym`, `Z.weight_asym`, `Z.leg_bonelen_LR` | — | **Chỉ đo** (bản đo của R5). Số đo thật file 4 clip: ToanPhongCuoc gối L 124,1° vs R 92,8°; trượt L 0,586 m vs R 0,015 m |
| 50 | `meshcheck` | Đ | `cmd_meshcheck()` (4987) | Kiểm mesh: đỉnh trùng/mặt trùng/non-manifold/lỗ hở/winding/tự cắt/UV/aspect/texel | Nhóm E (`E.*`, `GEN_E_*`) | — | Chỉ đo (bản đo của R13) |
| 51 | `meshfix` | S | `cmd_meshfix()` (5055) | Sửa mesh **trên BẢN SAO** (từ chối `out == inp`): hàn đỉnh trùng (`weld_ids`, eps = 1e-5 × cao), xóa mặt suy biến/trùng, tính lại normal (area-weighted) | Nhóm E | **Có — đo `mesh_stats` trước/sau** (verts/tris/dup/islands/nonmanifold/winding) | Bỏ qua primitive có morph target hoặc không phải tam giác; file đã lượng tử hóa sẽ bị giải lượng tử về float32 (file to hơn). **Rủi ro UV seam**: hàn theo POSITION, attribute lấy từ đỉnh đại diện đầu tiên — mesh có UV seam dày có thể hỏng UV (chỉ an toàn cho mesh không có UV seam dày; xem R13) |
| 52 | `mesh-report` | Đ | `cmd_meshreport()` (5162) | Báo cáo mesh tổng hợp nhiều file | Nhóm E | — | Chỉ đo |
| 53 | `motion` | Đ | `cmd_motion()` (5363) | Đo chuyển động/tư thế/tải trọng + hoạt ảnh mở rộng (nhóm N/O/J/B) | Nhóm N/O/J/B | — | Chỉ đo |
| 54 | `bonename` | Đ | `cmd_bonename()` (5382) | Đo tên xương/kênh animation/bind (ext3: S3+R3) | Nhóm K, `GEN_*_bonename` | — | Chỉ đo |
| 55 | `loopseam` | Đ | `cmd_loopseam()` (5397) | Đo khựng nối vòng lặp (ext3: `A.loop_acc`) | `A.loop_acc`, nhóm B | — | Chỉ đo (bản đo phụ của R6) |
| 56 | `toescrape` | Đ | `cmd_toescrape()` (5414) | Đo mũi chân quét đất + đi khập khiễng (ext3: `A.toe_drag`, `A.limp`) | `A.toe_drag`, `A.limp`, nhóm W | — | Chỉ đo (bản đo phụ của R4) |
| 57 | `propclear` | Đ | `cmd_propclear()` (5450) | Đo prop-clearance: vật cầm tay cắm đất / xuyên thân (ext2) | Nhóm C2, `GEN_*_prop*` | — | Chỉ đo; **không có vòng sửa prop** trong thiết kế này (cần biết vật nào là prop — xem §6) |
| 58 | `stress` | Đ | `cmd_stress()` (5233) | 6 pose cực đoan QA_Stress + đo biến dạng mesh (viết lại bằng FK trên GLB, ngưỡng giãn TB > 5% WARN / > 10% FAIL…) | Nhóm D, `GEN_3A_*` (stress) | — | Chỉ đo; **thuần Python/numpy, KHÔNG cần Blender** (script gốc chỉ tạo pose để xem bằng mắt; ngưỡng số là của dự án) |

### 1.4 Kết luận kiểm kê — cái đã có vs cái còn thiếu

**Đã có logic sửa dùng lại được:**

| Logic có sẵn | Hàm | Vòng dùng lại |
|---|---|---|
| Collide tay xuyên thân (đẩy tay theo normal thân + IK 2 xương) | `_fix_animation_pass(collide=True)` — chỉ phần collide | R1 |
| Plant chân + ground (khóa bàn chân, nâng hông) | `_fix_animation_pass(plant=True, ground=True)` — chỉ từng phần | R4, R9 |
| Hinge gối/khuỷu (lật khớp ngược về đúng phía) | `_fix_animation_pass(hinge=True)` — chỉ phần hinge | R5 |
| Nối vòng lặp | `cmd_loopfix` + `_blend_loop_close()` | R6 |
| Làm mượt key xoay | `cmd_smooth` (trung bình trượt, cửa sổ N) | R8 |
| Hàn đỉnh / sửa mesh | `cmd_meshfix` | R13 |
| Làm lại skin weights | `fix_weights` (rebuild/weld) | R14 |
| Tách root motion | `cmd_rootextract` | R12 (chỉ khi clip di chuyển thật) |
| Đo mọi thứ cần đo | `wrist`, `elbow`, `shoulder`, `armpen`, `legasym`, `footslide`, `footplant`, `interp`, `clipdiff`, `secondary`, `rootmotion`, `loopseam`, `toescrape`, `meshcheck`, `fix-report` | Mọi vòng (bước đo) |
| Chạy test hàng loạt + báo cáo P0/P1/P2 | `cmd_batchtest`, `cmd_fixreport` | Engine (bước đo lại + gợi ý thứ tự) |

**Chưa có logic sửa nào (phải viết mới ở chặng 2, hoặc ghi rõ không làm được):**

- **Gỡ xoắn cổ tay** (`wrist` chỉ đo; `fix_animation` không động tới twist của
  Hand — collide chỉ đổi vị trí bàn tay qua IK 2 xương, không xoay Hand quanh
  trục cẳng tay). → R2 viết mới.
- **Hướng lòng bàn tay / thêm key tay** (`armfix` tự ghi "không sinh key tay mới").
  → R3 viết mới (thêm key Hand / làm mượt có chọn lọc).
- **Pop chuyển clip** (`clipdiff` chỉ đo; không lệnh nào trộn 2 clip).
  → R7 viết mới.
- **COM/ZMP / cân bằng** (không lệnh nào động tới COM ngoài `fix_animation`
  ground nâng hông). → R10 viết mới, phạm vi hẹp (xem §3, R10).
- **Ngón tay** (không lệnh nào động tới xương ngón; `K.fingers` chỉ báo
  "không có xương ngón"). → R11 chỉ là cổng kiểm + báo cáo, không sửa bừa.
- **Vải/áo xuyên thân** (`GEN_PH_garment_pen_time`, `GEN_BAS_garment_poke`):
  cần mô phỏng vải — không có logic nào. → Không có vòng; ghi rõ giới hạn.
- **Không lệnh sửa nào có kiểm hồi quy toàn bộ test + hoàn lại.**
  Đây chính là cái engine vòng sửa phải thêm.

**Hai bẫy thiết kế rút ra từ code:**

1. `legfix --apply` / `armfix --apply` chạy **toàn bộ** `fix_animation`,
   không phải sửa riêng chân/tay. Vòng chuyên biệt **không được dùng lại
   nguyên xi** 2 lệnh này làm bước sửa — phải tách `_fix_animation_pass`
   thành từng bước collide / plant / ground / hinge gọi riêng (hàm này đã nhận
   4 cờ `plant/ground/hinge/collide` riêng, nên tách được mà không viết lại
   thuật toán).
2. `smooth` làm mượt **mọi** sampler xoay. Vòng R8 phải làm mượt **có chọn lọc
   theo khớp** (chỉ khớp có pop/jerk FAIL) rồi plant lại chân, nếu không sẽ
   sinh lại trượt chân như `fix` chung đã sinh (xem §2: `GEN_3A_foot_contact`
   PASS → WARN, slide median max 18 → 129 mm/s).

---

## 2. Bằng chứng: `fix` chung trên Hòa Thượng 2 4-clip v2.1

Nguồn: `~/workspace/.shot-ht2v21-fix/before.json` (file gốc
`hoathuong2_4clips_v2_1.glb`, 840.880 B) và `after.json` (file sau `fix`,
`hoathuong2_4clips_v2_1_fixed.glb`, 1.016.844 B). Mỗi file 746 mục đo
(718 luật; 1 mục có thể lặp theo clip). File 4 clip: Idle, Run,
ToanPhongCuoc_FBX, Walk; 34 khớp; cao 1,9978 m.

### 2.1 Điểm tổng thể

| | Trước | Sau `fix` | Đổi |
|---|---|---|---|
| Điểm cũ (S/G/R/A/P) | 87 | 87 | 0 |
| Điểm mới (43 nhóm, có trọng số) | 68 | 70 | **+2** |
| FAIL | 77 | 70 | −7 |
| WARN | 74 | 81 | +7 |
| PASS | 421 | 422 | +1 |

### 2.2 Đếm lại từng mục (khóa `(id, clip)`)

> **Lưu ý về số đếm.** Bản tóm tắt trước đây ghi "22 sửa được, 15 FAIL mới".
> Đếm lại chặt chẽ từ JSON theo khóa `(id, clip)` cho kết quả khác — chênh lệch
> do cách đếm (có tính FAIL→WARN là "sửa được" không; có tính WARN mới không)
> và do **10 id đổi clip gán giữa 2 lần chạy** (vd `Y.arm_pen_R`: clip `Run` →
> `''`; `H.hand_body`: `ToanPhongCuoc_FBX` → `Run`). Thiết kế vòng sửa phải
> dùng khóa `(id, clip)` và báo riêng các id đổi clip, không so bằng `id` trần.

| | Số mục |
|---|---|
| Cải thiện bất kỳ bước nào (FAIL→WARN, WARN→PASS, FAIL→PASS) | **25** |
| Về PASS hẳn (FAIL/WARN → PASS) | **14** |
| Tệ đi bất kỳ bước nào (PASS→WARN, WARN→FAIL, PASS→FAIL) | **20** (không tính 1 mục INFO→PASS là đổi trạng thái đo, không phải hồi quy) |
| Thành FAIL mới (PASS/WARN → FAIL) | **11** |
| Còn FAIL cả trước lẫn sau | 55 |

**14 mục về PASS hẳn:** `A.ground` (ToanPhongCuoc), `A.slide` (ToanPhongCuoc),
`B.joint_speed_human`, `GEN_3A_effector_pop`, `GEN_AS_ballistics`,
`GEN_AS_com_height_guard`, `GEN_AS_ground_pen`, `GEN_PH_flight_horiz_momentum`,
`GEN_R_mirror_weight`, `GEN_R_orphan_groups`, `J.com_out`, `J.load_shift`,
`Y.arm_pen_frames`, `Z.lift_asym` (ToanPhongCuoc).

**11 FAIL mới:** `A.flip` (Run), `A.hyper` (ToanPhongCuoc), `D.foot_rom_R`,
`D.leg_pen_R` (ToanPhongCuoc), `GEN_PH_garment_pen_time` (ToanPhongCuoc),
`H.knee`, `X.bone.foot_R`, `X.bone.upperleg_L`, `X.bone.upperleg_R`,
`X.clip.ToanPhongCuoc_FBX.hyper`, `Z.knee_flex_L` (ToanPhongCuoc).

**9 WARN mới (PASS → WARN):** `A.flip` (Idle), `A.strain` (Idle, Walk),
`D.knee_flex_max`, `GEN_3A_foot_contact`, `GEN_A2_pose_extreme`,
`GEN_R1_influence_avg`, `X.bone.lowerleg_L`, `X.bone.lowerleg_R`.

### 2.3 Điểm từng nhóm (chỉ nhóm đổi)

| Nhóm | Trước | Sau | Đổi | Đọc |
|---|---|---|---|---|
| Y — Tay xuyên thân khi xoay/đá | 0 | 70 | **+70** | Mục tiêu chính của `fix` chung: đạt |
| Z — Biến dạng chân trái (L/R) | 30 | 69 | **+39** | Đạt (nhấc chân đối xứng) |
| J — Tải trọng | 46 | 89 | **+43** | Đạt |
| Q — Secondary motion | 22 | 38 | +16 | Cải thiện |
| B — Hoạt ảnh mở rộng | 50 | 63 | +13 | Cải thiện |
| N — Chuyển động | 31 | 38 | +7 | Cải thiện |
| O — Tư thế | 79 | 82 | +3 | Cải thiện |
| R — Rig/skin | 97 | 99 | +2 | Cải thiện |
| PH — Vật lý chuyển động | 54 | 55 | +1 | Gần như không đổi |
| A — (nhóm A) | 78 | 77 | −1 | Gần như không đổi |
| R1 — Rig mở rộng (ext1) | 100 | 88 | **−12** | Hồi quy |
| X — Auto Test Pro Gen | 62 | 50 | **−12** | Hồi quy |
| H — Tay/chân | 30 | 18 | **−12** | Hồi quy |
| A2 — Animation mở rộng (ext2) | 83 | 67 | **−16** | Hồi quy |
| D — Biến dạng chi dưới | 68 | 40 | **−28** | Hồi quy nặng nhất |

### 2.4 Số đo từng clip (trước → sau)

| Clip | penetration (tay↔thân) | pop (°/frame) | foot_slide | ground | strain | flip | hinge_offaxis |
|---|---|---|---|---|---|---|---|
| Idle | 32,8% → 7,1% | 0,3 → 0,3 | 0 → 0 | 0,03% → 0,38% | 1,07% → 3,77% | 0,39% → 2,24% | 3,6° → 3,6° |
| Run | 32,8% → 15,8% | 7,5 → 7,5 | — | 0,07% → 0,55% | 4,11% → 6,83% | 1,36% → 3,59% | 14,9° → 14,9° |
| ToanPhongCuoc_FBX | 57,8% → 36,6% | 52,9 → 59,0 | 0,239 → **0,0** | 4,02% → **0,0%** | 8,74% → **25,18%** | 5,04% → **13,27%** | 34,4° → 34,4° |
| Walk | 34,7% → 15,4% | 4,7 → 4,7 | — | 0,27% → 0,94% | 2,67% → 4,94% | 1,14% → 2,44% | 4,5° → 4,5° |

### 2.5 Hồi quy nghiêm trọng nhất — đầu vào thiết kế vòng

| Hồi quy | Số đo | Nghi là do bước nào của `fix` | Bài học cho vòng |
|---|---|---|---|
| Gối gập ngược 180° | `A.hyper` (ToanPhongCuoc) 0° → **180°**; `H.knee` PASS → FAIL 0° → 180°; `Z.knee_flex_L` 123,8° → 180,0°; `X.clip.ToanPhongCuoc_FBX.hyper` PASS → FAIL | Bước **hinge** lật khớp quá đà (lật đúng phía nhưng không kẹp biên độ) | R5: hinge phải kẹp góc sau lật trong khoảng sinh lý, đo lại `A.hyper`/`H.knee` ngay trong vòng; vượt ngưỡng → hoàn lại |
| Xoắn mắt cá 357° | `L.ankle_twist_L` 60,9° → **357,0°**; `L.ankle_twist_R` 62,1° → **359,6°** (vẫn FAIL nhưng tệ gấp ~6 lần) | Plant/IK chân làm lệch trục cổ chân | R4: sau plant phải đo lại `L.ankle_twist_*`; xoắn tăng → hoàn lại |
| Pop tệ hơn | `V.pop_max` **40,9° → 74,0°**; `V.jerk_max` 40,7° → 69,9° (vẫn FAIL; chi tiết ghi RightForeArm 52°/frame cả trước lẫn sau — giá trị max đổi do khớp khác tệ lên) | Collide xoay vai/cánh tay trong 1–2 frame ở đoạn vung nhanh (xem thêm vụ Tăng Nhân: xoay vai 20–25° trong 1–2 frame sinh `M.hand_speed_max` FAIL) | R1: collide phải giới hạn tốc độ góc/frame + làm mượt sau collide; `V.pop_max` là luật kề bắt buộc của R1 |
| Strain/flip tăng toàn clip | ToanPhongCuoc strain 8,7% → 25,2%, flip 5,0% → 13,3%; Idle/Walk/Run đều tăng | **`fix_weights` rebuild** toàn bộ weight | Vòng animation **không rebuild weights**; chỉ R14 được động tới weights, và R14 phải đo lại `A.strain`/`A.flip`/`R.*` |
| Chân xuyên / ROM chân | `D.leg_pen_R` WARN → FAIL (2,0% → 6,6%); `D.foot_rom_R` 1,25× → 3,00×; `X.bone.upperleg_L/R` PASS → FAIL (0,61×/0,66× → 1,50×/1,48×) | Hinge + plant đổi tư thế chân quá mạnh | R5/R4: luật kề nhóm D/X là cổng hoàn lại bắt buộc |
| Vải xuyên thân | `GEN_PH_garment_pen_time` (ToanPhongCuoc) PASS → FAIL (1,6% → 12,1% frame lúc động) | Tay/chân bị đẩy ra chạm áo dài | Không có vòng nào sửa vải — ghi rõ giới hạn (§5.4) |
| Tay xuyên thân còn FAIL | `A.penetration` Run 15,8%, ToanPhongCuoc 36,6%, Walk 15,4% (đỡ hơn nhưng vẫn FAIL); `X.clip.*.handpen` vẫn FAIL cả 4 clip (Idle 11,8%, Run 12,0%, Walk 11,7%, ToanPhongCuoc 6,0%) | Collide 3 lượt chưa đủ / thước Y và thước X đo khác nhau (Y đo mật độ đỉnh thân quanh cổ tay; X đo tỉ lệ frame tay xuyên theo bề mặt) | R1 phải đo bằng **cả 2 thước** (Y + X.clip.*.handpen) và thước bề mặt độc lập như vụ Tăng Nhân/Không Kiến, không chỉ thước Y |

**Kết luận §2:** `fix` chung đạt mục tiêu hẹp (Y +70, Z +39, J +43) với giá
20 mục tệ đi / 11 FAIL mới / 2 nhóm tụt > 10 điểm. Một vòng chuyên biệt đạt
chuẩn phải: giữ được phần đạt của `fix` chung (Y/Z/J) **và** không sinh bất kỳ
FAIL mới nào trong 11 mục trên — đó là bài kiểm chấp nhận ở §7.

---

## 3. Thiết kế 14 vòng chuyên biệt

### 3.1 Bảng tổng quan

Thứ tự trong bảng là **thứ tự chạy mặc định đề xuất** (vòng tĩnh trước, vòng
animation sau, vòng làm mượt sau vòng đổi tư thế — xem §3.3). Người dùng được
chọn vòng lẻ, nhưng engine chạy theo thứ tự này, không theo thứ tự tick.

| Vòng | Tên | Lỗi mục tiêu | Luật phát hiện (vào vòng khi FAIL/WARN) | Dùng lại logic lệnh nào | Luật kiểm hồi quy (kề) |
|---|---|---|---|---|---|
| R14 | Skin weights | Weight sai → mesh rách/biến dạng, strain/flip cao | `A.strain`, `A.flip`, `R.*`, `GEN_R_*` | `fix_weights` (rebuild/weld) — **chỉ vòng này** được gọi nó | `A.strain`, `A.flip`, `R.*`, `S.*`, `G.*` |
| R13 | Mesh | Đỉnh trùng, mặt suy biến/trùng, đảo thô, normal lật | `E.dup_verts`, `E.islands_raw`, `E.*`, `GEN_E_*` | `cmd_meshfix` | `E.*`, `G.*`, `S.*` (UV: `U1.*`, `GEN_E_uv_*`) |
| R9 | Xuyên đất | Thân/mesh xuyên dưới mặt đất nghỉ | `A.ground`, `GEN_AS_ground_pen`, `U.ground_rest` | `_fix_animation_pass(ground=True)` — chỉ bước ground | `A.ground`, `J.*`, `U.hips_rest_y`, `L.ankle_*` |
| R12 | Root motion | Clip tại chỗ mà Hips dịch ròng (root rò rỉ) | `U.root_drift`, `N.*` (root), `GEN_*_root*` (trừ `root_on_rails` — false positive đang mở, §6) | `cmd_rootextract` (chỉ clip di chuyển thật) + zero-drift cho clip tại chỗ (mới) | `U.root_drift`, `W.*`, `N.*` |
| R4 | Chân trượt / chạm đất | Trượt chân, lún, lơ lửng, mũi chân quét đất | `A.slide`, `W.slide_loco`, `W.float_walk`, `W.float_run`, `GEN_3A_foot_contact`, `A.toe_drag`, `A.limp`, `L.ankle_*` | `_fix_animation_pass(plant=True)` — chỉ bước plant | `L.ankle_twist_L/R`, `D.*`, `W.*`, `V.*` (plant xong không được sinh pop) |
| R5 | Gối/khuỷu ngược + lệch 2 bên | Gối/khuỷu gập ngược, lệch ngang, L/R lệch nhau | `A.hyper`, `H.knee`, `H.elbow`, `GEN_3A_elbow_hinge`, `D.knee_flex_max`, `D.knee_offaxis_max`, `Z.knee_asym`, `Z.knee_flex_L/R`, `L.knee_hyper_*` | `_fix_animation_pass(hinge=True)` — chỉ bước hinge, **thêm kẹp biên độ** (mới) | `A.hyper`, `H.knee`, `D.*`, `X.bone.*`, `Z.*` |
| R1 | Tay xuyên thân | Cẳng tay/bàn tay xuyên vào thân | `Y.arm_pen_L/R`, `Y.arm_pen_frames`, `Y.arm_pen_spin`, `Y.forearm_pen_spin`, `A.penetration`, `X.clip.*.handpen` | `_fix_animation_pass(collide=True)` — chỉ bước collide, **thêm giới hạn tốc độ góc + làm mượt sau collide** (mới) | `V.pop_max`, `V.jerk_max`, `M.hand_speed_max`, `Q.jitter_peak`, `GEN_PH_garment_pen_time` |
| R2 | Cổ tay xoắn | Cổ tay xoắn quá giới hạn tự nhiên, tay vặn ngược | `GEN_3A_forearm_twist`*, `H.wrist_twist`, `H.palm_rest`, `L.ankle_twist_*` (tương tự chân — tham khảo) | **Mới**: gỡ xoắn Hand quanh trục cẳng tay (dùng lại `_twist_about`, `_arm_samples` để đo) | `H.wrist_twist`, `H.palm_rest`, `M.*`, `V.*` |
| R3 | Bàn tay + secondary | Lòng bàn tay sai hướng, tay đơ (0 key Hand), tay rung/lag/overshoot | `H.palm_rest`, `H.hand_body`, `M.hand_travel_min`, `Q.hand_jitter`, `Q.hand_lag`, `Q.overshoot`, `Q.hip_chest_lag` | **Mới**: thêm key Hand / xoay lòng bàn tay về hướng nghỉ (đo bằng `cmd_secondary`, `cmd_wrist`) | `Q.*`, `M.*`, `V.*`, `H.palm_rest` |
| R6 | Vòng lặp clip | Đầu–cuối clip lệch nhau, khựng ở mối nối | `U.loop_close`, nhóm B (loop), `A.loop_acc` (`loopseam`) | `cmd_loopfix` + `_blend_loop_close()` | `V.pop_max`, `V.jerk_max`, `A.slide` (nối vòng không được sinh trượt chân), `U.loop_close` |
| R7 | Pop chuyển clip | Nhảy tư thế khi chuyển clip | `C.pop_max`, `C.pop_hip`, `C.pop_wrist`, `C.pop_fbx`, `GEN_3A_effector_pop` | **Mới**: trộn frame chuyển clip (đo bằng `cmd_clipdiff`) | `C.*`, `V.*`, `B.*` |
| R8 | Jitter / pop góc | Key giật theo frame, pop góc lớn, key lỗi đơn lẻ | `V.pop_max`, `V.jerk_max`, `V.pop_joint_count`, `V.key_density`, `Q.jitter_peak`, `Q.jitter_fbx`, `N.joint_jerk_max`, `N.joint_accel_max` | `cmd_smooth` (trung bình trượt) — **đổi thành làm mượt theo khớp** (mới) + plant lại chân sau khi mượt | `A.slide`, `W.*` (mượt xong không được sinh trượt), `V.*`, `Q.*` |
| R10 | Trọng tâm / cân bằng | COM ra ngoài polygon đỡ, ZMP/Capture Point lệch, tải 2 chân lệch | `J.com_out`, `J.load_shift`, `J.knee_load`, `GEN_AS_com_height_guard`*, `GEN_PH_zmp_in_polygon`, `GEN_PH_capture_point`, `GEN_PH_com_sway_idle`, `GEN_PH_com_projection_idle`, `Z.weight_asym` | **Mới, phạm vi hẹp**: dịch Hips XZ về tâm polygon đỡ (đo bằng `cmd_motion`, nhóm PH) | `J.*`, `GEN_PH_*`, `A.ground`, `W.*` |
| R11 | Ngón tay | Ngón tay bất động / sai tư thế (chỉ khi rig có xương ngón) | `K.fingers`, `K.finger`, `GEN_VH_h09_finger_chain`, `GEN_VH_h18_tpose_fingers`, `X.bone.fingers` | **Không có logic sửa** — vòng này là cổng kiểm + báo cáo (xem §3.2, R11) | `K.*`, `H.*` |

\* `GEN_3A_forearm_twist` và `GEN_AS_com_height_guard` nằm trong 4 false
positive đang mở (§6): **không dùng làm luật vào vòng** cho tới khi được xác
minh lại; chỉ dùng làm luật tham khảo trong báo cáo, ghi rõ trạng thái.

### 3.2 Từng vòng: đo → sửa → kiểm

Mẫu chung mỗi vòng (engine thực thi, §4):

1. **Đo:** chạy bộ test đầy đủ trên file vào vòng, lấy giá trị các luật phát
   hiện. Vào vòng chỉ khi ≥ 1 luật mục tiêu ở trạng thái FAIL (hoặc WARN nếu
   người dùng chọn "sửa cả WARN").
2. **Sửa:** chỉ chạm khớp/clip/frame có lỗi (lọc theo `clip` và khớp của luật
   FAIL), không chạm toàn file.
3. **Đo lại:** chạy lại bộ test đầy đủ trên file sau sửa.
4. **Quyết định:** đạt chuẩn §3.4 thì giữ; không thì **hoàn lại vòng đó**
   (khôi phục đúng bản trước vòng) và ghi rõ lý do vào báo cáo.

#### R14 — Skin weights (chạy đầu tiên nếu được chọn)

- **Vào vòng:** `A.strain` FAIL (> 8%) hoặc `A.flip` FAIL (> 3%) hoặc
  `GEN_R_*` FAIL (theo ngưỡng trong `diagnosis_rules.json`, không hard-code
  số khác).
- **Sửa:** `fix_weights(mode=rebuild, smooth=6, power=4.0)` như `fix` chung;
  thử `mode=weld` trước nếu lỗi chỉ là đỉnh trùng (rẻ hơn, ít đổi weight hơn).
  `--lock` vùng không xương (đuôi/áo choàng) giữ nguyên cơ chế cũ — tọa độ
  khóa phải do người dùng tra trong Blender, engine không tự đoán.
- **Kiểm hồi quy:** `A.strain`, `A.flip` không được tăng; nhóm R không tụt
  > 5 điểm; `S.*`/`G.*` không sinh FAIL mới.
- **Giới hạn:** rebuild đổi toàn bộ weight nên vòng này luôn có rủi ro hồi quy
  cao nhất — mặc định engine gợi ý chạy R14 **riêng** (không gộp với vòng
  animation trong cùng 1 lần chạy) để dễ quy trách nhiệm.

#### R13 — Mesh (chạy đầu tiên nếu được chọn, cùng nhóm với R14)

- **Vào vòng:** `E.dup_verts` / `E.islands_raw` / `GEN_E_*` FAIL.
- **Sửa:** `cmd_meshfix` nguyên xi (hàn đỉnh trùng eps = 1e-5 × cao, xóa mặt
  suy biến/trùng, tính lại normal). Chỉ sửa trên bản sao; không ghi đè file gốc.
- **Kiểm hồi quy:** `mesh_stats` trước/sau (đã có trong `cmd_meshfix`) +
  toàn bộ test: nhóm E không tụt, nhóm G/S không sinh FAIL mới, đặc biệt
  `GEN_E_uv_*` / `U1.*` (UV).
- **Giới hạn:** bỏ qua primitive có morph target / không phải tam giác; file
  đã lượng tử hóa sẽ to hơn sau sửa; **mesh có UV seam dày: không chạy** —
  engine kiểm `GEN_E_uv_*` trước: UV seam dày → báo "không sửa được an toàn,
  cần Blender" thay vì hàn bừa (lý do §1.3, dòng 51).

#### R9 — Xuyên đất

- **Vào vòng:** `A.ground` FAIL hoặc `GEN_AS_ground_pen` FAIL.
- **Sửa:** chỉ bước `ground` của `_fix_animation_pass` (nâng hông khi thân
  — không tính chân — xuyên dưới mặt đất nghỉ).
- **Kiểm hồi quy:** `A.ground` giảm; `J.*` không tụt > 5; `U.hips_rest_y`
  không đổi quá ngưỡng; `L.ankle_*` không sinh FAIL mới.
- **Giới hạn:** chỉ nâng hông — không sửa được mesh gốc đã chìm (lỗi từ file
  nguồn, xem §5.4).

#### R12 — Root motion

- **Vào vòng:** `U.root_drift` FAIL ở clip tại chỗ (Idle/Walk/Run tại chỗ).
- **Sửa:** 2 đường, theo loại clip (phân biệt bằng `rootmotion`: clip di
  chuyển thật có tiến dọc > 0 và trôi thấp; clip tại chỗ có dịch ròng ≈ 0
  nhưng trôi cao):
  - Clip tại chỗ: zero-drift — trừ dịch ròng XZ của Hips theo thời gian
    (mới; không dùng `rootextract` cho trường hợp này).
  - Clip di chuyển thật: `cmd_rootextract` — tách Hips XZ sang root bone
    (đúng bản chất, drift chuyển sang root là đúng).
- **Kiểm hồi quy:** `U.root_drift` giảm ở clip tại chỗ; `W.*`/`N.*` không
  sinh FAIL mới; clip di chuyển thật giữ nguyên quãng đi.
- **Giới hạn:** `root_on_rails` là false positive đang mở (§6) — không dùng
  làm luật vào vòng; không sửa được drift do mocap nguồn quay tại chỗ nhưng
  Hips thật sự di chuyển (lỗi nguồn).

#### R4 — Chân trượt / chạm đất

- **Vào vòng:** `A.slide` FAIL (> 8% H) hoặc `W.float_walk`/`W.float_run`
  FAIL hoặc `GEN_3A_foot_contact` FAIL hoặc `A.toe_drag` FAIL.
- **Sửa:** chỉ bước `plant` của `_fix_animation_pass` (khóa bàn chân đang
  chạm đất ở clip đứng tại chỗ; clip di chuyển chỉ chặn lún) — **không**
  chạy kèm ground/hinge/collide.
- **Kiểm hồi quy (bắt buộc, rút từ §2.5):** `L.ankle_twist_L/R` không được
  tăng (hồi quy 60,9° → 357° của `fix` chung là do plant làm lệch trục cổ
  chân); `D.*` không tụt > 5; `W.*` không sinh FAIL mới; `V.pop_max` không tăng.
- **Giới hạn:** plant chỉ khóa chân khi mắt cá ≤ nghỉ + 1%H; chân lơ lửng do
  mocap nguồn (bay thật) không plant được — báo rõ.

#### R5 — Gối/khuỷu ngược + lệch 2 bên

- **Vào vòng:** `A.hyper` FAIL hoặc `H.knee`/`H.elbow` FAIL hoặc
  `Z.knee_asym` FAIL (L/R chênh lớn, vd ToanPhongCuoc gối L 124,1° vs R 92,8°).
- **Sửa:** chỉ bước `hinge` của `_fix_animation_pass`, **thêm kẹp biên độ
  sau khi lật** (mới): góc sau lật phải nằm trong khoảng sinh lý của khớp
  (gối 0–~150°, khuỷu 0–~145° theo ngưỡng test); vượt → không lật frame đó,
  ghi vào báo cáo.
- **Kiểm hồi quy (bắt buộc, rút từ §2.5):** `A.hyper`/`H.knee` không được
  thành 180°; `D.knee_flex_max`, `X.bone.*` không sinh FAIL mới; nhóm D/X
  không tụt > 5.
- **Giới hạn:** hinge chỉ sửa được gập ngược do IK/retarget sai phía; gối
  ngược do mocap nguồn quay sai khớp thì lật sẽ phá tư thế — kẹp biên độ +
  hoàn lại là lưới an toàn.

#### R1 — Tay xuyên thân

- **Vào vòng:** `Y.arm_pen_frames` FAIL (> 20% frame có mật độ > 20/1000)
  hoặc `Y.arm_pen_L/R` FAIL (mật độ ≥ 25/1000) hoặc `A.penetration` FAIL.
- **Sửa:** chỉ bước `collide` của `_fix_animation_pass` (đẩy bàn tay ra theo
  normal bề mặt thân + IK 2 xương), **thêm 2 giới hạn mới** (rút từ vụ Tăng
  Nhân + §2.5):
  1. Giới hạn xoay vai/frame khi đẩy tay (không xoay > ~10°/frame ở đoạn
     vung nhanh — vụ Tăng Nhân xoay 20–25° trong 1–2 frame đã sinh
     `M.hand_speed_max` FAIL + `Q.jitter_fbx` FAIL).
  2. Làm mượt nhẹ sau collide trên đúng khớp vừa đổi (không làm mượt toàn file).
  Chỉ chạm frame có xuyên (mật độ > 20/1000), không chạm frame sạch.
- **Đo bằng 2 thước (bắt buộc):** thước Y (mật độ đỉnh thân quanh cổ tay,
  `cmd_armpen`) **và** thước bề mặt độc lập (khoảng cách cổ tay tới bề mặt
  thân gần nhất, như vụ Tăng Nhân/Không Kiến — thước Y 33% → 0% PASS nhưng
  thước bề mặt gần như không đổi 87,2% → 85,8%). Vòng chỉ PASS khi **cả 2
  thước** đạt.
- **Kiểm hồi quy (bắt buộc):** `V.pop_max` không tăng quá 5° so với trước
  vòng (bằng chứng: 40,9° → 74,0° là hồi quy); `V.jerk_max`,
  `M.hand_speed_max`, `Q.jitter_peak` không sinh FAIL mới;
  `GEN_PH_garment_pen_time` không tệ đi (tay đẩy ra có thể chạm áo dài);
  `X.clip.*.handpen` phải giảm (không chỉ Y).
- **Giới hạn:** clip xoay 360° (ToanPhongCuoc, yaw Hips ~368°) tay xuyên là
  hệ quả của động tác — collide chỉ giảm, khó về 0; báo rõ phần còn lại.

#### R2 — Cổ tay xoắn

- **Vào vòng:** `H.wrist_twist` FAIL hoặc `GEN_3A_forearm_twist` FAIL
  (**trừ khi** `GEN_3A_forearm_twist` còn nằm trong danh sách false positive
  đang mở — xem §6; khi đó chỉ dùng `H.wrist_twist` làm luật vào vòng).
- **Sửa (mới, chưa có logic nào):** gỡ xoắn Hand quanh trục cẳng tay về
  khoảng tự nhiên so với mid-prone lúc nghỉ (ngưỡng test: ngoài −75°…+100°);
  chỉ xoay Hand, không đổi vị trí bàn tay; chỉ chạm frame vượt ngưỡng.
  Đo bằng lại `_twist_about` + `_arm_samples` (đã có).
- **Kiểm hồi quy:** `H.wrist_twist`, `H.palm_rest` cải thiện; `M.*` (tay đi,
  tốc độ tay) không đổi quá ngưỡng; `V.*` không sinh FAIL mới.
- **Giới hạn:** xoắn do mocap nguồn vặn cẳng tay thật (vd ToanPhongCuoc tay R
  179°) — gỡ xoắn có thể làm tay trông "đơ" hơn ở đoạn xoay nhanh; hoàn lại
  nếu `M.*`/`V.*` tệ đi. Bằng chứng Tăng Nhân: cổ tay xoắn sửa được về 0°
  (Warrior 59,7°/71,1° → 0,1°/0,0°; Zombie 108,4°/145,6° → 0,0°) nên vòng
  này khả thi.

#### R3 — Bàn tay + secondary motion

- **Vào vòng:** `H.palm_rest` FAIL (HT2: 102,15° cả 2 tay — lòng bàn tay sai
  hướng ngay tư thế nghỉ) hoặc `Q.hand_jitter`/`Q.hand_lag`/`Q.overshoot` FAIL
  hoặc `M.hand_travel_min` FAIL.
- **Sửa (mới):** 2 bước nhỏ, theo thứ tự:
  1. Xoay lòng bàn tay về hướng nghỉ đúng (dùng `H.palm_rest` làm thước —
     trục X local của Hand hiệu chỉnh theo bên; ngưỡng WARN > 35°, FAIL > 60°).
  2. Thêm key Hand có chọn lọc ở frame tay đơ (0 key Hand + tay đi > 0,5 m)
     rồi làm mượt Catmull-Rom trên đúng đoạn đó (không làm mượt toàn clip).
  Đo bằng `cmd_secondary` + `cmd_wrist` (đã có).
- **Kiểm hồi quy:** `Q.*` cải thiện; `V.*`/`M.*` không sinh FAIL mới;
  `H.palm_rest` giảm.
- **Giới hạn:** tay đơ do procedural clip không có key Hand gốc — thêm key là
  "vẽ thêm" chuyển động, không phải khôi phục mocap thật; báo rõ trong báo cáo
  vòng. Không sửa được tay đơ do rig thiếu xương Hand (không có Hand thì vòng
  báo không sửa được).

#### R6 — Vòng lặp clip

- **Vào vòng:** `U.loop_close` FAIL hoặc `A.loop_acc` (`loopseam`) FAIL ở
  clip loop (Idle/Walk/Run…).
- **Sửa:** `cmd_loopfix` nguyên xi (nối F frame cuối về tư thế đầu, slerp
  xoay / lerp dịch) + `_blend_loop_close()` giữ clip đã khép không bị phá
  bởi các vòng trước.
- **Kiểm hồi quy:** `U.loop_close` PASS; `V.pop_max`/`V.jerk_max` không tăng
  (nối vòng có thể sinh pop ở mối nối); `A.slide` không tăng (trộn chân cuối
  clip có thể sinh trượt).
- **Giới hạn:** chỉ clip loop theo `LOOP_RE2`; clip mocap/FBX không khép
  (`_clip_loop_closed` False) thì nối sẽ bóp méo động tác — vòng báo rõ và
  chỉ nối khi người dùng xác nhận (xem §6, câu hỏi Q4).

#### R7 — Pop chuyển clip

- **Vào vòng:** `C.pop_max` / `C.pop_hip` / `C.pop_wrist` / `C.pop_fbx` FAIL.
- **Sửa (mới):** trộn frame chuyển clip — nội suy tư thế cuối clip A sang
  tư thế đầu clip B trong cửa sổ ngắn (mặc định 5 frame, chỉnh được) bằng
  slerp/lerp; chỉ chạm cặp clip FAIL, không chạm trong clip.
  Đo bằng `cmd_clipdiff --all` (đã có).
- **Kiểm hồi quy:** `C.*` giảm; `V.*`/`B.*` không sinh FAIL mới; không đổi
  độ dài clip.
- **Giới hạn:** pop do 2 clip gốc khác tư thế hoàn toàn (vd clip kết thúc
  ngồi → clip bắt đầu đứng) thì trộn chỉ làm mờ, không hết — báo rõ.

#### R8 — Jitter / pop góc

- **Vào vòng:** `V.pop_max` / `V.jerk_max` FAIL hoặc `Q.jitter_peak` FAIL
  (HT2: `V.pop_max` 40,9°, `V.jerk_max` 40,7°, `Q.jitter_peak` 326,9 mm) hoặc
  `N.joint_jerk_max` FAIL.
- **Sửa:** `cmd_smooth` nhưng **đổi thành làm mượt theo khớp** (mới): chỉ
  làm mượt sampler xoay của khớp có pop/jerk FAIL (vd RightForeArm ở HT2),
  cửa sổ mặc định 3; sau đó **plant lại chân** (gọi bước plant của R4 trên
  đúng clip vừa mượt) vì làm mượt có thể làm bàn chân trôi.
- **Kiểm hồi quy (bắt buộc):** `A.slide`/`W.*` không tăng (mượt xong không
  được sinh trượt); `V.*`/`Q.*` giảm; `N.joint_speed_max` không sinh FAIL mới
  (làm mượt quá tay làm mất tốc độ thật của đấm/đá nhanh).
- **Giới hạn:** key lỗi đơn lẻ (`Q.jitter_peak` 1 frame nhảy vọt) nên xử lý
  bằng xóa/nội suy key lỗi trước khi làm mượt — engine thử xóa key lỗi trước,
  làm mượt sau; nếu pop do key mocap thưa (không phải nhiễu) thì làm mượt
  không hết — báo rõ.

#### R10 — Trọng tâm / cân bằng

- **Vào vòng:** `J.com_out` FAIL hoặc `J.load_shift` FAIL hoặc
  `GEN_PH_zmp_in_polygon` / `GEN_PH_capture_point` FAIL (nhóm PH, ext7).
- **Sửa (mới, phạm vi hẹp):** dịch Hips XZ từng frame về phía tâm polygon đỡ
  (polygon = hình bao 2 bàn chân đang chạm đất); biên độ dịch giới hạn
  ≤ 30 mm/frame để không phá dáng đi; chỉ chạm frame COM ra ngoài polygon.
- **Kiểm hồi quy:** `J.*` cải thiện; `GEN_PH_*` không tệ đi; `A.ground`/
  `W.*` không sinh FAIL mới.
- **Giới hạn (nói thật):** đây là chỉnh tư thế, không phải mô phỏng vật lý —
  không tính được lực khớp/torque, không sửa được mất cân bằng do động tác
  gốc sai (vd nhảy đáp 1 chân nhưng COM lệch hẳn). `GEN_AS_com_height_guard`
  là false positive đang mở (§6) — không dùng làm luật vào vòng.

#### R11 — Ngón tay (vòng cổng kiểm — không sửa bừa)

- **Vào vòng:** `K.fingers` báo rig **có** xương ngón nhưng
  `GEN_VH_h09_finger_chain` / `GEN_VH_h18_tpose_fingers` FAIL.
- **Sửa:** chỉ khi rig có đủ xương ngón (ít nhất ngón trỏ + ngón cái, theo
  `K.fingers`): làm mượt key ngón / đưa ngón về tư thế nghỉ trung tính ở
  frame ngón gập ngược. Thuật toán chi tiết để chặng 2 quyết (§6, Q5).
- **Trường hợp mitten (quan trọng):** rig chỉ có xương ngón trỏ, hoặc không
  có xương ngón nào (vd Hòa Thượng 2: rig gốc chỉ có xương ngón trỏ, bàn tay
  mitten; boss1 22 khớp không có xương ngón) → vòng **báo rõ "không sửa
  được — rig mitten, không bịa xương ngón"** và bỏ qua, không chạm file.
  Không bao giờ tự sinh xương ngón mới trong GLB.
- **Kiểm hồi quy:** `K.*` không tệ đi; `H.*` không sinh FAIL mới.

### 3.3 Thứ tự chạy mặc định và tương tác giữa các vòng

```
R14 (skin) → R13 (mesh) → R9 (xuyên đất) → R12 (root) → R4 (chân)
→ R5 (gối/khuỷu) → R1 (tay xuyên thân) → R2 (cổ tay) → R3 (bàn tay)
→ R6 (vòng lặp) → R7 (pop chuyển clip) → R8 (jitter/pop) → R10 (COM)
(R11 chạy bất cứ lúc nào — chỉ chạm xương ngón, không ảnh hưởng vòng khác)
```

Lý do thứ tự:

- Vòng tĩnh (R14/R13) trước: đổi weights/mesh làm đổi mọi thước đo sau —
  chạy sau cùng sẽ vô hiệu hóa đo lại của vòng animation.
- R9/R12 trước R4/R5: mặt đất và root là nền cho mọi đo chân/tay.
- R4/R5 trước R1: chân ổn định rồi mới đo tay xuyên thân (tay xuyên đo theo
  thân đang đứng — thân còn lún thì số tay xuyên sai).
- R8 (làm mượt) sau R1/R5/R6: các vòng đổi tư thế đều có thể sinh pop —
  làm mượt cuối dọn pop do chính các vòng trước sinh ra. Nhưng R8 phải plant
  lại chân sau khi mượt (xem R8).
- R10 cuối: COM đo trên tư thế cuối cùng.
- **Ngoại lệ:** nếu người dùng chỉ chọn 1 vòng, engine chạy đúng vòng đó
  (không ép chạy vòng khác), nhưng báo cáo ghi rõ "vòng X chạy đơn lẻ —
  thứ tự phụ thuộc chưa được xử lý".

### 3.4 Chuẩn đạt / hoàn lại (áp cho mọi vòng)

Một vòng được **giữ** khi và chỉ khi cả 3 điều sau đúng trên bộ test đầy đủ
sau khi sửa (so với trước vòng đó):

1. **Luật mục tiêu cải thiện:** ≥ 1 luật phát hiện chuyển FAIL → WARN/PASS,
   hoặc giá trị giảm ≥ 20% (vd `Y.arm_pen_frames` 22% → ≤ 17,6%).
2. **Không sinh FAIL mới** ở bất kỳ luật nào (so theo khóa `(id, clip)`).
3. **Không nhóm nào tụt > 5 điểm** (điểm nhóm theo `group_scores` của
   `rigclaude_test.run()`).

Nếu vi phạm bất kỳ điều nào → **hoàn lại vòng đó** (khôi phục đúng bản GLB
trước vòng), ghi vào báo cáo: `status: "rolled_back"`, lý do (luật nào sinh
FAIL / nhóm nào tụt bao nhiêu). Các vòng khác vẫn chạy tiếp trên bản đã hoàn
lại. Điểm tổng thể sau tất cả các vòng phải **không tệ hơn** điểm trước khi
chạy (nếu tệ hơn, engine báo rõ và giữ bản gốc làm file kết quả).

**Miễn trừ nhóm vi mô (sửa 2026-12-03, v1.1):** điều kiện (3) KHÔNG áp
cho các nhóm vi mô trọng số 0,01 trong `GROUP_WEIGHTS` (`S1/G1/U1/R1/A1/
C1/P1`, `S2/G2/U2/R2/A2/P2/C2`, `VR/KF/VH/PH`). Lý do đo được trên HT2
v2.1: nhóm vi mô chỉ có 3–4 luật được chấm điểm nên 1 luật PASS → WARN
đã lệch 12 điểm (vd `P1`: `GEN_P1_anim_bytes` lật 1 lần sau khi ghi lại
clip → `P1` 100 → 88) — điều kiện (3) kích hoạt trên độ hạt đo, không
phải chất lượng chuyển động. Điều kiện (2) — không sinh FAIL mới — VẪN
áp dụng cho mọi luật, kể cả nhóm vi mô. Chi tiết + bằng chứng: xem §9.4.

**Ngoại lệ có kiểm soát:** người dùng được phép chọn "giữ vòng dù hồi quy
nhẹ" cho 1 vòng cụ thể (vd chấp nhận 1 nhóm tụt ≤ 5 điểm để đổi lấy luật mục
tiêu về PASS) — nhưng mặc định là TẮT, và lựa chọn này phải ghi rõ trong báo
cáo JSON (`accepted_regression: {...}`).

---

## 4. Thiết kế engine (chặng 2 sẽ viết code theo đây)

### 4.1 Module mới

**File:** `scripts/rigclaude_fix_rounds.py` (mới, thuần Python/numpy — chạy
được cả CLI lẫn Pyodide; không import Blender, không import code ngoài
`rigclaude.py` + `rigclaude_test*.py`).

**Không sửa** `scripts/rigclaude.py` (trừ việc thêm 1 subparser `fix-rounds`
gọi sang module mới — xem §4.3) và **không sửa** `rigclaude_test*.py`
(không đổi ngưỡng).

### 4.2 API dự kiến (tên hàm/lớp để chặng 2 theo, chưa chốt chi tiết)

```python
# Định nghĩa 1 vòng
@dataclass
class FixRound:
    id: str            # "R1".."R14"
    name: str          # "Tay xuyên thân"
    detect_rules: list[str]   # luật phát hiện, vd ["Y.arm_pen_L", "Y.arm_pen_R", ...]
    guard_rules: list[str]    # luật kề bắt buộc kiểm hồi quy
    guard_groups: list[str]   # nhóm kề bắt buộc kiểm (điểm nhóm không tụt > 5)
    entry: str         # "any_fail" | "any_fail_or_warn"
    fix_fn: Callable   # hàm sửa, nhận (GLB, ctx) -> FixResult
    needs: list[str]   # vòng phải chạy trước (vd R1 needs ["R4", "R5"])

ROUNDS: dict[str, FixRound]   # đủ 14 vòng §3.1, kèm hàm list_rounds()

# 4 bước đo -> sửa -> kiểm -> báo cáo (chạy cho 1 vòng)
def measure(path: str, fps: int = 5) -> TestReport
    # chạy rigclaude_test.run() (fps=5 như fix-report) -> dict:
    # {score, score_new, fails, warns, group_scores, items[(id, clip)] -> status/value}

def apply_round(work_path, rnd, before, opts) -> (RoundResult, after_measure)
    # work_path: duong dan file GLB lam viec (sua TAI CHO, tu snapshot truoc
    #   vong); rnd: FixRound; before: measure() cua ban truoc vong (de khoi
    #   do lai); opts: dict(fps, include_warn, keep_regressed, verbose).
    # Tra tuple (RoundResult dict, measure sau vong) — RoundResult la dict
    #   (khong phai dataclass), status them "not_implemented" (xem §9.2.3).
    # UI (RigPython.html) phai goi dung chu ky nay — ban phac (glb, round,
    #   ctx) cu goi sai se TypeError (thieu 'opts'); sua 2026-12-03, chang 3.
    # snapshot GLB bytes truoc vong -> goi rnd.fix_fn (chi cham loi muc tieu)
    # -> measure() lai -> so sanh theo §3.4 -> giu hoac hoan lai (khoi phuc snapshot)

def run_rounds(in_path, out_path, round_ids, opts) -> FixRoundsReport
    # đo baseline -> chạy từng vòng theo thứ tự §3.3 (snapshot trước mỗi vòng)
    # -> đo cuối -> ghi out GLB + report JSON

# Báo cáo (RoundResult thuc te la dict — xem apply_round o tren)
@dataclass
class RoundResult:
    round_id: str
    status: str        # "kept" | "rolled_back" | "skipped" (không vào vòng / rig mitten / ...) | "not_implemented" (vòng chỉ cổng kiểm, vd R11)
    detect_before: dict  # {rule_id: (status, value)}
    detect_after: dict
    new_fails: list[str]
    group_deltas: dict   # {group: delta}
    reason: str
    accepted_regression: dict | None
```

**Điểm kỹ thuật bắt buộc:**

- **Snapshot trước mỗi vòng:** giữ GLB bytes trong bộ nhớ (RAM) để hoàn lại
  nhanh; với file lớn (> 50 MB) thì ghi snapshot ra file tạm thay vì RAM
  (xem §6, Q2).
- **Đo lại rẻ:** `measure()` chạy test fps=5 như `fix-report` (đủ nhanh trên
  điện thoại); đo cuối cùng chạy fps cao hơn nếu người dùng chọn (mặc định
  fps=5 cho cả đo lại từng vòng — nhất quán, tránh số đo trước/sau lệch do
  fps khác nhau).
- **Khóa so sánh:** `(id, clip)`; id đổi clip giữa 2 lần chạy (như §2.2)
  phải báo riêng mục `unstable_ids`, không tính là FAIL mới hay sửa được.
- **Idempotent:** chạy cùng 1 vòng 2 lần liên tiếp — lần 2 phải `skipped`
  (không còn luật mục tiêu FAIL) hoặc đổi giá trị < 1%. Engine kiểm bằng
  cách chạy vòng 2 lần ở chặng kiểm thử (§7).
- **Không động file gốc:** `out_path` khác `in_path` (học `meshfix` — từ chối
  `out == inp`); mọi vòng sửa trên bản sao trong bộ nhớ.

### 4.3 CLI mới

```
python3 scripts/rigclaude.py fix-rounds IN.glb OUT.glb [tuỳ chọn]
python3 scripts/rigclaude.py fix-rounds --list
```

| Tuỳ chọn | Nghĩa |
|---|---|
| `--list` | Liệt kê 14 vòng (id, tên, lỗi mục tiêu, luật phát hiện) rồi thoát, không sửa file |
| `--rounds R1,R4,R5` | Chỉ chạy các vòng này (mặc định: chạy vòng nào có luật FAIL — "auto") |
| `--all` | Chạy cả 14 vòng (kể cả vòng không có luật FAIL — vòng sẽ `skipped`) |
| `--include-warn` | Vào vòng cả khi luật mục tiêu chỉ WARN (mặc định: chỉ FAIL) |
| `--keep-regressed R1` | Giữ vòng R1 dù hồi quy nhẹ (xem §3.4, ngoại lệ) — ghi rõ vào báo cáo |
| `--fps N` | fps đo test (mặc định 5) |
| `--report JSON` | Ghi báo cáo JSON (mặc định `<out>_fixrounds.json`) |
| `--keep-intermediate` | Giữ file GLB sau từng vòng (`<out>.R1.glb`, …) để soi vòng nào gây hồi quy; mặc định chỉ giữ file cuối |
| `--dry-run` | Chỉ đo + báo vòng nào sẽ chạy, không sửa file |

Thoát: `0` = xong, có ≥ 1 vòng giữ và không tệ hơn; `1` = lỗi chạy;
`2` = xong nhưng mọi vòng đều bị hoàn lại / điểm tổng thể tệ hơn (file kết quả
= bản gốc, báo cáo ghi rõ).

### 4.4 Định dạng JSON báo cáo (`*_fixrounds.json`)

```json
{
  "tool": "rigclaude_fix_rounds",
  "version": "1.0",
  "file": "hoathuong2_4clips_v2_1.glb",
  "rounds_requested": ["R1", "R4", "R5"],
  "baseline": {"score": 87, "score_new": 68, "fails": 77, "warns": 74,
               "group_scores": {"Y": 0, "D": 68, "...": 0}},
  "rounds": [
    {"round_id": "R1", "name": "Tay xuyên thân", "status": "kept",
     "detect_before": {"Y.arm_pen_frames": ["FAIL", "22%"]},
     "detect_after": {"Y.arm_pen_frames": ["PASS", "5%"]},
     "new_fails": [], "group_deltas": {"Y": 70, "V": 0},
     "reason": "", "accepted_regression": null},
    {"round_id": "R5", "name": "Gối/khuỷu ngược + lệch 2 bên",
     "status": "rolled_back",
     "detect_before": {"A.hyper": ["FAIL", "0°"]},
     "detect_after": {"A.hyper": ["FAIL", "180°"]},
     "new_fails": ["A.hyper@ToanPhongCuoc_FBX", "H.knee"],
     "group_deltas": {"D": -28},
     "reason": "Hinge lật quá đà: A.hyper 0° -> 180°; nhóm D tụt 28 điểm (> 5)",
     "accepted_regression": null}
  ],
  "final": {"score": 87, "score_new": 70, "fails": 70, "warns": 81,
            "group_scores": {"Y": 70, "...": 0}},
  "unstable_ids": ["Y.arm_pen_R (clip Run -> '')"],
  "out_file": "hoathuong2_4clips_v2_1_fixrounds.glb",
  "elapsed_sec": 123.4
}
```

---

## 5. Nối trình duyệt (RigPython.html / phân tích.html)

### 5.1 Hiện trạng loader (đọc code thật)

- `RigPython.html` nạp Pyodide rồi `loadPackage numpy/scipy/pillow/matplotlib`,
  sau đó fetch **9 file** từ `scripts/` (dòng ~393):
  `rigclaude.py`, `rigclaude_test.py`, `rigclaude_test_ext.py` … `rigclaude_test_ext7.py`
  (vòng lặp fetch ở dòng ~630, `fetch('scripts/' + f)`; có nạp tay bằng
  `FS.writeFile + import` khi fetch tương đối bị chặn).
- Chuỗi fix trong trình duyệt hiện tại (`runFixInBrowser`, dòng ~1006):
  ghi `/input.glb` → `fix_weights(rebuild, smooth 6, power 4.0)` → `fix_structure`
  → `fix_animation(plant+ground+hinge)` → save `/output_fixed.glb`,
  với thanh tiến độ `%` + bước hiện tại + thời gian đã trôi (timer 500 ms).
  **FBX không chạy được trong Pyodide** — chỉ sinh lệnh `fbx` để chạy trên máy.
- `phân tích.html` là trang hiển thị chẩn đoán/test; theo ghi nhận trước, runtime
  test ở đó chưa nạp đủ ext4–ext7 (trang ghi 718 luật nhưng runtime chạy 456).
  Chặng 2 phải kiểm lại loader của `phân tích.html` trước khi quyết có đặt UI
  vòng sửa ở đó không.

### 5.2 Thay đổi ở `RigPython.html` (chặng 2/3, chỉ nêu thiết kế)

1. **Nạp thêm file thứ 10:** `scripts/rigclaude_fix_rounds.py` vào danh sách
   9 file (dòng ~393) + vòng lặp fetch (~630). Không đổi cơ chế nạp.
   (Lưu ý: `rigclaude_fix_rounds.py` import `rigclaude` + `rigclaude_test*` —
   thứ tự import phải sau 9 file kia; dùng `FS.writeFile + import` như các
   file hiện tại.)
2. **UI mới — mục "Fix Rounds" (đặt sau mục fix hiện tại, không thay mục fix cũ):**
   - Checkbox từng vòng (14 vòng, kèm tên lỗi + số luật FAIL hiện tại của vòng
     đó sau lần test gần nhất — lấy từ `lastRun.rep` đã có sẵn trong trang).
   - Nút "Chạy các vòng đã chọn" + nút "Chạy auto (vòng nào FAIL thì chạy)".
   - Thanh loading theo chuẩn chung: **% tiến độ, bước hiện tại (tên vòng +
     bước đo/sửa/kiểm), thời gian đã chạy / ETA, nút Hủy**.
     Tiến độ tính theo số vòng xong / tổng vòng (mỗi vòng = đo + sửa + đo lại);
     ETA ước từ thời gian vòng trước (trung bình/vòng).
   - Bảng báo cáo sau khi chạy: mỗi vòng 1 dòng (trạng thái Giữ / Hoàn lại /
     Bỏ qua, luật mục tiêu trước → sau, FAIL mới nếu có, nhóm tụt).
   - Nút "Tải GLB đã sửa" (dùng lại `downloadBytes` + `recordExport` hiện có;
     lịch sử xuất/mục 07 dùng lại như cũ).
3. **Nút Hủy:** hủy giữa các vòng (không hủy giữa chừng 1 vòng đang sửa —
   Pyodide `runPythonAsync` không ngắt được an toàn giữa câu lệnh; xem §6 Q3).
   Khi hủy, engine dừng sau vòng hiện tại, giữ bản sau vòng cuối đã xong,
   báo cáo ghi `cancelled_after: "R4"`.
4. **`phân tích.html`:** **không** thêm UI sửa ở đây (trang này chỉ chẩn đoán).
   Chỉ thêm 1 dòng link "Mở RigPython.html để chạy Fix Rounds" ở khu vực kết
   quả test, sau khi loader của nó đã nạp đủ 718 luật (xem §5.1).
5. **Không đổi** mục fix cũ (`runFixInBrowser`) — giữ nguyên để người dùng
   còn đường `fix` chung khi cần; ghi rõ trong UI: "Fix chung (cũ) — sửa một
   lượt, không kiểm hồi quy; Fix Rounds (mới) — sửa từng vòng, có hoàn lại".

### 5.3 Hiệu năng trên điện thoại (TECNO SPARK 20)

- Đo test fps=5 là mặc định (như `fix-report`) để mỗi lần đo lại rẻ.
- 14 vòng × (đo + sửa + đo lại) có thể lâu trên điện thoại — UI phải cho chạy
  từng vòng lẻ, không ép chạy hết; ETA hiển thị theo thời gian vòng trước.
- File GLB lớn: snapshot trước mỗi vòng giữ trong RAM có thể nặng — xem §6 Q2.

---

## 6. Giới hạn nói thật + 4 false positive đang mở

### 6.1 Vòng nào không sửa được lỗi gốc từ motion nguồn

| Lỗi gốc | Vì sao không sửa được bằng Python/numpy | Vòng xử lý ra sao |
|---|---|---|
| Tay/chân đơ do mocap nguồn không có key | Không có thông tin chuyển động thật để khôi phục — thêm key là "vẽ thêm" | R3 thêm key có chọn lọc + ghi rõ trong báo cáo |
| Pop do 2 clip gốc khác tư thế hoàn toàn | Trộn chỉ làm mờ, không hết | R7 trộn + báo rõ phần còn lại |
| Mất cân bằng do động tác gốc sai (đáp 1 chân, COM lệch hẳn) | Cần mô phỏng vật lý / tính lại toàn bộ động tác | R10 chỉ dịch Hips ≤ 30 mm/frame; quá giới hạn thì bỏ qua + báo rõ |
| Vải/áo xuyên thân (`GEN_PH_garment_pen_time`, `GEN_BAS_garment_poke`) | Cần mô phỏng vải (cloth sim) — không có trong numpy | **Không có vòng**; nếu `fix` chung làm tệ đi thì R1 phải hoàn lại (luật kề) |
| Ngón tay trên rig mitten | Không có xương ngón để sửa; không bịa xương | R11 báo "không sửa được" + bỏ qua (§3.2 R11) |
| Mesh chìm/lật từ file nguồn | Lỗi ở mesh gốc, không phải animation | R9 chỉ nâng hông; mesh gốc vẫn cần sửa tay trong Blender |
| Drift do mocap quay tại chỗ nhưng Hips thật sự di chuyển | Không phân biệt được "trôi lỗi" với "di chuyển thật" bằng số đo | R12 phân biệt bằng tiến dọc/trôi; trường hợp mơ hồ thì báo + bỏ qua |

### 6.2 Vòng nào cần Blender / simulation nên chưa làm được bằng Python/numpy

- **FBX export** (`fbx`, `thumb`): cần Blender thật — không chạy trong Pyodide.
  Vòng sửa chỉ xuất GLB; FBX vẫn chạy trên máy như cũ.
- **Sửa UV seam dày** (R13): cần Blender UV Editor (unwrap/pack) — engine chỉ
  báo, không hàn bừa.
- **Sửa mesh chồng đúp / non-manifold thật** (`GEN_E_nonman_weld`, `GEN_E_selfx`):
  cần chọn/xóa mặt tay trong Blender — `meshfix` chỉ hàn đỉnh + xóa mặt suy
  biến/trùng.
- **Mô phỏng vải / vật lý toàn thân** (nhóm PH nâng cao, secondary motion thật):
  cần simulator — vòng sửa chỉ chỉnh tư thế/key, không mô phỏng lực.

### 6.3 4 false positive đang mở — cách vòng sửa đối xử

| Luật | Trạng thái | Ảnh hưởng tới vòng sửa |
|---|---|---|
| `GEN_3A_forearm_twist` | False positive đang mở (trên HT2 vẫn FAIL 179° cả trước lẫn sau `fix`) | **Không dùng làm luật vào vòng R2** cho tới khi xác minh lại; chỉ dùng `H.wrist_twist` làm luật vào vòng. Vẫn hiển thị trong báo cáo với ghi chú "đang nghi false positive" |
| `GEN_3A_bake_check` | False positive đang mở | Không vòng nào chạm bake — chỉ ghi nhận: vòng sửa không được đổi trạng thái bake (không bake lại animation) |
| `GEN_AS_com_height_guard` | False positive đang mở (trên HT2 WARN → PASS sau `fix`, nhưng vẫn nằm danh sách mở) | **Không dùng làm luật vào vòng R10**; chỉ dùng `J.*` + `GEN_PH_*` làm luật vào vòng |
| `root_on_rails` | False positive đang mở (id đầy đủ kiểm lại ở chặng 2 — tên luật theo hồ sơ mở) | **Không dùng làm luật vào vòng R12**; chỉ dùng `U.root_drift` làm luật vào vòng |

Quy tắc chung: 4 luật trên **không** được làm luật vào vòng và **không** được
làm điều kiện hoàn lại, cho tới khi có quyết định xác minh lại. Nếu 1 vòng làm
1 trong 4 luật này đổi trạng thái, báo cáo ghi riêng mục `false_positive_watch`
chứ không tính là hồi quy hay cải thiện.

---

## 7. Kiểm thử chấp nhận (để chặng 3 làm theo)

1. **Hồi quy trên HT2 v2.1 (file mẫu §2):** chạy các vòng tương ứng với lỗi
   FAIL của file này. Kết quả phải **không tệ hơn** `fix` chung (87 cũ / 70 mới,
   FAIL 77 → 70) và **không sinh** bất kỳ FAIL mới nào trong 11 mục §2.2;
   đặc biệt `V.pop_max` không tệ hơn **40,9°** (giá trị trước `fix`).
2. **Hồi quy trên 2 file mẫu khác** (1 file điểm cao, 1 file điểm thấp — chặng 3
   chọn): điểm mới không tụt, không sinh FAIL mới.
3. **Idempotent:** chạy cùng 1 vòng 2 lần — lần 2 `skipped` hoặc đổi < 1%.
4. **Hoàn lại hoạt động:** cố tình chạy R5 trên file có hinge nhạy (HT2
   ToanPhongCuoc) — vòng phải `rolled_back` thay vì để `A.hyper` thành 180°.
5. **Trình duyệt thật:** chạy qua `RigPython.html` trên GitHub Pages (điện thoại):
   nạp đủ 10 file .py, checkbox vòng hoạt động, loading % + ETA + Hủy hoạt động,
   tải được GLB đã sửa, báo cáo hiển thị đúng.
6. **Không đổi ngưỡng test:** `git diff` không chạm `rigclaude_test*.py`,
   `diagnosis_rules.json` (trừ khi có quyết định riêng về 4 false positive).

---

## 8. Câu hỏi mở (để đội triển khai / coordinator quyết tiếp — chặng 1 không tự quyết)

| # | Câu hỏi | Vì sao chưa quyết được | Đề xuất mặc định (chờ duyệt) |
|---|---|---|---|
| Q1 | **Ngưỡng hồi quy nhóm > 5 điểm có đủ chặt không?** Bằng chứng §2: `fix` chung làm D tụt 28, H tụt 12 — ngưỡng 5 bắt được hết. Nhưng với file điểm nhóm thấp sẵn (vd nhóm Y = 0), tụt 5 điểm có thể là nhiễu đo. | Chưa có dữ liệu nhiễu đo (chạy test 2 lần cùng file lệch bao nhiêu) | Giữ > 5 điểm; chặng 3 đo nhiễu (chạy test 2 lần cùng file, fps=5) rồi hiệu chỉnh nếu cần |
| Q2 | **Snapshot trước mỗi vòng giữ trong RAM hay ghi file tạm?** File GLB có thể tới 50 MB; 14 snapshot RAM = nặng trên điện thoại. | Chưa đo RAM Pyodide trên TECNO SPARK 20 | Mặc định: RAM nếu file < 10 MB, file tạm `/tmp` nếu lớn hơn; chỉ giữ snapshot vòng hiện tại (xóa snapshot vòng trước sau khi vòng xong) — vì hoàn lại chỉ cần bản trước vòng hiện tại |
| Q3 | **Nút Hủy hoạt động tới đâu?** Pyodide `runPythonAsync` không ngắt an toàn giữa câu lệnh Python đang chạy. | Cần thử `pyodide.setInterruptBuffer` hoặc cờ kiểm tra giữa các vòng | Hủy chỉ có hiệu lực **giữa các vòng** (dừng sau vòng hiện tại); trong 1 vòng đang chạy thì nút Hủy chuyển thành "Hủy sau vòng này" |
| Q4 | **Clip mocap/FBX không khép (`_clip_loop_closed` False) có nối vòng không?** Nối sẽ bóp méo động tác. | Quyết định ảnh hưởng hành vi R6 | Mặc định: **không nối**, báo rõ + hỏi người dùng (checkbox "Ép nối cả clip không khép" mặc định TẮT) |
| Q5 | **R11 sửa ngón tay như thế nào khi rig CÓ xương ngón?** Chưa có logic sửa ngón nào trong code để dùng lại; chưa có file mẫu có xương ngón + lỗi ngón để hiệu chuẩn ngưỡng. | Cần file mẫu + quyết định thuật toán (làm mượt key ngón? đưa về nghỉ?) | Chặng 2 chỉ làm R11 ở mức cổng kiểm + báo cáo ("có xương ngón nhưng chưa có logic sửa"); logic sửa ngón để vòng riêng sau khi có file mẫu |
| Q6 | **Thứ tự vòng mặc định (§3.3) có cần cho người dùng đổi không?** Đổi thứ tự có thể làm vòng sau vô hiệu vòng trước (vd R8 trước R1). | Ảnh hưởng kiến trúc UI + engine | Mặc định: thứ tự cố định theo §3.3, không cho đổi ở v1; chỉ cho chọn vòng nào chạy |
| Q7 | **Có gộp Fix Rounds vào lệnh `fix` cũ không, hay giữ 2 đường riêng?** Gộp thì 1 đường duy nhất nhưng rủi ro phá workflow cũ; giữ riêng thì 2 đường phải bảo trì song song. | Quyết định kiến trúc lớn | **Giữ riêng ở v1**: `fix` cũ nguyên vẹn, `fix-rounds` là lệnh mới; sau khi Fix Rounds ổn định mới bàn gộp |
| Q8 | **`--include-warn` có nên mặc định BẬT cho vòng R1/R4 không?** Tay xuyên thân ở mức WARN vẫn thấy rõ bằng mắt (vd `Y.arm_pen_L` WARN 22,5/1000 sau `fix`). | Chưa có phản hồi người dùng về việc sửa WARN có đáng thời gian chờ trên điện thoại không | Mặc định TẮT (chỉ FAIL); người dùng tick thêm nếu muốn |
| Q9 | **Đo lại từng vòng dùng fps=5 hay fps cao hơn?** fps=5 rẻ nhưng có thể bỏ sót pop 1 frame (pop đo ở 30 fps trong `cmd_interp`). | Cần đo thời gian chạy thật trên điện thoại | Mặc định fps=5 cho đo lại từng vòng; đo cuối cùng sau tất cả vòng dùng fps=30 (1 lần) để chốt số |
| Q10 | **Báo cáo vòng sửa có đẩy lên GitHub không?** File `*_fixrounds.json` là báo cáo theo từng lần chạy, không phải tài liệu thiết kế. | Quyết định về repo | Không đẩy báo cáo từng lần chạy lên GitHub (chỉ giữ local / tải về từ trình duyệt); chỉ đẩy code + tài liệu này |

---

## Phụ lục A. Nguồn đọc khi viết tài liệu này

- `scripts/rigclaude.py` (6.099 dòng): đọc toàn bộ dispatch `main()` + các hàm
  `fix_weights`, `fix_structure`, `fix_animation`/`_fix_animation_pass`,
  `cmd_legfix`, `cmd_armfix`, `cmd_wrist/elbow/shoulder`, `cmd_smooth`,
  `cmd_secondary`, `cmd_posfix`, `cmd_loopfix`, `cmd_rootextract`,
  `cmd_meshfix`, `cmd_armpen`, `cmd_legasym`, `cmd_fixreport`, `optimize`/
  `reduce_keys`. Đếm lệnh: `--help` + AST (58 `add_parser`).
- `~/workspace/.shot-ht2v21-fix/before.json` + `after.json` (746 mục/file):
  đếm lại theo khóa `(id, clip)` — xem §2.2 (lưu ý chênh lệch với bản tóm tắt
  trước: "22 sửa được / 15 FAIL mới").
- `scripts/diagnosis_rules.json` (718 luật) + `scripts/rigclaude_test.py`
  (tên nhóm ở dòng ~6114, ~6222).
- `RigPython.html` (dòng ~393 danh sách 9 file, ~630 vòng fetch, ~941 chuỗi fix,
  ~1006 `runFixInBrowser`).
- Hồ sơ các vòng sửa tay trước đây (Tăng Nhân/Không Kiến: thước bề mặt độc lập;
  tay đơ + secondary; loop seam) — tham khảo cách làm, không copy code.

## Phụ lục B. Những gì chặng 1 KHÔNG làm (để coordinator kiểm)

- Không sửa file `.py` nào, không sửa HTML, không động file nhị phân, không
  động repo khác, không đẩy GitHub.
- Không sửa logic test/ngưỡng, không sửa 4 false positive đang mở.
- Không quyết các câu hỏi §8.
- File duy nhất tạo mới: `docs/FIX-ROUNDS.md` (tài liệu này).

## 9. Trạng thái triển khai (chặng 2A — engine + CLI, 2026-12-03, chưa đẩy)

> File: `scripts/rigclaude_fix_rounds.py` (mới). CLI: `rigclaude.py fix-rounds`
> (lệnh thứ 59 — đếm lại bằng AST: 59 `add_parser`). Không sửa HTML (đội UI
> làm song song), không sửa logic test/ngưỡng, không sửa 4 false positive.

### 9.1 Bảng trạng thái từng vòng

| Vòng | Trạng thái | Cách làm thật |
|---|---|---|
| R14 Skin weights | ✅ Xong | Dùng lại `fix_weights` rebuild (smooth 6, power 4.0). Không thử `weld` trước: weld chỉ xử lý đỉnh trùng, không dịch chuyển `A.strain`/`A.flip`. |
| R13 Mesh | ✅ Xong | Dùng lại `cmd_meshfix` nguyên xi. Có cổng chặn UV seam dày (`GEN_E_uv_*`/`U1.*` FAIL → bỏ qua, báo "cần Blender"). |
| R9 Xuyên đất | ✅ Xong | Tách `_fix_animation_pass(ground=True)` — chỉ bước ground. |
| R12 Root motion | ✅ Xong (hẹp) | Mới: zero-drift tuyến tính Hips XZ cho clip tại chỗ (không khớp `LOCO`, drift > 2% H). Clip di chuyển thật để nguyên. **Không** tự gọi `rootextract` (phép biến đổi toàn file, không phải sửa lỗi). |
| R4 Chân trượt | ✅ Xong | Tách `_fix_animation_pass(plant=True)` — chỉ bước plant. |
| R5 Gối/khuỷu | ✅ Xong | Tách `_fix_animation_pass(hinge=True)` + kẹp biên độ mới: 1 frame không xoay khớp chi quá 60° so với trước vòng (chặn hồi quy `A.hyper` 0° → 180°). |
| R1 Tay xuyên thân | ✅ Xong | `_fix_animation_pass(collide=True)` 1 lượt + 2 giới hạn mới: làm mượt vector xoay thêm vào (Gauss σ=2) + kẹp tốc độ vai ≤ 10°/frame. Đo bằng cả 2 thước ở bước kiểm (thước Y trong bộ test + `X.clip.*.handpen` là luật kề). |
| R2 Cổ tay xoắn | ✅ Xong (mới) | Gỡ xoắn Hand quanh trục cẳng tay về trung vị của chính clip (đúng định nghĩa biên độ max−min của `H.wrist_twist`); chỉ xoay Hand, không đổi vị trí bàn tay. Không dùng `GEN_3A_forearm_twist` làm luật vào vòng (false positive đang mở). |
| R3 Bàn tay + secondary | ⚠️ Xong một phần (mới) | Làm mượt key xoay Hand (cửa sổ 3) + thêm key Hand cho tay đơ (0 key + tay đi > 0,5 m, theo 1/2 xoay cẳng tay — ghi rõ là "vẽ thêm"). **Giới hạn:** `H.palm_rest` KHÔNG sửa được bằng key animation vì đó là bind pose — cần rebind trong Blender. |
| R6 Vòng lặp | ✅ Xong | Dùng lại `cmd_loopfix` nguyên xi (chỉ clip `LOOP_RE2`, lệch ≥ 10 mm). Clip không khép mặc định không nối (Q4). |
| R7 Pop chuyển clip | ✅ Xong (mới) | Trộn 5 frame cuối clip A về tư thế đầu clip B (slerp/lerp), chỉ cặp lệch ≥ 10 mm; bỏ qua khi clip A khép vòng (trộn sẽ phá loop của A). |
| R8 Jitter/pop góc | ✅ Xong (mới) | Làm mượt theo khớp (chỉ khớp có pop/jerk FAIL, cửa sổ 3) + plant lại chân sau khi mượt. **Chưa làm:** xóa key lỗi đơn lẻ trước khi mượt (để vòng sau). |
| R10 COM/ZMP | ✅ Xong, phạm vi hẹp (mới) | Dịch Hips XZ về tâm polygon đỡ (đoạn nối 2 bàn chân chạm đất), ≤ 30 mm/frame. Chỉ chỉnh tư thế, không mô phỏng vật lý. Không dùng `GEN_AS_com_height_guard` làm luật vào vòng (false positive đang mở). |
| R11 Ngón tay | ❌ Chưa làm được | Chỉ cổng kiểm + báo cáo (Q5): rig mitten → "không sửa được — không bịa xương ngón"; rig có xương ngón → "chưa có logic sửa (cần file mẫu + hiệu chuẩn)". Không chạm file. |

### 9.2 Lệch khỏi thiết kế §4 (ghi rõ để đội UI không lệch theo)

1. **R14** không thử `weld` trước (lý do ở bảng trên).
2. **R12** không tự gọi `rootextract` cho clip di chuyển thật (lý do ở bảng trên).
3. Báo cáo JSON thêm trường `false_positive_watch` + trạng thái vòng
   `not_implemented` (thiết kế §4.2 chỉ liệt kê kept/rolled_back/skipped) —
   cần thêm để báo cáo trung thực vòng chưa làm được (R11).
4. Đo cuối cùng dùng fps=5 như đo lại từng vòng (thiết kế §8 Q9 đề xuất
   fps=30 cho đo cuối — chưa làm, để chặng 3 quyết khi có số thời gian trên
   điện thoại).
5. Snapshot Q2 đã quyết trong code: RAM nếu file ≤ 10 MB, file tạm nếu lớn
   hơn; chỉ giữ snapshot vòng hiện tại (xóa sau khi vòng xong).

### 9.3 Kết quả chạy thử nhanh trên HT2 v2.1 (chặng 2A, fps=5)

> Baseline fps=5: score 88 cũ / 68 mới, FAIL 77, WARN 72 (746 mục) — khớp
> `before.json` (87/68, 77 FAIL) trong sai số do fps (mặc định `run()` là
> fps=15; Fix Rounds đo ở fps=5 như `fix-report` để rẻ trên điện thoại).

## 9.4 Trạng thái triển khai (v1.1 — hoàn thiện engine, 2026-12-03, chưa đẩy)

> Engine `scripts/rigclaude_fix_rounds.py` v1.1 + `rigclaude.py`
> (`_fix_animation_pass`) + 1 guard crash trong `rigclaude_test.py`.
> Không sửa HTML, không sửa logic test/ngưỡng, không sửa 4 false positive.

### 9.4.1 Nguyên nhân gốc của 0/14 vòng được giữ (chặng 2A)

Chạy `--all` chặng 2A trên HT2 v2.1 cho 0/14 giữ (11 rolled_back,
3 skipped), file ra gần như bằng file vào (88/68 → 88/68). Chẩn đoán
bằng số liệu thật (probe từng vòng riêng, đo lại đầy đủ fps=5):

1. **BUG LƯỢNG TỬ HÓA — nguyên nhân lớn nhất (ảnh hưởng R1/R4/R5/R8/
   R9/R10/R12):** file HT2 dùng `KHR_mesh_quantization` (POSITION
   int16). `rigclaude_test.run()` gọi `rc.dequantize_view()` trước khi
   đo, nhưng engine sửa thì KHÔNG — nên `SkinMesh.height` trả về
   **65534 thay vì ~2 m** và mọi ngưỡng theo H đều sai, đồng thời
   `lbs()` trộn ma trận skin (mét) với đỉnh mesh (số int thô):
   - R12: ngưỡng drift = 0,02 × 65534 m = **1310 m** trong khi drift
     thật 572 mm → không bao giờ kích hoạt (fix_notes: không clip nào
     drift, dù `U.root_drift` FAIL 28,6%).
   - R1/collide: `arm_push` đo trên hình học rác → `unclip = 0` frame
     (ghi chú "gỡ xuyên thân 0 frame") dù `Y.arm_pen` FAIL tới
     76,6 đỉnh/1000.
   - R4/plant: dải khóa tính theo H sai → khóa chân **mọi frame**
     (900 frame, kể cả lúc đá/lộn) thay vì chỉ khi chân chạm đất.
   - R9/ground: `hip_dy` luôn 0 ("nâng hông 0 frame").
   - **Sửa:** gọi `dequantize_view()` trước khi dùng `SkinMesh`
     trong `_fix_animation_pass` (chữa luôn lệnh `fix` chung) và trong
     các `_fix_r*` dùng mesh (R3/R10/R12/R14). Sau sửa: R1 gỡ xuyên
     **1034 frame** (Y 0 → 100 ở probe riêng), R12 zero-drift 572 mm
     → 0 mm, R4 khóa 598 frame (chỉ khi chân gần đất). **Không gỡ**
     khai báo `KHR_mesh_quantization` khỏi `extensionsUsed`: NORMAL
     vẫn là BYTE (5120), chỉ hợp lệ khi extension còn khai báo (bảng
     `ALLOWED_Q`); gỡ đi sinh `S.MESH_PRIMITIVE_ATTRIBUTE_INVALID_TYPE`
     FAIL mới + mất `S.valid` (đã gặp trong probe, đã sửa).
2. **THUẾ GHI LẠI CLIP — `_write_clip` ghi toàn bộ clip ở 30 fps**
   kể cả khi sửa không đổi gì: `anim_bytes` 17,6% → **54,5%**
   (`GEN_P1_anim_bytes` PASS → WARN) nên mọi vòng ghi-clip đều bị
   phạt `P1 -12` vô cớ (R1/R5/R7 đều có `P1 -12` trong `group_deltas`
   dù luật mục tiêu không đổi; `A1 +40` đi kèm do mật độ key tăng).
   Ngược lại `_fix_animation_pass` chỉ ghi khớp đổi nên không bị
   (R4/R9 không có `P1 -12`). **Sửa:** `_write_clip` chỉ ghi kênh
   (node, path) lệch thật so với mẫu gốc (xoay > 1e-4 rad, dịch
   > 1e-6 m), giữ nguyên sampler gốc cho kênh còn lại. Kiểm chứng:
   ghi lại không đổi gì → 404 sampler + `anim_frac` 0,176 giữ nguyên.
3. **Tiêu chí hoàn lại quá chặt ở nhóm vi mô:** nhóm `P1` chỉ có
   4 luật chấm điểm (3 grade + 1 PASS/INFO) nên 1 luật lật = 12
   điểm — xem §3.4 (miễn trừ nhóm trọng số 0,01 khỏi điều kiện 3;
   điều kiện 2 vẫn áp dụng cho mọi luật). Cơ chế loại trừ
   `unstable_ids` (luật đổi clip gán giữa 2 lần chạy, vd
   `Y.arm_pen_R` clip `Run` → `''`, `H.hand_body`
   `ToanPhongCuoc_FBX` → `Run`) và 4 false positive trong
   `_new_fails` đã kiểm chứng là **đúng** (đọc code + đối chiếu
   JSON) — không phải nguyên nhân 0/14.
4. **Logic sửa của từng vòng yếu/khác `fix` chung ở 3 chỗ:**
   - R5: `hinge` 0 frame lật (A.hyper đã 0° từ đầu) — luật mục tiêu
     thật là `Z.knee_asym` FAIL 33° (lệch gối L/R ở thế tấn, có thể
     là thế đứng cố ý) mà hinge không sửa được.
   - R13/meshfix: hàn theo POSITION làm sập UV seam → `E.uv_overlap`
     65 → 26636 FAIL + `E.inv_normals` 0 → 206 FAIL (dù `E.dup_verts`
     53% → 0%, `E.islands_raw` 1083 → 2).
   - R14/skin rebuild: cải thiện Y +29 nhưng `A.flip@Run` WARN →
     FAIL (1,19% → 3,38%) — thử `smooth 2 / power 2.0` vẫn FAIL
     (3,61%), thậm chí strain còn tệ hơn; không phải do tham số.
5. **Bug crash thật:**
   - R3: `UnboundLocalError` — `rig.joints[ln]` ở vế phải của phép
     gán `hn, ln = ...` (phải là `rig.joints[lk]`). Đã sửa; R3
     chạy hết 4 clip, không crash.
   - `rigclaude_test.py:2766` `check_geometry`: `np.percentile`
     trên mảng `dens` rỗng → `IndexError` khi không còn tam giác nào
     đo được (gặp ở log chạy 1 sau khi meshfix làm UV/diện tích về
     0). Đã thêm guard ghi `G.texel` INFO "không đo được" thay vì
     crash (không đổi ngưỡng).

### 9.4.2 Thay đổi ở v1.1 (so với 2A)

| Thay đổi | File | Vì sao |
|---|---|---|
| `dequantize_view()` trước `SkinMesh` | `rigclaude.py::_fix_animation_pass`, `rigclaude_fix_rounds.py::_dequantize` (R3/R10/R12/R14) | §9.4.1 (1) |
| `_write_clip` chỉ ghi kênh đổi thật | `rigclaude_fix_rounds.py` | §9.4.1 (2) |
| Miễn nhóm vi mô (trọng số 0,01) khỏi điều kiện nhóm tụt > 5 | `rigclaude_fix_rounds.py::GROUP_DROP_EXEMPT`, §3.4 | §9.4.1 (3) |
| R1: Gauss σ 2 → 3 → 5, cap vai 10° → 7°/frame | `rigclaude_fix_rounds.py` | `Q.hand_jitter` 19,8 → 20,5 mm (FAIL > 20 mm) ở probe v1; σ=5 chỉ đưa về 20,4 mm — jitter thêm vào theo biến thiên của lực đẩy trên thang ~300 ms, không phải thành phần tần số cao (xem §9.4.3 R1 v2) |
| R1: taper về 0 ở 2 đầu clip khep vong (5 frame) | idem | `A.loop` PASS → WARN (loop seam 0 → 3,8 mm) ở probe v1 |
| R1: cân bằng vung vai L/R (giữ `M.shoulder_asym` ≤ 19°) | idem | `M.shoulder_asym@Run` 18,6° WARN → 33,0° FAIL (FAIL > 20°) ở probe v1 |
| R1: LUÔN ghi xoay đã xử lý (kể cả khi vector đẩy ≈ 0) | idem | **Bug v2:** `continue` khi góc đẩy ≈ 0 làm ovs_post giữ nguyên xoay thô của collide thay vì khôi phục về pre — cân bằng asym (hệ số 0) và làm mượt đều vô tác dụng ở những frame đó; `M.shoulder_asym@Run` vẫn FAIL dù đã scale 0 |
| R7: cửa sổ trộn thích ứng (lệch/40 mm, kẹp 5..30 frame) + loại chuỗi chân + smoothstep | idem | Trộn 1217 mm trong 5 frame sinh `N.hips_accel` + `Q.hand_jitter` FAIL mới ở probe v1 |
| R7: khôi phục vòng `for j in range(w):` bị mất khi sửa v2 | idem | **Bug v2:** thân vòng trộn nằm sau `continue` nên không bao giờ chạy (mã vẫn hợp lệ, `py_compile` không bắt được); `_write_clip` nhận ovsA chưa sửa nên không ghi gì — file ra = file vào, C.pop đứng yên, nhưng note vẫn ghi "đã trộn" |
| R8: bỏ bước plant lại chân sau khi mượt | idem | Plant lại làm `V.pop_max` 40,9° → 49,0° + 4 FAIL mới ở probe v1 |
| R3: `rig.joints[ln]` → `rig.joints[lk]` | idem | §9.4.1 (5) |
| Guard `dens` rỗng ở `G.texel` | `rigclaude_test.py::check_geometry` | §9.4.1 (5) |
| `detect_after` = `detect_before` khi vòng skipped | `rigclaude_fix_rounds.py::apply_round` | Báo cáo trước đây để trống (hiện `None` khi so sánh) |
| Engine v1.0 → v1.1 | `rigclaude_fix_rounds.py::VERSION` | — |

### 9.4.3 Kết quả probe từng vòng riêng (fps=5, baseline 88/68, FAIL 77 / WARN 72 trên 746 mục)

> Mỗi vòng chạy riêng trên bản sao file gốc + đo lại đầy đủ. Cột "FAIL
> mới" đã loại trừ `S.MESH_PRIMITIVE_ATTRIBUTE_INVALID_TYPE` (artifact
> do gỡ khai báo extension — đã sửa, xem §9.4.1 (1)) và các id đổi clip
> (`unstable_ids`, engine loại trừ).

| Vòng | Điểm mới | FAIL mới thật | V.pop_max | Kết luận |
|---|---|---|---|---|
| R14 Skin weights | 68 → 68 | `A.flip@Run` | 40,9° | Y +29 nhưng flip hồi quy cả 2 bộ tham số → hoàn lại |
| R13 Mesh | 68 → 69 | `E.inv_normals`, `E.uv_overlap`, `GEN_BAS_texel_spread` | 40,9° | Hàn sập UV seam → hoàn lại |
| R9 Xuyên đất | 68 → 68 | — | 40,9° | `A.ground` đã PASS; `GEN_AS_ground_pen` không phải việc của bước ground → không đổi |
| R12 Root motion | 68 → 69 | — | 40,9° | Zero-drift 572 mm → 0; U +15, C +12 → **giữ** |
| R4 Chân trượt | 68 → 68 | `D.foot_rom_R`, `J.load_split`, `L.toe_sink`, `X.bone.foot_R` | 51,9° | Plant đúng-H vẫn không sửa được `A.slide` (23,9% → 27,6%) mà còn sinh hồi quy → hoàn lại |
| R5 Gối/khuỷu | 68 → 68 | — | 40,9° | Hinge 0 frame lật; `Z.knee_asym` không sửa được bằng hinge → không đổi |
| R1 Tay xuyên thân (v1) | 68 → 69 | `M.shoulder_asym@Run`, `Q.hand_jitter`, `Q.hand_jitter_L` | 40,9° | Y 0 → 100 nhưng 3 FAIL mới → hoàn lại (v2 xem dưới) |
| R1 Tay xuyên thân (v2, σ=3, chưa sửa bug khôi phục) | 68 → 68 | `M.shoulder_asym@Run`, `Q.hand_jitter`, `Q.hand_jitter_L` | 40,9° | Cân bằng asym đã scale Run về 0/0 nhưng bug khôi phục làm xoay thô collide vẫn còn → cùng 3 FAIL mới; Y 0 → 100 |
| R1 Tay xuyên thân (v2, σ=5, đã sửa bug khôi phục) | 68 → 68 | `Q.hand_jitter`, `Q.hand_jitter_L` | 40,9° | `M.shoulder_asym@Run` HẾT FAIL (khôi phục đúng); Y 0 → 58 (Run về gốc do asym, 3 clip còn lại giữ đẩy); chỉ còn jitter: RMS tay `ToanPhongCuoc_FBX` L 19,8 → 20,4 mm (FAIL > 20) — σ=5 không cứu được vì jitter thêm vào theo biến thiên lực đẩy (~5,3 mm RMS, cần ≤ 2,8 mm) → hoàn lại. Hướng tiếp theo (chưa làm): đẩy có độ lớn hằng số theo clip thay vì theo độ xuyên từng frame |
| R3 Bàn tay + secondary | 68 → 68 | — | 40,9° | Không crash nữa nhưng làm mượt Hand không đổi luật mục tiêu nào → không đổi |
| R7 Pop chuyển clip (v1) | 68 → 68 | `B.clip_end`, `GEN_PH_com_jerk`, `N.hips_accel`, `Q.hand_jitter` ×3 | 40,9° | C +12, U +15 nhưng trộn 5 frame quá nhanh → hoàn lại (v2 xem dưới) |
| R7 Pop chuyển clip (v2, bug vòng lặp) | 68 → 68 | — | 40,9° | Vòng trộn không chạy (bug §9.4.2) — file ra = file vào, không luật nào đổi → hoàn lại vì luật mục tiêu không cải thiện |
| R7 Pop chuyển clip (v2, đã sửa bug) | 68 → 69 | — | 40,9° | Trộn 30 frame thật: C +12, U +15, Y +6; lệch biên lớn nhất 1217 mm → 795 mm (cửa `ToanPhongCuoc_FBX`→Walk: tay về 0, còn 251 mm ở ngón chân do chân không trộn; cửa Run→`ToanPhongCuoc_FBX` 795 mm không trộn được vì Run khép vòng) → **giữ** |
| R8 Jitter/pop (v1) | 68 → 68 | `D.foot_rom_R`, `L.slide_L`, `L.toe_sink`, `X.bone.foot_R` | 49,0° | Toàn bộ hồi quy từ bước plant lại, không phải từ làm mượt → hoàn lại (v2 bỏ plant) |
| R8 Jitter/pop (v2, chỉ làm mượt) | 68 → 68 | `L.toe_sink` | 40,9° | `V.pop_max` giữ 40,9° (pop là chuyển động nhanh thật ở cú đá `ToanPhongCuoc_FBX`, không phải glitch 1 frame — làm mượt 3 frame không hạ được); làm mượt chân vẫn làm mũi chân chìm → hoàn lại |
| R10 COM/ZMP | 68 → 68 | — | 40,9° | COM đã trong polygon đỡ ở mọi frame → không đổi |
| R2 Cổ tay xoắn | — | — | — | Skipped: không có luật mục tiêu FAIL (chỉ WARN 31°) |
| R6 Vòng lặp | — | — | — | Skipped: không có luật mục tiêu FAIL |
| R11 Ngón tay | — | — | — | Skipped: không có luật mục tiêu FAIL; rig mitten (chỉ xương ngón trỏ) → không sửa ngón, không bịa xương |

### 9.4.4 Kết quả `--all` cuối (v1.1, fps=5)

> Lệnh: `python3 scripts/rigclaude.py fix-rounds hoathuong2_4clips_v2_1.glb ht2_fixrounds_v11.glb --all --report ht2_fixrounds_v11.md --json ht2_fixrounds_v11.json` (chạy 2230 s ≈ 37 phút). File ra + báo cáo trong thư mục làm việc của đội Fix Rounds (không đẩy GitHub). Đo cuối độc lập lại file ra bằng `measure()` cho cùng số: **88 / 69**.

| | Trước | Sau `--all` |
|---|---|---|
| Điểm cũ / mới | 88 / **68** | 88 / **69** (+1) |
| FAIL (legacy) / WARN | 10 / 19 | **10** / 20 |
| `V.pop_max` | 40,9° FAIL | **40,9° FAIL (không đổi)** |
| Vòng giữ / hoàn lại / bỏ qua | — | **2 / 9 / 3** |

**Mục tiêu ≥ 70 KHÔNG ĐẠT — thiếu 1 điểm (báo thẳng, không làm tròn).** Lý do: 2 vòng giữ (R12, R7) cải thiện CHỒNG LẤN nhau — đo riêng mỗi vòng đều 68→69 (cùng C +12, U +15), gộp lại vẫn 69 chứ không 70. R12: C +12, A −1, B +7, U +15; R7 (sau R12): chỉ còn Y +6. Cần thêm 1 vòng nữa giữ được mới đạt 70 — ứng viên gần nhất là R1 (Y +58 riêng lẻ) nhưng bị chặn bởi `Q.hand_jitter` (xem dưới).

**Vòng giữ (2):** R12 Root motion (zero-drift 572 mm → 0; `U.root_drift@ToanPhongCuoc_FBX` FAIL 28,6% → PASS 0,0%); R7 Pop chuyển clip (trộn 25 frame — lệch 1016 mm sau R12, khác 1217 mm lúc đo riêng; `C.pop_hip` FAIL 572 mm → PASS 7 mm, `C.pop_max` 1217 → 795 mm, `C.pop_wrist` 832 → 438 mm).

**Vòng hoàn lại (9):** R14 (`A.flip@Run`), R13 (`E.inv_normals`, `E.uv_overlap`, `GEN_BAS_texel_spread`), R9 (luật mục tiêu không cải thiện), R4 (`X.bone.foot_R`, `L.toe_sink`, `D.foot_rom_R`, `J.load_split`; D −10, J −15), R5 (không cải thiện), R1 (`Q.hand_jitter`, `Q.hand_jitter_L`; Q −8; Y +58 nhưng jitter RMS tay `ToanPhongCuoc_FBX` L 19,8 → 20,4 mm, FAIL > 20), R3 (không cải thiện), R8 (`L.toe_sink`, `GEN_3A_effector_pop` — thêm FAIL thứ 2 so với probe riêng do tương tác sau R7; B −7, L −7), R10 (không cải thiện).

**Vòng bỏ qua (3):** R2, R6, R11 (không có luật mục tiêu FAIL).

**Nhóm đổi điểm:** C 38→50, U 67→82, Y 0→6, B 50→57, A 79→78. **Đổi trạng thái luật:** 4 cải thiện (`C.pop_hip` FAIL→PASS, `U.root_drift@ToanPhongCuoc_FBX` FAIL→PASS, `Y.arm_pen_frames` FAIL→WARN 22%→17%, `GEN_3A_effector_pop` FAIL→WARN 3→2 pop) và 1 hồi quy về WARN (`GEN_AS_foot_slide_abs` PASS 6,4 mm → WARN 109,8 mm — trộn R7 dịch hông làm bàn chân trượt trong lúc tiếp đất; là WARN, không phải FAIL, nên không vi phạm tiêu chí "không sinh FAIL mới", nhưng ghi rõ ở đây). **Không có FAIL mới nào** trong file cuối; `S.MESH_PRIMITIVE_ATTRIBUTE_INVALID_TYPE` xuất hiện **0 lần** (artifact strip extension đã hết). `GEN_P1_anim_bytes` PASS 17,6% → 19,3% (vẫn PASS — `_write_clip` chỉ ghi kênh đổi thật đã chặn phình anim).

**Lưu ý CLI:** `--report` và `--json` cùng cho thì JSON báo cáo ghi vào đường `--report` (`report_path = A.report or A.json`); file `.md` ở lần chạy này thực chất là JSON. `unstable_ids` ở lần chạy này: 18 id (xem cuối báo cáo JSON); `false_positive_watch`: chỉ `GEN_3A_forearm_twist@`.

**Cần gì thêm để đạt 70:** giữ được R1 mà không vượt `Q.hand_jitter` 20 mm — hướng đã xác định nhưng chưa làm: đẩy có độ lớn HẰNG SỐ theo clip (thay vì theo độ xuyên từng frame) để triệt thành phần jitter theo biến thiên lực đẩy (~5,3 mm RMS, cần ≤ 2,8 mm); hoặc vòng mới xử lý `GEN_AS_foot_slide_abs` / `A.slide` để lấy điểm nhóm L/A. Không nên nới tiêu chí hoàn lại (đang đúng: mọi vòng hoàn lại đều có FAIL mới thật hoặc luật mục tiêu không cải thiện).
