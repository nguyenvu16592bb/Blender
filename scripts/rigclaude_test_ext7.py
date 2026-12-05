"""Bo test mo rong dot 3 (ext7) — GOP LUAT PHYS-01..60 (nhom PH).

Gop 3 mang da viet rieng (khong sua file goc cua user, khong day GitHub):
- Mang A+B (PHYS-01..20): can bang / tiep xuc dat / dang di.
- Mang C+D (PHYS-21..40): nang luong bay / khop / luc (moment, power).
- Mang E+F (PHYS-41..60): chuyen dong thu cap / chi so gait tong hop.
Mot DIAG_RULES_EXT7 = 60 dict, mot ham check_physics(glb, sm, rig, R, roles,
seg, dom) goi 3 ham con theo thu tu AB -> CD -> EF (PHYS-54 composite trong
EF doc diem sau cung, tinh trung binh diem ca 60 luat).

NGUON (CHI trich dan cong thuc + nguong, TU VIET LAI logic bang Python/numpy
tren du lieu GLB, KHONG import/copy code cua nguon nao):
- Vukobratovic & Juricic (1969/1972) — ZMP; Kajita et al. — LIPM rut gon
  x_zmp = x_com - (z_com/g)*x_ddot_com.
- Pratt et al. (2006) "Capture Point: A Step toward Humanoid Push Recovery":
  xi = x_com + v_com/omega0, omega0 = sqrt(g/z_com).
- Herr & Popovic (2008) "Angular momentum in human walking", J Exp Biol
  211:467-481 — CMP; WBAM < 0,03; triet tieu dong luong ~0,95 ML / ~0,70 AP.
- Perry & Burnfield, "Gait Analysis" — stance 60% / swing 40% / double
  support 20%; cadence 90-120 buoc/phut; step width 5-15 cm; GRF hinh M
  2 dinh ~110% BW, hom ~80% BW; toe-out ~7 deg.
- de Leva (1996) J Biomech 29(9):1223-30 — bang khoi luong + vi tri COM
  doan (xem MERGE-LIST-PHYSICS.md SS0.1); Winter (2009) Table 4.1 + scaleLink
  de doi chieu ti le co the. COM toan than = trung binh co trong so theo
  khoi luong doan (KHONG phai trung binh khop).
- Cavagna et al. (1977) — energy recovery R ~60-70% luc di bo.
- Alexander (1976) — Froude number, chuyen di -> chay ~0,5.
- VRM Consortium, VRMC_springBone spec — chi trich dan cong thuc Verlet
  re-sim (KHONG co file LICENSE, KHONG copy code): inertia, stiffness,
  gravity, giu do dai xuong, day khoi collider.
- Yuan et al. (2023) PhysDiff, ICCV, arXiv:2212.02500, Appendix A — cach bao
  cao theo mm + dinh nghia float/penetration (chi doi chieu).
- Animationsight (MIT) + human-model-generator (BSD-3) + MDM (MIT): chi
  trich dan y tuong/ cong thuc tu tai lieu cua cac du an nay, khong copy code.
- Ha tang do ke thua (KHONG viet lai): san GEN_AS_floor_p10, tiep xuc
  GEN_AS_contact_def (planted: cao < 30 mm VA toc do < 120 mm/s; on_ground:
  chi theo cao do), mau vi tri xuong theo frame _motion_samples.
- He truc GLB: Y-up — cao do = truc Y, mat dat = mat XZ.

HELPER DUNG CHUNG (gop 3 ban rieng thanh 1, tien to ph_):
- ph_savgol: Savitzky-Golay cua so 5/bac 2 (ban day du nhat, tu tinh he so
  bang least-squares; 3 ban goc lech nhau <= 1e-16 tren du lieu ngau nhien).
  Bat buoc truoc moi dao ham cap 2 (SS5.1).
- ph_spans: span lien tuc True trong mask bool.
- ph_floor_p10: phan vi 10% diem thap nhat (loi san p10).
- ph_contact_h: nguong cao tiep xuc max(30 mm, rest_h + 15 mm) (chong chan
  dung yen bi tinh bay khi khop tiep xuc nghi cao hon san).
- PH_SEGMENTS: 1 bang de Leva (key, prox, dist, %khoi luong, %COM doan,
  k_frac, kind) — ban CD day du nhat; prox doan canh tay tren la upperarm
  (khop vai), KHONG phai shoulder (xuong don) — shoulder them do dai don
  lam doan tay dai gap doi.
- ph_body_proportion_dev: kiem ti le Winter dung chung — CHI 5 link khop
  that (upperarm 18,6% / forearm 14,6% / thigh 24,5% / shank 24,6% /
  foot 15,2%H), cap kieu AB (upperarm->lowerarm). KHONG tinh cap neck->head:
  khoang cach neck->head joint la do dai CO (~4%H), khong phai kich thuoc
  dau 13%H (scaleLink Head link) — cap nay bao sai tren moi file.
  max_dev > 30% -> chibi/quai: COM de Leva chi la tham khao.

BANG NGUONG CUOI CUNG (da hieu chinh bang file that 2026-12-03 — 5 file mau
+ clip mocap CMU Run_FBX cua Tripo + RobotExpressive/CesiumMan; "de xuat"
chi con o nhung luat ghi ro chua co file de kiem chac):
- PHYS-01/02/03: chi cham frame DOUBLE-SUPPORT cua clip Walk/Idle (ZMP/CP
  luc single-support cua di bo tai cho ra ngoai polygon la dung yen binh
  thuong — COM dung yen trong khi chan tru o truoc ~30 cm). Nguong giu:
  01 WARN > 5% / FAIL > 15% frame ngoai; 02 WARN min < 20 mm / FAIL < 0 mm;
  03 WARN > 10% / FAIL > 25% (DS).
- PHYS-04: chi cham clip DI CHUYEN THAT (COM net >= 0,3 m hoac van toc TB
  >= 0,3 m/s), clip tai cho -> INFO. Nguong giu 100/200 mm.
- PHYS-05: giu 30/60 mm. PHYS-06: giu Walk 20-80 / FAIL 10-120 mm,
  Run 40-140 / FAIL 20-200 mm (RANGE theo chu ky).
- PHYS-07: huong tien lay tu HUONG MUI CHAN trung binh (ankle->toe) luc
  double-support, fallback van toc COM, fallback +Z; do luc double-support
  (onground). (Khong dung huong buoc chan: di bo tai cho chan dat lai gan
  nhu cu nen vector buoc doi ben ~ huong lien chan — v4 Walk buoc doc X
  trong khi mat huong +Z, lech 90 do.) Nguong giu
  WARN ngoai 20-200 mm, FAIL < 0 hoac > 250 mm.
- PHYS-08: chi cham doan dung yen >= 15 frame lien tiep, clip Idle hoac
  >= 80% frame dung yen. Nguong giu WARN > 0% / FAIL > 5% frame ngoai.
- PHYS-09: WARN 150 -> 300, FAIL 300 -> 600 mm/frame (150-200 mm/frame la
  chuyen tai binh thuong luc doi chan).
- PHYS-10: giu 50/100 mm. PHYS-11: khong du chu ky thi dung ti le onground
  ca clip (khong dung planted — chan truot van tinh la stance). Nguong giu
  WARN 50-70% / FAIL 40-80%.
- PHYS-12: dung ONGROUND thay planted (cua toc do 120 mm/s giet mat DS
  ngan). Nguong giu WARN 10-30% / FAIL 5-40%.
- PHYS-13: giu CV 15/30%. PHYS-14: goc strike TRU goc nghi (ban chan phang
  co san -15..-32 do tuy rig — do tuyet doi bao sai). Nguong giu WARN ngoai
  0-30 do, FAIL mean < -10 do (tuong doi).
- PHYS-15: giu WARN < 50% / FAIL < 20% chieu dai ban chan. PHYS-16: chi can
  >= 2 buoc (1 moi huong) thay vi >= 4. Nguong giu 10/20%.
- PHYS-17: GIU NGUYEN cham diem (khong gate): clip tai cho lech 95% la dung
  su that — step x cadence do quang duong chan "dang le" di duoc, root motion
  phai do game cong them. Nguong giu 15/30%.
- PHYS-18: giu (INFO khi khong co stance >= 6 frame). PHYS-19: giu WARN
  min < 5 mm / FAIL < 0 mm. PHYS-20: can >= 4 stance duration (khong thi
  dung CV step time neu >= 3 buoc, khong thi INFO). Nguong giu CV 15/30%.
- PHYS-21/22: giu (INFO khi chibi). PHYS-23/24/25/28: span bay CHI tinh
  span NOI (a > 0 va e < n) — span cham bien clip la span cat, CMU khong
  chan thi toan clip thanh 1 span bay gia. Nguong giu: 23 WARN > 0,10 /
  FAIL > 0,25 m/s; 24 WARN > 25% / FAIL > 40%; 25 WARN > 25% / FAIL > 45%;
  28 WARN > 10% / FAIL > 20% (INFO khi chibi).
- PHYS-26: giu Walk WARN 2 / FAIL 3 BW, Run 3,5/5 BW, Jump 5/8 BW (do that:
  Walk/Run ~1,0-1,1 BW, Jump 1,6 BW; FAIL Walk 3 / Run 5 la mo rong de xuat).
- PHYS-27: giu (gate GRF > 3 BW). PHYS-29/30: giu (INFO khi chibi).
- PHYS-31/32/35/36/40 (ho moment/power): CHI WARN TOI DA, khong FAIL —
  uoc tinh xep chong 3 xap xi (GRF proxy -> phan bo 2 chan -> Newton-Euler +
  de Leva). Nguong theo loai clip:
  31 Walk hip/knee/ankle WARN 2,0/2,0/2,5 — FAIL 3,5/3,5/4,0; Run WARN
  2,5/2,0/3,0 — FAIL 4,0/3,5/5,0 Nm/kg (chuan OpenSim: knee ~0,5-1,0,
  ankle ~1,0-1,5 Nm/kg luc di).
  32 Walk WARN 5 / FAIL 8; Run/Other WARN 10 / FAIL 15 W/kg (mocap chay
  that ~9 W/kg; chi tinh peak, ti le sai dau chi ghi detail — cong suat am
  luc 30-50% stance la hap thu lech tam binh thuong).
  35 WARN >= 5 / FAIL >= 20 spike (cap WARN).
  36 push-off: dinh power o 0,55-1,0 stance (cuoi stance); WARN 0,35-0,55,
  FAIL < 0,35 (cap WARN); do theo STANCE (strike -> toe-off), khong theo
  chu ky heel-strike -> heel-strike.
  40 WARN > 20% / FAIL > 35% (cap WARN).
- PHYS-32 power: tinh DUNG khung — tau_world . (omega_doan_xa - omega_doan_gan)
  he world (ban cu tron tau world voi omega local quat lam dau cong suat vo
  nghia: ti le sai dau co chan 100% tren moi file).
- PHYS-33: lam muot SG5 truoc khi lay peak + nguong theo loai clip: Walk
  bang cu (upperleg 300/500, lowerleg 500/800, foot 500/800, upperarm
  500/800, lowerarm 600/900, hand 600/900); Run/Jump (500/800, 700/1100,
  800/1200, 700/1100, 800/1200, 800/1200); Other (500/800, 800/1200,
  1000/1500, 900/1400, 1300/2000, 900/1400) deg/s.
- PHYS-34: WARN 10000 -> 15000, FAIL 20000 -> 30000 deg/s^2 (phan phoi that:
  mocap ~3-5k, attack ~10-22k).
- PHYS-37/38/39: giu (37 WARN < 5 / FAIL < 0 deg; 38 WARN < 0 / FAIL < -10
  deg; 39 WARN ngoai 0-20 / FAIL < -5 deg).
- PHYS-41/42/43/47/48: CHI cham khi co XUONG PHU (chuoi thu cap that) — mep
  vai skin cung theo than khong co dao dong doc lap de do (lag/corr o bien
  +-15 frame, tan so = tan so buoc, phase 0 do deu la gia). Khong co chuoi
  -> INFO. Khi co chuoi: 41 them gate |lag| = maxlag hoac corr < 0,4 ->
  INFO; 42 sua hien "settling nan" -> "khong lang trong 1 s".
- PHYS-44/45: giu INFO (chua co file VRM co springBone + collider that de
  doi chieu duong do re-sim).
- PHYS-46: capsule 3 doan (chest->hips r = min(p90, 0,12H); hips->knee 2 ben
  r = 0,06H) — capsule 1 doan cu do ao len toi 99% vi ban kinh lay tu dinh
  ao loe + mep vai duoi hong chi do toi diem hong. Nguong giu WARN > 3% /
  FAIL > 10% frame luc dong.
- PHYS-49: WARN 5 -> 60, FAIL 10 -> 120 m/s^3 (nguong cu sai ~10 lan: di bo
  em ~24-50 m/s^3); BO ha cap INFO khi com_ref (jerk do nhieu quy dao,
  khong do ti le khoi luong).
- PHYS-50: giu (INFO khi clip tai cho). PHYS-51: GIU NGUYEN cham diem +
  ghi ro quy uoc tai cho trong detail (Fr ~ 0 = clip tai cho, root motion
  do game cong them). Nguong giu Walk WARN > 0,5 / FAIL > 0,8; Run WARN < 0,25.
- PHYS-52: CHI clip Walk (code cu chay ca Run lam cadence 274 -> FAIL oan).
  Nguong giu WARN > 40% / FAIL > 70% lech tan so con lac.
- PHYS-53: tach theo loai clip — Walk/Run WARN 0,5 / FAIL 1,0 m/s; Jump
  WARN 3,0 / FAIL 6,0 m/s (v = sqrt(2gh): nhay 0,5 m -> 3,1 m/s).
- PHYS-54: giu WARN < 60 / FAIL < 40 (trung binh diem 60 luat).
- PHYS-55: giu WARN duong ZMP < 50% khoang cach 2 chan, FAIL nhay > 1 ban chan.
- PHYS-56: gate clip: chi cham khi van toc COM trung binh > 0,2 m/s (clip
  tai cho huong tien khong xac dinh). Nguong giu WARN ngoai 0-15 do,
  FAIL < -10 hoac > 30 do.
- PHYS-57: doi cap thanh CUNG BEN (tay trai - chan trai) + unwrap goc truoc
  xcorr — cap doi ben cu + ky vong 180 do la sai sinh co hoc: mocap CMU that
  cho doi ben 0-14 do (cung pha), cung ben 173-180 do (nguoc pha). Nguong giu
  WARN ngoai 150-210 do, FAIL ngoai 120-240 do.
- PHYS-58: WARN 1,0 -> 1,1, FAIL 1,5 -> 1,6 (ti so = 1,00 tren 4 file vi dau
  gan cung theo nguc).
- PHYS-59: giu Walk WARN ngoai -5..10 / FAIL -15..20; Run WARN 0..20 /
  FAIL -10..30 do. PHYS-60: giu WARN > 20 / FAIL > 40 mm.

GIOI HAN DA BIET (ghi ro, khong giau):
- Loader Pyodide tren trinh duyet CHUA nap ext4/5/6/7 (vong rieng) — trang
  van chay 39 nhom/456 luat trong khi tieu de ghi 718/43; chi cap nhat so
  hien thi + ghi chu, khong len sua loader trong vong nay.
- PHYS-45 chua co file VRM that; PHYS-44/45 chi chay duong INFO.
- 4 false positive dang mo (GEN_3A_forearm_twist, GEN_3A_bake_check,
  GEN_AS_com_height_guard, GEN_AS_root_on_rails) DA SUA 2026-12-05 (ext8):
  4 rule cu chi phat INFO "khong cham (false positive da biet)", giu ID
  trong danh sach dem; luat PHYS van do doc lap, khong dung he toa do /
  nguong cua chung (xem SS3.2 merge list).
- File don vi la (H ngoai [0,5; 3,0] m, vd RobotExpressive H = 0,009 m,
  Fox H = 79 m): check_physics them 1 dong INFO canh bao, khong ngat
  (luat goc van chay duoc); PHYS-43/47 tu ha cap INFO khi H ngoai khoang.
- File luong tu hoa (KHR_mesh_quantization): phai giai luong tu truoc khi do
  (rigclaude_test.run() goi dequantize_view); probe doc lap quen buoc nay se
  do COM dai hang chuc met (loi probe, khong phai loi luat).
- _MOTION_CACHE trong rigclaude_test key theo id(glb): chay nhieu file
  trong 1 tien trinh phai clear cache giua cac file, khong id tai su dung
  tra mau cua file truoc.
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

# ----------------------------------------------------------------------------
# Dung chung ext7 (xem docstring): hang so + helper dung chung (tien to ph_)
# ----------------------------------------------------------------------------
G = 9.81
DT = 1.0 / 30.0
FPS = 30  # INT — EF dung lam slice (sec_disp[i0:i0 + FPS]); float se crash

# Bang de Leva (1996): (key, prox_role, dist_role, % khoi luong, % COM doan
# tu dau gan, k_frac (ban kinh quan tinh), kind). Ban CD day du nhat; prox
# doan canh tay tren la upperarm (khop vai) — KHONG shoulder (xuong don).
PH_SEGMENTS = [
    ('head', 'neck', 'head', 0.0694, 0.5002, 0.30, None),
    ('trunk', 'hips', 'chest', 0.4346, 0.50, 0.30, None),
    ('upperarm_L', 'upperarm_L', 'lowerarm_L', 0.0271, 0.5772, 0.28, None),
    ('upperarm_R', 'upperarm_R', 'lowerarm_R', 0.0271, 0.5772, 0.28, None),
    ('forearm_L', 'lowerarm_L', 'hand_L', 0.0162, 0.4574, 0.27, None),
    ('forearm_R', 'lowerarm_R', 'hand_R', 0.0162, 0.4574, 0.27, None),
    ('hand_L', 'hand_L', None, 0.0061, 0.79, 0.25, 'hand'),
    ('hand_R', 'hand_R', None, 0.0061, 0.79, 0.25, 'hand'),
    ('thigh_L', 'upperleg_L', 'lowerleg_L', 0.1416, 0.4095, 0.329, None),
    ('thigh_R', 'upperleg_R', 'lowerleg_R', 0.1416, 0.4095, 0.329, None),
    ('shank_L', 'lowerleg_L', 'foot_L', 0.0433, 0.4459, 0.255, None),
    ('shank_R', 'lowerleg_R', 'foot_R', 0.0433, 0.4459, 0.255, None),
    ('foot_L', 'foot_L', 'toe_L', 0.0137, 0.4415, 0.257, 'foot'),
    ('foot_R', 'foot_R', 'toe_R', 0.0137, 0.4415, 0.257, 'foot'),
]

# Ti le chuan Winter (%H) — chi 5 link khop that (xem docstring).
PH_WINTER_REF = [
    ('upperarm', 0.186), ('forearm', 0.146), ('thigh', 0.245),
    ('shank', 0.246), ('foot', 0.152),
]
_PH_WINTER_PAIRS = {
    'upperarm': ('upperarm', 'lowerarm'),
    'forearm': ('lowerarm', 'hand'),
    'thigh': ('upperleg', 'lowerleg'),
    'shank': ('lowerleg', 'foot'),
    'foot': ('foot', 'toe'),
}


def ph_savgol_coeffs(window, poly, deriv=0, dt=1.0):
    """He so Savitzky-Golay (tu tinh bang least-squares, khong can scipy)."""
    half = window // 2
    x = np.arange(-half, half + 1, dtype=float)
    A = np.vander(x, poly + 1, increasing=True)
    pinv = np.linalg.pinv(A)
    return pinv[deriv] * math.factorial(deriv) / (dt ** deriv)


def ph_savgol(y, window=5, poly=2, deriv=0, dt=1.0):
    """Lam muot / dao ham Savitzky-Golay theo truc 0 (cua so 5-7, poly 2).
    y: (n,) hoac (n, k). Tra cung shape. Ban dung chung 3 mang (3 ban goc
    lech nhau <= 1e-16 tren du lieu ngau nhien)."""
    y = np.asarray(y, dtype=float)
    n = y.shape[0]
    if n < 3:
        if deriv == 0:
            return y.copy()
        return np.zeros_like(y)
    w = int(window)
    if w > n:
        w = n if n % 2 == 1 else n - 1
    if w < 3:
        if deriv == 0:
            return y.copy()
        g = np.gradient(y, dt, axis=0)
        return g if deriv == 1 else np.gradient(g, dt, axis=0)
    c = ph_savgol_coeffs(w, poly, deriv, dt)
    half = w // 2
    yp = np.pad(y, ((half, half),) + ((0, 0),) * (y.ndim - 1), mode='edge')
    sw = np.lib.stride_tricks.sliding_window_view(yp, w, axis=0)
    return np.tensordot(sw, c, axes=([y.ndim], [0]))


def ph_spans(mask):
    """Cac span lien tuc True trong mask bool (n,) -> [(start, end)] (end doc quyen)."""
    m = np.asarray(mask, bool)
    out = []
    i = 0
    n = len(m)
    while i < n:
        if m[i]:
            j = i
            while j < n and m[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def ph_floor_p10(lows):
    """San GEN_AS_floor_p10: phan vi 10% cac diem thap nhat moi frame."""
    return float(np.percentile(np.asarray(lows, float), 10))


def ph_contact_h(rest_h):
    """Nguong cao tiep xuc: max(30 mm, rest_h + 15 mm) — chong chan dung yen
    bi tinh bay khi khop tiep xuc nghi cao hon san."""
    return max(0.03, float(rest_h) + 0.015)


def ph_body_proportion_dev(get_pos, H):
    """Do lech ti le co the so voi Winter (SS0.1), dung chung 3 mang.

    get_pos(role) -> np.array(3) vi tri khop luc nghi, hoac None.
    Chi dung 5 link khop that, cap kieu AB (upperarm->lowerarm, KHONG
    shoulder->lowerarm), 2 ben L/R. KHONG tinh cap neck->head (xem docstring).
    Tra (max_dev, worst_txt, full_det); max_dev > 0,30 -> chibi/quai.
    """
    checks = []
    for key, ref in PH_WINTER_REF:
        a_base, b_base = _PH_WINTER_PAIRS[key]
        for s in ('L', 'R'):
            try:
                pa = get_pos(a_base + '_' + s)
                pb = get_pos(b_base + '_' + s)
            except Exception:
                pa = pb = None
            if pa is None or pb is None or H <= 0:
                continue
            L = float(np.linalg.norm(np.asarray(pb, float) - np.asarray(pa, float)))
            if L <= 0:
                continue
            dev = abs(L / H - ref) / ref
            checks.append((f'{key}_{s}', dev, L / H, ref))
    if not checks:
        return 0.0, 'khong do duoc ti le (thieu khop)', 'khong do duoc ti le (thieu khop)'
    worst = max(checks, key=lambda c: c[1])
    worst_txt = f'{worst[0]} {worst[2] * 100:.1f}%H vs chuan {worst[3] * 100:.1f}%H'
    full = '; '.join(f'{k} lech {v:.0%}' for k, v, _, _ in checks)
    return worst[1], worst_txt, full



PH01_OUT_WARN = 0.05    # % frame ZMP ngoai polygon
PH01_OUT_FAIL = 0.15
PH02_MARGIN_WARN_MM = 20.0
PH02_MARGIN_FAIL_MM = 0.0
PH03_OUT_WARN = 0.10    # % frame Capture Point ngoai polygon
PH03_OUT_FAIL = 0.25
PH04_DIST_WARN_MM = 100.0
PH04_DIST_FAIL_MM = 200.0
PH05_SWAY_WARN_MM = 30.0
PH05_SWAY_FAIL_MM = 60.0
PH06_WALK_WARN = (20.0, 80.0)    # (lo, hi) mm bob Walk
PH06_WALK_FAIL = (10.0, 120.0)
PH06_RUN_WARN = (40.0, 140.0)    # mm bob Run
PH06_RUN_FAIL = (20.0, 200.0)
PH07_WIDTH_WARN = (20.0, 200.0)  # mm step width
PH07_WIDTH_FAIL_HI_MM = 250.0
PH08_OUT_WARN = 0.0     # % frame COM ngoai polygon luc dung
PH08_OUT_FAIL = 0.05
PH09_JUMP_WARN_MM = 300.0   # mm/frame (150-200 la chuyen tai binh thuong luc doi chan — do that 116-293 tren 5 file mau)
PH09_JUMP_FAIL_MM = 600.0
PH10_CMP_WARN_MM = 50.0
PH10_CMP_FAIL_MM = 100.0
PH11_STANCE_WARN = (0.50, 0.70)
PH11_STANCE_FAIL = (0.40, 0.80)
PH12_DS_WARN = (0.10, 0.30)
PH12_DS_FAIL = (0.05, 0.40)
PH13_CV_WARN = 0.15
PH13_CV_FAIL = 0.30
PH14_STRIKE_WARN = (0.0, 30.0)   # do, Walk
PH14_STRIKE_FAIL_DEG = -10.0
PH15_COP_WARN = 0.50    # phan chieu dai ban chan
PH15_COP_FAIL = 0.20
PH16_ASYM_WARN = 0.10
PH16_ASYM_FAIL = 0.20
PH17_DEV_WARN = 0.15
PH17_DEV_FAIL = 0.30
PH18_PEAK_RATIO_WARN = 1.1
PH18_GRF_FAIL_BW = 0.5
PH19_CLEAR_WARN_MM = 5.0
PH19_SWINGHI_WARN_MM = 250.0   # Walk
PH20_CV_WARN = 0.15
PH20_CV_FAIL = 0.30

# Dinh nghia tiep xuc ke thua GEN_AS_contact_def (khong do lai):
#   planted: cao < 30 mm VA toc do < 120 mm/s; on_ground: chi theo cao do.
PH_CONTACT_H_M = 0.030
PH_CONTACT_V_MS = 0.120

_WALK_RUN_RE = re.compile(r'walk|run|jog|sprint', re.I)
_WALK_RE = re.compile(r'walk', re.I)
_RUN_RE = re.compile(r'run|jog|sprint', re.I)
_IDLE_RE = re.compile(r'idle|stand|rest|breath|t-?pose', re.I)

# Bang de Leva (1996) nam — (proximal role, distal role, % khoi luong, % COM
# doan tu dau gan). Ban chan dung vi tri foot (neu co toe thi noi suy).
# Ti le chuan Winter (theo scaleLink, %H) de phat hien chibi/quai vat (SS0.1):
# lech > 30% -> COM de Leva chi la tham khao.
DIAG_RULES_EXT7_AB = [
    dict(prefix='GEN_PH_zmp_in_polygon', rule='GEN_PH_zmp_in_polygon',
         cause='ZMP dong ra ngoai support polygon (PHYS-01): ZMP ra ngoai = bat dau lat; nhan vat khong giu duoc thang bang dong khi chan cham dat.',
         fix='Giam gia toc COM ngang (lam muot key Hips/root), hoac dat chan rong hon de polygon lon hon.', priority='high'),
    dict(prefix='GEN_PH_zmp_margin', rule='GEN_PH_zmp_margin',
         cause='Du tru thang bang ZMP thap (PHYS-02): ZMP qua gan mep support polygon (min margin < 20 mm), chi can day nhe la nga.',
         fix='Dich COM ve giua 2 chan (can bang lai pose), hoac tang step width.', priority='high'),
    dict(prefix='GEN_PH_capture_point', rule='GEN_PH_capture_point',
         cause='Capture Point nam ngoai de do (PHYS-03): nhan vat khong the dung lai ma khong buoc them — van toc COM day diem dung vuot khoi chan tru.',
         fix='Giam van toc COM truoc khi dung, hoac buoc chan tru xa hon theo huong di chuyen.', priority='high'),
    dict(prefix='GEN_PH_capture_next_step', rule='GEN_PH_capture_next_step',
         cause='Chan vung dat xuong xa Capture Point (PHYS-04): buoc hut > 100 mm, se phai buoc boi them moi dung duoc.',
         fix='Dat got chan vung gan hon capture point luc heel-strike (retarget lai buoc chan).', priority='medium'),
    dict(prefix='GEN_PH_com_sway_idle', rule='GEN_PH_com_sway_idle',
         cause='COM dao dong rong luc dung yen (PHYS-05): giu thang bang kem hoac key Idle nhieu (range COM > 30 mm).',
         fix='Lam muot key Hips/COM luc Idle, hoac key lai Idle dung tho nhe.', priority='medium'),
    dict(prefix='GEN_PH_com_height_bob', rule='GEN_PH_com_height_bob',
         cause='COM len xuong theo nhip di lech chuan gait (PHYS-06): bob qua it = di cung nhu robot, bob qua nhieu = nhun nhay. Do RANGE theo chu ky, khong dung nguong mean cua GEN_AS_com_height_guard.',
         fix='Key lai do cao Hips theo chu ky buoc (Walk ~20-80 mm, Run ~40-140 mm).', priority='medium'),
    dict(prefix='GEN_PH_step_width', rule='GEN_PH_step_width',
         cause='Step width lech chuan (PHYS-07): 2 chan dat qua sat (cheo nhau) hoac qua dang deu mat thang bang ngang.',
         fix='Dat got 2 ben cach nhau ngang 20-200 mm luc double-support.', priority='medium'),
    dict(prefix='GEN_PH_com_projection_idle', rule='GEN_PH_com_projection_idle',
         cause='Hinh chieu COM ra ngoai de do luc dung yen (PHYS-08): tu the dung khong giu duoc neu khong buoc chan.',
         fix='Dich COM ve giua 2 ban chan luc dung, hoac dang chan rong hon.', priority='high'),
    dict(prefix='GEN_PH_zmp_jump', rule='GEN_PH_zmp_jump',
         cause='ZMP nhay dot ngot giua 2 frame (PHYS-09): tiep xuc doi dot ngot — chan "dich chuyen tuc thoi" hoac key loi.',
         fix='Kiem tra frame vi pham: chan co plant/lift dot ngot khong; lam muot key chan + Hips quanh do.', priority='low'),
    dict(prefix='GEN_PH_cmp_zmp', rule='GEN_PH_cmp_zmp',
         cause='Lech CMP-ZMP lon (PHYS-10): moment tong quanh COM khong ~0 — than dang xoay mat kiem soat, angular momentum khong duoc dieu tiet.',
         fix='Giam xoay than dot ngot (lam muot key spine/chest), kiem tra tay vung bu tru.', priority='low'),
    dict(prefix='GEN_PH_stance_swing_ratio', rule='GEN_PH_stance_swing_ratio',
         cause='Ti le stance/swing lech chuan 60/40 (PHYS-11): lech nhieu = di khap khieng hoac chay gan nhan la di bo.',
         fix='Can lai thoi gian chan cham dat / vung theo chu ky (stance Walk ~60%).', priority='high'),
    dict(prefix='GEN_PH_double_support_ratio', rule='GEN_PH_double_support_ratio',
         cause='Double support luc di lech chuan 20% (PHYS-12): = 0% ma nhan la Walk thi thuc ra dang chay/nhay; qua dai = di do dam.',
         fix='Key lai thoi diem plant/lift de 2 chan cung cham dat ~20% chu ky Walk.', priority='high'),
    dict(prefix='GEN_PH_float_consistency', rule='GEN_PH_float_consistency',
         cause='Thoi gian bay moi sai luc chay khong deu (PHYS-13): luc dai luc ngan = nhip chay vo.',
         fix='Can deu thoi gian bay moi sai chay (CV < 15%).', priority='medium'),
    dict(prefix='GEN_PH_foot_strike_angle', rule='GEN_PH_foot_strike_angle',
         cause='Goc ban chan luc heel-strike sai kieu tiep dat (PHYS-14): heel-first ~10-30 do mui ngua; flat-foot hoac toe-first luc di bo la sai.',
         fix='Key lai co chan luc strike: got cham truoc, mui ngua 10-30 do.', priority='medium'),
    dict(prefix='GEN_PH_cop_progression', rule='GEN_PH_cop_progression',
         cause='Tam ap luc (COP) khong chay tu got ra mui trong 1 stance (PHYS-15): ban chan khong lan — dung yen 1 cho hoac chay nguoc.',
         fix='Key lai lan ban chan: COM vuot qua chan tru tu got sang mui trong stance.', priority='low'),
    dict(prefix='GEN_PH_step_symmetry', rule='GEN_PH_step_symmetry',
         cause='Buoc L/R khong deu nhau (PHYS-16): step length hoac step time lech > 10% = khap khieng.',
         fix='Can deu do dai + thoi gian tung buoc L/R (retarget lai 1 ben).', priority='high'),
    dict(prefix='GEN_PH_cadence_step_velocity', rule='GEN_PH_cadence_step_velocity',
         cause='Van toc COM khong khop step_length x cadence/60 (PHYS-17): root truot so voi buoc chan — root di nhanh hon chan.',
         fix='Can lai root motion theo buoc chan that (hoac giam toc do root).', priority='high'),
    dict(prefix='GEN_PH_grf_m_shape', rule='GEN_PH_grf_m_shape',
         cause='Luc phan hoi doc (GRF proxy) khong co hinh M (PHYS-18): chi 1 dinh hoac phang = di khong co pha day; GRF < 0,5 BW giua stance = chan khong chiu tai.',
         fix='Key lai Hips len xuong 2 nhiprong stance (loading + push-off).', priority='medium'),
    dict(prefix='GEN_PH_swing_foot_clearance', rule='GEN_PH_swing_foot_clearance',
         cause='Ban chan vung nhac khong du cao hoac quet san (PHYS-19): min clearance < 5 mm = toe drag, < 0 mm = xuyen san luc swing. Chi do toe LUC SWING co gate theo event (khong dung nguong GEN_AS_3A_bake_check).',
         fix='Nang got/mui chan cao hon luc swing (Walk min ~5 mm, khong quet san).', priority='high'),
    dict(prefix='GEN_PH_contact_rhythm', rule='GEN_PH_contact_rhythm',
         cause='Nhip plant/lift khong deu (PHYS-20): plant luc nhanh luc cham = nhip vo, thuong do key tay.',
         fix='Can deu stance duration + step time qua cac chu ky (CV < 15%).', priority='medium'),
]


# ----------------------------------------------------------------------------
# Helper dung chung mang A+B (tien to pha_)
# ----------------------------------------------------------------------------
def pha_cv(vals):
    """He so bien thien std/mean; None neu < 2 gia tri hoac mean ~ 0."""
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return None
    m = float(v.mean())
    if abs(m) < 1e-12:
        return None
    return float(v.std() / abs(m))


def pha_hull(pts):
    """Convex hull 2D (monotone chain). Tra (h, 2) theo chieu CCW, None neu < 3 diem."""
    p = np.unique(np.asarray(pts, float), axis=0)
    if len(p) < 3:
        return None
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower = []
    for q in p:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 1e-12:
            lower.pop()
        lower.append(q)
    upper = []
    for q in reversed(p):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 1e-12:
            upper.pop()
        upper.append(q)
    hull = np.array(lower[:-1] + upper[:-1])
    return hull if len(hull) >= 3 else None


def pha_poly_signed_dist(pt, hull):
    """Khoang cach co dau tu diem toi polygon: (+) trong, (-) ngoai (m).

    Tra (signed_dist_m, inside_bool). Neu hull khong hop le tra (nan, False)."""
    pt = np.asarray(pt, float)
    if hull is None or len(hull) < 3:
        return float('nan'), False
    # point-in-polygon (ray casting, chieu +x)
    inside = False
    n = len(hull)
    for i in range(n):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % n]
        if ((y1 > pt[1]) != (y2 > pt[1])):
            xint = (pt[1] - y1) * (x2 - x1) / (y2 - y1 + 1e-12) + x1
            if pt[0] < xint:
                inside = not inside
    dmin = float('inf')
    for i in range(n):
        a, b = hull[i], hull[(i + 1) % n]
        ab = b - a
        t = float(np.clip(np.dot(pt - a, ab) / (np.dot(ab, ab) + 1e-12), 0, 1))
        dmin = min(dmin, float(np.linalg.norm(pt - (a + t * ab))))
    return (dmin if inside else -dmin), inside


def pha_com_deleva(d, roles, H):
    """COM de Leva (SS0.1) theo frame cho 1 clip.

    d: dict clip cua _motion_samples (d['pos'][k] = (n,3) vi tri world).
    Tra (com (n,3), com_ref bool, note str): com_ref=True khi ti le co the
    lech chuan Winter > 30% (chibi/quai vat) -> COM chi la tham khao.
    Fallback: < 3 doan tinh duoc thi dung vi tri Hips lam COM proxy."""
    pos = d['pos']
    n = d['n']
    num = np.zeros((n, 3))
    tot = 0.0
    used = 0
    for _key, prox, dist, mass, frac, _kf, _kind in PH_SEGMENTS:
        kp = roles.get(prox)
        if kp is None or kp not in pos:
            continue
        p = pos[kp]
        if dist is None:
            seg_com = p
        else:
            kd = roles.get(dist)
            if kd is None or kd not in pos:
                seg_com = p
            else:
                seg_com = p + frac * (pos[kd] - p)
        num += mass * seg_com
        tot += mass
        used += 1
    if used >= 3 and tot > 0:
        com = num / tot
    elif roles.get('hips') is not None and roles['hips'] in pos:
        com = pos[roles['hips']].copy()
        return com, True, 'COM = vi tri Hips (proxy, < 3 doan de Leva tinh duoc)'
    else:
        return None, True, 'khong co Hips/doan nao de tinh COM'
    # Kiem ti le co the vs Winter (frame dau lam pose nghi gan dung) — dung
    # ham dung chung ph_body_proportion_dev (chi 5 link khop that, khong
    # tinh cap neck->head; xem docstring).
    def _pos0(role):
        k = roles.get(role)
        return None if k is None or k not in pos else pos[k][0]
    worst, worst_txt, _full = ph_body_proportion_dev(_pos0, H)
    ref_flag = worst > 0.30
    note = ('COM de Leva (tham khao: ti le co the lech Winter %.0f%% — %s)'
            % (worst * 100, worst_txt)) if ref_flag else 'COM de Leva'
    return com, ref_flag, note


def pha_contact_events(planted):
    """Event plant/lift tu mang bool planted (n,).

    Tra (plants, lifts): list frame bat dau planted / ket thuc planted.
    Frame 0 dang planted thi tinh la 1 plant tai 0."""
    p = np.asarray(planted, bool)
    plants, lifts = [], []
    if len(p) == 0:
        return plants, lifts
    if p[0]:
        plants.append(0)
    for i in range(1, len(p)):
        if p[i] and not p[i - 1]:
            plants.append(i)
        elif not p[i] and p[i - 1]:
            lifts.append(i)
    if p[-1]:
        lifts.append(len(p) - 1)
    return plants, lifts


def _pha_clip_data(name, d, roles, H):
    """Tinh moi thu can cho 1 clip; tra dict hoac None neu thieu du lieu co ban."""
    n = d['n']
    pos = d['pos']
    if n < 3:
        return None
    # San p10 (GEN_AS_floor_p10): phan vi 10% diem thap nhat (truc Y) moi frame.
    try:
        ks = sorted(pos.keys())
        P = np.stack([pos[k] for k in ks], axis=1)  # (n, J, 3)
        low = P[:, :, 1].min(axis=1)
        floor = ph_floor_p10(low)
    except Exception:
        return None
    com, com_ref, com_note = pha_com_deleva(d, roles, H)
    if com is None:
        return None
    com_s = ph_savgol(com)
    vel = np.gradient(com_s, DT, axis=0)
    acc = np.gradient(vel, DT, axis=0)
    # ZMP LIPM: x_zmp = x_com - (z_com/g) * a_com (z = cao do Y, mat XZ).
    zc = np.maximum(com_s[:, 1] - floor, 0.05)
    zmp = com_s[:, [0, 2]] - (zc / G)[:, None] * acc[:, [0, 2]]
    # Capture Point: xi = x_com + v_com/omega0, omega0 = sqrt(g/z_com).
    om = np.sqrt(G / zc)
    xi = com_s[:, [0, 2]] + vel[:, [0, 2]] / om[:, None]
    # CMP: giao cua duong qua COM song song GRF proxy F = g + a_com voi mat dat.
    Fy = G + acc[:, 1]
    cmp_xz = np.full((n, 2), np.nan)
    ok = Fy > 1.0
    cmp_xz[ok] = (com_s[ok][:, [0, 2]]
                  - (com_s[ok][:, 1] - floor)[:, None] * acc[ok][:, [0, 2]] / Fy[ok][:, None])
    # Chan: joint tiep xuc = toe (uu tien) neu khong co thi foot; goc strike
    # + clearance dung toe neu co, neu khong dung foot.
    feet = {}
    foot_len = 0.152 * H
    for s in ('L', 'R'):
        fk = roles.get(f'foot_{s}')
        tk = roles.get(f'toe_{s}')
        ck = tk if tk is not None else fk  # joint tiep xuc
        if fk is None or fk not in pos:
            continue
        fp = pos[fk]
        tp = pos[tk] if (tk is not None and tk in pos) else fp
        if tk is not None and tk in pos:
            fl = float(np.mean(np.linalg.norm(tp - fp, axis=1)))
            if fl > 1e-4:
                foot_len = fl
        # Toc do chan (m/s) tu hieu cap 1 vi tri joint tiep xuc.
        cp = pos[ck]
        spd = np.zeros(n)
        if n >= 2:
            spd[1:] = np.linalg.norm(np.diff(cp, axis=0), axis=1) / DT
            spd[0] = spd[1]
        h = cp[:, 1]
        planted = (h < floor + PH_CONTACT_H_M) & (spd < PH_CONTACT_V_MS)
        onground = h < floor + PH_CONTACT_H_M
        plants, lifts = pha_contact_events(planted)
        feet[s] = dict(foot_k=fk, toe_k=tk, contact_k=ck, fp=fp, tp=tp,
                       spd=spd, h=h, planted=planted, onground=onground,
                       plants=plants, lifts=lifts)
    if not feet:
        return None
    # Support polygon + ZMP/CP margin theo frame (chi khi co chan on_ground).
    # Moi ban chan dong gop 4 diem: got/mui +/- 1/2 rong (0,055H) ngang.
    half_w = 0.5 * 0.055 * H
    hulls = [None] * n
    margins_zmp = np.full(n, np.nan)
    margins_xi = np.full(n, np.nan)
    margins_com = np.full(n, np.nan)
    in_zmp = np.zeros(n, bool)
    in_xi = np.zeros(n, bool)
    in_com = np.zeros(n, bool)
    grounded = np.zeros(n, bool)
    for t in range(n):
        pts = []
        for s, fd in feet.items():
            if not fd['onground'][t]:
                continue
            grounded[t] = True
            f = fd['fp'][t][[0, 2]]
            tp = fd['tp'][t][[0, 2]]
            fwd = tp - f
            nrm = float(np.linalg.norm(fwd))
            if nrm < 1e-6:
                fwd = np.array([0.0, 1.0])
            else:
                fwd = fwd / nrm
            lat = np.array([-fwd[1], fwd[0]])
            heel = f - fwd * (0.5 * foot_len)
            toe = f + fwd * (0.5 * foot_len)
            for c in (heel, toe):
                pts.append(c + lat * half_w)
                pts.append(c - lat * half_w)
        if len(pts) < 3:
            continue
        hull = pha_hull(np.array(pts))
        if hull is None:
            continue
        hulls[t] = hull
        mz, iz = pha_poly_signed_dist(zmp[t], hull)
        mx, ix = pha_poly_signed_dist(xi[t], hull)
        mc, ic = pha_poly_signed_dist(com_s[t][[0, 2]], hull)
        margins_zmp[t], in_zmp[t] = mz, iz
        margins_xi[t], in_xi[t] = mx, ix
        margins_com[t], in_com[t] = mc, ic
    return dict(name=name, n=n, fps=30, floor=floor, H=H, com=com, com_s=com_s,
                vel=vel, acc=acc, zmp=zmp, xi=xi, cmp=cmp_xz, feet=feet,
                grounded=grounded, hulls=hulls, mz=margins_zmp, mx=margins_xi,
                mc=margins_com, in_zmp=in_zmp, in_xi=in_xi, in_com=in_com,
                com_ref=com_ref, com_note=com_note, foot_len=foot_len,
                # valid: 2 frame dau/cuoi bi loai khoi cac luat dung gia toc
                # (gradient + SG edge padding khong dang tin o bien clip,
                # cung bai hoc smear +-2 frame cua GEN_AS_motion_pop).
                valid=np.array([2 <= t < n - 2 for t in range(n)]))


def _pha_sev(v, warn, fail, higher_bad=True):
    if v is None:
        return 'INFO'
    bad = (lambda a, b: a > b) if higher_bad else (lambda a, b: a < b)
    if bad(v, fail):
        return 'FAIL'
    if bad(v, warn):
        return 'WARN'
    return 'PASS'


def _pha_range_sev(v, warn_lo, warn_hi, fail_lo, fail_hi):
    """Severity cho nguong khoang [lo, hi]: trong khoang WARN = PASS, ngoai
    khoang FAIL = FAIL, giua = WARN."""
    if v is None:
        return 'INFO'
    if v < fail_lo or v > fail_hi:
        return 'FAIL'
    if v < warn_lo or v > warn_hi:
        return 'WARN'
    return 'PASS'


def _pha_add(R, rule, title, sev, value, detail, clip=None):
    R.add(rule, 'PH', title, sev, value, detail, clip)


# ----------------------------------------------------------------------------
# Mang A — Can bang / on dinh (PHYS-01..10)
# ----------------------------------------------------------------------------
def _pha_ds_mask(cd):
    """Mask double-support (ca 2 chan onground, chi theo cao do) & valid.
    Dung cho PHYS-01/02/03: ZMP/CP luc single-support cua di bo tai cho ra
    ngoai polygon la binh thuong (COM dung yen trong khi chan tru o truoc
    ~30 cm) — chi cham luc double-support cua clip Walk/Idle."""
    if len(cd['feet']) < 2:
        return None
    return (cd['feet']['L']['onground'] & cd['feet']['R']['onground']
            & cd['valid'])


def _pha_rules_a(R, clips, H):
    # PHYS-01: ZMP trong support polygon (% frame grounded ZMP ngoai)
    worst = None  # (pct_out, clip, n_out, n_ds, frame, ss_pct)
    for cd in clips:
        if not (_WALK_RE.search(cd['name']) or _IDLE_RE.search(cd['name'])):
            continue
        g = _pha_ds_mask(cd)
        if g is None or g.sum() == 0:
            continue
        out = g & (~cd['in_zmp'])
        pct = float(out.sum() / g.sum())
        f = int(np.argmax(out)) if out.any() else -1
        # Tham khao: ti le single-support ZMP ngoai (di bo tai cho SS ra
        # ngoai polygon la binh thuong — khong dung cham diem).
        ss = cd['grounded'] & cd['valid'] & (~g)
        ss_pct = (float((ss & (~cd['in_zmp'])).sum() / ss.sum())
                  if ss.sum() else float('nan'))
        if worst is None or pct > worst[0]:
            worst = (pct, cd['name'], int(out.sum()), int(g.sum()), f, ss_pct)
    if worst is None:
        _pha_add(R, 'GEN_PH_zmp_in_polygon', 'ZMP trong support polygon (PHYS-01)',
                 'INFO', 'không đo được',
                 'khong co frame double-support (clip Walk/Idle) de tinh ZMP vs polygon')
    else:
        pct, clip, nout, ng, f, ss_pct = worst
        _pha_add(R, 'GEN_PH_zmp_in_polygon', 'ZMP trong support polygon (PHYS-01)',
                 _pha_sev(pct, PH01_OUT_WARN, PH01_OUT_FAIL),
                 f'{pct * 100:.1f}% frame ngoai',
                 f'clip te nhat {clip}: {nout}/{ng} frame DOUBLE-SUPPORT ZMP ngoai polygon '
                 f'({pct * 100:.1f}%, nguong WARN > {PH01_OUT_WARN * 100:.0f}%, '
                 f'FAIL > {PH01_OUT_FAIL * 100:.0f}%)'
                 + (f'; frame vi pham dau tien f{f}' if f >= 0 else '')
                 + (f'; single-support ZMP ngoai {ss_pct * 100:.0f}% (chi tham khao — '
                    f'di bo tai cho SS ra ngoai la binh thuong)' if ss_pct == ss_pct else '')
                 + f'; chi cham DS cua clip Walk/Idle (SS khong cham); '
                 f'ZMP LIPM (Savitzky-Golay w5), H={H:.2f} m',
                 clip)
    # PHYS-02: ZMP stability margin (min + p5, mm)
    worst = None  # (min_margin_mm, p5_mm, clip, frame)
    for cd in clips:
        if not (_WALK_RE.search(cd['name']) or _IDLE_RE.search(cd['name'])):
            continue
        g = _pha_ds_mask(cd)
        if g is None or g.sum() == 0:
            continue
        m = cd['mz'][g] * 1000.0
        mn = float(np.nanmin(m))
        p5 = float(np.nanpercentile(m, 5))
        f = int(np.nanargmin(np.where(g, cd['mz'], np.nan))) if np.isfinite(cd['mz'][g]).any() else -1
        if worst is None or mn < worst[0]:
            worst = (mn, p5, cd['name'], f)
    if worst is None:
        _pha_add(R, 'GEN_PH_zmp_margin', 'ZMP stability margin (PHYS-02)',
                 'INFO', 'không đo được', 'khong co frame double-support (Walk/Idle) de tinh margin')
    else:
        mn, p5, clip, f = worst
        _pha_add(R, 'GEN_PH_zmp_margin', 'ZMP stability margin (PHYS-02)',
                 _pha_sev(mn, PH02_MARGIN_WARN_MM, PH02_MARGIN_FAIL_MM, higher_bad=False),
                 f'min {mn:.1f} mm',
                 f'clip te nhat {clip}: min margin {mn:.1f} mm, p5 {p5:.1f} mm '
                 f'(am = ZMP ngoai polygon; nguong WARN min < {PH02_MARGIN_WARN_MM:.0f} mm, '
                 f'FAIL min < {PH02_MARGIN_FAIL_MM:.0f} mm; ~{mn / (H * 1000) * 100:.1f}%H)'
                 + (f'; frame margin thap nhat f{f}' if f >= 0 else '')
                 + '; chi cham DS cua clip Walk/Idle',
                 clip)
    # PHYS-03: Capture Point trong de do (% frame grounded xi ngoai)
    worst = None
    for cd in clips:
        if not (_WALK_RE.search(cd['name']) or _IDLE_RE.search(cd['name'])):
            continue
        g = _pha_ds_mask(cd)
        if g is None or g.sum() == 0:
            continue
        out = g & (~cd['in_xi'])
        pct = float(out.sum() / g.sum())
        mx = float(np.nanmin(cd['mx'][g]) * 1000.0) if g.any() else 0.0
        f = int(np.argmax(out)) if out.any() else -1
        ss = cd['grounded'] & cd['valid'] & (~g)
        ss_pct = (float((ss & (~cd['in_xi'])).sum() / ss.sum())
                  if ss.sum() else float('nan'))
        if worst is None or pct > worst[0]:
            worst = (pct, cd['name'], int(out.sum()), int(g.sum()), mx, f, ss_pct)
    if worst is None:
        _pha_add(R, 'GEN_PH_capture_point', 'Capture Point trong de do (PHYS-03)',
                 'INFO', 'không đo được', 'khong co frame double-support (Walk/Idle) de tinh Capture Point')
    else:
        pct, clip, nout, ng, mx, f, ss_pct = worst
        _pha_add(R, 'GEN_PH_capture_point', 'Capture Point trong de do (PHYS-03)',
                 _pha_sev(pct, PH03_OUT_WARN, PH03_OUT_FAIL),
                 f'{pct * 100:.1f}% frame ngoai',
                 f'clip te nhat {clip}: {nout}/{ng} frame DOUBLE-SUPPORT Capture Point ngoai polygon '
                 f'({pct * 100:.1f}%, nguong WARN > {PH03_OUT_WARN * 100:.0f}%, '
                 f'FAIL > {PH03_OUT_FAIL * 100:.0f}%); vuot xa nhat {mx:.1f} mm'
                 + (f'; frame vi pham dau tien f{f}' if f >= 0 else '')
                 + (f'; single-support xi ngoai {ss_pct * 100:.0f}% (chi tham khao)' if ss_pct == ss_pct else '')
                 + '; chi cham DS cua clip Walk/Idle; xi = x_com + v_com/sqrt(g/z_com) (Pratt 2006)',
                 clip)
    # PHYS-04: Capture Point vs buoc chan tiep theo (chi Walk/Run)
    worst = None  # (max_mm, mean_mm, clip, frame)
    n_strike = 0
    n_inplace = 0
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        # Gate: chi cham clip DI CHUYEN THAT (COM net >= 0,3 m hoac van toc
        # TB >= 0,3 m/s); clip tai cho -> CP-stepping vo nghia (CP ~ COM,
        # got dat truoc ~30 cm trong khi COM dung yen).
        _net = float(np.linalg.norm(cd['com_s'][-1][[0, 2]] - cd['com_s'][0][[0, 2]]))
        _vm = float(np.linalg.norm(cd['vel'][:, [0, 2]], axis=1).mean())
        if _net < 0.30 and _vm < 0.30:
            n_inplace += 1
            continue
        for s, fd in cd['feet'].items():
            for pf in fd['plants']:
                if pf == 0:
                    continue  # plant gia o frame 0, khong phai heel-strike
                n_strike += 1
                f = fd['fp'][pf][[0, 2]]
                fl = cd['foot_len']
                tp = fd['tp'][pf][[0, 2]]
                fwd = tp - f
                nn = float(np.linalg.norm(fwd))
                fwd = fwd / nn if nn > 1e-6 else np.array([0.0, 1.0])
                heel = f - fwd * (0.5 * fl)
                dmm = float(np.linalg.norm(cd['xi'][pf] - heel) * 1000.0)
                if worst is None or dmm > worst[0]:
                    worst = (dmm, cd['name'], pf, s)
    if worst is None:
        _pha_add(R, 'GEN_PH_capture_next_step', 'Capture Point vs buoc tiep theo (PHYS-04)',
                 'INFO', 'không áp dụng',
                 ('cac clip Walk/Run deu TAI CHO (COM net < 0,3 m, v TB < 0,3 m/s) '
                  '— CP-stepping khong ap dung, khong phai loi'
                  if n_inplace else 'khong co clip Walk/Run hoac khong co heel-strike nao de do')
                 if n_strike == 0 else 'khong du du lieu')
    else:
        # mean tren cac strike cua clip te nhat
        dmm, clip, f, s = worst
        vals = []
        for cd in clips:
            if cd['name'] != clip:
                continue
            for ss, fd in cd['feet'].items():
                for pf in fd['plants']:
                    if pf == 0:
                        continue
                    fp = fd['fp'][pf][[0, 2]]
                    tp = fd['tp'][pf][[0, 2]]
                    fwd = tp - fp
                    nn = float(np.linalg.norm(fwd))
                    fwd = fwd / nn if nn > 1e-6 else np.array([0.0, 1.0])
                    heel = fp - fwd * (0.5 * cd['foot_len'])
                    vals.append(float(np.linalg.norm(cd['xi'][pf] - heel) * 1000.0))
        mean = float(np.mean(vals)) if vals else 0.0
        _pha_add(R, 'GEN_PH_capture_next_step', 'Capture Point vs buoc tiep theo (PHYS-04)',
                 _pha_sev(dmm, PH04_DIST_WARN_MM, PH04_DIST_FAIL_MM),
                 f'max {dmm:.0f} mm',
                 f'clip {clip}: khoang cach Capture Point -> got vua dat max {dmm:.0f} mm '
                 f'(mean {mean:.0f} mm / {len(vals)} strike; nguong WARN max > '
                 f'{PH04_DIST_WARN_MM:.0f} mm, FAIL max > {PH04_DIST_FAIL_MM:.0f} mm); '
                 f'strike te nhat chan {s} f{f} (chi cham clip di chuyen that)',
                 clip)
    # PHYS-05: COM sway luc dung yen (clip Idle hoac ca 2 chan planted + root cham)
    worst = None  # (range_mm, clip, rx_mm, rz_mm)
    for cd in clips:
        if not _IDLE_RE.search(cd['name']):
            continue
        com = cd['com_s']
        rx = float((com[:, 0].max() - com[:, 0].min()) * 1000.0)
        rz = float((com[:, 2].max() - com[:, 2].min()) * 1000.0)
        rg = max(rx, rz)
        if worst is None or rg > worst[0]:
            worst = (rg, cd['name'], rx, rz)
    if worst is None:
        _pha_add(R, 'GEN_PH_com_sway_idle', 'COM sway luc dung yen (PHYS-05)',
                 'INFO', 'không áp dụng',
                 'khong co clip Idle/dung yen (idle|stand|rest|breath) de do sway')
    else:
        rg, clip, rx, rz = worst
        _pha_add(R, 'GEN_PH_com_sway_idle', 'COM sway luc dung yen (PHYS-05)',
                 _pha_sev(rg, PH05_SWAY_WARN_MM, PH05_SWAY_FAIL_MM),
                 f'range {rg:.1f} mm',
                 f'clip {clip}: range COM XZ max {rg:.1f} mm (X {rx:.1f} mm, Z {rz:.1f} mm; '
                 f'nguong WARN > {PH05_SWAY_WARN_MM:.0f} mm, FAIL > {PH05_SWAY_FAIL_MM:.0f} mm; '
                 f'~{rg / (H * 1000) * 100:.1f}%H; nguoi that sway ~5-10 mm) — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-06: COM height bob theo chu ky (Walk/Run; do RANGE, khong dung mean guard)
    worst = None  # (sev_rank, bob_mm, clip, kind, n_cycles)
    for cd in clips:
        is_run = bool(_RUN_RE.search(cd['name']))
        is_walk = bool(_WALK_RE.search(cd['name']))
        if not (is_run or is_walk):
            continue
        kind = 'Run' if is_run else 'Walk'
        # Chu ky = giua 2 plant lien tiep cua cung 1 chan (lay chan co nhieu plant nhat).
        best_side = None
        for s, fd in cd['feet'].items():
            if best_side is None or len(fd['plants']) > len(cd['feet'][best_side]['plants']):
                best_side = s
        bobs = []
        if best_side is not None:
            pl = cd['feet'][best_side]['plants']
            for a, b in zip(pl[:-1], pl[1:]):
                if b - a >= 3:
                    seg = cd['com_s'][a:b, 1]
                    bobs.append(float((seg.max() - seg.min()) * 1000.0))
        if not bobs:
            seg = cd['com_s'][:, 1]
            bobs = [float((seg.max() - seg.min()) * 1000.0)]
        bob = float(np.mean(bobs))
        wl, wh = PH06_RUN_WARN if is_run else PH06_WALK_WARN
        fl, fh = PH06_RUN_FAIL if is_run else PH06_WALK_FAIL
        sev = _pha_range_sev(bob, wl, wh, fl, fh)
        rank = {'PASS': 0, 'WARN': 1, 'FAIL': 2}[sev]
        if worst is None or rank > worst[0] or (rank == worst[0] and abs(bob - (wl + wh) / 2) > abs(worst[1] - (wl + wh) / 2)):
            worst = (rank, bob, cd['name'], kind, len(bobs), sev)
    if worst is None:
        _pha_add(R, 'GEN_PH_com_height_bob', 'COM height bob luc di (PHYS-06)',
                 'INFO', 'không áp dụng', 'khong co clip Walk/Run de do bob COM')
    else:
        _, bob, clip, kind, ncyc, sev = worst
        wl, wh = PH06_RUN_WARN if kind == 'Run' else PH06_WALK_WARN
        fl, fh = PH06_RUN_FAIL if kind == 'Run' else PH06_WALK_FAIL
        _pha_add(R, 'GEN_PH_com_height_bob', 'COM height bob luc di (PHYS-06)',
                 sev, f'{kind} bob {bob:.1f} mm',
                 f'clip {clip} ({kind}): range COM height trung binh/chu ky {bob:.1f} mm '
                 f'({ncyc} chu ky; nguong {kind} WARN ngoai {wl:.0f}-{wh:.0f} mm, '
                 f'FAIL ngoai {fl:.0f}-{fh:.0f} mm; ~{bob / (H * 1000) * 100:.1f}%H). '
                 f'Do RANGE theo chu ky — KHONG dung nguong mean cua GEN_AS_com_height_guard '
                 f'(SS3.2) — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-07: Step width luc double-support (Walk/Run)
    worst = None  # (mean_mm, min_mm, clip, n_ds)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        if len(cd['feet']) < 2:
            continue
        # DS theo ONGROUND (chi cao do): planted kem cua toc do lam
        # mat DS cua di bo tai cho (dsP 0% tren v4 Walk).
        ds = cd['feet']['L']['onground'] & cd['feet']['R']['onground']
        if ds.sum() < 2:
            continue
        # Huong tien: huong MUI CHAN trung binh (ankle->toe) luc DS — huong
        # mat cua nhan vat; fallback van toc COM, fallback +Z. (Khong dung
        # huong buoc chan: di bo tai cho chan dat lai gan nhu cu nen vector
        # buoc doi ben ~ huong LIEN CHAN, lech 90 do so voi huong tien that
        # — v4 Walk buoc doc X trong khi mat huong +Z. Khong dung van toc
        # COM lam chinh: clip tai cho v ~ 0.)
        heading = None
        _tdirs = []
        for _s, _fd in cd['feet'].items():
            _v = _fd['tp'][ds][:, [0, 2]] - _fd['fp'][ds][:, [0, 2]]
            _n = np.linalg.norm(_v, axis=1)
            _ok = _n > 1e-6
            if _ok.any():
                _u = _v[_ok] / _n[_ok][:, None]
                _tdirs.append(_u.mean(axis=0))
        if _tdirs:
            _h = np.mean(_tdirs, axis=0)
            if np.linalg.norm(_h) > 1e-6:
                heading = _h / np.linalg.norm(_h)
        if heading is None:
            vmean = cd['vel'][:, [0, 2]].mean(axis=0)
            if np.linalg.norm(vmean) >= 1e-6:
                heading = vmean / np.linalg.norm(vmean)
        if heading is None:
            heading = np.array([0.0, 1.0])
        lat = np.array([-heading[1], heading[0]])
        # Chon dau sao cho chan L co lateral (+) o frame dau.
        l0 = float(np.dot(cd['feet']['L']['fp'][0][[0, 2]], lat))
        r0 = float(np.dot(cd['feet']['R']['fp'][0][[0, 2]], lat))
        if l0 < r0:
            lat = -lat
        w = []
        for t in np.where(ds)[0]:
            hl = cd['feet']['L']['fp'][t][[0, 2]]
            hr = cd['feet']['R']['fp'][t][[0, 2]]
            w.append(float(np.dot(hl - hr, lat) * 1000.0))
        w = np.array(w)
        mean, mn = float(w.mean()), float(w.min())
        if worst is None or (mn < 0 and (worst[1] >= 0 or mn < worst[1])) or (
                worst[1] >= 0 and abs(mean - 100.0) > abs(worst[0] - 100.0)):
            worst = (mean, mn, cd['name'], int(ds.sum()))
    if worst is None:
        _pha_add(R, 'GEN_PH_step_width', 'Step width (PHYS-07)',
                 'INFO', 'không áp dụng',
                 'khong co clip Walk/Run co double-support de do step width')
    else:
        mean, mn, clip, nds = worst
        sev = 'FAIL' if (mn < 0 or mean > PH07_WIDTH_FAIL_HI_MM) else _pha_range_sev(
            mean, PH07_WIDTH_WARN[0], PH07_WIDTH_WARN[1], 0.0, PH07_WIDTH_FAIL_HI_MM)
        _pha_add(R, 'GEN_PH_step_width', 'Step width (PHYS-07)',
                 sev, f'mean {mean:.0f} mm',
                 f'clip {clip}: step width trung binh {mean:.0f} mm, nho nhat {mn:.0f} mm '
                 f'({nds} frame double-support; nguong WARN ngoai '
                 f'{PH07_WIDTH_WARN[0]:.0f}-{PH07_WIDTH_WARN[1]:.0f} mm, FAIL got bat cheo '
                 f'(min < 0 mm) hoac > {PH07_WIDTH_FAIL_HI_MM:.0f} mm; chuan gait 50-150 mm) '
                 f'(huong tien theo mui chan, DS theo onground)',
                 clip)
    # PHYS-08: COM projection ngoai de do luc dung yen
    worst = None  # (pct_out, clip, n_out, n_stand)
    for cd in clips:
        if len(cd['feet']) < 2:
            continue
        both = cd['feet']['L']['onground'] & cd['feet']['R']['onground']
        slow = np.linalg.norm(cd['vel'][:, [0, 2]], axis=1) < 0.05
        stand = both & slow if not _IDLE_RE.search(cd['name']) else both
        # Chi cham doan dung yen KE0 DAI >= 15 frame lien tiep; clip khong
        # phai Idle phai co >= 80% frame dung yen (Jump co doan crouch bi
        # tinh nham thanh "dung" neu khong gate).
        _spans = ph_spans(stand)
        stand = np.zeros_like(stand)
        for _a, _b in _spans:
            if _b - _a >= 15:
                stand[_a:_b] = True
        if stand.sum() == 0:
            continue
        if not _IDLE_RE.search(cd['name']) and stand.mean() < 0.80:
            continue
        out = stand & (~cd['in_com'])
        pct = float(out.sum() / stand.sum())
        f = int(np.argmax(out)) if out.any() else -1
        if worst is None or pct > worst[0]:
            worst = (pct, cd['name'], int(out.sum()), int(stand.sum()), f)
    if worst is None:
        _pha_add(R, 'GEN_PH_com_projection_idle', 'COM projection ngoai de do luc dung (PHYS-08)',
                 'INFO', 'không đo được',
                 'khong co doan dung yen >= 15 frame lien tiep (clip Idle hoac >= 80% frame dung yen) de do COM projection')
    else:
        pct, clip, nout, ns, f = worst
        _pha_add(R, 'GEN_PH_com_projection_idle', 'COM projection ngoai de do luc dung (PHYS-08)',
                 _pha_sev(pct, PH08_OUT_WARN, PH08_OUT_FAIL),
                 f'{pct * 100:.1f}% frame ngoai',
                 f'clip {clip}: {nout}/{ns} frame dung yen COM projection ngoai polygon '
                 f'({pct * 100:.1f}%, nguong WARN > {PH08_OUT_WARN * 100:.0f}%, '
                 f'FAIL > {PH08_OUT_FAIL * 100:.0f}%)'
                 + (f'; frame vi pham dau tien f{f}' if f >= 0 else '')
                 + ' (chi doan dung yen >= 15 frame lien tiep)',
                 clip)
    # PHYS-09: ZMP nhay dot ngot giua 2 frame (mm/frame, chi frame grounded lien tiep)
    worst = None  # (max_jump_mm, clip, frame)
    for cd in clips:
        g = cd['grounded'] & cd['valid']
        if g.sum() < 2:
            continue
        dz = np.linalg.norm(np.diff(cd['zmp'], axis=0), axis=1) * 1000.0
        both = g[:-1] & g[1:]
        if not both.any():
            continue
        j = float(dz[both].max())
        f = int(np.argmax(np.where(both, dz, -1.0))) + 1
        if worst is None or j > worst[0]:
            worst = (j, cd['name'], f)
    if worst is None:
        _pha_add(R, 'GEN_PH_zmp_jump', 'ZMP nhay dot ngot giua 2 frame (PHYS-09)',
                 'INFO', 'không đo được', 'khong co cap frame grounded lien tiep de do ΔZMP')
    else:
        j, clip, f = worst
        _pha_add(R, 'GEN_PH_zmp_jump', 'ZMP nhay dot ngot giua 2 frame (PHYS-09)',
                 _pha_sev(j, PH09_JUMP_WARN_MM, PH09_JUMP_FAIL_MM),
                 f'max {j:.0f} mm/frame',
                 f'clip {clip}: max |ΔZMP| {j:.0f} mm/frame @30fps (nguong WARN > '
                 f'{PH09_JUMP_WARN_MM:.0f}, FAIL > {PH09_JUMP_FAIL_MM:.0f} mm/frame); '
                 f'frame nhay manh nhat f{f} — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-10: |CMP - ZMP| max luc grounded (moment quanh COM)
    worst = None  # (max_mm, clip, frame)
    for cd in clips:
        g = cd['grounded'] & cd['valid']
        if g.sum() == 0:
            continue
        d = np.linalg.norm(cd['cmp'] - cd['zmp'], axis=1) * 1000.0
        dg = d[g]
        dg = dg[np.isfinite(dg)]
        if len(dg) == 0:
            continue
        mx = float(dg.max())
        f = int(np.nanargmax(np.where(g, d, np.nan)))
        if worst is None or mx > worst[0]:
            worst = (mx, cd['name'], f)
    if worst is None:
        _pha_add(R, 'GEN_PH_cmp_zmp', 'Net moment quanh COM (CMP-ZMP) (PHYS-10)',
                 'INFO', 'không đo được',
                 'khong tinh duoc CMP (GRF proxy Fy <= 1 m/s2 hoac khong co frame grounded)')
    else:
        mx, clip, f = worst
        _pha_add(R, 'GEN_PH_cmp_zmp', 'Net moment quanh COM (CMP-ZMP) (PHYS-10)',
                 _pha_sev(mx, PH10_CMP_WARN_MM, PH10_CMP_FAIL_MM),
                 f'max {mx:.0f} mm',
                 f'clip {clip}: max |CMP-ZMP| {mx:.0f} mm luc grounded (nguong WARN > '
                 f'{PH10_CMP_WARN_MM:.0f} mm, FAIL > {PH10_CMP_FAIL_MM:.0f} mm); '
                 f'CMP = giao cua duong qua COM // GRF proxy m*(g+a_com) voi mat dat '
                 f'(Herr & Popovic 2008); frame lech nhat f{f} — DE XUAT, cho hieu chinh',
                 clip)


# ----------------------------------------------------------------------------
# Mang B — Tiep xuc dat / dang di (PHYS-11..20)
# ----------------------------------------------------------------------------
def _pha_gait_cycles(cd):
    """Chu ky di: list (start, end) tu plant lien tiep cua chan co nhieu plant nhat.

    Loai chu ky cut (ngan hon 0,5x median — thuong do clip bat dau giua chung
    1 buoc, vd chu ky dau chi 16 frame trong khi chu ky day du 30 frame)."""
    best = None
    for s, fd in cd['feet'].items():
        if best is None or len(fd['plants']) > len(best[1]):
            best = (s, fd['plants'])
    if best is None or len(best[1]) < 2:
        return []
    pl = best[1]
    if pl[0] == 0:
        # Plant o frame 0 chi la trang thai ban dau (chan da cham dat truoc
        # clip), khong phai heel-strike that -> bo de khoi tao chu ky cut.
        pl = pl[1:]
    if len(pl) < 2:
        return []
    cyc = list(zip(pl[:-1], pl[1:]))
    lens = [b - a for a, b in cyc]
    med = float(np.median(lens)) if lens else 0
    if med <= 0:
        return cyc
    return [(a, b) for a, b in cyc if (b - a) >= 0.5 * med]


def _pha_steps(cd):
    """Buoc chan: tu moi heel-strike (plant) ke tiep doi ben.

    Tra list dict(side_from, side_to, f0, f1, length_mm, time_s)."""
    ev = []
    for s, fd in cd['feet'].items():
        for pf in fd['plants']:
            ev.append((pf, s))
    ev.sort()
    out = []
    for (f0, s0), (f1, s1) in zip(ev[:-1], ev[1:]):
        if s0 == s1 or f1 <= f0:
            continue
        p0 = cd['feet'][s0]['fp'][f0][[0, 2]]
        p1 = cd['feet'][s1]['fp'][f1][[0, 2]]
        out.append(dict(f0=f0, f1=f1, s0=s0, s1=s1,
                        length_mm=float(np.linalg.norm(p1 - p0) * 1000.0),
                        time_s=(f1 - f0) * DT))
    return out


def _pha_rules_b(R, clips, H, rest_ang=None):
    # PHYS-11: Stance/swing ratio (chi Walk)
    worst = None  # (dev, stance_L, stance_R, clip, diff)
    for cd in clips:
        if not _WALK_RE.search(cd['name']):
            continue
        cyc = _pha_gait_cycles(cd)
        fb = False
        if not cyc:
            # Khong du chu ky (vd Walk chi 2 strike): dung ti le onground
            # ca clip — dinh nghia stance chuan theo cao do (chan truot van
            # la stance; planted do ca toc do nen do thap hon that).
            st = {s: float(fd['onground'].mean()) for s, fd in cd['feet'].items()}
            fb = True
        else:
            st = {}
            for s, fd in cd['feet'].items():
                vals = []
                for a, b in cyc:
                    if b - a < 2:
                        continue
                    vals.append(float(fd['planted'][a:b].mean()))
                if vals:
                    st[s] = float(np.mean(vals))
        if len(st) < 1:
            continue
        m = float(np.mean(list(st.values())))
        diff = abs(st.get('L', m) - st.get('R', m)) if len(st) == 2 else 0.0
        dev = max(0.0, PH11_STANCE_WARN[0] - m, m - PH11_STANCE_WARN[1])
        if worst is None or dev > worst[0]:
            worst = (dev, st.get('L'), st.get('R'), cd['name'], diff, m, fb)
    if worst is None:
        _pha_add(R, 'GEN_PH_stance_swing_ratio', 'Stance/swing ratio (PHYS-11)',
                 'INFO', 'không áp dụng',
                 'khong co clip Walk co du chu ky de tach stance/swing')
    else:
        _, sl, sr, clip, diff, m, fb = worst
        sev = _pha_range_sev(m, PH11_STANCE_WARN[0], PH11_STANCE_WARN[1],
                             PH11_STANCE_FAIL[0], PH11_STANCE_FAIL[1])
        if diff > 0.10 and sev == 'PASS':
            sev = 'WARN'
        _pha_add(R, 'GEN_PH_stance_swing_ratio', 'Stance/swing ratio (PHYS-11)',
                 sev, f'stance {m * 100:.0f}%',
                 f'clip {clip}: stance trung binh {m * 100:.1f}% '
                 f'(L {sl * 100:.1f}%' + (f', R {sr * 100:.1f}%, chenh L/R {diff * 100:.1f}%' if sr is not None else '')
                 + f'; chuan gait stance 60% / swing 40%; nguong WARN ngoai '
                 f'{PH11_STANCE_WARN[0] * 100:.0f}-{PH11_STANCE_WARN[1] * 100:.0f}%, '
                 f'FAIL ngoai {PH11_STANCE_FAIL[0] * 100:.0f}-{PH11_STANCE_FAIL[1] * 100:.0f}%)'
                 + ('; do bang onground ca clip (khong du chu ky)' if fb else '')
                 + ' — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-12: Double-support ratio luc di (chi Walk)
    worst = None  # (dev, ds, clip)
    for cd in clips:
        if not _WALK_RE.search(cd['name']) or len(cd['feet']) < 2:
            continue
        # Dung ONGROUND (chi cao do): cua toc do 120 mm/s cua planted
        # giet mat DS ngan giua 2 buoc (dsP 0-9% vs dsO 17-59%).
        ds = float((cd['feet']['L']['onground'] & cd['feet']['R']['onground']).mean())
        dev = max(0.0, PH12_DS_WARN[0] - ds, ds - PH12_DS_WARN[1])
        if worst is None or dev > worst[0]:
            worst = (dev, ds, cd['name'])
    if worst is None:
        _pha_add(R, 'GEN_PH_double_support_ratio', 'Double-support ratio luc di (PHYS-12)',
                 'INFO', 'không áp dụng', 'khong co clip Walk co ca 2 chan de do double-support')
    else:
        _, ds, clip = worst
        _pha_add(R, 'GEN_PH_double_support_ratio', 'Double-support ratio luc di (PHYS-12)',
                 _pha_range_sev(ds, PH12_DS_WARN[0], PH12_DS_WARN[1],
                                PH12_DS_FAIL[0], PH12_DS_FAIL[1]),
                 f'{ds * 100:.1f}% frame',
                 f'clip {clip}: double-support {ds * 100:.1f}% frame (chuan gait ~20% = 2x10%; '
                 f'nguong WARN ngoai {PH12_DS_WARN[0] * 100:.0f}-{PH12_DS_WARN[1] * 100:.0f}%, '
                 f'FAIL ngoai {PH12_DS_FAIL[0] * 100:.0f}-{PH12_DS_FAIL[1] * 100:.0f}%) '
                 f'— DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-13: Float-phase consistency luc chay (chi Run)
    worst = None  # (cv, float_pct, clip, n_spans)
    for cd in clips:
        if not _RUN_RE.search(cd['name']) or len(cd['feet']) < 2:
            continue
        air = ~cd['feet']['L']['onground'] & ~cd['feet']['R']['onground']
        spans = ph_spans(air)
        lens = [b - a for a, b in spans if b - a >= 1]
        if len(lens) < 3:
            continue
        cv = pha_cv(lens)
        fp = float(air.mean())
        if worst is None or (cv is not None and cv > (worst[0] or 0)):
            worst = (cv, fp, cd['name'], len(lens))
    if worst is None:
        _pha_add(R, 'GEN_PH_float_consistency', 'Float-phase consistency luc chay (PHYS-13)',
                 'INFO', 'không áp dụng',
                 'khong co clip Run co >= 3 span bay de do do deu float-phase')
    else:
        cv, fp, clip, nsp = worst
        _pha_add(R, 'GEN_PH_float_consistency', 'Float-phase consistency luc chay (PHYS-13)',
                 _pha_sev(cv, PH13_CV_WARN, PH13_CV_FAIL),
                 f'CV {cv * 100:.1f}%',
                 f'clip {clip}: CV do dai span bay {cv * 100:.1f}% ({nsp} span, float '
                 f'{fp * 100:.1f}% frame; nguong WARN CV > {PH13_CV_WARN * 100:.0f}%, '
                 f'FAIL CV > {PH13_CV_FAIL * 100:.0f}%) — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-14: Foot strike angle (Walk/Run)
    worst = None  # (dev, mean_deg, pct_bad, clip, worst_frame, worst_deg)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        angs = []
        wf = (-1, 0.0)
        for s, fd in cd['feet'].items():
            for pf in fd['plants']:
                if pf == 0:
                    continue  # plant gia o frame 0
                v = fd['tp'][pf] - fd['fp'][pf]  # ankle -> toe
                horiz = float(np.linalg.norm(v[[0, 2]]))
                deg = float(math.degrees(math.atan2(v[1], horiz + 1e-12)))
                # Tru goc nghi (ban chan phang co san -15..-32 do tuy rig):
                # goc tuyet doi do hinh dang ban chan, khong phai strike.
                if rest_ang and s in rest_ang:
                    deg -= rest_ang[s]
                angs.append(deg)
                if deg < wf[1]:
                    wf = (pf, deg)
        if not angs:
            continue
        mean = float(np.mean(angs))
        bad = float(np.mean([a < PH14_STRIKE_WARN[0] or a > PH14_STRIKE_WARN[1] for a in angs]))
        dev = max(0.0, PH14_STRIKE_WARN[0] - mean, mean - PH14_STRIKE_WARN[1])
        if worst is None or dev > worst[0]:
            worst = (dev, mean, bad, cd['name'], wf[0], wf[1], len(angs))
    if worst is None:
        _pha_add(R, 'GEN_PH_foot_strike_angle', 'Foot strike angle (PHYS-14)',
                 'INFO', 'không áp dụng', 'khong co clip Walk/Run co heel-strike de do goc ban chan')
    else:
        _, mean, bad, clip, wf, wdeg, nst = worst
        sev = 'FAIL' if mean < PH14_STRIKE_FAIL_DEG else _pha_range_sev(
            mean, PH14_STRIKE_WARN[0], PH14_STRIKE_WARN[1], PH14_STRIKE_FAIL_DEG, 45.0)
        _pha_add(R, 'GEN_PH_foot_strike_angle', 'Foot strike angle (PHYS-14)',
                 sev, f'mean {mean:.1f}°',
                 f'clip {clip}: goc ankle->toe luc heel-strike trung binh {mean:.1f} deg '
                 f'(TUONG DOI sau khi tru goc nghi'
                 + (f" L {rest_ang.get('L', float('nan')):.1f} deg / R {rest_ang.get('R', float('nan')):.1f} deg" if rest_ang else ' — khong co goc nghi')
                 + f'; {nst} strike, {bad * 100:.0f}% strike ngoai 0-30 deg; nguong Walk WARN ngoai '
                 f'{PH14_STRIKE_WARN[0]:.0f}-{PH14_STRIKE_WARN[1]:.0f} deg, FAIL mean < '
                 f'{PH14_STRIKE_FAIL_DEG:.0f} deg)'
                 + (f'; strike xau nhat f{wf} ({wdeg:.1f} deg)' if wf >= 0 else '')
                 + ' — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-15: COP progression got->mui (Walk/Run). Proxy: COP ~ ZMP trong stance
    # (ZMP la COP khi moment quanh COM ~ 0 — Herr & Popovic 2008); frac = vi tri
    # ZMP noi suy got->mui, CLAMP vao [0,1] doan ban chan. COP that luon nam
    # trong ban chan; neu dung COM truc tiep thi COM di ~2-3 lan chieu dai ban
    # chan trong stance nen proxy do sai. Ghi ro la proxy (khong co force plate).
    worst = None  # (travel_frac, signed_frac, clip, n_stance, worst_frame)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        travels = []
        signed = []
        wf = (-1, 0.0)
        for s, fd in cd['feet'].items():
            for a, b in zip(fd['plants'], fd['lifts']):
                if b - a < 3 or a == 0:
                    continue  # stance bi cat dau clip
                fr = []
                for t in range(a, b):
                    f = fd['fp'][t][[0, 2]]
                    tp = fd['tp'][t][[0, 2]]
                    axis = tp - f
                    L = float(np.linalg.norm(axis))
                    if L < 1e-6:
                        continue
                    axis = axis / L
                    heel = f - axis * (0.5 * cd['foot_len'])
                    frac = float(np.dot(cd['zmp'][t] - heel, axis) / cd['foot_len'])
                    fr.append(float(np.clip(frac, 0.0, 1.0)))
                if len(fr) >= 3:
                    tr = float(max(fr) - min(fr))
                    travels.append(tr)
                    signed.append(float(fr[-1] - fr[0]))
                    if tr < wf[1] or wf[0] < 0:
                        wf = (a, tr)
        if travels:
            mean_tr = float(np.mean(travels))
            mean_sg = float(np.mean(signed))
            if worst is None or mean_tr < worst[0]:
                worst = (mean_tr, mean_sg, cd['name'], len(travels), wf[0])
    if worst is None:
        _pha_add(R, 'GEN_PH_cop_progression', 'COP progression got->mui (PHYS-15)',
                 'INFO', 'không đo được', 'khong co stance du dai (>= 3 frame) de do COP proxy')
    else:
        tr, sg, clip, nst, wf = worst
        rev = sg < -0.20  # COP chay nguoc: cuoi stance gan got hon dau stance
        sev = 'FAIL' if (tr < PH15_COP_FAIL or rev) else _pha_sev(
            tr, PH15_COP_WARN, 1e9, higher_bad=False)
        _pha_add(R, 'GEN_PH_cop_progression', 'COP progression got->mui (PHYS-15)',
                 sev, f'{tr * 100:.0f}% chieu dai ban chan',
                 f'clip {clip}: COP proxy (ZMP clamp vao ban chan) di trung binh '
                 f'{tr * 100:.0f}% chieu dai ban chan / stance '
                 f'(dich chuyen rong {sg * 100:+.0f}% — am = di nguoc ve got; {nst} stance; '
                 f'nguong WARN < {PH15_COP_WARN * 100:.0f}%, FAIL < '
                 f'{PH15_COP_FAIL * 100:.0f}% hoac di nguoc). Proxy: ZMP ~ COP trong stance '
                 f'(khong co force plate — ghi ro la proxy)'
                 + (f'; stance kem nhat bat dau f{wf}' if wf >= 0 else '')
                 + ' — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-16: Step length / step time symmetry (Walk/Run)
    worst = None  # (asym, clip, len_asym, time_asym, n_steps)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        steps = _pha_steps(cd)
        if len(steps) < 2:
            continue
        lr = [s for s in steps if (s['s0'], s['s1']) == ('L', 'R')]
        rl = [s for s in steps if (s['s0'], s['s1']) == ('R', 'L')]
        if not lr or not rl:
            continue
        ml = float(np.mean([s['length_mm'] for s in lr]))
        mr = float(np.mean([s['length_mm'] for s in rl]))
        tl = float(np.mean([s['time_s'] for s in lr]))
        tr_ = float(np.mean([s['time_s'] for s in rl]))
        la = abs(ml - mr) / max((ml + mr) / 2, 1e-9)
        ta = abs(tl - tr_) / max((tl + tr_) / 2, 1e-9)
        asym = max(la, ta)
        if worst is None or asym > worst[0]:
            worst = (asym, cd['name'], la, ta, len(steps))
    if worst is None:
        _pha_add(R, 'GEN_PH_step_symmetry', 'Step length/time symmetry (PHYS-16)',
                 'INFO', 'không áp dụng',
                 'khong co clip Walk/Run co >= 2 buoc (1 moi huong) de do doi xung step')
    else:
        asym, clip, la, ta, nst = worst
        _pha_add(R, 'GEN_PH_step_symmetry', 'Step length/time symmetry (PHYS-16)',
                 _pha_sev(asym, PH16_ASYM_WARN, PH16_ASYM_FAIL),
                 f'lech {asym * 100:.1f}%',
                 f'clip {clip}: lech L/R lon nhat {asym * 100:.1f}% (step length {la * 100:.1f}%, '
                 f'step time {ta * 100:.1f}%; {nst} buoc; nguong WARN > {PH16_ASYM_WARN * 100:.0f}%, '
                 f'FAIL > {PH16_ASYM_FAIL * 100:.0f}%) — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-17: Cadence x step length = van toc COM (Walk/Run)
    worst = None  # (dev, clip, v_com, v_pred, cadence, step_mm)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        steps = _pha_steps(cd)
        if len(steps) < 2:
            continue
        cad = 60.0 / float(np.mean([s['time_s'] for s in steps]))  # buoc/phut
        step_m = float(np.mean([s['length_mm'] for s in steps]) / 1000.0)
        v_pred = step_m * cad / 60.0
        v_com = float(np.mean(np.linalg.norm(cd['vel'][:, [0, 2]], axis=1)))
        if v_pred < 1e-6:
            continue
        dev = abs(v_com - v_pred) / v_pred
        if worst is None or dev > worst[0]:
            worst = (dev, cd['name'], v_com, v_pred, cad, step_m * 1000.0)
    if worst is None:
        _pha_add(R, 'GEN_PH_cadence_step_velocity', 'Cadence x step = van toc COM (PHYS-17)',
                 'INFO', 'không áp dụng', 'khong co clip Walk/Run co du buoc de khoa dang thuc 3 dai luong')
    else:
        dev, clip, vc, vp, cad, step = worst
        _pha_add(R, 'GEN_PH_cadence_step_velocity', 'Cadence x step = van toc COM (PHYS-17)',
                 _pha_sev(dev, PH17_DEV_WARN, PH17_DEV_FAIL),
                 f'lech {dev * 100:.1f}%',
                 f'clip {clip}: van toc COM {vc:.2f} m/s vs step_length x cadence/60 = '
                 f'{step:.0f} mm x {cad:.0f} buoc/phut / 60 = {vp:.2f} m/s '
                 f'(lech {dev * 100:.1f}%; nguong WARN > {PH17_DEV_WARN * 100:.0f}%, '
                 f'FAIL > {PH17_DEV_FAIL * 100:.0f}%)'
                 + ('. Clip TAI CHO: chan "dang le" di duoc '
                    f'{vp:.2f} m/s nhung COM dung yen — step x cadence do quang duong chan, '
                    f'root motion phai do game cong them; lech cao la dung su that cua clip '
                    f'tai cho, khong phai loi do' if vc < 0.05 else ''),
                 clip)
    # PHYS-18: GRF curve hinh M luc di (chi Walk; GRF proxy = (g + a_y)/g, BW)
    worst = None  # (m_frac, min_mid_bw, clip, n_stance)
    for cd in clips:
        if not _WALK_RE.search(cd['name']):
            continue
        grf = (G + cd['acc'][:, 1]) / G  # BW, da lam muot SG5
        m_count = 0
        n_st = 0
        min_mid = float('inf')
        for s, fd in cd['feet'].items():
            for a, b in zip(fd['plants'], fd['lifts']):
                if b - a < 6:
                    continue
                n_st += 1
                seg = grf[a:b]
                k = len(seg)
                p1 = float(seg[:max(1, int(k * 0.4))].max())
                valley = float(seg[int(k * 0.3):int(k * 0.7)].min())
                p2 = float(seg[int(k * 0.6):].max())
                min_mid = min(min_mid, valley)
                if valley > 0.05 and p1 / valley >= PH18_PEAK_RATIO_WARN and p2 / valley >= PH18_PEAK_RATIO_WARN:
                    m_count += 1
        if n_st == 0:
            continue
        m_frac = m_count / n_st
        if worst is None or m_frac < worst[0]:
            worst = (m_frac, min_mid, cd['name'], n_st)
    if worst is None:
        _pha_add(R, 'GEN_PH_grf_m_shape', 'GRF curve hinh M luc di (PHYS-18)',
                 'INFO', 'không áp dụng', 'khong co clip Walk co stance >= 6 frame de do duong cong GRF')
    else:
        mf, mid, clip, nst = worst
        sev = 'FAIL' if mid < PH18_GRF_FAIL_BW else _pha_sev(
            mf, 0.5, 0.25, higher_bad=False)
        _pha_add(R, 'GEN_PH_grf_m_shape', 'GRF curve hinh M luc di (PHYS-18)',
                 sev, f'{mf * 100:.0f}% stance hinh M',
                 f'clip {clip}: {mf * 100:.0f}% stance co 2 peak ro (peak/valley >= '
                 f'{PH18_PEAK_RATIO_WARN}; {nst} stance); GRF proxy giua stance thap nhat '
                 f'{mid:.2f} BW (nguong FAIL < {PH18_GRF_FAIL_BW} BW). GRF proxy = '
                 f'(g + a_y_com)/g, COM accel da lam muot SG5 — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-19: Swing foot clearance (Walk/Run; CHI do toe LUC SWING, co gate)
    worst = None  # (min_clear_mm, max_swing_mm, clip, worst_frame)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        is_walk = bool(_WALK_RE.search(cd['name']))
        min_clear = float('inf')
        max_swing = 0.0
        wf = -1
        n_sw = 0
        for s, fd in cd['feet'].items():
            swing = ~fd['planted']
            spans = ph_spans(swing)
            for a, b in spans:
                if b - a < 2:
                    continue
                n_sw += 1
                toe_h = (fd['tp'][a:b, 1] - cd['floor']) * 1000.0  # mm tren san
                mid = toe_h[len(toe_h) // 2]
                if mid < min_clear:
                    min_clear, wf = float(mid), a + len(toe_h) // 2
                mx = float(toe_h.max())
                if mx > max_swing:
                    max_swing = mx
                # Xuyen san luc swing = toe_h < 0 o bat ky frame swing nao.
                if float(toe_h.min()) < min_clear and float(toe_h.min()) < 0:
                    min_clear = float(toe_h.min())
                    wf = a + int(np.argmin(toe_h))
        if n_sw == 0:
            continue
        if worst is None or min_clear < worst[0]:
            worst = (min_clear, max_swing, cd['name'], wf, is_walk)
    if worst is None:
        _pha_add(R, 'GEN_PH_swing_foot_clearance', 'Swing foot clearance (PHYS-19)',
                 'INFO', 'không áp dụng', 'khong co clip Walk/Run co swing span de do toe clearance')
    else:
        mc, ms, clip, wf, is_walk = worst
        if mc < 0:
            sev = 'FAIL'
        elif mc < PH19_CLEAR_WARN_MM or (is_walk and ms > PH19_SWINGHI_WARN_MM):
            sev = 'WARN'
        else:
            sev = 'PASS'
        _pha_add(R, 'GEN_PH_swing_foot_clearance', 'Swing foot clearance (PHYS-19)',
                 sev, f'min clearance {mc:.1f} mm',
                 f'clip {clip}: min clearance toe luc giua swing {mc:.1f} mm, max swing height '
                 f'{ms:.1f} mm (nguong WARN min < {PH19_CLEAR_WARN_MM:.0f} mm hoac max swing > '
                 f'{PH19_SWINGHI_WARN_MM:.0f} mm (Walk), FAIL min < 0 mm = xuyen san luc swing)'
                 + (f'; frame xau nhat f{wf}' if wf >= 0 else '')
                 + '. CHI do toe LUC SWING co gate theo event plant/lift — KHONG dung nguong '
                 'GEN_AS_3A_bake_check (SS3.2) — DE XUAT, cho hieu chinh',
                 clip)
    # PHYS-20: Contact rhythm regularity (Walk/Run; CV stance duration + step time)
    worst = None  # (cv, clip, cv_stance, cv_step, n)
    for cd in clips:
        if not _WALK_RUN_RE.search(cd['name']):
            continue
        stance_durs = []
        for s, fd in cd['feet'].items():
            for a, b in zip(fd['plants'], fd['lifts']):
                if b > a and a > 0 and b < cd['n'] - 1:
                    stance_durs.append(b - a)
        steps = _pha_steps(cd)
        step_times = [s['time_s'] for s in steps]
        # Can >= 4 stance duration moi dung CV stance (it mau CV khong on
        # dinh); khong thi dung CV step time neu >= 3 buoc, khong thi INFO.
        cv_s = pha_cv(stance_durs) if len(stance_durs) >= 4 else None
        cv_t = pha_cv(step_times) if len(step_times) >= 3 else None
        cvs = [c for c in (cv_s, cv_t) if c is not None]
        if not cvs:
            continue
        cv = max(cvs)
        if worst is None or cv > worst[0]:
            worst = (cv, cd['name'], cv_s, cv_t, len(stance_durs))
    if worst is None:
        _pha_add(R, 'GEN_PH_contact_rhythm', 'Contact rhythm regularity (PHYS-20)',
                 'INFO', 'không áp dụng', 'khong co clip Walk/Run co du stance/step de do CV nhip')
    else:
        cv, clip, cv_s, cv_t, nst = worst
        _pha_add(R, 'GEN_PH_contact_rhythm', 'Contact rhythm regularity (PHYS-20)',
                 _pha_sev(cv, PH20_CV_WARN, PH20_CV_FAIL),
                 f'CV {cv * 100:.1f}%',
                 f'clip {clip}: CV stance duration '
                 + (f'{cv_s * 100:.1f}%' if cv_s is not None else 'n/a')
                 + f', CV step time '
                 + (f'{cv_t * 100:.1f}%' if cv_t is not None else 'n/a')
                 + f' ({nst} stance; nguong WARN CV > {PH20_CV_WARN * 100:.0f}%, '
                 f'FAIL CV > {PH20_CV_FAIL * 100:.0f}%) — DE XUAT, cho hieu chinh',
                 clip)


# ----------------------------------------------------------------------------
# Entry point — chay toan bo mang A+B (PHYS-01..20, nhom PH)
# ----------------------------------------------------------------------------
def check_phys_ab(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chay mang A+B (PHYS-01..20, nhom PH).

    Cung chu ky nhu check_ext6: tinh do that cho tung luat, goi
    R.add(rule_id, 'PH', title, severity, value, detail, clip)."""
    if T is None:
        for d in DIAG_RULES_EXT7_AB:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được',
                  'khong import duoc rigclaude_test (chay doc lap) — can _motion_samples')
        return
    try:
        ms = T._motion_samples(glb, rig, roles)
    except Exception as e:
        for d in DIAG_RULES_EXT7_AB:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được', str(e)[:120])
        return
    if not ms:
        for d in DIAG_RULES_EXT7_AB:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không có clip',
                  'File khong co animation de do')
        return
    H = float(getattr(sm, 'height', 0.0) or 0.0)
    if H <= 0:
        H = 1.7
    clips = []
    com_ref_note = ''
    for name, d in ms.items():
        try:
            cd = _pha_clip_data(name, d, roles, H)
        except Exception:
            cd = None
        if cd is not None:
            clips.append(cd)
            if cd['com_ref'] and not com_ref_note:
                com_ref_note = cd['com_note']
    if not clips:
        for d in DIAG_RULES_EXT7_AB:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được',
                  'khong tinh duoc COM/chan cho clip nao (thieu Hips/chan)')
        return
    # Goc nghi ankle->toe (bind pose) cho PHYS-14: ban chan phang co san
    # -15..-32 do tuy rig — goc strike phai tru goc nghi moi co nghia.
    rest_ang = {}
    try:
        W0 = T.joint_world(rig, {})

        def _w(k):
            try:
                return W0[k]
            except Exception:
                return None
        for s in ('L', 'R'):
            fk, tk = roles.get('foot_' + s), roles.get('toe_' + s)
            if fk is None or tk is None:
                continue
            a, b = _w(fk), _w(tk)
            if a is None or b is None:
                continue
            v = b[:3, 3] - a[:3, 3]
            rest_ang[s] = float(math.degrees(math.atan2(
                v[1], math.hypot(v[0], v[2]))))
    except Exception:
        rest_ang = {}
    if com_ref_note:
        # Chibi/quai vat (SS0.1): COM de Leva chi la tham khao — ghi 1 dong INFO
        # dung chung, khong ha cap tung luat thanh INFO (de doi tich hop quyet).
        R.add('GEN_PH_com_reference', 'PH', 'COM de Leva chi la tham khao (chibi/quai vat)',
              'INFO', 'COM tham khảo', com_ref_note
              + ' — ti le co the lech chuan Winter > 30%; cac luat dung COM (PHYS-01..10) '
              'chi mang tinh tham khao tren file nay')
    for fn in (_pha_rules_a, _pha_rules_b):
        try:
            if fn is _pha_rules_b:
                fn(R, clips, H, rest_ang)
            else:
                fn(R, clips, H)
        except Exception as e:
            R.add('X.phys_ab', 'X', f'Bo test vat ly A+B ({fn.__name__})', 'INFO',
                  'lỗi khi chạy', str(e)[:200])



