"""Bo test mo rong dot 1b (ext5) — GOP LUAT MOI vong 1b (2026-12-03).

Nguon (chi lay y tuong + nguong, VIET LAI logic bang Python/numpy tren du lieu GLB,
KHONG import/copy code cua ho):
- cgltf (jkuhlmann/cgltf, MIT) — 8 muc M1-M8, nhom S. M8 (he so cubic x3) TRUNG
  GEN_S_anim_output_invalid_count (da co `exp *= 3`) -> BO QUA, chi gop M1-M7.
- 3d-animator-skill (studioigor, MIT) — 35 luat (nhom K moi de xuat NHUNG 'K' da la
  Retarget readiness nen dung nhom moi 'KF' cho face/lip-sync/identity; cac luat
  khac dung nhom goc D/A/W/B/R/H/O/L/E).
- glTF-Transform inspect (donmccurdy/glTF-Transform, MIT) — 2 luat VRAM, nhom P.
  ID 2 luat VRAM nay (GEN_GT_vram_texture, GEN_GT_keyframe_density): dot 2 BAS-38
  gop chung phan VRAM vao day, KHONG dem 2 luat nay 2 lan.
- meshoptimizer / gltfpack (zeux/meshoptimizer, MIT) — 1 luat, nhom U.
- VRM humanoid (vrm-c/vrm-specification CC0-1.0, pixiv/three-vrm MIT,
  godotengine/godot MIT, Unity docs) — 22 muc VRM-H-01..22, TRU H-13 (sua sai Godot
  15->17 da lam o dot 1a) -> 21 luat. Nhom 'V' da la Interpolation/giat, 'VR' da la
  VRM validator (ext4) nen dung nhom moi 'VH' cho cac luat VRM-profile; 5 luat
  generic (H-05/H-06/H-20/H-21/H-22) dat nhom R hien co, H-11 (Godot 17) dat nhom C.
- UniVRM (vrm-c/UniVRM, MIT) — 10 luat UVRM-01..10: gop 5 (01/02/03/04/10, nhom VH);
  BO QUA 5: UVRM-05 (= GEN_VR_vrm15, 15 xuong bat buoc), UVRM-06 (= GEN_S_rig_structure,
  1 root + parent ton tai), UVRM-07 (GLB khong co co active/inactive nhu Unity),
  UVRM-08 (= GEN_R_joints_index_duplicate), UVRM-09 (= GEN_S_rig_structure, trung ten).

Tong moi thuc te: 7 + 35 + 2 + 1 + 21 + 5 = 71 luat -> 552 + 71 = 623 luat (dem bang AST).
Nhom moi: 'KF' (face/lip-sync/identity) va 'VH' (VRM humanoid/UniVRM), trong so 0,01
nhu cac nhom ext.

NGUONG DE XUAT (ghi ro *_PROPOSAL, da hieu chinh bang 5 file mau — xem cuoi file):
- VRM-H-03 dung sai scale dong nhat 1e-3 (file mau lech toi da ~4e-6 do float32).
- VRM-H-05 xuong suy bien < 1e-4 m.
- VRM-H-06 doi xung L/R: PASS <=5%, WARN 5-15%, FAIL >15% (fix4 upperLeg lech 5,3%
  -> WARN dung, hông trai lech that).
- VRM-H-14..18 goc T-pose 20°/25°/45° la DE XUAT (spec khong cho so); UVRM-02 co
  nguong THAT dot >= 0.8 (~37°) thay cho cac goc de xuat do — giu ca 2, ghi ro.
- K8/K9/K10 (SSIM/landmark/blink-diff) can anh goc + render + MediaPipe, khong do
  duoc tu GLB -> INFO, ghi ro gioi han. K1/K6/K7 dung proxy (khong co phoneme trong
  GLB — xem chi tiet tung luat). A3/R1/E1 cung INFO vi thieu du lieu nguon (step
  event / clip goc / subdivision).

Luu y ky thuat: 'indices' la khoa cua primitive, KHONG phai cua attributes.
"""
import math
import re

import numpy as np

import rigclaude as rc

try:
    import rigclaude_test as T
except Exception:  # chay doc lap: mot so check dung T.* se bo qua
    T = None

FPS = 30.0

DIAG_RULES_EXT5 = [
    # --- cgltf (MIT) — nhom S ---
    dict(prefix='GEN_CG_meshopt_buffer', rule='GEN_CG_meshopt_buffer',
         cause='BufferView EXT_meshopt_compression trỏ tới buffer không tồn tại hoặc thiếu (offset+size vượt buffer) — file nén meshopt hỏng, decode sẽ lỗi.',
         fix='Xuất lại file không nén meshopt, hoặc nén lại bằng gltfpack đúng bản.', priority='high'),
    dict(prefix='GEN_CG_meshopt_stride', rule='GEN_CG_meshopt_stride',
         cause='Stride meshopt không khớp stride bufferView, hoặc size != stride × count — layout nén sai, decode lệch.',
         fix='Nén lại bằng gltfpack (không sửa tay stride).', priority='high'),
    dict(prefix='GEN_CG_meshopt_mode', rule='GEN_CG_meshopt_mode',
         cause='Mode meshopt không hợp lệ; mode attributes: stride phải chia hết cho 4 và ≤ 256; mode triangles: count phải chia hết cho 3.',
         fix='Nén lại bằng gltfpack đúng mode (attributes/triangles/indices).', priority='high'),
    dict(prefix='GEN_CG_meshopt_index_stride', rule='GEN_CG_meshopt_index_stride',
         cause='Mode triangles/indices: stride chỉ được 2 hoặc 4 byte; filter phải là none.',
         fix='Nén lại index bằng gltfpack (stride 2/4, không filter).', priority='high'),
    dict(prefix='GEN_CG_meshopt_filter', rule='GEN_CG_meshopt_filter',
         cause='Filter meshopt không khớp stride: octahedral → stride 4/8, quaternion → stride 8 — filter sai làm giải nén sai hướng/quay.',
         fix='Nén lại bằng gltfpack với filter đúng stride.', priority='high'),
    dict(prefix='GEN_CG_morph_weights_count', rule='GEN_CG_morph_weights_count',
         cause='mesh.weights_count != số morph target của primitive, hoặc target_names_count != targets_count — trọng số morph lệch target, engine áp sai mặt.',
         fix='Xuất lại mesh với đủ weights/targetNames khớp số target.', priority='high'),
    dict(prefix='GEN_CG_node_weights_count', rule='GEN_CG_node_weights_count',
         cause='Node có mesh: node.weights_count != số morph target của mesh — trọng số node lệch target.',
         fix='Xuất lại node với weights khớp số target của mesh.', priority='high'),
    # --- 3d-animator (MIT) — nhom KF moi ---
    dict(prefix='GEN_KF_pp_closure', rule='GEN_KF_pp_closure',
         cause='Môi không khép kín ở âm p/b/m: mouthClose không đạt ≥ 0.9 và giữ ≥ 40 ms — nói mà môi không chạm nhau.',
         fix='Key mouthClose lên ≥ 0.9 đúng nhịp âm p/b/m (giữ ≥ 40 ms).', priority='high'),
    dict(prefix='GEN_KF_jaw_chatter', rule='GEN_KF_jaw_chatter',
         cause='Jaw rung (chatter): 2 đảo chiều liên tiếp, mỗi lần |Δjaw| > 0.12 trong 3 frame — hàm giật như máy.',
         fix='Làm mượt curve jawOpen (xóa key đảo chiều), kiểm lại bằng rigclaude_test.py.', priority='high'),
    dict(prefix='GEN_KF_curve_range', rule='GEN_KF_curve_range',
         cause='Shape ARKit ngoài [0, 1], góc đầu ngoài ±4°, hoặc NaN/vô cực — curve hỏng, mặt biến dạng.',
         fix='Kẹp shape về [0, 1], kẹp góc đầu ±4°, xóa key NaN.', priority='high'),
    dict(prefix='GEN_KF_max_jaw', rule='GEN_KF_max_jaw',
         cause='jawOpen tối đa > 0.95 — hàm mở quá trần, mặt há quá đà.',
         fix='Kẹp jawOpen ≤ 0.95 (soft knee từ 0.75).', priority='medium'),
    dict(prefix='GEN_KF_blink_count', rule='GEN_KF_blink_count',
         cause='Số blink bất thường theo độ dài clip (0 blink ở clip dài mà không phải shout/terror/pain) — mắt đơ.',
         fix='Thêm blink tự nhiên (eyeBlink vượt 0.95) theo nhịp nói.', priority='low'),
    dict(prefix='GEN_KF_pp_jaw_clamp', rule='GEN_KF_pp_jaw_clamp',
         cause='Lúc môi khép (mouthClose ≥ 0.9, proxy cho âm p/b/m vì GLB không có phoneme) mà jawOpen > 0.02 — hàm hở trong khi môi khép.',
         fix='Kẹp jawOpen ≤ 0.02 ở frame môi khép.', priority='medium'),
    dict(prefix='GEN_KF_ff_jaw_clamp', rule='GEN_KF_ff_jaw_clamp',
         cause='Lúc môi gần khép (mouthClose 0.5–0.9, proxy cho âm f/v) mà jawOpen > 0.10 — hàm hở quá khi môi chạm răng.',
         fix='Kẹp jawOpen ≤ 0.10 ở frame môi gần khép.', priority='low'),
    dict(prefix='GEN_KF_identity_ssim', rule='GEN_KF_identity_ssim',
         cause='SSIM trong face oval < 0.89 — mặt rig khác mặt gốc (cần ảnh gốc + render neutral + MediaPipe; không đo được từ GLB).',
         fix='Không đo được từ GLB — cần ảnh gốc + render neutral cùng camera để đo SSIM (sigma 1.5 px).', priority='high'),
    dict(prefix='GEN_KF_identity_landmark', rule='GEN_KF_identity_landmark',
         cause='Sai số landmark (mm, theo khoảng cách mắt 63 mm) lệch baseline — mặt rig lệch mặt gốc (cần ảnh gốc + MediaPipe; không đo được từ GLB).',
         fix='Không đo được từ GLB — cần ảnh gốc + landmark MediaPipe để so với baseline.', priority='high'),
    dict(prefix='GEN_KF_identity_blink', rule='GEN_KF_identity_blink',
         cause='Chênh eyeBlink giữa neutral rig và ảnh gốc > 0.15 — mắt khép/mở hơn gốc (cần ảnh gốc + MediaPipe; không đo được từ GLB).',
         fix='Không đo được từ GLB — cần ảnh gốc để đo blink-diff.', priority='low'),
    dict(prefix='GEN_KF_dead_channel', rule='GEN_KF_dead_channel',
         cause='Kênh blendshape chết: max < 0.05 trong toàn bộ clip — kênh không hoạt động.',
         fix='Kiểm tra target đó có được key không; xóa kênh chết hoặc key lại.', priority='low'),
    dict(prefix='GEN_KF_auto_gain', rule='GEN_KF_auto_gain',
         cause='Kênh cần auto-gain > ×3.0 mới đạt peak 0.95 (peak < 0.32) — biểu cảm quá yếu, tăng gain cũng chỉ khuếch nhiễu.',
         fix='Key lại biểu cảm mạnh hơn (peak ≥ 0.32 để gain ≤ ×3.0).', priority='low'),
    dict(prefix='GEN_KF_gaze_probe', rule='GEN_KF_gaze_probe',
         cause='Hướng nhìn (gaze) lệch khỏi hướng mong muốn — mắt nhìn xuống/lệch khi nên nhìn thẳng.',
         fix='Chỉnh xương mắt / hướng nhìn về phía target.', priority='low'),
    # --- 3d-animator — nhom D ---
    dict(prefix='GEN_3A_mesh_fold', rule='GEN_3A_mesh_fold',
         cause='Morph target gây gập mặt: tam giác có dot(normal, vertex normal smooth 3 pass) < 0, vượt gate max(2×base, 2) — mặt gập ngược ở pose đó.',
         fix='Sửa shape key gây gập (kéo đỉnh về, làm mượt weight vùng gập).', priority='high'),
    dict(prefix='GEN_3A_mesh_tilt', rule='GEN_3A_mesh_tilt',
         cause='Morph target gây nghiêng mặt: dot < 0.5 (> 60° lệch), vượt gate max(2×neutral, 2).',
         fix='Làm mượt shape key vùng nghiêng.', priority='medium'),
    dict(prefix='GEN_3A_mesh_sliver', rule='GEN_3A_mesh_sliver',
         cause='Morph target sinh tam giác dẹt (q = 4√3·A/Σℓ² < 0.1), vượt gate max(2×neutral, 2) — mặt rách/nát khi biến dạng.',
         fix='Sửa topology vùng dẹt hoặc giảm biên độ shape key.', priority='high'),
    dict(prefix='GEN_3A_combo_extremes', rule='GEN_3A_combo_extremes',
         cause='Combo biểu cảm cực đoan (scream/sob/halfblink/wide) gây gập/nghiêng/dẹt vượt gate — mặt nát khi kết hợp nhiều shape.',
         fix='Giảm biên độ combo hoặc sửa shape key thành phần.', priority='medium'),
    dict(prefix='GEN_3A_self_intersection', rule='GEN_3A_self_intersection',
         cause='Tự cắt (self-intersection): capsule forearm/hand chạm capsule chain khác (slack 35%) — tay chìm vào thân ở tư thế nghỉ.',
         fix='Chỉnh tư thế nghỉ / weight vùng tay để capsule không giao nhau.', priority='medium'),
    # --- 3d-animator — nhom A ---
    dict(prefix='GEN_3A_foot_contact', rule='GEN_3A_foot_contact',
         cause='Trượt chân lúc chạm đất (chuẩn đo 3d-animator: floor = p5 cao độ bàn chân; contact khi cao < floor+0.06×chân và tốc độ < 0.35×chân) — slide median lớn.',
         fix='Plant chân khi chạm đất (khóa vị trí bàn chân trong đoạn chạm đất).', priority='high'),
    dict(prefix='GEN_3A_hand_contact', rule='GEN_3A_hand_contact',
         cause='Tay tiếp xúc thân sai: trên plateau giữ contact, gap > 2.5 cm hoặc xuyên sâu > 3 cm — tay lơ lửng hoặc chìm vào thân.',
         fix='Chỉnh key tay để giữ contact sát thân (gap ≤ 2.5 cm, xuyên ≤ 3 cm).', priority='high'),
    dict(prefix='GEN_3A_footstep_sync', rule='GEN_3A_footstep_sync',
         cause='Step event không rơi đúng frame contact chân — tiếng bước / hiệu ứng lệch nhịp (GLB không có kênh step-event nên chỉ kiểm khi file có extras bước chân).',
         fix='Dời step event về đúng frame chân chạm đất.', priority='low'),
    dict(prefix='GEN_3A_weapon_in_body', rule='GEN_3A_weapon_in_body',
         cause='Lưỡi vũ khí nằm trong capsule thân (trừ tay + forearm đang cầm) — kiếm/gậy xuyên người.',
         fix='Chỉnh key tay/vũ khí để lưỡi không chạm thân.', priority='medium'),
    # --- 3d-animator — nhom W ---
    dict(prefix='GEN_3A_playback_rate', rule='GEN_3A_playback_rate',
         cause='Tốc độ phát lại ngoài [0.85, 1.2] so với tốc độ tự nhiên của clip — đi/ chạy bị tua nhanh hoặc chậm giả.',
         fix='Đổi clip hoặc đổi stride, không tăng tốc phát lại.', priority='high'),
    dict(prefix='GEN_3A_cadence_autocorr', rule='GEN_3A_cadence_autocorr',
         cause='Nhịp bước đo bằng autocorrelation cao độ bàn chân (cửa sổ chu kỳ stride 0.4–2.5 s, peak > 0.3×ac[0]) — chỉ báo số cadence (bước/phút).',
         fix='Không cần sửa (INFO). Đọc kèm nhịp Walk/Run của nhóm W.', priority='low'),
    dict(prefix='GEN_3A_natural_speed', rule='GEN_3A_natural_speed',
         cause='Tốc độ tự nhiên của clip (median các cửa sổ 1 s, chống path cong/loop) — chỉ báo số m/s + leg-lengths/s.',
         fix='Không cần sửa (INFO).', priority='low'),
    # --- 3d-animator — nhom B ---
    dict(prefix='GEN_3A_bake_check', rule='GEN_3A_bake_check',
         cause='Clip bake sai: ngón chân thấp nhất lệch chuẩn (walk −0.2…+1.5 cm, idle trong ~1 cm, run flight +25–32 cm) — bake làm chân chìm/bay.',
         fix='Bake lại clip (bake exact = 0.00° so với nguồn), kiểm chiều cao ngón chân.', priority='high'),
    dict(prefix='GEN_3A_effector_pop', rule='GEN_3A_effector_pop',
         cause='Effector pop: 1 frame tay/chân nhanh hơn ~3× các frame kề — chi giật 1 frame.',
         fix='Xóa/làm mượt key pop ở frame báo.', priority='medium'),
    dict(prefix='GEN_3A_angular_pop', rule='GEN_3A_angular_pop',
         cause='Angular pop: chest jump > 200°/s trong 1 frame — thân giật xoay.',
         fix='Làm mượt key xoay chest/hips ở frame báo.', priority='medium'),
    # --- 3d-animator — nhom R/H/O/L/E ---
    dict(prefix='GEN_3A_retarget_check', rule='GEN_3A_retarget_check',
         cause='Retarget sai: dot hướng xương nguồn vs đích lệch 1, hoặc hinge khuỷu/gối lệch 0° — cần cặp source/target để đo, GLB đơn không đo được.',
         fix='Không đo được từ GLB đơn — cần file nguồn + file đích để so dot/hinge.', priority='high'),
    dict(prefix='GEN_3A_ik_reach', rule='GEN_3A_ik_reach',
         cause='Vượt tầm IK: chi giãn quá 1.02× độ dài tối đa giải phẫu (cộng 2 đoạn lúc nghỉ) — giãn xương thật. (Tỉ lệ frame >0.985 chỉ tham khảo: tay thẳng khi đi bộ/võ là bình thường, không chấm.)',
         fix='Kéo target IK vào trong tầm (≤ 1.02× chiều dài chi tối đa).', priority='medium'),
    dict(prefix='GEN_3A_elbow_hinge', rule='GEN_3A_elbow_hinge',
         cause='Hinge khuỷu lệch: trục swing của rotation tương đối ForeArm vs UpperArm (sau khi tách twist quanh trục dọc cẳng tay) lệch khỏi lúc nghỉ > 15° (mocap giữ trong ~15°), > 70° là hỏng — khuỷu gập sai hướng. Không đo được khi swing lúc nghỉ < 10° (tay thẳng, không có trục hinge để so).',
         fix='Sửa hướng gập khuỷu về trục bind (Graph Editor: key xoay khuỷu).', priority='high'),
    dict(prefix='GEN_3A_forearm_twist', rule='GEN_3A_forearm_twist',
         cause='Xoắn cẳng tay ngoài vùng tự nhiên −75°…+100° so với mid-prone lúc nghỉ — cổ tay vặn quá đà. (Bỏ 2 frame đầu/cuối mỗi clip: biên clip FBX upload thường giật — ToanPhongCuoc 179° ở f1 cùng lúc B2 thấy pop 7–8 m/s ở f2.)',
         fix='Giảm twist cẳng tay về vùng −75°…+100°.', priority='medium'),
    dict(prefix='GEN_3A_pose_probe', rule='GEN_3A_pose_probe',
         cause='Tư thế nghỉ lạ: hông thấp như nửa ngồi xổm (87–91% so với đứng ~95%+) hoặc facing lệch 50–60° khỏi target — nhân vật đứng sai thế.',
         fix='Chỉnh tư thế nghỉ về đứng thẳng, facing về +Z.', priority='medium'),
    dict(prefix='GEN_3A_leg_probe', rule='GEN_3A_leg_probe',
         cause='Đo chân (knee flex, hướng gối, foot yaw, ankle width) — chỉ báo số để so sánh các import path, không có ngưỡng pass cứng.',
         fix='Không cần sửa (INFO). So sánh các path import, chọn path tốt nhất.', priority='low'),
    dict(prefix='GEN_3A_subdiv_exactness', rule='GEN_3A_subdiv_exactness',
         cause='Subdivision mang shape key sai > 1e-5 × đường chéo bbox — cần kết quả subdivision để đo, GLB không có.',
         fix='Không đo được từ GLB — cần mesh sau Catmull-Clark để so point/linearity.', priority='low'),
    # --- glTF-Transform inspect (MIT) — nhom P ---
    dict(prefix='GEN_GT_vram_texture', rule='GEN_GT_vram_texture',
         cause='VRAM texture ước theo glTF-Transform (mipmaps ×~1.33, RGB8 mở rộng thành RGBA8 trên GPU): tổng vượt ngân sách mobile 256 MB / desktop 512 MB.',
         fix='Nén texture (KTX2 ETC1S/UASTC) hoặc giảm độ phân giải.', priority='medium'),
    dict(prefix='GEN_GT_keyframe_density', rule='GEN_GT_keyframe_density',
         cause='Keyframe quá dày: > 60 keyframe/giây (clip 30 fps mà key dày gấp đôi) — clip nặng không cần thiết.',
         fix='Giảm keyframe (resample về ~30/s hoặc decimate key thừa).', priority='low'),
    # --- meshoptimizer / gltfpack (MIT) — nhom U ---
    dict(prefix='GEN_MO_image_name_collision', rule='GEN_MO_image_name_collision',
         cause='2 image URI khác nhau nhưng cùng basename — khi xuất/gộp có thể ghi đè nhau.',
         fix='Đổi tên 1 trong 2 ảnh cho basename khác nhau.', priority='low'),
    # --- VRM humanoid — nhom VH moi (VRM-H-01..12, 14..19) ---
    dict(prefix='GEN_VH_h01_hierarchy', rule='GEN_VH_h01_hierarchy',
         cause='Hierarchy cha-con VRM 1.0 sai parent map (spec humanoid.md + three-vrm VRMHumanBoneParentMap): xương humanoid tổ tiên gần nhất không phải cha kỳ vọng.',
         fix='Sắp lại cây xương theo parent map VRM 1.0 (neck←upperChest, shoulder←upperChest...).', priority='high'),
    dict(prefix='GEN_VH_h02_scale_pos', rule='GEN_VH_h02_scale_pos',
         cause='Scale xương humanoid ≤ 0 (spec: scale components MUST have positive values, zero is not permitted).',
         fix='Đặt lại scale xương humanoid > 0.', priority='high'),
    dict(prefix='GEN_VH_h03_scale_uniform', rule='GEN_VH_h03_scale_uniform',
         cause='Scale node không đồng nhất dương (tpose.md §2.1: positive uniform scale; dung sai tương đối 1e-3 là ĐỀ XUẤT, file mẫu lệch tối đa ~4e-6).',
         fix='Đặt lại scale node đồng nhất (3 thành phần bằng nhau) và > 0.', priority='high'),
    dict(prefix='GEN_VH_h04_in_skin', rule='GEN_VH_h04_in_skin',
         cause='Xương humanoid khai báo nhưng không nằm trong skin.joints — retarget chết vì xương không skin.',
         fix='Thêm xương vào skin joints hoặc bỏ slot humanoid thừa.', priority='high'),
    dict(prefix='GEN_VH_h05_bone_len', rule='GEN_VH_h05_bone_len',
         cause='Độ dài xương humanoid ≤ 1e-4 m (ngưỡng dung sai float là ĐỀ XUẤT) — xương suy biến.',
         fix='Kiểm tra vị trí khớp (2 khớp trùng nhau) rồi tách ra.', priority='high'),
    dict(prefix='GEN_VH_h06_symmetry', rule='GEN_VH_h06_symmetry',
         cause='Độ dài xương trái/phải lệch nhau (ngưỡng ĐỀ XUẤT: PASS ≤ 5%, WARN 5–15%, FAIL > 15% — hiệu chỉnh bằng file mẫu).',
         fix='Cân lại độ dài xương 2 bên (mirror).', priority='medium'),
    dict(prefix='GEN_VH_h07_chain_complete', rule='GEN_VH_h07_chain_complete',
         cause='Chuỗi chi thiếu mắt xích giữa (vd có hand mà thiếu lowerArm) — chuỗi xương đứt đoạn.',
         fix='Thêm xương mắt xích thiếu vào chuỗi.', priority='high'),
    dict(prefix='GEN_VH_h08_upperchest', rule='GEN_VH_h08_upperchest',
         cause='upperChest tồn tại mà không có chest (spec: upperChest can exist only when chest exists).',
         fix='Thêm chest hoặc bỏ upperChest.', priority='high'),
    dict(prefix='GEN_VH_h09_finger_chain', rule='GEN_VH_h09_finger_chain',
         cause='Ngón tay thiếu mắt xích: intermediate/distal có mà proximal vắng (thumb: proximal cần metacarpal) — spec Needs Parent Bone = Yes.',
         fix='Thêm xương ngón mắt xích thiếu.', priority='high'),
    dict(prefix='GEN_VH_h10_hips_top', rule='GEN_VH_h10_hips_top',
         cause='Có xương humanoid khác làm tổ tiên của hips — hips phải là xương humanoid cao nhất.',
         fix='Đưa hips lên làm gốc humanoid.', priority='high'),
    dict(prefix='GEN_VH_h11_godot_17', rule='GEN_VH_h11_godot_17',
         cause='Thiếu xương bắt buộc Godot: 15 xương VRM 1.0 + 2 vai (Godot skeleton_profile.cpp: 17 required, neck KHÔNG bắt buộc).',
         fix='Thêm 2 xương vai cho đủ 17 xương Godot.', priority='high'),
    dict(prefix='GEN_VH_h12_vrm0x_17', rule='GEN_VH_h12_vrm0x_17',
         cause='File VRM 0.x thiếu xương bắt buộc: 15 xương VRM 1.0 + chest + neck (chỉ chạy cho file VRM 0.x).',
         fix='Thêm chest + neck cho đủ 17 xương VRM 0.x.', priority='high'),
    dict(prefix='GEN_VH_h14_tpose_arms', rule='GEN_VH_h14_tpose_arms',
         cause='T-pose: tay lệch khỏi ngang (ngưỡng ĐỀ XUẤT: ≤ 20° PASS, 20–45° WARN, > 45° FAIL; chỉ chạy khi bật profile VRM).',
         fix='Duỗi tay ngang song song mặt đất (T-pose).', priority='medium'),
    dict(prefix='GEN_VH_h15_tpose_feet', rule='GEN_VH_h15_tpose_feet',
         cause='T-pose: bàn chân lệch khỏi trục +Z (ngưỡng ĐỀ XUẤT: ≤ 20° PASS, > 20° WARN; chỉ chạy khi bật profile VRM).',
         fix='Xoay bàn chân về hướng +Z (mũi chân thẳng).', priority='low'),
    dict(prefix='GEN_VH_h16_tpose_upright', rule='GEN_VH_h16_tpose_upright',
         cause='T-pose: đứng lệch trục (ngưỡng ĐỀ XUẤT: lệch khỏi mặt phẳng giữa ≤ 2% chiều cao, đối xứng L/R ≤ 3% chiều cao; chỉ chạy khi bật profile VRM).',
         fix='Cân lại tư thế đứng thẳng, đối xứng qua trục giữa.', priority='low'),
    dict(prefix='GEN_VH_h17_tpose_hands', rule='GEN_VH_h17_tpose_hands',
         cause='T-pose: bàn tay lệch khỏi trục X / lòng bàn tay lệch khỏi −Y (ngưỡng ĐỀ XUẤT: ≤ 25° PASS; chỉ chạy khi bật profile VRM).',
         fix='Duỗi bàn tay dọc trục X, lòng bàn tay hướng xuống (−Y).', priority='low'),
    dict(prefix='GEN_VH_h18_tpose_fingers', rule='GEN_VH_h18_tpose_fingers',
         cause='T-pose: ngón tay lệch khỏi trục X, ngón cái lệch khỏi đường chéo 45° X/+Z (ngưỡng ĐỀ XUẤT: ≤ 25° PASS; chỉ chạy khi bật profile VRM).',
         fix='Duỗi ngón tay dọc X, ngón cái 45° giữa X và +Z.', priority='low'),
    dict(prefix='GEN_VH_h19_feet_ground', rule='GEN_VH_h19_feet_ground',
         cause='T-pose: bàn chân không chạm đất Y = 0 (|minY| > 5 mm; chỉ chạy khi bật profile VRM).',
         fix='Hạ nhân vật để bàn chân chạm Y = 0 lúc nghỉ.', priority='low'),
    dict(prefix='GEN_VH_uvrm01_facing', rule='GEN_VH_uvrm01_facing',
         cause='Model không quay mặt về +Z (UniVRM HumanoidValidator.cs: dot(forward, +Z) ≥ 0.8, forward = up × (R.UpperLeg − L.UpperLeg); dưới 0.8 là Critical).',
         fix='Xoay model quay mặt về +Z.', priority='high'),
    dict(prefix='GEN_VH_uvrm02_tpose_dot', rule='GEN_VH_uvrm02_tpose_dot',
         cause='T-pose tay không ngang (UniVRM, NGƯỠNG THẬT: dot(tay trái, −X) ≥ 0.8 và dot(tay phải, +X) ≥ 0.8, tức lệch tối đa ~37°; thay cho góc đề xuất H-14).',
         fix='Duỗi tay ngang (T-pose) sao cho dot ≥ 0.8 mỗi bên.', priority='high'),
    dict(prefix='GEN_VH_uvrm03_posefreeze', rule='GEN_VH_uvrm03_posefreeze',
         cause='Node có local rotation ≠ identity hoặc scale ≠ (1,1,1), hoặc blendshape mà mesh không có skinning (UniVRM: cần PoseFreeze — Warning).',
         fix='Bật PoseFreeze khi export VRM (chuẩn hoá rotation về identity, scale về 1, bake blendshape).', priority='medium'),
    dict(prefix='GEN_VH_uvrm04_jaw', rule='GEN_VH_uvrm04_jaw',
         cause='Có xương hàm Jaw (UniVRM: Jaw bone is included — Warning, có thể không phải ý đồ).',
         fix='Xác nhận có cần xương hàm không; nếu không thì bỏ slot jaw.', priority='low'),
    dict(prefix='GEN_VH_uvrm10_name_chars', rule='GEN_VH_uvrm10_name_chars',
         cause='Tên material/texture/mesh/skinnedmesh dài > 64 ký tự (UniVRM đếm KÝ TỰ; khác ext3 C.name_len đếm BYTE > 63 — không đổi ngưỡng ext3).',
         fix='Rút ngắn tên ≤ 64 ký tự.', priority='high'),
    # --- VRM humanoid generic — nhom R/C hien co ---
    dict(prefix='GEN_VH_h20_name_map', rule='GEN_VH_h20_name_map',
         cause='Xương không map được slot VRM nào (bảng Mixamo↔VRM three-vrm mixamoVRMRigMap.js + Unity HumanBodyBones) — INFO, xương phụ (vd Sword, HeadTop_End) là hợp lệ.',
         fix='Không cần sửa (INFO). Đặt tên xương theo chuẩn Mixamo/VRM để map được.', priority='low'),
    dict(prefix='GEN_VH_h21_required_weight', rule='GEN_VH_h21_required_weight',
         cause='Xương bắt buộc (15 xương) không có đỉnh nào weight > 0 — xương chết, không kéo được mesh.',
         fix='Paint weight cho xương bắt buộc (≥ 1 đỉnh weight > 0).', priority='high'),
    dict(prefix='GEN_VH_h22_slot_unique', rule='GEN_VH_h22_slot_unique',
         cause='2 node khác nhau chuẩn hoá về cùng 1 slot VRM — trùng slot sau chuẩn hoá tên.',
         fix='Đổi tên 1 trong 2 node để không trùng slot.', priority='high'),
]

