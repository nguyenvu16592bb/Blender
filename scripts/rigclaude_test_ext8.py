"""Bo test mo rong dot 4 (ext8) — NHOM IK: Control Rig thich ung (IK/FK).
12 luat GEN_IK_* (2026-12-05), chuyen the tu nhom test V9 cua Bvh
(~/workspace/Bvh/v9-ikfk-control/src/11_tests.js, ham runV9 — CHI DOC,
KHONG copy code; V10 dang chay khong duoc dung) sang phep do tren du lieu
GLB (vi tri world + goc khop lay mau theo frame).

Nguon V9 (nguong giu nguyen, khong noi long):
- IKPOLE.selfCheck (src/88_ikpole.js): giai IK 2-bone ve dich <= 1 mm;
  hieu chuan pole-angle: bang 36 buoc 10 do, goc tot nhat huu han; sai so
  pole hien tai do duoc bang mm. Hieu chuan dung TU THE MAU TONG HOP tu
  nghi (samplePoses: vung + gap + dang) va cuc CO DINH trong khung nghi
  (poleAngleToPole: axisPt + dir(goc xoay quanh truc chi) x 0,6L).
- IKFKBLEND (src/70_ikfkblend.js): snap IK<->FK <= 0,5 mm (ap goc FK da
  snap len ban sao pose IK); bake IK->FK: sai so toi da <= 0,0005 mm
  (muc tieu 0,0 mm; thuc te chi con sai so Float32) — trong pipeline song
  cua Bvh. Tren GLB voi 1 goc pole co dinh, clip hinge sach do duoc max
  ~2-3 mm (Idle, file 4 clip) nen ext8 dung nguong GLB: PASS <= 5 mm,
  WARN <= 20 mm, FAIL > 20 mm (xem GEN_IK_bake).
- FOOTLOCK.selfCheck (src/90_footlock.js): FLOOR: ha hong 80 mm -> lun
  sau FLOOR <= 1 mm; foot-lock: doi tu the (hong +100 mm X, -30 mm Y) ->
  truot chan tru <= 2 mm; bu hong 60 mm dat >= 55 mm, truot <= 2 mm.
- CONSTRAINTS (src/92_constraints.js): gioi han ngon tay that
  [MCP, PIP, DIP] = [90, 100, 80] (IKFK2 chat hon o DIP: 70);
  quy tac DIP ≈ 0,67 x PIP (Buchholz; hand_forms.json); preset tay that
  (nam dam / chuong mo / kiem chi / ho trao...).
- CTRLBONES.selfCheck (src/86_ctrlbones.js): CTRL theo vai tro, layer,
  keo CTRL ban tay toi dich <= 5 mm, keo cuc giu dau mut <= 5 mm.

THICH UNG SANG GLB (GLB khong co control rig / IK song / constraint):
- Goc pole KHONG hardcode (90 deg chan / 100 deg tay cua profile cu) va
  KHONG do trong khung world co dinh tren clip that (chuoi dich chuyen
  theo clip nen cuc world co dinh la vo nghia — do la loi cua ban ext8
  dau tien). Dung dung phuong phap V9:
  (a) HIEU CHUAN: tu the mau tong hop tu nghi (vung/gap/dang nhu V9
      samplePoses) + cuc co dinh trong khung nghi; quet 36 goc.
  (b) ON DINH / BAKE tren clip that: cuc dinh nghia trong KHUNG LOCAL
      cua khop goc (huong gap luc nghi, xoay quanh truc chi) roi VAN
      CHUYEN theo huong world cua khop goc tung frame — dung mo hinh
      control rig that (pole target gan theo rig).
- Snap: giai IK voi cuc lay tu FK tung frame (chinh xac nhat) -> sai so
  dau mut; lech chi xay ra khi dich vuot tam voi hoac xuong gian.
- Foot-lock / FLOOR do theo dinh nghia tiep xuc cua ext4 (da hieu chinh
  tren file that): khop tiep xuc UU TIEN toe (ankle cao ~12 cm nen moc
  30 mm tren ankle khong bao gio planted); nguong tiep xuc
  cth = max(30 mm, cao toe luc nghi + 15 mm); planted khi toe thap VA
  toc do < 120 mm/s. Clip tai cho (in-place) do truot trong khung HIPS,
  clip co root motion do trong khung WORLD (phan biet bang do dich
  chuyen XZ cua Hips).
- COPY/LIMIT_ROTATION do tren node GLB: scale/shear cua joint (COPY can
  rigid) va goc khop lon nhat so voi rest doi chieu bang ROM giai phau.
- Driver nam tay: do GAP TUONG DOI so voi nghi (khong phai goc tuyet
  doi giua cac dot — goc tuyet doi lan ca do cong san cua ngon cai):
  DIP_flex ≈ 0,67 x PIP_flex tren cac frame ngon gap that (PIP_flex
  > 20 do). Rig khong co xuong ngon -> INFO, khong FAIL oan.

Don vi: met, Y-up (GLB). Lay mau @30fps qua T._motion_samples (cache
chung voi cac nhom N/O/J/B). Moi luat tu xu ly loi rieng: khong do duoc
thi ghi INFO, khong giet lan chay.
"""

import math
import re

import numpy as np

try:
    import rigclaude as rc  # noqa: F401  (chi de chay trong scripts/)
except Exception:  # chay doc lap: bo qua
    rc = None

try:
    import rigclaude_test as T
except Exception:  # chay doc lap: mot so check dung T.* se bo qua
    T = None

G = 'IK'
DT = 1.0 / 30.0

# --- Chuoi 2-bone: (ten, role goc, role giua, role dau mut) ---
IK_CHAINS = [
    ('tay_L', 'upperarm_L', 'lowerarm_L', 'hand_L'),
    ('tay_R', 'upperarm_R', 'lowerarm_R', 'hand_R'),
    ('chan_L', 'upperleg_L', 'lowerleg_L', 'foot_L'),
    ('chan_R', 'upperleg_R', 'lowerleg_R', 'foot_R'),
]

# ROM giai phau (do) cho LIMIT_ROTATION — goc xoay khop lon nhat so voi rest.
IK_ROM = {
    'lowerarm': 145.0, 'lowerleg': 135.0, 'upperarm': 180.0, 'upperleg': 140.0,
    'hand': 80.0, 'foot': 70.0, 'spine': 60.0, 'chest': 50.0, 'neck': 70.0,
    'head': 60.0, 'shoulder': 120.0, 'toe': 60.0,
}