# ----------------------------------------------------------------------------
# Nguong de xuat (xem docstring dau file) — doi tich hop hieu chinh
# ----------------------------------------------------------------------------
PH21_WBAM_WARN = 0.05
PH21_WBAM_FAIL = 0.10
PH22_CANCEL_WARN = 0.6
PH22_CANCEL_FAIL = 0.4
PH23_DV_WARN = 0.10   # m/s
PH23_DV_FAIL = 0.25   # m/s
PH24_ASYM_WARN = 0.25
PH24_ASYM_FAIL = 0.40
PH25_TAKEOFF_WARN = 0.25
PH25_TAKEOFF_FAIL = 0.45
PH26_WARN = {'walk': 2.0, 'run': 3.5, 'jump': 5.0}   # BW
PH26_FAIL = {'walk': 3.0, 'run': 5.0, 'jump': 8.0}   # BW (walk/run FAIL: mo rong de xuat)
PH27_FLEX_WARN = 15.0  # deg, khi GRF > 3 BW
PH27_FLEX_FAIL = 5.0    # deg, khi GRF > 3 BW
PH27_GRF_GATE = 3.0     # BW
PH28_ENERGY_WARN = 0.10
PH28_ENERGY_FAIL = 0.20
PH29_RECOVERY_WARN = 0.30
PH29_RECOVERY_FAIL = 0.15
PH29_CORR_WARN = -0.3
PH30_RESIDUAL_WARN = 0.50
# PHYS-31/32: DA HIEU CHINH 2026-12-03 — nguong theo loai clip + CHI WARN TOI DA (uoc tinh xep 3 xap xi); tham chieu Winter/OpenSim, xem docstring.
# Nguong theo loai clip (do that 2026-12-03: Walk hip <= 2,81 / knee <= 1,98 /
# ankle <= 2,4; Run hip <= 1,94 / knee <= 1,21 / ankle <= 2,43 Nm/kg).
PH31_MOMENT_WARN = {'walk': {'hip': 2.0, 'knee': 2.0, 'ankle': 2.5},
                    'run': {'hip': 2.5, 'knee': 2.0, 'ankle': 3.0}}   # Nm/kg
