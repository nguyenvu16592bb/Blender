#!/usr/bin/env python3
# BAN PATCHED (ban chinh trong repo) — sua PASS gia khi thieu Pillow/matplotlib:
# P.texmem/P.npot bao INFO 'bo qua' thay vi PASS 0 MB; thieu matplotlib thi WARN
# thay vi mat lang anh minh hoa. Chi tiet: docs/RIGCLAUDE-TEST-GUIDE.md.
"""
rigclaude_test.py — bộ test mở rộng cho nhân vật đã rig (GLB).

Kiểm tra 5 nhóm, mỗi mục trả PASS / WARN / FAIL / INFO kèm số đo:
  S  Cấu trúc glTF   (mô phỏng các mã lỗi của Khronos glTF-Validator)
  G  Hình học        (tam giác suy biến, non-manifold, lỗ hở, lật mặt, normal, UV, tỉ lệ, gốc toạ độ)
  R  Rig / skin      (vai trò xương humanoid, đối xứng L/R, weight, seam, gán nhầm, bind pose)
  A  Animation       (khe seam, kéo giãn, lật tam giác, xuyên đất, trượt chân, gối/khuỷu gập ngược,
                      tay/chân xuyên thân, giật (pop), xương co giãn, quaternion, loop, trôi gốc)
  P  Hiệu năng       (dung lượng, tam giác, draw call, bộ nhớ texture, số xương)

  python rigclaude_test.py boss.glb [khac.glb ...] [--html report.html] [--json report.json] [--fps 15]

Cần rigclaude.py nằm cùng thư mục. matplotlib (tuỳ chọn) để chèn ảnh frame lỗi nặng nhất.
"""
import argparse, base64, io, json, math, os, re, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigclaude as rc

STATUS_ORDER = {'FAIL': 0, 'WARN': 1, 'INFO': 2, 'PASS': 3}

# ----------------------------------------------------------------------------
# Ngưỡng (có thể chỉnh). H = chiều cao nhân vật.
# ----------------------------------------------------------------------------
TH = dict(
    seam_gap_warn=0.0005, seam_gap_fail=0.005,          # khe seam / H
    # hiệu chuẩn: ống trụ weight lý tưởng gập 90° đã có ~2–3% diện tích giãn và ~1.5–2% lật (giới hạn của LBS)
    strain_area_warn=0.03, strain_area_fail=0.08,       # % diện tích bị giãn >2x hoặc co <0.5x
    flip_area_warn=0.01, flip_area_fail=0.03,           # % diện tích tam giác bị lật
    ground_warn=0.02, ground_fail=0.05,                 # xuyên xuống đất / H
    slide_warn=0.03, slide_fail=0.08,                   # trượt chân khi đứng yên / H
    hyper_warn=10, hyper_fail=25,                       # gối/khuỷu gập ngược (độ)
    pen_warn=0.03, pen_fail=0.10,                       # % đỉnh của chi nằm sâu >1%H trong thân (so với tư thế nghỉ)
    pop_warn=25, pop_fail=60,                           # thay đổi vận tốc góc (độ/frame) ở 30 fps
    bone_len_warn=0.02, bone_len_fail=0.10,             # xương co/giãn chiều dài
    loop_warn=0.005, loop_fail=0.02,                    # lệch tư thế đầu/cuối / H
    drift_warn=0.02, drift_fail=0.10,                   # trôi gốc trong loop tại chỗ / H
)
# Giới hạn xoay hợp lý (độ) so với tư thế nghỉ, theo vai trò xương — dùng để giải thích vùng giãn/lật
ROM = dict(spine=45, chest=45, neck=60, head=70, shoulder=30, upperarm=150, lowerarm=145, hand=80,
           upperleg=120, lowerleg=140, foot=60, toe=45, tail=90, jaw=40)
LOOP_RE = re.compile(r'idle|run|walk|loop|cycle|fly|swim|jog|sprint|breath', re.I)
LOCO_RE = re.compile(r'run|walk|jog|sprint|move|strafe|crawl', re.I)


class Report:
    def __init__(self, path):
        self.path = path; self.items = []; self.clips = []; self.images = []; self.meta = {}

    def add(self, cid, group, name, status, value='', detail='', clip=None):
        self.items.append(dict(id=cid, group=group, name=name, status=status, value=value, detail=detail, clip=clip))

    def grade(self, cid, group, name, v, warn, fail, fmt='{:.3g}', detail='', clip=None, higher_bad=True):
        bad = (lambda a, b: a > b) if higher_bad else (lambda a, b: a < b)
        st = 'FAIL' if bad(v, fail) else 'WARN' if bad(v, warn) else 'PASS'
        self.add(cid, group, name, st, fmt.format(v), detail, clip)
        return st

    def score(self):
        """Tỉ lệ đạt: (PASS + ½·WARN) / (PASS + WARN + 2·FAIL) × 100. INFO không tính."""
        f = sum(i['status'] == 'FAIL' for i in self.items); w = sum(i['status'] == 'WARN' for i in self.items)
        p = sum(i['status'] == 'PASS' for i in self.items)
        return round(100 * (p + 0.5 * w) / max(1, p + w + 2 * f)), f, w

    def to_json(self):
        s, f, w = self.score()
        return dict(file=os.path.basename(self.path), score=s, fails=f, warns=w, meta=self.meta,
                    items=self.items, clips=self.clips)


# ----------------------------------------------------------------------------
# Nhận diện vai trò xương (Mixamo, Unreal, Unity, Rigify, Blender, Tripo/Meshy…)
# ----------------------------------------------------------------------------
from rigclaude import ROLE_PATTERNS, side_of, role_of, map_roles  # noqa: E402


# ----------------------------------------------------------------------------
# Hình học phụ trợ
# ----------------------------------------------------------------------------
def seg_seg_dist(p1, q1, p2, q2):
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    if a < 1e-12 and e < 1e-12: return np.linalg.norm(r)
    if a < 1e-12: s, t = 0.0, np.clip(f / e, 0, 1)
    else:
        c = d1 @ r
        if e < 1e-12: t, s = 0.0, np.clip(-c / a, 0, 1)
        else:
            b = d1 @ d2; den = a * e - b * b
            s = np.clip((b * f - c * e) / den, 0, 1) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0: t, s = 0.0, np.clip(-c / a, 0, 1)
            elif t > 1: t, s = 1.0, np.clip((b - c) / a, 0, 1)
    return np.linalg.norm((p1 + d1 * s) - (p2 + d2 * t))


def qangle(a, b):
    return 2 * math.degrees(math.acos(min(1.0, abs(float(np.dot(a, b))))))