# Nguong V9 (ghi ro nguon tung cai trong tung ham; nguong hieu chuan/bake
# hieu chinh bang file that 2026-12-05 — xem docstring tung ham).
IK_TH = dict(
    snap_pass=0.5, snap_warn=2.0,        # V9 snap IK<->FK <= 0,5 mm
    bake_pass=5.0, bake_warn=20.0,       # V9 bake song <= 0,0005 mm (trong bo nho);
                                         # tren GLB voi 1 goc pole co dinh, clip hinge sach
                                         # do duoc max ~2-3 mm (Idle) nen nguong GLB:
                                         # PASS <= 5 mm, WARN <= 20 mm, FAIL > 20 mm
                                         # (hieu chinh bang file 4 clip 2026-12-05)
    pole_pass=5.0, pole_warn=20.0,       # hieu chuan pole: sai so khuyu/gối TB (mm)
    pole_stab_pass=15.0, pole_stab_warn=30.0,  # do lech goc tot nhat giua cac clip (do)
    reach_warn=1.02,   # dich vuot 1,00x la FAIL (kep xuong); 1,00-1,02 chi la sai so lay mau -> WARN
    slide_pass=2.0, slide_warn=20.0,    # V9 foot-lock truot <= 2 mm
    pen_pass=1.0, pen_warn=5.0,         # V9 FLOOR lun sau kep <= 1 mm
    dip_pass=10.0, dip_warn=20.0,       # |DIP_flex - 0,67*PIP_flex| (do)
    rom_warn=10.0, rom_fail=25.0,       # vuot ROM (do)
)

DIAG_RULES_EXT8 = [
    dict(prefix='GEN_IK_chains', rule='GEN_IK_chains',
         cause='Thieu chuoi 2-bone (tay/chan): khong du khop de lap control rig IK/FK — IKPOLE can du 4 chuoi (tay L/R, chan L/R), moi chuoi 3 khop.',
         fix='Bo sung xuong thieu vao rig (upperarm/lowerarm/hand, upperleg/lowerleg/foot) truoc khi lap control rig.',
         priority='high'),
    dict(prefix='GEN_IK_pole_calib', rule='GEN_IK_pole_calib',
         cause='Hieu chuan pole-angle: khong goc pole nao tai tao duoc vi tri khuyu/gối tren tu the mau (sai so TB > 20 mm) — chuoi co the bi gian xuong / khong phai 2-bone that, IK giai tich khong khop FK.',
         fix='Kiem tra do dai xuong co doi theo clip khong (scale/stretch); neu chuoi that su khong phai 2-bone thi dung IK lap thay vi giai tich.',
         priority='high'),
    dict(prefix='GEN_IK_pole_stability', rule='GEN_IK_pole_stability',
         cause='Goc pole tot nhat (trong khung local cua khop goc) lech nhau lon giua cac clip (> 30 do): 1 goc pole co dinh khong dung duoc cho ca file — cuc phai key theo clip hoac dung pole target dong.',
         fix='Key pole angle theo clip (hoac dung pole target dong theo khuyu/gối); khong dung 1 goc cung cho ca file.',
         priority='medium'),
    dict(prefix='GEN_IK_snap', rule='GEN_IK_snap',
         cause='Snap IK<->FK lech dau mut > 2 mm: chuyen IK->FK (hoac nguoc lai) lam dau mut nhay — pose truoc/sau snap khong khop (V9: <= 0,5 mm).',
         fix='Snap bang giai IK ve dung dich FK + lay cuc tu tu the FK (khong dung cuc mac dinh); kiem tra dich co vuot tam voi khong.',
         priority='high'),
    dict(prefix='GEN_IK_bake', rule='GEN_IK_bake',
         cause='Bake IK->FK voi 1 goc pole co dinh (van chuyen theo khop goc) lech khop giua > 20 mm: key FK bake ra khong tai tao duoc tu the IK song — xuat file se thay pose doi.',
         fix='Bake voi pole angle da hieu chuan theo chuoi (GEN_IK_pole_calib), hoac bake kem pole key theo frame; kiem tra lai bang GEN_IK_snap.',
         priority='medium'),
    dict(prefix='GEN_IK_reach', rule='GEN_IK_reach',
         cause='Dich IK vuot tam voi (dau mut xa hon L1+L2): IK phai kep/cang xuong — xuong bi gian hoac dich dat sai; dau mut that khong toi duoc dich.',
         fix='Keo dich ve trong tam voi (<= L1+L2), hoac cho phep stretch co gioi han va ghi ro ti le gian.',
         priority='medium'),
    dict(prefix='GEN_IK_foot_slide', rule='GEN_IK_foot_slide',
         cause='Chan dang planted ma truot ngang > 20 mm: thieu foot-lock — chan tru khong duoc ghim khi doi tu the (V9: <= 2 mm sau khoa).',
         fix='Chay vong khoa chan IK (Fix Round R4): ghim chan tru theo frame plant/lift, noi lai root motion.',
         priority='high'),
    dict(prefix='GEN_IK_floor_pen', rule='GEN_IK_floor_pen',
         cause='Chan chim duoi san > 5 mm: thieu FLOOR clamp — chan xuyen san khi ha hong / dap xuong (V9: lun sau FLOOR <= 1 mm).',
         fix='Bat FLOOR clamp (kep Y chan >= san) hoac nang hong/root o frame chim; kiem tra san suy luan co dung khong.',
         priority='high'),
    dict(prefix='GEN_IK_copy_rot', rule='GEN_IK_copy_rot',
         cause='Xuong khop co scale/shear: COPY_ROTATION gia dinh rigid — scale tren joint lam constraint copy xoay sai huong / bien dang mesh.',
         fix='Xoa scale tren joint (ve 1,1,1), chi de scale o node mesh; neu can scale that thi dung constraint rieng, khong dung COPY_ROTATION.',
         priority='medium'),
    dict(prefix='GEN_IK_limit_rot', rule='GEN_IK_limit_rot',
         cause='Khop vuot ROM giai phau (> 25 do): xoay khop vuot gioi han tu nhien — key loi hoac retarget sai ti le; LIMIT_ROTATION se kep dot ngot gay pop.',
         fix='Kep goc khop ve trong ROM truoc khi gan LIMIT_ROTATION; kiem tra key goc lon co phai loi retarget khong.',
         priority='medium'),
    dict(prefix='GEN_IK_finger_driver', rule='GEN_IK_finger_driver',
         cause='Driver nam tay sai ti le that: |DIP_flex - 0,67 x PIP_flex| > 20 do — ngon gap khong theo quy tac giai phau (Buchholz), tay nam trong gia / khong tu nhien.',
         fix='Sua driver ngon: DIP = min(DIP_goc, 0,67 x PIP) (nhu CONSTRAINTS.ep quy tac); doi chieu preset tay that (nam dam/chuong/kiem chi).',
         priority='medium'),
    dict(prefix='GEN_IK_summary', rule='GEN_IK_summary',
         cause='Diem tong hop nhom IK thap (< 40/100): nhieu luat control-rig khong dat — rig chua san sang lap IK/FK (xem tung luat GEN_IK_* ben tren).',
         fix='Sua theo tung luat GEN_IK_* co diem thap nhat truoc (uu tien pole_calib / snap / foot_slide / floor_pen).',
         priority='medium'),
]


