"""Bộ test mở rộng đợt 1 (ext) của Claude Pro — các nhóm mở rộng S1/G1/U1/R1/A1/C1/P1.

NỘI DUNG: nhóm cấu trúc file mở rộng, hình học mở rộng, UV mở rộng, rig mở
rộng, animation mở rộng, tương thích engine, hiệu năng — theo các lần đọc link
share Claude Pro (đợt 1): min/max khối dữ liệu, node rỗng, STEP, ACMR, texel
≥256, weight chéo, gập ngược, lơ lửng, root motion...

CÁCH TỔ CHỨC (như Claude Pro): file này nằm chung thư mục với rigclaude.py /
rigclaude_test.py và được rigclaude_test.py import (guard) + gọi trong run() qua
hàm check_ext() — điểm tổng tính chung qua GROUP_WEIGHTS (mỗi nhóm mới 0,01).
Mỗi check có số đo thật + ngưỡng + chẩn đoán {rule, cause, fix, priority}
trong DIAG_RULES_EXT. Tổng số luật đếm bằng AST (không đếm bằng mắt).

TRÁNH TRÙNG: các mục đã có trong core (R.influences, R.unused_joints, GEN_PT_*)
không đo lại ở đây; S1.step_interp ĐO THẬT tỉ lệ kênh STEP (GEN_PT_STEP_KEY
trong core chỉ là mục tài liệu, chưa có phép đo).
"""
import math
import struct

import numpy as np

import rigclaude as rc

try:
    import rigclaude_test as T
except Exception:  # chạy độc lập: một số check dùng T.* sẽ bỏ qua
    T = None