# ---- Nguong de xuat (hieu chinh bang file mau, xem docstring dau file) ----
H03_UNIFORM_TOL_PROPOSAL = 1e-3      # sai lech tuong doi scale 3 thanh phan
H05_MIN_BONE_PROPOSAL = 1e-4         # m, xuong suy bien
H06_PASS_PROPOSAL = 0.05             # lech L/R <=5% PASS
H06_WARN_PROPOSAL = 0.15             # lech L/R 5-15% WARN, >15% FAIL
H14_PASS_PROPOSAL = 20.0             # do, tay lech khoi ngang
H14_WARN_PROPOSAL = 45.0
H15_PASS_PROPOSAL = 20.0             # do, ban chan lech khoi +Z
H16_LATERAL_PROPOSAL = 0.02          # lech mat phang giua / chieu cao
H16_SYM_PROPOSAL = 0.03              # doi xung L/R / chieu cao
H17_PASS_PROPOSAL = 25.0             # do, ban tay
H18_PASS_PROPOSAL = 25.0             # do, ngon tay
H19_GROUND_MM = 0.005                # m, |minY| <= 5 mm PASS
UVRM_FACING_DOT = 0.8                # NGUONG THAT UniVRM (dot >= 0.8)
UVRM_TPOSE_DOT = 0.8                 # NGUONG THAT UniVRM (dot >= 0.8)
UVRM_NAME_CHARS = 64                 # NGUONG THAT UniVRM (ky tu, khac ext3 byte)

# ---- VRM 1.0 parent map (spec humanoid.md §3, 55 slot) ----
VRM_PARENT = {
    'hips': None, 'spine': 'hips', 'chest': 'spine', 'upperChest': 'chest',
    'neck': 'upperChest', 'head': 'neck', 'leftEye': 'head', 'rightEye': 'head',
    'jaw': 'head',
    'leftUpperLeg': 'hips', 'leftLowerLeg': 'leftUpperLeg', 'leftFoot': 'leftLowerLeg',
    'leftToes': 'leftFoot',
    'rightUpperLeg': 'hips', 'rightLowerLeg': 'rightUpperLeg', 'rightFoot': 'rightLowerLeg',
    'rightToes': 'rightFoot',
    'leftShoulder': 'upperChest', 'leftUpperArm': 'leftShoulder',
    'leftLowerArm': 'leftUpperArm', 'leftHand': 'leftLowerArm',
    'rightShoulder': 'upperChest', 'rightUpperArm': 'rightShoulder',
    'rightLowerArm': 'rightUpperArm', 'rightHand': 'rightLowerArm',
}
for _s in ('left', 'right'):
    _cap = _s.capitalize()
    VRM_PARENT[f'{_s}ThumbMetacarpal'] = f'{_s}Hand'
    VRM_PARENT[f'{_s}ThumbProximal'] = f'{_s}ThumbMetacarpal'
    VRM_PARENT[f'{_s}ThumbDistal'] = f'{_s}ThumbProximal'
    for _f in ('Index', 'Middle', 'Ring', 'Little'):
        VRM_PARENT[f'{_s}{_f}Proximal'] = f'{_s}Hand'
        VRM_PARENT[f'{_s}{_f}Intermediate'] = f'{_s}{_f}Proximal'
        VRM_PARENT[f'{_s}{_f}Distal'] = f'{_s}{_f}Intermediate'
VRM_SLOTS_55 = set(VRM_PARENT)
VRM_REQUIRED_15 = ['hips', 'spine', 'head',
                   'leftUpperLeg', 'leftLowerLeg', 'leftFoot',
                   'rightUpperLeg', 'rightLowerLeg', 'rightFoot',
                   'leftUpperArm', 'leftLowerArm', 'leftHand',
                   'rightUpperArm', 'rightLowerArm', 'rightHand']
VRM_REQUIRED_GODOT_17 = VRM_REQUIRED_15 + ['leftShoulder', 'rightShoulder']
VRM_REQUIRED_0X_17 = VRM_REQUIRED_15 + ['chest', 'neck']
# Chuoi bat buoc (tien de): slot xa chi hop le khi cac slot nay co mat.
# (shoulder/neck/upperChest la tuy chon theo spec — khong bat buoc trong chuoi.)
VRM_CHAIN_REQ = {
    'leftLowerArm': ['leftUpperArm'], 'leftHand': ['leftUpperArm', 'leftLowerArm'],
    'rightLowerArm': ['rightUpperArm'], 'rightHand': ['rightUpperArm', 'rightLowerArm'],
    'leftLowerLeg': ['leftUpperLeg'], 'leftFoot': ['leftUpperLeg', 'leftLowerLeg'],
    'leftToes': ['leftUpperLeg', 'leftLowerLeg', 'leftFoot'],
    'rightLowerLeg': ['rightUpperLeg'], 'rightFoot': ['rightUpperLeg', 'rightLowerLeg'],
    'rightToes': ['rightUpperLeg', 'rightLowerLeg', 'rightFoot'],
}
for _s in ('left', 'right'):
    for _f in ('Index', 'Middle', 'Ring', 'Little'):
        VRM_CHAIN_REQ[f'{_s}{_f}Intermediate'] = [f'{_s}{_f}Proximal']
        VRM_CHAIN_REQ[f'{_s}{_f}Distal'] = [f'{_s}{_f}Proximal', f'{_s}{_f}Intermediate']
    VRM_CHAIN_REQ[f'{_s}ThumbProximal'] = [f'{_s}ThumbMetacarpal']
    VRM_CHAIN_REQ[f'{_s}ThumbDistal'] = [f'{_s}ThumbMetacarpal', f'{_s}ThumbProximal']


def _norm_name(name):
    n = (name or '').lower()
    for p in ('mixamorig:', 'mixamorig_', 'mixamorig'):
        if n.startswith(p):
            n = n[len(p):]
            break
    return re.sub(r'[_\.\s\-]+', '', n)