def _unit(v):
    v = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v


def _angle_between(a, b):
    a = _unit(a); b = _unit(b)
    return math.degrees(math.acos(float(np.clip(np.dot(a, b), -1, 1))))


def _rot_axis(ax, deg):
    """Ma tran xoay 3x3 quanh truc don vi ax (Rodrigues)."""
    ax = _unit(ax)
    th = math.radians(deg)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) * math.cos(th) + (1 - math.cos(th)) * np.outer(ax, ax) + math.sin(th) * K


def _solve_two_bone(root, target, L1, L2, pole_dir):
    """Giai tich IK 2-bone: tra (mid, end). End = target neu trong tam voi,
    neu khong thi kep ve L1+L2 theo huong target (IK that cung kep vay)."""
    root = np.asarray(root, float); target = np.asarray(target, float)
    axis = target - root
    d = float(np.linalg.norm(axis))
    d_cl = min(max(d, 1e-6), L1 + L2 - 1e-6)
    a = axis / d if d > 1e-12 else np.array([0.0, 1.0, 0.0])
    cos_a = float(np.clip((L1 * L1 + d_cl * d_cl - L2 * L2) / (2 * L1 * d_cl), -1.0, 1.0))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p = np.asarray(pole_dir, float) - a * float(np.dot(pole_dir, a))
    pn = float(np.linalg.norm(p))
    if pn < 1e-6:  # cuc thang truc chuoi: chon truc phu bat ky vuong goc
        tmp = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        p = _unit(tmp - a * float(np.dot(tmp, a)))
    else:
        p = p / pn
    mid = root + a * (L1 * cos_a) + p * (L1 * sin_a)
    end = root + a * d_cl
    return mid, end


def _stack_pos(d):
    """pos trong _motion_samples la dict {k: (n,3)} — xep thanh array
    (n, nJ, 3) theo thu tu joint (k = 0..nJ-1). Chu y axis=1: stack mac
    dinh cho (nJ, n, 3) la sai truc."""
    return np.stack([d['pos'][k] for k in sorted(d['pos'].keys())], axis=1)


def _sample_frames(n, cap=12):
    """Chi so frame lay mau deu, toi da `cap` frame/clip (gioi han thoi gian)."""
    if n <= cap:
        return list(range(n))
    return sorted(set(int(round(i * (n - 1) / (cap - 1))) for i in range(cap)))


def _rest_world(rig):
    """Vi tri world luc nghi: ov rong = dung rotation/translation goc cua node."""
    Wm = T.joint_world(rig, {})
    return Wm[:, :3, 3].copy()


def _clip_floor(P):
    """San suy luan cua 1 clip: phan vi 10% cac diem thap nhat (giong ext7
    ph_floor_p10 / ext4 _clip_floor). P: (n, nJ, 3) vi tri world."""
    lows = P[:, :, 1].min(axis=1)
    return float(np.percentile(lows, 10))


# ---------------------------------------------------------------------------
# Khung nghi cua chuoi + tu the mau tong hop (theo V9 IKPOLE)
# ---------------------------------------------------------------------------

def _chain_frames(rig, roles, rest_pos, rest_mats):
    """Khung nghi tung chuoi: truc u, huong gap d, truc ban le h, diem truc
    axisPt, do dai L1/L2, ma tran xoay world cua khop goc luc nghi (R0).
    Huong gap mac dinh = lech khop giua khoi truc; neu chuoi thang (< 2% L,
    vd chan) thi lay huong truoc/sau theo huong mat (toe - foot): chan gap
    ve truoc, tay gap ve sau (quy uoc giai phau, nhu V9 bend front/back)."""
    toe_dir = None
    if 'toe_L' in roles and 'foot_L' in roles:
        v = rest_pos[roles['toe_L']] - rest_pos[roles['foot_L']]
        v[1] = 0.0
        if np.linalg.norm(v) > 1e-6:
            toe_dir = _unit(v)
    if toe_dir is None:
        toe_dir = np.array([0.0, 0.0, 1.0])  # Mixamo GLB: nhan vat nhin +Z
    out = {}
    for name, rr, rm, re_ in IK_CHAINS:
        if rr not in roles or rm not in roles or re_ not in roles:
            continue
        kr, km, ke = roles[rr], roles[rm], roles[re_]
        root, mid, end = rest_pos[kr], rest_pos[km], rest_pos[ke]
        L1 = float(np.linalg.norm(mid - root)); L2 = float(np.linalg.norm(end - mid))
        if L1 < 1e-6 or L2 < 1e-6:
            continue
        L = L1 + L2
        u = _unit(end - root)
        d = (mid - root) - u * float(np.dot(mid - root, u))
        if float(np.linalg.norm(d)) < 0.02 * L:
            d = toe_dir.copy() if name.startswith('chan') else -toe_dir.copy()
        d = _unit(d)
        h = _unit(np.cross(u, d))
        axisPt = root + u * float(np.dot(mid - root, u))
        out[name] = dict(root=kr, mid=km, end=ke, L1=L1, L2=L2, L=L,
                         u=u, d=d, h=h, axisPt=axisPt,
                         root_p=root, mid_p=mid, end_p=end,
                         R0=np.array(rest_mats[kr][:3, :3], float))
    return out