PH31_MOMENT_FAIL = {'walk': {'hip': 3.5, 'knee': 3.5, 'ankle': 4.0},
                    'run': {'hip': 4.0, 'knee': 3.5, 'ankle': 5.0}}   # Nm/kg (chi tham khao — cap WARN)
# Nguong peak power theo loai clip (do that, power MOI dung khung world:
# Walk <= 4,72, Run mocap that <= 9,13 W/kg).
PH32_POWER_WARN = {'walk': 5.0, 'run': 10.0, 'other': 10.0}   # W/kg
PH32_POWER_FAIL = {'walk': 8.0, 'run': 15.0, 'other': 15.0}   # W/kg (chi tham khao — cap WARN)
# Ti le sai dau chi ghi detail (khong dung cham diem nua) — giu hang so cu de tham khao.
PH32_WRONGSIGN_WARN = 0.50
PH32_WRONGSIGN_FAIL = 0.80
# PHYS-33: nguong theo khop (deg/s) — de xuat, can hieu chinh; forearm kiem rieng.
# Nguong theo loai clip (deg/s) — peak lay SAU lam muot SG5 (peak tho nhay
# theo spike: v4 Walk lowerleg tho 928, SG5 619). Walk = bang cu; Run/Jump
# va Other cao hon (mocap chay that lowerleg ~600, attack ~1250).
PH33_THRESH = {  # (WARN, FAIL) deg/s theo (kind, khop)
    'walk': {'upperleg': (300.0, 500.0), 'lowerleg': (500.0, 800.0),
             'foot': (500.0, 800.0), 'upperarm': (500.0, 800.0),
             'lowerarm': (600.0, 900.0), 'hand': (600.0, 900.0)},
    'run': {'upperleg': (500.0, 800.0), 'lowerleg': (700.0, 1100.0),
            'foot': (800.0, 1200.0), 'upperarm': (700.0, 1100.0),
            'lowerarm': (800.0, 1200.0), 'hand': (800.0, 1200.0)},
    'jump': {'upperleg': (500.0, 800.0), 'lowerleg': (700.0, 1100.0),
             'foot': (800.0, 1200.0), 'upperarm': (700.0, 1100.0),
             'lowerarm': (800.0, 1200.0), 'hand': (800.0, 1200.0)},
    'other': {'upperleg': (500.0, 800.0), 'lowerleg': (800.0, 1200.0),
              'foot': (1000.0, 1500.0), 'upperarm': (900.0, 1400.0),
              'lowerarm': (1300.0, 2000.0), 'hand': (900.0, 1400.0)},
}
PH33_DEFAULT = (600.0, 900.0)
PH34_ACC_WARN = 15000.0  # deg/s^2 (phan phoi that: mocap ~3-5k, attack ~10-22k)
PH34_ACC_FAIL = 30000.0  # deg/s^2
PH35_SPIKE_WARN = 5
PH35_SPIKE_FAIL = 20  # chi tham khao — cap WARN
# Push-off: dinh power o 0,55-1,0 stance (cuoi stance); WARN 0,35-0,55.
PH36_PHASE_WARN = (0.35, 0.55)
PH36_PHASE_FAIL = (0.30, 0.80)  # chi tham khao — luat CHI WARN TOI DA
PH37_FLEX_WARN = 5.0   # deg
PH37_FLEX_FAIL = 0.0   # deg
PH38_EXT_WARN = 0.0    # deg
PH38_EXT_FAIL = -10.0  # deg
PH39_DORSI_WARN = (0.0, 20.0)  # deg
PH39_DORSI_FAIL = -5.0         # deg
PH40_ASYM_WARN = 0.20
PH40_ASYM_FAIL = 0.35

PHC_D_WARN = ('[UOC TINH bottom-up] Inverse dynamics dung can GRF do bang force '
              'plate; GLB khong co luc do that nen torque/power la uoc tinh '
              '(GRF proxy F=m*(g+a_com), phan bo 2 chan theo khoang cach COM->chan '
              'nhu nhom J + Newton-Euler de quy tu ban chan len). Khi ca 2 chan cham '
              'dat, phan bo luc khong xac dinh duy nhat — chi bao so + WARN khi vuot '
              'xa chuan sinh co hoc, khong ket luan tuyet doi.')