# Map ten chuan hoa -> slot VRM (three-vrm mixamoVRMRigMap.js 53 muc + Unity
# HumanBodyBones + ten kieu Blender). Khong co muc = khong map duoc (H-20 INFO).
_NAME_TO_SLOT = {
    'hips': 'hips', 'spine': 'spine', 'spine1': 'chest', 'chest': 'chest',
    'spine2': 'upperChest', 'upperchest': 'upperChest', 'neck': 'neck',
    'head': 'head', 'lefteye': 'leftEye', 'righteye': 'rightEye', 'jaw': 'jaw',
    'leftshoulder': 'leftShoulder', 'shoulderl': 'leftShoulder',
    'rightshoulder': 'rightShoulder', 'shoulderr': 'rightShoulder',
    'leftarm': 'leftUpperArm', 'leftupperarm': 'leftUpperArm', 'upperarml': 'leftUpperArm',
    'rightarm': 'rightUpperArm', 'rightupperarm': 'rightUpperArm', 'upperarmr': 'rightUpperArm',
    'leftforearm': 'leftLowerArm', 'leftlowerarm': 'leftLowerArm', 'lowerarml': 'leftLowerArm',
    'rightforearm': 'rightLowerArm', 'rightlowerarm': 'rightLowerArm', 'lowerarmr': 'rightLowerArm',
    'lefthand': 'leftHand', 'handl': 'leftHand',
    'righthand': 'rightHand', 'handr': 'rightHand',
    'leftupleg': 'leftUpperLeg', 'leftupperleg': 'leftUpperLeg', 'upperlegl': 'leftUpperLeg',
    'rightupleg': 'rightUpperLeg', 'rightupperleg': 'rightUpperLeg', 'upperlegr': 'rightUpperLeg',
    'leftleg': 'leftLowerLeg', 'leftlowerleg': 'leftLowerLeg', 'lowerlegl': 'leftLowerLeg',
    'rightleg': 'rightLowerLeg', 'rightlowerleg': 'rightLowerLeg', 'lowerlegr': 'rightLowerLeg',
    'leftfoot': 'leftFoot', 'footl': 'leftFoot',
    'rightfoot': 'rightFoot', 'footr': 'rightFoot',
    'lefttoebase': 'leftToes', 'lefttoes': 'leftToes', 'toel': 'leftToes',
    'righttoebase': 'rightToes', 'righttoes': 'rightToes', 'toer': 'rightToes',
}
for _s, _pre in (('left', 'Left'), ('right', 'Right')):
    _NAME_TO_SLOT[f'{_s}handthumb1'] = f'{_s}ThumbMetacarpal'
    _NAME_TO_SLOT[f'{_s}handthumb2'] = f'{_s}ThumbProximal'
    _NAME_TO_SLOT[f'{_s}handthumb3'] = f'{_s}ThumbDistal'
    _NAME_TO_SLOT[f'{_s}thumbmetacarpal'] = f'{_s}ThumbMetacarpal'
    _NAME_TO_SLOT[f'{_s}thumbproximal'] = f'{_s}ThumbProximal'
    _NAME_TO_SLOT[f'{_s}thumbdistal'] = f'{_s}ThumbDistal'
    for _f, _v in (('index', 'Index'), ('middle', 'Middle'), ('ring', 'Ring'),
                   ('pinky', 'Little'), ('little', 'Little')):
        _NAME_TO_SLOT[f'{_s}hand{_f}1'] = f'{_s}{_v}Proximal'
        _NAME_TO_SLOT[f'{_s}hand{_f}2'] = f'{_s}{_v}Intermediate'
        _NAME_TO_SLOT[f'{_s}hand{_f}3'] = f'{_s}{_v}Distal'
        _NAME_TO_SLOT[f'{_s}{_f}proximal'] = f'{_s}{_v}Proximal'
        _NAME_TO_SLOT[f'{_s}{_f}intermediate'] = f'{_s}{_v}Intermediate'
        _NAME_TO_SLOT[f'{_s}{_f}distal'] = f'{_s}{_v}Distal'

# Combo bieu cam cuc doan (3d-animator mesh_gate.py) — trong so shape o 1.0.
FACE_COMBOS = {
    'scream': {'jawOpen': 0.94, 'eyeSquint': 0.88, 'mouthStretch': 0.81,
               'cheekSquint': 0.78, 'browDown': 0.73, 'noseSneer': 0.73,
               'mouthLowerDown': 0.58, 'mouthUpperUp': 0.58, 'browInnerUp': 0.57,
               'eyeBlink': 0.47},
    'sob': {'browInnerUp': 0.85, 'mouthFrown': 0.6, 'eyeSquint': 0.45, 'jawOpen': 0.25},
    'halfblink': {'eyeBlink': 0.5},
    'wide': {'eyeWide': 1.0},
}
WEAPON_RE = re.compile(r'sword|blade|katana|dao|kiem|dagger|staff|gun|bow|axe|hammer|mace|spear|polearm', re.I)


# ----------------------------------------------------------------------------
# Ham phu dung chung
# ----------------------------------------------------------------------------
def _is_vrm(glb):
    ext = set(glb.g.get('extensionsUsed') or []) | set(glb.g.get('extensionsRequired') or [])
    return ('VRMC_vrm' in ext) or ('VRM' in ext)


def _is_vrm0x(glb):
    ext = set(glb.g.get('extensionsUsed') or []) | set(glb.g.get('extensionsRequired') or [])
    return ('VRM' in ext) and ('VRMC_vrm' not in ext)


def _slot_map(glb, rig):
    """slot VRM -> chi so khop k (rig.joints). Uu tien VRMC_vrm.humanoid neu co,
    roi map theo ten (Mixamo/Unity/Blender). Tra (slot->k, slot->node_idx)."""
    g = glb.g
    slot_k, slot_node = {}, {}
    vrm = (g.get('extensions') or {}).get('VRMC_vrm') or {}
    hb = (vrm.get('humanoid') or {}).get('humanBones') or {}
    nodes = g.get('nodes', [])
    for slot, spec in hb.items():
        if slot not in VRM_SLOTS_55:
            continue
        ni = (spec or {}).get('node')
        if isinstance(ni, int) and ni < len(nodes) and ni in rig.joints:
            k = rig.joints.index(ni)
            slot_k.setdefault(slot, k)
            slot_node.setdefault(slot, ni)
    for k, j in enumerate(rig.joints):
        nm = nodes[j].get('name', '')
        slot = _NAME_TO_SLOT.get(_norm_name(nm))
        if slot and slot not in slot_k:
            slot_k[slot] = k
            slot_node[slot] = j
    return slot_k, slot_node


def _motion(glb, rig, roles, R):
    if T is None:
        return None
    try:
        return T._motion_samples(glb, rig, roles)
    except Exception as e:
        R.add('GEN_3A_foot_contact', 'A', 'Tiep xuc chan (3d-animator)', 'INFO',
              'không đo được', str(e)[:120])
        return None


def _rest_world(rig):
    if T is None:
        return None
    try:
        return T.joint_world(rig, {})
    except Exception:
        return None


def _node_world(glb, rig, node_idx, ov=None):
    """World matrix cua node bat ky (khong chi joint) o trang thai ov."""
    cache = {}
    return rig.world(node_idx, ov or {}, cache)


def _ang_deg(u, v):
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu < 1e-12 or nv < 1e-12:
        return 0.0
    return math.degrees(math.acos(float(np.clip(np.dot(u, v) / (nu * nv), -1, 1))))


def _seg_seg_dist(p1, q1, p2, q2):
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    if a < 1e-12 and e < 1e-12:
        return float(np.linalg.norm(r))
    if a < 1e-12:
        s, t = 0.0, float(np.clip(f / e, 0, 1))
    else:
        c = d1 @ r
        if e < 1e-12:
            t, s = 0.0, float(np.clip(-c / a, 0, 1))
        else:
            b = d1 @ d2
            den = a * e - b * b
            s = float(np.clip((b * f - c * e) / den, 0, 1)) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, float(np.clip(-c / a, 0, 1))
            elif t > 1:
                t, s = 1.0, float(np.clip((b - c) / a, 0, 1))
    return float(np.linalg.norm((p1 + d1 * s) - (p2 + d2 * t)))


def _pt_seg_dist(p, a, b):
    ab = b - a
    t = float(np.clip(np.dot(p - a, ab) / (np.dot(ab, ab) + 1e-12), 0, 1))
    return float(np.linalg.norm(p - (a + t * ab)))


def _capsule_radii(glb, sm, rig, seg, dom):
    """Ban kinh capsule moi doan xuong = percentile 55 khoang cach cac dinh co
    dominant weight >= 0.6 toi doan xuong (3d-animator D5). Tra {k: r} (m)."""
    try:
        D = sm.dense(len(rig.joints))
    except Exception:
        return {}
    if dom is None:
        dom = np.argmax(D, axis=1)
    radii = {}
    for k, (a, b) in (seg or {}).items():
        m = (dom == k) & (D[np.arange(len(D)), dom] >= 0.6)
        if m.sum() < 3:
            continue
        P = sm.P[m]
        ab = b - a
        den = float(np.dot(ab, ab)) + 1e-12
        t = np.clip(((P - a) @ ab) / den, 0, 1)
        closest = a[None, :] + t[:, None] * ab[None, :]
        d = np.linalg.norm(P - closest, axis=1)
        r = float(np.percentile(d, 55))
        if r >= 1e-3:
            radii[k] = r
    return radii


def _morph_targets(glb):
    """(target_names, [(mesh_idx, prim, base_pos, deltas, n_targets)]) cho cac
    primitive co morph target POSITION. target_names: {ten_chuan_hoa: idx}."""
    out = []
    names = {}
    for mi, m in enumerate(glb.g.get('meshes', [])):
        tn = (m.get('extras') or {}).get('targetNames')
        for pi, pr in enumerate(m.get('primitives', [])):
            tg = pr.get('targets') or []
            if not tg:
                continue
            ptn = (pr.get('extras') or {}).get('targetNames') or tn
            if ptn:
                for i, n in enumerate(ptn):
                    names.setdefault(_norm_name(n), i)
            try:
                base = glb.acc(pr['attributes']['POSITION']).astype(float)
            except Exception:
                continue
            deltas = []
            for t in tg:
                if 'POSITION' in t:
                    try:
                        deltas.append(glb.acc(t['POSITION']).astype(float))
                    except Exception:
                        deltas.append(np.zeros_like(base))
                else:
                    deltas.append(np.zeros_like(base))
            out.append((mi, pr, base, deltas, len(tg)))
    return names, out


def _face_curves(glb):
    """Lay curve morph-weight theo animation: {ten_clip: {ten_target_chuan_hoa:
    (times, values)}} + danh sach ten target. GLB khong co phoneme — cac luat
    K1/K6/K7 dung proxy tren curve (ghi ro trong tung luat)."""
    names, tg = _morph_targets(glb)
    if not tg:
        return {}, []
    # ten target theo index (lay tu mesh dau co targetNames)
    idx_names = {}
    for mi, m in enumerate(glb.g.get('meshes', [])):
        tn = (m.get('extras') or {}).get('targetNames')
        if tn:
            for i, n in enumerate(tn):
                idx_names.setdefault(i, _norm_name(n))
            break
    if not idx_names:
        for mi, m in enumerate(glb.g.get('meshes', [])):
            for pr in m.get('primitives', []):
                tn = (pr.get('extras') or {}).get('targetNames')
                if tn:
                    for i, n in enumerate(tn):
                        idx_names.setdefault(i, _norm_name(n))
                    break
            if idx_names:
                break
    n_targets = max(t[4] for t in tg)
    curves = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        per_target = {}
        for ch in an.get('channels', []):
            tgt = ch.get('target', {})
            if tgt.get('path') != 'weights':
                continue
            si = ch.get('sampler')
            if si is None or si >= len(an.get('samplers', [])):
                continue
            smp = an['samplers'][si]
            try:
                times = glb.acc(smp['input']).ravel().astype(float)
                vals = glb.acc(smp['output']).astype(float)
            except Exception:
                continue
            if smp.get('interpolation') == 'CUBICSPLINE':
                vals = vals.reshape(len(times), 3, -1)[:, 1]
            if vals.ndim == 1:
                vals = vals[:, None]
            for ti in range(min(vals.shape[1], n_targets)):
                tn = idx_names.get(ti, f'target{ti}')
                per_target[tn] = (times, vals[:, ti])
        if per_target:
            curves[name] = per_target
    return curves, sorted(idx_names.values())


def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz])


def _qconj(a):
    return np.array([-a[0], -a[1], -a[2], a[3]])


def _mat_to_rotvec(Rm):
    """Log map SO(3) -> rotation vector (rad)."""
    c = (np.trace(Rm) - 1.0) / 2.0
    th = math.acos(float(np.clip(c, -1, 1)))
    if th < 1e-9:
        return np.zeros(3)
    if abs(math.pi - th) < 1e-6:
        # gan 180 do: lay cot lon nhat cua (R+I)/2
        d = np.sqrt(np.maximum(np.diag(Rm) + 1.0, 0) / 2.0)
        i = int(np.argmax(d))
        axis = np.zeros(3)
        axis[i] = d[i]
        return axis * th
    axis = np.array([Rm[2, 1] - Rm[1, 2], Rm[0, 2] - Rm[2, 0], Rm[1, 0] - Rm[0, 1]])
    return axis / (2 * math.sin(th)) * th


# ----------------------------------------------------------------------------
# cgltf (MIT) — M1-M7, nhom S. M8 da co (GEN_S_anim_output_invalid_count).
# ----------------------------------------------------------------------------
def check_cgltf(glb, sm, rig, R, roles):
    g = glb.g
    bvs = g.get('bufferViews', [])
    bufs = g.get('buffers', [])
    mc_views = []
    for i, bv in enumerate(bvs):
        mc = (bv.get('extensions') or {}).get('EXT_meshopt_compression')
        if isinstance(mc, dict):
            mc_views.append((i, bv, mc))
    if not mc_views:
        for cid, nm in [('GEN_CG_meshopt_buffer', 'Meshopt: buffer ton tai va du'),
                        ('GEN_CG_meshopt_stride', 'Meshopt: stride khop bufferView'),
                        ('GEN_CG_meshopt_mode', 'Meshopt: mode/stride/count hop le'),
                        ('GEN_CG_meshopt_index_stride', 'Meshopt: stride index 2/4, filter none'),
                        ('GEN_CG_meshopt_filter', 'Meshopt: filter khop stride')]:
            R.add(cid, 'S', nm, 'INFO', 'không có EXT_meshopt_compression',
                  'File không dùng nén meshopt nên khối kiểm này không áp dụng')
    else:
        n_buf = n_stride = n_mode = n_istride = n_filter = 0
        ex = {'buf': '', 'stride': '', 'mode': '', 'istride': '', 'filter': ''}
        for i, bv, mc in mc_views:
            bi = mc.get('buffer')
            off, size = int(mc.get('byteOffset', 0)), int(mc.get('byteLength', 0))
            if not isinstance(bi, int) or bi >= len(bufs) or \
                    int(bufs[bi].get('byteLength', 0)) < off + size:
                n_buf += 1
                if not ex['buf']:
                    ex['buf'] = f'bufferView {i}: buffer {bi} thieu hoac size < {off + size}'
            stride = int(mc.get('byteStride', 0))
            bv_stride = int(bv.get('byteStride', 0) or 0)
            cnt = int(mc.get('count', 0))
            if (bv_stride and stride != bv_stride) or \
                    int(bv.get('byteLength', 0)) != stride * cnt:
                n_stride += 1
                if not ex['stride']:
                    ex['stride'] = (f'bufferView {i}: mc stride {stride} vs bv stride '
                                    f'{bv_stride}, size {bv.get("byteLength")} vs {stride}*{cnt}')
            mode = mc.get('mode')
            if mode not in ('ATTRIBUTES', 'TRIANGLES', 'INDICES'):
                n_mode += 1
                if not ex['mode']:
                    ex['mode'] = f'bufferView {i}: mode {mode} khong hop le'
            elif mode == 'ATTRIBUTES' and (stride % 4 != 0 or stride > 256):
                n_mode += 1
                if not ex['mode']:
                    ex['mode'] = f'bufferView {i}: attributes stride {stride} khong chia het cho 4 hoac > 256'
            elif mode == 'TRIANGLES' and cnt % 3 != 0:
                n_mode += 1
                if not ex['mode']:
                    ex['mode'] = f'bufferView {i}: triangles count {cnt} khong chia het cho 3'
            if mode in ('TRIANGLES', 'INDICES'):
                if stride not in (2, 4):
                    n_istride += 1
                    if not ex['istride']:
                        ex['istride'] = f'bufferView {i}: {mode} stride {stride} (chi 2 hoac 4)'
                if mc.get('filter', 'NONE') != 'NONE':
                    n_istride += 1
                    if not ex['istride']:
                        ex['istride'] = f'bufferView {i}: {mode} filter {mc.get("filter")} (phai none)'
            filt = mc.get('filter', 'NONE')
            if filt == 'OCTAHEDRAL' and stride not in (4, 8):
                n_filter += 1
                if not ex['filter']:
                    ex['filter'] = f'bufferView {i}: OCTAHEDRAL stride {stride} (chi 4/8)'
            elif filt == 'QUATERNION' and stride != 8:
                n_filter += 1
                if not ex['filter']:
                    ex['filter'] = f'bufferView {i}: QUATERNION stride {stride} (chi 8)'
        R.add('GEN_CG_meshopt_buffer', 'S', 'Meshopt: buffer ton tai va du',
              'FAIL' if n_buf else 'PASS', f'{n_buf} view loi',
              ex['buf'] or f'{len(mc_views)} bufferView meshopt, buffer du offset+size')
        R.add('GEN_CG_meshopt_stride', 'S', 'Meshopt: stride khop bufferView',
              'FAIL' if n_stride else 'PASS', f'{n_stride} view loi',
              ex['stride'] or 'stride meshopt khop stride bufferView, size == stride x count')
        R.add('GEN_CG_meshopt_mode', 'S', 'Meshopt: mode/stride/count hop le',
              'FAIL' if n_mode else 'PASS', f'{n_mode} view loi',
              ex['mode'] or 'mode hop le (attributes stride %4==0, <=256; triangles count %3==0)')
        R.add('GEN_CG_meshopt_index_stride', 'S', 'Meshopt: stride index 2/4, filter none',
              'FAIL' if n_istride else 'PASS', f'{n_istride} view loi',
              ex['istride'] or 'triangles/indices stride 2/4, filter none')
        R.add('GEN_CG_meshopt_filter', 'S', 'Meshopt: filter khop stride',
              'FAIL' if n_filter else 'PASS', f'{n_filter} view loi',
              ex['filter'] or 'filter khop stride (octahedral 4/8, quaternion 8)')
    # M6/M7 — morph weights count
    morph_meshes = []
    for mi, m in enumerate(g.get('meshes', [])):
        for pr in m.get('primitives', []):
            if pr.get('targets'):
                morph_meshes.append((mi, m, pr))
                break
    if not morph_meshes:
        R.add('GEN_CG_morph_weights_count', 'S', 'Morph: mesh weights == targets',
              'INFO', 'không có morph target', 'File không có morph target nên không đo được')
        R.add('GEN_CG_node_weights_count', 'S', 'Morph: node weights == targets',
              'INFO', 'không có morph target', 'File không có morph target nên không đo được')
        return
    n6 = 0
    ex6 = ''
    for mi, m, pr in morph_meshes:
        nt = len(pr.get('targets', []))
        w = m.get('weights')
        if w is not None and len(w) != nt:
            n6 += 1
            if not ex6:
                ex6 = f'mesh {mi}: weights {len(w)} vs targets {nt}'
        tn = (m.get('extras') or {}).get('targetNames')
        if tn is not None and len(tn) != nt:
            n6 += 1
            if not ex6:
                ex6 = f'mesh {mi}: targetNames {len(tn)} vs targets {nt}'
    R.add('GEN_CG_morph_weights_count', 'S', 'Morph: mesh weights == targets',
          'FAIL' if n6 else 'PASS', f'{n6} mesh lech',
          ex6 or f'{len(morph_meshes)} mesh morph, weights/targetNames khop targets')
    n7 = 0
    ex7 = ''
    nodes = g.get('nodes', [])
    for ni, nd in enumerate(nodes):
        if 'mesh' not in nd or 'weights' not in nd:
            continue
        mi = nd['mesh']
        if mi >= len(g.get('meshes', [])):
            continue
        nt = 0
        for pr in g['meshes'][mi].get('primitives', []):
            nt = max(nt, len(pr.get('targets', [])))
        if nt and len(nd['weights']) != nt:
            n7 += 1
            if not ex7:
                ex7 = f'node {ni} ({nd.get("name")}): weights {len(nd["weights"])} vs targets {nt}'
    R.add('GEN_CG_node_weights_count', 'S', 'Morph: node weights == targets',
          'FAIL' if n7 else 'PASS', f'{n7} node lech',
          ex7 or 'mọi node có weights đều khớp số target của mesh')