DIAG_RULES_EXT = [
    dict(prefix='GEN_S1_chunk_json', rule='GEN_S1_chunk_json',
         cause='Chunk JSON quá lớn — file chứa quá nhiều node/material/animation, tải chậm và khó đọc.',
         fix='Gộp node rỗng, giảm số material/clip, tách dữ liệu ra file ngoài nếu cần.', priority='low'),
    dict(prefix='GEN_S1_chunk_bin', rule='GEN_S1_chunk_bin',
         cause='Chunk BIN quá lớn so với tổng dung lượng — dữ liệu đỉnh/keyframe chưa nén.',
         fix='Chạy rigclaude.py optimize (KHR_mesh_quantization + giảm keyframe + nén texture).', priority='medium'),
    dict(prefix='GEN_S1_node_empty', rule='GEN_S1_node_empty',
         cause='Node rỗng THỪA (định nghĩa an toàn): đồng thời không mesh, không skin, không camera, không children, KHÔNG phải joint của bất kỳ skin nào, KHÔNG được kênh animation nào trỏ tới, KHÔNG nằm trong scene.nodes của bất kỳ scene nào, KHÔNG phải skin.skeleton. Xương cuối (vd HeadTop_End, LeftHandIndex4, LeftToe_End) là joint trong skin nên GIỮ LẠI, không tính là node rỗng; node gốc scene (vd Armature) nằm trong scene.nodes nên cũng giữ.',
         fix='Chỉ xoá node thỏa đủ định nghĩa an toàn trên (vd node rác không ai tham chiếu); xương cuối là joint và node gốc scene KHÔNG được xoá. Xoá trong Blender (Outliner → Select → Delete) hoặc dùng rigclaude.py fix_structure (tự bỏ node rỗng thừa + dọn tham chiếu).', priority='low'),
    dict(prefix='GEN_S1_step_interp', rule='GEN_S1_step_interp',
         cause='Kênh animation dùng nội suy STEP (nấc) — chuyển động giật từng nấc thay vì mượt.',
         fix='Đổi interpolation sang LINEAR/CUBICSPLINE cho các kênh bị STEP, hoặc bake lại clip.', priority='medium'),
    dict(prefix='GEN_S1_anim_count', rule='GEN_S1_anim_count',
         cause='File không có clip nào (không chạy được animation) hoặc quá nhiều clip (nặng).',
         fix='Thêm ít nhất 1 clip, hoặc gộp/bỏ clip trùng bằng rigclaude.py optimize --drop-clip <tên>.', priority='medium'),
    dict(prefix='GEN_G1_tri_tiny', rule='GEN_G1_tri_tiny',
         cause='Nhiều tam giác tí hon (< 1 mm²) — tốn đỉnh/draw call mà không thêm chi tiết nhìn thấy.',
         fix='Decimate vùng chi tiết thừa, gộp đỉnh trùng (weld) trước khi export.', priority='low'),
    dict(prefix='GEN_G1_tri_huge', rule='GEN_G1_tri_huge',
         cause='Tam giác khổng lồ chiếm tỉ lệ lớn diện tích mesh — bề mặt bị kéo phẳng, mất chi tiết.',
         fix='Subdivide vùng mặt phẳng lớn, hoặc kiểm tra lại export (scale sai).', priority='low'),
    dict(prefix='GEN_G1_edge_long', rule='GEN_G1_edge_long',
         cause='Cạnh quá dài so với chiều cao nhân vật — mesh bị kéo giãn hoặc có đỉnh lạc.',
         fix='Kiểm tra đỉnh lạc (G2.debris), xoá/gắn lại đỉnh kéo dài.', priority='medium'),
    dict(prefix='GEN_G1_mesh_count', rule='GEN_G1_mesh_count',
         cause='Quá nhiều mesh/primitive — mỗi primitive là 1 draw call, tăng chi phí render.',
         fix='Gộp mesh cùng material, giảm số primitive.', priority='low'),
    dict(prefix='GEN_U1_uv_coverage', rule='GEN_U1_uv_coverage',
         cause='UV chỉ phủ một phần nhỏ không gian texture [0,1]² — lãng phí diện tích texture, texel thực tế thấp.',
         fix='Unwrap lại, scale các đảo UV cho kín texture (pack islands).', priority='medium'),
    dict(prefix='GEN_U1_uv_mirror', rule='GEN_U1_uv_mirror',
         cause='Tam giác UV bị lật (diện tích UV âm) — chỉ có ý nghĩa khi texture có hướng (chữ/logo); mesh nhân vật thường có ~50% tam giác UV lật do 2 tay/2 chân chia sẻ UV đối xứng nên KHÔNG chấm PASS/FAIL, chỉ ghi INFO.',
         fix='Nếu texture có chữ/logo bị ngược thì lật lại UV của vùng đó.', priority='low'),
    dict(prefix='GEN_U1_uv_seams', rule='GEN_U1_uv_seams',
         cause='Nhiều cạnh là đường nối UV (seam) — mesh bị cắt thành nhiều đảo, dễ hở seam khi nén/giảm độ phân giải.',
         fix='Giảm số seam bằng cách unwrap liên tục hơn; seam nên nằm ở chỗ khuất.', priority='low'),
    dict(prefix='GEN_U1_image_npot', rule='GEN_U1_image_npot',
         cause='Texture không phải lũy thừa của 2 (Khronos IMAGE_NPOT_DIMENSIONS) — mất mipmapping trên WebGL1/GPU cũ, texture mờ/răng cưa khi xa.',
         fix='Resize texture về kích thước lũy thừa của 2 (512×512, 1024×1024) khi xuất.', priority='medium'),
    dict(prefix='GEN_U1_tex_missing', rule='GEN_U1_tex_missing',
         cause='Material không có base color texture — bề mặt chỉ có màu phẳng.',
         fix='Gán texture cho material, hoặc xác nhận cố ý dùng màu phẳng.', priority='low'),
    dict(prefix='GEN_R1_weight_cross', rule='GEN_R1_weight_cross',
         cause='Đỉnh ở một bên cơ thể lại chịu ảnh hưởng của xương bên đối diện (weight chéo) — cử động tay/chân kéo theo phía bên kia.',
         fix='Làm lại weight paint: giới hạn mỗi đỉnh chỉ chịu xương cùng bên (trừ vùng giữa thân).', priority='high'),
    dict(prefix='GEN_R1_bind_vs_rest', rule='GEN_R1_bind_vs_rest',
         cause='Ma trận bind khác tư thế nghỉ (bind trượt) — mesh biến dạng ngay ở tư thế nghỉ.',
         fix='Re-bind skin ở tư thế nghỉ hiện tại, hoặc đồng bộ bind pose với rest pose.', priority='high'),
    dict(prefix='GEN_R1_influence_avg', rule='GEN_R1_influence_avg',
         cause='Trung bình số xương/đỉnh quá cao — tốn bộ nhớ GPU và dễ lỗi khi nén.',
         fix='Giới hạn tối đa 4 xương/đỉnh (rigclaude.py fix_weights), prune weight nhỏ.', priority='medium'),
    dict(prefix='GEN_R1_bone_len_zero', rule='GEN_R1_bone_len_zero',
         cause='Xương có độ dài ≈ 0 — xương suy biến, gây lỗi chia cho 0 khi tính hướng xương.',
         fix='Xoá xương suy biến hoặc kéo dài xương tới vị trí khớp con.', priority='high'),
    dict(prefix='GEN_A1_key_density', rule='GEN_A1_key_density',
         cause='Mật độ key quá thưa (< 5 key/giây) — chuyển động mất chi tiết; hoặc quá dày (> 120 key/giây) — file nặng vô ích.',
         fix='Bake lại clip ở 30 fps, hoặc giảm key bằng rigclaude.py optimize.', priority='low'),
    dict(prefix='GEN_A1_track_coverage', rule='GEN_A1_track_coverage',
         cause='Clip chỉ animate một phần nhỏ số xương — các khớp còn lại đứng im trong clip.',
         fix='Kiểm tra clip có bị mất kênh khi export không; bake đủ xương cần thiết.', priority='medium'),
    dict(prefix='GEN_A1_interp_mix', rule='GEN_A1_interp_mix',
         cause='Clip trộn nhiều kiểu nội suy (LINEAR + CUBICSPLINE + STEP) — khó dự đoán chuyển động.',
         fix='Thống nhất 1 kiểu nội suy cho cả clip.', priority='low'),
    dict(prefix='GEN_A1_dup_keys', rule='GEN_A1_dup_keys',
         cause='Key trùng thời gian trong cùng sampler — key thừa, có thể gây lỗi nội suy.',
         fix='Xoá key trùng (dedupe) khi export hoặc bằng rigclaude.py fix_animation.', priority='low'),
    dict(prefix='GEN_C1_gltf_version', rule='GEN_C1_gltf_version',
         cause='Phiên bản glTF không phải 2.0 — engine hiện đại có thể không đọc được.',
         fix='Export lại theo glTF 2.0.', priority='high'),
    dict(prefix='GEN_C1_extensions', rule='GEN_C1_extensions',
         cause='File dùng extension lạ/chưa hỗ trợ rộng rãi — engine khác có thể bỏ qua dữ liệu.',
         fix='Chỉ dùng extension phổ biến (KHR_mesh_quantization, KHR_materials_*), bỏ extension lạ.', priority='low'),
    dict(prefix='GEN_C1_morph', rule='GEN_C1_morph',
         cause='Morph target (blend shape) có mặt — một số engine/game không hỗ trợ hoặc tốn bộ nhớ.',
         fix='Xác nhận engine đích hỗ trợ morph; nếu không thì bake morph thành mesh tĩnh.', priority='low'),
    dict(prefix='GEN_C1_skin_joints', rule='GEN_C1_skin_joints',
         cause='Số xương trong skin vượt giới hạn engine (thường 128–256 xương/skin).',
         fix='Tách skin thành nhiều mesh, hoặc giảm số xương.', priority='high'),
    dict(prefix='GEN_C1_material_count', rule='GEN_C1_material_count',
         cause='Quá nhiều material — tăng draw call và bộ nhớ texture.',
         fix='Gộp material dùng chung texture/atlas.', priority='low'),
    dict(prefix='GEN_P1_draw_calls', rule='GEN_P1_draw_calls',
         cause='Số primitive (draw call) quá nhiều — chi phí render tăng theo từng draw call.',
         fix='Gộp mesh cùng material, giảm primitive.', priority='medium'),
    dict(prefix='GEN_P1_anim_bytes', rule='GEN_P1_anim_bytes',
         cause='Dữ liệu animation chiếm tỉ lệ lớn dung lượng file — keyframe chưa giảm.',
         fix='Giảm keyframe bằng rigclaude.py optimize (lệch chuyển động tối đa 0,19% chiều cao).', priority='medium'),
    dict(prefix='GEN_P1_image_bytes', rule='GEN_P1_image_bytes',
         cause='Texture chiếm tỉ lệ lớn dung lượng file — texture chưa nén/downscale.',
         fix='Downscale texture về 512 (rigclaude.py optimize --tex 512), nén JPEG/WebP.', priority='medium'),
    dict(prefix='GEN_P1_verts_per_draw', rule='GEN_P1_verts_per_draw',
         cause='Trung bình đỉnh/draw call quá thấp — nhiều draw call cho ít đỉnh, lãng phí.',
         fix='Gộp các primitive nhỏ cùng material.', priority='low'),
]