def mat2quat(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2; return np.array([(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4])
    i = int(np.argmax(np.diag(R)))
    if i == 0:
        s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        return np.array([s / 4, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s, (R[2, 1] - R[1, 2]) / s])
    if i == 1:
        s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        return np.array([(R[0, 1] + R[1, 0]) / s, s / 4, (R[1, 2] + R[2, 1]) / s, (R[0, 2] - R[2, 0]) / s])
    s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
    return np.array([(R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, s / 4, (R[1, 0] - R[0, 1]) / s])


# ----------------------------------------------------------------------------
# S — CẤU TRÚC glTF
# ----------------------------------------------------------------------------
ALLOWED = {
    'POSITION': {5126}, 'NORMAL': {5126}, 'TANGENT': {5126}, 'TEXCOORD': {5126, 5121, 5123}, 'COLOR': {5126, 5121, 5123},
    'JOINTS': {5121, 5123}, 'WEIGHTS': {5126, 5121, 5123},
}
ALLOWED_Q = {'POSITION': {5126, 5120, 5121, 5122, 5123}, 'NORMAL': {5126, 5120, 5122}, 'TANGENT': {5126, 5120, 5122},
             'TEXCOORD': {5126, 5120, 5121, 5122, 5123}}
KNOWN_EXT = {'KHR_mesh_quantization', 'KHR_materials_specular', 'KHR_materials_ior', 'KHR_materials_emissive_strength',
             'KHR_texture_transform', 'KHR_materials_unlit', 'KHR_texture_basisu', 'EXT_meshopt_compression',
             'KHR_draco_mesh_compression', 'KHR_materials_transmission', 'KHR_materials_clearcoat',
             'KHR_materials_sheen', 'KHR_materials_volume', 'KHR_lights_punctual', 'EXT_texture_webp'}


def check_structure(glb, R):
    g = glb.g; G = 'S'
    errs = {}

    def e(code, msg):
        errs.setdefault(code, []).append(msg)
    if g.get('asset', {}).get('version') != '2.0': e('ASSET_VERSION', 'asset.version phải là "2.0"')
    blen = g['buffers'][0]['byteLength'] if g.get('buffers') else 0
    if not (blen <= len(glb.bin) <= blen + 3): e('BUFFER_GLB_CHUNK_TOO_BIG/SMALL', f'BIN {len(glb.bin)} vs byteLength {blen}')
    for i, bv in enumerate(g.get('bufferViews', [])):
        if bv.get('byteOffset', 0) + bv['byteLength'] > blen: e('BUFFER_VIEW_TOO_LONG', f'bufferView {i}')
        st = bv.get('byteStride')
        if st is not None and (st < 4 or st > 252 or st % 4): e('BUFFER_VIEW_INVALID_BYTE_STRIDE', f'bufferView {i} stride {st}')
    quant = 'KHR_mesh_quantization' in g.get('extensionsUsed', [])
    for i, a in enumerate(g.get('accessors', [])):
        if 'bufferView' not in a: continue
        bv = g['bufferViews'][a['bufferView']]; cs = np.dtype(rc.CT[a['componentType']]).itemsize
        es = cs * rc.NC[a['type']]; st = bv.get('byteStride') or es
        if (bv.get('byteOffset', 0) + a.get('byteOffset', 0)) % cs: e('ACCESSOR_TOTAL_OFFSET_ALIGNMENT', f'accessor {i}')
        if a.get('byteOffset', 0) + st * (a['count'] - 1) + es > bv['byteLength']: e('ACCESSOR_TOO_LONG', f'accessor {i}')
        if a['componentType'] == 5126:
            arr = glb.acc(i, raw=True)
            if not np.isfinite(arr).all(): e('ACCESSOR_INVALID_FLOAT', f'accessor {i} có NaN/Inf')
    # mesh primitives
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m['primitives']):
            at = p['attributes']; tag = f'mesh {mi} prim {pi}'
            counts = {g['accessors'][v]['count'] for v in at.values()}
            if len(counts) > 1: e('MESH_PRIMITIVE_UNEQUAL_ACCESSOR_COUNT', tag)
            n = g['accessors'][at['POSITION']]['count']
            for k, v in at.items():
                base = k.split('_')[0]; ct = g['accessors'][v]['componentType']
                allowed = ALLOWED.get(base, {ct}) | (ALLOWED_Q.get(base, set()) if quant else set())
                if ct not in allowed: e('MESH_PRIMITIVE_ATTRIBUTE_INVALID_TYPE', f'{tag} {k} componentType {ct}'
                                       + ('' if quant else ' (cần KHR_mesh_quantization)'))
            pa = g['accessors'][at['POSITION']]
            if 'min' not in pa or 'max' not in pa: e('MESH_PRIMITIVE_POSITION_ACCESSOR_WITHOUT_BOUNDS', tag)
            else:
                P = glb.acc(at['POSITION'], raw=True).astype(float)
                if np.abs(P.min(0) - pa['min']).max() > 1e-4 * (np.ptp(P) + 1) or np.abs(P.max(0) - pa['max']).max() > 1e-4 * (np.ptp(P) + 1):
                    e('ACCESSOR_MIN/MAX_MISMATCH', tag)
            if p.get('indices') is not None:
                I = glb.acc(p['indices'], raw=True).ravel().astype(np.int64)
                if I.max() >= n: e('ACCESSOR_INDEX_OOB', tag)
                ct = g['accessors'][p['indices']]['componentType']
                if (I == np.iinfo(rc.CT[ct]).max).any(): e('ACCESSOR_INDEX_PRIMITIVE_RESTART', tag)
                T = I.reshape(-1, 3)
                deg = int(((T[:, 0] == T[:, 1]) | (T[:, 1] == T[:, 2]) | (T[:, 0] == T[:, 2])).sum())
                if deg: e('ACCESSOR_INDEX_TRIANGLE_DEGENERATE', f'{tag}: {deg} tam giác')
            for k in [k for k in at if k in ('NORMAL',) or k.startswith('TANGENT')]:
                v = glb.acc(at[k]).astype(float)[:, :3]
                ln = np.linalg.norm(v, axis=1); ct = g['accessors'][at[k]]['componentType']
                tol = {5126: 0.0005, 5122: 0.001, 5120: 0.01}.get(ct, 0.01)
                bad = int((np.abs(ln - 1) > tol).sum())
                if bad: e('ACCESSOR_NON_UNIT', f'{tag} {k}: {bad} vector (tol {tol})')
            for j in range(4):
                jk, wk = f'JOINTS_{j}', f'WEIGHTS_{j}'
                if jk not in at: break
                J = glb.acc(at[jk], raw=True).astype(int); W = glb.acc(at[wk]).astype(float)
                skin = next((nd.get('skin') for nd in g['nodes'] if nd.get('mesh') == mi and 'skin' in nd), None)
                if skin is not None and J.max() >= len(g['skins'][skin]['joints']): e('ACCESSOR_JOINTS_INDEX_OOB', tag)
                nz = W > 0
                dup = 0
                for c1 in range(4):
                    for c2 in range(c1 + 1, 4):
                        dup += int((nz[:, c1] & nz[:, c2] & (J[:, c1] == J[:, c2])).sum())
                if dup: e('ACCESSOR_JOINTS_INDEX_DUPLICATE', f'{tag}: {dup} đỉnh')
                if (W < 0).any(): e('ACCESSOR_WEIGHTS_NEGATIVE', tag)
            ws = sum(glb.acc(at[f'WEIGHTS_{j}']).astype(float).sum(1) for j in range(4) if f'WEIGHTS_{j}' in at)
            if not np.isscalar(ws):
                wct = g['accessors'][at['WEIGHTS_0']]['componentType']
                tol = 1e-3 if wct == 5126 else 1e-6
                bad = int((np.abs(ws - 1) > tol).sum())
                if bad: e('ACCESSOR_WEIGHTS_NON_NORMALIZED', f'{tag}: {bad} đỉnh')
            mat = g['materials'][p['material']] if p.get('material') is not None else None
            if mat and 'normalTexture' in mat and 'TANGENT' not in at:
                R.add('S.tangent', G, 'Normal map không kèm TANGENT', 'INFO', 'MESH_PRIMITIVE_GENERATED_TANGENT_SPACE',
                      'Engine tự sinh tangent (MikkTSpace). Bình thường với Blender/three.js/Unity.')
    # skins
    for si, sk in enumerate(g.get('skins', [])):
        if sk.get('inverseBindMatrices') is not None:
            M = glb.acc(sk['inverseBindMatrices']).astype(float).reshape(-1, 16)
            if len(M) != len(sk['joints']): e('SKIN_IBM_COUNT', f'skin {si}')
            if np.abs(M[:, [3, 7, 11, 15]] - [0, 0, 0, 1]).max() > 1e-5: e('ACCESSOR_INVALID_IBM', f'skin {si}')
            if (np.linalg.cond(M.reshape(-1, 4, 4).transpose(0, 2, 1)[:, :3, :3]) > 1e8).any(): e('SKIN_IBM_SINGULAR', f'skin {si}')
        par = {}
        for i, nd in enumerate(g['nodes']):
            for c in nd.get('children', []): par[c] = i
        roots = set()
        for j in sk['joints']:
            while j in par: j = par[j]
            roots.add(j)
        if len(roots) > 1: e('SKIN_NO_COMMON_ROOT', f'skin {si}')
    for i, nd in enumerate(g['nodes']):
        if 'skin' in nd and 'mesh' in nd:
            par = [k for k, n2 in enumerate(g['nodes']) if i in n2.get('children', [])]
            if par:
                R.add('S.skinroot', G, 'Node mesh skin không ở gốc scene', 'WARN', 'NODE_SKINNED_MESH_NON_ROOT',
                      f'Node "{nd.get("name")}" là con của "{g["nodes"][par[0]].get("name")}". Transform của cha bị bỏ qua khi skin.')
            if any(k in nd for k in ('translation', 'rotation', 'scale', 'matrix')):
                e('NODE_SKINNED_MESH_LOCAL_TRANSFORMS', nd.get('name', i))
        if 'matrix' in nd and any(k in nd for k in ('translation', 'rotation', 'scale')): e('NODE_MATRIX_TRS', i)
        if 'rotation' in nd and abs(np.linalg.norm(nd['rotation']) - 1) > 1e-3: e('ROTATION_NON_UNIT', nd.get('name', i))
        if 'scale' in nd and min(nd['scale']) < 0: e('NODE_NEGATIVE_SCALE', nd.get('name', i))
    # animations
    for ai, an in enumerate(g.get('animations', [])):
        targets = set()
        for c in an['channels']:
            t = (c['target'].get('node'), c['target']['path'])
            if t in targets: e('ANIMATION_DUPLICATE_TARGETS', f'{an.get("name")} {t}')
            targets.add(t)
            if t[0] is None or t[0] >= len(g['nodes']): e('ANIMATION_CHANNEL_TARGET_NODE', an.get('name'))
        for si_, s in enumerate(an['samplers']):
            ia = g['accessors'][s['input']]; T = glb.acc(s['input']).ravel()
            if 'min' not in ia or 'max' not in ia: e('ANIMATION_SAMPLER_INPUT_ACCESSOR_WITHOUT_BOUNDS', an.get('name'))
            if len(T) > 1 and (np.diff(T) <= 0).any(): e('ACCESSOR_ANIMATION_INPUT_NON_INCREASING', an.get('name'))
            if (T < 0).any(): e('ACCESSOR_ANIMATION_INPUT_NEGATIVE', an.get('name'))
            mult = 3 if s.get('interpolation') == 'CUBICSPLINE' else 1
            if g['accessors'][s['output']]['count'] != len(T) * mult and not any(
                    c['target']['path'] == 'weights' for c in an['channels'] if c['sampler'] == si_):
                e('ANIMATION_SAMPLER_OUTPUT_ACCESSOR_INVALID_COUNT', an.get('name'))
        for c in an['channels']:
            if c['target']['path'] == 'rotation':
                Q = glb.acc(an['samplers'][c['sampler']]['output']).astype(float)
                if (np.abs(np.linalg.norm(Q, axis=1) - 1) > 0.002).any(): e('ROTATION_NON_UNIT', f'{an.get("name")}')
    # extensions & images
    used, req = set(g.get('extensionsUsed', [])), set(g.get('extensionsRequired', []))
    if not req <= used: e('EXTENSION_REQUIRED_NOT_USED', str(req - used))
    for x in used - KNOWN_EXT: R.add('S.ext', G, f'Extension lạ: {x}', 'WARN', x, 'Có thể engine không đọc được')
    for ii, im in enumerate(g.get('images', [])):
        if 'bufferView' not in im: continue
        bv = g['bufferViews'][im['bufferView']]; d = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + 16]
        kind = 'image/png' if d[:8] == b'\x89PNG\r\n\x1a\n' else 'image/jpeg' if d[:3] == b'\xff\xd8\xff' else \
            'image/webp' if d[8:12] == b'WEBP' else '?'
        if kind != im.get('mimeType'): e('IMAGE_MIME_TYPE_INVALID', f'image {ii}: {kind} vs {im.get("mimeType")}')
    # unused objects
    usedacc = set()
    for m in g.get('meshes', []):
        for p in m['primitives']:
            usedacc |= set(p['attributes'].values()); usedacc.add(p.get('indices'))
            for t in p.get('targets', []): usedacc |= set(t.values())
    for s in g.get('skins', []): usedacc.add(s.get('inverseBindMatrices'))
    for an in g.get('animations', []):
        for s in an['samplers']: usedacc |= {s['input'], s['output']}
    unused = len(g.get('accessors', [])) - len(usedacc - {None})
    if unused > 0: R.add('S.unused', G, 'Accessor không dùng', 'INFO', unused, 'UNUSED_OBJECT — tăng dung lượng vô ích')
    # tổng hợp
    hard = {k: v for k, v in errs.items() if k not in ('ACCESSOR_INDEX_TRIANGLE_DEGENERATE', 'ACCESSOR_NON_UNIT')}
    for k, v in sorted(errs.items()):
        st = 'FAIL' if k in hard else 'WARN'
        R.add('S.' + k, G, k, st, len(v), '; '.join(map(str, v[:4])) + (' …' if len(v) > 4 else ''))
    if not hard:
        R.add('S.valid', G, 'Cấu trúc glTF hợp lệ (buffer, accessor, index, skin, animation, ảnh)', 'PASS', '0 lỗi',
              'Không có lỗi mức error theo các luật của glTF-Validator đã mô phỏng')


# ----------------------------------------------------------------------------
# G — HÌNH HỌC
# ----------------------------------------------------------------------------
def check_geometry(glb, sm, rig, R, roles):
    G = 'G'; H = sm.height; P = sm.P; F = sm.F
    a = P[F[:, 1]] - P[F[:, 0]]; b = P[F[:, 2]] - P[F[:, 0]]
    cr = np.cross(a, b); area = np.linalg.norm(cr, axis=1) / 2
    deg = int((area < 1e-10 * H * H).sum())
    R.add('G.degenerate', G, 'Tam giác suy biến (diện tích ≈ 0)', 'PASS' if deg == 0 else 'WARN', deg)
    Fs = np.sort(sm.Fw, 1); _, c = np.unique(Fs, axis=0, return_counts=True)
    dup = int((c > 1).sum())
    R.add('G.duplicate', G, 'Tam giác trùng lặp', 'PASS' if dup == 0 else 'WARN', dup)
    nm = int((sm.Ecount > 2).sum())
    R.add('G.nonmanifold', G, 'Cạnh non-manifold (>2 mặt chung)', 'PASS' if nm == 0 else 'WARN', nm)
    # lỗ hở: đếm vòng biên
    be = sm.Ew[sm.Ecount == 1]
    loops = 0
    if len(be):
        par = {}

        def f(x):
            while par.get(x, x) != x: x = par[x]
            return x
        for u, v in be:
            ru, rv = f(u), f(v)
            if ru != rv: par[rv] = ru
        loops = len({f(int(x)) for x in np.unique(be)})
    R.add('G.holes', G, 'Lỗ hở (vòng cạnh biên)', 'PASS' if loops == 0 else 'WARN', f'{loops} lỗ / {len(be)} cạnh',
          'Mesh nhân vật game có thể chấp nhận nếu lỗ nằm khuất (miệng, cổ trong giáp). Cần đóng nếu in 3D.')
    # winding nhất quán: cạnh chung đi cùng chiều ở 2 mặt = 1 mặt bị lật
    Fw = sm.Fw
    he = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    he = he[he[:, 0] != he[:, 1]]
    u, cnt = np.unique(he, axis=0, return_counts=True)
    same_dir = int((cnt > 1).sum())
    R.add('G.winding', G, 'Chiều mặt (winding) không nhất quán', 'PASS' if same_dir == 0 else 'WARN', f'{same_dir} cạnh',
          'Cạnh chung được 2 tam giác duyệt cùng chiều → một mặt bị lật')
    # normal đỉnh ngược hướng mặt
    fn = cr / (np.linalg.norm(cr, axis=1, keepdims=True) + 1e-20)
    vn = np.zeros_like(P); np.add.at(vn, F.ravel(), np.repeat(fn * area[:, None], 3, 0))
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-20
    has_n = np.linalg.norm(sm.N, axis=1) > 0.5
    flipn = int(((np.einsum('ij,ij->i', vn, sm.N) < -0.2) & has_n).sum())
    R.add('G.normals', G, 'Normal đỉnh ngược hướng mặt', 'PASS' if flipn < 0.001 * len(P) else 'WARN', flipn)
    used = np.zeros(len(P), bool); used[F.ravel()] = True
    loose = int((~used).sum())
    R.add('G.loose', G, 'Đỉnh lơ lửng (không thuộc tam giác)', 'PASS' if loose == 0 else 'WARN', loose)
    lab = sm.components(); ncomp = int(lab.max()) + 1
    R.add('G.islands', G, 'Số mảnh mesh rời', 'INFO', ncomp, 'Mảnh rời phải được skin theo thân (xem R.islands)')
    # UV
    g = glb.g; uvs = []
    for (mi, pi, off, n) in sm.prims:
        at = g['meshes'][mi]['primitives'][pi]['attributes']
        if 'TEXCOORD_0' in at: uvs.append(glb.acc(at['TEXCOORD_0']).astype(float))
    if uvs:
        UV = np.concatenate(uvs)
        out = int(((UV < -1e-4) | (UV > 1 + 1e-4)).any(1).sum())
        ua = UV[F[:, 1]] - UV[F[:, 0]]; ub = UV[F[:, 2]] - UV[F[:, 0]]
        uarea = np.abs(ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]) / 2
        zero = int((uarea < 1e-12).sum())
        R.add('G.uv_range', G, 'UV ngoài [0,1]', 'PASS' if out == 0 else 'INFO', out, 'Chỉ lỗi nếu texture không lặp (wrap)')
        R.add('G.uv_zero', G, 'Tam giác UV diện tích 0 (texture bị kéo)', 'PASS' if zero < 0.001 * len(F) else 'WARN', zero)
        # mật độ texel: độ lệch chuẩn log(uv_area/area)
        ok = (area > 1e-12) & (uarea > 1e-14)
        dens = np.log(np.sqrt(uarea[ok] / area[ok]))
        spread = float(np.percentile(dens, 95) - np.percentile(dens, 5))
        R.add('G.texel', G, 'Độ đều mật độ texel (p95−p5, log)', 'PASS' if spread < 2.3 else 'WARN', f'{spread:.2f}',
              '>2.3 nghĩa là có vùng nét gấp 10 lần vùng khác')
    else:
        R.add('G.uv', G, 'Có UV', 'FAIL', 'không', 'Không có TEXCOORD_0')
    # tỉ lệ, gốc toạ độ, hướng
    mn, mx = P.min(0), P.max(0)
    R.add('G.scale', G, 'Chiều cao (đơn vị glTF = mét)', 'PASS' if 0.3 <= H <= 10 else 'WARN', f'{H:.3f} m',
          'Ngoài 0.3–10 m thường do sai đơn vị (cm/inch) khi xuất')
    R.add('G.origin', G, 'Gốc toạ độ dưới chân, giữa thân', 'PASS' if abs(mn[1]) < 0.02 * H and
          abs((mn[0] + mx[0]) / 2) < 0.1 * H and abs((mn[2] + mx[2]) / 2) < 0.15 * H else 'WARN',
          f'y_min={mn[1]:.3f}, tâm x={(mn[0] + mx[0]) / 2:.3f}, z={(mn[2] + mx[2]) / 2:.3f}')
    # hướng mặt: mũi chân phải ở phía +Z so với gót (glTF nhìn về +Z)
    fwd = None
    for s in ('_L', '_R', ''):
        if 'foot' + s in roles and 'toe' + s in roles:
            fwd = rig.bind[roles['toe' + s], 2, 3] - rig.bind[roles['foot' + s], 2, 3]; break
    if fwd is not None:
        R.add('G.facing', G, 'Nhân vật nhìn về +Z (chuẩn glTF)', 'PASS' if fwd > 0 else 'WARN', f'{fwd:+.3f}',
              'Âm = quay lưng, retarget/animation sẽ đi giật lùi')