DIAG_RULES_EXT7_CD = [
    dict(prefix='GEN_PH_wbam', rule='GEN_PH_wbam',
         cause='PHYS-21: Dong luong goc toan than (WBAM) chuan hoa vuot 0,05/0,10 khi di/chay — than xoay vang, tay chan khong triet tieu nhau (Herr & Popovic 2008: < 0,03).',
         fix='Kiem tra pha vung tay chan (tay doi ben bu tru chan), giam xoay than, key lai clip di/chay theo mocap that.', priority='high'),
    dict(prefix='GEN_PH_momentum_cancel', rule='GEN_PH_momentum_cancel',
         cause='PHYS-22: Cac doan khong triet tieu dong luong goc lan nhau (ti le < 0,6/0,4) — 1 chi vung qua da, chi doi ben khong bu (Herr & Popovic: ~95% ML, ~70% AP, ~80% vertical).',
         fix='Can lai bien do vung tay/chan doi ben, kiem tra clip co chi nao "chet" (limb-dead) khong.', priority='medium'),
    dict(prefix='GEN_PH_flight_horiz_momentum', rule='GEN_PH_flight_horiz_momentum',
         cause='PHYS-23: Van toc ngang COM doi > 0,10/0,25 m/s trong 1 span bay — luc bay khong co luc ngang nen van toc ngang phai khong doi; doi la root bi keo ngang (do truc tiep dV ngang, KHONG dung logic GEN_AS_root_on_rails).',
         fix='Khoa van toc ngang COM trong flight (giu van toc takeoff), sua key root/Hips giua span bay.', priority='high'),
    dict(prefix='GEN_PH_flight_apex_sym', rule='GEN_PH_flight_apex_sym',
         cause='PHYS-24: Thoi gian COM len toi dinh lech thoi gian roi xuong > 25%/40% — parabola bi bop meo 1 phia (thuong do key Hips tay).',
         fix='Can doi parabola bay (t_up ~ t_down), sua key Hips o nua len/xuong cua span.', priority='medium'),
    dict(prefix='GEN_PH_takeoff_vs_apex', rule='GEN_PH_takeoff_vs_apex',
         cause='PHYS-25: Van toc dung luc takeoff khong khop do cao dinh (v^2 = 2*g*h), lech > 25%/45% — nhay "bom" van toc giua chung (do truc tiep v_takeoff, KHONG dung logic GEN_AS_root_on_rails).',
         fix='Dat van toc takeoff = sqrt(2*g*h_apex) hoac ha thap dinh nhay cho khop van toc, sua key Hips luc roi khoi dat.', priority='medium'),
    dict(prefix='GEN_PH_landing_impact_bw', rule='GEN_PH_landing_impact_bw',
         cause='PHYS-26: Luc dap uoc tinh theo body-weight vuot nguong theo loai clip (Walk 2 BW, Run 3,5 BW, Jump 5/8 BW) — dap cung, khop chiu xung luc lon (mo rong J.land_shock ra BW + theo loai clip).',
         fix='Mem hoa dap dat (gap goi/hong them khi tiep dat), giam do cao roi, key lai 3 frame dau sau tiep dat.', priority='high'),
    dict(prefix='GEN_PH_landing_knee_absorb', rule='GEN_PH_landing_knee_absorb',
         cause='PHYS-27: Dap dat ma goi gap them < 15 deg (FAIL < 5 deg) trong 100 ms dau khi GRF > 3 BW — goi thang + GRF cao = dap cung gay dau goi.',
         fix='Key goi gap them 15-20 deg trong 3 frame dau sau tiep dat de hap thu xung luc.', priority='medium'),
    dict(prefix='GEN_PH_energy_flight', rule='GEN_PH_energy_flight',
         cause='PHYS-28: Co nang E = KE + PE troi > 10%/20% trong 1 span bay — luc bay chi co trong luc nen E phai bao toan; troi la key COM bi sua tay giua flight.',
         fix='Khoa quy dao COM trong flight theo parabola (E khong doi), bo key sua tay giua span bay.', priority='medium'),
    dict(prefix='GEN_PH_energy_recovery', rule='GEN_PH_energy_recovery',
         cause='PHYS-29: Hieu suat trao doi KE<->PE khi di bo thap (R < 30%, FAIL < 15%) hoac KE/PE khong nguoc pha — di ton suc, than nhun vo ich (Cavagna 1977: nguoi that ~60-70%).',
         fix='Cho COM len xuong theo nhip con lac (KE cao khi PE thap va nguoc lai), giam nhun doc vo ich.', priority='low'),
    dict(prefix='GEN_PH_dl_dt_residual', rule='GEN_PH_dl_dt_residual',
         cause='PHYS-30: Dao ham dong luong goc toan than lech moment ngoai (GRF proxy) > 50% — so lieu khong tu nhat (COM/khoi luong/gia toc mau thuan nhau); chi la kiem tra nhat quan noi bo, khong phai loi animation truc tiep.',
         fix='Kiem tra lai COM (ti le co the), gia toc COM (lam muot), phan bo GRF; neu cac luat khac PASS thi bo qua.', priority='low'),
    dict(prefix='GEN_PH_joint_moment_peak', rule='GEN_PH_joint_moment_peak',
         cause='PHYS-31 [DA HIEU CHINH 2026-12-03]: Moment rong uoc tinh o hong/goi/co chan vuot xa chuan sinh co hoc (tham chieu Winter/OpenSim: knee ~0,5-1,0 Nm/kg, ankle ~1,0-1,5 Nm/kg) — khop "ganh" luc phi ly. Nguong theo loai clip (Walk hip/knee/ankle WARN 2,0/2,0/2,5; Run 2,5/2,0/3,0 Nm/kg), CHI WARN TOI DA. ' + PHC_D_WARN,
         fix='Kiem tra ti le chi/COM (chi sai ti le lam moment doi), giam gia toc COM, doi hieu chinh nguong bang file that truoc khi ket luan.', priority='medium'),
    dict(prefix='GEN_PH_joint_power_peak', rule='GEN_PH_joint_power_peak',
         cause='PHYS-32 [DA HIEU CHINH 2026-12-03]: Cong suat khop uoc tinh vuot tham chieu (Walk WARN 5 / FAIL 8 W/kg; Run/Other WARN 10 / FAIL 15 W/kg — chi tinh peak, CHI WARN TOI DA). ' + PHC_D_WARN,
         fix='Kiem tra dau cong suat co chan luc terminal stance (phai duong), giam van toc goc dot ngot o khop bao loi.', priority='medium'),
    dict(prefix='GEN_PH_joint_angvel_peak', rule='GEN_PH_joint_angvel_peak',
         cause='PHYS-33: Toc do goc toi da 1 khop vuot nguong theo khop/loai clip — khop quay nhanh phi ly (key loi hoac retarget sai ti le). Do bang goc geodesic R(f+1)*R(f)^T nhu GEN_AS_angular_geodesic, KHONG dung he toa do Euler/twist cua GEN_3A_forearm_twist (khong thua huong bug do); khi hieu chinh phai kiem rieng forearm.',
         fix='Lam muot key khop bao loi quanh frame vi pham, kiem tra retarget ti le chi.', priority='high'),
    dict(prefix='GEN_PH_joint_angacc_peak', rule='GEN_PH_joint_angacc_peak',
         cause='PHYS-34: Gia toc goc toi da 1 khop vuot nguong — tang toc dot ngot 1 khop (key loi cuc bo ma jerk toan cuc co the bo qua). Do bang dao ham van toc goc geodesic, KHONG dung he toa do cua GEN_3A_forearm_twist.',
         fix='Lam muot (Savitzky-Golay) key khop bao loi, bo key tang toc dot ngot 1 frame.', priority='medium'),
    dict(prefix='GEN_PH_torque_spike', rule='GEN_PH_torque_spike',
         cause='PHYS-35: Torque nhay vot 1 frame (robust z > 12 tren dTau) — key loi trong mien luc ma vi tri/jerk co the khong thay. ' + PHC_D_WARN,
         fix='Tim frame spike, lam muot torque bang cach sua key goc khop do (khong sua truc tiep torque).', priority='low'),
    dict(prefix='GEN_PH_ankle_pushoff_timing', rule='GEN_PH_ankle_pushoff_timing',
         cause='PHYS-36: Dinh moment/cong suat day co chan roi ngoai 40-70% chu ky di (FAIL ngoai 30-80%) — day sai thi (dinh som/muon). ' + PHC_D_WARN,
         fix='Dich dinh day co chan ve terminal stance (50-60% chu ky), key lai co chan/got o cuoi stance.', priority='medium'),
    dict(prefix='GEN_PH_knee_loading_flex', rule='GEN_PH_knee_loading_flex',
         cause='PHYS-37: Sau heel-strike goi gap them < 5 deg (FAIL < 0 deg, goi duoi them) trong 0-12% chu ky — stiff-knee gait, di nhu chan go, khong hap thu soc.',
         fix='Key goi gap 15-20 deg ngay sau heel-strike (loading response), kiem tra goc goi luc tiep dat.', priority='high'),
    dict(prefix='GEN_PH_hip_extension_stance', rule='GEN_PH_hip_extension_stance',
         cause='PHYS-38: Hong khong duoi duoc o cuoi stance (extension < 0 deg, FAIL < -10 deg — hong gap suot stance) — di khom/xom, thieu buoc day.',
         fix='Key hong duoi 10-20 deg o terminal stance, kiem tra do dai buoc chan sau.', priority='medium'),
    dict(prefix='GEN_PH_ankle_rocker', rule='GEN_PH_ankle_rocker',
         cause='PHYS-39: Co chan khong gap mu (dorsiflexion) ~10 deg o giua stance (max ngoai 0-20 deg, FAIL < -5 deg) — ban chan "dan" dat, than khong lan qua chan tru.',
         fix='Key co chan dorsiflexion 10 deg o midstance (10-30% chu ky), kiem tra goc co chan luc than lan qua.', priority='medium'),
    dict(prefix='GEN_PH_torque_asym_lr', rule='GEN_PH_torque_asym_lr',
         cause='PHYS-40: Peak torque 2 ben lech nhau > 20% (FAIL > 35%) — khap khieng co luc (bien do goc van doi xung nen mat kho thay). ' + PHC_D_WARN,
         fix='So sanh clip tung ben, can lai luc day/hap thu 2 chan, kiem tra ti le chi 2 ben.', priority='medium'),
]


# ----------------------------------------------------------------------------
# Helper chung mang C+D (tien to phc_)
# ----------------------------------------------------------------------------
# Bang de Leva 1996 (nam, % khoi luong / % chieu dai doan tu dau gan / k % L):
# (key, prox_role, dist_role, mass_frac, com_frac, k_frac, loai_dac_biet)
# Ti le chuan Winter (scaleLink) de kiem chibi/quai: %H.
WALK_RUN_JUMP_RE = re.compile(r'walk|run|jog|sprint|jump|leap|hop|land', re.I)
WALK_RE = re.compile(r'walk', re.I)
RUN_RE = re.compile(r'run|jog|sprint', re.I)
JUMP_RE = re.compile(r'jump|leap|hop|land', re.I)


def phc_clip_kind(name):
    """'walk' | 'run' | 'jump' | 'other' theo ten clip (gate loai clip)."""
    n = (name or '').lower()
    if WALK_RE.search(n):
        return 'walk'
    if RUN_RE.search(n):
        return 'run'
    if JUMP_RE.search(n):
        return 'jump'
    return 'other'


def phc_vel(pos, dt=DT, window=5):
    """Van toc (dao ham cap 1 sau lam muot SG cua so 5)."""
    return ph_savgol(pos, window=window, poly=2, deriv=1, dt=dt)


def phc_acc(pos, dt=DT, window=5):
    """Gia toc (dao ham cap 2 sau lam muot SG cua so 5)."""
    return ph_savgol(pos, window=window, poly=2, deriv=2, dt=dt)


def phc_floor(P):
    """San GEN_AS_floor_p10: phan vi 10% diem thap nhat moi frame (P: (n,J,3), Y-up)."""
    low = P[:, :, 1].min(axis=1)
    return ph_floor_p10(low), low


def phc_contact(P, kidx, feet, floor, rest_y):
    """Tiep xuc GEN_AS_contact_def.
    feet: [(side, joint_idx)]. Tra (on_ground, planted): dict side -> bool (n,).
    planted: cao < floor+cth va toc do < 120 mm/s; on_ground: chi theo cao do.
    cth = max(30 mm, rest_y + 15 mm) nhu ext4 (chong chan dung yen bi tinh bay)."""
    on, planted = {}, {}
    n = P.shape[0]
    for side, fk in feet:
        ry = rest_y.get(side, 0.0)
        cth = ph_contact_h(ry)
        h = P[:, kidx[fk], 1]
        on_g = (h < floor + cth) | (h < ry + 0.02)
        v = np.zeros(n)
        if n > 1:
            v[1:] = np.linalg.norm(np.diff(P[:, kidx[fk], :], axis=0), axis=1) * FPS
            v[0] = v[1]
        planted[side] = on_g & (v < 0.120)
        on[side] = on_g
    return on, planted


def phc_heel_strikes(on_ground):
    """Frame heel-strike = chuyen False -> True cua on_ground."""
    return [i for i in range(1, len(on_ground)) if on_ground[i] and not on_ground[i - 1]]


def phc_angle3(a, b, c):
    """Goc (deg) tai b cua 3 diem a-b-c; a,b,c: (...,3)."""
    v1 = a - b
    v2 = c - b
    n1 = np.linalg.norm(v1, axis=-1)
    n2 = np.linalg.norm(v2, axis=-1)
    cos = np.sum(v1 * v2, axis=-1) / (n1 * n2 + 1e-12)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def phc_robust_z(x):
    """Robust z = (x - median) / (1.4826*MAD) (nhu GEN_AS_motion_pop)."""
    x = np.asarray(x, dtype=float)
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med))) or 1e-12
    return (x - med) / (1.4826 * mad), med


def phc_seg_omega(d):
    """Van toc goc (rad/s) cua 1 doan tu huong doan d (n,3) da lam muot:
    omega = (d x d') / |d|^2 (bo qua xoay quanh truc doc doan — dong gop nho)."""
    ds = ph_savgol(d, window=5, poly=2, deriv=0, dt=DT)
    dp = np.gradient(ds, DT, axis=0)
    n2 = np.sum(ds * ds, axis=1, keepdims=True) + 1e-12
    return np.cross(ds, dp) / n2


def phc_com_deleva(P, kidx, roles, rest_pos, H):
    """COM de Leva §0.1. Tra (seg_com, seg_len_rest, seg_mass, used_keys).
    seg_com: {key: (n,3)} vi tri COM doan theo frame.
    Doan thieu khop -> bo qua (khoi luong con lai chuan hoa lai tren tong dung)."""
    seg_com = {}
    seg_len = {}
    seg_mass = {}
    for key, prox, dist, mf, cf, kf, kind in PH_SEGMENTS:
        if prox not in roles:
            continue
        pk = kidx[roles[prox]]
        p0 = P[:, pk, :]
        if kind == 'hand':
            # huong ban tay = tu co tay (lowerarm) toi ban tay; dai tay ~0,11*H
            lr = 'lowerarm_' + key[-1]
            if lr not in roles:
                continue
            d = p0 - P[:, kidx[roles[lr]], :]
            L = float(np.linalg.norm(d, axis=1).mean()) or 0.11 * H
            Lhand = 0.11 * H
            u = d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-12)
            seg_com[key] = p0 + cf * u * Lhand
            seg_len[key] = Lhand
            seg_mass[key] = mf
        elif kind == 'foot':
            if dist in roles:
                dk = kidx[roles[dist]]
                d = P[:, dk, :] - p0
                L = float(np.linalg.norm(d, axis=1).mean())
                seg_com[key] = p0 + cf * d
            else:
                # khong co toe: ban chan dai 0,152*H theo huong tien luc nghi
                fwd = rest_pos.get('fwd', np.array([0.0, 0.0, 1.0]))
                L = 0.152 * H
                seg_com[key] = p0 + cf * fwd[None, :] * L
            seg_len[key] = L if L > 1e-6 else 0.152 * H
            seg_mass[key] = mf
        else:
            if dist not in roles:
                # trunk: chest thieu thi dung spine; head: neck thieu thi dung head
                alt = {'trunk': 'spine', 'head': 'head'}.get(key)
                if alt is None or alt not in roles:
                    continue
                if alt == key:  # head khong co neck: diem khoi luong tai head
                    seg_com[key] = p0.copy()
                    seg_len[key] = 0.13 * H
                    seg_mass[key] = mf
                    continue
                dist = alt
            dk = kidx[roles[dist]]
            d = P[:, dk, :] - p0
            L = float(np.linalg.norm(d, axis=1).mean())
            seg_com[key] = p0 + cf * d
            seg_len[key] = L if L > 1e-6 else 0.01
            seg_mass[key] = mf
    return seg_com, seg_len, seg_mass


def phc_joint_omega_series(glb, rig, roles, want_roles):
    """Van toc goc geodesic tung khop (local quat, nhu GEN_AS_angular_geodesic):
    goc = 2*acos(|dot(q1,q2)|); omega vector = truc * goc/dt (rad/s).
    Tra {role: {clip: (omega_vec (n-1,3), speed_deg_s (n-1,))}}.
    KHONG dung he toa do Euler/twist cua GEN_3A_forearm_twist."""
    out = {r: {} for r in want_roles}
    if T is None:
        return out
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        dur = rig.duration(an)
        n = max(2, int(round(dur * FPS)) + 1)
        prev = {}
        for fi, t in enumerate(np.linspace(0, dur, n)):
            try:
                ov = rig.sample(an, t)
            except Exception:
                continue
            for r in want_roles:
                if r not in roles:
                    continue
                k = roles[r]
                j = rig.joints[k]
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                q = q / (np.linalg.norm(q) + 1e-12)
                if r in prev:
                    q0 = prev[r]
                    if float(np.dot(q0, q)) < 0:
                        q = -q
                    # dq = q * conj(q0) (quat xyzw)
                    x0, y0, z0, w0 = q0
                    x1, y1, z1, w1 = q
                    dq = np.array([
                        w1 * x0 - x1 * w0 - y1 * z0 + z1 * y0,
                        w1 * y0 - y1 * w0 - z1 * x0 + x1 * z0,
                        w1 * z0 - z1 * w0 - x1 * y0 + y1 * x0,
                        w1 * w0 + x1 * x0 + y1 * y0 + z1 * z0])
                    dq = dq / (np.linalg.norm(dq) + 1e-12)
                    ang = 2 * math.atan2(np.linalg.norm(dq[:3]), abs(dq[3]))
                    ax = dq[:3] / (np.linalg.norm(dq[:3]) + 1e-12)
                    om = ax * (ang / DT)
                    out[r].setdefault(name, []).append((om, math.degrees(ang) * FPS))
                prev[r] = q
    for r in out:
        for name in out[r]:
            arr = np.array([o for o, _ in out[r][name]])
            spd = np.array([s for _, s in out[r][name]])
            out[r][name] = (arr, spd)
    return out


def phc_newton_euler(bundle, roles, kidx, H):
    """Newton-Euler bottom-up uoc tinh cho 2 chan (xem canh bao PHC_D_WARN).
    Tra {joint_role: (torque_vec (n,3) Nm/kg, power (n,) W/kg)} cho
    hip/knee/ankle moi ben. GRF proxy F = m*(g_vec + a_com) (m=1, Y-up);
    phan bo 2 chan theo khoang cach COM->chan (nhu nhom J); de quy tu ban
    chan len: F_p = m*a - m*g - F_d; M_p = I*alpha - M_d - r_d x F_d - r_p x F_p.
    Khi bay (khong chan cham dat): F_grf = 0, chi con trong luc + quan tinh."""
    P = bundle['P']
    com = bundle['com']
    com_acc = bundle['com_acc']
    on = bundle['on_ground']
    floor = bundle['floor']
    seg_com = bundle['seg_com']
    seg_len = bundle['seg_len']
    seg_mass = bundle['seg_mass']
    seg_omega = bundle['seg_omega']
    seg_alpha = {k: np.gradient(v, DT, axis=0) for k, v in seg_omega.items()}
    n = P.shape[0]
    g_vec = np.array([0.0, -G, 0.0])
    F_tot = (com_acc - g_vec[None, :])  # m=1: F = a_com - g_vec = a_com + (0,g,0)
    # diem tiep xuc moi chan (toe neu co, khong thi foot), y = floor
    contact = {}
    for s in ('L', 'R'):
        fk = roles.get('toe_' + s, roles.get('foot_' + s))
        if fk is None:
            continue
        cp = P[:, kidx[fk], :].copy()
        cp[:, 1] = floor
        contact[s] = cp
    # phan bo GRF theo khoang cach COM->chan (chan gan COM ganh nhieu hon)
    share = {'L': np.zeros(n), 'R': np.zeros(n)}
    for i in range(n):
        d = {}
        for s in ('L', 'R'):
            if s in contact and on.get(s, np.zeros(n, bool))[i]:
                d[s] = float(np.linalg.norm(com[i, [0, 2]] - contact[s][i, [0, 2]])) + 0.05
        if not d:
            continue
        if len(d) == 1:
            share[list(d)[0]][i] = 1.0
        else:
            inv = {s: 1.0 / v for s, v in d.items()}
            tot = sum(inv.values())
            for s in inv:
                share[s][i] = inv[s] / tot
    out = {}
    # chuoi moi chan: (seg_key, prox_role, dist_point_role|contact)
    chains = {
        'L': [('foot_L', 'foot_L', 'contact'), ('shank_L', 'lowerleg_L', 'foot_L'),
              ('thigh_L', 'upperleg_L', 'lowerleg_L')],
        'R': [('foot_R', 'foot_R', 'contact'), ('shank_R', 'lowerleg_R', 'foot_R'),
              ('thigh_R', 'upperleg_R', 'lowerleg_R')],
    }
    joint_of = {'foot_L': 'foot_L', 'foot_R': 'foot_R',
                'shank_L': 'lowerleg_L', 'shank_R': 'lowerleg_R',
                'thigh_L': 'upperleg_L', 'thigh_R': 'upperleg_R'}
    for s in ('L', 'R'):
        if s not in contact:
            continue
        F_d = share[s][:, None] * F_tot  # luc tu mat dat len ban chan
        M_d = np.zeros((n, 3))
        r_d_pos = contact[s]
        for seg_key, prox_role, _ in chains[s]:
            if seg_key not in seg_com or prox_role not in roles:
                break
            m = seg_mass[seg_key]
            Lseg = seg_len.get(seg_key, 0.1)
            kfrac = dict((kk, vv[5]) for kk, vv in
                         ((v[0], v) for v in PH_SEGMENTS)).get(seg_key, 0.3)
            I = m * (kfrac * Lseg) ** 2
            sc = seg_com[seg_key]
            a_seg = phc_acc(sc, DT, window=5)
            prox_pos = P[:, kidx[roles[prox_role]], :]
            r_d = r_d_pos - sc
            r_p = prox_pos - sc
            F_p = m * a_seg - m * g_vec[None, :] - F_d
            alpha = seg_alpha.get(seg_key, np.zeros((n, 3)))
            M_p = I * alpha - M_d - np.cross(r_d, F_d) - np.cross(r_p, F_p)
            out[joint_of[seg_key]] = M_p
            F_d, M_d, r_d_pos = F_p, M_p, prox_pos
    return out, share


# ----------------------------------------------------------------------------
# Bundle du lieu tung clip (tinh 1 lan, dung chung cho 20 luat)
# ----------------------------------------------------------------------------
def phc_build_bundles(glb, sm, rig, R, roles):
    """Tra (bundles, chibi, prop_detail). bundles: {clip: dict}. Moi bundle co
    com/com_vel/com_acc, seg_com/seg_L/seg_omega, KE/PE/E, floor, on_ground,
    spans, heel_strikes, grf_bw, torque/power, goc khop, fwd."""
    ms = T._motion_samples(glb, rig, roles)
    H = sm.height
    bundles = {}
    # ti le co the luc nghi (1 lan cho ca file)
    try:
        W0 = T.joint_world(rig, {})
        rest_pos = {k: W0[k][:3, 3] for k in range(len(rig.joints))}
    except Exception:
        rest_pos = {}
    prop_dev, prop_det = 0.0, 'khong do duoc ti le'
    try:
        if rest_pos:
            rw = np.stack([rest_pos[k] for k in range(len(rig.joints))])
            prop_dev, _wt, prop_det = ph_body_proportion_dev(
                lambda r: rw[roles[r]] if r in roles else None, H)
    except Exception:
        pass
    chibi = prop_dev > 0.30
    # huong tien luc nghi (toe - foot), dung khi COM gan nhu dung yen
    fwd_rest = np.array([0.0, 0.0, 1.0])
    try:
        for s in ('L', 'R'):
            if ('toe_' + s) in roles and ('foot_' + s) in roles:
                v = rest_pos[roles['toe_' + s]] - rest_pos[roles['foot_' + s]]
                v[1] = 0.0
                if np.linalg.norm(v) > 1e-6:
                    fwd_rest = v / np.linalg.norm(v)
                break
    except Exception:
        pass
    # van toc goc geodesic tung khop can cho PHYS-31/32/33/34 (1 lan)
    want = [r for r in ('upperleg_L', 'upperleg_R', 'lowerleg_L', 'lowerleg_R',
                        'foot_L', 'foot_R', 'upperarm_L', 'upperarm_R',
                        'lowerarm_L', 'lowerarm_R', 'hand_L', 'hand_R')
            if r in roles]
    try:
        omega_series = phc_joint_omega_series(glb, rig, roles, want)
    except Exception:
        omega_series = {}
    for name, d in ms.items():
        try:
            P, ks = _stack_pos(d)
        except Exception:
            P = np.stack([d['pos'][k] for k in sorted(d['pos'])], axis=1)
            ks = sorted(d['pos'])
        kidx = {k: i for i, k in enumerate(ks)}
        n = P.shape[0]
        floor, _low = phc_floor(P)
        # rest_y tung chan (cao toe/foot luc nghi)
        rest_y = {}
        feet = []
        for s in ('L', 'R'):
            fk = roles.get('toe_' + s, roles.get('foot_' + s))
            if fk is not None:
                feet.append((s, fk))
                try:
                    rest_y[s] = float(rest_pos[fk][1]) if fk in rest_pos else 0.0
                except Exception:
                    rest_y[s] = 0.0
        on, planted = phc_contact(P, kidx, feet, floor, rest_y)
        # COM de Leva
        seg_com, seg_len, seg_mass = phc_com_deleva(
            P, kidx, roles, {'fwd': fwd_rest}, H)
        tot_m = sum(seg_mass.values()) or 1.0
        com = np.zeros((n, 3))
        for k, sc in seg_com.items():
            com += seg_mass[k] * sc
        com /= tot_m
        com_vel = phc_vel(com, DT, window=5)
        com_acc = phc_acc(com, DT, window=5)
        # dong luong goc tung doan + nang luong
        seg_omega = {}
        seg_L = {}
        L_tot = np.zeros((n, 3))
        KE = np.zeros(n)
        PE = np.zeros(n)
        for key, sc in seg_com.items():
            m = seg_mass[key]
            v = phc_vel(sc, DT, window=5)
            # huong doan: prox -> dist (lay tu COM doan + frac de suy huong gan dung)
            prox_role = [v2[1] for v2 in PH_SEGMENTS if v2[0] == key][0]
            pk = kidx[roles[prox_role]]
            dvec = sc - P[:, pk, :]
            om = phc_seg_omega(dvec)
            seg_omega[key] = om
            Lseg = seg_len.get(key, 0.1)
            kfrac = [v2[5] for v2 in PH_SEGMENTS if v2[0] == key][0]
            I = m * (kfrac * Lseg) ** 2
            r = sc - com
            Li = np.cross(r, m * v[None, :] if v.ndim == 1 else m * v) + I * om
            seg_L[key] = Li
            L_tot += Li
            KE += 0.5 * m * np.sum(v * v, axis=1) + 0.5 * I * np.sum(om * om, axis=1)
            PE += m * G * sc[:, 1]
        E = KE + PE
        # span bay + heel-strike (span CHI tinh span NOI: span cham
        # bien clip la span cat — CMU khong chan: toan clip thanh 1 span bay
        # gia, lam PHYS-24/25/28 FAIL oan ca clip Idle).
        air = np.ones(n, dtype=bool)
        for s in ('L', 'R'):
            if s in on:
                air &= ~on[s]
        spans = [(a, b) for a, b in ph_spans(air) if b - a >= 1 and a > 0 and b < n]
        strikes = {s: phc_heel_strikes(on[s]) for s in on}
        # GRF proxy doc (BW), m=1
        grf_bw = (com_acc[:, 1] + G) / G
        # goc khop
        knee_flex, hip_phi, ankle_dorsi = {}, {}, {}
        fwd = fwd_rest.copy()
        spd_h = np.linalg.norm(com_vel[:, [0, 2]], axis=1)
        if len(spd_h) and float(spd_h.mean()) > 0.05:
            mv = com_vel[:, [0, 2]].mean(axis=0)
            if np.linalg.norm(mv) > 1e-6:
                fwd = np.array([mv[0], 0.0, mv[1]])
                fwd /= np.linalg.norm(fwd)
        up = np.array([0.0, 1.0, 0.0])
        down = np.array([0.0, -1.0, 0.0])
        for s in ('L', 'R'):
            if all(r in roles for r in ('upperleg_' + s, 'lowerleg_' + s, 'foot_' + s)):
                hip = P[:, kidx[roles['upperleg_' + s]], :]
                knee = P[:, kidx[roles['lowerleg_' + s]], :]
                ank = P[:, kidx[roles['foot_' + s]], :]
                knee_flex[s] = 180.0 - phc_angle3(hip, knee, ank)
                # hip phi: goc cua dui so voi phuong dung xuong, duong ve truoc
                t = knee - hip
                t = t / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-12)
                hip_phi[s] = np.degrees(np.arctan2(
                    np.sum(t * fwd[None, :], axis=1),
                    np.sum(t * down[None, :], axis=1)))
                # ankle dorsiflexion = 90 - goc(knee-ankle-toe)
                if ('toe_' + s) in roles:
                    toe = P[:, kidx[roles['toe_' + s]], :]
                else:
                    toe = ank + fwd[None, :] * (0.152 * H)
                ankle_dorsi[s] = 90.0 - phc_angle3(knee, ank, toe)
        b = dict(name=name, kind=phc_clip_kind(name), n=n, P=P, kidx=kidx,
                 floor=floor, on_ground=on, planted=planted, com=com,
                 com_vel=com_vel, com_acc=com_acc, seg_com=seg_com,
                 seg_len=seg_len, seg_mass=seg_mass, seg_omega=seg_omega,
                 seg_L=seg_L, L_tot=L_tot, KE=KE, PE=PE, E=E, spans=spans,
                 strikes=strikes, grf_bw=grf_bw, knee_flex=knee_flex,
                 hip_phi=hip_phi, ankle_dorsi=ankle_dorsi, fwd=fwd,
                 omega_series={r: omega_series.get(r, {}).get(name)
                               for r in want})
        # Newton-Euler bottom-up (chi khi du khop chan)
        try:
            torques, _share = phc_newton_euler(b, roles, kidx, H)
        except Exception:
            torques = {}
        b['torque'] = torques
        # power = tau_world . (omega_doan_xa - omega_doan_gan), CA 2 VE
        # THE HE WORLD (ban cu tron tau world voi omega local quat lam dau
        # cong suat vo nghia: ti le sai dau co chan 100% tren moi file).
        _pow_pair = {'foot_L': ('foot_L', 'shank_L'), 'foot_R': ('foot_R', 'shank_R'),
                     'lowerleg_L': ('shank_L', 'thigh_L'), 'lowerleg_R': ('shank_R', 'thigh_R'),
                     'upperleg_L': ('thigh_L', 'trunk'), 'upperleg_R': ('thigh_R', 'trunk')}
        power = {}
        for jr, M in torques.items():
            pr = _pow_pair.get(jr)
            if pr is None or pr[0] not in seg_omega or pr[1] not in seg_omega:
                continue
            om_rel = seg_omega[pr[0]] - seg_omega[pr[1]]
            m = min(len(M), len(om_rel))
            power[jr] = np.einsum('ij,ij->i', M[:m], om_rel[:m])
        b['power'] = power
        bundles[name] = b
    return bundles, chibi, prop_det


def _stack_pos(d):
    ks = sorted(d['pos'].keys())
    return np.stack([d['pos'][k] for k in ks], axis=1), ks


# ----------------------------------------------------------------------------
# 20 luat — moi luat 1 ham emit, goi R.add(rule, 'PH', ...)
# ----------------------------------------------------------------------------
def _emit(R, rule, title, sev, value, detail):
    R.add(rule, 'PH', title, sev, value, detail)


def _info_na(R, rule, title, why):
    R.add(rule, 'PH', title, 'INFO', 'không áp dụng', why)


def ph21_wbam(R, bundles, H, chibi, prop_det):
    rule, title = 'GEN_PH_wbam', 'WBAM chuan hoa (dong luong goc toan than)'
    cands = {n: b for n, b in bundles.items() if b['kind'] in ('walk', 'run')}
    if not cands:
        _info_na(R, rule, title, 'khong co clip Walk/Run de do WBAM (chi chay khi ten clip khop walk|run|jog|sprint)')
        return
    worst = (0.0, '', 0)
    for name, b in cands.items():
        v = float(np.linalg.norm(b['com_vel'][:, [0, 2]], axis=1).mean())
        vref = v if v > 0.05 else math.sqrt(G * H) * 0.1
        Ln = np.linalg.norm(b['L_tot'], axis=1) / (1.0 * H * vref)
        i = int(np.argmax(Ln))
        if Ln[i] > worst[0]:
            worst = (float(Ln[i]), name, i)
    sev = 'FAIL' if worst[0] > PH21_WBAM_FAIL else 'WARN' if worst[0] > PH21_WBAM_WARN else 'PASS'
    if chibi:
        sev = 'INFO'
    _emit(R, rule, title, sev, f'max WBAM {worst[0]:.3f}',
          f'clip {worst[1]} frame {worst[2]}: |L|/(M*H*V) = {worst[0]:.3f} '
          f'(nguong de xuat Walk WARN > {PH21_WBAM_WARN}, FAIL > {PH21_WBAM_FAIL}; '
          f'Herr & Popovic 2008: < 0,03; L = sum r_i x (m_i v_i) + I_i w_i, khoi luong de Leva, '
          f'V = van toc COM trung binh, V~0 thi dung sqrt(gH)*0,1)'
          + (' — COM THAM KHAO (ti le co the lech Winter > 30%: ' + prop_det + ')' if chibi else ''))


def ph22_cancel(R, bundles, chibi, prop_det):
    rule, title = 'GEN_PH_momentum_cancel', 'Segment momentum cancellation'
    cands = {n: b for n, b in bundles.items() if b['kind'] in ('walk', 'run')}
    if not cands:
        _info_na(R, rule, title, 'khong co clip Walk/Run de do triet tieu dong luong')
        return
    worst = (1.0, '', '', (0, 0, 0))
    for name, b in cands.items():
        # truc: lateral / forward / vertical (Y-up)
        fwd = b['fwd']
        lat = np.cross(np.array([0.0, 1.0, 0.0]), fwd)
        lat /= (np.linalg.norm(lat) + 1e-12)
        axes = {'ML': lat, 'AP': fwd, 'vert': np.array([0.0, 1.0, 0.0])}
        vals = {}
        for axn, ax in axes.items():
            num = np.zeros(b['n'])
            den = np.zeros(b['n'])
            for Li in b['seg_L'].values():
                proj = Li @ ax
                num += proj
                den += np.abs(proj)
            ok = den > 1e-6
            if ok.sum() < 3:
                continue
            ratio = 1.0 - np.abs(num[ok]) / den[ok]
            vals[axn] = float(np.median(ratio))
        if not vals:
            continue
        mn = min(vals.values())
        if mn < worst[0]:
            worst = (mn, name, min(vals, key=vals.get),
                     (vals.get('ML', 0), vals.get('AP', 0), vals.get('vert', 0)))
    sev = 'FAIL' if worst[0] < PH22_CANCEL_FAIL else 'WARN' if worst[0] < PH22_CANCEL_WARN else 'PASS'
    if chibi:
        sev = 'INFO'
    _emit(R, rule, title, sev, f'min cancel {worst[0]:.2f} (truc {worst[2]})',
          f'clip {worst[1]}: ti le triet tieu ML {worst[3][0]:.2f} / AP {worst[3][1]:.2f} / '
          f'vert {worst[3][2]:.2f} (1 - |sum L_i| / sum|L_i|, trung vi theo frame; '
          f'nguong de xuat WARN < {PH22_CANCEL_WARN}, FAIL < {PH22_CANCEL_FAIL}; '
          f'Herr & Popovic: ~0,95 ML / ~0,70 AP / ~0,80 vert)'
          + (' — COM THAM KHAO (ti le lech Winter > 30%: ' + prop_det + ')' if chibi else ''))


def ph23_flight_horiz(R, bundles):
    rule, title = 'GEN_PH_flight_horiz_momentum', 'Horizontal momentum trong flight'
    worst = (0.0, '', (0, 0))
    found = False
    for name, b in bundles.items():
        for (a, e) in b['spans']:
            if e - a < 2:
                continue
            found = True
            v0 = b['com_vel'][a, [0, 2]]
            v1 = b['com_vel'][e - 1, [0, 2]]
            dv = float(np.linalg.norm(v1 - v0))
            if dv > worst[0]:
                worst = (dv, name, (a, e))
    if not found:
        _info_na(R, rule, title, 'khong co span bay (ca 2 chan roi dat >= 2 frame) de do dV ngang')
        return
    sev = 'FAIL' if worst[0] > PH23_DV_FAIL else 'WARN' if worst[0] > PH23_DV_WARN else 'PASS'
    _emit(R, rule, title, sev, f'max dV ngang {worst[0]:.2f} m/s',
          f'clip {worst[1]} span bay frame {worst[2][0]}-{worst[2][1]}: '
          f'|v_cuoi - v_dau| ngang = {worst[0]:.2f} m/s '
          f'(nguong de xuat WARN > {PH23_DV_WARN} m/s, FAIL > {PH23_DV_FAIL} m/s; '
          f'do truc tiep dV ngang — KHONG dung logic/nguong GEN_AS_root_on_rails)')