def _chunk_sizes(glb):
    """Kích thước chunk JSON / BIN (byte) đọc trực tiếp từ header file."""
    try:
        raw = open(glb.path, 'rb').read()
        jlen = struct.unpack('<I', raw[12:16])[0]
        blen = struct.unpack('<I', raw[20 + jlen:24 + jlen])[0] if len(raw) > 24 + jlen else 0
        return jlen, blen
    except Exception:
        return len(rc.json.dumps(glb.g)), len(glb.bin)



def _kh_u1_npot(glb, R):
    """Texture không phải lũy thừa của 2 (Khronos IMAGE_NPOT_DIMENSIONS).
    ĐÍNH CHÍNH: mã này được khai báo trong errors.dart nhưng bản validator này
    KHÔNG phát ra ở đâu (grep 0 lần dùng) — luật làm theo ý nghĩa ghi trong tên
    mã. Mức validator là Information, nhưng bộ này chấm WARN vì NPOT làm mất
    mipmapping trên WebGL1/GPU cũ — user chạy trên điện thoại nên vẫn đáng báo.
    Đặt ở U1 (nhóm UV/texture của ext) vì nhóm U local là Position/đơn vị."""
    import base64
    g = glb.g
    npot = 0; total = 0; unread = 0; ex = ''
    for i, im in enumerate(g.get('images', [])):
        buf = None
        if 'bufferView' in im:
            bvs = g.get('bufferViews', [])
            if im['bufferView'] < len(bvs):
                bv = bvs[im['bufferView']]
                off = bv.get('byteOffset', 0)
                buf = glb.bin[off:off + bv['byteLength']]
            else:
                unread += 1; continue
        elif 'uri' in im:
            uri = im['uri']
            if uri.startswith('data:'):
                try:
                    buf = base64.b64decode(uri.split(',', 1)[1])
                except Exception:
                    buf = None
            else:
                unread += 1; continue
        if buf is None:
            unread += 1; continue
        total += 1
        sz = rc.image_px_size(buf)
        if sz is None:
            continue
        w, h = sz
        if w <= 0 or h <= 0 or (w & (w - 1)) != 0 or (h & (h - 1)) != 0:
            npot += 1
            if not ex:
                ex = f"image {i} '{im.get('name', '')}' {w}x{h}"
    R.add('GEN_U1_image_npot', 'U1', 'Texture không phải lũy thừa của 2 (Khronos IMAGE_NPOT_DIMENSIONS)',
          'WARN' if npot else 'PASS', f'{npot}/{total} ảnh',
          (f'vd {ex} — NPOT làm mất mipmapping trên WebGL1/GPU cũ; nên resize về 512/1024 (validator ghi mức Information, bộ này chấm WARN vì user chạy trên điện thoại)' if npot else 'mọi texture đều có kích thước lũy thừa của 2' + (f'; {unread} ảnh URI ngoài không đọc được' if unread else '')))


