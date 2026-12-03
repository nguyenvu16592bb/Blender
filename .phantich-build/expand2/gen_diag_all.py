#!/usr/bin/env python3
"""Tái sinh bảng luật chẩn đoán từ cả 9 danh sách luật (AST — không chạy code):
  - scripts/diagnosis_rules.json (DIAG_RULES + BOSS_RULES + EXT + EXT2 + EXT3 + EXT4 + EXT5 + EXT6 + EXT7)
  - RigPython.html: const DIAG_RULES_ALL = [...] (giữ nguyên 299 entry cũ + thêm mới)

Quy ước id luật (khớp hàm diagnose() trong rigclaude_test.py):
  rule = r.get('rule') hoặc 'GEN_' + prefix.rstrip('.').replace('.', '_')
  — vd prefix 'S.' -> 'GEN_S' (KHÔNG có gạch dưới cuối), prefix 'GEN_S1_chunk_json'
  giữ nguyên, rule ext3 'S.name_ascii' giữ nguyên (không thêm GEN_).
Nhóm: GEN_<G>_... -> <G> (GEN_PT_* -> PT, GEN_S1_* -> S1); 'S.name_ascii' -> 'S';
BOSS -> cid.split('.')[0].

Threshold cho luật mới: lấy đúng ngưỡng trong code đo (xem dict THRESHOLDS).
Chạy: python3 .phantich-build/expand2/gen_diag_all.py
"""
import ast
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
TEST = os.path.join(ROOT, 'scripts', 'rigclaude_test.py')
EXT = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext.py')
EXT2 = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext2.py')
EXT4 = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext4.py')
EXT5 = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext5.py')
EXT6 = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext6.py')
EXT7 = os.path.join(ROOT, 'scripts', 'rigclaude_test_ext7.py')
JSON_OUT = os.path.join(ROOT, 'scripts', 'diagnosis_rules.json')
HTML = os.path.join(ROOT, 'RigPython.html')

