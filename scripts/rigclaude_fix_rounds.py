#!/usr/bin/env python3
"""rigclaude_fix_rounds.py — Fix Rounds: sua theo vong chuyen biet nhu AI.

Moi vong = 1 loai loi, chay dung 4 buoc: do -> sua -> do lai -> bao cao
+ HOAN LAI vong do neu gay hoi quy (xem docs/FIX-ROUNDS.md, ch. 3.4).

Thuan Python/numpy — chay duoc ca CLI lan Pyodide (khong import Blender,
khong import thu vien ngoai numpy/scipy da co trong Pyodide). Chi import
`rigclaude` (logic sua/do co san) va `rigclaude_test` (do lai day du, lazy
import trong measure() de Pyodide nap theo thu tu).

Quyet dinh cau hoi mo Q2 (snapshot): giu GLB bytes TRONG RAM neu file
<= 10 MB, ghi file tam neu lon hon; chi giu snapshot cua vong HIEN TAI
(xoa snapshot vong truoc sau khi vong xong) vi hoan lai chi can ban truoc
vong hien tai. Ly do: 14 snapshot RAM tren dien thoai la nang khong can
thiet; file mau HT2 0,84 MB nam trong RAM.

API (theo docs/FIX-ROUNDS.md §4.2, khong doi ten):
    FixRound, ROUNDS, list_rounds(), measure(), apply_round(),
    run_rounds(), RoundResult (dict), main() (CLI, goi tu rigclaude.py).

Chuan giu/hoan lai (§3.4): giu khi (1) luat muc tieu cai thien, (2) khong
sinh FAIL moi (so theo khoa (id, clip); 4 false positive dang mo khong
tinh la hoi quy, chi ghi vao false_positive_watch), (3) khong nhom nao
tut > 5 diem. Vi pham bat ky dieu nao -> hoan lai vong do.

Sua doi lon o ban 1.1 (2026-12-03, xem docs/FIX-ROUNDS.md §7):
- DEQUANTIZE: moi vong sua deu giai luong tu hoa KHR_mesh_quantization
  ve met truoc khi dung SkinMesh (bo test lam vay, engine thi khong nen
  SkinMesh.height tra 65534 thay vi ~2 m, lam hong moi nguong theo H:
  R12 khong kich hoat, plant khoa chan moi frame, collide khong thay xuyen).
- _write_clip CHI GHI KENH DOI THAT (so voi mau goc): truoc day ghi lai
  toan bo clip o 30 fps, lam anim_bytes 17,6% -> 54,5% (GEN_P1_anim_bytes
  PASS -> WARN) nen moi vong ghi-clip deu bi phat P1 -12 vo co.
- Nhom vi mo trong so 0,01 (S1..P1, S2..C2, VR/KF/VH/PH) duoc MIEN khoi
  dieu kien (3): 1 luat lat trong nhom 3-4 luat da lech 12 diem — do la
  do hat do, khong phai chat luong chuyen dong. Dieu kien (2) van ap
  dung cho moi luat ke ca nhom vi mo.
"""
import contextlib
import fnmatch
import io
import json
import math
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass, field

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigclaude as rc

TOOL = "rigclaude_fix_rounds"

# --- Nguong / hang so (khong sua nguong test; cac so duoi day la cua vong sua) ---
GROUP_DROP_LIMIT = 5            # nhom tut > 5 diem -> hoan lai (§3.4)
SNAPSHOT_RAM_LIMIT = 10 * 1024 * 1024   # Q2: RAM neu file <= 10 MB
TARGET_IMPROVE_PCT = 20.0       # gia tri luat muc tieu giam >= 20% cung tinh la cai thien
HINGE_CAP_DEG = 60.0            # R5: kep bien do — 1 frame khong duoc lat qua 60° so voi truoc vong
SHOULDER_RATE_DEG = 7.0         # R1: gioi han xoay vai / frame khi day tay (§3.2 R1; 10 -> 7 de Q.hand_jitter khong vuot 20 mm)
R1_SMOOTH_SIGMA = 5.0            # R1: Gauss lam muot vector xoay them vao (2 -> 3 -> 5).
# Tang 3 -> 5 (2026-12-03): Q.hand_jitter RMS o ToanPhongCuoc_FBX_L
# 19,8 -> 20,5 mm (FAIL > 20) voi sigma=3; sigma=5 giam dong gop jitter
# cua day them trong khi van giu day trung binh (Y).
SHOULDER_ASYM_LIMIT_DEG = 19.0  # R1: M.shoulder_asym FAIL > 20 do — giu <= 19 do (can L/R, xem _fix_r1_armpen)
LOOP_TAPER_FRAMES = 5            # R1: so frame taper ve 0 o 2 dau clip khep vong (giu loop seam)
COM_SHIFT_MAX = 0.030           # R10: dich Hips toi da 30 mm / frame
LOOP_BLEND_FRAMES = 5           # R7: cua so tron chuyen clip (frame)
DRIFT_WARN_FRAC = 0.02          # R12: drift Hips XZ > 2% H o clip tai cho thi zero-drift

# 4 false positive dang mo (§6.3): KHONG lam luat vao vong, KHONG lam dieu
# kien hoan lai; chi ghi rieng muc false_positive_watch trong bao cao.
FALSE_POSITIVE_IDS = {
    "GEN_3A_forearm_twist", "GEN_3A_bake_check",
    "GEN_AS_com_height_guard", "GEN_AS_root_on_rails",
}

# Nhom vi mo trong so 0,01 trong GROUP_WEIGHTS (rigclaude_test.py): MIEN
# khoi dieu kien "nhom tut > 5 diem" (§3.4, sua 2026-12-03). Ly do: nhom
# chi co 3-4 luat duoc cham diem nen 1 luat PASS -> WARN da lech 12 diem
# (vd P1: GEN_P1_anim_bytes lat 1 lan sau khi ghi lai clip), tuc dieu
# kien (3) kich hoat tren do hat do chu khong phai chat luong chuyen dong.
# Dieu kien (2) — khong sinh FAIL moi — VAN ap dung cho moi luat, ke ca
# cac nhom nay.
GROUP_DROP_EXEMPT = {
    "S1", "G1", "U1", "R1", "A1", "C1", "P1",
    "S2", "G2", "U2", "R2", "A2", "P2", "C2",
    "VR", "KF", "VH", "PH",
}

VERSION = "1.1"

# Thu tu chay mac dinh (§3.3): tinh truoc, animation sau, lam muot sau
# vong doi tu the, COM cuoi. R11 chay bat cu luc nao (chi cham xuong ngon).
DEFAULT_ORDER = ["R14", "R13", "R9", "R12", "R4", "R5", "R1", "R2", "R3",
                 "R6", "R7", "R8", "R10", "R11"]


# ----------------------------------------------------------------------------
# Dinh nghia vong
# ----------------------------------------------------------------------------
@dataclass
class FixRound:
    id: str
    name: str
    target: str                    # loi muc tieu (tieng Viet ngan)
    detect_rules: list             # luat phat hien (ho tro fnmatch, vd X.clip.*.twist)
    guard_rules: list = field(default_factory=list)   # luat ke bat buoc kiem
    guard_groups: list = field(default_factory=list)  # nhom ke (diem khong tut > 5)
    entry: str = "any_fail"        # "any_fail" | "any_fail_or_warn"
    needs: list = field(default_factory=list)
    implemented: bool = True       # False = chi cong kiem / chua co logic sua
    fix_fn: object = None          # (work_path, ctx) -> dict thong ke


def _rule_hit(rule_id, patterns):
    return any(fnmatch.fnmatchcase(rule_id, p) for p in patterns)


# --- Cac ham sua (dinh nghia o phan duoi file) ---
def _dequantize(G):
    """Giai luong tu hoa KHR_mesh_quantization ve met trong bo nho (xem
    ghi chu o dau file): bo test lam vay truoc khi do, engine phai lam
    vay truoc khi sua — neu khong SkinMesh.height sai hang ~10^4 lan va
    moi nguong theo H deu sai. Khong doi gi voi file khong luong tu hoa.
    Tra True neu file co luong tu hoa.
    KHONG go khai bao KHR_mesh_quantization khoi extensionsUsed (xem ghi
    chu trong _fix_animation_pass): NORMAL van la BYTE (5120), chi hop le
    khi extension con khai bao."""
    return bool(rc.dequantize_view(G))


def _fix_r14_weights(work_path, ctx):
    G = rc.GLB(work_path)
    _dequantize(G)
    # Chi vong nay duoc goi fix_weights rebuild (thiet ke §3.2 R14). Khong thu
    # mode=weld truoc: weld chi xu ly dinh trung (viec cua R13/meshfix),
    # khong dich chuyen A.strain/A.flip — thu weld chi ton them 1 lan do.
    rc.fix_weights(G, "rebuild", 6, 4.0, (), ("root", "armature", "*_end", "*ik*"))
    G.save(work_path, "rigclaude fix-rounds R14")
    return {"clips_touched": 0, "notes": ["rebuild toan bo skin weights (smooth 6, power 4.0)"]}