# ----------------------------------------------------------------------------
# R — RIG / SKIN
# ----------------------------------------------------------------------------
REQUIRED = ['hips', 'spine', 'head', 'upperleg_L', 'lowerleg_L', 'foot_L', 'upperleg_R', 'lowerleg_R', 'foot_R',
            'upperarm_L', 'lowerarm_L', 'hand_L', 'upperarm_R', 'lowerarm_R', 'hand_R']


def check_rig(glb, sm, rig, R, roles):
    G = 'R'; H = sm.height; nJ = len(rig.joints)
    miss = [r for r in REQUIRED if r not in roles]
    R.add('R.humanoid', G, 'Đủ xương humanoid để retarget (Mixamo/Unity/3dlabtools)', 'PASS' if not miss else
          ('WARN' if len(miss) <= 3 else 'FAIL'), f'{len(REQUIRED) - len(miss)}/{len(REQUIRED)}',
          ('Thiếu: ' + ', '.join(miss)) if miss else ', '.join(f'{k}={rig.names[v]}' for k, v in sorted(roles.items())))
    extra = [r for r in ('tail', 'jaw') if r in roles]
    R.add('R.nonhuman', G, 'Xương non-human (đuôi, hàm)', 'INFO', ', '.join(extra) or 'không có',
          'Mesh có đuôi/hàm mà không có xương → phần đó chỉ đi cứng theo thân')
    # đối xứng L/R
    pairs = [(k[:-2], v, roles.get(k[:-2] + '_R')) for k, v in roles.items() if k.endswith('_L') and k[:-2] + '_R' in roles]
    if pairs:
        d = max(np.linalg.norm(rig.bind[l, :3, 3] * [-1, 1, 1] - rig.bind[r, :3, 3]) for _, l, r in pairs)
        R.grade('R.symmetry', G, 'Đối xứng trái/phải của khớp (lệch / H)', d / H, 0.02, 0.06, '{:.2%}')
    R.grade('R.bones', G, 'Số xương (GPU skinning mobile ≤ 75)', nJ, 75, 256, '{:.0f}')
    head = rig.bind[:, :3, 3]
    zero = [rig.names[k] for k in range(nJ) if rig.jparent[k] >= 0 and np.linalg.norm(head[k] - head[rig.jparent[k]]) < 1e-4 * H]
    R.add('R.zero_len', G, 'Xương dài 0 (trùng khớp cha)', 'PASS' if not zero else 'WARN', len(zero), ', '.join(zero[:6]))
    sc = [rig.names[k] for k, j in enumerate(rig.joints) if 'scale' in glb.g['nodes'][j] and
          np.abs(np.array(glb.g['nodes'][j]['scale']) - 1).max() > 1e-3]
    R.add('R.joint_scale', G, 'Khớp có scale ≠ 1 ở tư thế nghỉ', 'PASS' if not sc else 'WARN', len(sc), ', '.join(sc[:6]))
    nJd = sm.dense(nJ)
    ws = sm.W.sum(1)
    R.add('R.unweighted', G, 'Đỉnh không có weight', 'PASS' if (ws < 1e-6).sum() == 0 else 'FAIL', int((ws < 1e-6).sum()))
    inf = int((sm.W > 1e-4).sum(1).max())
    R.add('R.influences', G, 'Số xương ảnh hưởng tối đa / đỉnh', 'PASS' if inf <= 4 else 'WARN', inf)
    Dmin = np.full((sm.nW, nJ), np.inf); Dmax = np.full((sm.nW, nJ), -np.inf)
    np.minimum.at(Dmin, sm.inv, nJd); np.maximum.at(Dmax, sm.inv, nJd)
    diff = (Dmax - Dmin).max(1); dupm = np.bincount(sm.inv, minlength=sm.nW) > 1
    mism = int((diff[dupm] > 0.01).sum())
    R.add('R.seam', G, 'Đỉnh trùng vị trí nhưng lệch weight (gây khe)', 'PASS' if mism == 0 else 'FAIL',
          f'{mism}/{int(dupm.sum())}', f'lệch tối đa {diff.max():.1%}')
    seg = rc.bone_segments(rig, sm, ['root', 'armature', '*_end', '*ik*'])
    Dseg = np.full((len(sm.P), nJ), np.inf)
    for k, (a0, t0) in seg.items(): Dseg[:, k] = rc.segdist(sm.P, a0, t0)
    dom = nJd.argmax(1)
    near3 = np.argsort(Dseg, 1)[:, :3]
    mis = float((near3 != dom[:, None]).all(1).mean())
    R.grade('R.misassigned', G, 'Đỉnh gán vào xương ở xa (không thuộc 3 xương gần nhất)', mis, 0.10, 0.25, '{:.1%}',
            'Ví dụ đùi gán vào Hips → kéo giãn như cao su')
    # mảnh rời: phải có cùng xương chi phối với thân gần nhất
    lab = sm.components(); main = np.bincount(lab).argmax(); mainv = np.where(lab == main)[0]
    domw = np.zeros(sm.nW, int); domw[sm.inv] = dom
    bad = 0
    for cidx in range(lab.max() + 1):
        if cidx == main: continue
        vs = np.where(lab == cidx)[0]
        _, nn = rc.knn(sm.Pw[mainv], sm.Pw[vs].mean(0)[None], 8)
        if np.bincount(domw[mainv[nn.ravel()]]).argmax() != np.bincount(domw[vs]).argmax(): bad += 1
    R.add('R.islands', G, 'Mảnh rời skin khác xương với thân bên cạnh', 'PASS' if bad == 0 else 'FAIL', bad,
          'Sẽ bị bỏ lại / bay ra khi thân chuyển động')
    unused = [rig.names[k] for k in range(nJ) if nJd[:, k].max() < 1e-4]
    R.add('R.unused_joints', G, 'Xương không có đỉnh', 'INFO', len(unused), ', '.join(unused[:8]))
    X0 = rc.lbs(sm.P, sm.J, sm.W, rig.skin_mats({}))
    err = float(np.abs(X0 - sm.P).max()) / H
    R.grade('R.bindpose', G, 'Tư thế nghỉ khớp bind pose (lệch / H)', err, 1e-4, 1e-2, '{:.1e}')
    # tư thế nghỉ: góc tay so với phương ngang
    for s in ('_L', '_R'):
        if 'upperarm' + s in roles and 'lowerarm' + s in roles:
            v = head[roles['lowerarm' + s]] - head[roles['upperarm' + s]]
            ang = math.degrees(math.atan2(-v[1], abs(v[0]) + 1e-9))
            R.add('R.restpose', G, 'Tư thế nghỉ của tay', 'INFO', f'{ang:.0f}° dưới phương ngang',
                  'T-pose ≈ 0°, A-pose ≈ 30–45°. Retarget dễ nhất khi khớp với nguồn animation'); break
    # gốc
    rootk = [k for k in range(nJ) if rig.jparent[k] < 0]
    if rootk:
        rp = head[rootk[0]]
        R.add('R.root', G, 'Xương gốc ở mặt đất, giữa chân', 'PASS' if abs(rp[1] - sm.P[:, 1].min()) < 0.05 * H and
              abs(rp[0]) < 0.05 * H else 'WARN', f'{rig.names[rootk[0]]} @ ({rp[0]:.2f}, {rp[1]:.2f}, {rp[2]:.2f})')
    return seg, dom