def _rotated_ov(rig, ov, k_ord, ax, deg):
    """Xoay khop (theo thu tu joint) quanh truc WORLD ax di qua vi tri world
    hien tai cua no, goc deg. Tra ov moi (chi them/sua rotation local cua
    khop do, dang quaternion [x,y,z,w]). Cac khop con dich theo nho
    joint_world tinh lai tu ov."""
    ov = dict(ov)
    W = T.joint_world(rig, ov)
    node = rig.joints[k_ord]
    pos = W[k_ord][:3, 3].copy()
    R = _rot_axis(ax, deg)
    Wk = np.eye(4); Wk[:3, :3] = W[k_ord][:3, :3]; Wk[:3, 3] = pos
    Tp = np.eye(4); Tp[:3, 3] = pos
    Tn = np.eye(4); Tn[:3, 3] = -pos
    Tr = np.eye(4); Tr[:3, :3] = R
    Wk_new = Tp @ Tr @ Tn @ Wk
    parent_node = rig.parent.get(node)
    if parent_node is None:
        Wpar = np.eye(4)
    else:
        Wpar = rig.world(parent_node, ov, {})
    L_new = np.linalg.inv(Wpar) @ Wk_new
    q = T.mat2quat(L_new[:3, :3])
    q = q / (np.linalg.norm(q) + 1e-12)
    ov[node] = {'rotation': [float(x) for x in q]}
    return ov


def _synth_poses(rig, name, ch):
    """Tu the mau tong hop tu nghi (giong V9 samplePoses).
    Tay: vung [-30, 0, 45], gap [0, 30, 60, 90, 120]; chan: vung [-20, 0, 30],
    gap [0, 30, 60, 90]; them dang +/-20 voi gap 60. Xoay khop goc quanh
    truc ban le (vung), quanh huong mat (dang); gap khop giua quanh truc
    ban le (am)."""
    is_leg = name.startswith('chan')
    bends = [0, 30, 60, 90] if is_leg else [0, 30, 60, 90, 120]
    swings = [-20, 0, 30] if is_leg else [-30, 0, 45]
    # truc dang = huong mat cua nhan vat: huong gap cua chan (~ truoc),
    # nguoc huong gap cua tay (tay gap ve sau).
    front = ch['d'] if is_leg else -ch['d']
    out = []
    for swing in swings:
        for bend in bends:
            ov = {}
            if swing:
                ov = _rotated_ov(rig, ov, ch['root'], ch['h'], swing)
            if bend:
                ov = _rotated_ov(rig, ov, ch['mid'], ch['h'], -bend)
            W = T.joint_world(rig, ov)
            out.append((W[ch['root']][:3, 3].copy(),
                        W[ch['mid']][:3, 3].copy(),
                        W[ch['end']][:3, 3].copy()))
    for side in (20, -20):
        ov = {}
        ov = _rotated_ov(rig, ov, ch['root'], front, side)
        ov = _rotated_ov(rig, ov, ch['mid'], ch['h'], -60)
        W = T.joint_world(rig, ov)
        out.append((W[ch['root']][:3, 3].copy(),
                    W[ch['mid']][:3, 3].copy(),
                    W[ch['end']][:3, 3].copy()))
    return out


def _pole_pos_rest(ch, deg):
    """Vi tri cuc co dinh trong khung nghi (V9 poleAngleToPole):
    axisPt + dir(goc xoay quanh truc chi) x 0,6L."""
    th = math.radians(deg)
    direction = ch['d'] * math.cos(th) + np.cross(ch['u'], ch['d']) * math.sin(th)
    return ch['axisPt'] + direction * (ch['L'] * 0.6)


def _pole_dir_from_pos(root, end, pole_pos):
    """Huong cuc cho giai IK: tu diem gan nhat tren truc root->end toi
    vi tri cuc (nhu POSE.twoBone cua V9)."""
    a = _unit(end - root)
    closest = root + a * float(np.dot(pole_pos - root, a))
    v = pole_pos - closest
    return _unit(v) if np.linalg.norm(v) > 1e-9 else None


def _pole_calibrate_synth(rig, chains):
    """Hieu chuan goc pole tung chuoi tren tu the mau tong hop (V9
    calibratePoleAngle): quet 36 goc, sai so TB khuyu/gối so voi FK mau.
    Tra {ten: (best_deg, mean_err_mm, max_err_mm, n_angles_ok)}."""
    out = {}
    for name, ch in chains.items():
        samples = _synth_poses(rig, name, ch)
        errs = {}
        for deg in range(0, 360, 10):
            pp = _pole_pos_rest(ch, deg)
            tot, mx, cnt = 0.0, 0.0, 0
            for root, mid, end in samples:
                pd = _pole_dir_from_pos(root, end, pp)
                if pd is None:
                    continue
                m2, _e2 = _solve_two_bone(root, end, ch['L1'], ch['L2'], pd)
                e = float(np.linalg.norm(m2 - mid)) * 1000
                tot += e; mx = max(mx, e); cnt += 1
            if cnt:
                errs[deg] = (tot / cnt, mx)
        if errs:
            best = min(errs, key=lambda a: (errs[a][0], errs[a][1]))
            out[name] = (best, errs[best][0], errs[best][1], len(errs))
    return out


def _transported_frames(glb, rig, roles, ms, ch):
    """Frame lay mau cua 1 chuoi tren clip that: (root, mid, end, R_root)
    voi R_root la ma tran xoay world cua khop goc tung frame — dung de van
    chuyen cuc local theo khop goc."""
    frames = []  # (clip, root, mid, end, R_root)
    for cn, d in ms.items():
        an = next((a for a in glb.g.get('animations', []) if (a.get('name') or 'anim') == cn), None)
        if an is None:
            continue
        dur = rig.duration(an)
        for fi in _sample_frames(d['n']):
            t = fi * dur / max(1, d['n'] - 1) if d['n'] > 1 else 0.0
            ov = rig.sample(an, t)
            W = T.joint_world(rig, ov)
            frames.append((cn, W[ch['root']][:3, 3].copy(),
                           W[ch['mid']][:3, 3].copy(),
                           W[ch['end']][:3, 3].copy(),
                           np.array(W[ch['root']][:3, :3], float)))
    return frames