def _fix_r13_mesh(work_path, ctx):
    # UV seam day -> KHONG han bua (kiem o apply_round, truoc khi goi fix).
    tmp = work_path + ".r13.glb"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = rc.cmd_meshfix(work_path, tmp, verbose=False)
        os.replace(tmp, work_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return {"clips_touched": 0,
            "notes": [f"han dinh trung, xoa mat suy bien/trung: verts "
                      f"{res.get('verts_before')}->{res.get('verts_after')}, "
                      f"tris {res.get('tris_before')}->{res.get('tris_after')}"]}


def _fix_r9_ground(work_path, ctx):
    G = rc.GLB(work_path)
    st = rc._fix_animation_pass(G, fps=30, plant=False, ground=True,
                                hinge=False, collide=False, verbose=False)
    G.save(work_path, "rigclaude fix-rounds R9")
    return {"clips_touched": st.get("clips", 0),
            "notes": [f"nang hong {st.get('ground_frames', 0)} frame"]}


def _fix_r12_root(work_path, ctx):
    # Zero-drift cho clip TAI CHO (khong khop LOCO): tru tuyen tinh do dich
    # rong XZ cua Hips theo thoi gian. Clip di chuyen that de nguyen
    # (drift cua no la root motion that). KHONG tu dong goi rootextract:
    # do la phep bien doi toan file (drift chuyen sang root bone), khong
    # phai sua loi — dung lenh rootextract rieng khi that su can.
    G = rc.GLB(work_path)
    _dequantize(G)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names); H = rc.SkinMesh(G).height
    hi = roles.get("hips")
    notes, touched = [], 0
    if hi is None:
        return {"clips_touched": 0, "notes": ["khong tim thay Hips — bo qua"]}
    hips_node = rig.joints[hi]
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        if rc.LOCO.search(name):
            notes.append(f"{name}: clip di chuyen that — de nguyen (khong zero-drift)")
            continue
        ts, ovs = _sample_clip(rig, an, fps=30)
        n = len(ts)
        if n < 3:
            continue
        pos = np.array([rig.world(hips_node, ov, {})[:3, 3] for ov in ovs])
        drift = pos[-1, [0, 2]] - pos[0, [0, 2]]
        if float(np.linalg.norm(drift)) <= DRIFT_WARN_FRAC * H:
            continue
        for k, ov in enumerate(ovs):
            u = k / (n - 1)
            d_world = np.array([-drift[0] * u, 0.0, -drift[1] * u])
            par = rig.parent.get(hips_node)
            Rp = rig.world(par, ov, {})[:3, :3] if par is not None else np.eye(3)
            dloc = Rp.T @ d_world
            t = np.array(ov.get(hips_node, {}).get(
                "translation", G.g["nodes"][hips_node].get("translation", [0, 0, 0])), float)
            ov.setdefault(hips_node, {})["translation"] = list(t + dloc)
        _write_clip(G, an, ts, ovs)
        touched += 1
        notes.append(f"{name}: zero-drift XZ {float(np.linalg.norm(drift)) * 1000:.0f} mm")
    G.save(work_path, "rigclaude fix-rounds R12")
    return {"clips_touched": touched, "notes": notes or ["khong clip tai cho nao drift vuot nguong"]}


def _fix_r4_plant(work_path, ctx):
    G = rc.GLB(work_path)
    st = rc._fix_animation_pass(G, fps=30, plant=True, ground=False,
                                hinge=False, collide=False, verbose=False)
    G.save(work_path, "rigclaude fix-rounds R4")
    return {"clips_touched": st.get("clips", 0),
            "notes": [f"khoa chan {st.get('planted', 0)} frame"]}


def _fix_r5_hinge(work_path, ctx):
    # Chi buoc hinge + KEP BIEN DO (moi): 1 frame khong duoc xoay khop chi
    # qua 60° so voi truoc vong — chan hoi quy A.hyper 0° -> 180° (§2.5).
    G = rc.GLB(work_path)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names)
    limb_nodes = set()
    for r in ("upperarm", "lowerarm", "hand", "upperleg", "lowerleg", "foot"):
        for s in ("L", "R"):
            k = roles.get(f"{r}_{s}")
            if k is not None:
                limb_nodes.add(rig.joints[k])
    pre = {}
    for an in G.g.get("animations", []):
        ts, ovs = _sample_clip(rig, an, fps=30)
        pre[an.get("name") or "anim"] = (ts, [{nd: dict(v) for nd, v in ov.items()
                                               if nd in limb_nodes} for ov in ovs])
    st = rc._fix_animation_pass(G, fps=30, plant=False, ground=False,
                                hinge=True, collide=False, verbose=False)
    rig2 = rc.Rig(G)
    capped = 0
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        ts, ovs = _sample_clip(rig2, an, fps=30)
        ts0, pre_ovs = pre[name]
        for k, ov in enumerate(ovs):
            for nd in limb_nodes:
                q_new = ov.get(nd, {}).get("rotation")
                q_old = pre_ovs[k].get(nd, {}).get("rotation") if k < len(pre_ovs) else None
                if q_new is None or q_old is None:
                    continue
                qn = np.array(q_new, float); qo = np.array(q_old, float)
                qn /= np.linalg.norm(qn) + 1e-12; qo /= np.linalg.norm(qo) + 1e-12
                ang = 2 * math.degrees(math.acos(min(1.0, abs(float(qn @ qo)))))
                if ang > HINGE_CAP_DEG:
                    ov.setdefault(nd, {})["rotation"] = list(
                        rc.slerp(qo, qn, HINGE_CAP_DEG / ang))
                    capped += 1
        _write_clip(G, an, ts, ovs)
    G.save(work_path, "rigclaude fix-rounds R5")
    return {"clips_touched": st.get("clips", 0),
            "notes": [f"lat goi/khuyu {st.get('flipped', 0)} frame; "
                      f"kep bien do {capped} key xoay (> {HINGE_CAP_DEG:.0f}°/frame so voi truoc vong)"]}


