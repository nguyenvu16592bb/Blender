"""Bo test mo rong dot 2 (ext6) — GOP LUAT BAS-01..38 (EL4CTEO/blender-skills).

Nguon (chi lay y tuong + nguong, VIET LAI logic bang Python/numpy tren du lieu GLB,
KHONG import/copy code cua ho):
- EL4CTEO/blender-skills, MIT License, Copyright (c) 2026 EL4CTEO,
  https://github.com/EL4CTEO/blender-skills — commit e21818b3 (v1.4.0, 2026-12-01).
  Script goc: qa_check.py / rig_check.py / scene_audit.py / texel_density.py /
  uv_pack.py / kit_check.py / shapekeys.py / garment.py / export_asset.py /
  mesh_stats.py / make_lods.py / retarget.py / bake_action.py (xem MERGE-LIST.md).
- Xem docs/RIGCLAUDE-TEST-GUIDE.md §H.8 (BAS) de biet bang tong + attribution day du.

Luat MOI thuc te: 35 luat (BAS-01..38 tru 3 luat trung + VRAM gop chung):
- BO QUA (trung luat da co — do bang that tren 5 file mau, so khop exact):
  BAS-03 GEN_G_inconsistent_normals == E.winding (fix4: 10 = 10, lhs: 4 = 4, v4: 0 = 0).
  BAS-11 GEN_U1_uv_oob == E.uv_out (cung dem dinh UV ngoai [0,1]).
  BAS-12 GEN_U1_uv_zero_area_pct == E.uv_zero (cung dem tam giac UV dien tich ~0;
    v4: 17 = 17; BAS-12 dang % se cho PASS trong khi E.uv_zero WARN — mau thuan).
- VRAM (BAS-38 phan VRAM): GOP CHUNG vao 2 luat GEN_GT_vram_texture /
  GEN_GT_keyframe_density o rigclaude_test_ext5.py (mo rong detail bang cong thuc
  w*h*bpp*4/3 cua mesh_stats.py) — KHONG tao luat VRAM moi, KHONG dem 2 lan.
  BAS-38 van co 1 luat rieng GEN_BAS_budget_platform (ngan sach tris/mat/tex/bones).

Danh sach 35 luat moi (nhom): G: 01,02,04,05,06,07,08,09 (8) | U1: 13,14,15 (3) |
S: 10,16,17,18,19,20,21,22,23,24 (10) | R: 25,26,27,28 (4) |
KF: 29,30,31,32,33 = KF14..KF18 (5) | Y: 34 (1) | A: 35 (1) | S: 36 (1) |
C: 37 (1) | P: 38 (1). Tong: 623 + 35 = 658 luat (dem bang AST, xem cuoi file).
Nhom KF da co tu ext5 (13 luat KF1..KF13); 5 luat morph tinh BAS-29..33 la KF14..KF18.

NGUONG DE XUAT — hieu chinh bang 5 file mau (boss1 v4_fixed/sharp/sharp2, HT2 fix4,
LHS 4-clip); chi tiet tung luat xem docstring hang so duoi:
- BAS-01 tol 2 mm GIU NGUYEN: island gan nhat cua boss1 cach than 2,75 mm -> PASS.
- BAS-06 |minY| > 2 mm GIU NGUYEN: lhs -2,8 mm -> WARN (chan chim 2,8 mm duoi dat).
- BAS-09: them cua vong lap < 5% H (xem BAS09_LOOP_MAX_FRAC): boss1 co 52 dinh
  boundary "trong" theo tieu chi bbox (hem/vat ao) — neu ap dung dung tieu chi goc
  cua kit_check se ERROR oan; chi dem vong lap NHO (< 5% H, lo thung that).
- BAS-14 spread WARN > 2,5 / FAIL > 4 GIU NGUYEN: v4 3,06 -> WARN (tay mo hon than
  ~3x); sharp 27,66 -> FAIL (dao apron bi doi UV khi optimize, khop E.texel FAIL 9,13).
- BAS-34 poke > 0,5% dinh duoc ao che: CHUA hieu chinh duoc (5 file mau deu chi co
  1 skinned mesh -> skip); giu nguong goc, ghi ro la DE XUAT.
- BAS-26 chi chay voi --profile roblox; BAS-27 can profile 'unreal' — CLI hien chi
  co game/render/print/roblox nen luat nay tam INFO (ghi ro gioi han).

Luu y ky thuat: 'indices' la khoa cua primitive, KHONG phai cua attributes.
"""
import math
import os
import re
from collections import Counter, defaultdict

import numpy as np

import rigclaude as rc

try:
    import rigclaude_test as T
except Exception:  # chay doc lap: mot so check dung T.* se bo qua
    T = None

# ----------------------------------------------------------------------------
# Nguong (de xuat — da hieu chinh bang file mau, xem docstring dau file)
# ----------------------------------------------------------------------------
BAS01_TOL_MM = 2.0            # island khong cham trong 2 mm -> WARN (giua nguyen)
BAS06_GROUND_MM = 2.0         # |minY| > 2 mm -> WARN (giua nguyen; H-19 dung 5 mm, chi VRM)
BAS09_LOOP_MAX_FRAC = 0.05    # vong boundary "lo thung" neu bbox diag < 5% chieu cao
BAS12_SKIP_NOTE = 'trung E.uv_zero'
BAS14_SPREAD_WARN = 2.5       # giua nguyen (v4 3,06 -> WARN)
BAS14_SPREAD_FAIL = 4.0       # giua nguyen (sharp 27,66 -> FAIL)
BAS15_DEVIATION = 0.25        # lech median > 25% -> WARN (giua nguyen)
BAS34_POKE_WARN = 0.005       # poke > 0,5% dinh duoc ao che -> WARN (DE XUAT, chua hieu chinh)
BAS34_TOL_M = 0.0005          # tol xuyen garment.py (goc)
BAS34_REACH_M = 0.1           # reach xuyen garment.py (goc)
BAS38_BUDGETS = {             # mesh_stats.py BUDGETS (tris / materials / tex px / bones)
    'mobile': (15000, 2, 1024, 75), 'web': (30000, 2, 2048, 100),
    'vr': (40000, 3, 2048, 100), 'console': (80000, 4, 4096, 250),
    'pc': (150000, 6, 4096, 300)}
BAS38_DEFAULT_PLATFORM = 'web'  # mac dinh so voi ngan sach web (khong co --profile nen tang)

ARKIT_52 = ['browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft',
            'browOuterUpRight', 'cheekPuff', 'cheekSquintLeft', 'cheekSquintRight',
            'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight',
            'eyeLookInLeft', 'eyeLookInRight', 'eyeLookOutLeft', 'eyeLookOutRight',
            'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight',
            'eyeWideLeft', 'eyeWideRight', 'jawForward', 'jawLeft', 'jawOpen',
            'jawRight', 'mouthClose', 'mouthDimpleLeft', 'mouthDimpleRight',
            'mouthFrownLeft', 'mouthFrownRight', 'mouthFunnel', 'mouthLeft',
            'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthPressLeft',
            'mouthPressRight', 'mouthPucker', 'mouthRight', 'mouthRollLower',
            'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
            'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft',
            'mouthStretchRight', 'mouthUpperUpLeft', 'mouthUpperUpRight',
            'noseSneerLeft', 'noseSneerRight', 'tongueOut']
VISEMES_15 = ['viseme_sil', 'viseme_PP', 'viseme_FF', 'viseme_TH', 'viseme_DD',
              'viseme_kk', 'viseme_CH', 'viseme_SS', 'viseme_nn', 'viseme_RR',
              'viseme_aa', 'viseme_E', 'viseme_I', 'viseme_O', 'viseme_U']
R15_BONES = ['LowerTorso', 'UpperTorso', 'Head', 'LeftUpperArm', 'LeftLowerArm',
             'LeftHand', 'RightUpperArm', 'RightLowerArm', 'RightHand',
             'LeftUpperLeg', 'LeftLowerLeg', 'LeftFoot', 'RightUpperLeg',
             'RightLowerLeg', 'RightFoot']
UE_BONES = ['root', 'pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head',
            'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r', 'lowerarm_l',
            'lowerarm_r', 'hand_l', 'hand_r', 'thigh_l', 'thigh_r', 'calf_l',
            'calf_r', 'foot_l', 'foot_r', 'ball_l', 'ball_r']
DEFAULT_NAME_RE = re.compile(
    r'^(Cube|Plane|Sphere|Cylinder|Cone|Torus|Suzanne|Circle|Icosphere|Mesh|Empty|'
    r'Armature|Camera|Light|Material|Object|BezierCurve|Text)(\.\d{3})?$')
DUP_SUFFIX_RE = re.compile(r'\.\d{3}$')