# ----------------------------------------------------------------------------
# A — ANIMATION: đo vỡ hình theo từng clip
# ----------------------------------------------------------------------------
def joint_world(rig, ov):
    cache = {}
    return np.stack([rig.world(j, ov, cache) for j in rig.joints])


def check_animations(glb, sm, rig, R, roles, seg, dom, fps_mesh=15, fps_bone=30, want_images=True):
    g = glb.g; H = sm.height; nJ = len(rig.joints); G = 'A'
    F = sm.F; P = sm.P
    e0 = P[F[:, [1, 2, 0]]] - P[F]; L0 = np.linalg.norm(e0, axis=2)                 # (nF,3)
    cr0 = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    A0 = np.linalg.norm(cr0, axis=1) / 2; n0 = cr0 / (2 * A0[:, None] + 1e-20)
    big = A0 > 1e-9 * H * H; Atot = A0[big].sum()
    ground0 = P[:, 1].min()
    # bán kính capsule mỗi xương = trung vị khoảng cách đỉnh chi phối tới đoạn xương
    rad = {}
    for k, (a0, t0) in seg.items():
        m = dom == k
        if m.sum() > 10: rad[k] = float(np.median(rc.segdist(P[m], a0, t0)))
    pairs = []
    torso = [roles[r] for r in ('hips', 'spine', 'chest') if r in roles]
    for s in ('L', 'R'):
        for limb in ('lowerarm', 'hand'):
            if f'{limb}_{s}' in roles:
                pairs += [(roles[f'{limb}_{s}'], t) for t in torso]
    for limb in ('upperleg', 'lowerleg', 'foot'):
        if f'{limb}_L' in roles and f'{limb}_R' in roles: pairs.append((roles[f'{limb}_L'], roles[f'{limb}_R']))
    pairs = [(a, b) for a, b in pairs if a in rad and b in rad and a in seg and b in seg]
    childof = {}
    for k in range(nJ):
        if rig.jparent[k] >= 0: childof.setdefault(rig.jparent[k], []).append(k)

    def seg_at(Wm, k):
        a, t = seg[k]
        Mk = Wm[k] @ rig.ibm[k]
        return (Mk @ np.r_[a, 1])[:3], (Mk @ np.r_[t, 1])[:3]

    def pen(Wm, a, b):
        pa, qa = seg_at(Wm, a); pb, qb = seg_at(Wm, b)
        d = seg_seg_dist(pa, qa, pb, qb)
        return (rad[a] + rad[b] - d) / min(rad[a], rad[b])
    W0 = joint_world(rig, {})
    # xuyên thân dựa trên mesh: đỉnh của chi nằm "phía trong" bề mặt thân (theo normal đỉnh thân gần nhất)
    rng = np.random.default_rng(0)
    body_roles = [roles[r] for r in ('hips', 'spine', 'chest', 'neck', 'head') if r in roles]
    groups = []
    for s in ('L', 'R'):
        limb = [roles[r] for r in (f'lowerarm_{s}', f'hand_{s}') if r in roles]
        if limb and body_roles: groups.append((f'tay {s} ↔ thân', limb, body_roles))
    if 'upperleg_L' in roles and 'upperleg_R' in roles:
        groups.append(('chân L ↔ chân R', [roles[r] for r in ('upperleg_L', 'lowerleg_L') if r in roles],
                       [roles[r] for r in ('upperleg_R', 'lowerleg_R') if r in roles]))
    pen_sets = []
    for nm_, la, lb in groups:
        ia = np.where(np.isin(dom, la))[0]; ib = np.where(np.isin(dom, lb))[0]
        if len(ia) < 20 or len(ib) < 20: continue
        ia = rng.choice(ia, min(1500, len(ia)), replace=False); ib = rng.choice(ib, min(8000, len(ib)), replace=False)
        pen_sets.append((nm_, ia, ib))

    def skin_normals(Ms, idx):
        Mv = np.zeros((len(idx), 3, 3))
        for kk in range(sm.J.shape[1]):
            Mv += sm.W[idx, kk][:, None, None] * Ms[sm.J[idx, kk], :3, :3]
        n = np.einsum('vij,vj->vi', Mv, sm.N[idx]); return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)

    def mesh_pen(X, Ms):
        out = {}
        for nm_, ia, ib in pen_sets:
            dist, nn = rc.knn(X[ib], X[ia], 1); nn = nn.ravel(); dist = dist.ravel()
            nb = skin_normals(Ms, ib[nn])
            depth = -np.einsum('ij,ij->i', X[ia] - X[ib][nn], nb)
            inside = (depth > 0.01 * H) & (dist < 0.08 * H)
            out[nm_] = float(inside.mean())
        return out
    pen_rest = mesh_pen(sm.P, rig.skin_mats({}))
    # gối / khuỷu: góc gập có dấu quanh trục ngang của hông
    hinges = []
    for s in ('L', 'R'):
        for up, lo, kind in (('upperleg', 'lowerleg', 'gối'), ('upperarm', 'lowerarm', 'khuỷu')):
            if f'{up}_{s}' in roles and f'{lo}_{s}' in roles:
                lo_k = roles[f'{lo}_{s}']; end = childof.get(lo_k, [None])[0]
                hinges.append((roles[f'{up}_{s}'], lo_k, end, f'{kind} {s}', kind))
    hips = roles.get('hips', 0)

    def hinge_vecs(Wm, u, l, e):
        pu, pl = Wm[u][:3, 3], Wm[l][:3, 3]
        pe = Wm[e][:3, 3] if e is not None else (Wm[l] @ rig.ibm[l] @ np.r_[seg[l][1], 1])[:3] if l in seg else pl + Wm[l][:3, 1]
        return pl - pu, pe - pl

    def hinge_state(Wm, u, l, e, nm):
        """θ = góc gập về hướng đúng (âm = gập ngược), φ = góc lệch sang ngang khỏi mặt phẳng bản lề (độ)."""
        v1, v2 = hinge_vecs(Wm, u, l, e)
        x = v1 / (np.linalg.norm(v1) + 1e-12)
        Ru = Wm[u][:3, :3] / np.linalg.norm(Wm[u][:3, :3], axis=0)
        a = Ru @ hinge_axis[nm]; a = a - (a @ x) * x; a /= np.linalg.norm(a) + 1e-12
        side = np.cross(x, a)
        v = v2 / (np.linalg.norm(v2) + 1e-12)
        th = math.degrees(math.atan2(v @ a, v @ x)); ph = math.degrees(math.asin(np.clip(v @ side, -1, 1)))
        return th, ph

    def hinge_angle(Wm, u, l, e, nm):
        """Góc gập có dấu quanh trục gập chính: dương = gập đúng chiều, âm = gập ngược."""
        v1, v2 = hinge_vecs(Wm, u, l, e)
        Ru = Wm[u][:3, :3] / np.linalg.norm(Wm[u][:3, :3], axis=0)
        ax = Ru @ hinge_axis[nm]
        return math.degrees(math.atan2(np.dot(np.cross(v1, v2), ax), np.dot(v1, v2)))
    bone_len0 = {k: np.linalg.norm(W0[k][:3, 3] - W0[rig.jparent[k]][:3, 3]) for k in range(nJ) if rig.jparent[k] >= 0}
    anims = g.get('animations', [])
    bone_samples = {}
    for an in anims:
        dur = rig.duration(an); ts = np.linspace(0, dur, max(2, int(round(dur * fps_bone)) + 1))
        Ws = [joint_world(rig, rig.sample(an, t)) for t in ts]
        bone_samples[an.get('name')] = (ts, Ws)
    # Hệ giải phẫu gắn theo xương trên: hướng gập đúng = phía TRƯỚC bắp tay (khuỷu), phía SAU đùi (gối),
    # lấy ở tư thế nghỉ (nhân vật nhìn +Z) rồi đổi sang hệ toạ độ local của xương trên.
    hinge_axis = {}
    for (u, l, e, nm, kind) in hinges:
        Ru0 = W0[u][:3, :3] / np.linalg.norm(W0[u][:3, :3], axis=0)
        hinge_axis[nm] = Ru0.T @ np.array([0, 0, 1.0 if kind == 'khuỷu' else -1.0])
    hinge_rest = {nm: hinge_state(W0, u, l, e, nm) for (u, l, e, nm, kind) in hinges}
    feet = [roles[f] for f in ('foot_L', 'foot_R', 'toe_L', 'toe_R') if f in roles]
    worst_frames = []
    for an in anims:
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        ts, Ws = bone_samples[name]
        clip = dict(name=name, duration=round(dur, 3), keys=sum(g['accessors'][s['input']]['count'] for s in an['samplers']))
        # ---- mesh metrics
        tm = np.linspace(0, dur, max(3, int(round(dur * fps_mesh)) + 1))
        worst = dict(gap=(0, 0), strain=(0, 0), flip=(0, 0), ground=(0, 0))
        pen_worst = {}
        for fi, t in enumerate(tm):
            Ms = rig.skin_mats(rig.sample(an, t))
            X = rc.lbs(P, sm.J, sm.W, Ms)
            gap = float(rc.seam_gap(sm.inv, sm.nW, X).max()) / H
            e1 = X[F[:, [1, 2, 0]]] - X[F]; L1 = np.linalg.norm(e1, axis=2)
            with np.errstate(divide='ignore', invalid='ignore'):
                st = np.abs(np.log(np.where(L0 > 1e-9 * H, L1 / L0, 1.0) + 1e-12)).max(1)
            strain = float(A0[big & (st > math.log(2))].sum() / Atot)
            cr1 = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
            # normal mong đợi = phần quay của ma trận skin tại đỉnh 0 của tam giác
            Mv = np.zeros((len(F), 3, 3)); v0 = F[:, 0]
            for kk in range(sm.J.shape[1]):
                Mv += sm.W[v0, kk][:, None, None] * Ms[sm.J[v0, kk], :3, :3]
            nexp = np.einsum('fij,fj->fi', Mv, n0)
            flip = float(A0[big & (np.einsum('ij,ij->i', cr1, nexp) < 0)].sum() / Atot)
            ground = float(ground0 - X[:, 1].min()) / H
            if fi % 2 == 0:
                for k_, v_ in mesh_pen(X, Ms).items():
                    pen_worst[k_] = max(pen_worst.get(k_, 0.0), v_ - pen_rest.get(k_, 0.0))
            for k_, v_ in (('gap', gap), ('strain', strain), ('flip', flip), ('ground', ground)):
                if v_ > worst[k_][0]: worst[k_] = (v_, float(t))
        clip.update({k: round(v[0], 5) for k, v in worst.items()}); clip['worst_t'] = {k: round(v[1], 3) for k, v in worst.items()}
        R.grade('A.gap', G, 'Khe seam lớn nhất / H', worst['gap'][0], TH['seam_gap_warn'], TH['seam_gap_fail'], '{:.2%}', clip=name)
        R.grade('A.strain', G, 'Diện tích bị giãn >2× hoặc co <½', worst['strain'][0], TH['strain_area_warn'], TH['strain_area_fail'], '{:.2%}', clip=name)
        R.grade('A.flip', G, 'Diện tích tam giác bị lật (gập xuyên/kẹo xoắn)', worst['flip'][0], TH['flip_area_warn'], TH['flip_area_fail'], '{:.2%}', clip=name)
        loco_like = re.search(r'death|die|sit|crouch|fall|lie|knock', name, re.I)
        stg = R.grade('A.ground', G, 'Xuyên xuống đất / H', worst['ground'][0], TH['ground_warn'] * (3 if loco_like else 1),
                      TH['ground_fail'] * (3 if loco_like else 1), '{:.2%}', clip=name,
                      detail='Ngưỡng nới ×3 cho clip nằm/ngồi/chết' if loco_like else '')
        # ---- bone metrics
        dt = 1.0 / fps_bone
        # trượt chân (clip không di chuyển)
        if feet and not LOCO_RE.search(name):
            slide = 0.0
            for fk in feet:
                pos = np.array([Wm[fk][:3, 3] for Wm in Ws]); y = pos[:, 1]
                contact = y < min(y.min(), W0[fk][1, 3]) + 0.02 * H
                hz = np.linalg.norm(np.diff(pos[:, [0, 2]], axis=0), axis=1)
                c2 = contact[1:] & contact[:-1]
                # tổng quãng trượt trong mỗi đoạn tiếp đất liên tục
                run = 0.0
                for i, cc in enumerate(c2):
                    run = run + hz[i] if cc else 0.0
                    slide = max(slide, run)
            clip['foot_slide'] = round(slide / H, 4)
            R.grade('A.slide', G, 'Trượt chân khi đang chạm đất / H', slide / H, TH['slide_warn'], TH['slide_fail'], '{:.2%}', clip=name)
        elif feet:
            # chạy tại chỗ: tốc độ lùi của chân trong lúc chạm đất phải đều
            cvs = []
            for fk in feet[:2]:
                pos = np.array([Wm[fk][:3, 3] for Wm in Ws]); y = pos[:, 1]
                contact = (y < y.min() + 0.03 * H)[1:]
                sp = np.linalg.norm(np.diff(pos[:, [0, 2]], axis=0), axis=1) / dt
                if contact.sum() > 3 and sp[contact].mean() > 1e-6: cvs.append(sp[contact].std() / sp[contact].mean())
            if cvs:
                cv = max(cvs); clip['contact_speed_cv'] = round(cv, 3)
                R.grade('A.slide', G, 'Độ đều tốc độ chân lúc chạm đất (CV)', cv, 0.35, 0.8, '{:.2f}', clip=name,
                        detail='Chạy tại chỗ: chân phải lùi đều như băng chuyền, CV cao = trượt/giật')
        # gối/khuỷu: gập ngược (θ < θ_nghỉ) và bẻ ngang (φ lệch khỏi φ_nghỉ)
        hyper = 0.0; hname = ''; off = 0.0; oname = ''
        for (u, l, e, nm, kind) in hinges:
            th0, ph0 = hinge_rest[nm]
            for Wm in Ws:
                th, ph = hinge_state(Wm, u, l, e, nm)
                if min(th0, 0) - th > hyper: hyper, hname = min(th0, 0) - th, f'{nm} (θ={th:.0f}°)'
                if abs(ph - ph0) > off: off, oname = abs(ph - ph0), f'{nm} (φ={ph:.0f}°, nghỉ {ph0:.0f}°)'
        clip['hyperextension'] = round(hyper, 1); clip['hinge_offaxis'] = round(off, 1)
        R.grade('A.hyper', G, 'Gối/khuỷu gập ngược chiều (độ)', hyper, TH['hyper_warn'], TH['hyper_fail'], '{:.0f}°', clip=name, detail=hname)
        R.grade('A.offaxis', G, 'Gối/khuỷu bị bẻ ngang khỏi mặt phẳng bản lề (độ)', off, 35, 60, '{:.0f}°', clip=name, detail=oname)
        # xuyên thân (trên mesh)
        worstpen, pn = 0.0, ''
        for k_, v_ in pen_worst.items():
            if v_ > worstpen: worstpen, pn = v_, k_
        clip['penetration'] = round(worstpen, 4)
        R.grade('A.penetration', G, 'Tay/chân xuyên vào thân (% đỉnh của chi nằm trong thân)', worstpen, TH['pen_warn'], TH['pen_fail'], '{:.1%}', clip=name, detail=pn)
        # giật (pop): thay đổi vận tốc góc của từng xương giữa 2 frame
        pop = 0.0; pj = ''
        if len(Ws) > 3:
            Rq = [[mat2quat(Wm[k][:3, :3] / np.linalg.norm(Wm[k][:3, :3], axis=0)) for k in range(nJ)] for Wm in Ws]
            for k in range(nJ):
                w = np.array([qangle(Rq[i][k], Rq[i + 1][k]) for i in range(len(Ws) - 1)])
                acc = np.abs(np.diff(w))
                if acc.max() > pop: pop, pj = float(acc.max()), rig.names[k]
        clip['pop'] = round(pop, 1)
        R.grade('A.pop', G, 'Giật: đổi vận tốc góc trong 1 frame (độ/frame @30fps)', pop, TH['pop_warn'], TH['pop_fail'], '{:.0f}°', clip=name, detail=pj)
        # xương co/giãn
        bl = 0.0; bn = ''
        for k, l0 in bone_len0.items():
            if l0 < 1e-4 * H or rig.jparent[k] < 0 or rig.jparent[rig.jparent[k]] < 0 and k == hips: continue
            for Wm in Ws[::3]:
                d = abs(np.linalg.norm(Wm[k][:3, 3] - Wm[rig.jparent[k]][:3, 3]) / l0 - 1)
                if d > bl: bl, bn = d, rig.names[k]
        clip['bone_stretch'] = round(bl, 4)
        R.grade('A.bonelen', G, 'Xương bị co/giãn chiều dài', bl, TH['bone_len_warn'], TH['bone_len_fail'], '{:.1%}', clip=name, detail=bn)
        # biên độ khớp (ROM): góc xoay local so với tư thế nghỉ, so với giới hạn hợp lý theo vai trò xương
        rom_bad = []; rom_worst = 0.0
        rest_q = {k: np.array(g['nodes'][j].get('rotation', [0, 0, 0, 1]), float) for k, j in enumerate(rig.joints)}
        role_of_k = {v: kk.split('_')[0] for kk, v in roles.items()}
        for t_ in np.linspace(0, dur, 25):
            ov = rig.sample(an, t_)
            for k, j in enumerate(rig.joints):
                lim = ROM.get(role_of_k.get(k))
                if not lim: continue
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                ang = 2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12))))
                over = ang / lim
                if over > rom_worst: rom_worst = over; rom_bad = [f'{rig.names[k]} {ang:.0f}° (giới hạn {lim}°)']
        clip['rom'] = round(rom_worst, 2)
        R.grade('A.rom', G, 'Biên độ khớp so với giới hạn hợp lý (×)', rom_worst, 1.0, 1.3, '{:.2f}×', clip=name,
                detail=(rom_bad[0] if rom_bad else '') + ' — khớp xoay quá mức là nguyên nhân chính gây giãn/lật bề mặt')
        # quaternion: đổi bán cầu giữa 2 key liên tiếp (một số engine nội suy đường dài)
        flips = 0
        for c in an['channels']:
            if c['target']['path'] != 'rotation': continue
            Q = glb.acc(an['samplers'][c['sampler']]['output']).astype(float)
            if len(Q) > 1: flips += int((np.einsum('ij,ij->i', Q[1:], Q[:-1]) < 0).sum())
        R.add('A.qflip', G, 'Quaternion đổi dấu giữa 2 key', 'PASS' if flips == 0 else 'WARN', flips,
              'Unity/three.js tự đi đường ngắn; engine tự viết có thể xoay 360°', clip=name)
        # loop + trôi gốc
        if LOOP_RE.search(name):
            X0a = rc.lbs(P, sm.J, sm.W, rig.skin_mats(rig.sample(an, 0)))
            X1a = rc.lbs(P, sm.J, sm.W, rig.skin_mats(rig.sample(an, dur)))
            lm = float(np.linalg.norm(X0a - X1a, axis=1).max()) / H
            clip['loop'] = round(lm, 5)
            R.grade('A.loop', G, 'Loop: tư thế frame đầu ≠ cuối / H', lm, TH['loop_warn'], TH['loop_fail'], '{:.2%}', clip=name)
            if len(Ws) > 3:
                v0 = np.array([Wm[:, :3, 3] for Wm in Ws[:2]]); v1 = np.array([Wm[:, :3, 3] for Wm in Ws[-2:]])
                vel = float(np.abs((v0[1] - v0[0]) - (v1[1] - v1[0])).max()) / H * fps_bone
                R.grade('A.loopvel', G, 'Loop: vận tốc đầu ≠ cuối (H/s)', vel, 0.5, 2.0, '{:.2f}', clip=name,
                        detail='Tư thế khớp nhưng vận tốc lệch → khựng ở điểm nối')
            hp = np.array([Wm[hips][:3, 3] for Wm in Ws])
            drift = float(np.linalg.norm(hp[-1, [0, 2]] - hp[0, [0, 2]])) / H
            R.grade('A.drift', G, 'Trôi gốc (hông) trong loop tại chỗ / H', drift, TH['drift_warn'], TH['drift_fail'], '{:.2%}', clip=name)
        R.clips.append(clip)
        for k_ in ('gap', 'strain', 'flip'):
            worst_frames.append((worst[k_][0] / TH[{'gap': 'seam_gap_fail', 'strain': 'strain_area_fail', 'flip': 'flip_area_fail'}[k_]],
                                 name, worst[k_][1], k_))
    return sorted(worst_frames, reverse=True)