def _local_pole_dir(ch, deg):
    """Huong cuc trong khung LOCAL cua khop goc: huong gap luc nghi (d),
    xoay quanh truc chi (u) — ca hai doi ve local bang R0."""
    d_loc = ch['R0'].T @ ch['d']
    u_loc = ch['R0'].T @ ch['u']
    th = math.radians(deg)
    v = np.cross(u_loc, d_loc)
    return _unit(d_loc * math.cos(th) + v * math.sin(th))


def _scan_local_angles(ch, frames):
    """Quet 36 goc pole local tren cac frame cho truoc. Tra {deg: mean_err_mm}."""
    errs = {}
    for deg in range(0, 360, 10):
        pd_loc = _local_pole_dir(ch, deg)
        tot, cnt = 0.0, 0
        for _cn, root, mid, end, Rr in frames:
            pd = _unit(Rr @ pd_loc)
            m2, _e2 = _solve_two_bone(root, end, ch['L1'], ch['L2'], pd)
            tot += float(np.linalg.norm(m2 - mid)) * 1000
            cnt += 1
        if cnt:
            errs[deg] = tot / cnt
    return errs


# ---------------------------------------------------------------------------
# Cac luat GEN_IK_*
# ---------------------------------------------------------------------------

def _check_chains(R, chains):
    missing = [c[0] for c in IK_CHAINS if c[0] not in chains]
    n = len(chains)
    det = '; '.join(f"{k}: L1={v['L1'] * 1000:.0f} mm, L2={v['L2'] * 1000:.0f} mm"
                    for k, v in chains.items())
    if missing:
        det += ' — thiếu chuỗi: ' + ', '.join(missing)
    R.grade('GEN_IK_chains', G, 'Du 4 chuoi 2-bone (tay L/R, chan L/R)', n,
            4, 2, '{:.0f}', detail=det or 'không có chuỗi nào', higher_bad=False)


def _check_pole_calib(R, chains, calib):
    if not chains:
        R.add('GEN_IK_pole_calib', G, 'Hieu chuan goc pole (quet 36 goc)', 'INFO',
              'không đo được', 'không có chuỗi 2-bone để hiệu chuẩn')
        return
    if not calib:
        R.add('GEN_IK_pole_calib', G, 'Hieu chuan goc pole (quet 36 goc)', 'INFO',
              'không đo được', 'không tính được bảng hiệu chuẩn (chuỗi thẳng lúc nghỉ?)')
        return
    worst = max(v[1] for v in calib.values())
    wname = max(calib, key=lambda k: calib[k][1])
    det = '; '.join(f"{k}: goc tot {v[0]}° (sai so TB {v[1]:.1f} mm, max {v[2]:.1f} mm, bang {v[3]}/36)"
                    for k, v in calib.items())
    det += (' — goc pole do duoc theo tung chuoi tren tu the mau tong hop, '
            'KHONG hardcode 90°/100° (V9 IKPOLE.calibratePoleAngle, buoc 10°)')
    R.grade('GEN_IK_pole_calib', G, 'Hieu chuan goc pole (quet 36 goc)', worst,
            IK_TH['pole_pass'], IK_TH['pole_warn'], '{:.1f} mm',
            detail=f'te nhat {wname}: {det}', higher_bad=True)


def _check_pole_stability_bake(R, chains, ms, glb, rig, roles):
    """On dinh goc pole + bake tren clip that, dung cuc local van chuyen
    theo khop goc. Can >= 2 clip moi do duoc do on dinh; bake do duoc ca
    khi chi co 1 clip."""
    if not chains:
        for rid, nm in (('GEN_IK_pole_stability', 'On dinh goc pole giua cac clip'),
                        ('GEN_IK_bake', 'Bake IK->FK (khop giua, goc pole co dinh)')):
            R.add(rid, G, nm, 'INFO', 'không đo được', 'không có chuỗi 2-bone')
        return
    per_chain_frames = {}
    for name, ch in chains.items():
        per_chain_frames[name] = _transported_frames(glb, rig, roles, ms, ch)
    # --- On dinh: goc tot nhat (local) tung clip ---
    if len(ms) >= 2:
        worst_spread, wname, wdet = 0.0, '', ''
        for name, ch in chains.items():
            frames = per_chain_frames[name]
            clips = sorted(set(f[0] for f in frames))
            per_clip = []
            for cn in clips:
                cf = [f for f in frames if f[0] == cn]
                errs = _scan_local_angles(ch, cf)
                if errs:
                    per_clip.append(min(errs, key=errs.get))
            if len(per_clip) >= 2:
                angs = sorted(per_clip)
                gaps = [angs[i + 1] - angs[i] for i in range(len(angs) - 1)]
                gaps.append(angs[0] + 360 - angs[-1])
                spread = 360 - max(gaps)
                if spread > worst_spread:
                    worst_spread, wname = spread, name
                    wdet = f"{name}: goc tot theo clip {per_clip} (do lech tron {spread:.0f}°)"
        if wname:
            R.grade('GEN_IK_pole_stability', G, 'On dinh goc pole giua cac clip', worst_spread,
                    IK_TH['pole_stab_pass'], IK_TH['pole_stab_warn'], '{:.0f}°',
                    detail=wdet + ' — goc pole do trong khung local cua khop goc; 1 góc cố định chỉ dùng được khi lệch < 15°')
        else:
            R.add('GEN_IK_pole_stability', G, 'On dinh goc pole giua cac clip', 'INFO',
                  'không đo được', 'không đủ clip có dữ liệu hiệu chuẩn')
    else:
        R.add('GEN_IK_pole_stability', G, 'On dinh goc pole giua cac clip', 'INFO',
              'không đo được', 'cần >= 2 clip mới đo được độ lệch góc tốt nhất giữa các clip')
    # --- Bake: goc tot nhat gop (tat ca clip) -> sai so khop giua lon nhat ---
    worst_bake, bake_ex = 0.0, ''
    for name, ch in chains.items():
        frames = per_chain_frames[name]
        if not frames:
            continue
        errs = _scan_local_angles(ch, frames)
        if not errs:
            continue
        best = min(errs, key=errs.get)
        pd_loc = _local_pole_dir(ch, best)
        for cn, root, mid, end, Rr in frames:
            pd = _unit(Rr @ pd_loc)
            m2, _e = _solve_two_bone(root, end, ch['L1'], ch['L2'], pd)
            e = float(np.linalg.norm(m2 - mid)) * 1000
            if e > worst_bake:
                worst_bake, bake_ex = e, f'{name} clip {cn} (goc pole local {best}°)'
    R.grade('GEN_IK_bake', G, 'Bake IK->FK (khop giua, goc pole co dinh)', worst_bake,
            IK_TH['bake_pass'], IK_TH['bake_warn'], '{:.2f} mm',
            detail=(f'te nhat {bake_ex} — V9 bake song muc tieu <= 0,0005 mm trong bo nho; '
                    f'tren GLB voi 1 goc pole co dinh, clip hinge sach do duoc max ~2-3 mm '
                    f'(Idle) nen nguong GLB: PASS <= 5 mm, WARN <= 20 mm'))