# ----------------------------------------------------------------------------
# 3d-animator (MIT) — nhom KF moi (face / lip-sync / identity)
# ----------------------------------------------------------------------------
def _face_target(curves, name):
    """Tim curve theo ten chuan hoa, chap nhan ca ten rut gon (eyeBlinkL/R)."""
    out = {}
    for clip, per in curves.items():
        for tn, (t, v) in per.items():
            if tn == name or tn.startswith(name):
                out[clip] = (t, v)
    return out


def check_face(glb, sm, rig, R, roles):
    curves, target_names = _face_curves(glb)
    has_face = bool(curves)
    # K8/K9/K10 — can anh goc + render + MediaPipe: khong do duoc tu GLB.
    for cid, nm, det in [
            ('GEN_KF_identity_ssim', 'Identity SSIM face oval ≥ 0.89',
             'Cần ảnh gốc + render neutral cùng camera/khung hình + MediaPipe landmarks (sigma 1.5 px) — GLB không chứa ảnh gốc nên không đo được'),
            ('GEN_KF_identity_landmark', 'Identity landmark (mm, 6 vung)',
             'Cần ảnh gốc + MediaPipe 468 landmarks (chuẩn khoảng cách mắt 63 mm) — GLB không chứa ảnh gốc nên không đo được; khoảng tham chiếu rig tốt: mean 0.30–0.59 mm'),
            ('GEN_KF_identity_blink', 'Identity blink-diff > 0.15',
             'Cần ảnh gốc + MediaPipe eyeBlink score để so với neutral rig — GLB không chứa ảnh gốc nên không đo được')]:
        R.add(cid, 'KF', nm, 'INFO', 'không đo được từ GLB', det)
    if not has_face:
        for cid, nm in [
                ('GEN_KF_pp_closure', 'PP closure mouthClose ≥ 0.9, ≥ 40 ms'),
                ('GEN_KF_jaw_chatter', 'Jaw chatter = 0'),
                ('GEN_KF_curve_range', 'Curve range shapes [0,1], head ±4°'),
                ('GEN_KF_max_jaw', 'Max jaw ≤ 0.95'),
                ('GEN_KF_blink_count', 'Blink count theo clip'),
                ('GEN_KF_pp_jaw_clamp', 'PP jaw clamp ≤ 0.02'),
                ('GEN_KF_ff_jaw_clamp', 'FF jaw clamp ≤ 0.10'),
                ('GEN_KF_dead_channel', 'Face dead channel (max < 0.05)'),
                ('GEN_KF_auto_gain', 'Face auto-gain (peak 0.95, gain ≤ ×3.0)')]:
            R.add(cid, 'KF', nm, 'INFO', 'không có blendshape',
                  'File không có morph target / curve weights nên không đo được lip-sync/face')
        _check_gaze(glb, rig, R, roles)
        return
    # K1 — PP closure: max mouthClose + hold >= 0.9 lien tuc >= 40 ms.
    # PROXY: GLB khong co phoneme p/b/m — do kha nang khep moi chung cua clip.
    mc = _face_target(curves, 'mouthclose')
    worst_hold, worst_max, worst_clip = -1.0, -1.0, ''
    for clip, (t, v) in mc.items():
        m = float(np.max(v)) if len(v) else 0.0
        hold = 0.0
        if len(t) > 1:
            above = v >= 0.9
            # doan lien tuc dai nhat (dung t[i]-t[start])
            best, start = 0.0, None
            for i in range(len(t)):
                if above[i] and start is None:
                    start = i
                if (not above[i] or i == len(t) - 1) and start is not None:
                    end = i if not above[i] else i
                    seg_t = t[end] - t[start] if end > start else 0.0
                    best = max(best, seg_t)
                    start = None
            hold = best
        if m > worst_max:
            worst_max, worst_clip = m, clip
        worst_hold = max(worst_hold, hold)
    st = 'PASS' if (worst_max >= 0.9 and worst_hold >= 0.04) else \
        'FAIL' if worst_max < 0.9 else 'WARN'
    R.add('GEN_KF_pp_closure', 'KF', 'PP closure mouthClose ≥ 0.9, ≥ 40 ms', st,
          f'max {worst_max:.2f}, hold {worst_hold * 1000:.0f} ms',
          f'clip {worst_clip} — proxy (GLB khong co phoneme): kha nang khep moi chung, khong phai QA tung am p/b/m')
    # K2 — jaw chatter
    jc = _face_target(curves, 'jawopen')
    n_ev, ex_ev = 0, ''
    for clip, (t, v) in jc.items():
        if len(v) < 4:
            continue
        d = np.diff(v)
        # dao chieu: sign doi dau, moi chan |d| > 0.12, 2 dao chieu trong 3 frame
        rev = []
        for i in range(1, len(d)):
            if d[i] * d[i - 1] < 0 and abs(d[i]) > 0.12 and abs(d[i - 1]) > 0.12:
                rev.append(i)
        for a, b in zip(rev, rev[1:]):
            if b - a <= 3:
                n_ev += 1
                if not ex_ev:
                    ex_ev = f'{clip} t={t[b]:.2f}s: 2 dao chieu |Δjaw|>0.12 trong {b - a} frame'
    R.add('GEN_KF_jaw_chatter', 'KF', 'Jaw chatter = 0',
          'FAIL' if n_ev else 'PASS', f'{n_ev} su kien',
          ex_ev or 'không có đảo chiều jaw 2 lần liên tiếp > 0.12 trong 3 frame')
    # K3 — curve range + head ±4°
    bad_range, ex_r = [], ''
    for clip, per in curves.items():
        for tn, (t, v) in per.items():
            if len(v) == 0:
                continue
            if not np.all(np.isfinite(v)) or float(np.min(v)) < 0.0 or float(np.max(v)) > 1.0:
                bad_range.append(f'{clip}:{tn} [{float(np.min(v)):.2f},{float(np.max(v)):.2f}]')
    head_max = 0.0
    head_clip = ''
    try:
        hk = roles.get('head')
        if hk is not None and T is not None:
            hnode = rig.joints[hk]
            W0 = T.joint_world(rig, {})
            R0 = W0[hk][:3, :3]
            for an in glb.g.get('animations', []):
                dur = rig.duration(an)
                n = max(2, int(round(dur * 15)) + 1)
                for t in np.linspace(0, dur, n):
                    ov = rig.sample(an, t)
                    Wm = _node_world(glb, rig, hnode, ov)
                    Rv = _mat_to_rotvec(R0.T @ Wm[:3, :3])
                    m = float(np.max(np.abs(np.degrees(Rv)))) if len(Rv) else 0.0
                    if m > head_max:
                        head_max, head_clip = m, an.get('name') or 'anim'
    except Exception:
        pass
    bad_head = head_max > 4.0
    st = 'FAIL' if (bad_range or bad_head) else 'PASS'
    R.add('GEN_KF_curve_range', 'KF', 'Curve range shapes [0,1], head ±4°', st,
          f'{len(bad_range)} shape loi, head max {head_max:.1f}°',
          (('; '.join(bad_range[:3])) + (' — ' if bad_range and bad_head else '')
           + (f'dau lech {head_max:.1f}° o {head_clip}' if bad_head else ''))
          if (bad_range or bad_head) else 'mọi shape trong [0,1], không NaN; đầu lệch tối đa '
          f'{head_max:.1f}° (≤ 4°)')
    # K4 — max jaw
    mj, mj_clip = -1.0, ''
    for clip, (t, v) in jc.items():
        if len(v) and float(np.max(v)) > mj:
            mj, mj_clip = float(np.max(v)), clip
    R.add('GEN_KF_max_jaw', 'KF', 'Max jaw ≤ 0.95',
          'FAIL' if mj > 0.95 else 'PASS', f'max {mj:.2f}',
          f'clip {mj_clip} — jawOpen tối đa toàn line' if mj > 0.95 else
          f'jawOpen tối đa {mj:.2f} ở {mj_clip}')
    # K5 — blink count
    bl = _face_target(curves, 'eyeblinkleft') or _face_target(curves, 'eyeblink')
    tot_blinks, tot_dur = 0, 0.0
    for clip, (t, v) in bl.items():
        tot_dur += float(t[-1] - t[0]) if len(t) > 1 else 0.0
        above = v > 0.95
        tot_blinks += int(np.sum(above[1:] & ~above[:-1]))
    st = 'WARN' if (tot_blinks == 0 and tot_dur >= 5.0) else 'PASS'
    R.add('GEN_KF_blink_count', 'KF', 'Blink count theo clip', st,
          f'{tot_blinks} blink / {tot_dur:.1f}s',
          ('0 blink ở clip dài ≥ 5 s (chỉ chấp nhận với line shout/terror/pain — preset không có trong GLB nên báo WARN)'
           if st == 'WARN' else f'{tot_blinks} blink trong {tot_dur:.1f}s'))
    # K6/K7 — jaw clamp (proxy theo mouthClose)
    mc_all = mc
    k6_max, k6_clip = -1.0, ''
    k7_max, k7_clip = -1.0, ''
    for clip in set(list(mc_all) + list(jc)):
        if clip not in mc_all or clip not in jc:
            continue
        tm, vm = mc_all[clip]
        tj, vj = jc[clip]
        if len(tm) != len(tj):
            n = min(len(tm), len(tj))
            vm, vj = vm[:n], vj[:n]
        m6 = float(np.max(vj[vm >= 0.9])) if np.any(vm >= 0.9) else -1.0
        m7 = float(np.max(vj[(vm >= 0.5) & (vm < 0.9)])) if np.any((vm >= 0.5) & (vm < 0.9)) else -1.0
        if m6 > k6_max:
            k6_max, k6_clip = m6, clip
        if m7 > k7_max:
            k7_max, k7_clip = m7, clip
    R.add('GEN_KF_pp_jaw_clamp', 'KF', 'PP jaw clamp ≤ 0.02',
          'FAIL' if k6_max > 0.02 else ('PASS' if k6_max >= 0 else 'INFO'),
          f'max {k6_max:.3f}' if k6_max >= 0 else 'không có frame môi khép',
          f'jawOpen lúc mouthClose ≥ 0.9 ở {k6_clip} (proxy p/b/m)' if k6_max >= 0
          else 'không có frame nào mouthClose ≥ 0.9 để đo')
    R.add('GEN_KF_ff_jaw_clamp', 'KF', 'FF jaw clamp ≤ 0.10',
          'FAIL' if k7_max > 0.10 else ('PASS' if k7_max >= 0 else 'INFO'),
          f'max {k7_max:.3f}' if k7_max >= 0 else 'không có frame môi gần khép',
          f'jawOpen lúc mouthClose 0.5–0.9 ở {k7_clip} (proxy f/v)' if k7_max >= 0
          else 'không có frame nào mouthClose 0.5–0.9 để đo')
    # K11 — dead channel
    dead = []
    for clip, per in curves.items():
        for tn, (t, v) in per.items():
            if len(v) and float(np.max(v)) < 0.05:
                dead.append(f'{clip}:{tn} max {float(np.max(v)):.3f}')
    R.add('GEN_KF_dead_channel', 'KF', 'Face dead channel (max < 0.05)',
          'WARN' if dead else 'PASS', f'{len(dead)} kenh chet',
          ('; '.join(dead[:5])) if dead else 'mọi kênh blendshape đều đạt max ≥ 0.05')
    # K12 — auto-gain
    worst_gain, worst_ch = 0.0, ''
    for clip, per in curves.items():
        for tn, (t, v) in per.items():
            if len(v) == 0:
                continue
            peak = float(np.percentile(v, 99.5))
            if peak < 0.15:
                continue
            gain = 0.95 / peak if peak > 0 else 99.0
            if gain > worst_gain:
                worst_gain, worst_ch = gain, f'{clip}:{tn} peak {peak:.2f}'
    R.add('GEN_KF_auto_gain', 'KF', 'Face auto-gain (peak 0.95, gain ≤ ×3.0)',
          'WARN' if worst_gain > 3.0 else 'PASS', f'gain max ×{worst_gain:.1f}',
          (f'{worst_ch} cần gain ×{worst_gain:.1f} mới đạt 0.95' if worst_gain > 3.0
           else f'gain lớn nhất ×{worst_gain:.1f} ({worst_ch}) — kênh peak < 0.15 đã bỏ qua'))
    _check_gaze(glb, rig, R, roles)


def _check_gaze(glb, rig, R, roles):
    slot_k, _ = _slot_map(glb, rig)
    Wm = _rest_world(rig)
    if Wm is None:
        R.add('GEN_KF_gaze_probe', 'KF', 'Gaze probe (huong nhin)', 'INFO',
              'không đo được', 'không lấy được world lúc nghỉ')
        return
    le, re_ = slot_k.get('leftEye'), slot_k.get('rightEye')
    if le is None or re_ is None:
        R.add('GEN_KF_gaze_probe', 'KF', 'Gaze probe (huong nhin)', 'INFO',
              'không có xương mắt', 'File không có xương leftEye/rightEye nên không đo được gaze')
        return
    hk = roles.get('head')
    if hk is None:
        R.add('GEN_KF_gaze_probe', 'KF', 'Gaze probe (huong nhin)', 'INFO',
              'không có head', 'không xác định được hướng đầu')
        return
    eye_mid = (Wm[le][:3, 3] + Wm[re_][:3, 3]) / 2
    head_pos = Wm[hk][:3, 3]
    # huong nhin ~ huong tu dau toi diem giua 2 mat, so voi +Z cua head
    fwd = Wm[hk][:3, :3] @ np.array([0.0, 0.0, 1.0])
    gaze = eye_mid - head_pos
    pitch = math.degrees(math.asin(float(np.clip(gaze[1] / (np.linalg.norm(gaze) + 1e-12), -1, 1))))
    ang = _ang_deg(gaze, fwd)
    st = 'WARN' if pitch < -15.0 else 'PASS'
    R.add('GEN_KF_gaze_probe', 'KF', 'Gaze probe (huong nhin)', st,
          f'pitch {pitch:.1f}°, lech {ang:.1f}°',
          ('mắt nhìn xuống quá 15° — gaze lệch khỏi hướng mong muốn' if st == 'WARN'
           else f'gaze pitch {pitch:.1f}° so với hướng đầu'))


# ----------------------------------------------------------------------------
# 3d-animator (MIT) — nhom D/A/W/B/R/H/O/L/E
# ----------------------------------------------------------------------------
def _tri_quality(P, F):
    """(face normals, vertex normals smooth 3 pass, sliver q) cho mesh (P, F)."""
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    cr = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cr, axis=1)
    fn = cr / (area2[:, None] + 1e-20)
    # vertex normal: trung binh co trong so dien tich
    vn = np.zeros_like(P)
    np.add.at(vn, F[:, 0], cr)
    np.add.at(vn, F[:, 1], cr)
    np.add.at(vn, F[:, 2], cr)
    vn = vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-20)
    # smooth 3 pass: trung binh voi hang xom (ke qua canh chung)
    try:
        import scipy.sparse as _sp  # noqa
        adj = None
    except Exception:
        adj = None
    # adjacency thu cong qua canh (du cho mesh vua; mesh lon thi gioi han)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    nbr = {}
    for u, v in E:
        nbr.setdefault(int(u), set()).add(int(v))
        nbr.setdefault(int(v), set()).add(int(u))
    cur = vn.copy()
    for _ in range(3):
        nxt = cur.copy()
        for i, ns in nbr.items():
            if ns:
                nxt[i] = (cur[i] + cur[list(ns)].mean(axis=0)) / 2.0
        nxt = nxt / (np.linalg.norm(nxt, axis=1, keepdims=True) + 1e-20)
        cur = nxt
    # dot moi tam giac voi trung binh 3 vertex normal smooth
    vn_tri = (cur[F[:, 0]] + cur[F[:, 1]] + cur[F[:, 2]]) / 3.0
    dot = np.einsum('ij,ij->i', fn, vn_tri)
    # sliver q = 4*sqrt(3)*A / sum(l^2)
    lab = np.linalg.norm(b - a, axis=1)
    lbc = np.linalg.norm(c - b, axis=1)
    lca = np.linalg.norm(a - c, axis=1)
    A = area2 / 2.0
    q = 4 * math.sqrt(3) * A / (lab ** 2 + lbc ** 2 + lca ** 2 + 1e-20)
    return dot, q


def _morph_defect_counts(glb, base, F, deltas, weights):
    """So tam giac folded/tilted/sliver cua mesh bien dang theo weights."""
    P = base.copy()
    for w, d in zip(weights, deltas):
        if w:
            P = P + w * d
    dot, q = _tri_quality(P, F)
    return int(np.sum(dot < 0)), int(np.sum(dot < 0.5)), int(np.sum(q < 0.1))