def ph24_apex_sym(R, bundles):
    rule, title = 'GEN_PH_flight_apex_sym', 'Flight apex symmetry (len/xuong)'
    worst = (0.0, '', (0, 0))
    found = False
    for name, b in bundles.items():
        for (a, e) in b['spans']:
            if e - a < 5:
                continue
            found = True
            h = b['com'][a:e, 1]
            apex = a + int(np.argmax(h))
            t_up = apex - a
            t_down = e - apex
            if t_up + t_down == 0:
                continue
            asym = abs(t_up - t_down) / (t_up + t_down)
            if asym > worst[0]:
                worst = (float(asym), name, (a, e))
    if not found:
        _info_na(R, rule, title, 'khong co span bay >= 5 frame de do doi xung dinh')
        return
    sev = 'FAIL' if worst[0] > PH24_ASYM_FAIL else 'WARN' if worst[0] > PH24_ASYM_WARN else 'PASS'
    _emit(R, rule, title, sev, f'max asym {worst[0]:.0%}',
          f'clip {worst[1]} span bay frame {worst[2][0]}-{worst[2][1]}: '
          f'|t_up-t_down|/(t_up+t_down) = {worst[0]:.0%} '
          f'(nguong de xuat WARN > {PH24_ASYM_WARN:.0%}, FAIL > {PH24_ASYM_FAIL:.0%})')


def ph25_takeoff(R, bundles):
    rule, title = 'GEN_PH_takeoff_vs_apex', 'Takeoff velocity vs apex height'
    worst = (0.0, '', (0, 0))
    found = False
    for name, b in bundles.items():
        for (a, e) in b['spans']:
            if e - a < 2:
                continue
            found = True
            v_to = float(b['com_vel'][max(a - 1, 0), 1])
            h_apex = float(b['com'][a:e, 1].max() - b['com'][max(a - 1, 0), 1])
            if h_apex <= 0.005:
                continue
            v_pred = math.sqrt(2 * G * h_apex)
            dev = abs(v_to - v_pred) / v_pred
            if dev > worst[0]:
                worst = (float(dev), name, (a, e))
    if not found:
        _info_na(R, rule, title, 'khong co span bay de do v_takeoff vs sqrt(2gh)')
        return
    sev = 'FAIL' if worst[0] > PH25_TAKEOFF_FAIL else 'WARN' if worst[0] > PH25_TAKEOFF_WARN else 'PASS'
    _emit(R, rule, title, sev, f'max lech {worst[0]:.0%}',
          f'clip {worst[1]} span bay frame {worst[2][0]}-{worst[2][1]}: '
          f'|v_takeoff - sqrt(2gh)|/sqrt(2gh) = {worst[0]:.0%} '
          f'(nguong de xuat WARN > {PH25_TAKEOFF_WARN:.0%}, FAIL > {PH25_TAKEOFF_FAIL:.0%}; '
          f'do truc tiep v_takeoff — KHONG dung logic GEN_AS_root_on_rails)')


def ph26_landing(R, bundles):
    rule, title = 'GEN_PH_landing_impact_bw', 'Landing impact (GRF proxy theo BW)'
    worst = (0.0, '', 0, '')
    found = False
    for name, b in bundles.items():
        if b['kind'] == 'other':
            continue
        events = []
        for (a, e) in b['spans']:
            if e < b['n']:
                events.append(e)
        for s in b['strikes']:
            events.extend(b['strikes'][s])
        for f in sorted(set(events)):
            if f >= b['n']:
                continue
            found = True
            peak = float(b['grf_bw'][f:min(f + 3, b['n'])].max())
            if peak > worst[0]:
                worst = (peak, name, f, b['kind'])
    if not found:
        _info_na(R, rule, title, 'khong co su kien tiep dat (heel-strike / het span bay) trong clip Walk/Run/Jump')
        return
    w_thr = PH26_WARN.get(worst[3], 3.5)
    f_thr = PH26_FAIL.get(worst[3], 5.0)
    sev = 'FAIL' if worst[0] > f_thr else 'WARN' if worst[0] > w_thr else 'PASS'
    _emit(R, rule, title, sev, f'peak {worst[0]:.1f} BW',
          f'clip {worst[1]} ({worst[3]}) frame {worst[2]}: peak F_y/(m*g) trong 3 frame dau '
          f'sau tiep dat = {worst[0]:.1f} BW (F = m*(g + a_com_y), a_com lam muot SG cua so 5; '
          f'nguong de xuat loai {worst[3]} WARN > {w_thr} BW, FAIL > {f_thr} BW; '
          f'Walk 2 / Run 3,5 / Jump 5-8 BW; FAIL Walk 3 BW / Run 5 BW la mo rong de xuat them)')


def ph27_knee_absorb(R, bundles):
    rule, title = 'GEN_PH_landing_knee_absorb', 'Landing knee absorption'
    worst = (180.0, '', 0, 0.0)
    found = False
    for name, b in bundles.items():
        if b['kind'] == 'other':
            continue
        events = []
        for (a, e) in b['spans']:
            if e < b['n']:
                events.append(e)
        for s in b['strikes']:
            events.extend(b['strikes'][s])
        for f in sorted(set(events)):
            if f + 3 >= b['n']:
                continue
            grf = float(b['grf_bw'][f:min(f + 3, b['n'])].max())
            if grf <= PH27_GRF_GATE:
                continue
            found = True
            for s in ('L', 'R'):
                if s not in b['knee_flex']:
                    continue
                df = float(b['knee_flex'][s][f + 3] - b['knee_flex'][s][f])
                if df < worst[0]:
                    worst = (df, name, f, grf)
    if not found:
        _info_na(R, rule, title, f'khong co dap dat nao GRF > {PH27_GRF_GATE} BW de do gap goi hap thu (chi cham khi GRF > 3 BW)')
        return
    sev = 'FAIL' if worst[0] < PH27_FLEX_FAIL else 'WARN' if worst[0] < PH27_FLEX_WARN else 'PASS'
    _emit(R, rule, title, sev, f'min dFlex {worst[0]:.1f} deg (GRF {worst[3]:.1f} BW)',
          f'clip {worst[1]} frame tiep dat {worst[2]}: goi gap them '
          f'{worst[0]:.1f} deg trong 3 frame (100 ms) sau tiep dat, GRF luc dap '
          f'{worst[3]:.1f} BW (nguong de xuat khi GRF > {PH27_GRF_GATE} BW: '
          f'WARN < {PH27_FLEX_WARN} deg, FAIL < {PH27_FLEX_FAIL} deg)')


def ph28_energy_flight(R, bundles, chibi, prop_det):
    rule, title = 'GEN_PH_energy_flight', 'Energy continuity trong flight'
    worst = (0.0, '', (0, 0))
    found = False
    for name, b in bundles.items():
        for (a, e) in b['spans']:
            if e - a < 3:
                continue
            found = True
            E = b['E'][a:e]
            em = float(E.mean()) or 1e-12
            drift = float(E.max() - E.min()) / abs(em)
            if drift > worst[0]:
                worst = (drift, name, (a, e))
    if not found:
        _info_na(R, rule, title, 'khong co span bay >= 3 frame de do bao toan nang luong')
        return
    sev = 'FAIL' if worst[0] > PH28_ENERGY_FAIL else 'WARN' if worst[0] > PH28_ENERGY_WARN else 'PASS'
    if chibi:
        sev = 'INFO'
    _emit(R, rule, title, sev, f'max drift {worst[0]:.0%}',
          f'clip {worst[1]} span bay frame {worst[2][0]}-{worst[2][1]}: '
          f'|dE|/E_mean = {worst[0]:.0%} (E = KE + PE; KE = 1/2 sum m v^2 + 1/2 sum I w^2, '
          f'PE = sum m g h, khoi luong/quan tinh de Leva; nguong de xuat WARN > '
          f'{PH28_ENERGY_WARN:.0%}, FAIL > {PH28_ENERGY_FAIL:.0%})'
          + (' — COM THAM KHAO (ti le lech Winter > 30%: ' + prop_det + ')' if chibi else ''))


def ph29_recovery(R, bundles, chibi, prop_det):
    rule, title = 'GEN_PH_energy_recovery', 'Energy recovery (pendulum exchange)'
    cands = {n: b for n, b in bundles.items() if b['kind'] == 'walk'}
    if not cands:
        _info_na(R, rule, title, 'khong co clip Walk de do energy recovery (chi chay clip Walk)')
        return
    worst = (1.0, '', 0.0)
    found = False
    for name, b in cands.items():
        for s in ('L', 'R'):
            hs = b['strikes'].get(s, [])
            for i in range(len(hs) - 1):
                a, e = hs[i], hs[i + 1]
                if e - a < 5:
                    continue
                found = True
                E, KE, PE = b['E'][a:e], b['KE'][a:e], b['PE'][a:e]
                w_ext = float(np.sum(np.maximum(np.diff(E), 0)))
                w_k = float(np.sum(np.maximum(np.diff(KE), 0)))
                w_p = float(np.sum(np.maximum(np.diff(PE), 0)))
                if w_k + w_p <= 1e-12:
                    continue
                rec = 1.0 - w_ext / (w_k + w_p)
                if len(KE) > 3 and float(np.std(KE)) > 1e-9 and float(np.std(PE)) > 1e-9:
                    corr = float(np.corrcoef(KE, PE)[0, 1])
                else:
                    corr = 0.0
                score = min(rec, 1.0 if corr < PH29_CORR_WARN else rec - 0.2)
                if score < worst[0]:
                    worst = (float(rec), name, corr)
    if not found:
        _info_na(R, rule, title, 'khong tach duoc chu ky di (can >= 2 heel-strike cung chan) de do recovery')
        return
    sev = 'FAIL' if worst[0] < PH29_RECOVERY_FAIL else 'WARN' if (worst[0] < PH29_RECOVERY_WARN or worst[2] > PH29_CORR_WARN) else 'PASS'
    if chibi:
        sev = 'INFO'
    _emit(R, rule, title, sev, f'min R {worst[0]:.0%} (corr KE-PE {worst[2]:.2f})',
          f'clip {worst[1]}: R = 1 - W_ext/(W_k + W_p) = {worst[0]:.0%}, '
          f'corr(KE,PE) = {worst[2]:.2f} (phai am — KE/PE nguoc pha; nguong de xuat '
          f'WARN R < {PH29_RECOVERY_WARN:.0%} hoac corr > {PH29_CORR_WARN}, '
          f'FAIL R < {PH29_RECOVERY_FAIL:.0%}; Cavagna 1977: nguoi that ~60-70%)'
          + (' — COM THAM KHAO (ti le lech Winter > 30%: ' + prop_det + ')' if chibi else ''))


def ph30_residual(R, bundles, chibi, prop_det):
    rule, title = 'GEN_PH_dl_dt_residual', 'dL/dt vs external moment (residual check)'
    worst = (0.0, '', 0)
    found = False
    for name, b in bundles.items():
        n = b['n']
        dL = np.gradient(b['L_tot'], DT, axis=0)
        # GRF proxy vector F = m*(a_com - g_vec), m = 1 (Y-up)
        F = (b['com_acc'] - np.array([0.0, -G, 0.0])[None, :])
        on_any = np.zeros(n, dtype=bool)
        for s in b['on_ground']:
            on_any |= b['on_ground'][s]
        if on_any.sum() < 3:
            continue
        found = True
        # diem tiep xuc = trung binh COM doan foot cac chan dang cham dat
        cp_all = np.zeros((n, 3))
        cnt = np.zeros(n)
        for s in ('L', 'R'):
            if s not in b['on_ground']:
                continue
            key = 'foot_' + s
            if key in b['seg_com']:
                m = b['on_ground'][s]
                cp_all[m] += b['seg_com'][key][m]
                cnt[m] += 1
        ok = (cnt > 0) & on_any
        if ok.sum() < 3:
            continue
        cp_all[ok] /= cnt[ok][:, None]
        r = cp_all - b['com']
        M_ext = np.cross(r, F)
        res = np.linalg.norm(dL - M_ext, axis=1)
        m_ext = np.linalg.norm(M_ext, axis=1)
        rms_res = float(np.sqrt(np.mean(res[ok] ** 2)))
        rms_m = float(np.sqrt(np.mean(m_ext[ok] ** 2))) or 1e-12
        ratio = rms_res / rms_m
        if ratio > worst[0]:
            worst = (ratio, name, int(np.argmax(res)))
    if not found:
        _info_na(R, rule, title, 'khong co frame nao chan cham dat de do residual dL/dt')
        return
    sev = 'WARN' if worst[0] > PH30_RESIDUAL_WARN else 'PASS'
    if chibi:
        sev = 'INFO'
    _emit(R, rule, title, sev, f'residual RMS {worst[0]:.0%} moment',
          f'clip {worst[1]} frame {worst[2]}: RMS|dL/dt - r x F| / RMS|r x F| = {worst[0]:.0%} '
          f'(r = COM->diem tiep xuc, F = m*(g + a_com); chi INFO + WARN khi residual > '
          f'{PH30_RESIDUAL_WARN:.0%} — kiem tra nhat quan noi bo, khong phai loi animation truc tiep)'
          + (' — COM THAM KHAO (ti le lech Winter > 30%: ' + prop_det + ')' if chibi else ''))


# ----------------------------------------------------------------------------
# Mang D — khop / luc (PHYS-31..40). Moi detail deu kem PHC_D_WARN.
# ----------------------------------------------------------------------------
def _d_cands(bundles):
    return {n: b for n, b in bundles.items() if b['kind'] in ('walk', 'run')}


def ph31_moment(R, bundles):
    rule, title = 'GEN_PH_joint_moment_peak', 'Peak net joint moment (uoc tinh)'
    cands = _d_cands(bundles)
    if not cands:
        _info_na(R, rule, title, 'khong co clip Walk/Run de uoc tinh moment khop')
        return
    worst = (0.0, '', '', 0, 0.0, '')  # (peak, clip, joint, frame, ratio, kind)
    for name, b in cands.items():
        for jr, M in b['torque'].items():
            base = jr.split('_')[0]
            jkind = {'upperleg': 'hip', 'lowerleg': 'knee', 'foot': 'ankle'}.get(base)
            if jkind is None:
                continue
            mag = np.linalg.norm(M, axis=1)
            i = int(np.argmax(mag))
            ratio = mag[i] / PH31_MOMENT_WARN[b['kind']][jkind]
            if ratio > worst[4]:
                worst = (float(mag[i]), name, jr, i, float(ratio), b['kind'])
    if worst[4] == 0.0:
        _info_na(R, rule, title, 'khong tinh duoc torque (thieu khop chan / COM doan)')
        return
    jkind = {'upperleg': 'hip', 'lowerleg': 'knee', 'foot': 'ankle'}.get(
        worst[2].split('_')[0], 'hip')
    # CHI WARN TOI DA (cap): uoc tinh xep chong 3 xap xi (GRF proxy ->
    # phan bo 2 chan -> Newton-Euler + de Leva).
    w_kind = worst[5] if worst[5] in PH31_MOMENT_WARN else 'walk'
    sev = 'WARN' if worst[0] > PH31_MOMENT_WARN[w_kind][jkind] else 'PASS'
    _emit(R, rule, title, sev, f'peak {worst[0]:.2f} Nm/kg ({worst[2]})',
          f'clip {worst[1]} khop {worst[2]} frame {worst[3]}: peak |M| = {worst[0]:.2f} Nm/kg '
          f'(nguong {w_kind} {jkind} WARN > {PH31_MOMENT_WARN[w_kind][jkind]} Nm/kg '
          f'(FAIL {PH31_MOMENT_FAIL[w_kind][jkind]} chi tham khao — luat CHI WARN TOI DA, '
          f'khong FAIL: uoc tinh xep chong 3 xap xi); tham chieu Winter/OpenSim: knee extensor '
          f'~0,5-1,0 Nm/kg, ankle plantarflexor ~1,0-1,5 Nm/kg). '
          + PHC_D_WARN)


def ph32_power(R, bundles):
    rule, title = 'GEN_PH_joint_power_peak', 'Peak joint power (uoc tinh)'
    cands = _d_cands(bundles)
    if not cands:
        _info_na(R, rule, title, 'khong co clip Walk/Run de uoc tinh cong suat khop')
        return
    worst = (0.0, '', '', 0, '')
    wrong = (0.0, '', 0)
    any_power = False
    for name, b in cands.items():
        for jr, Pw in b['power'].items():
            if len(Pw) == 0:
                continue
            any_power = True
            i = int(np.argmax(np.abs(Pw)))
            if abs(Pw[i]) > abs(worst[0]):
                worst = (float(Pw[i]), name, jr, i, b['kind'])
        # Ti le sai dau luc CUOI stance (phase 70-100%) — CHI GHI DETAIL,
        # khong dung cham diem: cong suat am luc 30-50% stance la hap thu
        # lech tam binh thuong (mocap that cung 0,46-1,0).
        for s in ('L', 'R'):
            jr = 'foot_' + s
            if jr not in b['power']:
                continue
            hs = b['strikes'].get(s, [])
            for ci in range(len(hs) - 1):
                a, e = hs[ci], hs[ci + 1]
                if e - a < 5:
                    continue
                lo = a + int(0.70 * (e - a))
                hi = e
                seg = b['power'][jr][lo:hi]
                if len(seg) == 0:
                    continue
                frac = float((seg < 0).mean())
                if frac > wrong[0]:
                    wrong = (frac, name, lo)
    if not any_power:
        _info_na(R, rule, title, 'khong tinh duoc power (thieu torque hoac van toc goc khop)')
        return
    # CHI WARN TOI DA (cap) + chi tinh peak (ti le sai dau chi ghi detail).
    w_kind = worst[4] if worst[4] in PH32_POWER_WARN else 'walk'
    sev = 'WARN' if abs(worst[0]) > PH32_POWER_WARN[w_kind] else 'PASS'
    _emit(R, rule, title, sev,
          f'peak {worst[0]:.2f} W/kg ({worst[2]}); sai dau ankle cuoi stance {wrong[0]:.0%}',
          f'clip {worst[1]} khop {worst[2]} frame {worst[3]}: peak P = tau_world.(omega_xa - omega_gan) = {worst[0]:.2f} W/kg '
          f'(nguong {w_kind} WARN > {PH32_POWER_WARN[w_kind]} W/kg, FAIL {PH32_POWER_FAIL[w_kind]} chi tham khao — '
          f'luat CHI WARN TOI DA; tham chieu ankle peak ~2-3 W/kg, mocap chay that ~9 W/kg). '
          f'Co chan sai dau luc CUOI stance (phase 70-100%): {wrong[0]:.0%} frame P < 0 o clip {wrong[1]} '
          f'frame {wrong[2]} (chi ghi detail — cong suat am luc giua stance la hap thu lech tam binh thuong). '
          + PHC_D_WARN)


def ph33_angvel(R, bundles):
    rule, title = 'GEN_PH_joint_angvel_peak', 'Peak joint angular velocity theo khop'
    worst = (0.0, '', '', 0, 0.0, '', '')  # (spd, clip, joint, frame, ratio, base, kind)
    found = False
    for name, b in bundles.items():
        kind = b.get('kind', 'other')
        for jr, om in b['omega_series'].items():
            if om is None:
                continue
            spd = om[1]
            if len(spd) == 0:
                continue
            found = True
            # Lam muot SG5 truoc khi lay peak: peak tho nhay theo spike
            # don frame (v4 Walk lowerleg tho 928, SG5 619 deg/s).
            spd = ph_savgol(spd, window=5, poly=2, deriv=0, dt=DT)
            base = jr.split('_')[0]
            w_thr, f_thr = PH33_THRESH.get(kind, PH33_THRESH['other']).get(base, PH33_DEFAULT)
            i = int(np.argmax(spd))
            ratio = spd[i] / w_thr
            if ratio > worst[4] or not worst[2]:
                worst = (float(spd[i]), name, jr, i, float(ratio), base, kind)
    if not found:
        _info_na(R, rule, title, 'khong tinh duoc van toc goc khop (thieu sample quat)')
        return
    w_thr, f_thr = PH33_THRESH.get(worst[6], PH33_THRESH['other']).get(worst[5], PH33_DEFAULT)
    sev = 'FAIL' if worst[0] > f_thr else 'WARN' if worst[0] > w_thr else 'PASS'
    _emit(R, rule, title, sev, f'peak {worst[0]:.0f} deg/s ({worst[2]})',
          f'clip {worst[1]} khop {worst[2]} frame {worst[3]}: peak {worst[0]:.0f} deg/s '
          f'(nguong {worst[6]} khop {worst[5]} WARN > {w_thr:.0f}, FAIL > {f_thr:.0f} deg/s (peak sau lam muot SG5); '
          f'tham chieu: knee swing ~300-400 deg/s, hip ~200 deg/s; do bang goc geodesic '
          f'R(f+1)*R(f)^T — KHONG dung he toa do Euler/twist cua GEN_3A_forearm_twist; '
          f'khi hieu chinh phai kiem rieng forearm, khong lay nguong tu luat loi do)')


def ph34_angacc(R, bundles):
    rule, title = 'GEN_PH_joint_angacc_peak', 'Peak joint angular acceleration theo khop'
    worst = (0.0, '', '', 0)
    found = False
    for name, b in bundles.items():
        for jr, om in b['omega_series'].items():
            if om is None:
                continue
            spd = om[1]
            if len(spd) < 3:
                continue
            found = True
            # lam muot truoc khi dao ham (SG cua so 5)
            acc = np.abs(np.gradient(ph_savgol(spd, window=5, poly=2, deriv=0, dt=DT), DT))
            i = int(np.argmax(acc))
            if acc[i] > worst[0]:
                worst = (float(acc[i]), name, jr, i)
    if not found:
        _info_na(R, rule, title, 'khong tinh duoc gia toc goc khop (thieu sample quat)')
        return
    sev = 'FAIL' if worst[0] > PH34_ACC_FAIL else 'WARN' if worst[0] > PH34_ACC_WARN else 'PASS'
    _emit(R, rule, title, sev, f'peak {worst[0]:.0f} deg/s^2 ({worst[2]})',
          f'clip {worst[1]} khop {worst[2]} frame {worst[3]}: peak |d omega/dt| = {worst[0]:.0f} deg/s^2 '
          f'(nguong WARN > {PH34_ACC_WARN:.0f}, FAIL > {PH34_ACC_FAIL:.0f} deg/s^2 — '
          f'hieu chinh bang phan phoi that (mocap ~3-5k, attack ~10-22k deg/s^2); '
          f'dao ham van toc goc geodesic sau lam muot SG cua so 5 — KHONG dung he toa do cua '
          f'GEN_3A_forearm_twist)')


def ph35_spike(R, bundles):
    rule, title = 'GEN_PH_torque_spike', 'Torque spike (pop trong mien luc)'
    total = 0
    worst = (0.0, '', '', 0)
    for name, b in _d_cands(bundles).items():
        for jr, M in b['torque'].items():
            mag = np.linalg.norm(M, axis=1)
            if len(mag) < 5:
                continue
            d = np.abs(np.diff(mag))
            z, _med = phc_robust_z(d)
            med_d = float(np.median(d)) or 1e-12
            for i in range(len(d)):
                if abs(z[i]) > 12 and d[i] > 4 * med_d:
                    total += 1
                    if d[i] > worst[0]:
                        worst = (float(d[i]), name, jr, i + 1)
    # CHI WARN TOI DA (cap): spike dem tren tau uoc tinh (3 xap xi chong).
    sev = 'WARN' if total >= PH35_SPIKE_WARN else 'PASS'
    _emit(R, rule, title, sev, f'{total} torque spike',
          f'spike lon nhat d|tau| = {worst[0]:.2f} Nm/kg o clip {worst[1]} khop {worst[2]} '
          f'frame {worst[3]} (robust z > 12 tren dTau + dTau > 4x trung vi lan can, nhu '
          f'GEN_AS_motion_pop nhung tren tau thay vi gia toc vi tri; nguong de xuat '
          f'WARN >= {PH35_SPIKE_WARN} spike (FAIL {PH35_SPIKE_FAIL} chi tham khao — cap WARN). ' + PHC_D_WARN)


def ph36_pushoff(R, bundles):
    rule, title = 'GEN_PH_ankle_pushoff_timing', 'Ankle push-off timing'
    # Do theo STANCE (heel-strike -> toe-off), khong theo chu ky
    # heel-strike -> heel-strike (chu ky gom ca swing nen phase dinh cu
    # roi vao 0,0-0,21 = luc dap dat, khong phai push-off).
    worst = (1.0, '', 0)  # (phase, clip, frame) — phase NHO NHAT = te nhat
    found = False
    for name, b in _d_cands(bundles).items():
        for s in ('L', 'R'):
            jr = 'foot_' + s
            if jr not in b['power'] or s not in b['on_ground']:
                continue
            on = b['on_ground'][s]
            hs = b['strikes'].get(s, [])
            for a in hs:
                # Toe-off: frame dau sau strike ma chan roi dat.
                off = None
                for t in range(a + 1, b['n']):
                    if not on[t]:
                        off = t
                        break
                if off is None or off - a < 5:
                    continue
                found = True
                seg = b['power'][jr][a:off]
                pk = int(np.argmax(seg))
                phase = pk / (off - a)
                if phase < worst[0]:
                    worst = (float(phase), name, a + pk)
    if not found:
        _info_na(R, rule, title, 'khong tach duoc stance (can heel-strike + toe-off, stance >= 5 frame) hoac thieu ankle power')
        return
    phase = worst[0]
    # CHI WARN TOI DA (cap): dinh power do tren power uoc tinh.
    sev = 'WARN' if phase < PH36_PHASE_WARN[1] else 'PASS'
    _emit(R, rule, title, sev, f'dinh push-off o {phase:.0%} stance',
          f'clip {worst[1]} frame {worst[2]}: dinh ankle power (power MOI, dung khung world) o phase {phase:.0%} STANCE '
          f'(heel-strike -> toe-off; nguong PASS >= {PH36_PHASE_WARN[1]:.0%}, WARN {PH36_PHASE_WARN[0]:.0%}-{PH36_PHASE_WARN[1]:.0%}, '
          f'FAIL < {PH36_PHASE_WARN[0]:.0%} chi tham khao — luat CHI WARN TOI DA; dinh chuan cuoi stance). '
          + PHC_D_WARN)


def ph37_knee_loading(R, bundles):
    rule, title = 'GEN_PH_knee_loading_flex', 'Knee flexion luc loading response'
    worst = (180.0, '', 0)
    found = False
    for name, b in bundles.items():
        if b['kind'] != 'walk':
            continue
        for s in ('L', 'R'):
            if s not in b['knee_flex']:
                continue
            hs = b['strikes'].get(s, [])
            for ci in range(len(hs) - 1):
                a, e = hs[ci], hs[ci + 1]
                if e - a < 5:
                    continue
                found = True
                hi = min(a + max(2, int(0.12 * (e - a))), e - 1)
                df = float(b['knee_flex'][s][a:hi + 1].max() - b['knee_flex'][s][a])
                if df < worst[0]:
                    worst = (df, name, a)
    if not found:
        _info_na(R, rule, title, 'khong co clip Walk tach duoc chu ky de do knee loading response')
        return
    sev = 'FAIL' if worst[0] < PH37_FLEX_FAIL else 'WARN' if worst[0] < PH37_FLEX_WARN else 'PASS'
    _emit(R, rule, title, sev, f'min dFlex {worst[0]:.1f} deg',
          f'clip {worst[1]} heel-strike frame {worst[2]}: goi gap them {worst[0]:.1f} deg '
          f'trong 0-12% chu ky sau heel-strike (chuan gait 15-20 deg; nguong de xuat '
          f'WARN < {PH37_FLEX_WARN} deg, FAIL < {PH37_FLEX_FAIL} deg — goi duoi them sau khi cham dat)')


def ph38_hip_ext(R, bundles):
    rule, title = 'GEN_PH_hip_extension_stance', 'Hip extension luc terminal stance'
    worst = (180.0, '', 0)  # extension = -min(phi); cang am cang xau
    found = False
    for name, b in bundles.items():
        if b['kind'] != 'walk':
            continue
        for s in ('L', 'R'):
            if s not in b['hip_phi']:
                continue
            hs = b['strikes'].get(s, [])
            for ci in range(len(hs) - 1):
                a, e = hs[ci], hs[ci + 1]
                if e - a < 5:
                    continue
                found = True
                # stance ~ 0-60% chu ky; extension = -phi_min trong stance
                hi = a + int(0.60 * (e - a))
                ext = -float(b['hip_phi'][s][a:hi + 1].min())
                if ext < worst[0]:
                    worst = (ext, name, a)
    if not found:
        _info_na(R, rule, title, 'khong co clip Walk tach duoc chu ky de do hip extension')
        return
    sev = 'FAIL' if worst[0] < PH38_EXT_FAIL else 'WARN' if worst[0] < PH38_EXT_WARN else 'PASS'
    _emit(R, rule, title, sev, f'min extension {worst[0]:.1f} deg',
          f'clip {worst[1]} chu ky bat dau frame {worst[2]}: hong duoi nhat {worst[0]:.1f} deg '
          f'trong stance (phi = goc dui so voi phuong dung xuong, am = dui ra sau; '
          f'chuan gait max extension 10-20 deg; nguong de xuat WARN < {PH38_EXT_WARN} deg, '
          f'FAIL < {PH38_EXT_FAIL} deg — hong gap suot stance)')


def ph39_rocker(R, bundles):
    rule, title = 'GEN_PH_ankle_rocker', 'Ankle rocker (dorsiflexion midstance)'
    worst = (180.0, '', 0)
    found = False
    for name, b in bundles.items():
        if b['kind'] != 'walk':
            continue
        for s in ('L', 'R'):
            if s not in b['ankle_dorsi']:
                continue
            hs = b['strikes'].get(s, [])
            for ci in range(len(hs) - 1):
                a, e = hs[ci], hs[ci + 1]
                if e - a < 5:
                    continue
                found = True
                lo = a + int(0.10 * (e - a))
                hi = a + int(0.30 * (e - a))
                mx = float(b['ankle_dorsi'][s][lo:hi + 1].max())
                if mx < worst[0]:
                    worst = (mx, name, lo)
    if not found:
        _info_na(R, rule, title, 'khong co clip Walk tach duoc chu ky de do ankle rocker')
        return
    sev = ('FAIL' if worst[0] < PH39_DORSI_FAIL
           else 'WARN' if not (PH39_DORSI_WARN[0] <= worst[0] <= PH39_DORSI_WARN[1]) else 'PASS')
    _emit(R, rule, title, sev, f'max dorsiflexion {worst[0]:.1f} deg',
          f'clip {worst[1]} midstance frame {worst[2]}: dorsiflexion max {worst[0]:.1f} deg '
          f'trong 10-30% chu ky (dorsiflexion = 90 - goc knee-ankle-toe; nguong de xuat '
          f'WARN ngoai {PH39_DORSI_WARN[0]:.0f}-{PH39_DORSI_WARN[1]:.0f} deg, '
          f'FAIL < {PH39_DORSI_FAIL} deg — co chan plantarflex suot stance)')


def ph40_asym(R, bundles):
    rule, title = 'GEN_PH_torque_asym_lr', 'Joint torque asymmetry L/R'
    worst = (0.0, '', '')
    found = False
    for name, b in _d_cands(bundles).items():
        for base in ('upperleg', 'lowerleg', 'foot'):
            jl, jr = base + '_L', base + '_R'
            if jl not in b['torque'] or jr not in b['torque']:
                continue
            found = True
            pl = float(np.linalg.norm(b['torque'][jl], axis=1).max())
            pr = float(np.linalg.norm(b['torque'][jr], axis=1).max())
            mean = (pl + pr) / 2 or 1e-12
            asym = abs(pl - pr) / mean
            if asym > worst[0]:
                worst = (float(asym), name, base)
    if not found:
        _info_na(R, rule, title, 'khong tinh duoc torque 2 ben de do lech L/R')
        return
    # CHI WARN TOI DA (cap): asym do tren torque uoc tinh (3 xap xi chong).
    sev = 'WARN' if worst[0] > PH40_ASYM_WARN else 'PASS'
    _emit(R, rule, title, sev, f'max asym {worst[0]:.0%} ({worst[2]})',
          f'clip {worst[1]} khop {worst[2]}: peak |tau| L vs R lech {worst[0]:.0%} '
          f'(|L-R|/mean; nguong WARN > {PH40_ASYM_WARN:.0%}, FAIL {PH40_ASYM_FAIL:.0%} chi tham khao — cap WARN). '
          + PHC_D_WARN)


# ----------------------------------------------------------------------------
# Entry point — cung chu ky nhu check_ext6
# ----------------------------------------------------------------------------
def check_phys_cd(glb, sm, rig, R, roles, seg, dom):
    """Entry point mang C+D (PHYS-21..40). Tinh bundle 1 lan roi chay 20 luat;
    moi luat loi -> INFO, khong lam chet ca nhom."""
    if T is None:
        for d in DIAG_RULES_EXT7_CD:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được',
                  'thieu rigclaude_test (chay doc lap) — khong co _motion_samples')
        return
    try:
        ms = T._motion_samples(glb, rig, roles)
    except Exception as e:
        for d in DIAG_RULES_EXT7_CD:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được', str(e)[:200])
        return
    if not ms:
        for d in DIAG_RULES_EXT7_CD:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không có clip',
                  'File không có animation để đo')
        return
    try:
        bundles, chibi, prop_det = phc_build_bundles(glb, sm, rig, R, roles)
    except Exception as e:
        for d in DIAG_RULES_EXT7_CD:
            R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được',
                  f'loi build bundle: {e}'[:200])
        return
    H = sm.height
    jobs = [
        (ph21_wbam, (R, bundles, H, chibi, prop_det)),
        (ph22_cancel, (R, bundles, chibi, prop_det)),
        (ph23_flight_horiz, (R, bundles)),
        (ph24_apex_sym, (R, bundles)),
        (ph25_takeoff, (R, bundles)),
        (ph26_landing, (R, bundles)),
        (ph27_knee_absorb, (R, bundles)),
        (ph28_energy_flight, (R, bundles, chibi, prop_det)),
        (ph29_recovery, (R, bundles, chibi, prop_det)),
        (ph30_residual, (R, bundles, chibi, prop_det)),
        (ph31_moment, (R, bundles)),
        (ph32_power, (R, bundles)),
        (ph33_angvel, (R, bundles)),
        (ph34_angacc, (R, bundles)),
        (ph35_spike, (R, bundles)),
        (ph36_pushoff, (R, bundles)),
        (ph37_knee_loading, (R, bundles)),
        (ph38_hip_ext, (R, bundles)),
        (ph39_rocker, (R, bundles)),
        (ph40_asym, (R, bundles)),
    ]
    for fn, args in jobs:
        try:
            fn(*args)
        except Exception as e:
            R.add('X.phys_cd', 'PH', f'Bo test vat ly mang C+D ({fn.__name__})',
                  'INFO', 'lỗi khi chạy', str(e)[:200])


LOCO_RE = re.compile(r'walk|run|jog|sprint|jump|leap|hop|land', re.I)
WALK_RUN_RE = re.compile(r'walk|run|jog|sprint', re.I)