def check_struct_ext(glb, sm, rig, R, roles):
    g = glb.g
    jlen, blen = _chunk_sizes(glb)
    R.grade('GEN_S1_chunk_json', 'S1', 'Kích thước chunk JSON', jlen,
            256 * 1024, 1024 * 1024, '{:.0f} B',
            detail='Chunk JSON chứa cây node/material/animation — càng lớn càng chậm tải')
    R.grade('GEN_S1_chunk_bin', 'S1', 'Kích thước chunk BIN', blen,
            2 * 1024 * 1024, 8 * 1024 * 1024, '{:.0f} B',
            detail='Chunk BIN chứa đỉnh/keyframe/texture — chạy optimize để nén')
    # Node rỗng THỪA — định nghĩa AN TOÀN (đồng thời tất cả):
    #   không mesh/skin/camera, không children, KHÔNG phải joint của bất kỳ
    #   skin nào, KHÔNG được kênh animation nào trỏ tới, KHÔNG nằm trong
    #   scene.nodes của bất kỳ scene nào, KHÔNG phải skin.skeleton.
    # Xương cuối (vd HeadTop_End, LeftHandIndex4, LeftToe_End) LÀ joint trong
    # skin nên GIỮ LẠI, không tính là node rỗng; node gốc scene (vd Armature)
    # nằm trong scene.nodes nên cũng giữ. Chỉ node rác không ai tham chiếu
    # mới bị gắn cờ — xóa node này không hỏng skin/clip/scene.
    nodes = g.get('nodes', [])
    joint = set()
    skeleton = set()
    for sk in g.get('skins', []):
        joint.update(sk.get('joints', []))
        if sk.get('skeleton') is not None:
            skeleton.add(sk['skeleton'])
    anim_target = set()
    for an in g.get('animations', []):
        for ch in an.get('channels', []):
            nd = ch.get('target', {}).get('node')
            if nd is not None:
                anim_target.add(nd)
    scene_nodes = set()
    for sc in g.get('scenes', []):
        scene_nodes.update(sc.get('nodes', []))
    empty = [i for i, nd in enumerate(nodes)
             if 'mesh' not in nd and 'skin' not in nd and 'camera' not in nd
             and not nd.get('children') and i not in joint and i not in anim_target
             and i not in scene_nodes and i not in skeleton]
    R.add('GEN_S1_node_empty', 'S1', 'Node rỗng thừa (an toàn: không mesh/skin/camera/con, không phải joint, không ai trỏ tới)', 'PASS' if not empty else 'WARN',
          f'{len(empty)} node', (', '.join(g['nodes'][i].get('name', f'node{i}') for i in empty[:6]) if empty
                                 else 'không có node rỗng thừa — xương cuối là joint trong skin được giữ lại, node gốc scene được giữ lại'))
    # nội suy STEP
    nch = nstep = 0
    for an in g.get('animations', []):
        for ch in an.get('channels', []):
            nch += 1
            smp = an['samplers'][ch['sampler']]
            if smp.get('interpolation', 'LINEAR') == 'STEP':
                nstep += 1
    frac = nstep / nch if nch else 0.0
    R.grade('GEN_S1_step_interp', 'S1', 'Tỉ lệ kênh animation STEP', frac,
            0.10, 0.30, '{:.1%}',
            detail=f'{nstep}/{nch} kênh dùng nội suy STEP (nấc)')
    nclip = len(g.get('animations', []))
    R.add('GEN_S1_anim_count', 'S1', 'Số clip animation', 'PASS' if 0 < nclip <= 100 else 'WARN',
          f'{nclip} clip', 'File không có clip thì không chạy được animation')