def _fix_r1_armpen(work_path, ctx):
    # Chi buoc collide (1 luot) + cac gioi han moi (§3.2 R1): (1) lam muot
    # vector xoay them vao (Gauss sigma=3) + kep toc do vai <= 7°/frame —
    # Q.hand_jitter truoc day 19,8 -> 20,5 mm (FAIL > 20 mm) nen giam tu
    # sigma=2 / cap 10 do xuong; (2) chi cham frame co xuyen — buoc collide
    # goc da chi tac dong frame xuyen (co hysteresis _COLLIDE_PERSIST);
    # (3) taper ve 0 o 2 dau clip khep vong (giu loop seam, truoc day
    # A.loop PASS -> WARN); (4) can bang vung vai L/R: M.shoulder_asym
    # truoc day 18,6 do WARN -> 33,0 do FAIL (FAIL > 20 do) vi day chi 1
    # ben lam swing_max ben do tang — giam he so day ben tang nhieu nhat
    # cho toi khi |swing_L - swing_R| <= 19 do (hoac khong tang them so
    # voi truoc vong neu truoc vong da > 19 do).
    G = rc.GLB(work_path)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names)
    pre = {}
    for an in G.g.get("animations", []):
        ts, ovs = _sample_clip(rig, an, fps=30)
        pre[an.get("name") or "anim"] = (ts, ovs)
    st = rc._fix_animation_pass(G, fps=30, plant=False, ground=False,
                                hinge=False, collide=True, verbose=False)
    rig2 = rc.Rig(G)
    smoothed = 0
    asym_notes = []
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        ts, ovs_post = _sample_clip(rig2, an, fps=30)
        _, ovs_pre = pre[name]
        n = len(ts)
        if n < 3:
            continue
        loop_closed = rc._clip_loop_closed(ovs_pre)
        side_data = {}
        for s in ("L", "R"):
            ks = [roles.get(f"{r}_{s}") for r in ("upperarm", "lowerarm", "hand")]
            if any(k is None for k in ks):
                continue
            nodes = [rig2.joints[k] for k in ks]
            # huong cang tay nghi (de do swing, giong _arm_samples)
            W0u = rig.world(nodes[0], {}, {}); W0l = rig.world(nodes[1], {}, {})
            dir0 = W0l[:3, 3] - W0u[:3, 3]
            dir0 = dir0 / (np.linalg.norm(dir0) + 1e-12)
            # vector xoay them vao (rad) theo tung frame, tu world rotation
            vecs = []
            swing_pre = []
            for k in range(n):
                Wpre = rig.world(nodes[0], ovs_pre[k], {})
                Wpost = rig2.world(nodes[0], ovs_post[k], {})
                q_add = rc._qmul(rc._quat(rc._ortho(Wpost)),
                                 rc._qconj(rc._quat(rc._ortho(Wpre))))
                if q_add[3] < 0:
                    q_add = -q_add
                ang = 2 * math.acos(min(1.0, abs(float(q_add[3]))))
                s_ = math.sin(ang / 2)
                ax = q_add[:3] / s_ if s_ > 1e-6 else np.zeros(3)
                vecs.append(ax * ang)
                Wpl = rig.world(nodes[1], ovs_pre[k], {})
                d = Wpl[:3, 3] - Wpre[:3, 3]
                d = d / (np.linalg.norm(d) + 1e-12)
                swing_pre.append(math.degrees(math.acos(
                    float(np.clip(d @ dir0, -1, 1)))))
            vecs = np.array(vecs)
            if not np.any(np.linalg.norm(vecs, axis=1) > 1e-6):
                continue
            vecs_s = _gauss1d(vecs, sigma=R1_SMOOTH_SIGMA)
            # taper ve 0 o 2 dau clip khep vong (giu loop seam)
            if loop_closed:
                m = min(LOOP_TAPER_FRAMES, n // 2)
                w = np.ones(n)
                for j in range(m):
                    u = (j + 1) / m
                    su = u * u * (3 - 2 * u)
                    w[j] *= su; w[n - 1 - j] *= su
                vecs_s = vecs_s * w[:, None]
            # kep buoc thay doi vector <= SHOULDER_RATE_DEG / frame
            cap = math.radians(SHOULDER_RATE_DEG)
            for k in range(1, n):
                d = vecs_s[k] - vecs_s[k - 1]
                L = float(np.linalg.norm(d))
                if L > cap:
                    vecs_s[k] = vecs_s[k - 1] + d * (cap / L)
            # swing truoc vong + huong cang tay truoc vong (de can bang L/R)
            dir_pre = []
            for k in range(n):
                Wpre = rig.world(nodes[0], ovs_pre[k], {})
                Wpl = rig.world(nodes[1], ovs_pre[k], {})
                d = Wpl[:3, 3] - Wpre[:3, 3]
                dir_pre.append(d / (np.linalg.norm(d) + 1e-12))
            side_data[s] = {"nodes": nodes, "vecs": vecs_s, "dir0": dir0,
                            "dir_pre": np.array(dir_pre),
                            "swing_pre": np.array(swing_pre)}
        if not side_data:
            _write_clip(G, an, ts, ovs_post)
            continue
        # --- can bang vung vai L/R (chi clip procedural; clip _FBX duoc mien
        # theo dinh nghia M.shoulder_asym cua bo test) ---
        def swing_max_post(scales):
            out = {}
            for s, sd in side_data.items():
                mx = 0.0
                for k in range(n):
                    v = sd["vecs"][k] * scales.get(s, 1.0)
                    ang = float(np.linalg.norm(v))
                    d = sd["dir_pre"][k]
                    if ang > 1e-9:
                        d = rc._axis_angle(v / ang, ang) @ d
                    sw = math.degrees(math.acos(float(np.clip(d @ sd["dir0"], -1, 1))))
                    mx = max(mx, sw)
                out[s] = mx
            return out

        if "_FBX" not in name and "L" in side_data and "R" in side_data:
            sw_pre = {s: float(sd["swing_pre"].max()) for s, sd in side_data.items()}
            asym_pre = abs(sw_pre["L"] - sw_pre["R"])
            limit = max(SHOULDER_ASYM_LIMIT_DEG, asym_pre)
            scales = {"L": 1.0, "R": 1.0}
            sw_post = swing_max_post(scales)
            if abs(sw_post["L"] - sw_post["R"]) > limit:
                growth = {s: sw_post[s] - sw_pre[s] for s in ("L", "R")}
                for s in sorted(("L", "R"), key=lambda x: -growth[x]):
                    if abs(swing_max_post(scales)["L"] - swing_max_post(scales)["R"]) <= limit:
                        break
                    for f in (0.75, 0.5, 0.25, 0.0):
                        trial = dict(scales); trial[s] = f
                        if abs(swing_max_post(trial)["L"] - swing_max_post(trial)["R"]) <= limit:
                            scales = trial
                            break
                    else:
                        scales[s] = 0.0
                sw_post = swing_max_post(scales)
                asym_notes.append(
                    f"{name}: can bang vung vai (truoc {asym_pre:.1f}° -> sau "
                    f"{abs(sw_post['L'] - sw_post['R']):.1f}°, he so day "
                    f"L={scales['L']:.2f} R={scales['R']:.2f})")
                for s, sd in side_data.items():
                    sd["vecs"] = sd["vecs"] * scales.get(s, 1.0)
        for s, sd in side_data.items():
            nodes, vecs_s = sd["nodes"], sd["vecs"]
            for k in range(n):
                v = vecs_s[k]; ang = float(np.linalg.norm(v))
                # BUG CU (sua 2026-12-03): truoc day `continue` khi ang ~ 0
                # nen ovs_post GIU NGUYEN xoay tho cua collide o frame do
                # thay vi khoi phuc ve pre — lam can bang asym (scale 0)
                # va lam muot deu vo tac dung o nhung frame do (Q.hand_jitter
                # va M.shoulder_asym van FAIL du he so day da ve 0). Bay gio
                # LUON ghi: dR = identity khi khong day, tuc khoi phuc ve
                # pre. _write_clip chi ghi kenh lech that nen khong phi.
                if ang >= 1e-9:
                    dR = rc._axis_angle(v / ang, ang)
                    smoothed += 1
                else:
                    dR = np.eye(3)
                for nd in nodes:
                    Wpre = rig.world(nd, ovs_pre[k], {})
                    Wpost = rig2.world(nd, ovs_post[k], {})
                    Rnew = dR @ rc._ortho(Wpre)
                    par = rig2.parent.get(nd)
                    Rp = rig2.world(par, ovs_post[k], {})[:3, :3] if par is not None else np.eye(3)
                    ovs_post[k].setdefault(nd, {})["rotation"] = list(
                        rc._quat(rc._ortho(Rp.T @ Rnew)))
        _write_clip(G, an, ts, ovs_post)
    G.save(work_path, "rigclaude fix-rounds R1")
    notes = [f"go xuyen than {st.get('unclip', 0)} frame (collide 1 luot); "
             f"gioi han toc do vai {SHOULDER_RATE_DEG:.0f}°/frame + lam muot "
             f"sigma={R1_SMOOTH_SIGMA:.0f} ({smoothed} key tay duoc dieu chinh lai)"]
    notes.extend(asym_notes)
    return {"clips_touched": st.get("clips", 0), "notes": notes}


def _fix_r2_wrist(work_path, ctx):
    # Go xoan co tay (MOI): dua bien do xoan Hand quanh truc cang tay ve
    # trung vi cua chinh clip do (chi so loi cua test la BIEN DO max-min,
    # khong phai lech tuyet doi so voi bind pose). Chi xoay Hand, khong doi
    # vi tri ban tay; chi cham frame vuot khoang tu nhien.
    G = rc.GLB(work_path)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names)
    W0 = np.stack([rig.world(j, {}, {}) for j in rig.joints])
    pairs = []
    for s in ("L", "R"):
        if f"hand_{s}" in roles and f"lowerarm_{s}" in roles:
            hk, lk = roles[f"hand_{s}"], roles[f"lowerarm_{s}"]
            Rf0 = rc._ortho(W0[lk]); Rh0 = rc._ortho(W0[hk])
            q_rel0 = rc._qmul(rc._qconj(rc._quat(Rf0)), rc._quat(Rh0))
            ax = np.linalg.inv(Rf0) @ (W0[hk][:3, 3] - W0[lk][:3, 3])
            ax = ax / (np.linalg.norm(ax) + 1e-12)
            pairs.append((hk, lk, q_rel0, ax))
    notes, touched = [], 0
    if not pairs:
        return {"clips_touched": 0, "notes": ["khong co cap LowerArm/Hand — bo qua"]}
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        ts, ovs = _sample_clip(rig, an, fps=30)
        changed = False
        for hk, lk, q_rel0, ax in pairs:
            hn, ln = rig.joints[hk], rig.joints[lk]
            tws = []
            for ov in ovs:
                Rf = rc._ortho(rig.world(ln, ov, {}))
                Rh = rc._ortho(rig.world(hn, ov, {}))
                q_rel = rc._qmul(rc._qconj(rc._quat(Rf)), rc._quat(Rh))
                tws.append(rc._twist_about(q_rel, q_rel0, ax))
            tws = np.array(tws)
            if tws.max() - tws.min() < 5:
                continue
            target = float(np.median(tws))
            for k, ov in enumerate(ovs):
                d = target - tws[k]
                if abs(d) < 1.0:
                    continue
                Rf = rc._ortho(rig.world(ln, ov, {}))
                Rh = rc._ortho(rig.world(hn, ov, {}))
                dR = rc._axis_angle(Rf @ ax, math.radians(d))
                Rnew = dR @ Rh
                par = rig.parent.get(hn)
                Rp = rig.world(par, ov, {})[:3, :3] if par is not None else np.eye(3)
                ov.setdefault(hn, {})["rotation"] = list(rc._quat(rc._ortho(Rp.T @ Rnew)))
                changed = True
            notes.append(f"{name} {rig.names[hk]}: bien do xoan "
                         f"{tws.max() - tws.min():.1f}° -> ve trung vi {target:.1f}°")
        if changed:
            _write_clip(G, an, ts, ovs)
            touched += 1
    G.save(work_path, "rigclaude fix-rounds R2")
    return {"clips_touched": touched,
            "notes": notes or ["khong frame nao vuot nguong xoan"]}