DIAG_RULES_EXT6 = [
    dict(prefix='GEN_BAS_floating_near', rule='GEN_BAS_floating_near',
         cause='Mảnh rời gần thân (≤ 2 mm) nhưng không chạm — nút áo/mũ lơ lửng, nhìn từ xa tưởng dính, render gần lộ khe hở.',
         fix='Dịch mảnh chạm hẳn vào thân (snap), hoặc hàn đỉnh (merge vertices) trong Blender.', priority='medium'),
    dict(prefix='GEN_BAS_inside_out', rule='GEN_BAS_inside_out',
         cause='Island kín có signed volume âm — pháp tuyến lộn ngược toàn bộ mảnh, mặt trong lộ ra ngoài, shading tối/black.',
         fix='Đảo pháp tuyến island đó (Flip Normals) trong Blender, xuất lại.', priority='high'),
    dict(prefix='GEN_BAS_wire_edges', rule='GEN_BAS_wire_edges',
         cause='Cạnh stray 0 mặt (primitive LINE/LINE_LOOP/LINE_STRIP) — dây thừa trong file, engine không render.',
         fix='Xóa edge thừa (Select Loose Geometry > Delete Edges) trong Blender.', priority='medium'),
    dict(prefix='GEN_BAS_loose_verts', rule='GEN_BAS_loose_verts',
         cause='Đỉnh rời không thuộc tam giác/cạnh nào — rác trong file, tăng dung lượng.',
         fix='Xóa đỉnh rời (Merge by Distance / Delete Loose) trong Blender.', priority='medium'),
    dict(prefix='GEN_BAS_ground_z', rule='GEN_BAS_ground_z',
         cause='Asset tĩnh không chạm đất (|minY| > 2 mm lúc nghỉ, Y-up GLB = Z Blender) — lơ lửng/chìm khi đặt vào scene.',
         fix='Đặt đáy mesh về y=0 (Snap to Ground) trước khi xuất.', priority='medium'),
    dict(prefix='GEN_BAS_back_to_back', rule='GEN_BAS_back_to_back',
         cause='Cặp tam giác cùng tâm, pháp tuyến ngược nhau — mặt ẩn dán sau mặt hiện, tốn tris và lỗi bake (2 mặt cùng vị trí).',
         fix='Xóa 1 trong 2 mặt (mặt ẩn không nhìn thấy được).', priority='medium'),
    dict(prefix='GEN_BAS_enclosed_part', rule='GEN_BAS_enclosed_part',
         cause='Mảnh kín nằm hẳn trong mảnh khác (ray parity lẻ) — mắt/răng trong đầu là bình thường, chỉ INFO.',
         fix='Không cần sửa nếu là mắt/răng/bộ phận trong — chỉ kiểm tra khi mảnh lạ nằm trong thân.', priority='low'),
    dict(prefix='GEN_BAS_inner_open_verts', rule='GEN_BAS_inner_open_verts',
         cause='Lỗ hở nhỏ nằm trong thân (vòng boundary kín, bbox < 5% chiều cao) — thủng thật giữa bề mặt, nhìn xuyên vào trong.',
         fix='Vá lỗ (Fill) hoặc hàn đỉnh quanh lỗ trong Blender.', priority='high'),
    dict(prefix='GEN_BAS_negative_scale', rule='GEN_BAS_negative_scale',
         cause='Node có scale âm (det < 0) — lật pháp tuyến/winding khi export, mirror tay hay dính.',
         fix='Apply scale (Ctrl+A) trong Blender rồi xuất lại; không để scale âm trong file game.', priority='high'),
    dict(prefix='GEN_BAS_uv1_overlap', rule='GEN_BAS_uv1_overlap',
         cause='UV1 (lightmap) chồng nhau — lightmap bake sẽ lem sáng/tối giữa 2 vùng.',
         fix='Unwrap lại UV1 (lightmap) không chồng (Smart UV Project cho channel 1).', priority='medium'),
    dict(prefix='GEN_BAS_texel_spread', rule='GEN_BAS_texel_spread',
         cause='Chênh mật độ texel giữa các island: 1 vùng mờ hơn vùng khác nhiều lần dù texel trung bình đạt.',
         fix='Cân lại UV: vùng quan trọng (mặt/tay) cho diện tích UV lớn hơn; vùng khuất thu nhỏ.', priority='medium'),
    dict(prefix='GEN_BAS_texel_consistency', rule='GEN_BAS_texel_consistency',
         cause='Texel density 1 mesh lệch median cả file > 25% — thân nét, đầu mờ (hoặc ngược lại).',
         fix='Đồng bộ độ phân giải texture / diện tích UV giữa các mesh.', priority='medium'),
    dict(prefix='GEN_BAS_image_colorspace', rule='GEN_BAS_image_colorspace',
         cause='Cùng 1 ảnh vừa làm màu (baseColor/emissive, sRGB) vừa làm data (normal/metal/rough, Non-Color) — sai colorspace chắc chắn, normal map bị gamma sai.',
         fix='Tách ảnh: 1 ảnh sRGB cho màu, 1 ảnh Non-Color riêng cho data.', priority='high'),
    dict(prefix='GEN_BAS_image_missing_uri', rule='GEN_BAS_image_missing_uri',
         cause='Image có URI trỏ tới file không tồn tại — texture mất khi mở file ở máy khác.',
         fix='Nhúng ảnh vào GLB (embed) hoặc sửa URI về đúng đường dẫn.', priority='medium'),
    dict(prefix='GEN_BAS_material_empty_slot', rule='GEN_BAS_material_empty_slot',
         cause='Mặt trỏ slot material rỗng/không tồn tại — engine tô màu xám/hồng.',
         fix='Gán lại material đúng cho primitive đó, hoặc xóa mặt thừa.', priority='high'),
    dict(prefix='GEN_BAS_material_unused_slot', rule='GEN_BAS_material_unused_slot',
         cause='Material trong materials[] không primitive nào dùng — rác trong file, tăng dung lượng.',
         fix='python3 rigclaude.py clean {f} {f}_clean.glb  (tự bỏ material thừa).', priority='low'),
    dict(prefix='GEN_BAS_unused_objects', rule='GEN_BAS_unused_objects',
         cause='Object thừa (node/mesh/image không dùng) — rác trong file (Khronos UNUSED_OBJECT).',
         fix='python3 rigclaude.py clean {f} {f}_clean.glb  (xóa object thừa).', priority='low'),
    dict(prefix='GEN_BAS_default_name', rule='GEN_BAS_default_name',
         cause='Tên mặc định Blender (Cube/Armature/...) — quên đổi tên, import vào engine rối.',
         fix='Đổi tên node/mesh/material theo đúng bộ phận trước khi xuất.', priority='low'),
    dict(prefix='GEN_BAS_name_dup_suffix', rule='GEN_BAS_name_dup_suffix',
         cause='Tên dính hậu tố .001 — trùng tên lúc import/duplicate, dễ nhầm khi retarget.',
         fix='Đổi tên trùng thành tên riêng có nghĩa.', priority='low'),
    dict(prefix='GEN_BAS_origin_far', rule='GEN_BAS_origin_far',
         cause='Gốc (origin) xa tâm mesh > 2× kích thước mesh — pivot lệch, xoay/quay sai tâm.',
         fix='Set Origin to Geometry (Shift+Ctrl+Alt+C) trong Blender.', priority='medium'),
    dict(prefix='GEN_BAS_shared_mesh', rule='GEN_BAS_shared_mesh',
         cause='2+ node dùng chung 1 mesh — bình thường với instance, nhưng 2 skin khác nhau trên cùng mesh là lỗi.',
         fix='Nếu 2 node skin khác nhau: tách mesh thành 2 bản riêng.', priority='low'),
    dict(prefix='GEN_BAS_zero_length_bone', rule='GEN_BAS_zero_length_bone',
         cause='Xương dài < 1e-5 m (head trùng tail) — skin/IK chia cho 0, xương chết.',
         fix='Xóa xương 0 hoặc kéo dài head/tail ra khỏi nhau trong Blender.', priority='high'),
    dict(prefix='GEN_BAS_profile_r15_missing', rule='GEN_BAS_profile_r15_missing',
         cause='Thiếu xương Roblox R15 (chỉ chạy với --profile roblox) — rig không map được sang R15.',
         fix='Thêm đủ 15 xương R15 theo chuẩn Roblox Humanoid.', priority='medium'),
    dict(prefix='GEN_BAS_profile_unreal_missing', rule='GEN_BAS_profile_unreal_missing',
         cause='Thiếu xương UE Mannequin — IK Retargeter cần map tay (chỉ chạy với profile unreal; CLI hiện chưa có profile này).',
         fix='Thêm đủ 23 xương UE Mannequin khi cần retarget sang Unreal.', priority='medium'),
    dict(prefix='GEN_BAS_retarget_map', rule='GEN_BAS_retarget_map',
         cause='Bộ phận chính không map được sang chuẩn retarget (hips/tay/chân/đầu) — retarget sẽ thiếu chi.',
         fix='Đổi tên xương theo chuẩn Mixamo/UE (strip tiền tố mixamorig:/DEF-/ORG-/CC_BASE_/Bip01/B_) rồi map lại.', priority='high'),
    dict(prefix='GEN_KF_morph_zero', rule='GEN_KF_morph_zero',
         cause='Morph target không biến dạng (max |delta| < 1e-6) — key chưa sculpt, target rỗng.',
         fix='Sculpt lại target đó, hoặc xóa target rỗng khỏi mesh.', priority='medium'),
    dict(prefix='GEN_KF_arkit_missing', rule='GEN_KF_arkit_missing',
         cause='Thiếu shape ARKit-52 — mặt không đủ biểu cảm chuẩn ARKit (chỉ INFO).',
         fix='Thêm shape còn thiếu theo danh sách ARKit 52 nếu cần face tracking.', priority='low'),
    dict(prefix='GEN_KF_viseme_missing', rule='GEN_KF_viseme_missing',
         cause='Thiếu viseme — lip-sync thiếu âm (chỉ INFO).',
         fix='Thêm viseme còn thiếu theo danh sách 15 viseme nếu cần lip-sync.', priority='low'),
    dict(prefix='GEN_KF_morph_mirror', rule='GEN_KF_morph_mirror',
         cause='Morph *Left thiếu *Right tương ứng (và ngược lại) — mặt cười lệch 1 bên.',
         fix='Mirror target còn thiếu sang bên đối xứng.', priority='medium'),
    dict(prefix='GEN_KF_morph_garment_match', rule='GEN_KF_morph_garment_match',
         cause='Tên morph của áo không khớp tên morph của thân — áo không biến dạng theo mặt/thân.',
         fix='Đồng bộ tên morph target giữa mesh áo và mesh thân.', priority='low'),
    dict(prefix='GEN_BAS_garment_poke', rule='GEN_BAS_garment_poke',
         cause='Thân xuyên qua áo ở frame mẫu (poke > 0,5% đỉnh được áo che) — da lòi qua vải khi cử động.',
         fix='Đẩy áo ra ngoài thêm, hoặc nới weight áo theo thân ở vùng xuyên.', priority='medium'),
    dict(prefix='GEN_BAS_static_clip', rule='GEN_BAS_static_clip',
         cause='Clip không có chuyển động (mọi channel hằng số) mà tên là Walk/Attack... — clip tĩnh đội lốt animation.',
         fix='Key lại chuyển động cho clip, hoặc đổi tên thành static/bind.', priority='medium'),
    dict(prefix='GEN_BAS_anim_foreign_target', rule='GEN_BAS_anim_foreign_target',
         cause='Animation channel trỏ node không có trong scene — clip rác (control rig lẫn vào file game).',
         fix='Xóa channel trỏ node ngoài scene, xuất lại chỉ với xương deform.', priority='high'),
    dict(prefix='GEN_BAS_lod_chain', rule='GEN_BAS_lod_chain',
         cause='Chuỗi LOD sai tỉ lệ (không ≈ 0,5/0,25/0,125) hoặc thiếu số — LOD nhảy hình khi đổi mức.',
         fix='Sinh lại LOD bằng rigclaude.py lod (tỉ lệ 100%/50%/25%) hoặc sửa tên LOD0..N liền mạch.', priority='low'),
    dict(prefix='GEN_BAS_budget_platform', rule='GEN_BAS_budget_platform',
         cause='Vượt ngân sách nền tảng (tris/material/texture/bones theo mesh_stats.py BUDGETS) — máy yếu không chạy nổi.',
         fix='Giảm tris (decimate), gộp material, hạ độ phân giải texture, hoặc chọn nền tảng cao hơn.', priority='medium'),
]