def check_geom_ext(glb, sm, rig, R, roles):
    H = sm.height; P = sm.P; F = sm.F
    a = P[F[:, 1]] - P[F[:, 0]]; b = P[F[:, 2]] - P[F[:, 0]]
    area = np.linalg.norm(np.cross(a, b), axis=1) / 2
    tot = float(area.sum())
    tiny = float((area < 1e-6).sum()) / max(len(area), 1)  # < 1 mm²
    R.grade('GEN_G1_tri_tiny', 'G1', 'Tỉ lệ tam giác tí hon (< 1 mm²)', tiny,
            0.05, 0.20, '{:.1%}', detail='Tam giác tí hon tốn đỉnh mà không thêm chi tiết')
    big = float(area.max() / tot) if tot > 0 else 0.0
    R.grade('GEN_G1_tri_huge', 'G1', 'Tam giác lớn nhất / tổng diện tích', big,
            0.10, 0.25, '{:.1%}', detail='Tam giác khổng lồ làm bề mặt bị kéo phẳng')
    elen = np.linalg.norm(np.concatenate([P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 1]],
                                         P[F[:, 0]] - P[F[:, 2]]]), axis=1)
    elmax = float(elen.max() / H) if len(elen) else 0.0
    R.grade('GEN_G1_edge_long', 'G1', 'Cạnh dài nhất / chiều cao', elmax,
            0.30, 0.60, '{:.2f}×H', detail='Cạnh quá dài thường là đỉnh lạc hoặc mesh bị kéo giãn')
    nprim = sum(len(m.get('primitives', [])) for m in glb.g.get('meshes', []))
    R.grade('GEN_G1_mesh_count', 'G1', 'Số mesh/primitive (draw call hình học)', nprim,
            20, 50, '{:.0f}', detail='Mỗi primitive là 1 draw call')


def check_uv_ext(glb, sm, rig, R, roles):
    g = glb.g
    # phủ UV: raster hoá UV lên lưới 64×64, đếm ô có tam giác
    cov = None; mirror = 0.0; seam_frac = 0.0
    tot_tri = 0
    # đếm tích luỹ đúng thứ tự prim (sm.F ghép theo thứ tự prim)
    grid = np.zeros((64, 64), bool)
    tri_off = 0; mir = 0; ttri = 0
    for (mi, pi, off, n) in sm.prims:
        # FIX đa-primitive: 'indices' là khóa của primitive, KHÔNG phải của
        # attributes — 'indices' in at luôn False nên ntri rơi về n//3,
        # tri_off lệch, Fl âm → IndexError ở prim sau (như check_geometry).
        p = g['meshes'][mi]['primitives'][pi]
        at = p['attributes']
        if 'indices' in p:
            ntri = len(glb.acc(p['indices']).ravel()) // 3
        else:
            ntri = n // 3
        if 'TEXCOORD_0' in at:
            uv = glb.acc(at['TEXCOORD_0']).astype(float)
            Fp = sm.F[tri_off:tri_off + ntri]
            Fl = Fp - off
            u0, u1, u2 = uv[Fl[:, 0]], uv[Fl[:, 1]], uv[Fl[:, 2]]
            signed = (u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) - (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0])
            mir += int((signed < -1e-12).sum()); ttri += len(signed)
            # raster: điểm giữa mỗi tam giác
            mid = (u0 + u1 + u2) / 3
            cx = np.clip((mid[:, 0] * 64).astype(int), 0, 63)
            cy = np.clip((mid[:, 1] * 64).astype(int), 0, 63)
            grid[cy, cx] = True
        tri_off += ntri
    cov = float(grid.mean()) if ttri else None
    if cov is not None:
        R.grade('GEN_U1_uv_coverage', 'U1', 'Độ phủ UV trên texture [0,1]² (lưới 64×64)', cov,
                0.30, 0.10, '{:.1%}', higher_bad=False,
                detail='UV phủ ít → lãng phí diện tích texture, texel thực tế thấp')
    else:
        R.add('GEN_U1_uv_coverage', 'U1', 'Độ phủ UV trên texture [0,1]²', 'INFO', 'không có UV', '')
    mirror = mir / ttri if ttri else 0.0
    # UV lật KHÔNG chấm PASS/FAIL: mesh nhân vật thường có ~50% tam giác UV lật
    # (2 tay/2 chân chia sẻ UV đối xứng) — chỉ có ý nghĩa khi texture có hướng
    # (chữ/logo). Ghi INFO để tham khảo.
    R.add('GEN_U1_uv_mirror', 'U1', 'Tỉ lệ tam giác UV bị lật (diện tích UV âm)', 'INFO',
          f'{mirror:.1%}', 'UV lật là bình thường với bộ phận đối xứng; chỉ quan trọng khi texture có hướng (chữ/logo)')
    # seam: cạnh hàn chung 2 tam giác nhưng UV khác nhau
    Fw = sm.Fw
    he = {}
    seam = 0; tot_e = 0
    # đếm cạnh chung qua sm.Ew/Ecount: cạnh có 2 mặt và UV khác nhau ở 2 mặt
    # (dùng UV của đỉnh hàn — so UV 2 đầu cạnh trong 2 tam giác kề)
    uv_all = []
    for (mi, pi, off, n) in sm.prims:
        at = g['meshes'][mi]['primitives'][pi]['attributes']
        if 'TEXCOORD_0' in at:
            uv_all.append((off, glb.acc(at['TEXCOORD_0']).astype(float)))
    if uv_all and len(sm.Ew):
        # map đỉnh hàn -> (uv của đỉnh thô đầu tiên gặp)
        # cạnh hàn (u,v): tìm 2 tam giác kề qua Fw và so UV tại u,v
        from collections import defaultdict
        edge_tris = defaultdict(list)
        for ti, tri in enumerate(Fw):
            for e in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                edge_tris[tuple(sorted(e))].append(ti)
        # UV theo chỉ số hàn: lấy từ đỉnh thô bất kỳ có cùng vị trí hàn
        # (sm.F và sm.Fw cùng thứ tự hàng)
        uv_raw = np.zeros((len(sm.P), 2)); has_uv = np.zeros(len(sm.P), bool)
        for (off, uv) in uv_all:
            uv_raw[off:off + len(uv)] = uv; has_uv[off:off + len(uv)] = True
        # so sánh: cạnh hàn (u,v) là seam nếu 2 tam giác kề cho UV khác nhau tại u hoặc v
        # (lấy UV của tam giác kề qua chỉ số đỉnh thô trong tam giác đó)
        # Cần map tam giác hàn -> tam giác thô: sm.F và sm.Fw cùng thứ tự hàng
        for (u, v), tis in edge_tris.items():
            if len(tis) != 2:
                continue
            tot_e += 1
            uvs = []
            for ti in tis:
                tri_raw = sm.F[ti]
                # đỉnh thô trong tam giác này ứng với u/v (qua vị trí hàn)
                # tìm vị trí của u trong tri hàn, lấy đỉnh thô tương ứng
                tri_w = Fw[ti]
                iu = int(np.where(tri_w == u)[0][0]) if u in tri_w else -1
                iv = int(np.where(tri_w == v)[0][0]) if v in tri_w else -1
                if iu < 0 or iv < 0:
                    uvs.append(None); continue
                ru, rv = tri_raw[iu], tri_raw[iv]
                if has_uv[ru] and has_uv[rv]:
                    uvs.append((uv_raw[ru], uv_raw[rv]))
                else:
                    uvs.append(None)
            if len(uvs) == 2 and uvs[0] is not None and uvs[1] is not None:
                if (np.abs(uvs[0][0] - uvs[1][0]).max() > 1e-4 or
                        np.abs(uvs[0][1] - uvs[1][1]).max() > 1e-4):
                    seam += 1
    seam_frac = seam / tot_e if tot_e else 0.0
    R.add('GEN_U1_uv_seams', 'U1', 'Tỉ lệ cạnh là đường nối UV (seam)', 'INFO' if seam_frac < 0.4 else 'WARN',
          f'{seam_frac:.1%}', f'{seam} / {tot_e} cạnh chung 2 mặt')
    nomat = 0; nmat = 0
    for m in g.get('materials', []):
        nmat += 1
        if 'baseColorTexture' not in m.get('pbrMetallicRoughness', {}):
            nomat += 1
    R.add('GEN_U1_tex_missing', 'U1', 'Material không có base color texture', 'PASS' if nomat == 0 else 'INFO',
          f'{nomat}/{nmat} material', 'Màu phẳng có thể là cố ý')
    # --- Khronos glTF-Validator: IMAGE_NPOT_DIMENSIONS ---
    _kh_u1_npot(glb, R)