def _check_snap_reach(R, chains, ms):
    """Snap: giai IK voi cuc lay tu FK tung frame -> sai so dau mut (lehen
    chi khi dich vuot tam voi hoac xuong gian). Reach: dich xa nhat so voi
    L1+L2."""
    if not chains:
        for rid, nm in (('GEN_IK_snap', 'Snap IK<->FK (dau mut <= 0,5 mm)'),
                        ('GEN_IK_reach', 'Dich trong tam voi (<= L1+L2)')):
            R.add(rid, G, nm, 'INFO', 'không đo được', 'không có chuỗi 2-bone')
        return
    worst_snap, worst_reach = 0.0, 0.0
    snap_ex, reach_ex = '', ''
    for name, ch in chains.items():
        for cn, d in ms.items():
            P = _stack_pos(d)
            for fi in _sample_frames(d['n']):
                root, mid, end = P[fi, ch['root']], P[fi, ch['mid']], P[fi, ch['end']]
                axis = _unit(end - root)
                pd_fk = mid - root - axis * float(np.dot(mid - root, axis))
                if float(np.linalg.norm(pd_fk)) < 1e-9:
                    continue
                _m, e2 = _solve_two_bone(root, end, ch['L1'], ch['L2'], _unit(pd_fk))
                err = float(np.linalg.norm(e2 - end)) * 1000
                if err > worst_snap:
                    worst_snap, snap_ex = err, f'{name} clip {cn} f{fi}'
                dd = float(np.linalg.norm(end - root)) / (ch['L1'] + ch['L2'])
                if dd > worst_reach:
                    worst_reach, reach_ex = dd, f'{name} clip {cn} f{fi}'
    R.grade('GEN_IK_snap', G, 'Snap IK<->FK (dau mut <= 0,5 mm)', worst_snap,
            IK_TH['snap_pass'], IK_TH['snap_warn'], '{:.2f} mm',
            detail=f'te nhat {snap_ex} — V9 IKFKBLEND: snap <= 0,5 mm')
    R.grade('GEN_IK_reach', G, 'Dich trong tam voi (<= L1+L2)', worst_reach,
            1.0, IK_TH['reach_warn'], '{:.3f}×',
            detail=f'te nhat {reach_ex} — dich vuot 1,00× la IK phai kep/cang xuong')


def _foot_keys(roles):
    """Khop tiep xuc dat moi ben: UU TIEN toe (ToeBase, y ~1 cm) vi ankle
    (Foot) o Mixamo cao ~12-13 cm — dung ankle lam moc 30 mm thi chan
    khong bao gio 'planted' (giong ext4 _foot_keys)."""
    out = []
    for side in ('L', 'R'):
        toe = roles.get(f'toe_{side}')
        foot = roles.get(f'foot_{side}')
        if toe is not None:
            out.append((side, toe))
        elif foot is not None:
            out.append((side, foot))
    return out


def _check_foot(R, rig, roles, ms, rest_pos):
    """Foot-lock (truot chan planted) + FLOOR (chim san) — dinh nghia tiep
    xuc cua ext4: cth = max(30 mm, cao khop tiep xuc luc nghi + 15 mm);
    planted khi toe thap VA toc do < 120 mm/s. Clip tai cho do truot trong
    khung HIPS, clip co root motion do trong khung WORLD."""
    feet = _foot_keys(roles)
    if not feet:
        for rid, nm in (('GEN_IK_foot_slide', 'Foot-lock: truot chan planted <= 2 mm'),
                        ('GEN_IK_floor_pen', 'FLOOR: chan chim duoi san <= 1 mm')):
            R.add(rid, G, nm, 'INFO', 'không đo được', 'không có khớp bàn chân/ngón chân')
        return
    # nguong tiep xuc theo ben (ext4 _contact_thresholds)
    cth = {}
    for s, ji in feet:
        ry = float(rest_pos[ji][1])
        cth[s] = (max(0.03, ry + 0.015), ry)
    hips_k = roles.get('hips')
    worst_slide, worst_pen = 0.0, 0.0
    slide_ex, pen_ex = '', ''
    n_planted_clips = 0
    for cn, d in ms.items():
        P = _stack_pos(d)
        n = d['n']
        if n < 2:
            continue
        floor = _clip_floor(P)
        # root motion? do dich chuyen XZ lon nhat cua Hips so voi frame dau
        root_motion = False
        if hips_k is not None:
            hips_xz = P[:, hips_k, :][:, [0, 2]]
            disp = float(np.max(np.linalg.norm(hips_xz - hips_xz[0], axis=1)))
            root_motion = disp > 0.2
        clip_planted = False
        for s, fk in feet:
            Fp = P[:, fk, :].copy()
            if not root_motion and hips_k is not None:
                # clip tai cho: truot do tuong doi Hips (khung local)
                Fp[:, [0, 2]] = Fp[:, [0, 2]] - P[:, hips_k, :][:, [0, 2]]
            V = np.gradient(Fp, DT, axis=0)
            hsp = np.linalg.norm(V[:, [0, 2]], axis=1)
            tsp = np.linalg.norm(V, axis=1)
            c0, ry = cth[s]
            planted = ((Fp[:, 1] < floor + c0) | (Fp[:, 1] < ry + 0.02)) & (tsp < 0.12)
            if planted.sum() >= 2:
                clip_planted = True
            slide = 0.0
            for i in range(1, n):
                if planted[i] and planted[i - 1]:
                    slide += float(np.linalg.norm(Fp[i, [0, 2]] - Fp[i - 1, [0, 2]])) * 1000
            if slide > worst_slide:
                worst_slide, slide_ex = slide, f'clip {cn} chan {s} ({"world" if root_motion else "hips"})'
            pen = float((floor - Fp[:, 1].min()) * 1000)
            if pen > worst_pen:
                worst_pen, pen_ex = pen, f'clip {cn} chan {s} (san {floor:.3f} m)'
        if clip_planted:
            n_planted_clips += 1
    if n_planted_clips == 0:
        R.add('GEN_IK_foot_slide', G, 'Foot-lock: truot chan planted <= 2 mm', 'INFO',
              'không có frame planted',
              'khong clip nao co chan planted >= 2 frame lien tuc (chan khong dung yen luc nao) — khong do duoc truot, xem GEN_AS_contact_def (ext4)')
    else:
        R.grade('GEN_IK_foot_slide', G, 'Foot-lock: truot chan planted <= 2 mm', worst_slide,
                IK_TH['slide_pass'], IK_TH['slide_warn'], '{:.1f} mm',
                detail=f'te nhat {slide_ex} — V9 FOOTLOCK: truot <= 2 mm sau khoa; FAIL = can vong khoa chan IK (R4)')
    R.grade('GEN_IK_floor_pen', G, 'FLOOR: chan chim duoi san <= 1 mm', worst_pen,
            IK_TH['pen_pass'], IK_TH['pen_warn'], '{:.1f} mm',
            detail=f'te nhat {pen_ex} — V9 FLOOR: lun sau kep <= 1 mm')