THRESHOLDS = {
    'GEN_PT_ACMR': 'ACMR > 1,0 là WARN',
    'GEN_PT_TEXEL_DENSITY': 'mật độ texel < 8 texel/cm là WARN',
    'GEN_PT_UV_MIRROR': 'đảo UV bị lật (diện tích UV âm) là WARN',
    'GEN_PT_PROP_CLEAR': 'prop cắm đất/xuyên thân trong clip là FAIL',
    'GEN_PT_FOOT_TILT': 'bàn chân nghiêng > 25° khi chạm đất là WARN',
    'GEN_PT_BALANCE': 'trọng tâm lệch khỏi giữa 2 bàn chân > 25%H là WARN',
    'GEN_PT_IDLE_STILL': 'clip Idle đứng im (Hips bob < 5 mm) là WARN',
    'GEN_PT_CLIP_DUP': '2 clip trùng nhau (đầu–cuối lệch < 5 mm) là WARN',
    'GEN_PT_GPU_MEM': 'bộ nhớ GPU > 256 MB là WARN',
    'GEN_PT_GZIP': 'gzip > 1 MB là WARN',
    'GEN_PT_KEY_REDUNDANT': 'key thừa > 30% là WARN',
    'GEN_PT_STEP_KEY': 'có key STEP là WARN',
    'GEN_G_texel_density': 'mật độ texel < 128 px/m FAIL, 128–256 WARN, ≥ 256 PASS (ext2)',
    'GEN_W_float_run': 'cả 2 chân cùng bay lúc Run > 70% FAIL, > 50% WARN (đã trừ pha bay 45%)',
    'GEN_S1_chunk_json': 'chunk JSON > 256 KB WARN, > 1 MB FAIL',
    'GEN_S1_chunk_bin': 'chunk BIN > 2 MB WARN, > 8 MB FAIL',
    'GEN_S1_node_empty': 'có node rỗng là WARN',
    'GEN_S1_step_interp': 'kênh STEP > 10% WARN, > 30% FAIL',
    'GEN_S1_anim_count': '0 clip hoặc > 100 clip là WARN',
    'GEN_G1_tri_tiny': 'tam giác tí hon (< 1 mm²) > 5% WARN, > 20% FAIL',
    'GEN_G1_tri_huge': 'tam giác lớn nhất > 10% diện tích WARN, > 25% FAIL',
    'GEN_G1_edge_long': 'cạnh dài nhất > 0,30×H WARN, > 0,60×H FAIL',
    'GEN_G1_mesh_count': 'primitive > 20 WARN, > 50 FAIL',
    'GEN_U1_uv_coverage': 'phủ UV < 30% WARN, < 10% FAIL',
    'GEN_U1_uv_mirror': 'INFO — UV lật là bình thường với bộ phận đối xứng',
    'GEN_U1_uv_seams': 'cạnh seam > 40% WARN',
    'GEN_U1_tex_missing': 'material không có base color texture là INFO',
    'GEN_R1_weight_cross': 'đỉnh weight chéo > 1% WARN, > 5% FAIL',
    'GEN_R1_bind_vs_rest': 'lệch bind vs rest > 5 mm WARN, > 20 mm FAIL',
    'GEN_R1_influence_avg': 'trung bình xương/đỉnh > 3,0 WARN, > 4,0 FAIL',
    'GEN_R1_bone_len_zero': 'có xương độ dài ≈ 0 là FAIL',
    'GEN_A1_key_density': 'key/sampler < 5 hoặc > 60 WARN; < 2 hoặc > 120 FAIL',
    'GEN_A1_track_coverage': 'xương có kênh < 50% WARN, < 20% FAIL',
    'GEN_A1_interp_mix': 'trộn nhiều kiểu nội suy là INFO',
    'GEN_A1_dup_keys': 'có key trùng thời gian là WARN',
    'GEN_C1_gltf_version': 'glTF không phải 2.0 là FAIL',
    'GEN_C1_extensions': 'extension lạ là INFO',
    'GEN_C1_morph': 'có morph target là INFO',
    'GEN_C1_skin_joints': 'xương/skin > 128 WARN, > 256 FAIL',
    'GEN_C1_material_count': 'material > 8 là INFO',
    'GEN_P1_draw_calls': 'primitive > 20 WARN, > 50 FAIL',
    'GEN_P1_anim_bytes': 'animation > 30% file WARN, > 60% FAIL',
    'GEN_P1_image_bytes': 'texture > 50% file WARN, > 80% FAIL',
    'GEN_P1_verts_per_draw': 'đỉnh/draw call < 500 là INFO',
    'GEN_S2_chunk_glb': 'header/chunk không nhất quán là FAIL',
    'GEN_S2_external': 'có URI ngoài là WARN',
    'GEN_S2_unused': 'có object không dùng là INFO',
    'GEN_S2_index32': 'có primitive dùng index 32-bit thừa là WARN',
    'GEN_S2_node_count': 'node > 200 là INFO',
    'GEN_G2_debris': 'đỉnh mảnh rác > 0,5% WARN, > 5% FAIL',
    'GEN_G2_zfight': 'có cặp tam giác z-fighting là WARN',
    'GEN_G2_spike': 'có đỉnh gai nhọn là WARN',
    'GEN_U2_uv_border': 'tam giác chạm viền UV > 10% WARN, > 30% FAIL',
    'GEN_U2_normal_map': 'normal map thiếu TANGENT là WARN',
    'GEN_U2_bg_brightness': 'độ sáng texture < 0,15 hoặc > 0,9 FAIL; < 0,25 hoặc > 0,8 WARN',
    'GEN_U2_tex_size': 'texture > 2048 px WARN, > 4096 FAIL',
    'GEN_R2_knee_rest': 'gối gập ngược < −5° hoặc gập sẵn > 25° FAIL; < −0,5° hoặc > 15° WARN',
    'GEN_R2_elbow_rest': 'khuỷu gập ngược < −5° hoặc gập sẵn > 45° FAIL; < −0,5° hoặc > 30° WARN',
    'GEN_R2_weight_sym': 'tương đồng weight L/R < 0,90 WARN, < 0,70 FAIL',
    'GEN_R2_weight_sum': 'đỉnh tổng weight ≠ 1 > 1% WARN, > 5% FAIL',
    'GEN_R2_twist_bones': 'số xương twist là INFO',
    'GEN_A2_collapse': 'xương co < 0,90 WARN, < 0,70 FAIL',
    'GEN_A2_pose_extreme': 'vượt ROM > 1,0× WARN, > 1,3× FAIL',
    'GEN_A2_idle_drift': 'Hips trôi Idle > 5%H WARN, > 15%H FAIL',
    'GEN_P2_gzip_size': 'gzip > 2 MB WARN, > 5 MB FAIL',
    'GEN_P2_gpu_mem': 'bộ nhớ GPU > 50 MB WARN, > 200 MB FAIL',
    'GEN_P2_anim_mem': 'bộ nhớ animation là INFO',
    'GEN_C2_vrchat_tris': 'INFO — giới hạn 20.000 tris CHƯA XÁC MINH',
    'GEN_C2_vrchat_bones': 'INFO — giới hạn 4 xương/đỉnh CHƯA XÁC MINH',
    'GEN_C2_unity_humanoid': 'phủ Humanoid < 90% WARN, < 70% FAIL',
    'GEN_C2_prop_ground': 'prop cắm đất > 0 mm WARN, > 50 mm FAIL',
    'GEN_C2_prop_body': 'prop xuyên thân > 0 mm WARN, > 50 mm FAIL',
    'GEN_C2_platform_bones': 'số xương < tối thiểu nền tảng (Unity/Unreal/Godot 15, Roblox 6) hoặc thiếu xương humanoid bắt buộc là FAIL',
    'GEN_S_rig_structure': 'không đúng 1 root / trùng tên / trùng khớp / vòng lặp parent là FAIL',
    'GEN_G_mesh_quality': 'điểm mesh < 0,60 WARN (grade D), < 0,40 FAIL (grade F)',
    'GEN_R_bone_dominance': '1 xương chiếm > 90% số đỉnh là WARN',
    'GEN_R_bone_coverage': 'xương có ảnh hưởng < 20% là WARN',
    'GEN_R_sym_influence': 'đối xứng số đỉnh L/R > 5:1 là WARN',
    'GEN_R_weight_quality': 'điểm weight < 0,60 WARN (grade D), < 0,40 FAIL (grade F)',
    'GEN_R_humanoid_chain': 'thiếu xương humanoid bắt buộc hoặc sai chuỗi phân cấp là FAIL',
    'GEN_P_vertex_count': '0 đỉnh là FAIL; > 500.000 đỉnh là WARN',
    'S.name_ascii': 'có tên xương non-ASCII là WARN',
    'S.name_chars': 'có tên xương ký tự đặc biệt là INFO',
    'S.anim_nonjoint': 'có kênh trỏ node không phải xương là INFO',
    'S.anim_neg_time': 'có thời gian âm là FAIL',
    'S.anim_span': 'kênh kết thúc sớm hơn clip > 0,1 s là WARN/FAIL',
    'C.name_len': 'có tên node > 63 byte là FAIL',
    'R.ibm_shear': 'shear bind > 0,01 WARN, > 0,05 FAIL',
    'R.weight_tiny8': 'đỉnh weight < 0,002 > 2% WARN, > 10% FAIL',
    'R.roll_chain': 'roll đổi đột ngột ≥ 45° là WARN',
    'A.toe_drag': 'mũi chân quét đất > 25% thời gian vung WARN, > 50% FAIL',
    'A.limp': 'khập khiễng > 25% WARN, > 50% FAIL',
    'A.head_wobble': 'đầu lắc > 25° WARN, > 45° FAIL',
    'A.stiff_spine': 'xoay cột sống < 1,5° là WARN (lưng cứng)',
    'A.loop_acc': 'gia tốc nối vòng > 3× WARN, > 8× FAIL (so với p90 clip)',
    'A.capsule': 'vượt capsule > 1,0× WARN, > 1,3× FAIL',
    'A.prop_spin': 'vật cầm tay quay > 1080°/s WARN, > 2160°/s FAIL',
    'P.joints_per_prim': 'xương/primitive > 64 WARN, > 128 FAIL',
    'C.rest_pose_type': 'góc tay nghỉ ≥ 55° là WARN (không phải T/A-pose)',
    'GEN_S_armature_transform': 'scale |s−1| > 1e-4 hoặc rotation |r| > 1e-4 là FAIL (mặc định; theo profile game/render/print/roblox)',
    'GEN_R_root_origin': 'root bone cách gốc thế giới > 1e-3 m là WARN',
    'GEN_R_deform_constraint': 'xương deform còn constraint đang bật là WARN (GLB không lưu constraint — chỉ đo gián tiếp qua tên control/IK còn sót)',
    'GEN_R_weight_root': 'weight trên xương root là WARN (ERROR với profile roblox)',
    'GEN_R_weight_nondeform': 'weight trên xương không deform (root + *_End) là WARN',
    'GEN_R_orphan_groups': 'vertex group không có xương tương ứng là WARN',
    'GEN_R_roll_mirror': 'roll mirror cặp L/R lệch > 0.05 là WARN',
    'GEN_R_mirror_mate': 'xương L/R không có bạn mirror là WARN',
    'GEN_R_mirror_weight': 'chênh weight mirror > 0.1 trên mẫu 1/2000 đỉnh là WARN',
    'GEN_R_deform_count': '> 300 xương deform là WARN',
    'GEN_A_loop_pop': 'pose frame đầu vs cuối lệch xoay > 0.5° hoặc vị trí > 0.001 m là FAIL',
    'GEN_A_loop_kink': 'jerk tại điểm nối > 0.5° VÀ lớn hơn gia tốc 2 bên là WARN',
    'GEN_A_loop_dip': 'tốc độ tụt > 0.5° mà không đổi hướng, lo < 0.5×hi là WARN',
    'GEN_S_accessor_min_mismatch': 'min khai báo lệch min tính thật vượt dung sai làm tròn float32 1e-6 tương đối là FAIL',
    'GEN_S_accessor_max_mismatch': 'max khai báo lệch max tính thật vượt dung sai làm tròn float32 1e-6 tương đối là FAIL',
    'GEN_S_accessor_vec3_non_unit': 'NORMAL/TANGENT |độ dài−1| > 0.00674 là FAIL',
    'GEN_S_accessor_invalid_sign': 'TANGENT w ≠ ±1 là FAIL',
    'GEN_S_accessor_quat_non_unit': 'quaternion animation |độ dài−1| > 0.00769 là FAIL',
    'GEN_S_node_rotation_non_unit': 'node rotation |độ dài−1| > 0.00769 là FAIL',
    'GEN_S_accessor_non_clamped': 'COLOR_0 float ngoài [0,1] là FAIL',
    'GEN_S_accessor_invalid_float': 'NaN/Inf trong accessor float là FAIL',
    'GEN_S_accessor_index_oob': 'index vượt số đỉnh là FAIL',
    'GEN_S_accessor_index_triangle_degenerate': 'tam giác suy biến là INFO (mức validator là Information)',
    'GEN_S_accessor_index_primitive_restart': 'giá trị primitive restart trong index là FAIL',
    'GEN_S_anim_input_non_increasing': 'thời gian key không tăng dần là FAIL',
    'GEN_S_accessor_invalid_ibm': 'ma trận IBM hàng cuối ≠ (0,0,0,1) là FAIL',
    'GEN_S_skin_ibm_format': 'IBM không phải FLOAT MAT4 là FAIL',
    'GEN_S_skin_ibm_count': 'IBM count < số joints là FAIL',
    'GEN_S_mesh_position_without_bounds': 'POSITION thiếu min/max là FAIL',
    'GEN_S_anim_input_invalid_format': 'sampler input không phải SCALAR FLOAT là FAIL',
    'GEN_S_anim_input_without_bounds': 'sampler input thiếu min/max là FAIL',
    'GEN_S_anim_output_invalid_format': 'sampler output sai format theo path là FAIL',
    'GEN_S_anim_output_invalid_count': 'sampler output count ≠ input count là FAIL',
    'GEN_S_schema_type_mismatch': 'kiểu dữ liệu sai trong JSON là FAIL',
    'GEN_S_schema_unexpected_property': 'property ngoài spec là WARN',
    'GEN_S_schema_invalid_index': 'chỉ số tham chiếu ngoài giới hạn là FAIL',
    'GEN_S_schema_duplicate_elements': 'phần tử trùng trong danh sách phải duy nhất là FAIL',
    'GEN_S_schema_undefined_property': 'thiếu trường bắt buộc là FAIL',
    'GEN_S_node_loop': 'node trong vòng lặp parent là FAIL',
    'GEN_G_mesh_no_position': 'primitive không có POSITION là WARN',
    'GEN_G_mesh_tangent_without_normal': 'TANGENT mà không có NORMAL là WARN',
    'GEN_G_mesh_invalid_weights_count': 'mesh.weights ≠ số morph target là FAIL',
    'GEN_R_joints_index_oob': 'chỉ số khớp vượt số khớp của skin là FAIL',
    'GEN_R_joints_index_duplicate': 'trùng chỉ số khớp trong 1 đỉnh là FAIL',
    'GEN_R_weights_negative': 'weight âm là FAIL',
    'GEN_R_weights_non_normalized': 'tổng weight/đỉnh ≠ 1 (ngưỡng float32 2e-7/xương) là FAIL',
    'GEN_R_joints_used_zero_weight': 'joint ≠ 0 mà weight = 0 là WARN',
    'GEN_R_mesh_joints_weights_mismatch': 'số set JOINTS ≠ WEIGHTS là FAIL',
    'GEN_R_skinned_mesh_local_transforms': 'node skinned mesh có transform cục bộ là WARN',
    'GEN_R_skinned_mesh_parent_transforms': 'cha của node skinned mesh có transform là WARN',
    'GEN_R_skinned_mesh_non_root': 'node skinned mesh không phải root là INFO',
    'GEN_R_skin_no_common_root': 'khớp của skin không có tổ tiên chung là FAIL',
    'GEN_R_skin_skeleton_invalid': 'skeleton không phải tổ tiên chung là FAIL',
    'GEN_U1_image_npot': 'texture không phải lũy thừa của 2 là WARN',
    'GEN_S2_glb_invalid_magic': 'magic GLB ≠ "glTF" là FAIL',
    'GEN_S2_glb_invalid_version': 'version GLB ≠ 2 là FAIL',
    'GEN_S2_glb_length_too_small': 'độ dài GLB khai báo ≤ 12 là FAIL',
    'GEN_S2_glb_unexpected_end_of_header': 'file < 12 byte là FAIL',
    'GEN_S2_glb_unexpected_end_of_chunk_header': 'hết file giữa header chunk là FAIL',
    'GEN_S2_glb_unexpected_end_of_chunk_data': 'hết file giữa dữ liệu chunk là FAIL',
    'GEN_S2_glb_chunk_length_unaligned': 'chunk dài không chia hết cho 4 là FAIL',
    'GEN_S2_glb_chunk_too_big': 'chunk vượt độ dài khai báo là FAIL',
    'GEN_S2_glb_unexpected_first_chunk': 'chunk đầu tiên không phải JSON là FAIL',
    'GEN_S2_glb_unexpected_bin_chunk': 'chunk BIN không phải chunk thứ 2 là FAIL',
    'GEN_S2_glb_duplicate_chunk': 'chunk JSON/BIN trùng là FAIL',
    'GEN_S2_glb_empty_chunk': 'chunk JSON dài 0 là FAIL',
    'GEN_S2_glb_empty_bin_chunk': 'chunk BIN dài 0 là INFO',
    'GEN_S2_glb_unknown_chunk_type': 'kiểu chunk lạ là WARN',
    'GEN_S2_glb_extra_data': 'dữ liệu thừa sau độ dài khai báo là WARN',
    'GEN_S2_glb_length_mismatch': 'đã đọc ≠ độ dài khai báo là FAIL',
    # --- ext7 (đợt 3, nhóm PH — ngưỡng CUỐI CÙNG sau hiệu chỉnh 2026-12-03, xem H.14) ---
    'GEN_PH_zmp_in_polygon': 'ZMP ngoài polygon lúc double-support > 5% WARN, > 15% FAIL (chỉ chấm DS, clip Walk/Idle)',
    'GEN_PH_zmp_margin': 'biên ZMP min < 20 mm WARN, < 0 mm FAIL (lúc DS)',
    'GEN_PH_capture_point': 'Capture Point ngoài polygon lúc DS > 10% WARN, > 25% FAIL',
    'GEN_PH_capture_next_step': 'khoảng cách CP tới chân tiếp > 100 mm WARN, > 200 mm FAIL (chỉ clip di chuyển thật)',
    'GEN_PH_com_sway_idle': 'COM dao động lúc đứng yên > 30 mm WARN, > 60 mm FAIL',
    'GEN_PH_com_height_bob': 'COM bob Walk 20–80 mm WARN / 10–120 mm FAIL; Run 40–140 / 20–200 mm (range theo chu kỳ)',
    'GEN_PH_step_width': 'rộng bước ngoài 20–200 mm WARN, < 0 hoặc > 250 mm FAIL (hướng mặt = hướng mũi chân lúc DS)',
    'GEN_PH_com_projection_idle': 'COM ngoài polygon lúc đứng yên > 0% WARN, > 5% FAIL (đoạn đứng ≥ 15 frame)',
    'GEN_PH_zmp_jump': 'ZMP nhảy > 300 mm/frame WARN, > 600 mm/frame FAIL',
    'GEN_PH_cmp_zmp': 'CMP–ZMP > 50 mm WARN, > 100 mm FAIL',
    'GEN_PH_stance_swing_ratio': 'stance ngoài 50–70% WARN, 40–80% FAIL',
    'GEN_PH_double_support_ratio': 'double-support ngoài 10–30% WARN, 5–40% FAIL (đo bằng onground)',
    'GEN_PH_float_consistency': 'CV thời gian bay > 15% WARN, > 30% FAIL',
    'GEN_PH_foot_strike_angle': 'góc strike (trừ góc nghỉ) ngoài 0–30° WARN, mean < −10° FAIL',
    'GEN_PH_cop_progression': 'COP đi < 50% chiều dài bàn chân WARN, < 20% FAIL',
    'GEN_PH_step_symmetry': 'lệch bước L/R > 10% WARN, > 20% FAIL',
    'GEN_PH_cadence_step_velocity': 'lệch step × cadence vs tốc độ COM > 15% WARN, > 30% FAIL (clip tại chỗ lệch ~95% là đúng — root motion do game cộng thêm)',
    'GEN_PH_grf_m_shape': 'dạng M của GRF yếu (tỉ lệ đỉnh/hõm < 1,1) WARN; GRF lúc stance < 0,5 BW FAIL',
    'GEN_PH_swing_foot_clearance': 'chân vung thấp < 5 mm WARN; cao độ vung Walk < 250 mm WARN',
    'GEN_PH_contact_rhythm': 'CV nhịp tiếp xúc > 15% WARN, > 30% FAIL',
    'GEN_PH_wbam': 'WBAM > 0,05 WARN, > 0,10 FAIL (INFO khi chibi — COM tham khảo)',
    'GEN_PH_momentum_cancel': 'triệt tiêu động lượng < 0,6 WARN, < 0,4 FAIL (INFO khi chibi)',
    'GEN_PH_flight_horiz_momentum': 'đổi vận tốc ngang lúc bay > 0,10 m/s WARN, > 0,25 m/s FAIL (span bay nội, INFO khi chibi)',
    'GEN_PH_flight_apex_sym': 'lệch đối xứng bay > 25% WARN, > 40% FAIL (span bay nội, INFO khi chibi)',
    'GEN_PH_takeoff_vs_apex': 'lệch takeoff vs apex > 25% WARN, > 45% FAIL (span bay nội, INFO khi chibi)',
    'GEN_PH_landing_impact_bw': 'GRF lúc đáp Walk > 2 BW WARN / > 3 BW FAIL; Run 3,5/5 BW; Jump 5/8 BW',
    'GEN_PH_landing_knee_absorb': 'gối gập lúc đáp < 15° WARN, < 5° FAIL (khi GRF > 3 BW)',
    'GEN_PH_energy_flight': 'mất năng lượng lúc bay > 10% WARN, > 20% FAIL (span bay nội, INFO khi chibi)',
    'GEN_PH_energy_recovery': 'hồi phục năng lượng < 30% WARN, < 15% FAIL (người ~60–70%; INFO khi chibi)',
    'GEN_PH_dl_dt_residual': 'dư mô-men góc > 50% là WARN (kiểm nhất quán nội bộ, không phải lỗi animation trực tiếp)',
    'GEN_PH_joint_moment_peak': 'moment khớp Walk hip/knee/ankle WARN 2,0/2,0/2,5 — FAIL 3,5/3,5/4,0 Nm/kg; Run WARN 2,5/2,0/3,0 — FAIL 4,0/3,5/5,0 (CHỈ WARN TỐI ĐA)',
    'GEN_PH_joint_power_peak': 'công suất khớp Walk WARN 5 / FAIL 8 W/kg; Run/Other WARN 10 / FAIL 15 W/kg (CHỈ WARN TỐI ĐA; τ_world · Δω_world)',
    'GEN_PH_joint_angvel_peak': 'vận tốc góc (SG5) Walk upperleg 300/500, lowerleg 500/800, foot 500/800, upperarm 500/800, lowerarm 600/900, hand 600/900 deg/s; Run/Jump và Other cao hơn (xem H.14)',
    'GEN_PH_joint_angacc_peak': 'gia tốc góc > 15000 deg/s² WARN, > 30000 FAIL',
    'GEN_PH_torque_spike': 'spike moment ≥ 5 WARN, ≥ 20 FAIL (CHỈ WARN TỐI ĐA)',
    'GEN_PH_ankle_pushoff_timing': 'đỉnh power cổ chân ngoài 55–100% stance WARN, < 35% FAIL (CHỈ WARN TỐI ĐA; đo theo stance)',
    'GEN_PH_knee_loading_flex': 'gối gập lúc chịu tải < 5° WARN, < 0° FAIL',
    'GEN_PH_hip_extension_stance': 'hông duỗi cuối stance < 0° WARN, < −10° FAIL',
    'GEN_PH_ankle_rocker': 'cổ chân ngoài 0–20° lúc giữa stance WARN, < −5° FAIL',
    'GEN_PH_torque_asym_lr': 'lệch moment L/R > 20% WARN, > 35% FAIL (CHỈ WARN TỐI ĐA)',
    'GEN_PH_secondary_lag': 'lag chuỗi phụ > 6 frame WARN, > 12 frame FAIL (chỉ chấm khi có xương phụ; lag ở biên ±15 frame hoặc corr < 0,4 → INFO)',
    'GEN_PH_secondary_overshoot': 'overshoot > 3 WARN (chỉ chấm khi có xương phụ)',
    'GEN_PH_secondary_freq': 'lệch tần số tự do > 50% WARN, > 100% FAIL (chỉ chấm khi có xương phụ; H ngoài [0,5; 3,0] m → INFO)',
    'GEN_PH_springbone_params': 'thông số springBone ngoài khoảng VRM (stiffness 0–4, drag 0–1, gravity 0–2) là WARN',
    'GEN_PH_springbone_resim': 'lệch re-sim springBone mean > 10 mm WARN, > 25 mm FAIL (INFO — chưa có file VRM thật để đối chiếu)',
    'GEN_PH_garment_pen_time': 'mép vải xuyên capsule thân/chân > 3% WARN, > 10% FAIL (capsule 3 đoạn)',
    'GEN_PH_secondary_amplitude': 'biên độ phụ < 5% L lúc thân gia tốc mạnh WARN, < 1% FAIL; > 20% L lúc thân đứng yên WARN (chỉ chấm khi có xương phụ; H ngoài [0,5; 3,0] m → INFO)',
    'GEN_PH_secondary_phase': 'lệch pha chuỗi phụ > 30° WARN, < 5° FAIL (chỉ chấm khi có xương phụ)',
    'GEN_PH_com_jerk': 'COM jerk > 60 m/s³ WARN, > 120 m/s³ FAIL (đi bộ êm ~24–50 m/s³)',
    'GEN_PH_root_vs_com_travel': 'lệch root vs COM > 10% WARN, > 25% FAIL (INFO khi clip tại chỗ)',
    'GEN_PH_froude_number': 'Fr Walk > 0,5 WARN, > 0,8 FAIL; Run Fr < 0,25 WARN (clip tại chỗ Fr ~ 0 — root motion do game cộng thêm)',
    'GEN_PH_step_freq_pendulum': 'lệch tần số bước vs con lắc > 40% WARN, > 70% FAIL (chỉ clip Walk)',
    'GEN_PH_com_vz_landing': 'vận tốc đứng lúc đáp Walk/Run > 0,5 m/s WARN, > 1,0 FAIL; Jump > 3,0/6,0 m/s',
    'GEN_PH_physics_composite': 'điểm trung bình 60 luật PH < 60 WARN, < 40 FAIL',
    'GEN_PH_zmp_path_double_support': 'đường ZMP lúc DS < 50% khoảng cách 2 chân WARN; nhảy > 1 bàn chân FAIL',
    'GEN_PH_foot_progression_angle': 'toe-out ngoài 0–15° WARN, < −10° hoặc > 30° FAIL (chỉ chấm clip có tốc độ COM TB > 0,2 m/s)',
    'GEN_PH_arm_leg_phase': 'pha tay–chân cùng bên ngoài 150–210° WARN, 120–240° FAIL (ngược pha 180°; cặp cùng bên, unwrap góc)',
    'GEN_PH_head_stabilization': 'tỉ số dao động đầu/ngực > 1,1 WARN, > 1,6 FAIL',
    'GEN_PH_trunk_lean': 'nghiêng thân Walk ngoài −5..10° WARN, −15..20° FAIL; Run ngoài 0..20° WARN, −10..30° FAIL',
    'GEN_PH_knee_valgus': 'gối lệch vào trong > 20 mm WARN, > 40 mm FAIL',
}