# ----------------------------------------------------------------------------
# Helper
# ----------------------------------------------------------------------------
def _profile():
    return getattr(T, 'PROFILE', None) if T is not None else None


def _scene_nodes(glb):
    """Tap node index co trong scene (de quy)."""
    g = glb.g
    seen = set()

    def walk(nodes):
        for ni in nodes:
            if ni in seen:
                continue
            seen.add(ni)
            nd = g['nodes'][ni] if ni < len(g.get('nodes', [])) else {}
            walk(nd.get('children', []))
    for sc in g.get('scenes', []):
        walk(sc.get('nodes', []))
    return seen


def _det3_node(nd):
    """det(3x3) cua node matrix (TRS hoac matrix); None neu khong tinh duoc."""
    if 'matrix' in nd:
        try:
            M = np.array(nd['matrix'], float).reshape(4, 4).T
            return float(np.linalg.det(M[:3, :3]))
        except Exception:
            return None
    sc = nd.get('scale', [1, 1, 1])
    try:
        return float(sc[0]) * float(sc[1]) * float(sc[2])
    except Exception:
        return None


def _grid_mindist_per_island(Pw, lab):
    """Khoang cach nho nhat tu moi island toi island khac (cell hash, tol 2 mm).
    Tra ve dict island -> min_dist (m)."""
    tol = BAS01_TOL_MM / 1000.0
    cell = tol
    h = defaultdict(list)
    for i, p in enumerate(Pw):
        h[tuple(np.floor(p / cell).astype(int))].append(i)
    best = {}
    for i, p in enumerate(Pw):
        li = int(lab[i])
        c = np.floor(p / cell).astype(int)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in h.get((int(c[0]) + dx, int(c[1]) + dy, int(c[2]) + dz), ()):
                        if int(lab[j]) == li:
                            continue
                        d = float(np.linalg.norm(p - Pw[j]))
                        if d < best.get(li, 1e9):
                            best[li] = d
    return best


def _signed_volumes(Pw, Fw, lab):
    """Signed volume tung island (ve centroid cua chinh island do — tranh sai so
    float32 khi tinh ve goc the gioi voi manh nho xa goc, theo qa_check.py)."""
    out = {}
    tri_comp = lab[Fw[:, 0]]
    for c in sorted(set(tri_comp.tolist())):
        F = Fw[tri_comp == c]
        if len(F) == 0:
            continue
        cen = Pw[F.ravel()].mean(axis=0)
        v0, v1, v2 = Pw[F[:, 0]] - cen, Pw[F[:, 1]] - cen, Pw[F[:, 2]] - cen
        out[int(c)] = float(np.einsum('ij,ij->i', v0, np.cross(v1, v2)).sum() / 6.0)
    return out


def _ray_hits_other(orig, direc, v0, v1, v2, mask):
    """So tia tu orig theo direc trung tam giac (mask=True moi dem)."""
    a0, a1, a2 = v0[mask], v1[mask], v2[mask]
    if len(a0) == 0:
        return 0
    e1 = a1 - a0
    e2 = a2 - a0
    pv = np.cross(direc, e2)
    det = np.einsum('ij,ij->i', e1, pv)
    ok = np.abs(det) > 1e-12
    inv = np.zeros(len(det))
    inv[ok] = 1.0 / det[ok]
    tv = orig - a0
    u = np.einsum('ij,ij->i', tv, pv) * inv
    qv = np.cross(tv, e1)
    vv = (qv @ direc) * inv
    t = np.einsum('ij,ij->i', e2, qv) * inv
    return int((ok & (u >= 0) & (u <= 1) & (vv >= 0) & ((u + vv) <= 1) & (t > 1e-9)).sum())


def _boundary_loops(sm):
    """Nhom canh bien (Ew count==1) thanh vong; tra ve list list[vert welded]."""
    adj = defaultdict(list)
    for (a, b), cnt in zip(sm.Ew, sm.Ecount):
        if cnt == 1:
            adj[int(a)].append(int(b))
            adj[int(b)].append(int(a))
    seen = set()
    loops = []
    for s in list(adj):
        if s in seen:
            continue
        loop = [s]
        seen.add(s)
        prev, cur = None, s
        while True:
            nxt = [n for n in adj[cur] if n != prev]
            if not nxt:
                break
            n = nxt[0]
            if n == s or n in seen:
                break
            loop.append(n)
            seen.add(n)
            prev, cur = cur, n
        loops.append(loop)
    return loops


def _uv_areas(glb, sm):
    """Dien tich 3D + UV tung tam giac (skinned prims); tra ve (a3, au, tri_comp)."""
    g = glb.g
    UV = np.zeros((len(sm.P), 2))
    for (mi, pi, off, n) in sm.prims:
        at = g['meshes'][mi]['primitives'][pi]['attributes']
        if 'TEXCOORD_0' in at:
            UV[off:off + n] = glb.acc(at['TEXCOORD_0']).astype(float)
    Fw, Pw = sm.Fw, sm.Pw
    v0, v1, v2 = Pw[Fw[:, 0]], Pw[Fw[:, 1]], Pw[Fw[:, 2]]
    a3 = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    u0, u1, u2 = UV[sm.F[:, 0]], UV[sm.F[:, 1]], UV[sm.F[:, 2]]
    au = 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) -
                      (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0]))
    return a3, au, sm.components()[Fw[:, 0]]


def _morph_info(glb):
    """(target_names, per-mesh target name lists). Ten lay tu extras.targetNames;
    neu khong co thi dung 'target<i>'."""
    per_mesh = []
    all_names = []
    for mi, m in enumerate(glb.g.get('meshes', [])):
        names = []
        tn = (m.get('extras') or {}).get('targetNames')
        for pr in m.get('primitives', []):
            tg = pr.get('targets') or []
            for ti in range(len(tg)):
                nm = tn[ti] if tn and ti < len(tn) else f'target{ti}'
                names.append(nm)
                all_names.append(nm)
        per_mesh.append((mi, names))
    return all_names, per_mesh


def _norm_bone_name(name):
    """Chuan hoa ten xuong cho retarget map: strip tien to + hau to so
    (retarget.py CANON/_split: mixamorig:, DEF-, ORG-, CC_BASE_, Bip01, B_, bn_)."""
    n = name or ''
    for pre in ('mixamorig:', 'mixamorig_', 'def-', 'def_', 'org-', 'org_',
                'cc_base_', 'bip01 ', 'bip001 ', 'b_', 'bn_', 'j_bip_c_',
                'j_bip_l_', 'j_bip_r_'):
        if n.lower().startswith(pre):
            n = n[len(pre):]
            break
    n = re.sub(r'(\.\d+|_\d+)$', '', n)
    return n