def _check_copy_rot(glb, rig, R):
    """COPY_ROTATION can rigid: joint khong duoc scale/shear. Kiem tra node
    joint: scale gan (1,1,1); neu dung 'matrix' thi 3 cot phai truc chuan."""
    bad = []
    for k, j in enumerate(rig.joints):
        n = glb.g['nodes'][j]
        if 'matrix' in n:
            M = np.array(n['matrix'], float).reshape(4, 4).T
            cols = [np.linalg.norm(M[:3, i]) for i in range(3)]
            dots = [abs(float(np.dot(M[:3, i], M[:3, j2]))) for i, j2 in ((0, 1), (0, 2), (1, 2))]
            if max(abs(c - 1.0) for c in cols) > 1e-3 or max(dots) > 1e-3:
                bad.append(rig.names[k])
        else:
            s = np.array(n.get('scale', [1, 1, 1]), float)
            if np.max(np.abs(s - 1.0)) > 1e-3:
                bad.append(f"{rig.names[k]} (scale {s[0]:.3f},{s[1]:.3f},{s[2]:.3f})")
    R.grade('GEN_IK_copy_rot', G, 'COPY_ROTATION: joint khong scale/shear', len(bad),
            0, 3, '{:.0f} khop',
            detail=('; '.join(bad[:5]) if bad else 'mọi joint đều rigid (scale = 1, không shear)'),
            higher_bad=True)


def _check_limit_rot(R, roles, ms):
    """LIMIT_ROTATION: goc khop lon nhat so voi rest doi chieu ROM giai phau.
    PASS: vuot <= 10 do (sai so lay mau); WARN <= 25 do; FAIL > 25 do."""
    worst, ex = -1e9, ''
    for _cn, d in ms.items():
        for role, rom in IK_ROM.items():
            for key in (role, f'{role}_L', f'{role}_R'):
                k = roles.get(key)
                if k is None or k not in d['angs']:
                    continue
                m = float(np.max(d['angs'][k])) if len(d['angs'][k]) else 0.0
                if m - rom > worst:
                    worst, ex = m - rom, f'{key} clip {_cn}: {m:.0f}° (ROM {rom:.0f}°)'
    if worst < -1e8:
        R.add('GEN_IK_limit_rot', G, 'LIMIT_ROTATION: khop trong ROM giai phau', 'INFO',
              'không đo được', 'không khớp nào có vai trò trong bảng ROM')
        return
    R.grade('GEN_IK_limit_rot', G, 'LIMIT_ROTATION: khop trong ROM giai phau', worst,
            IK_TH['rom_warn'], IK_TH['rom_fail'], '{:+.0f}°',
            detail=f'te nhat {ex}')


_FINGER_RE = re.compile(r'^(left|right)hand(thumb|index|middle|ring|pinky)(\d)$')


def _finger_joints(rig):
    """Map (side, finger) -> [joint idx seg1..seg4] theo ten xuong.
    Ten vd: mixamorig:LeftHandIndex1..4 (da bo prefix + viet thuong)."""
    out = {}
    for k, nm in enumerate(rig.names):
        n = nm.lower().replace('mixamorig:', '').replace('_', '').replace('-', '').replace(' ', '')
        m = _FINGER_RE.match(n)
        if not m:
            continue
        side = 'L' if m.group(1) == 'left' else 'R'
        seg = int(m.group(3))
        out.setdefault((side, m.group(2)), {})[seg] = k
    return {k: [v[i] for i in sorted(v)] for k, v in out.items() if len(v) >= 3}


def _seg_angle(Pf, a, b, c):
    """Goc (do) tai b cua 3 diem a-b-c trong 1 frame (Pf: (nJ,3))."""
    v1 = Pf[a] - Pf[b]; v2 = Pf[c] - Pf[b]
    n1 = float(np.linalg.norm(v1)); n2 = float(np.linalg.norm(v2))
    if n1 < 1e-12 or n2 < 1e-12:
        return None
    return math.degrees(math.acos(float(np.clip(np.dot(v1, v2) / (n1 * n2), -1, 1))))


