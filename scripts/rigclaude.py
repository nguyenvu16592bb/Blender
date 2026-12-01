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
                               [--exclude Root,IK_*]
  python rigclaude.py optimize in.glb out.glb [--tex 1024] [--jpeg-q 85]
                               [--no-quantize] [--anim-tol 1.0]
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

Tác giả: Claude (Anthropic) — viết cho file boss1_rigged_v2.glb và tổng quát hoá.
"""
import argparse, fnmatch, heapq, io, json, math, os, re, shutil, struct, subprocess, sys, tempfile, zlib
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



# ----------------------------------------------------------------------------
# 6b. SỬA CẤU TRÚC (lỗi validator) và SỬA ANIMATION (IK chân, gối/khuỷu ngược, xuyên đất)
# ----------------------------------------------------------------------------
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
    if verbose:
        print(f" cấu trúc: bỏ {st['dup_channels']} kênh trùng, chuẩn hoá {st['quats']} kênh xoay, "
              f"đưa {st['reparent']} mesh skin lên gốc, sửa {st['normals']} normal lật, khoá {st['bone_len']} kênh xương co giãn")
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


def fix_animation(glb, fps=30, plant=True, ground=True, hinge=True, collide=True, verbose=True, collide_passes=3):
    st = _fix_animation_pass(glb, fps, plant, ground, hinge, collide, verbose)
    for _ in range(collide_passes - 1 if collide else 0):
        s2 = _fix_animation_pass(glb, fps, False, False, False, True, False)
        st['unclip'] += s2.get('unclip', 0)
        if not s2.get('unclip'): break
    if verbose and collide: print(f"   (+ {collide_passes} lượt gỡ xuyên thân, tổng {st['unclip']} frame)")
    return st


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
                # độ lún của mesh bàn chân (mũi/gót có thể xuống dưới đất dù khớp cổ chân không)
                sink = np.zeros(n)
                if lb['fverts'] is not None:
                    fv = lb['fverts']
                    for k in range(n):
                        Xf = lbs(sm.P[fv], sm.J[fv], sm.W[fv], rig.skin_mats(ovs[k]))
                        sink[k] = max(0.0, ground0 - Xf[:, 1].min() - 0.002 * H)
                if LOCO.search(name):
                    target[:, 1] = np.maximum(C[:, 1], ry) + sink     # chỉ chặn lún (khớp + mesh bàn chân)
                    wplant[:] = (C[:, 1] < ry).astype(float) * 0      # không làm phẳng bàn chân khi chạy
                else:
                    # trọng số khoá theo độ cao gốc: 1 khi bàn chân thấp hơn ry+2.5%H, mềm dần về 0 ở ry+5%H
                    y_orig = C[:, 1] - hip_dy   # độ cao trước khi nâng thân
                    w = 1 - _smoothstep((y_orig - (ry + 0.025 * H)) / (0.025 * H))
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
            if lb['kind'] == 'arm' and collide and lb.get('avert') is not None:
                ang = np.zeros(n); axes = np.zeros((n, 3))
                for k in range(n):
                    Ms = rig.skin_mats(ovs[k]); av = lb['avert']
                    Xa = lbs(sm.P[av], sm.J[av], sm.W[av], Ms); Xt = lbs(sm.P[torso_v], sm.J[torso_v], sm.W[torso_v], Ms)
                    dist, nn = knn(Xt, Xa, 1); nn = nn.ravel(); nt = skin_n(Ms, torso_v[nn])
                    depth = -np.einsum('ij,ij->i', Xa - Xt[nn], nt); ins = (depth > 0.01 * H) & (dist.ravel() < 0.08 * H)
                    if ins.mean() <= lb['pen0'] + 0.01: continue
                    sh = A[k]; ctr = Xa[ins].mean(0); push = (nt[ins] * depth[ins, None]).mean(0)
                    pn = np.linalg.norm(push); rv = ctr - sh
                    if pn < 1e-6 or np.linalg.norm(rv) < 1e-6: continue
                    ax = np.cross(rv, push / pn)
                    if np.linalg.norm(ax) < 1e-6: continue
                    axes[k] = ax / np.linalg.norm(ax)
                    ang[k] = math.atan2(1.3 * float(np.percentile(depth[ins], 90)), np.linalg.norm(rv))
                if ang.max() > 0:
                    angs = _envelope(ang, 5, 2.5)
                    # trục quay làm mượt theo thời gian (Gauss σ=3 frame, trọng số theo góc) → đổi hướng từ từ, không giật
                    wa = axes * ang[:, None]; ks = np.exp(-0.5 * (np.arange(-9, 10) / 3.0) ** 2)
                    axs = np.stack([np.convolve(np.pad(wa[:, c], 9, mode='edge'), ks, 'valid') for c in range(3)], 1)
                    for q in range(n):
                        if angs[q] <= 0 or np.linalg.norm(axs[q]) < 1e-12: continue
                        dR = _axis_angle(axs[q], angs[q])
                        Ru_n[q] = dR @ Ru_n[q]; Rl_n[q] = dR @ Rl_n[q]; Re_n[q] = dR @ Re_n[q]
                    stats['unclip'] += int((angs > 0).sum()); changed = True
            # world → local (cha của xương trên lấy từ pose đã sửa hông)
            pu = rig.jparent[u]
            for k in range(n):
                Rpar = _ortho(Wf[k][pu]) if pu >= 0 else np.eye(3)
                new_rot.setdefault(u, [None] * n)[k] = _quat(Rpar.T @ Ru_n[k])
                new_rot.setdefault(l, [None] * n)[k] = _quat(Ru_n[k].T @ Rl_n[k])
                new_rot.setdefault(e, [None] * n)[k] = _quat(Rl_n[k].T @ Re_n[k])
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


def optimize(glb, tex=1024, jpeg_q=85, quantize=True, anim_tol=1.0, verbose=True):
    g = glb.g; stats = {}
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
    if verbose:
        b, a = stats['anim_keys']
        print(f" animation keys: {b} -> {a} | primitive lượng tử hoá: {qcount} | texture giảm {tsave / 1e3:.0f} KB")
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
def main(argv=None):
    ap = argparse.ArgumentParser(description='Phân tích / sửa rig / tối ưu GLB / xuất FBX')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyze', help='phân tích skin weights / animation / cấu trúc'); a.add_argument('inp'); a.add_argument('--json'); a.add_argument('--frames', type=int, default=10)

    def fixopts(p):
        p.add_argument('--mode', choices=['rebuild', 'weld'], default='rebuild')
        p.add_argument('--smooth', type=int, default=6); p.add_argument('--power', type=float, default=4.0)
        p.add_argument('--lock', action='append', default=[], help='Bone:x<a,y>b  khoá vùng vào 1 xương')
        p.add_argument('--exclude', default='root,armature,*_end,*ik*')
        p.add_argument('--no-anim-fix', action='store_true', help='không sửa animation (IK chân, gối ngược, xuyên đất)')
        p.add_argument('--no-plant', action='store_true'); p.add_argument('--no-hinge', action='store_true')
        p.add_argument('--no-ground', action='store_true')

    def optopts(p):
        p.add_argument('--tex', type=int, default=1024); p.add_argument('--jpeg-q', type=int, default=85)
        p.add_argument('--no-quantize', action='store_true'); p.add_argument('--anim-tol', type=float, default=1.0)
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
    A = ap.parse_args(argv)
    ex = lambda s: [e.strip() for e in s.split(',') if e.strip()]
    if A.cmd == 'analyze':
        rep = analyze(GLB(A.inp), A.frames)
        if A.json: json.dump(rep, open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    elif A.cmd == 'fix':
        G = GLB(A.inp); fix_weights(G, A.mode, A.smooth, A.power, A.lock, ex(A.exclude)); fix_structure(G)
        if not A.no_anim_fix: fix_animation(G, plant=not A.no_plant, ground=not A.no_ground, hinge=not A.no_hinge)
        G.save(A.out, 'rigclaude fix')
    elif A.cmd == 'optimize':
        G = GLB(A.inp); optimize(G, A.tex, A.jpeg_q, not A.no_quantize, A.anim_tol); n = G.save(A.out, 'rigclaude optimize')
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
            fix_weights(G, A.mode, A.smooth, A.power, A.lock, ex(A.exclude)); fix_structure(G)
            if not A.no_anim_fix: fix_animation(G, plant=not A.no_plant, ground=not A.no_ground, hinge=not A.no_hinge)
            G.save(J('_fixed.glb'), 'rigclaude fix'); src = J('_fixed.glb')
        print('[3/5] Phân tích sau khi sửa'); rep1 = analyze(GLB(src))
        print('[4/5] Tối ưu dung lượng')
        G = GLB(src); optimize(G, A.tex, A.jpeg_q, not A.no_quantize, A.anim_tol); G.save(J('_opt.glb'), 'rigclaude optimize')
        json.dump({'before': rep0, 'after': rep1}, open(J('_report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        if not A.no_fbx:
            print('[5/5] Xuất FBX')
            G = GLB(src); optimize(G, A.tex, A.jpeg_q, False, A.anim_tol, verbose=False); G.save(J('_fbxsrc.glb'))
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


if __name__ == '__main__':
    main()