# --- Nguong de xuat (xem docstring dau file) ---
PH41_LAG_WARN = 6
PH41_LAG_FAIL = 12
PH41_LAG_NEG_FAIL = -2
PH42_OVER_WARN = 3
PH42_SETTLE_WARN = 0.5
PH42_UNDECAY_FAIL = 0.5
PH43_DEV_WARN = 0.50
PH43_DEV_FAIL = 1.00
PH44_STIFF_LO, PH44_STIFF_HI = 0.0, 4.0
PH44_DRAG_LO, PH44_DRAG_HI = 0.0, 1.0
PH44_GRAV_LO, PH44_GRAV_HI = 0.0, 2.0
PH45_MEAN_WARN = 10.0
PH45_MEAN_FAIL = 25.0
PH46_DYN_WARN = 0.03
PH46_DYN_FAIL = 0.10
PH47_DEAD_AMP = 0.05      # amp < 5% L khi than gia toc manh -> WARN (chet)
PH47_DEAD_AMP_FAIL = 0.01
PH47_BODY_ACC_HI = 2.0
PH47_SELF_AMP = 0.20      # amp > 20% L khi than gan nhu dung yen -> WARN (tu rung)
PH47_BODY_ACC_LO = 0.2
PH48_PHASE_WARN = 30.0
PH48_PHASE_FAIL = 5.0
PH49_JERK_WARN = 60.0  # nguong cu sai ~10 lan: di bo em ~24-50 m/s^3
PH49_JERK_FAIL = 120.0
PH50_DEV_WARN = 0.10
PH50_DEV_FAIL = 0.25
PH51_WALK_WARN = 0.5
PH51_WALK_FAIL = 0.8
PH51_RUN_WARN = 0.25
PH52_DEV_WARN = 0.40
PH52_DEV_FAIL = 0.70
PH53_VZ_WARN = 0.5
PH53_VZ_FAIL = 1.0
# Jump hoat hinh: v = sqrt(2gh) — nhay 0,5 m -> 3,1 m/s.
PH53_VZ_WARN_JUMP = 3.0
PH53_VZ_FAIL_JUMP = 6.0
PH54_WARN = 60.0
PH54_FAIL = 40.0
PH55_PATH_WARN = 0.50
PH56_WARN_LO, PH56_WARN_HI = 0.0, 15.0
PH56_FAIL_LO, PH56_FAIL_HI = -10.0, 30.0
PH57_WARN_LO, PH57_WARN_HI = 150.0, 210.0
PH57_FAIL_LO, PH57_FAIL_HI = 120.0, 240.0
PH58_RATIO_WARN = 1.1  # ti so = 1,00 tren 4 file (dau gan cung theo nguc)
PH58_RATIO_FAIL = 1.6
PH59_WALK_WARN = (-5.0, 10.0)
PH59_WALK_FAIL = (-15.0, 20.0)
PH59_RUN_WARN = (0.0, 20.0)
PH59_RUN_FAIL = (-10.0, 30.0)
PH60_WARN_MM = 20.0
PH60_FAIL_MM = 40.0

# de Leva (1996): (prox_role, dist_role, khoi luong, frac COM tu dau gan).
# Hai ben nhan doi; tong = 1,0. Tay: COM nam o ban tay lay gan dung vi tri
# khop hand (khong co ngon tay trong GLB) — ghi ro trong detail khi dung.
# Winter (2009) ti le chuan %H de kiem tra com_reference (§0.1)
DIAG_RULES_EXT7_EF = [
    dict(prefix='GEN_PH_secondary_lag', rule='GEN_PH_secondary_lag',
         cause='PHYS-41: Vai/toc di SAU than qua muon (> 6 frame) hoac di TRUOC than (lag am) — sai nhan qua, chac chan la key tay.',
         fix='Key lai chuoi thu cap theo sau than: dich key vai/toc tre hon key than 2-4 frame, khong key vai di truoc than.', priority='high'),
    dict(prefix='GEN_PH_secondary_overshoot', rule='GEN_PH_secondary_overshoot',
         cause='PHYS-42: Sau khi than dung, vai/toc dao dong qua nhieu lan hoac lau tat (> 0,5 s) — thieu damping; hoac dung ngay = vai cung do.',
         fix='Them damping cho chuoi thu cap (tang dragForce neu la VRM SpringBone) hoac key bien do giam dan sau khi than dung.', priority='medium'),
    dict(prefix='GEN_PH_secondary_freq', rule='GEN_PH_secondary_freq',
         cause='PHYS-43: Tan so dao dong rieng cua chuoi thu cap lech xa con lac f=(1/2pi)*sqrt(g/L) — stiffness sai so voi do dai chuoi.',
         fix='Chinh stiffness/drag cua chuoi theo do dai that: chuoi dai rung cham, chuoi ngan rung nhanh; khong ep tan so bang key tay.', priority='low'),
    dict(prefix='GEN_PH_springbone_params', rule='GEN_PH_springbone_params',
         cause='PHYS-44: Tham so VRMC_springBone vo ly (stiffness/drag/gravityPower ngoai khoang, hitRadius <= 0, chuoi khong co collider) — runtime se rung/xuyen than.',
         fix='Dua stiffness ve 0-4, dragForce ve 0-1, gravityPower ve 0-2, hitRadius > 0 va gan it nhat 1 colliderGroup cho moi spring.', priority='medium'),
    dict(prefix='GEN_PH_springbone_resim', rule='GEN_PH_springbone_resim',
         cause='PHYS-45: Xuong phu da bake lech mo phong Verlet dung tham so trong file (mean > 10 deg) — clip bake bang solver khac / key tay.',
         fix='Bake lai chuoi phu bang dung solver VRM SpringBone voi tham so trong file, hoac sua tham so cho khop clip da bake.', priority='low'),
    dict(prefix='GEN_PH_garment_pen_time', rule='GEN_PH_garment_pen_time',
         cause='PHYS-46: Mep ao xuyen than theo % thoi gian luc dong (> 3% frame) — loi dong luc vung manh, khac loi rig luc dung yen.',
         fix='Day mep ao ra ngoai them, tang hitRadius/collider vung xuyen, hoac giam bien do vung ao luc than gia toc manh.', priority='medium'),
    dict(prefix='GEN_PH_secondary_amplitude', rule='GEN_PH_secondary_amplitude',
         cause='PHYS-47: Than gia toc manh ma toc/duoi/vai gan nhu khong dong (chuoi chet, limb-dead phien ban vai) hoac than dung yen ma vai tu rung (nhieu key).',
         fix='Neu chuoi chet: gan lai secondary motion (SpringBone hoac key theo gia toc than). Neu tu rung: xoa key nhieu luc than dung yen.', priority='high'),
    dict(prefix='GEN_PH_secondary_phase', rule='GEN_PH_secondary_phase',
         cause='PHYS-48: Vai/toc gan nhu cung pha voi than (phase lag < 30 deg) — vai bi skin cung theo than, khong co secondary that.',
         fix='Tach vai/toc thanh chuoi phu rieng (SpringBone hoac xuong phu) de no tre pha 90-180 deg sau than khi doi huong.', priority='low'),
    dict(prefix='GEN_PH_com_jerk', rule='GEN_PH_com_jerk',
         cause='PHYS-49: Jerk cua COM lon (RMS > 60 m/s^3 WARN, > 120 m/s^3 FAIL — nguong cu 5/10 sai ~10 lan) — trong tam giat trong khi tung khop muot, root motion bi sua tay.',
         fix='Lam muot quy dao COM/root (loai key le o root/Hips), kiem tra lai root motion truoc khi sua khop.', priority='medium'),
    dict(prefix='GEN_PH_root_vs_com_travel', rule='GEN_PH_root_vs_com_travel',
         cause='PHYS-50: Root bone XZ di lech COM XZ > 10% — root bone khong dai dien than (root bi keo tay).',
         fix='Bake lai root motion theo COM/Hips, hoac sua root bone ve dung quy dao than.', priority='medium'),
    dict(prefix='GEN_PH_froude_number', rule='GEN_PH_froude_number',
         cause='PHYS-51: So Froude Fr=v^2/(g*L_chan) mau thuan nhan clip: Walk ma Fr > 0,5 thuc ra dang chay; Run ma Fr < 0,25 thuc ra dang di.',
         fix='Doi nhan clip cho dung toc do that, hoac sua toc do COM/root cho khop nhan (Walk Fr < 0,5, Run Fr > 0,25).', priority='medium'),
    dict(prefix='GEN_PH_step_freq_pendulum', rule='GEN_PH_step_freq_pendulum',
         cause='PHYS-52: Tan so buoc lech xa tan so con lac tu nhien cua chan (1/2pi)*sqrt(g/L) — nhip bi ep bang key tay hoac chan sai ti le.',
         fix='Chinh cadence ve gan tan so con lac tu nhien cua chan, hoac kiem tra lai ti le dai chan.', priority='low'),
    dict(prefix='GEN_PH_com_vz_landing', rule='GEN_PH_com_vz_landing',
         cause='PHYS-53: Luc heel-strike, van toc dung COM |vz| > 0,5 m/s — cam xuong manh, roi tu do vao chan tru thay vi doi huong mem.',
         fix='Lam mem tiep dat: giam vz COM truoc heel-strike (giai doan ha xuong cham hon) hoac them gập goi hap thu.', priority='medium'),
    dict(prefix='GEN_PH_physics_composite', rule='GEN_PH_physics_composite',
         cause='PHYS-54: Diem vat ly tong hop (trung binh diem cac luat PHYS) thap — mang vat ly yeu nhat can uu tien sua.',
         fix='Sua theo mang yeu nhat ghi trong detail (can bang / tiep xuc / thu cap / tong hop).', priority='medium'),
    dict(prefix='GEN_PH_zmp_path_double_support', rule='GEN_PH_zmp_path_double_support',
         cause='PHYS-55: Khi doi chan, ZMP/COP khong chay muot tu got chan sau ra mui chan truoc (duong < 50% khoang cach 2 chan) hoac nhay coc > 1 chieu dai ban chan/frame.',
         fix='Key chuyen tai muot trong double support: ZMP di lien tuc got sau -> mui truoc, khong dich chuyen dot ngot.', priority='low'),
    dict(prefix='GEN_PH_foot_progression_angle', rule='GEN_PH_foot_progression_angle',
         cause='PHYS-56: Ban chan luc di toe-out ngoai 0-15 deg (xoay vao trong < -10 deg hoac ra qua > 30 deg) — sai gait.',
         fix='Xoay ban chan luc stance ve toe-out ~7 deg so voi huong tien (COM velocity).', priority='medium'),
    dict(prefix='GEN_PH_arm_leg_phase', rule='GEN_PH_arm_leg_phase',
         cause='PHYS-57: Tay vung CUNG PHA voi chan cung ben thay vi NGUOC PHA 180 deg — di nhu robot / tay chan vung cung luc (loi da gap that o monster2).',
         fix='Dao pha vung tay: tay trai theo chan phai va nguoc lai, lech pha ~180 deg luc Walk/Run.', priority='high'),
    dict(prefix='GEN_PH_head_stabilization', rule='GEN_PH_head_stabilization',
         cause='PHYS-58: Dau lac hon nguc (ti so van toc goc head/trunk > 1,1 WARN, > 1,6 FAIL) luc di/chay — thieu on dinh dau.',
         fix='Giu dau on dinh trong khong gian khi than di chuyen: giam bien do xoay dau theo nhip buoc, bu tru bang co.', priority='medium'),
    dict(prefix='GEN_PH_trunk_lean', rule='GEN_PH_trunk_lean',
         cause='PHYS-59: Than nghieng truoc qua nhieu luc di/chay (Walk ngoai -5..10 deg, Run ngoai 0..20 deg) — chui hoac phanh.',
         fix='Dua lean ve Walk ~0-5 deg, Run ~5-15 deg (vector Hips->Chest so voi phuong dung).', priority='medium'),
    dict(prefix='GEN_PH_knee_valgus', rule='GEN_PH_knee_valgus',
         cause='PHYS-60: Goi sap vao trong > 20 mm so voi duong hong-mat ca luc single support — valgus dong, de dau goi.',
         fix='Day goi ra ngoai ve dung duong hong-mat ca luc chiu tai; tang suc co hông neu la mocap that.', priority='medium'),
]


# ----------------------------------------------------------------------------
# Helper chung mang E+F (tien to phe_)
# ----------------------------------------------------------------------------
def phe_canon(name):
    """Ten xuong -> (side 'L'/'R'/None, base lower) — don gian, chi dung noi bo
    cho COM + chuoi thu cap (khong dung he toa do Euler cua GEN_3A_*)."""
    n = (name or '').lower()
    for pre in ('mixamorig:', 'mixamorig_', 'def-', 'def_', 'org-', 'org_',
                'cc_base_', 'bip01 ', 'bip001 ', 'b_', 'bn_', 'j_bip_c_',
                'j_bip_l_', 'j_bip_r_', 'j_'):
        if n.startswith(pre):
            n = n[len(pre):]
            break
    n = re.sub(r'(\.\d+|_\d+)$', '', n)
    side = None
    for tok, s in (('left', 'L'), ('right', 'R'), ('_l', 'L'), ('_r', 'R'),
                   ('.l', 'L'), ('.r', 'R')):
        if n.startswith(tok):
            side, n = s, n[len(tok):].lstrip('_')
            break
        if n.endswith(tok):
            side, n = s, n[:-len(tok)].rstrip('_')
            break
    return side, n


def phe_role_index(rig, roles, role):
    """Chi so khop (k) theo role; None neu thieu."""
    k = roles.get(role) if isinstance(roles, dict) else None
    if k is not None and 0 <= int(k) < len(rig.joints):
        return int(k)
    return None


def phe_find_joint(rig, *cands):
    """Tim khop theo ten (canon): tra chi so k dau tien khop 1 trong cands
    (moi cand la (side, base-substring))."""
    for k, nm in enumerate(rig.names):
        side, base = phe_canon(nm)
        for cs, cb in cands:
            if (cs is None or cs == side) and cb in base:
                return k
    return None


def phe_joint_world(rig, ov):
    """Ma tran world (J,4,4) — qua T neu co, neu khong dung rig.world truc tiep."""
    if T is not None:
        try:
            return np.asarray(T.joint_world(rig, ov), float)
        except Exception:
            pass
    try:
        cache = {}
        return np.stack([rig.world(j, ov, cache) for j in rig.joints]).astype(float)
    except Exception:
        return None


def phe_sample_all(glb, rig):
    """Mau @30fps: {clip: dict(n, fps, dur, pos (n,J,3), rot (n,J,3,3))}.
    Rot can cho PHYS-45 (re-sim) + PHYS-58 (van toc goc dau the gioi)."""
    out = {}
    try:
        rest = phe_joint_world(rig, {})
    except Exception:
        rest = None
    if rest is None:
        return out, None
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        try:
            dur = float(rig.duration(an))
        except Exception:
            continue
        n = max(2, int(round(dur * FPS)) + 1)
        pos = np.zeros((n, len(rig.joints), 3))
        rot = np.zeros((n, len(rig.joints), 3, 3))
        ok = True
        for i, t in enumerate(np.linspace(0, dur, n)):
            try:
                ov = rig.sample(an, t)
                Wm = phe_joint_world(rig, ov)
            except Exception:
                ok = False
                break
            if Wm is None:
                ok = False
                break
            pos[i] = Wm[:, :3, 3]
            rot[i] = Wm[:, :3, :3]
        if ok:
            out[name] = dict(n=n, fps=FPS, dur=dur, pos=pos, rot=rot)
    return out, rest


def phe_com_deleva(samples, rig, roles, rest):
    """COM de Leva (§0.1) theo clip: {clip: (n,3)} + co 'com_ref' neu ti le
    co the lech chuan Winter > 30% (khi do COM chi la tham khao)."""
    H = 0.0
    try:
        H = float(np.ptp(rest[:, 1, 3])) or 1.0
    except Exception:
        H = 1.0
    # do dai doan luc nghi (tu rest) de kiem tra ti le Winter
    def _rest_pos(role):
        k = phe_role_index(rig, roles, role)
        if k is None:
            k = phe_find_joint(rig, (None, role))
        return None if k is None else rest[k, :3, 3]
    # Kiem ti le Winter dung chung (chi 5 link khop that, khong tinh cap
    # neck->head; xem docstring). worst_seg = link lech nhat (vd 'thigh_L').
    worst_dev, _wt, _full = ph_body_proportion_dev(_rest_pos, H)
    worst_seg = _wt.split(' ')[0] if _wt else ''
    com_ref = worst_dev > 0.30
    # bang anh xa role -> chi so khop (uu tien roles, roi tim theo ten)
    idx = {}
    for role in ('neck', 'head', 'hips', 'chest', 'spine', 'shoulder_L',
                 'shoulder_R', 'lowerarm_L', 'lowerarm_R', 'hand_L', 'hand_R',
                 'upperleg_L', 'upperleg_R', 'lowerleg_L', 'lowerleg_R',
                 'foot_L', 'foot_R', 'toe_L', 'toe_R'):
        k = phe_role_index(rig, roles, role)
        if k is None:
            base = {'shoulder_L': 'shoulder', 'shoulder_R': 'shoulder',
                    'upperleg_L': 'upperleg', 'upperleg_R': 'upperleg',
                    'lowerleg_L': 'lowerleg', 'lowerleg_R': 'lowerleg',
                    'foot_L': 'foot', 'foot_R': 'foot',
                    'toe_L': 'toe', 'toe_R': 'toe'}.get(role, role)
            side = 'L' if role.endswith('_L') else 'R' if role.endswith('_R') else None
            k = phe_find_joint(rig, (side, base))
        idx[role] = k
    coms = {}
    for name, d in samples.items():
        pos = d['pos']
        n = len(pos)
        com = np.zeros((n, 3))
        wsum = 0.0
        for _key, prox, dist, w, frac, _kf, _kind in PH_SEGMENTS:
            kp, kd = idx.get(prox), idx.get(dist)
            if kp is None:
                continue
            if kd is None:
                kd = kp
            seg_com = pos[:, kp] + frac * (pos[:, kd] - pos[:, kp])
            com += w * seg_com
            wsum += w
        if wsum > 0.5:
            com /= wsum
        else:  # khong du khop de tinh de Leva -> fallback trung binh khop
            com = pos.mean(axis=1)
        coms[name] = com
    return coms, com_ref, worst_dev, worst_seg


def phe_floor(samples):
    """San p10 (GEN_AS_floor_p10): phan vi 10% diem thap nhat moi frame."""
    lows = []
    for d in samples.values():
        lows.append(d['pos'][:, :, 1].min(axis=1))
    if not lows:
        return 0.0
    lows = np.concatenate(lows)
    return ph_floor_p10(lows)


def phe_contact(samples, rig, roles, rest, floor):
    """Tiep xuc theo GEN_AS_contact_def, moi clip/chan.
    Tra {clip: {'L': dict(on, planted, strikes:[frame], lifts), 'R': ...}}.
    planted: cao < 30 mm VA toc do < 120 mm/s; on_ground: chi theo cao do."""
    out = {}
    for name, d in samples.items():
        pos = d['pos']
        n = len(pos)
        entry = {}
        for side in ('L', 'R'):
            toe = phe_role_index(rig, roles, f'toe_{side}')
            foot = phe_role_index(rig, roles, f'foot_{side}')
            k = toe if toe is not None else foot
            if k is None:
                continue
            p = pos[:, k]
            try:
                rest_y = float(rest[k, 1, 3])
            except Exception:
                rest_y = float(p[:, 1].min())
            # cao do tinh tu san (y - floor); rest_y la Y tuyet doi luc nghi
            h = p[:, 1] - floor
            rest_h = rest_y - floor
            cth = ph_contact_h(rest_h)
            v = np.zeros(n)
            if n > 1:
                v[1:] = np.linalg.norm(np.diff(p, axis=0), axis=1) * FPS
                v[0] = v[1]
            on = h < cth
            planted = on & (v < 0.12)
            strikes = [i for i in range(1, n) if on[i] and not on[i - 1]]
            lifts = [i for i in range(1, n) if not on[i] and on[i - 1]]
            entry[side] = dict(on=on, planted=planted, strikes=strikes,
                               lifts=lifts, h=h, v=v, k=k)
        out[name] = entry
    return out


def phe_xcorr_lag(driver, follower, maxlag=15):
    """Lag (frame) cua follower so voi driver tai tuong quan cuc dai.
    Duong = follower di SAU driver. Tra (lag, corr_max)."""
    a = np.asarray(driver, float)
    b = np.asarray(follower, float)
    if len(a) < 8 or len(b) < 8:
        return 0, 0.0
    a = a - a.mean()
    b = b - b.mean()
    sa, sb = a.std(), b.std()
    if sa < 1e-12 or sb < 1e-12:
        return 0, 0.0
    a, b = a / sa, b / sb
    n = len(a)
    best_lag, best_c = 0, -2.0
    for lag in range(-maxlag, maxlag + 1):
        if lag >= 0:
            aa, bb = a[:n - lag] if lag else a, b[lag:] if lag else b
        else:
            aa, bb = a[-lag:], b[:n + lag]
        if len(aa) < 8:
            continue
        c = float(np.mean(aa * bb))
        if c > best_c:
            best_c, best_lag = c, lag
    return best_lag, best_c


def phe_period(sig, fps=FPS):
    """Chu ky chinh (frame) bang autocorrelation: dinh dau tien sau lag >= 8."""
    a = np.asarray(sig, float)
    a = a - a.mean()
    if a.std() < 1e-12 or len(a) < 24:
        return None
    a = a / a.std()
    ac = np.correlate(a, a, mode='full')[len(a) - 1:]
    ac = ac / max(ac[0], 1e-12)
    for lag in range(8, len(ac) - 1):
        if ac[lag] > ac[lag - 1] and ac[lag] >= ac[lag + 1] and ac[lag] > 0.3:
            return lag
    return None


def phe_freq_zero_cross(sig, fps=FPS):
    """Tan so (Hz) bang dem zero-crossing (sau khi tru mean)."""
    a = np.asarray(sig, float)
    a = a - a.mean()
    if len(a) < 8 or a.std() < 1e-12:
        return None
    s = np.sign(a)
    s[s == 0] = 1
    zc = int((np.diff(s) != 0).sum())
    dur = len(a) / fps
    return (zc / 2.0) / dur if dur > 0 else None


def phe_ang_vel_world(rot):
    """Van toc goc the gioi (rad/s) tu chuoi ma tran xoay (n,3,3): goc geodesic
    giua 2 frame lien tiep x fps. Tra (n-1,) deg/s."""
    n = len(rot)
    if n < 2:
        return np.zeros(0)
    R0, R1 = rot[:-1], rot[1:]
    dR = np.einsum('nij,njk->nik', R1, np.transpose(R0, (0, 2, 1)))
    tr = np.trace(dR, axis1=1, axis2=2)
    ang = np.arccos(np.clip((tr - 1.0) / 2.0, -1, 1))
    return np.degrees(ang) * FPS


def phe_root_carrier(rig, roles, samples):
    """Khop mang root motion: trong cac file Mixamo/VRM, node goc armature
    (jparent == -1, vd 'Bone'/'Root') thuong DUNG YEN — root motion that nam o
    Hips. Chon trong cac ung vien (node goc + Hips) khop co tong quang duong
    XZ lon nhat qua cac clip; tra (k, ten)."""
    cands = []
    for k in range(len(rig.joints)):
        if rig.jparent.get(k, -1) == -1:
            cands.append(k)
    hk = phe_role_index(rig, roles, 'hips')
    if hk is not None and hk not in cands:
        cands.append(hk)
    # them cac khop than co the mang root motion (vd Fox: spine/body di
    # chuyen ca con trong khi _rootJoint dung yen)
    for k, nm in enumerate(rig.names):
        _, base = phe_canon(nm)
        if any(tok in base for tok in ('spine', 'body', 'pelvis', 'hip', 'torso')):
            if k not in cands:
                cands.append(k)
    if not cands:
        return None, ''
    best_k, best_tr = cands[0], -1.0
    for k in cands:
        tr = 0.0
        for d in samples.values():
            if len(d['pos']) > 1:
                tr += float(np.linalg.norm(
                    np.diff(d['pos'][:, k][:, [0, 2]], axis=0), axis=1).sum())
        if tr > best_tr:
            best_k, best_tr = k, tr
    return best_k, rig.names[best_k] if best_k < len(rig.names) else str(best_k)


def phe_froude(v, leg_len):
    """Fr = v^2/(g*L_chan) (Alexander 1976)."""
    if leg_len is None or leg_len <= 0:
        return None
    return float(v * v / (G * leg_len))


def phe_secondary_chains(rig, roles, rest=None):
    """Chuoi xuong phu: ten chua hair/skirt/tail/cloth/robe/dress/ponytail/
    cape/ear/feather/fringe/apron/scarf/bun/braid... (khong thuoc core roles).
    Gom theo jparent thanh chuoi root->tip. Tra [{root, joints:[k...], L}].
    L do bang vi tri world luc nghi (rest) — CUNG khong gian voi sample;
    dung rig.bind se sai don vi khi node co scale (vd Fox: bind cho L=53 m)."""
    core = set()
    if isinstance(roles, dict):
        # chi loai chi chinh / than; 'tail' GIU LAI lam chuoi thu cap
        # (map_roles co the map duoi thanh role 'tail')
        core = {int(v) for k, v in roles.items()
                if not str(k).startswith('tail') and
                (isinstance(v, int) or (isinstance(v, float) and float(v).is_integer()))}
    keys = ('hair', 'skirt', 'tail', 'cloth', 'robe', 'dress', 'ponytail',
            'cape', 'feather', 'fringe', 'apron', 'scarf', 'bun', 'braid',
            'ear', 'tongue', 'ribbon', 'sleeve', 'hem', 'veil', 'plume')
    sec = []
    for k, nm in enumerate(rig.names):
        if k in core:
            continue
        _, base = phe_canon(nm)
        if any(phe_sec_key(base, key) for key in keys):
            sec.append(k)
    if not sec:
        return []
    secset = set(sec)
    children = {}
    for k in sec:
        p = rig.jparent.get(k, -1)
        children.setdefault(p, []).append(k)
    chains = []
    for k in sec:
        p = rig.jparent.get(k, -1)
        if p in secset:
            continue  # chi root cua chuoi
        # di theo nhanh con dai nhat (don nhan)
        chain = [k]
        cur = k
        while True:
            ch = [c for c in children.get(cur, []) if c in secset]
            if len(ch) != 1:
                break
            cur = ch[0]
            chain.append(cur)
        chains.append(chain)
    # do dai chuoi luc nghi (vi tri world luc nghi; fallback bind)
    def _rp(k):
        try:
            if rest is not None:
                return rest[k, :3, 3]
        except Exception:
            pass
        return rig.bind[k, :3, 3]
    out = []
    for chain in chains:
        L = 0.0
        try:
            for a, b in zip(chain[:-1], chain[1:]):
                L += float(np.linalg.norm(_rp(b) - _rp(a)))
            if len(chain) >= 1:
                p0 = rig.jparent.get(chain[0], -1)
                if p0 >= 0:
                    L += float(np.linalg.norm(_rp(chain[0]) - _rp(p0)))
        except Exception:
            pass
        out.append(dict(root=chain[0], joints=chain, L=L))
    return out


def phe_sec_key(base, key):
    """Kiem tra ten xuong co chua tu khoa thu cap, theo TOKEN (khong substring
    tho): 'ear' trong 'forearm' KHONG tinh; 'tail01'/'ponytail' thi tinh."""
    for tok in re.split(r'[^a-z]+', base):
        if not tok:
            continue
        if tok == key:
            return True
        if tok.startswith(key) and tok[len(key):].isdigit():
            return True
        if tok.endswith(key) and len(tok) > len(key) + 1:
            return True
    return False


def phe_garment_hem(glb, sm, rig, roles):
    """Vung vai: dinh co skin weight chu dao thuoc Hips/Spine/Chest VA y < hong
    (merge §2.5). Mep vai = 30% dinh thap nhat trong vung vai (toi da 400 dinh).
    Tra (idx (V,), w (V,4), jslot (V,4)) theo sm.P, hoac None."""
    try:
        hips_k = phe_role_index(rig, roles, 'hips')
        if hips_k is None:
            return None
        hips_y = float(rig.bind[hips_k, 1, 3])
        torso = set()
        for r in ('hips', 'spine', 'chest'):
            k = phe_role_index(rig, roles, r)
            if k is not None:
                torso.add(k)
        if not torso:
            return None
        skins = glb.g.get('skins', [])
        if not skins:
            return None
        idx_all, w_all, j_all = [], [], []
        for (mi, pi, off, n) in sm.prims:
            pr = glb.g['meshes'][mi]['primitives'][pi]
            at = pr.get('attributes', {})
            if 'JOINTS_0' not in at or 'WEIGHTS_0' not in at:
                continue
            J = glb.acc(at['JOINTS_0']).astype(int)
            W = glb.acc(at['WEIGHTS_0']).astype(float)
            P = sm.P[off:off + n]
            dom = np.argmax(W, axis=1)
            wmax = W[np.arange(n), dom]
            jdom = J[np.arange(n), dom]
            keep = np.array([(j in torso) and (wmax[i] > 0.25) and
                             (P[i, 1] < hips_y - 0.02)
                             for i, j in enumerate(jdom)])
            ii = np.where(keep)[0]
            if len(ii):
                idx_all.append(off + ii)
                w_all.append(W[ii])
                j_all.append(J[ii])
        if not idx_all:
            return None
        idx = np.concatenate(idx_all)
        W = np.concatenate(w_all, axis=0)
        J = np.concatenate(j_all, axis=0)
        ys = sm.P[idx, 1]
        thr = np.percentile(ys, 30)
        hem = idx[ys <= thr]
        keep = np.arange(len(hem))
        if len(keep) > 400:  # lay mau deu
            keep = np.linspace(0, len(hem) - 1, 400).astype(int)
        sel = np.where(np.isin(idx, hem[keep]))[0]
        return idx[sel], W[sel], J[sel]
    except Exception:
        return None


def phe_garment_traj(glb, sm, rig, samples, hem):
    """Vi tri mep vai theo frame (LBS): {clip: (n,V,3)}. Chi dung dinh hem."""
    idx, W, J = hem
    P = sm.P[idx].astype(float)  # (V,3)
    Ph = np.concatenate([P, np.ones((len(P), 1))], axis=1)  # (V,4)
    out = {}
    for name, d in samples.items():
        n = d['n']
        traj = np.zeros((n, len(P), 3))
        for i in range(n):
            acc = np.zeros((len(P), 3))
            for s in range(4):
                js = J[:, s]
                ws = W[:, s]
                if not np.any(ws > 0):
                    continue
                # Wm_j @ ibm_j cho moi dinh: gom theo joint slot duy nhat
                for j in np.unique(js):
                    m = js == j
                    if not np.any(m):
                        continue
                    # ma tran world day du tu rot (n,J,3,3) + pos (n,J,3)
                    Rm = np.eye(4)
                    Rm[:3, :3] = d['rot'][i, j]
                    Rm[:3, 3] = d['pos'][i, j]
                    try:
                        ibm = np.asarray(rig.ibm[j], float)
                    except Exception:
                        ibm = np.eye(4)
                    T = Rm @ ibm
                    acc[m] += ws[m, None] * (Ph[m] @ T.T)[:, :3]
            traj[i] = acc
        out[name] = traj
    return out


def phe_verlet_springbone(chain_joints, rest, samples_clip, params, colliders):
    """Re-sim 1 chuoi SpringBone bang Verlet theo spec VRM (S3 §Algorithm):
    inertia=(cur-prev)*(1-drag); stiffness=dt*parentWorldRot*initLocalRot*
    boneAxis*stiffness; external=dt*gravityDir*gravityPower; giu do dai
    xuong; day khoi collider sphere/capsule. Tra goc lech (deg) bake vs sim
    moi frame cho tung khop chuoi (mean/max o tip)."""
    dt = DT
    stiff = params.get('stiffness', 1.0)
    drag = params.get('drag', 0.5)
    grav_pow = params.get('gravityPower', 0.0)
    grav_dir = np.asarray(params.get('gravityDir', [0, -1, 0]), float)
    grav_dir = grav_dir / (np.linalg.norm(grav_dir) + 1e-12)
    hit_r = params.get('hitRadius', 0.02)
    pos = samples_clip['pos']
    rot = samples_clip['rot']
    n = samples_clip['n']
    # huong nghi cua con trong he cha (tu rest): initLocalRot*boneAxis
    rest_dir = {}
    rest_len = {}
    for k in chain_joints:
        p = None
        # cha trong chuoi (hoac cha that neu la root chuoi)
        try:
            p = _CHAIN_PARENT.get(k, -1)
        except Exception:
            p = -1
        if p is None or p < 0:
            rest_dir[k] = np.array([0.0, -1.0, 0.0])
            rest_len[k] = 0.1
            continue
        try:
            pr_rot = rest[p, :3, :3]
            d = rest[k, :3, 3] - rest[p, :3, 3]
            L = float(np.linalg.norm(d))
            rest_len[k] = L if L > 1e-6 else 0.1
            rest_dir[k] = (np.linalg.inv(pr_rot) @ (d / max(L, 1e-6)))
        except Exception:
            rest_dir[k] = np.array([0.0, -1.0, 0.0])
            rest_len[k] = 0.1
    # trang thai: prev/cur tail (world) khoi tao = vi tri bake frame 0
    cur = {k: pos[0, k].copy() for k in chain_joints}
    prev = {k: pos[0, k].copy() for k in chain_joints}
    errs = []
    for i in range(n):
        frame_err = []
        for k in chain_joints:
            p = _CHAIN_PARENT.get(k, -1)
            if p is None or p < 0:
                continue
            parent_pos = pos[i, p]
            parent_rot = rot[i, p]
            inertia = (cur[k] - prev[k]) * (1.0 - drag)
            stiff_v = dt * (parent_rot @ rest_dir[k]) * stiff
            ext = dt * grav_dir * grav_pow
            nxt = cur[k] + inertia + stiff_v + ext
            d = nxt - parent_pos
            nd = np.linalg.norm(d)
            if nd > 1e-9:
                nxt = parent_pos + d / nd * rest_len[k]
            # collider: sphere (center, r) / capsule (a, b, r) — the gioi
            for col in colliders:
                if col['kind'] == 'sphere':
                    c = col['center'](samples_clip, i)
                    delta = nxt - c
                    dist = float(np.linalg.norm(delta)) - col['r'] - hit_r
                    if dist < 0:
                        direction = delta / (np.linalg.norm(delta) + 1e-12)
                        nxt = nxt - direction * dist
                        d = nxt - parent_pos
                        nd = np.linalg.norm(d)
                        if nd > 1e-9:
                            nxt = parent_pos + d / nd * rest_len[k]
                else:  # capsule
                    a, b = col['a'](samples_clip, i), col['b'](samples_clip, i)
                    ab = b - a
                    t = float(np.clip(np.dot(nxt - a, ab) /
                                      (np.dot(ab, ab) + 1e-12), 0, 1))
                    closest = a + t * ab
                    delta = nxt - closest
                    dist = float(np.linalg.norm(delta)) - col['r'] - hit_r
                    if dist < 0:
                        direction = delta / (np.linalg.norm(delta) + 1e-12)
                        nxt = nxt - direction * dist
                        d = nxt - parent_pos
                        nd = np.linalg.norm(d)
                        if nd > 1e-9:
                            nxt = parent_pos + d / nd * rest_len[k]
            # goc lech bake vs sim (huong tu cha toi tail)
            baked_dir = pos[i, k] - parent_pos
            sim_dir = nxt - parent_pos
            nb, ns = np.linalg.norm(baked_dir), np.linalg.norm(sim_dir)
            if nb > 1e-9 and ns > 1e-9:
                cosang = float(np.clip(np.dot(baked_dir / nb, sim_dir / ns), -1, 1))
                frame_err.append(math.degrees(math.acos(cosang)))
            prev[k] = cur[k]
            cur[k] = nxt
        if frame_err:
            errs.append(float(np.mean(frame_err)))
    if not errs:
        return None
    return dict(mean=float(np.mean(errs)), max=float(np.max(errs)),
                n_frames=len(errs))


_CHAIN_PARENT = {}