def check_rig_ext(glb, sm, rig, R, roles):
    g = glb.g
    # weight chéo: đỉnh ở 1 bên thân (x so với mặt phẳng giữa qua Hips) nhưng
    # xương ảnh hưởng mạnh nhất lại ở bên đối diện
    try:
        W = sm.dense(len(rig.joints))  # (nV, nJ)
        dom = np.argmax(W, axis=1)
        domw = np.max(W, axis=1)
        mid = float(np.median(sm.P[:, 0]))
        # phía của xương: theo tên (Left/Right, _L/_R, .L/.R)
        def side(name):
            n = name.lower()
            if any(s in n for s in ('left', '_l', '.l', ' l', '_left')):
                return -1
            if any(s in n for s in ('right', '_r', '.r', ' r', '_right')):
                return 1
            return 0
        bs = np.array([side(nm) for nm in rig.names])
        # phía trái/phải của cơ thể theo trục X PHẢI đo bằng thực nghiệm (quy ước
        # trục khác nhau theo file): xương trái nằm ở +X hay −X? (fix4: trái ở +X).
        lx = np.median(sm.P[(bs[dom] == -1) & (domw > 0.5), 0]) if ((bs[dom] == -1) & (domw > 0.5)).any() else 0.0
        rx = np.median(sm.P[(bs[dom] == 1) & (domw > 0.5), 0]) if ((bs[dom] == 1) & (domw > 0.5)).any() else 0.0
        s = 1.0 if lx > rx else -1.0  # s=+1: bên trái cơ thể ở +X
        rel = (sm.P[:, 0] - mid) * s  # >0 = bên trái cơ thể
        vside = np.where(rel > 0.02 * sm.height, -1,
                         np.where(rel < -0.02 * sm.height, 1, 0))
        cross = (bs[dom] != 0) & (vside != 0) & (bs[dom] != vside) & (domw > 0.5)
        frac = float(cross.sum() / max(len(sm.P), 1))
        R.grade('GEN_R1_weight_cross', 'R1', 'Tỉ lệ đỉnh chịu weight chéo (xương bên đối diện)', frac,
                0.01, 0.05, '{:.1%}', detail='Weight chéo làm cử động 1 bên kéo theo bên kia')
    except Exception as e:
        R.add('GEN_R1_weight_cross', 'R1', 'Tỉ lệ đỉnh chịu weight chéo', 'INFO', 'không đo được', str(e)[:120])
    # bind vs rest: vị trí khớp lúc bind (rig.bind) so với tư thế nghỉ (joint_world rỗng)
    try:
        if T is not None:
            W0 = T.joint_world(rig, {})
            diffs = []
            for k in range(len(rig.joints)):
                bp = rig.bind[k][:3, 3]
                rp = W0[k][:3, 3]
                diffs.append(float(np.linalg.norm(bp - rp)))
            worst = max(diffs) if diffs else 0.0
            R.grade('GEN_R1_bind_vs_rest', 'R1', 'Lệch bind vs rest lớn nhất (mm)', worst * 1000,
                    5, 20, '{:.1f} mm',
                    detail='Bind khác rest → mesh biến dạng ngay ở tư thế nghỉ')
        else:
            R.add('GEN_R1_bind_vs_rest', 'R1', 'Lệch bind vs rest', 'INFO', 'không có rigclaude_test', '')
    except Exception as e:
        R.add('GEN_R1_bind_vs_rest', 'R1', 'Lệch bind vs rest', 'INFO', 'không đo được', str(e)[:120])
    # trung bình số xương/đỉnh
    try:
        W = sm.dense(len(rig.joints))
        nz = (W > 1e-4).sum(axis=1)
        R.grade('GEN_R1_influence_avg', 'R1', 'Trung bình số xương ảnh hưởng / đỉnh', float(nz.mean()),
                3.0, 4.0, '{:.2f}', detail='Tối đa 4 xương/đỉnh là giới hạn GPU phổ biến')
    except Exception as e:
        R.add('GEN_R1_influence_avg', 'R1', 'Trung bình số xương ảnh hưởng / đỉnh', 'INFO', 'không đo được', str(e)[:120])
    # xương độ dài ≈ 0
    try:
        W0 = T.joint_world(rig, {}) if T is not None else None
        zero = 0
        if W0 is not None:
            for k in range(len(rig.joints)):
                p = rig.jparent[k]
                if p >= 0:
                    if float(np.linalg.norm(W0[k][:3, 3] - W0[p][:3, 3])) < 1e-6:
                        zero += 1
        R.add('GEN_R1_bone_len_zero', 'R1', 'Xương có độ dài ≈ 0', 'PASS' if zero == 0 else 'FAIL',
              f'{zero} xương', 'Xương suy biến gây lỗi chia cho 0 khi tính hướng')
    except Exception as e:
        R.add('GEN_R1_bone_len_zero', 'R1', 'Xương có độ dài ≈ 0', 'INFO', 'không đo được', str(e)[:120])


