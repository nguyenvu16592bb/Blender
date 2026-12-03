#!/usr/bin/env python3
# BAN PATCHED (ban chinh trong repo) — fallback + WARN khi thieu lib tuy chon
# (scipy/Pillow/matplotlib); numpy 1.26.4 BAT BUOC. Chua fix OOM o dequantize_view
# (2026-12-01: tinh D 1 lan tu IBM goc, truoc khi cham accessor). Chi tiet cac patch:
# xem docs/RIGCLAUDE-TEST-GUIDE.md, muc 'Cac patch so voi ban goc'.
"""
rigclaude.py — phân tích, sửa skin weights, tối ưu dung lượng GLB và xuất FBX
cho nhân vật 2 chân và quái vật (non-human) đã rig.

Chạy bằng Python thường (cần numpy; scipy và Pillow là tuỳ chọn) hoặc bằng
Python của Blender. Lệnh `fbx` gọi Blender ở chế độ nền.

  python rigclaude.py analyze  in.glb [--json report.json]
  python rigclaude.py fix      in.glb out.glb [--mode rebuild|weld] [--smooth 3]
                               [--power 4] [--lock "Hips:z<-0.10,y<0.42"]
                               [--exclude Root,IK_*] [--weights-only]
                               [--symmetrize]
  python rigclaude.py optimize in.glb out.glb [--tex 1024] [--jpeg-q 85]
                               [--no-quantize] [--anim-tol 1.0]
                               [--drop-clip TenClip]
  # Công thức GLB theo Claude Pro (đợt 2, 2026-12-03): fix chỉ làm lại skin
  # weights (xem --weights-only); optimize lượng tử hoá KHR_mesh_quantization
  # MẶC ĐỊNH BẬT (tắt bằng --no-quantize khi engine báo lỗi), mục tiêu nén
  # đỉnh 56 -> 24 byte/đỉnh, KHÔNG dùng meshopt; --symmetrize MẶC ĐỊNH TẮT
  # (làm đối xứng weight khiến mesh biến dạng nặng hơn).
  python rigclaude.py fbx      in.glb out.fbx [--blender PATH] [--decimate 1.0]
  python rigclaude.py all      in.glb OUTDIR  [mọi tuỳ chọn ở trên]

  python rigclaude.py diff     a.glb b.glb
  python rigclaude.py clean    in.glb out.glb
  python rigclaude.py split    in.glb OUTDIR
  python rigclaude.py merge    in1.glb in2.glb ... out.glb
  python rigclaude.py rename   in.glb out.glb --map mixamo|humanoid
  python rigclaude.py rescale  in.glb out.glb --height 1.8
  python rigclaude.py recenter in.glb out.glb
  python rigclaude.py mirror   in.glb out.glb
  python rigclaude.py lod      in.glb OUTDIR
  python rigclaude.py validate-fbx in.fbx
  python rigclaude.py thumb    in.glb OUTDIR [--blender PATH]
  python rigclaude.py report   in.glb [--json [path]] [--html [path]]

  # Vòng mở rộng chân/dáng đi (2026-12-02): đo bằng vị trí khớp world, mẫu 30 fps
  python rigclaude.py legfix     in.glb [--apply out.glb] [--json report.json]
  python rigclaude.py legcompare in.glb [other.glb] [--json report.json]
  python rigclaude.py footslide  in.glb [--json report.json]
  python rigclaude.py footplant  in.glb [--json report.json]
  python rigclaude.py gait       in.glb [--json report.json]
  python rigclaude.py symmetry   in.glb [--json report.json]
  python rigclaude.py pose-diff  a.glb b.glb [--clip NAME] [--time T] [--json report.json]
  python rigclaude.py batch-test in1.glb in2.glb ... [--json report.json]
  python rigclaude.py clipstats  in.glb [--json report.json]
  python rigclaude.py bonelen    in.glb [--json report.json]

  # Vòng mở rộng tay/chuyển động (2026-12-02): tay đơ cứng, khuỷu/vai, giật, pop chuyển clip
  python rigclaude.py armfix     in.glb [--apply out.glb] [--json report.json]
  python rigclaude.py armcompare in.glb [--json report.json]
  python rigclaude.py wrist      in.glb [--json report.json]
  python rigclaude.py elbow      in.glb [--json report.json]
  python rigclaude.py shoulder   in.glb [--json report.json]
  python rigclaude.py jointtravel in.glb [--json report.json]
  python rigclaude.py interp     in.glb [--json report.json]
  python rigclaude.py clipdiff   in.glb clipA clipB | in.glb --all [--json report.json]

  # Vòng mở rộng 5 file (2026-12-03): nhóm N/O/J/B + ext3 thật (18 luật)
  python rigclaude.py motion     in.glb [--json report.json]

  # Fix Rounds (2026-12-03): sửa theo từng vòng chuyên biệt, có hoàn lại
  python rigclaude.py fix-rounds in.glb out.glb [--rounds R1,R4,R5 | --all]
                               [--include-warn] [--keep-regressed R1] [--fps 5]
                               [--json report.json] [--dry-run]
  python rigclaude.py fix-rounds --list
  python rigclaude.py bonename   in.glb [--json report.json]
  python rigclaude.py loopseam   in.glb [--json report.json]
  python rigclaude.py toescrape  in.glb [--json report.json]
  python rigclaude.py propclear  in.glb [--json report.json]

Tác giả: Claude (Anthropic) — viết cho file boss1_rigged_v2.glb và tổng quát hoá.
"""
import argparse, fnmatch, heapq, io, json, math, os, re, shutil, struct, subprocess, sys, tempfile, time, zlib
import numpy as np

try:
    import scipy.sparse as _sp
    from scipy.sparse.csgraph import dijkstra as _sp_dijkstra
    from scipy.spatial import cKDTree as _KD
except Exception:  # chạy được không cần scipy (ví dụ trong Blender)
    # PATCH: dat ca 3 ten ve None — neu `import scipy.sparse` ok nhung
    # `cKDTree` loi thi ban goc de _sp != None nhung _KD chua dinh nghia -> NameError.
    _sp = None; _sp_dijkstra = None; _KD = None

try:
    from PIL import Image
except Exception:
    Image = None

# PATCH: canh bao 1 lan / tien trinh khi dung fallback thieu lib tuy chon.
_WARNED = set()
def _warn_once(key, msg):
    if key not in _WARNED:
        _WARNED.add(key); print(f'WARN: {msg}')

# ----------------------------------------------------------------------------
# 1. Đọc / ghi GLB
# ----------------------------------------------------------------------------
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
CT_INV = {np.dtype(v).str: k for k, v in CT.items()}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
TYPE_OF = {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4', 16: 'MAT4'}


class GLB:
    def __init__(self, path):
        raw = open(path, 'rb').read()
        if raw[:4] != b'glTF':
            raise SystemExit(f'{path}: không phải file .glb (binary glTF)')
        off, chunks = 12, []
        while off < len(raw):
            ln, _t = struct.unpack('<II', raw[off:off + 8])
            chunks.append(raw[off + 8:off + 8 + ln]); off += 8 + ln
        self.g = json.loads(chunks[0])
        self.bin = chunks[1] if len(chunks) > 1 else b''
        self.path = path
        self._cache = {}
        self.over = {}       # accessor index -> (ndarray, componentType, normalized)
        self.img_over = {}   # image index -> (bytes, mime)

    # đọc accessor thành numpy (float hoặc int tuỳ kiểu), hỗ trợ stride và sparse
    def acc(self, i, raw=False):
        if i in self.over:
            a, ct, nm = self.over[i]
            if nm and not raw:
                dt = np.dtype(CT[ct]); a = a.astype(np.float64) / np.iinfo(dt).max
                if np.issubdtype(dt, np.signedinteger): a = np.maximum(a, -1.0)
            return a
        key = (i, raw)
        if key in self._cache:
            return self._cache[key]
        a = self.g['accessors'][i]
        dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]; cnt = a['count']
        if 'bufferView' in a:
            bv = self.g['bufferViews'][a['bufferView']]
            o = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
            st = bv.get('byteStride', 0) or dt.itemsize * n
            buf = np.frombuffer(self.bin, dtype=np.uint8)
            idx = o + np.arange(cnt)[:, None] * st + np.arange(n * dt.itemsize)[None, :]
            arr = buf[idx].copy().view(dt).reshape(cnt, n)
        else:
            arr = np.zeros((cnt, n), dt)
        if 'sparse' in a:
            sp = a['sparse']; c = sp['count']
            ib = self.g['bufferViews'][sp['indices']['bufferView']]
            idt = np.dtype(CT[sp['indices']['componentType']])
            ii = np.frombuffer(self.bin, idt, c, ib.get('byteOffset', 0) + sp['indices'].get('byteOffset', 0))
            vb = self.g['bufferViews'][sp['values']['bufferView']]
            vv = np.frombuffer(self.bin, dt, c * n, vb.get('byteOffset', 0) + sp['values'].get('byteOffset', 0)).reshape(c, n)
            arr = arr.copy(); arr[ii] = vv
        if not raw and a.get('normalized'):
            arr = arr.astype(np.float64) / np.iinfo(dt).max
            if np.issubdtype(dt, np.signedinteger):
                arr = np.maximum(arr, -1.0)
        self._cache[key] = arr
        return arr

    def set_acc(self, i, arr, ct=None, normalized=False):
        arr = np.ascontiguousarray(arr)
        if ct is None:
            ct = CT_INV[arr.dtype.str]
        self.over[i] = (arr, ct, normalized)
        self._cache.pop((i, False), None); self._cache.pop((i, True), None)

    def new_acc(self, arr, ct=None, normalized=False):
        arr = np.ascontiguousarray(arr)
        if arr.ndim == 1:
            arr = arr[:, None]
        self.g['accessors'].append({'componentType': ct or CT_INV[arr.dtype.str], 'count': len(arr),
                                    'type': TYPE_OF[arr.shape[1]]})
        i = len(self.g['accessors']) - 1
        self.set_acc(i, arr, ct, normalized)
        return i

    # ---- ghi lại: đóng gói lại toàn bộ buffer, bỏ accessor/bufferView không dùng
    def save(self, path, generator_note=None):
        g = json.loads(json.dumps(self.g))
        used = set()

        def use(i):
            if i is not None:
                used.add(i)
        for m in g.get('meshes', []):
            for p in m['primitives']:
                for v in p['attributes'].values(): use(v)
                use(p.get('indices'))
                for t in p.get('targets', []):
                    for v in t.values(): use(v)
        for s in g.get('skins', []):
            use(s.get('inverseBindMatrices'))
        for an in g.get('animations', []):
            for s in an['samplers']:
                use(s['input']); use(s['output'])
        order = sorted(used); remap = {o: n for n, o in enumerate(order)}

        out = bytearray(); views = []

        def add_view(data, stride=None, target=None):
            while len(out) % 4:
                out.extend(b'\0')
            v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
            if stride: v['byteStride'] = stride
            if target: v['target'] = target
            out.extend(data); views.append(v)
            return len(views) - 1

        # mục đích của accessor -> target / cần stride
        role = {}
        for m in g.get('meshes', []):
            for p in m['primitives']:
                for v in p['attributes'].values(): role[v] = 'vertex'
                for t in p.get('targets', []):
                    for v in t.values(): role[v] = 'vertex'
                if p.get('indices') is not None: role[p['indices']] = 'index'

        new_accs = []
        for o in order:
            a = dict(self.g['accessors'][o])
            if o in self.over:
                arr, ct, nm = self.over[o]
            else:
                arr = self.acc(o, raw=True); ct = a['componentType']; nm = a.get('normalized', False)
            arr = np.ascontiguousarray(arr.astype(CT[ct]))
            n_out = NC[a['type']]
            if arr.shape[1] != n_out:  # ví dụ đã thêm cột đệm
                pass
            a.pop('sparse', None); a.pop('byteOffset', None)
            a['componentType'] = ct; a['count'] = len(arr)
            if nm: a['normalized'] = True
            else: a.pop('normalized', None)
            r = role.get(o)
            data = arr.tobytes(); stride = None
            if r == 'vertex':
                elem = arr.dtype.itemsize * arr.shape[1]
                if elem % 4:  # glTF: stride của vertex attribute phải chia hết cho 4
                    pad = 4 - elem % 4
                    padded = np.zeros((len(arr), elem + pad), np.uint8)
                    padded[:, :elem] = arr.view(np.uint8).reshape(len(arr), elem)
                    data = padded.tobytes(); stride = elem + pad
            a['bufferView'] = add_view(data, stride, 34962 if r == 'vertex' else 34963 if r == 'index' else None)
            if r == 'vertex' and a['type'] == 'VEC3' and any(
                    p['attributes'].get('POSITION') == o for m in g['meshes'] for p in m['primitives']):
                a['min'] = arr.min(0).astype(float).tolist(); a['max'] = arr.max(0).astype(float).tolist()
            elif 'min' in a or r is None and a['type'] == 'SCALAR':
                a['min'] = arr.min(0).astype(float).tolist(); a['max'] = arr.max(0).astype(float).tolist()
            new_accs.append(a)

        def rm(i):
            return remap[i]
        for m in g.get('meshes', []):
            for p in m['primitives']:
                p['attributes'] = {k: rm(v) for k, v in p['attributes'].items()}
                if p.get('indices') is not None: p['indices'] = rm(p['indices'])
                if 'targets' in p: p['targets'] = [{k: rm(v) for k, v in t.items()} for t in p['targets']]
        for s in g.get('skins', []):
            if s.get('inverseBindMatrices') is not None: s['inverseBindMatrices'] = rm(s['inverseBindMatrices'])
        for an in g.get('animations', []):
            for s in an['samplers']:
                s['input'] = rm(s['input']); s['output'] = rm(s['output'])
        for ii, im in enumerate(g.get('images', [])):
            if ii in self.img_over:
                data, mime = self.img_over[ii]
                im['bufferView'] = add_view(data); im['mimeType'] = mime
            elif 'bufferView' in im:
                bv = self.g['bufferViews'][im['bufferView']]
                im['bufferView'] = add_view(self.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']])
        while len(out) % 4:
            out.extend(b'\0')
        g['accessors'] = new_accs; g['bufferViews'] = views
        g['buffers'] = [{'byteLength': len(out)}]
        if generator_note:
            g.setdefault('asset', {})['generator'] = (g['asset'].get('generator', '') + ' | ' + generator_note)[:250]
        js = json.dumps(g, separators=(',', ':'), ensure_ascii=False).encode('utf8')
        js += b' ' * ((4 - len(js) % 4) % 4)
        total = 12 + 8 + len(js) + 8 + len(out)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
            f.write(struct.pack('<II', len(out), 0x004E4942)); f.write(bytes(out))
        return total


# ----------------------------------------------------------------------------
# 2. Toán: quaternion, TRS, skinning (Linear Blend Skinning)
# ----------------------------------------------------------------------------
def q2m(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def trs(t, r, s):
    M = np.eye(4); M[:3, :3] = q2m(r) * np.asarray(s, float); M[:3, 3] = t
    return M


def slerp(a, b, u):
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = float(np.dot(a, b))
    if d < 0: b = -b; d = -d
    if d > 0.9995:
        r = a + (b - a) * u; return r / np.linalg.norm(r)
    th = math.acos(min(1.0, d))
    return (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)


def node_local(n, ov=None):
    if 'matrix' in n and not ov:
        return np.array(n['matrix'], float).reshape(4, 4).T
    t = n.get('translation', [0, 0, 0]); r = n.get('rotation', [0, 0, 0, 1]); s = n.get('scale', [1, 1, 1])
    if ov:
        t = ov.get('translation', t); r = ov.get('rotation', r); s = ov.get('scale', s)
    return trs(t, r, s)


class Rig:
    """Một skin: danh sách khớp, ma trận bind, lấy mẫu animation."""

    def __init__(self, glb, skin_index=0):
        self.glb = glb; g = glb.g
        self.nodes = g['nodes']; self.parent = {}
        for i, n in enumerate(self.nodes):
            for c in n.get('children', []): self.parent[c] = i
        sk = g['skins'][skin_index]; self.joints = sk['joints']
        self.names = [self.nodes[j].get('name', f'joint{k}') for k, j in enumerate(self.joints)]
        if sk.get('inverseBindMatrices') is not None:
            self.ibm = glb.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        else:
            self.ibm = np.tile(np.eye(4), (len(self.joints), 1, 1))
        self.bind = np.linalg.inv(self.ibm)  # vị trí/hướng khớp lúc bind (không gian mesh)
        jset = set(self.joints)
        self.jparent = {}
        for k, j in enumerate(self.joints):
            p = self.parent.get(j)
            while p is not None and p not in jset: p = self.parent.get(p)
            self.jparent[k] = self.joints.index(p) if p is not None else -1

    def world(self, i, ov, cache):
        if i in cache: return cache[i]
        M = node_local(self.nodes[i], ov.get(i))
        if i in self.parent: M = self.world(self.parent[i], ov, cache) @ M
        cache[i] = M; return M

    def sample(self, anim, t):
        ov = {}
        for c in anim['channels']:
            node = c['target'].get('node'); path = c['target']['path']
            if node is None or path == 'weights': continue
            sm = anim['samplers'][c['sampler']]
            T = self.glb.acc(sm['input']).ravel().astype(float); V = self.glb.acc(sm['output']).astype(float)
            interp = sm.get('interpolation', 'LINEAR')
            if interp == 'CUBICSPLINE': V = V.reshape(len(T), 3, -1)[:, 1]
            if len(T) == 1 or t <= T[0]: v = V[0]
            elif t >= T[-1]: v = V[-1]
            else:
                k = int(np.searchsorted(T, t) - 1)
                if interp == 'STEP': v = V[k]
                else:
                    u = (t - T[k]) / (T[k + 1] - T[k])
                    v = slerp(V[k], V[k + 1], u) if path == 'rotation' else V[k] * (1 - u) + V[k + 1] * u
            ov.setdefault(node, {})[path] = list(v)
        return ov

    def skin_mats(self, ov):
        cache = {}
        return np.stack([self.world(j, ov, cache) @ self.ibm[k] for k, j in enumerate(self.joints)])

    def duration(self, anim):
        return max(float(self.glb.acc(s['input']).max()) for s in anim['samplers'])


def image_px_size(buf):
    """Kích thước pixel (w, h) của ảnh JPEG/PNG/WebP từ bytes thô (không giải nén
    pixel) — đọc header: JPEG quét marker tới SOF0/1/2, PNG đọc IHDR, WebP đọc VP8X/VP8L.
    Trả (None, None) nếu không đọc được. Dùng cho G.texel_density (px/m) và U2."""
    if not buf: return (None, None)
    b = bytes(buf[:64]) if len(buf) < 64 else bytes(buf)
    if b[:3] == b'\xff\xd8\xff':
        i = 2
        while i < len(buf) - 9:
            if buf[i] != 0xFF: i += 1; continue
            m = buf[i + 1]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack('>HH', bytes(buf[i + 5:i + 9])); return (int(w), int(h))
            if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7: i += 2; continue
            ln = struct.unpack('>H', bytes(buf[i + 2:i + 4]))[0]
            if ln < 2: break
            i += 2 + ln
        return (None, None)
    if b[:8] == b'\x89PNG\r\n\x1a\n' and len(buf) >= 24:
        w, h = struct.unpack('>II', bytes(buf[16:24])); return (int(w), int(h))
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        if b[12:16] == b'VP8X' and len(buf) >= 30:
            w = 1 + (b[24] | (b[25] << 8) | (b[26] << 16)); h = 1 + (b[27] | (b[28] << 8) | (b[29] << 16))
            return (int(w), int(h))
        if b[12:16] == b'VP8 ' and len(buf) >= 24:
            w = b[20] | (b[21] << 8); h = b[22] | (b[23] << 8)
            return (int(w), int(h))
    return (None, None)


def lbs(P, J, W, M):
    """Linear Blend Skinning: v' = Σ_i w_i · (M_i · v)."""
    Ph = np.c_[P, np.ones(len(P))]
    out = np.zeros((len(P), 3))
    for k in range(J.shape[1]):
        out += W[:, k:k + 1] * np.einsum('nij,nj->ni', M[J[:, k]], Ph)[:, :3]
    return out


# ----------------------------------------------------------------------------
# 3. Gom dữ liệu mesh của một skin (nhiều primitive) + hàn đỉnh trùng vị trí
# ----------------------------------------------------------------------------
def weld_ids(P, eps):
    """Gộp đỉnh cách nhau ≤ eps (union-find). Làm tròn theo lưới sẽ bỏ sót cặp đỉnh nằm hai bên mép ô."""
    n = len(P); par = np.arange(n)

    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    if _sp is not None:
        pairs = _KD(P).query_pairs(eps, output_type='ndarray')
    else:  # 2 lưới lệch nửa ô: mọi cặp gần nhau đều chung ô ở ít nhất 1 lưới
        # PATCH: bao ro khi dung fallback khong-scipy.
        _warn_once('scipy', 'thieu scipy — weld_ids dung luoi numpy thay cKDTree (cham hon, ket qua tuong duong)')
        pairs = []
        for off in (0.0, 0.5):
            key = np.floor(P / (2 * eps) + off).astype(np.int64)
            _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
            o = np.argsort(inv, kind='stable'); s = inv[o]
            same = np.where(s[1:] == s[:-1])[0]
            pairs.append(np.stack([o[same], o[same + 1]], 1))
        pairs = np.concatenate(pairs)
        pairs = pairs[np.linalg.norm(P[pairs[:, 0]] - P[pairs[:, 1]], axis=1) <= eps]
    for a, b in pairs:
        ra, rb = f(a), f(b)
        if ra != rb: par[rb] = ra
    roots = np.array([f(i) for i in range(n)])
    _, inv = np.unique(roots, return_inverse=True)
    return inv.ravel()


class SkinMesh:
    def __init__(self, glb, skin_index=0, weld_eps=1e-5):
        g = glb.g; self.glb = glb; self.prims = []
        meshes = {n['mesh'] for n in g['nodes'] if n.get('skin') == skin_index and 'mesh' in n}
        P, N, J, W, F = [], [], [], [], []; off = 0
        for mi in sorted(meshes):
            for pi, p in enumerate(g['meshes'][mi]['primitives']):
                at = p['attributes']
                if 'JOINTS_0' not in at or p.get('mode', 4) != 4: continue
                pos = glb.acc(at['POSITION']).astype(float)
                nrm = glb.acc(at['NORMAL']).astype(float) if 'NORMAL' in at else np.zeros_like(pos)
                js = [glb.acc(at[k], raw=True).astype(int) for k in sorted(at) if k.startswith('JOINTS_')]
                ws = [glb.acc(at[k]).astype(float) for k in sorted(at) if k.startswith('WEIGHTS_')]
                jj = np.concatenate(js, 1); ww = np.concatenate(ws, 1)
                idx = glb.acc(p['indices']).ravel().astype(int) if p.get('indices') is not None else np.arange(len(pos))
                P.append(pos); N.append(nrm); J.append(jj); W.append(ww); F.append(idx.reshape(-1, 3) + off)
                self.prims.append((mi, pi, off, len(pos))); off += len(pos)
        if not self.prims:
            raise SystemExit('Không tìm thấy primitive có JOINTS_0 cho skin này.')
        width = max(j.shape[1] for j in J)
        J = [np.pad(j, ((0, 0), (0, width - j.shape[1]))) for j in J]
        W = [np.pad(w, ((0, 0), (0, width - w.shape[1]))) for w in W]
        self.P = np.concatenate(P); self.N = np.concatenate(N)
        self.J = np.concatenate(J); self.W = np.concatenate(W); self.F = np.concatenate(F)
        # hàn: các đỉnh cùng vị trí (tách do UV seam / hard edge / ranh giới material)
        eps = weld_eps * max(1.0, float(np.ptp(self.P[:, 1])))
        self.inv = weld_ids(self.P, max(eps, getattr(glb, 'weld_eps_abs', 0.0)))
        self.nW = int(self.inv.max()) + 1
        self.Pw = np.zeros((self.nW, 3)); self.Pw[self.inv] = self.P
        Nw = np.zeros((self.nW, 3)); np.add.at(Nw, self.inv, self.N)
        self.Nw = Nw / (np.linalg.norm(Nw, axis=1, keepdims=True) + 1e-12)
        self.Fw = self.inv[self.F]
        E = np.concatenate([self.Fw[:, [0, 1]], self.Fw[:, [1, 2]], self.Fw[:, [2, 0]]])
        E = np.sort(E, 1); E = E[E[:, 0] != E[:, 1]]
        self.Ew, self.Ecount = np.unique(E, axis=0, return_counts=True)
        self.height = float(np.ptp(self.P[:, 1])) or float(np.ptp(self.P).max()) or 1.0

    def dense(self, nJ, J=None, W=None):
        J = self.J if J is None else J; W = self.W if W is None else W
        D = np.zeros((len(J), nJ))
        np.add.at(D, (np.repeat(np.arange(len(J)), J.shape[1]), J.ravel()), W.ravel())
        return D

    def components(self):
        par = np.arange(self.nW)

        def f(x):
            r = x
            while par[r] != r: r = par[r]
            while par[x] != r: par[x], x = r, par[x]
            return r
        for a, b in self.Ew:
            ra, rb = f(a), f(b)
            if ra != rb: par[rb] = ra
        lab = np.array([f(i) for i in range(self.nW)])
        _, lab = np.unique(lab, return_inverse=True)
        return lab.ravel()


def dequantize_view(glb):
    """Chỉ dùng khi PHÂN TÍCH file đã lượng tử hoá: đổi POSITION int → mét và IBM' → IBM trong bộ nhớ.
    Với mesh skin: IBM' = IBM·D  ⇒  D = Bind·IBM' (Bind = world tư thế nghỉ),  p = D·q."""
    g = glb.g; done = False
    for si, sk in enumerate(g.get('skins', [])):
        for n in g['nodes']:
            if n.get('skin') != si or 'mesh' not in n: continue
            # FIX OOM (2026-12-01): tính D MỘT LẦN từ IBM gốc, TRƯỚC khi chạm
            # vào bất kỳ accessor nào. Bản cũ tính lại D sau mỗi primitive,
            # nhưng IBM đã bị ghi đè bằng IBM đã giải lượng tử sau primitive
            # đầu → D thành ma trận đơn vị, primitive thứ 2 giữ nguyên số int
            # thô (±5.898 m) rồi nổ RAM (exit 137) trên file nhiều primitive
            # đã lượng tử (vd. boss1_rigged_v4_opt_sharp.glb).
            rig = Rig(glb, si)
            Wr = np.stack([rig.world(j, {}, {}) for j in rig.joints])
            Ds = Wr @ rig.ibm; D = np.median(Ds, axis=0)
            node_done = False
            for p in g['meshes'][n['mesh']]['primitives']:
                pa = p['attributes']['POSITION']
                if g['accessors'][pa]['componentType'] == 5126: continue
                q = glb.acc(pa).astype(float)
                glb.weld_eps_abs = 1.5 * float(np.abs(D[:3, :3]).max())   # 1.5 bước lượng tử
                glb.set_acc(pa, (q @ D[:3, :3].T + D[:3, 3]).astype(np.float32), 5126)
                node_done = True
            if node_done and sk.get('inverseBindMatrices') is not None:
                IBM = rig.ibm @ np.linalg.inv(D)
                glb.set_acc(sk['inverseBindMatrices'], IBM.transpose(0, 2, 1).reshape(-1, 16).astype(np.float32), 5126)
            done = done or node_done
    return done


# ----------------------------------------------------------------------------
# 4. Đồ thị & khoảng cách geodesic (scipy nếu có, không thì heapq)
# ----------------------------------------------------------------------------
def graph_dijkstra(nW, E, L, seeds):
    if _sp is not None:
        G = _sp.coo_matrix((np.r_[L, L], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(nW, nW)).tocsr()
        return _sp_dijkstra(G, indices=seeds, min_only=True)
    # PATCH: bao ro khi dung fallback khong-scipy.
    _warn_once('scipy', 'thieu scipy — graph_dijkstra dung heapq thuan Python (cham hon scipy.sparse)')
    adj = [[] for _ in range(nW)]
    for (a, b), l in zip(E.tolist(), L.tolist()):
        adj[a].append((b, l)); adj[b].append((a, l))
    D = np.full(nW, np.inf); h = []
    for s in seeds:
        D[s] = 0; h.append((0.0, int(s)))
    heapq.heapify(h)
    while h:
        d, u = heapq.heappop(h)
        if d > D[u]: continue
        for v, l in adj[u]:
            nd = d + l
            if nd < D[v]: D[v] = nd; heapq.heappush(h, (nd, v))
    return D


def knn(points, queries, k):
    if _sp is not None:
        return _KD(points).query(queries, k=k)
    # PATCH: bao ro khi dung fallback khong-scipy.
    _warn_once('scipy', 'thieu scipy — knn dung brute-force numpy theo khoi 256 (cham hon, ton RAM hon cKDTree)')
    idx = np.zeros((len(queries), k), int); dist = np.zeros((len(queries), k))
    for s in range(0, len(queries), 256):
        q = queries[s:s + 256]
        d = ((q[:, None, :] - points[None, :, :]) ** 2).sum(-1)
        ii = np.argpartition(d, k - 1, axis=1)[:, :k]
        dd = np.take_along_axis(d, ii, 1); o = np.argsort(dd, 1)
        idx[s:s + 256] = np.take_along_axis(ii, o, 1); dist[s:s + 256] = np.sqrt(np.take_along_axis(dd, o, 1))
    return dist, idx


def laplacian_smooth(Wd, E, nW, iters, lam=0.5):
    if iters <= 0: return Wd
    deg = np.bincount(E.ravel(), minlength=nW).astype(float); deg[deg == 0] = 1
    for _ in range(iters):
        acc = np.zeros_like(Wd)
        np.add.at(acc, E[:, 0], Wd[E[:, 1]]); np.add.at(acc, E[:, 1], Wd[E[:, 0]])
        Wd = (1 - lam) * Wd + lam * acc / deg[:, None]
    return Wd


def top_k(Wd, k=4, prune=0.02):
    idx = np.argsort(-Wd, 1)[:, :k]
    val = np.take_along_axis(Wd, idx, 1); val[val < prune] = 0
    s = val.sum(1, keepdims=True); s[s == 0] = 1
    val = val / s; idx[val == 0] = 0
    return idx, val


# ----------------------------------------------------------------------------
# 4b. Nhận diện vai trò xương (Mixamo, Unreal, Unity, Rigify, Blender, Tripo/Meshy…)
# ----------------------------------------------------------------------------
ROLE_PATTERNS = [
    ('toe', r'toe|ball'), ('foot', r'foot|ankle'),
    ('upperleg', r'upleg|thigh|upperleg|upper_leg|hip(?!s)'),
    ('lowerleg', r'calf|shin|lowerleg|lower_leg|knee|(?<!up)leg'),
    ('hand', r'hand|wrist|palm'), ('lowerarm', r'forearm|lowerarm|lower_arm|elbow'),
    ('upperarm', r'upperarm|upper_arm|(?<!fore)arm'), ('shoulder', r'shoulder|clavicle|collar'),
    ('hips', r'hips|pelvis|^hip$'), ('head', r'head'), ('neck', r'neck'),
    ('chest', r'chest|upperchest|spine0?[23]|spine_0?[23]|ribcage|torso'), ('spine', r'spine|abdomen|waist'),
    ('tail', r'tail'), ('jaw', r'jaw|mouth'),
]


def side_of(name):
    t = [x for x in re.split(r'[._\-:\s]+', name) if x]
    low = name.lower().replace('mixamorig:', '')
    if any(x in ('L', 'l', 'Left', 'left', 'LEFT') for x in t) or low.startswith('left') or re.search(r'(?<![a-z])l_', low):
        return 'L'
    if any(x in ('R', 'r', 'Right', 'right', 'RIGHT') for x in t) or low.startswith('right') or re.search(r'(?<![a-z])r_', low):
        return 'R'
    return ''


def role_of(name):
    n = name.lower()
    for pre in ('mixamorig:', 'mixamorig_', 'def-', 'def_', 'bip01 ', 'bip001 ', 'cc_base_', 'j_bip_c_', 'j_bip_l_', 'j_bip_r_'):
        n = n.replace(pre, '')
    n = re.sub(r'(^|[._\-\s])(l|r|left|right)([._\-\s]|$)', ' ', n)
    n = re.sub(r'^(left|right)', '', n).replace(' ', '')
    n = re.sub(r'(left|right)$', '', n)
    for role, pat in ROLE_PATTERNS:
        if re.search(pat, n):
            return role
    return None


def map_roles(names):
    roles = {}
    for k, nm in enumerate(names):
        r = role_of(nm)
        if not r: continue
        key = r + ('_' + side_of(nm) if side_of(nm) else '')
        if r in ('spine', 'chest', 'tail', 'neck') and key in roles:
            continue  # giữ xương đầu tiên của chuỗi
        roles.setdefault(key, k)
    return roles



# ----------------------------------------------------------------------------
# 5. PHÂN TÍCH
# ----------------------------------------------------------------------------
def seam_gap(inv, nW, X):
    mn = np.full((nW, 3), np.inf); mx = np.full((nW, 3), -np.inf)
    np.minimum.at(mn, inv, X); np.maximum.at(mx, inv, X)
    return np.linalg.norm(mx - mn, axis=1)


def analyze(glb, frames=10, verbose=True):
    g = glb.g; rep = {'file': os.path.basename(glb.path), 'skins': []}
    rep['size_bytes'] = os.path.getsize(glb.path)
    rep['images'] = [{'name': im.get('name'), 'mime': im.get('mimeType'),
                      'bytes': g['bufferViews'][im['bufferView']]['byteLength'] if 'bufferView' in im else None}
                     for im in g.get('images', [])]
    if not g.get('skins'):
        rep['note'] = 'File không có skin (chưa rig).'; return rep
    if dequantize_view(glb): rep['quantized'] = True
    for si in range(len(g['skins'])):
        rig = Rig(glb, si); sm = SkinMesh(glb, si); nJ = len(rig.joints)
        D = sm.dense(nJ)
        s = {'skin': si, 'joints': nJ, 'joint_names': rig.names,
             'verts': len(sm.P), 'tris': len(sm.F), 'welded_verts': sm.nW,
             'height': round(sm.height, 4)}
        ws = sm.W.sum(1)
        s['unweighted'] = int((ws < 1e-6).sum())
        s['not_normalized'] = int((np.abs(ws - 1) > 0.01).sum())
        s['max_influences'] = int((sm.W > 1e-4).sum(1).max())
        # 1) seam: đỉnh trùng vị trí nhưng weight khác
        Dw_min = np.full((sm.nW, nJ), np.inf); Dw_max = np.full((sm.nW, nJ), -np.inf)
        np.minimum.at(Dw_min, sm.inv, D); np.maximum.at(Dw_max, sm.inv, D)
        diff = (Dw_max - Dw_min).max(1)
        dup = np.bincount(sm.inv, minlength=sm.nW) > 1
        s['seam_groups'] = int(dup.sum()); s['seam_weight_mismatch'] = int((diff[dup] > 0.01).sum())
        s['seam_mismatch_max'] = round(float(diff.max()), 4)
        # 2) đảo rời
        lab = sm.components(); cnt = np.bincount(lab)
        s['islands'] = int(len(cnt)); s['island_sizes'] = sorted(cnt.tolist(), reverse=True)[:8]
        s['open_edges'] = int((sm.Ecount == 1).sum()); s['nonmanifold_edges'] = int((sm.Ecount > 2).sum())
        # 3) xương chi phối
        dom = np.argmax(D, 1)
        # weight gán nhầm: xương chi phối không nằm trong 3 xương gần nhất (theo đoạn xương)
        seg = bone_segments(rig, sm, ['root', 'armature', '*_end', '*ik*'])
        Dseg = np.full((len(sm.P), nJ), np.inf)
        for k, (a0, t0) in seg.items(): Dseg[:, k] = segdist(sm.P, a0, t0)
        near3 = np.argsort(Dseg, 1)[:, :3]
        s['misassigned_pct'] = round(100 * float((near3 != dom[:, None]).all(1).mean()), 2)
        s['dominant'] = {rig.names[k]: int(v) for k, v in zip(*np.unique(dom, return_counts=True))}
        s['unused_joints'] = [rig.names[k] for k in range(nJ) if D[:, k].max() < 1e-4]
        # 4) bind pose
        X0 = lbs(sm.P, sm.J, sm.W, rig.skin_mats({}))
        s['bind_pose_error'] = float(np.abs(X0 - sm.P).max())
        # 5) từng animation: khe seam, giãn cạnh, loop
        E = np.unique(np.sort(np.concatenate([sm.F[:, [0, 1]], sm.F[:, [1, 2]], sm.F[:, [2, 0]]]), 1), axis=0)
        L0 = np.linalg.norm(sm.P[E[:, 0]] - sm.P[E[:, 1]], axis=1); ok = L0 > 1e-6 * sm.height
        E, L0 = E[ok], L0[ok]
        anims = []
        for an in g.get('animations', []):
            dur = rig.duration(an); gmax = 0; smax = 0; nbad = 0
            for t in np.linspace(0, dur, frames):
                X = lbs(sm.P, sm.J, sm.W, rig.skin_mats(rig.sample(an, t)))
                gmax = max(gmax, float(seam_gap(sm.inv, sm.nW, X).max()))
                st = np.abs(np.log(np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1) / L0 + 1e-12))
                smax = max(smax, float(np.percentile(st, 99.9))); nbad = max(nbad, int((st > math.log(2)).sum()))
            X0a = lbs(sm.P, sm.J, sm.W, rig.skin_mats(rig.sample(an, 0)))
            X1a = lbs(sm.P, sm.J, sm.W, rig.skin_mats(rig.sample(an, dur)))
            looping = bool(re.search(r'idle|run|walk|loop|cycle|fly|swim', str(an.get('name')), re.I))
            keys = sum(int(g['accessors'][x['input']]['count']) for x in an['samplers'])
            anims.append({'name': an.get('name'), 'duration': round(dur, 3), 'channels': len(an['channels']),
                          'keys': keys, 'seam_gap_pct': round(100 * gmax / sm.height, 3),
                          'stretch_p999': round(math.exp(smax), 2), 'edges_over_2x': nbad,
                          'loop_mismatch_pct': round(100 * float(np.linalg.norm(X0a - X1a, axis=1).max()) / sm.height, 3) if looping else None})
        s['animations'] = anims
        # khuyến nghị
        rec = []
        if s['seam_weight_mismatch']: rec.append('fix --mode weld (tối thiểu) để đóng khe seam')
        if s['misassigned_pct'] > 10:
            rec.append(f"fix --mode rebuild: {s['misassigned_pct']}% đỉnh bị gán vào xương ở xa (weight sai vùng)")
        for a in anims:
            if a['loop_mismatch_pct'] and a['loop_mismatch_pct'] > 0.5:
                rec.append(f"{a['name']}: frame đầu ≠ frame cuối ({a['loop_mismatch_pct']}%), vòng lặp sẽ giật")
        if s['max_influences'] > 4: rec.append('giới hạn 4 influence/đỉnh')
        if s['islands'] > 1: rec.append(f"{s['islands'] - 1} mảnh rời: cho đi theo bề mặt gần nhất")
        s['recommend'] = rec
        rep['skins'].append(s)
    if verbose: print_report(rep)
    return rep


def print_report(rep):
    print(f"\n== {rep['file']}  ({rep['size_bytes'] / 1e6:.2f} MB)")
    for s in rep['skins']:
        print(f" skin {s['skin']}: {s['joints']} khớp, {s['verts']} đỉnh ({s['welded_verts']} sau hàn), {s['tris']} tam giác")
        print(f"  seam lệch weight: {s['seam_weight_mismatch']}/{s['seam_groups']} (max {s['seam_mismatch_max']})"
              f" | đảo rời: {s['islands']} | cạnh hở: {s['open_edges']} | influence max: {s['max_influences']}")
        print(f"  weight gán nhầm xương ở xa: {s['misassigned_pct']}% đỉnh")
        if s['unused_joints']: print('  khớp không có đỉnh:', ', '.join(s['unused_joints']))
        print(f"  {'animation':16s} {'dài(s)':>7s} {'keys':>6s} {'khe%':>7s} {'giãn':>6s} {'cạnh>2x':>8s} {'loop%':>7s}")
        for a in s['animations']:
            print(f"  {str(a['name'])[:16]:16s} {a['duration']:7.2f} {a['keys']:6d} {a['seam_gap_pct']:7.2f}"
                  f" {a['stretch_p999']:6.1f} {a['edges_over_2x']:8d} {'-' if a['loop_mismatch_pct'] is None else format(a['loop_mismatch_pct'], '7.2f'):>7s}")
        for r in s['recommend']: print('  → ' + r)


# ----------------------------------------------------------------------------
# 6. SỬA SKIN WEIGHTS
# ----------------------------------------------------------------------------
def parse_lock(spec):
    """'Hips:z<-0.10,y<0.42' -> (bone, [(axis, op, value)])  — toạ độ theo tỉ lệ chiều cao nếu có hậu tố h."""
    bone, conds = spec.split(':', 1); out = []
    for c in conds.split(','):
        m = re.match(r'\s*([xyz])\s*([<>])\s*(-?[\d.]+)\s*$', c)
        if not m: raise SystemExit(f'--lock sai cú pháp: {c}')
        out.append(('xyz'.index(m[1]), m[2], float(m[3])))
    return bone.strip(), out


def bone_segments(rig, sm, exclude):
    """Mỗi khớp -> đoạn thẳng (đầu, đuôi) trong không gian bind."""
    nJ = len(rig.joints); head = rig.bind[:, :3, 3]
    children = {k: [c for c in range(nJ) if rig.jparent[c] == k] for k in range(nJ)}

    def subtree(k):
        return 1 + sum(subtree(c) for c in children[k])
    seg = {}
    for k in range(nJ):
        nm = rig.names[k]
        if any(fnmatch.fnmatch(nm.lower(), e.lower()) for e in exclude):
            continue
        ch = children[k]
        if ch:
            # nhiều con (Hips, Chest): chọn nhánh lớn nhất = cột sống
            c = max(ch, key=subtree) if len(ch) > 1 else ch[0]
            tail = head[c]
            if np.linalg.norm(tail - head[k]) < 1e-6 * sm.height:
                tail = head[k] + rig.bind[k, :3, 1] * 0.05 * sm.height
        else:
            p = rig.jparent[k]
            plen = np.linalg.norm(head[k] - head[p]) if p >= 0 else 0.1 * sm.height
            ln = max(0.6 * plen, 0.08 * sm.height)
            if 'head' in nm.lower(): ln = max(ln, 0.22 * sm.height)
            ax = rig.bind[k, :3, 1]; ax = ax / (np.linalg.norm(ax) + 1e-12)
            tail = head[k] + ax * ln
        seg[k] = (head[k], tail)
    return seg


def segdist(X, a, t):
    v = t - a
    u = np.clip(((X - a) @ v) / (v @ v + 1e-12), 0, 1)
    return np.linalg.norm(X - (a + u[:, None] * v), axis=1)


def fix_weights(glb, mode='rebuild', smooth=6, power=4.0, locks=(), exclude=('root', 'armature', '*_end', '*ik*'),
                max_inf=4, verbose=True):
    """Làm lại skin weights (công thức Claude Pro): CHỈ ghi lại JOINTS_0/WEIGHTS_0
    (hàn seam, tính lại weight theo khoảng cách geodesic, khoá vùng, làm mượt,
    top-4 + chuẩn hoá Σw=1) — KHÔNG động mesh/UV/texture/animation."""
    g = glb.g
    for si in range(len(g.get('skins', []))):
        rig = Rig(glb, si); sm = SkinMesh(glb, si); nJ = len(rig.joints); nW = sm.nW
        E = sm.Ew; L = np.linalg.norm(sm.Pw[E[:, 0]] - sm.Pw[E[:, 1]], axis=1) + 1e-9
        lab = sm.components(); main = np.bincount(lab).argmax(); mainv = np.where(lab == main)[0]
        # Bước 1: hàn weight = trung bình các bản sao cùng vị trí
        D = sm.dense(nJ); cnt = np.bincount(sm.inv, minlength=nW)
        Ww = np.zeros((nW, nJ)); np.add.at(Ww, sm.inv, D); Ww /= cnt[:, None]
        if mode == 'rebuild':
            seg = bone_segments(rig, sm, exclude)
            Dall = np.full((nW, nJ), np.inf)
            for k, (a, t) in seg.items(): Dall[:, k] = segdist(sm.Pw, a, t)
            Dg = np.full((nW, nJ), np.inf)
            for k, (a, t) in seg.items():
                pts = a + np.linspace(0.05, 0.95, 24)[:, None] * (t - a)
                kk = min(12, len(mainv))
                _, nn = knn(sm.Pw[mainv], pts, kk); cand = mainv[nn.ravel()]
                pp = np.repeat(pts, kk, 0)
                good = (Dall[cand].argmin(1) == k) & (np.einsum('ij,ij->i', sm.Nw[cand], sm.Pw[cand] - pp) > 0)
                seeds = np.unique(cand[good]) if good.any() else np.unique(cand)
                Dg[:, k] = graph_dijkstra(nW, E, L, seeds)
                if verbose: print(f'   {rig.names[k]:16s} seeds={len(seeds)}')
            # Công thức: w_ij ∝ 1 / (d_geo + ½ d_euclid)^p
            Dc = Dg + 0.5 * Dall
            w = np.where(np.isfinite(Dc), 1.0 / np.maximum(Dc, 1e-5 * sm.height) ** power, 0)
            s = w.sum(1, keepdims=True)
            Ww = np.where(s > 0, w / np.maximum(s, 1e-30), Ww)
        # Bước 3: khoá vùng (đuôi, áo choàng không có xương...)
        for spec in locks:
            bone, conds = parse_lock(spec)
            if bone not in rig.names: raise SystemExit(f'--lock: không có xương {bone}')
            m = np.ones(nW)
            ramp = 0.05 * sm.height
            for ax, op, val in conds:
                x = sm.Pw[:, ax]
                m *= np.clip(((val - x) if op == '<' else (x - val)) / ramp + 0.5, 0, 1)
            oh = np.zeros(nJ); oh[rig.names.index(bone)] = 1
            Ww = Ww * (1 - m[:, None]) + oh * m[:, None]
            if verbose: print(f'   lock {bone}: {int((m > 0.5).sum())} đỉnh')
        # Bước 4: làm mượt Laplacian trên đồ thị đã hàn
        Ww = laplacian_smooth(Ww, E, nW, smooth)
        # Bước 5: mảnh rời đi theo bề mặt thân gần nhất (cứng, 1 bộ weight)
        for c in range(lab.max() + 1):
            if c == main: continue
            vs = np.where(lab == c)[0]
            _, nn = knn(sm.Pw[mainv], sm.Pw[vs], min(8, len(mainv)))
            Ww[vs] = Ww[mainv[nn.ravel()]].mean(0)
        # Bước 6: top-4, chuẩn hoá Σw = 1
        idx, val = top_k(Ww, max_inf)
        Jn = idx[sm.inv]; Wn = val[sm.inv]
        # ghi về từng primitive
        for (mi, pi, off, n) in sm.prims:
            p = g['meshes'][mi]['primitives'][pi]; at = p['attributes']
            for k in [k for k in at if re.match(r'(JOINTS|WEIGHTS)_[1-9]', k)]: del at[k]
            jt = np.uint8 if nJ < 256 else np.uint16
            glb.set_acc(at['JOINTS_0'], Jn[off:off + n].astype(jt))
            glb.set_acc(at['WEIGHTS_0'], Wn[off:off + n].astype(np.float32))
        if verbose: print(f' skin {si}: đã sửa ({mode}), {nW} đỉnh hàn, {lab.max()} mảnh rời')



def _mirror_bone_map(names):
    """Map xương trái <-> phải theo tên (Left/Right, _L/_R, .L/.R, ' L'/' R', L_/R_).
    Chỉ map khi cả 2 phía đều tồn tại trong rig."""
    m = {}
    subs = [('Left', 'Right'), ('left', 'right'), ('_L', '_R'), ('.L', '.R'),
            (' L', ' R'), ('L_', 'R_'), ('l_', 'r_')]
    idx = {n: i for i, n in enumerate(names)}
    for n in names:
        for a, b in subs:
            if a in n:
                o = n.replace(a, b)
                if o in idx and o != n:
                    m[names.index(n)] = idx[o]
                    break
    return m


def symmetrize_weights(glb, verbose=True):
    """Làm đối xứng skin weights qua mặt phẳng X=0 (công thức Claude Pro):
    đỉnh i lấy weight của đỉnh đối xứng j (vị trí -x, y, z) với xương trái/phải
    hoán đổi cho nhau; xương không có cặp (cột sống, hông, đầu) giữ nguyên.
    CHỈ động JOINTS_0/WEIGHTS_0 — không động mesh/UV/texture/animation.
    MẶC ĐỊNH TẮT trong `fix` (--symmetrize mới bật): làm đối xứng weight khiến
    mesh biến dạng nặng hơn khi model không thật sự đối xứng."""
    g = glb.g; total_paired = 0; total_kept = 0
    for si in range(len(g.get('skins', []))):
        rig = Rig(glb, si); sm = SkinMesh(glb, si); nJ = len(rig.joints); nW = sm.nW
        mirror = _mirror_bone_map(rig.names)
        if not mirror:
            if verbose: print(f' skin {si}: không có cặp xương trái/phải — bỏ qua symmetrize')
            continue
        Ww = np.zeros((nW, nJ)); np.add.at(Ww, sm.inv, sm.dense(nJ))
        Ww /= np.bincount(sm.inv, minlength=nW)[:, None]
        Q = sm.Pw.copy(); Q[:, 0] *= -1
        dist, nn = knn(sm.Pw, Q, 1)
        # knn k=1 trả mảng 1 chiều (cả scipy lẫn fallback) — ép về (nW, 1)
        dist = np.asarray(dist).reshape(-1, 1); nn = np.asarray(nn).reshape(-1, 1)
        tol = max(0.005 * sm.height, 0.005)
        partner = nn[:, 0]; has = dist[:, 0] < tol
        Wnew = Ww.copy()
        swap = np.arange(nJ)
        for k, mk in mirror.items(): swap[k] = mk
        # đỉnh có cặp đối xứng: lấy weight đỉnh đối xứng, hoán đổi xương L/R
        Wnew[has] = Ww[partner[has]][:, swap]
        idx, val = top_k(Wnew, 4)
        Jn = idx[sm.inv]; Wn = val[sm.inv]
        for (mi, pi, off, n) in sm.prims:
            p = g['meshes'][mi]['primitives'][pi]; at = p['attributes']
            for k in [k for k in at if re.match(r'(JOINTS|WEIGHTS)_[1-9]', k)]: del at[k]
            jt = np.uint8 if nJ < 256 else np.uint16
            glb.set_acc(at['JOINTS_0'], Jn[off:off + n].astype(jt))
            glb.set_acc(at['WEIGHTS_0'], Wn[off:off + n].astype(np.float32))
        total_paired += int(has.sum()); total_kept += int((~has).sum())
        if verbose: print(f' skin {si}: symmetrize {int(has.sum())} đỉnh có cặp đối xứng, {int((~has).sum())} đỉnh giữ nguyên')
    return dict(paired=total_paired, kept=total_kept)


# ----------------------------------------------------------------------------
# 6b. SỬA CẤU TRÚC (lỗi validator) và SỬA ANIMATION (IK chân, gối/khuỷu ngược, xuyên đất)
# ----------------------------------------------------------------------------
def _safe_empty_nodes(g):
    """Node rỗng THỪA theo định nghĩa an toàn (cùng luật GEN_S1_node_empty):
    đồng thời không mesh, không skin, không camera, không children, KHÔNG phải
    joint của bất kỳ skin nào, KHÔNG được kênh animation nào trỏ tới, KHÔNG
    nằm trong scene.nodes của bất kỳ scene nào, KHÔNG phải skin.skeleton.
    Xương cuối (vd HeadTop_End, LeftHandIndex4) là joint trong skin nên không
    bao giờ nằm trong tập này; node gốc scene (vd Armature) nằm trong
    scene.nodes nên cũng không nằm trong tập này."""
    nodes = g.get('nodes', [])
    joint = set(); skeleton = set()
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
    return {i for i, nd in enumerate(nodes)
            if 'mesh' not in nd and 'skin' not in nd and 'camera' not in nd
            and not nd.get('children') and i not in joint and i not in anim_target
            and i not in scene_nodes and i not in skeleton}


def _drop_empty_nodes(g):
    """Bỏ node rỗng thừa (định nghĩa an toàn) + dọn sạch tham chiếu và remap
    lại mọi chỉ số node (skins joints/skeleton, animation channel targets,
    node children, scene.nodes). Lặp tới khi không còn node rỗng (xóa node
    con có thể làm node cha thành không con → cha cũng thành rỗng thừa)."""
    total = 0
    while True:
        empty = _safe_empty_nodes(g)
        if not empty:
            return total
        keep = [i for i in range(len(g.get('nodes', []))) if i not in empty]
        remap = {o: n for n, o in enumerate(keep)}
        for nd in g.get('nodes', []):
            if 'children' in nd:
                nd['children'] = [remap[c] for c in nd['children'] if c not in empty]
                if not nd['children']:
                    del nd['children']
        for sk in g.get('skins', []):
            sk['joints'] = [remap[j] for j in sk.get('joints', [])]
            if sk.get('skeleton') in remap:
                sk['skeleton'] = remap[sk['skeleton']]
        for an in g.get('animations', []):
            for ch in an.get('channels', []):
                t = ch.get('target', {})
                if t.get('node') in remap:
                    t['node'] = remap[t['node']]
        for sc in g.get('scenes', []):
            sc['nodes'] = [remap[n] for n in sc.get('nodes', []) if n not in empty]
        g['nodes'] = [g['nodes'][i] for i in keep]
        total += len(empty)


def fix_structure(glb, verbose=True):
    """Bỏ kênh animation trùng, chuẩn hoá quaternion, đưa mesh skin lên gốc scene, sửa normal lật."""
    g = glb.g; st = dict(dup_channels=0, quats=0, reparent=0, normals=0)
    for an in g.get('animations', []):
        seen, keep = set(), []
        for c in an['channels']:
            t = (c['target'].get('node'), c['target']['path'])
            if t in seen: st['dup_channels'] += 1; continue
            seen.add(t); keep.append(c)
        an['channels'] = keep
        used = sorted({c['sampler'] for c in keep}); remap = {o: n for n, o in enumerate(used)}
        an['samplers'] = [an['samplers'][o] for o in used]
        for c in keep: c['sampler'] = remap[c['sampler']]
        for c in keep:
            if c['target']['path'] != 'rotation': continue
            s = an['samplers'][c['sampler']]
            Q = glb.acc(s['output']).astype(float).copy()
            if s.get('interpolation') == 'CUBICSPLINE': continue
            n = np.linalg.norm(Q, axis=1, keepdims=True); bad = np.abs(n - 1).max() > 1e-6
            Q /= n
            flips = np.einsum('ij,ij->i', Q[1:], Q[:-1]) < 0
            if flips.any():
                for i in range(1, len(Q)):
                    if Q[i] @ Q[i - 1] < 0: Q[i] = -Q[i]
            if bad or flips.any():
                s['output'] = glb.new_acc(Q.astype(np.float32)); st['quats'] += 1
    # xương bị co/giãn: kênh translation của khớp (trừ gốc/hông) lệch độ dài nghỉ > 1% → đưa về translation nghỉ
    st['bone_len'] = 0
    jset = set(j for s in g.get('skins', []) for j in s['joints'])
    keep_t = set()
    for s in g.get('skins', []):
        roles_ = map_roles([g['nodes'][j].get('name', '') for j in s['joints']])
        keep_t |= {s['joints'][v] for k, v in roles_.items() if k == 'hips'}
        par_ = {}
        for i, nd in enumerate(g['nodes']):
            for c in nd.get('children', []): par_[c] = i
        keep_t |= {j for j in s['joints'] if par_.get(j) not in jset}   # gốc của skin
    for an in g.get('animations', []):
        for c in an['channels']:
            nd_i = c['target'].get('node')
            if c['target']['path'] != 'translation' or nd_i not in jset or nd_i in keep_t: continue
            rest_t = np.array(g['nodes'][nd_i].get('translation', [0, 0, 0]), float); L0 = np.linalg.norm(rest_t)
            s = an['samplers'][c['sampler']]; V = glb.acc(s['output']).astype(float)
            if s.get('interpolation') == 'CUBICSPLINE' or L0 < 1e-9: continue
            if np.abs(np.linalg.norm(V, axis=1) / L0 - 1).max() > 0.01:
                s['output'] = glb.new_acc(np.tile(rest_t, (len(V), 1)).astype(np.float32)); st['bone_len'] += 1
    # mesh skin là con của node khác: đưa lên gốc scene (glTF bỏ qua transform cha khi skin)
    par = {}
    for i, nd in enumerate(g['nodes']):
        for c in nd.get('children', []): par[c] = i
    for i, nd in enumerate(g['nodes']):
        if 'skin' in nd and 'mesh' in nd and i in par:
            p = par[i]; g['nodes'][p]['children'].remove(i)
            if not g['nodes'][p]['children']: del g['nodes'][p]['children']
            for k in ('translation', 'rotation', 'scale', 'matrix'): nd.pop(k, None)
            sc = g['scenes'][g.get('scene', 0)]
            if i not in sc['nodes']: sc['nodes'].append(i)
            st['reparent'] += 1
    # normal đỉnh ngược hướng mặt → thay bằng normal mặt trung bình
    for m in g.get('meshes', []):
        for p in m['primitives']:
            at = p['attributes']
            if 'NORMAL' not in at or p.get('indices') is None or g['accessors'][at['NORMAL']]['componentType'] != 5126: continue
            P = glb.acc(at['POSITION']).astype(float); N = glb.acc(at['NORMAL']).astype(float).copy()
            F = glb.acc(p['indices']).ravel().astype(int).reshape(-1, 3)
            fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
            vn = np.zeros_like(P); np.add.at(vn, F.ravel(), np.repeat(fn, 3, 0))
            vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-20
            bad = (np.einsum('ij,ij->i', vn, N) < -0.2) & (np.linalg.norm(vn, axis=1) > 0.5)
            if bad.any():
                N[bad] = vn[bad]; glb.set_acc(at['NORMAL'], N.astype(np.float32)); st['normals'] += int(bad.sum())
    # bỏ node rỗng thừa theo định nghĩa an toàn (xương cuối là joint + node
    # gốc scene KHÔNG bị xóa) — dọn sạch tham chiếu + remap chỉ số node
    st['empty_nodes'] = _drop_empty_nodes(g)
    if verbose:
        print(f" cấu trúc: bỏ {st['dup_channels']} kênh trùng, chuẩn hoá {st['quats']} kênh xoay, "
              f"đưa {st['reparent']} mesh skin lên gốc, sửa {st['normals']} normal lật, khoá {st['bone_len']} kênh xương co giãn, "
              f"bỏ {st['empty_nodes']} node rỗng thừa")
    return st


def _rot_between(a, b):
    a = a / (np.linalg.norm(a) + 1e-12); b = b / (np.linalg.norm(b) + 1e-12)
    v = np.cross(a, b); c = float(a @ b)
    if c < -0.999999:
        ax = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0]); ax /= np.linalg.norm(ax)
        return 2 * np.outer(ax, ax) - np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def _axis_angle(ax, ang):
    ax = ax / (np.linalg.norm(ax) + 1e-12); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


def _ortho(M):
    return M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0)


def _quat(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2; q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(R)))
        if i == 0:
            s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; q = [s / 4, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s, (R[2, 1] - R[1, 2]) / s]
        elif i == 1:
            s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; q = [(R[0, 1] + R[1, 0]) / s, s / 4, (R[1, 2] + R[2, 1]) / s, (R[0, 2] - R[2, 0]) / s]
        else:
            s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; q = [(R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, s / 4, (R[1, 0] - R[0, 1]) / s]
    q = np.array(q); return q / np.linalg.norm(q)


def _envelope(x, r=4, sigma=2.0):
    """Đường bao mượt ≥ x: giãn đỉnh (max-filter bán kính r) rồi lọc Gauss — tránh bật/tắt đột ngột."""
    x = np.asarray(x, float)
    if x.max() <= 0: return x
    pad = np.pad(x, r, mode='edge'); dil = np.array([pad[i:i + 2 * r + 1].max() for i in range(len(x))])
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    return np.maximum(x, np.convolve(np.pad(dil, r, mode='edge'), k, 'valid'))


def _smoothstep(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


LOCO = re.compile(r'run|walk|jog|sprint|move|strafe|crawl', re.I)

# Giới hạn tốc độ dịch target IK (m/khung @30fps, None = tắt). Cơ chế FAIL
# N.foot_speed_max (xem _fix_animation_pass): điểm khóa cố định trong khi hông
# dịch xa nên lúc nhả, vị trí thật đã cách khóa ~680 mm; kẹp |Δtarget| <=
# 120 mm/khung (= 3600 mm/s) trải cú bắt kịp ra nhiều khung. Đo ở probe15:
# chỉ limiter: tốc độ chân 5960 -> 3686 mm/s, xoắn cổ chân 29,8° -> 37,7°
# (WARN, dưới FAIL 45°).
_PLANT_VMAX = 0.12

# Hệ số góc xoay gỡ tay xuyên thân: góc = atan(gain * độ_sâu_p90 / |vai -> tâm xuyên|).
# Quét ở probe CLI-seq (fix4, làm mượt ANG(12,6)+AX(15,5)): gain 1,0 là điểm
# ngọt — _FBX L pen 0,325->0,302, jitter 23,7->27,25 (trong dung sai kiểm
# chứng 27,30); gain 0,6 pen chỉ ->0,315, gain 1,3 jitter 28,22 vượt dung
# sai nên bị hoàn tác. Xem .shot-failfix/probe12.
_COLLIDE_GAIN = 1.0
# Bật/tắt lọc bền vững thời gian ở collide (bỏ đoạn xuyên < 3 khung, lấp
# khoảng tắt < 3 khung): chống góc xoay bật/tắt theo khung gây rung tay.
_COLLIDE_PERSIST = True
# Góc hằng số theo đoạn xuyên (xem dưới): True = trong 1 đoạn xuyên dùng góc
# trung bình của đoạn. Đo ở probe CLI-seq: flatten làm pen xấu đi (vd _FBX L
# 0,3174 -> 0,3281 ở cùng bộ làm mượt) nên mặc định TẮT.
_COLLIDE_FLAT_RUNS = False
# Làm mượt góc xoay collide: Gaussian (KHÔNG giãn đỉnh như _envelope) — góc
# theo độ sâu xuyên từng khung rất nhiễu; Gaussian rộng giữ hình dạng bướu
# xoay chậm mà triệt nhiễu tần số cao gây rung tay (Q.jitter_fbx). Trục quay
# làm mượt riêng bằng Gaussian có trọng số theo góc (xem dưới). Bộ số quét
# ở probe CLI-seq (fix4, _FBX L): ANG(12,6)+AX(15,5) giữ được collide
# (pen 0,325->0,317, jitter 23,7->25,9) trong khi ANG(8,4)+AX(9,3) thì
# jitter vọt 30,9 và ANG(16,8) thì pen không còn cải thiện.
_COLLIDE_ANG_R = 12
_COLLIDE_ANG_SIGMA = 6.0
_COLLIDE_AX_R = 15
_COLLIDE_AX_SIGMA = 5.0


def _gauss_smooth(x, r, sigma):
    """Lọc Gauss 1D (không giãn đỉnh): trung bình có trọng số, giữ nguyên
    giá trị lớn nhất, chỉ triệt nhiễu tần số cao."""
    x = np.asarray(x, float)
    if x.max() <= 0:
        return x
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(x, r, mode='edge'), k, 'valid')


def fix_animation(glb, fps=30, plant=True, ground=True, hinge=True, collide=True, verbose=True, collide_passes=3):
    st = _fix_animation_pass(glb, fps, plant, ground, hinge, collide, verbose)
    for _ in range(collide_passes - 1 if collide else 0):
        s2 = _fix_animation_pass(glb, fps, False, False, False, True, False)
        st['unclip'] += s2.get('unclip', 0)
        if not s2.get('unclip'): break
    if verbose and collide: print(f"   (+ {collide_passes} lượt gỡ xuyên thân, tổng {st['unclip']} frame)")
    return st



def _clip_loop_closed(ovs, tol_deg=2.0, tol_mm=0.005):
    """Clip có khép vòng lặp không: tư thế cuối ≈ tư thế đầu ở mọi khớp
    (góc xoay lệch < tol_deg, dịch chuyển < tol_mm). Clip procedural
    (Idle/Run/Walk) thường khép đúng 0,00°; clip mocap/_FBX thường không."""
    if len(ovs) < 4:
        return False
    a, b = ovs[0], ovs[-1]
    for node in set(a) | set(b):
        ra = a.get(node, {}).get('rotation'); rb = b.get(node, {}).get('rotation')
        if ra is not None and rb is not None:
            qa = np.array(ra, float); qb = np.array(rb, float)
            qa /= np.linalg.norm(qa); qb /= np.linalg.norm(qb)
            ang = 2 * math.degrees(math.acos(min(1.0, abs(float(qa @ qb)))))
            if ang > tol_deg:
                return False
        ta = a.get(node, {}).get('translation'); tb = b.get(node, {}).get('translation')
        if ta is not None and tb is not None:
            if np.linalg.norm(np.array(ta, float) - np.array(tb, float)) > tol_mm:
                return False
    return True


def _blend_loop_close(new_rot, seam_deg=2.0):
    """Ép clip khép kín GIỮ khép sau khi sửa: trộn mượt các khung cuối về
    đúng giá trị khung đầu (slerp, cửa sổ cuối min(20, n//3) khung) để khung
    cuối = khung đầu, tránh pop ở điểm nối vòng lặp (GEN_A_loop_pop / A.loop
    / V.pop_proc). Chỉ gọi khi clip gốc đã khép kín — clip không khép giữ
    nguyên hành vi cũ. Chỉ trộn từng khớp có lệch mối nối > seam_deg (vd
    tay bị collide xoay lệch); khớp đã khép sẵn (vd chân sau IK plant) giữ
    nguyên để không sinh trượt chân (A.slide) ở cuối clip."""
    if not new_rot:
        return
    n = len(next(iter(new_rot.values())))
    if n < 4:
        return
    w = min(20, max(8, n // 3), n - 1)
    ramp = _smoothstep(np.linspace(0, 1, w + 1)[1:])
    for qs in new_rot.values():
        Q = np.array(qs, float)
        q0 = Q[0] / (np.linalg.norm(Q[0]) + 1e-12)
        qn = Q[-1] / (np.linalg.norm(Q[-1]) + 1e-12)
        seam = 2 * math.degrees(math.acos(min(1.0, abs(float(q0 @ qn)))))
        if seam <= seam_deg:
            continue
        for j, u in enumerate(ramp):
            k = n - w + j
            Q[k] = slerp(Q[k], q0, float(u))
        qs[:] = list(Q)



def _arm_pen_mean(rig, sm, ovs, J, loc, lb, torso_v, H, skin_n, knn, lbs):
    """Tỉ lệ đỉnh cẳng tay/bàn tay xuyên thân trung bình theo clip, đo trên
    pose cho bởi loc {vị_trí_khớp: [quaternion local]} + ovs gốc.
    Cùng ngưỡng với bước collide (sâu > 1%H, cách thân < 8%H). Đo trên tối
    đa 60 khung mẫu để rẻ."""
    n = len(ovs)
    if n == 0 or lb.get('avert') is None:
        return 0.0
    idx = np.linspace(0, n - 1, min(n, 60)).astype(int)
    tot = 0.0
    av = lb['avert']
    for k in idx:
        ov = dict(ovs[k])
        for jp, Q in loc.items():
            ov.setdefault(J[jp], {})['rotation'] = list(Q[k])
        Ms = rig.skin_mats(ov)
        Xa = lbs(sm.P[av], sm.J[av], sm.W[av], Ms)
        Xt = lbs(sm.P[torso_v], sm.J[torso_v], sm.W[torso_v], Ms)
        dist, nn = knn(Xt, Xa, 1); nn = nn.ravel(); nt = skin_n(Ms, torso_v[nn])
        depth = -np.einsum('ij,ij->i', Xa - Xt[nn], nt)
        ins = (depth > 0.01 * H) & (dist.ravel() < 0.08 * H)
        tot += float(ins.mean())
    return tot / len(idx)


def _hand_jitter(rig, ovs, J, loc, e):
    """RMS hiệu cấp 2 vị trí world của bàn tay (mm) theo pose loc — cùng định
    nghĩa Q.hand_jitter (không nhân jk vì cùng clip thì jk như nhau, chỉ dùng
    để so sánh trước/sau collide trong cùng 1 clip)."""
    P = []
    for k, ov0 in enumerate(ovs):
        ov = dict(ov0)
        for jp, Q in loc.items():
            ov.setdefault(J[jp], {})['rotation'] = list(Q[k])
        P.append(rig.world(J[e], ov, {})[:3, 3].copy())
    P = np.array(P)
    if len(P) < 3:
        return 0.0
    d2 = np.linalg.norm(P[2:] - 2 * P[1:-1] + P[:-2], axis=1)
    return float(np.sqrt((d2 ** 2).mean()) * 1000)


def _fix_animation_pass(glb, fps=30, plant=True, ground=True, hinge=True, collide=True, verbose=True):
    """
    Sửa animation đã có (không sinh mới):
      1. ground : nâng hông khi thân (không tính chân) xuyên xuống dưới mặt đất nghỉ.
      2. plant  : clip đứng tại chỗ — bàn chân đang chạm đất bị khoá vị trí (hết trượt/lún/lơ lửng),
                  clip di chuyển tại chỗ — chỉ chặn bàn chân lún dưới đất.
      3. hinge  : gối/khuỷu gập ngược → lật khớp sang đúng phía, giữ nguyên vị trí bàn chân/bàn tay.
      4. collide: cẳng tay/bàn tay lún vào thân → đẩy bàn tay ra theo normal bề mặt thân rồi giải lại IK.
    Giải bằng IK 2 xương giải tích (định lý cos) rồi ghi lại key xoay ở `fps`.
    """
    g = glb.g
    if not g.get('skins') or not g.get('animations'): return {}
    # FIX (Fix Rounds, 2026-12-03): file luong tu hoa (KHR_mesh_quantization)
    # co POSITION int16 tho — SkinMesh.height tra ve 65534 thay vi ~2 m nen
    # moi nguong theo H deu sai (R12 khong bao gio kich hoat drift 0,57 m
    # vi nguong thanh 1310 m; plant khoa chan moi frame vi dai khoa tinh
    # theo H sai; collide dung lbs() tron ma tran met voi P tho nen khong
    # thay xuyen). Giai luong tu ve met TRUOC khi dung SkinMesh (giong
    # rigclaude_test.run()); khong doi gi voi file khong luong tu hoa.
    # KHONG go khai bao KHR_mesh_quantization khoi extensionsUsed: NORMAL
    # van la BYTE (5120) — chi hop le khi extension con khai bao (bang
    # ALLOWED_Q cua bo test); go di se sinh S.MESH_PRIMITIVE_ATTRIBUTE_
    # INVALID_TYPE moi (file fix chung giu nguyen khai bao va S.valid PASS).
    dequantize_view(glb)
    rig = Rig(glb); sm = SkinMesh(glb); H = sm.height; nJ = len(rig.joints)
    roles = map_roles(rig.names); J = rig.joints
    W0 = np.stack([rig.world(j, {}, {}) for j in J])
    limbs = []
    for s in ('L', 'R'):
        if all(f'{r}_{s}' in roles for r in ('upperleg', 'lowerleg', 'foot')):
            limbs.append(dict(kind='leg', side=s, u=roles[f'upperleg_{s}'], l=roles[f'lowerleg_{s}'], e=roles[f'foot_{s}']))
        if all(f'{r}_{s}' in roles for r in ('upperarm', 'lowerarm', 'hand')):
            limbs.append(dict(kind='arm', side=s, u=roles[f'upperarm_{s}'], l=roles[f'lowerarm_{s}'], e=roles[f'hand_{s}']))
    limbs = [lb for lb in limbs if rig.jparent[lb['l']] == lb['u'] and rig.jparent[lb['e']] == lb['l']]
    for lb in limbs:
        Ru0 = _ortho(W0[lb['u']])
        lb['ant'] = Ru0.T @ np.array([0, 0, 1.0 if lb['kind'] == 'arm' else -1.0])  # hướng gập đúng, trong hệ xương trên
        lb['l1'] = np.linalg.norm(W0[lb['l']][:3, 3] - W0[lb['u']][:3, 3]); lb['l2'] = np.linalg.norm(W0[lb['e']][:3, 3] - W0[lb['l']][:3, 3])
        lb['rest_e'] = W0[lb['e']][:3, 3].copy(); lb['rest_Re'] = _ortho(W0[lb['e']])
        lb['up_loc'] = lb['rest_Re'].T @ np.array([0, 1.0, 0])
        lb['fverts'] = None
        v1 = W0[lb['l']][:3, 3] - W0[lb['u']][:3, 3]; v2 = W0[lb['e']][:3, 3] - W0[lb['l']][:3, 3]
        v1 /= np.linalg.norm(v1); v2 /= np.linalg.norm(v2); an_ = Ru0 @ lb['ant']; an_ -= (an_ @ v1) * v1
        lb['theta0'] = math.degrees(math.atan2(v2 @ an_ / (np.linalg.norm(an_) + 1e-12), v2 @ v1))
        an_ /= np.linalg.norm(an_) + 1e-12
        lb['hinge_loc'] = Ru0.T @ np.cross(v1, an_); lb['hinge_loc'] /= np.linalg.norm(lb['hinge_loc']) + 1e-12
        lb['phi0'] = math.degrees(math.asin(np.clip(v2 @ np.cross(v1, an_), -1, 1)))
    hips = roles.get('hips')
    # đỉnh thân (không thuộc chân) để đo xuyên đất
    D = sm.dense(nJ); dom = D.argmax(1)
    legb = [roles[k] for k in roles if k.split('_')[0] in ('upperleg', 'lowerleg', 'foot', 'toe')]
    body = np.where(~np.isin(dom, legb))[0]
    ground0 = sm.P[:, 1].min()
    for lb in limbs:
        if lb['kind'] == 'leg':
            fb = [roles[k] for k in (f"foot_{lb['side']}", f"toe_{lb['side']}") if k in roles]
            fv = np.where(np.isin(dom, fb))[0]
            lb['fverts'] = fv if len(fv) else None
    rng = np.random.default_rng(0)
    torso_b = [roles[k] for k in ('hips', 'spine', 'chest', 'neck', 'head') if k in roles]
    torso_v = np.where(np.isin(dom, torso_b))[0]
    if len(torso_v) > 5000: torso_v = rng.choice(torso_v, 5000, replace=False)
    for lb in limbs:
        if lb['kind'] == 'arm':
            av = np.where(np.isin(dom, [lb['l'], lb['e']]))[0]
            lb['avert'] = rng.choice(av, min(1200, len(av)), replace=False) if len(av) > 20 else None
            a0, a1 = W0[lb['l']][:3, 3], W0[lb['e']][:3, 3]
            near = av[((sm.P[av] - a0) @ (a1 - a0)) / ((a1 - a0) @ (a1 - a0)) < 0.25] if len(av) else av
            lb['r_elbow'] = float(np.median(segdist(sm.P[near], a0, a1))) if len(near) > 5 else 0.03 * H

    def skin_n(Ms, idx):
        Mv = np.zeros((len(idx), 3, 3))
        for kk in range(sm.J.shape[1]):
            Mv += sm.W[idx, kk][:, None, None] * Ms[sm.J[idx, kk], :3, :3]
        nn = np.einsum('vij,vj->vi', Mv, sm.N[idx]); return nn / (np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12)

    def arm_push(Ms, lb):
        # vector đẩy bàn tay ra khỏi thân: trung bình (độ sâu × normal thân) của đỉnh cẳng tay nằm trong thân
        av = lb['avert']; Xa = lbs(sm.P[av], sm.J[av], sm.W[av], Ms); Xt = lbs(sm.P[torso_v], sm.J[torso_v], sm.W[torso_v], Ms)
        dist, nn = knn(Xt, Xa, 1); nn = nn.ravel(); nt = skin_n(Ms, torso_v[nn])
        depth = -np.einsum('ij,ij->i', Xa - Xt[nn], nt)
        ins = (depth > 0.01 * H) & (dist.ravel() < 0.08 * H)
        if not ins.any(): return 0.0, np.zeros(3)
        return float(ins.mean()), (nt[ins] * depth[ins, None]).mean(0) / max(ins.mean(), 1e-3) * 0 + (nt[ins] * depth[ins, None]).sum(0) / ins.sum()
    Ms0 = rig.skin_mats({})
    Xt0 = lbs(sm.P[torso_v], sm.J[torso_v], sm.W[torso_v], Ms0); nt0 = skin_n(Ms0, torso_v)
    for lb in limbs:
        if lb['kind'] == 'arm' and lb.get('avert') is not None:
            lb['pen0'] = arm_push(Ms0, lb)[0]
            pe = W0[lb['l']][:3, 3]; _, nn0 = knn(Xt0, pe[None], 1); nn0 = int(nn0.ravel()[0])
            lb['ed0'] = max(0.0, float(-(pe - Xt0[nn0]) @ nt0[nn0]) + lb['r_elbow'])   # khuỷu sát thân sẵn ở tư thế nghỉ
    stats = dict(clips=0, ground_frames=0, planted=0, flipped=0, unclip=0)
    for an in g['animations']:
        name = an.get('name', '')
        tin = [glb.acc(s['input']).ravel() for s in an['samplers']]
        t0 = float(min(x.min() for x in tin)); t1 = float(max(x.max() for x in tin))
        n = max(2, int(round((t1 - t0) * fps)) + 1); ts = np.linspace(t0, t1, n)
        ovs = [rig.sample(an, t) for t in ts]
        loop_closed = _clip_loop_closed(ovs)
        changed = False
        # ---- 1. nâng thân khi xuyên đất
        hip_dy = np.zeros(n)
        if ground and hips is not None:
            for i, ov in enumerate(ovs):
                X = lbs(sm.P[body], sm.J[body], sm.W[body], rig.skin_mats(ov))
                hip_dy[i] = max(0.0, ground0 - X[:, 1].min() - 0.003 * H)
            if hip_dy.max() > 0:
                hip_dy = _envelope(hip_dy, 4, 2.0)
                hn = J[hips]; par = rig.parent.get(hn)
                for i, ov in enumerate(ovs):
                    if hip_dy[i] <= 0: continue
                    Pw = rig.world(par, ov, {}) if par is not None else np.eye(4)
                    dloc = np.linalg.inv(Pw[:3, :3]) @ np.array([0, hip_dy[i], 0])
                    t = np.array(ovs[i].get(hn, {}).get('translation', g['nodes'][hn].get('translation', [0, 0, 0])), float)
                    ovs[i].setdefault(hn, {})['translation'] = list(t + dloc)
                stats['ground_frames'] += int((hip_dy > 0).sum()); changed = True
        # ---- 2+3. IK từng chi
        Wf = []
        for ov in ovs:
            cache = {}; Wf.append(np.stack([rig.world(j, ov, cache) for j in J]))
        new_rot = {}
        for lb in limbs:
            u, l, e = lb['u'], lb['l'], lb['e']
            A = np.array([W[u][:3, 3] for W in Wf]); B = np.array([W[l][:3, 3] for W in Wf]); C = np.array([W[e][:3, 3] for W in Wf])
            target = C.copy(); wplant = np.zeros(n)
            if lb['kind'] == 'leg' and plant:
                ry = lb['rest_e'][1]
                if LOCO.search(name):
                    # chỉ chặn lún KHỚP (không cộng sink của mesh): cộng sink
                    # nâng cả cổ chân lên khỏi mặt đất ở khung chân trụ (mũi
                    # chân xoay làm mesh chạm đất là bình thường) → cả 2 chân
                    # cùng bay (W.float_walk) và bàn chân chạy nhanh hơn thân
                    # (N.foot_speed_max). Mesh lún do xoay bàn chân không sửa
                    # bằng cách nâng khớp cổ chân.
                    target[:, 1] = np.maximum(C[:, 1], ry)
                    wplant[:] = (C[:, 1] < ry).astype(float) * 0      # không làm phẳng bàn chân khi chạy
                else:
                    # trọng số khoá theo độ cao gốc: 1 khi bàn chân thấp hơn ry+2.5%H, mềm dần về 0 ở ry+5%H
                    y_orig = C[:, 1] - hip_dy   # độ cao trước khi nâng thân
                    w = 1 - _smoothstep((y_orig - (ry + 0.025 * H)) / (0.025 * H))
                    # (Đã thử slew-limit |dw| <= 0.15/khung rồi BỎ: nó kéo dài quá
                    # trình nhả khóa làm ψ-scan đi lạc, xoắn cổ chân tăng 29,8° ->
                    # 45,8° mà không giảm thêm tốc độ đỉnh khi đã có kẹp target
                    # dưới đây; slew 0,08 còn tệ hơn: 66,7°. Xem probe15.)
                    i = 0
                    while i < n:
                        if w[i] <= 0: i += 1; continue
                        j = i
                        while j + 1 < n and w[j + 1] > 0: j += 1
                        full = [k for k in range(i, j + 1) if w[k] >= 0.999]
                        k0 = full[0] if full else int(np.argmax(w[i:j + 1])) + i
                        lock = np.array([C[k0, 0], ry, C[k0, 2]])
                        for k in range(i, j + 1):
                            target[k] = (1 - w[k]) * C[k] + w[k] * lock; wplant[k] = w[k]
                        i = j + 1
                    stats['planted'] += int((wplant > 0.5).sum())
                    # GIỚI HẠN TỐC ĐỘ DỊCH TARGET (vòng FAIL N.foot_speed_max):
                    # điểm khóa cố định trong khi hông dịch xa nên lúc nhả, vị trí
                    # thật C đã cách khóa ~680 mm (ToanPhongCuoc_FBX khung 182-183:
                    # w rơi 1 -> 0 trong 1-2 khung, bàn chân nhảy ~199 mm/khung =
                    # 5960 mm/s; ablation: chỉ plant gây ra). Kẹp |Δtarget| <=
                    # 120 mm/khung @30fps (= 3600 mm/s, dưới ngưỡng FAIL 5000):
                    # cú bắt kịp trải dài ra, còn chuyển động gốc (tối đa
                    # ~94 mm/khung ở cú đá) không bị chạm.
                    _vmax = _PLANT_VMAX
                    for k in range(1, n):
                        _d = target[k] - target[k - 1]
                        _L = float(np.linalg.norm(_d))
                        if _vmax is not None and _L > _vmax:
                            target[k] = target[k - 1] + _d * (_vmax / _L)
            # Khớp giữa (gối/khuỷu) nằm trên vòng tròn quanh trục gốc→đầu chi. Quét ψ trên vòng tròn,
            # chọn ψ có chi phí nhỏ nhất:  10·max(0, θ_min − θ) + 0.5·|φ − φ_nghỉ| + (0.02 + 0.6·h/l₁)·|ψ − ψ_trước| + 0.01·|ψ − ψ_gốc|
            flips = 0; Ru_n, Rl_n, Re_n = [], [], []
            l1, l2 = lb['l1'], lb['l2']
            th_min = 0.0 if lb['kind'] == 'leg' else min(lb['theta0'], 0.0)
            ph0 = lb['phi0']

            def angles(Ru2, b2, c2):
                ant = Ru2 @ lb['ant']; v1 = (b2 - A_k) / l1; v2 = (c2 - b2) / (np.linalg.norm(c2 - b2) + 1e-12)
                ant = ant - (ant @ v1) * v1; ant /= np.linalg.norm(ant) + 1e-12; side = np.cross(v1, ant)
                return (math.degrees(math.atan2(v2 @ ant, v2 @ v1)), math.degrees(math.asin(np.clip(v2 @ side, -1, 1))))
            ths = []
            for k in range(n):
                A_k = A[k]; ths.append(angles(_ortho(Wf[k][u]), B[k], C[k])[0])
            ths = np.array(ths)
            moved = np.linalg.norm(target - C, axis=1) > 1e-6
            bad = ths < th_min - (2 if lb['kind'] == 'leg' else 10)
            if not (moved.any() or (hinge and bad.any())):
                for k in range(n):
                    W = Wf[k]; Ru_n.append(_ortho(W[u])); Rl_n.append(_ortho(W[l])); Re_n.append(_ortho(W[e]))
            else:
                changed = True
                psis = np.radians(np.arange(0, 360, 6)); prev = None
                for k in range(n):
                    W = Wf[k]; A_k = a = A[k]; b, c, T = B[k], C[k], target[k]
                    Ru, Rl, Re = _ortho(W[u]), _ortho(W[l]), _ortho(W[e])
                    d = np.linalg.norm(T - a); th = (T - a) / (d + 1e-12)
                    d = np.clip(d, abs(l1 - l2) + 1e-5 * H, l1 + l2 - 1e-5 * H)
                    aa = (l1 * l1 - l2 * l2 + d * d) / (2 * d); hh = math.sqrt(max(l1 * l1 - aa * aa, 0))
                    c2 = a + d * th
                    e1 = (b - a) - ((b - a) @ th) * th
                    if np.linalg.norm(e1) < 1e-6 * H: e1 = np.cross(th, [1, 0, 0])
                    e1 /= np.linalg.norm(e1); e2 = np.cross(th, e1)
                    best = None
                    for ps in psis:
                        b2 = a + aa * th + hh * (math.cos(ps) * e1 + math.sin(ps) * e2)
                        dRu = _rot_between(b - a, b2 - a); Ru2 = dRu @ Ru
                        t_, p_ = angles(Ru2, b2, c2)
                        dps = abs((math.degrees(ps) + 180) % 360 - 180)
                        dprev = 0 if prev is None else abs((math.degrees(ps - prev) + 180) % 360 - 180)
                        cost = 10 * max(0.0, th_min - t_) + 0.5 * abs(p_ - ph0) + (0.02 + 0.6 * hh / l1) * dprev + 0.01 * dps
                        if best is None or cost < best[0]: best = (cost, ps, b2, dRu, Ru2)
                    _, ps, b2, dRu, Ru2 = best; prev = ps
                    if abs((math.degrees(ps) + 180) % 360 - 180) > 20: flips += 1
                    # cẳng: quay quanh trục bản lề trước (tránh suy biến khi lật 180°), rồi bù phần lệch nhỏ
                    s1 = dRu @ (c - b); tgt = c2 - b2
                    hx = Ru2 @ lb['hinge_loc']
                    s1p = s1 - (s1 @ hx) * hx; tp = tgt - (tgt @ hx) * hx
                    ang = math.atan2(hx @ np.cross(s1p, tp), s1p @ tp)
                    R1 = _axis_angle(hx, ang)
                    Rl2 = _rot_between(R1 @ s1, tgt) @ R1 @ dRu @ Rl
                    Re2 = Re
                    if wplant[k] > 0:  # làm phẳng bàn chân, giữ hướng xoay quanh trục đứng
                        up = Re @ lb['up_loc']; Rflat = _rot_between(up, np.array([0, 1.0, 0])) @ Re
                        Re2 = q2m(slerp(_quat(Re), _quat(Rflat), wplant[k]))
                    Ru_n.append(Ru2); Rl_n.append(Rl2); Re_n.append(Re2)
            stats['flipped'] += flips
            # 4. tay xuyên thân → dạng cả cánh tay quanh khớp vai:
            #    góc = atan(1.3·độ_sâu / ‖vai→tâm vùng xuyên‖), trục = (vai→tâm) × hướng đẩy
            collide_frames = 0
            if lb['kind'] == 'arm' and collide and lb.get('avert') is not None:
                ang = np.zeros(n); axes = np.zeros((n, 3)); penr = np.zeros(n)
                for k in range(n):
                    Ms = rig.skin_mats(ovs[k]); av = lb['avert']
                    Xa = lbs(sm.P[av], sm.J[av], sm.W[av], Ms); Xt = lbs(sm.P[torso_v], sm.J[torso_v], sm.W[torso_v], Ms)
                    dist, nn = knn(Xt, Xa, 1); nn = nn.ravel(); nt = skin_n(Ms, torso_v[nn])
                    depth = -np.einsum('ij,ij->i', Xa - Xt[nn], nt); ins = (depth > 0.01 * H) & (dist.ravel() < 0.08 * H)
                    penr[k] = float(ins.mean())
                    if ins.mean() <= lb['pen0'] + 0.01: continue
                    sh = A[k]; ctr = Xa[ins].mean(0); push = (nt[ins] * depth[ins, None]).mean(0)
                    pn = np.linalg.norm(push); rv = ctr - sh
                    if pn < 1e-6 or np.linalg.norm(rv) < 1e-6: continue
                    ax = np.cross(rv, push / pn)
                    if np.linalg.norm(ax) < 1e-6: continue
                    axes[k] = ax / np.linalg.norm(ax)
                    ang[k] = math.atan2(_COLLIDE_GAIN * float(np.percentile(depth[ins], 90)), np.linalg.norm(rv))
                # NHẤT QUÁN THỜI GIAN (vòng FAIL Q.jitter_fbx): tỉ lệ xuyên flicker
                # quanh ngưỡng làm góc xoay bật/tắt theo khung -> tay rung cấp
                # frame (collide 1 lượt: tay L _FBX 25.5 -> 34.2 mm; 3 lượt:
                # 39.8 mm). Chỉ giữ đoạn xuyên kéo dài >= 3 khung, lấp khoảng
                # tắt < 3 khung giữa 2 đoạn xuyên (hysteresis thời gian).
                act = penr > lb['pen0'] + 0.01
                if _COLLIDE_PERSIST:
                    _runs = []
                    _s = 0
                    for _k in range(1, n + 1):
                        if _k == n or act[_k] != act[_s]:
                            _runs.append([_s, _k, bool(act[_s])]); _s = _k
                    for _r in _runs:
                        if _r[2] and _r[1] - _r[0] < 3:
                            act[_r[0]:_r[1]] = False
                    _runs = []
                    _s = 0
                    for _k in range(1, n + 1):
                        if _k == n or act[_k] != act[_s]:
                            _runs.append([_s, _k, bool(act[_s])]); _s = _k
                    for _i, _r in enumerate(_runs):
                        if (not _r[2]) and _r[1] - _r[0] < 3 and 0 < _i < len(_runs) - 1:
                            act[_r[0]:_r[1]] = True
                ang = np.where(act, ang, 0.0)
                # GÓC HẰNG SỐ THEO ĐOẠN XUYÊN (mặc định TẮT, xem _COLLIDE_FLAT_RUNS):
                # trong 1 đoạn xuyên, góc cần thiết thay đổi chậm — dùng góc trung
                # bình của đoạn thay vì góc từng khung theo độ sâu p90 nhiễu. Góc
                # đổi chỉ ở biên đoạn (được bo tròn bởi Gauss ngắn sau đó) nên tay
                # không rung theo nhiễu độ sâu trong đoạn (Q.jitter_fbx 25.5 ->
                # 39.8 mm ở bản cũ).
                if _COLLIDE_FLAT_RUNS:
                    _runs = []
                    _s = 0
                    for _k in range(1, n + 1):
                        if _k == n or act[_k] != act[_s]:
                            _runs.append((_s, _k, bool(act[_s]))); _s = _k
                    for (_a, _b, _on) in _runs:
                        if _on and _b - _a >= 1:
                            ang[_a:_b] = float(ang[_a:_b].mean())
                Ru_pre = list(Ru_n); Rl_pre = list(Rl_n); Re_pre = list(Re_n)
                if ang.max() > 0:
                    angs = _gauss_smooth(ang, _COLLIDE_ANG_R, _COLLIDE_ANG_SIGMA)
                    # trục quay làm mượt theo thời gian (Gauss σ=3 frame, trọng số theo góc) → đổi hướng từ từ, không giật
                    wa = axes * ang[:, None]
                    ks = np.exp(-0.5 * (np.arange(-_COLLIDE_AX_R, _COLLIDE_AX_R + 1) / _COLLIDE_AX_SIGMA) ** 2)
                    axs = np.stack([np.convolve(np.pad(wa[:, c], _COLLIDE_AX_R, mode='edge'), ks, 'valid') for c in range(3)], 1)
                    for q in range(n):
                        if angs[q] <= 0 or np.linalg.norm(axs[q]) < 1e-12: continue
                        dR = _axis_angle(axs[q], angs[q])
                        Ru_n[q] = dR @ Ru_n[q]; Rl_n[q] = dR @ Rl_n[q]; Re_n[q] = dR @ Re_n[q]
                    collide_frames = int((angs > 0).sum())
            # world → local (cha của xương trên lấy từ pose đã sửa hông)
            pu = rig.jparent[u]

            def _to_local(Ru_, Rl_, Re_):
                loc = {}
                for k in range(n):
                    Rpar = _ortho(Wf[k][pu]) if pu >= 0 else np.eye(3)
                    loc.setdefault(u, [None] * n)[k] = _quat(Rpar.T @ Ru_[k])
                    loc.setdefault(l, [None] * n)[k] = _quat(Ru_[k].T @ Rl_[k])
                    loc.setdefault(e, [None] * n)[k] = _quat(Rl_[k].T @ Re_[k])
                return loc
            loc = _to_local(Ru_n, Rl_n, Re_n)
            if lb['kind'] == 'arm' and collide_frames:
                # KIỂM CHỨNG + HOÀN TÁC: chỉ giữ cú xoay gỡ xuyên thân khi nó
                # thật sự giảm tỉ lệ xuyên thân của chính cánh tay này trong
                # clip (đo lại trên pose đã xoay). Nếu không giảm (vd xoay
                # làm khuỷu lún sâu hơn, hoặc lần chạy 2 đã hết xuyên) thì
                # hoàn tác về pose chỉ-IK — bước collide không được làm tệ
                # hơn, và chạy lại fix trên file đã sửa không trôi thêm.
                pen_before = _arm_pen_mean(rig, sm, ovs, J, _to_local(Ru_pre, Rl_pre, Re_pre),
                                           lb, torso_v, H, skin_n, knn, lbs)
                pen_after = _arm_pen_mean(rig, sm, ovs, J, loc,
                                          lb, torso_v, H, skin_n, knn, lbs)
                # + KIỂM CHỨNG JITTER (vòng FAIL Q.jitter_fbx): góc xoay collide
                # bật/tắt theo khung làm tay rung (25.5 -> 39.8 mm) dù pen có
                # giảm. Chỉ giữ collide khi pen giảm ĐỒNG THỜI jitter tay
                # (RMS hiệu cấp 2 vị trí bàn tay, cùng định nghĩa Q.hand_jitter)
                # không tăng quá max(2 mm, 15%); nếu không, hoàn tác về pose
                # chỉ-IK như trường hợp pen không giảm.
                jit_before = _hand_jitter(rig, ovs, J, _to_local(Ru_pre, Rl_pre, Re_pre), lb['e'])
                jit_after = _hand_jitter(rig, ovs, J, loc, lb['e'])
                if pen_after < pen_before - 0.002 and jit_after <= jit_before + max(2.0, 0.15 * jit_before):
                    stats['unclip'] += collide_frames; changed = True
                else:
                    loc = _to_local(Ru_pre, Rl_pre, Re_pre)
            for jp, qs in loc.items():
                new_rot.setdefault(jp, [None] * n)[:] = qs
        if loop_closed:
            _blend_loop_close(new_rot)
        if not changed: continue
        stats['clips'] += 1
        tacc = glb.new_acc(ts.astype(np.float32)[:, None])
        g['accessors'][tacc]['min'] = [float(ts[0])]; g['accessors'][tacc]['max'] = [float(ts[-1])]

        def set_channel(node, path, vals):
            out = glb.new_acc(np.asarray(vals, np.float32))
            an['samplers'].append({'input': tacc, 'output': out, 'interpolation': 'LINEAR'})
            si = len(an['samplers']) - 1
            for c in an['channels']:
                if c['target'].get('node') == node and c['target']['path'] == path:
                    c['sampler'] = si; return
            an['channels'].append({'sampler': si, 'target': {'node': node, 'path': path}})
        for k, qs in new_rot.items():
            Q = np.array(qs)
            for i in range(1, n):
                if Q[i] @ Q[i - 1] < 0: Q[i] = -Q[i]
            set_channel(J[k], 'rotation', Q)
        if hip_dy.max() > 0:
            hn = J[hips]
            set_channel(hn, 'translation', [ov.get(hn, {}).get('translation', g['nodes'][hn].get('translation', [0, 0, 0])) for ov in ovs])
        used = sorted({c['sampler'] for c in an['channels']}); remap = {o: i for i, o in enumerate(used)}
        an['samplers'] = [an['samplers'][o] for o in used]
        for c in an['channels']: c['sampler'] = remap[c['sampler']]
    if verbose:
        print(f" animation: sửa {stats['clips']} clip | nâng thân {stats['ground_frames']} frame | "
              f"khoá chân {stats['planted']} frame | lật gối/khuỷu {stats['flipped']} frame | gỡ tay xuyên thân {stats['unclip']} frame")
    return stats

# ----------------------------------------------------------------------------
# 7. TỐI ƯU DUNG LƯỢNG
# ----------------------------------------------------------------------------
def reduce_keys(T, V, path, tol):
    """Giữ ít key nhất sao cho sai số nội suy ≤ tol (Douglas–Peucker theo thời gian)."""
    n = len(T)
    if n <= 2:
        if n == 2 and np.allclose(V[0], V[1], atol=1e-7): return np.array([0])
        return np.arange(n)
    if path == 'rotation':
        V = V.copy()
        for i in range(1, n):
            if np.dot(V[i], V[i - 1]) < 0: V[i] = -V[i]
    if np.abs(V - V[0]).max() < 1e-7: return np.array([0])
    keep = np.zeros(n, bool); keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2: continue
        u = (T[a + 1:b] - T[a]) / (T[b] - T[a])
        if path == 'rotation':
            interp = np.array([slerp(V[a], V[b], x) for x in u])
            err = 2 * np.arccos(np.clip(np.abs((interp * V[a + 1:b]).sum(1)), 0, 1))
        else:
            interp = V[a] + u[:, None] * (V[b] - V[a]); err = np.linalg.norm(interp - V[a + 1:b], axis=1)
        m = int(np.argmax(err))
        if err[m] > tol:
            mid = a + 1 + m; keep[mid] = True; stack += [(a, mid), (mid, b)]
    return np.where(keep)[0]


def vtx_bytes_per_vertex(glb):
    """Byte dữ liệu đỉnh / đỉnh — cùng công thức với P.vtxbytes của rigclaude_test.py
    (tổng byte mọi attribute của mọi primitive / số đỉnh POSITION đầu tiên).
    Mục tiêu optimize theo Claude Pro: 56 -> 24 B/đỉnh."""
    g = glb.g; tot = 0
    for m in g.get('meshes', []):
        for p in m['primitives']:
            for v in p['attributes'].values():
                if v in getattr(glb, 'over', {}):
                    # set_acc chỉ ghi đè trong bộ nhớ (metadata accessor chỉ cập
                    # nhật lúc save) — lấy byte thật từ mảng đã ghi đè
                    tot += glb.over[v][0].nbytes
                else:
                    a = g['accessors'][v]
                    tot += a['count'] * np.dtype(CT[a['componentType']]).itemsize * NC[a['type']]
    nv = g['accessors'][g['meshes'][0]['primitives'][0]['attributes']['POSITION']]['count']
    return tot / max(nv, 1)


def optimize(glb, tex=1024, jpeg_q=85, quantize=True, anim_tol=1.0, verbose=True, drop_clips=()):
    g = glb.g; stats = {}
    vtx_before = vtx_bytes_per_vertex(glb)
    # --- 7a0. bỏ clip theo tên (--drop-clip TenClip, lặp lại được)
    dropped = []
    if drop_clips:
        names = [a.get('name', '') for a in g.get('animations', [])]
        for nm in drop_clips:
            if nm in names:
                g['animations'] = [a for a in g['animations'] if a.get('name', '') != nm]
                dropped.append(nm)
            elif verbose:
                print(f"  WARN: --drop-clip '{nm}' không có trong file (clip có: {', '.join(names) or '(không có clip)'})")
        stats['dropped_clips'] = dropped
    # --- 7a. animation: bỏ key thừa
    h = 1.0
    try: h = SkinMesh(glb, 0).height
    except Exception: pass
    tol = {'rotation': math.radians(0.1) * anim_tol, 'translation': 0.0005 * h * anim_tol, 'scale': 0.001 * anim_tol}
    before = after = 0
    for an in g.get('animations', []):
        for c in an['channels']:
            s = an['samplers'][c['sampler']]; path = c['target']['path']
            if s.get('interpolation', 'LINEAR') == 'CUBICSPLINE' or path == 'weights': continue
            T = glb.acc(s['input']).ravel().astype(float); V = glb.acc(s['output']).astype(float)
            before += len(T)
            keep = reduce_keys(T, V, path, tol.get(path, 1e-4)) if s.get('interpolation') != 'STEP' or True else None
            if s.get('interpolation') == 'STEP' and len(keep) > 1:
                keep = np.r_[0, np.where(np.abs(np.diff(V, axis=0)).max(1) > 1e-7)[0] + 1]
            after += len(keep)
            if len(keep) < len(T):
                s['input'] = glb.new_acc(T[keep].astype(np.float32)[:, None])
                vals = V[keep].astype(np.float32)
                if path == 'rotation': vals /= np.linalg.norm(vals, axis=1, keepdims=True)
                s['output'] = glb.new_acc(vals)
                if len(keep) == 1 and s.get('interpolation') == 'STEP': s['interpolation'] = 'LINEAR'
    stats['anim_keys'] = (before, after)
    # --- 7b. lượng tử hoá đỉnh (KHR_mesh_quantization + weight 8 bit)
    qcount = 0
    for si, sk in enumerate(g.get('skins', [])):
        prims = SkinMesh(glb, si).prims
        for (mi, pi, off, n) in prims:
            p = g['meshes'][mi]['primitives'][pi]; at = p['attributes']
            # weight -> uint8 normalized (Σ = 255 chính xác)
            W = glb.acc(at['WEIGHTS_0']).astype(float)
            Wq = np.floor(W * 255 + 0.5).astype(int); d = 255 - Wq.sum(1)
            Wq[np.arange(len(Wq)), W.argmax(1)] += d
            glb.set_acc(at['WEIGHTS_0'], np.clip(Wq, 0, 255).astype(np.uint8), 5121, True)
            Jv = glb.acc(at['JOINTS_0'], raw=True)
            if Jv.max() < 256: glb.set_acc(at['JOINTS_0'], Jv.astype(np.uint8), 5121)
            if not quantize or p.get('targets'): continue
            users = [n_ for n_ in g['nodes'] if n_.get('mesh') == mi]
            if any(u.get('skin') != si for u in users): continue
            # vị trí: p = o + s·q  (q int16), bù vào inverseBind: IBM' = IBM · D
            P = glb.acc(at['POSITION']).astype(float)
            o = (P.min(0) + P.max(0)) / 2; sc = float(np.abs(P - o).max()) / 32767.0 or 1.0
            if len(prims) > 1: continue  # nhiều primitive chung 1 skin: IBM dùng chung, bỏ qua để an toàn
            q = np.round((P - o) / sc).astype(np.int16)
            glb.set_acc(at['POSITION'], q, 5122, False)
            Dm = np.eye(4); Dm[:3, :3] *= sc; Dm[:3, 3] = o
            ibm_i = sk.get('inverseBindMatrices')
            IBM = glb.acc(ibm_i).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float) if ibm_i is not None else np.tile(np.eye(4), (len(sk['joints']), 1, 1))
            IBM2 = IBM @ Dm
            new = glb.new_acc(IBM2.transpose(0, 2, 1).reshape(-1, 16).astype(np.float32))
            sk['inverseBindMatrices'] = new
            if 'NORMAL' in at:
                Nn = glb.acc(at['NORMAL']).astype(float)
                glb.set_acc(at['NORMAL'], np.round(np.clip(Nn, -1, 1) * 127).astype(np.int8), 5120, True)
            for k in [k for k in at if k.startswith('TEXCOORD_')]:
                UV = glb.acc(at[k]).astype(float)
                if UV.min() >= 0 and UV.max() <= 1:
                    glb.set_acc(at[k], np.round(UV * 65535).astype(np.uint16), 5123, True)
            qcount += 1
    if qcount:
        for key in ('extensionsUsed', 'extensionsRequired'):
            g.setdefault(key, [])
            if 'KHR_mesh_quantization' not in g[key]: g[key].append('KHR_mesh_quantization')
    stats['quantized_primitives'] = qcount
    # --- 7c. chỉ số tam giác: uint16 nếu đủ
    for m in g.get('meshes', []):
        for p in m['primitives']:
            if p.get('indices') is not None:
                I = glb.acc(p['indices'], raw=True)
                if I.max() < 65535 and I.dtype != np.uint16: glb.set_acc(p['indices'], I.astype(np.uint16), 5123)
    # --- 7d. texture: thu nhỏ + nén lại
    tsave = 0
    # PATCH: truoc day bo qua lang le khi thieu Pillow — nay bao WARN ro.
    if Image is None and tex:
        _warn_once('pillow', 'thieu Pillow — optimize BO QUA buoc thu nho/nen texture (file ra se to hon)')
    if Image is not None and tex:
        role = {}
        for mat in g.get('materials', []):
            if 'normalTexture' in mat: role[g['textures'][mat['normalTexture']['index']]['source']] = 'normal'
        for ii, im in enumerate(g.get('images', [])):
            if 'bufferView' not in im: continue
            bv = g['bufferViews'][im['bufferView']]
            data = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
            try: img = Image.open(io.BytesIO(data)); img.load()
            except Exception: continue
            if max(img.size) > tex:
                r = tex / max(img.size); img = img.resize((max(1, round(img.size[0] * r)), max(1, round(img.size[1] * r))), Image.LANCZOS)
            has_alpha = img.mode in ('RGBA', 'LA') and img.getchannel('A').getextrema()[0] < 255
            buf = io.BytesIO()
            if has_alpha:
                img.save(buf, 'PNG', optimize=True); mime = 'image/png'
            else:
                img.convert('RGB').save(buf, 'JPEG', quality=min(95, jpeg_q + (7 if role.get(ii) == 'normal' else 0)),
                                        optimize=True, progressive=True, subsampling=0 if role.get(ii) == 'normal' else 2)
                mime = 'image/jpeg'
            if len(buf.getvalue()) < len(data):
                glb.img_over[ii] = (buf.getvalue(), mime); tsave += len(data) - len(buf.getvalue())
    stats['texture_saved'] = tsave
    stats['vtx_bytes'] = (vtx_before, vtx_bytes_per_vertex(glb))
    if verbose:
        b, a = stats['anim_keys']
        print(f" animation keys: {b} -> {a} | primitive lượng tử hoá: {qcount} | texture giảm {tsave / 1e3:.0f} KB")
        print(f" đỉnh: {vtx_before:.1f} -> {stats['vtx_bytes'][1]:.1f} B/đỉnh (mục tiêu Claude Pro ~24 B)")
        if dropped: print(f" clip đã bỏ: {', '.join(dropped)}")
    return stats


# ----------------------------------------------------------------------------
# 8. XUẤT FBX qua Blender (chạy nền)
# ----------------------------------------------------------------------------
BLENDER_SCRIPT = r'''
import bpy, sys
argv = sys.argv[sys.argv.index("--") + 1:]
src, dst, decimate = argv[0], argv[1], float(argv[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"]
for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
    bpy.context.view_layer.objects.active = ob
    if decimate < 0.999:
        m = ob.modifiers.new("Decimate", "DECIMATE"); m.ratio = decimate; m.use_collapse_triangulate = True
        while ob.modifiers[0] != m: bpy.ops.object.modifier_move_up(modifier=m.name)
        bpy.ops.object.modifier_apply(modifier=m.name)
    if ob.vertex_groups:
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
# tất cả action thành animation stack riêng trong FBX
bpy.ops.export_scene.fbx(
    filepath=dst, use_selection=False, object_types={"ARMATURE", "MESH"},
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
    use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=False,
    add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=True,
    bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=True,
    bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=1.0,
    path_mode="COPY", embed_textures=True)
print("RIGCLAUDE_FBX_OK", dst)
'''


def find_blender(hint=None):
    cands = [hint, os.environ.get('BLENDER'), shutil.which('blender')]
    if sys.platform == 'win32':
        import glob
        cands += sorted(glob.glob(r'C:\Program Files\Blender Foundation\Blender*\blender.exe'), reverse=True)
    elif sys.platform == 'darwin':
        cands.append('/Applications/Blender.app/Contents/MacOS/Blender')
    for c in cands:
        if c and os.path.exists(c): return c
    return None


def export_fbx(src_glb, dst_fbx, blender=None, decimate=1.0):
    b = find_blender(blender)
    if not b:
        raise SystemExit('Không tìm thấy Blender. Cài Blender 4.x/5.x rồi dùng --blender "đường/dẫn/blender" '
                         'hoặc đặt biến môi trường BLENDER.')
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf8') as f:
        f.write(BLENDER_SCRIPT); sp = f.name
    try:
        r = subprocess.run([b, '-b', '--factory-startup', '-P', sp, '--', os.path.abspath(src_glb),
                            os.path.abspath(dst_fbx), str(decimate)], capture_output=True, text=True)
    finally:
        os.unlink(sp)
    if 'RIGCLAUDE_FBX_OK' not in r.stdout:
        print(r.stdout[-3000:], r.stderr[-3000:]); raise SystemExit('Blender xuất FBX thất bại.')
    print(f' FBX: {dst_fbx} ({os.path.getsize(dst_fbx) / 1e6:.2f} MB)')


# ----------------------------------------------------------------------------
# 10. LỆNH MỞ RỘNG (diff / clean / split / merge / rename / rescale /
#     recenter / mirror / lod / validate-fbx / thumb / report)
# ----------------------------------------------------------------------------
def _test_score(path):
    """Điểm rigclaude_test (fps=5, không render ảnh); None nếu không import/chạy được."""
    try:
        import rigclaude_test as _rt
    except Exception as e:
        print(f'  (không import được rigclaude_test: {e})')
        return None
    try:
        R = _rt.run(path, fps=5, images=0, verbose=False)
        s, f, w = R.score()
        return dict(score=s, fails=f, warns=w, items=len(R.items))
    except Exception as e:
        print(f'  (rigclaude_test lỗi: {e})')
        return None


def _mesh_aabb(glb):
    """AABB mesh ở tư thế nghỉ (min, max, height). Dùng SkinMesh nếu có skin."""
    try:
        sm = SkinMesh(glb, 0)
        return sm.P.min(0), sm.P.max(0), float(sm.height)
    except Exception:
        mn = np.full(3, np.inf); mx = np.full(3, -np.inf)
        for m in glb.g.get('meshes', []):
            for p in m['primitives']:
                P = glb.acc(p['attributes']['POSITION']).astype(float)
                mn = np.minimum(mn, P.min(0)); mx = np.maximum(mx, P.max(0))
        return mn, mx, float(mx[1] - mn[1])


def _file_summary(path):
    glb = GLB(path); g = glb.g
    dequantize_view(glb)
    s = {'file': os.path.basename(path), 'size': os.path.getsize(path),
         'nodes': len(g['nodes']), 'meshes': len(g.get('meshes', [])),
         'materials': len(g.get('materials', [])), 'images': [],
         'joints': [], 'clips': {}}
    seen = set()
    for sk in g.get('skins', []):
        for j in sk['joints']:
            nm = g['nodes'][j].get('name', '')
            if nm not in seen:
                seen.add(nm); s['joints'].append(nm)
    for an in g.get('animations', []):
        dur = 0.0; keys = 0
        for sm in an['samplers']:
            T = glb.acc(sm['input']).ravel()
            if len(T):
                dur = max(dur, float(T.max()))
            keys += int(g['accessors'][sm['input']]['count'])
        s['clips'][an.get('name', '?')] = {'dur': round(dur, 3), 'channels': len(an['channels']), 'keys': keys}
    for im in g.get('images', []):
        s['images'].append({'name': im.get('name'), 'mime': im.get('mimeType'),
                            'bytes': g['bufferViews'][im['bufferView']]['byteLength'] if 'bufferView' in im else None})
    try:
        sm = SkinMesh(glb, 0)
        s['verts'] = len(sm.P); s['tris'] = len(sm.F); s['height'] = round(sm.height, 4)
    except Exception:
        s['verts'] = s['tris'] = s['height'] = None
    return s


def cmd_diff(pa, pb, verbose=True):
    sa, sb = _file_summary(pa), _file_summary(pb)
    print('  (đang chạy rigclaude_test cho cả 2 file, mỗi file ~40 s…)')
    ta, tb = _test_score(pa), _test_score(pb)
    rows = []

    def row(label, a, b):
        d = '' if a == b else '  <-- KHÁC'
        rows.append((label, str(a), str(b), d))
    row('Kích thước (B)', sa['size'], sb['size'])
    row('Node', sa['nodes'], sb['nodes'])
    row('Khớp', len(sa['joints']), len(sb['joints']))
    only_a = [j for j in sa['joints'] if j not in sb['joints']]
    only_b = [j for j in sb['joints'] if j not in sa['joints']]
    if only_a or only_b:
        rows.append(('  chỉ có ở A', ', '.join(only_a) or '-', '', ''))
        rows.append(('  chỉ có ở B', ', '.join(only_b) or '-', '', ''))
    row('Clip', len(sa['clips']), len(sb['clips']))
    for nm in sorted(set(sa['clips']) | set(sb['clips'])):
        ca, cb = sa['clips'].get(nm), sb['clips'].get(nm)
        if ca is None:
            rows.append((f'  clip {nm}', '-', f"{cb['dur']}s/{cb['keys']} keys", '  <-- chỉ có ở B'))
        elif cb is None:
            rows.append((f'  clip {nm}', f"{ca['dur']}s/{ca['keys']} keys", '-', '  <-- chỉ có ở A'))
        elif ca != cb:
            rows.append((f'  clip {nm}', f"{ca['dur']}s/{ca['keys']} keys", f"{cb['dur']}s/{cb['keys']} keys", '  <-- KHÁC'))
    row('Material', sa['materials'], sb['materials'])
    row('Texture', len(sa['images']), len(sb['images']))
    row('Texture (B)', sum(i['bytes'] or 0 for i in sa['images']), sum(i['bytes'] or 0 for i in sb['images']))
    row('Đỉnh', sa['verts'], sb['verts'])
    row('Tam giác', sa['tris'], sb['tris'])
    row('Chiều cao (m)', sa['height'], sb['height'])
    if ta and tb:
        row('Điểm test /100', ta['score'], tb['score'])
        row('Test FAIL', ta['fails'], tb['fails'])
        row('Test WARN', ta['warns'], tb['warns'])
    else:
        rows.append(('Điểm test', 'không lấy được', 'không lấy được', ''))
    w0 = max(len(r[0]) for r in rows)
    print(f"\n== diff: {sa['file']}  (A)  vs  {sb['file']}  (B)")
    for label, a, b, d in rows:
        print(f'  {label:<{w0}s}  {a:>22s}  {b:>22s}{d}')
    ndiff = sum(1 for r in rows if 'KHÁC' in r[3] or 'chỉ có' in r[3])
    print(f'  -> {ndiff} dòng khác biệt')
    return dict(a=sa, b=sb, test_a=ta, test_b=tb, diff_rows=ndiff)


def cmd_clean(inp, out, verbose=True):
    g_in = os.path.getsize(inp)
    glb = GLB(inp); g = glb.g
    st = {'merged_mat': 0, 'dropped_mat': 0, 'dropped_tex': 0, 'dropped_img': 0,
          'dropped_sampler': 0, 'dropped_anim': 0, 'dropped_skin': 0, 'dropped_node': 0}
    # 1) material trùng (PBR giống hệt nhau) -> gộp; material không dùng -> bỏ
    used_mat = {p['material'] for m in g.get('meshes', []) for p in m['primitives'] if 'material' in p}
    mats = g.get('materials', [])
    keep_mat, remap_mat = {}, {}
    for i, m in enumerate(mats):
        if i not in used_mat:
            continue
        key = json.dumps(m, sort_keys=True)
        if key in keep_mat:
            remap_mat[i] = keep_mat[key]; st['merged_mat'] = st.get('merged_mat', 0) + 1
        else:
            keep_mat[key] = len(keep_mat); remap_mat[i] = keep_mat[key]
    new_mats = [None] * len(keep_mat)
    for i, m in enumerate(mats):
        if i in remap_mat:
            new_mats[remap_mat[i]] = m
    for m in g.get('meshes', []):
        for p in m['primitives']:
            if 'material' in p:
                p['material'] = remap_mat[p['material']]
    st['dropped_mat'] = len(mats) - len(new_mats)
    g['materials'] = new_mats
    # 2) texture / image / sampler không dùng -> bỏ
    def _tex_refs(obj, out_set):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.endswith('Texture') and isinstance(v, dict) and 'index' in v:
                    out_set.add(v['index'])
                _tex_refs(v, out_set)
        elif isinstance(obj, list):
            for v in obj:
                _tex_refs(v, out_set)
    used_tex = set()
    _tex_refs(new_mats, used_tex)
    texs = g.get('textures', [])
    remap_tex = {o: n for n, o in enumerate(sorted(used_tex)) if o < len(texs)}
    for m in new_mats:
        def _fix(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k.endswith('Texture') and isinstance(v, dict) and 'index' in v:
                        v['index'] = remap_tex[v['index']]
                    _fix(v)
            elif isinstance(o, list):
                for v in o:
                    _fix(v)
        _fix(m)
    st['dropped_tex'] = len(texs) - len(remap_tex)
    g['textures'] = [texs[o] for o in sorted(remap_tex)]
    used_img = {t['source'] for t in g['textures'] if 'source' in t}
    used_smp = {t['sampler'] for t in g['textures'] if 'sampler' in t}
    imgs = g.get('images', [])
    remap_img = {o: n for n, o in enumerate(sorted(used_img)) if o < len(imgs)}
    for t in g['textures']:
        if 'source' in t:
            t['source'] = remap_img[t['source']]
    st['dropped_img'] = len(imgs) - len(remap_img)
    g['images'] = [imgs[o] for o in sorted(remap_img)]
    smps = g.get('samplers', [])
    remap_smp = {o: n for n, o in enumerate(sorted(used_smp)) if o < len(smps)}
    for t in g['textures']:
        if 'sampler' in t:
            t['sampler'] = remap_smp[t['sampler']]
    st['dropped_sampler'] = len(smps) - len(remap_smp)
    g['samplers'] = [smps[o] for o in sorted(remap_smp)]
    # 3) animation rỗng (0 channel) -> bỏ
    n_an = len(g.get('animations', []))
    g['animations'] = [a for a in g.get('animations', []) if a.get('channels')]
    st['dropped_anim'] = n_an - len(g.get('animations', []))
    # 4) skin không có node nào dùng -> bỏ
    used_skin = {n['skin'] for n in g['nodes'] if 'skin' in n}
    st['dropped_skin'] = len(g.get('skins', [])) - len(used_skin)
    g['skins'] = [s for i, s in enumerate(g.get('skins', [])) if i in used_skin]
    # 5) node không dùng -> bỏ (giữ scene roots, khớp, mesh node, target animation + tổ tiên/con cháu)
    parent = {}
    for i, n in enumerate(g['nodes']):
        for c in n.get('children', []):
            parent[c] = i
    keep = set()
    for sc in g.get('scenes', []):
        keep |= set(sc.get('nodes', []))
    for n in g['nodes']:
        if 'mesh' in n or 'skin' in n:
            keep.add(g['nodes'].index(n))
    for s in g.get('skins', []):
        keep |= set(s['joints'])
        if s.get('skeleton') is not None:
            keep.add(s['skeleton'])
    for an in g.get('animations', []):
        for c in an['channels']:
            if c['target'].get('node') is not None:
                keep.add(c['target']['node'])

    def _add_anc(i):
        while i is not None and i not in keep:
            keep.add(i); i = parent.get(i)
    for i in list(keep):
        _add_anc(i)
    stack = list(keep)
    while stack:
        i = stack.pop()
        for c in g['nodes'][i].get('children', []):
            if c not in keep:
                keep.add(c); stack.append(c)
    remap_node = {o: n for n, o in enumerate(sorted(keep))}
    st['dropped_node'] = len(g['nodes']) - len(remap_node)
    new_nodes = []
    for o in sorted(remap_node):
        n = dict(g['nodes'][o])
        if 'children' in n:
            n['children'] = [remap_node[c] for c in n['children']]
        new_nodes.append(n)
    g['nodes'] = new_nodes
    for s in g.get('skins', []):
        s['joints'] = [remap_node[j] for j in s['joints']]
        if s.get('skeleton') is not None:
            s['skeleton'] = remap_node[s['skeleton']]
    for sc in g.get('scenes', []):
        sc['nodes'] = [remap_node[i] for i in sc.get('nodes', [])]
    for an in g.get('animations', []):
        for c in an['channels']:
            if c['target'].get('node') is not None:
                c['target']['node'] = remap_node[c['target']['node']]
    n = glb.save(out, 'rigclaude clean')
    saved = g_in - n
    if verbose:
        print(f" clean: {inp} {g_in} B -> {out} {n} B (tiết kiệm {saved} B, {100 * saved / max(g_in, 1):.1f}%)")
        print(f"   bỏ: {st['dropped_node']} node, {st['dropped_mat']} material, {st['merged_mat']} material trùng gộp,"
              f" {st['dropped_tex']} texture, {st['dropped_img']} image, {st['dropped_sampler']} sampler,"
              f" {st['dropped_anim']} animation rỗng, {st['dropped_skin']} skin")
    return dict(saved_bytes=saved, **st)


def _clip_filename(base, name):
    safe = re.sub(r'[^A-Za-z0-9_.-]+', '_', str(name)).strip('_') or 'clip'
    return f'{base}_{safe}.glb'


def cmd_split(inp, outdir, verbose=True):
    os.makedirs(outdir, exist_ok=True)
    g0 = GLB(inp)
    names = [a.get('name', f'clip{i}') for i, a in enumerate(g0.g.get('animations', []))]
    if not names:
        raise SystemExit(f'{inp}: không có animation nào để tách.')
    base = os.path.splitext(os.path.basename(inp))[0]
    out_files = []
    for i, nm in enumerate(names):
        G = GLB(inp)
        G.g['animations'] = [G.g['animations'][i]]
        p = os.path.join(outdir, _clip_filename(base, nm))
        G.save(p, 'rigclaude split')
        out_files.append(p)
        if verbose:
            print(f'   {p} ({os.path.getsize(p)} B, 1 clip: {nm})')
    print(f' split: {len(out_files)} clip -> {outdir}')
    return out_files


def _skeleton_signature(glb):
    """Danh sách (tên khớp, tên khớp cha) — dùng để kiểm cùng skeleton khi merge."""
    g = glb.g
    parent = {}
    for i, n in enumerate(g['nodes']):
        for c in n.get('children', []):
            parent[c] = i
    sig = []
    for sk in g.get('skins', []):
        for j in sk['joints']:
            p = parent.get(j)
            sig.append((g['nodes'][j].get('name', ''), g['nodes'][p].get('name', '') if p is not None else None))
    return sig


def cmd_merge(inputs, out, verbose=True):
    if len(inputs) < 2:
        raise SystemExit('merge cần ít nhất 2 file đầu vào.')
    base = GLB(inputs[0])
    sig0 = _skeleton_signature(base)
    base_names = {base.g['nodes'][i].get('name', ''): i for i in range(len(base.g['nodes']))}
    have = {a.get('name') for a in base.g.get('animations', [])}
    added, skipped, skipped_skel = [], [], []
    for path in inputs[1:]:
        src = GLB(path)
        sig = _skeleton_signature(src)
        if sig != sig0:
            only_src = [s for s in sig if s not in sig0]
            only_base = [s for s in sig0 if s not in sig]
            print(f'  DỪNG: skeleton của {path} lệch với file gốc — khớp chỉ có ở file này: {only_src[:5]};'
                  f' chỉ có ở gốc: {only_base[:5]}. Không gộp bừa.')
            raise SystemExit(f'merge dừng: skeleton lệch ({os.path.basename(path)})')
        src_names = {src.g['nodes'][i].get('name', ''): i for i in range(len(src.g['nodes']))}
        for an in src.g.get('animations', []):
            nm = an.get('name')
            if nm in have:
                skipped.append(f'{nm} ({os.path.basename(path)})')
                continue
            new_an = {'name': nm, 'samplers': [], 'channels': []}
            ok = True
            for sm in an['samplers']:
                tin = src.acc(sm['input'], raw=True)
                tout = src.acc(sm['output'], raw=True)
                ict = src.g['accessors'][sm['input']]['componentType']
                oct_ = src.g['accessors'][sm['output']]['componentType']
                ni = base.new_acc(np.ascontiguousarray(tin), ict)
                no = base.new_acc(np.ascontiguousarray(tout), oct_)
                new_an['samplers'].append({'input': ni, 'output': no,
                                           'interpolation': sm.get('interpolation', 'LINEAR')})
            for c in an['channels']:
                tgt = dict(c['target'])
                ni_node = c['target'].get('node')
                if ni_node is not None:
                    nm_node = src.g['nodes'][ni_node].get('name', '')
                    if nm_node not in base_names:
                        print(f'  bỏ kênh {nm}/{c["target"]["path"]}: node {nm_node} không có trong file gốc')
                        continue
                    tgt['node'] = base_names[nm_node]
                new_an['channels'].append({'sampler': c['sampler'], 'target': tgt})
            if not new_an['channels']:
                ok = False
            if ok:
                base.g['animations'].append(new_an)
                have.add(nm); added.append(f'{nm} ({os.path.basename(path)})')
    n = base.save(out, 'rigclaude merge')
    print(f' merge: {len(added)} clip thêm, {len(skipped)} clip trùng tên bỏ qua -> {out} ({n} B,'
          f' {len(base.g["animations"])} clip)')
    for a in added:
        print(f'   + {a}')
    for s in skipped:
        print(f'   = trùng tên, bỏ: {s}')
    return dict(added=added, skipped=skipped, size=n)


# Bảng tên xương Mixamo <-> Humanoid (Blender-style .L/.R). Cặp (humanoid, mixamo).
BONE_NAME_PAIRS = [
    ('Hips', 'mixamorig:Hips'),
    ('Spine', 'mixamorig:Spine'),
    ('Chest', 'mixamorig:Spine1'),
    ('UpperChest', 'mixamorig:Spine2'),
    ('Neck', 'mixamorig:Neck'),
    ('Head', 'mixamorig:Head'),
    ('Shoulder.L', 'mixamorig:LeftShoulder'),
    ('UpperArm.L', 'mixamorig:LeftArm'),
    ('LowerArm.L', 'mixamorig:LeftForeArm'),
    ('Hand.L', 'mixamorig:LeftHand'),
    ('UpperLeg.L', 'mixamorig:LeftUpLeg'),
    ('LowerLeg.L', 'mixamorig:LeftLeg'),
    ('Foot.L', 'mixamorig:LeftFoot'),
    ('Toe.L', 'mixamorig:LeftToeBase'),
    ('Shoulder.R', 'mixamorig:RightShoulder'),
    ('UpperArm.R', 'mixamorig:RightArm'),
    ('LowerArm.R', 'mixamorig:RightForeArm'),
    ('Hand.R', 'mixamorig:RightHand'),
    ('UpperLeg.R', 'mixamorig:RightUpLeg'),
    ('LowerLeg.R', 'mixamorig:RightLeg'),
    ('Foot.R', 'mixamorig:RightFoot'),
    ('Toe.R', 'mixamorig:RightToeBase'),
]
HUMANOID_TO_MIXAMO = dict(BONE_NAME_PAIRS)
MIXAMO_TO_HUMANOID = {m: h for h, m in BONE_NAME_PAIRS}
# chấp nhận cả tên Mixamo không có tiền tố 'mixamorig:'
MIXAMO_TO_HUMANOID.update({m.split(':', 1)[-1]: h for h, m in BONE_NAME_PAIRS})


def cmd_rename(inp, out, mapping, verbose=True):
    if mapping not in ('mixamo', 'humanoid'):
        raise SystemExit("--map chỉ nhận 'mixamo' hoặc 'humanoid'")
    table = HUMANOID_TO_MIXAMO if mapping == 'mixamo' else MIXAMO_TO_HUMANOID
    glb = GLB(inp)
    joint_names = {glb.g['nodes'][j].get('name', '') for sk in glb.g.get('skins', []) for j in sk['joints']}
    renamed, unmapped = [], []
    for n in glb.g['nodes']:
        nm = n.get('name')
        if not nm:
            continue
        if nm in table:
            n['name'] = table[nm]
            renamed.append((nm, table[nm]))
        elif nm in joint_names:
            unmapped.append(nm)
    n = glb.save(out, f'rigclaude rename->{mapping}')
    print(f' rename -> {mapping}: đổi tên {len(renamed)} xương, {len(unmapped)} xương không map được (giữ nguyên) -> {out}')
    for a, b in renamed:
        print(f'   {a} -> {b}')
    if unmapped:
        print('   không map được: ' + ', '.join(sorted(set(unmapped))))
    return dict(renamed=renamed, unmapped=sorted(set(unmapped)), size=n)


def cmd_rescale(inp, out, height, verbose=True):
    glb = GLB(inp)
    dequantize_view(glb)
    mn, mx, h0 = _mesh_aabb(glb)
    if h0 <= 0:
        raise SystemExit('Không đo được chiều cao mesh (AABB rỗng).')
    s = height / h0
    g = glb.g
    # 1) POSITION (kể cả morph target) x s
    for m in g.get('meshes', []):
        for p in m['primitives']:
            at = p['attributes']
            if 'POSITION' in at:
                P = glb.acc(at['POSITION']).astype(float)
                glb.set_acc(at['POSITION'], (P * s).astype(np.float32), 5126)
            for t in p.get('targets', []):
                if 'POSITION' in t:
                    P = glb.acc(t['POSITION']).astype(float)
                    glb.set_acc(t['POSITION'], (P * s).astype(np.float32), 5126)
    # 2) translation mọi node x s (matrix: cột tịnh tiến x s)
    for nd in g['nodes']:
        if 'translation' in nd:
            nd['translation'] = [float(v) * s for v in nd['translation']]
        elif 'matrix' in nd:
            M = np.array(nd['matrix'], float).reshape(4, 4).T
            M[:3, 3] *= s
            nd['matrix'] = M.T.reshape(-1).tolist()
    # 3) kênh translation trong animation x s
    for an in g.get('animations', []):
        for c in an['channels']:
            if c['target']['path'] != 'translation':
                continue
            sm = an['samplers'][c['sampler']]
            V = glb.acc(sm['output']).astype(float)
            sm['output'] = glb.new_acc((V * s).astype(np.float32))
    # 4) inverseBindMatrices: tính lại từ ma trận world tư thế nghỉ SAU khi scale
    #    (IBM' = inv(M'_bind)). Không dùng công thức IBM·S^-1: scale chỉ nhân cột
    #    tịnh tiến của từng node local (phần xoay giữ nguyên) nên M'_world KHÔNG
    #    bằng S·M_world — công thức đó cho bind_pose_error tới 0.29 m (đo thật);
    #    tính lại từ world matrix thì bind_pose_error về ~1e-7.
    for si, sk in enumerate(g.get('skins', [])):
        if sk.get('inverseBindMatrices') is None:
            continue
        rig2 = Rig(glb, si)
        W = np.stack([rig2.world(j, {}, {}) for j in rig2.joints])
        IBM = np.linalg.inv(W)
        glb.set_acc(sk['inverseBindMatrices'], IBM.transpose(0, 2, 1).reshape(-1, 16).astype(np.float32), 5126)
    n = glb.save(out, 'rigclaude rescale')
    g2 = GLB(out)
    dequantize_view(g2)
    _, _, h1 = _mesh_aabb(g2)
    print(f' rescale: chiều cao {h0:.4f} m -> {h1:.4f} m (mục tiêu {height:.2f} m, tỉ lệ x{s:.4f}) -> {out} ({n} B)')
    return dict(height_before=h0, height_after=h1, scale=s, size=n)


def _rest_feet(glb):
    """Vị trí thế giới 2 bàn chân lúc nghỉ + min Y mesh. (None nếu không tìm được chân.)"""
    rig = Rig(glb)
    roles = map_roles(rig.names)
    feet = {}
    for side in ('L', 'R'):
        k = roles.get(f'foot_{side}')
        if k is not None:
            feet[side] = rig.world(rig.joints[k], {}, {})[:3, 3]
    mn, mx, _ = _mesh_aabb(glb)
    return feet, float(mn[1])


def cmd_recenter(inp, out, verbose=True):
    glb = GLB(inp)
    dequantize_view(glb)
    feet, min_y = _rest_feet(glb)
    if len(feet) == 2:
        mid = (feet['L'] + feet['R']) / 2
        off = np.array([-mid[0], -min_y, -mid[2]])
        src = 'giữa 2 bàn chân'
    else:
        mn, mx, _ = _mesh_aabb(glb)
        mid = (mn + mx) / 2
        off = np.array([-mid[0], -mn[1], -mid[2]])
        src = 'giữa AABB mesh (không tìm được 2 bàn chân)'
    if np.linalg.norm(off) < 1e-9:
        print(' recenter: nhân vật đã ở gốc, offset ~ 0 — ghi lại file không đổi.')
    # Dịch khớp gốc của skeleton (tổ tiên mọi khớp): toàn bộ nhân vật + root motion
    # trong animation đều dịch theo cùng offset (mesh/IBM không cần đổi).
    rig = Rig(glb)
    root_k = None
    for k, nm in enumerate(rig.names):
        if nm == 'Root':
            root_k = k
            break
    if root_k is None:
        root_k = next((k for k in range(len(rig.joints)) if rig.jparent[k] == -1), 0)
    root_node = rig.joints[root_k]
    nd = glb.g['nodes'][root_node]
    if 'translation' in nd:
        nd['translation'] = [float(v) + float(o) for v, o in zip(nd['translation'], off)]
    elif 'matrix' in nd:
        M = np.array(nd['matrix'], float).reshape(4, 4).T
        M[:3, 3] += off
        nd['matrix'] = M.T.reshape(-1).tolist()
    else:
        nd['translation'] = [float(o) for o in off]
    n_moved = 0
    for an in glb.g.get('animations', []):
        for c in an['channels']:
            if c['target'].get('node') == root_node and c['target']['path'] == 'translation':
                sm = an['samplers'][c['sampler']]
                V = glb.acc(sm['output']).astype(float)
                sm['output'] = glb.new_acc((V + off).astype(np.float32))
                n_moved += 1
    n = glb.save(out, 'rigclaude recenter')
    g2 = GLB(out)
    dequantize_view(g2)
    feet2, min_y2 = _rest_feet(g2)
    if len(feet2) == 2:
        mid2 = (feet2['L'] + feet2['R']) / 2
        print(f" recenter: offset [{off[0]:+.4f}, {off[1]:+.4f}, {off[2]:+.4f}] m ({src}) — khớp gốc {rig.names[root_k]},"
              f" đã dịch root motion ở {n_moved} kênh")
        print(f"   kiểm lại: giữa 2 chân x={mid2[0]:+.4f} z={mid2[2]:+.4f}, đáy mesh y={min_y2:+.4f} -> {out} ({n} B)")
    else:
        print(f' recenter: offset {off} ({src}) -> {out} ({n} B)')
    return dict(offset=[float(v) for v in off], moved_channels=n_moved, size=n)


def _mirror_name(name):
    """Tên xương đối xứng trái<->phải; None nếu là xương giữa."""
    if '.L' in name:
        return name.replace('.L', '.R')
    if '.R' in name:
        return name.replace('.R', '.L')
    if '_L' in name:
        return name.replace('_L', '_R')
    if '_R' in name:
        return name.replace('_R', '_L')
    low = name.lower()
    if 'left' in low:
        i = low.index('left')
        return name[:i] + ('Right' if name[i] == 'L' else 'right') + name[i + 4:]
    if 'right' in low:
        i = low.index('right')
        return name[:i] + ('Left' if name[i] == 'R' else 'left') + name[i + 5:]
    return None


def _mirror_values(V, path):
    """Phản xạ qua mặt phẳng YZ (x -> -x): q=(x,-y,-z,w); t=(-tx,ty,tz); scale giữ nguyên."""
    V = np.asarray(V, float).copy()
    if path == 'rotation' and V.shape[1] == 4:
        V[:, 1:3] *= -1
        V /= np.linalg.norm(V, axis=1, keepdims=True)
    elif path == 'translation' and V.shape[1] == 3:
        V[:, 0] *= -1
    return V.astype(np.float32)


def _rest_value(node, path):
    if path == 'translation':
        return np.array(node.get('translation', [0, 0, 0]), float)
    if path == 'rotation':
        return np.array(node.get('rotation', [0, 0, 0, 1]), float)
    if path == 'scale':
        return np.array(node.get('scale', [1, 1, 1]), float)
    return None


def cmd_mirror(inp, out, verbose=True):
    glb = GLB(inp); g = glb.g
    rig0 = Rig(glb) if g.get('skins') else None
    names = {i: n.get('name', '') for i, n in enumerate(g['nodes'])}
    by_name = {nm: i for i, nm in names.items()}
    new_anims = []
    for an in g.get('animations', []):
        chans = {}
        for c in an['channels']:
            if c['target']['path'] == 'weights':
                continue
            chans[(c['target'].get('node'), c['target']['path'])] = c
        m_an = json.loads(json.dumps(an))
        m_an['name'] = (an.get('name', 'clip') + '_Mirror')
        m_an['samplers'] = []
        m_an['channels'] = []
        done = set()
        for (node, path), c in chans.items():
            if (node, path) in done:
                continue
            sm = an['samplers'][c['sampler']]
            T = glb.acc(sm['input']).ravel().astype(np.float32)
            if sm.get('interpolation') == 'CUBICSPLINE' and rig0 is not None:
                # output CUBICSPLINE có 3 hàng/key: lấy mẫu lại qua Rig.sample về LINEAR
                V = np.array([rig0.sample(an, float(t)).get(node, {}).get(
                    path, _rest_value(g['nodes'][node], path)) for t in T], float)
            else:
                V = glb.acc(sm['output']).astype(float)
            other_name = _mirror_name(names.get(node, '')) if node is not None else None
            other = by_name.get(other_name) if other_name else None
            if other is not None and other != node:
                # cặp L/R: hoán đổi + phản xạ
                oc = chans.get((other, path))
                if oc is not None:
                    o_sm = an['samplers'][oc['sampler']]
                    oT = glb.acc(o_sm['input']).ravel().astype(np.float32)
                    if o_sm.get('interpolation') == 'CUBICSPLINE' and rig0 is not None:
                        oV = np.array([rig0.sample(an, float(t)).get(other, {}).get(
                            path, _rest_value(g['nodes'][other], path)) for t in oT], float)
                    else:
                        oV = glb.acc(o_sm['output']).astype(float)
                    if len(oT) == len(T) and np.allclose(oT, T):
                        v_new, v_other = _mirror_values(oV, path), _mirror_values(V, path)
                        t_new, t_other = T, oT
                    else:
                        # khác lưới thời gian: mỗi phía lấy mẫu phía kia về lưới thời gian của mình
                        v_new = _mirror_values(_sample_track(oT, oV, T, path), path)
                        v_other = _mirror_values(_sample_track(T, V, oT, path), path)
                        t_new, t_other = T, oT
                else:
                    # phía kia không có kênh: phía kia nhận bản mirror, phía này nhận mirror của tư thế nghỉ
                    rest = _rest_value(g['nodes'][other], path)
                    v_other = _mirror_values(V, path)
                    v_new = _mirror_values(np.tile(rest, (len(T), 1)), path)
                    t_new = t_other = T
                for nn, vv, tt in ((node, v_new, t_new), (other, v_other, t_other)):
                    si = len(m_an['samplers'])
                    ti = glb.new_acc(np.asarray(tt, np.float32)[:, None])
                    oi = glb.new_acc(np.asarray(vv, np.float32))
                    m_an['samplers'].append({'input': ti, 'output': oi, 'interpolation': sm.get('interpolation', 'LINEAR')})
                    m_an['channels'].append({'sampler': si, 'target': {'node': nn, 'path': path}})
                done.add((node, path)); done.add((other, path))
            else:
                # xương giữa: phản xạ tại chỗ
                vv = _mirror_values(V, path)
                si = len(m_an['samplers'])
                ti = glb.new_acc(T[:, None])
                oi = glb.new_acc(vv)
                m_an['samplers'].append({'input': ti, 'output': oi, 'interpolation': sm.get('interpolation', 'LINEAR')})
                m_an['channels'].append({'sampler': si, 'target': {'node': node, 'path': path}})
                done.add((node, path))
        new_anims.append(m_an)
    g['animations'].extend(new_anims)
    n = glb.save(out, 'rigclaude mirror')
    # kiểm đối xứng bằng số: tay/chân L trong clip mirror ≈ phản xạ của R trong clip gốc (cùng thời điểm)
    rig = Rig(glb)
    roles = map_roles(rig.names)
    feet, _ = _rest_feet(glb)
    cx = float((feet['L'][0] + feet['R'][0]) / 2) if len(feet) == 2 else 0.0

    def _joint_world(anim, t):
        ov = rig.sample(anim, t)
        cache = {}
        return {rig.names[k]: rig.world(j, ov, cache)[:3, 3] for k, j in enumerate(rig.joints)}

    def _refl(p):
        return np.array([2 * cx - p[0], p[1], p[2]])
    errs = []
    for an, man in zip(g['animations'][:len(new_anims)], new_anims):
        dur = rig.duration(an)
        for t in np.linspace(0, dur, 5)[1:-1]:
            w0 = _joint_world(an, t)
            w1 = _joint_world(man, t)
            for a, b in (('Hand.L', 'Hand.R'), ('Hand.R', 'Hand.L'), ('Foot.L', 'Foot.R'), ('Foot.R', 'Foot.L')):
                if a in w1 and b in w0:
                    errs.append(float(np.linalg.norm(w1[a] - _refl(w0[b]))))
    sym = (float(np.mean(errs)), float(np.max(errs))) if errs else (None, None)
    print(f' mirror: giữ {len(g["animations"]) - len(new_anims)} clip gốc + thêm {len(new_anims)} clip *_Mirror -> {out} ({n} B)')
    if sym[0] is not None:
        print(f'   kiểm đối xứng L/R (tay + chân, {len(errs)} mẫu): lệch trung bình {sym[0] * 1000:.1f} mm, tối đa {sym[1] * 1000:.1f} mm')
    return dict(mirrored=len(new_anims), sym_mean_mm=(sym[0] * 1000 if sym[0] is not None else None),
                sym_max_mm=(sym[1] * 1000 if sym[1] is not None else None), size=n)


def _sample_track(T, V, Tq, path):
    """Lấy mẫu track (T,V) tại các thời điểm Tq (LINEAR; rotation dùng slerp)."""
    out = np.zeros((len(Tq), V.shape[1]))
    for i, t in enumerate(Tq):
        if t <= T[0]:
            out[i] = V[0]
        elif t >= T[-1]:
            out[i] = V[-1]
        else:
            k = int(np.searchsorted(T, t) - 1)
            u = (t - T[k]) / (T[k + 1] - T[k])
            out[i] = slerp(V[k], V[k + 1], u) if path == 'rotation' else V[k] * (1 - u) + V[k + 1] * u
    return out


def _grid_clusters(P, cell):
    """Gom đỉnh theo ô lưới đều (vertex clustering): trả (cluster_id, tâm cụm, đại diện)."""
    key = np.floor(P / cell).astype(np.int64)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    nC = len(cnt)
    cen = np.zeros((nC, 3))
    np.add.at(cen, inv, P)
    cen /= cnt[:, None]
    # đại diện mỗi cụm = đỉnh gần tâm cụm nhất (giữ JOINTS/WEIGHTS thật, không nội suy)
    rep = np.zeros(nC, int)
    d = np.linalg.norm(P - cen[inv], axis=1)
    best = np.full(nC, np.inf)
    for i, di in enumerate(d):
        if di < best[inv[i]]:
            best[inv[i]] = di; rep[inv[i]] = i
    return inv, cen, rep


def _decimate_primitive(glb, prim, cell):
    """Gom đỉnh 1 primitive theo ô lưới `cell`; trả (attrs_mới, indices_mới, n_tri)."""
    at = prim['attributes']
    P = glb.acc(at['POSITION']).astype(float)
    inv, cen, rep = _grid_clusters(P, cell)
    idx = glb.acc(prim['indices']).ravel().astype(int) if prim.get('indices') is not None else np.arange(len(P))
    F = inv[idx.reshape(-1, 3)]
    # bỏ tam giác suy biến (2 đỉnh trùng cụm) và tam giác trùng nhau
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F = F[ok]
    F = np.unique(np.sort(F, 1), axis=0)
    new_at = {}
    new_at['POSITION'] = cen.astype(np.float32)
    if 'NORMAL' in at:
        N = glb.acc(at['NORMAL']).astype(float)
        Nc = np.zeros_like(cen)
        np.add.at(Nc, inv, N)
        Nc /= np.linalg.norm(Nc, axis=1, keepdims=True) + 1e-12
        new_at['NORMAL'] = Nc.astype(np.float32)
    if 'TEXCOORD_0' in at:
        UV = glb.acc(at['TEXCOORD_0']).astype(float)
        UVc = np.zeros((len(cen), UV.shape[1]))
        np.add.at(UVc, inv, UV)
        cnt = np.bincount(inv, minlength=len(cen))
        UVc /= cnt[:, None]
        new_at['TEXCOORD_0'] = UVc.astype(np.float32)
    if 'JOINTS_0' in at:
        J = glb.acc(at['JOINTS_0'], raw=True)
        W = glb.acc(at['WEIGHTS_0']).astype(float) if 'WEIGHTS_0' in at else None
        new_at['JOINTS_0'] = J[rep]
        if W is not None:
            new_at['WEIGHTS_0'] = W[rep].astype(np.float32)
    for k in [k for k in at if k.startswith(('JOINTS_', 'WEIGHTS_', 'TEXCOORD_')) and k not in new_at]:
        arr = glb.acc(at[k], raw=True) if k.startswith('JOINTS_') else glb.acc(at[k]).astype(float)
        new_at[k] = arr[rep]
    return new_at, F.astype(np.uint32), len(F), inv, cen


def _mean_edge(P, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    if len(E) > 20000:
        E = E[np.random.default_rng(0).choice(len(E), 20000, replace=False)]
    L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    return float(L[L > 0].mean()) if (L > 0).any() else 0.01


def cmd_lod(inp, outdir, verbose=True):
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(inp))[0]
    levels = [(0, 1.0, 'LOD0_100pct'), (1, 0.5, 'LOD1_50pct'), (2, 0.25, 'LOD2_25pct')]
    results = []
    for lvl, ratio, tag in levels:
        G = GLB(inp)
        stats = {'level': tag, 'ratio': ratio}
        if ratio >= 1.0:
            # LOD0 = bản sao nguyên vẹn (không giải lượng tử hoá, giữ nguyên byte gần nhất)
            p = os.path.join(outdir, f'{base}_{tag}.glb')
            n = G.save(p, 'rigclaude lod')
            dequantize_view(G)
            sm = SkinMesh(G, 0)
            stats.update(path=p, size=n, verts=len(sm.P), tris=len(sm.F), disp_mean_mm=0.0, disp_max_mm=0.0)
            results.append(stats)
            print(f"   {tag}: {stats['tris']} tri, {stats['verts']} đỉnh, lệch 0 mm -> {p} ({n} B)")
            continue
        dequantize_view(G)
        # chọn cỡ ô lưới cho số tri gần mục tiêu nhất
        g = G.g
        target_tris = {}
        for mi, m in enumerate(g.get('meshes', [])):
            for pi, pr in enumerate(m['primitives']):
                P = G.acc(pr['attributes']['POSITION']).astype(float)
                F = G.acc(pr['indices']).ravel().astype(int).reshape(-1, 3) if pr.get('indices') is not None else np.arange(len(P)).reshape(-1, 3)
                target_tris[(mi, pi)] = (P, F, int(round(len(F) * ratio)))
        base_cell = None
        for (mi, pi), (P, F, tgt) in target_tris.items():
            base_cell = _mean_edge(P, F)
            break
        tgt_tot = sum(t for _, _, t in target_tris.values())

        def _tri_count(cell):
            tot = 0
            for (mi, pi), (P, F, tgt) in target_tris.items():
                inv, _, _ = _grid_clusters(P, cell)
                Fc = inv[F]
                ok = (Fc[:, 0] != Fc[:, 1]) & (Fc[:, 1] != Fc[:, 2]) & (Fc[:, 0] != Fc[:, 2])
                tot += len(np.unique(np.sort(Fc[ok], 1), axis=0))
            return tot
        best = None
        for k in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 32.0, 48.0):
            cell = base_cell * k
            err = abs(_tri_count(cell) - tgt_tot)
            if best is None or err < best[0]:
                best = (err, cell)
        # tinh chỉnh quanh cỡ ô tốt nhất (lưới gom đỉnh rời rạc nên bước thô dễ lệch mục tiêu)
        for f in (0.85, 0.9, 0.95, 1.05, 1.1, 1.15):
            cell = best[1] * f
            err = abs(_tri_count(cell) - tgt_tot)
            if err < best[0]:
                best = (err, cell)
        cell = best[1]
        tot_tri = 0; tot_vert = 0; disp = []
        for mi, m in enumerate(g.get('meshes', [])):
            for pi, pr in enumerate(m['primitives']):
                new_at, Fnew, ntri, inv, cen = _decimate_primitive(G, pr, cell)
                P0 = G.acc(pr['attributes']['POSITION']).astype(float)
                d, _ = knn(cen, P0, 1)
                disp.append(d.ravel())
                for k, arr in new_at.items():
                    ct = 5123 if k == 'JOINTS_0' and arr.max() < 65535 and arr.dtype != np.uint8 else None
                    if k == 'JOINTS_0':
                        ct = 5121 if arr.max() < 256 else 5123
                    pr['attributes'][k] = G.new_acc(arr, ct)
                pr['indices'] = G.new_acc(Fnew.ravel(), 5125 if Fnew.max() >= 65535 else 5123)
                tot_tri += ntri; tot_vert += len(cen)
        p = os.path.join(outdir, f'{base}_{tag}.glb')
        n = G.save(p, 'rigclaude lod')
        disp = np.concatenate(disp) if disp else np.array([0.0])
        stats.update(path=p, size=n, verts=tot_vert, tris=tot_tri,
                     disp_mean_mm=float(disp.mean()) * 1000, disp_max_mm=float(disp.max()) * 1000)
        results.append(stats)
        print(f"   {tag}: {tot_tri} tri, {tot_vert} đỉnh, lệch hình học trung bình {stats['disp_mean_mm']:.2f} mm,"
              f" tối đa {stats['disp_max_mm']:.2f} mm -> {p} ({n} B)")
    print(f" lod: 3 mức -> {outdir}")
    return results


# --- FBX binary: parser tối thiểu, chỉ đọc đủ để kiểm tra (không giải mã mảng float) ---
def _fbx_parse(buf):
    """Trả (version, [node]); node = (tên, props, [con]). props mảng -> ('arr', kiểu, số phần tử)."""
    if len(buf) < 27 or buf[:18] != b'Kaydara FBX Binary':
        raise ValueError('không có magic Kaydara FBX Binary')
    ver = struct.unpack('<I', buf[23:27])[0]

    def parse_node(off):
        end, nprop, plen = struct.unpack('<III', buf[off:off + 12])
        nl = buf[off + 12]
        name = buf[off + 13:off + 13 + nl].decode('ascii', 'replace')
        p = off + 13 + nl
        props = []
        pend = p + plen
        while p < pend:
            t = chr(buf[p]); p += 1
            if t == 'Y':
                props.append(struct.unpack('<h', buf[p:p + 2])[0]); p += 2
            elif t == 'C':
                props.append(bool(buf[p])); p += 1
            elif t == 'I':
                props.append(struct.unpack('<i', buf[p:p + 4])[0]); p += 4
            elif t == 'F':
                props.append(struct.unpack('<f', buf[p:p + 4])[0]); p += 4
            elif t == 'D':
                props.append(struct.unpack('<d', buf[p:p + 8])[0]); p += 8
            elif t == 'L':
                props.append(struct.unpack('<q', buf[p:p + 8])[0]); p += 8
            elif t in 'SR':
                ln = struct.unpack('<I', buf[p:p + 4])[0]; p += 4
                v = buf[p:p + ln]; p += ln
                props.append(v.decode('utf-8', 'replace') if t == 'S' else v)
            elif t in 'fdlbi':
                alen, enc, clen = struct.unpack('<III', buf[p:p + 12]); p += 12
                data = buf[p:p + clen]; p += clen
                if enc == 1:
                    data = zlib.decompress(data)
                props.append(('arr', t, alen))
            else:
                raise ValueError(f'kiểu property FBX lạ {t!r} tại offset {p}')
        children = []
        while p < end:
            if buf[p:p + 13] == b'\x00' * 13:
                p += 13
                break
            ch, p = parse_node(p)
            children.append(ch)
        return (name, props, children), p
    off = 27
    tops = []
    while off < len(buf):
        if buf[off:off + 13] == b'\x00' * 13:
            break
        node, off = parse_node(off)
        tops.append(node)
    return ver, tops


def _fbx_name(prop):
    """'Tên\x00\x01Lớp' -> (tên, lớp)."""
    if not isinstance(prop, str):
        return str(prop), ''
    parts = prop.split('\x00\x01')
    return parts[0], parts[1] if len(parts) > 1 else ''


def cmd_validate_fbx(path, verbose=True):
    raw = open(path, 'rb').read()
    checks = []

    def ck(name, ok, detail=''):
        checks.append((name, bool(ok), detail))
        return ok
    try:
        ver, tops = _fbx_parse(raw)
    except ValueError as e:
        raise SystemExit(f'validate-fbx: FAIL — {path}: {e} (không phải FBX binary)')
    ck('Magic Kaydara FBX Binary', True)
    ck(f'Version FBX {ver}', 7000 <= ver < 8000, f'version={ver}')
    top_names = [t[0] for t in tops]
    for need in ('FBXHeaderExtension', 'Documents', 'Definitions', 'Objects', 'Connections', 'Takes'):
        ck(f'Có node gốc {need}', need in top_names)
    objs = next((t[2] for t in tops if t[0] == 'Objects'), [])
    models = [c for c in objs if c[0] == 'Model']
    bones = [c for c in models if len(c[1]) > 2 and c[1][2] == 'LimbNode']
    meshes = [c for c in models if len(c[1]) > 2 and c[1][2] == 'Mesh']
    bone_names = [_fbx_name(c[1][1])[0] for c in bones]
    ck('Số Model', len(models) > 0, f'{len(models)} model')
    ck('Số xương (LimbNode)', len(bones) > 0, f'{len(bones)} xương')
    ck('Số mesh', len(meshes) > 0, f'{len(meshes)} mesh')
    stacks = [c for c in objs if c[0] == 'AnimationStack']
    stack_names = [_fbx_name(c[1][1])[0] for c in stacks if len(c[1]) > 1]
    ck('Số action/take (AnimationStack)', len(stacks) > 0, f'{len(stacks)} stack: {", ".join(stack_names[:6])}'
       + ('…' if len(stack_names) > 6 else ''))
    takes = next((t[2] for t in tops if t[0] == 'Takes'), [])
    take_names = [c[1][0] for c in takes if c[0] == 'Take' and c[1] and isinstance(c[1][0], str)]
    ck('Số take (node Takes)', len(take_names) > 0, f'{len(take_names)} take')
    clusters = [c for c in objs if c[0] == 'Deformer' and len(c[1]) > 2 and c[1][2] == 'Cluster']
    tot_idx = tot_w = 0
    for c in clusters:
        for sub in c[2]:
            if sub[0] == 'Indexes' and sub[1] and isinstance(sub[1][0], tuple):
                tot_idx += sub[1][0][2]
            if sub[0] == 'Weights' and sub[1] and isinstance(sub[1][0], tuple):
                tot_w += sub[1][0][2]
    ck('Skin weights trong file', tot_idx > 0 and tot_idx == tot_w,
       f'{len(clusters)} cluster, {tot_idx} chỉ số đỉnh, {tot_w} trọng số'
       + ('' if tot_idx == tot_w else ' — LỆCH SỐ LƯỢNG'))
    bad_names = [nm for nm in bone_names if re.search(r'[^A-Za-z0-9_.:\- ]', nm)]
    ck('Tên xương không có ký tự lạ', not bad_names,
       'xương lỗi: ' + ', '.join(bad_names[:5]) if bad_names else f'{len(bone_names)} tên xương sạch')
    ok = all(c[1] for c in checks)
    print(f"\n== validate-fbx: {os.path.basename(path)} ({len(raw)} B)")
    for name, good, detail in checks:
        print(f"  [{'PASS' if good else 'FAIL'}] {name}" + (f' — {detail}' if detail else ''))
    print(f"  -> {'HỢP LỆ' if ok else 'KHÔNG HỢP LỆ'}")
    if not ok:
        raise SystemExit(f'validate-fbx: {path} không hợp lệ ({sum(1 for c in checks if not c[1])} kiểm tra FAIL)')
    return dict(ok=True, version=ver, bones=len(bones), meshes=len(meshes),
                stacks=len(stacks), takes=take_names, weights=tot_idx, bad_names=bad_names)


THUMB_SCRIPT = r'''
import bpy, math, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
src, outdir = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
import mathutils
mins = [1e9] * 3; maxs = [-1e9] * 3
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
if not meshes:
    print('THUMB_ERROR no mesh imported'); raise SystemExit(1)
for ob in meshes:
    for c in ob.bound_box:
        w = ob.matrix_world @ mathutils.Vector(c)
        for i in range(3):
            mins[i] = min(mins[i], w[i]); maxs[i] = max(maxs[i], w[i])
cen = [(mins[i] + maxs[i]) / 2 for i in range(3)]
rad = max(maxs[i] - mins[i] for i in range(3)) / 2 or 1.0
sc = bpy.context.scene
# Cycles CPU: render phần mềm, chạy được headless không cần GPU/EGL
# (Workbench/EEVEE cần libEGL.so.1, máy này không có).
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 16
sc.cycles.use_denoising = False
sc.render.resolution_x = 512; sc.render.resolution_y = 512
sc.render.image_settings.file_format = 'PNG'
world = bpy.data.worlds.new('ThumbWorld'); world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.85, 0.85, 0.85, 1); bg.inputs[1].default_value = 1.0
sc.world = world
sun_data = bpy.data.lights.new('Sun', 'SUN'); sun_data.energy = 3.0
sun = bpy.data.objects.new('Sun', sun_data); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(30))
cam_data = bpy.data.cameras.new('RigCam'); cam_data.lens = 50
cam = bpy.data.objects.new('RigCam', cam_data)
sc.collection.objects.link(cam); sc.camera = cam
d = rad * 2.6
cam.location = (cen[0] + d * 0.35, cen[1] - d * 0.9, cen[2] + d * 0.55)
look = mathutils.Vector(cen) - cam.location
cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
acts = sorted(bpy.data.actions, key=lambda a: a.name)
print('THUMB actions:', [a.name for a in acts])
os.makedirs(outdir, exist_ok=True)
n = 0

def render(name):
    global n
    sc.render.filepath = os.path.join(outdir, name + '.png')
    bpy.ops.render.render(write_still=True)
    n += 1
    print('THUMB rendered', name)

for arm in arms:
    ad = arm.animation_data
    if ad:
        for tr in list(ad.nla_tracks):
            ad.nla_tracks.remove(tr)
        ad.action = None
sc.frame_set(0)
bpy.context.view_layer.update()
render('rest')
for a in acts[:14]:
    for arm in arms:
        ad = arm.animation_data
        if ad:
            ad.action = a
    f0, f1 = a.frame_range
    sc.frame_set(int((f0 + f1) / 2))
    bpy.context.view_layer.update()
    safe = ''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in a.name)
    render(safe)
print('THUMB_OK', n)
'''


def cmd_thumb(inp, outdir, blender=None, verbose=True):
    b = find_blender(blender)
    if not b:
        print('thumb: LỖI — không tìm thấy Blender (đặt --blender hoặc biến môi trường BLENDER). Không tạo ảnh giả.')
        raise SystemExit(2)
    os.makedirs(outdir, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf8') as f:
        f.write(THUMB_SCRIPT)
        sp = f.name
    try:
        r = subprocess.run([b, '-b', '--factory-startup', '-P', sp, '--',
                            os.path.abspath(inp), os.path.abspath(outdir)],
                           capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        print('thumb: LỖI — Blender render quá 15 phút, dừng.')
        raise SystemExit(2)
    finally:
        os.unlink(sp)
    if 'THUMB_OK' not in r.stdout:
        print('thumb: LỖI — Blender render thất bại, không tạo ảnh giả.')
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        raise SystemExit(2)
    made = sorted(f for f in os.listdir(outdir) if f.endswith('.png'))
    print(f" thumb: render được {len(made)} ảnh -> {outdir}")
    for f in made:
        print(f'   {f} ({os.path.getsize(os.path.join(outdir, f))} B)')
    return made


def cmd_report(inp, json_path=None, html_path=None, verbose=True):
    glb = GLB(inp)
    rep = analyze(glb, frames=5, verbose=False)
    test = _test_score(inp)
    rep['test'] = test or {'note': 'không import/chạy được rigclaude_test — chỉ có phần analyze'}
    base = os.path.splitext(inp)[0]
    out_files = []
    if json_path is not None:
        jp = base + '_report.json' if json_path == 'DEFAULT' else json_path
        json.dump(rep, open(jp, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        out_files.append(jp)
        print(f' report JSON: {jp} ({os.path.getsize(jp)} B)')
    if html_path is not None:
        hp = base + '_report.html' if html_path == 'DEFAULT' else html_path
        s = rep['skins'][0] if rep['skins'] else {}
        t = rep['test']
        rows = ''.join(
            f"<tr><td>{a.get('name')}</td><td>{a.get('duration')}</td><td>{a.get('keys')}</td>"
            f"<td>{a.get('seam_gap_pct')}</td><td>{a.get('stretch_p999')}</td>"
            f"<td>{a.get('loop_mismatch_pct') if a.get('loop_mismatch_pct') is not None else '-'}</td></tr>"
            for a in s.get('animations', []))
        test_html = (f"<p>Điểm test: <b>{t['score']}/100</b> — {t['fails']} FAIL, {t['warns']} WARN"
                     f" ({t['items']} mục kiểm tra)</p>" if 'score' in t
                     else f"<p>Điểm test: {t.get('note', 'không có')}</p>")
        recs = ''.join(f'<li>{r}</li>' for r in s.get('recommend', []))
        html = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<title>Báo cáo {rep['file']}</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:24px auto;padding:0 16px}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:4px 8px;text-align:left}}
th{{background:#eee}}</style></head><body>
<h1>Báo cáo {rep['file']}</h1>
<p>Kích thước: {rep['size_bytes']} B · Khớp: {s.get('joints')} · Đỉnh: {s.get('verts')} ({s.get('welded_verts')} sau hàn)
· Tam giác: {s.get('tris')} · Chiều cao: {s.get('height')} m</p>
<p>Seam lệch weight: {s.get('seam_weight_mismatch')}/{s.get('seam_groups')} (max {s.get('seam_mismatch_max')}) ·
Đảo rời: {s.get('islands')} · Cạnh hở: {s.get('open_edges')} · Influence max: {s.get('max_influences')} ·
Weight gán nhầm: {s.get('misassigned_pct')}% · Khớp không có đỉnh: {', '.join(s.get('unused_joints', [])) or 'không'}</p>
{test_html}
<h2>Animation ({len(s.get('animations', []))} clip)</h2>
<table><tr><th>Clip</th><th>Dài (s)</th><th>Keys</th><th>Khe %</th><th>Giãn</th><th>Loop %</th></tr>{rows}</table>
<h2>Khuyến nghị</h2><ul>{recs}</ul>
</body></html>"""
        open(hp, 'w', encoding='utf8').write(html)
        out_files.append(hp)
        print(f' report HTML: {hp} ({os.path.getsize(hp)} B)')
    if not out_files:
        print_report(rep)
        print(' test:', test)
    return dict(rep=rep, files=out_files)


# ----------------------------------------------------------------------------
# 9. CLI
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# 7b. ĐO CHÂN / DÁNG ĐI (vòng mở rộng 2026-12-02, Track B — chân/dáng đi/biến dạng
# chi dưới, phục vụ file Hòa Thượng 2 đang lỗi chân trái).
# Lệnh mới: legfix, legcompare, footslide, footplant, gait, symmetry, pose-diff,
# batch-test, clipstats, bonelen. Tất cả đo bằng vị trí khớp world lấy mẫu ở
# 30 fps (không LBS) — nhanh và đủ để đo trượt/chạm đất/gối/dáng đi; số đo
# khớp với nhóm L/W/D của rigclaude_test.py (cùng định nghĩa hinge/planted).
# ----------------------------------------------------------------------------
LEG_FPS = 30


def _joint_worlds(rig, ov):
    cache = {}
    return [rig.world(j, ov, cache) for j in rig.joints]


def _leg_hinge_axis(rig, roles, W0):
    """Trục gập gối (u, l, e, axis, th0, phi0) mỗi bên — cùng định nghĩa với
    rigclaude_test._hinge_info: gối gập về phía sau đùi, th>0 = gập, th<0 = gập ngược."""
    out = {}
    for s in ('L', 'R'):
        if f'upperleg_{s}' not in roles or f'lowerleg_{s}' not in roles:
            continue
        u, l = roles[f'upperleg_{s}'], roles[f'lowerleg_{s}']
        ch = [k for k in range(len(rig.joints)) if rig.jparent[k] == l]
        e = ch[0] if ch else None
        Ru0 = W0[u][:3, :3] / np.linalg.norm(W0[u][:3, :3], axis=0)
        axis = Ru0.T @ np.array([0, 0, -1.0])
        out[s] = (u, l, e, axis)
    return out


def _leg_hinge_state(Wm, u, l, e, axis, seg, rig):
    """(theta, phi) gối: theta = góc gập có dấu (độ, >0 gập đúng chiều, <0 gập ngược),
    phi = góc bẻ ngang khỏi mặt phẳng bản lề (độ). Cùng công thức rigclaude_test."""
    pu, pl = Wm[u][:3, 3], Wm[l][:3, 3]
    if e is not None:
        pe = Wm[e][:3, 3]
    elif l in seg:
        pe = (Wm[l] @ rig.ibm[l] @ np.r_[seg[l][1], 1])[:3]
    else:
        pe = pl + Wm[l][:3, 1]
    v1, v2 = pl - pu, pe - pl
    x = v1 / (np.linalg.norm(v1) + 1e-12)
    Ru = Wm[u][:3, :3] / np.linalg.norm(Wm[u][:3, :3], axis=0)
    a = Ru @ axis; a = a - (a @ x) * x; a /= np.linalg.norm(a) + 1e-12
    side = np.cross(x, a)
    v = v2 / (np.linalg.norm(v2) + 1e-12)
    return (math.degrees(math.atan2(v @ a, v @ x)),
            math.degrees(math.asin(np.clip(v @ side, -1, 1))))


def key_dt_median(glb, an):
    """Bước key trung vị (giây) của 1 clip — trung vị hiệu thời gian key trên mọi
    sampler (bỏ qua sampler 1 key). Dùng để chuẩn hoá đo rung/jerk theo bước key
    (ext2): clip giảm key thưa có hiệu cấp 2 lớn hơn cùng 1 chuyển động."""
    diffs = []
    for ch in an.get('channels', []):
        sm = an['samplers'][ch['sampler']]
        t = glb.acc(sm['input']).ravel().astype(float)
        if len(t) > 1:
            diffs.append(np.diff(t))
    if not diffs:
        return 1 / 30
    d = np.concatenate(diffs)
    d = d[d > 1e-9]
    return float(np.median(d)) if len(d) else 1 / 30


def jitter_key_factor(dt_key, dt_ref=1 / 30):
    """Hệ số chuẩn hoá jitter theo bước key: sqrt(dt_ref/dt_key), kẹp [0.25, 1.0].
    Clip key 30fps → 1.0 (không đổi); clip giảm key thưa → < 1 (giảm độ nhạy,
    KHÔNG hạ ngưỡng)."""
    return float(np.clip(math.sqrt(dt_ref / max(dt_key, 1e-6)), 0.25, 1.0))


def _leg_samples(glb, fps=LEG_FPS):
    """Lấy mẫu vị trí khớp mọi clip. Trả dict với:
    H, ground0, roles, rest{...}, clips{name: {side: {...}, hips_y, hips_xz, dur}}.
    planted = mắt cá y <= mắt cá nghỉ + 1%H (bàn chân đang chạm đất)."""
    g = glb.g
    rig = Rig(glb); sm = SkinMesh(glb)
    roles = map_roles(rig.names)
    H = sm.height; ground0 = float(sm.P[:, 1].min())
    W0 = _joint_worlds(rig, {})
    seg = bone_segments(rig, sm, ['root', 'armature', '*_end', '*ik*'])
    hinge_ax = _leg_hinge_axis(rig, roles, W0)
    rest = {'W0': W0, 'ankle_y0': {}, 'toe_y0': {}, 'th0': {}, 'phi0': {}, 'bonelen0': {}}
    # hướng giải phẫu lúc nghỉ: tiến = ngang (giữa ngón − giữa bàn chân), lên = +Y,
    # ngang = up × tiến. KHÔNG dùng trục local của Hips (bind pose đã xoay sẵn).
    if 'foot_L' in roles and 'foot_R' in roles and 'toe_L' in roles and 'toe_R' in roles:
        fwd0 = (W0[roles['toe_L']][:3, 3] + W0[roles['toe_R']][:3, 3]
                - W0[roles['foot_L']][:3, 3] - W0[roles['foot_R']][:3, 3]) / 2
        fwd0[1] = 0
        fwd0 = fwd0 / (np.linalg.norm(fwd0) + 1e-12)
    else:
        fwd0 = np.array([0.0, 0.0, 1.0])
    lat0 = np.cross(np.array([0.0, 1.0, 0.0]), fwd0)
    lat0 = lat0 / (np.linalg.norm(lat0) + 1e-12)
    rest['fwd0'] = fwd0; rest['lat0'] = lat0
    hips_k0 = roles.get('hips')
    rest['lat_local'] = (np.linalg.inv(W0[hips_k0][:3, :3]) @ lat0) if hips_k0 is not None else lat0
    for s in ('L', 'R'):
        if f'foot_{s}' in roles:
            rest['ankle_y0'][s] = float(W0[roles[f'foot_{s}']][1, 3])
        if f'toe_{s}' in roles:
            rest['toe_y0'][s] = float(W0[roles[f'toe_{s}']][1, 3])
        if s in hinge_ax:
            u, l, e, axis = hinge_ax[s]
            th0, phi0 = _leg_hinge_state(W0, u, l, e, axis, seg, rig)
            rest['th0'][s] = th0; rest['phi0'][s] = phi0
    for k in range(len(rig.joints)):
        if rig.jparent[k] >= 0:
            rest['bonelen0'][k] = float(np.linalg.norm(W0[k][:3, 3] - W0[rig.jparent[k]][:3, 3]))
    # đối xứng tư thế nghỉ: gương qua mặt phẳng dọc qua ĐIỂM GIỮA cặp xương
    # (chân: giữa 2 đùi; tay: giữa 2 vai), pháp tuyến = trục X của Hips.
    # KHÔNG gương qua Hips: Hips của file này lệch 7 mm khỏi trục giữa 2 chân
    # nên gương qua Hips sẽ báo lỗi giả 14 mm trong khi 2 chân đối xứng tuyệt đối.
    rest['mirror_mm'] = {}
    hips_k = roles.get('hips')
    if hips_k is not None:
        lat = lat0
        mid_leg = mid_arm = None
        if 'upperleg_L' in roles and 'upperleg_R' in roles:
            mid_leg = (W0[roles['upperleg_L']][:3, 3] + W0[roles['upperleg_R']][:3, 3]) / 2
        if 'shoulder_L' in roles and 'shoulder_R' in roles:
            mid_arm = (W0[roles['shoulder_L']][:3, 3] + W0[roles['shoulder_R']][:3, 3]) / 2
        rest['hips_off_midline_mm'] = float(abs((W0[hips_k][:3, 3] - mid_leg) @ lat) * 1000) if mid_leg is not None else 0.0
        for up in ('upperleg', 'lowerleg', 'foot', 'toe', 'upperarm', 'lowerarm', 'hand', 'shoulder'):
            if f'{up}_L' not in roles or f'{up}_R' not in roles:
                continue
            hp = mid_leg if up in ('upperleg', 'lowerleg', 'foot', 'toe') else mid_arm
            if hp is None:
                continue
            pl = W0[roles[f'{up}_L']][:3, 3]; pr = W0[roles[f'{up}_R']][:3, 3]
            mir = pl - 2 * float((pl - hp) @ lat) * lat
            rest['mirror_mm'][up] = float(np.linalg.norm(mir - pr) * 1000)
    clips = {}
    for an in g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * fps)) + 1)
        ts = np.linspace(0, dur, n)
        cd = {'dur': dur, 'n': n, 'hips_y': [], 'hips_xz': [], 'sides': {}}
        for s in ('L', 'R'):
            if f'foot_{s}' not in roles:
                continue
            cd['sides'][s] = {'foot': [], 'toe': [], 'th': [], 'phi': [], 'ankle_y': [],
                              'knee': [], 'hip': []}
        for t in ts:
            Wm = _joint_worlds(rig, rig.sample(an, t))
            if hips_k is not None:
                cd['hips_y'].append(float(Wm[hips_k][1, 3])); cd['hips_xz'].append(Wm[hips_k][:3, 3][[0, 2]])
            for s, sd in cd['sides'].items():
                sd['foot'].append(Wm[roles[f'foot_{s}']][:3, 3].copy())
                sd['toe'].append(Wm[roles[f'toe_{s}']][:3, 3].copy() if f'toe_{s}' in roles else Wm[roles[f'foot_{s}']][:3, 3].copy())
                sd['knee'].append(Wm[roles[f'lowerleg_{s}']][:3, 3].copy())
                sd['hip'].append(Wm[roles[f'upperleg_{s}']][:3, 3].copy())
                if s in hinge_ax:
                    u, l, e, axis = hinge_ax[s]
                    th, phi = _leg_hinge_state(Wm, u, l, e, axis, seg, rig)
                    sd['th'].append(th); sd['phi'].append(phi)
                sd['ankle_y'].append(float(Wm[roles[f'foot_{s}']][1, 3]))
        for s, sd in cd['sides'].items():
            for k in ('foot', 'toe', 'knee', 'hip'):
                sd[k] = np.array(sd[k])
            sd['th'] = np.array(sd['th']); sd['phi'] = np.array(sd['phi']); sd['ankle_y'] = np.array(sd['ankle_y'])
            # trượt khi planted: tổng quãng ngang bàn chân qua các frame planted liên tiếp
            ay0 = rest['ankle_y0'].get(s, 0.0)
            planted = sd['ankle_y'] <= ay0 + 0.01 * H
            d = np.linalg.norm(np.diff(sd['foot'][:, [0, 2]], axis=0), axis=1)
            both = planted[:-1] & planted[1:]
            sd['planted'] = planted
            sd['slide'] = float(d[both].sum())
            sd['slide_H'] = sd['slide'] / H
            sd['planted_pct'] = float(planted.mean() * 100)
            sd['ankle_min'] = float(sd['ankle_y'].min()); sd['ankle_max'] = float(sd['ankle_y'].max())
            sd['toe_min'] = float(sd['toe'][:, 1].min())
            sd['toe_sink'] = max(0.0, ground0 - sd['toe_min'])
            sd['ankle_sink'] = max(0.0, ay0 - sd['ankle_min'])
            sd['lift'] = sd['ankle_max'] - ay0
            sd['th_max'] = float(sd['th'].max()) if len(sd['th']) else 0.0
            sd['th_min'] = float(sd['th'].min()) if len(sd['th']) else 0.0
            sd['th_range'] = sd['th_max'] - sd['th_min']
            sd['hyper'] = max(0.0, min(rest['th0'].get(s, 0.0), 0.0) - sd['th_min'])
            sd['phi_max'] = float(np.abs(sd['phi'] - rest['phi0'].get(s, 0.0)).max()) if len(sd['phi']) else 0.0
            sd['foot_travel'] = float(np.linalg.norm(np.diff(sd['foot'], axis=0), axis=1).sum())
        cd['hips_y'] = np.array(cd['hips_y']); cd['hips_xz'] = np.array(cd['hips_xz'])
        cd['hip_bob'] = float(cd['hips_y'].max() - cd['hips_y'].min()) if len(cd['hips_y']) else 0.0
        cd['hip_travel'] = float(np.linalg.norm(np.diff(cd['hips_xz'], axis=0), axis=1).sum()) if len(cd['hips_xz']) > 1 else 0.0
        clips[name] = cd
    return dict(H=H, ground0=ground0, roles=roles, rest=rest, clips=clips, rig=rig, sm=sm)


def _leg_table_header():
    print(f"  {'clip':24s} {'bên':>3s} {'gối max':>7s} {'gối ngược':>8s} {'gối lệch':>8s} "
          f"{'trượt':>7s} {'trượt/H':>7s} {'mắt cá min':>10s} {'nhấc cao':>8s} {'chạm đất':>8s}")


def _leg_row(name, s, sd, H):
    print(f"  {name[:24]:24s} {s:>3s} {sd['th_max']:6.1f}° {sd['hyper']:7.1f}° {sd['phi_max']:7.1f}° "
          f"{sd['slide']:6.3f}m {sd['slide_H']:6.1%} {sd['ankle_min']:9.3f}m {sd['lift']:7.3f}m {sd['planted_pct']:7.0f}%")


def cmd_legfix(inp, out=None, verbose=True):
    """Đo + gợi ý sửa chân từng clip/bên. --apply out.glb: chạy fix_animation
    (plant + ground + hinge) rồi đo lại, in bảng trước/sau."""
    glb = GLB(inp); ls = _leg_samples(glb); H = ls['H']
    print(f'== legfix {os.path.basename(inp)}  (H={H:.3f} m, {len(ls["clips"])} clip)')
    print('   Ngưỡng: gối ngược FAIL>25°/WARN>10° · trượt FAIL>8%/WARN>3% H · '
          'mắt cá hạ dưới nghỉ >10 mm = cắm đất · gối lệch ngang FAIL>60°/WARN>35° '
          '(mắt cá nghỉ của rig này là 0,122 m nên KHÔNG dùng ngưỡng tuyệt đối 0,02–0,09 m của boss1)')
    _leg_table_header()
    tot_slide = {}
    for name, cd in ls['clips'].items():
        for s, sd in cd['sides'].items():
            _leg_row(name, s, sd, H)
            tot_slide[s] = tot_slide.get(s, 0.0) + sd['slide']
    print(f"   Tổng trượt: L={tot_slide.get('L', 0):.3f} m  R={tot_slide.get('R', 0):.3f} m  "
          f"(chênh L−R={tot_slide.get('L', 0) - tot_slide.get('R', 0):+.3f} m)")
    worst = sorted(((sd['slide_H'], name, s) for name, cd in ls['clips'].items() for s, sd in cd['sides'].items()),
                   reverse=True)[:3]
    print('   Trượt nặng nhất: ' + '; '.join(f'{n} {s} {v:.1%}' for v, n, s in worst))
    print('   Gợi ý sửa: python3 rigclaude.py fix {} {}_legfix.glb  (fix_animation: plant chân + ground + hinge gối)'
          .format(os.path.basename(inp), os.path.splitext(os.path.basename(inp))[0]))
    res = dict(file=os.path.basename(inp), H=round(H, 4), total_slide={k: round(v, 4) for k, v in tot_slide.items()},
               worst_slide=[dict(clip=n, side=s, slide_H=round(v, 4)) for v, n, s in worst],
               clips={n: {s: dict(knee_max=round(sd['th_max'], 1), hyper=round(sd['hyper'], 1),
                                  phi_max=round(sd['phi_max'], 1), slide=round(sd['slide'], 4),
                                  slide_H=round(sd['slide_H'], 4), ankle_min=round(sd['ankle_min'], 3),
                                  lift=round(sd['lift'], 3), planted_pct=round(sd['planted_pct'], 1))
                          for s, sd in cd['sides'].items()} for n, cd in ls['clips'].items()})
    if out:
        print('[legfix] đang chạy fix_animation (plant + ground + hinge)…')
        G = GLB(inp); fix_structure(G); fix_animation(G)
        G.save(out, 'rigclaude legfix')
        ls2 = _leg_samples(GLB(out)); tot2 = {}
        for cd in ls2['clips'].values():
            for s, sd in cd['sides'].items():
                tot2[s] = tot2.get(s, 0.0) + sd['slide']
        print(f"   Sau sửa: tổng trượt L={tot2.get('L', 0):.3f} m  R={tot2.get('R', 0):.3f} m  "
              f"(trước L={tot_slide.get('L', 0):.3f} m, R={tot_slide.get('R', 0):.3f} m) → {out}")
        res['after'] = dict(file=os.path.basename(out), total_slide={k: round(v, 4) for k, v in tot2.items()})
    return res


def cmd_legcompare(a, b=None, verbose=True):
    """So sánh chi tiết 2 chân L/R (1 file) hoặc 2 file (a vs b, cùng clip/rest)."""
    la = _leg_samples(GLB(a)); H = la['H']
    print(f'== legcompare {os.path.basename(a)}  (H={H:.3f} m)')
    print('--- Tư thế nghỉ: độ dài xương L/R + lỗi gương (mm) ---')
    W0 = la['rest']['W0']; roles = la['roles']
    for s in ('L', 'R'):
        for up, lo in (('upperleg', 'lowerleg'), ('lowerleg', 'foot'), ('foot', 'toe')):
            if f'{up}_{s}' in roles and f'{lo}_{s}' in roles:
                ln = np.linalg.norm(W0[roles[f'{lo}_{s}']][:3, 3] - W0[roles[f'{up}_{s}']][:3, 3])
                print(f"   {up}_{s}→{lo}_{s}: {ln:.4f} m")
    for up, mm in la['rest']['mirror_mm'].items():
        print(f"   gương {up}: L↔R lệch {mm:.1f} mm")
    print(f"   gối nghỉ: th0 L={la['rest']['th0'].get('L', 0):.1f}° R={la['rest']['th0'].get('R', 0):.1f}° · "
          f"mắt cá nghỉ L={la['rest']['ankle_y0'].get('L', 0):.3f} m R={la['rest']['ankle_y0'].get('R', 0):.3f} m")
    print('--- Từng clip: chênh L−R (gối max, nhấc cao, trượt) ---')
    print(f"  {'clip':24s} {'Δgối max':>8s} {'Δnhấc':>7s} {'Δtrượt':>8s} {'trượt L':>8s} {'trượt R':>8s}")
    worst = []
    for name, cd in la['clips'].items():
        if 'L' not in cd['sides'] or 'R' not in cd['sides']:
            continue
        L, R = cd['sides']['L'], cd['sides']['R']
        dk = L['th_max'] - R['th_max']; dl = L['lift'] - R['lift']; ds = L['slide'] - R['slide']
        print(f"  {name[:24]:24s} {dk:+7.1f}° {dl:+6.3f}m {ds:+7.3f}m {L['slide']:7.3f}m {R['slide']:7.3f}m")
        worst.append((abs(dk), abs(ds), name))
    worst.sort(reverse=True)
    print('   Chênh gối/trượt lớn nhất: ' + '; '.join(f'{n} (Δgối {a:.1f}°, Δtrượt {b:.3f} m)' for a, b, n in worst[:3]))
    res = dict(file=os.path.basename(a), H=round(H, 4),
               rest_mirror_mm={k: round(v, 1) for k, v in la['rest']['mirror_mm'].items()},
               worst=[dict(clip=n, d_knee=round(a, 1), d_slide=round(b, 3)) for a, b, n in worst[:3]])
    if b:
        lb = _leg_samples(GLB(b))
        print(f'--- So 2 file: {os.path.basename(a)} vs {os.path.basename(b)} ---')
        print(f"  {'clip':24s} {'bên':>3s} {'Δtrượt':>8s} {'Δgối max':>8s} {'Δmắt cá min':>10s}")
        for name, cd in la['clips'].items():
            if name not in lb['clips']:
                continue
            for s, sd in cd['sides'].items():
                sd2 = lb['clips'][name]['sides'].get(s)
                if not sd2:
                    continue
                print(f"  {name[:24]:24s} {s:>3s} {sd['slide'] - sd2['slide']:+7.3f}m "
                      f"{sd['th_max'] - sd2['th_max']:+7.1f}° {sd['ankle_min'] - sd2['ankle_min']:+9.3f}m")
        res['compare_with'] = os.path.basename(b)
    return res


def cmd_footslide(inp, verbose=True):
    """Đo trượt chân từng clip × từng bên (chỉ khi bàn chân đang chạm đất)."""
    ls = _leg_samples(GLB(inp)); H = ls['H']
    print(f'== footslide {os.path.basename(inp)}  (H={H:.3f} m; planted = mắt cá ≤ nghỉ + 1%H)')
    print(f"  {'clip':24s} {'bên':>3s} {'trượt':>7s} {'trượt/H':>8s} {'chạm đất':>8s}  trạng thái")
    out = {}
    for name, cd in ls['clips'].items():
        out[name] = {}
        for s, sd in cd['sides'].items():
            st = 'FAIL' if sd['slide_H'] > 0.08 else 'WARN' if sd['slide_H'] > 0.03 else 'PASS'
            print(f"  {name[:24]:24s} {s:>3s} {sd['slide']:6.3f}m {sd['slide_H']:7.1%} {sd['planted_pct']:7.0f}%  {st}")
            out[name][s] = dict(slide=round(sd['slide'], 4), slide_H=round(sd['slide_H'], 4),
                                planted_pct=round(sd['planted_pct'], 1), status=st)
    return out


def cmd_footplant(inp, verbose=True):
    """Đo chân chạm đất / chìm / lơ lửng từng clip × từng bên (mắt cá + ngón chân)."""
    ls = _leg_samples(GLB(inp)); H = ls['H']
    print(f'== footplant {os.path.basename(inp)}  (H={H:.3f} m; mặt đất y={ls["ground0"]:.3f} m)')
    print(f"  {'clip':24s} {'bên':>3s} {'mắt cá min':>10s} {'mắt cá max':>10s} {'ngón min':>9s} "
          f"{'chìm ngón':>8s} {'chìm mắt cá':>10s} {'nhấc cao':>8s}")
    out = {}
    for name, cd in ls['clips'].items():
        out[name] = {}
        for s, sd in cd['sides'].items():
            print(f"  {name[:24]:24s} {s:>3s} {sd['ankle_min']:9.3f}m {sd['ankle_max']:9.3f}m {sd['toe_min']:8.3f}m "
                  f"{sd['toe_sink']:7.3f}m {sd['ankle_sink']:9.3f}m {sd['lift']:7.3f}m")
            out[name][s] = dict(ankle_min=round(sd['ankle_min'], 3), ankle_max=round(sd['ankle_max'], 3),
                                toe_min=round(sd['toe_min'], 3), toe_sink=round(sd['toe_sink'], 3),
                                ankle_sink=round(sd['ankle_sink'], 3), lift=round(sd['lift'], 3),
                                planted_pct=round(sd['planted_pct'], 1))
    return out


def _step_peaks(proj):
    """Số bước của 1 chân = số cực đại địa phương của vị trí bàn chân dọc hướng
    tiến (mỗi bước vung chân ra trước 1 lần). Đếm bằng mắt cá sẽ sai vì hông bob
    làm cả 2 mắt cá cùng nhô lên (Walk: mắt cá nhấc 2 lần/chân nhưng chỉ 1 bước/chân)."""
    if len(proj) < 5:
        return 0
    m = proj.mean(); r = proj.max() - proj.min()
    if r < 1e-6:
        return 0
    out = []
    for i in range(2, len(proj) - 2):
        if proj[i] == proj[i - 2:i + 3].max() and proj[i] > m + 0.25 * r and (not out or i - out[-1] >= 5):
            out.append(i)
    return len(out)


def cmd_gait(inp, verbose=True):
    """Đo dáng đi các clip di chuyển (Walk/Run/Jump…): sải chân, nhịp, đối xứng, hông bob."""
    ls = _leg_samples(GLB(inp)); H = ls['H']
    print(f'== gait {os.path.basename(inp)}  (H={H:.3f} m)')
    print(f"  {'clip':24s} {'sải chân':>8s} {'sải/H':>6s} {'nhịp':>7s} {'Δsải L−R':>8s} "
          f"{'hông bob':>8s} {'hông đi':>7s} {'bước L/R':>8s}")
    out = {}
    for name, cd in ls['clips'].items():
        if not re.search(r'walk|run|jog|sprint|jump|move|strafe|crawl', name, re.I):
            continue
        sides = cd['sides']
        if 'L' not in sides or 'R' not in sides:
            continue
        L, R = sides['L'], sides['R']
        # sải chân = khoảng cách XZ lớn nhất giữa 2 bàn chân trong clip
        d = np.linalg.norm(L['foot'][:, [0, 2]] - R['foot'][:, [0, 2]], axis=1)
        stride = float(d.max())
        # nhịp = số bước (đỉnh vung trước của từng chân) / thời lượng; Jump nhảy 2 chân
        # cùng lúc nên không đếm nhịp (để 0 bước, xem hông bob thay cho nhịp).
        fwd_xz = ls['rest']['fwd0'][[0, 2]]
        if re.search(r'walk|run|jog|sprint', name, re.I):
            steps = _step_peaks(L['foot'][:, [0, 2]] @ fwd_xz) + _step_peaks(R['foot'][:, [0, 2]] @ fwd_xz)
            cadence = steps / cd['dur'] * 60 if cd['dur'] > 0 else 0.0
        else:
            steps, cadence = 0, 0.0
        # sải từng bên = biên độ XZ bàn chân dọc hướng di chuyển trung bình của hông
        hv = cd['hips_xz'][-1] - cd['hips_xz'][0]
        fwd = hv / (np.linalg.norm(hv) + 1e-12) if np.linalg.norm(hv) > 1e-6 else np.array([0.0, 1.0])
        sL = float((L['foot'][:, [0, 2]] @ fwd).max() - (L['foot'][:, [0, 2]] @ fwd).min())
        sR = float((R['foot'][:, [0, 2]] @ fwd).max() - (R['foot'][:, [0, 2]] @ fwd).min())
        print(f"  {name[:24]:24s} {stride:7.3f}m {stride / H:5.1%} {cadence:6.0f}/ph {sL - sR:+7.3f}m "
              f"{cd['hip_bob']:7.3f}m {cd['hip_travel']:6.3f}m {steps:3d} bước")
        out[name] = dict(stride=round(stride, 3), stride_H=round(stride / H, 3), cadence=round(cadence, 1),
                         stride_L=round(sL, 3), stride_R=round(sR, 3), stride_asym=round(sL - sR, 3),
                         hip_bob=round(cd['hip_bob'], 3), hip_travel=round(cd['hip_travel'], 3), steps=steps)
    if not out:
        print('   (không có clip di chuyển Walk/Run/Jump… để đo dáng đi)')
    return out


def cmd_symmetry(inp, verbose=True):
    """Đo đối xứng toàn thân: tư thế nghỉ (gương qua Hips) + từng clip (L/R lệch, mm)."""
    ls = _leg_samples(GLB(inp)); H = ls['H']
    print(f'== symmetry {os.path.basename(inp)}  (H={H:.3f} m)')
    print('--- Tư thế nghỉ (lệch gương L↔R, mm) ---')
    worst_rest = 0.0
    for up, mm in ls['rest']['mirror_mm'].items():
        print(f"   {up:10s} {mm:6.1f} mm")
        worst_rest = max(worst_rest, mm)
    print(f'   Lệch gương nghỉ lớn nhất: {worst_rest:.1f} mm (PASS<10 mm, WARN<30 mm, FAIL≥30 mm)')
    print(f"   (Hips lệch khỏi trục giữa 2 đùi: {ls['rest'].get('hips_off_midline_mm', 0):.1f} mm — "
          f"lệch toàn khung, không phải lệch 1 chân)")
    print('--- Từng clip: độ bất đối xứng của ĐỘNG TÁC (mm, gương qua mặt phẳng dọc Hips) ---')
    print('    (Walk/Run/đòn đá 1 chân bất đối xứng là BÌNH THƯỜNG — chỉ tư thế nghỉ mới có ngưỡng PASS/FAIL)')
    print(f"  {'clip':24s} {'chân L↔R':>9s} {'tay L↔R':>9s} {'xấu nhất':>9s}")
    glb = GLB(inp); rig = ls['rig']; roles = ls['roles']
    W0 = ls['rest']['W0']; hips_k = roles.get('hips')
    out = dict(rest_mirror_mm={k: round(v, 1) for k, v in ls['rest']['mirror_mm'].items()}, clips={})
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        worst_leg = worst_arm = 0.0
        for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
            Wm = _joint_worlds(rig, rig.sample(an, t))
            hp = (Wm[roles['upperleg_L']][:3, 3] + Wm[roles['upperleg_R']][:3, 3]) / 2 \
                if 'upperleg_L' in roles and 'upperleg_R' in roles else Wm[hips_k][:3, 3]
            lat = Wm[hips_k][:3, :3] @ ls['rest']['lat_local']
            lat = lat / (np.linalg.norm(lat) + 1e-12)
            for up, acc in (('upperleg', 'leg'), ('lowerleg', 'leg'), ('foot', 'leg'),
                            ('upperarm', 'arm'), ('lowerarm', 'arm'), ('hand', 'arm')):
                if f'{up}_L' not in roles or f'{up}_R' not in roles:
                    continue
                pl = Wm[roles[f'{up}_L']][:3, 3]; pr = Wm[roles[f'{up}_R']][:3, 3]
                mir = pl - 2 * float((pl - hp) @ lat) * lat
                d = float(np.linalg.norm(mir - pr) * 1000)
                if acc == 'leg':
                    worst_leg = max(worst_leg, d)
                else:
                    worst_arm = max(worst_arm, d)
        print(f"  {name[:24]:24s} {worst_leg:8.0f}m {worst_arm:8.0f}m {max(worst_leg, worst_arm):8.0f}m")
        out['clips'][name] = dict(leg_mm=round(worst_leg, 1), arm_mm=round(worst_arm, 1))
    return out


def cmd_posediff(a, b, clip=None, time=0.0, verbose=True):
    """So 2 tư thế: 2 file ở tư thế nghỉ, hoặc cùng 1 clip tại thời điểm --time."""
    ga, gb = GLB(a), GLB(b)
    ra, rb = Rig(ga), Rig(gb)
    na = {ga.g['nodes'][j].get('name', ''): j for j in ra.joints}
    nb = {gb.g['nodes'][j].get('name', ''): j for j in rb.joints}
    common = [n for n in na if n in nb]
    if clip:
        an_a = next((x for x in ga.g.get('animations', []) if x.get('name') == clip), None)
        an_b = next((x for x in gb.g.get('animations', []) if x.get('name') == clip), None)
        if not an_a or not an_b:
            raise SystemExit(f'pose-diff: không có clip {clip} ở cả 2 file')
        Wa = _joint_worlds(ra, ra.sample(an_a, time)); Wb = _joint_worlds(rb, rb.sample(an_b, time))
        tag = f'clip {clip} @ {time:.2f}s'
    else:
        Wa = _joint_worlds(ra, {}); Wb = _joint_worlds(rb, {})
        tag = 'tư thế nghỉ'
    print(f'== pose-diff {os.path.basename(a)} vs {os.path.basename(b)}  ({tag}, {len(common)} xương chung)')
    print(f"  {'xương':28s} {'Δx':>7s} {'Δy':>7s} {'Δz':>7s} {'|Δ|':>7s}")
    rows = []
    for n in common:
        pa = Wa[ra.joints.index(na[n])][:3, 3]; pb = Wb[rb.joints.index(nb[n])][:3, 3]
        d = (pa - pb) * 1000
        rows.append((float(np.linalg.norm(d)), n, d))
    rows.sort(reverse=True)
    for mag, n, d in rows:
        print(f"  {n[:28]:28s} {d[0]:+6.1f} {d[1]:+6.1f} {d[2]:+6.1f} {mag:6.1f} mm")
    print(f"   Lệch lớn nhất: {rows[0][1]} {rows[0][0]:.1f} mm · trung bình: "
          f"{sum(r[0] for r in rows) / len(rows):.1f} mm")
    return dict(a=os.path.basename(a), b=os.path.basename(b), tag=tag,
                max_mm=round(rows[0][0], 1), max_joint=rows[0][1],
                mean_mm=round(sum(r[0] for r in rows) / len(rows), 1),
                joints={n: round(m, 1) for m, n, _ in rows})


def cmd_batchtest(files, json_path=None, verbose=True):
    """Chạy rigclaude_test hàng loạt nhiều file, bảng điểm so sánh."""
    import rigclaude_test as rt
    print(f'== batch-test {len(files)} file (fps=5, không render ảnh)')
    print(f"  {'file':34s} {'điểm cũ':>7s} {'điểm mới':>8s} {'FAIL':>5s} {'WARN':>5s} {'mục':>5s}")
    rows = []
    for f in files:
        try:
            R = rt.run(f, fps=5, images=0, verbose=False)
            s, fa, wa = R.score(); sn = R.score_new()
            print(f"  {os.path.basename(f)[:34]:34s} {s:7d} {sn:8d} {fa:5d} {wa:5d} {len(R.items):5d}")
            rows.append(dict(file=os.path.basename(f), score=s, score_new=sn, fails=fa, warns=wa,
                             items=len(R.items), group_scores=R.group_scores()))
        except Exception as e:
            print(f"  {os.path.basename(f)[:34]:34s}  LỖI: {e}")
            rows.append(dict(file=os.path.basename(f), error=str(e)))
    if json_path:
        json.dump(rows, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('  JSON:', json_path)
    return rows


def cmd_clipstats(inp, verbose=True):
    """Thống kê từng clip: thời lượng, hông đi/bob, gối max L/R, nhấc chân, quãng chân."""
    ls = _leg_samples(GLB(inp)); H = ls['H']
    print(f'== clipstats {os.path.basename(inp)}  (H={H:.3f} m, {len(ls["clips"])} clip)')
    print(f"  {'clip':24s} {'dài':>5s} {'hông đi':>7s} {'hông bob':>8s} {'gối max L':>8s} {'gối max R':>8s} "
          f"{'nhấc L':>6s} {'nhấc R':>6s} {'chân đi L':>8s} {'chân đi R':>8s}")
    out = {}
    for name, cd in ls['clips'].items():
        L = cd['sides'].get('L', {}); R = cd['sides'].get('R', {})
        print(f"  {name[:24]:24s} {cd['dur']:4.2f}s {cd['hip_travel']:6.3f}m {cd['hip_bob']:7.3f}m "
              f"{L.get('th_max', 0):7.1f}° {R.get('th_max', 0):7.1f}° {L.get('lift', 0):5.3f}m {R.get('lift', 0):5.3f}m "
              f"{L.get('foot_travel', 0):7.3f}m {R.get('foot_travel', 0):7.3f}m")
        out[name] = dict(dur=round(cd['dur'], 3), hip_travel=round(cd['hip_travel'], 3), hip_bob=round(cd['hip_bob'], 3),
                         knee_max_L=round(L.get('th_max', 0), 1), knee_max_R=round(R.get('th_max', 0), 1),
                         lift_L=round(L.get('lift', 0), 3), lift_R=round(R.get('lift', 0), 3),
                         foot_travel_L=round(L.get('foot_travel', 0), 3), foot_travel_R=round(R.get('foot_travel', 0), 3))
    return out


def cmd_bonelen(inp, verbose=True):
    """Đo xương co/giãn từng clip: độ dài khớp cha–con so với tư thế nghỉ (%, xấu nhất)."""
    glb = GLB(inp); ls = _leg_samples(glb)
    rig = ls['rig']; roles = ls['roles']; rest0 = ls['rest']['bonelen0']
    print(f'== bonelen {os.path.basename(inp)}  (ngưỡng WARN>2% / FAIL>10% — xương co giãn trong clip)')
    rows = []
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        worst = (0.0, '', 0.0)
        for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
            Wm = _joint_worlds(rig, rig.sample(an, t))
            for k, l0 in rest0.items():
                if l0 < 1e-4 * ls['H']:
                    continue
                ln = float(np.linalg.norm(Wm[k][:3, 3] - Wm[rig.jparent[k]][:3, 3]))
                d = abs(ln / l0 - 1) * 100
                if d > worst[0]:
                    worst = (d, rig.names[k], ln / l0)
        rows.append((worst[0], name, worst[1]))
        st = 'FAIL' if worst[0] > 10 else 'WARN' if worst[0] > 2 else 'PASS'
        print(f"   {name[:24]:24s} co/giãn lớn nhất {worst[0]:5.2f}%  ({worst[1]})  {st}")
    rows.sort(reverse=True)
    print(f"   Xấu nhất: {rows[0][1]} {rows[0][0]:.2f}% ({rows[0][2]})")
    return [dict(clip=n, max_pct=round(v, 2), bone=b) for v, n, b in rows]



# ----------------------------------------------------------------------------
# 7c. ĐO TAY / CHUYỂN ĐỘNG (vòng mở rộng 2026-12-02, Track B — user báo 2 tay đơ
# cứng ở file Hòa Thượng 2 + interpolation giật + pop khi chuyển clip).
# Lệnh mới: armfix, armcompare, wrist, elbow, shoulder, jointtravel, interp,
# clipdiff. Đo bằng vị trí/góc khớp world, mẫu 30 fps (không LBS).
# ----------------------------------------------------------------------------
def _mat2quat(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return np.array([(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4])
    i = int(np.argmax(np.diag(R)))
    if i == 0:
        s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        return np.array([s / 4, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s, (R[2, 1] - R[1, 2]) / s])
    if i == 1:
        s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        return np.array([(R[0, 1] + R[1, 0]) / s, s / 4, (R[1, 2] + R[2, 1]) / s, (R[0, 2] - R[2, 0]) / s])
    s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
    return np.array([(R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, s / 4, (R[1, 0] - R[0, 1]) / s])


def _qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def _qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def _twist_about(q_rel, q_rel0, axis_local):
    """Góc xoắn CÓ DẤU (độ) quanh trục axis_local — cùng công thức rigclaude_test."""
    dq = _qmul(q_rel, _qconj(q_rel0))
    a = 2 * math.degrees(math.atan2(float(np.dot(dq[:3], axis_local)), float(dq[3])))
    return (a + 180) % 360 - 180


def _hand_key_counts(glb, rig, roles):
    """Số key rotation của xương Hand mỗi clip (0 key = tay đơ cứng: không có key cổ tay).
    roles[] là số thứ tự khớp trong rig.joints — node global = rig.joints[k]."""
    g = glb.g; out = {}
    for an in g.get('animations', []):
        name = an.get('name') or 'anim'
        cnt = {}
        for s in ('L', 'R'):
            hk = roles.get(f'hand_{s}')
            n = 0
            if hk is not None:
                node_idx = rig.joints[hk]
                for c in an['channels']:
                    if c['target']['path'] == 'rotation' and c['target'].get('node') == node_idx:
                        n += int(g['accessors'][an['samplers'][c['sampler']]['input']]['count'])
            cnt[s] = n
        out[name] = cnt
    return out


def _arm_samples(glb, fps=LEG_FPS):
    """Lấy mẫu tay mọi clip. Trả dict clips{name: {side: {...}}} + rest + key_counts."""
    g = glb.g
    rig = Rig(glb); sm = SkinMesh(glb)
    roles = map_roles(rig.names)
    H = sm.height
    W0 = _joint_worlds(rig, {})
    seg = bone_segments(rig, sm, ['root', 'armature', '*_end', '*ik*'])
    # truc khuỷu: nhu rigclaude_test._hinge_info (khuyu gap ve phia truoc bap tay)
    elbow_ax = {}
    for s in ('L', 'R'):
        if f'upperarm_{s}' in roles and f'lowerarm_{s}' in roles:
            u, l = roles[f'upperarm_{s}'], roles[f'lowerarm_{s}']
            ch = [k for k in range(len(rig.joints)) if rig.jparent[k] == l]
            e = ch[0] if ch else None
            Ru0 = W0[u][:3, :3] / np.linalg.norm(W0[u][:3, :3], axis=0)
            elbow_ax[s] = (u, l, e, Ru0.T @ np.array([0, 0, 1.0]))
    # cap co tay: q_rel0 + truc cang tay local
    wrist_ref = {}
    for s in ('L', 'R'):
        if f'hand_{s}' in roles and f'lowerarm_{s}' in roles:
            hk, lk = roles[f'hand_{s}'], roles[f'lowerarm_{s}']
            Rf0 = W0[lk][:3, :3] / np.linalg.norm(W0[lk][:3, :3], axis=0)
            Rh0 = W0[hk][:3, :3] / np.linalg.norm(W0[hk][:3, :3], axis=0)
            q_rel0 = _qmul(_qconj(_mat2quat(Rf0)), _mat2quat(Rh0))
            ax = np.linalg.inv(Rf0) @ (W0[hk][:3, 3] - W0[lk][:3, 3])
            wrist_ref[s] = (hk, lk, q_rel0, ax / (np.linalg.norm(ax) + 1e-12))
    rest = {'W0': W0, 'th0': {}, 'phi0': {}, 'arm_dir0': {}}
    for s, (u, l, e, axis) in elbow_ax.items():
        th0, phi0 = _leg_hinge_state(W0, u, l, e, axis, seg, rig)
        rest['th0'][s] = th0; rest['phi0'][s] = phi0
        rest['arm_dir0'][s] = (W0[l][:3, 3] - W0[u][:3, 3])
        rest['arm_dir0'][s] /= np.linalg.norm(rest['arm_dir0'][s]) + 1e-12
    clips = {}
    for an in g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * fps)) + 1)
        ts = np.linspace(0, dur, n)
        cd = {'dur': dur, 'n': n, 'sides': {}}
        for s in ('L', 'R'):
            if f'hand_{s}' not in roles:
                continue
            cd['sides'][s] = {'hand': [], 'tw': [], 'th': [], 'phi': [], 'swing': []}
        for t in ts:
            Wm = _joint_worlds(rig, rig.sample(an, t))
            for s, sd in cd['sides'].items():
                hk = roles[f'hand_{s}']
                sd['hand'].append(Wm[hk][:3, 3].copy())
                if s in wrist_ref:
                    hkk, lk, q0, ax = wrist_ref[s]
                    Rf = Wm[lk][:3, :3] / np.linalg.norm(Wm[lk][:3, :3], axis=0)
                    Rh = Wm[hk][:3, :3] / np.linalg.norm(Wm[hk][:3, :3], axis=0)
                    q_rel = _qmul(_qconj(_mat2quat(Rf)), _mat2quat(Rh))
                    sd['tw'].append(_twist_about(q_rel, q0, ax))
                if s in elbow_ax:
                    u, l, e, axis = elbow_ax[s]
                    th, phi = _leg_hinge_state(Wm, u, l, e, axis, seg, rig)
                    sd['th'].append(th); sd['phi'].append(phi)
                    d = Wm[l][:3, 3] - Wm[u][:3, 3]
                    d = d / (np.linalg.norm(d) + 1e-12)
                    sd['swing'].append(math.degrees(math.acos(np.clip(float(d @ rest['arm_dir0'][s]), -1, 1))))
        for s, sd in cd['sides'].items():
            sd['hand'] = np.array(sd['hand'])
            sd['tw'] = np.array(sd['tw']); sd['th'] = np.array(sd['th'])
            sd['phi'] = np.array(sd['phi']); sd['swing'] = np.array(sd['swing'])
            sd['travel'] = float(np.linalg.norm(np.diff(sd['hand'], axis=0), axis=1).sum())
            sd['bbox'] = float(np.linalg.norm(sd['hand'].max(0) - sd['hand'].min(0))) if len(sd['hand']) else 0.0
            sd['twist_range'] = float(sd['tw'].max() - sd['tw'].min()) if len(sd['tw']) else 0.0
            sd['th_max'] = float(sd['th'].max()) if len(sd['th']) else 0.0
            sd['th_min'] = float(sd['th'].min()) if len(sd['th']) else 0.0
            sd['th_range'] = sd['th_max'] - sd['th_min']
            sd['hyper'] = max(0.0, min(rest['th0'].get(s, 0.0), 0.0) - sd['th_min'])
            sd['phi_max'] = float(np.abs(sd['phi'] - rest['phi0'].get(s, 0.0)).max()) if len(sd['phi']) else 0.0
            sd['swing_max'] = float(sd['swing'].max()) if len(sd['swing']) else 0.0
            dt = cd['dur'] / max(1, cd['n'] - 1)
            sd['speed_max'] = float(np.linalg.norm(np.diff(sd['hand'], axis=0), axis=1).max() / dt) if len(sd['hand']) > 1 else 0.0
        clips[name] = cd
    return dict(H=H, roles=roles, rest=rest, clips=clips, rig=rig,
                key_counts=_hand_key_counts(glb, rig, roles))


def cmd_armfix(inp, out=None, verbose=True):
    """Đo + gợi ý sửa tay từng clip/bên. --apply out.glb: chạy fix_animation rồi đo lại."""
    glb = GLB(inp); ls = _arm_samples(glb); H = ls['H']
    print(f'== armfix {os.path.basename(inp)}  (H={H:.3f} m, {len(ls["clips"])} clip)')
    print('   Tay đơ = bàn tay di chuyển mà cổ tay không xoắn (twist_range ~0°) + không có key xoay Hand.')
    print(f"  {'clip':24s} {'bên':>3s} {'tay đi':>7s} {'xoắn cổ tay':>10s} {'key Hand':>8s} "
          f"{'khuỷu max':>9s} {'khuỷu ngược':>10s} {'vung vai':>8s}")
    for name, cd in ls['clips'].items():
        for s, sd in cd['sides'].items():
            stiff = 'ĐƠ' if sd['travel'] > 0.5 and sd['twist_range'] < 5 else ''
            print(f"  {name[:24]:24s} {s:>3s} {sd['travel']:6.3f}m {sd['twist_range']:9.1f}° "
                  f"{ls['key_counts'][name][s]:8d} {sd['th_max']:8.1f}° {sd['hyper']:9.1f}° "
                  f"{sd['swing_max']:7.1f}° {stiff}")
    print('   Gợi ý sửa: thêm key xoay cổ tay (Hand) vào clip procedural — fix_animation không sinh key tay mới;')
    print('   chạy: python3 rigclaude.py fix {} {}_armfix.glb  (kẹp hinge khuỷu + collide tay xuyên thân)'
          .format(os.path.basename(inp), os.path.splitext(os.path.basename(inp))[0]))
    res = dict(file=os.path.basename(inp), H=round(H, 4),
               clips={n: {s: dict(travel=round(sd['travel'], 3), twist_range=round(sd['twist_range'], 1),
                                  hand_keys=ls['key_counts'][n][s], elbow_max=round(sd['th_max'], 1),
                                  hyper=round(sd['hyper'], 1), swing_max=round(sd['swing_max'], 1))
                          for s, sd in cd['sides'].items()} for n, cd in ls['clips'].items()})
    if out:
        print('[armfix] đang chạy fix_animation (hinge + collide)…')
        G = GLB(inp); fix_structure(G); fix_animation(G)
        G.save(out, 'rigclaude armfix')
        ls2 = _arm_samples(GLB(out))
        print('   Sau sửa (khuỷu ngược max / tay đơ còn lại):')
        for name, cd in ls2['clips'].items():
            for s, sd in cd['sides'].items():
                before = res['clips'][name][s]
                print(f"   {name[:24]:24s} {s} khuỷu ngược {before['hyper']:.1f}° → {sd['hyper']:.1f}° · "
                      f"xoắn cổ tay {before['twist_range']:.1f}° → {sd['twist_range']:.1f}°")
        res['after_file'] = os.path.basename(out)
    return res


def cmd_armcompare(inp, verbose=True):
    """So sánh chi tiết 2 tay L/R: tư thế nghỉ + từng clip (tay đi, xoắn, khuỷu, vung vai)."""
    ls = _arm_samples(GLB(inp)); H = ls['H']
    print(f'== armcompare {os.path.basename(inp)}  (H={H:.3f} m)')
    print(f"  {'clip':24s} {'Δtay đi':>8s} {'Δxoắn':>7s} {'Δkhuỷu max':>10s} {'Δvung vai':>9s} {'tay đi L':>8s} {'tay đi R':>8s}")
    worst = []
    for name, cd in ls['clips'].items():
        if 'L' not in cd['sides'] or 'R' not in cd['sides']:
            continue
        L, R = cd['sides']['L'], cd['sides']['R']
        dt = L['travel'] - R['travel']; dw = L['twist_range'] - R['twist_range']
        de = L['th_max'] - R['th_max']; ds = L['swing_max'] - R['swing_max']
        print(f"  {name[:24]:24s} {dt:+7.3f}m {dw:+6.1f}° {de:+9.1f}° {ds:+8.1f}° {L['travel']:7.3f}m {R['travel']:7.3f}m")
        worst.append((abs(dt), abs(de), name))
    worst.sort(reverse=True)
    print('   Chênh tay đi/khuỷu lớn nhất: ' + '; '.join(f'{n} (Δđi {a:.3f} m, Δkhuỷu {b:.1f}°)' for a, b, n in worst[:3]))
    return dict(file=os.path.basename(inp), H=round(H, 4),
                worst=[dict(clip=n, d_travel=round(a, 3), d_elbow=round(b, 1)) for a, b, n in worst[:3]])


def cmd_wrist(inp, verbose=True):
    """Đo cổ tay từng clip × từng bên: biên độ xoắn + số key xoay Hand (0 key = tay đơ)."""
    ls = _arm_samples(GLB(inp))
    print(f'== wrist {os.path.basename(inp)}  (xoắn = biên độ góc cổ tay quanh trục cẳng tay)')
    print(f"  {'clip':24s} {'bên':>3s} {'xoắn cổ tay':>10s} {'key Hand':>8s} {'tay đi':>7s}  trạng thái")
    out = {}
    for name, cd in ls['clips'].items():
        out[name] = {}
        for s, sd in cd['sides'].items():
            keys = ls['key_counts'][name][s]
            if keys == 0 and sd['travel'] > 0.5:
                st = 'FAIL (đơ: 0 key)'
            elif sd['twist_range'] < 5 and sd['travel'] > 0.5:
                st = 'FAIL (đơ)'
            elif sd['twist_range'] < 15:
                st = 'WARN'
            else:
                st = 'PASS'
            print(f"  {name[:24]:24s} {s:>3s} {sd['twist_range']:9.1f}° {keys:8d} {sd['travel']:6.3f}m  {st}")
            out[name][s] = dict(twist_range=round(sd['twist_range'], 1), hand_keys=keys,
                                travel=round(sd['travel'], 3), status=st)
    return out


def cmd_elbow(inp, verbose=True):
    """Đo khuỷu từng clip × từng bên: gập max/biên độ/gập ngược/lệch ngang."""
    ls = _arm_samples(GLB(inp))
    print(f'== elbow {os.path.basename(inp)}  (gập: theta hinge khuỷu, >0 gập đúng chiều)')
    print(f"  {'clip':24s} {'bên':>3s} {'gập max':>8s} {'gập min':>8s} {'biên độ':>8s} {'gập ngược':>9s} {'lệch ngang':>9s}")
    out = {}
    for name, cd in ls['clips'].items():
        out[name] = {}
        for s, sd in cd['sides'].items():
            print(f"  {name[:24]:24s} {s:>3s} {sd['th_max']:7.1f}° {sd['th_min']:7.1f}° {sd['th_range']:7.1f}° "
                  f"{sd['hyper']:8.1f}° {sd['phi_max']:8.1f}°")
            out[name][s] = dict(flex_max=round(sd['th_max'], 1), flex_min=round(sd['th_min'], 1),
                                flex_range=round(sd['th_range'], 1), hyper=round(sd['hyper'], 1),
                                offaxis=round(sd['phi_max'], 1))
    return out


def cmd_shoulder(inp, verbose=True):
    """Đo vai từng clip × từng bên: góc vung cánh tay (hướng khuỷu−vai so với nghỉ) + tốc độ tay."""
    ls = _arm_samples(GLB(inp))
    print(f'== shoulder {os.path.basename(inp)}  (vung = góc lớn nhất của hướng cánh tay so với nghỉ)')
    print(f"  {'clip':24s} {'bên':>3s} {'vung vai':>8s} {'tốc độ tay max':>14s} {'tay đi':>7s}")
    out = {}
    for name, cd in ls['clips'].items():
        out[name] = {}
        for s, sd in cd['sides'].items():
            print(f"  {name[:24]:24s} {s:>3s} {sd['swing_max']:7.1f}° {sd['speed_max']:12.2f} m/s {sd['travel']:6.3f}m")
            out[name][s] = dict(swing_max=round(sd['swing_max'], 1), speed_max=round(sd['speed_max'], 2),
                                travel=round(sd['travel'], 3))
    return out


def cmd_jointtravel(inp, verbose=True):
    """Đo quãng di chuyển từng khớp × từng clip (mẫu 30 fps): khớp nào đơ (đi ~0) / bận nhất."""
    glb = GLB(inp); rig = Rig(glb); roles = map_roles(rig.names)
    print(f'== jointtravel {os.path.basename(inp)}  (quãng di chuyển khớp, m — đơ = đi < 0,05 m trong clip dài)')
    out = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * LEG_FPS)) + 1)
        pos = {k: [] for k in range(len(rig.joints))}
        for t in np.linspace(0, dur, n):
            Wm = _joint_worlds(rig, rig.sample(an, t))
            for k in range(len(rig.joints)):
                pos[k].append(Wm[k][:3, 3].copy())
        trav = {}
        for k, p in pos.items():
            p = np.array(p)
            trav[k] = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
        limb = [k for k, nm in enumerate(rig.names)
                if any(r in nm for r in ('Hand', 'Foot', 'Toe', 'ForeArm', 'Leg', 'Arm')) and 'Index' not in nm]
        stiff = sorted(((trav[k], rig.names[k]) for k in limb))[:3]
        busy = sorted(((trav[k], rig.names[k]) for k in trav), reverse=True)[:3]
        print(f"  {name[:24]:24s} đơ nhất: " + '; '.join(f'{nm} {v:.3f}m' for v, nm in stiff) +
              f"  |  bận nhất: " + '; '.join(f'{nm} {v:.3f}m' for v, nm in busy))
        out[name] = dict(stiffest=[dict(joint=nm, travel=round(v, 3)) for v, nm in stiff],
                         busiest=[dict(joint=nm, travel=round(v, 3)) for v, nm in busy],
                         travel={rig.names[k]: round(v, 3) for k, v in trav.items()})
    return out


def cmd_interp(inp, verbose=True):
    """Đo interpolation giật từng clip: bước nhảy góc lớn nhất/frame + jerk (đổi gia tốc)."""
    glb = GLB(inp); rig = Rig(glb)
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    print(f'== interp {os.path.basename(inp)}  (mẫu 30 fps; pop = |Δgóc| lớn nhất 1 frame; jerk = |Δ²góc|)')
    print(f"  {'clip':24s} {'pop max':>8s} {'xương pop':>22s} {'jerk max':>9s} {'xương jerk':>22s}")
    out = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * LEG_FPS)) + 1)
        angs = {k: [] for k in range(len(rig.joints))}
        for t in np.linspace(0, dur, n):
            ov = rig.sample(an, t)
            for k, j in enumerate(rig.joints):
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                angs[k].append(2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12)))))
        pop = (0.0, ''); jerk = (0.0, '')
        for k, a in angs.items():
            a = np.array(a)
            if len(a) < 2:
                continue
            d1 = np.abs(np.diff(a))
            if d1.max() > pop[0]:
                pop = (float(d1.max()), rig.names[k])
            if len(a) >= 3:
                d2 = np.abs(np.diff(d1))
                if d2.max() > jerk[0]:
                    jerk = (float(d2.max()), rig.names[k])
        print(f"  {name[:24]:24s} {pop[0]:7.1f}° {pop[1][:22]:>22s} {jerk[0]:8.1f}° {jerk[1][:22]:>22s}")
        out[name] = dict(pop_max=round(pop[0], 1), pop_joint=pop[1], jerk_max=round(jerk[0], 1), jerk_joint=jerk[1])
    return out


def cmd_clipdiff(inp, a=None, b=None, all_pairs=False, verbose=True):
    """So 2 clip trong 1 file: lệch vị trí khớp khi chuyển clip (pop). --all: mọi cặp liên tiếp."""
    glb = GLB(inp); rig = Rig(glb)
    anims = glb.g.get('animations', [])
    by_name = {an.get('name'): an for an in anims}

    def pose_at(an, t):
        Wm = _joint_worlds(rig, rig.sample(an, t))
        return [Wm[k][:3, 3].copy() for k in range(len(rig.joints))]

    def diff_pair(an_a, an_b):
        Pa = pose_at(an_a, rig.duration(an_a)); Pb = pose_at(an_b, 0.0)
        diffs = sorted(((float(np.linalg.norm(Pa[k] - Pb[k]) * 1000), rig.names[k]) for k in range(len(rig.joints))),
                       reverse=True)
        wL = next((v for v, nm in diffs if 'LeftHand' in nm and 'Index' not in nm), 0.0)
        wR = next((v for v, nm in diffs if 'RightHand' in nm and 'Index' not in nm), 0.0)
        hip = next((v for v, nm in diffs if nm.endswith(':Hips')), 0.0)
        return dict(a=an_a.get('name'), b=an_b.get('name'), max_mm=round(diffs[0][0], 1),
                    max_joint=diffs[0][1], wrist_L_mm=round(wL, 1), wrist_R_mm=round(wR, 1),
                    hip_mm=round(hip, 1),
                    top=[dict(joint=nm, mm=round(v, 1)) for v, nm in diffs[:3]])
    pairs = []
    if all_pairs:
        pairs = [(anims[i], anims[(i + 1) % len(anims)]) for i in range(len(anims))]
    else:
        if not a or not b or a not in by_name or b not in by_name:
            raise SystemExit('clipdiff: cần 2 tên clip có trong file (xem clipstats để lấy tên), hoặc dùng --all')
        pairs = [(by_name[a], by_name[b])]
    print(f'== clipdiff {os.path.basename(inp)}  (lệch vị trí khớp cuối clip A → đầu clip B)')
    print(f"  {'A':24s} -> {'B':24s} {'pop max':>8s} {'xương':>22s} {'cổ tay L':>8s} {'cổ tay R':>8s} {'hông':>7s}")
    out = []
    for an_a, an_b in pairs:
        d = diff_pair(an_a, an_b)
        print(f"  {d['a'][:24]:24s} -> {d['b'][:24]:24s} {d['max_mm']:7.0f}mm {d['max_joint'][:22]:>22s} "
              f"{d['wrist_L_mm']:7.0f}mm {d['wrist_R_mm']:7.0f}mm {d['hip_mm']:6.0f}mm")
        out.append(d)
    return out



# ----------------------------------------------------------------------------
# LENH MOI DOT 3 (2026-12-02, Track B — user yeu cau mo rong them nua):
# smooth, secondary, retarget-check, posfix, export-report, compare-rig,
# weight-map, fix-report, loopfix, keyframes, rootmotion.
# Tat ca do that tren file Hoa Thuong 2 (15 clip), co output do duoc.
# Chen vao rigclaude.py ngay truoc "def main".
# ----------------------------------------------------------------------------
MIXAMO_REF = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
              'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand',
              'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
              'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
              'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase',
              'LeftHandThumb1', 'LeftHandThumb2', 'LeftHandIndex1', 'LeftHandMiddle1',
              'RightHandThumb1', 'RightHandThumb2', 'RightHandIndex1', 'RightHandMiddle1']
CMU_REF = ['root', 'lowerback', 'upperback', 'thorax', 'lowerneck', 'upperneck', 'head',
           'lclavicle', 'rclavicle', 'lhumerus', 'rhumerus', 'lelbow', 'relbow',
           'lwrist', 'rwrist', 'lhand', 'rhand', 'lfemur', 'rfemur', 'ltibia', 'rtibia',
           'lfoot', 'rfoot', 'ltoes', 'rtoes', 'lthumb', 'rthumb', 'lfingers', 'rfingers']
LOOP_RE2 = re.compile(r'idle|walk|run|loop|cycle|jog|sprint|breath', re.I)


def _norm_bone(nm):
    """Chuan hoa ten xuong de so sanh: bo namespace, ha chu thuong, bo _ . -."""
    nm = nm.split(':')[-1].split('|')[-1]
    return re.sub(r'[^a-z0-9]', '', nm.lower())


def _pop_jerk_of(rig, an, rest_q, fps=30):
    """(pop_max, pop_joint, jerk_max, jerk_joint) cua 1 clip — cung cong thuc cmd_interp."""
    dur = rig.duration(an)
    n = max(2, int(round(dur * fps)) + 1)
    angs = {k: [] for k in range(len(rig.joints))}
    for t in np.linspace(0, dur, n):
        ov = rig.sample(an, t)
        for k, j in enumerate(rig.joints):
            q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
            angs[k].append(2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12)))))
    pop = (0.0, ''); jerk = (0.0, '')
    for k, a in angs.items():
        a = np.array(a)
        if len(a) < 2:
            continue
        d1 = np.abs(np.diff(a))
        if d1.max() > pop[0]:
            pop = (float(d1.max()), rig.names[k])
        if len(a) >= 3:
            d2 = np.abs(np.diff(d1))
            if d2.max() > jerk[0]:
                jerk = (float(d2.max()), rig.names[k])
    return pop, jerk


def cmd_smooth(inp, out=None, window=3, verbose=True):
    """Lam muot interpolation: trung binh truot (cua so `window`) tren key xoay
    cua moi clip (slerp theo dau cua quat hien tai), do lai pop/jerk truoc/sau."""
    glb = GLB(inp); rig = Rig(glb)
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    print(f'== smooth {os.path.basename(inp)}  (cửa sổ {window} key — chỉ xoay, không động translation/plant)')
    print(f"  {'clip':24s} {'pop trước':>9s} {'pop sau':>8s} {'jerk trước':>10s} {'jerk sau':>9s} {'giảm pop':>8s}")
    res = {}
    half = window // 2
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        pop0, jerk0 = _pop_jerk_of(rig, an, rest_q)
        # lam muot tung sampler rotation: trung binh cua so, can dau quat theo q[i]
        for s in an['samplers']:
            ch = next((c for c in an['channels'] if c['sampler'] == an['samplers'].index(s)), None)
            if ch is None or ch.get('target', {}).get('path') != 'rotation':
                continue
            Q = glb.acc(s['output']).astype(float)
            if len(Q) < 3:
                continue
            Q = Q / (np.linalg.norm(Q, axis=1, keepdims=True) + 1e-12)
            Qs = Q.copy()
            for i in range(len(Q)):
                lo, hi = max(0, i - half), min(len(Q), i + half + 1)
                W = Q[lo:hi].copy()
                flip = (W @ Q[i]) < 0
                W[flip] *= -1
                m = W.mean(0)
                Qs[i] = m / (np.linalg.norm(m) + 1e-12)
            glb.set_acc(s['output'], Qs.astype(np.float32))
        # do lai tren GLB da sua trong bo nho (set_acc da thay doi accessor)
        pop1, jerk1 = _pop_jerk_of(rig, an, rest_q)
        red = (pop0[0] - pop1[0]) / pop0[0] * 100 if pop0[0] > 0 else 0.0
        print(f"  {name[:24]:24s} {pop0[0]:8.1f}° {pop1[0]:7.1f}° {jerk0[0]:9.1f}° {jerk1[0]:8.1f}° {red:7.0f}%")
        res[name] = dict(pop_before=round(pop0[0], 1), pop_joint=pop0[1], pop_after=round(pop1[0], 1),
                         jerk_before=round(jerk0[0], 1), jerk_after=round(jerk1[0], 1),
                         pop_reduction_pct=round(red, 1))
    if out:
        glb.save(out, 'rigclaude smooth')
        print(f'   → đã ghi {out} ({os.path.getsize(out)} B). Kiểm lại: pop/jerk đo trên file mới phải khớp cột "sau".')
    else:
        print('   (chưa ghi file — thêm --apply OUT.glb để ghi file đã làm mượt)')
    return res


def cmd_secondary(inp, verbose=True):
    """Do secondary motion tung clip:
    - residual: jitter cap frame = RMS hieu cap 2 vi tri tay/chan (mm).
      Chuyen dong muot ~1–3 mm; key nhieu/gap len 5–15 mm.
    - overshoot: sau khi toc do goc vai (upperarm) giam duoi 20% dinh, tay di
      them bao xa trong 0,3 s (tay vuot qua roi moi dung).
    - lag: do tre (frame) giua dinh toc do tay va dinh toc do goc vai."""
    glb = GLB(inp); rig = Rig(glb); roles = map_roles(rig.names)
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    print(f'== secondary {os.path.basename(inp)}  (mẫu 30 fps)')
    print(f"  {'clip':24s} {'resid tay L':>11s} {'resid tay R':>11s} {'resid chân L':>11s} {'overshoot':>9s} {'lag tay-vai':>10s}")
    out = {}
    chest_k = roles.get('chest') or roles.get('spine')
    hips_k = roles.get('hips')
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * 30)) + 1)
        ts = np.linspace(0, dur, n)
        # ext2: hệ số chuẩn hoá jitter theo bước key của clip này (1 lần/clip).
        jk = jitter_key_factor(key_dt_median(glb, an))
        pos = {k: [] for k in range(len(rig.joints))}
        arm_ang = {s: [] for s in ('L', 'R')}
        hips_y = []; chest_y = []
        for t in ts:
            ov = rig.sample(an, t)
            Wm = _joint_worlds(rig, ov)
            for k in range(len(rig.joints)):
                pos[k].append(Wm[k][:3, 3].copy())
            for s in ('L', 'R'):
                uk = roles.get(f'upperarm_{s}')
                if uk is not None:
                    q = np.array(ov.get(rig.joints[uk], {}).get('rotation', rest_q[uk]), float)
                    arm_ang[s].append(2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[uk])) / (np.linalg.norm(q) + 1e-12)))))
            if hips_k is not None:
                hips_y.append(float(Wm[hips_k][1, 3]))
            if chest_k is not None:
                chest_y.append(float(Wm[chest_k][1, 3]))

        def resid(k):
            """Jitter cap frame: RMS/max cua hieu cap 2 vi tri (|p[i+1]-2p[i]+p[i-1]|).
            Chuyen dong muot co hieu cap 2 nho (~gia toc x dt^2); key nhieu/gap
            lam hieu cap 2 lon. Loai duoc do cong quy dao (khong nhu residual noi moc).
            Nhân hệ số chuẩn hoá theo bước key (ext2): clip giảm key thưa không bị
            báo rung giả chỉ vì key thưa."""
            p = np.array(pos[k])
            if len(p) < 3:
                return 0.0, 0.0
            d2 = np.linalg.norm(p[2:] - 2 * p[1:-1] + p[:-2], axis=1)
            return float(np.sqrt((d2 ** 2).mean())) * jk, float(d2.max()) * jk

        def hand_speed_peak(k):
            p = np.array(pos[k])
            spd = np.linalg.norm(np.diff(p, axis=0), axis=1) * 30
            return int(np.argmax(spd)) if len(spd) else 0, spd

        def overshoot(s):
            hk = roles.get(f'hand_{s}'); uk = roles.get(f'upperarm_{s}')
            if hk is None or uk is None:
                return 0.0
            a = np.array(arm_ang[s])
            if len(a) < 10:
                return 0.0
            aspd = np.abs(np.diff(a)) * 30
            i_pk = int(np.argmax(aspd))
            pk = aspd[i_pk]
            stop = next((i for i in range(i_pk, len(aspd)) if aspd[i] < 0.2 * pk), len(aspd) - 1)
            p = np.array(pos[hk])
            end = min(len(p) - 1, stop + 9)
            return float(np.linalg.norm(p[end] - p[stop]))

        def lag_frames(s):
            """Do tre tay-vai bang tuong quan cheo toc do tay vs toc do goc vai,
            gioi han +-15 frame: tay cham hon vai bao nhieu frame (duong = tay cham)."""
            hk = roles.get(f'hand_{s}'); uk = roles.get(f'upperarm_{s}')
            if hk is None or uk is None:
                return 0
            _, hspd = hand_speed_peak(hk)
            a = np.array(arm_ang[s])
            aspd = np.abs(np.diff(a)) * 30 if len(a) > 1 else np.array([0.0])
            if len(hspd) < 10 or len(aspd) < 10:
                return 0
            h = hspd - hspd.mean(); v = aspd - aspd.mean()
            if np.std(h) < 1e-9 or np.std(v) < 1e-9:
                return 0
            best_lag, best_cc = 0, -2.0
            for lag in range(-15, 16):
                if lag >= 0:
                    cc = float(np.corrcoef(h[lag:], v[:len(v) - lag])[0, 1]) if len(v) - lag > 5 else -2.0
                else:
                    cc = float(np.corrcoef(h[:lag], v[-lag:])[0, 1]) if len(h) + lag > 5 else -2.0
                if cc > best_cc:
                    best_cc, best_lag = cc, lag
            return int(best_lag)

        row = {}
        for s in ('L', 'R'):
            hk = roles.get(f'hand_{s}')
            if hk is not None:
                r, rmax = resid(hk)
                row[f'hand_resid_{s}'] = round(r, 4); row[f'hand_resid_max_{s}'] = round(rmax, 4)
                row[f'hand_overshoot_{s}'] = round(overshoot(s), 3)
                row[f'hand_lag_{s}'] = lag_frames(s)
            fk = roles.get(f'foot_{s}')
            if fk is not None:
                r, rmax = resid(fk)
                row[f'foot_resid_{s}'] = round(r, 4); row[f'foot_resid_max_{s}'] = round(rmax, 4)
        lag = 0
        if len(hips_y) > 10 and len(chest_y) > 10:
            hy = np.array(hips_y) - np.mean(hips_y); cy = np.array(chest_y) - np.mean(chest_y)
            if np.std(hy) > 1e-6 and np.std(cy) > 1e-6:
                cc = np.correlate(hy / np.std(hy), cy / np.std(cy), mode='full') / len(hy)
                lag = int(np.argmax(cc) - (len(hy) - 1))
        row['hip_chest_lag_frames'] = lag
        hl = row.get('hand_resid_L', 0.0); hr = row.get('hand_resid_R', 0.0)
        fl = row.get('foot_resid_L', 0.0)
        ov = max(row.get('hand_overshoot_L', 0.0), row.get('hand_overshoot_R', 0.0))
        lg = max(abs(row.get('hand_lag_L', 0)), abs(row.get('hand_lag_R', 0)))
        print(f"  {name[:24]:24s} {hl:10.4f}m {hr:10.4f}m {fl:10.4f}m {ov:8.3f}m {lg:9d}f")
        out[name] = row
    print('   Đọc: jitter tay/chân <3 mm = mượt; 3–8 mm = rung nhẹ; >8 mm = key nhiễu/giật.')
    print('   Overshoot = tay đi thêm sau khi vai đã dừng; lag tay-vai >5 frame = tay chậm hơn vai.')
    return out


def cmd_retargetcheck(inp, ref='mixamo', verbose=True):
    """Kiem map xuong truoc khi retarget: do phu ten xuong chuan (Mixamo 33 / CMU 31),
    xuong thieu, xuong thua, do sau hierarchy, huong nghi cua Hips."""
    glb = GLB(inp); rig = Rig(glb)
    refs = MIXAMO_REF if ref == 'mixamo' else CMU_REF
    names = rig.names
    norm_names = {_norm_bone(n): n for n in names}
    missing = [r for r in refs if _norm_bone(r) not in norm_names]
    cov = (len(refs) - len(missing)) / len(refs) * 100
    ref_norm = {_norm_bone(r) for r in refs}
    extra = [n for n in names if _norm_bone(n) not in ref_norm and 'end' not in n.lower()
             and 'ik' not in n.lower()]
    depth = [0] * len(rig.joints)
    for k in range(len(rig.joints)):
        d, p = 0, rig.jparent[k]
        while p >= 0:
            d += 1; p = rig.jparent[p]
        depth[k] = d
    W0 = _joint_worlds(rig, {})
    hips_k = next((k for k, nm in enumerate(names) if _norm_bone(nm) == 'hips'), None)
    fwd = ''
    if hips_k is not None:
        R0 = W0[hips_k][:3, :3] / np.linalg.norm(W0[hips_k][:3, :3], axis=0)
        f = R0 @ np.array([0.0, 0.0, 1.0])
        fwd = f'{(f[0]):+.2f},{f[1]:+.2f},{f[2]:+.2f} (trục +Z local của Hips trong world)'
    print(f'== retarget-check {os.path.basename(inp)}  (chuẩn {ref}: {len(refs)} xương)')
    print(f'   Phủ xương chuẩn: {len(refs) - len(missing)}/{len(refs)} = {cov:.0f}%')
    print(f'   Thiếu: {", ".join(missing) if missing else "không có — đủ xương chuẩn"}')
    print(f'   Thừa (không thuộc chuẩn, trừ *_end/*ik*): {len(extra)} — {", ".join(extra[:12])}')
    print(f'   Tổng khớp: {len(names)} · độ sâu hierarchy max: {max(depth)} · gốc: {names[0]}')
    print(f'   Hướng nghỉ Hips: {fwd}')
    return dict(file=os.path.basename(inp), ref=ref, ref_bones=len(refs),
                coverage_pct=round(cov, 1), missing=missing, extra=extra,
                total_joints=len(names), max_depth=int(max(depth)), root=names[0] if names else '')


def cmd_posfix(inp, out=None, verbose=True):
    """Phat hien + sua loi position: Hips lech don vi x100 (loi that vong 15 clip:
    parser doc 0,462 cm thanh 0,462 m), lat nguoc up-axis, chim dat. --apply ghi file sua."""
    glb = GLB(inp); rig = Rig(glb); sm = SkinMesh(glb); roles = map_roles(rig.names)
    H = sm.height; ground0 = float(sm.P[:, 1].min())
    ls = _leg_samples(glb)
    hips_k = roles.get('hips')
    W0 = _joint_worlds(rig, {})
    hips_rest_y = float(W0[hips_k][1, 3]) if hips_k is not None else 0.0
    hips_range = 0.0; hips_y_min = 1e9; hips_y_max = -1e9
    for cd in ls['clips'].values():
        hy = cd['hips_y']
        if len(hy):
            hips_y_min = min(hips_y_min, float(hy.min())); hips_y_max = max(hips_y_max, float(hy.max()))
    hips_range = hips_y_max - hips_y_min if hips_y_max > hips_y_min else 0.0
    aabb = sm.P.max(0) - sm.P.min(0)
    flags = []
    if hips_rest_y / H < 0.20 or hips_rest_y / H > 0.80:
        flags.append(f'Hips nghỉ y/H = {hips_rest_y / H:.2f} (ngoài 0,20–0,80; đứng tấn ~0,37, đứng thẳng ~0,50) — NGHI LỆCH ĐƠN VỊ')
    if hips_range / H > 1.5:
        flags.append(f'Hips đi cả clip {hips_range:.2f} m = {hips_range / H:.2f}×H — NGHI ×100')
    if ground0 < -0.05 * H:
        flags.append(f'mesh thấp nhất {ground0:.3f} m < 0 — NHÂN VẬT CHÌM/LẬT')
    if aabb[2] > aabb[1] * 1.5:
        flags.append(f'AABB sâu Z {aabb[2]:.2f} m > cao Y {aabb[1]:.2f} m — NGHI NẰM NGANG/LẬT NGƯỢC')
    print(f'== posfix {os.path.basename(inp)}  (H={H:.3f} m)')
    print(f'   Hips nghỉ y = {hips_rest_y:.3f} m ({hips_rest_y / H:.1%}H) · Hips y min/max mọi clip: '
          f'{hips_y_min:.3f} / {hips_y_max:.3f} m · biên độ {hips_range:.3f} m ({hips_range / H:.1%}H)')
    print(f'   Mesh AABB: X {aabb[0]:.2f} × Y {aabb[1]:.2f} × Z {aabb[2]:.2f} m · thấp nhất y = {ground0:.3f} m')
    if flags:
        for f in flags:
            print('   ⚠ ' + f)
    else:
        print('   ✓ Không phát hiện lỗi position (Hips đúng đơn vị mét, không lật, không chìm).')
    res = dict(file=os.path.basename(inp), H=round(H, 4), hips_rest_y=round(hips_rest_y, 3),
               hips_rest_y_H=round(hips_rest_y / H, 3), hips_range=round(hips_range, 3),
               hips_range_H=round(hips_range / H, 3), mesh_min_y=round(ground0, 3),
               flags=flags, fixed=False)
    if out:
        if not flags:
            print('   (không có lỗi nên --apply chỉ sao chép file gốc)')
            glb.save(out, 'rigclaude posfix (no-op)')
        else:
            G = GLB(inp); rig2 = Rig(G)
            hips_k = next((k for k, nm in enumerate(rig2.names) if _norm_bone(nm) == 'hips'), None)
            hips_node = rig2.joints[hips_k] if hips_k is not None else None
            fixed = []
            if hips_range / H > 1.5 or hips_rest_y / H < 0.20 or hips_rest_y / H > 0.80:
                # loi x100: chia 100 translation cua Hips (chi cac channel translation)
                for an in G.g.get('animations', []):
                    for ci, ch in enumerate(an['channels']):
                        if ch.get('target', {}).get('node') == hips_node and ch.get('target', {}).get('path') == 'translation':
                            s = an['samplers'][ch['sampler']]
                            T = G.acc(s['output']).astype(float) / 100.0
                            G.set_acc(s['output'], T.astype(np.float32))
                fixed.append('Hips translation ÷100')
            G.save(out, 'rigclaude posfix')
            res['fixed'] = True; res['fixed_what'] = fixed
            print(f'   → đã sửa ({", ".join(fixed)}) và ghi {out}')
    return res


def cmd_exportreport(files, json_path=None, html_path=None, verbose=True):
    """Xuat bao cao tong hop nhieu file: tom tat file + diem test (fps 5) + bang so sanh."""
    rows = []
    print(f'== export-report ({len(files)} file)')
    print(f"  {'file':34s} {'size':>8s} {'khớp':>5s} {'clip':>4s} {'cao':>6s} {'điểm':>5s} {'FAIL':>4s} {'WARN':>4s}")
    for p in files:
        s = _file_summary(p)
        sc = _test_score(p)
        row = dict(file=s['file'], size=s['size'], joints=len(s['joints']), clips=len(s['clips']),
                   height=s['height'], score=sc['score'] if sc else None,
                   fails=sc['fails'] if sc else None, warns=sc['warns'] if sc else None,
                   items=sc['items'] if sc else None)
        rows.append(row)
        print(f"  {s['file'][:34]:34s} {s['size'] / 1e6:7.2f}M {len(s['joints']):5d} {len(s['clips']):4d} "
              f"{str(s['height']):>6s} {str(sc['score']) if sc else '—':>5s} "
              f"{str(sc['fails']) if sc else '—':>4s} {str(sc['warns']) if sc else '—':>4s}")
    res = dict(files=rows)
    if json_path:
        json.dump(res, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('  JSON:', json_path)
    if html_path:
        trs = ''.join(f"<tr><td>{r['file']}</td><td>{r['size']}</td><td>{r['joints']}</td>"
                      f"<td>{r['clips']}</td><td>{r['height']}</td><td>{r['score']}</td>"
                      f"<td>{r['fails']}</td><td>{r['warns']}</td></tr>" for r in rows)
        html = ('<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Báo cáo tổng hợp RigClaude</title>'
                '<style>table{border-collapse:collapse}th,td{border:1px solid #999;padding:4px 8px}</style></head>'
                '<body><h1>Báo cáo tổng hợp RigClaude</h1><table><tr><th>file</th><th>size (B)</th><th>khớp</th>'
                '<th>clip</th><th>cao (m)</th><th>điểm</th><th>FAIL</th><th>WARN</th></tr>' + trs +
                '</table></body></html>')
        open(html_path, 'w', encoding='utf8').write(html)
        print('  HTML:', html_path)
    return res


def cmd_comparerig(a, b, verbose=True):
    """So 2 rig: so xuong (ten them/bot), chieu cao, tu the nghi tung khop (mm), tap clip."""
    ga, gb = GLB(a), GLB(b)
    ra, rb = Rig(ga), Rig(gb)
    sa, sb = _file_summary(a), _file_summary(b)
    seta, setb = {_norm_bone(n) for n in ra.names}, {_norm_bone(n) for n in rb.names}
    only_a = sorted(seta - setb); only_b = sorted(setb - seta)
    Wa = _joint_worlds(ra, {}); Wb = _joint_worlds(rb, {})
    nb = { _norm_bone(n): n for n in ra.names }; nb2 = { _norm_bone(n): n for n in rb.names }
    diffs = []
    for k in seta & setb:
        ka = ra.names.index(nb[k]); kb = rb.names.index(nb2[k])
        d = float(np.linalg.norm(Wa[ka][:3, 3] - Wb[kb][:3, 3]) * 1000)
        diffs.append((d, nb[k]))
    diffs.sort(reverse=True)
    clips_a = set(sa['clips']); clips_b = set(sb['clips'])
    print(f'== compare-rig {os.path.basename(a)}  vs  {os.path.basename(b)}')
    print(f"   Khớp: {len(ra.names)} vs {len(rb.names)} · chỉ A có: {len(only_a)} {only_a[:8]} · "
          f"chỉ B có: {len(only_b)} {only_b[:8]}")
    print(f"   Chiều cao: {sa['height']} m vs {sb['height']} m (Δ {abs((sa['height'] or 0) - (sb['height'] or 0)):.3f} m)")
    print(f"   Clip: A {len(clips_a)} / B {len(clips_b)} · chỉ A: {sorted(clips_a - clips_b)[:6]} · "
          f"chỉ B: {sorted(clips_b - clips_a)[:6]}")
    print('   Tư thế nghỉ lệch lớn nhất (mm): ' +
          '; '.join(f'{nm} {d:.0f}' for d, nm in diffs[:5]))
    return dict(a=sa['file'], b=sb['file'], joints_a=len(ra.names), joints_b=len(rb.names),
                only_a=only_a, only_b=only_b, height_a=sa['height'], height_b=sb['height'],
                clips_only_a=sorted(clips_a - clips_b), clips_only_b=sorted(clips_b - clips_a),
                rest_diff_mm=[dict(joint=nm, mm=round(d, 1)) for d, nm in diffs[:5]])


def cmd_weightmap(inp, verbose=True):
    """Ban do weight theo vung co the: dinh chiem uu the tung vung, dinh khong weight,
    dinh >4 anh huong, weight trung binh lon nhat tung xuong."""
    glb = GLB(inp); rig = Rig(glb); sm = SkinMesh(glb)
    D = sm.dense(len(rig.joints))
    total_w = D.sum(1)
    n_inf = (D > 0.001).sum(1)
    REGIONS = {'Đầu/cổ': ('Head', 'Neck'), 'Thân': ('Hips', 'Spine', 'Chest'),
               'Tay trái': ('LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand'),
               'Tay phải': ('RightShoulder', 'RightArm', 'RightForeArm', 'RightHand'),
               'Chân trái': ('LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToe'),
               'Chân phải': ('RightUpLeg', 'RightLeg', 'RightFoot', 'RightToe'),
               'Ngón tay': ('Index', 'Middle', 'Thumb', 'Ring', 'Pinky')}
    print(f'== weight-map {os.path.basename(inp)}  ({len(sm.P)} đỉnh, {len(rig.joints)} khớp)')
    print(f"  {'vùng':12s} {'đỉnh chiếm ưu':>12s} {'weight TB max':>13s} {'đỉnh 0 weight':>13s}")
    res = dict(file=os.path.basename(inp), verts=len(sm.P),
               unweighted=int((total_w < 0.01).sum()),
               over4=int((n_inf > 4).sum()), regions={})
    dom = np.argmax(D, axis=1)
    for region, pats in REGIONS.items():
        ks = [k for k, nm in enumerate(rig.names) if any(p in nm for p in pats)]
        if not ks:
            continue
        mask = np.isin(dom, ks)
        mw = D[:, ks].max(1) if ks else np.zeros(len(D))
        res['regions'][region] = dict(dominant_verts=int(mask.sum()),
                                      mean_max_weight=round(float(mw[mask].mean()), 3) if mask.any() else 0.0,
                                      unweighted=int(((total_w < 0.01) & mask).sum()))
        print(f"  {region:12s} {mask.sum():12d} {res['regions'][region]['mean_max_weight']:13.3f} "
              f"{res['regions'][region]['unweighted']:13d}")
    top = sorted(((int((dom == k).sum()), rig.names[k], float(D[:, k].mean()))
                  for k in range(len(rig.joints))), reverse=True)[:5]
    print('   Xương chiếm nhiều đỉnh nhất: ' + '; '.join(f'{nm} {c} đỉnh (w̄ {w:.2f})' for c, nm, w in top))
    print(f"   Đỉnh không weight (<0,01): {res['unweighted']} · đỉnh >4 ảnh hưởng: {res['over4']} "
          f"(glTF tối đa 4 — thừa sẽ bị cắt khi xuất)")
    res['top_bones'] = [dict(joint=nm, verts=c, mean_weight=round(w, 3)) for c, nm, w in top]
    return res


def cmd_fixreport(inp, json_path=None, verbose=True):
    """De xuat sua theo muc do uu tien: chay rigclaude_test (fps 5), gom FAIL/WARN
    theo P0/P1/P2 tu diagnosis, in lenh sua tung muc."""
    try:
        import rigclaude_test as _rt
    except Exception as e:
        raise SystemExit(f'fix-report: không import được rigclaude_test: {e}')
    print(f'== fix-report {os.path.basename(inp)}  (đang chạy rigclaude_test fps=5, không ảnh…)')
    R = _rt.run(inp, fps=5, images=0, verbose=False)
    s, f, w = R.score(); sn = R.score_new()
    pri = {'P0 sửa trước': [], 'P1 sửa sau đó': [], 'P2 sửa sau cùng': []}
    for it in R.items:
        if it['status'] not in ('FAIL', 'WARN') or 'diagnosis' not in it:
            continue
        p = it['diagnosis']['priority']
        pri.setdefault(p, []).append(it)
    print(f'   Điểm cũ {s} · điểm mới {sn} · {f} FAIL · {w} WARN (chỉ S/G/R/A/P)')
    res = dict(file=os.path.basename(inp), score=s, score_new=sn, fails=f, warns=w, by_priority={})
    for p in ('P0 sửa trước', 'P1 sửa sau đó', 'P2 sửa sau cùng'):
        items = pri.get(p, [])
        res['by_priority'][p] = [dict(id=it['id'], clip=it.get('clip'), value=it['value'],
                                      rule=it['diagnosis']['rule'], cause=it['diagnosis']['cause'],
                                      fix=it['diagnosis']['fix']) for it in items]
        print(f'   [{p}] {len(items)} mục')
        for it in items[:12]:
            d = it['diagnosis']
            print(f"     {it['status']:4s} {it['id']:22s} {str(it.get('clip') or ''):14s} {str(it['value']):>10s}  "
                  f"{d['rule']} — {d['fix'][:90]}")
        if len(items) > 12:
            print(f'     … và {len(items) - 12} mục nữa (xem JSON)')
    if json_path:
        json.dump(res, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('  JSON:', json_path)
    return res


def cmd_loopfix(inp, out=None, frames=5, verbose=True):
    """Do + sua loop discontinuity: clip loop (Idle/Walk/Run...) dau/cuoi lech nhau
    thi --apply noi tron F frame cuoi ve tu the dau (slerp xoay / lerp dich chuyen)."""
    glb = GLB(inp); rig = Rig(glb)
    print(f'== loopfix {os.path.basename(inp)}  (nối {frames} frame cuối về tư thế đầu clip)')
    print(f"  {'clip':24s} {'lệch đầu-cuối':>13s} {'xương lệch nhất':>22s}  trạng thái")
    res = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        if not LOOP_RE2.search(name):
            continue
        def pose_at(t):
            Wm = _joint_worlds(rig, rig.sample(an, t))
            return [Wm[k][:3, 3].copy() for k in range(len(rig.joints))]
        Pa, Pb = pose_at(0.0), pose_at(rig.duration(an))
        diffs = sorted(((float(np.linalg.norm(Pa[k] - Pb[k]) * 1000), rig.names[k])
                        for k in range(len(rig.joints))), reverse=True)
        st = 'PASS' if diffs[0][0] < 10 else 'WARN' if diffs[0][0] < 50 else 'FAIL'
        print(f"  {name[:24]:24s} {diffs[0][0]:11.0f}mm {diffs[0][1][:22]:>22s}  {st}")
        res[name] = dict(loop_gap_mm=round(diffs[0][0], 1), worst_joint=diffs[0][1], status=st)
        if out and diffs[0][0] >= 10:
            # noi tron: F key cuoi cua moi sampler → gia tri key dau, ramp 0→1
            for s in an['samplers']:
                ch = next((c for c in an['channels'] if c['sampler'] == an['samplers'].index(s)), None)
                if ch is None:
                    continue
                V = glb.acc(s['output']).astype(float)
                if len(V) < frames + 1:
                    continue
                n0 = len(V)
                for i in range(max(0, n0 - frames), n0):
                    u = (i - (n0 - frames) + 1) / frames  # key cuoi u=1.0 -> dung tu the dau
                    if ch['target']['path'] == 'rotation':
                        q0, q1 = V[0] / (np.linalg.norm(V[0]) + 1e-12), V[i] / (np.linalg.norm(V[i]) + 1e-12)
                        if q0 @ q1 < 0:
                            q1 = -q1
                        V[i] = slerp(q1, q0, u)
                    else:
                        V[i] = V[i] * (1 - u) + V[0] * u
                glb.set_acc(s['output'], V.astype(np.float32))
    if out:
        glb.save(out, 'rigclaude loopfix')
        # do lai tren file moi
        G2 = GLB(out); rig2 = Rig(G2)
        print('   Sau sửa (đo lại trên file mới):')
        for an in G2.g.get('animations', []):
            name = an.get('name') or 'anim'
            if name not in res:
                continue
            def pose_at2(t, an=an):
                Wm = _joint_worlds(rig2, rig2.sample(an, t))
                return [Wm[k][:3, 3].copy() for k in range(len(rig2.joints))]
            Pa, Pb = pose_at2(0.0), pose_at2(rig2.duration(an))
            d = max(float(np.linalg.norm(Pa[k] - Pb[k]) * 1000) for k in range(len(rig2.joints)))
            print(f"     {name[:24]:24s} lệch đầu-cuối {d:.0f} mm (trước {res[name]['loop_gap_mm']:.0f} mm)")
            res[name]['loop_gap_after_mm'] = round(d, 1)
        print(f'   → đã ghi {out}')
    return res


def cmd_keyframes(inp, verbose=True):
    """Thong ke keyframe tung clip: so key, mat do key/giay, key thua (goc doi <0,1 do
    ca 2 phia), timestamp trung."""
    glb = GLB(inp); rig = Rig(glb)
    print(f'== keyframes {os.path.basename(inp)}  (key thừa = key xoay mà góc đổi <0,1° cả trước lẫn sau)')
    print(f"  {'clip':24s} {'channel':>7s} {'tổng key':>8s} {'key/s min':>9s} {'key/s TB':>8s} {'key thừa':>8s} {'ts trùng':>7s}")
    out = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        total = 0; dens = []; redun = 0; dup_ts = 0
        for s in an['samplers']:
            T = glb.acc(s['input']).ravel()
            cnt = int(glb.g['accessors'][s['input']]['count'])
            total += cnt
            if dur > 0:
                dens.append(cnt / dur)
            dup_ts += cnt - len(np.unique(np.round(T, 6)))
            ch = next((c for c in an['channels'] if c['sampler'] == an['samplers'].index(s)), None)
            if ch is not None and ch.get('target', {}).get('path') == 'rotation':
                V = glb.acc(s['output']).astype(float)
                V = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-12)
                if len(V) >= 3:
                    ang = 2 * np.degrees(np.arccos(np.clip(np.abs(np.sum(V[1:] * V[:-1], axis=1)), -1, 1)))
                    step = np.concatenate([[ang[0]], ang, [ang[-1]]])
                    redun += int(((step[:-1] < 0.1) & (step[1:] < 0.1)).sum())
        row = dict(channels=len(an['channels']), total_keys=total,
                   key_per_sec_min=round(min(dens), 1) if dens else 0.0,
                   key_per_sec_mean=round(float(np.mean(dens)), 1) if dens else 0.0,
                   redundant_keys=int(redun), duplicate_timestamps=int(dup_ts))
        print(f"  {name[:24]:24s} {row['channels']:7d} {total:8d} {row['key_per_sec_min']:9.1f} "
              f"{row['key_per_sec_mean']:8.1f} {redun:8d} {dup_ts:7d}")
        out[name] = row
    return out


def cmd_rootmotion(inp, verbose=True):
    """Do root motion tung clip: Hips di tong, dich chuyen rong, troi (net/travel),
    toc do max, bob doc — phat hien clip tai cho ma troi, clip di ma khong tien."""
    glb = GLB(inp); ls = _leg_samples(glb); H = ls['H']
    fwd_xz = ls['rest']['fwd0'][[0, 2]]
    print(f'== rootmotion {os.path.basename(inp)}  (H={H:.3f} m; trôi = |dịch ròng| / quãng đi)')
    print(f"  {'clip':24s} {'Hips đi':>7s} {'dịch ròng':>9s} {'trôi':>6s} {'tốc độ max':>10s} {'bob dọc':>7s} {'tiến dọc':>8s}")
    out = {}
    for name, cd in ls['clips'].items():
        xz = cd['hips_xz']
        travel = float(np.linalg.norm(np.diff(xz, axis=0), axis=1).sum()) if len(xz) > 1 else 0.0
        net = float(np.linalg.norm(xz[-1] - xz[0])) if len(xz) > 1 else 0.0
        drift = net / travel if travel > 1e-6 else 0.0
        dt = cd['dur'] / max(1, len(xz) - 1)
        spd = np.linalg.norm(np.diff(xz, axis=0), axis=1) / dt if len(xz) > 1 else np.array([0.0])
        fwd = float((xz[-1] - xz[0]) @ fwd_xz) if len(xz) > 1 else 0.0
        row = dict(travel=round(travel, 3), net=round(net, 3), drift=round(drift, 3),
                   speed_max=round(float(spd.max()), 2), bob=round(cd['hip_bob'], 3),
                   forward=round(fwd, 3), dur=round(cd['dur'], 2))
        print(f"  {name[:24]:24s} {travel:6.3f}m {net:8.3f}m {drift:5.2f} {float(spd.max()):9.2f} m/s "
              f"{cd['hip_bob']:6.3f}m {fwd:+7.3f}m")
        out[name] = row
    print('   Đọc: clip tại chỗ (Idle/Walk/Run tách root) phải có dịch ròng ≈ 0; Walk/Run tiến dọc >0 '
          'mới là di chuyển thật; trôi >0,5 ở clip tại chỗ = Hips trôi.')
    return out



#!/usr/bin/env python3
"""VONG 4 (gap) — 2 lenh moi cho rigclaude.py: `armpen`, `legasym`.
Chen ham vao truoc 'def main', parser + dispatch vao main().
"""

_SPIN_RE3 = re.compile(r'spin|xoay|toan|phong|kick|cuoc|tornado|quay|whirl', re.I)


def _quat_yaw3(q):
    """Yaw (xoay quanh truc dung Y) cua 1 quaternion, radian."""
    x, y, z, w = [float(v) for v in q]
    n = math.sqrt(x * x + y * y + z * z + w * w) + 1e-12
    x, y, z, w = x / n, y / n, z / n, w / n
    return math.atan2(-2 * (x * z - y * w), 1 - 2 * (y * y + z * z))


def _hips_yaw_range3(rig, an):
    """Bien do yaw cua Hips trong 1 clip (do) — do tu kenh xoay LOCAL cua Hips
    (yaw world dao dong vo nghia khi than nghien trong luc xoay: ToanPhongCuoc
    world 780°, local 368° ~ dung 1 vong xoay 360°)."""
    hi = None
    for k, j in enumerate(rig.joints):
        if 'hips' in rig.names[k].lower():
            hi = k
            break
    if hi is None:
        return 0.0
    hn = rig.joints[hi]
    rest_q = np.array(rig.nodes[hn].get('rotation', [0, 0, 0, 1]), float)
    dur = rig.duration(an)
    yaws = []
    for t in np.linspace(0, dur, max(2, int(round(dur * 5)) + 1)):
        ov = rig.sample(an, t)
        q = np.array(ov.get(hn, {}).get('rotation', rest_q), float)
        yaws.append(_quat_yaw3(q))
    yaws = np.unwrap(np.array(yaws))
    return float(np.degrees(yaws.max() - yaws.min())) if len(yaws) else 0.0


def cmd_armpen(inp, verbose=True):
    """Do tay xuyen than tung clip x tung ben (nhom Y):
    pose dinh than (hips/spine/chest) theo tung frame (LBS 5 fps), dem dinh than
    trong hinh cau 100 mm quanh co tay (mat do /1000 dinh than) + khoang cach
    giua cang tay - dinh than gan nhat. Nghi = 0; tay buong sat ao ~10;
    tay xuyen vao than khi xoay 360° ~33 (ToanPhongCuoc L 33,5 / R 32,0)."""
    glb = GLB(inp); rig = Rig(glb); sm = SkinMesh(glb); roles = map_roles(rig.names)
    torso_ks = [roles[k] for k in ('hips', 'spine', 'chest') if k in roles]
    if not torso_ks or 'hand_L' not in roles:
        print('armpen: thieu xuong tay hoac dinh than'); return {}
    D = sm.dense(len(rig.joints)); dom_v = np.argmax(D, axis=1)
    idx = np.where(np.isin(dom_v, torso_ks))[0]
    if len(idx) > 3000:
        idx = idx[np.linspace(0, len(idx) - 1, 3000).astype(int)]
    Pt, Jt, Wt, n_torso = sm.P[idx], sm.J[idx], sm.W[idx], len(idx)
    print(f'== armpen {os.path.basename(inp)}  (mẫu 5 fps; đỉnh thân {n_torso}; ngưỡng FAIL mật độ ≥ 25/1000; cẳng tay trong clip xoay < 40 mm)')
    print(f"  {'clip':24s} {'bên':>3s} {'mật độ max':>10s} {'frame xuyên':>11s} {'cẳng tay min':>12s} {'xoay hông':>9s}  trạng thái")
    out = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * 5)) + 1)
        yaw = _hips_yaw_range3(rig, an)
        out[name] = dict(yaw=round(yaw, 1), spin=bool(_SPIN_RE3.search(name)) or yaw > 150.0)
        for s in ('L', 'R'):
            if f'hand_{s}' not in roles or f'lowerarm_{s}' not in roles:
                continue
            kh, kl = roles[f'hand_{s}'], roles[f'lowerarm_{s}']
            dens = []; fore_min = 1e9
            for t in np.linspace(0, dur, n):
                Wm = _joint_worlds(rig, rig.sample(an, t))
                M = np.array([Wm[k] @ rig.ibm[k] for k in range(len(rig.joints))])
                Pp = lbs(Pt, Jt, Wt, M)
                ph = Wm[kh][:3, 3]
                d = np.linalg.norm(Pp - ph, axis=1)
                dens.append(float((d < 0.100).sum()) / n_torso * 1000.0)
                mid = (Wm[kl][:3, 3] + ph) / 2
                fore_min = min(fore_min, float(np.linalg.norm(Pp - mid, axis=1).min()))
            dens = np.array(dens)
            dmax = float(dens.max()); ffrac = float((dens > 20.0).mean())
            st = 'FAIL' if dmax >= 25.0 else 'WARN' if dmax >= 15.0 else 'PASS'  # chi theo mat do; cang tay min chi la thong tin (buong sat ao luc thuong cung 80-197 mm)
            print(f"  {name[:24]:24s} {s:>3s} {dmax:9.1f} {ffrac:10.0%} {fore_min * 1000:11.0f}mm {yaw:8.0f}°  {st}")
            out[name][s] = dict(pen_density=round(dmax, 1), pen_frames=round(ffrac, 3),
                                forearm_min_mm=round(fore_min * 1000, 1), status=st)
    return out


def cmd_legasym(inp, verbose=True):
    """So sanh chi tiet chan trai vs phai (nhom Z): goi/co chan/nhac/truot tung clip
    (_leg_samples) + weight skin + do dai xuong luc nghi. Do that file 4 clip:
    ToanPhongCuoc goi L 124,1° vs R 92,8°; truot L 0,586 m vs R 0,015 m;
    nhac L 0,511 m vs R 0,815 m; dinh chan L 2.288 vs R 870 (chenh 44,9%)."""
    glb = GLB(inp); rig = Rig(glb); sm = SkinMesh(glb); roles = map_roles(rig.names)
    ls = _leg_samples(glb); H = ls['H']
    print(f'== legasym {os.path.basename(inp)}  (H={H:.3f} m; ngưỡng FAIL: chênh gối ≥ 25°, chênh trượt ≥ 10%H, chênh weight ≥ 40%)')
    print(f"  {'clip':24s} {'gối max L':>8s} {'gối max R':>8s} {'Δgối':>6s} {'xoắn CC L':>9s} {'xoắn CC R':>9s} {'nhấc L':>7s} {'nhấc R':>7s} {'trượt L':>7s} {'trượt R':>7s}")
    out = {}
    for name, cd in ls['clips'].items():
        sides = cd.get('sides', {})
        if 'L' not in sides or 'R' not in sides:
            continue
        L, Rr = sides['L'], sides['R']
        dk = abs(L['th_max'] - Rr['th_max']); ds = abs(L['slide'] - Rr['slide']) / H
        st = 'FAIL' if dk >= 25.0 or ds >= 0.10 else 'WARN' if dk >= 15.0 or ds >= 0.05 else 'PASS'
        print(f"  {name[:24]:24s} {L['th_max']:7.1f}° {Rr['th_max']:7.1f}° {dk:5.1f}° "
              f"{L['phi_max']:8.1f}° {Rr['phi_max']:8.1f}° {L['lift']:6.3f}m {Rr['lift']:6.3f}m {L['slide']:6.3f}m {Rr['slide']:6.3f}m  {st}")
        out[name] = dict(knee_L=round(L['th_max'], 1), knee_R=round(Rr['th_max'], 1), knee_diff=round(dk, 1),
                         ankle_twist_L=round(L['phi_max'], 1), ankle_twist_R=round(Rr['phi_max'], 1),
                         lift_L=round(L['lift'], 3), lift_R=round(Rr['lift'], 3),
                         slide_L=round(L['slide'], 3), slide_R=round(Rr['slide'], 3),
                         slide_diff_H=round(ds, 4), status=st)
    D = sm.dense(len(rig.joints)); dom_v = np.argmax(D, axis=1)
    dom_c = {}; mass = {}
    for s in ('L', 'R'):
        ks = [roles[k] for k in (f'upperleg_{s}', f'lowerleg_{s}', f'foot_{s}') if k in roles]
        dom_c[s] = int(np.isin(dom_v, ks).sum()) if ks else 0
        mass[s] = float(D[:, ks].sum()) if ks else 0.0
    tot = dom_c['L'] + dom_c['R']
    w_asym = abs(dom_c['L'] - dom_c['R']) / tot if tot else 0.0
    print(f"  weight: đỉnh chân L {dom_c['L']} vs R {dom_c['R']} (chênh {w_asym:.1%}); khối weight L {mass['L']:.0f} vs R {mass['R']:.0f}")
    W0 = ls.get('rest', {}).get('W0') or _joint_worlds(rig, {})
    max_lr = 0.0; wname = ''
    for up, lo in (('upperleg', 'lowerleg'), ('lowerleg', 'foot'), ('foot', 'toe')):
        if f'{up}_L' in roles and f'{lo}_L' in roles and f'{up}_R' in roles and f'{lo}_R' in roles:
            ll = float(np.linalg.norm(W0[roles[f'{lo}_L']][:3, 3] - W0[roles[f'{up}_L']][:3, 3]))
            lr = float(np.linalg.norm(W0[roles[f'{lo}_R']][:3, 3] - W0[roles[f'{up}_R']][:3, 3]))
            if abs(ll - lr) * 1000 > max_lr:
                max_lr, wname = abs(ll - lr) * 1000, f'{up}→{lo}'
    print(f'  dài xương L/R lúc nghỉ: chênh max {max_lr:.1f} mm ({wname})')
    out['weight'] = dict(dom_L=dom_c['L'], dom_R=dom_c['R'], asym=round(w_asym, 3),
                         mass_L=round(mass['L'], 1), mass_R=round(mass['R'], 1))
    out['bonelen'] = dict(diff_mm=round(max_lr, 1), pair=wname)
    return out

"""VONG 5 (mesh) — kiem tra loi mesh + 3 lenh moi cho rigclaude.py:
`meshcheck`, `meshfix`, `mesh-report`.

So do that (da do that bang probe_mesh/probe_mesh2/probe_mesh3/probe_mesh5):
- 15 clip / 4 clip (cung mesh): 14.948 verts / 14.500 tris; dup verts 7.768 (52,0%);
  dup tris (theo vi tri) 2; non-manifold (sau han) 5; winding (sau han) 10 canh;
  boundary tho 13.580 (47,6%); dao tho 1.003; dao sau han 1; inv normals 34;
  self-intersection 0 cap (loc xuyen > 0,5 mm); UV overlap 15 cap.
- boss1 12_sgyz: boundary tho 24.326 + dao tho 1.781 (KHOP EXACT so lieu cu);
  inv normals 136; UV overlap 16.
- boss1 v4_fixed: boundary tho 24.498; boundary sau han 1.744 (2,3%);
  dao tho 1.819; UV overlap 432; inv normals 18.
- LHS AutoRigPro: dup verts+UV thua 592; dao tho 544 (so lieu cu 708 do tren
  bien the file khac — file GLB nay do duoc 544); UV overlap 4.
- ThanDieu Mixamo: mesh ban nhat — dup tris 328, degen sau han 2.347,
  non-manifold tho 153 / sau han 378, winding 225, inv normals 394,
  aspect >20: 2.278 tris (5,28%), UV overlap 648, dao tho 934.
- Nguong TH_E dat theo cac so tren (xem MESH_TH); nhom E trong
  rigclaude_test.py dung chung mesh_stats_arrays() o day de so lieu CLI
  va test suite khop nhau 100%.
"""
MESH_TH = dict(
    dup_verts_pct_warn=0.30, dup_verts_pct_fail=0.50,   # ti le dinh trung vi tri
    dup_verts_uv_warn=100, dup_verts_uv_fail=500,      # dinh thua that (cung vi tri + cung UV)
    dup_tris_warn=0, dup_tris_fail=10,                 # tam giac trung (theo vi tri)
    degen_warn=0, degen_fail=100,                      # mat suy bien dien tich ~0
    degen_weld_warn=0, degen_weld_fail=100,            # mat sup do sau khi han
    boundary_raw_warn=10000, boundary_raw_fail=20000,  # canh bien THO (chua han)
    boundary_weld_pct_warn=0.01, boundary_weld_pct_fail=0.02,  # canh bien SAU HAN (lo that)
    nonman_raw_warn=0, nonman_raw_fail=50,
    nonman_weld_warn=0, nonman_weld_fail=20,
    isolated_warn=0, isolated_fail=10,
    islands_raw_warn=100, islands_raw_fail=500,
    islands_weld_warn=5, islands_weld_fail=20,
    inv_normals_warn=50, inv_normals_fail=200,
    winding_warn=0, winding_fail=50,
    selfx_warn=0, selfx_fail=10,                       # cap tam giac tu cat (xuyen > 0,5 mm)
    uv_missing_warn=0, uv_missing_fail=100,
    uv_out_warn=0, uv_out_fail=100,
    uv_zero_warn=10, uv_zero_fail=100,
    uv_overlap_warn=100, uv_overlap_fail=500,
    aspect_pct_warn=0.01, aspect_pct_fail=0.03,        # ti le tris aspect > 20
    texel_ratio_warn=2.0, texel_ratio_fail=4.0,       # ti le texel max/min giua cac prim
)


def _mesh_weld_topology(P, F, eps):
    """Han dinh theo vi tri (giong SkinMesh): tra (inv, nW, Fw, Ew, Ecount, degen_weld).
    QUY TAC: mat sup do sau khi han (2 dinh trung nhau) KHONG mang topology —
    loai khoi Fw truoc khi tinh canh/dao/winding/dup (chi dem 1 lan o degen_weld),
    neu khong mat suy bien se doi so canh non-manifold/winding len gap nhieu lan
    (ThanDieu: 2.350 thay vi 378). Fw tra ve da loc sach."""
    inv = weld_ids(P, eps)
    nW = int(inv.max()) + 1 if len(inv) else 0
    Fw_all = inv[F]
    degen_weld = int(((Fw_all[:, 0] == Fw_all[:, 1]) | (Fw_all[:, 1] == Fw_all[:, 2]) |
                      (Fw_all[:, 0] == Fw_all[:, 2])).sum())
    good = (Fw_all[:, 0] != Fw_all[:, 1]) & (Fw_all[:, 1] != Fw_all[:, 2]) & (Fw_all[:, 0] != Fw_all[:, 2])
    Fw = Fw_all[good]
    E = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    E = np.sort(E, 1)
    E = E[E[:, 0] != E[:, 1]]
    Ew, Ecount = np.unique(E, axis=0, return_counts=True)
    return inv, nW, Fw, Ew, Ecount, degen_weld, good


def _mesh_components(nv, E):
    """So manh lien thong (union-find) tren do thi dinh-canh E (n,2).
    Tra (ncomp, max_size, n_single)."""
    par = np.arange(nv)

    def f(x):
        r = x
        while par[r] != r:
            r = par[r]
        while par[x] != r:
            par[x], x = r, par[x]
        return r
    for a, b in E:
        ra, rb = f(int(a)), f(int(b))
        if ra != rb:
            par[rb] = ra
    roots = np.array([f(i) for i in range(nv)])
    _, sizes = np.unique(roots, return_counts=True)
    return len(sizes), int(sizes.max()) if len(sizes) else 0, int((sizes == 1).sum())


def _mesh_selfx(P, F, depth_min=0.0005, chunk=150000, cap=600000, Fw=None):
    """Dem cap tam giac TU CAT NHAU (xuyen sau > depth_min, mac dinh 0,5 mm).
    Phuong phap: cKDTree tren centroid (ban kinh 4x canh trung vi) + tang
    tam giac lon (emax > 2x trung vi, AABB vs all, vector hoa theo khoi) ->
    loai cap chung dinh -> loc AABB theo khoi -> SAT 11 truc vector hoa.
    Chi dem xuyen sau > 0,5 mm nen tiep xuc tai 1 diem/canh (do dinh trung
    chua han) KHONG bi dem — probe v1 khong loc do dem 3.611 cap cham nhau.
    Tra dict(hits, checked, candidates, sampled, examples, skipped).
    Neu thieu scipy: skipped=True, hits=None.
    Sửa ext2 (đo tự cắt sai ở đường nối UV): cặp tam giác kề nhau qua seam UV
    có đỉnh tách chỉ số khác nhau nhưng CÙNG VỊ TRÍ — phép loại cũ so chỉ số
    thô nên không loại được, SAT báo cắt giả. Khi truyền Fw (mặt đã hàn theo
    vị trí), phép loại dùng chỉ số đã hàn: cặp chung ≥1 đỉnh đã hàn thì bỏ qua."""
    if _KD is None:
        return dict(hits=None, checked=0, candidates=0, sampled=False, examples=[],
                    skipped=True, note='thiếu scipy (cKDTree)')
    v0, v1, v2 = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    mn = np.minimum(np.minimum(v0, v1), v2)
    mx = np.maximum(np.maximum(v0, v1), v2)
    cen = (v0 + v1 + v2) / 3.0
    emax = np.maximum(np.maximum(np.linalg.norm(v1 - v0, axis=1),
                                 np.linalg.norm(v2 - v1, axis=1)),
                      np.linalg.norm(v0 - v2, axis=1))
    med = float(np.median(emax)) if len(emax) else 0.01
    tree = _KD(cen)
    m = tree.sparse_distance_matrix(tree, 4.0 * med, output_type='coo_matrix')
    A = m.row.astype(np.int64); B = m.col.astype(np.int64)
    keep = A < B
    A, B = A[keep], B[keep]
    big = np.where(emax > 2.0 * med)[0]
    if len(big):
        ea, eb = [], []
        for s in range(0, len(big), 256):
            bi = big[s:s + 256]
            ov = (mn[None, :, :] <= mx[bi][:, None, :]) & (mn[bi][:, None, :] <= mx[None, :, :])
            ov = ov.all(axis=2)
            jj = np.arange(len(F))[None, :]
            ov &= jj > bi[:, None]
            ii, jjj = np.where(ov)
            if len(ii):
                ea.append(bi[ii]); eb.append(jjj)
        if ea:
            A = np.concatenate([A] + ea); B = np.concatenate([B] + eb)
            pk = np.unique(A.astype(np.int64) * len(F) + B)
            A = (pk // len(F)).astype(np.int64); B = (pk % len(F)).astype(np.int64)
    n_cand = len(A)
    surv_a, surv_b = [], []
    for s in range(0, n_cand, 500000):
        Aa, Bb = A[s:s + 500000], B[s:s + 500000]
        # ext2: loại cặp kề qua UV seam — so chỉ số ĐÃ HÀN (Fw) thay vì chỉ số thô:
        # 2 tam giác chung 1 đỉnh đã hàn (cùng vị trí) là kề nhau, không phải tự cắt.
        Fa, Fb = (Fw[Aa], Fw[Bb]) if Fw is not None else (F[Aa], F[Bb])
        share = np.zeros(len(Aa), bool)
        for i in range(3):
            for j in range(3):
                share |= Fa[:, i] == Fb[:, j]
        Aa, Bb = Aa[~share], Bb[~share]
        if len(Aa) == 0:
            continue
        ov = np.all((mn[Aa] <= mx[Bb]) & (mn[Bb] <= mx[Aa]), axis=1)
        surv_a.append(Aa[ov]); surv_b.append(Bb[ov])
    A = np.concatenate(surv_a) if surv_a else np.zeros(0, np.int64)
    B = np.concatenate(surv_b) if surv_b else np.zeros(0, np.int64)
    sampled = False
    if len(A) > cap:
        sel = (np.arange(cap) * (len(A) / cap)).astype(int)
        A, B = A[sel], B[sel]; sampled = True
    checked = len(A)
    hits = 0; examples = []
    if checked:
        T1 = np.stack([P[F[A, 0]], P[F[A, 1]], P[F[A, 2]]], axis=1)
        T2 = np.stack([P[F[B, 0]], P[F[B, 1]], P[F[B, 2]]], axis=1)
        for s in range(0, checked, chunk):
            a1 = T1[s:s + chunk]; b1 = T2[s:s + chunk]; n = len(a1)
            e1 = np.stack([a1[:, 1] - a1[:, 0], a1[:, 2] - a1[:, 1], a1[:, 0] - a1[:, 2]], axis=1)
            e2 = np.stack([b1[:, 1] - b1[:, 0], b1[:, 2] - b1[:, 1], b1[:, 0] - b1[:, 2]], axis=1)
            n1 = np.cross(a1[:, 1] - a1[:, 0], a1[:, 2] - a1[:, 0])
            n2 = np.cross(b1[:, 1] - b1[:, 0], b1[:, 2] - b1[:, 0])
            axes = [n1, n2]
            for i in range(3):
                for j in range(3):
                    axes.append(np.cross(e1[:, i], e2[:, j]))
            AX = np.stack(axes, axis=1)
            an = np.linalg.norm(AX, axis=2, keepdims=True)
            ok = np.ones(n, bool)
            depth = np.full(n, np.inf)
            for k in range(11):
                ax = AX[:, k] / np.maximum(an[:, k, :], 1e-30)
                p1 = (a1 @ ax[:, :, None])[:, :, 0]
                p2 = (b1 @ ax[:, :, None])[:, :, 0]
                lo = np.maximum(p1.min(1), p2.min(1)); hi = np.minimum(p1.max(1), p2.max(1))
                ovv = hi - lo
                ok &= ovv > 0
                depth = np.minimum(depth, np.where(ovv > 0, ovv, np.inf))
            h = np.where(ok & (depth > depth_min))[0]
            hits += len(h)
            for j in h[:3 - len(examples)]:
                examples.append((int(A[s + j]), int(B[s + j]), round(float(depth[j]) * 1000, 2)))
    return dict(hits=int(hits), checked=int(checked), candidates=int(n_cand),
                sampled=bool(sampled), examples=examples, skipped=False)


def _mesh_uv_overlap(UV, F, cell_n=64, depth_min=1e-4, chunk=200000):
    """Dem cap tam giac UV CHONG NHAU (2D SAT, do chong > 1e-4 don vi UV).
    Loai cap chung dinh + cap UV giong het nhau (mirror co y — tay trai/phai
    xep chung UV la toi uu hop le, khong phai loi). Tra (hits, candidates)."""
    u0, u1, u2 = UV[F[:, 0]], UV[F[:, 1]], UV[F[:, 2]]
    cen = (u0 + u1 + u2) / 3.0
    lo = cen.min(0); span = np.maximum(cen.max(0) - lo, 1e-12)
    keys = np.clip(np.floor((cen - lo) / span * cell_n).astype(np.int64), 0, cell_n - 1)
    order = np.lexsort((keys[:, 1], keys[:, 0]))
    ks = keys[order]
    uniq, start = np.unique(ks, axis=0, return_index=True)
    start = np.concatenate([start, [len(order)]])
    cand_a, cand_b = [], []
    for gi in range(len(uniq)):
        idxs = order[start[gi]:start[gi + 1]]
        if len(idxs) < 2:
            continue
        ii, jj = np.triu_indices(len(idxs), 1)
        cand_a.append(idxs[ii]); cand_b.append(idxs[jj])
    if not cand_a:
        return 0, 0
    A = np.concatenate(cand_a); B = np.concatenate(cand_b)
    n_raw = len(A)
    Fa, Fb = F[A], F[B]
    share = np.zeros(len(A), bool)
    for i in range(3):
        for j in range(3):
            share |= Fa[:, i] == Fb[:, j]
    A, B = A[~share], B[~share]
    if len(A) == 0:
        return 0, n_raw
    UA = np.sort(UV[F[A]], axis=1); UB = np.sort(UV[F[B]], axis=1)
    same = np.all(np.abs(UA - UB) < 1e-9, axis=(1, 2))
    A, B = A[~same], B[~same]
    if len(A) == 0:
        return 0, n_raw
    T1 = np.stack([UV[F[A, 0]], UV[F[A, 1]], UV[F[A, 2]]], axis=1)
    T2 = np.stack([UV[F[B, 0]], UV[F[B, 1]], UV[F[B, 2]]], axis=1)
    hits = 0
    for s in range(0, len(A), chunk):
        a1 = T1[s:s + chunk]; b1 = T2[s:s + chunk]; n = len(a1)
        e1 = np.stack([a1[:, 1] - a1[:, 0], a1[:, 2] - a1[:, 1], a1[:, 0] - a1[:, 2]], axis=1)
        e2 = np.stack([b1[:, 1] - b1[:, 0], b1[:, 2] - b1[:, 1], b1[:, 0] - b1[:, 2]], axis=1)
        axes = []
        for e in (e1, e2):
            axes.append(np.stack([-e[:, :, 1], e[:, :, 0]], axis=2))
        AX = np.concatenate(axes, axis=1)
        an = np.linalg.norm(AX, axis=2, keepdims=True)
        ok = np.ones(n, bool)
        depth = np.full(n, np.inf)
        for k in range(6):
            ax = AX[:, k] / np.maximum(an[:, k, :], 1e-30)
            p1 = (a1 @ ax[:, :, None])[:, :, 0]
            p2 = (b1 @ ax[:, :, None])[:, :, 0]
            lo = np.maximum(p1.min(1), p2.min(1)); hi = np.minimum(p1.max(1), p2.max(1))
            ovv = hi - lo
            ok &= ovv > 0
            depth = np.minimum(depth, np.where(ovv > 0, ovv, np.inf))
        hits += int((ok & (depth > depth_min)).sum())
    return int(hits), int(n_raw)


def mesh_stats_arrays(P, F, N, UV, has_uv, weld_eps, weld=None,
                      do_selfx=True, do_uvoverlap=True, texel_per_prim=None):
    """Do tat ca chi so mesh tren mang da gop (P/F/N/UV/has_uv theo dinh).
    weld: (inv, nW, Fw, Ew, Ecount) tinh san (vd. tu SkinMesh) hoac None
      (tu tinh bang _mesh_weld_topology). texel_per_prim: list (ten, density)
      neu co san, neu khong thi tra ratio=1.0.
    Tra dict day du cac chi so (xem MESH_TH)."""
    t0 = time.time()
    P = np.asarray(P, float); F = np.asarray(F, np.int64)
    nv, nt = len(P), len(F)
    if weld is None:
        inv, nW, Fw, Ew, Ecount, degen_weld, good_weld = _mesh_weld_topology(P, F, weld_eps)
    else:
        inv, nW, Fw, Ew, Ecount, degen_weld, good_weld = weld
    dup_verts = int(nv - nW)
    # dinh thua that: cung vi tri + cung UV
    key2 = np.concatenate([np.round(P / 1e-6).astype(np.int64),
                           np.round(np.asarray(UV, float) / 1e-6).astype(np.int64)], axis=1)
    dup_verts_uv = int(nv - len(np.unique(key2, axis=0)))
    # tam giac trung theo vi tri (tren Fw da loc mat suy bien)
    Fs = np.sort(Fw, axis=1)
    _, c = np.unique(Fs, axis=0, return_counts=True)
    dup_tris = int((c > 1).sum())
    # hinh hoc mat
    v0, v1, v2 = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    cr = np.cross(v1 - v0, v2 - v0)
    area = 0.5 * np.linalg.norm(cr, axis=1)
    degen = int((area < 1e-12).sum())
    # mat hop le cho topology: dien tich > 0 VA khong sup do sau khi han.
    # (1 loi chi dem 1 lan: mat suy bien da dem o degen/degen_weld, khong dem
    # lai o canh/dao/aspect/UV-overlap/selfx.)
    ok = (area >= 1e-12) & good_weld
    F_ok = F[ok]
    e01 = np.linalg.norm(v1 - v0, axis=1); e12 = np.linalg.norm(v2 - v1, axis=1); e20 = np.linalg.norm(v0 - v2, axis=1)
    emax = np.maximum(np.maximum(e01, e12), e20); emin = np.minimum(np.minimum(e01, e12), e20)
    aspect = emax / np.maximum(emin, 1e-12)
    aspect_gt20 = int(((aspect > 20) & ok).sum()); aspect_gt50 = int(((aspect > 50) & ok).sum())
    # canh tho (chua han) — chi tren mat hop le
    Er = np.sort(np.concatenate([F_ok[:, [0, 1]], F_ok[:, [1, 2]], F_ok[:, [2, 0]]]), axis=1)
    _, ecr = np.unique(Er, axis=0, return_counts=True)
    boundary_raw = int((ecr == 1).sum()); nonman_raw = int((ecr > 2).sum())
    n_edges_raw = len(ecr)
    # canh sau han (lo that / non-manifold that)
    boundary_weld = int((Ecount == 1).sum()); nonman_weld = int((Ecount > 2).sum())
    n_edges_weld = len(Ecount)
    # dinh co lap
    used = np.zeros(nv, bool); used[np.unique(F)] = True
    isolated = int((~used).sum())
    # dao tho (chi so tho) + dao sau han (phan that)
    ncomp_raw, imax_raw, _ = _mesh_components(nv, Er)
    # dao sau han: dung Ew (khong can chay lai union-find neu co san? van chay — re)
    ncomp_w, imax_w, _ = _mesh_components(nW, Ew)
    # phap tuyen nguoc: normal dinh trung binh / mat vs normal hinh hoc
    gn = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-30)
    N = np.asarray(N, float)
    if N.shape == P.shape and np.linalg.norm(N, axis=1).max() > 0:
        fn = (N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]]) / 3.0
        inv_normals = int((np.einsum('ij,ij->i', fn, gn) < 0).sum())
    else:
        inv_normals = -1  # khong co NORMAL
    # winding: canh chung (sau han) duoc 2 mat duyet cung chieu
    he = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    he = he[he[:, 0] != he[:, 1]]
    _, hcnt = np.unique(he, axis=0, return_counts=True)
    winding = int((hcnt > 1).sum())
    # UV
    UV = np.asarray(UV, float)
    has_uv = np.asarray(has_uv, bool)
    tri_has_uv = has_uv[F[:, 0]] & has_uv[F[:, 1]] & has_uv[F[:, 2]]
    uv_missing_tris = int((~tri_has_uv).sum())
    if tri_has_uv.any():
        uv_out = int(((UV < -1e-4) | (UV > 1 + 1e-4)).any(axis=1)[has_uv].sum())
        ua = UV[F_ok[:, 1]] - UV[F_ok[:, 0]]; ub = UV[F_ok[:, 2]] - UV[F_ok[:, 0]]
        uarea = np.abs(ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]) / 2
        tri_has_uv_ok = tri_has_uv[ok]
        uv_zero = int(((uarea < 1e-12) & tri_has_uv_ok).sum())
        uv_overlap_hits, uv_overlap_cand = _mesh_uv_overlap(UV, F_ok) if do_uvoverlap else (0, 0)
    else:
        uv_out = 0; uv_zero = 0; uv_overlap_hits, uv_overlap_cand = 0, 0
    if texel_per_prim and len(texel_per_prim) > 1:
        dens = [d for _, d in texel_per_prim if d > 0]
        texel_ratio = float(max(dens) / min(dens)) if len(dens) > 1 else 1.0
    else:
        texel_ratio = 1.0
    # ext2: Fw ở đây là inv[F_ok] (chỉ số đã hàn theo vị trí, cùng hàng với F_ok) —
    # _mesh_weld_topology trả Fw đã lọc nên không dùng Fw[ok] được (lệch hàng).
    sx = _mesh_selfx(P, F_ok, Fw=inv[F_ok]) if do_selfx else dict(hits=0, checked=0, candidates=0,
                                                  sampled=False, examples=[], skipped=True,
                                                  note='tắt bởi --no-selfx')
    return dict(verts=int(nv), tris=int(nt), welded_verts=int(nW),
                dup_verts=dup_verts, dup_verts_pct=round(dup_verts / max(1, nv), 4),
                dup_verts_uv=dup_verts_uv, dup_tris=dup_tris,
                degen=degen, degen_weld=degen_weld,
                boundary_raw=boundary_raw, boundary_raw_pct=round(boundary_raw / max(1, n_edges_raw), 4),
                boundary_weld=boundary_weld,
                boundary_weld_pct=round(boundary_weld / max(1, n_edges_weld), 4),
                nonman_raw=nonman_raw, nonman_weld=nonman_weld,
                isolated=isolated,
                islands_raw=int(ncomp_raw), island_max_raw=int(imax_raw),
                islands_weld=int(ncomp_w), island_max_weld=int(imax_w),
                inv_normals=int(inv_normals), winding=int(winding),
                selfx=sx,
                uv_missing_tris=uv_missing_tris, uv_out=int(uv_out), uv_zero=int(uv_zero),
                uv_overlap=int(uv_overlap_hits), uv_overlap_candidates=int(uv_overlap_cand),
                aspect_gt20=int(aspect_gt20), aspect_gt20_pct=round(aspect_gt20 / max(1, nt), 4),
                aspect_gt50=int(aspect_gt50),
                texel_ratio=round(texel_ratio, 2),
                texel_per_prim=texel_per_prim or [],
                time_s=round(time.time() - t0, 1))


def _mesh_arrays_from_glb(glb):
    """Gop tat ca primitive tam giac (mode 4) cua file thanh mang.
    Tra (P, F, N, UV, has_uv, prims, texel_per_prim). Da goi dequantize truoc."""
    g = glb.g
    allP, allF, allN, allUV, allHU = [], [], [], [], []
    prims = []; texel = []
    voff = 0
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m['primitives']):
            if p.get('mode', 4) != 4:
                continue
            at = p['attributes']
            if 'POSITION' not in at:
                continue
            P = glb.acc(at['POSITION']).astype(float)
            if 'indices' in p:
                F = glb.acc(p['indices']).astype(np.int64).ravel().reshape(-1, 3)
            else:
                F = np.arange(len(P), dtype=np.int64).reshape(-1, 3)
            N = glb.acc(at['NORMAL']).astype(float) if 'NORMAL' in at else np.zeros_like(P)
            if 'TEXCOORD_0' in at:
                UV = glb.acc(at['TEXCOORD_0']).astype(float)
                hu = np.ones(len(P), bool)
            else:
                UV = np.zeros((len(P), 2)); hu = np.zeros(len(P), bool)
            v0, v1, v2 = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
            a3 = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1).sum()
            if hu.any() and a3 > 0:
                u0, u1, u2 = UV[F[:, 0]], UV[F[:, 1]], UV[F[:, 2]]
                au = 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) -
                                  (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0])).sum()
                texel.append((m.get('name', f'mesh{mi}') + f'#{pi}', round(float(np.sqrt(au) / np.sqrt(a3)), 4)))
            allP.append(P); allF.append(F + voff); allN.append(N); allUV.append(UV); allHU.append(hu)
            prims.append(dict(mesh=mi, prim=pi, nverts=len(P), ntris=len(F), has_uv=bool(hu.any())))
            voff += len(P)
    if not allP:
        raise SystemExit('mesh: không tìm thấy primitive tam giác nào có POSITION')
    return (np.concatenate(allP), np.concatenate(allF), np.concatenate(allN),
            np.concatenate(allUV), np.concatenate(allHU), prims, texel)


def mesh_stats(path, do_selfx=True, do_uvoverlap=True):
    """Do mesh 1 file GLB, tra dict (xem mesh_stats_arrays)."""
    glb = GLB(path)
    dequantize_view(glb)
    P, F, N, UV, HU, prims, texel = _mesh_arrays_from_glb(glb)
    height = float(np.ptp(P[:, 1])) if len(P) else 1.0
    eps = max(1e-5 * max(1.0, height), getattr(glb, 'weld_eps_abs', 0.0))
    st = mesh_stats_arrays(P, F, N, UV, HU, eps, do_selfx=do_selfx,
                           do_uvoverlap=do_uvoverlap, texel_per_prim=texel)
    st.update(file=os.path.basename(path), size=os.path.getsize(path),
              meshes=len(glb.g.get('meshes', [])), prims=len(prims),
              height=round(height, 4), weld_eps=eps)
    return st


def _mesh_verdict(v, warn, fail, higher_bad=True):
    bad = (lambda a, b: a > b) if higher_bad else (lambda a, b: a < b)
    return 'FAIL' if bad(v, fail) else 'WARN' if bad(v, warn) else 'PASS'


def cmd_meshcheck(inp, json_path=None, do_selfx=True, verbose=True):
    """Kiem mesh chi tiet 1 file, in bang + JSON. Nguong = MESH_TH
    (giong het TH_E trong rigclaude_test.py — dong bo tay khi sua nguong)."""
    st = mesh_stats(inp, do_selfx=do_selfx)
    th = MESH_TH
    rows = [
        ('dup_verts', f"{st['dup_verts']} ({st['dup_verts_pct']:.1%})", st['dup_verts_pct'],
         th['dup_verts_pct_warn'], th['dup_verts_pct_fail'], 'đỉnh trùng vị trí (chưa hàn)'),
        ('dup_verts_uv', f"{st['dup_verts_uv']}", st['dup_verts_uv'],
         th['dup_verts_uv_warn'], th['dup_verts_uv_fail'], 'đỉnh thừa thật (cùng vị trí + cùng UV)'),
        ('dup_tris', f"{st['dup_tris']}", st['dup_tris'],
         th['dup_tris_warn'], th['dup_tris_fail'], 'tam giác trùng (theo vị trí)'),
        ('degen', f"{st['degen']}", st['degen'],
         th['degen_warn'], th['degen_fail'], 'mặt suy biến (diện tích ~0)'),
        ('degen_weld', f"{st['degen_weld']}", st['degen_weld'],
         th['degen_weld_warn'], th['degen_weld_fail'], 'mặt sụp đổ sau khi hàn'),
        ('boundary_raw', f"{st['boundary_raw']} ({st['boundary_raw_pct']:.1%})", st['boundary_raw'],
         th['boundary_raw_warn'], th['boundary_raw_fail'], 'cạnh biên THÔ (chưa hàn, gồm cả UV seam)'),
        ('boundary_weld', f"{st['boundary_weld']} ({st['boundary_weld_pct']:.1%})", st['boundary_weld_pct'],
         th['boundary_weld_pct_warn'], th['boundary_weld_pct_fail'], 'cạnh biên SAU HÀN (lỗ hở thật)'),
        ('nonman_raw', f"{st['nonman_raw']}", st['nonman_raw'],
         th['nonman_raw_warn'], th['nonman_raw_fail'], 'cạnh non-manifold THÔ'),
        ('nonman_weld', f"{st['nonman_weld']}", st['nonman_weld'],
         th['nonman_weld_warn'], th['nonman_weld_fail'], 'cạnh non-manifold SAU HÀN'),
        ('isolated', f"{st['isolated']}", st['isolated'],
         th['isolated_warn'], th['isolated_fail'], 'đỉnh cô lập (không thuộc tam giác)'),
        ('islands_raw', f"{st['islands_raw']}", st['islands_raw'],
         th['islands_raw_warn'], th['islands_raw_fail'], 'số đảo THÔ (chưa hàn)'),
        ('islands_weld', f"{st['islands_weld']}", st['islands_weld'],
         th['islands_weld_warn'], th['islands_weld_fail'], 'số đảo SAU HÀN (mảnh rời thật)'),
        ('inv_normals', f"{st['inv_normals']}", st['inv_normals'],
         th['inv_normals_warn'], th['inv_normals_fail'], 'mặt có normal ngược hướng hình học'),
        ('winding', f"{st['winding']}", st['winding'],
         th['winding_warn'], th['winding_fail'], 'cạnh winding không nhất quán (sau hàn)'),
        ('selfx', f"{st['selfx']['hits']} (đã kiểm {st['selfx']['checked']}/{st['selfx']['candidates']})",
         st['selfx']['hits'] if st['selfx']['hits'] is not None else 0,
         th['selfx_warn'], th['selfx_fail'], 'cặp tam giác tự cắt (xuyên > 0,5 mm)'),
        ('uv_missing', f"{st['uv_missing_tris']}", st['uv_missing_tris'],
         th['uv_missing_warn'], th['uv_missing_fail'], 'tam giác không có UV'),
        ('uv_out', f"{st['uv_out']}", st['uv_out'],
         th['uv_out_warn'], th['uv_out_fail'], 'đỉnh UV ngoài [0,1]'),
        ('uv_zero', f"{st['uv_zero']}", st['uv_zero'],
         th['uv_zero_warn'], th['uv_zero_fail'], 'tam giác UV diện tích 0'),
        ('uv_overlap', f"{st['uv_overlap']}", st['uv_overlap'],
         th['uv_overlap_warn'], th['uv_overlap_fail'], 'cặp tam giác UV chồng nhau (trừ mirror)'),
        ('aspect', f"{st['aspect_gt20']} ({st['aspect_gt20_pct']:.2%})", st['aspect_gt20_pct'],
         th['aspect_pct_warn'], th['aspect_pct_fail'], 'tam giác mảnh (tỉ lệ cạnh > 20)'),
        ('texel', f"{st['texel_ratio']}", st['texel_ratio'],
         th['texel_ratio_warn'], th['texel_ratio_fail'], 'tỉ lệ texel max/min giữa các primitive'),
    ]
    nf = nw = 0
    if verbose:
        print(f"== meshcheck {st['file']}  ({st['verts']} verts, {st['tris']} tris, "
              f"{st['meshes']} mesh / {st['prims']} prim, cao {st['height']} m, {st['time_s']} s)")
        for cid, val, v, w, fl, desc in rows:
            s = _mesh_verdict(v, w, fl)
            nf += s == 'FAIL'; nw += s == 'WARN'
            print(f"  {s:4s} E.{cid:14s} {val:>22s}  {desc}")
    st['verdicts'] = {cid: _mesh_verdict(v, w, fl) for cid, _, v, w, fl, _ in rows}
    st['fails'] = nf; st['warns'] = nw
    if verbose:
        print(f"  -> {nf} FAIL / {nw} WARN / {len(rows) - nf - nw} PASS ({len(rows)} mục)")
    if json_path:
        json.dump(st, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('  JSON:', json_path)
    return st


def cmd_meshfix(inp, out, verbose=True):
    """Sua mesh tren BAN SAO (khong bao gio ghi de file goc):
    han dinh trung (weld_ids, eps = 1e-5 * cao), xoa mat suy bien sau han +
    tam giac trung, tinh lai normal (area-weighted). Do truoc/sau bang
    mesh_stats. Primitive co morph target hoac khong phai tam giac: bo qua.
    File da luong tu hoa (KHR_mesh_quantization) se duoc giai luong tu ve
    float32 khi ghi ra (file to hon, dung so)."""
    if os.path.abspath(inp) == os.path.abspath(out):
        raise SystemExit('meshfix: out phải khác inp (chỉ sửa trên BẢN SAO, không ghi đè file gốc)')
    before = mesh_stats(inp, do_selfx=False, do_uvoverlap=False)
    glb = GLB(inp)
    dequantize_view(glb)
    g = glb.g
    P_all, _, _, _, _, _, _ = _mesh_arrays_from_glb(glb)
    height = float(np.ptp(P_all[:, 1])) if len(P_all) else 1.0
    eps = max(1e-5 * max(1.0, height), getattr(glb, 'weld_eps_abs', 0.0))
    fixed = dict(prims_fixed=0, prims_skipped=0, verts_before=int(before['verts']),
                 tris_before=int(before['tris']), degen_removed=0, dup_tris_removed=0,
                 skipped_reasons=[])
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m['primitives']):
            if p.get('mode', 4) != 4:
                fixed['prims_skipped'] += 1; fixed['skipped_reasons'].append(f'mesh{mi}#{pi}: không phải tam giác'); continue
            if 'targets' in p:
                fixed['prims_skipped'] += 1; fixed['skipped_reasons'].append(f'mesh{mi}#{pi}: có morph target'); continue
            at = p['attributes']
            if 'POSITION' not in at:
                fixed['prims_skipped'] += 1; fixed['skipped_reasons'].append(f'mesh{mi}#{pi}: không có POSITION'); continue
            P = glb.acc(at['POSITION']).astype(float)
            if 'indices' in p:
                F = glb.acc(p['indices']).astype(np.int64).ravel().reshape(-1, 3)
                has_idx = True
            else:
                F = np.arange(len(P), dtype=np.int64).reshape(-1, 3); has_idx = False
            inv = weld_ids(P, eps)
            _, first_idx = np.unique(inv, return_index=True)  # dai dien dau tien moi id han
            nW = len(first_idx)
            F2 = inv[F]
            good = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
            fixed['degen_removed'] += int((~good).sum())
            F2 = F2[good]
            Fs = np.sort(F2, axis=1)
            _, uniq_idx = np.unique(Fs, axis=0, return_index=True)
            fixed['dup_tris_removed'] += int(len(F2) - len(uniq_idx))
            F2 = F2[np.sort(uniq_idx)]
            # viet lai moi attribute theo dinh dai dien (giu nguyen kieu + normalized)
            for k, ai in list(at.items()):
                if k == 'NORMAL':
                    continue  # tinh lai sau
                a = g['accessors'][ai]
                arr = glb.acc(ai).astype(float)  # normalized -> float [0,1]/[-1,1]
                rep = arr[first_idx]
                ct = a['componentType']
                if a.get('normalized'):
                    dt = np.dtype(CT[ct]); mxv = np.iinfo(dt).max
                    glb.set_acc(ai, np.round(rep * mxv).astype(dt), ct, normalized=True)
                elif ai in glb.over and glb.over[ai][0].dtype == np.float32 and ct != 5126:
                    # FIX (Fix Rounds R13, 2026-12-03): attribute da duoc GIAI
                    # LUONG TU ve float32 boi dequantize_view (vd POSITION
                    # int16 KHR_mesh_quantization -> met). Ep float ve kieu
                    # int goc se cat thanh 0/1, lam hong toan bo mesh (moi
                    # tam giac dien tich 0, bo test crash o G.texel). Theo
                    # dung docstring ham nay: file luong tu hoa duoc giai
                    # ve float32 (file to hon).
                    glb.set_acc(ai, np.ascontiguousarray(rep).astype(np.float32), 5126)
                    a.pop('extensions', None)
                else:
                    glb.set_acc(ai, np.ascontiguousarray(rep).astype(CT[ct]), ct)
            # tinh lai normal: area-weighted / dinh (giong G.normals trong test)
            Pn = P[first_idx].astype(np.float64)
            v0, v1, v2 = Pn[F2[:, 0]], Pn[F2[:, 1]], Pn[F2[:, 2]]
            cr = np.cross(v1 - v0, v2 - v0)
            area = 0.5 * np.linalg.norm(cr, axis=1)
            fn = cr / (np.linalg.norm(cr, axis=1, keepdims=True) + 1e-20)
            vn = np.zeros_like(Pn); np.add.at(vn, F2.ravel(), np.repeat(fn * area[:, None], 3, 0))
            vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-20
            if 'NORMAL' in at:
                glb.set_acc(at['NORMAL'], vn.astype(np.float32), 5126)
            # indices
            if has_idx:
                ii = p['indices']
                ct = g['accessors'][ii]['componentType']
                if nW > 65535:
                    ct = 5125
                # save() can mang 2D (n,1) cho accessor SCALAR
                glb.set_acc(ii, F2.ravel()[:, None].astype(CT[ct]), ct)
            else:
                p['indices'] = glb.new_acc(F2.ravel().astype(np.uint32), 5125)
            fixed['prims_fixed'] += 1
    # POSITION da giai luong tu ve float32 o tren -> KHR_mesh_quantization
    # khong con accessor nao dung nua: bo khoi danh sach extension (keo
    # validator bao extension du thua). (Kiem qua glb.over vi set_acc chi
    # ghi override, khong cap nhat componentType trong dict accessor.)
    if any(p['attributes']['POSITION'] in glb.over
           and glb.over[p['attributes']['POSITION']][0].dtype == np.float32
           for m in g.get('meshes', []) for p in m['primitives']
           if 'POSITION' in p['attributes']):
        for key in ('extensionsUsed', 'extensionsRequired'):
            if 'KHR_mesh_quantization' in g.get(key, []):
                g[key] = [e for e in g[key] if e != 'KHR_mesh_quantization']
    total = glb.save(out, 'rigclaude meshfix (weld + dedup + recalc normals)')
    after = mesh_stats(out, do_selfx=False, do_uvoverlap=False)
    fixed.update(verts_after=int(after['verts']), tris_after=int(after['tris']),
                 out=out, out_size=int(total),
                 after_dup_verts=int(after['dup_verts']), after_dup_tris=int(after['dup_tris']),
                 after_islands_raw=int(after['islands_raw']),
                 after_boundary_raw=int(after['boundary_raw']),
                 after_nonman_weld=int(after['nonman_weld']),
                 after_winding=int(after['winding']))
    if verbose:
        print(f"== meshfix {os.path.basename(inp)} -> {os.path.basename(out)}  (eps hàn {eps:.2e} m)")
        print(f"  prims sửa: {fixed['prims_fixed']}, bỏ qua: {fixed['prims_skipped']} {fixed['skipped_reasons']}")
        print(f"  verts: {fixed['verts_before']} -> {fixed['verts_after']} "
              f"(-{fixed['verts_before'] - fixed['verts_after']})")
        print(f"  tris: {fixed['tris_before']} -> {fixed['tris_after']} "
              f"(-{fixed['tris_before'] - fixed['tris_after']}: suy biến {fixed['degen_removed']}, "
              f"trùng {fixed['dup_tris_removed']})")
        print(f"  dup_verts: {before['dup_verts']} -> {after['dup_verts']}; "
              f"dup_tris: {before['dup_tris']} -> {after['dup_tris']}; "
              f"đảo thô: {before['islands_raw']} -> {after['islands_raw']}; "
              f"cạnh biên thô: {before['boundary_raw']} -> {after['boundary_raw']}")
        print(f"  nonmanifold (sau hàn): {before['nonman_weld']} -> {after['nonman_weld']}; "
              f"winding: {before['winding']} -> {after['winding']}")
        print(f"  file ra: {out} ({total} B)")
    fixed['before'] = before; fixed['after'] = after
    return fixed


def cmd_meshreport(files, json_path=None, verbose=True):
    """Bao cao mesh tong hop nhieu file: bang so sanh + JSON."""
    rows = []
    for f in files:
        try:
            st = mesh_stats(f, do_selfx=False, do_uvoverlap=False)
            rows.append(st)
        except SystemExit as e:
            print(f'  mesh-report: {f}: {e}')
    if verbose:
        print(f"== mesh-report ({len(rows)} file, không đo self-intersection/UV-overlap — chạy meshcheck riêng nếu cần)")
        print(f"  {'file':38s} {'verts':>7s} {'tris':>6s} {'dupV%':>6s} {'dupT':>4s} "
              f"{'nonmanW':>7s} {'boundW':>6s} {'đảo thô':>7s} {'invN':>4s} {'wind':>4s} {'aspect%':>7s}")
        for st in rows:
            print(f"  {st['file'][:38]:38s} {st['verts']:7d} {st['tris']:6d} {st['dup_verts_pct']:6.1%} "
                  f"{st['dup_tris']:4d} {st['nonman_weld']:7d} {st['boundary_weld']:6d} "
                  f"{st['islands_raw']:7d} {st['inv_normals']:4d} {st['winding']:4d} {st['aspect_gt20_pct']:7.2%}")
    res = dict(files=[{k: st[k] for k in ('file', 'size', 'meshes', 'prims', 'verts', 'tris',
                                          'dup_verts', 'dup_verts_pct', 'dup_verts_uv', 'dup_tris',
                                          'degen', 'degen_weld', 'boundary_raw', 'boundary_weld',
                                          'boundary_weld_pct', 'nonman_raw', 'nonman_weld',
                                          'isolated', 'islands_raw', 'islands_weld',
                                          'inv_normals', 'winding', 'uv_missing_tris', 'uv_out',
                                          'uv_zero', 'aspect_gt20', 'aspect_gt20_pct',
                                          'texel_ratio')} for st in rows])
    if json_path:
        json.dump(res, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('  JSON:', json_path)
    return res


# ----------------------------------------------------------------------------
# LỆNH MỚI VÒNG MỞ RỘNG 5 FILE (đợt 2 + ext3): motion / bonename / loopseam /
# toescrape / propclear — đo trực tiếp bằng các hàm check của rigclaude_test
# (+ rigclaude_test_ext3 thật), không chạy lại full suite. Mỗi lệnh in bảng
# + trả dict (ghi --json được), dùng chung chuẩn đo với bộ test.
# ----------------------------------------------------------------------------
def _test_pieces(inp):
    """Chuẩn bị chung cho các lệnh đo: (glb, rig, sm, roles, seg, dom).
    seg/dom lấy từ check_rig trên Report tạm (bỏ đi, chỉ lấy seg/dom)."""
    import rigclaude_test as T
    glb = GLB(inp); dequantize_view(glb)
    rig = Rig(glb); sm = SkinMesh(glb); roles = map_roles(rig.names)
    tmp = T.Report(inp)
    seg, dom = T.check_rig(glb, sm, rig, tmp, roles)
    return glb, rig, sm, roles, seg, dom


def _dump_items(items, json_path, title):
    out = dict(file=title, items=[dict(id=i['id'], group=i['group'], name=i['name'], status=i['status'],
                                       value=i['value'], detail=i['detail'], clip=i.get('clip'),
                                       diagnosis=i.get('diagnosis')) for i in items])
    if json_path:
        json.dump(out, open(json_path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print(f'  JSON: {json_path}')
    return out




def _rot_axis(axis, deg):
    """Ma trận xoay 4x4 quanh trục (mét-không gian, trục đã chuẩn hoá) góc deg."""
    ax = np.asarray(axis, float); ax = ax / (np.linalg.norm(ax) + 1e-12)
    x, y, z = ax; c = math.cos(math.radians(deg)); s_ = math.sin(math.radians(deg))
    R = np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s_, x * z * (1 - c) + y * s_],
                  [y * x * (1 - c) + z * s_, c + y * y * (1 - c), y * z * (1 - c) - x * s_],
                  [z * x * (1 - c) - y * s_, z * y * (1 - c) + x * s_, c + z * z * (1 - c)]])
    M = np.eye(4); M[:3, :3] = R
    return M


def cmd_stress(inp, json_path=None, verbose=True):
    """6 pose cực đoan QA_Stress (EL4CTEO/blender-skills stress_poses.py, viết lại
    trên GLB — KHÔNG import code họ): tạo pose bằng forward kinematics từ rest pose
    + đo biến dạng mesh bằng skinning LBS tại từng pose.
    Script gốc chỉ TẠO pose để xem bằng mắt (không có ngưỡng số); các ngưỡng dưới
    đây là của mình: giãn TB > 5% WARN / > 10% FAIL; giãn lớn nhất > 50% WARN /
    > 100% FAIL; bán kính vùng quanh trục xương co > 10% WARN / > 20% FAIL
    (candy-wrap cẳng tay, vai sụp, hông nhăn); mất thể tích > 5% WARN / > 10% FAIL.
    Chuyển trục Blender -> GLB: X -> X, Y -> -Z, Z -> Y (GLB: Y up, mặt +Z, trái +X).
    Pose gốc (Blender, nhân vật mặt -Y): f10 tay dang upperarm ±70° quanh Y;
    f20 tay trước ±60° quanh Z + cẳng tay ±130° quanh Z; f30 đùi L -90° + cẳng chân
    L 120° quanh X; f40 đùi 2 bên -100° + cẳng chân 130° quanh X; f50 cột sống 45°
    + đầu 70° quanh Z."""
    import rigclaude_test as T
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    nJ = len(rig.joints)
    # thứ tự theo độ sâu (cha trước con)
    depth = [0] * nJ
    for k in range(nJ):
        d = 0; p = rig.jparent[k]
        while p >= 0:
            d += 1; p = rig.jparent[p]
        depth[k] = d
    order = sorted(range(nJ), key=lambda k: depth[k])
    local = {}
    for k in order:
        p = rig.jparent[k]
        local[k] = rig.bind[k] if p < 0 else np.linalg.inv(rig.bind[p]) @ rig.bind[k]
    # pose: (frame, nhãn, [(role, trục GLB, độ)])
    X = (1.0, 0.0, 0.0); Y = (0.0, 1.0, 0.0); Z = (0.0, 0.0, 1.0); nZ = (0.0, 0.0, -1.0)
    poses = [
        (1, 'rest (gốc)', []),
        (10, 'tay dang ±70°', [('upperarm_L', nZ, -70.0), ('upperarm_R', nZ, 70.0)]),
        (20, 'tay trước ±60° + cẳng tay ±130°', [('upperarm_L', Y, -60.0), ('upperarm_R', Y, 60.0),
                                                 ('lowerarm_L', Y, -130.0), ('lowerarm_R', Y, 130.0)]),
        (30, 'đùi L -90° + cẳng chân L 120°', [('upperleg_L', X, -90.0), ('lowerleg_L', X, 120.0)]),
        (40, 'ngồi xổm: đùi -100° + cẳng chân 130°', [('upperleg_L', X, -100.0), ('upperleg_R', X, -100.0),
                                                      ('lowerleg_L', X, 130.0), ('lowerleg_R', X, 130.0)]),
        (50, 'cột sống 45° + đầu 70°', [('spine', Y, 45.0), ('head', Y, 70.0)]),
    ]
    # vùng đo bán kính quanh trục xương: {tên vùng: [role khớp]}
    regions = {
        'cẳng tay': ['lowerarm_L', 'lowerarm_R'],
        'tay trên/vai': ['upperarm_L', 'upperarm_R', 'shoulder_L', 'shoulder_R'],
        'đùi/hông': ['upperleg_L', 'upperleg_R', 'hips'],
        'cột sống': ['spine', 'spine1', 'spine2', 'chest'],
        'đầu': ['neck', 'head'],
    }
    Pw = sm.Pw
    E = sm.Ew
    L0 = np.linalg.norm(Pw[E[:, 0]] - Pw[E[:, 1]], axis=1)
    L0 = np.maximum(L0, 1e-12)
    _tiny = (L0 < 1e-3 * sm.height).sum()  # cạnh tí hon (<0,1% H): loại khỏi max
    F = sm.Fw
    def _vol(P):
        a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)
    V0 = _vol(Pw)
    domw = np.zeros(sm.nW, int); domw[sm.inv] = dom
    segmap = {k: v for k, v in seg.items()}
    items = []
    for fr, label, rot in poses:
        rotmap = {}
        for role, ax, dg in rot:
            if role in roles:
                rotmap[roles[role]] = (ax, dg)
        posed = {}
        for k in order:
            p = rig.jparent[k]
            base = local[k] if p < 0 else posed[p] @ local[k]
            if k in rotmap:
                ax, dg = rotmap[k]
                head = base[:3, 3]
                Tm = np.eye(4); Tm[:3, 3] = head
                Tn = np.eye(4); Tn[:3, 3] = -head
                posed[k] = Tm @ _rot_axis(ax, dg) @ Tn @ base
            else:
                posed[k] = base
        M = np.stack([posed[k] @ rig.ibm[k] for k in range(nJ)])
        D = lbs(sm.P, sm.J, sm.W, M)
        Dw = np.zeros_like(Pw); Dw[sm.inv] = D
        L1 = np.linalg.norm(Dw[E[:, 0]] - Dw[E[:, 1]], axis=1)
        ratio = L1 / L0
        _strain = np.abs(ratio - 1)
        mean_st = float(_strain.mean())
        # max dùng p99.9 trên cạnh dài >= 0,1% H (max thô bị 1 cạnh tí hon chi phối)
        _big = _strain[L0 >= 1e-3 * sm.height]
        max_st = float(np.percentile(_big, 99.9)) if len(_big) else 0.0
        V1 = _vol(Dw)
        vol_ch = abs(V1 - V0) / max(abs(V0), 1e-12)
        # bán kính vùng quanh trục xương (co lại = candy-wrap / vai sụp / hông nhăn)
        rad = {}
        for rname, rroles in regions.items():
            rk = [roles[r] for r in rroles if r in roles]
            if not rk:
                continue
            mask = np.isin(domw, rk)
            if mask.sum() < 10:
                continue
            r0 = []; r1 = []
            for k in rk:
                if k not in segmap:
                    continue
                a0, t0 = segmap[k]
                m2 = mask & (domw == k)
                if m2.sum() < 5:
                    continue
                r0.append(float(segdist(Pw[m2], a0, t0).mean()))
                r1.append(float(segdist(Dw[m2], a0, t0).mean()))
            if r0 and sum(r0) > 1e-9:
                rad[rname] = (float(np.mean(r0)), float(np.mean(r1)))
        shrink = max(((a - b) / a for a, b in rad.values() if a > 1e-9), default=0.0)
        worst_region = max(rad.items(), key=lambda kv: (kv[1][0] - kv[1][1]) / kv[1][0]) if rad else None
        status = 'PASS'
        if mean_st > 0.10 or max_st > 1.0 or shrink > 0.20 or vol_ch > 0.10:
            status = 'FAIL'
        elif mean_st > 0.05 or max_st > 0.5 or shrink > 0.10 or vol_ch > 0.05:
            status = 'WARN'
        det = (f'giãn TB {mean_st:.1%}, giãn p99.9 {max_st:.1%} ({_tiny} cạnh tí hon loại khỏi max), mất thể tích {vol_ch:.1%} (mesh hở: chỉ mang tính chỉ báo)' +
               (f'; vùng co nhiều nhất: {worst_region[0]} {worst_region[1][0] * 1000:.0f} -> {worst_region[1][1] * 1000:.0f} mm ({shrink:.0%} co)' if worst_region else '') +
               (f'; thiếu khớp: {", ".join(r for r, _, _ in rot if r not in roles)}' if any(r not in roles for r, _, _ in rot) else ''))
        items.append(dict(id=f'stress_f{fr}', group='A', name=f'Stress pose f{fr}: {label}',
                          status=status, value=f'{mean_st:.1%} giãn TB', detail=det, clip=None, diagnosis=None))
    if verbose:
        print(f'== stress {os.path.basename(inp)}  ({len(items)} pose)')
        for it in items:
            print(f"  {it['status']:4s} {it['id']:10s} {it['value']:14s} — {it['detail'][:130]}")
    return _dump_items(items, json_path, os.path.basename(inp))


def cmd_motion(inp, json_path=None, verbose=True):
    """Đo chuyển động/tư thế/tải trọng + hoạt ảnh mở rộng (nhóm N/O/J/B của test)."""
    import rigclaude_test as T
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    R = T.Report(inp)
    T.check_motion_dyn(glb, sm, rig, R, roles, seg, dom)
    T.check_posture(glb, sm, rig, R, roles, seg, dom)
    T.check_load(glb, sm, rig, R, roles, seg, dom)
    T.check_anim_ext(glb, sm, rig, R, roles, seg, dom)
    if verbose:
        print(f'== motion {os.path.basename(inp)}  ({len(R.items)} mục N/O/J/B)')
        for g in 'NOJB':
            its = [i for i in R.items if i['group'] == g]
            if not its: continue
            bad = [i for i in its if i['status'] != 'PASS']
            print(f' [{g}] ' + (', '.join(f"{i['status']} {i['id']}={i['value']}" for i in bad) if bad else 'toàn PASS'))
    return _dump_items(R.items, json_path, os.path.basename(inp))


def cmd_bonename(inp, json_path=None, verbose=True):
    """Đo tên xương/kênh animation/bind (ext3 thật: check_struct3 S3 + check_rig3 R3)."""
    import rigclaude_test as T
    import rigclaude_test_ext3 as E3
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    R = T.Report(inp)
    E3.check_struct3(glb, rig, R)
    E3.check_rig3(glb, sm, rig, R, roles)
    if verbose:
        print(f'== bonename {os.path.basename(inp)}  ({len(R.items)} mục ext3 S3/R3)')
        for i in R.items:
            print(f"  {i['status']:4s} {i['id']:16s} {i['value']} — {i['detail'][:110]}")
    return _dump_items(R.items, json_path, os.path.basename(inp))


def cmd_loopseam(inp, json_path=None, verbose=True):
    """Đo khựng nối vòng lặp (ext3 thật: A.loop_acc — gia tốc tại điểm nối so với
    p90 của clip; >3× WARN, >8× FAIL). Chạy check_anim3 rồi lọc riêng A.loop_acc."""
    import rigclaude_test as T
    import rigclaude_test_ext3 as E3
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    R = T.Report(inp)
    E3.check_anim3(glb, sm, rig, R, roles)
    items = [i for i in R.items if i['id'] == 'A.loop_acc']
    if verbose:
        print(f'== loopseam {os.path.basename(inp)}')
        for i in items:
            print(f"  {i['status']:4s} {i['clip'] or '':22s} {i['value']:>8s} — {i['detail'][:100]}")
        if not items: print('  (không có clip loop để đo)')
    return _dump_items(items, json_path, os.path.basename(inp))


def cmd_toescrape(inp, json_path=None, verbose=True):
    """Đo mũi chân quét đất + đi khập khiễng (ext3 thật: A.toe_drag, A.limp)."""
    import rigclaude_test as T
    import rigclaude_test_ext3 as E3
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    R = T.Report(inp)
    E3.check_anim3(glb, sm, rig, R, roles)
    items = [i for i in R.items if i['id'] in ('A.toe_drag', 'A.limp')]
    if verbose:
        print(f'== toescrape {os.path.basename(inp)}')
        for i in items:
            print(f"  {i['status']:4s} {i['id']:12s} {i['clip'] or '':22s} {i['value']:>8s} — {i['detail'][:100]}")
        if not items: print('  (không có clip đi/chạy đủ xương foot+toe để đo)')
    return _dump_items(items, json_path, os.path.basename(inp))


def _find_props(glb, rig):
    """Vật cầm tay: node có mesh, không có skin, tổ tiên là 1 khớp.
    Trả [(tên, node_idx, bán_kính_bao)] — bán kính = max |đỉnh - gốc node|."""
    g = glb.g; jset = set(rig.joints)
    par = {c: i for i, n_ in enumerate(g['nodes']) for c in n_.get('children', [])}
    props = []
    for ni, nd in enumerate(g['nodes']):
        if 'mesh' not in nd or 'skin' in nd: continue
        b = par.get(ni)
        while b is not None and b not in jset: b = par.get(b)
        if b is None: continue
        r = 0.0
        for p in g['meshes'][nd['mesh']]['primitives']:
            if 'POSITION' not in p['attributes']: continue
            P = glb.acc(p['attributes']['POSITION']).astype(float)
            r = max(r, float(np.linalg.norm(P, axis=1).max()) if len(P) else 0.0)
        props.append((nd.get('name', f'node{ni}'), ni, r))
    return props


def cmd_propclear(inp, json_path=None, verbose=True):
    """Đo prop-clearance (ext2): vật cầm tay (kiếm/vật gắn xương) có cắm đất hay
    xuyên thân không. Đo thật theo từng clip @15fps: tâm prop = world của node
    gắn; đáy prop = tâm_y − bán kính bao (cắm đất nếu < 0); xuyên thân nếu
    khoảng cách tâm tới đoạn Hips→Chest < bán kính bao + bán kính thân (p98
    khoảng cách ngang của đỉnh thân khỏi trục thân ở tư thế nghỉ)."""
    import rigclaude_test as T
    glb, rig, sm, roles, seg, dom = _test_pieces(inp)
    H = sm.height
    props = _find_props(glb, rig)
    R = T.Report(inp)
    if not props:
        R.add('C2.prop_na', 'C2', 'Prop-clearance (vật cầm tay)', 'INFO', 'không có prop',
              'File không có mesh không-skin gắn vào xương (kiếm/vật cầm tay)')
        if verbose: print(f'== propclear {os.path.basename(inp)}: không có prop')
        return _dump_items(R.items, json_path, os.path.basename(inp))
    # bán kính thân ở tư thế nghỉ (như ext3 A.capsule)
    X0 = lbs(sm.P, sm.J, sm.W, rig.skin_mats({}))
    dom_arr = np.asarray(sm.dense(len(rig.joints)).argmax(1)).ravel()
    arm_roles = [roles[k] for k in roles if k.split('_')[0] in ('upperarm', 'lowerarm', 'hand', 'shoulder')]
    core = ~np.isin(dom_arr, arm_roles)
    c0 = X0[core][:, [0, 2]].mean(0)
    r_body = float(np.percentile(np.linalg.norm(X0[core][:, [0, 2]] - c0, axis=1), 98))
    hips_k = roles.get('hips'); chest_k = roles.get('chest') or roles.get('spine')
    for pn, ni, r in props:
        worst_ground = 0.0; worst_body = 0.0; wclip = ''
        for an in glb.g.get('animations', []):
            name = an.get('name', ''); dur = rig.duration(an)
            for t in np.linspace(0, dur, max(2, int(round(dur * 15)) + 1)):
                ov = rig.sample(an, t); c = {}
                pc = rig.world(ni, ov, c)[:3, 3]
                worst_ground = min(worst_ground, float(pc[1]) - r)
                if hips_k is not None and chest_k is not None:
                    a = rig.world(rig.joints[hips_k], ov, {})[:3, 3]
                    b = rig.world(rig.joints[chest_k], ov, {})[:3, 3]
                    ab = b - a; tt = float(np.clip(np.dot(pc - a, ab) / (np.dot(ab, ab) + 1e-12), 0, 1))
                    d = float(np.linalg.norm(pc - (a + tt * ab)))
                    pen = (r + r_body) - d
                    if pen > worst_body: worst_body, wclip = pen, name
        R.grade('C2.prop_ground', 'C2', f'Vật cầm tay cắm đất sâu nhất ({pn})', -worst_ground,
                0.0, 0.05, '{:.3f} m', clip=wclip,
                detail='Đáy prop dưới y=0 — kiếm cắm xuống đất khi vung (xem prop-clearance)')
        R.grade('C2.prop_body', 'C2', f'Vật cầm tay xuyên thân sâu nhất ({pn})', worst_body,
                0.0, 0.05, '{:.3f} m', clip=wclip,
                detail='Prop lấn vào thân quá bán kính thân — kiếm đâm xuyên người khi vung')
    if verbose:
        print(f'== propclear {os.path.basename(inp)}  (bán kính thân nghỉ {r_body:.3f} m)')
        for i in R.items:
            print(f"  {i['status']:4s} {i['id']:16s} {i['value']} — {i['detail'][:110]}")
    return _dump_items(R.items, json_path, os.path.basename(inp))


# ----------------------------------------------------------------------------
# DOT 2 (BAS-F1): `rootextract` — tach root motion ra root bone.
# (EL4CTEO/blender-skills bake_action.py --root-motion xy, MIT — viet lai tren GLB)
# rootmotion hien chi DO (Hips di, dich rong, troi); lenh nay SUA: Hips XZ di bao
# nhieu thi root bone nhan bay nhieu, Hips XZ ve 0 (giu Hips Y + xoay nguyen);
# clip sau do la tai cho + root bone mang chuyen dong.
# - Duong A (da co root bone tren Hips, vd boss1 'Root'): chuyen XZ sang channel
#   translation cua root (tao moi neu chua co); Hips chi giu (0, Vy, 0).
# - Duong B (khong co root, vd Mixamo Hips la joint goc): tao node 'Root' moi
#   (translation = Hips rest), reparent Hips duoi Root, them joint vao skin +
#   inverseBindMatrices, roi tach nhu duong A (root rest = T_rest).
# Ghi GLB moi bang GLB.save(); kiem parse lai ngay trong lenh.
# ----------------------------------------------------------------------------
def _sample_values_at(T_src, V_src, interp_src, T_dst):
    """Lay mau gia tri VEC3 (n,3) tai cac thoi diem T_dst (LINEAR/STEP/noi suy)."""
    T_src = np.asarray(T_src, float)
    V_src = np.asarray(V_src, float)
    if len(T_src) == 0:
        return np.zeros((len(T_dst), 3))
    if len(T_src) == 1:
        return np.repeat(V_src[:1], len(T_dst), axis=0)
    if (interp_src or 'LINEAR') == 'STEP':
        idx = np.searchsorted(T_src, T_dst, side='right') - 1
        idx = np.clip(idx, 0, len(T_src) - 1)
        return V_src[idx]
    out = np.stack([np.interp(T_dst, T_src, V_src[:, k]) for k in range(3)], axis=1)
    return out


def _set_sampler_output(glb, an, sm, values):
    """Ghi output moi cho 1 sampler. Output accessor co the DUOC CHIA SE giua nhieu
    clip (vd boss1: 4 clip dung chung accessor 11 cho Hips translation hang so) —
    set_acc truc tiep se lam hong clip khac; khi chia se thi tao accessor moi."""
    out_idx = sm['output']
    uses = 0
    for an2 in glb.g.get('animations', []):
        for s2 in an2.get('samplers', []):
            if s2.get('output') == out_idx:
                uses += 1
    if uses <= 1:
        glb.set_acc(out_idx, np.ascontiguousarray(values, dtype=np.float32))
    else:
        sm['output'] = glb.new_acc(np.ascontiguousarray(values, dtype=np.float32))


def _rootextract_apply_clip(glb, an, ai, snap, hips_node, root_node, root_base, root_rot, hips_y_offset):
    """Tach 1 clip. root_base = phan rest cua root can cong vao kenh root moi:
    duong A (root da co): toan bo root_rest (kenh animation thay the property);
    duong B (root moi tao o hinh chieu dat): (0, 0, 0) — Vx/Vz trong V da tuyet doi,
    rest Y cua Hips nam trong property Hips (0, Ty, 0). hips_y_offset = 0 (duong B
    moi: Hips giu nguyen Vy; duong A: cung giu Vy). Neu root da co kenh translation
    thi GIU chuyen dong cu cua root (lay mau ve thoi gian Hips) + cong offset XZ
    cua Hips. snap = gia tri accessor GOC (truoc khi sua) vi output accessor co the
    duoc chia se giua nhieu clip — doc glb.acc() sau khi clip truoc sua se doc nham
    gia tri moi.
    Tra ve (moved, created_root_channel, note). Hips chi sua SAU KHI root xong."""
    def _acc(si, kind):
        v = snap.get((ai, si, kind))
        if v is not None:
            return v
        s = an['samplers'][si]
        return glb.acc(s['input'] if kind == 'input' else s['output'])
    hips_ch = None
    root_ch = None
    for c in an['channels']:
        if c['target'].get('node') == hips_node and c['target']['path'] == 'translation':
            hips_ch = c
        if c['target'].get('node') == root_node and c['target']['path'] == 'translation':
            root_ch = c
    if hips_ch is None:
        return (False, False, 'khong co kenh translation Hips')
    sm = an['samplers'][hips_ch['sampler']]
    T = _acc(hips_ch['sampler'], 'input').ravel().astype(float)
    V = _acc(hips_ch['sampler'], 'output').astype(float)
    interp = sm.get('interpolation', 'LINEAR')
    if interp == 'CUBICSPLINE':
        n = len(T)
        Vc = V.reshape(n, 3, 3)
        val, tan_in, tan_out = Vc[:, 1, :].copy(), Vc[:, 0, :].copy(), Vc[:, 2, :].copy()
    else:
        val = V.copy()
        tan_in = tan_out = None
    # Root nhan XZ (quay theo root rest rotation ve parent space); Hips giu Y.
    Rr = root_rot  # 3x3
    off = np.zeros_like(val)
    off[:, 0] = val[:, 0]
    off[:, 2] = val[:, 2]
    off_rot = off @ Rr.T
    if root_ch is not None:
        # Giu chuyen dong cu cua root: lay mau ve thoi gian Hips roi cong offset.
        rsm = an['samplers'][root_ch['sampler']]
        RT = _acc(root_ch['sampler'], 'input').ravel().astype(float)
        RV = _acc(root_ch['sampler'], 'output').astype(float)
        rinterp = rsm.get('interpolation', 'LINEAR')
        if rinterp == 'CUBICSPLINE':
            RV = RV.reshape(len(RT), 3, 3)[:, 1, :]
        root_old = _sample_values_at(RT, RV, rinterp, T)
        root_val = root_old + off_rot
        root_tan_grad = np.gradient(root_old, T, axis=0) if len(T) > 1 else np.zeros_like(root_old)
    else:
        root_val = off_rot + np.array(root_base, float)
        root_tan_grad = np.zeros_like(root_val)
    hips_val = np.zeros_like(val)
    hips_val[:, 1] = val[:, 1] - hips_y_offset
    if interp == 'CUBICSPLINE':
        off_in = np.zeros_like(tan_in)
        off_in[:, 0] = tan_in[:, 0]
        off_in[:, 2] = tan_in[:, 2]
        off_out = np.zeros_like(tan_out)
        off_out[:, 0] = tan_out[:, 0]
        off_out[:, 2] = tan_out[:, 2]
        root_tan_in = root_tan_grad + off_in @ Rr.T
        root_tan_out = root_tan_grad + off_out @ Rr.T
        hips_tan_in = np.zeros_like(tan_in)
        hips_tan_in[:, 1] = tan_in[:, 1]
        hips_tan_out = np.zeros_like(tan_out)
        hips_tan_out[:, 1] = tan_out[:, 1]
        new_root = np.stack([root_tan_in, root_val, root_tan_out], axis=1).reshape(-1, 3)
        new_hips = np.stack([hips_tan_in, hips_val, hips_tan_out], axis=1).reshape(-1, 3)
    else:
        new_root, new_hips = root_val, hips_val
    # 1) Root truoc: thay kenh cu (neu co) bang kenh moi theo thoi gian Hips.
    created = False
    if root_ch is not None:
        old_si = root_ch['sampler']
        an['channels'] = [c for c in an['channels'] if c is not root_ch]
        if not any(c['sampler'] == old_si for c in an['channels']):
            # xoa sampler thua, doi lai index sampler lon hon no
            del an['samplers'][old_si]
            for c in an['channels']:
                if c['sampler'] > old_si:
                    c['sampler'] -= 1
    ns = {'input': sm['input'], 'interpolation': interp,
          'output': glb.new_acc(np.ascontiguousarray(new_root, dtype=np.float32))}
    an['samplers'].append(ns)
    an['channels'].append({'sampler': len(an['samplers']) - 1,
                           'target': {'node': root_node, 'path': 'translation'}})
    created = True
    # 2) Hips sau: chi giu Y (tru offset duong B).
    _set_sampler_output(glb, an, sm, new_hips)
    return (True, created, '')


def cmd_rootextract(inp, out, verbose=True):
    """Tach root motion (Hips XZ) ra root bone; ghi GLB moi; kiem parse lai."""
    glb = GLB(inp)
    dequantize_view(glb)
    if not glb.g.get('skins'):
        raise SystemExit('rootextract: file khong co skin — khong co skeleton de tach root motion')
    rig = Rig(glb)
    n_joints_before = len(rig.joints)  # chup truoc khi duong B append joint (rig.joints cung list obj voi sk['joints'])
    roles = map_roles(rig.names)
    hi = roles.get('hips')
    if hi is None:
        # fallback: joint dau tien co ten chua 'hip'
        for k, nm in enumerate(rig.names):
            if 'hip' in nm.lower():
                hi = k
                break
    if hi is None:
        raise SystemExit('rootextract: khong tim thay xuong Hips')
    hips_node = rig.joints[hi]
    hips_nd = glb.g['nodes'][hips_node]
    if 'matrix' in hips_nd:
        raise SystemExit('rootextract: node Hips dung matrix (khong phai TRS) — chua ho tro')
    hips_rest = list(hips_nd.get('translation', [0.0, 0.0, 0.0]))
    # root bone: to tien cao nhat cua Hips trong skin
    top = hi
    while rig.jparent[top] >= 0:
        top = rig.jparent[top]
    created_root = False
    if top != hi:
        root_node = rig.joints[top]
        root_nd = glb.g['nodes'][root_node]
        root_rest = list(root_nd.get('translation', [0.0, 0.0, 0.0]))
        root_name = rig.names[top]
        if 'matrix' in root_nd:
            raise SystemExit('rootextract: node root dung matrix (khong phai TRS) — chua ho tro')
    else:
        # Duong B: tao node Root moi lam cha cua Hips. Root dat o HINH CHIEU DAT
        # cua Hips (Tx, 0, Tz) — khong dat trung vi tri Hips (se tao xuong 0 do dai
        # Root->Hips, bi R.zero_len / GEN_R1_bone_len_zero / GEN_BAS_zero_length_bone
        # bao loi); Hips giu offset doc (0, Ty, 0). Tong rest van = T_rest.
        taken = {n.get('name') for n in glb.g['nodes']}
        root_name = 'Root' if 'Root' not in taken else 'RootMotion'
        new_idx = len(glb.g['nodes'])
        root_rest = [hips_rest[0], 0.0, hips_rest[2]]
        glb.g['nodes'].append({'name': root_name, 'translation': list(root_rest),
                               'children': [hips_node]})
        parent = rig.parent.get(hips_node)
        if parent is not None:
            pnd = glb.g['nodes'][parent]
            pnd['children'] = [c for c in pnd.get('children', []) if c != hips_node]
            pnd.setdefault('children', []).append(new_idx)
            parent_world = rig.world(parent, {}, {})
        else:
            for sc in glb.g.get('scenes', []):
                sc['nodes'] = [new_idx if c == hips_node else c for c in sc.get('nodes', [])]
            parent_world = np.eye(4)
        hips_nd['translation'] = [0.0, hips_rest[1], 0.0]
        root_node = new_idx
        # them joint vao skin (cuoi danh sach — khong doi index cu) + IBM
        sk = glb.g['skins'][0]
        sk['joints'].append(new_idx)
        if sk.get('skeleton') == hips_node:
            sk['skeleton'] = new_idx
        bind_world = parent_world @ trs(np.array(root_rest, float),
                                        np.array([0, 0, 0, 1], float),
                                        np.array([1, 1, 1], float))
        ibm_old = glb.acc(sk['inverseBindMatrices']) if sk.get('inverseBindMatrices') is not None else None
        if ibm_old is not None:
            new_row = np.linalg.inv(bind_world).reshape(-1, order='F').astype(np.float32)
            new_ibm = np.vstack([ibm_old.astype(np.float32), new_row[None, :]])
            sk['inverseBindMatrices'] = glb.new_acc(new_ibm)
        created_root = True
    # root rest rotation (3x3) — de quay XZ offset ve parent space
    root_nd = glb.g['nodes'][root_node]
    if 'rotation' in root_nd:
        root_rot = q2m(np.array(root_nd['rotation'], float))[:3, :3]
    elif 'matrix' in root_nd:
        root_rot = np.array(root_nd['matrix'], float).reshape(4, 4).T[:3, :3]
        root_rot = root_rot / (np.linalg.norm(root_rot, axis=0, keepdims=True) + 1e-12)
    else:
        root_rot = np.eye(3)
    per_clip = {}
    n_moved = n_created = 0
    # Duong B (root moi o hinh chieu dat): kenh root = (Vx, 0, Vz), Hips giu (0, Vy, 0)
    # — khong cong rest nao ca (rest da nam trong property cua 2 node).
    # Duong A (root da co): cong toan bo root_rest (kenh thay property goc).
    root_base = [0.0, 0.0, 0.0] if created_root else list(root_rest)
    hips_y_offset = 0.0
    # Snapshot gia tri accessor GOC truoc khi sua (output accessor co the duoc chia
    # se giua nhieu clip — vd boss1: 4 clip dung chung accessor 11).
    snap = {}
    for ai, an0 in enumerate(glb.g.get('animations', [])):
        for si, s0 in enumerate(an0.get('samplers', [])):
            try:
                snap[(ai, si, 'input')] = glb.acc(s0['input']).copy()
                snap[(ai, si, 'output')] = glb.acc(s0['output']).copy()
            except Exception:
                pass
    for ai, an in enumerate(glb.g.get('animations', [])):
        nm = an.get('name') or 'anim'
        moved, created, why = _rootextract_apply_clip(
            glb, an, ai, snap, hips_node, root_node, root_base, root_rot, hips_y_offset)
        per_clip[nm] = dict(moved=moved, root_channel_created=created, note=why)
        n_moved += 1 if moved else 0
        n_created += 1 if created else 0
    n = glb.save(out, 'rigclaude rootextract')
    # kiem parse lai
    g2 = GLB(out)
    dequantize_view(g2)
    rig2 = Rig(g2)
    ok = (len(g2.g.get('skins', [{}])[0].get('joints', [])) == n_joints_before + (1 if created_root else 0)
          and len(g2.g.get('animations', [])) == len(glb.g.get('animations', [])))
    if verbose:
        print(f' rootextract: {os.path.basename(inp)} -> {out} ({n} B)')
        print(f'   Hips: {rig.names[hi]} (node {hips_node}); root bone: {root_name} (node {root_node})'
              f'{" — TAO MOI" if created_root else ""}; rest Hips {np.round(hips_rest, 4).tolist()}')
        print(f'   clip: {n_moved}/{len(per_clip)} clip da tach XZ sang root, '
              f'{n_created} kenh root moi; kiem parse lai: joints {len(rig2.joints)} / '
              f'clips {len(g2.g.get("animations", []))} — {"OK" if ok else "KHONG KHOP!"}')
        for nm, d in per_clip.items():
            if not d['moved']:
                print(f'     - {nm}: khong tach ({d["note"]})')
    if not ok:
        raise SystemExit('rootextract: file xuat parse lai khong khop (joints/clips) — KHONG dung file nay')
    return dict(root=rig.names[hi], root_bone=root_name, root_node=root_node,
                created_root=created_root, clips_moved=n_moved, clips_total=len(per_clip),
                root_channels_created=n_created, per_clip=per_clip, size=n, out=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Phân tích / sửa rig / tối ưu GLB / xuất FBX')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyze', help='phân tích skin weights / animation / cấu trúc'); a.add_argument('inp'); a.add_argument('--json'); a.add_argument('--frames', type=int, default=10)

    def fixopts(p):
        p.add_argument('--mode', choices=['rebuild', 'weld'], default='rebuild')
        p.add_argument('--smooth', type=int, default=6); p.add_argument('--power', type=float, default=4.0)
        p.add_argument('--lock', action='append', default=[], help='Bone:x<a,y>b  khoá vùng vào 1 xương (vùng không xương như đuôi/áo choàng: tra toạ độ trong Blender rồi ghi điều kiện, KHÔNG tự đoán toạ độ)')
        p.add_argument('--exclude', default='root,armature,*_end,*ik*')
        p.add_argument('--weights-only', action='store_true', help='chỉ làm lại skin weights (công thức Claude Pro: mesh/UV/texture/animation giữ nguyên) — bỏ qua fix_structure + fix_animation')
        p.add_argument('--symmetrize', action='store_true', help='làm đối xứng skin weights trái/phải qua mặt phẳng X=0 (mặc định TẮT: làm đối xứng weight khiến mesh biến dạng nặng hơn khi model không thật sự đối xứng)')
        p.add_argument('--no-anim-fix', action='store_true', help='không sửa animation (IK chân, gối ngược, xuyên đất)')
        p.add_argument('--no-plant', action='store_true'); p.add_argument('--no-hinge', action='store_true')
        p.add_argument('--no-ground', action='store_true')

    def optopts(p):
        p.add_argument('--tex', type=int, default=1024, help='downscale texture về cạnh dài nhất N px (vd --tex 512); 0 = giữ nguyên kích thước')
        p.add_argument('--jpeg-q', type=int, default=85)
        p.add_argument('--no-quantize', action='store_true', help='TẮT lượng tử hoá KHR_mesh_quantization (mặc định BẬT, mục tiêu 56 -> 24 B/đỉnh; chỉ tắt khi engine đích báo lỗi đọc file đã lượng tử hoá)')
        p.add_argument('--anim-tol', type=float, default=1.0)
        p.add_argument('--drop-clip', action='append', default=[], metavar='NAME', help='bỏ clip theo đúng tên (vd --drop-clip TenClip; lặp lại được cho nhiều clip)')
    f = sub.add_parser('fix', help='sửa skin weights, cấu trúc, animation'); f.add_argument('inp'); f.add_argument('out'); fixopts(f)
    o = sub.add_parser('optimize', help='tối ưu dung lượng GLB'); o.add_argument('inp'); o.add_argument('out'); optopts(o)
    x = sub.add_parser('fbx', help='xuất FBX qua Blender nền'); x.add_argument('inp'); x.add_argument('out'); x.add_argument('--blender'); x.add_argument('--decimate', type=float, default=1.0)
    al = sub.add_parser('all', help='chạy analyze + fix + optimize + fbx'); al.add_argument('inp'); al.add_argument('outdir'); fixopts(al); optopts(al)
    al.add_argument('--blender'); al.add_argument('--decimate', type=float, default=1.0); al.add_argument('--no-fbx', action='store_true')
    al.add_argument('--skip-fix', action='store_true')
    d = sub.add_parser('diff', help='so sánh 2 GLB: xương/clip/texture/kích thước/điểm test')
    d.add_argument('a'); d.add_argument('b')
    c = sub.add_parser('clean', help='xoá node/material/texture/animation không dùng, gộp material trùng')
    c.add_argument('inp'); c.add_argument('out')
    s = sub.add_parser('split', help='tách từng clip thành 1 GLB riêng')
    s.add_argument('inp'); s.add_argument('outdir')
    m = sub.add_parser('merge', help='gộp clip từ nhiều GLB vào 1 rig (cùng skeleton)')
    m.add_argument('inputs', nargs='+'); m.add_argument('out')
    r = sub.add_parser('rename', help='đổi tên xương theo bảng Mixamo<->Humanoid')
    r.add_argument('inp'); r.add_argument('out'); r.add_argument('--map', choices=['mixamo', 'humanoid'], required=True)
    rs = sub.add_parser('rescale', help='đổi chiều cao nhân vật về đúng mét')
    rs.add_argument('inp'); rs.add_argument('out'); rs.add_argument('--height', type=float, required=True)
    rc = sub.add_parser('recenter', help='đưa gốc nhân vật về y=0 + giữa 2 chân')
    rc.add_argument('inp'); rc.add_argument('out')
    mi = sub.add_parser('mirror', help='lật animation trái<->phải, thêm clip *_Mirror')
    mi.add_argument('inp'); mi.add_argument('out')
    lo = sub.add_parser('lod', help='sinh 3 mức LOD 100%%/50%%/25%% tam giác')
    lo.add_argument('inp'); lo.add_argument('outdir')
    vf = sub.add_parser('validate-fbx', help='kiểm FBX binary nghiêm ngặt')
    vf.add_argument('inp')
    th = sub.add_parser('thumb', help='render ảnh xem trước bằng Blender nền (tư thế nghỉ + giữa mỗi clip)')
    th.add_argument('inp'); th.add_argument('outdir'); th.add_argument('--blender')
    rp = sub.add_parser('report', help='báo cáo phân tích đầy đủ (analyze + điểm test)')
    rp.add_argument('inp'); rp.add_argument('--json', nargs='?', const='DEFAULT'); rp.add_argument('--html', nargs='?', const='DEFAULT')
    lf = sub.add_parser('legfix', help='đo + gợi ý sửa chân từng clip/bên (gối/cổ chân/bàn chân)')
    lf.add_argument('inp'); lf.add_argument('--apply'); lf.add_argument('--json')
    lc = sub.add_parser('legcompare', help='so sánh chi tiết 2 chân trái/phải (1 file) hoặc 2 file')
    lc.add_argument('inp'); lc.add_argument('other', nargs='?'); lc.add_argument('--json')
    fs = sub.add_parser('footslide', help='đo trượt chân từng clip × từng bên')
    fs.add_argument('inp'); fs.add_argument('--json')
    fp = sub.add_parser('footplant', help='đo chân chạm đất / chìm / lơ lửng từng clip × từng bên')
    fp.add_argument('inp'); fp.add_argument('--json')
    ga = sub.add_parser('gait', help='đo dáng đi: sải chân, nhịp, đối xứng, hông bob')
    ga.add_argument('inp'); ga.add_argument('--json')
    sy = sub.add_parser('symmetry', help='đo đối xứng toàn thân (nghỉ + từng clip)')
    sy.add_argument('inp'); sy.add_argument('--json')
    pd = sub.add_parser('pose-diff', help='so 2 tư thế: 2 file ở nghỉ, hoặc cùng 1 clip tại 1 thời điểm')
    pd.add_argument('a'); pd.add_argument('b'); pd.add_argument('--clip'); pd.add_argument('--time', type=float, default=0.0)
    pd.add_argument('--json')
    bt = sub.add_parser('batch-test', help='chạy rigclaude_test hàng loạt nhiều file, bảng điểm so sánh')
    bt.add_argument('files', nargs='+'); bt.add_argument('--json')
    cs = sub.add_parser('clipstats', help='thống kê từng clip: hông, gối, nhấc chân, quãng chân')
    cs.add_argument('inp'); cs.add_argument('--json')
    bl = sub.add_parser('bonelen', help='đo xương co/giãn từng clip so với tư thế nghỉ')
    bl.add_argument('inp'); bl.add_argument('--json')
    af = sub.add_parser('armfix', help='đo + gợi ý sửa tay từng clip/bên (cổ tay đơ, khuỷu, vai)')
    af.add_argument('inp'); af.add_argument('--apply'); af.add_argument('--json')
    ac = sub.add_parser('armcompare', help='so sánh chi tiết 2 tay trái/phải')
    ac.add_argument('inp'); ac.add_argument('--json')
    wr = sub.add_parser('wrist', help='đo cổ tay từng clip/bên: biên độ xoắn + số key xoay Hand')
    wr.add_argument('inp'); wr.add_argument('--json')
    el = sub.add_parser('elbow', help='đo khuỷu từng clip/bên: gập max/biên độ/gập ngược/lệch ngang')
    el.add_argument('inp'); el.add_argument('--json')
    sh = sub.add_parser('shoulder', help='đo vai từng clip/bên: góc vung cánh tay + tốc độ tay')
    sh.add_argument('inp'); sh.add_argument('--json')
    jt = sub.add_parser('jointtravel', help='đo quãng di chuyển từng khớp × từng clip (khớp nào đơ/bận nhất)')
    jt.add_argument('inp'); jt.add_argument('--json')
    ip = sub.add_parser('interp', help='đo interpolation giật từng clip: pop/jerk góc lớn nhất')
    ip.add_argument('inp'); ip.add_argument('--json')
    cd_ = sub.add_parser('clipdiff', help='so 2 clip trong 1 file: lệch vị trí khớp khi chuyển clip (pop)')
    cd_.add_argument('inp'); cd_.add_argument('a', nargs='?'); cd_.add_argument('b', nargs='?')
    cd_.add_argument('--all', action='store_true'); cd_.add_argument('--json')

    sm_ = sub.add_parser('smooth', help='làm mượt interpolation: trung bình trượt key xoay, đo pop/jerk trước/sau')
    sm_.add_argument('inp'); sm_.add_argument('--apply'); sm_.add_argument('--window', type=int, default=3); sm_.add_argument('--json')
    sc = sub.add_parser('secondary', help='đo secondary motion: dư chấn tay/chân, overshoot, lag hông-ngực')
    sc.add_argument('inp'); sc.add_argument('--json')
    rt = sub.add_parser('retarget-check', help='kiểm map xương trước khi retarget (phủ chuẩn Mixamo/CMU)')
    rt.add_argument('inp'); rt.add_argument('--ref', choices=['mixamo', 'cmu'], default='mixamo'); rt.add_argument('--json')
    pf = sub.add_parser('posfix', help='phát hiện + sửa lỗi position: Hips lệch đơn vị ×100, lật ngược, chìm đất')
    pf.add_argument('inp'); pf.add_argument('--apply'); pf.add_argument('--json')
    er = sub.add_parser('export-report', help='xuất báo cáo tổng hợp nhiều file (điểm test + bảng so sánh)')
    er.add_argument('files', nargs='+'); er.add_argument('--json'); er.add_argument('--html')
    cr = sub.add_parser('compare-rig', help='so 2 rig: xương thêm/bớt, chiều cao, tư thế nghỉ, tập clip')
    cr.add_argument('a'); cr.add_argument('b'); cr.add_argument('--json')
    wm = sub.add_parser('weight-map', help='bản đồ weight theo vùng cơ thể (đỉnh chiếm ưu thế, đỉnh 0 weight)')
    wm.add_argument('inp'); wm.add_argument('--json')
    fr = sub.add_parser('fix-report', help='đề xuất sửa theo mức độ ưu tiên P0/P1/P2 (chạy rigclaude_test)')
    fr.add_argument('inp'); fr.add_argument('--json')
    lf2 = sub.add_parser('loopfix', help='đo + sửa loop discontinuity: nối frame cuối về tư thế đầu clip')
    lf2.add_argument('inp'); lf2.add_argument('--apply'); lf2.add_argument('--frames', type=int, default=5); lf2.add_argument('--json')
    kf = sub.add_parser('keyframes', help='thống kê keyframe từng clip: mật độ, key thừa, timestamp trùng')
    kf.add_argument('inp'); kf.add_argument('--json')
    rm = sub.add_parser('rootmotion', help='đo root motion từng clip: Hips đi, dịch ròng, trôi, tốc độ, bob')
    rm.add_argument('inp'); rm.add_argument('--json')
    rx = sub.add_parser('rootextract', help='tách root motion ra root bone: Hips XZ -> root, Hips chỉ giữ Y + xoay (bake_action.py --root-motion xy)')
    rx.add_argument('inp'); rx.add_argument('out'); rx.add_argument('--json')
    apen = sub.add_parser('armpen', help='đo tay xuyên thân từng clip × từng bên (mật độ đỉnh thân quanh cổ tay, cẳng tay)')
    apen.add_argument('inp'); apen.add_argument('--json')
    las = sub.add_parser('legasym', help='so sánh chi tiết chân trái vs phải (gối/cổ chân/nhấc/trượt/weight/dài xương)')
    las.add_argument('inp'); las.add_argument('--json')
    mc = sub.add_parser('meshcheck', help='kiểm mesh chi tiết: đỉnh trùng/mặt trùng/non-manifold/lỗ hở/winding/tự cắt/UV/aspect/texel')
    mc.add_argument('inp'); mc.add_argument('--json'); mc.add_argument('--no-selfx', action='store_true')
    mf = sub.add_parser('meshfix', help='sửa mesh trên BẢN SAO: hàn đỉnh trùng, xóa mặt suy biến/trùng, tính lại normal')
    mf.add_argument('inp'); mf.add_argument('out'); mf.add_argument('--json')
    mr = sub.add_parser('mesh-report', help='báo cáo mesh tổng hợp nhiều file (bảng so sánh + JSON)')
    mr.add_argument('files', nargs='+'); mr.add_argument('--json')
    mo = sub.add_parser('motion', help='đo chuyển động/tư thế/tải trọng + hoạt ảnh mở rộng (nhóm N/O/J/B)')
    mo.add_argument('inp'); mo.add_argument('--json')
    bn = sub.add_parser('bonename', help='đo tên xương/kênh animation/bind (ext3 thật: S3+R3)')
    bn.add_argument('inp'); bn.add_argument('--json')
    ls = sub.add_parser('loopseam', help='đo khựng nối vòng lặp (ext3 thật: A.loop_acc)')
    ls.add_argument('inp'); ls.add_argument('--json')
    ts = sub.add_parser('toescrape', help='đo mũi chân quét đất + đi khập khiễng (ext3 thật: A.toe_drag, A.limp)')
    ts.add_argument('inp'); ts.add_argument('--json')
    pc = sub.add_parser('propclear', help='đo prop-clearance: vật cầm tay cắm đất / xuyên thân (ext2)')
    pc.add_argument('inp'); pc.add_argument('--json')
    st = sub.add_parser('stress', help='6 pose cực đoan QA_Stress + đo biến dạng mesh (blender-skills stress_poses.py)')
    st.add_argument('inp'); st.add_argument('--json')
    fr_ = sub.add_parser('fix-rounds', help='sửa GLB theo từng vòng chuyên biệt (đo -> sửa -> đo lại -> hoàn lại nếu hồi quy)')
    fr_.add_argument('inp', nargs='?'); fr_.add_argument('out', nargs='?')
    fr_.add_argument('--list', action='store_true', help='liệt kê 14 vòng rồi thoát')
    fr_.add_argument('--rounds', help='chỉ chạy các vòng này, vd --rounds R1,R4,R5')
    fr_.add_argument('--all', action='store_true', help='chạy cả 14 vòng')
    fr_.add_argument('--include-warn', action='store_true', help='vào vòng cả khi luật mục tiêu chỉ WARN (mặc định: chỉ FAIL)')
    fr_.add_argument('--keep-regressed', default='', help='giữ vòng dù hồi quy nhẹ, vd --keep-regressed R1 (ghi rõ vào báo cáo)')
    fr_.add_argument('--fps', type=int, default=5, help='fps đo test (mặc định 5)')
    fr_.add_argument('--report', dest='report', default=None, help='ghi báo cáo JSON')
    fr_.add_argument('--json', dest='json', default=None, help='ghi báo cáo JSON (giống --report)')
    fr_.add_argument('--keep-intermediate', action='store_true', help='giữ file GLB sau từng vòng (<out>.R1.glb, ...)')
    fr_.add_argument('--dry-run', action='store_true', help='chỉ đo + báo vòng nào sẽ chạy, không sửa file')
    A = ap.parse_args(argv)
    ex = lambda s: [e.strip() for e in s.split(',') if e.strip()]
    if A.cmd == 'analyze':
        rep = analyze(GLB(A.inp), A.frames)
        if A.json: json.dump(rep, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    elif A.cmd == 'fix':
        G = GLB(A.inp); fix_weights(G, A.mode, A.smooth, A.power, A.lock, ex(A.exclude))
        if A.symmetrize: symmetrize_weights(G)
        if not A.weights_only:
            fix_structure(G)
            if not A.no_anim_fix: fix_animation(G, plant=not A.no_plant, ground=not A.no_ground, hinge=not A.no_hinge)
        G.save(A.out, 'rigclaude fix')
    elif A.cmd == 'optimize':
        G = GLB(A.inp); optimize(G, A.tex, A.jpeg_q, not A.no_quantize, A.anim_tol, drop_clips=A.drop_clip); n = G.save(A.out, 'rigclaude optimize')
        print(f' {A.inp}: {os.path.getsize(A.inp) / 1e6:.2f} MB -> {A.out}: {n / 1e6:.2f} MB')
    elif A.cmd == 'fbx':
        export_fbx(A.inp, A.out, A.blender, A.decimate)
    elif A.cmd == 'all':
        os.makedirs(A.outdir, exist_ok=True); base = os.path.splitext(os.path.basename(A.inp))[0]
        J = lambda s: os.path.join(A.outdir, base + s)
        print('[1/5] Phân tích file gốc'); rep0 = analyze(GLB(A.inp))
        src = A.inp
        if not A.skip_fix:
            print('[2/5] Sửa skin weights, cấu trúc, animation'); G = GLB(A.inp)
            fix_weights(G, A.mode, A.smooth, A.power, A.lock, ex(A.exclude))
            if A.symmetrize: symmetrize_weights(G)
            if not A.weights_only:
                fix_structure(G)
                if not A.no_anim_fix: fix_animation(G, plant=not A.no_plant, ground=not A.no_ground, hinge=not A.no_hinge)
            G.save(J('_fixed.glb'), 'rigclaude fix'); src = J('_fixed.glb')
        print('[3/5] Phân tích sau khi sửa'); rep1 = analyze(GLB(src))
        print('[4/5] Tối ưu dung lượng')
        G = GLB(src); optimize(G, A.tex, A.jpeg_q, not A.no_quantize, A.anim_tol, drop_clips=A.drop_clip); G.save(J('_opt.glb'), 'rigclaude optimize')
        json.dump({'before': rep0, 'after': rep1}, open(J('_report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        if not A.no_fbx:
            print('[5/5] Xuất FBX')
            G = GLB(src); optimize(G, A.tex, A.jpeg_q, False, A.anim_tol, verbose=False, drop_clips=A.drop_clip); G.save(J('_fbxsrc.glb'))
            try: export_fbx(J('_fbxsrc.glb'), J('.fbx'), A.blender, A.decimate)
            finally:
                if os.path.exists(J('_fbxsrc.glb')): os.remove(J('_fbxsrc.glb'))
        for s in ('_fixed.glb', '_opt.glb', '.fbx'):
            if os.path.exists(J(s)): print(f'   {J(s)}  {os.path.getsize(J(s)) / 1e6:.2f} MB')
    elif A.cmd == 'diff':
        cmd_diff(A.a, A.b)
    elif A.cmd == 'clean':
        cmd_clean(A.inp, A.out)
    elif A.cmd == 'split':
        cmd_split(A.inp, A.outdir)
    elif A.cmd == 'merge':
        if len(A.inputs) < 2:
            raise SystemExit("merge: cần ít nhất 2 file vào: merge in1.glb in2.glb ... out.glb")
        cmd_merge(A.inputs, A.out)
    elif A.cmd == 'rename':
        cmd_rename(A.inp, A.out, A.map)
    elif A.cmd == 'rescale':
        cmd_rescale(A.inp, A.out, A.height)
    elif A.cmd == 'recenter':
        cmd_recenter(A.inp, A.out)
    elif A.cmd == 'mirror':
        cmd_mirror(A.inp, A.out)
    elif A.cmd == 'lod':
        cmd_lod(A.inp, A.outdir)
    elif A.cmd == 'validate-fbx':
        cmd_validate_fbx(A.inp)
    elif A.cmd == 'thumb':
        cmd_thumb(A.inp, A.outdir, A.blender)
    elif A.cmd == 'report':
        cmd_report(A.inp, A.json, A.html)
    elif A.cmd == 'armfix':
        res = cmd_armfix(A.inp, A.apply)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'armcompare':
        res = cmd_armcompare(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'wrist':
        res = cmd_wrist(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'elbow':
        res = cmd_elbow(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'shoulder':
        res = cmd_shoulder(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'jointtravel':
        res = cmd_jointtravel(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'interp':
        res = cmd_interp(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'clipdiff':
        res = cmd_clipdiff(A.inp, A.a, A.b, A.all)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)

    elif A.cmd == 'legfix':
        res = cmd_legfix(A.inp, A.apply)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'legcompare':
        res = cmd_legcompare(A.inp, A.other)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'footslide':
        res = cmd_footslide(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'footplant':
        res = cmd_footplant(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'gait':
        res = cmd_gait(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'symmetry':
        res = cmd_symmetry(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'pose-diff':
        res = cmd_posediff(A.a, A.b, A.clip, A.time)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'batch-test':
        res = cmd_batchtest(A.files, A.json)
    elif A.cmd == 'clipstats':
        res = cmd_clipstats(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'bonelen':
        res = cmd_bonelen(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)

    elif A.cmd == 'smooth':
        res = cmd_smooth(A.inp, A.apply, A.window)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'secondary':
        res = cmd_secondary(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'retarget-check':
        res = cmd_retargetcheck(A.inp, A.ref)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'posfix':
        res = cmd_posfix(A.inp, A.apply)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'export-report':
        res = cmd_exportreport(A.files, A.json, A.html)
    elif A.cmd == 'compare-rig':
        res = cmd_comparerig(A.a, A.b)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'weight-map':
        res = cmd_weightmap(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'fix-report':
        res = cmd_fixreport(A.inp, A.json)
    elif A.cmd == 'loopfix':
        res = cmd_loopfix(A.inp, A.apply, A.frames)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'keyframes':
        res = cmd_keyframes(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'rootmotion':
        res = cmd_rootmotion(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'rootextract':
        res = cmd_rootextract(A.inp, A.out)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)

    elif A.cmd == 'armpen':
        res = cmd_armpen(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'legasym':
        res = cmd_legasym(A.inp)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)

    elif A.cmd == 'meshcheck':
        res = cmd_meshcheck(A.inp, A.json, do_selfx=not A.no_selfx)
        if A.json: json.dump(res, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'meshfix':
        res = cmd_meshfix(A.inp, A.out)
        if A.json: json.dump({k: v for k, v in res.items() if k not in ('before', 'after')}, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1); print('  JSON:', A.json)
    elif A.cmd == 'mesh-report':
        res = cmd_meshreport(A.files, A.json)
    elif A.cmd == 'motion':
        cmd_motion(A.inp, A.json)
    elif A.cmd == 'bonename':
        cmd_bonename(A.inp, A.json)
    elif A.cmd == 'loopseam':
        cmd_loopseam(A.inp, A.json)
    elif A.cmd == 'toescrape':
        cmd_toescrape(A.inp, A.json)
    elif A.cmd == 'propclear':
        cmd_propclear(A.inp, A.json)
    elif A.cmd == 'stress':
        cmd_stress(A.inp, A.json)
    elif A.cmd == 'fix-rounds':
        # Lazy import (tranh vong tron: rigclaude_fix_rounds import rigclaude).
        import rigclaude_fix_rounds as _fr
        if A.list:
            _fr.print_list()
        else:
            if not A.inp or not A.out:
                raise SystemExit('fix-rounds: cần IN.glb OUT.glb (hoặc --list)')
            _rep, _code = _fr.run_rounds(
                A.inp, A.out,
                round_ids=[r.strip() for r in A.rounds.split(',') if r.strip()] if A.rounds else None,
                all_rounds=A.all, include_warn=A.include_warn,
                keep_regressed=[r.strip() for r in A.keep_regressed.split(',') if r.strip()],
                fps=A.fps, report_path=A.report or A.json,
                keep_intermediate=A.keep_intermediate, dry_run=A.dry_run)
            raise SystemExit(_code)


if __name__ == '__main__':
    main()