def phe_vrm_springbone(glb, rig):
    """Doc extensions.VRMC_springBone: tra (springs, colliders, collider_nodes).
    springs: [{joints:[node idx], stiffness, drag, gravityPower, gravityDir,
    hitRadius, colliderGroups:[...]}]. Khong can animation."""
    ext = (glb.g.get('extensions') or {}).get('VRMC_springBone')
    if not ext:
        return [], [], {}
    nodes = glb.g.get('nodes', [])
    # node idx -> rig joint k
    node_to_k = {}
    for k, j in enumerate(rig.joints):
        node_to_k[j] = k
    springs = []
    for sp in ext.get('springs', []):
        js = sp.get('joints', [])
        ks = [node_to_k[j] for j in js if j in node_to_k]
        springs.append(dict(joints=ks, node_joints=js,
                            stiffness=float(sp.get('stiffnessForce', 1.0)),
                            drag=float(sp.get('dragForce', 0.5)),
                            gravityPower=float(sp.get('gravityPower', 0.0)),
                            gravityDir=sp.get('gravityDir', [0, -1, 0]),
                            hitRadius=float(sp.get('hitRadius', 0.02)),
                            colliderGroups=list(sp.get('colliderGroups', [])),
                            name=sp.get('name', '')))
    colliders = {}  # group idx -> list colliders (node idx, kind, offset/tail, r)
    for gi, grp in enumerate(ext.get('colliderGroups', [])):
        lst = []
        for ci in grp.get('colliders', []):
            col = (ext.get('colliders', []) or [])[ci] if ci < len(ext.get('colliders', [])) else {}
            lst.append(dict(node=col.get('node'), shape=col.get('shape', {})))
        colliders[gi] = lst
    return springs, colliders, node_to_k


# ----------------------------------------------------------------------------
# Mang E — chuyen dong thu cap (PHYS-41..48)
# ----------------------------------------------------------------------------
def check_phys_e(glb, sm, rig, R, roles, samples, rest, coms, floor, contact,
                 chains, hem, hem_traj, H):
    # tin hieu thu cap: uu tien tip chuoi xuong phu, neu khong co thi tam
    # mep vai (hem centroid). Tra (sig_per_clip, L_chain, kind) hoac None.
    sec_sig = {}
    sec_L = None
    sec_kind = None
    hips_k = phe_role_index(rig, roles, 'hips')
    if chains:
        ch = max(chains, key=lambda c: len(c['joints']))
        sec_L = ch['L'] or None
        sec_kind = 'xuong phu (%d xuong, root %s)' % (
            len(ch['joints']), rig.names[ch['root']] if ch['root'] < len(rig.names) else ch['root'])
        tip = ch['joints'][-1]
        root = ch['joints'][0]
        parent = rig.jparent.get(root, -1)
        anchor = parent if parent >= 0 else root
        for name, d in samples.items():
            rel = d['pos'][:, tip] - d['pos'][:, anchor]
            rest_rel = rest[tip, :3, 3] - rest[anchor, :3, 3]
            sec_sig[name] = rel - rest_rel
    elif hem is not None and hem_traj:
        sec_kind = 'mep vai (hem centroid, %d dinh)' % len(hem[0])
        for name, traj in hem_traj.items():
            cen = traj.mean(axis=1)
            sec_sig[name] = cen - cen[0]
        # L ~ do dai vai: khoang cach hem-hong luc nghi
        try:
            sec_L = float(hips_k is not None and
                          abs(float(rest[hips_k, 1, 3]) - float(sm.P[hem[0], 1].min())))
        except Exception:
            sec_L = None
    def _emit_ph46():
        # PHYS-46 chay doc lap (can hem traj + capsule than), ke ca khi
        # khong co chuoi thu cap.
        if hem is not None and hem_traj:
            try:
                _check_ph46(glb, sm, rig, R, roles, samples, hem, hem_traj,
                            coms, H, rest)
            except Exception as e:
                R.add('GEN_PH_garment_pen_time', 'PH', 'Ao xuyen than theo thoi gian',
                      'INFO', 'không đo được', str(e)[:120])
        else:
            R.add('GEN_PH_garment_pen_time', 'PH', 'Ao xuyen than theo thoi gian',
                  'INFO', 'không áp dụng',
                  'Khong tach duoc vung vai (skin weight Hips + y < hong) — khong co dinh vai de do xuyen dong')
    if not sec_sig:
        for cid, title in [
                ('GEN_PH_secondary_lag', 'Tre thu cap (vai/toc theo sau than)'),
                ('GEN_PH_secondary_overshoot', 'Vuot qua & tat dan thu cap'),
                ('GEN_PH_secondary_freq', 'Tan so dao dong thu cap'),
                ('GEN_PH_secondary_amplitude', 'Bien do thu cap vs gia toc than'),
                ('GEN_PH_secondary_phase', 'Pha thu cap (vai nguoc pha than)')]:
            R.add(cid, 'PH', title, 'INFO', 'không áp dụng',
                  'File khong co xuong phu lan vung vai tach duoc — mang E khong ap dung (khong FAIL oan)')
        _emit_ph46()
        return
    if not chains:
        # Khong co chuoi xuong phu: mep vai skin cung theo than nen khong co
        # dao dong doc lap de do (lag/corr o bien +-15 frame, tan so = tan so
        # buoc, phase 0 do deu la gia) — 5 luat thu cap chi INFO; PHYS-46
        # chay rieng ben duoi.
        for cid, title in [
                ('GEN_PH_secondary_lag', 'Tre thu cap (vai/toc theo sau than)'),
                ('GEN_PH_secondary_overshoot', 'Vuot qua & tat dan thu cap'),
                ('GEN_PH_secondary_freq', 'Tan so dao dong thu cap'),
                ('GEN_PH_secondary_amplitude', 'Bien do thu cap vs gia toc than'),
                ('GEN_PH_secondary_phase', 'Pha thu cap (vai nguoc pha than)')]:
            R.add(cid, 'PH', title, 'INFO', 'không áp dụng',
                  'Khong co xuong phu (chuoi thu cap that): mep vai skin cung theo than, '
                  'khong co dao dong doc lap de do — lag/tan so/phase do tren mep vai cung deu la gia')
        _emit_ph46()
        return
    # driver: gia toc COM (XZ) da lam muot; fallback Hips
    worst = dict(lag=None, over=None, freq=None, amp=None, phase=None)
    for name, d in samples.items():
        com = coms.get(name)
        if com is None:
            continue
        sig = sec_sig.get(name)
        if sig is None or len(sig) < 8:
            continue
        com_s = ph_savgol(com, 5)
        acc = np.zeros_like(com_s)
        if len(com_s) >= 3:
            acc[1:-1] = (com_s[2:] - 2 * com_s[1:-1] + com_s[:-2]) * FPS * FPS
            acc[0], acc[-1] = acc[1], acc[-2]
        acc_mag = np.linalg.norm(acc[:, [0, 2]], axis=1)
        sec_mag = np.linalg.norm(sig, axis=1)
        sec_disp = np.linalg.norm(sig[:, [0, 2]], axis=1)
        # PHYS-41 lag
        lag, corr = phe_xcorr_lag(acc_mag, sec_mag, maxlag=15)
        if worst['lag'] is None or abs(lag) > abs(worst['lag'][0]):
            worst['lag'] = (lag, corr, name)
        # PHYS-42 overshoot/settling: sau event than dung (toc do COM < 0,05
        # sau khi > 0,3 m/s): dem zero-crossing + settling cua sec_disp
        vcom = np.zeros(len(com_s))
        if len(com_s) > 1:
            vcom[1:] = np.linalg.norm(np.diff(com_s, axis=0), axis=1) * FPS
        stops = [i for i in range(2, len(vcom)) if vcom[i] < 0.05 and
                 vcom[max(0, i - 5):i].max() > 0.3]
        if stops:
            i0 = stops[0]
            win = sec_disp[i0:i0 + FPS]  # 1 s sau dung
            if len(win) >= 10:
                amp0 = float(win[:5].max()) if len(win) else 0.0
                base = float(np.median(sec_disp[max(0, i0 - 10):i0])) if i0 >= 10 else 0.0
                w = win - base
                zc = int((np.diff(np.sign(w - np.median(w))) != 0).sum())
                settle = None
                thr = 0.10 * max(amp0, 1e-9)
                below = np.where(np.abs(w) < thr)[0]
                if len(below):
                    settle = float(below[0]) / FPS
                tail_amp = float(np.abs(w[-5:]).max()) if len(w) >= 5 else 0.0
                cand = (zc, settle, tail_amp, amp0, name, i0)
                if worst['over'] is None or zc > worst['over'][0]:
                    worst['over'] = cand
        # PHYS-43 tan so: sau cu hat (acc peak), FFT/zero-crossing cua sec
        if len(sec_disp) >= 30:
            pk = int(np.argmax(acc_mag))
            seg_sig = sec_disp[pk:pk + 90] if pk + 30 < len(sec_disp) else sec_disp
            f_meas = phe_freq_zero_cross(seg_sig - seg_sig.mean())
            if f_meas is not None and sec_L:
                f_th = (1.0 / (2 * math.pi)) * math.sqrt(G / max(sec_L, 0.05))
                dev = abs(f_meas - f_th) / f_th
                if worst['freq'] is None or dev > worst['freq'][0]:
                    worst['freq'] = (dev, f_meas, f_th, name)
        # PHYS-47 amplitude vs gia toc than (worst = ti so amp/a_than NHO nhat)
        amp = float(sec_disp.max()) if len(sec_disp) else 0.0
        a_max = float(acc_mag.max()) if len(acc_mag) else 0.0
        cand_ratio = amp / max(a_max, 1e-9)
        if worst['amp'] is None or cand_ratio < worst['amp'][4]:
            worst['amp'] = (amp, sec_L, a_max, name, cand_ratio)
        # PHYS-48 phase: xcorr tren van toc co dau theo huong tien
        if len(com_s) > 10:
            vdir = com_s[-1, [0, 2]] - com_s[0, [0, 2]]
            if np.linalg.norm(vdir) < 1e-6:
                vdir = np.array([0.0, 1.0])
            vdir = vdir / np.linalg.norm(vdir)
            body_v = np.zeros(len(com_s))
            body_v[1:] = np.diff(com_s[:, [0, 2]], axis=0) @ vdir * FPS
            sec_v = np.zeros(len(sig))
            sec_v[1:] = np.diff(sig[:, [0, 2]], axis=0) @ vdir * FPS
            lag2, corr2 = phe_xcorr_lag(body_v, sec_v, maxlag=15)
            per = phe_period(body_v)
            if per:
                phase = abs(lag2) / per * 360.0
                phase = min(phase, 360.0 - phase) if phase > 180 else phase
                # phase lag 0..180: 0 = cung pha, 180 = nguoc pha
                if worst['phase'] is None or phase < worst['phase'][0]:
                    worst['phase'] = (phase, lag2, corr2, name)
    # --- bao cao E (worst-clip) ---
    # Don vi: cac cong thuc vat ly dung met/giay (g = 9,81 m/s²). File co H
    # ngoai [0,5; 3,0] m nhieu kha nang khong dung don vi met (vd Fox H=79
    # don vi) — cac luat dung don vi tuyet doi (43/47) ha cap INFO, khong FAIL oan.
    unit_ok = 0.5 <= H <= 3.0
    if worst['lag'] is not None:
        lag, corr, nm = worst['lag']
        if abs(lag) >= 15 or corr < 0.4:
            # Lag cham bien maxlag (+-15 frame) hoac corr thap: co the la
            # aliasing chu ky, khong xac dinh duoc lag that.
            R.add('GEN_PH_secondary_lag', 'PH', 'Tre thu cap (vai/toc theo sau than)',
                  'INFO', 'không xác định được lag',
                  f'clip {nm}: lag {lag} frame o bien maxlag (+-15 frame) hoac corr {corr:.2f} < 0,4 '
                  f'— co the la aliasing chu ky, khong xac dinh duoc lag that; tin hieu: {sec_kind}', clip=nm)
        else:
            st = ('FAIL' if lag > PH41_LAG_FAIL or lag < PH41_LAG_NEG_FAIL else
                  'WARN' if lag > PH41_LAG_WARN or lag < 0 else 'PASS')
            R.add('GEN_PH_secondary_lag', 'PH', 'Tre thu cap (vai/toc theo sau than)',
                  st, f'lag {lag} frame', f'clip {nm}: lag {lag} frame @30fps (corr {corr:.2f}), '
                  f'nguong de xuat WARN > {PH41_LAG_WARN} frame hoac < 0 frame, FAIL > {PH41_LAG_FAIL} '
                  f'frame hoac < {PH41_LAG_NEG_FAIL} frame; tin hieu: {sec_kind}', clip=nm)
    else:
        R.add('GEN_PH_secondary_lag', 'PH', 'Tre thu cap (vai/toc theo sau than)',
              'INFO', 'không đo được', 'Khong du frame/tin hieu de xcorr')
    if worst['over'] is not None:
        zc, settle, tail_amp, amp0, nm, i0 = worst['over']
        undecayed = amp0 > 1e-9 and tail_amp > PH42_UNDECAY_FAIL * amp0
        st = ('FAIL' if undecayed else
              'WARN' if zc > PH42_OVER_WARN or (settle is not None and settle > PH42_SETTLE_WARN)
              else 'PASS')
        R.add('GEN_PH_secondary_overshoot', 'PH', 'Vuot qua & tat dan thu cap', st,
              f'{zc} lan vuot, settling {("%.2f s" % settle) if settle is not None else "khong lang trong 1 s"}',
              f'clip {nm}: sau than dung frame {i0}, mep/chuoi vuot qua {zc} lan, '
              f'settling {("%.2f s" % settle) if settle is not None else "khong lang trong 1 s"} (ve < 10% bien do), '
              f'bien do cuoi 1 s {tail_amp * 1000:.0f} mm vs dau {amp0 * 1000:.0f} mm; '
              f'nguong de xuat WARN > {PH42_OVER_WARN} lan hoac > {PH42_SETTLE_WARN} s, '
              f'FAIL bien do cuoi > 50% bien do dau sau 1 s', clip=nm)
    else:
        R.add('GEN_PH_secondary_overshoot', 'PH', 'Vuot qua & tat dan thu cap',
              'INFO', 'không áp dụng', 'Khong tim thay event than dung dot ngot de do settling')
    if worst['freq'] is not None and not unit_ok:
        dev, fm, fth, nm = worst['freq']
        R.add('GEN_PH_secondary_freq', 'PH', 'Tan so dao dong thu cap', 'INFO',
              f'lech {dev:.0%} (tham khao)',
              f'clip {nm}: f_do {fm:.2f} Hz vs f_ly_thuyet {fth:.2f} Hz (L = {sec_L:.2f}), '
              f'lech {dev:.0%} — NHUNG file co H = {H:.2f} (ngoai [0,5; 3,0] m), nhieu kha nang '
              f'khong dung don vi met nen cong thuc con lac (g = 9,81 m/s²) khong ap dung; ha cap INFO',
              clip=nm)
    elif worst['freq'] is not None:
        dev, fm, fth, nm = worst['freq']
        st = ('FAIL' if dev > PH43_DEV_FAIL else 'WARN' if dev > PH43_DEV_WARN else 'PASS')
        R.add('GEN_PH_secondary_freq', 'PH', 'Tan so dao dong thu cap', st,
              f'lech {dev:.0%}', f'clip {nm}: f_do {fm:.2f} Hz vs f_ly_thuyet '
              f'(1/2pi)*sqrt(g/L) = {fth:.2f} Hz (L = {sec_L:.2f} m), lech {dev:.0%}; '
              f'nguong de xuat WARN > {PH43_DEV_WARN:.0%}, FAIL > {PH43_DEV_FAIL:.0%}', clip=nm)
    else:
        R.add('GEN_PH_secondary_freq', 'PH', 'Tan so dao dong thu cap',
              'INFO', 'không đo được',
              'Khong du do dai chuoi (L) hoac khong co cu hat de do tan so')
    if worst['amp'] is not None and not unit_ok:
        amp, L, a_max, nm, _ratio = worst['amp']
        R.add('GEN_PH_secondary_amplitude', 'PH', 'Bien do thu cap vs gia toc than',
              'INFO', f'amp {amp * 1000:.0f} mm (tham khao)',
              f'clip {nm}: bien do thu cap {amp * 1000:.0f} mm, gia toc than cuc dai {a_max:.2f} '
              f'(don vi file) — NHUNG file co H = {H:.2f} (ngoai [0,5; 3,0] m), nhieu kha nang '
              f'khong dung don vi met nen nguong m/s² khong ap dung; ha cap INFO', clip=nm)
    elif worst['amp'] is not None:
        amp, L, a_max, nm, _ratio = worst['amp']
        dead = a_max > PH47_BODY_ACC_HI and amp < PH47_DEAD_AMP * (L or 1.0)
        dead_fail = a_max > PH47_BODY_ACC_HI and amp < PH47_DEAD_AMP_FAIL * (L or 1.0)
        self_rung = a_max < PH47_BODY_ACC_LO and amp > PH47_SELF_AMP * (L or 1.0)
        st = ('FAIL' if dead_fail else 'WARN' if (dead or self_rung) else 'PASS')
        R.add('GEN_PH_secondary_amplitude', 'PH', 'Bien do thu cap vs gia toc than',
              st, f'amp {amp * 1000:.0f} mm, a_than {a_max:.2f} m/s²',
              f'clip {nm}: bien do thu cap {amp * 1000:.0f} mm (L chuoi {L:.2f} m neu co), '
              f'gia toc than cuc dai {a_max:.2f} m/s²; '
              f'{"CHUOI CHET: than gia toc manh ma thu cap gan nhu khong dong" if dead else ""}'
              f'{"TU RUNG: than dung yen ma thu cap vung manh" if self_rung else ""}'
              f'nguong de xuat WARN amp < 5% L khi a > 2 m/s² hoac amp > 20% L khi a < 0,2 m/s²', clip=nm)
    else:
        R.add('GEN_PH_secondary_amplitude', 'PH', 'Bien do thu cap vs gia toc than',
              'INFO', 'không đo được', 'Khong du tin hieu thu cap')
    if worst['phase'] is not None:
        phase, lag2, corr2, nm = worst['phase']
        st = ('FAIL' if phase < PH48_PHASE_FAIL and corr2 > 0.5 else
              'WARN' if phase < PH48_PHASE_WARN else 'PASS')
        R.add('GEN_PH_secondary_phase', 'PH', 'Pha thu cap (vai nguoc pha than)',
              st, f'phase lag {phase:.0f}°',
              f'clip {nm}: phase lag {phase:.0f}° (xcorr lag {lag2} frame, corr {corr2:.2f}); '
              f'nguong de xuat WARN < {PH48_PHASE_WARN:.0f}° (gan cung pha), '
              f'FAIL ~= 0° ca clip; ly tuong thu cap tre 90-180° sau than', clip=nm)
    else:
        R.add('GEN_PH_secondary_phase', 'PH', 'Pha thu cap (vai nguoc pha than)',
              'INFO', 'không đo được', 'Khong duoc chu ky buoc de doi lag sang do pha')
    # PHYS-46 chay doc lap (xem _emit_ph46 o tren).
    _emit_ph46()


def _check_ph46(glb, sm, rig, R, roles, samples, hem, hem_traj, coms, H, rest):
    """PHYS-46: % dinh mep vai trong capsule than (Hips->Chest, ban kinh uoc
    luong tu mesh luc nghi) theo frame; tach luc dong/tinh."""
    hips_k = phe_role_index(rig, roles, 'hips')
    chest_k = phe_role_index(rig, roles, 'chest')
    if hips_k is None or chest_k is None:
        R.add('GEN_PH_garment_pen_time', 'PH', 'Ao xuyen than theo thoi gian',
              'INFO', 'không đo được', 'Thieu khop Hips/Chest de dung capsule than')
        return
    # Capsule 3 DOAN (khong dung 1 capsule than: ban kinh lay tu dinh ao loe
    # lam capsule rong bang ca ao, mep vai duoi hong luon "trong" — do 45-100%
    # oan). Doan chest->hips r = min(p90, 0,12H); 2 doan hips->knee r = 0,06H.
    # Xuyen = khoang cach toi doan gan nhat tru ban kinh doan do < 0.
    # Ban kinh capsule than: p90 khoang cach ngang cua dinh than (weight
    # Hips/Spine/Chest) toi truc Hips->Chest luc nghi; gioi han tren 0,12*H
    try:
        a0 = rest[hips_k, :3, 3]
        b0 = rest[chest_k, :3, 3]
        torso_idx = []
        for (mi, pi, off, n) in sm.prims:
            pr = glb.g['meshes'][mi]['primitives'][pi]
            at = pr.get('attributes', {})
            if 'JOINTS_0' not in at:
                continue
            J = glb.acc(at['JOINTS_0']).astype(int)
            W = glb.acc(at['WEIGHTS_0']).astype(float)
            dom = J[np.arange(n), np.argmax(W, axis=1)]
            torso_idx.append(off + np.where(np.isin(dom, [hips_k, chest_k]))[0])
        if torso_idx:
            P = sm.P[np.concatenate(torso_idx)]
            ab = b0 - a0
            t = np.clip((P - a0) @ ab / (ab @ ab + 1e-12), 0, 1)
            dist = np.linalg.norm(P - (a0 + t[:, None] * ab), axis=1)
            r_torso = float(np.percentile(dist, 90))
        else:
            r_torso = 0.11 * H
    except Exception:
        r_torso = 0.11 * H
    r_torso = float(min(r_torso, 0.12 * H))
    r_leg = 0.06 * H
    kneeL_k = phe_role_index(rig, roles, 'lowerleg_L')
    kneeR_k = phe_role_index(rig, roles, 'lowerleg_R')
    worst_dyn, worst_all, worst_nm, worst_f = 0.0, 0.0, next(iter(hem_traj), ''), -1
    for name, traj in hem_traj.items():
        d = samples[name]
        n = len(traj)
        pen = np.zeros(n)
        for i in range(n):
            a = d['pos'][i, hips_k]
            b = d['pos'][i, chest_k]
            P = traj[i]
            # Khoang cach toi doan gan nhat trong 3 doan (tru ban kinh).
            segs = [(a, b, r_torso)]
            if kneeL_k is not None:
                segs.append((a, d['pos'][i, kneeL_k], r_leg))
            if kneeR_k is not None:
                segs.append((a, d['pos'][i, kneeR_k], r_leg))
            clearance = np.full(len(P), np.inf)
            for (p0, p1, rr) in segs:
                ab = p1 - p0
                t = np.clip((P - p0) @ ab / (ab @ ab + 1e-12), 0, 1)
                dist = np.linalg.norm(P - (p0 + t[:, None] * ab), axis=1)
                clearance = np.minimum(clearance, dist - rr)
            pen[i] = float((clearance < 0).mean())
        com = coms.get(name)
        vcom = np.zeros(n)
        if com is not None and n > 1:
            vcom[1:] = np.linalg.norm(np.diff(com, axis=0), axis=1) * FPS
        dyn = pen[vcom > 0.3] if np.any(vcom > 0.3) else pen
        dyn_frac = float(dyn.mean()) if len(dyn) else 0.0
        all_frac = float(pen.mean())
        if dyn_frac > worst_dyn:
            worst_dyn, worst_all, worst_nm = dyn_frac, all_frac, name
            worst_f = int(np.argmax(pen))
    st = ('FAIL' if worst_dyn > PH46_DYN_FAIL else
          'WARN' if worst_dyn > PH46_DYN_WARN else 'PASS')
    R.add('GEN_PH_garment_pen_time', 'PH', 'Ao xuyen than theo thoi gian', st,
          f'{worst_dyn:.1%} frame luc dong',
          f'clip {worst_nm}: {worst_dyn:.1%} frame dinh mep vai trong capsule 3 doan '
          f'(chest->hips r {r_torso * 1000:.0f} mm + hips->knee 2 ben r {r_leg * 1000:.0f} mm) '
          f'luc than van toc > 0,3 m/s (frame xuyen nhieu nhat {worst_f}), '
          f'{worst_all:.1%} frame tinh tren toan clip; nguong de xuat WARN > {PH46_DYN_WARN:.0%} frame luc dong, '
          f'FAIL > {PH46_DYN_FAIL:.0%} (mo rong GEN_BAS_garment_poke tinh sang do dong; '
          f'khac GEN_BAS: ph46 KHONG skip file 1 mesh — capsule giai phau thay cho ban kinh ao loe)', clip=worst_nm)


def check_phys_e44_45(glb, sm, rig, R, roles, samples, rest, chains):
    """PHYS-44 (params) + PHYS-45 (re-sim Verlet). Doc lap voi animation cho 44;
    45 can collider — neu khong du du lieu collider thi ha cap INFO."""
    springs, colliders, node_to_k = phe_vrm_springbone(glb, rig)
    if not springs:
        R.add('GEN_PH_springbone_params', 'PH', 'SpringBone parameter sanity (VRM)',
              'INFO', 'không áp dụng',
              'File khong co extensions.VRMC_springBone — khong co tham so springBone de kiem')
        R.add('GEN_PH_springbone_resim', 'PH', 'SpringBone re-simulation consistency',
              'INFO', 'không áp dụng',
              'Khong co VRMC_springBone (khong co tham so + collider) — khong re-sim duoc')
        return
    # PHYS-44
    warns, fails, det = [], [], []
    for si, sp in enumerate(springs):
        if not (PH44_STIFF_LO <= sp['stiffness'] <= PH44_STIFF_HI):
            warns.append(f'spring {si} stiffness {sp["stiffness"]:.2f} ngoai 0-4')
        if not (PH44_DRAG_LO <= sp['drag'] <= PH44_DRAG_HI):
            warns.append(f'spring {si} dragForce {sp["drag"]:.2f} ngoai 0-1')
        if not (PH44_GRAV_LO <= sp['gravityPower'] <= PH44_GRAV_HI):
            warns.append(f'spring {si} gravityPower {sp["gravityPower"]:.2f} ngoai 0-2')
        if sp['hitRadius'] <= 0:
            warns.append(f'spring {si} hitRadius {sp["hitRadius"]:.3f} <= 0')
        if not sp['colliderGroups']:
            fails.append(f'spring {si} ({sp["name"] or len(sp["joints"])} xuong) khong co colliderGroup nao')
        det.append(f'spring {si}: {len(sp["joints"])} xuong, stiffness {sp["stiffness"]:.2f}, '
                   f'drag {sp["drag"]:.2f}, gravityPower {sp["gravityPower"]:.2f}, '
                   f'hitRadius {sp["hitRadius"]:.3f}, colliderGroups {sp["colliderGroups"]}')
    st = 'FAIL' if fails else 'WARN' if warns else 'PASS'
    R.add('GEN_PH_springbone_params', 'PH', 'SpringBone parameter sanity (VRM)', st,
          f'{len(fails)} FAIL, {len(warns)} WARN' if (fails or warns) else f'{len(springs)} spring OK',
          '; '.join(det[:4]) + (' | ' + '; '.join(fails + warns) if (fails or warns) else
                                ' (nguong de xuat: stiffness 0-4, drag 0-1, gravityPower 0-2, hitRadius > 0)'))
    # PHYS-45 re-sim (chi chay khi co collider that cho chuoi)
    if not samples:
        R.add('GEN_PH_springbone_resim', 'PH', 'SpringBone re-simulation consistency',
              'INFO', 'không có clip', 'File khong co animation de re-sim')
        return
    worst_mean, worst_max, worst_nm, worst_note = None, None, '', ''
    for si, sp in enumerate(springs):
        if len(sp['joints']) < 2:
            continue
        # collider cua spring nay (theo group): chuyen sang ham center(i)
        cols = []
        has_col = False
        for gi in sp['colliderGroups']:
            for col in colliders.get(gi, []):
                has_col = True
                node = col['node']
                kcol = node_to_k.get(node) if node is not None else None
                shape = col['shape'] or {}
                if 'sphere' in shape:
                    r = float(shape['sphere'].get('radius', 0.05))
                    off = np.asarray(shape['sphere'].get('offset', [0, 0, 0]), float)
                    cols.append(dict(kind='sphere', r=r,
                                     center=(lambda off, kcol: (lambda d, i: _col_world_clip(d, i, kcol, off)))(off, kcol)))
                elif 'capsule' in shape:
                    r = float(shape['capsule'].get('radius', 0.05))
                    off = np.asarray(shape['capsule'].get('offset', [0, 0, 0]), float)
                    tail = np.asarray(shape['capsule'].get('tail', [0, 0, 0]), float)
                    cols.append(dict(kind='capsule', r=r,
                                     a=(lambda off, kcol: (lambda d, i: _col_world_clip(d, i, kcol, off)))(off, kcol),
                                     b=(lambda tail, kcol: (lambda d, i: _col_world_clip(d, i, kcol, tail)))(tail, kcol)))
        if not has_col:
            continue  # chuoi nay khong co collider -> khong du du lieu, bo qua (khong FAIL oan)
        # cha trong chuoi (de phe_verlet dung)
        global _CHAIN_PARENT
        _CHAIN_PARENT = {}
        for a, b in zip(sp['joints'][:-1], sp['joints'][1:]):
            _CHAIN_PARENT[b] = a
        _CHAIN_PARENT[sp['joints'][0]] = rig.jparent.get(sp['joints'][0], -1)
        for name, d in samples.items():
            params = dict(stiffness=sp['stiffness'], drag=sp['drag'],
                          gravityPower=sp['gravityPower'],
                          gravityDir=sp['gravityDir'], hitRadius=sp['hitRadius'])
            try:
                res = phe_verlet_springbone(sp['joints'], rest, d, params, cols)
            except Exception:
                res = None
            if res and (worst_mean is None or res['mean'] > worst_mean):
                worst_mean, worst_max, worst_nm = res['mean'], res['max'], name
                worst_note = f'spring {si} ({len(sp["joints"])} xuong)'
    if worst_mean is None:
        R.add('GEN_PH_springbone_resim', 'PH', 'SpringBone re-simulation consistency',
              'INFO', 'không đủ dữ liệu collider',
              'Cac spring deu khong co collider dinh kem du du lieu — re-sim Verlet '
              'khong tinh duoc (ha cap INFO theo yeu cau mang E, khong FAIL oan)')
        return
    st = ('FAIL' if worst_mean > PH45_MEAN_FAIL else
          'WARN' if worst_mean > PH45_MEAN_WARN else 'PASS')
    R.add('GEN_PH_springbone_resim', 'PH', 'SpringBone re-simulation consistency', st,
          f'lech mean {worst_mean:.1f}°',
          f'clip {worst_nm}: {worst_note} — re-simulation Verlet (VRM spec S3: inertia + '
          f'stiffness + gravity, giu do dai xuong, day khoi collider) lech bake mean '
          f'{worst_mean:.1f}°, max {worst_max:.1f}°; nguong de xuat WARN mean > '
          f'{PH45_MEAN_WARN:.0f}°, FAIL mean > {PH45_MEAN_FAIL:.0f}°; '
          f'luu y: re-sim dung huong nghi the gioi tu rest + dt=1/30 theo dung pseudocode spec',
          clip=worst_nm)


def _col_world_clip(d, i, kcol, offset):
    """Vi tri the gioi cua collider tai frame i cua clip d: node pos + offset
    (offset xoay theo rot cua node neu co; neu khong co node thi lay goc)."""
    if kcol is None:
        return np.asarray(offset, float)
    try:
        R = d['rot'][i, kcol]
        return d['pos'][i, kcol] + R @ np.asarray(offset, float)
    except Exception:
        return d['pos'][i, kcol] + np.asarray(offset, float)