# ----------------------------------------------------------------------------
# P — HIỆU NĂNG / NGÂN SÁCH
# ----------------------------------------------------------------------------
def check_perf(glb, sm, rig, R):
    G = 'P'; g = glb.g
    size = os.path.getsize(glb.path)
    R.grade('P.size', G, 'Dung lượng file (3dlabtools tối đa 100 MB)', size / 1e6, 20, 100, '{:.2f} MB')
    tris = sum((g['accessors'][p['indices']]['count'] if p.get('indices') is not None else
                g['accessors'][p['attributes']['POSITION']]['count']) // 3 for m in g['meshes'] for p in m['primitives'])
    R.grade('P.tris', G, 'Tam giác (boss PC/console ≤ 100k, giới hạn 3dlabtools 1M)', tris, 100_000, 1_000_000, '{:,.0f}')
    R.add('P.tris_mobile', G, 'Ngân sách mobile (≤ 30k tam giác cho boss)', 'PASS' if tris <= 30000 else 'INFO', f'{tris:,}',
          'Dùng LOD hoặc --decimate 0.5 cho bản mobile')
    prims = sum(len(m['primitives']) for m in g['meshes'])
    R.grade('P.drawcalls', G, 'Draw call (primitive)', prims, 4, 16, '{:.0f}')
    R.grade('P.materials', G, 'Số material', len(g.get('materials', [])), 3, 8, '{:.0f}')
    mem = 0; npot = []; tex_ok = True
    try:
        from PIL import Image
        for ii, im in enumerate(g.get('images', [])):
            if 'bufferView' not in im: continue
            bv = g['bufferViews'][im['bufferView']]
            w, h = Image.open(io.BytesIO(glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']])).size
            mem += w * h * 4 * 4 / 3
            if (w & (w - 1)) or (h & (h - 1)): npot.append(f'{im.get("name", ii)} {w}×{h}')
    except Exception:
        # PATCH: truoc day `pass` lang le -> P.texmem cham 0 MB = PASS gia tao.
        # Nay bao WARN + ghi INFO 'bo qua' thay vi cham PASS.
        tex_ok = False
        print('WARN: thieu Pillow — check_perf BO QUA do bo nho texture va kiem tra NPOT (P.texmem/P.npot bao INFO thay vi PASS)')
    if tex_ok:
        R.grade('P.texmem', G, 'Bộ nhớ GPU của texture (RGBA + mipmap)', mem / 2 ** 20, 32, 128, '{:.1f} MB')
        R.add('P.npot', G, 'Texture không phải lũy thừa 2', 'PASS' if not npot else 'WARN', len(npot), ', '.join(npot))
    else:
        R.add('P.texmem', G, 'Bộ nhớ GPU của texture (RGBA + mipmap)', 'INFO', 'bỏ qua', 'Thiếu Pillow — không đọc được kích thước ảnh')
        R.add('P.npot', G, 'Texture không phải lũy thừa 2', 'INFO', 'bỏ qua', 'Thiếu Pillow — không đọc được kích thước ảnh')
    if any(m.get('doubleSided') for m in g.get('materials', [])):
        R.add('P.doublesided', G, 'Material 2 mặt (doubleSided)', 'INFO', 'có',
              'Vẽ cả mặt sau: tốn gấp đôi fill-rate; chỉ cần với tóc/lá/vải mỏng')
    vtx_bytes = 0
    for m in g['meshes']:
        for p in m['primitives']:
            for v in p['attributes'].values():
                a = g['accessors'][v]; vtx_bytes += a['count'] * np.dtype(rc.CT[a['componentType']]).itemsize * rc.NC[a['type']]
    nv = g['accessors'][g['meshes'][0]['primitives'][0]['attributes']['POSITION']]['count']
    R.add('P.vtxbytes', G, 'Byte / đỉnh', 'PASS' if vtx_bytes / nv <= 32 else 'INFO', f'{vtx_bytes / nv:.0f} B',
          'Lượng tử hoá (rigclaude optimize) đưa về ~24 B')
    an_keys = sum(g['accessors'][s['input']]['count'] for a in g.get('animations', []) for s in a['samplers'])
    R.add('P.animkeys', G, 'Tổng keyframe', 'INFO', f'{an_keys:,}')
    glb_ratio = sm.nW / len(sm.P)
    R.add('P.splitverts', G, 'Đỉnh bị nhân bản do seam', 'INFO', f'{1 - glb_ratio:.0%}', 'Bình thường 10–40% với UV nhiều đảo')


# ----------------------------------------------------------------------------
# Ảnh frame lỗi nặng nhất (tuỳ chọn, cần matplotlib)
# ----------------------------------------------------------------------------
def render_frame(glb, sm, rig, anim_name, t, title):
    try:
        import matplotlib; matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.collections import PolyCollection
    except Exception:
        # PATCH: truoc day return None lang le -> bao cao HTML mat anh ma khong ai biet.
        if not globals().get('_WARNED_NO_MPL'):
            globals()['_WARNED_NO_MPL'] = True
            print('WARN: thieu matplotlib — khong render anh frame loi nang nhat (bao cao HTML se khong co anh minh hoa)')
        return None
    an = next(a for a in glb.g['animations'] if a.get('name') == anim_name)
    X = rc.lbs(sm.P, sm.J, sm.W, rig.skin_mats(rig.sample(an, t)))
    gap = rc.seam_gap(sm.inv, sm.nW, X)[sm.inv]
    F = sm.F; L0 = np.linalg.norm(sm.P[F[:, [1, 2, 0]]] - sm.P[F], axis=2); L1 = np.linalg.norm(X[F[:, [1, 2, 0]]] - X[F], axis=2)
    with np.errstate(divide='ignore', invalid='ignore'):
        st = np.nan_to_num(np.abs(np.log(np.where(L0 > 1e-12, L1 / L0, 1) + 1e-12))).max(1)
    bad = (st > math.log(2)) | (gap[F].max(1) > 0.002 * sm.height)
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 4.2))
    for ax, (ix, iz, sgn) in zip(axs, ((0, 2, 1), (2, 0, -1))):
        xy = X[:, [ix, 1]]; z = X[:, iz] * sgn; T = xy[F]; o = np.argsort(z[F].mean(1))
        n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        sh = np.clip(np.abs(n[:, iz]), 0.25, 1)[:, None]
        col = np.where(bad[:, None], np.array([[0.95, 0.25, 0.2]]), np.array([[0.75, 0.7, 0.64]])) * sh
        ax.add_collection(PolyCollection(T[o], facecolors=np.c_[col[o], np.ones(len(o))], edgecolors='none'))
        c = X.mean(0); r = sm.height * 0.62
        ax.set_xlim(c[ix] - r, c[ix] + r); ax.set_ylim(X[:, 1].min() - 0.05 * r, X[:, 1].min() + 2 * r)
        ax.set_aspect('equal'); ax.axis('off')
    fig.suptitle(title, fontsize=9); buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=70, bbox_inches='tight'); plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