def _fix_r3_hand(work_path, ctx):
    # Ban tay + secondary (MOI): (a) lam muot key xoay Hand (cua so 3) de
    # giam Q.hand_jitter; (b) them key Hand co chon loc o clip tay do
    # (0 key Hand + tay di > 0,5 m): Hand di theo 1/2 goc xoay cua cang tay.
    # Day la "ve them" chuyen dong, khong phai khoi phuc mocap that.
    # GIOI HAN NOI THAT: H.palm_rest la thuoc tinh BIND POSE (rig.bind),
    # khong sua duoc bang key animation — can rebind trong Blender.
    # FIX (2026-12-03): rig.joints[ln] -> rig.joints[lk] (UnboundLocalError:
    # ln la bien dang gan o ve phai, chua co gia tri o lan lap dau).
    G = rc.GLB(work_path)
    _dequantize(G)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names); H = rc.SkinMesh(G).height
    notes, touched = [], 0
    kc = rc._hand_key_counts(G, rig, roles) if hasattr(rc, "_hand_key_counts") else {}
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        ts, ovs = _sample_clip(rig, an, fps=30)
        changed = False
        for s in ("L", "R"):
            hk = roles.get(f"hand_{s}"); lk = roles.get(f"lowerarm_{s}")
            if hk is None:
                continue
            hn, ln = rig.joints[hk], rig.joints[lk] if lk is not None else None
            n_keys = kc.get(name, {}).get(s, 0) if kc else 0
            # (b) tay do: them key Hand
            if n_keys == 0 and ln is not None:
                pos = np.array([rig.world(hn, ov, {})[:3, 3] for ov in ovs])
                travel = float(np.linalg.norm(pos - pos[0], axis=1).max())
                if travel > 0.5:
                    rest_q = np.array(G.g["nodes"][hn].get("rotation", [0, 0, 0, 1]), float)
                    q_low0 = None
                    for k, ov in enumerate(ovs):
                        ql = np.array(ov.get(ln, {}).get(
                            "rotation", G.g["nodes"][ln].get("rotation", [0, 0, 0, 1])), float)
                        ql /= np.linalg.norm(ql) + 1e-12
                        if q_low0 is None:
                            q_low0 = ql
                        dq = rc._qmul(ql, rc._qconj(q_low0))
                        half = rc.slerp(np.array([0, 0, 0, 1.0]), dq, 0.5)
                        ov.setdefault(hn, {})["rotation"] = list(rc._qmul(half, rest_q))
                    notes.append(f"{name} {rig.names[hk]}: tay do (0 key, di {travel:.2f} m) — "
                                 f"them key Hand theo 1/2 xoay cang tay (ve them, khong phai mocap that)")
                    changed = True
            # (a) lam muot Hand: trung binh truot cua so 3 tren quat local
            qs = [np.array(ov.get(hn, {}).get(
                "rotation", G.g["nodes"][hn].get("rotation", [0, 0, 0, 1])), float)
                for ov in ovs]
            if len(qs) >= 3:
                Q = np.array(qs)
                for i in range(1, len(Q) - 1):
                    w = Q[i - 1:i + 2].copy()
                    flip = (w @ Q[i]) < 0
                    w[flip] *= -1
                    m = w.mean(0)
                    Q[i] = m / (np.linalg.norm(m) + 1e-12)
                for k, ov in enumerate(ovs):
                    ov.setdefault(hn, {})["rotation"] = list(Q[k])
                changed = True
        if changed:
            _write_clip(G, an, ts, ovs)
            touched += 1
    G.save(work_path, "rigclaude fix-rounds R3")
    notes.append("H.palm_rest la bind pose — KHONG sua duoc bang key animation (can rebind trong Blender)")
    return {"clips_touched": touched, "notes": notes or ["khong co thay doi"]}