def _eval(node, env=None):
    env = env or {}
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise ValueError(f'tên chưa biết: {node.id}')
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.Tuple):
        return tuple(_eval(e, env) for e in node.elts)
    if isinstance(node, ast.List):
        return [_eval(e, env) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {_eval(k, env): _eval(v, env) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'dict':
        return {kw.arg: _eval(kw.value, env) for kw in node.keywords}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _eval(node.left, env), _eval(node.right, env)
        if isinstance(a, list) and isinstance(b, list):
            return a + b
        if isinstance(a, str) and isinstance(b, str):
            return a + b
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return a + b
    raise ValueError(f'node không hỗ trợ: {ast.dump(node)[:120]}')


def _lists(path, names):
    tree = ast.parse(open(path, encoding='utf8').read())
    # pass 1: gom hằng module-level theo thứ tự nguồn (vd PHC_D_WARN) để _eval
    # tra cứu được tên trong các dict (vd cause='...' + PHC_D_WARN)
    env = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tg in node.targets:
                if isinstance(tg, ast.Name):
                    try:
                        env[tg.id] = _eval(node.value, env)
                    except ValueError:
                        pass
    out = {}
    for name in names:
        if name in env:
            out[name] = env[name]
    return out


def rule_id(r):
    if r.get('rule'):
        return r['rule']
    p = r['prefix']
    # luật PT đã mang tiền tố GEN_ sẵn (vd GEN_PT_ACMR) — không gắn GEN_ lần nữa
    if p.startswith('GEN_'):
        return p
    return 'GEN_' + p.rstrip('.').replace('.', '_')


def group_of(rule, prefix, cid=None):
    if cid:
        return cid.split('.')[0]
    if rule.startswith('GEN_'):
        m = re.match(r'GEN_([A-Z][0-9]?)_', rule)
        if m:
            return m.group(1)
        return rule[4:].split('_')[0]
    return rule.split('.')[0]


def main():
    t = _lists(TEST, ('DIAG_RULES', 'BOSS_RULES', 'DIAG_RULES_EXT3'))
    e1 = _lists(EXT, ('DIAG_RULES_EXT',))
    e2 = _lists(EXT2, ('DIAG_RULES_EXT2',))
    e4 = _lists(EXT4, ('DIAG_RULES_EXT4',))
    e5 = _lists(EXT5, ('DIAG_RULES_EXT5',))
    e6 = _lists(EXT6, ('DIAG_RULES_EXT6',))
    e7 = _lists(EXT7, ('DIAG_RULES_EXT7_AB', 'DIAG_RULES_EXT7_CD', 'DIAG_RULES_EXT7_EF'))
    diag, boss, ext3 = t['DIAG_RULES'], t['BOSS_RULES'], t['DIAG_RULES_EXT3']
    ext, ext2 = e1['DIAG_RULES_EXT'], e2['DIAG_RULES_EXT2']
    ext4, ext5, ext6 = e4['DIAG_RULES_EXT4'], e5['DIAG_RULES_EXT5'], e6['DIAG_RULES_EXT6']
    ext7 = e7['DIAG_RULES_EXT7_AB'] + e7['DIAG_RULES_EXT7_CD'] + e7['DIAG_RULES_EXT7_EF']
    print(f'DIAG_RULES={len(diag)} BOSS={len(boss)} EXT={len(ext)} EXT2={len(ext2)} EXT3={len(ext3)} EXT4={len(ext4)} EXT5={len(ext5)} EXT6={len(ext6)} EXT7={len(ext7)}')

    # --- diagnosis_rules.json (9 danh sách) ---
    rules_json = []
    for r in diag:
        rid = rule_id(r)
        rules_json.append(dict(rule=rid, prefix=r['prefix'], group=group_of(rid, r['prefix']),
                               cause=r['cause'], fix=r['fix'], priority=r['priority']))
    for b in boss:
        rules_json.append(dict(rule=b['rule'], prefix=b['cid'], group=b['cid'].split('.')[0],
                               cause=b['cause'], fix=b['fix'], priority=b['priority'],
                               cond=b.get('cond', ''), cid=b['cid']))
    for r in ext + ext2 + ext3 + ext4 + ext5 + ext6 + ext7:
        rid = rule_id(r)
        rules_json.append(dict(rule=rid, prefix=r.get('prefix', rid), group=group_of(rid, r.get('prefix', rid)),
                               cause=r['cause'], fix=r['fix'], priority=r['priority']))
    out = dict(source='scripts/rigclaude_test.py + rigclaude_test_ext.py + rigclaude_test_ext2.py + rigclaude_test_ext3.py + rigclaude_test_ext4.py + rigclaude_test_ext5.py + rigclaude_test_ext6.py + rigclaude_test_ext7.py (DIAG_RULES + BOSS_RULES + EXT + EXT2 + EXT3 + EXT4 + EXT5 + EXT6 + EXT7)',
               note='Chẩn đoán rule-based theo số đo — KHÔNG gọi API AI. Tái sinh bằng .phantich-build/expand2/gen_diag_all.py.',
               total=len(rules_json), gen=len(diag), boss=len(boss), ext=len(ext), ext2=len(ext2), ext3=len(ext3),
               ext4=len(ext4), ext5=len(ext5), ext6=len(ext6), ext7=len(ext7),
               rules=rules_json)
    json.dump(out, open(JSON_OUT, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(f'{JSON_OUT}: {len(rules_json)} luật ({len(diag)} GEN + {len(boss)} BOSS + {len(ext)} ext + {len(ext2)} ext2 + {len(ext3)} ext3 + {len(ext4)} ext4 + {len(ext5)} ext5 + {len(ext6)} ext6 + {len(ext7)} ext7)')

    # --- RigPython.html DIAG_RULES_ALL (giữ entry cũ, thêm mới) ---
    html = open(HTML, encoding='utf-8').read()
    m = re.search(r'const DIAG_RULES_ALL = \[(.*?)\];', html, re.S)
    old = json.loads('[' + m.group(1) + ']')
    # chịu được file đang bị [[...]] do lần ghi trước (bỏ ngoặc ngoài thừa)
    if len(old) == 1 and isinstance(old[0], list):
        old = old[0]
    # chuẩn hoá id fallback cũ 'GEN_S_' -> 'GEN_S' (khớp diagnose())
    old_by_rule = {}
    for e in old:
        rid = e['rule']
        if re.fullmatch(r'GEN_[A-Z][0-9]?_', rid):
            rid = rid.rstrip('_')
            e = dict(e, rule=rid)
        old_by_rule[rid] = e
    print(f'DIAG_RULES_ALL cũ: {len(old)} entry')

    new_arr = []
    missing_threshold = []
    for r in rules_json:
        rid = r['rule']
        if rid in old_by_rule:
            e = old_by_rule[rid]
            # backfill threshold cho entry cũ đang trống (vd 12 luật GEN_PT_* bị mất ở lần chạy lỗi)
            if not e.get('threshold') and rid in THRESHOLDS:
                e = dict(e, threshold=THRESHOLDS[rid])
            new_arr.append(e)
        else:
            th = THRESHOLDS.get(rid)
            if th is None:
                missing_threshold.append(rid)
                th = ''
            new_arr.append(dict(rule=rid, prefix=r['prefix'], group=r['group'],
                                cause=r['cause'], fix=r['fix'], priority=r['priority'],
                                threshold=th))
    print(f'DIAG_RULES_ALL mới: {len(new_arr)} entry (giữ {len(old_by_rule)} cũ + {len(new_arr) - len(old_by_rule)} mới)')
    if missing_threshold:
        print('THIẾU threshold:', missing_threshold)
    # ghi NỘI DUNG trong ngoặc (json.dumps đã gồm [ ] ngoài — bỏ đi)
    new_body = json.dumps(new_arr, ensure_ascii=False, separators=(', ', ': '))[1:-1]
    html2 = html[:m.start(1)] + new_body + html[m.end(1):]
    open(HTML, 'w', encoding='utf-8').write(html2)
    print(f'{HTML}: DIAG_RULES_ALL {len(old)} -> {len(new_arr)}')


if __name__ == '__main__':
    main()