# ----------------------------------------------------------------------------
def run(path, fps=15, images=3, verbose=True):
    glb = rc.GLB(path); R = Report(path)
    R.meta = dict(size=os.path.getsize(path), generator=glb.g.get('asset', {}).get('generator'))
    check_structure(glb, R)
    if not glb.g.get('skins'):
        R.add('R.skin', 'R', 'Có skin (đã rig)', 'FAIL', 'không'); return R
    if rc.dequantize_view(glb):
        R.add('S.quant', 'S', 'Đỉnh lượng tử hoá (KHR_mesh_quantization)', 'INFO', 'có',
              'Đã giải lượng tử trong bộ nhớ để đo; engine cần hỗ trợ extension này')
    rig = rc.Rig(glb); sm = rc.SkinMesh(glb)
    roles = map_roles(rig.names)
    R.meta.update(verts=len(sm.P), tris=len(sm.F), joints=len(rig.joints), height=round(sm.height, 4),
                  animations=len(glb.g.get('animations', [])), roles={k: rig.names[v] for k, v in roles.items()})
    check_geometry(glb, sm, rig, R, roles)
    seg, dom = check_rig(glb, sm, rig, R, roles)
    worst = check_animations(glb, sm, rig, R, roles, seg, dom, fps_mesh=fps)
    check_perf(glb, sm, rig, R)
    for sev, name, t, kind in worst[:images]:
        if sev < 0.1: break
        img = render_frame(glb, sm, rig, name, t, f'{os.path.basename(path)} | {name} t={t:.2f}s | {kind} (đỏ = vỡ)')
        if img: R.images.append(dict(clip=name, t=t, kind=kind, png=img))
    if verbose: print_report(R)
    return R