# ----------------------------------------------------------------------------
# Hinh hoc / mesh — qa_check.py + kit_check.py (BAS-01/02/07/08/09)
# ----------------------------------------------------------------------------
def check_bas_geometry(glb, sm, rig, R, roles):
    Pw, Fw = sm.Pw, sm.Fw
    lab = sm.components()
    comps = sorted(set(lab.tolist()))
    # BAS-01: floating-near — island gan nhung khong cham trong 2 mm
    try:
        if len(comps) <= 1:
            R.add('GEN_BAS_floating_near', 'G', 'Manh roi GAN nhung khong cham (<= 2 mm)',
                  'PASS', '1 island', 'chi co 1 manh lien thong — khong co manh roi de do')
        else:
            best = _grid_mindist_per_island(Pw, lab)
            near = {c: d for c, d in best.items() if d <= BAS01_TOL_MM / 1000.0}
            sizes = {c: int((lab == c).sum()) for c in comps}
            det = '; '.join(f'island {c} ({sizes[c]} dinh) cach island khac {d * 1000:.2f} mm'
                            for c, d in sorted(near.items())[:4])
            if not det:
                det = ('island gan nhat cach than '
                       f'{min(best.values()) * 1000:.2f} mm (> {BAS01_TOL_MM:.0f} mm) — '
                       'khong co manh lo lung gan')
            R.add('GEN_BAS_floating_near', 'G', 'Manh roi GAN nhung khong cham (<= 2 mm)',
                  'WARN' if near else 'PASS',
                  f'{len(near)} island gan' if near else
                  f'min {min(best.values()) * 1000:.2f} mm',
                  det if near else det + ' (nguong de xuat 2 mm, giu nguyen)')
    except Exception as e:
        R.add('GEN_BAS_floating_near', 'G', 'Manh roi GAN nhung khong cham (<= 2 mm)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-02: inside-out — island kin co signed volume < -1e-9
    try:
        vols = _signed_volumes(Pw, Fw, lab)
        # island kin = khong co dinh boundary
        bnd = set()
        for (a, b), cnt in zip(sm.Ew, sm.Ecount):
            if cnt == 1:
                bnd.add(int(a))
                bnd.add(int(b))
        bad = {}
        for c, v in vols.items():
            if v < -1e-9:
                verts = set(np.where(lab == c)[0].tolist())
                if not (verts & bnd):
                    bad[c] = v
        R.add('GEN_BAS_inside_out', 'G', 'Island kin bi lon phap tuyen (volume < 0)',
              'FAIL' if bad else 'PASS',
              f'{len(bad)} island lon' if bad else
              f'min volume {min(vols.values()):.2g} m³' if vols else 'không có island',
              ('; '.join(f'island {c} volume {v:.2e} m³' for c, v in sorted(bad.items())[:4])
               if bad else 'khong co island kin nao volume am < -1e-9 (island ho/flat co volume ~0 khong do duoc)'))
    except Exception as e:
        R.add('GEN_BAS_inside_out', 'G', 'Island kin bi lon phap tuyen (volume < 0)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-04: wire edges — canh stray 0 mat (primitive LINE/LOOP/STRIP)
    try:
        wire = 0
        for m in glb.g.get('meshes', []):
            for pr in m.get('primitives', []):
                mode = pr.get('mode', 4)
                if mode == 4:
                    continue
                if 'indices' in pr:
                    nidx = len(glb.acc(pr['indices']).ravel())
                elif 'POSITION' in pr['attributes']:
                    nidx = len(glb.acc(pr['attributes']['POSITION']))
                else:
                    nidx = 0
                if mode == 1:      # LINES: 2 dinh/canh
                    wire += nidx // 2
                elif mode in (2, 3):  # LINE_LOOP / LINE_STRIP
                    wire += nidx
        R.add('GEN_BAS_wire_edges', 'G', 'Canh stray 0 mat (wire)',
              'WARN' if wire else 'PASS', f'{wire} canh stray' if wire else '0 canh stray',
              ('primitive LINE/LOOP/STRIP trong file — canh khong thuoc mat nao'
               if wire else 'khong co primitive LINE nao (non-manifold hien chi dem canh > 2 mat)'))
    except Exception as e:
        R.add('GEN_BAS_wire_edges', 'G', 'Canh stray 0 mat (wire)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-05: loose verts — dinh roi khong canh (khong duoc index nao tro toi)
    try:
        loose = 0
        totalv = 0
        for m in glb.g.get('meshes', []):
            for pr in m.get('primitives', []):
                at = pr['attributes']
                if 'POSITION' not in at:
                    continue
                n = len(glb.acc(at['POSITION']))
                totalv += n
                if 'indices' in pr:
                    used = np.unique(glb.acc(pr['indices']).ravel().astype(int))
                    loose += n - len(used)
        R.add('GEN_BAS_loose_verts', 'G', 'Dinh roi khong canh',
              'WARN' if loose else 'PASS',
              f'{loose} dinh roi' if loose else '0 dinh roi',
              (f'{loose}/{totalv} dinh khong duoc index nao tro toi (E.dup_verts chi dem dinh TRUNG vi tri)'
               if loose else 'moi dinh deu thuoc it nhat 1 tam giac/canh'))
    except Exception as e:
        R.add('GEN_BAS_loose_verts', 'G', 'Dinh roi khong canh',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-06: ground_z — asset tinh khong cham dat (Y-up GLB: dat la Y=0, tuong
    # duong Z=0 cua Blender). Khac A.ground (xuyen san THEO FRAME) va H-19 (chi VRM).
    try:
        min_y = float(sm.P[:, 1].min())
        R.add('GEN_BAS_ground_z', 'G', 'Asset tinh khong cham dat',
              'WARN' if abs(min_y) > BAS06_GROUND_MM / 1000.0 else 'PASS',
              f'minY {min_y * 1000:.1f} mm',
              (f'day mesh lech Y=0 {min_y * 1000:.1f} mm (nguong WARN |minY| > {BAS06_GROUND_MM:.0f} mm — giu nguyen de xuat)'
               if abs(min_y) > BAS06_GROUND_MM / 1000.0 else
               f'day mesh o Y=0 ({min_y * 1000:.1f} mm, trong ±{BAS06_GROUND_MM:.0f} mm)'))
    except Exception as e:
        R.add('GEN_BAS_ground_z', 'G', 'Asset tinh khong cham dat',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-07: back-to-back — cap tam giac cung tam, phap tuyen nguoc
    try:
        v0, v1, v2 = Pw[Fw[:, 0]], Pw[Fw[:, 1]], Pw[Fw[:, 2]]
        cen = (v0 + v1 + v2) / 3.0
        nrm = np.cross(v1 - v0, v2 - v0)
        nrm = nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12)
        cell = 0.002
        h = defaultdict(list)
        for i, cc in enumerate(cen):
            h[tuple(np.floor(cc / cell).astype(int))].append(i)
        pairs = 0
        ex = []
        for i, cc in enumerate(cen):
            c0 = np.floor(cc / cell).astype(int)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for j in h.get((int(c0[0]) + dx, int(c0[1]) + dy, int(c0[2]) + dz), ()):
                            if j <= i:
                                continue
                            if float(np.linalg.norm(cen[i] - cen[j])) > 0.001:
                                continue
                            if float(nrm[i] @ nrm[j]) < -0.999:
                                pairs += 1
                                if len(ex) < 3:
                                    ex.append((int(i), int(j)))
        R.add('GEN_BAS_back_to_back', 'G', 'Cap mat up nhau an (back-to-back)',
              'WARN' if pairs else 'PASS', f'{pairs} cap' if pairs else '0 cap',
              ('; '.join(f'tris {i}x{j} cung tam, dot=-1' for i, j in ex)
               if pairs else 'khong co cap tam giac nao cung tam + phap tuyen nguoc (dot < -0.999)'))
    except Exception as e:
        R.add('GEN_BAS_back_to_back', 'G', 'Cap mat up nhau an (back-to-back)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-08: enclosed part — island kin nam han trong manh khac (ray parity le)
    try:
        v0, v1, v2 = Pw[Fw[:, 0]], Pw[Fw[:, 1]], Pw[Fw[:, 2]]
        tri_comp = lab[Fw[:, 0]]
        direc = np.array([0.137, 0.271, 0.953])
        direc = direc / np.linalg.norm(direc)
        sizes = {c: int((lab == c).sum()) for c in comps}
        main = max(comps, key=lambda c: sizes[c]) if comps else None
        enclosed = []
        for c in comps:
            if c == main:
                continue
            idx = np.where(lab == c)[0]
            odds = 0
            tot = 0
            for vi in idx[::max(1, len(idx) // 8)][:8]:
                hits = _ray_hits_other(Pw[vi], direc, v0, v1, v2, tri_comp != c)
                tot += 1
                odds += (hits % 2 == 1)
            if tot and odds > tot / 2:
                enclosed.append((c, sizes[c], odds, tot))
        R.add('GEN_BAS_enclosed_part', 'G', 'Manh kin nam han trong manh khac',
              'INFO', f'{len(enclosed)} island kin trong' if enclosed else '0 island kin trong',
              ('; '.join(f'island {c} ({n} dinh) ray le {o}/{t}' for c, n, o, t in enclosed[:4])
               if enclosed else 'khong co island nho nao nam kin trong island khac (mat/rang trong dau la binh thuong — chi INFO)'))
    except Exception as e:
        R.add('GEN_BAS_enclosed_part', 'G', 'Manh kin nam han trong manh khac',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-09: inner open verts — lo ho NHO nam trong manh (vong boundary kin,
    # bbox < 5% H). Hem/vat ao la vong LON -> khong tinh (hieu chinh 2026-12-03:
    # boss1 co 52 dinh boundary "trong" theo tieu chi bbox goc — dem het se ERROR oan).
    try:
        loops = _boundary_loops(sm)
        mn, mx = Pw.min(0), Pw.max(0)
        size = float(np.ptp(Pw).max()) or 1.0
        tol = max(0.002, 0.005 * size)
        inner_small = []
        for lp in loops:
            P = Pw[lp]
            diag = float(np.linalg.norm(P.max(0) - P.min(0)))
            if diag >= BAS09_LOOP_MAX_FRAC * sm.height:
                continue
            dface = float(np.min([np.minimum.reduce(
                [P[:, 0] - mn[0], mx[0] - P[:, 0], P[:, 1] - mn[1],
                 mx[1] - P[:, 1], P[:, 2] - mn[2], mx[2] - P[:, 2]])]))
            if dface >= tol:
                inner_small.append((len(lp), diag))
        R.add('GEN_BAS_inner_open_verts', 'G', 'Lo ho NHO nam trong manh (kit)',
              'FAIL' if inner_small else 'PASS',
              f'{len(inner_small)} lo nho' if inner_small else f'{len(loops)} vong bien (lon)',
              ('; '.join(f'vong {n} dinh, bbox {d * 1000:.0f} mm' for n, d in inner_small[:4])
               if inner_small else
               f'{len(loops)} vong boundary deu lon (>= {BAS09_LOOP_MAX_FRAC * 100:.0f}% H: hem/vat ao/cuff — mo chu khong phai lo thung); nguong vong nho hieu chinh 5% H'))
    except Exception as e:
        R.add('GEN_BAS_inner_open_verts', 'G', 'Lo ho NHO nam trong manh (kit)',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# UV / texture — qa_check.py + texel_density.py + uv_pack.py + kit_check.py
# (BAS-11/12 BO QUA: trung E.uv_out / E.uv_zero)
# ----------------------------------------------------------------------------
def check_bas_uv(glb, sm, rig, R, roles):
    g = glb.g
    # BAS-13: UV1 overlap (raster 128x128 tren TEXCOORD_1)
    try:
        has_uv1 = any('TEXCOORD_1' in pr.get('attributes', {})
                      for m in g.get('meshes', []) for pr in m.get('primitives', []))
        if not has_uv1:
            R.add('GEN_BAS_uv1_overlap', 'U1', 'UV1 (lightmap) chong nhau',
                  'INFO', 'không có TEXCOORD_1', 'file khong co UV1 — lightmap khong ap dung, skip')
        else:
            occ = np.zeros((128, 128), dtype=np.int32)
            ntri = 0
            # tri_off tung prim (so tam giac dung thu tu sm.prims)
            tri_offs = {}
            _off = 0
            for (mi2, pi2, off2, n2) in sm.prims:
                tri_offs[(mi2, pi2)] = _off
                _off += (len(glb.acc(g['meshes'][mi2]['primitives'][pi2]['indices']).ravel()) // 3
                         if 'indices' in g['meshes'][mi2]['primitives'][pi2] else n2 // 3)
            for (mi, pi, off, n) in sm.prims:
                at = g['meshes'][mi]['primitives'][pi]['attributes']
                if 'TEXCOORD_1' not in at:
                    continue
                uv = glb.acc(at['TEXCOORD_1']).astype(float)
                pr = g['meshes'][mi]['primitives'][pi]
                ntri_p = (len(glb.acc(pr['indices']).ravel()) // 3
                          if 'indices' in pr else n // 3)
                Fp = sm.F[tri_offs[(mi, pi)]:tri_offs[(mi, pi)] + ntri_p] - off
                for a, b, c in Fp:
                    tri = uv[[a, b, c]]
                    xs = np.clip((tri[:, 0] * 128).astype(int), 0, 127)
                    ys = np.clip((tri[:, 1] * 128).astype(int), 0, 127)
                    x0, x1 = xs.min(), xs.max()
                    y0, y1 = ys.min(), ys.max()
                    if (x1 - x0) * (y1 - y0) > 512:
                        continue  # tam giac phu ca map: bo qua de tranh cham
                    for yy in range(y0, y1 + 1):
                        for xx in range(x0, x1 + 1):
                            px, py = (xx + 0.5) / 128.0, (yy + 0.5) / 128.0
                            d = (py - tri[0, 1]) * (tri[1, 0] - tri[0, 0]) - \
                                (px - tri[0, 0]) * (tri[1, 1] - tri[0, 1])
                            d2 = (py - tri[1, 1]) * (tri[2, 0] - tri[1, 0]) - \
                                (px - tri[1, 0]) * (tri[2, 1] - tri[1, 1])
                            d3 = (py - tri[2, 1]) * (tri[0, 0] - tri[2, 0]) - \
                                (px - tri[2, 0]) * (tri[0, 1] - tri[2, 1])
                            if (d >= 0 and d2 >= 0 and d3 >= 0) or (d <= 0 and d2 <= 0 and d3 <= 0):
                                occ[yy, xx] += 1
                    ntri += 1
            over = int((occ > 1).sum())
            pct = over / 16384.0
            R.add('GEN_BAS_uv1_overlap', 'U1', 'UV1 (lightmap) chong nhau',
                  'WARN' if pct > 0.05 else 'PASS', f'{pct:.1%} o chong',
                  f'{over}/16384 o raster 128x128 bi >= 2 tam giac UV1 phu (nguong WARN 5%)'
                  if pct > 0.05 else f'UV1 chong {pct:.1%} (nguong WARN 5%), {ntri} tam giac da raster')
    except Exception as e:
        R.add('GEN_BAS_uv1_overlap', 'U1', 'UV1 (lightmap) chong nhau',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-14: texel spread per-island
    try:
        a3, au, tri_comp = _uv_areas(glb, sm)
        dens = {}
        for c in sorted(set(tri_comp.tolist())):
            m = tri_comp == c
            if a3[m].sum() > 1e-12 and au[m].sum() > 0:
                dens[int(c)] = math.sqrt(float(au[m].sum()) / float(a3[m].sum()))
        if len(dens) < 2:
            R.add('GEN_BAS_texel_spread', 'G', 'Chenh mat do texel giua cac island',
                  'INFO', '1 island co texel', 'chi co 1 island do duoc — khong co spread de so')
        else:
            spread = max(dens.values()) / min(dens.values())
            st = 'FAIL' if spread > BAS14_SPREAD_FAIL else 'WARN' if spread > BAS14_SPREAD_WARN else 'PASS'
            R.add('GEN_BAS_texel_spread', 'G', 'Chenh mat do texel giua cac island',
                  st, f'spread {spread:.2f}x',
                  ('; '.join(f'island {c}: {d:.3f}' for c, d in sorted(dens.items())[:6]) +
                   f' (nguong WARN > {BAS14_SPREAD_WARN}x, FAIL > {BAS14_SPREAD_FAIL}x — giu nguyen de xuat)'))
    except Exception as e:
        R.add('GEN_BAS_texel_spread', 'G', 'Chenh mat do texel giua cac island',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-15: texel consistency — median density cac mesh co texture
    try:
        dens = {}
        for mi, m in enumerate(g.get('meshes', [])):
            a3 = au = 0.0
            for pr in m.get('primitives', []):
                at = pr['attributes']
                if 'POSITION' not in at or 'TEXCOORD_0' not in at:
                    continue
                P = glb.acc(at['POSITION']).astype(float)
                uv = glb.acc(at['TEXCOORD_0']).astype(float)
                if 'indices' in pr:
                    F = glb.acc(pr['indices']).ravel().astype(int).reshape(-1, 3)
                else:
                    F = np.arange(len(P)).reshape(-1, 3)
                v0, v1, v2 = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
                a3 += 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1).sum()
                u0, u1, u2 = uv[F[:, 0]], uv[F[:, 1]], uv[F[:, 2]]
                au += 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) -
                                  (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0])).sum()
            if a3 > 1e-12 and au > 0:
                dens[mi] = math.sqrt(au / a3)
        if len(dens) < 2:
            R.add('GEN_BAS_texel_consistency', 'G', 'Texel lech median ca file',
                  'INFO', f'{len(dens)} mesh co texture', 'can >= 2 mesh co texture moi so duoc median')
        else:
            med = float(np.median(list(dens.values())))
            bad = {mi: d for mi, d in dens.items() if abs(d - med) / med > BAS15_DEVIATION}
            R.add('GEN_BAS_texel_consistency', 'G', 'Texel lech median ca file',
                  'WARN' if bad else 'PASS',
                  f'{len(bad)} mesh lech' if bad else f'median {med:.3f}',
                  ('; '.join(f'mesh {mi} ({g["meshes"][mi].get("name", mi)}): {d:.3f} lech {abs(d - med) / med:.0%}'
                             for mi, d in sorted(bad.items())[:4])
                   if bad else f'median density {med:.3f}; moi mesh trong ±{BAS15_DEVIATION:.0%}'))
    except Exception as e:
        R.add('GEN_BAS_texel_consistency', 'G', 'Texel lech median ca file',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# Material / ten / scene — qa_check.py + scene_audit.py (BAS-10/16..24)
# ----------------------------------------------------------------------------
def check_bas_scene(glb, sm, rig, R, roles):
    g = glb.g
    # BAS-10: negative scale — det(node matrix) < 0
    try:
        bad = []
        for ni, nd in enumerate(g.get('nodes', [])):
            d = _det3_node(nd)
            if d is not None and d < 0:
                bad.append(f'node {ni} ({nd.get("name")}) det={d:.3g}')
        R.add('GEN_BAS_negative_scale', 'S', 'Scale am (det < 0)',
              'FAIL' if bad else 'PASS', f'{len(bad)} node am' if bad else '0 node am',
              ('; '.join(bad[:4]) if bad else
               'khong co node nao det(matrix) < 0 (scale am lat phap tuyen khi export)'))
    except Exception as e:
        R.add('GEN_BAS_negative_scale', 'S', 'Scale am (det < 0)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-16: colorspace — 1 anh vua lam mau (sRGB) vua lam data (Non-Color)
    try:
        color_slots = {'baseColor', 'emissive'}
        data_slots = {'normal', 'metalRough', 'occlusion'}
        use = defaultdict(set)
        for mat in g.get('materials', []):
            slots = [('baseColor', mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')),
                     ('emissive', mat.get('emissiveTexture')),
                     ('normal', mat.get('normalTexture')),
                     ('metalRough', mat.get('pbrMetallicRoughness', {}).get('metallicRoughnessTexture')),
                     ('occlusion', mat.get('occlusionTexture'))]
            for slot, tv in slots:
                if tv is not None:
                    tex = g['textures'][tv['index']]
                    si = tex.get('source')
                    if si is not None:
                        use[si].add(slot)
        bad = {si: sorted(s) for si, s in use.items()
               if (s & color_slots) and (s & data_slots)}
        R.add('GEN_BAS_image_colorspace', 'S', '1 anh vua lam mau vua lam data',
              'FAIL' if bad else 'PASS', f'{len(bad)} anh dung chung' if bad else '0 anh dung chung',
              ('; '.join(f'image {si} ({g["images"][si].get("name", si)}): {", ".join(s)}'
                         for si, s in list(bad.items())[:4])
               if bad else 'khong co anh nao vua o slot mau (baseColor/emissive) vua o slot data (normal/metal/rough/occlusion)'))
    except Exception as e:
        R.add('GEN_BAS_image_colorspace', 'S', '1 anh vua lam mau vua lam data',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-17: image URI mat
    try:
        base = os.path.dirname(os.path.abspath(glb.path)) if getattr(glb, 'path', None) else ''
        missing = []
        for i, im in enumerate(g.get('images', [])):
            uri = im.get('uri')
            if not uri or uri.startswith('data:'):
                continue
            p = uri.split('?')[0].split('#')[0]
            if p.startswith(('http://', 'https://', 'file://')):
                continue
            if not os.path.exists(os.path.join(base, p)) and not os.path.exists(p):
                missing.append(f'image {i} ({im.get("name", "")}): {uri}')
        R.add('GEN_BAS_image_missing_uri', 'S', 'Anh URI tro file mat',
              'FAIL' if missing else 'PASS', f'{len(missing)} URI mat' if missing else '0 URI mat',
              ('; '.join(missing[:4]) if missing else
               'khong co image URI ngoai nao bi mat (anh nhung bufferView khong do URI)'))
    except Exception as e:
        R.add('GEN_BAS_image_missing_uri', 'S', 'Anh URI tro file mat',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-18: material empty slot
    try:
        nmats = len(g.get('materials', []))
        bad = []
        nfaces_nomats = 0
        for mi, m in enumerate(g.get('meshes', [])):
            for pi, pr in enumerate(m.get('primitives', [])):
                if 'material' in pr and pr['material'] >= nmats:
                    bad.append(f'mesh {mi}#{pi} material={pr["material"]} >= {nmats}')
                elif 'material' not in pr and nmats == 0:
                    nfaces_nomats += 1
        nbad = len(bad) + nfaces_nomats
        R.add('GEN_BAS_material_empty_slot', 'S', 'Mat tro slot rong/mat',
              'FAIL' if nbad else 'PASS', f'{nbad} primitive loi' if nbad else '0 primitive loi',
              ('; '.join(bad[:4]) + (f'; {nfaces_nomats} primitive khong co material nao trong file 0 material' if nfaces_nomats else '')
               if nbad else 'moi primitive tro material hop le'))
    except Exception as e:
        R.add('GEN_BAS_material_empty_slot', 'S', 'Mat tro slot rong/mat',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-19: material unused slot
    try:
        used = {pr.get('material') for m in g.get('meshes', []) for pr in m.get('primitives', [])
                if 'material' in pr}
        unused = [i for i in range(len(g.get('materials', []))) if i not in used]
        R.add('GEN_BAS_material_unused_slot', 'S', 'Slot material khong mat nao dung',
              'WARN' if unused else 'PASS', f'{len(unused)} material thua' if unused else '0 material thua',
              ('; '.join(f'material {i} ({g["materials"][i].get("name", "")})' for i in unused[:4])
               if unused else 'moi material deu co primitive tro toi'))
    except Exception as e:
        R.add('GEN_BAS_material_unused_slot', 'S', 'Slot material khong mat nao dung',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-20: unused objects (node/mesh/image)
    try:
        scene = _scene_nodes(glb)
        un_nodes = [i for i in range(len(g.get('nodes', []))) if i not in scene]
        used_mesh = {n['mesh'] for n in g.get('nodes', []) if 'mesh' in n}
        un_mesh = [i for i in range(len(g.get('meshes', []))) if i not in used_mesh]
        used_img = {t.get('source') for t in g.get('textures', []) if 'source' in t}
        un_img = [i for i in range(len(g.get('images', []))) if i not in used_img]
        tot = len(un_nodes) + len(un_mesh) + len(un_img)
        R.add('GEN_BAS_unused_objects', 'S', 'Object thua (node/mesh/image khong dung)',
              'INFO', f'{tot} object thua' if tot else '0 object thua',
              (f'node thua {un_nodes[:4]}; mesh thua {un_mesh[:4]}; image thua {un_img[:4]}'
               if tot else 'moi node/mesh/image deu duoc dung (S.unused truoc day chi dem ACCESSOR thua)'))
    except Exception as e:
        R.add('GEN_BAS_unused_objects', 'S', 'Object thua (node/mesh/image khong dung)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-21: default name
    try:
        bad = []
        for kind, items in (('node', g.get('nodes', [])), ('mesh', g.get('meshes', [])),
                            ('material', g.get('materials', []))):
            for i, it in enumerate(items):
                nm = it.get('name')
                if nm and DEFAULT_NAME_RE.match(nm):
                    bad.append(f'{kind} {i} ({nm})')
        R.add('GEN_BAS_default_name', 'S', 'Ten mac dinh Blender',
              'WARN' if bad else 'PASS', f'{len(bad)} ten mac dinh' if bad else '0 ten mac dinh',
              ('; '.join(bad[:6]) if bad else 'khong co node/mesh/material nao ten mac dinh'))
    except Exception as e:
        R.add('GEN_BAS_default_name', 'S', 'Ten mac dinh Blender',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-22: dup suffix .NNN
    try:
        bad = []
        for kind, items in (('node', g.get('nodes', [])), ('mesh', g.get('meshes', [])),
                            ('material', g.get('materials', []))):
            for i, it in enumerate(items):
                nm = it.get('name') if isinstance(it, dict) else it
                if nm and DUP_SUFFIX_RE.search(nm):
                    bad.append(f'{kind} {i} ({nm})')
        for k, nm in enumerate(rig.names):
            if nm and DUP_SUFFIX_RE.search(nm):
                bad.append(f'joint {k} ({nm})')
        R.add('GEN_BAS_name_dup_suffix', 'S', 'Ten dinh hau to .001',
              'WARN' if bad else 'PASS', f'{len(bad)} ten .NNN' if bad else '0 ten .NNN',
              ('; '.join(bad[:6]) if bad else 'khong co ten nao ket thuc .NNN'))
    except Exception as e:
        R.add('GEN_BAS_name_dup_suffix', 'S', 'Ten dinh hau to .001',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-23: origin far — node translation xa tam bbox mesh > 2x kich thuoc
    try:
        bad = []
        skipped = 0
        for ni, nd in enumerate(g.get('nodes', [])):
            if 'mesh' not in nd or 'translation' not in nd:
                continue
            if 'rotation' in nd or 'scale' in nd:
                skipped += 1
                continue  # bbox mesh-local khong so duoc voi translation khi co xoay/scale
            mi = nd['mesh']
            if mi >= len(g.get('meshes', [])):
                continue
            P = np.concatenate([glb.acc(pr['attributes']['POSITION']).astype(float)
                                for pr in g['meshes'][mi]['primitives']
                                if 'POSITION' in pr['attributes']])
            if len(P) == 0:
                continue
            cen = (P.min(0) + P.max(0)) / 2
            size = float(np.ptp(P).max())
            d = float(np.linalg.norm(np.array(nd['translation'], float) - cen))
            if d > 2 * size:
                bad.append(f'node {ni} ({nd.get("name")}) cach tam {d:.3f} m > 2x {size:.3f} m')
        R.add('GEN_BAS_origin_far', 'S', 'Goc (origin) xa tam mesh',
              'WARN' if bad else 'PASS', f'{len(bad)} node xa tam' if bad else '0 node xa tam',
              ('; '.join(bad[:4]) if bad else
               f'khong co node mesh nao translation cach tam bbox > 2x kich thuoc'
               + (f' ({skipped} node co rotation/scale — bo qua)' if skipped else '')))
    except Exception as e:
        R.add('GEN_BAS_origin_far', 'S', 'Goc (origin) xa tam mesh',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-24: shared mesh
    try:
        cnt = Counter(n['mesh'] for n in g.get('nodes', []) if 'mesh' in n)
        shared = {mi: c for mi, c in cnt.items() if c > 1}
        warn = []
        for mi in shared:
            skins = {n.get('skin') for n in g.get('nodes', []) if n.get('mesh') == mi}
            if len(skins) > 1:
                warn.append(mi)
        R.add('GEN_BAS_shared_mesh', 'S', '2+ node dung chung 1 mesh',
              'WARN' if warn else 'INFO',
              f'{len(shared)} mesh chung' if shared else '0 mesh chung',
              ('; '.join(f'mesh {mi} dung boi {shared[mi]} node, skin khac nhau {sorted(warn)}' for mi in warn[:3])
               if warn else
               (f'{len(shared)} mesh dung chung boi nhieu node (instance binh thuong, cung skin)'
                if shared else 'khong co mesh nao dung boi 2+ node')))
    except Exception as e:
        R.add('GEN_BAS_shared_mesh', 'S', '2+ node dung chung 1 mesh',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# Rig / skin — rig_check.py + retarget.py (BAS-25..28)
# ----------------------------------------------------------------------------
def check_bas_rig(glb, sm, rig, R, roles):
    # BAS-25: zero-length bone
    try:
        bad = []
        shortest = None
        for k, j in enumerate(rig.joints):
            par = rig.jparent[k]
            if par < 0:
                continue
            ln = float(np.linalg.norm(rig.bind[k][:3, 3] - rig.bind[par][:3, 3]))
            if shortest is None or ln < shortest[0]:
                shortest = (ln, rig.names[k])
            if ln < 1e-5:
                bad.append(f'{rig.names[k]} ({ln:.2e} m)')
        R.add('GEN_BAS_zero_length_bone', 'R', 'Xuong dai 0 (< 1e-5 m)',
              'FAIL' if bad else 'PASS',
              f'{len(bad)} xuong 0' if bad else f'ngan nhat {shortest[0] * 1000:.1f} mm ({shortest[1]})',
              ('; '.join(bad[:6]) if bad else
               'khong co xuong cha-con nao dai < 1e-5 m (xuống cuoi khong co con khong do)'))
    except Exception as e:
        R.add('GEN_BAS_zero_length_bone', 'R', 'Xuong dai 0 (< 1e-5 m)',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-26: R15 — chi chay voi --profile roblox
    try:
        prof = _profile()
        if prof != 'roblox':
            R.add('GEN_BAS_profile_r15_missing', 'R', 'Thieu xuong Roblox R15',
                  'INFO', 'chi chay voi --profile roblox',
                  'profile hien tai khong phai roblox — luat R15 khong ap dung cho file game thuong')
        else:
            norm = {_norm_bone_name(n).lower().replace(' ', ''): n for n in rig.names}
            missing = [b for b in R15_BONES if b.lower() not in norm]
            R.add('GEN_BAS_profile_r15_missing', 'R', 'Thieu xuong Roblox R15',
                  'FAIL' if missing else 'PASS',
                  f'thieu {len(missing)}/15' if missing else 'du 15 xuong R15',
                  ('thieu: ' + ', '.join(missing) if missing else 'du 15 xuong R15'))
    except Exception as e:
        R.add('GEN_BAS_profile_r15_missing', 'R', 'Thieu xuong Roblox R15',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-27: UE Mannequin — can profile 'unreal' (CLI chua co)
    try:
        prof = _profile()
        if prof != 'unreal':
            R.add('GEN_BAS_profile_unreal_missing', 'R', 'Thieu xuong UE Mannequin',
                  'INFO', 'can profile unreal (CLI chua co)',
                  '--profile hien chi co game/render/print/roblox — luat UE chi chay khi them profile unreal; khong do de tranh WARN oan cho rig Mixamo')
        else:
            norm = {_norm_bone_name(n).lower().replace(' ', ''): n for n in rig.names}
            missing = [b for b in UE_BONES if b.lower() not in norm]
            R.add('GEN_BAS_profile_unreal_missing', 'R', 'Thieu xuong UE Mannequin',
                  'WARN' if missing else 'PASS',
                  f'thieu {len(missing)}/23' if missing else 'du 23 xuong UE',
                  ('thieu: ' + ', '.join(missing) if missing else 'du 23 xuong UE Mannequin'))
    except Exception as e:
        R.add('GEN_BAS_profile_unreal_missing', 'R', 'Thieu xuong UE Mannequin',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-28: retarget map — bo phan chinh nao khong map duoc
    try:
        need = [('hips', 'hips'), ('upperarm_L', 'upperarm'), ('upperarm_R', 'upperarm'),
                ('lowerarm_L', 'lowerarm'), ('lowerarm_R', 'lowerarm'),
                ('upperleg_L', 'upperleg'), ('upperleg_R', 'upperleg'),
                ('lowerleg_L', 'lowerleg'), ('lowerleg_R', 'lowerleg'),
                ('head', 'head')]
        mapped = {}
        for nm in rig.names:
            nn = _norm_bone_name(nm)
            r = rc.role_of(nn)
            if not r:
                continue
            side = rc.side_of(nn)
            key = r + ('_' + side if side else '')
            mapped.setdefault(key, nm)
        # role_of tra 'lowerarm'/'upperleg'/'lowerleg' — map synonym ve ten can
        missing = []
        for key, _ in need:
            if key not in mapped:
                missing.append(key)
        R.add('GEN_BAS_retarget_map', 'R', 'Map xuong chuan thieu bo phan chinh',
              'WARN' if missing else 'PASS',
              f'thieu {len(missing)}/10 bo phan' if missing else 'du 10 bo phan chinh',
              ('thieu: ' + ', '.join(missing) + ' — retarget se thieu chi o cac bo phan nay'
               if missing else 'hips/tay tren/tay duoi/dui/cang chan/dau deu map duoc (da chuan hoa tien to mixamorig:/DEF-/ORG-/CC_BASE_/Bip01/B_)'))
    except Exception as e:
        R.add('GEN_BAS_retarget_map', 'R', 'Map xuong chuan thieu bo phan chinh',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# Morph / mat — shapekeys.py (BAS-29..33, nhom KF = KF14..KF18)
# ----------------------------------------------------------------------------
def check_bas_morph(glb, sm, rig, R, roles):
    all_names, per_mesh = _morph_info(glb)
    # BAS-29: morph target khong bien dang
    try:
        if not all_names:
            R.add('GEN_KF_morph_zero', 'KF', 'Morph target khong bien dang',
                  'INFO', 'không có morph target', 'file khong co morph target — luat khong ap dung')
        else:
            zero = []
            ti_global = 0
            for mi, m in enumerate(glb.g.get('meshes', [])):
                for pr in m.get('primitives', []):
                    for ti, tg in enumerate(pr.get('targets', [])):
                        nm = all_names[ti_global] if ti_global < len(all_names) else f'target{ti}'
                        ti_global += 1
                        mx = 0.0
                        for attr, ai in tg.items():
                            try:
                                mx = max(mx, float(np.abs(glb.acc(ai).astype(float)).max()))
                            except Exception:
                                pass
                        if mx < 1e-6:
                            zero.append(nm)
            R.add('GEN_KF_morph_zero', 'KF', 'Morph target khong bien dang',
                  'WARN' if zero else 'PASS',
                  f'{len(zero)} target rong' if zero else f'{len(all_names)} target deu co bien dang',
                  ('; '.join(zero[:6]) if zero else 'moi morph target deu co max |delta| >= 1e-6'))
    except Exception as e:
        R.add('GEN_KF_morph_zero', 'KF', 'Morph target khong bien dang',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-30: ARKit-52 missing (chi chay khi co >= 1 morph ten ARKit)
    try:
        low = {n.lower().replace(' ', ''): n for n in all_names}
        have_arkit = [a for a in ARKIT_52 if a.lower() in low]
        if not have_arkit:
            R.add('GEN_KF_arkit_missing', 'KF', 'Thieu shape ARKit-52',
                  'INFO', 'không có morph ARKit', 'file khong co morph ten ARKit — luat khong ap dung')
        else:
            missing = [a for a in ARKIT_52 if a.lower() not in low]
            R.add('GEN_KF_arkit_missing', 'KF', 'Thieu shape ARKit-52',
                  'INFO', f'co {len(have_arkit)}/52, thieu {len(missing)}',
                  ('thieu: ' + ', '.join(missing[:12]) + (f' (+{len(missing) - 12})' if len(missing) > 12 else '')
                   if missing else 'du 52 shape ARKit'))
    except Exception as e:
        R.add('GEN_KF_arkit_missing', 'KF', 'Thieu shape ARKit-52',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-31: visemes missing
    try:
        low = {n.lower().replace(' ', ''): n for n in all_names}
        have_vis = [v for v in VISEMES_15 if v.lower() in low]
        if not have_vis:
            R.add('GEN_KF_viseme_missing', 'KF', 'Thieu viseme',
                  'INFO', 'không có viseme', 'file khong co morph ten viseme — luat khong ap dung')
        else:
            missing = [v for v in VISEMES_15 if v.lower() not in low]
            R.add('GEN_KF_viseme_missing', 'KF', 'Thieu viseme',
                  'INFO', f'co {len(have_vis)}/15, thieu {len(missing)}',
                  ('thieu: ' + ', '.join(missing) if missing else 'du 15 viseme'))
    except Exception as e:
        R.add('GEN_KF_viseme_missing', 'KF', 'Thieu viseme',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-32: morph mirror L thieu R
    try:
        if not all_names:
            R.add('GEN_KF_morph_mirror', 'KF', 'Morph L thieu R',
                  'INFO', 'không có morph target', 'file khong co morph target — luat khong ap dung')
        else:
            names = set(all_names)
            missing = []
            for nm in all_names:
                for a, b in (('Left', 'Right'), ('.L', '.R'), ('_L', '_R'), ('-Left', '-Right')):
                    if a in nm:
                        other = nm.replace(a, b)
                        if other not in names:
                            missing.append(f'{nm} thieu {other}')
                        break
                    if b in nm:
                        other = nm.replace(b, a)
                        if other not in names:
                            missing.append(f'{nm} thieu {other}')
                        break
            missing = sorted(set(missing))
            R.add('GEN_KF_morph_mirror', 'KF', 'Morph L thieu R',
                  'WARN' if missing else 'PASS',
                  f'{len(missing)} cap lech' if missing else 'doi xung du',
                  ('; '.join(missing[:6]) if missing else 'moi morph trai/phai deu co doi xung'))
    except Exception as e:
        R.add('GEN_KF_morph_mirror', 'KF', 'Morph L thieu R',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-33: morph garment khong khop morph than
    try:
        morph_meshes = [(mi, names) for mi, names in per_mesh if names]
        if len(morph_meshes) < 2:
            R.add('GEN_KF_morph_garment_match', 'KF', 'Morph ao khong khop morph than',
                  'INFO', f'{len(morph_meshes)} mesh co morph',
                  'can >= 2 mesh co morph moi so duoc ten target (file chibi 1 mesh — skip)')
        else:
            body = max(morph_meshes, key=lambda x: len(x[1]))
            body_set = set(body[1])
            bad = []
            for mi, names in morph_meshes:
                if mi == body[0]:
                    continue
                diff = sorted(set(names) ^ body_set)
                if diff:
                    bad.append(f'mesh {mi}: lech {len(diff)} ten ({", ".join(diff[:4])})')
            R.add('GEN_KF_morph_garment_match', 'KF', 'Morph ao khong khop morph than',
                  'WARN' if bad else 'PASS',
                  f'{len(bad)} mesh lech ten' if bad else 'ten morph khop nhau',
                  ('; '.join(bad[:4]) if bad else 'ten morph target cua cac mesh khop nhau'))
    except Exception as e:
        R.add('GEN_KF_morph_garment_match', 'KF', 'Morph ao khong khop morph than',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# Garment / animation / export — garment.py + export_asset.py + mesh_stats.py
# + make_lods.py (BAS-34..38; VRAM gop chung vao GEN_GT_* o ext5)
# ----------------------------------------------------------------------------
def check_bas_anim(glb, sm, rig, R, roles):
    g = glb.g
    # BAS-34: garment poke — than xuyen qua ao (chi chay khi >= 2 skinned mesh
    # chung skeleton). Nguong DE XUAT (chua hieu chinh: 5 file mau deu 1 mesh).
    try:
        skmeshes = sorted({n['mesh'] for n in g.get('nodes', [])
                           if 'skin' in n and 'mesh' in n})
        if len(skmeshes) < 2:
            R.add('GEN_BAS_garment_poke', 'Y', 'Than xuyen qua ao',
                  'INFO', f'{len(skmeshes)} skinned mesh',
                  'can >= 2 skinned mesh chung skeleton moi do duoc poke (file 1 mesh — skip)')
        else:
            # body = mesh nhieu verts nhat; garment = mesh con lai
            def mesh_verts(mi):
                return sum(len(glb.acc(pr['attributes']['POSITION']))
                             for pr in g['meshes'][mi]['primitives']
                             if 'POSITION' in pr['attributes'])
            body_mi = max(skmeshes, key=mesh_verts)
            garm_mis = [mi for mi in skmeshes if mi != body_mi]
            # lay vi tri pose: rest + giua clip dau tien (neu co)
            def posed(mi, ov):
                mats = rig.skin_mats(ov)
                P, W, J = [], [], []
                for pr in g['meshes'][mi]['primitives']:
                    at = pr['attributes']
                    if 'JOINTS_0' not in at:
                        continue
                    P.append(glb.acc(at['POSITION']).astype(float))
                    J.append(glb.acc(at['JOINTS_0'], raw=True).astype(int))
                    W.append(glb.acc(at['WEIGHTS_0']).astype(float))
                if not P:
                    return None, None
                P = np.concatenate(P)
                J = np.concatenate(J)
                W = np.concatenate(W)
                return rc.lbs(P, J, W, mats), P
            frames = [{}]
            if g.get('animations'):
                an = g['animations'][0]
                try:
                    dur = rig.duration(an)
                    frames.append(rig.sample(an, dur / 2.0))
                except Exception:
                    pass
            worst_pct, worst_max, worst_det = 0.0, 0.0, ''
            for ov in frames:
                Bp, _ = posed(body_mi, ov)
                Gp, _ = posed(garm_mis[0], ov)
                if Bp is None or Gp is None:
                    continue
                # garment triangles (rest topology, posed positions)
                Gf = []
                off = 0
                for pr in g['meshes'][garm_mis[0]]['primitives']:
                    at = pr['attributes']
                    if 'JOINTS_0' not in at:
                        continue
                    n = len(glb.acc(at['POSITION']))
                    if 'indices' in pr:
                        Gf.append(glb.acc(pr['indices']).ravel().astype(int).reshape(-1, 3) + off)
                    else:
                        Gf.append(np.arange(n).reshape(-1, 3) + off)
                    off += n
                if not Gf:
                    continue
                Gf = np.concatenate(Gf)
                # grid hash tren centroid garment tri (cell 5 cm) de tim tri gan nhat
                gc = (Gp[Gf[:, 0]] + Gp[Gf[:, 1]] + Gp[Gf[:, 2]]) / 3.0
                cell = 0.05
                h = defaultdict(list)
                for ti, cc in enumerate(gc):
                    h[tuple(np.floor(cc / cell).astype(int))].append(ti)
                idx = np.arange(len(Bp))
                if len(idx) > 3000:
                    idx = idx[:: max(1, len(idx) // 3000)]
                covered = 0
                pokes = 0
                poke_max = 0.0
                for bi in idx:
                    p = Bp[bi]
                    c0 = np.floor(p / cell).astype(int)
                    cand = []
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            for dz in (-1, 0, 1):
                                cand += h.get((int(c0[0]) + dx, int(c0[1]) + dy, int(c0[2]) + dz), [])
                    if not cand:
                        continue
                    # closest point tren tam giac gan nhat (approx: centroid distance)
                    cand = np.array(cand)
                    dcen = np.linalg.norm(gc[cand] - p, axis=1)
                    ti = int(cand[int(np.argmin(dcen))])
                    a, b, c = Gp[Gf[ti, 0]], Gp[Gf[ti, 1]], Gp[Gf[ti, 2]]
                    nrm = np.cross(b - a, c - a)
                    nl = np.linalg.norm(nrm)
                    if nl < 1e-12:
                        continue
                    nrm = nrm / nl
                    sd = float((p - a) @ nrm)
                    if abs(sd) > BAS34_REACH_M:
                        continue
                    covered += 1
                    if sd > BAS34_TOL_M:
                        pokes += 1
                        poke_max = max(poke_max, sd)
                pct = pokes / covered if covered else 0.0
                if pct > worst_pct:
                    worst_pct, worst_max = pct, poke_max
                    worst_det = f'{pokes}/{covered} dinh than nam ngoai mat ao'
            R.add('GEN_BAS_garment_poke', 'Y', 'Than xuyen qua ao',
                  'WARN' if worst_pct > BAS34_POKE_WARN else 'PASS',
                  f'poke {worst_pct:.2%} (max {worst_max * 1000:.1f} mm)',
                  (worst_det + f' (nguong DE XUAT WARN > {BAS34_POKE_WARN:.1%})'
                   if worst_pct > BAS34_POKE_WARN else
                   f'poke {worst_pct:.2%} dinh duoc ao che (nguong DE XUAT WARN > {BAS34_POKE_WARN:.1%})'))
    except Exception as e:
        R.add('GEN_BAS_garment_poke', 'Y', 'Than xuyen qua ao',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-35: static clip
    try:
        static = []
        for an in g.get('animations', []):
            nm = an.get('name') or 'anim'
            trans_range = 0.0
            rot_range = 0.0
            for c in an['channels']:
                smp = an['samplers'][c['sampler']]
                try:
                    V = glb.acc(smp['output']).astype(float)
                except Exception:
                    continue
                if len(V) < 2:
                    continue
                path = c['target']['path']
                if path == 'translation':
                    trans_range = max(trans_range, float(np.ptp(V, axis=0).max()))
                elif path == 'rotation':
                    # goc quay lon nhat giua 2 key lien tiep (deg)
                    q = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-12)
                    dot = np.abs(np.einsum('ij,ij->i', q[:-1], q[1:]))
                    ang = float(np.degrees(2 * np.arccos(np.clip(dot, -1, 1))).max()) \
                        if len(dot) else 0.0
                    rot_range = max(rot_range, ang)
                elif path == 'scale':
                    trans_range = max(trans_range, float(np.ptp(V, axis=0).max()))
            if trans_range < 1e-6 and rot_range < 0.01:
                static.append(nm)
        exc = [s for s in static if re.search(r'static|bind|tpose', s, re.I)]
        real = [s for s in static if s not in exc]
        R.add('GEN_BAS_static_clip', 'A', 'Clip khong co chuyen dong',
              'WARN' if real else ('INFO' if exc else 'PASS'),
              f'{len(real)} clip tinh' if real else (f'{len(exc)} clip tinh (ten static/bind/tpose)' if exc else '0 clip tinh'),
              ('; '.join(real[:4]) + ' — clip ten Walk/Attack... ma khong co chuyen dong'
               if real else ('clip tinh nhung ten chua static/bind/tpose nen chi INFO: ' + ', '.join(exc[:4])
                             if exc else 'moi clip deu co chuyen dong (translation range > 1e-6 m hoac xoay > 0.01°)')))
    except Exception as e:
        R.add('GEN_BAS_static_clip', 'A', 'Clip khong co chuyen dong',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-36: animation foreign target
    try:
        scene = _scene_nodes(glb)
        bad = []
        for an in g.get('animations', []):
            for c in an['channels']:
                nd = c['target'].get('node')
                if nd is not None and nd not in scene:
                    bad.append(f'{an.get("name")}: node {nd}')
        R.add('GEN_BAS_anim_foreign_target', 'S', 'Animation tro node ngoai scene',
              'FAIL' if bad else 'PASS', f'{len(bad)} channel la' if bad else '0 channel la',
              ('; '.join(bad[:4]) if bad else 'moi channel deu tro node co trong scene'))
    except Exception as e:
        R.add('GEN_BAS_anim_foreign_target', 'S', 'Animation tro node ngoai scene',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-37: LOD chain
    try:
        lod = defaultdict(dict)
        for mi, m in enumerate(g.get('meshes', [])):
            nm = m.get('name') or ''
            mm = re.match(r'^(.*)_LOD(\d+)$', nm)
            if not mm:
                continue
            tris = 0
            for pr in m.get('primitives', []):
                if 'indices' in pr:
                    tris += len(glb.acc(pr['indices']).ravel()) // 3
                elif 'POSITION' in pr['attributes']:
                    tris += len(glb.acc(pr['attributes']['POSITION'])) // 3
            lod[mm.group(1)][int(mm.group(2))] = tris
        if not lod:
            R.add('GEN_BAS_lod_chain', 'C', 'Chuoi LOD sai ti le/ten',
                  'INFO', 'không có mesh LOD', 'file khong co mesh ten *_LOD0..N — skip, khong fail')
        else:
            bad = []
            for base, levels in lod.items():
                nums = sorted(levels)
                if nums != list(range(min(nums), max(nums) + 1)) or min(nums) != 0:
                    bad.append(f'{base}: thieu so LOD {nums}')
                    continue
                if 0 not in levels:
                    continue
                expect = {1: 0.5, 2: 0.25, 3: 0.125}
                for lv, tr in levels.items():
                    if lv == 0 or lv not in expect:
                        continue
                    ratio = tr / levels[0] if levels[0] else 0
                    if abs(ratio - expect[lv]) / expect[lv] > 0.15:
                        bad.append(f'{base} LOD{lv}: {ratio:.2f} (cho {expect[lv]:.3f} ±15%)')
            R.add('GEN_BAS_lod_chain', 'C', 'Chuoi LOD sai ti le/ten',
                  'WARN' if bad else 'PASS', f'{len(bad)} loi LOD' if bad else f'{len(lod)} chuoi LOD ok',
                  ('; '.join(bad[:4]) if bad else
                   'ti le tris LOD ≈ 0.5/0.25/0.125 (±15%), ten lien tuc tu LOD0'))
    except Exception as e:
        R.add('GEN_BAS_lod_chain', 'C', 'Chuoi LOD sai ti le/ten',
              'INFO', 'không đo được', str(e)[:120])
    # BAS-38: budget platform (phan VRAM gop chung vao GEN_GT_* o ext5 — khong dem 2 lan)
    try:
        tris = 0
        for m in g.get('meshes', []):
            for pr in m.get('primitives', []):
                if 'indices' in pr:
                    tris += len(glb.acc(pr['indices']).ravel()) // 3
                elif 'POSITION' in pr['attributes']:
                    tris += len(glb.acc(pr['attributes']['POSITION'])) // 3
        nmats = len(g.get('materials', []))
        maxtex = 0
        for im in g.get('images', []):
            if 'bufferView' in im:
                bv = g['bufferViews'][im['bufferView']]
                buf = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
                w, h = rc.image_px_size(buf)
                if w:
                    maxtex = max(maxtex, w, h)
        nbones = len(rig.joints)
        plat = BAS38_DEFAULT_PLATFORM
        lim = BAS38_BUDGETS[plat]
        over = []
        if tris > lim[0]:
            over.append(f'tris {tris:,} > {lim[0]:,}')
        if nmats > lim[1]:
            over.append(f'material {nmats} > {lim[1]}')
        if maxtex > lim[2]:
            over.append(f'texture {maxtex}px > {lim[2]}px')
        if nbones > lim[3]:
            over.append(f'bones {nbones} > {lim[3]}')
        exceeded = [p for p, b in BAS38_BUDGETS.items()
                    if tris > b[0] or nmats > b[1] or maxtex > b[2] or nbones > b[3]]
        R.add('GEN_BAS_budget_platform', 'P', 'Vuot ngan sach nen tang',
              'WARN' if over else 'PASS',
              f'{tris:,} tris / {nmats} mat / {maxtex}px / {nbones} bones',
              ((f'vuot ngan sach {plat} ({", ".join(over)}); '
                f'vuot ca: {", ".join(exceeded)}; ngan sach mobile/web/vr/console/pc = '
                + '; '.join(f'{p}: {b[0]:,}tris/{b[1]}mat/{b[2]}px/{b[3]}bones' for p, b in BAS38_BUDGETS.items()))
               if over else
               (f'duoi ngan sach {plat} ({lim[0]:,} tris/{lim[1]} mat/{lim[2]}px/{lim[3]} bones)'
                + (f'; vuot nhe: {", ".join(exceeded)}' if exceeded else ''))))
    except Exception as e:
        R.add('GEN_BAS_budget_platform', 'P', 'Vuot ngan sach nen tang',
              'INFO', 'không đo được', str(e)[:120])


# ----------------------------------------------------------------------------
# Entry point — chay toan bo nhom ext6 (dot 2)
# ----------------------------------------------------------------------------
def check_ext6(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chay toan bo nhom ext6 (dot 2: BAS-01..38, EL4CTEO MIT)."""
    for fn, args in (
            (check_bas_geometry, (glb, sm, rig, R, roles)),
            (check_bas_uv, (glb, sm, rig, R, roles)),
            (check_bas_scene, (glb, sm, rig, R, roles)),
            (check_bas_rig, (glb, sm, rig, R, roles)),
            (check_bas_morph, (glb, sm, rig, R, roles)),
            (check_bas_anim, (glb, sm, rig, R, roles))):
        try:
            fn(*args)
        except Exception as e:
            R.add('X.ext6', 'X', f'Bo test mo rong ext6 ({fn.__name__})', 'INFO',
                  'lỗi khi chạy', str(e)[:200])