def check_anim_ext(glb, sm, rig, R, roles):
    g = glb.g
    # mật độ key + phủ track + trộn nội suy + key trùng
    tot_keys = 0; tot_dur = 0.0; nch = 0
    cov_min = 1.0; interps = set(); dup = 0
    nJ = len(rig.joints)
    for an in g.get('animations', []):
        dur = rig.duration(an)
        tot_dur += dur
        joints_animated = set()
        for ch in an.get('channels', []):
            nch += 1
            smp = an['samplers'][ch['sampler']]
            interps.add(smp.get('interpolation', 'LINEAR'))
            t = glb.acc(smp['input']).ravel()
            tot_keys += len(t)
            if len(t) > 1 and np.any(np.diff(t.astype(float)) <= 1e-9):
                dup += int((np.diff(t.astype(float)) <= 1e-9).sum())
            joints_animated.add(ch['target']['node'])
        if nJ:
            cov_min = min(cov_min, len(joints_animated) / nJ)
    # mật độ key: TRUNG VỊ key/giây TRÊN TỪNG SAMPLER (không phải tổng key / tổng
    # thời gian — tổng đếm cả trăm kênh nên luôn ra hàng nghìn key/giây).
    rates = []
    for an in g.get('animations', []):
        dur = rig.duration(an)
        if dur <= 0:
            continue
        for smp in an.get('samplers', []):
            t = glb.acc(smp['input']).ravel()
            rates.append(len(t) / dur)
    dens = float(np.median(rates)) if rates else 0.0
    # kiểm 2 phía: quá thưa mất chi tiết, quá dày nặng file
    st = 'FAIL' if dens < 2 or dens > 120 else 'WARN' if dens < 5 or dens > 60 else 'PASS'
    R.add('GEN_A1_key_density', 'A1', 'Mật độ key trung vị (key/giây/sampler)', st, f'{dens:.1f}',
          f'{len(rates)} sampler — quá thưa (<5) mất chi tiết, quá dày (>120) nặng file')
    R.grade('GEN_A1_track_coverage', 'A1', 'Tỉ lệ xương có kênh animation (clip ít nhất)', cov_min,
            0.50, 0.20, '{:.1%}', higher_bad=False,
            detail='Clip chỉ animate 1 phần xương → các khớp còn lại đứng im')
    R.add('GEN_A1_interp_mix', 'A1', 'Số kiểu nội suy khác nhau trong file', 'PASS' if len(interps) <= 1 else 'INFO',
          f'{len(interps)} kiểu', ', '.join(sorted(interps)))
    R.add('GEN_A1_dup_keys', 'A1', 'Key trùng thời gian trong sampler', 'PASS' if dup == 0 else 'WARN',
          f'{dup} key trùng', 'Key thừa có thể gây lỗi nội suy')