ICON = {'PASS': '✔', 'WARN': '!', 'FAIL': '✘', 'INFO': 'i'}


def print_report(R):
    s, f, w = R.score()
    print(f'\n=== {os.path.basename(R.path)} — điểm {s}/100 · {f} FAIL · {w} WARN')
    for grp, title in (('S', 'Cấu trúc glTF'), ('G', 'Hình học'), ('R', 'Rig/skin'), ('A', 'Animation'), ('P', 'Hiệu năng')):
        its = [i for i in R.items if i['group'] == grp]
        if grp == 'A':
            bad = [i for i in its if i['status'] in ('FAIL', 'WARN')]
            npass = sum(i['status'] == 'PASS' for i in its)
            print(f' [{title}] {npass} PASS, {len(bad)} lỗi/cảnh báo')
            for i in sorted(bad, key=lambda x: STATUS_ORDER[x['status']]):
                print(f'   {ICON[i["status"]]} {i["clip"]:14s} {i["name"]}: {i["value"]} {i["detail"]}')
            continue
        print(f' [{title}]')
        for i in sorted(its, key=lambda x: STATUS_ORDER[x['status']]):
            print(f'   {ICON[i["status"]]} {i["name"]}: {i["value"]}' + (f'  — {i["detail"]}' if i['detail'] and i['status'] != 'PASS' else ''))