# ----------------------------------------------------------------------------
# Mang F — tong hop / nhat quan (PHYS-49..60)
# ----------------------------------------------------------------------------
def check_phys_f(glb, sm, rig, R, roles, samples, rest, coms, com_ref, floor,
                 contact, H):
    if not samples:
        for cid, title in [
                ('GEN_PH_com_jerk', 'COM jerk RMS'),
                ('GEN_PH_root_vs_com_travel', 'Root travel vs COM travel'),
                ('GEN_PH_froude_number', 'Froude number (di vs chay)'),
                ('GEN_PH_step_freq_pendulum', 'Tan so buoc vs con lac tu nhien'),
                ('GEN_PH_com_vz_landing', 'COM vertical velocity luc tiep dat'),
                ('GEN_PH_zmp_path_double_support', 'ZMP path luc double support'),
                ('GEN_PH_foot_progression_angle', 'Foot progression angle (toe-out)'),
                ('GEN_PH_arm_leg_phase', 'Arm-leg coordination (nguoc pha)'),
                ('GEN_PH_head_stabilization', 'Head stabilization'),
                ('GEN_PH_trunk_lean', 'Trunk lean luc di chuyen'),
                ('GEN_PH_knee_valgus', 'Dynamic knee valgus')]:
            R.add(cid, 'PH', title, 'INFO', 'không có clip', 'File khong co animation de do')
        return
    com_note = ('COM tham khao (ti le co the lech Winter > 30%) — ' if com_ref else '')
    # ---- du lieu dung chung ----
    leg_len = None
    try:
        hk = phe_role_index(rig, roles, 'hips')
        ak = phe_role_index(rig, roles, 'foot_L')
        if hk is not None and ak is not None:
            leg_len = float(np.linalg.norm(rest[ak, :3, 3] - rest[hk, :3, 3]))
    except Exception:
        leg_len = None
    foot_len = None
    try:
        ak = phe_role_index(rig, roles, 'foot_L')
        tk = phe_role_index(rig, roles, 'toe_L')
        if ak is not None and tk is not None:
            foot_len = float(np.linalg.norm(rest[tk, :3, 3] - rest[ak, :3, 3]))
    except Exception:
        foot_len = None
    # root bone: khop mang root motion (node goc thuong dung yen, Hips moi
    # di — xem phe_root_carrier; CMU_ROLE cung map 'root' -> 'hips')
    root_k, root_name = phe_root_carrier(rig, roles, samples)
    # ---- PHYS-49 COM jerk RMS ----
    worst_jerk, worst_nm = 0.0, ''
    for name, com in coms.items():
        if len(com) < 5:
            continue
        cs = ph_savgol(com, 5)
        # jerk = dao ham cap 3: dung diff 3 lan tren du lieu da lam muot
        d1 = np.diff(cs, axis=0) * FPS
        d2 = np.diff(d1, axis=0) * FPS
        d3 = np.diff(d2, axis=0) * FPS
        rms = float(np.sqrt((d3 ** 2).sum(axis=1).mean())) if len(d3) else 0.0
        if rms > worst_jerk:
            worst_jerk, worst_nm = rms, name
    # Khong ha cap INFO khi com_ref: jerk do nhieu quy dao, khong do ti
    # le khoi luong — chi ghi chu "COM tham khao" trong detail.
    st = ('FAIL' if worst_jerk > PH49_JERK_FAIL else
          'WARN' if worst_jerk > PH49_JERK_WARN else 'PASS')
    R.add('GEN_PH_com_jerk', 'PH', 'COM jerk RMS', st,
          f'RMS {worst_jerk:.2f} m/s³',
          f'clip {worst_nm}: RMS jerk COM {worst_jerk:.2f} m/s³ (dao ham cap 3 cua COM '
          f'da lam muot Savitzky-Golay 5); nguong WARN > {PH49_JERK_WARN} m/s³, '
          f'FAIL > {PH49_JERK_FAIL} m/s³ (hieu chinh bang mocap sach: di bo ~24-50 m/s³)'
          + (f' — {com_note}jerk do nhieu quy dao, khong do ti le khoi luong' if com_ref else ''),
          clip=worst_nm)
    # ---- PHYS-50 root vs COM travel ----
    worst_dev, worst_nm, worst_det = 0.0, '', ''
    for name, com in coms.items():
        d = samples[name]
        if root_k is None or len(com) < 2:
            continue
        root_travel = float(np.linalg.norm(np.diff(d['pos'][:, root_k][:, [0, 2]], axis=0), axis=1).sum())
        com_travel = float(np.linalg.norm(np.diff(com[:, [0, 2]], axis=0), axis=1).sum())
        # chi cham clip di chuyen that QUA DAT (COM net displacement >= 0,3 m):
        # clip dung yen ma tay vay cung dich COM vai cm, ti le lech se no 100%
        # oan; clip xoay tai cho (vd Fox Survey) thi COM path dai nhung net nho
        com_net = float(np.linalg.norm(com[-1, [0, 2]] - com[0, [0, 2]]))
        if com_travel < 0.3 or com_net < 0.3:
            continue
        dev = abs(root_travel - com_travel) / com_travel
        if dev > worst_dev:
            worst_dev, worst_nm = dev, name
            worst_det = f'root ({root_name}) {root_travel:.2f} m vs COM {com_travel:.2f} m'
    if worst_nm:
        if com_ref:
            R.add('GEN_PH_root_vs_com_travel', 'PH', 'Root travel vs COM travel', 'INFO',
                  f'lech {worst_dev:.0%} (tham khao)',
                  f'clip {worst_nm}: {com_note}{worst_det}, lech {worst_dev:.0%}; '
                  f'nguong de xuat WARN > {PH50_DEV_WARN:.0%}, FAIL > {PH50_DEV_FAIL:.0%} — ha cap INFO vi COM tham khao',
                  clip=worst_nm)
        else:
            st = ('FAIL' if worst_dev > PH50_DEV_FAIL else
                  'WARN' if worst_dev > PH50_DEV_WARN else 'PASS')
            R.add('GEN_PH_root_vs_com_travel', 'PH', 'Root travel vs COM travel', st,
                  f'lech {worst_dev:.0%}',
                  f'clip {worst_nm}: {worst_det}, lech {worst_dev:.0%}; nguong de xuat '
                  f'WARN > {PH50_DEV_WARN:.0%}, FAIL > {PH50_DEV_FAIL:.0%} (mo rong N.root_vs_step: so root voi COM, khong voi buoc chan)',
                  clip=worst_nm)
    else:
        R.add('GEN_PH_root_vs_com_travel', 'PH', 'Root travel vs COM travel',
              'INFO', 'không áp dụng', 'Khong co clip di chuyen qua dat (COM net displacement < 0,3 m — clip tai cho/xoay tai cho) de so root voi COM')
    # ---- PHYS-51 Froude ----
    worst = None  # (kind, fr, name, v)
    for name, com in coms.items():
        if leg_len is None:
            continue
        is_walk = bool(re.search(r'walk|jog', name, re.I))
        is_run = bool(re.search(r'run|sprint', name, re.I))
        if not (is_walk or is_run):
            continue
        if len(com) < 2:
            continue
        v = float(np.linalg.norm(np.diff(com[:, [0, 2]], axis=0), axis=1).mean() * FPS)
        fr = phe_froude(v, leg_len)
        if fr is None:
            continue
        bad = 0.0
        if is_walk:
            bad = max(0.0, fr - PH51_WALK_WARN)
        if is_run:
            bad = max(bad, PH51_RUN_WARN - fr)
        if worst is None or bad > worst[0]:
            worst = (bad, fr, name, v, 'Walk' if is_walk else 'Run')
    if worst is None:
        R.add('GEN_PH_froude_number', 'PH', 'Froude number (di vs chay)',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run hoac khong do duoc dai chan (hip->ankle luc nghi)')
    else:
        _, fr, nm, v, kind = worst
        if kind == 'Walk':
            st = 'FAIL' if fr > PH51_WALK_FAIL else 'WARN' if fr > PH51_WALK_WARN else 'PASS'
        else:
            st = 'WARN' if fr < PH51_RUN_WARN else 'PASS'
        R.add('GEN_PH_froude_number', 'PH', 'Froude number (di vs chay)', st,
              f'Fr {fr:.2f} ({kind})',
              f'clip {nm} ({kind}): v COM {v:.2f} m/s, L_chan {leg_len:.2f} m, '
              f'Fr = v²/(g·L) = {fr:.2f}; nguong de xuat (Alexander 1976, chuyen di->chay ~0,5): '
              f'WARN Walk Fr > {PH51_WALK_WARN} hoac Run Fr < {PH51_RUN_WARN}, FAIL Walk Fr > {PH51_WALK_FAIL}'
              + ('. Clip TAI CHO (v COM ~ 0): Fr ~ 0 la dung su that — root motion phai do game '
                 'cong them; khong phai loi do' if v < 0.05 else ''),
              clip=nm)
    # ---- PHYS-52 step freq vs pendulum ----
    worst = None
    for name, com in coms.items():
        # CHI clip Walk (merge list §2.6): code cu chay ca Run lam cadence
        # 274 buoc/phut -> FAIL oan.
        if not re.search(r'walk', name, re.I) or leg_len is None:
            continue
        ct = contact.get(name, {})
        strikes = []
        for s in ('L', 'R'):
            if s in ct:
                strikes += ct[s]['strikes']
        dur = samples[name]['dur']
        if dur <= 0 or len(strikes) < 4:
            continue
        cadence = len(strikes) / dur * 60.0  # buoc/phut
        f_step = cadence / 120.0  # chu ky/s (merge §2.6)
        f_pen = (1.0 / (2 * math.pi)) * math.sqrt(G / leg_len)
        dev = abs(f_step - f_pen) / f_pen
        if worst is None or dev > worst[0]:
            worst = (dev, f_step, f_pen, cadence, name)
    if worst is None:
        R.add('GEN_PH_step_freq_pendulum', 'PH', 'Tan so buoc vs con lac tu nhien',
              'INFO', 'không áp dụng', 'Khong co clip Walk du buoc (>= 4 heel-strike) hoac khong do duoc dai chan')
    else:
        dev, fs, fp, cad, nm = worst
        st = ('FAIL' if dev > PH52_DEV_FAIL else 'WARN' if dev > PH52_DEV_WARN else 'PASS')
        R.add('GEN_PH_step_freq_pendulum', 'PH', 'Tan so buoc vs con lac tu nhien', st,
              f'lech {dev:.0%}',
              f'clip {nm}: cadence {cad:.0f} buoc/phut -> f_buoc {fs:.2f} Hz vs '
              f'f_con_lac (1/2pi)*sqrt(g/L) = {fp:.2f} Hz (L = {leg_len:.2f} m), lech {dev:.0%}; '
              f'nguong de xuat WARN > {PH52_DEV_WARN:.0%}, FAIL > {PH52_DEV_FAIL:.0%}', clip=nm)
    # ---- PHYS-53 COM vz luc tiep dat ----
    worst_vz, worst_nm, worst_f, worst_kind = 0.0, '', -1, ''
    for name, com in coms.items():
        if not LOCO_RE.search(name):
            continue
        ct = contact.get(name, {})
        if len(com) < 3:
            continue
        cs = ph_savgol(com, 5)
        vz = np.zeros(len(cs))
        vz[1:] = np.diff(cs[:, 1]) * FPS
        _is_jump = bool(re.search(r'jump|leap|hop|land', name, re.I))
        for s in ('L', 'R'):
            for f in ct.get(s, {}).get('strikes', []):
                if 0 <= f < len(vz) and abs(vz[f]) > worst_vz:
                    worst_vz, worst_nm, worst_f = abs(float(vz[f])), name, f
                    worst_kind = 'jump' if _is_jump else 'gait'
    if not worst_nm:
        R.add('GEN_PH_com_vz_landing', 'PH', 'COM vertical velocity luc tiep dat',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run/Jump co heel-strike de do vz COM')
    else:
        # Tach theo loai clip: gait nguoi 0,5/1,0 m/s khong hop clip Jump
        # hoat hinh (v = sqrt(2gh): nhay 0,5 m -> 3,1 m/s).
        _warn = PH53_VZ_WARN_JUMP if worst_kind == 'jump' else PH53_VZ_WARN
        _fail = PH53_VZ_FAIL_JUMP if worst_kind == 'jump' else PH53_VZ_FAIL
        st = ('FAIL' if worst_vz > _fail else
              'WARN' if worst_vz > _warn else 'PASS')
        R.add('GEN_PH_com_vz_landing', 'PH', 'COM vertical velocity luc tiep dat', st,
              f'|vz| {worst_vz:.2f} m/s',
              f'clip {worst_nm} ({worst_kind}): |vz| COM tai heel-strike frame {worst_f} = {worst_vz:.2f} m/s; '
              f'nguong {worst_kind} WARN > {_warn} m/s, FAIL > {_fail} m/s', clip=worst_nm)
    # ---- PHYS-55 ZMP path double support ----
    worst = None  # (kind, val, name, det)
    for name, com in coms.items():
        if not WALK_RUN_RE.search(name):
            continue
        ct = contact.get(name, {})
        if 'L' not in ct or 'R' not in ct:
            continue
        if len(com) < 5:
            continue
        cs = ph_savgol(com, 5)
        acc = np.zeros_like(cs)
        acc[1:-1] = (cs[2:] - 2 * cs[1:-1] + cs[:-2]) * FPS * FPS
        acc[0], acc[-1] = acc[1], acc[-2]
        zmp = cs[:, [0, 2]] - (cs[:, [1, 2]] / G) * acc[:, [0, 2]]
        both = ct['L']['on'] & ct['R']['on']
        if both.sum() < 3:
            continue
        # duong ZMP trong double support vs khoang cach 2 chan
        ds_idx = np.where(both)[0]
        path = float(np.linalg.norm(np.diff(zmp[ds_idx], axis=0), axis=1).sum()) if len(ds_idx) > 1 else 0.0
        fl = phe_role_index(rig, roles, 'foot_L')
        fr = phe_role_index(rig, roles, 'foot_R')
        if fl is None or fr is None:
            continue
        inter = float(np.linalg.norm(
            samples[name]['pos'][ds_idx, fl][:, [0, 2]].mean(axis=0) -
            samples[name]['pos'][ds_idx, fr][:, [0, 2]].mean(axis=0)))
        ratio = path / inter if inter > 1e-6 else 0.0
        jump = 0.0
        if len(ds_idx) > 1:
            jump = float(np.linalg.norm(np.diff(zmp[ds_idx], axis=0), axis=1).max())
        cand = None
        if foot_len and jump > foot_len:
            cand = ('jump', jump / foot_len, name,
                    f'ZMP nhay {jump * 1000:.0f} mm/frame luc double support (> 1 chieu dai ban chan {foot_len * 1000:.0f} mm)')
        elif ratio < PH55_PATH_WARN:
            cand = ('path', 1.0 - ratio, name,
                    f'duong ZMP trong double support {path * 1000:.0f} mm chi = {ratio:.0%} khoang cach 2 chan {inter * 1000:.0f} mm')
        else:
            cand = ('ok', 0.0, name,
                    f'duong ZMP {path * 1000:.0f} mm = {ratio:.0%} khoang cach 2 chan {inter * 1000:.0f} mm, nhay max {jump * 1000:.0f} mm/frame')
        if worst is None or cand[1] > worst[1]:
            worst = cand
    if worst is None:
        R.add('GEN_PH_zmp_path_double_support', 'PH', 'ZMP path luc double support',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run co double support (>= 3 frame) de do duong ZMP')
    else:
        kind, val, nm, det = worst
        st = ('FAIL' if kind == 'jump' else 'WARN' if kind == 'path' else 'PASS')
        R.add('GEN_PH_zmp_path_double_support', 'PH', 'ZMP path luc double support', st,
              f'{det.split(":")[0]}' if kind != 'ok' else 'duong ZMP muot',
              f'clip {nm}: {det}; ZMP rut gon LIPM x_zmp = x_com - (z_com/g)*a_com (COM de Leva, '
              f'lam muot SG5); nguong de xuat WARN duong ZMP < {PH55_PATH_WARN:.0%} khoang cach 2 chan, '
              f'FAIL ZMP nhay > 1 chieu dai ban chan/frame', clip=nm)
    # ---- PHYS-56 toe-out ----
    worst = None  # (dev_deg, mean_deg, name)
    n_gated = 0
    for name, com in coms.items():
        if not WALK_RUN_RE.search(name):
            continue
        ct = contact.get(name, {})
        if len(com) < 3:
            continue
        vcom = np.zeros((len(com), 2))
        vcom[1:] = np.diff(com[:, [0, 2]], axis=0) * FPS
        # Gate clip: chi cham khi van toc COM trung binh > 0,2 m/s (clip tai
        # cho huong tien khong xac dinh — toe-out -124 do la rac).
        if float(np.linalg.norm(vcom, axis=1).mean()) <= 0.2:
            n_gated += 1
            continue
        angs = []
        for s in ('L', 'R'):
            ak = phe_role_index(rig, roles, f'foot_{s}')
            tk = phe_role_index(rig, roles, f'toe_{s}')
            if ak is None or tk is None or s not in ct:
                continue
            foot_dir = samples[name]['pos'][:, tk][:, [0, 2]] - samples[name]['pos'][:, ak][:, [0, 2]]
            mid = ct[s]['on'] & (np.linalg.norm(vcom, axis=1) > 0.2)
            for i in np.where(mid)[0]:
                fd = foot_dir[i]
                vd = vcom[i]
                if np.linalg.norm(fd) < 1e-6 or np.linalg.norm(vd) < 1e-6:
                    continue
                ang = math.degrees(math.acos(float(np.clip(
                    np.dot(fd, vd) / (np.linalg.norm(fd) * np.linalg.norm(vd)), -1, 1))))
                # dau: cross product (xoay ra ngoai = duong neu nam ben phai huong tien)
                cross = fd[0] * vd[1] - fd[1] * vd[0]
                angs.append(ang if cross >= 0 else -ang)
        if not angs:
            continue
        mean_ang = float(np.mean(angs))
        dev = 0.0
        if mean_ang < PH56_WARN_LO:
            dev = PH56_WARN_LO - mean_ang
        elif mean_ang > PH56_WARN_HI:
            dev = mean_ang - PH56_WARN_HI
        if worst is None or dev > worst[0]:
            worst = (dev, mean_ang, name, len(angs))
    if worst is None:
        R.add('GEN_PH_foot_progression_angle', 'PH', 'Foot progression angle (toe-out)',
              'INFO', 'không áp dụng',
              ('cac clip Walk/Run deu TAI CHO (v COM TB <= 0,2 m/s) — huong tien khong xac dinh, khong do toe-out'
               if n_gated else 'Khong co clip Walk/Run co toe + huong tien COM de do goc ban chan'))
    else:
        dev, mean_ang, nm, nfr = worst
        st = ('FAIL' if mean_ang < PH56_FAIL_LO or mean_ang > PH56_FAIL_HI else
              'WARN' if mean_ang < PH56_WARN_LO or mean_ang > PH56_WARN_HI else 'PASS')
        R.add('GEN_PH_foot_progression_angle', 'PH', 'Foot progression angle (toe-out)', st,
              f'toe-out {mean_ang:.1f}°',
              f'clip {nm}: toe-out trung binh {mean_ang:.1f}° tren {nfr} frame stance '
              f'(goc giua huong ankle->toe va huong tien COM); nguong de xuat (Perry & Burnfield, ~7°): '
              f'WARN ngoai {PH56_WARN_LO:.0f}-{PH56_WARN_HI:.0f}°, FAIL < {PH56_FAIL_LO:.0f}° hoac > {PH56_FAIL_HI:.0f}°',
              clip=nm)
    # ---- PHYS-57 arm-leg phase ----
    worst = None  # (dev_from_180, phase, name)
    for name, d in samples.items():
        if not WALK_RUN_RE.search(name):
            continue
        # goc vung trong mat phang doc: atan2(dot(dir, forward), dot(dir, up))
        com = coms.get(name)
        if com is None or len(com) < 30:
            continue
        fwd = com[-1, [0, 2]] - com[0, [0, 2]]
        if np.linalg.norm(fwd) < 1e-6:
            continue
        fwd = fwd / np.linalg.norm(fwd)
        up = np.array([0.0, 1.0, 0.0])
        def _swing(prox_role, dist_role):
            kp = phe_role_index(rig, roles, prox_role)
            kd = phe_role_index(rig, roles, dist_role)
            if kp is None or kd is None:
                return None
            direction = d['pos'][:, kd] - d['pos'][:, kp]
            nrm = np.linalg.norm(direction, axis=1, keepdims=True) + 1e-12
            direction = direction / nrm
            fwd3 = np.array([fwd[0], 0.0, fwd[1]])
            return np.arctan2(direction @ fwd3, direction @ up)
        arm_L = _swing('shoulder_L', 'lowerarm_L')
        leg_L = _swing('upperleg_L', 'lowerleg_L')
        arm_R = _swing('shoulder_R', 'lowerarm_R')
        leg_R = _swing('upperleg_R', 'lowerleg_R')
        # Cap CUNG BEN (tay trai - chan trai): sinh co hoc tay/chan doi ben
        # vung CUNG PHA (~0 do), cung ben moi NGUOC PHA (~180 do) — cap doi
        # ben cu + ky vong 180 do la sai (mocap CMU that: doi ben 0-14 do,
        # cung ben 173-180 do). Unwrap goc truoc xcorr/period (goc wrap lam
        # phase rac).
        for arm, leg in ((arm_L, leg_L), (arm_R, leg_R)):
            if arm is None or leg is None:
                continue
            arm_u = np.unwrap(arm)
            leg_u = np.unwrap(leg)
            lag, corr = phe_xcorr_lag(leg_u, arm_u, maxlag=20)
            per = phe_period(leg_u)
            if not per:
                continue
            phase = abs(lag) / per * 360.0
            phase = phase if phase <= 180 else 360.0 - phase
            dev = abs(phase - 180.0)
            if worst is None or dev > worst[0]:
                worst = (dev, phase, name, lag, corr)
    if worst is None:
        R.add('GEN_PH_arm_leg_phase', 'PH', 'Arm-leg coordination (nguoc pha)',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run du dai (>= 30 frame) + du khop tay/chan de do pha')
    else:
        dev, phase, nm, lag, corr = worst
        st = ('FAIL' if phase < PH57_FAIL_LO or phase > PH57_FAIL_HI else
              'WARN' if phase < PH57_WARN_LO or phase > PH57_WARN_HI else 'PASS')
        R.add('GEN_PH_arm_leg_phase', 'PH', 'Arm-leg coordination (nguoc pha)', st,
              f'phase {phase:.0f}°',
              f'clip {nm}: phase tay-chan CUNG BEN {phase:.0f}° (xcorr lag {lag} frame, corr {corr:.2f}, '
              f'ly tuong nguoc pha 180°); nguong de xuat WARN ngoai {PH57_WARN_LO:.0f}-{PH57_WARN_HI:.0f}°, '
              f'FAIL ngoai {PH57_FAIL_LO:.0f}-{PH57_FAIL_HI:.0f}°', clip=nm)
    # ---- PHYS-58 head stabilization ----
    worst_ratio, worst_nm, worst_det = 0.0, '', ''
    for name, d in samples.items():
        if not WALK_RUN_RE.search(name):
            continue
        hk = phe_role_index(rig, roles, 'head')
        ck = phe_role_index(rig, roles, 'chest')
        if hk is None or ck is None:
            continue
        vh = phe_ang_vel_world(d['rot'][:, hk])
        vc = phe_ang_vel_world(d['rot'][:, ck])
        if len(vh) == 0 or len(vc) == 0:
            continue
        rh = float(np.sqrt((vh ** 2).mean()))
        rc_ = float(np.sqrt((vc ** 2).mean()))
        if rc_ < 1e-6:
            continue
        ratio = rh / rc_
        if ratio > worst_ratio:
            worst_ratio, worst_nm = ratio, name
            worst_det = f'head RMS {rh:.1f}°/s vs chest RMS {rc_:.1f}°/s'
    if not worst_nm:
        R.add('GEN_PH_head_stabilization', 'PH', 'Head stabilization',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run co khop Head/Chest + ma tran xoay de do van toc goc')
    else:
        st = ('FAIL' if worst_ratio > PH58_RATIO_FAIL else
              'WARN' if worst_ratio > PH58_RATIO_WARN else 'PASS')
        R.add('GEN_PH_head_stabilization', 'PH', 'Head stabilization', st,
              f'ti so {worst_ratio:.2f}',
              f'clip {worst_nm}: {worst_det}, ti so head/trunk {worst_ratio:.2f}; '
              f'nguong de xuat WARN > {PH58_RATIO_WARN}, FAIL > {PH58_RATIO_FAIL} '
              f'(mo rong A.head_wobble dinh tinh sang ti so dinh luong)', clip=worst_nm)
    # ---- PHYS-59 trunk lean ----
    worst = None  # (dev, mean_deg, name, kind)
    for name, d in samples.items():
        is_walk = bool(re.search(r'walk|jog', name, re.I))
        is_run = bool(re.search(r'run|sprint', name, re.I))
        if not (is_walk or is_run):
            continue
        hk = phe_role_index(rig, roles, 'hips')
        ck = phe_role_index(rig, roles, 'chest')
        if hk is None or ck is None:
            continue
        vec = d['pos'][:, ck] - d['pos'][:, hk]
        nrm = np.linalg.norm(vec, axis=1) + 1e-12
        lean = np.degrees(np.arccos(np.clip(vec[:, 1] / nrm, -1, 1)))
        # dau: nghieng truoc (+) neu chieu XZ cua than cung huong tien COM
        com = coms.get(name)
        fwd = None
        if com is not None and len(com) > 1:
            f = com[-1, [0, 2]] - com[0, [0, 2]]
            if np.linalg.norm(f) > 1e-6:
                fwd = f / np.linalg.norm(f)
        if fwd is not None:
            sgn = np.sign(vec[:, [0, 2]] @ fwd)
            lean = lean * sgn
        mean_lean = float(np.mean(lean))
        kind = 'Walk' if is_walk else 'Run'
        wlo, whi = PH59_WALK_WARN if is_walk else PH59_RUN_WARN
        flo, fhi = PH59_WALK_FAIL if is_walk else PH59_RUN_FAIL
        dev = 0.0
        if mean_lean < wlo:
            dev = wlo - mean_lean
        elif mean_lean > whi:
            dev = mean_lean - whi
        if worst is None or dev > worst[0]:
            worst = (dev, mean_lean, name, kind, wlo, whi, flo, fhi)
    if worst is None:
        R.add('GEN_PH_trunk_lean', 'PH', 'Trunk lean luc di chuyen',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run co khop Hips/Chest de do goc nghieng than')
    else:
        dev, mean_lean, nm, kind, wlo, whi, flo, fhi = worst
        st = ('FAIL' if mean_lean < flo or mean_lean > fhi else
              'WARN' if mean_lean < wlo or mean_lean > whi else 'PASS')
        R.add('GEN_PH_trunk_lean', 'PH', 'Trunk lean luc di chuyen', st,
              f'lean {mean_lean:.1f}° ({kind})',
              f'clip {nm} ({kind}): goc nghieng than trung binh {mean_lean:.1f}° '
              f'(vector Hips->Chest so voi phuong dung, + = nghieng truoc); nguong de xuat '
              f'{kind} WARN ngoai {wlo:.0f}..{whi:.0f}°, FAIL ngoai {flo:.0f}..{fhi:.0f}° '
              f'(FAIL la de xuat them, chua co trong merge list)', clip=nm)
    # ---- PHYS-60 dynamic knee valgus ----
    worst_val, worst_nm, worst_f = 0.0, '', -1
    for name, d in samples.items():
        if not WALK_RUN_RE.search(name):
            continue
        ct = contact.get(name, {})
        if 'L' not in ct or 'R' not in ct:
            continue
        com = coms.get(name)
        if com is None or len(com) < 3:
            continue
        vcom = np.zeros((len(com), 2))
        vcom[1:] = np.diff(com[:, [0, 2]], axis=0) * FPS
        for s in ('L', 'R'):
            hk = phe_role_index(rig, roles, f'upperleg_{s}')
            kk = phe_role_index(rig, roles, f'lowerleg_{s}')
            ak = phe_role_index(rig, roles, f'foot_{s}')
            if hk is None or kk is None or ak is None:
                continue
            other = 'R' if s == 'L' else 'L'
            single = ct[s]['on'] & (~ct[other]['on'])
            for i in np.where(single)[0]:
                hip = d['pos'][i, hk][[0, 2]]
                ank = d['pos'][i, ak][[0, 2]]
                knee = d['pos'][i, kk][[0, 2]]
                ab = ank - hip
                denom = ab @ ab
                if denom < 1e-12:
                    continue
                t = float(np.clip((knee - hip) @ ab / denom, 0, 1))
                closest = hip + t * ab
                # huong vao trong = ve phia chan doi ben
                other_knee = d['pos'][i, phe_role_index(rig, roles, f'lowerleg_{other}')][[0, 2]] \
                    if phe_role_index(rig, roles, f'lowerleg_{other}') is not None else None
                if other_knee is None:
                    continue
                inward = other_knee - closest
                inward = inward / (np.linalg.norm(inward) + 1e-12)
                val = float((knee - closest) @ inward) * 1000.0  # mm, + = sap vao trong
                if val > worst_val:
                    worst_val, worst_nm, worst_f = val, name, i
    if not worst_nm:
        R.add('GEN_PH_knee_valgus', 'PH', 'Dynamic knee valgus',
              'INFO', 'không áp dụng', 'Khong co clip Walk/Run co single support + du khop chan de do goi sap vao trong')
    else:
        st = ('FAIL' if worst_val > PH60_FAIL_MM else
              'WARN' if worst_val > PH60_WARN_MM else 'PASS')
        R.add('GEN_PH_knee_valgus', 'PH', 'Dynamic knee valgus', st,
              f'{worst_val:.0f} mm vao trong',
              f'clip {worst_nm}: goi sap vao trong toi da {worst_val:.0f} mm so voi duong '
              f'hong-mat ca luc single support (frame {worst_f}); nguong de xuat '
              f'WARN > {PH60_WARN_MM:.0f} mm, FAIL > {PH60_FAIL_MM:.0f} mm', clip=worst_nm)


def check_phys_ef_composite(R):
    """PHYS-54 composite: trung binh diem cac luat PHYS da chay trong R
    (PASS=100, WARN=50, FAIL=0, INFO khong tinh). Trong file section nay chi
    co 20 luat E+F + bat ky luat GEN_PH_* nao cua mang A-D da chay truoc;
    CHI BAO SO sau khi co du 60 luat chay that — detail ghi ro so luat dem."""
    items = [i for i in getattr(R, 'items', [])
             if str(i.get('id', '')).startswith('GEN_PH_') and
             i.get('id') != 'GEN_PH_physics_composite' and
             i.get('status') in ('PASS', 'WARN', 'FAIL')]
    if not items:
        R.add('GEN_PH_physics_composite', 'PH', 'Physics composite score',
              'INFO', 'không tính được',
              'Chua co luat PHYS nao duoc cham truoc PHYS-54 — composite can cac luat PHYS-01..60 chay truoc')
        return
    pts = {'PASS': 100.0, 'WARN': 50.0, 'FAIL': 0.0}
    score = float(np.mean([pts[i['status']] for i in items]))
    fails = [i['id'] for i in items if i['status'] == 'FAIL']
    warns = [i['id'] for i in items if i['status'] == 'WARN']
    st = ('FAIL' if score < PH54_FAIL else 'WARN' if score < PH54_WARN else 'PASS')
    # mang yeu nhat: E (41-48) vs F (49-60) trong so luat dem duoc
    def _grp_score(ids):
        sub = [i for i in items if i['id'] in ids]
        return float(np.mean([pts[i['status']] for i in sub])) if sub else None
    e_ids = {f'GEN_PH_{n}' for n in (
        'secondary_lag', 'secondary_overshoot', 'secondary_freq',
        'springbone_params', 'springbone_resim', 'garment_pen_time',
        'secondary_amplitude', 'secondary_phase')}
    f_ids = {i['id'] for i in items} - e_ids
    se, sf = _grp_score(e_ids), _grp_score(f_ids)
    weakest = 'E (thu cap)' if (se is not None and (sf is None or se < sf)) else 'F (tong hop)'
    se_txt = f'{se:.0f}' if se is not None else 'chua co'
    sf_txt = f'{sf:.0f}' if sf is not None else 'chua co'
    R.add('GEN_PH_physics_composite', 'PH', 'Physics composite score', st,
          f'{score:.0f}/100 ({len(items)} luat)',
          f'Diem vat ly tong hop {score:.0f}/100 tren {len(items)} luat PHYS da chay '
          f'(chi tinh tren so luat nay — CHUA DU 60 luat, chi bao so tam; can hieu chinh sau khi '
          f'co du 60 luat chay that). Mang yeu nhat: {weakest} '
          f'(E {se_txt}, F {sf_txt}). FAIL: {", ".join(fails) if fails else "khong co"}; '
          f'WARN: {", ".join(warns) if warns else "khong co"}. '
          f'Nguong de xuat WARN < {PH54_WARN:.0f}, FAIL < {PH54_FAIL:.0f} (y tuong composite tu Thirdrez, khong copy so).')


# ----------------------------------------------------------------------------
# Entry point — cung chu ky nhu check_ext6
# ----------------------------------------------------------------------------
def check_phys_ef(glb, sm, rig, R, roles, seg, dom):
    """Entry point mang E+F (PHYS-41..60, nhom PH). Moi luat co duong INFO/skip
    khi khong du du lieu; khong crash khi thieu clip/xuong phu/vai/VRM."""
    H = getattr(sm, 'height', 1.0) or 1.0
    try:
        samples, rest = phe_sample_all(glb, rig)
    except Exception as e:
        samples, rest = {}, None
        R.add('X.phys_ef', 'PH', 'Lay mau chuyen dong (phys_ef)', 'INFO',
              'không đo được', str(e)[:200])
    if not samples or rest is None:
        # van chay PHYS-44 (khong can animation)
        try:
            check_phys_e44_45(glb, sm, rig, R, roles, samples or {}, rest,
                              [])
        except Exception:
            pass
        for cid, title in [
                ('GEN_PH_secondary_lag', 'Tre thu cap (vai/toc theo sau than)'),
                ('GEN_PH_secondary_overshoot', 'Vuot qua & tat dan thu cap'),
                ('GEN_PH_secondary_freq', 'Tan so dao dong thu cap'),
                ('GEN_PH_garment_pen_time', 'Ao xuyen than theo thoi gian'),
                ('GEN_PH_secondary_amplitude', 'Bien do thu cap vs gia toc than'),
                ('GEN_PH_secondary_phase', 'Pha thu cap (vai nguoc pha than)'),
                ('GEN_PH_com_jerk', 'COM jerk RMS'),
                ('GEN_PH_root_vs_com_travel', 'Root travel vs COM travel'),
                ('GEN_PH_froude_number', 'Froude number (di vs chay)'),
                ('GEN_PH_step_freq_pendulum', 'Tan so buoc vs con lac tu nhien'),
                ('GEN_PH_com_vz_landing', 'COM vertical velocity luc tiep dat'),
                ('GEN_PH_zmp_path_double_support', 'ZMP path luc double support'),
                ('GEN_PH_foot_progression_angle', 'Foot progression angle (toe-out)'),
                ('GEN_PH_arm_leg_phase', 'Arm-leg coordination (nguoc pha)'),
                ('GEN_PH_head_stabilization', 'Head stabilization'),
                ('GEN_PH_trunk_lean', 'Trunk lean luc di chuyen'),
                ('GEN_PH_knee_valgus', 'Dynamic knee valgus')]:
            R.add(cid, 'PH', title, 'INFO', 'không có clip',
                  'File khong co animation de do (hoac lay mau that bai)')
        try:
            check_phys_ef_composite(R)
        except Exception:
            pass
        return
    try:
        coms, com_ref, worst_dev, worst_seg = phe_com_deleva(samples, rig, roles, rest)
    except Exception:
        coms, com_ref, worst_dev, worst_seg = {}, True, 0.0, ''
        for name, d in samples.items():
            coms[name] = d['pos'].mean(axis=1)
    try:
        floor = phe_floor(samples)
    except Exception:
        floor = 0.0
    try:
        contact = phe_contact(samples, rig, roles, rest, floor)
    except Exception:
        contact = {}
    try:
        chains = phe_secondary_chains(rig, roles, rest)
    except Exception:
        chains = []
    hem = None
    hem_traj = {}
    try:
        hem = phe_garment_hem(glb, sm, rig, roles)
        if hem is not None:
            hem_traj = phe_garment_traj(glb, sm, rig, samples, hem)
    except Exception:
        hem, hem_traj = None, {}
    # Mang E (41-43, 46-48) + 44/45
    for fn in (lambda: check_phys_e(glb, sm, rig, R, roles, samples, rest,
                                    coms, floor, contact, chains, hem, hem_traj, H),
               lambda: check_phys_e44_45(glb, sm, rig, R, roles, samples, rest, chains),
               lambda: check_phys_f(glb, sm, rig, R, roles, samples, rest,
                                    coms, com_ref, floor, contact, H)):
        try:
            fn()
        except Exception as e:
            R.add('X.phys_ef', 'PH', f'Bo test phys_ef ({fn})', 'INFO',
                  'lỗi khi chạy', str(e)[:200])
    # PHYS-54 composite CUOI CUNG (doc diem cac luat PH da chay trong R)
    try:
        check_phys_ef_composite(R)
    except Exception as e:
        R.add('GEN_PH_physics_composite', 'PH', 'Physics composite score',
              'INFO', 'không tính được', str(e)[:120])


# ----------------------------------------------------------------------------
# GOP: 1 danh sach luat + 1 entry point
# ----------------------------------------------------------------------------
DIAG_RULES_EXT7 = DIAG_RULES_EXT7_AB + DIAG_RULES_EXT7_CD + DIAG_RULES_EXT7_EF


def check_physics(glb, sm, rig, R, roles, seg, dom):
    """Entry point nhom PH (PHYS-01..60): goi 3 mang AB -> CD -> EF theo thu
    tu (PHYS-54 composite trong EF doc diem sau cung, tinh trung binh diem
    ca 60 luat PHYS da chay).

    Canh bao don vi: file co H ngoai [0,5; 3,0] m nhieu kha nang khong dung
    don vi met (vd RobotExpressive H = 0,009 m, Fox H = 79 m) — them 1 dong
    INFO canh bao (nhu GEN_PH_com_reference, khong phai luat thu 61), khong
    ngat: cac luat goc van chay duoc; PHYS-43/47 tu ha cap INFO khi H ngoai
    khoang."""
    H = float(getattr(sm, 'height', 0.0) or 0.0)
    if H > 0 and not (0.5 <= H <= 3.0):
        R.add('GEN_PH_unit_guard', 'PH', 'Don vi file khong phai met',
              'INFO', f'H = {H:.3f} m (ngoai [0,5; 3,0] m)',
              'Chieu cao mesh H = %.3f (ngoai [0,5; 3,0] m) — file nhieu kha nang '
              'khong dung don vi met (vd RobotExpressive, Fox). Cac luat dung don '
              'vi tuyet doi (m, m/s, m/s^2, BW) chi mang tinh tham khao; luat dung '
              'goc / ti so van chay binh thuong.' % H)
    for _fn, _rules in ((check_phys_ab, DIAG_RULES_EXT7_AB),
                        (check_phys_cd, DIAG_RULES_EXT7_CD),
                        (check_phys_ef, DIAG_RULES_EXT7_EF)):
        try:
            _fn(glb, sm, rig, R, roles, seg, dom)
        except Exception as e:  # belt & braces: moi mang tu xu ly loi rieng
            for d in _rules:
                try:
                    R.add(d['rule'], 'PH', d['rule'], 'INFO', 'không đo được',
                          str(e)[:200])
                except Exception:
                    pass