def check_compat_ext(glb, sm, rig, R, roles):
    g = glb.g
    ver = g.get('asset', {}).get('version', '?')
    R.add('GEN_C1_gltf_version', 'C1', 'Phiên bản glTF', 'PASS' if str(ver) == '2.0' else 'FAIL',
          f'glTF {ver}', 'Engine hiện đại yêu cầu glTF 2.0')
    used = set(g.get('extensionsUsed', [])); req = set(g.get('extensionsRequired', []))
    known = {'KHR_mesh_quantization', 'KHR_materials_unlit', 'KHR_materials_pbrSpecularGlossiness',
             'KHR_texture_transform', 'KHR_draco_mesh_compression', 'EXT_mesh_gpu_instancing',
             'KHR_materials_emissive_strength', 'KHR_materials_ior', 'KHR_materials_transmission'}
    strange = sorted((used | req) - known)
    R.add('GEN_C1_extensions', 'C1', 'Extension lạ (ngoài danh sách phổ biến)', 'PASS' if not strange else 'INFO',
          f'{len(strange)} extension', ', '.join(strange[:6]))
    nmorph = 0
    for m in g.get('meshes', []):
        for p in m.get('primitives', []):
            nmorph += len(p.get('targets', []))
    R.add('GEN_C1_morph', 'C1', 'Morph target (blend shape)', 'INFO', f'{nmorph} target',
          'Một số engine/game không hỗ trợ morph')
    nj = 0
    for sk in g.get('skins', []):
        nj = max(nj, len(sk.get('joints', [])))
    R.grade('GEN_C1_skin_joints', 'C1', 'Số xương trong 1 skin (tối đa)', nj,
            128, 256, '{:.0f}', detail='Vượt giới hạn xương/skin của engine')
    R.add('GEN_C1_material_count', 'C1', 'Số material', 'PASS' if len(g.get('materials', [])) <= 8 else 'INFO',
          f"{len(g.get('materials', []))} material", 'Nhiều material tăng draw call')


def check_perf_ext(glb, sm, rig, R, roles):
    g = glb.g
    nprim = sum(len(m.get('primitives', [])) for m in g.get('meshes', []))
    R.grade('GEN_P1_draw_calls', 'P1', 'Số primitive (draw call)', nprim,
            20, 50, '{:.0f}', detail='Mỗi primitive là 1 draw call')
    # byte animation: tổng byteLength của accessor input/output của animation
    anim_bytes = 0
    for an in g.get('animations', []):
        for smp in an.get('samplers', []):
            for k in ('input', 'output'):
                ai = smp.get(k)
                if ai is not None and ai < len(g.get('accessors', [])):
                    bv = g['accessors'][ai].get('bufferView')
                    if bv is not None and bv < len(g.get('bufferViews', [])):
                        anim_bytes += g['bufferViews'][bv].get('byteLength', 0)
    fsize = 0
    try:
        import os
        fsize = os.path.getsize(glb.path)
    except Exception:
        fsize = len(glb.bin)
    frac = anim_bytes / fsize if fsize else 0.0
    R.grade('GEN_P1_anim_bytes', 'P1', 'Tỉ lệ dung lượng animation / file', frac,
            0.30, 0.60, '{:.1%}', detail=f'{anim_bytes / 1024:.0f} KB dữ liệu animation')
    img_bytes = 0
    for im in g.get('images', []):
        bv = im.get('bufferView')
        if bv is not None and bv < len(g.get('bufferViews', [])):
            img_bytes += g['bufferViews'][bv].get('byteLength', 0)
    ifrac = img_bytes / fsize if fsize else 0.0
    R.grade('GEN_P1_image_bytes', 'P1', 'Tỉ lệ dung lượng texture / file', ifrac,
            0.50, 0.80, '{:.1%}', detail=f'{img_bytes / 1024:.0f} KB texture')
    vpd = len(sm.P) / nprim if nprim else 0.0
    R.add('GEN_P1_verts_per_draw', 'P1', 'Trung bình đỉnh / draw call', 'PASS' if vpd >= 500 else 'INFO',
          f'{vpd:.0f} đỉnh', 'Nhiều draw call cho ít đỉnh là lãng phí')


def check_ext(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chạy toàn bộ nhóm ext1 (S1/G1/U1/R1/A1/C1/P1)."""
    check_struct_ext(glb, sm, rig, R, roles)
    check_geom_ext(glb, sm, rig, R, roles)
    check_uv_ext(glb, sm, rig, R, roles)
    check_rig_ext(glb, sm, rig, R, roles)
    check_anim_ext(glb, sm, rig, R, roles)
    check_compat_ext(glb, sm, rig, R, roles)
    check_perf_ext(glb, sm, rig, R, roles)