def check_3a_mesh(glb, sm, rig, R, roles, seg, dom):
    names, tg = _morph_targets(glb)
    if not tg:
        for cid, nm in [('GEN_3A_mesh_fold', 'Mesh fold (morph) dot < 0'),
                        ('GEN_3A_mesh_tilt', 'Mesh tilt (morph) dot < 0.5'),
                        ('GEN_3A_mesh_sliver', 'Mesh sliver (morph) q < 0.1'),
                        ('GEN_3A_combo_extremes', 'Combo extremes (scream/sob/...)')]:
            R.add(cid, 'D', nm, 'INFO', 'không có morph target',
                  'File không có morph target nên không đo được gập/nghiêng/dẹt theo shape key')
    else:
        mi, pr, base, deltas, nt = tg[0]
        try:
            F = glb.acc(pr['indices']).ravel().astype(int).reshape(-1, 3) \
                if 'indices' in pr else np.arange(len(base)).reshape(-1, 3)
        except Exception:
            F = np.arange(len(base) // 3 * 3).reshape(-1, 3)
        base_counts = _morph_defect_counts(glb, base, F, deltas, [0.0] * nt)
        worst = {'fold': (0, ''), 'tilt': (0, ''), 'sliver': (0, '')}
        for ti in range(nt):
            w = [0.0] * nt
            w[ti] = 1.0
            f, t, s = _morph_defect_counts(glb, base, F, deltas, w)
            for key, v in (('fold', f), ('tilt', t), ('sliver', s)):
                if v > worst[key][0]:
                    worst[key] = (v, f'target {ti}')
        for cid, nm, key, bidx in [
                ('GEN_3A_mesh_fold', 'Mesh fold (morph) dot < 0', 'fold', 0),
                ('GEN_3A_mesh_tilt', 'Mesh tilt (morph) dot < 0.5', 'tilt', 1),
                ('GEN_3A_mesh_sliver', 'Mesh sliver (morph) q < 0.1', 'sliver', 2)]:
            gate = max(2 * base_counts[bidx], 2)
            v, where = worst[key]
            R.add(cid, 'D', nm, 'FAIL' if v > gate else 'PASS',
                  f'{v} tam giac (gate {gate}, base {base_counts[bidx]})',
                  (f'{where} vuot gate max(2xbase, 2)' if v > gate
                   else f'xau nhat {where}: {v} tam giac, trong gate {gate}'))
        # D4 — combos
        worst_c, worst_c_det = 0, ''
        for cname, combo in FACE_COMBOS.items():
            w = [0.0] * nt
            ok = False
            for tn, val in combo.items():
                if tn in names:
                    w[names[tn]] = val
                    ok = True
            if not ok:
                continue
            f, t, s = _morph_defect_counts(glb, base, F, deltas, w)
            tot = f + t + s
            gate = max(2 * sum(base_counts), 2)
            if tot > worst_c:
                worst_c, worst_c_det = tot, f'{cname}: fold {f} tilt {t} sliver {s} (gate {gate})'
        R.add('GEN_3A_combo_extremes', 'D', 'Combo extremes (scream/sob/...)',
              'FAIL' if worst_c > max(2 * sum(base_counts), 2) else
              ('PASS' if worst_c_det else 'INFO'),
              worst_c_det or 'không có target nào của combo trong file',
              worst_c_det or 'không combo nào áp được (thiếu target ARKit)')
    # D5 — self-intersection capsule (rest pose)
    radii = _capsule_radii(glb, sm, rig, seg, dom)
    if not radii or not seg:
        R.add('GEN_3A_self_intersection', 'D', 'Self-intersection capsule', 'INFO',
              'không đo được', 'không tính được capsule (thiếu seg/radii)')
        return
    # Phan loai chain theo ROLES/slot (khong dung substring ten tho: 'LeftArm'
    # Mixamo khong chua 'upperarm' nen truoc day bi xep nham 'torso').
    chain_of = {}
    for k in seg:
        chain_of[k] = 'other'
    for s in ('L', 'R'):
        for role, ch in ((f'shoulder_{s}', f'arm_{s}'), (f'upperarm_{s}', f'arm_{s}'),
                         (f'lowerarm_{s}', f'arm_{s}'), (f'hand_{s}', f'arm_{s}'),
                         (f'upperleg_{s}', f'leg_{s}'), (f'lowerleg_{s}', f'leg_{s}'),
                         (f'foot_{s}', f'leg_{s}'), (f'toe_{s}', f'leg_{s}')):
            if role in roles and roles[role] in chain_of:
                chain_of[roles[role]] = ch
    for role in ('hips', 'spine', 'chest', 'neck'):
        if role in roles and roles[role] in chain_of:
            chain_of[roles[role]] = 'torso'
    if 'head' in roles and roles['head'] in chain_of:
        chain_of[roles['head']] = 'head'
    # Ngon tay (Thumb1/2/3, Index..., Middle...) khong co trong roles -> thua
    # huong chain cua to tien gan nhat (toi 4 cap): ngon tay thuoc tay, khong
    # phai chain rieng — neu khong, cap LeftForeArm vs LeftHandThumb1 (ke
    # nhau qua ban tay, d=81 mm) bao FAIL gia tren lhs.
    for k in list(chain_of):
        if chain_of[k] != 'other':
            continue
        p = rig.jparent[k]
        for _ in range(4):
            if p < 0:
                break
            if chain_of.get(p) not in (None, 'other'):
                chain_of[k] = chain_of[p]
                break
            p = rig.jparent[p]
    # Guard do tin cay capsule: ban kinh > 0.75x do dai doan = ao choang/vay
    # phong to (fix4 spine r55 392 mm / doan 118 mm = 3.32) -> bo qua doan do.
    seg_len = {k: float(np.linalg.norm(b - a)) for k, (a, b) in seg.items()}
    unreliable = {k for k, r in radii.items()
                  if r > 0.75 * max(seg_len.get(k, 0.0), 1e-9)}
    if unreliable:
        radii = {k: r for k, r in radii.items() if k not in unreliable}
    # cap xau nhat theo (d - thr) — capsule giao nhau khi gap < 0
    worst_gap, worst_pair = 1e9, ''
    tested = 0
    for a, (pa, qa) in seg.items():
        if a not in radii:
            continue
        if chain_of.get(a) not in ('arm_L', 'arm_R'):
            continue  # chi xet doan forearm/hand
        if rig.names[a].lower().find('forearm') < 0 and \
           rig.names[a].lower().find('lowerarm') < 0 and \
           rig.names[a].lower().find('hand') < 0:
            continue
        for b, (pb, qb) in seg.items():
            if b == a or b not in radii:
                continue
            if chain_of.get(b) in ('arm_L', 'arm_R'):
                continue
            # loai cap ke nhau: cha-con hoac chung khop (khoang cach 0 theo cau tao)
            if rig.jparent[a] == b or rig.jparent[b] == a:
                continue
            if rig.jparent[a] >= 0 and rig.jparent[a] == rig.jparent[b]:
                continue
            d = _seg_seg_dist(pa, qa, pb, qb)
            gap = d - (radii[a] + radii[b]) * 0.65
            tested += 1
            if gap < worst_gap:
                worst_gap = gap
                worst_pair = (f'{rig.names[a]} vs {rig.names[b]}: d={d * 1000:.0f}mm, '
                              f'nguong={(radii[a] + radii[b]) * 0.65 * 1000:.0f}mm')
    if not tested:
        R.add('GEN_3A_self_intersection', 'D', 'Self-intersection capsule', 'INFO',
              'capsule không tin cậy',
              ('không có cặp capsule để đo — ' +
               (f'{len(unreliable)} đoạn bị loại vì bán kính > 0.75× độ dài đoạn '
                f'(áo choàng/váy phồng: {", ".join(rig.names[k] for k in sorted(unreliable)[:4])})'
                if unreliable else 'thiếu radii/segment')))
        return
    R.add('GEN_3A_self_intersection', 'D', 'Self-intersection capsule',
          'FAIL' if worst_gap < 0 else 'PASS',
          worst_pair or 'không có cặp để đo',
          ('capsule forearm/hand giao capsule chain khác (slack 35%) — tay chìm vào thân ở tư thế nghỉ'
           if worst_gap < 0 else f'cặp gần nhất còn hở {worst_gap * 1000:.0f} mm: {worst_pair}'))


def check_3a_anim(glb, sm, rig, R, roles):
    ms = _motion(glb, rig, roles, R)
    H = sm.height
    Wm = _rest_world(rig)
    # ---- A1 foot-contact-measure ----
    if ms is None:
        for cid, nm in [('GEN_3A_foot_contact', 'Tiep xuc chan (3d-animator)'),
                        ('GEN_3A_hand_contact', 'Hand contact checker'),
                        ('GEN_3A_bake_check', 'Bake check (toe heights)'),
                        ('GEN_3A_effector_pop', 'Effector pop (>3x frame ke)'),
                        ('GEN_3A_angular_pop', 'Angular pop (chest >200°/s)'),
                        ('GEN_3A_ik_reach', 'IK reach (gian xuong >1.02)'),
                        ('GEN_3A_elbow_hinge', 'Elbow hinge (lech truc gap)'),
                        ('GEN_3A_forearm_twist', 'Forearm twist (-75..+100°)')]:
            R.add(cid, 'A' if cid.startswith('GEN_3A_foot') or cid.startswith('GEN_3A_hand')
                  else 'B' if 'bake' in cid or 'pop' in cid
                  else 'R' if 'ik_reach' in cid else 'H', nm, 'INFO',
                  'không đo được', 'không lấy được motion samples')
    else:
        # chan: hip->ankle luc nghi, mac dinh 0.85 m (3d-animator LEG_M)
        leg = 0.85
        try:
            if Wm is not None and 'hips' in roles and 'foot_L' in roles:
                leg = float(np.linalg.norm(Wm[roles['hips']][:3, 3] -
                                           Wm[roles['foot_L']][:3, 3]))
                leg = leg if leg > 0.2 else 0.85
        except Exception:
            pass
        toe_k = {s: roles.get(f'toe_{s}') or roles.get(f'foot_{s}') for s in ('L', 'R')}
        worst_slide, worst_contact, det = 0.0, 0.0, ''
        for clip, cd in ms.items():
            n = cd['n']
            if n < 3:
                continue
            dt = 1.0 / cd['fps']
            for s, k in toe_k.items():
                if k is None or k not in cd['pos']:
                    continue
                P = cd['pos'][k]
                h = P[:, 1]
                floor = float(np.percentile(h, 5))
                v = np.linalg.norm(np.diff(P[:, [0, 2]], axis=0), axis=1) / dt
                v = np.concatenate([[0.0], v])
                contact = (h < floor + 0.06 * leg) & (v < 0.35 * leg)
                # chi tin slide median khi du frame contact (>= 10 frame, >= 5%);
                # clip Walk ngan cua boss1 chi co 3 frame contact -> bo qua
                if contact.sum() >= 10 and contact.mean() >= 0.05:
                    slide = float(np.median(v[contact]))
                    cp = float(contact.mean() * 100)
                    if slide > worst_slide:
                        worst_slide, det = slide, (f'{clip} chan {s}: contact {cp:.0f}%, '
                                                   f'slide median {slide * 1000:.0f} mm/s')
                    worst_contact = max(worst_contact, cp)
        R.add('GEN_3A_foot_contact', 'A', 'Tiep xuc chan (3d-animator)',
              'FAIL' if worst_slide > 0.25 else 'WARN' if worst_slide > 0.10 else 'PASS',
              f'slide median max {worst_slide * 1000:.0f} mm/s',
              det or 'không có đủ frame contact (>= 10 frame, >= 5%) để đo slide')
        # ---- A2 hand-contact (mesh-based, theo merge list) ----
        # Signed distance tu ban tay toi mesh torso da bake: dinh torso
        # (dominant weight hips/spine/chest/neck >= 0.6) dua ve he local cua
        # hong luc nghi (1 lan), KD-tree; moi frame: tay -> he local hong
        # hien tai, query dinh gan nhat, dau = theo phap tuyen dinh do.
        # Gia dinh sm.P cung he voi Wm (mesh node khong co transform rieng —
        # dung voi file Mixamo/UniRig; D5 dung chung gia dinh nay).
        worst_depth, worst_gap, det2 = 0.0, 0.0, ''
        a2_note = ''
        try:
            torso_keys = [roles[k] for k in ('hips', 'spine', 'chest', 'neck')
                          if k in roles]
            Dd = sm.dense(len(rig.joints))
            dom2 = np.argmax(Dd, axis=1)
            msk = np.isin(dom2, torso_keys) & \
                (Dd[np.arange(len(Dd)), dom2] >= 0.6)
            tree = None
            Ploc = Nloc = None
            if msk.sum() >= 20 and Wm is not None and 'hips' in roles:
                Pt = sm.P[msk]
                Nt = sm.Nw[sm.inv[msk]]
                R0h = Wm[roles['hips']][:3, :3]
                t0h = Wm[roles['hips']][:3, 3]
                Ploc = (Pt - t0h) @ R0h.T
                Nloc = Nt @ R0h.T
                try:
                    from scipy.spatial import cKDTree as _KD2
                    tree = _KD2(Ploc)
                except Exception:
                    tree = None  # fallback brute-force theo chunk
            if Ploc is None:
                a2_note = 'không đủ đỉnh torso (dominant weight >= 0.6) để dựng KD-tree'
            else:
                hk_hips = roles['hips']
                for clip, cd in ms.items():
                    n = cd['n']
                    if n < 5:
                        continue
                    # lay clip goc de sample 15fps (motion samples la 30fps)
                    an = next((a for a in glb.g.get('animations', [])
                               if a.get('name') == clip), None)
                    if an is None:
                        continue
                    dur = rig.duration(an)
                    nf = max(2, int(round(dur * 15)) + 1)
                    Wh_list = []
                    for t in np.linspace(0, dur, nf):
                        ov = rig.sample(an, t)
                        Wh_list.append(_node_world(glb, rig, hk_hips, ov))
                    for s in ('L', 'R'):
                        hk = roles.get(f'hand_{s}')
                        if hk is None or hk not in cd['pos']:
                            continue
                        signed = np.full(nf, np.nan)
                        for fi, t in enumerate(np.linspace(0, dur, nf)):
                            Wh = Wh_list[fi]
                            if Wh is None:
                                continue
                            mi = min(n - 1, int(round(t * cd['fps'])))
                            pw = cd['pos'][hk][mi]
                            Rh = Wh[:3, :3]
                            th = Wh[:3, 3]
                            pl = (pw - th) @ Rh.T
                            if tree is not None:
                                d, ix = tree.query(pl)
                                dv = pl - Ploc[ix]
                            else:
                                dd = np.linalg.norm(Ploc - pl, axis=1)
                                ix = int(np.argmin(dd))
                                d = float(dd[ix])
                                dv = pl - Ploc[ix]
                            sgn = -1.0 if float(dv @ Nloc[ix]) < 0 else 1.0
                            signed[fi] = sgn * d
                        # plateau: chuoi lien tuc >= 5 frame |signed| < 12 cm
                        run = 0
                        run_vals = []
                        for fi in range(nf + 1):
                            v = signed[fi] if fi < nf else np.nan
                            if np.isnan(v) or abs(v) >= 0.12:
                                if run >= 5 and run_vals:
                                    arr = np.array(run_vals)
                                    dep = float(-np.min(arr)) if np.min(arr) < 0 else 0.0
                                    gp = float(np.max(arr)) if np.max(arr) > 0 else 0.0
                                    if gp > worst_gap:
                                        worst_gap = gp
                                        if dep <= worst_depth and not det2:
                                            det2 = (f'{clip} tay {s}: gap plateau '
                                                    f'{gp * 1000:.0f} mm (không xuyên)')
                                    if dep > worst_depth:
                                        worst_depth, det2 = (
                                            dep, f'{clip} tay {s}: xuyen {dep * 1000:.0f} mm, '
                                                 f'gap {gp * 1000:.0f} mm')
                                run, run_vals = 0, []
                                continue
                            run += 1
                            run_vals.append(v)
        except Exception as e:
            a2_note = f'lỗi khi đo mesh-based: {str(e)[:100]}'
        st = 'FAIL' if (worst_depth > 0.03 or worst_gap > 0.025) else \
            'WARN' if (worst_depth > 0.01 or worst_gap > 0.015) else 'PASS'
        R.add('GEN_3A_hand_contact', 'A', 'Hand contact checker', st,
              f'xuyen max {worst_depth * 1000:.0f} mm, gap plateau {worst_gap * 1000:.0f} mm'
              if det2 else ('không có plateau tay gần thân' if not a2_note else a2_note),
              det2 or (a2_note or 'không có plateau ≥ 5 frame tay trong 12 cm thân để đo gap/depth')
              + ' — signed distance tới mesh torso (KD-tree, hệ local hông)')
        # ---- B1 bake-check (toe heights, SO VOI REST — khong so voi floor) ----
        # Merge list: walk toe min - restToeY trong [-2, +15] mm; idle toe range
        # ~10 mm; run flight max - restToeY 250-320 mm. Do that tren 5 file mau:
        # boss1 Run chi len 39 mm (khong co flight that), fix4 Run 206 mm,
        # lhs Run 302 mm, lhs Idle range 71 mm -> band PASS/WARN/FAIL duoi day.
        b1_bad, b1_det, b1_sev = [], '', 'PASS'
        rest_toe = None
        try:
            rt = [float(Wm[toe_k[s]][1, 3]) for s in ('L', 'R')
                  if toe_k[s] is not None]
            rest_toe = float(np.mean(rt)) if rt else None
        except Exception:
            rest_toe = None
        for clip, cd in ms.items():
            n = cd['n']
            if n < 3 or rest_toe is None:
                continue
            nm = clip.lower()
            toes = [cd['pos'][k][:, 1] for s in ('L', 'R')
                    for k in [toe_k[s]] if k is not None and k in cd['pos']]
            if not toes:
                continue
            allh = np.concatenate(toes)
            if 'walk' in nm:
                mn = float(np.min(allh) - rest_toe)
                if mn < -0.02 or mn > 0.04:
                    b1_bad.append(f'{clip} walk toe min {mn * 1000:.0f} mm (chuan -2..+15 mm)')
                    b1_sev = 'FAIL'
                elif mn < -0.002 or mn > 0.015:
                    b1_bad.append(f'{clip} walk toe min {mn * 1000:.0f} mm (chuan -2..+15 mm)')
                    b1_sev = 'WARN' if b1_sev == 'PASS' else b1_sev
            elif 'idle' in nm:
                rng = float(np.max(allh) - np.min(allh))
                if rng > 0.08:
                    b1_bad.append(f'{clip} idle toe range {rng * 1000:.0f} mm (chuan ~10 mm)')
                    b1_sev = 'FAIL'
                elif rng > 0.015:
                    b1_bad.append(f'{clip} idle toe range {rng * 1000:.0f} mm (chuan ~10 mm)')
                    b1_sev = 'WARN' if b1_sev == 'PASS' else b1_sev
            elif 'run' in nm:
                mx = float(np.max(allh) - rest_toe)
                if mx < 0.12 or mx > 0.48:
                    b1_bad.append(f'{clip} run toe flight max {mx * 1000:.0f} mm (chuan 250-320 mm)')
                    b1_sev = 'FAIL'
                elif mx < 0.22 or mx > 0.36:
                    b1_bad.append(f'{clip} run toe flight max {mx * 1000:.0f} mm (chuan 250-320 mm)')
                    b1_sev = 'WARN' if b1_sev == 'PASS' else b1_sev
        # FIX 2026-12-05 — FALSE POSITIVE, KHÔNG CHẤM NỮA (giữ rule trong danh
        # sách đếm: vẫn phát 1 mục INFO với đúng ID này, không xóa khỏi
        # DIAG_RULES_EXT5). Lý do: GLB KHÔNG có clip nguồn nên không thể đo
        # "bake-exact" thật — rule này chỉ đối chiếu toe heights với 3 khoảng
        # tư thế cố định (walk −2..+15 mm, idle range ~10 mm, run flight
        # 250–320 mm); mọi clip hợp lệ ngoài 3 mẫu đó (nhảy, đá, cúi, cầu
        # thang, tấn thấp) đều bị FAIL oan. Toe height lệch là tư thế, không
        # phải sai số bake. Số đo cũ vẫn ghi trong detail để đối chiếu.
        R.add('GEN_3A_bake_check', 'B', 'Bake check (toe heights)',
              'INFO', 'không chấm (false positive đã biết)',
              ((f'{len(b1_bad)} clip lech toe-height: ' + '; '.join(b1_bad[:3]) +
                ' — chi ghi de doi chieu, KHONG cham: khong co clip nguon trong GLB '
                'nen khong do duoc bake-exact; toe height lech la tu the hop le.')
               if b1_bad else 'toe heights trong chuan (so với rest) — chi ghi de doi chieu, rule nay khong cham nua.'))
        # ---- B2 effector-pop ----
        # Gom cac frame lien tiep bi flag thanh 1 event: event dai 1 frame
        # moi la pop; chuoi >= 2 frame nhanh la chuyen dong nhanh that (vd buoc
        # nhanh khi dam), khong tinh la pop. Do that: boss1 Attack_Punch
        # foot_R f14+f15 = 1 event dai 2 -> khong tinh; Kick f6 = 1 pop.
        n_pop, ex_pop, n_fast = 0, '', 0
        for clip, cd in ms.items():
            n = cd['n']
            if n < 6:
                continue
            dt = 1.0 / cd['fps']
            for key in ('hand_L', 'hand_R', 'foot_L', 'foot_R'):
                k = roles.get(key)
                if k is None or k not in cd['pos']:
                    continue
                P = cd['pos'][k]
                sp = np.linalg.norm(np.diff(P, axis=0), axis=1) / dt
                flagged = []
                for i in range(2, len(sp) - 2):
                    neigh = np.median(np.concatenate([sp[i - 2:i], sp[i + 1:i + 3]]))
                    if sp[i] > 3 * max(neigh, 1e-6) and sp[i] > 0.5:
                        flagged.append(i)
                # gom chuoi lien tiep
                run = []
                for i in flagged + [10 ** 9]:
                    if run and i == run[-1] + 1:
                        run.append(i)
                        continue
                    if len(run) == 1:
                        n_pop += 1
                        if not ex_pop:
                            j = run[0]
                            neigh = np.median(np.concatenate(
                                [sp[j - 2:j], sp[j + 1:j + 3]]))
                            ex_pop = (f'{clip} {key} f{j}: {sp[j]:.2f} m/s '
                                      f'vs ke {neigh:.2f} m/s')
                    elif len(run) >= 2:
                        n_fast += 1
                    run = [i] if i < 10 ** 8 else []
        R.add('GEN_3A_effector_pop', 'B', 'Effector pop (>3x frame ke)',
              'FAIL' if n_pop >= 3 else 'WARN' if n_pop else 'PASS',
              f'{n_pop} pop' + (f', {n_fast} chuoi nhanh (khong tinh)' if n_fast else ''),
              ex_pop or 'không có frame đơn nào nhanh hơn 3× frame kề')
        # ---- B3 angular-pop (world) ----
        # Van toc goc WORLD (khong phai dao ham goc local so voi nghi — cach cu
        # danh gia thap). Pop = 1 frame nhanh >200°/s VA >3x median frame ke
        # (xoay lien tuc, vd xoay 360° cua ToanPhongCuoc 376°/s, khong phai pop).
        worst_ang, ex_ang, n_apop, max_sust = 0.0, '', 0, 0.0
        try:
            for an in glb.g.get('animations', []):
                dur = rig.duration(an)
                nf = max(2, int(round(dur * 15)) + 1)
                dt = dur / (nf - 1) if nf > 1 else 1.0
                for key in ('chest', 'hips', 'spine', 'head'):
                    k = roles.get(key)
                    if k is None:
                        continue
                    wser = []
                    prev = None
                    for t in np.linspace(0, dur, nf):
                        ov = rig.sample(an, t)
                        Wf = T.joint_world(rig, ov)
                        Rc = Wf[k][:3, :3]
                        if prev is not None:
                            Rm = prev.T @ Rc
                            c = float(np.clip((np.trace(Rm) - 1) / 2, -1, 1))
                            wser.append(math.degrees(math.acos(c)) / dt)
                        prev = Rc
                    wser = np.array(wser)
                    if len(wser) == 0:
                        continue
                    mx = float(np.max(wser))
                    if mx > max_sust:
                        max_sust = mx
                    for i in range(2, len(wser) - 2):
                        neigh = np.median(np.concatenate([wser[i - 2:i], wser[i + 1:i + 3]]))
                        if wser[i] > 200 and wser[i] > 3 * max(neigh, 1e-6):
                            n_apop += 1
                            if wser[i] > worst_ang:
                                worst_ang = float(wser[i])
                                ex_ang = (f'{an.get("name")} {key} t={i * dt:.2f}s: '
                                          f'{wser[i]:.0f}°/s vs ke {neigh:.0f}°/s')
        except Exception:
            pass
        R.add('GEN_3A_angular_pop', 'B', 'Angular pop (chest >200°/s)',
              'FAIL' if n_apop >= 3 else 'WARN' if n_apop else 'PASS',
              f'{n_apop} pop (spike max {worst_ang:.0f}°/s; xoay lien tuc max {max_sust:.0f}°/s)',
              ex_ang or f'không có spike góc nào >200°/s và >3× frame kề (xoay liên tục max {max_sust:.0f}°/s)')
        # ---- R2 IK-reach ----
        # Chi cham diem theo max vuot cuc dai giai phau (>1.02 = gian xuong
        # that). Tieu chi cu "frac >30% frame >0.985" la false positive: tay
        # Walk cua lhs thang gan het clip (max 0.991, 100% frame >0.985) la
        # dung tu the di bo binh thuong; ToanPhongCuoc tay R 76% >0.985 la the
        # vo giu tay duoi. Frac chi ghi vao detail de tham khao.
        worst_ext, ex_ext, worst_frac = 0.0, '', 0.0
        try:
            rest_len = {}
            if Wm is not None:
                for a, b, c in (('shoulder_L', 'upperarm_L', 'lowerarm_L'),
                                ('shoulder_R', 'upperarm_R', 'lowerarm_R'),
                                ('hips', 'upperleg_L', 'lowerleg_L'),
                                ('hips', 'upperleg_R', 'lowerleg_R')):
                    if a in roles and b in roles and c in roles:
                        rest_len[(a, c)] = float(
                            np.linalg.norm(Wm[roles[b]][:3, 3] - Wm[roles[a]][:3, 3]) +
                            np.linalg.norm(Wm[roles[c]][:3, 3] - Wm[roles[b]][:3, 3]))
            for clip, cd in ms.items():
                for (a, c), L0 in rest_len.items():
                    ka, kc = roles[a], roles[c]
                    if ka not in cd['pos'] or kc not in cd['pos'] or L0 < 1e-6:
                        continue
                    d = np.linalg.norm(cd['pos'][kc] - cd['pos'][ka], axis=1) / L0
                    m = float(np.max(d))
                    fr = float(np.mean(d > 0.985)) * 100
                    if m > worst_ext:
                        worst_ext, ex_ext, worst_frac = m, f'{clip} {a}->{c}: {m:.3f}', fr
        except Exception:
            pass
        R.add('GEN_3A_ik_reach', 'R', 'IK reach (gian xuong >1.02)',
              'FAIL' if worst_ext > 1.02 else 'WARN' if worst_ext > 1.005 else 'PASS',
              f'duoi max {worst_ext:.3f}' +
              (f' ({worst_frac:.0f}% frame >0.985 o cap xau nhat)' if worst_frac else ''),
              ex_ext + (' — vượt cực đại giải phẫu 1.02× (giãn xương thật)' if worst_ext > 1.02
                        else ' (tỉ lệ frame >0.985 chỉ tham khảo: tay thẳng khi đi bộ/võ là bình thường)'))
        # ---- H1 elbow-hinge (SWING-TWIST) ----
        # Truc hinge = truc swing cua rotation tuong doi ForeArm vs UpperArm
        # sau khi tach twist quanh truc doc cang tay (swing-twist
        # decomposition). Phuong phap mat-phang S-E-W va huong-gap bi nhieu
        # boi pronation (co tay xoay lam mat phang gap xoay theo toi 90° tren
        # ca 3 file mau) va boi tay duoi thang luc nghi (huong gap khong xac
        # dinh). Do that: boss1 40,7°/39,5° (WARN), lhs 64,6°/38,4° (WARN),
        # fix4 khong do duoc (swing luc nghi < 10° — tay thang, khong co truc
        # hinge de so). Nguong merge list giu nguyen: > 15° WARN / > 70° FAIL.
        worst_hinge, ex_hinge, h1_info = 0.0, '', ''
        try:
            if Wm is not None:
                for s in ('L', 'R'):
                    ua, fa, ha = (roles.get(f'upperarm_{s}'), roles.get(f'lowerarm_{s}'),
                                  roles.get(f'hand_{s}'))
                    if None in (ua, fa, ha):
                        continue
                    d0 = Wm[ha][:3, 3] - Wm[fa][:3, 3]
                    d0 = d0 / (np.linalg.norm(d0) + 1e-12)
                    d0l = Wm[ua][:3, :3].T @ d0

                    def _swing(Wua, Wfa):
                        qu = T.mat2quat(Wua[:3, :3])
                        qf = T.mat2quat(Wfa[:3, :3])
                        qr = _qmul(_qconj(qu), qf)
                        tv = float(np.dot(qr[:3], d0l))
                        qt = np.array([d0l[0] * tv, d0l[1] * tv, d0l[2] * tv, qr[3]])
                        nq = float(np.linalg.norm(qt))
                        if nq < 1e-9:
                            return None, 0.0
                        qt = qt / nq
                        qs = _qmul(qr, _qconj(qt))
                        sang = 2 * math.degrees(math.atan2(float(np.linalg.norm(qs[:3])), qs[3]))
                        sang = abs((sang + 180) % 360 - 180)
                        if sang < 10.0:
                            return None, sang
                        return qs[:3] / (np.linalg.norm(qs[:3]) + 1e-12), sang

                    a0, rest_sang = _swing(Wm[ua], Wm[fa])
                    if a0 is None:
                        h1_info += (f'tay {s}: swing lúc nghỉ {rest_sang:.0f}° < 10° '
                                    f'— không có trục hinge để so; ')
                        continue
                    for an in glb.g.get('animations', []):
                        dur = rig.duration(an)
                        nf = max(2, int(round(dur * 15)) + 1)
                        for t in np.linspace(0, dur, nf):
                            ov = rig.sample(an, t)
                            Wf = T.joint_world(rig, ov)
                            ax, sang = _swing(Wf[ua], Wf[fa])
                            if ax is None:
                                continue
                            ang = math.degrees(math.acos(
                                min(1.0, abs(float(np.dot(ax, a0))))))
                            if ang > worst_hinge:
                                worst_hinge, ex_hinge = ang, (
                                    f'{an.get("name")} tay {s} t={t:.2f}s: {ang:.0f}° '
                                    f'(swing {sang:.0f}°)')
        except Exception:
            pass
        if not ex_hinge and h1_info:
            R.add('GEN_3A_elbow_hinge', 'H', 'Elbow hinge (lech truc gap)',
                  'INFO', 'không đo được', h1_info.strip())
        else:
            R.add('GEN_3A_elbow_hinge', 'H', 'Elbow hinge (lech truc gap)',
                  'FAIL' if worst_hinge > 70 else 'WARN' if worst_hinge > 15 else 'PASS',
                  f'lech truc swing max {worst_hinge:.1f}°' + (f' ({h1_info.strip()})' if h1_info else ''),
                  ex_hinge or 'trục hinge (swing sau khi tách twist) giữ trong ~15° so với lúc nghỉ')
        # ---- H2 forearm-twist ----
        worst_tw, ex_tw = 0.0, ''
        try:
            if T is not None and Wm is not None:
                for s in ('L', 'R'):
                    fa, ha = roles.get(f'lowerarm_{s}'), roles.get(f'hand_{s}')
                    if fa is None or ha is None:
                        continue
                    def _twist(Wfa, Wha, Pfa, Pha):
                        qf = T.mat2quat(Wfa[:3, :3])
                        qh = T.mat2quat(Wha[:3, :3])
                        qr = _qmul(_qconj(qf), qh)
                        ax = Pha - Pfa
                        ax = ax / (np.linalg.norm(ax) + 1e-12)
                        # 2*atan2 tra (-360, 360] — wrap ve (-180, 180] ngay:
                        # khong wrap thi rest twist -360° lam lech moi rel
                        # (fix4 tay L: 100% frame >100° gia truoc day).
                        tw = math.degrees(2 * math.atan2(float(np.dot(qr[:3], ax)), qr[3]))
                        return (tw + 180) % 360 - 180
                    t0 = _twist(Wm[fa], Wm[ha], Wm[fa][:3, 3], Wm[ha][:3, 3])
                    for an in glb.g.get('animations', []):
                        dur = rig.duration(an)
                        n = max(2, int(round(dur * 15)) + 1)
                        # bo 2 frame dau/cuoi moi clip: bien clip FBX upload
                        # thuong giat (ToanPhongCuoc tay L 179° o f1, tay R
                        # 177° o f1; cung luc B2 thay pop 7-8 m/s o f2) —
                        # do la gian doan dau/cuoi clip, khong phai xoan that.
                        for fi, t in enumerate(np.linspace(0, dur, n)):
                            if fi < 2 or fi >= n - 2:
                                continue
                            ov = rig.sample(an, t)
                            Wf = T.joint_world(rig, ov)
                            tw = _twist(Wf[fa], Wf[ha], Wf[fa][:3, 3], Wf[ha][:3, 3])
                            rel = (tw - t0 + 180) % 360 - 180
                            if abs(rel) > abs(worst_tw):
                                worst_tw, ex_tw = rel, f'{an.get("name")} tay {s}: {rel:.0f}°'
        except Exception:
            pass
        # FIX 2026-12-05 — FALSE POSITIVE, KHÔNG CHẤM NỮA (giữ rule trong danh
        # sách đếm: vẫn phát 1 mục INFO với đúng ID này, không xóa khỏi
        # DIAG_RULES_EXT5). Lý do (bug tọa độ, đã ghi trong ext7 dòng 171–173):
        # twist đo bằng quaternion world của forearm/hand so với rest, CHIẾU
        # lên trục cẳng tay — nên nó lẫn cả xoay của TOÀN CHUỖI TAY (vai/cánh
        # tay nâng + xoay làm quaternion tương đối quay theo), không phải xoắn
        # trục riêng của cẳng tay; mốc "mid-prone lúc nghỉ" cũng không đảm bảo
        # trên mọi rig (rest pose khác nhau). Kết quả: clip vung tay/đấm cao
        # bị đo >100° dù cẳng tay không xoắn thật. Thay thế: PHYS-33/34 (ext7)
        # đo tốc độ/gia tốc góc bằng góc geodesic R(f+1)·R(f)ᵀ, không dùng hệ
        # tọa độ Euler/twist này. Số đo cũ vẫn ghi trong detail để đối chiếu.
        R.add('GEN_3A_forearm_twist', 'H', 'Forearm twist (-75..+100°)',
              'INFO', 'không chấm (false positive đã biết — bug tọa độ)',
              (f'twist max do duoc {worst_tw:.0f}° ({ex_tw}) — chi ghi de doi chieu, KHONG cham: '
               f'so do lan ca xoay chuoi tay, khong phai xoan truc cang tay that. '
               f'Xem PHYS-33/34 (ext7, goc geodesic).'))
    # ---- A3 footstep-sync / A4 weapon / R1 retarget / W1/W2/W3 / O1 / L1 / E1 ----
    _check_3a_misc(glb, sm, rig, R, roles, ms)


def _check_3a_misc(glb, sm, rig, R, roles, ms):
    # A3 — step event: GLB khong co kenh step-event
    steps = []
    for an in glb.g.get('animations', []):
        ex = an.get('extras') or {}
        for k in ('steps', 'footsteps', 'stepEvents'):
            if k in ex:
                steps.append((an.get('name'), k))
    R.add('GEN_3A_footstep_sync', 'A', 'Footstep sync (event == frame contact)',
          'INFO', 'không có step event' if not steps else f'{len(steps)} event',
          ('GLB không có kênh step-event nên không đo được sync — cần extras bước chân trong animation'
           if not steps else f'có step event ở {steps[:2]} (chưa đối chiếu frame contact — cần đo tay)'))
    # A4 — weapon in body
    nodes = glb.g.get('nodes', [])
    wnodes = [(i, n) for i, n in enumerate(nodes)
              if WEAPON_RE.search(n.get('name', ''))]
    if not wnodes:
        R.add('GEN_3A_weapon_in_body', 'A', 'Weapon in body (luoi khong cham than)',
              'INFO', 'không có node vũ khí',
              'File không có node tên sword/blade/kiếm/gậy... nên không đo được (kiếm dính liền mesh thì không tách được lưỡi)')
    else:
        R.add('GEN_3A_weapon_in_body', 'A', 'Weapon in body (luoi khong cham than)',
              'INFO', f'{len(wnodes)} node vũ khí',
              'Có node vũ khí nhưng chưa đo tự động (cần định nghĩa lưỡi theo mesh) — kiểm bằng mắt: '
              + ', '.join(n.get('name', '') for _, n in wnodes[:3]))
    # R1 — retarget: can cap source/target
    R.add('GEN_3A_retarget_check', 'R', 'Retarget check (dot≈1, hinge≈0°)',
          'INFO', 'không đo được từ GLB đơn',
          'Cần file nguồn + file đích để so dot hướng xương và hinge khuỷu/gối — GLB đơn không có nguồn')
    # W1/W2/W3 — gait so lieu
    if ms is None:
        for cid, nm in [('GEN_3A_playback_rate', 'Playback rate band 0.85–1.2'),
                        ('GEN_3A_cadence_autocorr', 'Cadence autocorrelation'),
                        ('GEN_3A_natural_speed', 'Natural speed (median 1s)')]:
            R.add(cid, 'W', nm, 'INFO', 'không đo được', 'không lấy được motion samples')
    else:
        # W3 natural speed (median cua so 1s) + W1 (can toc do dich)
        loco = {}
        for clip, cd in ms.items():
            if re.search(r'walk|run|jog|sprint', clip, re.I):
                hk = roles.get('hips')
                if hk is None or hk not in cd['pos']:
                    continue
                P = cd['pos'][hk][:, [0, 2]]
                dur = cd['dur']
                n = cd['n']
                if dur <= 0 or n < 2:
                    continue
                wins = []
                fps = cd['fps']
                wlen = max(2, int(round(fps)))
                for i in range(0, max(1, n - wlen), max(1, wlen // 2)):
                    seg = P[i:i + wlen]
                    if len(seg) >= 2:
                        wins.append(float(np.linalg.norm(seg[-1] - seg[0])) /
                                    max(1e-6, (len(seg) - 1) / fps))
                if wins:
                    loco[clip] = float(np.median(wins))
        if loco:
            det = '; '.join(f'{c}: {v:.2f} m/s ({v / 0.85:.2f} leg/s)' for c, v in loco.items())
            R.add('GEN_3A_natural_speed', 'W', 'Natural speed (median 1s)', 'INFO',
                  det, 'Tốc độ tự nhiên từng clip di chuyển (median các cửa sổ 1 s; chân giả định 0.85 m)')
            R.add('GEN_3A_playback_rate', 'W', 'Playback rate band 0.85–1.2', 'INFO',
                  det, 'Cần tốc độ đích (design) để tính rate = target/natural — GLB chỉ đo được natural speed')
        else:
            R.add('GEN_3A_natural_speed', 'W', 'Natural speed (median 1s)', 'INFO',
                  'không có clip di chuyển', 'Không có clip Walk/Run/Jog/Sprint')
            R.add('GEN_3A_playback_rate', 'W', 'Playback rate band 0.85–1.2', 'INFO',
                  'không có clip di chuyển', 'Cần clip di chuyển + tốc độ đích để tính rate')
        # W2 cadence autocorrelation
        cad_det, cad_n = [], 0
        for clip, cd in ms.items():
            if cd['dur'] <= 1.5:
                continue
            for s in ('L', 'R'):
                k = roles.get(f'toe_{s}') or roles.get(f'foot_{s}')
                if k is None or k not in cd['pos']:
                    continue
                h = cd['pos'][k][:, 1].astype(float)
                h = h - h.mean()
                fps = cd['fps']
                lo, hi = int(round(0.4 * fps)), int(round(2.5 * fps))
                if len(h) < hi + 2:
                    continue
                ac = np.correlate(h, h, mode='full')[len(h) - 1:]
                if ac[0] <= 0:
                    continue
                seg = ac[lo:hi + 1]
                pk = int(np.argmax(seg)) + lo
                if ac[pk] > 0.3 * ac[0]:
                    period = pk / fps
                    cad = 120.0 / period
                    cad_det.append(f'{clip} chan {s}: {cad:.0f} bước/ph (chu kỳ {period:.2f}s)')
                    cad_n += 1
                    break
        R.add('GEN_3A_cadence_autocorr', 'W', 'Cadence autocorrelation', 'INFO',
              '; '.join(cad_det[:4]) if cad_det else 'không đo được',
              ('Nhịp bước bằng autocorrelation cao độ bàn chân (peak > 0.3×ac[0], chu kỳ 0.4–2.5 s); '
               'chỉ tính clip dài > 1.5 s' if cad_det else
               'Không có clip dài > 1.5 s hoặc autocorrelation không có peak rõ'))
    # O1 pose-probe
    Wm = _rest_world(rig)
    if Wm is None:
        R.add('GEN_3A_pose_probe', 'O', 'Pose probe (hip %, facing)', 'INFO',
              'không đo được', 'không lấy được world lúc nghỉ')
    else:
        try:
            hk = roles.get('hips')
            hips_y = float(Wm[hk][1, 3]) if hk is not None else 0.0
            # chan dai = upperLeg + lowerLeg luc nghi
            leg_len = 0.0
            for a, b in (('upperleg_L', 'lowerleg_L'), ('upperleg_R', 'lowerleg_R')):
                if a in roles and b in roles:
                    leg_len = max(leg_len, float(
                        np.linalg.norm(Wm[roles[a]][:3, 3] - Wm[hk][:3, 3]) +
                        np.linalg.norm(Wm[roles[b]][:3, 3] - Wm[roles[a]][:3, 3])))
            ratio = hips_y / leg_len if leg_len > 1e-6 else 0.0
            # facing: huong tien = giua ngon - giua ban chan
            fwd = None
            if all(k in roles for k in ('toe_L', 'toe_R', 'foot_L', 'foot_R')):
                f = (Wm[roles['toe_L']][:3, 3] + Wm[roles['toe_R']][:3, 3]
                     - Wm[roles['foot_L']][:3, 3] - Wm[roles['foot_R']][:3, 3]) / 2
                f[1] = 0
                if np.linalg.norm(f) > 1e-6:
                    fwd = f / np.linalg.norm(f)
            face_ang = _ang_deg(fwd, np.array([0.0, 0.0, 1.0])) if fwd is not None else 0.0
            st = 'WARN' if (ratio < 0.87 or face_ang > 50) else 'PASS'
            R.add('GEN_3A_pose_probe', 'O', 'Pose probe (hip %, facing)', st,
                  f'hip {ratio * 100:.0f}% chan, facing {face_ang:.0f}°',
                  (f'hông {ratio * 100:.0f}% chiều dài chân (đứng ~95%+, ready 87–91%), '
                   f'facing lệch {face_ang:.0f}° khỏi +Z' if st == 'WARN'
                   else f'tư thế nghỉ đứng thẳng (hông {ratio * 100:.0f}%), facing {face_ang:.0f}°'))
        except Exception as e:
            R.add('GEN_3A_pose_probe', 'O', 'Pose probe (hip %, facing)', 'INFO',
                  'không đo được', str(e)[:120])
    # L1 leg-probe (bao cao, khong nguong cung)
    try:
        if Wm is not None and all(k in roles for k in
                                  ('upperleg_L', 'lowerleg_L', 'foot_L', 'toe_L',
                                   'upperleg_R', 'lowerleg_R', 'foot_R', 'toe_R')):
            det = []
            for s in ('L', 'R'):
                ul, ll, ft, toe = (roles[f'upperleg_{s}'], roles[f'lowerleg_{s}'],
                                  roles[f'foot_{s}'], roles[f'toe_{s}'])
                knee = 180.0 - _ang_deg(Wm[ul][:3, 3] - Wm[ll][:3, 3],
                                        Wm[ft][:3, 3] - Wm[ll][:3, 3])
                yaw = _ang_deg(Wm[toe][:3, 3] - Wm[ft][:3, 3], np.array([0.0, 0.0, 1.0]))
                det.append(f'{s}: knee flex {knee:.0f}°, foot yaw {yaw:.0f}°')
            aw = float(np.linalg.norm(Wm[roles["foot_L"]][:3, 3] -
                                      Wm[roles["foot_R"]][:3, 3]))
            R.add('GEN_3A_leg_probe', 'L', 'Leg probe (knee/yaw/ankle)', 'INFO',
                  '; '.join(det) + f'; ankle width {aw * 1000:.0f} mm',
                  'Đo chân lúc nghỉ (knee flex, foot yaw, ankle width) — không ngưỡng pass cứng, dùng để so sánh import path')
        else:
            R.add('GEN_3A_leg_probe', 'L', 'Leg probe (knee/yaw/ankle)', 'INFO',
                  'không đủ xương chân', 'Thiếu xương chân để đo leg probe')
    except Exception as e:
        R.add('GEN_3A_leg_probe', 'L', 'Leg probe (knee/yaw/ankle)', 'INFO',
              'không đo được', str(e)[:120])
    # E1 — subdiv: khong co mesh sau subdivision trong GLB
    R.add('GEN_3A_subdiv_exactness', 'E', 'Subdiv exactness (tol 1e-5)',
          'INFO', 'không đo được từ GLB',
          'Cần mesh sau Catmull-Clark subdivision mang shape key để so point/linearity (tol 1e-5 × bbox diag) — GLB không có')


# ----------------------------------------------------------------------------
# glTF-Transform inspect (MIT) — 2 luat VRAM, nhom P.
# ID 2 luat nay de dot 2 (BAS-38) biet ma gop chung phan VRAM, KHONG dem 2 lan.
# ----------------------------------------------------------------------------
def check_gltf_transform(glb, sm, rig, R, roles):
    g = glb.g
    total_vram = 0.0
    bas_vram = 0.0  # BAS-38 (EL4CTEO mesh_stats.py) gop chung: w*h*bpp*4/3, bpp=3 (RGB8)
    det_parts = []
    for ti, tex in enumerate(g.get('textures', [])):
        si = tex.get('source')
        if si is None or si >= len(g.get('images', [])):
            continue
        im = g['images'][si]
        buf = None
        mime = im.get('mimeType', '')
        if 'bufferView' in im:
            bv = g['bufferViews'][im['bufferView']]
            buf = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        elif 'uri' in im:
            continue  # anh ngoai: khong co bytes de do kich thuoc
        if buf is None:
            continue
        w, h = rc.image_px_size(buf)
        if w is None:
            continue
        # KTX2: theo format nen that (chua co giai ma KTX2 -> dung file size x mipmaps)
        if mime == 'image/ktx2':
            v = len(buf) * 1.33
            det_parts.append(f'tex{ti} KTX2 {w}x{h} ~{v / 1048576:.1f} MB (file-based)')
        else:
            # RGB8 mo rong thanh RGBA8 tren GPU (glTF-Transform issue #151) + mipmaps x1.33
            v = w * h * 4 * 1.33
            bas_vram += w * h * 3 * 4 / 3  # BAS-38: w*h*bpp*4/3 (bpp=3 RGB8)
            det_parts.append(f'tex{ti} {w}x{h} {v / 1048576:.1f} MB')
        total_vram += v
    # anh khong dung boi texture nao (van len GPU neu export kem? chi tinh texture)
    total_mb = total_vram / 1048576.0
    bas_mb = bas_vram / 1048576.0
    st = 'WARN' if total_mb > 256 else 'PASS'
    R.add('GEN_GT_vram_texture', 'P', 'VRAM texture (mipmaps x1.33, RGB8->RGBA8)',
          st if g.get('textures') else 'INFO',
          f'tong ~{total_mb:.1f} MB' if g.get('textures') else 'không có texture',
          ('; '.join(det_parts[:6]) + f' — ngân sách mobile 256 MB / desktop 512 MB'
           f' — BAS-38 gop chung (mesh_stats.py w*h*bpp*4/3, bpp=3): ~{bas_mb:.1f} MB'
           if g.get('textures') else 'File không có texture nên không ước VRAM được'))
    # keyframe density
    worst_d, worst_clip = 0.0, ''
    for an in g.get('animations', []):
        try:
            dur = rig.duration(an)
        except Exception:
            continue
        if dur <= 0:
            continue
        for smp in an.get('samplers', []):
            try:
                n = glb.acc(smp['input']).shape[0]
            except Exception:
                continue
            d = n / dur
            if d > worst_d:
                worst_d, worst_clip = d, an.get('name') or 'anim'
    R.add('GEN_GT_keyframe_density', 'P', 'Keyframe density (>60/s)',
          'WARN' if worst_d > 60 else 'PASS',
          f'max {worst_d:.0f} keys/s ({worst_clip})',
          (f'{worst_clip} dày {worst_d:.0f} keyframe/giây — clip 30 fps mà key dày gấp đôi'
           if worst_d > 60 else f'keyframe dày nhất {worst_d:.0f}/s ở {worst_clip} (ngưỡng WARN 60/s)'))


# ----------------------------------------------------------------------------
# meshoptimizer / gltfpack (MIT) — 1 luat, nhom U
# ----------------------------------------------------------------------------
def check_meshopt(glb, sm, rig, R, roles):
    g = glb.g
    seen = {}
    coll = []
    for i, im in enumerate(g.get('images', [])):
        uri = im.get('uri')
        if not uri:
            continue
        base = uri.split('/')[-1].split('?')[0]
        if base in seen and seen[base] != uri:
            coll.append(f'{uri} vs {seen[base]} (basename {base})')
        seen.setdefault(base, uri)
    R.add('GEN_MO_image_name_collision', 'U', 'Image name collision (basename trung)',
          'WARN' if coll else 'PASS',
          f'{len(coll)} cap trung' if coll else 'không trùng basename',
          ('; '.join(coll[:3]) if coll else
           'Mọi image URI đều khác basename (ảnh nhúng bufferView không có URI thì không đo được)'))


# ----------------------------------------------------------------------------
# VRM humanoid + UniVRM — nhom VH moi (+ R/C generic)
# ----------------------------------------------------------------------------
def check_vrm_humanoid(glb, sm, rig, R, roles, seg, dom):
    g = glb.g
    nodes = g.get('nodes', [])
    is_vrm = _is_vrm(glb)
    slot_k, slot_node = _slot_map(glb, rig)
    Wm = _rest_world(rig)
    joints_set = set(rig.joints)

    def _slot_pos(slot):
        if slot in slot_k and Wm is not None:
            return Wm[slot_k[slot]][:3, 3]
        return None

    def _expected_parent(slot):
        """Cha ky vong theo parent map: di len parent map toi slot co mat dau tien."""
        p = VRM_PARENT.get(slot)
        while p is not None:
            if p in slot_k:
                return p
            p = VRM_PARENT.get(p)
        return None

    def _actual_parent(slot):
        """Xuong humanoid to tien gan nhat trong cay node that (bo qua node khong slot)."""
        ni = slot_node.get(slot)
        if ni is None:
            return None
        parent = rig.parent.get(ni)
        node_slot = {v: k for k, v in slot_node.items()}
        while parent is not None:
            if parent in node_slot:
                return node_slot[parent]
            parent = rig.parent.get(parent)
        return None

    # H-01 hierarchy
    wrong = []
    for slot in sorted(slot_k):
        if slot == 'hips':
            continue
        exp, act = _expected_parent(slot), _actual_parent(slot)
        if exp is not None and act != exp:
            wrong.append(f'{slot}: cha that {act} != {exp}')
    R.add('GEN_VH_h01_hierarchy', 'VH', 'VRM-H-01 hierarchy cha-con VRM 1.0',
          'FAIL' if wrong else 'PASS',
          f'{len(wrong)} slot sai' if wrong else f'{len(slot_k)} slot dung parent map',
          ('; '.join(wrong[:5]) if wrong else
           'Mọi slot humanoid đều có tổ tiên humanoid gần nhất đúng parent map (bỏ qua node không phải humanoid ở giữa)'))
    # H-02 scale > 0
    bad02 = []
    for slot, ni in slot_node.items():
        sc = nodes[ni].get('scale', [1, 1, 1])
        if any(float(c) <= 0 for c in sc):
            bad02.append(f'{slot} scale {sc}')
    R.add('GEN_VH_h02_scale_pos', 'VH', 'VRM-H-02 scale xuong humanoid > 0',
          'FAIL' if bad02 else 'PASS',
          f'{len(bad02)} xuong scale <= 0' if bad02 else f'{len(slot_node)} slot scale > 0',
          '; '.join(bad02[:5]) if bad02 else 'Mọi xương humanoid đều có scale 3 thành phần > 0')
    # H-03 scale dong nhat duong (tat ca node; xuong humanoid scale <=0 da bao o H-02 -> bo qua)
    bad03 = []
    for ni, nd in enumerate(nodes):
        sc = nd.get('scale')
        if sc is None:
            continue
        sc = [float(c) for c in sc]
        if any(c <= 0 for c in sc):
            if ni in slot_node.values():
                continue  # H-02 da bao
            bad03.append(f'node {ni} ({nd.get("name")}) scale {sc} <= 0')
            continue
        mean = sum(sc) / 3.0
        if mean > 0 and (max(sc) - min(sc)) / mean > H03_UNIFORM_TOL_PROPOSAL:
            bad03.append(f'node {ni} ({nd.get("name")}) scale {sc} khong dong nhat')
    R.add('GEN_VH_h03_scale_uniform', 'VH', 'VRM-H-03 scale dong nhat duong (moi node)',
          'FAIL' if bad03 else 'PASS',
          f'{len(bad03)} node lech' if bad03 else f'{len(nodes)} node scale dong nhat',
          ('; '.join(bad03[:5]) if bad03 else
           f'dung sai tương đối {H03_UNIFORM_TOL_PROPOSAL} (ĐỀ XUẤT; file mẫu lệch tối đa ~4e-6 do float32)'))
    # H-04 trong skin.joints
    all_joints = set()
    for sk in g.get('skins', []):
        all_joints.update(sk.get('joints', []))
    bad04 = [s for s, ni in slot_node.items() if ni not in all_joints]
    R.add('GEN_VH_h04_in_skin', 'VH', 'VRM-H-04 xuong humanoid trong skin.joints',
          'FAIL' if bad04 else 'PASS',
          f'{len(bad04)} slot ngoai joints' if bad04 else f'{len(slot_node)} slot deu trong joints',
          ('thiếu trong joints: ' + ', '.join(bad04[:8]) if bad04 else
           'Mọi slot humanoid đều thuộc skin.joints'))
    # H-05 do dai xuong > 1e-4 m (toi con humanoid gan nhat theo parent map)
    children = {}
    for s, p in VRM_PARENT.items():
        if p is not None:
            children.setdefault(p, []).append(s)
    bad05, n05 = [], 0
    for slot in sorted(slot_k):
        # con humanoid gan nhat: con truc tiep co mat, neu khong thi chau...
        def _nearest_child(s, depth=0):
            for c in children.get(s, []):
                if c in slot_k:
                    return c
            for c in children.get(s, []):
                r = _nearest_child(c, depth + 1)
                if r:
                    return r
            return None
        ch = _nearest_child(slot)
        if ch is None:
            continue
        pa, pb = _slot_pos(slot), _slot_pos(ch)
        if pa is None or pb is None:
            continue
        n05 += 1
        L = float(np.linalg.norm(pb - pa))
        if L <= H05_MIN_BONE_PROPOSAL:
            bad05.append(f'{slot}->{ch} {L * 1000:.3f} mm')
    R.add('GEN_VH_h05_bone_len', 'R', 'VRM-H-05 do dai xuong humanoid > 0',
          'FAIL' if bad05 else 'PASS',
          f'{len(bad05)} xuong suy bien / {n05} do duoc' if bad05 else f'{n05} xuong deu > 0.1 mm',
          ('; '.join(bad05[:5]) if bad05 else
           f'ngưỡng suy biến {H05_MIN_BONE_PROPOSAL} m (ĐỀ XUẤT); xương lá không có con thì không đo'))
    # H-06 doi xung L/R
    worst06, det06 = 0.0, ''
    for a, b, label in (('leftUpperArm', 'rightUpperArm', 'upperArm'),
                        ('leftLowerArm', 'rightLowerArm', 'lowerArm'),
                        ('leftUpperLeg', 'rightUpperLeg', 'upperLeg'),
                        ('leftLowerLeg', 'rightLowerLeg', 'lowerLeg'),
                        ('leftFoot', 'rightFoot', 'foot')):
        def _blen(slot):
            ch = None
            for c in children.get(slot, []):
                if c in slot_k:
                    ch = c
                    break
            if ch is None:
                return None
            pa, pb = _slot_pos(slot), _slot_pos(ch)
            if pa is None or pb is None:
                return None
            return float(np.linalg.norm(pb - pa))
        la, lb = _blen(a), _blen(b)
        if la is None or lb is None or (la + lb) / 2 < 1e-6:
            continue
        d = abs(la - lb) / ((la + lb) / 2)
        if d > worst06:
            worst06, det06 = d, f'{label}: L {la * 1000:.1f} mm vs R {lb * 1000:.1f} mm'
    R.add('GEN_VH_h06_symmetry', 'R', 'VRM-H-06 doi xung do dai xuong L/R',
          'FAIL' if worst06 > H06_WARN_PROPOSAL else 'WARN' if worst06 > H06_PASS_PROPOSAL else 'PASS',
          f'lech max {worst06 * 100:.1f}%',
          det06 + f' (ngưỡng ĐỀ XUẤT: PASS ≤ {H06_PASS_PROPOSAL * 100:.0f}%, WARN ≤ {H06_WARN_PROPOSAL * 100:.0f}%)')
    # H-07 chuoi day du
    bad07 = []
    for slot in sorted(slot_k):
        for req in VRM_CHAIN_REQ.get(slot, []):
            if req not in slot_k:
                bad07.append(f'{slot} thieu {req}')
    R.add('GEN_VH_h07_chain_complete', 'VH', 'VRM-H-07 chuoi chi day du',
          'FAIL' if bad07 else 'PASS',
          f'{len(bad07)} mat xich thieu' if bad07 else 'mọi chuỗi chi đều đủ mắt xích',
          '; '.join(bad07[:6]) if bad07 else 'Không có slot xa nào thiếu tổ tiên trong chuỗi của nó')
    # H-08 upperChest can chest
    bad08 = 'upperChest' in slot_k and 'chest' not in slot_k
    R.add('GEN_VH_h08_upperchest', 'VH', 'VRM-H-08 upperChest chi khi co chest',
          'FAIL' if bad08 else 'PASS',
          'upperChest khong co chest' if bad08 else 'upperChest hop le',
          'upperChest tồn tại mà chest vắng (spec Torso)' if bad08 else
          ('có upperChest + chest' if 'upperChest' in slot_k else 'không có upperChest'))
    # H-09 ngon tay
    bad09 = []
    for s in ('left', 'right'):
        if f'{s}ThumbProximal' in slot_k and f'{s}ThumbMetacarpal' not in slot_k:
            bad09.append(f'{s}ThumbProximal thieu Metacarpal')
        if f'{s}ThumbDistal' in slot_k and f'{s}ThumbProximal' not in slot_k:
            bad09.append(f'{s}ThumbDistal thieu Proximal')
        for f in ('Index', 'Middle', 'Ring', 'Little'):
            if f'{s}{f}Intermediate' in slot_k and f'{s}{f}Proximal' not in slot_k:
                bad09.append(f'{s}{f}Intermediate thieu Proximal')
            if f'{s}{f}Distal' in slot_k and f'{s}{f}Intermediate' not in slot_k:
                bad09.append(f'{s}{f}Distal thieu Intermediate')
    R.add('GEN_VH_h09_finger_chain', 'VH', 'VRM-H-09 ngon tay du mat xich',
          'FAIL' if bad09 else 'PASS',
          f'{len(bad09)} loi' if bad09 else 'chuỗi ngón tay đủ',
          '; '.join(bad09[:6]) if bad09 else 'Intermediate/Distal chỉ tồn tại khi có Proximal (spec Finger)')
    # H-10 hips cao nhat
    bad10 = _actual_parent('hips') is not None if 'hips' in slot_k else False
    R.add('GEN_VH_h10_hips_top', 'VH', 'VRM-H-10 hips la xuong humanoid cao nhat',
          'FAIL' if bad10 else 'PASS',
          f'to tien humanoid cua hips: {_actual_parent("hips")}' if bad10 else 'hips la goc humanoid',
          ('Có xương humanoid khác làm tổ tiên của hips' if bad10 else
           'Không có xương humanoid nào làm tổ tiên của hips (node thường ở trên hips được phép)'))
    # H-11 Godot 17 (nhom C)
    miss11 = [s for s in VRM_REQUIRED_GODOT_17 if s not in slot_k]
    R.add('GEN_VH_h11_godot_17', 'C', 'VRM-H-11 du 17 xuong bat buoc Godot',
          'FAIL' if miss11 else 'PASS',
          f'{17 - len(miss11)}/17' if not miss11 else f'thieu: {", ".join(miss11)}',
          ('thiếu xương bắt buộc Godot (15 VRM 1.0 + 2 vai)' if miss11 else
           'Đủ 17 xương bắt buộc Godot (skeleton_profile.cpp)'))
    # H-12 VRM 0.x 17 (chi file 0.x)
    if not _is_vrm0x(glb):
        R.add('GEN_VH_h12_vrm0x_17', 'VH', 'VRM-H-12 du 17 xuong bat buoc VRM 0.x',
              'INFO', 'không phải file VRM 0.x',
              'Chỉ chạy cho file có extension VRM (0.x); file 1.0/thường không áp dụng')
    else:
        miss12 = [s for s in VRM_REQUIRED_0X_17 if s not in slot_k]
        R.add('GEN_VH_h12_vrm0x_17', 'VH', 'VRM-H-12 du 17 xuong bat buoc VRM 0.x',
              'FAIL' if miss12 else 'PASS',
              f'{17 - len(miss12)}/17' if not miss12 else f'thieu: {", ".join(miss12)}',
              'thiếu xương bắt buộc VRM 0.x (15 + chest + neck)' if miss12 else 'Đủ 17 xương VRM 0.x')
    # H-14..H-19 + UVRM-01/02/03/04: chi chay khi profile VRM (file co extension VRM)
    if not is_vrm:
        for cid, nm in [('GEN_VH_h14_tpose_arms', 'VRM-H-14 T-pose tay ngang'),
                        ('GEN_VH_h15_tpose_feet', 'VRM-H-15 T-pose ban chan +Z'),
                        ('GEN_VH_h16_tpose_upright', 'VRM-H-16 T-pose dung thang doi xung'),
                        ('GEN_VH_h17_tpose_hands', 'VRM-H-17 T-pose ban tay doc X'),
                        ('GEN_VH_h18_tpose_fingers', 'VRM-H-18 T-pose ngon tay doc X'),
                        ('GEN_VH_h19_feet_ground', 'VRM-H-19 ban chan cham dat Y=0'),
                        ('GEN_VH_uvrm01_facing', 'UVRM-01 quay mat +Z (dot>=0.8)'),
                        ('GEN_VH_uvrm02_tpose_dot', 'UVRM-02 T-pose tay ngang (dot>=0.8)'),
                        ('GEN_VH_uvrm03_posefreeze', 'UVRM-03 rotation/scale la (PoseFreeze)'),
                        ('GEN_VH_uvrm04_jaw', 'UVRM-04 co xuong ham Jaw')]:
            R.add(cid, 'VH', nm, 'INFO', 'không phải file VRM',
                  'Chỉ chạy khi bật profile VRM (file có extension VRM); file thường không chạy để khỏi FAIL oan (tay buông Mixamo)')
    else:
        _check_vrm_tpose(glb, sm, rig, R, roles, slot_k, Wm)
    # UVRM-10 ten > 64 ky tu (dem ky tu, khac ext3 dem byte)
    bad10n = []
    for m in g.get('materials', []):
        if m.get('name') and len(m['name']) > UVRM_NAME_CHARS:
            bad10n.append(f'material "{m["name"][:40]}..." {len(m["name"])} ky tu')
    for t in g.get('textures', []):
        if t.get('name') and len(t['name']) > UVRM_NAME_CHARS:
            bad10n.append(f'texture "{t["name"][:40]}..." {len(t["name"])} ky tu')
    for mi, m in enumerate(g.get('meshes', [])):
        if m.get('name') and len(m['name']) > UVRM_NAME_CHARS:
            bad10n.append(f'mesh "{m["name"][:40]}..." {len(m["name"])} ky tu')
    for ni, nd in enumerate(nodes):
        if nd.get('skin') is not None and nd.get('name') and len(nd['name']) > UVRM_NAME_CHARS:
            bad10n.append(f'skinnedmesh node "{nd["name"][:40]}..." {len(nd["name"])} ky tu')
    R.add('GEN_VH_uvrm10_name_chars', 'VH', 'UVRM-10 ten > 64 ky tu (dem ky tu)',
          'FAIL' if bad10n else 'PASS',
          f'{len(bad10n)} ten qua dai' if bad10n else 'mọi tên ≤ 64 ký tự',
          ('; '.join(bad10n[:4]) if bad10n else
           'Đếm KÝ TỰ theo UniVRM (khác ext3 C.name_len đếm BYTE > 63 — không đổi ngưỡng ext3)'))
    # H-20/H-21/H-22 (generic, nhom R)
    unmapped = []
    for k, j in enumerate(rig.joints):
        nm = nodes[j].get('name', '')
        if _NAME_TO_SLOT.get(_norm_name(nm)) is None:
            unmapped.append(nm)
    R.add('GEN_VH_h20_name_map', 'R', 'VRM-H-20 map ten xuong -> slot VRM',
          'INFO', f'{len(rig.joints) - len(unmapped)}/{len(rig.joints)} map duoc',
          ('không map được: ' + ', '.join(unmapped[:8]) + ' — xương phụ là hợp lệ, không FAIL'
           if unmapped else 'Mọi xương đều map được slot VRM'))
    try:
        D = sm.dense(len(rig.joints))
        has_w = (D > 0).any(axis=0)
    except Exception:
        has_w = [True] * len(rig.joints)
    bad21 = [s for s in VRM_REQUIRED_15
             if s in slot_k and not bool(has_w[slot_k[s]])]
    R.add('GEN_VH_h21_required_weight', 'R', 'VRM-H-21 xuong bat buoc co weight',
          'FAIL' if bad21 else 'PASS',
          f'{len(bad21)} xuong 0 dinh weight' if bad21 else '15 xuong bat buoc deu co weight',
          ('không có đỉnh weight > 0: ' + ', '.join(bad21) if bad21 else
           'Mỗi xương bắt buộc có ≥ 1 đỉnh weight > 0'))
    seen_slot = {}
    dup22 = []
    for k, j in enumerate(rig.joints):
        nm = nodes[j].get('name', '')
        slot = _NAME_TO_SLOT.get(_norm_name(nm))
        if slot is None:
            continue
        if slot in seen_slot:
            dup22.append(f'{slot}: {seen_slot[slot]} vs {nm}')
        else:
            seen_slot[slot] = nm
    R.add('GEN_VH_h22_slot_unique', 'R', 'VRM-H-22 khong trung slot sau chuan hoa',
          'FAIL' if dup22 else 'PASS',
          f'{len(dup22)} cap trung' if dup22 else 'không trùng slot',
          '; '.join(dup22[:5]) if dup22 else 'Mỗi slot VRM chỉ có 1 node sau chuẩn hoá tên')


def _check_vrm_tpose(glb, sm, rig, R, roles, slot_k, Wm):
    """H-14..H-19 + UVRM-01/02/03/04 — chi chay tren file VRM that."""
    H = sm.height

    def _pos(slot):
        if slot in slot_k and Wm is not None:
            return Wm[slot_k[slot]][:3, 3]
        return None

    # UVRM-01 facing +Z: forward = up x (R.UpperLeg - L.UpperLeg)
    lu, ru = _pos('leftUpperLeg'), _pos('rightUpperLeg')
    if lu is None or ru is None:
        R.add('GEN_VH_uvrm01_facing', 'VH', 'UVRM-01 quay mat +Z (dot>=0.8)', 'INFO',
              'không đo được', 'thiếu xương đùi để tính forward')
    else:
        fwd = np.cross(np.array([0.0, 1.0, 0.0]), ru - lu)
        n = np.linalg.norm(fwd)
        dot = float(fwd[2] / n) if n > 1e-9 else 0.0
        R.add('GEN_VH_uvrm01_facing', 'VH', 'UVRM-01 quay mat +Z (dot>=0.8)',
              'FAIL' if dot < UVRM_FACING_DOT else 'PASS', f'dot {dot:.2f}',
              (f'forward lệch +Z (dot {dot:.2f} < 0.8) — model cần quay mặt về +Z'
               if dot < UVRM_FACING_DOT else f'model quay mặt +Z (dot {dot:.2f} ≥ 0.8)'))
    # H-14 + UVRM-02: tay ngang
    worst14, det14 = 0.0, ''
    dot_min, dot_side = 1.0, ''
    for side, slot_u, slot_l, want in (('L', 'leftUpperArm', 'leftLowerArm', np.array([-1.0, 0.0, 0.0])) ,
                                       ('R', 'rightUpperArm', 'rightLowerArm', np.array([1.0, 0.0, 0.0]))):
        pu, pl = _pos(slot_u), _pos(slot_l)
        if pu is None or pl is None:
            continue
        # huong canh tay: tu vai toi ban tay (qua khuyu) — dung upperArm->hand neu co
        ph = _pos(f'{"left" if side == "L" else "right"}Hand')
        v = (ph - pu) if ph is not None else (pl - pu)
        if np.linalg.norm(v) < 1e-9:
            continue
        v = v / np.linalg.norm(v)
        horiz = math.degrees(math.asin(float(np.clip(abs(v[1]), 0, 1))))
        if horiz > worst14:
            worst14, det14 = horiz, f'tay {side} lech ngang {horiz:.0f}°'
        d = float(np.dot(v, want))
        if d < dot_min:
            dot_min, dot_side = d, side
    R.add('GEN_VH_h14_tpose_arms', 'VH', 'VRM-H-14 T-pose tay ngang',
          'FAIL' if worst14 > H14_WARN_PROPOSAL else 'WARN' if worst14 > H14_PASS_PROPOSAL else 'PASS',
          f'lech max {worst14:.0f}°',
          (det14 + f' (ngưỡng ĐỀ XUẤT: PASS ≤ {H14_PASS_PROPOSAL:.0f}°, WARN ≤ {H14_WARN_PROPOSAL:.0f}°)'
           if det14 else 'không đủ xương tay để đo'))
    R.add('GEN_VH_uvrm02_tpose_dot', 'VH', 'UVRM-02 T-pose tay ngang (dot>=0.8)',
          'FAIL' if dot_min < UVRM_TPOSE_DOT else 'PASS',
          f'dot min {dot_min:.2f} (tay {dot_side})',
          (f'tay {dot_side} dot {dot_min:.2f} < 0.8 — lệch khỏi ngang quá ~37° (NGƯỠNG THẬT UniVRM, thay góc đề xuất H-14)'
           if dot_min < UVRM_TPOSE_DOT else f'2 tay dot ≥ 0.8 (min {dot_min:.2f})'))
    # H-15: ban chan +Z
    worst15, det15 = 0.0, ''
    for side, fs, ts in (('L', 'leftFoot', 'leftToes'), ('R', 'rightFoot', 'rightToes')):
        pf, pt = _pos(fs), _pos(ts)
        if pf is None or pt is None:
            continue
        v = pt - pf
        if np.linalg.norm(v) < 1e-9:
            continue
        ang = _ang_deg(v, np.array([0.0, 0.0, 1.0]))
        if ang > worst15:
            worst15, det15 = ang, f'chan {side} lech +Z {ang:.0f}°'
    R.add('GEN_VH_h15_tpose_feet', 'VH', 'VRM-H-15 T-pose ban chan +Z',
          'WARN' if worst15 > H15_PASS_PROPOSAL else 'PASS',
          f'lech max {worst15:.0f}°',
          (det15 + f' (ngưỡng ĐỀ XUẤT: PASS ≤ {H15_PASS_PROPOSAL:.0f}°)' if det15
           else 'không có xương toes để đo hướng bàn chân'))
    # H-16: dung thang doi xung
    try:
        lat, sym = 0.0, 0.0
        hips = _pos('hips')
        for s in ('spine', 'head', 'neck'):
            p = _pos(s)
            if p is not None and hips is not None:
                lat = max(lat, abs(float(p[0] - hips[0])) / H)
        for a, b in (('leftShoulder', 'rightShoulder'), ('leftUpperLeg', 'rightUpperLeg')):
            pa, pb = _pos(a), _pos(b)
            if pa is not None and pb is not None:
                mid = (pa + pb) / 2
                sym = max(sym, abs(float(pa[0] - mid[0]) - abs(float(pb[0] - mid[0]))) / H)
        st = 'WARN' if (lat > H16_LATERAL_PROPOSAL or sym > H16_SYM_PROPOSAL) else 'PASS'
        R.add('GEN_VH_h16_tpose_upright', 'VH', 'VRM-H-16 T-pose dung thang doi xung', st,
              f'lech truc {lat * 100:.1f}%, doi xung {sym * 100:.1f}%',
              f'lech khỏi mặt phẳng giữa {lat * 100:.1f}%H (ngưỡng ĐỀ XUẤT {H16_LATERAL_PROPOSAL * 100:.0f}%), '
              f'đối xứng L/R {sym * 100:.1f}%H (ngưỡng ĐỀ XUẤT {H16_SYM_PROPOSAL * 100:.0f}%)')
    except Exception as e:
        R.add('GEN_VH_h16_tpose_upright', 'VH', 'VRM-H-16 T-pose dung thang doi xung',
              'INFO', 'không đo được', str(e)[:120])
    # H-17: ban tay doc X, long ban tay -Y
    worst17, det17 = 0.0, ''
    for side, hs, ms_ in (('L', 'leftHand', 'leftMiddleProximal'),
                          ('R', 'rightHand', 'rightMiddleProximal')):
        ph, pm = _pos(hs), _pos(ms_)
        if ph is None or pm is None:
            continue
        v = pm - ph
        if np.linalg.norm(v) < 1e-9:
            continue
        want = np.array([-1.0, 0.0, 0.0]) if side == 'L' else np.array([1.0, 0.0, 0.0])
        ang = _ang_deg(v, want)
        if ang > worst17:
            worst17, det17 = ang, f'tay {side} lech X {ang:.0f}°'
    R.add('GEN_VH_h17_tpose_hands', 'VH', 'VRM-H-17 T-pose ban tay doc X',
          'WARN' if worst17 > H17_PASS_PROPOSAL else 'PASS',
          f'lech max {worst17:.0f}°',
          (det17 + f' (ngưỡng ĐỀ XUẤT: PASS ≤ {H17_PASS_PROPOSAL:.0f}°)' if det17
           else 'không có xương ngón giữa để đo hướng bàn tay'))
    # H-18: ngon tay doc X, ngon cai 45° X/+Z
    worst18, det18 = 0.0, ''
    for side in ('L', 'R'):
        pre = 'left' if side == 'L' else 'right'
        want = np.array([-1.0, 0.0, 0.0]) if side == 'L' else np.array([1.0, 0.0, 0.0])
        for f in ('Index', 'Middle', 'Ring', 'Little'):
            pp, pi = _pos(f'{pre}{f}Proximal'), _pos(f'{pre}{f}Intermediate')
            if pp is None or pi is None:
                continue
            v = pi - pp
            if np.linalg.norm(v) < 1e-9:
                continue
            ang = _ang_deg(v, want)
            if ang > worst18:
                worst18, det18 = ang, f'{pre}{f} lech X {ang:.0f}°'
        # ngon cai: huong 45° giua X va +Z
        pm, pp = _pos(f'{pre}ThumbMetacarpal'), _pos(f'{pre}ThumbProximal')
        if pm is not None and pp is not None:
            v = pp - pm
            if np.linalg.norm(v) > 1e-9:
                diag = (want + np.array([0.0, 0.0, 1.0])) / math.sqrt(2)
                ang = _ang_deg(v, diag)
                if ang > worst18:
                    worst18, det18 = ang, f'{pre}Thumb lech 45° {ang:.0f}°'
    R.add('GEN_VH_h18_tpose_fingers', 'VH', 'VRM-H-18 T-pose ngon tay doc X',
          'WARN' if worst18 > H18_PASS_PROPOSAL else 'PASS',
          f'lech max {worst18:.0f}°',
          (det18 + f' (ngưỡng ĐỀ XUẤT: PASS ≤ {H18_PASS_PROPOSAL:.0f}°)' if det18
           else 'không có xương ngón để đo'))
    # H-19: ban chan cham dat Y=0
    min_y = float(sm.P[:, 1].min())
    R.add('GEN_VH_h19_feet_ground', 'VH', 'VRM-H-19 ban chan cham dat Y=0',
          'WARN' if abs(min_y) > H19_GROUND_MM else 'PASS',
          f'minY {min_y * 1000:.1f} mm',
          (f'mặt đế giày lệch Y=0 {min_y * 1000:.1f} mm (ngưỡng 5 mm theo luật chạm đất hiện có)'
           if abs(min_y) > H19_GROUND_MM else 'bàn chân chạm đất Y = 0 lúc nghỉ'))
    # UVRM-03: rotation/scale la (PoseFreeze) — moi node con
    bad03n = []
    for ni, nd in enumerate(glb.g.get('nodes', [])):
        rot = nd.get('rotation', [0, 0, 0, 1])
        try:
            ang = 2 * math.degrees(math.acos(min(1.0, abs(float(rot[3])))))
        except Exception:
            ang = 0.0
        sc = nd.get('scale', [1, 1, 1])
        sc_bad = any(abs(float(c) - 1.0) > 1e-3 for c in sc)
        if ang > 0.5 or sc_bad:
            bad03n.append(f'node {ni} ({nd.get("name")}) rot {ang:.1f}° scale {sc}')
    # blendshape ma mesh khong co skinning
    for ni, nd in enumerate(glb.g.get('nodes', [])):
        if 'mesh' in nd and 'skin' not in nd:
            mi = nd['mesh']
            if mi < len(glb.g.get('meshes', [])):
                if any(pr.get('targets') for pr in glb.g['meshes'][mi].get('primitives', [])):
                    bad03n.append(f'node {ni} ({nd.get("name")}) blendshape khong skinning')
    R.add('GEN_VH_uvrm03_posefreeze', 'VH', 'UVRM-03 rotation/scale la (PoseFreeze)',
          'WARN' if bad03n else 'PASS',
          f'{len(bad03n)} node la' if bad03n else 'không có node rotation/scale lạ',
          ('; '.join(bad03n[:4]) + ' — cần PoseFreeze khi export VRM' if bad03n
           else 'Mọi node con đều rotation identity, scale (1,1,1)'))
    # UVRM-04: co xuong ham
    has_jaw = 'jaw' in slot_k
    R.add('GEN_VH_uvrm04_jaw', 'VH', 'UVRM-04 co xuong ham Jaw',
          'WARN' if has_jaw else 'PASS',
          'có slot jaw' if has_jaw else 'không có xương hàm',
          ('Jaw bone is included — có thể không phải ý đồ (UniVRM Warning)' if has_jaw
           else 'Không có xương hàm'))


# ----------------------------------------------------------------------------
# Entry point — chay toan bo nhom ext5 (dot 1b)
# ----------------------------------------------------------------------------
def check_ext5(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chay toan bo nhom ext5 (dot 1b: cgltf + 3d-animator +
    glTF-Transform + meshoptimizer + VRM humanoid/UniVRM)."""
    for fn, args in (
            (check_cgltf, (glb, sm, rig, R, roles)),
            (check_face, (glb, sm, rig, R, roles)),
            (check_3a_mesh, (glb, sm, rig, R, roles, seg, dom)),
            (check_3a_anim, (glb, sm, rig, R, roles)),
            (check_gltf_transform, (glb, sm, rig, R, roles)),
            (check_meshopt, (glb, sm, rig, R, roles)),
            (check_vrm_humanoid, (glb, sm, rig, R, roles, seg, dom))):
        try:
            fn(*args)
        except Exception as e:
            R.add('X.ext5', 'X', f'Bo test mo rong ext5 ({fn.__name__})', 'INFO',
                  'lỗi khi chạy', str(e)[:200])
