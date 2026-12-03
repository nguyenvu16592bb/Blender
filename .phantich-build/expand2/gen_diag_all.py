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
    # --- ext4/5/6 (202 luat; sinh tu dong 2026-12-03 boi
    # ~/workspace/.shot-loader-verify/extract_thr456.py: trich menh de
    # nguong tu cause DIAG + muc do tu R.add/R.grade trong code luat;
    # tai sinh bang script do neu cause/code doi, KHONG sua tay) ---
    'GEN_AS_ground_pen': 'Khớp chìm dưới sàn > 5 mm là FAIL',
    'GEN_AS_foot_slide_abs': 'Chân đang planted (cao < 30 mm, tốc độ < 120 mm/s) mà trôi ngang > 50 mm/s là WARN',
    'GEN_AS_contact_def': 'Định nghĩa contact plant/lift chuẩn (planted: cao < 30 mm và tốc độ < 120 mm/s; on_ground chỉ theo cao độ) (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_AS_motion_pop': 'Spike gia tốc 1 frame giữa clip: robust z > 12 và gia tốc ≥ 4× vùng lân cận; ≥ 4 khớp cùng dính = pose snap, ít hơn = joint pop là WARN',
    'GEN_AS_ballistics': 'Bay sai vật lý: fit parabola cho COM ở đoạn bay ≥ 5 frame, tỉ lệ gia tốc rơi / 9,81 ngoài [0,75; 1,3] là WARN',
    'GEN_AS_root_on_rails': 'Bay mà COM không rơi: đoạn bay ≥ 5 frame mà COM tăng tốc đi lên (r ≤ 0) hoặc gần phẳng (|r| < 0,09 và biên độ dọc < 0,5× độ rơi kỳ vọng) là WARN',
    'GEN_AS_loop_seam_rel': 'Mối nối loop lệch so với chuyển động điển hình của chính clip: gap cuối–đầu lớn hơn 2× bước frame điển hình là WARN',
    'GEN_AS_com_dempster': 'Trọng tâm COM tính bằng khối lượng đoạn Dempster (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_AS_floor_p10': 'Sàn suy luận bằng phân vị 10% của điểm thấp nhất mỗi frame (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_AS_balance_support': 'Khoảng cách COM tới đế đỡ: 1 điểm tiếp xúc = khoảng cách tới điểm; ≥ 2 điểm = khoảng cách tới đoạn thẳng nối 2 điểm cực trị (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_AS_angular_geodesic': 'Tốc độ góc từng khớp bằng góc geodesic R·R(f)ᵀ (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_AS_com_height_guard': 'COM mean ngoài [0,45; 0,65]× chiều cao nhân vật là WARN',
    'GEN_AS_oneshot_flag': 'Cờ intent oneshot: GLB không khai báo ý đồ clip nên kiểm loop chạy ở chế độ auto là INFO',
    'GEN_AS_com_weights_unknown': 'Tên khớp không nhận ra được (match < max(3; tổng khớp/4)) nên COM dùng trọng số đều thay vì khối lượng đoạn là WARN',
    'GEN_VR_vrm01': 'File VRM thiếu extension VRMC_vrm là WARN',
    'GEN_VR_vrm02': 'Primitive có TANGENT trong file VRM là WARN',
    'GEN_VR_vrm03': 'specVersion của VRMC_vrm phải đúng "1.0" là FAIL',
    'GEN_VR_vrm04': 'meta và humanoid là bắt buộc trong VRMC_vrm là FAIL',
    'GEN_VR_vrm05': 'meta.name không được rỗng (regex ".", ≥ 1 ký tự) là FAIL',
    'GEN_VR_vrm06': 'meta.authors phải có ít nhất 1 tác giả là FAIL',
    'GEN_VR_vrm07': 'meta.licenseUrl phải đúng "https://vrm.dev/licenses/1.0/" là FAIL',
    'GEN_VR_vrm08': 'meta.avatarPermission phải thuộc {onlyAuthor, onlySeparatelyLicensedPerson, everyone} là WARN',
    'GEN_VR_vrm09': 'meta.commercialUsage phải thuộc {personalNonProfit, personalProfit, corporation} là WARN',
    'GEN_VR_vrm10': 'meta.creditNotation phải thuộc {required, unnecessary} là WARN',
    'GEN_VR_vrm11': 'meta.modification phải thuộc {prohibited, allowModification, allowModificationRedistribution} là WARN',
    'GEN_VR_vrm12': 'Thumbnail chỉ nhận JPEG/PNG là FAIL',
    'GEN_VR_vrm13': 'Thumbnail nên đúng 1024×1024 là WARN',
    'GEN_VR_vrm14': 'meta.thumbnailImage trỏ tới image không tồn tại (UNRESOLVED_REFERENCE) là FAIL',
    'GEN_VR_vrm15': 'Thiếu xương bắt buộc VRM 1.0 (15 slot: hips, spine, head, left/right UpperLeg/LowerLeg/Foot/UpperArm/LowerArm/Hand) là FAIL',
    'GEN_VR_vrm16': 'Tên slot humanoid lạ là WARN',
    'GEN_VR_vrm17': 'humanBone trỏ tới node không tồn tại là FAIL',
    'GEN_VR_vrm18': 'Hai slot humanoid dùng chung 1 node là FAIL',
    'GEN_VR_vrm19': 'Hierarchy cha-con humanoid sai theo spec VRM 1.0 là FAIL',
    'GEN_VR_vrm20': 'Scale của node xương humanoid ≤ 0 là FAIL',
    'GEN_VR_vrm21': 'Preset expression dùng tên lạ (chỉ 18 tên chuẩn: aa, angry, blink, blinkLeft, blinkRight, ee, happy, ih, lookDown, lookLeft, lookRight, lookUp, neutral, oh, ou, relaxed, sad, surprised; key lạ → WARN)',
    'GEN_VR_vrm22': 'overrideBlink/overrideLookAt/overrideMouth phải thuộc {none, block, blend} là WARN',
    'GEN_VR_vrm23': 'MorphTargetBind trỏ tới node không có mesh hoặc index vượt số morph target của mesh là FAIL',
    'GEN_VR_vrm24': 'MorphTargetBind thiếu weight hoặc weight không phải số là FAIL',
    'GEN_VR_vrm25': 'MaterialColorBind: material không tồn tại hoặc targetValue không đúng 4 số (RGBA) là FAIL',
    'GEN_VR_vrm26': 'TextureTransformBind: material không tồn tại hoặc scale/offset không đúng 2 số là FAIL',
    'GEN_VR_vrm27': 'lookAt.type phải thuộc {bone, expression} là WARN',
    'GEN_VR_vrm28': 'lookAt.offsetFromHeadBone phải đúng 3 số là FAIL',
    'GEN_VR_vrm29': 'rangeMap: inputMaxValue/outputScale phải là số → FAIL',
    'GEN_VR_vrm30': 'MeshAnnotation: node không tồn tại (Error) hoặc type không thuộc {auto, both, thirdPersonOnly, firstPersonOnly} (Warning) là FAIL',
    'GEN_VR_vrm31': 'specVersion của VRMC_springBone phải đúng "1.0" là FAIL',
    'GEN_VR_vrm32': 'Spring có 0 joint là FAIL',
    'GEN_VR_vrm33': 'Spring joint trỏ tới node không tồn tại là FAIL',
    'GEN_VR_vrm34': 'Joint hitRadius/stiffness/gravityPower < 0 là FAIL',
    'GEN_VR_vrm35': 'Joint dragForce ngoài [0, 1] là FAIL',
    'GEN_VR_vrm36': 'Joint gravityDir không đúng 3 số là FAIL',
    'GEN_VR_vrm37': 'Spring center trỏ tới node không tồn tại là FAIL',
    'GEN_VR_vrm38': 'Spring colliderGroups trỏ tới group không tồn tại hoặc trùng index là FAIL',
    'GEN_VR_vrm39': 'Collider shape phải đúng 1 trong {sphere, capsule} là FAIL',
    'GEN_VR_vrm40': 'Collider thiếu node hoặc node không tồn tại là FAIL',
    'GEN_VR_vrm41': 'Sphere/capsule thiếu offset/radius/tail hoặc sai độ dài (offset/tail đúng 3 số, radius kiểu số; code gốc không đặt min nên radius ≤ 0 vẫn pass — không kiểm thêm) là FAIL',
    'GEN_VR_vrm42': 'ColliderGroup colliders thiếu/rỗng, trỏ tới collider không tồn tại, hoặc trùng index là FAIL',
    'GEN_VR_vrm43': 'specVersion của VRMC_materials_mtoon phải đúng "1.0" là FAIL',
    'GEN_VR_vrm44': 'MToon renderQueueOffsetNumber ngoài [-9, 9] là FAIL',
    'GEN_VR_vrm45': 'MToon shadeColorFactor/matcapFactor/parametricRimColorFactor/outlineColorFactor không đúng 3 số là FAIL',
    'GEN_VR_vrm46': 'MToon rimLightingMixFactor ngoài [0, 1] là FAIL',
    'GEN_VR_vrm47': 'MToon parametricRimFresnelPowerFactor < 0 là FAIL',
    'GEN_VR_vrm48': 'MToon outlineWidthMode phải thuộc {none, worldCoordinates, screenCoordinates} là WARN',
    'GEN_VR_vrm49': 'Texture MToon (shadeMultiply/shadingShift/matcap/rimMultiply/outlineWidthMultiply/uvAnimationMask) trỏ tới texture không tồn tại là FAIL',
    'GEN_VR_vrm50': 'specVersion của VRMC_node_constraint phải đúng "1.0" và constraint là bắt buộc là FAIL',
    'GEN_VR_vrm51': 'Constraint phải đúng 1 loại trong {roll, aim, rotation} (0 hoặc ≥ 2 loại → ONE_OF_MISMATCH) là FAIL',
    'GEN_VR_vrm52': 'rollAxis phải thuộc {X, Y, Z} và aimAxis thuộc {PositiveX, NegativeX, PositiveY, NegativeY, PositiveZ, NegativeZ} là FAIL',
    'GEN_VR_vrm53': 'Constraint weight ngoài [0, 1] là FAIL',
    'GEN_VR_vrm54': 'Constraint source thiếu hoặc trỏ tới node không tồn tại là FAIL',
    'GEN_VR_vrm55': 'KHR_texture_transform.rotation ≠ 0 trong file VRM là WARN',
    'GEN_VR_vrm56': 'KHR_texture_transform.texCoord được đặt trong file VRM là WARN',
    'GEN_AI_anim_empty': 'Animation không có channel nào là FAIL',
    'GEN_AI_channel_empty': 'Node animation channel rỗng: sampler có 0 key là FAIL',
    'GEN_AI_key_beyond_duration': 'Keyframe vượt quá duration + 0,001 s (chỉ xét khi duration > 0) là FAIL',
    'GEN_AI_morph_channel_empty': 'Morph animation channel rỗng: 0 key là WARN',
    'GEN_AI_morph_key_beyond_duration': 'Morph keyframe vượt quá duration + 0,001 s là FAIL',
    'GEN_AI_weight_vertex_oob': 'Weight trỏ đỉnh không tồn tại: số phần tử JOINTS_0/WEIGHTS_0 khác số POSITION của primitive là FAIL',
    'GEN_AI_face_empty': 'Face rỗng 0 index: primitive TRIANGLES có 0 tam giác là FAIL',
    'GEN_AI_color_gap': 'Kênh màu đỉnh đứt quãng: có COLOR_n mà thiếu COLOR_{n-1} là WARN',
    'GEN_AI_mesh_point': 'Mesh suy biến toàn bộ: mọi vị trí đỉnh được face tham chiếu đều bằng nhau chính xác là FAIL',
    'GEN_AI_uv_constant': 'Mọi UV trong 1 set đều giống hệt nhau là WARN',
    'GEN_AI_tangent_identical': 'Mọi tangent trong mesh giống hệt nhau là WARN',
    'GEN_AI_static_track': 'Track animation tĩnh hoàn toàn: mọi key giống hệt nhau là WARN',
    'GEN_TM_euler': 'Số Euler χ = V − E + F ≠ 2 ở 1 thành phần liên thông là FAIL',
    'GEN_TM_volume': 'Thể tích có dấu ≤ 0 ở component kín: volume < 0 → normal lật vào trong; |volume| < 1e-13 → mesh phẳng/suy biến là FAIL',
    'GEN_TM_watertight2': 'Mesh không kín nước theo định nghĩa: mọi cạnh phải xuất hiện ĐÚNG 2 lần (cạnh dùng 1 lần = biên/lỗ, ≥ 3 lần = non-manifold) là FAIL',
    'GEN_TM_unref_verts': 'Đỉnh không được face nào tham chiếu: > 0 → WARN; > 1% tổng đỉnh → FAIL',
    'GEN_TM_broken_faces': 'Mặt gãy: mặt của mesh kín phải kề đúng 3 mặt; bậc ≠ 3 → mặt ở biên/lỗ (bậc < 3) hoặc dính non-manifold (bậc > 3) là FAIL',
    'GEN_TM_vertex_degree': 'Đỉnh có degree 1–2 mặt trên mesh kín nước là WARN',
    'GEN_TM_vertex_defect': 'Defect đỉnh 2π − Σ góc mặt chứa đỉnh: |defect| > π → WARN; Σ defect ≠ 2πχ (Gauss–Bonnet, sai > 1e-6, chỉ khi kín nước) → FAIL',
    'GEN_TM_skinny_tri': 'Tam giác suy biến theo chiều cao OBB: chiều cao min = 2·diện tích/|cạnh| < 1e-8 → FAIL (bắt tam giác dài-mảnh mà luật diện tích < 1e-10 của G bỏ sót); góc trong nhỏ nhất < 1° → WARN',
    'GEN_TM_dihedral': 'Góc nhị diện giữa 2 mặt kề > 150° là WARN',
    'GEN_TM_center_mass': 'Tâm khối thể tích: NaN/Inf → FAIL; |volume| < 1e-13 → WARN; tâm khối ngoài AABB → FAIL',
    'GEN_TM_centroid': 'Trọng tâm theo diện tích: ‖centroid − center_mass‖ > 10% đường chéo AABB trên mesh kín nước → WARN',
    'GEN_TM_body_count': 'Số body kề-đỉnh ≠ số body kề-mặt là WARN',
    'GEN_TM_facets': 'Nhóm mặt đồng phẳng (radius/span)² > 5000: chỉ báo số facet + facet lớn nhất là INFO',
    'GEN_TM_mesh_scale': 'Tỉ lệ mesh = đường chéo AABB: ngưỡng tuyệt đối (1e-8, 1e-5…) giả định mét; mesh khác đơn vị thì nhân ngưỡng với scale/1,8 là INFO',
    'GEN_CG_meshopt_buffer': 'BufferView EXT_meshopt_compression trỏ tới buffer không tồn tại hoặc thiếu là FAIL',
    'GEN_CG_meshopt_stride': 'Stride meshopt không khớp stride bufferView, hoặc size != stride × count là FAIL',
    'GEN_CG_meshopt_mode': 'Mode meshopt không hợp lệ; mode attributes: stride phải chia hết cho 4 và ≤ 256; mode triangles: count phải chia hết cho 3 là FAIL',
    'GEN_CG_meshopt_index_stride': 'Mode triangles/indices: stride chỉ được 2 hoặc 4 byte; filter phải là none → FAIL',
    'GEN_CG_meshopt_filter': 'Filter meshopt không khớp stride: octahedral → stride 4/8, quaternion → stride 8 là FAIL',
    'GEN_CG_morph_weights_count': 'mesh.weights_count != số morph target của primitive, hoặc target_names_count != targets_count là FAIL',
    'GEN_CG_node_weights_count': 'Node có mesh: node.weights_count != số morph target của mesh là FAIL',
    'GEN_KF_pp_closure': 'Môi không khép kín ở âm p/b/m: mouthClose không đạt ≥ 0.9 và giữ ≥ 40 ms là FAIL',
    'GEN_KF_jaw_chatter': 'Jaw rung (chatter): 2 đảo chiều liên tiếp, mỗi lần |Δjaw| > 0.12 trong 3 frame là FAIL',
    'GEN_KF_curve_range': 'Shape ARKit ngoài [0, 1], góc đầu ngoài ±4°, hoặc NaN/vô cực là FAIL',
    'GEN_KF_max_jaw': 'jawOpen tối đa > 0.95 là FAIL',
    'GEN_KF_blink_count': '0 blink ở clip dài ≥ 5 s là WARN',
    'GEN_KF_pp_jaw_clamp': 'Lúc môi khép (mouthClose ≥ 0.9, proxy cho âm p/b/m vì GLB không có phoneme) mà jawOpen > 0.02 là FAIL',
    'GEN_KF_ff_jaw_clamp': 'Lúc môi gần khép mà jawOpen > 0.10 là FAIL',
    'GEN_KF_identity_ssim': 'SSIM trong face oval < 0.89 là INFO',
    'GEN_KF_identity_landmark': 'Sai số landmark (mm, theo khoảng cách mắt 63 mm) lệch baseline là INFO',
    'GEN_KF_identity_blink': 'Chênh eyeBlink giữa neutral rig và ảnh gốc > 0.15 là INFO',
    'GEN_KF_dead_channel': 'Kênh blendshape chết: max < 0.05 trong toàn bộ clip là WARN',
    'GEN_KF_auto_gain': 'Kênh cần auto-gain > ×3.0 mới đạt peak 0.95 (peak < 0.32) là WARN',
    'GEN_KF_gaze_probe': 'mắt nhìn xuống quá 15° là WARN',
    'GEN_3A_mesh_fold': 'Morph target gây gập mặt: tam giác có dot < 0, vượt gate max(2×base, 2) là FAIL',
    'GEN_3A_mesh_tilt': 'Morph target gây nghiêng mặt: dot < 0.5 (> 60° lệch), vượt gate max(2×neutral, 2) là FAIL',
    'GEN_3A_mesh_sliver': 'Morph target sinh tam giác dẹt (q = 4√3·A/Σℓ² < 0.1), vượt gate max(2×neutral, 2) là FAIL',
    'GEN_3A_combo_extremes': 'Combo biểu cảm cực đoan (scream/sob/halfblink/wide) gây gập/nghiêng/dẹt vượt gate là FAIL',
    'GEN_3A_self_intersection': 'Tự cắt (self-intersection): capsule forearm/hand chạm capsule chain khác (slack 35%) là FAIL',
    'GEN_3A_foot_contact': 'Trượt chân lúc chạm đất (chuẩn đo: floor = p5 cao độ bàn chân; contact khi cao < floor+0.06×chân và tốc độ < 0.35×chân) là FAIL',
    'GEN_3A_hand_contact': 'Tay tiếp xúc thân sai: trên plateau giữ contact, gap > 2.5 cm hoặc xuyên sâu > 3 cm là FAIL',
    'GEN_3A_footstep_sync': 'Step event không rơi đúng frame contact chân là INFO',
    'GEN_3A_weapon_in_body': 'Lưỡi vũ khí nằm trong capsule thân là INFO',
    'GEN_3A_playback_rate': 'Tốc độ phát lại ngoài [0.85, 1.2] so với tốc độ tự nhiên của clip là INFO',
    'GEN_3A_cadence_autocorr': 'Nhịp bước đo bằng autocorrelation cao độ bàn chân (cửa sổ chu kỳ stride 0.4–2.5 s, peak > 0.3×ac[0]) (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_3A_natural_speed': 'Tốc độ tự nhiên của clip (median các cửa sổ 1 s, chống path cong/loop) (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_3A_bake_check': 'Clip bake sai: ngón chân thấp nhất lệch chuẩn (walk −0.2…+1.5 cm, idle trong ~1 cm, run flight +25–32 cm) là FAIL',
    'GEN_3A_effector_pop': 'Effector pop: 1 frame tay/chân nhanh hơn ~3× các frame kề là FAIL',
    'GEN_3A_angular_pop': 'Angular pop: chest jump > 200°/s trong 1 frame là FAIL',
    'GEN_3A_retarget_check': 'Retarget sai: dot hướng xương nguồn vs đích lệch 1, hoặc hinge khuỷu/gối lệch 0° là INFO',
    'GEN_3A_ik_reach': 'Vượt tầm IK: chi giãn quá 1.02× độ dài tối đa giải phẫu là FAIL',
    'GEN_3A_elbow_hinge': 'Hinge khuỷu lệch: trục swing của rotation tương đối ForeArm vs UpperArm lệch khỏi lúc nghỉ > 15° (mocap giữ trong ~15°), > 70° là FAIL',
    'GEN_3A_forearm_twist': 'Xoắn cẳng tay ngoài vùng tự nhiên −75°…+100° so với mid-prone lúc nghỉ là FAIL',
    'GEN_3A_pose_probe': 'Tư thế nghỉ lạ: hông thấp như nửa ngồi xổm (87–91% so với đứng ~95%) hoặc facing lệch 50–60° khỏi target là WARN',
    'GEN_3A_leg_probe': 'Đo chân (chỉ báo số, không chấm FAIL/WARN)',
    'GEN_3A_subdiv_exactness': 'Subdivision mang shape key sai > 1e-5 × đường chéo bbox là INFO',
    'GEN_GT_vram_texture': 'VRAM texture ước theo glTF-Transform: tổng vượt ngân sách mobile 256 MB / desktop 512 MB là INFO',
    'GEN_GT_keyframe_density': 'Keyframe quá dày: > 60 keyframe/giây là WARN',
    'GEN_MO_image_name_collision': '2 image URI khác nhau nhưng cùng basename là WARN',
    'GEN_VH_h01_hierarchy': 'Hierarchy cha-con VRM 1.0 sai parent map: xương humanoid tổ tiên gần nhất không phải cha kỳ vọng là FAIL',
    'GEN_VH_h02_scale_pos': 'Scale xương humanoid ≤ 0 là FAIL',
    'GEN_VH_h03_scale_uniform': 'Scale node không đồng nhất dương (tpose.md §2.1: positive uniform scale; dung sai tương đối 1e-3 là ĐỀ XUẤT, file mẫu lệch tối đa ~4e-6) là FAIL',
    'GEN_VH_h04_in_skin': 'Xương humanoid khai báo nhưng không nằm trong skin.joints là FAIL',
    'GEN_VH_h05_bone_len': 'Độ dài xương humanoid ≤ 1e-4 m là FAIL',
    'GEN_VH_h06_symmetry': 'Độ dài xương trái/phải lệch nhau (ngưỡng ĐỀ XUẤT: PASS ≤ 5%, WARN 5–15%, FAIL > 15% — hiệu chỉnh bằng file mẫu) là FAIL',
    'GEN_VH_h07_chain_complete': 'Chuỗi chi thiếu mắt xích giữa là FAIL',
    'GEN_VH_h08_upperchest': 'upperChest tồn tại mà không có chest là FAIL',
    'GEN_VH_h09_finger_chain': 'Ngón tay thiếu mắt xích: intermediate/distal có mà proximal vắng là FAIL',
    'GEN_VH_h10_hips_top': 'Có xương humanoid khác làm tổ tiên của hips là FAIL',
    'GEN_VH_h11_godot_17': 'Thiếu xương bắt buộc Godot: 15 xương VRM 1.0 + 2 vai là FAIL',
    'GEN_VH_h12_vrm0x_17': 'File VRM 0.x thiếu xương bắt buộc: 15 xương VRM 1.0 + chest + neck là FAIL',
    'GEN_VH_h14_tpose_arms': 'T-pose: tay lệch khỏi ngang (ngưỡng ĐỀ XUẤT: ≤ 20° PASS, 20–45° WARN, > 45° FAIL; chỉ chạy khi bật profile VRM) là FAIL',
    'GEN_VH_h15_tpose_feet': 'T-pose: bàn chân lệch khỏi trục +Z (ngưỡng ĐỀ XUẤT: ≤ 20° PASS, > 20° WARN; chỉ chạy khi bật profile VRM) là WARN',
    'GEN_VH_h16_tpose_upright': 'T-pose: đứng lệch trục (ngưỡng ĐỀ XUẤT: lệch khỏi mặt phẳng giữa ≤ 2% chiều cao, đối xứng L/R ≤ 3% chiều cao; chỉ chạy khi bật profile VRM) là WARN',
    'GEN_VH_h17_tpose_hands': 'T-pose: bàn tay lệch khỏi trục X / lòng bàn tay lệch khỏi −Y (ngưỡng ĐỀ XUẤT: ≤ 25° PASS; chỉ chạy khi bật profile VRM) là WARN',
    'GEN_VH_h18_tpose_fingers': 'T-pose: ngón tay lệch khỏi trục X, ngón cái lệch khỏi đường chéo 45° X/+Z (ngưỡng ĐỀ XUẤT: ≤ 25° PASS; chỉ chạy khi bật profile VRM) là WARN',
    'GEN_VH_h19_feet_ground': 'T-pose: bàn chân không chạm đất Y = 0 (|minY| > 5 mm; chỉ chạy khi bật profile VRM) là WARN',
    'GEN_VH_uvrm01_facing': 'Model không quay mặt về +Z dot ≥ 0.8, forward = up; dưới 0.8 là Critical → FAIL',
    'GEN_VH_uvrm02_tpose_dot': 'T-pose tay không ngang NGƯỠNG THẬT: dot ≥ 0.8 và dot ≥ 0.8, tức lệch tối đa ~37°; thay cho góc đề xuất H-14 là FAIL',
    'GEN_VH_uvrm03_posefreeze': 'Node có local rotation ≠ identity hoặc scale ≠ (1,1,1), hoặc blendshape mà mesh không có skinning là WARN',
    'GEN_VH_uvrm04_jaw': 'Có xương hàm Jaw là WARN',
    'GEN_VH_uvrm10_name_chars': 'Tên material/texture/mesh/skinnedmesh dài > 64 ký tự (khác ext3 C.name_len đếm BYTE > 63 — không đổi ngưỡng ext3) là FAIL',
    'GEN_VH_h20_name_map': 'Xương không map được slot VRM nào là INFO',
    'GEN_VH_h21_required_weight': 'Xương bắt buộc không có đỉnh nào weight > 0 là FAIL',
    'GEN_VH_h22_slot_unique': '2 node khác nhau chuẩn hoá về cùng 1 slot VRM là FAIL',
    'GEN_BAS_floating_near': 'Mảnh rời gần thân (≤ 2 mm) nhưng không chạm là WARN',
    'GEN_BAS_inside_out': 'Island kín có signed volume âm là FAIL',
    'GEN_BAS_wire_edges': 'Cạnh stray 0 mặt là WARN',
    'GEN_BAS_loose_verts': 'Đỉnh rời không thuộc tam giác/cạnh nào là WARN',
    'GEN_BAS_ground_z': 'Asset tĩnh không chạm đất (|minY| > 2 mm lúc nghỉ, Y-up GLB = Z Blender) là WARN',
    'GEN_BAS_back_to_back': 'Cặp tam giác cùng tâm, pháp tuyến ngược nhau là WARN',
    'GEN_BAS_enclosed_part': 'Mảnh kín nằm hẳn trong mảnh khác là INFO',
    'GEN_BAS_inner_open_verts': 'Lỗ hở nhỏ nằm trong thân (vòng boundary kín, bbox < 5% chiều cao) là FAIL',
    'GEN_BAS_negative_scale': 'Node có scale âm (det < 0) là FAIL',
    'GEN_BAS_uv1_overlap': 'UV1 (lightmap) chồng nhau là WARN',
    'GEN_BAS_texel_spread': 'Chênh mật độ texel giữa các island: 1 vùng mờ hơn vùng khác nhiều lần dù texel trung bình đạt là FAIL',
    'GEN_BAS_texel_consistency': 'Texel density 1 mesh lệch median cả file > 25% là WARN',
    'GEN_BAS_image_colorspace': 'Cùng 1 ảnh vừa làm màu vừa làm data là FAIL',
    'GEN_BAS_image_missing_uri': 'Image có URI trỏ tới file không tồn tại là FAIL',
    'GEN_BAS_material_empty_slot': 'Mặt trỏ slot material rỗng/không tồn tại là FAIL',
    'GEN_BAS_material_unused_slot': 'Material trong materials[] không primitive nào dùng là WARN',
    'GEN_BAS_unused_objects': 'Object thừa là INFO',
    'GEN_BAS_default_name': 'Tên mặc định Blender (Cube/Armature...) là WARN',
    'GEN_BAS_name_dup_suffix': 'Tên dính hậu tố.001 là WARN',
    'GEN_BAS_origin_far': 'Gốc (origin) xa tâm mesh > 2× kích thước mesh là WARN',
    'GEN_BAS_shared_mesh': '2+ node dùng chung 1 mesh là WARN',
    'GEN_BAS_zero_length_bone': 'Xương dài < 1e-5 m là FAIL',
    'GEN_BAS_profile_r15_missing': 'Thiếu xương Roblox R15 là FAIL',
    'GEN_BAS_profile_unreal_missing': 'Thiếu xương UE Mannequin là WARN',
    'GEN_BAS_retarget_map': 'Bộ phận chính không map được sang chuẩn retarget (hips/tay/chân/đầu) là WARN',
    'GEN_KF_morph_zero': 'Morph target không biến dạng (max |delta| < 1e-6) là WARN',
    'GEN_KF_arkit_missing': 'Thiếu shape ARKit-52 là INFO',
    'GEN_KF_viseme_missing': 'Thiếu viseme là INFO',
    'GEN_KF_morph_mirror': 'Morph *Left thiếu *Right tương ứng là WARN',
    'GEN_KF_morph_garment_match': 'Tên morph của áo không khớp tên morph của thân là WARN',
    'GEN_BAS_garment_poke': 'Thân xuyên qua áo ở frame mẫu (poke > 0,5% đỉnh được áo che) là WARN',
    'GEN_BAS_static_clip': 'Clip không có chuyển động mà tên là Walk/Attack → WARN',
    'GEN_BAS_anim_foreign_target': 'Animation channel trỏ node không có trong scene là FAIL',
    'GEN_BAS_lod_chain': 'Chuỗi LOD sai tỉ lệ (không ≈ 0,5/0,25/0,125) hoặc thiếu số là WARN',
    'GEN_BAS_budget_platform': 'Vượt ngân sách nền tảng là WARN',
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

    # --- RigPython.html cu: doc truoc de lay threshold da co ---
    # (chi thay the noi dung DIAG_RULES_ALL o duoi; khong dong GROUP_ORDER /
    # import / jobs cua loader — xem diff sau khi chay de kiem chung)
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
    # threshold dung chung cho ca JSON va HTML: THRESHOLDS (gom ca ext4/5/6
    # moi) uu tien hon threshold cu trong HTML (2 ben da khop nhau o luat cu).
    thr_map = {rid: e.get('threshold', '') for rid, e in old_by_rule.items() if e.get('threshold')}
    thr_map.update(THRESHOLDS)

    # --- diagnosis_rules.json (9 danh sách) ---
    rules_json = []
    for r in diag:
        rid = rule_id(r)
        rules_json.append(dict(rule=rid, prefix=r['prefix'], group=group_of(rid, r['prefix']),
                               cause=r['cause'], fix=r['fix'], priority=r['priority'],
                               threshold=thr_map.get(rid, '')))
    for b in boss:
        rules_json.append(dict(rule=b['rule'], prefix=b['cid'], group=b['cid'].split('.')[0],
                               cause=b['cause'], fix=b['fix'], priority=b['priority'],
                               cond=b.get('cond', ''), cid=b['cid'],
                               threshold=thr_map.get(b['rule'], '')))
    for r in ext + ext2 + ext3 + ext4 + ext5 + ext6 + ext7:
        rid = rule_id(r)
        rules_json.append(dict(rule=rid, prefix=r.get('prefix', rid), group=group_of(rid, r.get('prefix', rid)),
                               cause=r['cause'], fix=r['fix'], priority=r['priority'],
                               threshold=thr_map.get(rid, '')))
    out = dict(source='scripts/rigclaude_test.py + rigclaude_test_ext.py + rigclaude_test_ext2.py + rigclaude_test_ext3.py + rigclaude_test_ext4.py + rigclaude_test_ext5.py + rigclaude_test_ext6.py + rigclaude_test_ext7.py (DIAG_RULES + BOSS_RULES + EXT + EXT2 + EXT3 + EXT4 + EXT5 + EXT6 + EXT7)',
               note='Chẩn đoán rule-based theo số đo — KHÔNG gọi API AI. Tái sinh bằng .phantich-build/expand2/gen_diag_all.py.',
               total=len(rules_json), gen=len(diag), boss=len(boss), ext=len(ext), ext2=len(ext2), ext3=len(ext3),
               ext4=len(ext4), ext5=len(ext5), ext6=len(ext6), ext7=len(ext7),
               rules=rules_json)
    json.dump(out, open(JSON_OUT, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(f'{JSON_OUT}: {len(rules_json)} luật ({len(diag)} GEN + {len(boss)} BOSS + {len(ext)} ext + {len(ext2)} ext2 + {len(ext3)} ext3 + {len(ext4)} ext4 + {len(ext5)} ext5 + {len(ext6)} ext6 + {len(ext7)} ext7)')

    # --- RigPython.html DIAG_RULES_ALL (giữ entry cũ, thêm mới; html/old đã đọc ở trên) ---

    new_arr = []
    missing_threshold = []
    for r in rules_json:
        rid = r['rule']
        if rid in old_by_rule:
            e = old_by_rule[rid]
            # backfill threshold cho entry cũ đang trống (vd 12 luật GEN_PT_* bị mất ở lần chạy lỗi)
            if not e.get('threshold') and rid in thr_map:
                e = dict(e, threshold=thr_map[rid])
            new_arr.append(e)
        else:
            th = thr_map.get(rid)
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