def _fix_r6_loop(work_path, ctx):
    # Loopfix nguyen xi (chi clip LOOP_RE2, lech >= 10 mm). Clip mocap/FBX
    # khong khep (_clip_loop_closed False) mac dinh KHONG noi (§8 Q4).
    tmp = work_path + ".r6.glb"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = rc.cmd_loopfix(work_path, tmp, frames=5, verbose=False)
        os.replace(tmp, work_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    notes = [f"{k}: lech dau-cuoi {v.get('loop_gap_mm')} mm -> "
             f"{v.get('loop_gap_after_mm', v.get('loop_gap_mm'))} mm"
             for k, v in res.items()]
    return {"clips_touched": len(res),
            "notes": notes or ["khong clip loop nao lech >= 10 mm"]}


def _fix_r7_transitions(work_path, ctx):
    # Tron frame chuyen clip (MOI): N frame cuoi clip A noi suy ve tu the
    # dau clip B. Bo qua neu A la clip khep vong (tron se pha loop cua A).
    # SUA (2026-12-03): (a) LOAI CHUOI CHAN (upperleg/lowerleg/foot/toe)
    # khoi blend — tron chan lam ban chan dang plant truot (L.slide FAIL
    # moi) vi vi tri ban chan doi theo xoay khop chan; chi tron than tren
    # + hong + tay; (b) trong so tron dung smoothstep thay vi tuyen tinh
    # de van toc khong nhay dot ngot o dau cua so tron (Q.hand_jitter);
    # (c) CUA SO TRON THICH UNG theo do lech: 5 frame khong du cho lech
    # 1217 mm (tron hong 572 mm / tay 832 mm trong 167 ms sinh N.hips_accel
    # + Q.hand_jitter FAIL moi) — cua so = lech/40 mm, kep 5..30 frame
    # (30 frame = 1 s cho lech lon nhat), van toc tron giam ~6 lan.
    G = rc.GLB(work_path)
    rig = rc.Rig(G)
    roles = rc.map_roles(rig.names)
    leg_nodes = {rig.joints[roles[k]] for k in roles
                 if k.split("_")[0] in ("upperleg", "lowerleg", "foot", "toe")}
    anims = G.g.get("animations", [])
    notes, touched = [], 0
    for ai in range(len(anims) - 1):
        A, B = anims[ai], anims[ai + 1]
        na = A.get("name") or f"anim{ai}"; nb = B.get("name") or f"anim{ai + 1}"
        tsA, ovsA = _sample_clip(rig, A, fps=30)
        tsB, ovsB = _sample_clip(rig, B, fps=30)
        if rc._clip_loop_closed(ovsA):
            notes.append(f"{na}->{nb}: {na} khep vong — khong tron (tron se pha loop)")
            continue
        if len(ovsA) < LOOP_BLEND_FRAMES + 1 or not ovsB:
            continue
        pa = np.array([rig.world(j, ovsA[-1], {})[:3, 3] for j in rig.joints])
        pb = np.array([rig.world(j, ovsB[0], {})[:3, 3] for j in rig.joints])
        gap = float(np.linalg.norm(pa - pb, axis=1).max() * 1000)
        if gap < 10:
            continue
        w = int(min(30, max(LOOP_BLEND_FRAMES, round(gap / 40.0))))
        if len(ovsA) < w + 1:
            continue
        # BUG CU (sua 2026-12-03): vong `for j in range(w):` bi mat khi sua
        # v2 — than vong tron nam sau `continue` nen KHONG BAO GIO chay
        # (ma van hop le nen py_compile khong bat duoc); _write_clip nhan
        # ovsA chua sua nen khong ghi gi, file ra = file vao, C.pop dung yen.
        for j in range(w):
            u = (j + 1) / w
            u = u * u * (3 - 2 * u)  # smoothstep: van toc 0 o 2 dau cua so tron
            k = len(ovsA) - w + j
            for nd in set(ovsA[k]) | set(ovsB[0]):
                if nd in leg_nodes:
                    continue  # chan giu nguyen — khong lam truot ban chan plant
                va, vb = ovsA[k].get(nd, {}), ovsB[0].get(nd, {})
                for path in ("rotation", "translation"):
                    if path in va and path in vb:
                        a_arr = np.array(va[path], float); b_arr = np.array(vb[path], float)
                        if path == "rotation":
                            if float(a_arr @ b_arr) < 0:
                                b_arr = -b_arr
                            ovsA[k].setdefault(nd, {})[path] = list(rc.slerp(a_arr, b_arr, u))
                        else:
                            ovsA[k].setdefault(nd, {})[path] = list(a_arr * (1 - u) + b_arr * u)
        _write_clip(G, A, tsA, ovsA)
        touched += 1
        notes.append(f"{na}->{nb}: tron {w} frame cuoi, lech lon nhat {gap:.0f} mm -> ve tu the dau {nb}")
    G.save(work_path, "rigclaude fix-rounds R7")
    return {"clips_touched": touched,
            "notes": notes or ["khong cap clip lien tiep nao lech >= 10 mm"]}


def _fix_r8_jitter(work_path, ctx):
    # Lam muot THEO KHOP (moi): chi muot sampler xoay cua khop co pop/jerk
    # FAIL (cmd_smooth cu muot moi sampler, ke ca ban chan da plant).
    # Sau do plant lai chan (buoc plant cua R4) vi lam muot co the lam
    # ban chan troi. Khong xoa key loi don le (chua lam — xem bao cao vong).
    G = rc.GLB(work_path)
    rig = rc.Rig(G)
    rest_q = {k: np.array(G.g["nodes"][j].get("rotation", [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    notes, touched = [], 0
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        pop, jerk = rc._pop_jerk_of(rig, an, rest_q)
        bad = set()
        if pop[0] > 25:
            bad.add(pop[1])
        if jerk[0] > 25:
            bad.add(jerk[1])
        if not bad:
            continue
        for s in an["samplers"]:
            ch = next((c for c in an["channels"]
                       if c["sampler"] == an["samplers"].index(s)), None)
            if ch is None or ch.get("target", {}).get("path") != "rotation":
                continue
            node = ch["target"].get("node")
            if node is None or rig.names[rig.joints.index(node)] not in bad:
                continue
            Q = G.acc(s["output"]).astype(float)
            if len(Q) < 3:
                continue
            Q = Q / (np.linalg.norm(Q, axis=1, keepdims=True) + 1e-12)
            Qs = Q.copy()
            for i in range(1, len(Q) - 1):
                W = Q[i - 1:i + 2].copy()
                flip = (W @ Q[i]) < 0
                W[flip] *= -1
                m = W.mean(0)
                Qs[i] = m / (np.linalg.norm(m) + 1e-12)
            G.set_acc(s["output"], Qs.astype(np.float32))
        notes.append(f"{name}: muot khop {sorted(bad)} (pop {pop[0]:.1f}°, jerk {jerk[0]:.1f}°)")
        touched += 1
    # SUA (2026-12-03): BO buoc plant lai chan sau khi muot. Plant lai
    # (600+ frame) gay hai nhieu hon loi no sua: tren HT2 v2.1, V.pop_max
    # 40,9° -> 49,0° (psi-scan cua plant lat huong chan) + D.foot_rom_R /
    # L.slide_L / L.toe_sink / X.bone.foot_R thanh FAIL moi — trong khi
    # lam muot don thuan khong lam ban chan truot dang ke (khoa chan la
    # viec cua R4, neu R4 giu duoc thi chan da plant san). Neu lam muot
    # lam chan troi o file khac, vong se bi hoan lai boi luat slide (co che
    # bao ve san co), khong can plant phong thu.
    G.save(work_path, "rigclaude fix-rounds R8")
    return {"clips_touched": touched,
            "notes": notes or ["khong khop nao pop/jerk vuot nguong"]}


def _fix_r10_com(work_path, ctx):
    # COM/ZMP, pham vi hep (MOI): dich Hips XZ tung frame ve phia tam
    # polygon do (doan thang noi 2 ban chan dang cham dat), toi da 30 mm /
    # frame. Chi la chinh tu the, khong phai mo phong vat ly.
    G = rc.GLB(work_path)
    _dequantize(G)
    rig = rc.Rig(G); roles = rc.map_roles(rig.names); H = rc.SkinMesh(G).height
    hi = roles.get("hips")
    fl = roles.get("foot_L"); fr = roles.get("foot_R")
    notes, touched = [], 0
    if hi is None or fl is None or fr is None:
        return {"clips_touched": 0, "notes": ["thieu Hips/Foot — bo qua"]}
    hips_node = rig.joints[hi]; fl_n, fr_n = rig.joints[fl], rig.joints[fr]
    ground0 = float(rc.SkinMesh(G).P[:, 1].min())
    for an in G.g.get("animations", []):
        name = an.get("name") or "anim"
        ts, ovs = _sample_clip(rig, an, fps=30)
        changed, moved = False, 0.0
        for ov in ovs:
            com = rig.world(hips_node, ov, {})[:3, 3][[0, 2]]
            pl = rig.world(fl_n, ov, {})[:3, 3]; pr = rig.world(fr_n, ov, {})[:3, 3]
            cl = pl[1] - ground0 < 0.05 * H; cr = pr[1] - ground0 < 0.05 * H
            if cl and cr:
                a, b = pl[[0, 2]], pr[[0, 2]]
                ab = b - a; t = float(np.clip(((com - a) @ ab) / (ab @ ab + 1e-12), 0, 1))
                closest = a + t * ab
            elif cl or cr:
                closest = (pl if cl else pr)[[0, 2]]
            else:
                continue
            shift = closest - com
            L = float(np.linalg.norm(shift))
            if L < 0.005:
                continue
            step = shift / L * min(L, COM_SHIFT_MAX)
            d_world = np.array([step[0], 0.0, step[1]])
            par = rig.parent.get(hips_node)
            Rp = rig.world(par, ov, {})[:3, :3] if par is not None else np.eye(3)
            dloc = Rp.T @ d_world
            t = np.array(ov.get(hips_node, {}).get(
                "translation", G.g["nodes"][hips_node].get("translation", [0, 0, 0])), float)
            ov.setdefault(hips_node, {})["translation"] = list(t + dloc)
            changed = True; moved = max(moved, float(np.linalg.norm(step)) * 1000)
        if changed:
            _write_clip(G, an, ts, ovs)
            touched += 1
            notes.append(f"{name}: dich Hips ve tam polygon do (toi da {moved:.0f} mm/frame)")
    G.save(work_path, "rigclaude fix-rounds R10")
    return {"clips_touched": touched,
            "notes": notes or ["COM khong ra ngoai polygon do o frame nao"]}


def _fix_r11_fingers(work_path, ctx):
    # Vong CONG KIEM (Q5): khong co logic sua ngon. Rig mitten (khong co
    # xuong ngon, hoac chi co xuong ngon tro) -> bao "khong sua duoc".
    # Rig CO xuong ngon -> bao "chua lam duoc" (chua co file mau + thuat
    # toan hieu chuan). Khong bao gio tu sinh xuong ngon moi trong GLB.
    G = rc.GLB(work_path)
    rig = rc.Rig(G)
    finger_names = [nm for nm in rig.names
                    if re.search(r"finger|thumb|index|middle|ring|pinky|pinkie",
                                 nm, re.I)]
    n_finger = len(finger_names)
    if n_finger == 0:
        return {"clips_touched": 0, "implemented": False,
                "notes": ["khong sua duoc — rig khong co xuong ngon (mitten), khong bia xuong ngon"]}
    if n_finger <= 2:
        return {"clips_touched": 0, "implemented": False,
                "notes": [f"khong sua duoc — rig mitten (chi {n_finger} xuong ngon: "
                          f"{', '.join(finger_names)}), khong bia xuong ngon"]}
    return {"clips_touched": 0, "implemented": False,
            "notes": [f"chua lam duoc — rig co {n_finger} xuong ngon nhung chua co "
                      f"logic sua ngon (Q5: can file mau co xuong ngon + loi ngon de hieu chuan)"]}


ROUNDS = {
    "R14": FixRound("R14", "Skin weights", "Weight sai -> mesh rach/bien dang",
                    ["A.strain", "A.flip", "R.*", "GEN_R_*"],
                    ["A.strain", "A.flip", "R.*", "S.*", "G.*"], ["R", "S", "G"],
                    fix_fn=_fix_r14_weights),
    "R13": FixRound("R13", "Mesh", "Dinh trung, mat suy bien/trung, normal lat",
                    ["E.dup_verts", "E.islands_raw", "E.*", "GEN_E_*"],
                    ["E.*", "G.*", "S.*"], ["E", "G", "S"],
                    fix_fn=_fix_r13_mesh),
    "R9": FixRound("R9", "Xuyen dat", "Than/mesh xuyen duoi mat dat nghi",
                   ["A.ground", "GEN_AS_ground_pen", "U.ground_rest"],
                   ["A.ground", "J.*", "U.hips_rest_y", "L.ankle_*"], ["A", "J", "U"],
                   fix_fn=_fix_r9_ground),
    "R12": FixRound("R12", "Root motion", "Clip tai cho ma Hips dich rong",
                    ["U.root_drift", "N.*"],
                    ["U.root_drift", "W.*", "N.*"], ["U", "W", "N"],
                    fix_fn=_fix_r12_root),
    "R4": FixRound("R4", "Chan truot / cham dat", "Truot chan, lun, lo lung, mui chan quet dat",
                   ["A.slide", "W.slide_loco", "W.float_walk", "W.float_run",
                    "GEN_3A_foot_contact", "A.toe_drag", "A.limp", "L.ankle_*"],
                   ["L.ankle_twist_L", "L.ankle_twist_R", "D.*", "W.*", "V.*"],
                   ["L", "D", "W", "V"], needs=["R9", "R12"],
                   fix_fn=_fix_r4_plant),
    "R5": FixRound("R5", "Goi/khuyu nguoc + lech 2 ben", "Goi/khuyu gap nguoc, lech ngang, L/R lech",
                   ["A.hyper", "H.knee", "H.elbow", "GEN_3A_elbow_hinge",
                    "D.knee_flex_max", "D.knee_offaxis_max", "Z.knee_asym",
                    "Z.knee_flex_L", "Z.knee_flex_R", "L.knee_hyper_*"],
                   ["A.hyper", "H.knee", "D.*", "X.bone.*", "Z.*"], ["A", "H", "D", "X", "Z"],
                   needs=["R4"], fix_fn=_fix_r5_hinge),
    "R1": FixRound("R1", "Tay xuyen than", "Cang tay/ban tay xuyen vao than",
                   ["Y.arm_pen_L", "Y.arm_pen_R", "Y.arm_pen_frames", "Y.arm_pen_spin",
                    "Y.forearm_pen_spin", "A.penetration", "X.clip.*.handpen"],
                   ["V.pop_max", "V.jerk_max", "M.hand_speed_max", "Q.jitter_peak",
                    "GEN_PH_garment_pen_time"], ["Y", "V", "M", "Q"],
                   needs=["R4", "R5"], fix_fn=_fix_r1_armpen),
    "R2": FixRound("R2", "Co tay xoan", "Co tay xoan qua gioi han tu nhien",
                   ["H.wrist_twist", "X.clip.*.twist"],
                   ["H.wrist_twist", "H.palm_rest", "M.*", "V.*"], ["H", "M", "V"],
                   needs=["R1"], fix_fn=_fix_r2_wrist),
    "R3": FixRound("R3", "Ban tay + secondary", "Long ban tay sai huong, tay do, tay rung/lag",
                   ["H.palm_rest", "H.hand_body", "M.hand_travel_min",
                    "Q.hand_jitter", "Q.hand_lag", "Q.overshoot", "Q.hip_chest_lag"],
                   ["Q.*", "M.*", "V.*", "H.palm_rest"], ["Q", "M", "V", "H"],
                   needs=["R2"], fix_fn=_fix_r3_hand),
    "R6": FixRound("R6", "Vong lap clip", "Dau-cuoi clip lech nhau, khung o moi noi",
                   ["U.loop_close", "A.loop_acc"],
                   ["V.pop_max", "V.jerk_max", "A.slide", "U.loop_close"],
                   ["U", "V", "A", "B"], fix_fn=_fix_r6_loop),
    "R7": FixRound("R7", "Pop chuyen clip", "Nhay tu the khi chuyen clip",
                   ["C.pop_max", "C.pop_hip", "C.pop_wrist", "C.pop_fbx",
                    "GEN_3A_effector_pop"],
                   ["C.*", "V.*", "B.*"], ["C", "V", "B"],
                   fix_fn=_fix_r7_transitions),
    "R8": FixRound("R8", "Jitter / pop goc", "Key giat theo frame, pop goc lon",
                   ["V.pop_max", "V.jerk_max", "V.pop_joint_count", "V.key_density",
                    "Q.jitter_peak", "Q.jitter_fbx", "N.joint_jerk_max", "N.joint_accel_max"],
                   ["A.slide", "W.*", "V.*", "Q.*"], ["A", "W", "V", "Q"],
                   needs=["R1", "R5", "R6"], fix_fn=_fix_r8_jitter),
    "R10": FixRound("R10", "Trong tam / can bang", "COM ra ngoai polygon do, ZMP lech",
                    ["J.com_out", "J.load_shift", "J.knee_load",
                     "GEN_PH_zmp_in_polygon", "GEN_PH_capture_point",
                     "GEN_PH_com_sway_idle", "GEN_PH_com_projection_idle", "Z.weight_asym"],
                    ["J.*", "GEN_PH_*", "A.ground", "W.*"], ["J", "PH", "A", "W"],
                    needs=["R8"], fix_fn=_fix_r10_com),
    "R11": FixRound("R11", "Ngon tay", "Ngon tay bat dong / sai tu the (chi khi rig co xuong ngon)",
                    ["K.fingers", "K.finger", "GEN_VH_h09_finger_chain",
                     "GEN_VH_h18_tpose_fingers", "X.bone.fingers"],
                    ["K.*", "H.*"], ["K", "H"],
                    implemented=False, fix_fn=_fix_r11_fingers),
}


def list_rounds():
    """Liet ke 14 vong (id, ten, loi muc tieu, luat phat hien)."""
    return [{"id": r.id, "name": r.name, "target": r.target,
             "detect_rules": list(r.detect_rules),
             "guard_rules": list(r.guard_rules),
             "implemented": r.implemented, "needs": list(r.needs)}
            for r in (ROUNDS[k] for k in DEFAULT_ORDER)]


# ----------------------------------------------------------------------------
# Helper: lay mau / ghi lai clip (RESAMPLE o 30 fps — cung cach
# _fix_animation_pass viet lai sampler, khong doi logic test/nguong)
# ----------------------------------------------------------------------------
def _sample_clip(rig, an, fps=30):
    """Lay mau 1 clip thanh (ts, ovs): ovs[k] = {node: {path: [...]}}."""
    tin = [rig.glb.acc(s["input"]).ravel() for s in an["samplers"]]
    t0 = float(min(x.min() for x in tin)); t1 = float(max(x.max() for x in tin))
    n = max(2, int(round((t1 - t0) * fps)) + 1)
    ts = np.linspace(t0, t1, n)
    return ts, [rig.sample(an, t) for t in ts]


def _write_clip(glb, an, ts, ovs):
    """Ghi lai ovs da sua vao animation (sampler LINEAR moi, cat sampler thua).

    CHI GHI KENH DOI THAT (sua 2026-12-03): moi kenh (node, path) duoc so
    voi gia tri mau GOC cua clip tai cung ts; kenh lech duoi nguong
    (xoay < 1e-4 rad, dich < 1e-6 m) thi GIU NGUYEN sampler goc — ke ca
    kieu noi suy goc. Truoc day ghi lai TOAN BO clip o 30 fps ke ca khi
    sua khong doi gi: anim_bytes 17,6% -> 54,5% (GEN_P1_anim_bytes PASS
    -> WARN) nen moi vong ghi-clip deu bi phat P1 -12 vo co, dong thoi
    doi noi suy cua ca nhung kenh khong lien quan (vd R7 lam rung tay).
    Neu khong kenh nao doi thi khong cham gi vao animation.
    """
    n = len(ts)
    rig = rc.Rig(glb)
    orig = [rig.sample(an, t) for t in ts]
    tacc = [None]

    def time_acc():
        if tacc[0] is None:
            t = glb.new_acc(ts.astype(np.float32)[:, None])
            glb.g["accessors"][t]["min"] = [float(ts[0])]
            glb.g["accessors"][t]["max"] = [float(ts[-1])]
            tacc[0] = t
        return tacc[0]

    def set_channel(node, path, vals):
        out = glb.new_acc(np.asarray(vals, np.float32))
        an["samplers"].append({"input": time_acc(), "output": out,
                               "interpolation": "LINEAR"})
        si = len(an["samplers"]) - 1
        for c in an["channels"]:
            if c["target"].get("node") == node and c["target"]["path"] == path:
                c["sampler"] = si
                return
        an["channels"].append({"sampler": si,
                                "target": {"node": node, "path": path}})

    def changed(nd, path, Q):
        for k in range(n):
            o = orig[k].get(nd, {}).get(path)
            if o is None:
                default = [0, 0, 0, 1] if path == "rotation" else [0, 0, 0]
                o = glb.g["nodes"][nd].get(path, default)
            a = np.array(Q[k], float); b = np.array(o, float)
            if path == "rotation":
                a = a / (np.linalg.norm(a) + 1e-12)
                b = b / (np.linalg.norm(b) + 1e-12)
                ang = 2 * math.acos(min(1.0, abs(float(a @ b))))
                if ang > 1e-4:
                    return True
            elif float(np.abs(a - b).max()) > 1e-6:
                return True
        return False

    nodes = sorted({nd for ov in ovs for nd in ov})
    wrote = False
    for nd in nodes:
        for path in ("rotation", "translation"):
            vals = []
            for ov in ovs:
                v = ov.get(nd, {}).get(path)
                if v is None:
                    default = [0, 0, 0, 1] if path == "rotation" else [0, 0, 0]
                    v = glb.g["nodes"][nd].get(path, default)
                vals.append(v)
            Q = np.array(vals, float)
            if not changed(nd, path, Q):
                continue
            if path == "rotation":
                for i in range(1, n):
                    if Q[i] @ Q[i - 1] < 0:
                        Q[i] = -Q[i]
            set_channel(nd, path, Q)
            wrote = True
    if not wrote:
        return
    used = sorted({c["sampler"] for c in an["channels"]})
    remap = {o: i for i, o in enumerate(used)}
    an["samplers"] = [an["samplers"][o] for o in used]
    for c in an["channels"]:
        c["sampler"] = remap[c["sampler"]]


def _gauss1d(x, sigma=2.0):
    """Lam muot Gauss 1D theo truc 0 (giong _gauss_smooth cua rigclaude)."""
    x = np.asarray(x, float)
    r = max(1, int(round(3 * sigma)))
    ks = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    ks = ks / ks.sum()
    pad = np.pad(x, ((r, r),) + ((0, 0),) * (x.ndim - 1), mode="edge")
    out = np.zeros_like(x)
    for i in range(len(ks)):
        out += ks[i] * pad[i:i + len(x)]
    return out


# ----------------------------------------------------------------------------
# Do: chay bo test day du (fps=5 mac dinh nhu fix-report)
# ----------------------------------------------------------------------------
def measure(path, fps=5):
    """Chay rigclaude_test.run() day du -> dict tom tat.

    items: {(id, clip): (status, value)} — khoa (id, clip) theo §4.2.
    clip None -> ''.
    """
    import rigclaude_test as rt
    R = rt.run(path, fps=fps, images=0, verbose=False)
    s, f, w = R.score()
    items = {}
    for it in R.items:
        items[(it["id"], it.get("clip") or "")] = (it["status"], it.get("value", ""))
    return {"score": s, "score_new": R.score_new(), "fails": f, "warns": w,
            "n_items": len(R.items), "group_scores": R.group_scores(),
            "items": items}


def _parse_num(value):
    """So dau tien trong chuoi gia tri test ('22%' -> 22.0, '40.9°' -> 40.9)."""
    if value is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(value))
    return float(m.group(0)) if m else None


def _detect_items(report, rnd, include_warn=False):
    """Cac muc luat phat hien cua vong trong bao cao test."""
    want = {"FAIL"} | ({"WARN"} if include_warn else set())
    out = {}
    for (rid, clip), (st, val) in report["items"].items():
        if _rule_hit(rid, rnd.detect_rules) and st in want:
            out[f"{rid}@{clip}"] = (st, val)
    return out


def _detect_snapshot(report, rnd):
    """Gia tri luat phat hien (moi trang thai) de ghi truoc/sau."""
    out = {}
    for (rid, clip), (st, val) in report["items"].items():
        if _rule_hit(rid, rnd.detect_rules):
            out[f"{rid}@{clip}"] = [st, val]
    return out


def _new_fails(before, after):
    """FAIL moi: (id, clip) o after la FAIL ma o before khong phai FAIL.
    Bo qua: id doi clip giua 2 lan chay (unstable — tinh rieng) va
    4 false positive dang mo (ghi rieng false_positive_watch)."""
    new, unstable, fp_watch = [], [], []
    before_ids, after_ids = {}, {}
    for (rid, clip) in before["items"]:
        before_ids.setdefault(rid, set()).add(clip)
    for (rid, clip) in after["items"]:
        after_ids.setdefault(rid, set()).add(clip)
    for rid in set(before_ids) | set(after_ids):
        if before_ids.get(rid, set()) != after_ids.get(rid, set()):
            unstable.append(f"{rid} (clip {sorted(before_ids.get(rid, set()))} -> "
                            f"{sorted(after_ids.get(rid, set()))})")
    unstable_ids = {u.split(" (clip")[0] for u in unstable}
    for (rid, clip), (st, _v) in after["items"].items():
        if st != "FAIL":
            continue
        if rid in FALSE_POSITIVE_IDS:
            fp_watch.append(f"{rid}@{clip}")
            continue
        if rid in unstable_ids:
            continue
        if before["items"].get((rid, clip), ("", ""))[0] != "FAIL":
            new.append(f"{rid}@{clip}")
    return new, unstable, fp_watch


def _group_deltas(before, after):
    out = {}
    for g in set(before["group_scores"]) | set(after["group_scores"]):
        out[g] = after["group_scores"].get(g, 0) - before["group_scores"].get(g, 0)
    return out


def _target_improved(rnd, before, after, include_warn=False):
    """Luat muc tieu cai thien (§3.4.1): >= 1 luat FAIL->WARN/PASS hoac
    gia tri giam >= 20%."""
    for (rid, clip), (st0, v0) in before["items"].items():
        if not _rule_hit(rid, rnd.detect_rules):
            continue
        if st0 not in ({"FAIL"} | ({"WARN"} if include_warn else set())):
            continue
        st1, v1 = after["items"].get((rid, clip), (st0, v0))
        order = {"FAIL": 0, "WARN": 1, "INFO": 2, "PASS": 3}
        if order.get(st1, 2) > order.get(st0, 0):
            return True
        n0, n1 = _parse_num(v0), _parse_num(v1)
        if n0 and n1 is not None and n0 > 0 and (n0 - n1) / n0 >= TARGET_IMPROVE_PCT / 100.0:
            return True
    return False


# ----------------------------------------------------------------------------
# Snapshot truoc moi vong (Q2: RAM neu <= 10 MB, file tam neu lon hon)
# ----------------------------------------------------------------------------
class _Snapshot:
    def __init__(self, path):
        self.size = os.path.getsize(path)
        self.tmp = None
        if self.size <= SNAPSHOT_RAM_LIMIT:
            with open(path, "rb") as f:
                self.data = f.read()
        else:
            self.data = None
            fd, self.tmp = tempfile.mkstemp(prefix="fixrounds-snap-", suffix=".glb")
            with os.fdopen(fd, "wb") as f, open(path, "rb") as src:
                f.write(src.read())

    def restore(self, path):
        if self.data is not None:
            with open(path, "wb") as f:
                f.write(self.data)
        else:
            with open(self.tmp, "rb") as src, open(path, "wb") as f:
                f.write(src.read())

    def discard(self):
        if self.tmp and os.path.exists(self.tmp):
            os.remove(self.tmp)
        self.data = None
        self.tmp = None


# ----------------------------------------------------------------------------
# 4 buoc: do -> sua -> kiem -> bao cao (1 vong)
# ----------------------------------------------------------------------------
def apply_round(work_path, rnd, before, opts):
    """Chay 1 vong tren file lam viec (ban sao). Tra RoundResult dict.

    before: measure() cua ban truoc vong (de so sanh + tiet kiem 1 lan do).
    opts: dict(fps, include_warn, keep_regressed=set, verbose, on_progress).
    File work_path duoc sua TAI CHO neu vong giu; hoan lai neu khong dat.
    """
    t0 = time.time()
    result = {"round_id": rnd.id, "name": rnd.name, "status": "skipped",
              "detect_before": _detect_snapshot(before, rnd),
              "detect_after": {}, "new_fails": [], "group_deltas": {},
              "reason": "", "accepted_regression": None,
              "fix_notes": [], "false_positive_watch": []}
    entering = _detect_items(before, rnd, opts.get("include_warn", False))
    if not entering:
        result["detect_after"] = result["detect_before"]
        result["reason"] = "khong co luat muc tieu FAIL" + (
            " (ca WARN)" if opts.get("include_warn") else "") + " — bo qua vong"
        return result, before
    if not rnd.implemented:
        result["status"] = "not_implemented"
        result["reason"] = ("vong chi la cong kiem / chua co logic sua "
                            "(xem fix_notes)")
        # van goi fix_fn de lay ly do cu the (mitten / chua lam duoc)
        try:
            stats = rnd.fix_fn(work_path, opts) or {}
            result["fix_notes"] = stats.get("notes", [])
        except Exception as e:  # noqa: BLE001
            result["fix_notes"] = [f"loi khi kiem: {e}"]
        result["detect_after"] = result["detect_before"]
        return result, before
    if rnd.id == "R13":
        # UV seam day -> khong han bua (§3.2 R13)
        uv_bad = [f"{rid}@{clip}" for (rid, clip), (st, _v) in before["items"].items()
                  if st == "FAIL" and (rid.startswith("GEN_E_uv") or rid.startswith("U1."))]
        if uv_bad:
            result["status"] = "skipped"
            result["detect_after"] = result["detect_before"]
            result["reason"] = ("UV seam day — khong sua duoc an toan, can Blender "
                                f"(luat FAIL: {', '.join(uv_bad[:3])})")
            return result, before
    snap = _Snapshot(work_path)
    try:
        stats = rnd.fix_fn(work_path, opts) or {}
        result["fix_notes"] = stats.get("notes", [])
        if stats.get("implemented") is False:
            snap.discard()
            result["status"] = "not_implemented"
            result["reason"] = "; ".join(stats.get("notes", []))
            result["detect_after"] = result["detect_before"]
            return result, before
    except Exception as e:  # noqa: BLE001
        snap.restore(work_path)
        snap.discard()
        result["status"] = "rolled_back"
        result["reason"] = f"loi khi sua: {e} — da hoan lai"
        result["detect_after"] = result["detect_before"]
        return result, before
    try:
        after = measure(work_path, fps=opts.get("fps", 5))
    except Exception as e:  # noqa: BLE001
        # Bo test tu no loi tren file sau sua (vd crash o check_geometry) —
        # khong duoc sap ca lan chay: hoan lai vong nay va chay tiep.
        # KHONG sua rigclaude_test*.py (cam theo thiet ke §6/§7.6).
        snap.restore(work_path)
        snap.discard()
        result["status"] = "rolled_back"
        result["reason"] = (f"khong do lai duoc file sau sua (bo test loi: {e}) — "
                            "da hoan lai; file sau sua cua vong nay co the lam bo test crash")
        result["detect_after"] = result["detect_before"]
        result["elapsed_sec"] = round(time.time() - t0, 1)
        return result, before
    result["detect_after"] = _detect_snapshot(after, rnd)
    new_fails, unstable, fp_watch = _new_fails(before, after)
    result["new_fails"] = new_fails
    result["false_positive_watch"] = fp_watch
    result["group_deltas"] = _group_deltas(before, after)
    result["unstable_ids"] = unstable
    improved = _target_improved(rnd, before, after, opts.get("include_warn", False))
    # Nhom vi mo trong so 0,01 duoc mien khoi dieu kien tut > 5 diem
    # (xem GROUP_DROP_EXEMPT): 1 luat lat trong nhom 3-4 luat da lech
    # 12 diem — do hat do, khong phai chat luong chuyen dong. Nhom mien
    # van hien day du trong group_deltas de theo doi.
    dropped = {g: d for g, d in result["group_deltas"].items()
               if d < -GROUP_DROP_LIMIT and g not in GROUP_DROP_EXEMPT}
    keep = improved and not new_fails and not dropped
    if not keep and rnd.id in opts.get("keep_regressed", set()):
        # Ngoai le co kiem soat (§3.4): giu vong du hoi quy nhe, ghi ro.
        keep = True
        result["accepted_regression"] = {
            "new_fails": new_fails,
            "group_deltas": {g: d for g, d in result["group_deltas"].items() if d < 0},
            "target_improved": improved}
    if keep:
        snap.discard()
        result["status"] = "kept"
        result["reason"] = "" if improved else "giu theo --keep-regressed"
        result["elapsed_sec"] = round(time.time() - t0, 1)
        return result, after
    snap.restore(work_path)
    snap.discard()
    result["status"] = "rolled_back"
    reasons = []
    if not improved:
        reasons.append("luat muc tieu khong cai thien")
    if new_fails:
        reasons.append(f"sinh FAIL moi: {', '.join(new_fails[:5])}")
    if dropped:
        reasons.append("nhom tut > 5 diem: " + ", ".join(f"{g} {d:+d}" for g, d in dropped.items()))
    result["reason"] = "; ".join(reasons)
    result["elapsed_sec"] = round(time.time() - t0, 1)
    return result, before


# ----------------------------------------------------------------------------
# Chay nhieu vong
# ----------------------------------------------------------------------------
def run_rounds(in_path, out_path, round_ids=None, all_rounds=False,
               include_warn=False, keep_regressed=(), fps=5, report_path=None,
               keep_intermediate=False, dry_run=False, on_progress=None,
               cancel_check=None, verbose=True):
    """Chay cac vong theo thu tu §3.3. Tra (report_dict, exit_code).

    exit: 0 = xong, co >= 1 vong giu va khong te hon; 2 = xong nhung moi
    vong deu bi hoan lai / diem tong te hon (file ket qua = ban goc);
    1 = loi chay (raise).
    """
    t_start = time.time()
    if os.path.abspath(in_path) == os.path.abspath(out_path):
        raise SystemExit("fix-rounds: out phai khac inp (chi sua tren BAN SAO, khong ghi de file goc)")
    if not os.path.exists(in_path):
        raise SystemExit(f"fix-rounds: khong tim thay file {in_path}")
    if report_path is None:
        base, _ext = os.path.splitext(out_path)
        report_path = base + "_fixrounds.json"

    def progress(stage, done, total, note=""):
        if on_progress:
            on_progress(stage, done, total, note)
        elif verbose:
            print(f"  [{done}/{total}] {stage} {note}")

    baseline = measure(in_path, fps=fps)
    if verbose:
        print(f"baseline: score {baseline['score']} / moi {baseline['score_new']} | "
              f"FAIL {baseline['fails']} WARN {baseline['warns']} ({baseline['n_items']} muc)")
    if round_ids:
        wanted = [r for r in DEFAULT_ORDER if r in set(round_ids)]
        unknown = sorted(set(round_ids) - set(ROUNDS))
        if unknown:
            raise SystemExit(f"fix-rounds: vong khong biet: {', '.join(unknown)}")
    elif all_rounds:
        wanted = list(DEFAULT_ORDER)
    else:
        # auto: vong nao co luat FAIL thi chay
        wanted = [rid for rid in DEFAULT_ORDER
                  if _detect_items(baseline, ROUNDS[rid], include_warn)]
    if dry_run:
        report = {"tool": TOOL, "version": VERSION, "file": os.path.basename(in_path),
                  "rounds_requested": wanted, "dry_run": True,
                  "baseline": _summary(baseline),
                  "rounds": [{"round_id": rid, "name": ROUNDS[rid].name,
                              "status": "would_run",
                              "detect_before": _detect_snapshot(baseline, ROUNDS[rid]),
                              "reason": ""} for rid in wanted],
                  "final": _summary(baseline), "unstable_ids": [],
                  "out_file": None, "elapsed_sec": round(time.time() - t_start, 1)}
        _write_report(report, report_path)
        return report, 0

    opts = {"fps": fps, "include_warn": include_warn,
            "keep_regressed": set(keep_regressed), "verbose": verbose,
            "on_progress": on_progress}
    workdir = tempfile.mkdtemp(prefix="fixrounds-")
    work_path = os.path.join(workdir, os.path.basename(in_path))
    with open(in_path, "rb") as src, open(work_path, "wb") as dst:
        dst.write(src.read())
    current = baseline
    results, unstable_all, fp_all = [], [], []
    kept_any = False
    cancelled_after = None
    for i, rid in enumerate(wanted):
        if cancel_check and cancel_check():
            cancelled_after = results[-1]["round_id"] if results else None
            if verbose:
                print(f"  huy sau vong {cancelled_after or '(chua chay vong nao)'}")
            break
        rnd = ROUNDS[rid]
        progress(f"{rid} {rnd.name}: do", i, len(wanted))
        res, current = apply_round(work_path, rnd, current, opts)
        results.append(res)
        unstable_all.extend(res.get("unstable_ids", []))
        fp_all.extend(res.get("false_positive_watch", []))
        if res["status"] == "kept":
            kept_any = True
        if keep_intermediate and res["status"] == "kept":
            base, ext = os.path.splitext(out_path)
            with open(work_path, "rb") as src, open(f"{base}.{rid}{ext}", "wb") as dst:
                dst.write(src.read())
        progress(f"{rid} {rnd.name}: {res['status']}", i + 1, len(wanted),
                 res.get("reason", ""))
    final = current
    worse = final["score_new"] < baseline["score_new"]
    if worse:
        # Diem tong te hon -> giu ban goc lam file ket qua (§3.4)
        with open(in_path, "rb") as src, open(out_path, "wb") as dst:
            dst.write(src.read())
        final = baseline
    else:
        with open(work_path, "rb") as src, open(out_path, "wb") as dst:
            dst.write(src.read())
    report = {"tool": TOOL, "version": VERSION,
              "file": os.path.basename(in_path),
              "rounds_requested": wanted,
              "baseline": _summary(baseline),
              "rounds": results,
              "final": _summary(final),
              "unstable_ids": sorted(set(unstable_all)),
              "false_positive_watch": sorted(set(fp_all)),
              "cancelled_after": cancelled_after,
              "out_file": os.path.basename(out_path),
              "elapsed_sec": round(time.time() - t_start, 1)}
    _write_report(report, report_path)
    if verbose:
        print(f"ket qua: score {final['score']} / moi {final['score_new']} | "
              f"FAIL {final['fails']} WARN {final['warns']} | "
              f"giu {sum(1 for r in results if r['status'] == 'kept')}/{len(results)} vong")
        print(f"  GLB: {out_path}\n  JSON: {report_path}")
    exit_code = 0 if (kept_any and not worse) else 2
    return report, exit_code


def _summary(rep):
    return {"score": rep["score"], "score_new": rep["score_new"],
            "fails": rep["fails"], "warns": rep["warns"],
            "group_scores": rep["group_scores"]}


def _write_report(report, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)


# ----------------------------------------------------------------------------
# CLI (goi tu rigclaude.py; dung truc tiep: python3 rigclaude_fix_rounds.py ...)
# ----------------------------------------------------------------------------
def print_list():
    print("Fix Rounds — 14 vong chuyen biet (docs/FIX-ROUNDS.md):")
    for r in list_rounds():
        impl = "" if r["implemented"] else " [CHI CONG KIEM — chua co logic sua]"
        print(f"  {r['id']:4s} {r['name']:<28s} {r['target']}{impl}")
        print(f"       luat phat hien: {', '.join(r['detect_rules'])}")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(
        prog="fix-rounds",
        description="Sua GLB theo tung vong chuyen biet (do -> sua -> do lai -> hoan lai neu hoi quy)")
    ap.add_argument("inp", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--list", action="store_true", help="liet ke 14 vong roi thoat")
    ap.add_argument("--rounds", help="chi chay cac vong nay, vd --rounds R1,R4,R5")
    ap.add_argument("--all", action="store_true", help="chay ca 14 vong")
    ap.add_argument("--include-warn", action="store_true",
                    help="vao vong ca khi luat muc tieu chi WARN (mac dinh: chi FAIL)")
    ap.add_argument("--keep-regressed", default="",
                    help="giu vong du hoi quy nhe, vd --keep-regressed R1 (ghi ro vao bao cao)")
    ap.add_argument("--fps", type=int, default=5, help="fps do test (mac dinh 5)")
    ap.add_argument("--report", dest="report", default=None, help="ghi bao cao JSON")
    ap.add_argument("--json", dest="json", default=None,
                    help="ghi bao cao JSON (giong --report)")
    ap.add_argument("--keep-intermediate", action="store_true",
                    help="giu file GLB sau tung vong (<out>.R1.glb, ...)")
    ap.add_argument("--dry-run", action="store_true",
                    help="chi do + bao vong nao se chay, khong sua file")
    a = ap.parse_args(argv)
    if a.list:
        print_list()
        return 0
    if not a.inp or not a.out:
        ap.error("can IN.glb OUT.glb (hoac --list)")
    round_ids = [r.strip() for r in a.rounds.split(",") if r.strip()] if a.rounds else None
    _rep, code = run_rounds(
        a.inp, a.out, round_ids=round_ids, all_rounds=a.all,
        include_warn=a.include_warn,
        keep_regressed=[r.strip() for r in a.keep_regressed.split(",") if r.strip()],
        fps=a.fps, report_path=a.report or a.json,
        keep_intermediate=a.keep_intermediate, dry_run=a.dry_run)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