# ----------------------------------------------------------------------------
# Báo cáo HTML
# ----------------------------------------------------------------------------
HTML_HEAD = """<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RigClaude — Báo cáo test</title><style>
:root{--bg:#0f1115;--p:#161a21;--l:#2a313c;--t:#e6e8eb;--m:#9aa3ae;--a:#e8a23a;--bad:#e2665a;--warn:#e8b93a;--good:#6cc28a;--info:#6a9fe0}
body{margin:0;background:var(--bg);color:var(--t);font:14px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1150px;margin:auto;padding:24px}h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:28px 0 8px}h3{font-size:15px;margin:18px 0 6px;color:#f3d9ad}
.m{color:var(--m)}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin:14px 0}
.card{background:var(--p);border:1px solid var(--l);border-radius:10px;padding:14px}.score{font-size:40px;font-weight:800;line-height:1}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{border-bottom:1px solid var(--l);padding:5px 7px;text-align:left;vertical-align:top}
th{color:var(--m);font-weight:600;font-size:12px}td.n{font-family:ui-monospace,Menlo,monospace;text-align:right;white-space:nowrap}
.st{font:700 11px ui-monospace,monospace;padding:1px 6px;border-radius:4px}.FAIL{background:#3a1a17;color:var(--bad)}.WARN{background:#3a3017;color:var(--warn)}
.PASS{background:#17301f;color:var(--good)}.INFO{background:#172536;color:var(--info)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:10px}img{width:100%;background:#fff;border-radius:8px}
.cell{font:12px ui-monospace,monospace;text-align:center;border-radius:4px;padding:2px 0}
details summary{cursor:pointer;color:var(--a)}code{background:#0b0d10;padding:1px 5px;border-radius:4px}
</style></head><body><main>"""


def html_report(reports, path, thresholds=TH):
    import html as H_
    esc = lambda s: H_.escape(str(s))
    out = [HTML_HEAD, '<h1>RigClaude — báo cáo test rig & animation</h1>',
           '<p class="m">Mô phỏng các luật của Khronos glTF-Validator và các nhóm mà 3dlabtools.com nêu (hình học, topology, '
           'vật liệu, texture, hiệu năng, tương thích animation), cộng các phép đo vỡ hình khi chạy animation.</p><div class="cards">']
    for R in reports:
        s, f, w = R.score(); col = 'var(--good)' if f == 0 and s >= 85 else 'var(--warn)' if f == 0 else 'var(--bad)'
        out.append(f'<div class="card"><div class="m">{esc(os.path.basename(R.path))}</div><div class="score" style="color:{col}">{s}</div>'
                   f'<div>{f} FAIL · {w} WARN · {sum(i["status"] == "PASS" for i in R.items)} PASS</div>'
                   f'<div class="m">{R.meta.get("tris", 0):,} tam giác · {R.meta.get("joints", 0)} xương · {R.meta["size"] / 1e6:.2f} MB</div></div>')
    out.append('</div>')
    # ma trận animation: clip × chỉ số
    keys = [('A.gap', 'Khe'), ('A.strain', 'Giãn'), ('A.flip', 'Lật'), ('A.ground', 'Đất'), ('A.slide', 'Chân'),
            ('A.hyper', 'Gối ngược'), ('A.offaxis', 'Gối ngang'), ('A.penetration', 'Xuyên'), ('A.pop', 'Giật'),
            ('A.bonelen', 'Xương'), ('A.rom', 'Biên độ'), ('A.loop', 'Loop')]
    out.append('<h2>Ma trận animation (mỗi ô: trạng thái · giá trị)</h2>')
    for R in reports:
        clips = [c['name'] for c in R.clips]
        out.append(f'<h3>{esc(os.path.basename(R.path))}</h3><div style="overflow:auto"><table><tr><th>Clip</th>' +
                   ''.join(f'<th>{k[1]}</th>' for k in keys) + '</tr>')
        for c in clips:
            row = f'<tr><td>{esc(c)}</td>'
            for k, _ in keys:
                it = next((i for i in R.items if i['id'] == k and i['clip'] == c), None)
                row += f'<td><div class="cell {it["status"]}" title="{esc(it["detail"])}">{esc(it["value"])}</div></td>' if it else '<td class="m">—</td>'
            out.append(row + '</tr>')
        out.append('</table></div>')
    for R in reports:
        if R.images:
            out.append(f'<h2>Frame vỡ nặng nhất — {esc(os.path.basename(R.path))}</h2><div class="grid">' +
                       ''.join(f'<div><img src="data:image/png;base64,{im["png"]}"><div class="m">{esc(im["clip"])} @ {im["t"]:.2f}s · {esc(im["kind"])}</div></div>' for im in R.images) + '</div>')
    names = {'S': 'Cấu trúc glTF', 'G': 'Hình học', 'R': 'Rig / skin', 'P': 'Hiệu năng'}
    for grp in 'SGRP':
        out.append(f'<h2>{names[grp]}</h2><div style="overflow:auto"><table><tr><th>Kiểm tra</th>' +
                   ''.join(f'<th>{esc(os.path.basename(R.path))}</th>' for R in reports) + '</tr>')
        ids = []
        for R in reports:
            for i in R.items:
                if i['group'] == grp and i['id'] not in [x[0] for x in ids]: ids.append((i['id'], i['name']))
        for cid, nm in ids:
            row = f'<tr><td>{esc(nm)}</td>'
            for R in reports:
                it = next((i for i in R.items if i['id'] == cid), None)
                row += (f'<td><span class="st {it["status"]}">{it["status"]}</span> {esc(it["value"])}'
                        f'<div class="m">{esc(it["detail"])}</div></td>') if it else '<td class="m">—</td>'
            out.append(row + '</tr>')
        out.append('</table></div>')
    out.append('<h2>Ngưỡng và công thức</h2><details open><summary>Xem</summary><table><tr><th>Chỉ số</th><th>Công thức</th><th>WARN</th><th>FAIL</th></tr>')
    rows = [('Khe seam', 'max_k ‖max X(S_k) − min X(S_k)‖ / H', 'seam_gap'),
            ('Giãn/co', 'Σ diện tích tam giác có max|ln(ℓ/ℓ₀)| > ln2 ÷ tổng diện tích', 'strain_area'),
            ('Lật', 'Σ diện tích có n′·(R_skin·n₀) < 0 ÷ tổng', 'flip_area'),
            ('Xuyên đất', '(y_min nghỉ − y_min frame) / H', 'ground'),
            ('Trượt chân', 'quãng ngang của bàn chân trong 1 đoạn chạm đất (y < y_min + 2%H) / H', 'slide'),
            ('Gối/khuỷu ngược', 'góc có dấu atan2((u×l)·phải_hông, u·l) ngược chiều gập', 'hyper'),
            ('Xuyên thân', '% đỉnh tay/chân có −(x − x_thân)·n_thân > 1%H (đỉnh thân gần nhất) − mức ở tư thế nghỉ', 'pen'),
            ('Giật', 'max |ω_{t+1} − ω_t| (độ/frame, 30 fps)', 'pop'),
            ('Xương co giãn', '| ‖p_k − p_cha‖ / ℓ₀ − 1 |', 'bone_len'),
            ('Gối/khuỷu bẻ ngang', '|φ − φ_nghỉ|, φ = asin(v₂·(v₁ × trước))', None),
            ('Biên độ khớp', 'góc(q, q_nghỉ) / giới hạn theo vai trò (vai 150°, cổ tay 80°, cổ chân 60°…)', None),
            ('Loop', 'max ‖X(0) − X(T)‖ / H', 'loop'), ('Trôi gốc', '‖hông_xz(T) − hông_xz(0)‖ / H', 'drift')]
    extra = {'Gối/khuỷu bẻ ngang': (35, 60), 'Biên độ khớp': (1.0, 1.3)}
    for nm, fm, k in rows:
        w, f = (thresholds[k + '_warn'], thresholds[k + '_fail']) if k else extra[nm]
        out.append(f'<tr><td>{nm}</td><td><code>{esc(fm)}</code></td><td class="n">{w:g}</td><td class="n">{f:g}</td></tr>')
    out.append('</table></details><p class="m">Điểm = tỉ lệ đạt = (PASS + ½·WARN) / (PASS + WARN + 2·FAIL) × 100 (FAIL tính gấp đôi); INFO không tính. Ngưỡng giãn/lật được hiệu chuẩn bằng '
               'một ống trụ có weight lý tưởng: gập 90° đã cho 2–3% diện tích giãn và 1.5–2% diện tích lật — đó là giới hạn của '
               'Linear Blend Skinning (cách skin của glTF, Unity, Unreal). Vượt FAIL nghĩa là pose quá đà so với một khớp gập 90°; '
               'chỉ sửa được bằng xương phụ (twist/corrective), blend shape sửa dáng hoặc giảm biên độ khớp.</p></main></body></html>')
    open(path, 'w', encoding='utf8').write('\n'.join(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Bộ test rig/animation cho GLB')
    ap.add_argument('files', nargs='+'); ap.add_argument('--html'); ap.add_argument('--json')
    ap.add_argument('--fps', type=int, default=15); ap.add_argument('--images', type=int, default=3)
    A = ap.parse_args(argv)
    reps = [run(f, A.fps, A.images) for f in A.files]
    if A.json: json.dump([r.to_json() for r in reps], open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    if A.html: html_report(reps, A.html); print('HTML:', A.html)
    return reps


if __name__ == '__main__':
    main()