def _check_finger_driver(R, rig, ms, rest_pos):
    """Driver nam tay: DIP_flex ≈ 0,67 x PIP_flex tren frame ngon gap that
    (PIP_flex > 20 do). GAP DO TUONG DOI SO VOI NGHI (khong phai goc tuyet
    doi giua cac dot — goc tuyet doi lan ca do cong san cua ngon, vd ngon
    cai). Nguon: CONSTRAINTS.js DIP_RATIO = 0,67; preset tay that (nam dam
    PIP 95-105, DIP 70-75)."""
    fingers = _finger_joints(rig)
    if not fingers:
        R.add('GEN_IK_finger_driver', G, 'Driver nam tay: DIP ≈ 0,67 × PIP', 'INFO',
              'không có xương ngón', 'rig không có xương ngón tay (mitten) — driver không áp dụng, không FAIL oan')
        return
    # goc nghi: PIP = goc tai seg2 (seg1-seg2-seg3), DIP = goc tai seg3
    # (seg2-seg3-seg4). Goc gap = 180 - goc doan (doan thang = 180 do).
    rest_P = rest_pos
    errs = {}
    for (side, finger), js in fingers.items():
        if len(js) < 4:
            continue
        pip0 = _seg_angle(rest_P, js[0], js[1], js[2])
        dip0 = _seg_angle(rest_P, js[1], js[2], js[3])
        if pip0 is None or dip0 is None:
            continue
        diffs = []
        for _cn, d in ms.items():
            P = _stack_pos(d)
            for fi in range(d['n']):
                pip = _seg_angle(P[fi], js[0], js[1], js[2])
                dip = _seg_angle(P[fi], js[1], js[2], js[3])
                if pip is None or dip is None:
                    continue
                pip_flex = (180.0 - pip) - (180.0 - pip0)
                dip_flex = (180.0 - dip) - (180.0 - dip0)
                if pip_flex > 20:
                    diffs.append(abs(dip_flex - 0.67 * pip_flex))
        if diffs:
            errs[f'{side}:{finger}'] = float(np.median(diffs))
    if not errs:
        R.add('GEN_IK_finger_driver', G, 'Driver nam tay: DIP ≈ 0,67 × PIP', 'INFO',
              f'{len(fingers)} ngón có xương', 'không frame nào ngón gập thật (PIP_flex > 20°) — không đo được tỉ lệ DIP/PIP')
        return
    worst = max(errs.values())
    wname = max(errs, key=errs.get)
    det = '; '.join(f'{k}: lech TB {v:.1f}°' for k, v in sorted(errs.items()))
    R.grade('GEN_IK_finger_driver', G, 'Driver nam tay: DIP ≈ 0,67 × PIP', worst,
            IK_TH['dip_pass'], IK_TH['dip_warn'], '{:.1f}°',
            detail=f'te nhat {wname} — {det}')


def check_ext8(glb, sm, rig, R, roles, seg, dom):
    """Entry point nhom IK (GEN_IK_01..12): pole / snap / bake / foot-lock /
    FLOOR / constraint / driver ngon + 1 luat tong hop (giong PHYS-54)."""
    if T is None:
        for d in DIAG_RULES_EXT8:
            R.add(d['rule'], G, d['rule'], 'INFO', 'không đo được',
                  'thiếu rigclaude_test (import lỗi)')
        return
    try:
        ms = T._motion_samples(glb, rig, roles)
    except Exception as e:
        for d in DIAG_RULES_EXT8:
            R.add(d['rule'], G, d['rule'], 'INFO', 'không đo được', str(e)[:200])
        return
    if not ms:
        for d in DIAG_RULES_EXT8:
            R.add(d['rule'], G, d['rule'], 'INFO', 'không đo được', 'file không có animation')
        return
    try:
        rest_mats = T.joint_world(rig, {})
        rest_pos = rest_mats[:, :3, 3].copy()
    except Exception as e:
        for d in DIAG_RULES_EXT8:
            R.add(d['rule'], G, d['rule'], 'INFO', 'không đo được', str(e)[:200])
        return
    chains = _chain_frames(rig, roles, rest_pos, rest_mats)
    calib = {}

    def _run(fn, *a):
        try:
            fn(*a)
        except Exception as e:
            # moi luat tu bao loi rieng: khong do duoc thi INFO, khong giet lan chay.
            # Ham co the phat nhieu luat (vd _check_snap_reach -> snap + reach):
            # ghi INFO cho MOI rule ID tim duoc trong source cua ham.
            import inspect as _insp
            rids = []
            try:
                src = _insp.getsource(fn)
                for m in re.finditer(r"'(GEN_IK_[a-z_]+)'", src):
                    if m.group(1) not in rids:
                        rids.append(m.group(1))
            except Exception:
                rids = []
            for rid in rids or ['GEN_IK_error']:
                R.add(rid, G, getattr(fn, '__name__', 'check'),
                      'INFO', 'không đo được', str(e)[:200])

    _run(_check_chains, R, chains)
    _calib_ok = True
    try:
        calib = _pole_calibrate_synth(rig, chains)
    except Exception as e:
        # chi ghi 1 dong INFO o day; khong goi _check_pole_calib nua de
        # tranh trung luat (no cung ghi INFO khi calib rong).
        _calib_ok = False
        R.add('GEN_IK_pole_calib', G, 'Hieu chuan goc pole (quet 36 goc)', 'INFO',
              'không đo được', str(e)[:200])
    if _calib_ok:
        _run(_check_pole_calib, R, chains, calib)
    _run(_check_pole_stability_bake, R, chains, ms, glb, rig, roles)
    _run(_check_snap_reach, R, chains, ms)
    _run(_check_foot, R, rig, roles, ms, rest_pos)
    _run(_check_copy_rot, glb, rig, R)
    _run(_check_limit_rot, R, roles, ms)
    _run(_check_finger_driver, R, rig, ms, rest_pos)
    # --- Luat tong hop (giong PHYS-54): diem trung binh nhom IK ---
    try:
        its = [i for i in R.items if i['group'] == G and i['status'] != 'INFO']
        score = R._formula(its) if its else 0.0
        R.grade('GEN_IK_summary', G, 'Control rig IK/FK — diem tong hop', score,
                60, 40, '{:.0f}',
                detail=f'trung binh {len(its)} luat IK (khong tinh INFO) — giong PHYS-54 (WARN < 60, FAIL < 40)',
                higher_bad=False)
    except Exception as e:
        R.add('GEN_IK_summary', G, 'Control rig IK/FK — diem tong hop', 'INFO',
              'không đo được', str(e)[:200])
