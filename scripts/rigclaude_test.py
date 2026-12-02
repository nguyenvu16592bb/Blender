#!/usr/bin/env python3
# BAN PATCHED (ban chinh trong repo) — sua PASS gia khi thieu Pillow/matplotlib:
# P.texmem/P.npot bao INFO 'bo qua' thay vi PASS 0 MB; thieu matplotlib thi WARN
# thay vi mat lang anh minh hoa. Chi tiet: docs/RIGCLAUDE-TEST-GUIDE.md.
"""
rigclaude_test.py — bộ test mở rộng cho nhân vật đã rig (GLB) + Auto Test Pro Gen (APG).

Kiểm tra 21 nhóm, mỗi mục trả PASS / WARN / FAIL / INFO kèm số đo:
  S  Cấu trúc glTF   (mô phỏng các mã lỗi của Khronos glTF-Validator)
  G  Hình học        (tam giác suy biến, non-manifold, lỗ hở, lật mặt, normal, UV, tỉ lệ, gốc toạ độ)
  R  Rig / skin      (vai trò xương humanoid, đối xứng L/R, weight, seam, gán nhầm, bind pose)
  A  Animation       (khe seam, kéo giãn, lật tam giác, xuyên đất, trượt chân, gối/khuỷu gập ngược,
                      tay/chân xuyên thân, giật (pop), xương co giãn, quaternion, loop, trôi gốc)
  P  Hiệu năng       (dung lượng, tam giác, draw call, bộ nhớ texture, số xương)
  T  Vết rách/khe hở (raycast thật qua khe nách, khe chân; tấm che apron + mật độ texel UV của nó)
  H  Tay/chân        (xoắn cổ tay, khuỷu/gối, tay xuyên thân, lòng bàn tay lúc nghỉ, mắt cá lúc Walk)
  F  FBX             (chỉ khi input là .fbx hoặc --fbx: magic, version, xương, action, weight, tên xương)
  X  Auto Test Pro Gen (ca test TỰ SINH: theo từng xương × từng clip × từng vùng mesh;
                      mỗi ca có ngưỡng + số đo thật, không gộp chung)
  L  Chân (gối/cổ chân/bàn chân, đối xứng 2 chân, sải chân, trượt từng bên)
  W  Dáng đi/chuyển động (trượt lúc đi/chạy, chạm đất, nhịp, sải chân, hông bob)
  D  Biến dạng chi dưới (vặn/xoắn cẳng chân, kéo giãn xương chân, chân xuyên thân)
  M  Tay (tay đơ cứng, cổ tay, biên độ khuỷu/vai, tốc độ tay)
  V  Interpolation/giật (pop/jerk góc từng frame, mật độ key)
  C  Chuyển clip (pop khi đổi clip: khớp, cổ tay, hông)
  U  Position/đơn vị (Hips lệch đơn vị ×100, lật ngược, trôi root, loop không khép)
  Q  Secondary motion (jitter cấp frame, overshoot sau khi vai dừng, trễ tay–vai/hông–ngực)
  K  Retarget readiness (phủ xương chuẩn Mixamo/CMU, vai trò lõi, cặp L/R, ngón tay)
  Y  Tay xuyên thân khi xoay/đá (mật độ đỉnh thân quanh cổ tay, tỉ lệ frame, cẳng tay)
  Z  Biến dạng chân trái (đối chiếu L/R: gối/cổ chân, nhấc/trượt, weight, dài xương)
  E  Mesh (đỉnh trùng/mặt trùng/non-manifold/lỗ hở/winding/tự cắt/UV/aspect/texel)

  python rigclaude_test.py boss.glb [khac.glb ...] [--html report.html] [--json report.json] [--fps 15]
  python rigclaude_test.py boss.glb --type monster --baseline cu.json --fbx boss.fbx

Chẩn đoán: mọi mục FAIL/WARN đều kèm trường `diagnosis` (nguyên nhân + lệnh sửa + mức ưu tiên),
rule-based theo số đo, KHÔNG gọi API AI. Xem DIAG_RULES / BOSS_RULES bên dưới.
Điểm: `score` (cũ, chỉ S/G/R/A/P — giữ nguyên để so sánh với baseline) và `score_new`
(trung bình có trọng số theo nhóm, xem GROUP_WEIGHTS). Cần rigclaude.py nằm cùng thư mục.
matplotlib (tuỳ chọn) để chèn ảnh frame lỗi nặng nhất.
"""
import argparse, base64, io, json, math, os, re, struct, sys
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

# ----------------------------------------------------------------------------
# Ngưỡng theo loại nhân vật (--type). monster nới strain/flip/xuyên thân/gập ngược ×1.5
# và biên độ khớp (ROM) ×1.2; quadruped giữ ngưỡng biped nhưng nhóm H tách chân trước/sau.
# ----------------------------------------------------------------------------
TYPE_MULT = {
    'biped':     dict(strain=1.0, flip=1.0, pen=1.0, hyper=1.0, rom=1.0),
    'monster':   dict(strain=1.5, flip=1.5, pen=1.5, hyper=1.5, rom=1.2),
    'quadruped': dict(strain=1.0, flip=1.0, pen=1.0, hyper=1.0, rom=1.0),
}
TYPE_TABLE = ("biped: strain/flip/pen/hyper ×1.0, ROM ×1.0 (mặc định) | "
              "monster: strain/flip/pen/hyper ×1.5, ROM ×1.2 (quái vật to, khớp thô được phép giãn/lật hơn) | "
              "quadruped: ngưỡng như biped, nhóm H tách fore (chân trước = tay) / hind (chân sau)")


def scaled_thresholds(ctype):
    """Bản sao TH đã nhân hệ số theo loại nhân vật + ROM đã nhân hệ số."""
    m = TYPE_MULT[ctype]
    th = dict(TH)
    for k in ('strain_area', 'flip_area'):
        th[k + '_warn'] *= m['strain' if k == 'strain_area' else 'flip']
        th[k + '_fail'] *= m['strain' if k == 'strain_area' else 'flip']
    th['pen_warn'] *= m['pen']; th['pen_fail'] *= m['pen']
    th['hyper_warn'] *= m['hyper']; th['hyper_fail'] *= m['hyper']
    rom = {k: v * m['rom'] for k, v in ROM.items()}
    return th, rom


# Trọng số nhóm cho ĐIỂM MỚI (score_new): trung bình có trọng số của điểm từng nhóm
# (mỗi nhóm tính bằng công thức cũ). Khi nhóm F áp dụng (input .fbx / --fbx), F lấy 0.08
# và các nhóm còn lại nhân 0.92 để tổng vẫn = 1. Nhóm không có mục scored thì trọng số
# của nó được chia đều cho các nhóm còn lại.
GROUP_WEIGHTS = {'S': 0.09, 'G': 0.09, 'R': 0.09, 'A': 0.10, 'P': 0.04, 'T': 0.05, 'H': 0.05, 'X': 0.05,
                 'L': 0.05, 'W': 0.04, 'D': 0.04, 'M': 0.05, 'V': 0.03, 'C': 0.03,
                 'U': 0.06, 'Q': 0.04, 'K': 0.04, 'Y': 0.02, 'Z': 0.02, 'E': 0.02}
F_WEIGHT = 0.08
LEGACY_GROUPS = 'SGRAP'
ALL_GROUPS = 'SGRAPTHFXLWDMVCUQKYZE'

# Ngưỡng nhóm T (vết rách/khe hở) — đo bằng raycast 20 tia/vùng, xem check_tears().
# T.seam_armpit: số tia xuyên khe nách (tư thế nghỉ, mỗi bên 20 tia). Vòng v2 đo: file gốc
#   Attack_Punch 15/20, Attack_Slash 15/20 tia xuyên; sau vá gusset: Punch 12/6, Slash 5/8.
# T.seam_legs: số tia xuyên khe giữa 2 chân (mặt trước, 21 tia: 7 tia × 3 mức y=0,12/0,16/0,20 m).
# T.apron_cover: tỉ lệ tia khe chân bị tấm che chặn lại. T.apron_texel: cạnh texel của tấm che
#   (sqrt(diện tích UV × W×H texture)); v4_opt mờ vì chỉ 41×41 texel cho tấm 0,18×0,30 m.
TH_T = dict(armpit_warn=5, armpit_fail=10, armpit_mid_warn=10, armpit_mid_fail=15,
            legs_warn=14, legs_fail=18, apron_cover_warn=0.80, apron_cover_fail=0.50,
            apron_texel_warn=100, apron_texel_fail=50)
# Ngưỡng nhóm H (tay/chân). Mắt cá Walk về 0,055 m cả 2 chân (chuẩn v2).
# Lòng bàn tay: đo bằng trục X local của xương Hand (hiệu chỉnh theo bên: trục này
# hướng vào trong thân nhất trên boss1 — trục Z cho 81,46° cả 2 tay nên không dùng);
# lúc nghỉ boss1 đo được 29,7° nên ngưỡng hiệu chuẩn WARN 35° / FAIL 60°. Số 1,28°/0,51°
# của vòng v2 đo bằng phương pháp khác trong Blender, không so trực tiếp được.
TH_H = dict(wrist_warn=25, wrist_fail=45, hyper_warn=10, hyper_fail=25,
            handpen_warn=0.01, handpen_fail=0.03, palm_warn=35, palm_fail=60,
            ankle_ok_lo=0.02, ankle_ok_hi=0.09, ankle_warn_hi=0.15)
LOOP_RE = re.compile(r'idle|run|walk|loop|cycle|fly|swim|jog|sprint|breath', re.I)
LOCO_RE = re.compile(r'run|walk|jog|sprint|move|strafe|crawl', re.I)


class Report:
    def __init__(self, path):
        self.path = path; self.items = []; self.clips = []; self.images = []; self.meta = {}
        self.ctype = 'biped'          # loại nhân vật (--type), dùng cho chẩn đoán + ngưỡng
        self.fbx_applies = False      # nhóm F có số đo thật (input .fbx / --fbx) hay chỉ INFO

    def add(self, cid, group, name, status, value='', detail='', clip=None):
        it = dict(id=cid, group=group, name=name, status=status, value=value, detail=detail, clip=clip)
        if status in ('FAIL', 'WARN'):
            dg = diagnose(cid, group, status, value, detail, clip, self.ctype, os.path.basename(self.path))
            if dg: it['diagnosis'] = dg
        self.items.append(it)

    def grade(self, cid, group, name, v, warn, fail, fmt='{:.3g}', detail='', clip=None, higher_bad=True):
        bad = (lambda a, b: a > b) if higher_bad else (lambda a, b: a < b)
        st = 'FAIL' if bad(v, fail) else 'WARN' if bad(v, warn) else 'PASS'
        self.add(cid, group, name, st, fmt.format(v), detail, clip)
        return st

    @staticmethod
    def _formula(items):
        """Tỉ lệ đạt: (PASS + ½·WARN) / (PASS + WARN + 2·FAIL) × 100. INFO không tính."""
        f = sum(i['status'] == 'FAIL' for i in items); w = sum(i['status'] == 'WARN' for i in items)
        p = sum(i['status'] == 'PASS' for i in items)
        return 100 * (p + 0.5 * w) / max(1, p + w + 2 * f)

    def score(self, groups=None):
        """ĐIỂM CŨ (legacy): công thức cũ trên đúng các nhóm được chọn.
        Mặc định chỉ S/G/R/A/P — GIỮ NGUYÊN để so sánh với baseline trước vòng mở rộng."""
        its = [i for i in self.items if i['group'] in (groups or LEGACY_GROUPS)]
        return round(self._formula(its)), \
            sum(i['status'] == 'FAIL' for i in its), sum(i['status'] == 'WARN' for i in its)

    def score_legacy(self):
        return self.score(LEGACY_GROUPS)

    def group_scores(self):
        out = {}
        for g in ALL_GROUPS:
            its = [i for i in self.items if i['group'] == g and i['status'] != 'INFO']
            if its: out[g] = round(self._formula(its))
        return out

    def score_new(self):
        """ĐIỂM MỚI: trung bình có trọng số của điểm từng nhóm (GROUP_WEIGHTS; F lấy 0.08
        và các nhóm khác ×0.92 khi F áp dụng). Nhóm không có mục scored thì trọng số của
        nó được chia đều cho các nhóm còn lại."""
        gs = self.group_scores()
        if not gs: return 0
        w = dict(GROUP_WEIGHTS)
        if self.fbx_applies and 'F' in gs:
            w = {k: v * (1 - F_WEIGHT) for k, v in w.items()}; w['F'] = F_WEIGHT
        tot = sum(w.get(g, 0) for g in gs)
        if tot <= 0: return 0
        return round(sum(gs[g] * w.get(g, 0) for g in gs) / tot)

    def to_json(self):
        s, f, w = self.score()
        sn = self.score_new()
        bad = [i for i in self.items if i['status'] in ('FAIL', 'WARN')]
        diag = sum(1 for i in bad if 'diagnosis' in i)
        return dict(file=os.path.basename(self.path), score=s, score_legacy=s, score_new=sn,
                    fails=f, warns=w, group_scores=self.group_scores(),
                    type=self.ctype, weights=GROUP_WEIGHTS, fbx_applies=self.fbx_applies,
                    diagnosis_rules=len(DIAG_RULES) + len(BOSS_RULES),
                    diagnosis_coverage=f'{diag}/{len(bad)}' if bad else '0/0',
                    meta=self.meta, items=self.items, clips=self.clips)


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
# CHẨN ĐOÁN (rule-based, KHÔNG gọi API AI): mỗi mục FAIL/WARN được gắn 1 bản
# chẩn đoán {rule, cause, fix, priority} vào trường `diagnosis` của JSON để
# RigPython.html đọc và hiển thị. Luật khớp theo tiền tố id dài nhất; các luật
# BOSS_* chỉ kích hoạt khi số đo vượt ngưỡng nhận diện ghi trong từng luật.
# Ưu tiên: P0 = sửa trước (vỡ hình thấy ngay / sai cấu trúc), P1 = sửa sau đó,
# P2 = sửa sau cùng (tối ưu/cosmetic). Lệnh fix dùng đúng CLI thật của rigclaude.py:
#   fix      — sửa weight/structure/animation (xem rigclaude.py main: fix/optimize/fbx/all)
#   optimize — tối ưu dung lượng/texture (--tex 2048 tăng kích thước texture)
# ----------------------------------------------------------------------------
def _num(s):
    m = re.search(r'-?\d+(?:\.\d+)?', str(s))
    return float(m.group()) if m else None


DIAG_RULES = [
    # --- S: cấu trúc glTF ---
    dict(prefix='S.ANIMATION_DUPLICATE_TARGETS', cause='Một node có 2 channel cùng path trong 1 clip (thường do xuất FBX→glTF trùng key, v2 có 924 mục). Engine chỉ lấy channel sau, animation sai.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure gộp channel trùng; rồi kiểm lại bằng rigclaude_test.py)', priority='P0 sửa trước'),
    dict(prefix='S.NODE_SKINNED_MESH_NON_ROOT', cause='Node mesh skin nằm dưới node cha có transform — transform của cha bị bỏ qua khi skin, mesh lệch khỏi skeleton.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure đưa mesh về gốc scene)', priority='P0 sửa trước'),
    dict(prefix='S.ACCESSOR_WEIGHTS_NON_NORMALIZED', cause='Tổng weight / đỉnh ≠ 1 — đỉnh phình/xẹp khi skin.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild  (chuẩn hoá lại weight)', priority='P0 sửa trước'),
    dict(prefix='S.ACCESSOR_JOINTS_INDEX', cause='Chỉ số xương trong JOINTS vượt số khớp của skin (hoặc trùng lặp) — đỉnh skin vào xương sai/không tồn tại.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild', priority='P0 sửa trước'),
    dict(prefix='S.tangent', cause='Normal map không kèm TANGENT — engine tự sinh, thường vô hại.',
         fix='Không cần sửa (INFO). Muốn hết cảnh báo: xuất lại từ Blender với Export Tangents bật.', priority='P2 sửa sau cùng'),
    dict(prefix='S.ext', cause='Extension glTF lạ, engine đích có thể không đọc được.',
         fix='Xuất lại không dùng extension đó, hoặc kiểm engine đích có hỗ trợ không.', priority='P2 sửa sau cùng'),
    dict(prefix='S.', cause='Lỗi cấu trúc glTF theo luật glTF-Validator (buffer/accessor/index/skin/animation).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_structure); nếu còn lỗi, xuất lại file từ Blender.', priority='P0 sửa trước'),
    # --- G: hình học ---
    dict(prefix='G.holes', cause='Mesh có lỗ hở (vòng cạnh biên) — nhìn xuyên vào trong ở góc khuất.',
         fix='Đóng lỗ trong Blender (Edit Mode > Select > Select Loops > Select Boundary Loop > Fill), rồi xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='G.normals', cause='Normal đỉnh ngược hướng mặt — vùng đó tối/sáng sai, có thể do lật mặt.',
         fix='Blender: Edit Mode > Mesh > Normals > Recalculate Outside (Shift+N).', priority='P1 sửa sau đó'),
    dict(prefix='G.winding', cause='Chiều mặt (winding) không nhất quán — một mặt bị lật, nhìn từ ngoài sẽ trong suốt.',
         fix='Blender: Recalculate Normals (Shift+N); mặt nào vẫn lật thì Flip Normals tay.', priority='P1 sửa sau đó'),
    dict(prefix='G.uv_zero', cause='Tam giác có UV diện tích 0 — texture bị kéo thành vệt ở vùng đó.',
         fix='Blender UV Editor: unwrap lại vùng đó (Smart UV Project hoặc Unwrap), tránh đảo UV chồng lên 1 điểm.', priority='P1 sửa sau đó'),
    dict(prefix='G.texel', cause='Mật độ texel không đều — vùng nét gấp 10 lần vùng khác, nhìn chỗ mờ chỗ nét.',
         fix='Blender UV Editor: cân lại tỉ lệ các đảo UV (Average Islands Scale), rồi Pack Islands.', priority='P2 sửa sau cùng'),
    dict(prefix='G.scale', cause='Chiều cao ngoài 0,3–10 m — thường sai đơn vị (cm/inch) khi xuất.',
         fix='Xuất lại với đơn vị mét (Blender Scene Unit = Metric, Scale 1.0).', priority='P1 sửa sau đó'),
    dict(prefix='G.origin', cause='Gốc toạ độ không ở dưới chân/giữa thân — nhân vật lơ lửng hoặc lệch khi đặt xuống đất.',
         fix='Blender: đặt gốc về (0,0,0) dưới chân (Object > Set Origin > Origin to 3D Cursor ở mặt đất).', priority='P1 sửa sau đó'),
    dict(prefix='G.facing', cause='Nhân vật quay lưng (+Z sai) — retarget/animation sẽ đi giật lùi.',
         fix='Xoay root 180° quanh Y trong Blender rồi Apply Rotation, xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='G.', cause='Lỗi hình học (tam giác suy biến/trùng, non-manifold, đỉnh lơ lửng, UV).',
         fix='Blender: Mesh > Clean Up > Merge By Distance + Delete Loose + Degenerate Dissolve, rồi xuất lại.', priority='P1 sửa sau đó'),
    # --- R: rig/skin ---
    dict(prefix='R.humanoid', cause='Thiếu xương humanoid bắt buộc — không retarget được clip Mixamo/Unity.',
         fix='Rig lại cho đủ 15 xương humanoid (Hips/Spine/Head/2 tay/2 chân) rồi chạy rigclaude.py fix.', priority='P0 sửa trước'),
    dict(prefix='R.seam', cause='Đỉnh trùng vị trí nhưng lệch weight — khe rách mở ra khi khớp gập (v2: 8409/10459 đỉnh lệch tới 99,6%).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld  (weld đỉnh trùng + đồng bộ weight)', priority='P0 sửa trước'),
    dict(prefix='R.misassigned', cause='Đỉnh gán vào xương ở xa (vd. đùi gán vào Hips) — kéo giãn như cao su khi chuyển động.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild --smooth 6  (tính lại weight theo khoảng cách xương)', priority='P0 sửa trước'),
    dict(prefix='R.islands', cause='Mảnh rời skin khác xương với thân bên cạnh — mảnh đó bay ra/bị bỏ lại khi thân chuyển động.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild  (gán lại mảnh rời theo xương thân gần nhất)', priority='P0 sửa trước'),
    dict(prefix='R.unweighted', cause='Đỉnh không có weight — đỉnh đó đứng yên trong khi mesh chuyển động, gây rách.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild', priority='P0 sửa trước'),
    dict(prefix='R.bindpose', cause='Tư thế nghỉ lệch bind pose — mesh nghỉ đã bị biến dạng sẵn.',
         fix='Blender: Pose Mode > Pose > Clear Transform, rồi Apply Pose as Rest Pose; xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='R.symmetry', cause='Khớp trái/phải lệch nhau — animation đối xứng sẽ lệch 1 bên.',
         fix='Blender: symmetrize armature (Armature > Symmetrize) rồi xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='R.', cause='Lỗi rig/skin (số xương, xương dài 0, scale khớp, xương thừa).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode rebuild', priority='P1 sửa sau đó'),
    # --- A: animation ---
    dict(prefix='A.gap', cause='Khe seam mở lớn khi chạy clip — weight ở biên seam lệch (xem thêm R.seam).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld --smooth 6', priority='P0 sửa trước'),
    dict(prefix='A.strain', cause='Diện tích giãn >2×/co <½ — khớp xoay quá đà so với giới hạn LBS (ống trụ weight lý tưởng gập 90° đã có 2–3%).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp biên độ khớp); nếu vẫn FAIL, giảm biên độ clip gốc hoặc thêm xương twist/corrective.', priority='P1 sửa sau đó'),
    dict(prefix='A.flip', cause='Tam giác bị lật (gập xuyên/kẹo xoắn) — khớp gập quá sâu hoặc xoắn trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp hinge + collide); nếu vẫn FAIL, thêm xương twist ở cẳng tay/cẳng chân.', priority='P1 sửa sau đó'),
    dict(prefix='A.ground', cause='Mesh xuyên xuống đất trong clip — root motion hoặc key Y của Hips thấp quá.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation --no-plant bỏ qua thì thử lại với ground: mặc định đã bật ground)', priority='P1 sửa sau đó'),
    dict(prefix='A.slide', cause='Bàn chân trượt khi đang chạm đất — clip tại chỗ nhưng chân không được plant.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân: IK giữ bàn chân khi chạm đất)', priority='P1 sửa sau đó'),
    dict(prefix='A.hyper', cause='Gối/khuỷu gập ngược chiều — hinge bị kẹp sai hướng hoặc key animation đảo chiều.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge: kẹp góc gập về đúng chiều)', priority='P0 sửa trước'),
    dict(prefix='A.offaxis', cause='Gối/khuỷu bị bẻ ngang khỏi mặt phẳng bản lề — khớp bản lề xoay cả 3 trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge); kiểm lại trục gập của xương đó trong Blender.', priority='P1 sửa sau đó'),
    dict(prefix='A.penetration', cause='Tay/chân xuyên vào thân — không có va chạm (collision) khi retarget.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide: đẩy chi ra khỏi thân)', priority='P1 sửa sau đó'),
    dict(prefix='A.pop', cause='Giật: vận tốc góc đổi đột ngột trong 1 frame — key thưa hoặc key lỗi.',
         fix='Blender Graph Editor: làm mượt key (Smooth Keys) quanh frame đó, hoặc chạy rigclaude.py optimize --anim-tol 0.5 để dày key lại.', priority='P2 sửa sau cùng'),
    dict(prefix='A.bonelen', cause='Xương co/giãn chiều dài trong clip — scale key hoặc retarget sai tỉ lệ xương.',
         fix='Xoá scale key của xương đó trong clip gốc (Blender Graph Editor > Scale), xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='A.rom', cause='Khớp xoay vượt giới hạn hợp lý theo vai trò xương — nguyên nhân chính gây giãn/lật bề mặt.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM); nếu clip gốc cố tình xoay quá, giảm biên độ key đó.', priority='P1 sửa sau đó'),
    dict(prefix='A.qflip', cause='Quaternion đổi dấu giữa 2 key — engine tự viết có thể nội suy xoay 360°.',
         fix='Blender Graph Editor: chọn key rotation > Key > Discontinuity (Euler) Filter, hoặc để engine tự đi đường ngắn (Unity/three.js đã tự xử).', priority='P2 sửa sau cùng'),
    dict(prefix='A.loop', cause='Loop không khép: tư thế/vận tốc đầu ≠ cuối — nối clip sẽ khựng.',
         fix='Blender: copy pose frame đầu sang frame cuối (Pose > Copy/Paste Pose), hoặc cắt clip về đúng 1 chu kỳ.', priority='P2 sửa sau cùng'),
    dict(prefix='A.drift', cause='Hông trôi trong loop tại chỗ — root motion chưa tách khỏi clip tại chỗ.',
         fix='Blender: tách root motion (Hips XZ về 0 ở mọi frame) hoặc đánh dấu clip là root-motion trong engine.', priority='P2 sửa sau cùng'),
    dict(prefix='A.', cause='Lỗi animation (xem chi tiết từng mục).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb', priority='P1 sửa sau đó'),
    # --- P: hiệu năng ---
    dict(prefix='P.size', cause='File quá nặng cho giới hạn 100 MB của 3dlabtools / tải chậm trên điện thoại.',
         fix='python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85', priority='P2 sửa sau cùng'),
    dict(prefix='P.tris', cause='Quá nhiều tam giác — nặng GPU, nhất là trên điện thoại.',
         fix='Blender: Decimate (Collapse 0.5) cho bản mobile, giữ bản PC riêng.', priority='P2 sửa sau cùng'),
    dict(prefix='P.drawcalls', cause='Nhiều primitive/material — mỗi cái là 1 draw call.',
         fix='Gộp material/primitive trùng trong Blender (Join + 1 material) rồi xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='P.texmem', cause='Texture chiếm nhiều bộ nhớ GPU (RGBA + mipmap).',
         fix='python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85', priority='P2 sửa sau cùng'),
    dict(prefix='P.npot', cause='Texture không phải luỹ thừa 2 — một số GPU mobile không mip-map được, chậm hơn.',
         fix='python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024  (resize về 1024/512)', priority='P2 sửa sau cùng'),
    dict(prefix='P.', cause='Vượt ngân sách hiệu năng.',
         fix='python3 rigclaude.py optimize {f} {f}_opt.glb --tex 1024 --jpeg-q 85', priority='P2 sửa sau cùng'),
    # --- T: vết rách/khe hở ---
    dict(prefix='T.seam_armpit', cause='Khe nách: tay và thân skin khác xương / không có gusset (miếng vá nách) — raycast xuyên qua khe khi tay giơ.',
         fix='Vá gusset: thêm tam giác nối nách–thân, weight chia đều UpperArm/Chest (xem BOSS_ARMPIT); rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld', priority='P0 sửa trước'),
    dict(prefix='T.seam_legs', cause='Khe giữa 2 chân hở — raycast mặt trước xuyên qua (khe thật, chưa có tấm che).',
         fix='Thêm tấm che (apron) phủ khe háng, weight Hips; hoặc khép chân lại trong tư thế nghỉ. Xem BOSS_LEGGAP.', priority='P0 sửa trước'),
    dict(prefix='T.apron_cover', cause='Tấm che không phủ kín khe chân — tấm quá hẹp/ngắn hoặc lệch vị trí.',
         fix='Blender: kéo rộng tấm che (x ±0,09 m, phủ z 0,35→0,05 m như tấm v2), weight Hips, xuất lại.', priority='P0 sửa trước'),
    dict(prefix='T.apron_texel', cause='UV tấm che quá nhỏ so với texture — tấm bị mờ (v4_opt: 41×41 texel cho tấm 0,18×0,30 m).',
         fix='Blender UV Editor: phóng to đảo UV của tấm che lên ≥100×100 texel (hoặc python3 rigclaude.py optimize {f} {f}_opt.glb --tex 2048 để tăng texture). Xem BOSS_APRON_BLUR.', priority='P1 sửa sau đó'),
    dict(prefix='T.', cause='Vết rách/khe hở đo bằng raycast.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld', priority='P1 sửa sau đó'),
    # --- H: tay/chân ---
    dict(prefix='H.wrist_twist', cause='Cổ tay xoắn quá mức so với tư thế nghỉ — key rotation của Hand bị xoắn trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ tay); kiểm key Hand trong clip đó.', priority='P1 sửa sau đó'),
    dict(prefix='H.elbow', cause='Khuỷu gập ngược / gập sai hướng — xem A.hyper.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='H.knee', cause='Gối gập ngược / gập sai hướng — xem A.hyper.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='H.hand_body', cause='Bàn tay xuyên thân — capsule tay và thân chồng nhau, không có collision.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide)', priority='P1 sửa sau đó'),
    dict(prefix='H.palm_rest', cause='Lòng bàn tay lúc nghỉ không hướng vào đùi — bind pose của Hand sai hướng.',
         fix='Blender: Pose Mode xoay Hand cho lòng bàn tay hướng vào đùi, Apply Pose as Rest Pose, xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='H.ankle_walk', cause='Mắt cá Walk không chạm đất — chân lơ lửng (min quá cao) hoặc cắm xuống đất (min quá thấp).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant + ground: giữ bàn chân chạm đất khi Walk). Xem BOSS_ANKLE_WALK.', priority='P0 sửa trước'),
    dict(prefix='H.', cause='Lỗi tay/chân (xoắn/gập/xuyên/hướng bàn tay/mắt cá).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb', priority='P1 sửa sau đó'),
    # --- F: FBX ---
    dict(prefix='F.magic', cause='File không phải FBX binary (magic sai) — có thể là FBX ASCII hoặc file khác.',
         fix='Xuất lại FBX binary từ Blender (FBX 7.4 binary), không dùng FBX ASCII.', priority='P0 sửa trước'),
    dict(prefix='F.bones', cause='Quá ít xương LimbNode — rig thiếu xương hoặc xuất FBX mất skeleton.',
         fix='Xuất lại FBX kèm Armature (Blender FBX Export > Armature bật, Add Leaf Bones tắt nếu không cần).', priority='P0 sửa trước'),
    dict(prefix='F.actions', cause='FBX không có AnimationStack — không có clip nào trong file.',
         fix='Xuất lại FBX với Bake Animation bật (NLA Strips / All Actions).', priority='P1 sửa sau đó'),
    dict(prefix='F.weights', cause='Cluster skin không có weight — mesh chưa skin hoặc weight bị mất khi xuất.',
         fix='Blender: kiểm Weight Paint > 0 rồi xuất lại FBX với Skinning bật.', priority='P0 sửa trước'),
    dict(prefix='F.names', cause="Tên xương chứa '/' / khoảng trắng / ký tự không-ASCII — GLTFExporter/Unity bỏ animation của xương đó.",
         fix='Blender Outliner: đổi tên xương chỉ dùng [A-Za-z0-9_.-] (bỏ /, khoảng trắng, dấu tiếng Việt), xuất lại.', priority='P0 sửa trước'),
    dict(prefix='F.', cause='Lỗi file FBX.',
         fix='Xuất lại FBX binary 7400 từ Blender với Armature + Skinning + Bake Animation.', priority='P1 sửa sau đó'),
    # --- X: Auto Test Pro Gen (ca tự sinh) ---
    dict(prefix='X.bone', cause='Xương này xoay vượt giới hạn vai trò của nó trong ít nhất 1 clip — khớp xoay quá đà, gây giãn/lật vùng skin của nó.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM của xương này); kiểm key của xương trong clip có giá trị lớn nhất.', priority='P1 sửa sau đó'),
    dict(prefix='X.clip', cause='Clip này có 1 chỉ số tự sinh vượt ngưỡng (xoắn cổ tay / gập ngược / tay xuyên thân / mắt cá / co giãn xương).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation: hinge + collide + plant + ground)', priority='P1 sửa sau đó'),
    dict(prefix='X.region', cause='Vùng mesh này (nách/khe chân/tấm che) còn khe hở đo bằng raycast.',
         fix='Vá gusset/tấm che cho vùng đó rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld', priority='P0 sửa trước'),
    dict(prefix='X.', cause='Ca test tự sinh (APG) vượt ngưỡng.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb', priority='P1 sửa sau đó'),
    # --- L: chân (vòng mở rộng 2026-12-02, Track B) ---
    dict(prefix='L.rest_sym', cause='Tư thế nghỉ lệch gương L/R — rig không đối xứng ngay từ bind pose, animation đối xứng sẽ lệch 1 bên.',
         fix='Blender: Armature > Symmetrize rồi xuất lại; kiểm bằng python3 rigclaude.py symmetry {f}', priority='P1 sửa sau đó'),
    dict(prefix='L.rest_hips_off', cause='Hips lệch khỏi trục giữa 2 đùi — toàn khung lệch sang 1 bên, chân đứng không đều.',
         fix='Blender: dời Hips về giữa 2 đùi (x ≈ trung điểm 2 UpLeg), xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='L.bonelen_LR', cause='Xương chân trái/phải dài khác nhau — 2 chân dài ngắn khác nhau, dáng đi khập khiễng.',
         fix='Blender: symmetrize armature (Armature > Symmetrize), xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='L.knee_hyper_L', cause='Gối TRÁI gập ngược — hinge gối trái kẹp sai chiều hoặc key animation đảo chiều.',
         fix='python3 rigclaude.py legfix {f}  (xem bảng gối ngược) rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='L.knee_hyper_R', cause='Gối PHẢI gập ngược — hinge gối phải kẹp sai chiều hoặc key animation đảo chiều.',
         fix='python3 rigclaude.py legfix {f}  (xem bảng gối ngược) rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='L.knee_hyper', cause='Gối gập ngược — hinge gối kẹp sai chiều hoặc key animation đảo chiều.',
         fix='python3 rigclaude.py legfix {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='L.knee_asym', cause='2 gối gập khác nhau trong cùng clip — 1 bên gập sâu, 1 bên duỗi: dấu hiệu chân trái lỗi (vd. NguHinhQuyen L 54,5° vs R 74,1°).',
         fix='python3 rigclaude.py legcompare {f}  (xem chênh gối từng clip); sửa key gối bên gập ít trong Blender Graph Editor', priority='P0 sửa trước'),
    dict(prefix='L.slide_L', cause='Chân TRÁI trượt khi đang chạm đất — clip tại chỗ nhưng chân trái không được plant (vd. DichCanKinh L trượt 0,390 m vs R 0,242 m).',
         fix='python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái)', priority='P0 sửa trước'),
    dict(prefix='L.slide_R', cause='Chân PHẢI trượt khi đang chạm đất — clip tại chỗ nhưng chân phải không được plant.',
         fix='python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân phải)', priority='P0 sửa trước'),
    dict(prefix='L.slide', cause='Chân trượt khi đang chạm đất — clip tại chỗ nhưng chân không được plant (xem A.slide).',
         fix='python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant)', priority='P0 sửa trước'),
    dict(prefix='L.slide_asym', cause='1 chân trượt, 1 chân đứng yên — chân trái lỗi riêng (không phải cả 2 chân cùng trượt).',
         fix='python3 rigclaude.py legcompare {f}  (xem chênh trượt từng clip); plant riêng chân trượt bằng rigclaude.py fix', priority='P0 sửa trước'),
    dict(prefix='L.ankle_L', cause='Mắt cá TRÁI hạ dưới nghỉ — bàn chân trái cắm xuống đất trong clip.',
         fix='python3 rigclaude.py footplant {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation ground)', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle_R', cause='Mắt cá PHẢI hạ dưới nghỉ — bàn chân phải cắm xuống đất trong clip.',
         fix='python3 rigclaude.py footplant {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation ground)', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle', cause='Mắt cá hạ dưới tư thế nghỉ — bàn chân cắm xuống đất trong clip.',
         fix='python3 rigclaude.py footplant {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation ground)', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle_lift_asym', cause='1 chân nhấc cao, 1 chân lê lúc Walk/Run — dáng đi khập khiễng (vd. LaHanThapBatMon R nhấc 0,831 m vs L 0,310 m).',
         fix='python3 rigclaude.py footplant {f}  (xem nhấc cao từng bên); cân lại key nhấc chân bên thấp trong Blender', priority='P1 sửa sau đó'),
    dict(prefix='L.toe_sink', cause='Ngón chân chìm dưới mặt đất — bàn chân xuyên sàn (mesh chân thấp hơn mặt đất nghỉ).',
         fix='python3 rigclaude.py footplant {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation ground nâng hông)', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle_twist_L', cause='Cổ chân TRÁI xoắn quá mức quanh trục cẳng chân — key Foot trái xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ chân); kiểm key Foot.L trong clip đó', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle_twist_R', cause='Cổ chân PHẢI xoắn quá mức quanh trục cẳng chân — key Foot phải xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ chân); kiểm key Foot.R trong clip đó', priority='P1 sửa sau đó'),
    dict(prefix='L.ankle_twist', cause='Cổ chân xoắn quá mức quanh trục cẳng chân — key Foot xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ chân)', priority='P1 sửa sau đó'),
    dict(prefix='L.leg_bonelen', cause='Xương chân co/giãn trong clip — scale key hoặc retarget sai tỉ lệ xương chân.',
         fix='Xoá scale key của xương chân đó trong clip gốc (Blender Graph Editor > Scale), xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='L.', cause='Lỗi chân (gối/cổ chân/bàn chân, đối xứng 2 chân, sải chân) — xem chi tiết từng mục nhóm L.',
         fix='python3 rigclaude.py legfix {f}  (bảng chân từng clip/bên) rồi python3 rigclaude.py fix {f} {f}_fixed.glb', priority='P1 sửa sau đó'),
    # --- W: dáng đi / chuyển động ---
    dict(prefix='W.stride_walk', cause='Sải chân Walk quá ngắn/dài so với chiều cao — lê chân hoặc xoạc quá đà.',
         fix='python3 rigclaude.py gait {f}  (xem sải chân từng clip); chỉnh biên độ bước trong clip Walk gốc', priority='P1 sửa sau đó'),
    dict(prefix='W.stride_run', cause='Sải chân Run quá ngắn/dài so với chiều cao — chạy lê chân hoặc xoạc quá đà.',
         fix='python3 rigclaude.py gait {f}  (xem sải chân từng clip); chỉnh biên độ bước trong clip Run gốc', priority='P1 sửa sau đó'),
    dict(prefix='W.stride', cause='Sải chân bất thường so với chiều cao — lê chân hoặc xoạc quá đà.',
         fix='python3 rigclaude.py gait {f}  (xem sải chân/nhịp từng clip)', priority='P1 sửa sau đó'),
    dict(prefix='W.cadence_walk', cause='Nhịp Walk ngoài 90–130 bước/phút — đi quá chậm (lê) hoặc quá nhanh (chạy).',
         fix='python3 rigclaude.py gait {f}  (xem nhịp từng clip); cắt/dãn thời lượng clip Walk cho đúng nhịp', priority='P2 sửa sau cùng'),
    dict(prefix='W.cadence_run', cause='Nhịp Run <140 bước/phút — chạy chậm như đi bộ (clip Run chỉ 2 bước/giây).',
         fix='python3 rigclaude.py gait {f}  (xem nhịp); rút ngắn chu kỳ Run hoặc thêm bước chạy trong clip gốc', priority='P2 sửa sau cùng'),
    dict(prefix='W.cadence', cause='Nhịp bước bất thường — chu kỳ clip không khớp tốc độ di chuyển.',
         fix='python3 rigclaude.py gait {f}  (xem nhịp/sải chân từng clip)', priority='P2 sửa sau cùng'),
    dict(prefix='W.stride_asym', cause='1 chân bước dài, 1 chân bước ngắn — dáng đi khập khiễng.',
         fix='python3 rigclaude.py gait {f}  (xem Δsải L−R); cân lại biên độ bước 2 chân trong clip gốc', priority='P1 sửa sau đó'),
    dict(prefix='W.hip_bob', cause='Hông bob (nhún) quá mạnh lúc đi/chạy — chân không đỡ được thân, thân nảy lên xuống.',
         fix='python3 rigclaude.py gait {f}  (xem hông bob); hạ biên độ Hips Y trong clip gốc', priority='P1 sửa sau đó'),
    dict(prefix='W.hip_bob_walk', cause='Hông bob quá mạnh lúc Walk — chân không đỡ được thân.',
         fix='python3 rigclaude.py gait {f}  (xem hông bob Walk); hạ biên độ Hips Y trong clip Walk', priority='P1 sửa sau đó'),
    dict(prefix='W.hip_bob_run', cause='Hông bob quá mạnh lúc Run — thân nảy lên xuống khi chạy.',
         fix='python3 rigclaude.py gait {f}  (xem hông bob Run); hạ biên độ Hips Y trong clip Run', priority='P1 sửa sau đó'),
    dict(prefix='W.slide_loco', cause='Chân trượt lúc Walk/Run tại chỗ — chân trượt trên sàn khi đang chạm đất.',
         fix='python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (plant chân lúc đi/chạy)', priority='P1 sửa sau đó'),
    dict(prefix='W.float_walk', cause='Cả 2 chân cùng bay lúc Walk — đi bộ mà không có chân nào chạm đất (nhảy, không phải đi).',
         fix='Kiểm clip Walk gốc: 1 chân phải luôn chạm đất; thêm key plant cho chân trụ', priority='P1 sửa sau đó'),
    dict(prefix='W.contact_walk', cause='Chân chạm đất quá ít lúc Walk — chân trụ không đỡ thân đủ lâu.',
         fix='python3 rigclaude.py footplant {f}  (xem % chạm đất từng bên); kéo dài pha trụ trong clip Walk', priority='P1 sửa sau đó'),
    dict(prefix='W.', cause='Lỗi dáng đi/chuyển động (trượt chân, chạm đất, nhịp, sải chân) — xem chi tiết từng mục nhóm W.',
         fix='python3 rigclaude.py gait {f}  rồi python3 rigclaude.py footslide {f}', priority='P1 sửa sau đó'),
    # --- D: biến dạng chi dưới ---
    dict(prefix='D.shin_twist_L', cause='Cẳng chân TRÁI xoắn quanh trục đùi — xương twist thiếu hoặc key xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist); nếu vẫn FAIL, thêm xương twist ở cẳng chân trái', priority='P1 sửa sau đó'),
    dict(prefix='D.shin_twist_R', cause='Cẳng chân PHẢI xoắn quanh trục đùi — xương twist thiếu hoặc key xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist); nếu vẫn FAIL, thêm xương twist ở cẳng chân phải', priority='P1 sửa sau đó'),
    dict(prefix='D.shin_twist', cause='Cẳng chân xoắn quanh trục đùi — xương twist thiếu hoặc key xoay sai trục.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist)', priority='P1 sửa sau đó'),
    dict(prefix='D.knee_flex', cause='Gối gập quá sâu (>140°) — ngồi xổm sâu, LBS giãn/lật vùng gối (xem A.strain/A.flip).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp biên độ gối); giảm biên độ key gối trong clip đó', priority='P1 sửa sau đó'),
    dict(prefix='D.leg_pen_L', cause='Chân TRÁI xuyên vào thân (capsule) — đùi/cẳng trái lún vào thân khi gập.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide: đẩy chân ra khỏi thân)', priority='P1 sửa sau đó'),
    dict(prefix='D.leg_pen_R', cause='Chân PHẢI xuyên vào thân (capsule) — đùi/cẳng phải lún vào thân khi gập.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide: đẩy chân ra khỏi thân)', priority='P1 sửa sau đó'),
    dict(prefix='D.leg_pen', cause='Chân xuyên vào thân (capsule) — đùi/cẳng lún vào thân khi gập (áo cà sa rộng nên baseline nghỉ đã trừ).',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation collide)', priority='P1 sửa sau đó'),
    dict(prefix='D.knee_offaxis', cause='Gối bẻ ngang khỏi mặt phẳng bản lề — gối là khớp 1 trục nhưng bị xoay sai trục, vặn đầu gối.',
         fix='python3 rigclaude.py legfix {f}  (xem gối lệch ngang) rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P1 sửa sau đó'),
    dict(prefix='D.foot_rom_L', cause='Bàn chân TRÁI xoay vượt giới hạn cổ chân 60° — cổ chân xoay quá đà gây giãn/lật mu bàn chân.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM cổ chân trái)', priority='P1 sửa sau đó'),
    dict(prefix='D.foot_rom_R', cause='Bàn chân PHẢI xoay vượt giới hạn cổ chân 60° — cổ chân xoay quá đà gây giãn/lật mu bàn chân.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM cổ chân phải)', priority='P1 sửa sau đó'),
    dict(prefix='D.foot_rom', cause='Bàn chân xoay vượt giới hạn cổ chân 60° — cổ chân xoay quá đà gây giãn/lật mu bàn chân.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp ROM cổ chân)', priority='P1 sửa sau đó'),
    dict(prefix='D.toe_rom', cause='Ngón chân xoay vượt giới hạn 45° — key Toe xoay quá đà.',
         fix='Giảm biên độ key Toe trong clip đó (Blender Graph Editor), xuất lại.', priority='P2 sửa sau cùng'),
    dict(prefix='D.', cause='Biến dạng chi dưới (vặn/xoắn chi, kéo giãn xương, xuyên thân chi dưới) — xem chi tiết từng mục nhóm D.',
         fix='python3 rigclaude.py legfix {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb', priority='P1 sửa sau đó'),
    # --- M: tay ---
    dict(prefix='M.wrist_stiff', cause='TAY ĐƠ CỨNG: bàn tay di chuyển mà cổ tay không xoắn (0,0° cả 12 clip procedural) — Hand không có key xoay độc lập, tay quay như khối cứng.',
         fix='Thêm key xoay cổ tay (Hand) vào clip procedural trong Blender (Graph Editor > key rotation Hand theo nhịp đòn); kiểm bằng python3 rigclaude.py wrist {f}', priority='P0 sửa trước'),
    dict(prefix='M.wrist_twist', cause='Cổ tay xoắn quá mức ở clip _FBX — key Hand mocap xoắn trục quá đà.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ tay); kiểm key Hand trong clip _FBX đó', priority='P1 sửa sau đó'),
    dict(prefix='M.elbow_range_walk', cause='Khuỷu gần như không gập/duỗi lúc Walk (biên độ 3,9°) — tay treo cứng khi đi, không vung theo nhịp.',
         fix='Thêm vung tay vào clip Walk gốc (khuỷu gập/duỗi ~40° theo nhịp bước); kiểm bằng python3 rigclaude.py elbow {f}', priority='P0 sửa trước'),
    dict(prefix='M.elbow_hyper', cause='Khuỷu gập ngược — hinge khuỷu kẹp sai chiều hoặc key animation đảo chiều.',
         fix='python3 rigclaude.py armfix {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P0 sửa trước'),
    dict(prefix='M.elbow_offaxis', cause='Khuỷu bẻ ngang khỏi mặt phẳng bản lề (tới 65° ở clip _FBX) — khớp bản lề xoay sai trục.',
         fix='python3 rigclaude.py elbow {f}  (xem lệch ngang) rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation hinge)', priority='P1 sửa sau đó'),
    dict(prefix='M.elbow_flex', cause='Khuỷu gập quá sâu (>145°) — cẳng tay chạm bắp tay, LBS kẹp xoắn vùng khuỷu.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp biên độ khuỷu)', priority='P1 sửa sau đó'),
    dict(prefix='M.shoulder_swing', cause='Vai vung vượt giới hạn 150° — cánh tay giơ quá đầu/quá sau, giãn vùng vai.',
         fix='Giảm biên độ key vai trong clip đó (Blender Graph Editor), xuất lại.', priority='P1 sửa sau đó'),
    dict(prefix='M.shoulder_asym', cause='1 vai vung cao, 1 vai thấp ở clip procedural — 2 tay vung không đều (clip _FBX đấm 1 tay được miễn).',
         fix='python3 rigclaude.py armcompare {f}  (xem chênh vung vai); cân lại key vai 2 bên trong clip gốc', priority='P1 sửa sau đó'),
    dict(prefix='M.hand_travel', cause='Bàn tay di chuyển quá ít ở clip đòn — tay không ra đòn (vd. Hit tay chỉ đi 0,227 m).',
         fix='Kiểm clip đòn gốc: thêm key vung tay ra đòn; kiểm bằng python3 rigclaude.py jointtravel {f}', priority='P1 sửa sau đó'),
    dict(prefix='M.hand_speed', cause='Tốc độ bàn tay quá lớn trong 1 frame (>12 m/s) — key lỗi/pop, không phải đấm nhanh.',
         fix='python3 rigclaude.py interp {f}  (xem xương pop); làm mượt key Hand quanh frame đó (Blender Graph Editor > Smooth Keys)', priority='P0 sửa trước'),
    dict(prefix='M.', cause='Lỗi tay (tay đơ cứng, cổ tay, biên độ khuỷu/vai) — xem chi tiết từng mục nhóm M.',
         fix='python3 rigclaude.py armfix {f}  (bảng tay từng clip/bên) rồi python3 rigclaude.py wrist {f}', priority='P1 sửa sau đó'),
    # --- V: interpolation / giật ---
    dict(prefix='V.pop_max', cause='Interpolation GIẬT: góc nhảy tới 52° trong 1 frame @30fps ở RightForeArm (clip _FBX) — key mocap thưa/lỗi.',
         fix='python3 rigclaude.py interp {f}  (xem xương pop); làm mượt key quanh frame đó hoặc dày key lại (optimize --anim-tol 0.5)', priority='P0 sửa trước'),
    dict(prefix='V.pop_proc', cause='Clip procedural tự sinh key đều mà vẫn pop >15°/frame — key procedural lỗi.',
         fix='python3 rigclaude.py interp {f}  (xem xương pop); kiểm code sinh key của clip đó', priority='P0 sửa trước'),
    dict(prefix='V.pop', cause='Bước nhảy góc lớn trong 1 frame — interpolation giật (key thưa/lỗi).',
         fix='python3 rigclaude.py interp {f}  (xem xương pop); làm mượt key (Blender Graph Editor > Smooth Keys)', priority='P0 sửa trước'),
    dict(prefix='V.jerk_max', cause='Jerk góc lớn — tăng tốc rồi đứng khựng trong 3 frame liên tiếp (đổi gia tốc đột ngột).',
         fix='python3 rigclaude.py interp {f}  (xem xương jerk); làm mượt key (Smooth Keys) quanh frame đó', priority='P1 sửa sau đó'),
    dict(prefix='V.jerk_proc', cause='Clip procedural jerk lớn — key sinh ra không mượt (Catmull-Rom chưa đủ).',
         fix='Kiểm code sinh key procedural: tăng mật độ key hoặc dùng Catmull-Rom + bake lại clip đó', priority='P1 sửa sau đó'),
    dict(prefix='V.jerk', cause='Jerk góc lớn — đổi gia tốc đột ngột, chuyển động khựng.',
         fix='python3 rigclaude.py interp {f}  (xem xương jerk); làm mượt key quanh frame đó', priority='P1 sửa sau đó'),
    dict(prefix='V.pop_joint', cause='Nhiều xương cùng pop >25°/frame — nhiều key lỗi trong nhiều clip, không phải 1 key lẻ.',
         fix='python3 rigclaude.py interp {f}  (xem toàn bộ xương pop); làm mượt hàng loạt bằng optimize --anim-tol 0.5', priority='P0 sửa trước'),
    dict(prefix='V.key_density', cause='Mật độ key quá thưa (<10 key/giây) — interpolation phải đoán nhiều, dễ giật.',
         fix='Dày key lại khi xuất (Blender: Bake Action với sampling 30 fps) hoặc python3 rigclaude.py optimize {f} {f}_opt.glb --anim-tol 0.5', priority='P1 sửa sau đó'),
    dict(prefix='V.', cause='Lỗi interpolation/giật (pop/jerk góc, mật độ key) — xem chi tiết từng mục nhóm V.',
         fix='python3 rigclaude.py interp {f}', priority='P1 sửa sau đó'),
    # --- C: chuyển clip ---
    dict(prefix='C.pop_max', cause='POP CHUYỂN CLIP: khớp lệch tới 1.630 mm khi chuyển clip (Death gục xuống → DichCanKinh đứng thẳng; _FBX T-pose ↔ procedural tay buông).',
         fix='python3 rigclaude.py clipdiff --all {f}  (xem mọi cặp chuyển); thêm crossfade 0,2–0,3 s giữa các clip trong game', priority='P0 sửa trước'),
    dict(prefix='C.pop_wrist', cause='Cổ tay pop lớn khi chuyển clip (tới 977 mm) — tay đang dang ngang (T-pose) nhảy về buông thõng.',
         fix='python3 rigclaude.py clipdiff {f} Idle LaHanThapBatMon_FBX  (xem pop cổ tay); thêm crossfade giữa clip procedural và _FBX', priority='P0 sửa trước'),
    dict(prefix='C.pop_hip', cause='Hông lệch khi chuyển clip — thân nhảy vị trí khi đổi clip.',
         fix='python3 rigclaude.py clipdiff --all {f}  (xem pop hông từng cặp); đồng bộ tư thế hông cuối/đầu clip trong Blender', priority='P1 sửa sau đó'),
    dict(prefix='C.pop_fbx', cause='Pop vào/ra clip _FBX — clip upload bắt đầu/kết thúc ở T-pose tay dang ngang, procedural bắt đầu/kết thúc tay buông.',
         fix='Cắt đầu/cuối clip _FBX về tư thế gốc procedural (Blender: copy pose frame gốc), hoặc crossfade trong game', priority='P0 sửa trước'),
    dict(prefix='C.pop_proc', cause='Pop giữa 2 clip procedural — tư thế kết thúc khác tư thế gốc (vd. Death gục xuống 1.630 mm).',
         fix='Sửa tư thế kết thúc clip đó về tư thế gốc (Pose > Copy/Paste Pose frame đầu), xuất lại.', priority='P0 sửa trước'),
    dict(prefix='C.n_bad', cause='Nhiều cặp chuyển clip pop >250 mm (6 cặp ở file này) — chuyển clip nào cũng giật.',
         fix='python3 rigclaude.py clipdiff --all {f}  (xem toàn bộ cặp); thêm crossfade chung 0,25 s cho mọi chuyển clip trong game', priority='P0 sửa trước'),
    dict(prefix='C.', cause='Lỗi chuyển clip (pop khi đổi clip) — xem chi tiết từng mục nhóm C.',
         fix='python3 rigclaude.py clipdiff --all {f}', priority='P0 sửa trước'),
    # --- U: position/don vi (dot 3, 2026-12-02, Track B) ---
    dict(prefix='U.hips_rest_y', cause='Hips nghỉ lệch khỏi 50% chiều cao — sai đơn vị (cm đọc thành m) hoặc tư thế nghỉ không phải đứng thẳng (đứng tấn ~37%).',
         fix='python3 rigclaude.py posfix {f}  (xem Hips nghỉ y/H); nếu lệch đơn vị thì posfix --apply {f} {f}_posfix.glb', priority='P0 sửa trước'),
    dict(prefix='U.hips_range', cause='Biên độ Hips y mọi clip >1,5× chiều cao — lỗi lệch đơn vị ×100 (vòng 15 clip: parser đọc 0,462 cm thành 0,462 m).',
         fix='python3 rigclaude.py posfix {f} --apply {f}_posfix.glb  (chia 100 translation của Hips)', priority='P0 sửa trước'),
    dict(prefix='U.ground_rest', cause='Mesh chìm dưới mặt đất lúc nghỉ — up-axis sai hoặc thiếu ground-lift (nhân vật lật ngược có up thật (0,−1,0)).',
         fix='python3 rigclaude.py posfix {f}  rồi kiểm AABB; lật ngược thì xoay root −90° quanh X trong Blender, xuất lại', priority='P0 sửa trước'),
    dict(prefix='U.up_axis', cause='AABB sâu Z lớn hơn cao Y — nhân vật nằm ngang/lật ngược (up-axis sai khi xuất FBX→GLB).',
         fix='Blender: xoay armature −90° quanh X (FBX up Z → glTF up Y), Apply Rotation, xuất lại', priority='P0 sửa trước'),
    dict(prefix='U.root_drift', cause='Hips trôi ròng ở clip tại chỗ — root motion rò rỉ: clip đứng yên nhưng Hips dịch chuyển.',
         fix='python3 rigclaude.py rootmotion {f}  (xem clip nào trôi); khóa Hips XZ về vị trí nghỉ ở clip đó', priority='P1 sửa sau đó'),
    dict(prefix='U.loop_close', cause='Clip loop đầu–cuối lệch nhau — chạy lặp sẽ giật 1 cái mỗi vòng (tư thế cuối khác tư thế đầu).',
         fix='python3 rigclaude.py loopfix {f} --apply {f}_loopfix.glb  (nối 5 frame cuối về tư thế đầu)', priority='P0 sửa trước'),
    dict(prefix='U.clip_start_rest', cause='Clip bắt đầu khác xa tư thế nghỉ — clip _FBX bắt đầu ở T-pose tay dang ngang trong khi procedural bắt đầu tay buông.',
         fix='Cắt đầu clip về tư thế gốc procedural (Blender: copy pose frame gốc), hoặc crossfade trong game', priority='P0 sửa trước'),
    dict(prefix='U.hips_bob_range', cause='Hông nhún quá 30%H trong 1 clip — Hips key sai đơn vị hoặc nhảy cóc giữa 2 key.',
         fix='python3 rigclaude.py rootmotion {f}  (xem bob từng clip); làm mượt key Hips y trong Graph Editor', priority='P1 sửa sau đó'),
    dict(prefix='U.hips_rest', cause='Hips nghỉ bất thường — kiểm đơn vị Hips (xem U.hips_rest_y / U.hips_range).',
         fix='python3 rigclaude.py posfix {f}', priority='P0 sửa trước'),
    dict(prefix='U.hips', cause='Lỗi position ở Hips — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py posfix {f}', priority='P0 sửa trước'),
    dict(prefix='U.ground', cause='Lỗi chạm đất/position — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py footplant {f}', priority='P1 sửa sau đó'),
    dict(prefix='U.loop', cause='Lỗi loop/position — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py loopfix {f}', priority='P0 sửa trước'),
    dict(prefix='U.clip_start', cause='Đầu clip lệch tư thế nghỉ — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py clipdiff --all {f}', priority='P0 sửa trước'),
    dict(prefix='U.clip', cause='Lỗi position ở clip — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py clipdiff --all {f}', priority='P0 sửa trước'),
    dict(prefix='U.bob', cause='Hông nhún bất thường — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py rootmotion {f}', priority='P1 sửa sau đó'),
    dict(prefix='U.up', cause='Lỗi up-axis/position — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py posfix {f}', priority='P0 sửa trước'),
    dict(prefix='U.root', cause='Lỗi root/position — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py rootmotion {f}', priority='P1 sửa sau đó'),
    dict(prefix='U.', cause='Lỗi position/đơn vị — xem chi tiết từng mục nhóm U.',
         fix='python3 rigclaude.py posfix {f}', priority='P0 sửa trước'),
    # --- Q: secondary motion (dot 3) ---
    dict(prefix='Q.hand_jitter', cause='Tay rung cấp frame (hiệu cấp 2 vị trí lớn) — key nhiễu/giật: tay rung dù chuyển động chính mượt.',
         fix='python3 rigclaude.py secondary {f}  (xem clip nào rung) rồi python3 rigclaude.py smooth {f} --apply {f}_smooth.glb', priority='P1 sửa sau đó'),
    dict(prefix='Q.foot_jitter', cause='Bàn chân rung cấp frame — plant không ổn định, chân giật khi chạm đất.',
         fix='python3 rigclaude.py secondary {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân)', priority='P1 sửa sau đó'),
    dict(prefix='Q.overshoot', cause='Tay vượt quá sau khi vai dừng — secondary chưa kiểm soát, tay văng quá đà rồi mới dừng.',
         fix='Thêm key hãm tay cuối đòn (ease-out) trong Blender Graph Editor; kiểm bằng python3 rigclaude.py secondary {f}', priority='P2 sửa sau cùng'),
    dict(prefix='Q.hand_lag', cause='Tay chậm hơn vai >10 frame (0,33 s) — tay kéo lê sau vai, thiếu secondary motion đồng bộ.',
         fix='Dịch key tay sớm hơn ~5–10 frame so với key vai trong clip đó (Blender Dope Sheet)', priority='P2 sửa sau cùng'),
    dict(prefix='Q.hip_chest_lag', cause='Hông và ngực lệch pha >10 frame — thân trên không theo kịp thân dưới.',
         fix='Đồng bộ key Spine/Chest với key Hips (copy nhịp bob của hông sang ngực)', priority='P2 sửa sau cùng'),
    dict(prefix='Q.jitter_fbx', cause='Clip mocap _FBX nhiễu hơn clip procedural — key mocap thưa/lỗi, tay rung cấp frame.',
         fix='python3 rigclaude.py smooth {f} --apply {f}_smooth.glb  (pop _FBX 52°→23° đã đo thật); kiểm lại bằng interp', priority='P0 sửa trước'),
    dict(prefix='Q.jitter_peak', cause='1 frame nhảy vọt (hiệu cấp 2 lớn nhất) — key lỗi đơn lẻ ở 1 xương/1 frame.',
         fix='python3 rigclaude.py interp {f}  (xem xương nào pop) rồi xóa/làm mượt key lỗi đó', priority='P0 sửa trước'),
    dict(prefix='Q.hand', cause='Lỗi secondary motion ở tay — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py secondary {f}', priority='P1 sửa sau đó'),
    dict(prefix='Q.foot', cause='Lỗi secondary motion ở chân — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py secondary {f}', priority='P1 sửa sau đó'),
    dict(prefix='Q.jitter', cause='Jitter/secondary motion — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py smooth {f} --apply {f}_smooth.glb', priority='P1 sửa sau đó'),
    dict(prefix='Q.hip_chest', cause='Trễ hông–ngực — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py secondary {f}', priority='P2 sửa sau cùng'),
    dict(prefix='Q.hip', cause='Trễ hông/ngực — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py secondary {f}', priority='P2 sửa sau cùng'),
    dict(prefix='Q.', cause='Lỗi secondary motion/mượt mà — xem chi tiết từng mục nhóm Q.',
         fix='python3 rigclaude.py secondary {f}', priority='P1 sửa sau đó'),
    dict(prefix='Q.hand_jitter_L', cause='Tay TRÁI rung cấp frame — key nhiễu/giật riêng bên trái (xem secondary).',
         fix='python3 rigclaude.py secondary {f}  rồi python3 rigclaude.py smooth {f} --apply {f}_smooth.glb', priority='P1 sửa sau đó'),
    dict(prefix='Q.hand_jitter_R', cause='Tay PHẢI rung cấp frame — key nhiễu/giật riêng bên phải (xem secondary).',
         fix='python3 rigclaude.py secondary {f}  rồi python3 rigclaude.py smooth {f} --apply {f}_smooth.glb', priority='P1 sửa sau đó'),
    dict(prefix='Q.foot_jitter_L', cause='Chân TRÁI rung cấp frame — plant trái không ổn định.',
         fix='python3 rigclaude.py secondary {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái)', priority='P1 sửa sau đó'),
    dict(prefix='Q.foot_jitter_R', cause='Chân PHẢI rung cấp frame — plant phải không ổn định.',
         fix='python3 rigclaude.py secondary {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân phải)', priority='P1 sửa sau đó'),
    # --- K: retarget readiness (dot 3) ---
    dict(prefix='K.mixamo_cov', cause='Phủ xương chuẩn Mixamo thấp — thiếu xương chuẩn nên retarget từ Mixamo mất khớp đó.',
         fix='python3 rigclaude.py retarget-check {f}  (xem thiếu xương nào); thêm xương thiếu vào rig hoặc map xương tương đương', priority='P1 sửa sau đó'),
    dict(prefix='K.cmu_cov', cause='Phủ xương chuẩn CMU thấp (theo vai trò) — thiếu vai trò humanoid nên retarget mocap CMU không map được.',
         fix='python3 rigclaude.py retarget-check {f} --ref cmu  (xem thiếu vai trò nào); bổ sung xương hoặc map thủ công', priority='P1 sửa sau đó'),
    dict(prefix='K.missing_core', cause='Thiếu vai trò lõi (hông/cột sống/tay/chân) — retarget không map được khớp chính.',
         fix='Thêm xương lõi thiếu vào armature trong Blender (đặt đúng vị trí landmark), xuất lại', priority='P0 sửa trước'),
    dict(prefix='K.extra_bones', cause='Nhiều xương thừa ngoài chuẩn Mixamo — xương thừa (ngón phụ, twist) retarget phải bỏ qua.',
         fix='Khai báo danh sách xương bỏ qua khi retarget (twist/finger phụ), hoặc xóa xương thừa khỏi rig', priority='P2 sửa sau cùng'),
    dict(prefix='K.hierarchy_depth', cause='Hierarchy quá sâu — retarget/IK chậm, sai số tích lũy theo chuỗi xương dài.',
         fix='Gọn hierarchy: bỏ xương trung gian không cần thiết (twist chain dài), giữ depth ≤ 12', priority='P2 sửa sau cùng'),
    dict(prefix='K.name_pairs', cause='Xương trái không có đối tác phải — retarget mirror (lật trái↔phải) không làm được.',
         fix='Đổi tên xương lẻ theo cặp L/R (Blender: Symmetrize tên) rồi kiểm bằng python3 rigclaude.py retarget-check {f}', priority='P1 sửa sau đó'),
    dict(prefix='K.fingers', cause='Không có xương ngón tay — tay mitten, không retarget được cử chỉ ngón (nhất chỉ/ưng trảo chỉ phân biệt bằng hướng cánh tay).',
         fix='Thêm xương ngón (ít nhất ngón trỏ) vào rig tay nếu cần cử chỉ ngón; không thì chấp nhận tay mitten', priority='P2 sửa sau cùng'),
    dict(prefix='K.retarget_ready', cause='Rig chưa sẵn sàng retarget — xem các mục K.* để biết thiếu gì.',
         fix='python3 rigclaude.py retarget-check {f}  (xem phủ Mixamo/CMU, vai trò thiếu, cặp L/R)', priority='P1 sửa sau đó'),
    dict(prefix='K.mixamo', cause='Vấn đề phủ xương Mixamo — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P1 sửa sau đó'),
    dict(prefix='K.cmu', cause='Vấn đề phủ xương CMU — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f} --ref cmu', priority='P1 sửa sau đó'),
    dict(prefix='K.missing', cause='Thiếu xương/vai trò — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P0 sửa trước'),
    dict(prefix='K.extra', cause='Xương thừa ngoài chuẩn — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P2 sửa sau cùng'),
    dict(prefix='K.hierarchy', cause='Vấn đề hierarchy — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P2 sửa sau cùng'),
    dict(prefix='K.name', cause='Vấn đề tên xương/cặp L/R — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P1 sửa sau đó'),
    dict(prefix='K.finger', cause='Vấn đề xương ngón tay — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P2 sửa sau cùng'),
    dict(prefix='K.', cause='Lỗi sẵn sàng retarget — xem chi tiết từng mục nhóm K.',
         fix='python3 rigclaude.py retarget-check {f}', priority='P1 sửa sau đó'),
    # --- Bo sung cho nhom cu (cac muc truoc day chi khop luat chung) ---
    dict(prefix='W.contact_walk_L', cause='Chân trái chạm đất ít lúc Walk — chân trái bay nhiều hơn chân phải, dáng đi khập khiễng.',
         fix='python3 rigclaude.py footplant {f}  (xem planted% từng bên); kéo dài phase chạm đất chân trái', priority='P1 sửa sau đó'),
    dict(prefix='D.knee_flex_max', cause='Gối gập quá 140° — ngồi xổm sâu, LBS giãn/lật vùng gối.',
         fix='Kẹp góc gập gối tối đa 140° trong clip đó (Blender Graph Editor: clamp key LowerLeg)', priority='P1 sửa sau đó'),
    dict(prefix='M.elbow_flex_max', cause='Khuỷu gập quá 145° — cẳng tay chạm bắp tay, LBS kẹp xoắn vùng khuỷu.',
         fix='Kẹp góc gập khuỷu tối đa 145° trong clip đó (Blender Graph Editor: clamp key ForeArm)', priority='P1 sửa sau đó'),
    dict(prefix='Y.arm_pen_L', cause='Tay trái xuyên vào thân khi xoay/đá — cổ tay trái nằm trong khối thân (ToanPhongCuoc L 33,5 đỉnh/1000, nghỉ = 0).',
         fix='python3 rigclaude.py armpen {f}  (xem clip/frame nào xuyên) rồi kéo tay ra khỏi thân trong clip xoay đó (Blender: key Hand/Arm xa trục thân hơn khi xoay)', priority='P0 sửa trước'),
    dict(prefix='Y.arm_pen_R', cause='Tay phải xuyên vào thân khi xoay/đá — cổ tay phải nằm trong khối thân (ToanPhongCuoc R 32,0 đỉnh/1000, nghỉ = 0).',
         fix='python3 rigclaude.py armpen {f}  (xem clip/frame nào xuyên) rồi kéo tay ra khỏi thân trong clip xoay đó (Blender: key Hand/Arm xa trục thân hơn khi xoay)', priority='P0 sửa trước'),
    dict(prefix='Y.arm_pen_frames', cause='Nhiều frame cổ tay nằm trong thân — tay xuyên thân kéo dài cả đoạn xoay/đá, không chỉ 1 frame chạm áo (ToanPhongCuoc 29–32% frame).',
         fix='python3 rigclaude.py armpen {f}  rồi sửa toàn bộ đoạn tay xuyên trong clip xoay (kéo quỹ đạo tay ra ngoài vòng thân)', priority='P0 sửa trước'),
    dict(prefix='Y.arm_pen_spin', cause='Tay xuyên thân đúng lúc xoay 360°/đá cao — tay vung theo quán tính xuyên qua thân khi hông xoay nhanh (ToanPhongCuoc xoay 356,7°).',
         fix='python3 rigclaude.py armpen {f}  rồi thêm key trung gian cho tay ở giữa cú xoay (tay ôm sát trước ngực hoặc dang ra ngoài, không để tay quét ngang thân)', priority='P0 sửa trước'),
    dict(prefix='Y.forearm_pen_spin', cause='Cẳng tay lún sâu vào vùng thân trong clip xoay/đá — điểm giữa cẳng tay tới đỉnh thân gần nhất chỉ 10 mm (ToanPhongCuoc R), tức cẳng tay chạm hẳn vào khối thân khi xoay.',
         fix='python3 rigclaude.py armpen {f}  rồi chỉnh khuỷu ra ngoài khi xoay/đá (khuỷu không ép sát sườn trong lúc xoay)', priority='P0 sửa trước'),
    dict(prefix='Y.', cause='Tay xuyên vào thân khi xoay/đá — xem chi tiết từng mục nhóm Y (mật độ đỉnh thân quanh cổ tay, tỉ lệ frame, cẳng tay).',
         fix='python3 rigclaude.py armpen {f}  (đo tay xuyên thân từng clip/từng frame)', priority='P1 sửa sau đó'),
    dict(prefix='Z.knee_asym', cause='Gối trái gập sâu hơn gối phải nhiều — chân trái chịu tải/xoắn lệch (ToanPhongCuoc L 124,1° vs R 92,8°, chênh 31,4°).',
         fix='python3 rigclaude.py legasym {f}  rồi kẹp góc gập gối trái trong clip đó (Blender Graph Editor: clamp key LowerLeg trái về gần biên độ phải)', priority='P0 sửa trước'),
    dict(prefix='Z.slide_asym', cause='Chân trái trượt khi làm trụ, chân phải gần như không trượt — chân trái không plant trong lúc xoay (ToanPhongCuoc L 0,586 m vs R 0,015 m, chênh 28,6%H).',
         fix='python3 rigclaude.py legasym {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái trong clip xoay)', priority='P0 sửa trước'),
    dict(prefix='Z.lift_asym', cause='2 chân nhấc cao thấp khác nhau nhiều — đá lệch biên độ (ToanPhongCuoc L 0,511 m vs R 0,815 m, chênh 0,304 m).',
         fix='python3 rigclaude.py legasym {f}  rồi cân lại biên độ đá 2 chân trong clip đó (key Foot trái/phải)', priority='P1 sửa sau đó'),
    dict(prefix='Z.ankle_twist_asym', cause='Cổ chân trái xoắn lệch so với phải — bàn chân trái vặn khi đá/trụ.',
         fix='python3 rigclaude.py legasym {f}  rồi kiểm key Foot trái trong clip đó (xoắn cổ chân quá mức gây vặn bàn chân)', priority='P1 sửa sau đó'),
    dict(prefix='Z.weight_asym', cause='Weight lệch hẳn sang chân trái — số đỉnh chân trái chiếm ưu thế gấp 2,6× chân phải (2.288 vs 870), áo/vạt váy bị gán nhầm sang chân trái.',
         fix='Blender Weight Paint: cân lại weight vùng vạt áo/háng giữa 2 chân (hoặc gán vạt áo về Hips), rồi xuất lại GLB', priority='P0 sửa trước'),
    dict(prefix='Z.knee_flex_L', cause='Gối trái gập sâu khi làm trụ xoay — gần giới hạn giải phẫu 140° (ToanPhongCuoc 124,1°), chân trụ gập quá sâu dễ biến dạng LBS vùng gối.',
         fix='python3 rigclaude.py legasym {f}  rồi hạ biên độ gập gối trái trong clip xoay (giữ chân trụ thẳng hơn khi xoay)', priority='P1 sửa sau đó'),
    dict(prefix='Z.leg_bonelen_LR', cause='Xương chân trái/phải dài khác nhau lúc nghỉ — 2 chân dài ngắn khác nhau, dáng đi khập khiễng.',
         fix='Kiểm lại rig lúc nghỉ (Blender Edit Mode: đo dài xương 2 chân); nếu do xuất FBX, xuất lại với cùng scale 2 bên', priority='P1 sửa sau đó'),
    dict(prefix='Z.', cause='Biến dạng chân trái — xem chi tiết từng mục nhóm Z (gối/trượt/nhấc/xoắn/weight).',
         fix='python3 rigclaude.py legasym {f}  (so sánh chi tiết chân trái vs phải)', priority='P1 sửa sau đó'),    # --- E: loi mesh (vong 5) ---
    dict(prefix='E.dup_verts', cause='Đỉnh trùng vị trí chưa hàn — mesh xuất từ Blender/Tripo tách đỉnh ở UV seam/hard edge (HT2: 52,0% đỉnh trùng, 7.768/14.948). File nặng gấp đôi số đỉnh cần thiết, skin/lod chậm.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng + xóa mặt trùng + tính lại normal; đo trước/sau)', priority='P1 sửa sau đó'),
    dict(prefix='E.dup_verts_uv', cause='Đỉnh thừa thật — trùng cả vị trí lẫn UV (LHS: 592; ThanDieu: 851). Thừa 100%, không mang chi tiết nào.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn đỉnh trùng — đỉnh này biến mất hoàn toàn sau hàn)', priority='P1 sửa sau đó'),
    dict(prefix='E.dup_tris', cause='Tam giác trùng (cùng 3 đỉnh sau khi hàn) — mặt đúp che lỗ hở bên dưới (HT2: 2; ThanDieu: 196). Xóa 1 cái sẽ lộ lỗ, cần vá sau.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (xóa mặt trùng; rồi kiểm lại E.boundary_weld — lỗ lộ ra cần Fill trong Blender)', priority='P1 sửa sau đó'),
    dict(prefix='E.degen', cause='Mặt suy biến (diện tích ≈ 0) — normal không xác định, gây sọc đen/vệt sáng khi render (ThanDieu: 2.347 mặt diện tích đúng 0).',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (xóa mặt suy biến); nếu còn: Blender Mesh > Clean Up > Delete Loose + Degenerate Dissolve', priority='P0 sửa trước'),
    dict(prefix='E.degen_weld', cause='Mặt sụp đổ sau khi hàn — tam giác có 2 đỉnh trùng nhau (ThanDieu: 2.347). Rác từ lúc xuất/convert, không có hình học thật.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (xóa mặt sụp đổ sau hàn)', priority='P0 sửa trước'),
    dict(prefix='E.boundary_raw', cause='Cạnh biên THÔ quá nhiều (boss1 12_sgyz: 24.326; HT2: 13.580) — mesh chưa hàn, gồm UV seam (bình thường) + lỗ hở thật. Cần xem số SAU HÀN mới biết lỗ thật.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn rồi đo lại); xem mục E.boundary_weld để biết lỗ thật còn lại', priority='P2 sửa sau cùng'),
    dict(prefix='E.boundary_weld', cause='Lỗ hở thật sau khi hàn — cạnh biên còn lại sau khi đã hàn hết UV seam (boss1 v4_fixed: 52). Nhìn xuyên vào trong ở góc khuất.',
         fix='Blender: Edit Mode > Select > Select Loops > Select Boundary Loop > Fill (F), rồi xuất lại GLB', priority='P1 sửa sau đó'),
    dict(prefix='E.nonman_raw', cause='Cạnh non-manifold THÔ — cạnh thuộc > 2 tam giác (ThanDieu: 124). Vùng mesh chồng đúp, boolean/subdivide sẽ lỗi.',
         fix='Blender: Mesh > Clean Up > Delete Loose; vùng chồng đúp thì xóa mặt thừa tay, rồi xuất lại', priority='P1 sửa sau đó'),
    dict(prefix='E.nonman_weld', cause='Cạnh non-manifold SAU HÀN — cạnh thuộc > 2 tam giác ngay cả sau khi hàn (HT2: 5; ThanDieu: 378). Mesh chồng đúp thật, không phải do đỉnh chưa hàn.',
         fix='Blender: chọn cạnh non-manifold (Select > Select All by Trait > Non Manifold) rồi xóa/sửa mặt thừa', priority='P0 sửa trước'),
    dict(prefix='E.isolated', cause='Đỉnh cô lập không thuộc tam giác nào — rác từ lúc xuất, làm tăng dung lượng vô ích.',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (đỉnh cô lập không được giữ lại khi hàn); hoặc Blender Mesh > Clean Up > Delete Loose', priority='P2 sửa sau cùng'),
    dict(prefix='E.islands_raw', cause='Số đảo THÔ quá nhiều (boss1 12_sgyz: 1.781; HT2: 1.003) — mesh vỡ thành nhiều mảnh theo chỉ số thô, chủ yếu do đỉnh chưa hàn (UV seam tách mảnh).',
         fix='python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn: HT2 1.003 đảo -> 1; boss1 1.819 -> 4); xem E.islands_weld để biết mảnh rời thật', priority='P1 sửa sau đó'),
    dict(prefix='E.islands_weld', cause='Mảnh rời thật sau khi hàn — nhiều hơn 5 mảnh rời độc lập (thân + phụ kiện rời là bình thường, quá nhiều là mesh vỡ).',
         fix='Kiểm từng mảnh rời trong Blender (Separate by Loose Parts): mảnh rác thì xóa, mảnh thuộc thân thì Merge By Distance', priority='P2 sửa sau cùng'),
    dict(prefix='E.inv_normals', cause='Mặt có normal ngược hướng hình học (ThanDieu: 394; boss1 12_sgyz: 136) — vùng đó tối/sáng sai, có thể do lật mặt khi xuất.',
         fix='Blender: Edit Mode > Mesh > Normals > Recalculate Outside (Shift+N); mặt nào vẫn ngược thì Flip Normals tay', priority='P1 sửa sau đó'),
    dict(prefix='E.winding', cause='Chiều mặt (winding) không nhất quán — cạnh chung được 2 tam giác duyệt cùng chiều, 1 mặt bị lật (HT2: 10 — khớp số liệu cũ; ThanDieu: 721). Nhìn từ ngoài sẽ trong suốt.',
         fix='Blender: Recalculate Normals (Shift+N); mặt nào vẫn lật thì Flip Normals tay', priority='P1 sửa sau đó'),
    dict(prefix='E.selfx', cause='Tam giác tự cắt nhau (xuyên sâu > 0,5 mm) — 2 vùng mesh xuyên qua nhau (vd. áo xuyên vào thân), thấy rõ khi nhân vật cử động.',
         fix='Blender: Sculpt/Edit Mode đẩy vùng xuyên ra ngoài (áo rộng hơn thân 1–2 mm); kiểm lại bằng rigclaude.py meshcheck {f}', priority='P0 sửa trước'),
    dict(prefix='E.uv_missing', cause='Tam giác không có UV — thuộc primitive không có TEXCOORD_0, vùng đó không có texture (hiện màu trơn).',
         fix='Blender UV Editor: unwrap vùng đó (Smart UV Project hoặc Unwrap) rồi xuất lại', priority='P1 sửa sau đó'),
    dict(prefix='E.uv_out', cause='UV ngoài [0,1] — chỉ lỗi nếu texture không lặp (wrap); nếu texture lặp thì vô hại.',
         fix='Blender UV Editor: Scale UV về trong [0,1] (Pack Islands) nếu texture không lặp', priority='P2 sửa sau cùng'),
    dict(prefix='E.uv_zero', cause='Tam giác UV diện tích 0 — texture bị kéo thành vệt ở vùng đó (boss1: 17; ThanDieu: 14).',
         fix='Blender UV Editor: unwrap lại vùng đó, tránh đảo UV chồng lên 1 điểm', priority='P1 sửa sau đó'),
    dict(prefix='E.uv_overlap', cause='Tam giác UV chồng nhau từng phần (boss1 v4_fixed: 432; ThanDieu: 543) — 2 vùng khác nhau xài chung vùng texture, vẽ chi tiết sẽ lem sang nhau. (Mirror giống hệt nhau đã loại.)',
         fix='Blender UV Editor: di chuyển đảo UV chồng ra chỗ trống (Pack Islands với Margin), rồi bake lại texture', priority='P1 sửa sau đó'),
    dict(prefix='E.aspect', cause='Tam giác quá dài/mảnh (tỉ lệ cạnh > 20) — shading sọc, mô phỏng vải/khăn lỗi (ThanDieu từng có 2.278 nhưng toàn là mặt suy biến, đã tách riêng sang E.degen).',
         fix='Blender: Remesh/Retopology vùng đó (Voxel Remesh hoặc Retopo thủ công) để tam giác đều hơn', priority='P2 sửa sau cùng'),
    dict(prefix='E.texel', cause='Mật độ texel không đều giữa các primitive — vùng nét gấp nhiều lần vùng khác (chỉ phân biệt khi file có nhiều mesh/prim).',
         fix='Blender UV Editor: cân tỉ lệ các đảo UV (Average Islands Scale), rồi Pack Islands', priority='P2 sửa sau cùng'),
    dict(prefix='E.', cause='Lỗi mesh (đỉnh/mặt/cạnh/UV/tự cắt) — xem chi tiết từng mục nhóm E.',
         fix='python3 rigclaude.py meshcheck {f}  (bảng chi tiết) rồi python3 rigclaude.py meshfix {f} {f}_meshfix.glb  (hàn + xóa mặt lỗi + tính lại normal)', priority='P1 sửa sau đó'),
]


# Luật riêng "lỗi thường gặp của boss1" — ngưỡng nhận diện + nguyên nhân + lệnh sửa.
# (id luật, mục áp dụng, điều kiện trên số đo, nguyên nhân, lệnh sửa, ưu tiên)
BOSS_RULES = [
    dict(rule='BOSS_ARMPIT', cid='T.seam_armpit',
         cond='số tia xuyên khe nách lúc nghỉ ≥ 6/20 (v2 gốc: Punch 15/20, Slash 15/20; sau vá gusset: Punch 12/6, Slash 5/8)',
         cause='Rách nách boss1: nách không có gusset, weight UpperArm/Chest không chia đều nên tay giơ là hở khe.',
         fix='Vá gusset nách (thêm tam giác nối nách–thân, weight UpperArm/Chest 50/50) rồi python3 rigclaude.py fix {f} {f}_fixed.glb --mode weld',
         priority='P0 sửa trước'),
    dict(rule='BOSS_LEGGAP', cid='T.seam_legs',
         cond='số tia xuyên khe chân ≥ 14/21 (3 mức y=0,12/0,16/0,20 m)',
         cause='Khe chân boss1 hở: 2 chân tách nhau, không có tấm che phủ khe háng.',
         fix='Thêm tấm che apron (x ±0,09 m, z 0,35→0,05 m, weight Hips) như tấm v2, rồi kiểm lại T.apron_cover',
         priority='P0 sửa trước'),
    dict(rule='BOSS_APRON_BLUR', cid='T.apron_texel',
         cond='cạnh texel tấm che < 100×100 (v4_opt chỉ 41×41 texel cho tấm 0,18×0,30 m trên texture 1024²)',
         cause='Mờ apron boss1: đảo UV của tấm che chỉ chiếm 0,16% texture 1024² nên texture bị kéo mờ.',
         fix='Blender UV Editor: phóng to đảo UV tấm che lên ≥100×100 texel, hoặc python3 rigclaude.py optimize {f} {f}_opt.glb --tex 2048',
         priority='P1 sửa sau đó'),
    dict(rule='BOSS_ATTACK_HAND', cid='H.wrist_twist',
         cond='xoắn cổ tay trong clip Attack_* ≥ 25° (WARN) / ≥ 45° (FAIL)',
         cause='Tay Attack biến dạng boss1: key Hand trong Attack_Punch/Attack_Slash xoắn trục quá mức, cổ tay vặn khi đấm/chém.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation kẹp twist cổ tay); kiểm key Hand.L/Hand.R trong clip Attack đó',
         priority='P1 sửa sau đó'),
    dict(rule='BOSS_ANKLE_WALK', cid='H.ankle_walk',
         cond='mắt cá thấp nhất lúc Walk ngoài khoảng 0,02–0,09 m (chuẩn v2: 0,055 m cả 2 chân)',
         cause='Mắt cá Walk không chạm đất boss1: bàn chân lơ lửng hoặc cắm đất, plant/ground của clip Walk chưa đúng.',
         fix='python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant + ground cho clip Walk)',
         priority='P0 sửa trước'),
    dict(rule='HT2_LEFT_SLIDE', cid='L.slide_L', file='hoathuong2',
         cond='chân trái trượt ≥ 40%H ở file Hòa Thượng 2 (ThatThapNhiQuyenPhap L 54,9%)',
         cause='Chân trái Hòa Thượng 2 trượt: clip tại chỗ nhưng chân trái không plant, trượt gấp 1,6× chân phải (DichCanKinh L 0,390 m vs R 0,242 m).',
         fix='python3 rigclaude.py footslide {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái)',
         priority='P0 sửa trước'),
    dict(rule='HT2_WRIST_STIFF', cid='M.wrist_stiff', file='hoathuong2',
         cond='≥ 10 (clip, bên) tay đơ ở file Hòa Thượng 2 (18/30: xoắn cổ tay 0,0° cả 12 clip procedural)',
         cause='Tay đơ cứng Hòa Thượng 2: 12 clip procedural không có key xoay cổ tay độc lập — bàn tay quay như khối cứng theo cẳng tay.',
         fix='Thêm key xoay cổ tay (Hand) vào clip procedural trong Blender; kiểm bằng python3 rigclaude.py wrist {f}',
         priority='P0 sửa trước'),
    dict(rule='HT2_CLIP_POP', cid='C.pop_max', file='hoathuong2',
         cond='pop chuyển clip ≥ 1000 mm ở file Hòa Thượng 2 (Death→DichCanKinh 1.630 mm)',
         cause='Pop chuyển clip Hòa Thượng 2: tư thế kết thúc khác hẳn tư thế bắt đầu (Death gục xuống, _FBX T-pose).',
         fix='python3 rigclaude.py clipdiff --all {f}  rồi thêm crossfade 0,25 s giữa các clip trong game',
         priority='P0 sửa trước'),
    dict(rule='HT2_FBX_POP', cid='V.pop_max', file='hoathuong2',
         cond='pop góc ≥ 40°/frame ở file Hòa Thượng 2 (LaHanThapBatMon RightForeArm 52°)',
         cause='Giật interpolation Hòa Thượng 2: key mocap _FBX nhảy 52° trong 1 frame ở cẳng tay phải.',
         fix='python3 rigclaude.py interp {f}  rồi làm mượt key RightForeArm (Blender Graph Editor > Smooth Keys)',
         priority='P0 sửa trước'),
    dict(rule='HT2_ELBOW_WALK', cid='M.elbow_range_walk', file='hoathuong2',
         cond='biên độ khuỷu Walk ≤ 10° ở file Hòa Thượng 2 (3,9°)',
         cause='Tay treo cứng lúc Walk Hòa Thượng 2: khuỷu gần như không gập/duỗi theo nhịp bước.',
         fix='Thêm vung tay vào clip Walk gốc (khuỷu gập/duỗi ~40° theo nhịp bước)',
         priority='P0 sửa trước'),
    dict(rule='HT2_DEATH_POP', cid='C.pop_proc', file='hoathuong2',
         cond='pop procedural↔procedural ≥ 1000 mm ở file Hòa Thượng 2 (Death→DichCanKinh 1.630 mm, đầu gục xuống)',
         cause='Death Hòa Thượng 2 kết thúc ở tư thế gục xuống, clip sau bắt đầu đứng thẳng — đầu lệch 1.630 mm.',
         fix='Sửa tư thế kết thúc Death về tư thế gốc, hoặc thêm crossfade riêng cho chuyển Death→clip đứng',
         priority='P0 sửa trước'),    dict(rule='HT2_HIPS_UNIT', cid='U.hips_range', file='hoathuong2',
         cond='biên độ Hips y mọi clip ≥ 1,5×H ở file Hòa Thượng 2 (lỗi ×100 vòng 15 clip: 0,462 cm đọc thành 0,462 m)',
         cause='Lỗi position Hòa Thượng 2: Hips lệch đơn vị ×100 — nhân vật bay lên hàng chục mét.',
         fix='python3 rigclaude.py posfix {f} --apply {f}_posfix.glb  (chia 100 translation của Hips)',
         priority='P0 sửa trước'),
    dict(rule='HT2_LOOP_IDLE', cid='U.loop_close', file='hoathuong2',
         cond='lệch đầu–cuối clip Idle ≥ 50 mm ở file Hòa Thượng 2',
         cause='Loop Idle Hòa Thượng 2 không khép: chạy lặp sẽ giật 1 cái mỗi vòng.',
         fix='python3 rigclaude.py loopfix {f} --apply {f}_loopfix.glb  (nối 5 frame cuối về tư thế đầu)',
         priority='P0 sửa trước'),
    dict(rule='HT2_ARM_PEN_SPIN', cid='Y.arm_pen_spin', file='hoathuong2',
         cond='mật độ đỉnh thân quanh cổ tay trong clip xoay/đá ≥ 25/1000 ở file Hòa Thượng 2 (ToanPhongCuoc 33,5/1000)',
         cause='Tay xuyên thân khi xoay 360° Hòa Thượng 2: tay vung theo quán tính xuyên qua thân lúc Toàn Phong Cước xoay (cổ tay nằm trong khối thân 29–32% frame).',
         fix='python3 rigclaude.py armpen {f}  rồi thêm key trung gian cho tay ở giữa cú xoay (tay ôm sát trước ngực hoặc dang ra ngoài)',
         priority='P0 sửa trước'),
    dict(rule='HT2_LEG_L_DEFORM', cid='Z.slide_asym', file='hoathuong2',
         cond='chênh trượt chân L/R ≥ 10%H ở file Hòa Thượng 2 (ToanPhongCuoc L 0,586 m vs R 0,015 m, chênh 28,6%H)',
         cause='Biến dạng chân trái Hòa Thượng 2: chân trái làm trụ xoay nhưng trượt 0,586 m (gấp 39× chân phải) + gối gập 124,1° vs 92,8° — chân trụ sụp/trượt khi xoay.',
         fix='python3 rigclaude.py legasym {f}  rồi python3 rigclaude.py fix {f} {f}_fixed.glb  (fix_animation plant chân trái trong clip xoay); kiểm lại Z.knee_asym',
         priority='P0 sửa trước'),
]


def diagnose(cid, group, status, value, detail, clip, ctype, fname='boss.glb'):
    """Trả dict chẩn đoán cho 1 mục FAIL/WARN, hoặc None nếu không có luật nào khớp.
    Luật BOSS_* được thử trước (khớp đúng mục + vượt ngưỡng nhận diện), rồi luật chung
    theo tiền tố id dài nhất. {f} trong lệnh fix được thay bằng tên file thật."""
    v = _num(value)
    for b in BOSS_RULES:
        if b['cid'] != cid: continue
        if 'file' in b and b['file'].lower() not in fname.lower(): continue
        hit = False
        if b['rule'] == 'BOSS_ARMPIT' and v is not None and v >= 6: hit = True
        elif b['rule'] == 'BOSS_LEGGAP' and v is not None and v >= 14: hit = True
        elif b['rule'] == 'BOSS_APRON_BLUR' and v is not None and v < 100: hit = True
        elif b['rule'] == 'BOSS_ATTACK_HAND' and v is not None and v >= 25 and clip and clip.startswith('Attack'): hit = True
        elif b['rule'] == 'BOSS_ANKLE_WALK' and v is not None and (v > 0.09 or v < 0.02): hit = True
        elif b['rule'] == 'HT2_LEFT_SLIDE' and v is not None and v >= 40: hit = True
        elif b['rule'] == 'HT2_WRIST_STIFF' and v is not None and v >= 10: hit = True
        elif b['rule'] == 'HT2_CLIP_POP' and v is not None and v >= 1000: hit = True
        elif b['rule'] == 'HT2_FBX_POP' and v is not None and v >= 40: hit = True
        elif b['rule'] == 'HT2_ELBOW_WALK' and v is not None and v <= 10: hit = True
        elif b['rule'] == 'HT2_DEATH_POP' and v is not None and v >= 1000: hit = True
        elif b['rule'] == 'HT2_HIPS_UNIT' and v is not None and v >= 1.5: hit = True
        elif b['rule'] == 'HT2_LOOP_IDLE' and v is not None and v >= 50 and clip == 'Idle': hit = True
        elif b['rule'] == 'HT2_ARM_PEN_SPIN' and v is not None and v >= 25: hit = True
        elif b['rule'] == 'HT2_LEG_L_DEFORM' and v is not None and v >= 10: hit = True
        if hit:
            return dict(rule=b['rule'], cause=b['cause'], fix=b['fix'].format(f=fname),
                        priority=b['priority'], cond=b['cond'])
    best = None
    for r in DIAG_RULES:
        if cid.startswith(r['prefix']) and (best is None or len(r['prefix']) > len(best['prefix'])):
            best = r
    if not best: return None
    return dict(rule='GEN_' + best['prefix'].rstrip('.').replace('.', '_'),
                cause=best['cause'], fix=best['fix'].format(f=fname), priority=best['priority'])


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


def check_animations(glb, sm, rig, R, roles, seg, dom, fps_mesh=15, fps_bone=30, want_images=True, TH=None, ROM=None):
    # TH/ROM là tham số để --type monster có thể nhân ngưỡng (mặc định = ngưỡng toàn cục).
    if TH is None: TH = globals()['TH']
    if ROM is None: ROM = globals()['ROM']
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
# T — VẾT RÁCH / KHE HỞ (raycast thật, numpy, không cần Blender)
# Tia bắn từ mặt trước (+Z, nhân vật nhìn về +Z) đi ngược -Z; tia "xuyên" = 0 lần chạm
# mesh. Nách: cửa sổ giữa mép thân và mép trong cánh tay ở 4 mức cao dưới vai,
# 5 tia/mức = 20 tia/bên (đúng mẫu 20 tia/vùng của vòng v2). Khe chân: 7 tia × 3 mức
# y=0,12/0,16/0,20 m (mức tuyệt đối theo vòng v2; H boss1 = 1,000 m).
# ----------------------------------------------------------------------------
def _ray_hit_counts(v0, v1, v2, origins, dirs):
    """Möller–Trumbore vector hoá: số lần chạm mesh của mỗi tia (chunk 16 tia)."""
    e1 = v1 - v0; e2 = v2 - v0
    out = np.zeros(len(origins), int)
    for s in range(0, len(origins), 16):
        o = origins[s:s + 16]; d = dirs[s:s + 16]
        p = np.cross(d[:, None, :], e2[None, :, :])
        det = np.einsum('mnj,nj->mn', p, e1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = o[:, None, :] - v0[None, :, :]
        u = np.einsum('mnj,mnj->mn', tv, p) * inv
        q = np.cross(tv, e1[None, :, :])
        vv = np.einsum('mnj,mj->mn', q, d)
        vv = vv * inv
        t = np.einsum('mnj,nj->mn', q, e2) * inv
        hit = ok & (u >= -1e-9) & (u <= 1 + 1e-9) & (vv >= -1e-9) & (u + vv <= 1 + 1e-9) & (t > 1e-9)
        out[s:s + 16] = hit.sum(1)
    return out


APRON_KEYS = ('apron', 'tam', 'che', 'vay', 'skirt', 'loin', 'cloth', 'panel')


def _find_apron(glb, sm):
    """Tìm tấm che: primitive/material riêng có tên chứa apron/tấm/váy/…; nếu không có,
    dùng vùng mesh trước thân dưới (tâm tam giác y∈[0,25H, 0,55H], z>0,02, |x|<0,10H).
    Trả dict(tris, kind, mat, uv_area, tex_w, tex_h) hoặc None. UV + texture được tính
    cho cả 2 trường hợp (primitive riêng dùng texture của material đó; vùng fallback
    dùng UV + texture baseColor của material thân)."""
    H = sm.height; g = glb.g
    tris = None; kind = None; mat = None; owner = None  # owner = (mi, pi, off) của prim chứa tris
    for (mi, pi, off, n) in sm.prims:
        p = g['meshes'][mi]['primitives'][pi]
        mn = (g['materials'][p['material']].get('name', '') if p.get('material') is not None else '')
        if any(k in mn.lower() for k in APRON_KEYS):
            m = (sm.F >= off) & (sm.F < off + n)
            tris = np.where(m.all(1))[0]; kind = 'primitive'; mat = mn; owner = (mi, pi, off)
            break
    if tris is None:
        C = sm.P[sm.F].mean(1)
        m = (C[:, 1] > 0.25 * H) & (C[:, 1] < 0.55 * H) & (C[:, 2] > 0.02) & (np.abs(C[:, 0]) < 0.10 * H)
        if m.sum() >= 20:
            tris = np.where(m)[0]; kind = 'region'; mat = 'vùng trước thân dưới'
            # prim chứa đa số tam giác của vùng (thường là prim thân đầu tiên)
            owner = sm.prims[0]
    if tris is None or len(tris) == 0: return None
    uv_area = None; tex_w = tex_h = None
    mi, pi, off = owner[0], owner[1], owner[2]
    p = g['meshes'][mi]['primitives'][pi]
    at = p['attributes']
    if 'TEXCOORD_0' in at:
        UV = glb.acc(at['TEXCOORD_0']).astype(float)
        local = sm.F[tris] - off
        ok = (local >= 0).all(1) & (local < len(UV)).all(1)
        if ok.any():
            ua = UV[local[ok, 1]] - UV[local[ok, 0]]; ub = UV[local[ok, 2]] - UV[local[ok, 0]]
            uv_area = float(np.abs(ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]).sum() / 2)
    # kích thước texture baseColor của material đó (pbrMetallicRoughness.baseColorTexture)
    try:
        from PIL import Image
        img_idx = None
        if p.get('material') is not None:
            mt = g['materials'][p['material']]
            tx = (mt.get('pbrMetallicRoughness', {}).get('baseColorTexture') or {}).get('index')
            if tx is not None: img_idx = g['textures'][tx].get('source')
        if img_idx is None and g.get('images'): img_idx = 0
        if img_idx is not None:
            im = g['images'][img_idx]; bv = g['bufferViews'][im['bufferView']]
            tex_w, tex_h = Image.open(io.BytesIO(glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']])).size
    except Exception:
        tex_w = tex_h = None
    return dict(tris=tris, kind=kind, mat=mat, uv_area=uv_area, tex_w=tex_w, tex_h=tex_h)


def check_tears(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'T'; H = sm.height; P = sm.P; F = sm.F
    anims = {a.get('name'): a for a in glb.g.get('animations', [])}

    def posed(name):
        if name not in anims: return None, None
        an = anims[name]; t = rig.duration(an) / 2
        ov = rig.sample(an, t)
        return rc.lbs(P, sm.J, sm.W, rig.skin_mats(ov)), joint_world(rig, ov)
    poses = {'rest': (P, joint_world(rig, {}))}
    for nm in ('Attack_Punch', 'Attack_Slash', 'Walk'):
        X, Wm = posed(nm)
        if X is not None: poses[nm] = (X, Wm)
    torso_ks = [roles[r] for r in ('hips', 'spine', 'chest', 'neck') if r in roles]

    def ray_front(X, xs, ys):
        z0 = float(X[:, 2].max()) + 0.05 * H
        o = np.array([[x, y, z0] for x, y in zip(xs, ys)])
        return _ray_hit_counts(X[F[:, 0]], X[F[:, 1]], X[F[:, 2]], o, np.tile([0, 0, -1.0], (len(o), 1)))

    # ---- khe nách: 20 tia/bên (4 mức × 5 tia) ở tư thế nghỉ + giữa clip Attack ----
    armpit = {}
    for pname, (X, Wm) in poses.items():
        if pname not in ('rest', 'Attack_Punch', 'Attack_Slash'): continue
        for s in ('L', 'R'):
            sk, uk = roles.get('shoulder_' + s), roles.get('upperarm_' + s)
            lk = roles.get('lowerarm_' + s)
            if sk is None or uk is None or lk is None: continue
            # 4 mức dọc theo cánh tay (vai→khuỷu) — đúng cả khi tay giơ lên lúc Attack
            sh = Wm[sk][:3, 3]; el = Wm[lk][:3, 3]
            pierce = 0; tot = 0
            for f in (0.15, 0.35, 0.55, 0.75):
                ylev = float(sh[1] + f * (el[1] - sh[1]))
                near = np.abs(X[:, 1] - ylev) < 0.02 * H
                tm = near & np.isin(dom, torso_ks) & (X[:, 2] > 0)
                am = near & (dom == uk)
                if not tm.any() or not am.any(): continue  # không có đỉnh để xác định cửa sổ
                w_t = float(np.abs(X[tm, 0]).max())
                arm_in = float(np.abs(X[am, 0]).min())
                if arm_in <= w_t + 0.005 * H:
                    tot += 5  # tay áp sát thân: khe đã đóng, tính 0 tia xuyên / 5 tia
                    continue
                xs = np.linspace(w_t + 0.002, arm_in - 0.002, 5)
                hits = ray_front(X, xs, [ylev] * 5)
                pierce += int((hits == 0).sum()); tot += 5
            armpit[(pname, s)] = (pierce, tot)
            # ca tự sinh X.region: nách từng bên × từng tư thế
            if tot:
                warn, fail = (TH_T['armpit_warn'], TH_T['armpit_fail']) if pname == 'rest' else \
                    (TH_T['armpit_mid_warn'], TH_T['armpit_mid_fail'])
                st = 'PASS' if pierce < warn else 'WARN' if pierce < fail else 'FAIL'
                R.add(f'X.region.armpit_{s}_{pname}', 'X', f'Khe nách {s} ({pname})', st,
                      f'{pierce}/{tot} tia', detail=f'{pierce}/{tot} tia xuyên',
                      clip=pname if pname != 'rest' else None)
    if armpit:
        rest = {s: armpit.get(('rest', s), (0, 0)) for s in ('L', 'R')}
        worst_s = max(rest, key=lambda s: rest[s][0])
        worst, wtot = rest[worst_s]
        st = 'PASS' if worst < TH_T['armpit_warn'] else 'WARN' if worst < TH_T['armpit_fail'] else 'FAIL'
        det = '; '.join(f'{pn} {s}: {c}/{t}' for (pn, s), (c, t) in sorted(armpit.items()))
        R.add('T.seam_armpit', G, 'Tia xuyên khe nách lúc nghỉ (mỗi bên /20)', st, f'{worst}/{wtot}',
              detail=det + ' — FAIL>10, WARN>5 tia/bên (v2 gốc Punch/Slash 15/20)')
    else:
        R.add('T.seam_armpit', G, 'Tia xuyên khe nách lúc nghỉ (mỗi bên /20)', 'INFO', 'không đo được',
              'Thiếu xương Shoulder/UpperArm/LowerArm nên không xác định được cửa sổ nách')
    # ---- khe chân: 7 tia × 3 mức y=0,12/0,16/0,20 m ----
    leg_levels = [0.12, 0.16, 0.20]
    xs_leg = np.linspace(-0.05, 0.05, 7)
    leg_rest = {}; leg_walk = None
    for ylev in leg_levels:
        hits = ray_front(P, xs_leg, [ylev] * 7)
        leg_rest[ylev] = int((hits == 0).sum())
        R.grade(f'X.region.legs_y{ylev:.2f}', 'X', f'Khe chân mức y={ylev:.2f} m', leg_rest[ylev], 5, 6,
                '{:.0f}/7', detail=f'{leg_rest[ylev]}/7 tia xuyên (mặt trước)')
    if 'Walk' in poses:
        Xw = poses['Walk'][0]; tot = 0
        for ylev in leg_levels:
            hits = ray_front(Xw, xs_leg, [ylev] * 7); tot += int((hits == 0).sum())
        leg_walk = tot
    tot_leg = sum(leg_rest.values())
    R.grade('T.seam_legs', G, 'Tia xuyên khe giữa 2 chân (mặt trước, /21)', tot_leg,
            TH_T['legs_warn'], TH_T['legs_fail'], '{:.0f}/21',
            detail='; '.join(f'y={y:.2f}m: {c}/7' for y, c in leg_rest.items()) +
            (f'; giữa Walk: {leg_walk}/21 tia xuyên' if leg_walk is not None else '') +
            ' — FAIL>18, WARN>14 tia')
    # ---- tấm che + texel UV ----
    ap = _find_apron(glb, sm)
    if ap is None:
        R.add('T.apron_cover', G, 'Tấm che phủ kín khe chân', 'INFO', 'không có tấm che',
              'Không tìm thấy primitive/material tấm che, cũng không có vùng mesh trước thân dưới đủ lớn')
        R.add('T.apron_texel', G, 'Mật độ texel UV của tấm che', 'INFO', 'không có tấm che',
              'Không có tấm che nên không đo được texel (v4_opt mờ vì chỉ 41×41 texel)')
        R.add('X.region.apron', 'X', 'Tấm che (vùng trước thân dưới)', 'INFO', 'không có tấm che',
              'Không có primitive tấm che riêng để đo theo từng mức')
    else:
        # Chỉ tấm che RIÊNG (primitive/material) mới đo độ phủ: vùng fallback ở y 0,25–0,55H
        # không phủ tới khe chân (y 0,12–0,20 m) nên không được tính là tấm che.
        if ap['kind'] == 'region':
            R.add('T.apron_cover', G, 'Tấm che phủ kín khe chân', 'INFO', 'không có tấm che riêng',
                  'Chỉ có vùng mesh trước thân dưới (không phải tấm che riêng) — vùng này ở y 0,25–0,55H, '
                  'không phủ tới khe chân y 0,12–0,20 m nên không đo độ phủ')
        else:
            v0a, v1a, v2a = P[F[ap['tris'], 0]], P[F[ap['tris'], 1]], P[F[ap['tris'], 2]]
            cov = 0; per_level = {}
            for ylev in leg_levels:
                z0 = float(P[:, 2].max()) + 0.05 * H
                o = np.array([[x, ylev, z0] for x in xs_leg])
                hits = _ray_hit_counts(v0a, v1a, v2a, o, np.tile([0, 0, -1.0], (len(o), 1)))
                per_level[ylev] = int((hits > 0).sum()); cov += per_level[ylev]
                R.grade(f'X.region.apron_y{ylev:.2f}', 'X', f'Tấm che phủ khe chân y={ylev:.2f} m',
                        per_level[ylev] / 7, 0.80, 0.50, '{:.0%}', detail=f'{per_level[ylev]}/7 tia bị chặn',
                        higher_bad=False)
            R.grade('T.apron_cover', G, 'Tấm che phủ kín khe chân', cov / 21,
                    TH_T['apron_cover_warn'], TH_T['apron_cover_fail'], '{:.0%}',
                    detail=f'{cov}/21 tia bị tấm che ({ap["kind"]}: {ap["mat"]}) chặn; ' +
                    '; '.join(f'y={y:.2f}m: {c}/7' for y, c in per_level.items()) +
                    ' — PASS≥80%, WARN<80%, FAIL<50%', higher_bad=False)
        if ap['uv_area'] is not None and ap['tex_w'] and ap['tex_h']:
            side = math.sqrt(ap['uv_area'] * ap['tex_w'] * ap['tex_h'])
            st = 'PASS' if side >= TH_T['apron_texel_warn'] else \
                 'WARN' if side >= TH_T['apron_texel_fail'] else 'FAIL'
            R.add('T.apron_texel', G, 'Mật độ texel UV của tấm che', st, f'{side:.0f}×{side:.0f} texel',
                  detail=f'UV {ap["uv_area"]:.4f} × texture {ap["tex_w"]}×{ap["tex_h"]} '
                  f'({ap["kind"]}: {ap["mat"]}) — WARN<100×100, FAIL<50×50 (v4_opt: 41×41)'
                  + (' — số này đo trên VÙNG trước thân dưới, không phải tấm che riêng 0,18×0,30 m'
                     if ap['kind'] == 'region' else ''))
        else:
            R.add('T.apron_texel', G, 'Mật độ texel UV của tấm che', 'INFO', 'không đo được',
                  'Có tấm che nhưng thiếu UV hoặc không đọc được kích thước texture (cần Pillow)')


# ----------------------------------------------------------------------------
# H — TAY/CHÂN + X — CA TỰ SINH THEO XƯƠNG × CLIP (APG)
# H đo trên skeleton + clip (lấy mẫu 10 fps, chỉ dùng ma trận xương — không skin lại
# mesh nên nhanh). X.clip: mỗi clip 5 ca (xoắn cổ tay / gập ngược / tay xuyên thân /
# mắt cá / co giãn xương). X.bone: mỗi xương 1 ca (góc xoay lớn nhất mọi clip / giới
# hạn ROM của vai trò đó). Quadruped: H.elbow/knee tách fore (tay = chân trước) /
# hind (chân sau); H.ankle_walk tách fore/hind.
# ----------------------------------------------------------------------------
def _hinge_info(rig, roles, W0, seg):
    """(u, l, e, tên, loại, trục gập local, θ nghỉ, φ nghỉ) cho 4 khớp bản lề — cùng
    định nghĩa trục như nhóm A: khuỷu gập về phía trước bắp tay, gối gập về phía sau đùi."""
    nJ = len(rig.joints); childof = {}
    for k in range(nJ):
        if rig.jparent[k] >= 0: childof.setdefault(rig.jparent[k], []).append(k)
    out = []
    for s in ('L', 'R'):
        for up, lo, kind in (('upperleg', 'lowerleg', 'gối'), ('upperarm', 'lowerarm', 'khuỷu')):
            if f'{up}_{s}' not in roles or f'{lo}_{s}' not in roles: continue
            u, l = roles[f'{up}_{s}'], roles[f'{lo}_{s}']
            e = childof.get(l, [None])[0]
            Ru0 = W0[u][:3, :3] / np.linalg.norm(W0[u][:3, :3], axis=0)
            axis = Ru0.T @ np.array([0, 0, 1.0 if kind == 'khuỷu' else -1.0])
            th0, ph0 = _hinge_state(W0, u, l, e, axis, seg, rig)
            out.append((u, l, e, f'{kind} {s}', kind, axis, th0, ph0))
    return out


def _hinge_state(Wm, u, l, e, axis, seg, rig):
    pu, pl = Wm[u][:3, 3], Wm[l][:3, 3]
    if e is not None: pe = Wm[e][:3, 3]
    elif l in seg: pe = (Wm[l] @ rig.ibm[l] @ np.r_[seg[l][1], 1])[:3]
    else: pe = pl + Wm[l][:3, 1]
    v1, v2 = pl - pu, pe - pl
    x = v1 / (np.linalg.norm(v1) + 1e-12)
    Ru = Wm[u][:3, :3] / np.linalg.norm(Wm[u][:3, :3], axis=0)
    a = Ru @ axis; a = a - (a @ x) * x; a /= np.linalg.norm(a) + 1e-12
    side = np.cross(x, a)
    v = v2 / (np.linalg.norm(v2) + 1e-12)
    return (math.degrees(math.atan2(v @ a, v @ x)),
            math.degrees(math.asin(np.clip(v @ side, -1, 1))))


def _qmul(a, b):
    """Nhân quaternion (x, y, z, w)."""
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def _qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def _twist_about(q_rel, q_rel0, axis_local):
    """Góc xoắn CÓ DẤU (độ) = thành phần xoay của q_rel so với q_rel0 quanh trục axis_local
    (trục cẳng tay trong hệ local của xương cẳng tay). Chỉ lấy xoắn, không lấy gập/vung.
    Góc được wrap về (-180°, 180°] (313° thực chất là -47°). LƯU Ý: giá trị tuyệt đối so
    với bind pose không dùng được làm chỉ số lỗi — tư thế clip (vd. Idle) đã lệch ~47°
    so với bind pose ngay từ frame đầu; chỉ số lỗi phải là BIÊN ĐỘ xoắn trong clip
    (max − min), xem check_limbs()."""
    dq = _qmul(q_rel, _qconj(q_rel0))
    a = 2 * math.degrees(math.atan2(float(np.dot(dq[:3], axis_local)), float(dq[3])))
    return (a + 180) % 360 - 180


def check_limbs(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'H'; Hh = sm.height; nJ = len(rig.joints)
    W0 = joint_world(rig, {})
    ground0 = float(sm.P[:, 1].min())
    rad = {}
    for k, (a0, t0) in seg.items():
        m = dom == k
        if m.sum() > 10: rad[k] = float(np.median(rc.segdist(sm.P[m], a0, t0)))
    hinges = _hinge_info(rig, roles, W0, seg)
    # Bỏ xương con của Root (Hips): độ dài Root→Hips đổi theo root motion, không phải co giãn xương
    bone_len0 = {k: np.linalg.norm(W0[k][:3, 3] - W0[rig.jparent[k]][:3, 3])
                 for k in range(nJ) if rig.jparent[k] >= 0 and rig.jparent[rig.jparent[k]] >= 0}
    # Chuẩn xoắn cổ tay: quay tương đối Hand so với LowerArm lúc nghỉ + trục cẳng tay local
    hand_pairs = []
    for s in ('L', 'R'):
        if f'hand_{s}' in roles and f'lowerarm_{s}' in roles:
            hk, lk = roles[f'hand_{s}'], roles[f'lowerarm_{s}']
            Rf0 = W0[lk][:3, :3] / np.linalg.norm(W0[lk][:3, :3], axis=0)
            Rh0 = W0[hk][:3, :3] / np.linalg.norm(W0[hk][:3, :3], axis=0)
            q_rel0 = _qmul(_qconj(mat2quat(Rf0)), mat2quat(Rh0))
            ax = np.linalg.inv(Rf0) @ (W0[hk][:3, 3] - W0[lk][:3, 3])
            ax = ax / (np.linalg.norm(ax) + 1e-12)
            hand_pairs.append((hk, lk, q_rel0, ax))
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    hand_ks = [roles[r] for r in ('hand_L', 'hand_R') if r in roles]
    torso_ks = [roles[r] for r in ('hips', 'spine', 'chest') if r in roles]
    foot_ks = [roles[r] for r in ('foot_L', 'foot_R') if r in roles]
    anims = glb.g.get('animations', [])
    bone_max = {}   # k -> góc xoay local lớn nhất mọi clip (độ)
    per_clip = {}
    for an in anims:
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        ts = np.linspace(0, dur, max(2, int(round(dur * 10)) + 1))
        twist = hyper = hyper_elbow = hyper_knee = handpen = stretch = 0.0; hname = ''
        # biên độ xoắn tính RIÊNG từng tay (L/R có offset hằng khác nhau so với bind pose;
        # gộp min/max 2 tay sẽ ra biên độ giả ~91° ngay cả khi cổ tay đứng yên)
        tw_range = {hk: [float('inf'), float('-inf')] for hk, _lk, _q, _ax in hand_pairs}
        ankle_min = float('inf')
        for t in ts:
            ov = rig.sample(an, t); Wm = joint_world(rig, ov)
            for k, j in enumerate(rig.joints):
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                ang = 2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12))))
                if ang > bone_max.get(k, 0.0): bone_max[k] = ang
            # xoắn cổ tay = quay tương đối Hand/LowerArm quanh trục cẳng tay (không tính gập/vung);
            # chỉ số lỗi là BIÊN ĐỘ trong clip (max−min của góc có dấu), không phải lệch tuyệt
            # đối so với bind pose (clip Idle đã lệch ~47° ngay từ frame đầu).
            for hk, lk, q_rel0, ax in hand_pairs:
                Rf = Wm[lk][:3, :3] / np.linalg.norm(Wm[lk][:3, :3], axis=0)
                Rh = Wm[hk][:3, :3] / np.linalg.norm(Wm[hk][:3, :3], axis=0)
                q_rel = _qmul(_qconj(mat2quat(Rf)), mat2quat(Rh))
                tw = _twist_about(q_rel, q_rel0, ax)
                lo, hi = tw_range[hk]
                tw_range[hk] = [min(lo, tw), max(hi, tw)]
            twist = max((hi - lo for lo, hi in tw_range.values() if hi > lo), default=0.0)
            for (u, l, e, nm, kind, axis, th0, ph0) in hinges:
                th, _ph = _hinge_state(Wm, u, l, e, axis, seg, rig)
                hv = min(th0, 0) - th
                if hv > hyper: hyper, hname = hv, nm
                if kind == 'khuỷu' and hv > hyper_elbow: hyper_elbow = hv
                if kind == 'gối' and hv > hyper_knee: hyper_knee = hv
            for hk in hand_ks:
                if hk not in seg or hk not in rad: continue
                pa = (Wm[hk] @ rig.ibm[hk] @ np.r_[seg[hk][0], 1])[:3]
                qa = (Wm[hk] @ rig.ibm[hk] @ np.r_[seg[hk][1], 1])[:3]
                for tk in torso_ks:
                    if tk not in seg or tk not in rad: continue
                    pb = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][0], 1])[:3]
                    qb = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][1], 1])[:3]
                    handpen = max(handpen, rad[hk] + rad[tk] - seg_seg_dist(pa, qa, pb, qb))
            for fk in foot_ks:
                ankle_min = min(ankle_min, float(Wm[fk][1, 3]))
            for k, l0 in bone_len0.items():
                if l0 < 1e-4 * Hh: continue
                d = abs(np.linalg.norm(Wm[k][:3, 3] - Wm[rig.jparent[k]][:3, 3]) / l0 - 1)
                if d > stretch: stretch = d
        per_clip[name] = dict(twist=twist, hyper=hyper, hyper_elbow=hyper_elbow, hyper_knee=hyper_knee,
                              hname=hname, handpen=handpen / Hh,
                              ankle=ankle_min - ground0 if ankle_min != float('inf') else None,
                              stretch=stretch)
        # --- X.clip: 5 ca tự sinh riêng cho clip này ---
        R.grade(f'X.clip.{name}.twist', 'X', f'[{name}] Biên độ xoắn cổ tay trong clip', twist,
                TH_H['wrist_warn'], TH_H['wrist_fail'], '{:.0f}°',
                detail='; '.join(f'{rig.names[hk]}: {lo:.0f}°→{hi:.0f}°' for hk, (lo, hi) in tw_range.items()
                                 if hi > lo) + ' (max−min từng tay, quanh trục cẳng tay)', clip=name)
        R.grade(f'X.clip.{name}.hyper', 'X', f'[{name}] Gối/khuỷu gập ngược', hyper,
                TH_H['hyper_warn'], TH_H['hyper_fail'], '{:.0f}°', detail=hname, clip=name)
        R.grade(f'X.clip.{name}.handpen', 'X', f'[{name}] Tay xuyên thân (capsule) / H', handpen / Hh,
                TH_H['handpen_warn'], TH_H['handpen_fail'], '{:.1%}', clip=name)
        av = per_clip[name]['ankle']
        if av is None:
            R.add(f'X.clip.{name}.ankle', 'X', f'[{name}] Mắt cá thấp nhất', 'INFO', 'không có xương Foot',
                  'Không có xương bàn chân để đo', clip=name)
        else:
            st = 'PASS' if TH_H['ankle_ok_lo'] <= av <= TH_H['ankle_ok_hi'] else \
                 'WARN' if av <= TH_H['ankle_warn_hi'] else 'FAIL'
            R.add(f'X.clip.{name}.ankle', 'X', f'[{name}] Mắt cá thấp nhất', st, f'{av:.3f} m',
                  'Chuẩn chạm đất 0,02–0,09 m (v2: 0,055 m)', clip=name)
        R.grade(f'X.clip.{name}.stretch', 'X', f'[{name}] Xương co/giãn lớn nhất', stretch,
                0.02, 0.10, '{:.1%}', clip=name)
    # --- H tổng hợp (xấu nhất mọi clip) ---
    if per_clip:
        wk = max(per_clip, key=lambda n: per_clip[n]['twist'])
        R.grade('H.wrist_twist', G, 'Biên độ xoắn cổ tay lớn nhất (1 clip)', per_clip[wk]['twist'],
                TH_H['wrist_warn'], TH_H['wrist_fail'], '{:.0f}°', clip=wk,
                detail=f'clip {wk} — FAIL>45°, WARN>25° (max−min góc xoắn quanh trục cẳng tay trong clip)')
        if ctype == 'quadruped':
            R.grade('H.elbow_fore', G, 'Khuỷu chân TRƯỚC gập ngược (độ)',
                    max((c['hyper_elbow'] for c in per_clip.values()), default=0.0),
                    TH_H['hyper_warn'], TH_H['hyper_fail'], '{:.0f}°',
                    detail='Quadruped: tay = chân trước')
            R.grade('H.knee_hind', G, 'Gối chân SAU gập ngược (độ)',
                    max((c['hyper_knee'] for c in per_clip.values()), default=0.0),
                    TH_H['hyper_warn'], TH_H['hyper_fail'], '{:.0f}°',
                    detail='Quadruped: chân = chân sau')
        else:
            R.grade('H.elbow', G, 'Khuỷu gập ngược (độ)',
                    max((c['hyper_elbow'] for c in per_clip.values()), default=0.0),
                    TH_H['hyper_warn'], TH_H['hyper_fail'], '{:.0f}°')
            R.grade('H.knee', G, 'Gối gập ngược (độ)',
                    max((c['hyper_knee'] for c in per_clip.values()), default=0.0),
                    TH_H['hyper_warn'], TH_H['hyper_fail'], '{:.0f}°')
        wh = max(per_clip, key=lambda n: per_clip[n]['handpen'])
        R.grade('H.hand_body', G, 'Bàn tay xuyên thân lớn nhất (capsule) / H', per_clip[wh]['handpen'],
                TH_H['handpen_warn'], TH_H['handpen_fail'], '{:.1%}', clip=wh,
                detail=f'clip {wh} — độ sâu capsule tay chồng thân, chia cho H')
    else:
        R.add('H.wrist_twist', G, 'Xoắn cổ tay lớn nhất mọi clip', 'INFO', 'không có clip',
              'File không có animation nên không đo được xoắn/gập')
    # --- H.palm_rest: lòng bàn tay lúc nghỉ. Pháp tuyến lòng bàn tay = trục X local của
    # xương Hand, hiệu chỉnh theo bên (tay ở +X thì lấy -X local — trục này hướng vào
    # trong thân nhất trên boss1: trục Z cho 81,46° cả 2 tay nên không dùng). Góc lệch
    # tính với hướng Hand→Hips; 0° = lòng bàn tay hướng thẳng vào đùi.
    hips_k = roles.get('hips')
    if hips_k is not None and hand_ks:
        devs = []
        for hk in hand_ks:
            Rb = rig.bind[hk, :3, :3]
            sx = -1.0 if rig.bind[hk, 0, 3] > 0 else 1.0
            palm = Rb @ np.array([sx, 0, 0]); palm = palm / (np.linalg.norm(palm) + 1e-12)
            to_hip = rig.bind[hips_k, :3, 3] - rig.bind[hk, :3, 3]
            to_hip = to_hip / (np.linalg.norm(to_hip) + 1e-12)
            devs.append(math.degrees(math.acos(np.clip(float(palm @ to_hip), -1, 1))))
        worst_palm = max(devs)
        R.grade('H.palm_rest', G, 'Lòng bàn tay lệch khỏi hướng vào đùi lúc nghỉ', worst_palm,
                TH_H['palm_warn'], TH_H['palm_fail'], '{:.2f}°',
                detail='; '.join(f'{rig.names[k]}: {d:.2f}°' for k, d in zip(hand_ks, devs)) +
                ' — trục X local của Hand (hiệu chỉnh theo bên); ngưỡng hiệu chuẩn trên boss1: WARN>35°, FAIL>60°')
    else:
        R.add('H.palm_rest', G, 'Lòng bàn tay lệch khỏi hướng vào đùi lúc nghỉ', 'INFO', 'không đo được',
              'Thiếu xương Hand hoặc Hips')
    # --- H.ankle_walk: mắt cá lúc Walk có chạm đất không (chuẩn v2: 0,055 m) ---
    walk = next((a for a in anims if (a.get('name') or '').lower() == 'walk'), None)
    if walk is None:
        R.add('H.ankle_walk', G, 'Mắt cá thấp nhất lúc Walk', 'INFO', 'không có clip Walk',
              'Không có clip tên Walk nên không đo được mắt cá chạm đất')
    else:
        av = per_clip[walk.get('name')]['ankle']
        if av is None:
            R.add('H.ankle_walk', G, 'Mắt cá thấp nhất lúc Walk', 'INFO', 'không có xương Foot', '')
        else:
            st = 'PASS' if TH_H['ankle_ok_lo'] <= av <= TH_H['ankle_ok_hi'] else \
                 'WARN' if av <= TH_H['ankle_warn_hi'] else 'FAIL'
            if ctype == 'quadruped':
                R.add('H.ankle_walk_fore', G, 'Mắt cá chân TRƯỚC thấp nhất lúc Walk', st, f'{av:.3f} m',
                      'Quadruped: dùng xương Hand làm mắt cá chân trước — chuẩn 0,02–0,09 m (v2: 0,055 m)', clip='Walk')
                R.add('H.ankle_walk_hind', G, 'Mắt cá chân SAU thấp nhất lúc Walk', st, f'{av:.3f} m',
                      'Quadruped: xương Foot — chuẩn 0,02–0,09 m (v2: 0,055 m)', clip='Walk')
            else:
                R.add('H.ankle_walk', G, 'Mắt cá thấp nhất lúc Walk', st, f'{av:.3f} m',
                      'Chuẩn chạm đất 0,02–0,09 m (v2: 0,055 m cả 2 chân); >0,15 m = chân lơ lửng, <0,02 m = cắm đất',
                      clip='Walk')
    # --- X.bone: mỗi xương 1 ca (góc xoay lớn nhất mọi clip / giới hạn ROM) ---
    bone_roles = ['shoulder_L', 'shoulder_R', 'upperarm_L', 'upperarm_R', 'lowerarm_L', 'lowerarm_R',
                  'hand_L', 'hand_R', 'upperleg_L', 'upperleg_R', 'lowerleg_L', 'lowerleg_R',
                  'foot_L', 'foot_R', 'toe_L', 'toe_R', 'spine', 'chest', 'neck', 'head']
    for role in bone_roles:
        k = roles.get(role)
        if k is None: continue
        lim = ROM.get(role.split('_')[0], 90)
        ang = bone_max.get(k, 0.0)
        tag = ' (chân trước)' if ctype == 'quadruped' and role.split('_')[0] in ('shoulder', 'upperarm', 'lowerarm', 'hand') else \
              ' (chân sau)' if ctype == 'quadruped' and role.split('_')[0] in ('upperleg', 'lowerleg', 'foot', 'toe') else ''
        R.grade(f'X.bone.{role}', 'X', f'Xương {rig.names[k]}{tag} xoay lớn nhất / giới hạn', ang / lim,
                1.0, 1.3, '{:.2f}×', detail=f'{ang:.0f}° (giới hạn {lim}°)')
    finger_roles = [r for r in roles if r.startswith(('finger', 'thumb'))]
    if finger_roles:
        for role in finger_roles:
            k = roles[role]; lim = 60
            R.grade(f'X.bone.{role}', 'X', f'Xương {rig.names[k]} xoay lớn nhất / giới hạn',
                    bone_max.get(k, 0.0) / lim, 1.0, 1.3, '{:.2f}×',
                    detail=f'{bone_max.get(k, 0.0):.0f}° (giới hạn {lim}°)')
    else:
        R.add('X.bone.fingers', 'X', 'Xương ngón tay', 'INFO', 'không có xương ngón',
              'Rig 22 khớp của boss1 không có xương ngón nên không sinh ca ngón')


# ----------------------------------------------------------------------------
# P — HIỆU NĂNG / NGÂN SÁCH
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# NHOM MOI L/W/D/M/V/C (vong mo rong 2026-12-02, Track B)
# L chan * W dang di * D bien dang chi duoi * M tay * V interpolation/giat
# C chuyen clip (pop). Dung rc._leg_samples / rc._arm_samples (cung dinh nghia
# hinge/planted nhu rigclaude.py) nen so do khop voi cac lenh CLI moi.
# ----------------------------------------------------------------------------
TH_L = dict(rest_sym_warn=10, rest_sym_fail=30,          # lech guong nghi (mm)
            hips_off_warn=10, hips_off_fail=20,          # Hips lech truc giua 2 dui (mm)
            bonelen_lr_warn=5, bonelen_lr_fail=15,       # chenh dai xuong L/R (mm)
            hyper_warn=10, hyper_fail=25,                # goi gap nguoc (do)
            knee_asym_warn=15, knee_asym_fail=25,        # chenh goi max L/R (do)
            slide_warn=0.03, slide_fail=0.08,            # truot/bent / H (khong tinh Walk/Run/Jump)
            slide_asym_warn=0.05, slide_asym_fail=0.10,  # chenh truot L/R / H
            ankle_sink_warn=0.010, ankle_sink_fail=0.020,  # mat ca ha duoi nghi (m)
            lift_asym_warn=0.05, lift_asym_fail=0.10,    # chenh nhac chan Walk/Run (m)
            toe_sink_warn=0.010, toe_sink_fail=0.025,     # ngon chim duoi dat (m)
            ankle_twist_warn=25, ankle_twist_fail=45,     # bien do xoan co chan (do)
            leg_bonelen_warn=0.02, leg_bonelen_fail=0.10)  # xuong chan co/gian
TH_W = dict(stride_lo=0.15, stride_hi=0.60,              # sai chan / H (qua ngan/dai)
            cadence_walk_lo=90, cadence_walk_hi=130,     # nhip Walk (buoc/phut)
            cadence_run_warn=140,                        # nhip Run < 140 = chay cham
            stride_asym_warn=0.05, stride_asym_fail=0.10,
            hipbob_warn=0.05, hipbob_fail=0.10,           # hong bob / H
            slide_loco_warn=0.20, slide_loco_fail=0.40,   # truot Walk/Run / H (tai cho)
            float_warn=0.05, float_fail=0.20,             # ti le ca 2 chan bay luc Walk
            contact_warn=0.50, contact_fail=0.40)          # ti le cham dat Walk (thap = xau)
TH_D = dict(shin_twist_warn=25, shin_twist_fail=45,
            knee_flex_warn=1.0, knee_flex_fail=1.3,       # goi gap max / 140 do
            legpen_warn=0.01, legpen_fail=0.03,           # chan xuyen than (capsule) / H
            knee_offaxis_warn=35, knee_offaxis_fail=60,
            foot_rom_warn=1.0, foot_rom_fail=1.3,         # co chan xoay / 60 do
            toe_rom_warn=1.0, toe_rom_fail=1.3)           # ngon chan xoay / 45 do
TH_M = dict(wrist_stiff_warn=1, wrist_stiff_fail=4,      # so (clip,ben) tay do
            wrist_twist_warn=25, wrist_twist_fail=45,
            elbow_range_walk_warn=10, elbow_range_walk_fail=5,  # bien do khuyu Walk (do, thap=xau)
            elbow_hyper_warn=10, elbow_hyper_fail=25,
            elbow_offaxis_warn=35, elbow_offaxis_fail=60,
            shoulder_swing_warn=1.0, shoulder_swing_fail=1.2,  # vung vai / 150 do
            shoulder_asym_warn=10, shoulder_asym_fail=20,
            hand_travel_warn=0.30, hand_travel_fail=0.15,  # tay di it nhat (m, thap=xau)
            hand_speed_warn=8.0, hand_speed_fail=12.0,     # toc do tay max (m/s)
            elbow_flex_warn=1.0, elbow_flex_fail=1.2)      # khuyu gap max / 145 do
TH_V = dict(pop_warn=15, pop_fail=25,                    # buoc nhay goc lon nhat/frame (do)
            jerk_warn=15, jerk_fail=25,                  # jerk goc lon nhat (do/frame^2)
            pop_joints_warn=1, pop_joints_fail=3,        # so (clip,xuong) pop >25 do
            keydens_warn=15, keydens_fail=10)             # key/giay it nhat (thap=xau)
TH_C = dict(pop_warn=100, pop_fail=250,                 # lech khop khi chuyen clip (mm)
            hip_warn=50, hip_fail=100,
            nbad_warn=2, nbad_fail=4)                    # so cap chuyen pop >250 mm


def _twist_pair(rig, roles, W0, child_role, parent_role, side):
    """(child_k, parent_k, q_rel0, axis) de do bien do xoan cua khop child quanh
    truc xuong parent — cung cach nhu cap Hand/LowerArm o check_limbs()."""
    ck, pk = roles.get(f'{child_role}_{side}'), roles.get(f'{parent_role}_{side}')
    if ck is None or pk is None:
        return None
    Rf0 = W0[pk][:3, :3] / np.linalg.norm(W0[pk][:3, :3], axis=0)
    Rh0 = W0[ck][:3, :3] / np.linalg.norm(W0[ck][:3, :3], axis=0)
    q_rel0 = _qmul(_qconj(mat2quat(Rf0)), mat2quat(Rh0))
    ax = np.linalg.inv(Rf0) @ (W0[ck][:3, 3] - W0[pk][:3, 3])
    return (ck, pk, q_rel0, ax / (np.linalg.norm(ax) + 1e-12))


def _twist_range_in_clip(rig, an, pair):
    """Bien do xoan (max-min, do) cua 1 cap xuong trong 1 clip (mau 10 fps)."""
    ck, pk, q0, ax = pair
    dur = rig.duration(an)
    lo, hi = float('inf'), float('-inf')
    for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
        Wm = joint_world(rig, rig.sample(an, t))
        Rf = Wm[pk][:3, :3] / np.linalg.norm(Wm[pk][:3, :3], axis=0)
        Rh = Wm[ck][:3, :3] / np.linalg.norm(Wm[ck][:3, :3], axis=0)
        q_rel = _qmul(_qconj(mat2quat(Rf)), mat2quat(Rh))
        tw = _twist_about(q_rel, q0, ax)
        lo, hi = min(lo, tw), max(hi, tw)
    return hi - lo if hi > lo else 0.0


def check_legs(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'L'; Hh = sm.height
    try:
        ls = rc._leg_samples(glb)
    except Exception as e:
        R.add('L.error', G, 'Đo chân (leg_samples)', 'INFO', 'không đo được', str(e))
        return
    rest = ls['rest']; clips = ls['clips']
    # --- nghi: doi xung + dai xuong L/R ---
    worst_mirror = max(rest['mirror_mm'].values()) if rest['mirror_mm'] else 0.0
    R.grade('L.rest_sym', G, 'Lệch gương tư thế nghỉ lớn nhất (2 chân + 2 tay)', worst_mirror,
            TH_L['rest_sym_warn'], TH_L['rest_sym_fail'], '{:.1f} mm',
            detail='; '.join(f'{k}: {v:.1f} mm' for k, v in sorted(rest['mirror_mm'].items(),
                              key=lambda kv: -kv[1])[:3]) + ' — gương qua điểm giữa cặp xương, pháp tuyến giải phẫu lúc nghỉ')
    R.grade('L.rest_hips_off', G, 'Hips lệch khỏi trục giữa 2 đùi lúc nghỉ', rest.get('hips_off_midline_mm', 0.0),
            TH_L['hips_off_warn'], TH_L['hips_off_fail'], '{:.1f} mm',
            detail='Lệch toàn khung (cả 2 chân cùng lệch theo Hips), không phải lệch 1 chân')
    W0 = rest['W0']; max_lr = 0.0; wname = ''
    for up, lo in (('upperleg', 'lowerleg'), ('lowerleg', 'foot'), ('foot', 'toe')):
        if f'{up}_L' in roles and f'{lo}_L' in roles and f'{up}_R' in roles and f'{lo}_R' in roles:
            ll = float(np.linalg.norm(W0[roles[f'{lo}_L']][:3, 3] - W0[roles[f'{up}_L']][:3, 3]))
            lr = float(np.linalg.norm(W0[roles[f'{lo}_R']][:3, 3] - W0[roles[f'{up}_R']][:3, 3]))
            if abs(ll - lr) * 1000 > max_lr:
                max_lr, wname = abs(ll - lr) * 1000, f'{up}→{lo}'
    R.grade('L.bonelen_LR', G, 'Chênh dài xương chân L/R lúc nghỉ', max_lr,
            TH_L['bonelen_lr_warn'], TH_L['bonelen_lr_fail'], '{:.1f} mm', detail=wname)
    # --- goi: gap nguoc tung ben + chenh L/R ---
    for s in ('L', 'R'):
        worst = max((cd['sides'][s]['hyper'] for cd in clips.values() if s in cd['sides']), default=0.0)
        wclip = max(((cd['sides'][s]['hyper'], n) for n, cd in clips.items() if s in cd['sides']),
                    default=(0.0, ''))[1]
        R.grade(f'L.knee_hyper_{s}', G, f'Gối {s} gập ngược lớn nhất (độ)', worst,
                TH_L['hyper_warn'], TH_L['hyper_fail'], '{:.1f}°', clip=wclip,
                detail=f'clip {wclip} — theta hinge gối < 0 = gập ngược (cùng định nghĩa nhóm A/H)')
    kasym = 0.0; kname = ''
    for n, cd in clips.items():
        if 'L' in cd['sides'] and 'R' in cd['sides']:
            d = abs(cd['sides']['L']['th_max'] - cd['sides']['R']['th_max'])
            if d > kasym:
                kasym, kname = d, n
    R.grade('L.knee_asym', G, 'Chênh gối max L/R lớn nhất (độ)', kasym,
            TH_L['knee_asym_warn'], TH_L['knee_asym_fail'], '{:.1f}°', clip=kname,
            detail=f'clip {kname} — 2 gối gập khác nhau: 1 bên gập sâu, 1 bên duỗi (xem legcompare)')
    # --- truot: tung ben (tru Walk/Run/Jump tai cho) + chenh L/R ---
    loco = re.compile(r'walk|run|jog|sprint|jump', re.I)
    for s in ('L', 'R'):
        worst = max((cd['sides'][s]['slide_H'] for n, cd in clips.items() if s in cd['sides'] and not loco.search(n)),
                    default=0.0)
        wclip = max(((cd['sides'][s]['slide_H'], n) for n, cd in clips.items()
                     if s in cd['sides'] and not loco.search(n)), default=(0.0, ''))[1]
        R.grade(f'L.slide_{s}', G, f'Chân {s} trượt khi chạm đất lớn nhất / H (trừ Walk/Run/Jump)', worst,
                TH_L['slide_warn'], TH_L['slide_fail'], '{:.1%}', clip=wclip,
                detail=f'clip {wclip} — trượt khi planted (mắt cá ≤ nghỉ + 1%H); xem footslide để có bảng từng clip')
    sasym = 0.0; sname = ''
    for n, cd in clips.items():
        if 'L' in cd['sides'] and 'R' in cd['sides']:
            d = abs(cd['sides']['L']['slide'] - cd['sides']['R']['slide']) / Hh
            if d > sasym:
                sasym, sname = d, n
    R.grade('L.slide_asym', G, 'Chênh trượt L−R lớn nhất / H (chân trái trượt hơn phải)', sasym,
            TH_L['slide_asym_warn'], TH_L['slide_asym_fail'], '{:.1%}', clip=sname,
            detail=f'clip {sname} — 1 chân trượt, 1 chân đứng yên: dấu hiệu chân trái lỗi (xem legcompare)')
    # --- mat ca / ngon chan ---
    for s in ('L', 'R'):
        sink = max((cd['sides'][s]['ankle_sink'] for cd in clips.values() if s in cd['sides']), default=0.0)
        R.grade(f'L.ankle_{s}', G, f'Mắt cá {s} hạ dưới nghỉ lớn nhất (cắm đất)', sink,
                TH_L['ankle_sink_warn'], TH_L['ankle_sink_fail'], '{:.3f} m',
                detail='Đo tương đối so với mắt cá nghỉ (0,122 m ở rig này), không dùng ngưỡng tuyệt đối 0,02–0,09 m của boss1')
    lasym = 0.0; lname = ''
    for n, cd in clips.items():
        if not loco.search(n) or 'L' not in cd['sides'] or 'R' not in cd['sides']:
            continue
        if not re.search(r'walk|run', n, re.I):
            continue
        d = abs(cd['sides']['L']['lift'] - cd['sides']['R']['lift'])
        if d > lasym:
            lasym, lname = d, n
    R.grade('L.ankle_lift_asym', G, 'Chênh nhấc chân L/R lớn nhất lúc Walk/Run', lasym,
            TH_L['lift_asym_warn'], TH_L['lift_asym_fail'], '{:.3f} m', clip=lname,
            detail=f'clip {lname} — 1 chân nhấc cao, 1 chân lê (xem footplant)')
    toe_sink = max((cd['sides'][s]['toe_sink'] for cd in clips.values() for s in cd['sides']), default=0.0)
    R.grade('L.toe_sink', G, 'Ngón chân chìm dưới mặt đất lớn nhất', toe_sink,
            TH_L['toe_sink_warn'], TH_L['toe_sink_fail'], '{:.3f} m',
            detail='ngón chân thấp nhất mọi clip/bên so với mặt đất y=0')
    # --- xoan co chan (co chan vs cang chan) + xuong chan co/gian ---
    W0m = joint_world(rig, {})
    for s in ('L', 'R'):
        pair = _twist_pair(rig, roles, W0m, 'foot', 'lowerleg', s)
        if pair is None:
            R.add(f'L.ankle_twist_{s}', G, f'Biên độ xoắn cổ chân {s}', 'INFO', 'không có xương Foot',
                  'Không có xương bàn chân/cẳng chân để đo')
            continue
        worst = max((_twist_range_in_clip(rig, an, pair) for an in glb.g.get('animations', [])), default=0.0)
        R.grade(f'L.ankle_twist_{s}', G, f'Biên độ xoắn cổ chân {s} lớn nhất (độ)', worst,
                TH_L['ankle_twist_warn'], TH_L['ankle_twist_fail'], '{:.1f}°',
                detail='Xoắn cổ chân quanh trục cẳng chân (cùng cách đo xoắn cổ tay nhóm H)')
    leg_bones = [roles[k] for k in ('upperleg_L', 'upperleg_R', 'lowerleg_L', 'lowerleg_R',
                                    'foot_L', 'foot_R') if k in roles]
    rest0 = rest['bonelen0']
    worst_bl = 0.0; bname = ''
    for an in glb.g.get('animations', []):
        dur = rig.duration(an)
        for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
            Wm = joint_world(rig, rig.sample(an, t))
            for k in leg_bones:
                l0 = rest0.get(k, 0.0)
                if l0 < 1e-4 * Hh:
                    continue
                d = abs(float(np.linalg.norm(Wm[k][:3, 3] - Wm[rig.jparent[k]][:3, 3])) / l0 - 1)
                if d > worst_bl:
                    worst_bl, bname = d, f'{rig.names[k]} @{an.get("name")}'
    R.grade('L.leg_bonelen', G, 'Xương chân co/giãn lớn nhất (so với nghỉ)', worst_bl,
            TH_L['leg_bonelen_warn'], TH_L['leg_bonelen_fail'], '{:.1%}',
            detail=bname + ' — xương chỉ xoay thì độ dài không đổi; co/giãn = scale key hoặc retarget sai tỉ lệ')


def check_gait(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'W'; Hh = sm.height
    try:
        ls = rc._leg_samples(glb)
    except Exception as e:
        R.add('W.error', G, 'Đo dáng đi (leg_samples)', 'INFO', 'không đo được', str(e))
        return
    clips = ls['clips']; fwd_xz = ls['rest']['fwd0'][[0, 2]]
    loco = {n: cd for n, cd in clips.items() if re.search(r'walk|run|jog|sprint', n, re.I)}
    if not loco:
        R.add('W.na', G, 'Dáng đi (Walk/Run)', 'INFO', 'không có clip di chuyển',
              'Không có clip Walk/Run/Jog/Sprint nên không đo được sải chân/nhịp')
        return
    for n in ('Walk', 'Run'):
        if n not in loco:
            continue
        cd = loco[n]; L, Rr = cd['sides']['L'], cd['sides']['R']
        d = np.linalg.norm(L['foot'][:, [0, 2]] - Rr['foot'][:, [0, 2]], axis=1)
        stride = float(d.max()) / Hh
        st = 'PASS' if TH_W['stride_lo'] <= stride <= TH_W['stride_hi'] else 'WARN' if stride < TH_W['stride_lo'] else 'FAIL'
        R.add(f'W.stride_{n.lower()}', G, f'Sải chân {n} / H', st, f'{stride:.1%}',
              'Sải quá ngắn = lê chân; quá dài = xoạc quá đà (chuẩn đi bộ ~30–40%H)')
        steps = rc._step_peaks(L['foot'][:, [0, 2]] @ fwd_xz) + rc._step_peaks(Rr['foot'][:, [0, 2]] @ fwd_xz)
        cad = steps / cd['dur'] * 60 if cd['dur'] > 0 else 0.0
        if n == 'Walk':
            st = 'PASS' if TH_W['cadence_walk_lo'] <= cad <= TH_W['cadence_walk_hi'] else 'WARN'
            R.add('W.cadence_walk', G, 'Nhịp Walk (bước/phút)', st, f'{cad:.0f}/ph',
                  f'{steps} bước trong {cd["dur"]:.2f}s — chuẩn đi bộ 90–130 bước/phút')
        else:
            st = 'PASS' if cad >= TH_W['cadence_run_warn'] else 'WARN'
            R.add('W.cadence_run', G, 'Nhịp Run (bước/phút)', st, f'{cad:.0f}/ph',
                  f'{steps} bước trong {cd["dur"]:.2f}s — chạy thường 150–180 bước/phút, <140 = chạy chậm')
        R.grade(f'W.hip_bob_{n.lower()}', G, f'Hông bob lúc {n} / H', cd['hip_bob'] / Hh,
                TH_W['hipbob_warn'], TH_W['hipbob_fail'], '{:.1%}',
                detail='Hông nhún quá mạnh = chân không đỡ được thân')
    sL = sR = 0.0
    for n, cd in loco.items():
        L, Rr = cd['sides']['L'], cd['sides']['R']
        sL = max(sL, float((L['foot'][:, [0, 2]] @ fwd_xz).max() - (L['foot'][:, [0, 2]] @ fwd_xz).min()))
        sR = max(sR, float((Rr['foot'][:, [0, 2]] @ fwd_xz).max() - (Rr['foot'][:, [0, 2]] @ fwd_xz).min()))
    R.grade('W.stride_asym', G, 'Chênh sải chân L/R lớn nhất / H (Walk/Run)', abs(sL - sR) / Hh,
            TH_W['stride_asym_warn'], TH_W['stride_asym_fail'], '{:.1%}',
            detail='1 chân bước dài, 1 chân bước ngắn: dáng đi khập khiễng')
    slide_loco = max((cd['sides'][s]['slide_H'] for cd in loco.values() for s in cd['sides']), default=0.0)
    R.grade('W.slide_loco', G, 'Trượt chân lúc Walk/Run lớn nhất / H', slide_loco,
            TH_W['slide_loco_warn'], TH_W['slide_loco_fail'], '{:.1%}',
            detail='Walk/Run tại chỗ: chân trượt là hệ quả tách root motion nên chỉ WARN tới 40%H — xem footslide')
    if 'Walk' in loco:
        cd = loco['Walk']; L, Rr = cd['sides']['L'], cd['sides']['R']
        both_air = float((~L['planted'] & ~Rr['planted']).mean())
        R.grade('W.float_walk', G, 'Tỉ lệ cả 2 chân cùng bay lúc Walk', both_air,
                TH_W['float_warn'], TH_W['float_fail'], '{:.1%}',
                detail='Đi bộ luôn có 1 chân chạm đất; cả 2 cùng bay = nhảy, không phải đi')
        for s, sd in (('L', L), ('R', Rr)):
            st = 'PASS' if sd['planted_pct'] / 100 >= TH_W['contact_warn'] else \
                 'WARN' if sd['planted_pct'] / 100 >= TH_W['contact_fail'] else 'FAIL'
            R.add(f'W.contact_walk_{s}', G, f'Chân {s} chạm đất lúc Walk', st, f"{sd['planted_pct']:.0f}%",
                  'Tỉ lệ frame mắt cá ≤ nghỉ + 1%H', clip='Walk')


def check_deform(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'D'; Hh = sm.height
    W0 = joint_world(rig, {})
    hinges = _hinge_info(rig, roles, W0, seg)
    # --- xoan cang chan (LowerLeg vs UpperLeg) ---
    for s in ('L', 'R'):
        pair = _twist_pair(rig, roles, W0, 'lowerleg', 'upperleg', s)
        if pair is None:
            R.add(f'D.shin_twist_{s}', G, f'Biên độ xoắn cẳng chân {s}', 'INFO', 'không có xương cẳng chân',
                  'Không có xương cẳng chân/đùi để đo')
            continue
        worst = max((_twist_range_in_clip(rig, an, pair) for an in glb.g.get('animations', [])), default=0.0)
        R.grade(f'D.shin_twist_{s}', G, f'Biên độ xoắn cẳng chân {s} lớn nhất (độ)', worst,
                TH_D['shin_twist_warn'], TH_D['shin_twist_fail'], '{:.1f}°',
                detail='Cẳng chân xoắn quanh trục đùi: xương twist thiếu hoặc key xoay sai trục')
    # --- goi gap max / 140 do + lech ngang ---
    knee_max = 0.0; kname = ''
    phi_max = 0.0
    for (u, l, e, nm, kind, axis, th0, ph0) in hinges:
        if kind != 'gối':
            continue
        for an in glb.g.get('animations', []):
            dur = rig.duration(an)
            for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
                Wm = joint_world(rig, rig.sample(an, t))
                th, ph = _hinge_state(Wm, u, l, e, axis, seg, rig)
                if th > knee_max:
                    knee_max, kname = th, f'{nm} @{an.get("name")}'
                phi_max = max(phi_max, abs(ph - ph0))
    R.grade('D.knee_flex_max', G, 'Gối gập sâu nhất / 140° (giới hạn gối)', knee_max / 140,
            TH_D['knee_flex_warn'], TH_D['knee_flex_fail'], '{:.2f}×',
            detail=f'{knee_max:.0f}° ({kname}) — gập quá 140° = ngồi xổm sâu, LBS giãn/lật vùng gối')
    R.grade('D.knee_offaxis_max', G, 'Gối bẻ ngang khỏi mặt phẳng bản lề lớn nhất (độ)', phi_max,
            TH_D['knee_offaxis_warn'], TH_D['knee_offaxis_fail'], '{:.1f}°',
            detail='Gối là khớp bản lề 1 trục: bẻ ngang = xương đùi/cẳng xoay sai trục, gây vặn đầu gối')
    # --- chan xuyen than (capsule chan vs than, tru baseline nghi) ---
    rad = {}
    for k, (a0, t0) in seg.items():
        m = dom == k
        if m.sum() > 10:
            rad[k] = float(np.median(rc.segdist(sm.P[m], a0, t0)))
    torso_ks = [roles[k] for k in ('hips', 'spine', 'chest') if k in roles and roles[k] in seg and roles[k] in rad]
    leg_pairs = []
    for s in ('L', 'R'):
        for up, lo in (('upperleg', 'lowerleg'), ('lowerleg', 'foot')):
            if f'{up}_{s}' in roles and f'{lo}_{s}' in roles:
                leg_pairs.append((roles[f'{up}_{s}'], roles[f'{lo}_{s}'], s))
    def _pen_at(Wm):
        worst = 0.0
        for tk in torso_ks:
            pa = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][0], 1])[:3]
            qa = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][1], 1])[:3]
            for uk, lk, _s in leg_pairs:
                if uk not in seg or lk not in seg or uk not in rad:
                    continue
                pb = (Wm[uk] @ rig.ibm[uk] @ np.r_[seg[uk][0], 1])[:3]
                qb = (Wm[lk] @ rig.ibm[lk] @ np.r_[seg[lk][1], 1])[:3]
                worst = max(worst, rad.get(uk, 0.0) + rad.get(tk, 0.0) - seg_seg_dist(pa, qa, pb, qb))
        return worst
    pen0 = _pen_at(W0)
    for s in ('L', 'R'):
        worst = 0.0; wclip = ''
        for an in glb.g.get('animations', []):
            dur = rig.duration(an)
            for t in np.linspace(0, dur, max(2, int(round(dur * 5)) + 1)):
                Wm = joint_world(rig, rig.sample(an, t))
                # chi tinh cap chan cua ben s
                p = 0.0
                for tk in torso_ks:
                    pa = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][0], 1])[:3]
                    qa = (Wm[tk] @ rig.ibm[tk] @ np.r_[seg[tk][1], 1])[:3]
                    for uk, lk, ss in leg_pairs:
                        if ss != s or uk not in seg or lk not in seg or uk not in rad:
                            continue
                        pb = (Wm[uk] @ rig.ibm[uk] @ np.r_[seg[uk][0], 1])[:3]
                        qb = (Wm[lk] @ rig.ibm[lk] @ np.r_[seg[lk][1], 1])[:3]
                        p = max(p, rad.get(uk, 0.0) + rad.get(tk, 0.0) - seg_seg_dist(pa, qa, pb, qb))
                if p - pen0 > worst:
                    worst, wclip = p - pen0, an.get('name')
        R.grade(f'D.leg_pen_{s}', G, f'Chân {s} xuyên thân lớn nhất (capsule, trừ baseline nghỉ) / H',
                worst / Hh, TH_D['legpen_warn'], TH_D['legpen_fail'], '{:.1%}', clip=wclip,
                detail=f'clip {wclip} — đùi/cẳng lún vào thân (áo cà sa rộng nên baseline nghỉ đã trừ)')
    # --- co chan / ngon chan xoay qua gioi han ---
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    bone_max = {}
    for an in glb.g.get('animations', []):
        dur = rig.duration(an)
        for t in np.linspace(0, dur, max(2, int(round(dur * 10)) + 1)):
            ov = rig.sample(an, t)
            for k, j in enumerate(rig.joints):
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                ang = 2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12))))
                if ang > bone_max.get(k, 0.0):
                    bone_max[k] = ang
    for s in ('L', 'R'):
        k = roles.get(f'foot_{s}')
        if k is not None:
            R.grade(f'D.foot_rom_{s}', G, f'Bàn chân {s} xoay lớn nhất / 60° (giới hạn cổ chân)',
                    bone_max.get(k, 0.0) / 60, TH_D['foot_rom_warn'], TH_D['foot_rom_fail'], '{:.2f}×',
                    detail=f'{bone_max.get(k, 0.0):.0f}° — cổ chân xoay quá đà gây giãn/lật mu bàn chân')
        k = roles.get(f'toe_{s}')
        if k is not None:
            R.grade(f'D.toe_rom_{s}', G, f'Ngón chân {s} xoay lớn nhất / 45°',
                    bone_max.get(k, 0.0) / 45, TH_D['toe_rom_warn'], TH_D['toe_rom_fail'], '{:.2f}×',
                    detail=f'{bone_max.get(k, 0.0):.0f}° — ngón chân xoay quá đà')


def check_arms(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'M'; Hh = sm.height
    try:
        ls = rc._arm_samples(glb)
    except Exception as e:
        R.add('M.error', G, 'Đo tay (arm_samples)', 'INFO', 'không đo được', str(e))
        return
    clips = ls['clips']
    # --- tay do: ban tay di >0,5 m ma co tay khong xoan (<5 do) ---
    stiff = []
    for n, cd in clips.items():
        for s, sd in cd['sides'].items():
            if sd['travel'] > 0.5 and sd['twist_range'] < 5:
                stiff.append(f'{n} {s}')
    R.grade('M.wrist_stiff', G, 'Số (clip, bên) tay đơ cứng (tay đi >0,5 m mà cổ tay xoắn <5°)', len(stiff),
            TH_M['wrist_stiff_warn'], TH_M['wrist_stiff_fail'], '{:.0f}',
            detail='; '.join(stiff[:6]) + (' …' if len(stiff) > 6 else '') +
            ' — tay quay như khối cứng: Hand không có key xoay độc lập (xem wrist)')
    # --- xoan co tay o clip mocap (qua da?) ---
    fbx_tw = max((cd['sides'][s]['twist_range'] for n, cd in clips.items() if '_FBX' in n
                  for s in cd['sides']), default=0.0)
    R.grade('M.wrist_twist_fbx', G, 'Biên độ xoắn cổ tay lớn nhất ở clip _FBX', fbx_tw,
            TH_M['wrist_twist_warn'], TH_M['wrist_twist_fail'], '{:.1f}°',
            detail='Clip mocap thật: cổ tay xoắn 28–37° là bình thường; >45° = vặn cổ tay')
    # --- khuyu: bien do Walk, gap nguoc, lech ngang, gap max ---
    walk_range = 0.0
    if 'Walk' in clips:
        walk_range = min((clips['Walk']['sides'][s]['th_range'] for s in clips['Walk']['sides']), default=0.0)
        st = 'PASS' if walk_range >= TH_M['elbow_range_walk_warn'] else \
             'WARN' if walk_range >= TH_M['elbow_range_walk_fail'] else 'FAIL'
        R.add('M.elbow_range_walk', G, 'Biên độ gập khuỷu lúc Walk (độ, thấp = tay đơ)', st,
              f'{walk_range:.1f}°', 'Đi bộ tay phải vung: khuỷu gập/duỗi theo nhịp; <5° = tay treo cứng',
              clip='Walk')
    else:
        R.add('M.elbow_range_walk', G, 'Biên độ gập khuỷu lúc Walk', 'INFO', 'không có clip Walk',
              'Không có clip Walk nên không đo được vung tay lúc đi')
    hyper = max((sd['hyper'] for cd in clips.values() for sd in cd['sides'].values()), default=0.0)
    R.grade('M.elbow_hyper', G, 'Khuỷu gập ngược lớn nhất (độ)', hyper,
            TH_M['elbow_hyper_warn'], TH_M['elbow_hyper_fail'], '{:.1f}°',
            detail='Khuỷu gập ngược = hinge sai chiều (xem A.hyper/H.elbow)')
    offax = max((sd['phi_max'] for cd in clips.values() for sd in cd['sides'].values()), default=0.0)
    R.grade('M.elbow_offaxis', G, 'Khuỷu bẻ ngang khỏi mặt phẳng bản lề lớn nhất (độ)', offax,
            TH_M['elbow_offaxis_warn'], TH_M['elbow_offaxis_fail'], '{:.1f}°',
            detail='Khuỷu R ở clip _FBX bẻ ngang tới 65° (xem A.offaxis) — khớp bản lề xoay sai trục')
    flex_max = max((sd['th_max'] for cd in clips.values() for sd in cd['sides'].values()), default=0.0)
    R.grade('M.elbow_flex_max', G, 'Khuỷu gập sâu nhất / 145° (giới hạn khuỷu)', flex_max / 145,
            TH_M['elbow_flex_warn'], TH_M['elbow_flex_fail'], '{:.2f}×',
            detail=f'{flex_max:.0f}° — gập quá 145° = cẳng tay chạm bắp tay, LBS kẹp xoắn')
    # --- vai: vung max, chenh L/R (chi clip procedural), toc do tay, tay di it nhat ---
    swing_max = max((sd['swing_max'] for cd in clips.values() for sd in cd['sides'].values()), default=0.0)
    R.grade('M.shoulder_swing_max', G, 'Vai vung lớn nhất / 150° (giới hạn vai)', swing_max / 150,
            TH_M['shoulder_swing_warn'], TH_M['shoulder_swing_fail'], '{:.2f}×',
            detail=f'{swing_max:.0f}° — cánh tay giơ quá đầu (clip _FBX) là bình thường trong bài quyền')
    sasym = 0.0; sname = ''
    for n, cd in clips.items():
        if '_FBX' in n or 'L' not in cd['sides'] or 'R' not in cd['sides']:
            continue
        d = abs(cd['sides']['L']['swing_max'] - cd['sides']['R']['swing_max'])
        if d > sasym:
            sasym, sname = d, n
    R.grade('M.shoulder_asym', G, 'Chênh vung vai L/R lớn nhất ở clip procedural (độ)', sasym,
            TH_M['shoulder_asym_warn'], TH_M['shoulder_asym_fail'], '{:.1f}°', clip=sname,
            detail=f'clip {sname} — 1 vai vung cao, 1 vai thấp (clip _FBX đá/đấm 1 tay được miễn)')
    action = [n for n in clips if re.search(r'block|hit|quyen|phap|kinh', n, re.I)]
    hand_min = min((clips[n]['sides'][s]['travel'] for n in action for s in clips[n]['sides']), default=0.0)
    st = 'PASS' if hand_min >= TH_M['hand_travel_warn'] else \
         'WARN' if hand_min >= TH_M['hand_travel_fail'] else 'FAIL'
    R.add('M.hand_travel_min', G, 'Bàn tay di chuyển ít nhất ở clip đòn (m, thấp = tay đơ)', st,
          f'{hand_min:.3f} m', 'Clip đòn mà tay chỉ đi <0,15 m = tay không ra đòn (xem jointtravel)')
    speed_max = max((sd['speed_max'] for cd in clips.values() for sd in cd['sides'].values()), default=0.0)
    R.grade('M.hand_speed_max', G, 'Tốc độ bàn tay lớn nhất (m/s)', speed_max,
            TH_M['hand_speed_warn'], TH_M['hand_speed_fail'], '{:.2f} m/s',
            detail='Tay >12 m/s trong 1 frame = key lỗi/pop, không phải đấm nhanh (xem interp)')


def check_motion(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'V'; Hh = sm.height
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    pop_max = 0.0; pop_proc = 0.0; jerk_max = 0.0; jerk_proc = 0.0
    pop_joints = 0; keydens_min = float('inf')
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * 30)) + 1)
        angs = {k: [] for k in range(len(rig.joints))}
        for t in np.linspace(0, dur, n):
            ov = rig.sample(an, t)
            for k, j in enumerate(rig.joints):
                q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                angs[k].append(2 * math.degrees(math.acos(min(1.0, abs(float(q @ rest_q[k])) / (np.linalg.norm(q) + 1e-12)))))
        for s in an['samplers']:
            cnt = int(glb.g['accessors'][s['input']]['count'])
            if dur > 0:
                keydens_min = min(keydens_min, cnt / dur)
        for k, a in angs.items():
            a = np.array(a)
            if len(a) < 2:
                continue
            d1 = np.abs(np.diff(a)); p = float(d1.max())
            if p > 25:
                pop_joints += 1
            pop_max = max(pop_max, p)
            if '_FBX' in name:
                pass
            else:
                pop_proc = max(pop_proc, p)
            if len(a) >= 3:
                j = float(np.abs(np.diff(d1)).max())
                jerk_max = max(jerk_max, j)
                if '_FBX' not in name:
                    jerk_proc = max(jerk_proc, j)
    R.grade('V.pop_max', G, 'Bước nhảy góc lớn nhất 1 frame @30fps (độ) — interpolation giật', pop_max,
            TH_V['pop_warn'], TH_V['pop_fail'], '{:.1f}°',
            detail='Clip _FBX nhảy tới 52°/frame ở RightForeArm: key mocap thưa/lỗi, cần làm mượt (xem interp)')
    R.grade('V.pop_proc_max', G, 'Bước nhảy góc lớn nhất 1 frame ở clip procedural (độ)', pop_proc,
            TH_V['pop_warn'], TH_V['pop_fail'], '{:.1f}°',
            detail='Clip procedural tự sinh key đều nên pop phải nhỏ; >15° = key procedural lỗi')
    R.grade('V.jerk_max', G, 'Jerk góc lớn nhất (đổi gia tốc, độ/frame²)', jerk_max,
            TH_V['jerk_warn'], TH_V['jerk_fail'], '{:.1f}°',
            detail='Jerk = |Δ²góc|: giật 2 lần trong 3 frame liên tiếp (tăng tốc rồi đứng khựng)')
    R.grade('V.jerk_proc_max', G, 'Jerk góc lớn nhất ở clip procedural (độ/frame²)', jerk_proc,
            TH_V['jerk_warn'], TH_V['jerk_fail'], '{:.1f}°',
            detail='Clip procedural jerk phải nhỏ (key đều, Catmull-Rom mượt)')
    R.grade('V.pop_joint_count', G, 'Số (clip, xương) pop góc >25°/frame', pop_joints,
            TH_V['pop_joints_warn'], TH_V['pop_joints_fail'], '{:.0f}',
            detail='Đếm mọi xương vượt 25°/frame: càng nhiều xương pop thì càng nhiều key lỗi')
    R.grade('V.key_density', G, 'Mật độ key thấp nhất (key/giây)', keydens_min,
            TH_V['keydens_warn'], TH_V['keydens_fail'], '{:.1f}', higher_bad=False,
            detail='Key thưa (<10 key/s) = interpolation phải đoán nhiều, dễ giật (xem interp)')


def check_transitions(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'C'; Hh = sm.height
    anims = glb.g.get('animations', [])
    if len(anims) < 2:
        R.add('C.na', G, 'Chuyển clip (pop)', 'INFO', 'ít hơn 2 clip',
              'File chỉ có 0–1 clip nên không có chuyển clip để đo')
        return
    def pose_at(an, t):
        Wm = joint_world(rig, rig.sample(an, t))
        return [Wm[k][:3, 3].copy() for k in range(len(rig.joints))]
    pops = []
    for i in range(len(anims)):
        a, b = anims[i], anims[(i + 1) % len(anims)]
        Pa = pose_at(a, rig.duration(a)); Pb = pose_at(b, 0.0)
        diffs = sorted(((float(np.linalg.norm(Pa[k] - Pb[k]) * 1000), rig.names[k])
                        for k in range(len(rig.joints))), reverse=True)
        wL = next((v for v, nm in diffs if 'LeftHand' in nm and 'Index' not in nm), 0.0)
        wR = next((v for v, nm in diffs if 'RightHand' in nm and 'Index' not in nm), 0.0)
        hip = next((v for v, nm in diffs if nm.endswith(':Hips')), 0.0)
        pops.append(dict(a=a.get('name'), b=b.get('name'), mx=diffs[0][0], joint=diffs[0][1],
                         wL=wL, wR=wR, hip=hip))
    worst = max(pops, key=lambda p: p['mx'])
    R.grade('C.pop_max', G, 'Pop chuyển clip lớn nhất (lệch khớp, mm)', worst['mx'],
            TH_C['pop_warn'], TH_C['pop_fail'], '{:.0f} mm',
            detail=f"{worst['a']} → {worst['b']}: {worst['joint']} lệch {worst['mx']:.0f} mm — cần crossfade trong game")
    wworst = max(pops, key=lambda p: max(p['wL'], p['wR']))
    R.grade('C.pop_wrist', G, 'Pop cổ tay khi chuyển clip lớn nhất (mm)', max(wworst['wL'], wworst['wR']),
            TH_C['pop_warn'], TH_C['pop_fail'], '{:.0f} mm',
            detail=f"{wworst['a']} → {wworst['b']}: cổ tay L {wworst['wL']:.0f} mm, R {wworst['wR']:.0f} mm (xem clipdiff)")
    hworst = max(pops, key=lambda p: p['hip'])
    R.grade('C.pop_hip', G, 'Pop hông khi chuyển clip lớn nhất (mm)', hworst['hip'],
            TH_C['hip_warn'], TH_C['hip_fail'], '{:.0f} mm',
            detail=f"{hworst['a']} → {hworst['b']} — hông lệch ít thì thân không nhảy, chỉ tay/chân pop")
    fbx = [p for p in pops if '_FBX' in p['a'] or '_FBX' in p['b']]
    if fbx:
        fw = max(fbx, key=lambda p: p['mx'])
        R.grade('C.pop_fbx', G, 'Pop chuyển clip vào/ra _FBX lớn nhất (mm)', fw['mx'],
                TH_C['pop_warn'], TH_C['pop_fail'], '{:.0f} mm',
                detail=f"{fw['a']} → {fw['b']} — clip upload bắt đầu/kết thúc ở T-pose tay dang ngang, "
                       f"procedural bắt đầu/kết thúc tay buông (xem clipdiff --all)")
    proc = [p for p in pops if '_FBX' not in p['a'] and '_FBX' not in p['b']]
    if proc:
        pw = max(proc, key=lambda p: p['mx'])
        R.grade('C.pop_proc', G, 'Pop chuyển clip procedural↔procedural lớn nhất (mm)', pw['mx'],
                TH_C['pop_warn'], TH_C['pop_fail'], '{:.0f} mm',
                detail=f"{pw['a']} → {pw['b']} — clip procedural cùng về 1 tư thế gốc nên pop phải ≈ 0; "
                       f"lớn = tư thế kết thúc khác tư thế gốc (vd. Death gục xuống)")
    nbad = sum(1 for p in pops if p['mx'] > TH_C['pop_fail'])
    R.grade('C.n_bad', G, 'Số cặp chuyển clip pop >250 mm', nbad,
            TH_C['nbad_warn'], TH_C['nbad_fail'], '{:.0f}',
            detail='; '.join(f"{p['a']}→{p['b']}" for p in pops if p['mx'] > TH_C['pop_fail']) or 'không có cặp nào pop >250 mm')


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
# F — FBX (đọc binary thật, không cần Blender)
# Header: 'Kaydara FBX Binary  \0' (23 byte) + version uint32 (7300/7400/7500).
# Mỗi record: endOffset + numProps + propListLen (uint32, hoặc uint64 nếu version>=7500)
# + nameLen uint8 + tên + properties + record con; record null 13/25 byte 0 kết thúc list.
# Property: 1 byte kiểu (Y/C/I/F/D/L = số; f/d/l/i/b = mảng + S = chuỗi + R = raw).
# ----------------------------------------------------------------------------
def _parse_fbx(data):
    # Header 27 byte: magic 21 byte ('Kaydara FBX Binary' + 2 khoảng trắng + \0),
    # 2 byte dự trữ, rồi version uint32 ở offset 23 (7300/7400). Node đầu tiên ở offset 27.
    if len(data) < 27 or data[:21] != b'Kaydara FBX Binary  \x00':
        return None
    version = struct.unpack('<I', data[23:27])[0]
    is64 = version >= 7500
    import zlib

    def parse_props(buf, off, nprops):
        props = []
        for _ in range(nprops):
            t = chr(buf[off]); off += 1
            if t == 'Y': props.append(struct.unpack('<h', buf[off:off + 2])[0]); off += 2
            elif t == 'C': props.append(bool(buf[off])); off += 1
            elif t == 'I': props.append(struct.unpack('<i', buf[off:off + 4])[0]); off += 4
            elif t == 'F': props.append(struct.unpack('<f', buf[off:off + 4])[0]); off += 4
            elif t == 'D': props.append(struct.unpack('<d', buf[off:off + 8])[0]); off += 8
            elif t == 'L': props.append(struct.unpack('<q', buf[off:off + 8])[0]); off += 8
            elif t in 'fdl ib'.replace(' ', ''):
                ln, enc, clen = struct.unpack('<III', buf[off:off + 12]); off += 12
                raw = buf[off:off + clen]; off += clen
                if enc == 1: raw = zlib.decompress(raw)
                fmt = {'f': 'f', 'd': 'd', 'l': 'q', 'i': 'i', 'b': '?'}[t]
                sz = struct.calcsize(fmt)
                props.append(list(struct.unpack('<%d%s' % (ln, fmt), raw[:ln * sz])))
            elif t == 'S':
                ln = struct.unpack('<I', buf[off:off + 4])[0]; off += 4
                props.append(buf[off:off + ln].decode('utf8', 'replace')); off += ln
            elif t == 'R':
                ln = struct.unpack('<I', buf[off:off + 4])[0]; off += 4
                props.append(buf[off:off + ln]); off += ln
            else:
                raise ValueError('kiểu property FBX lạ: ' + t)
        return props, off

    def parse_node(buf, off):
        if is64:
            end, nprops, _plen = struct.unpack('<QQQ', buf[off:off + 24]); off += 24
        else:
            end, nprops, _plen = struct.unpack('<III', buf[off:off + 12]); off += 12
        if end == 0: return None, off + 1   # record null: chỉ còn 1 byte nameLen = 0
        nlen = buf[off]; off += 1
        name = buf[off:off + nlen].decode('utf8', 'replace'); off += nlen
        props, off = parse_props(buf, off, nprops)
        children = []
        while off < end:
            child, off = parse_node(buf, off)
            if child is None: break
            children.append(child)
        return (name, props, children), end

    nodes = []; off = 27
    while off < len(data):
        nd, off = parse_node(data, off)
        if nd is None: break
        nodes.append(nd)
    return version, nodes


def check_fbx(path, R):
    """Kiểm file FBX thật, ghi 6 mục nhóm F. Trả True nếu đọc được FBX binary."""
    G = 'F'
    try:
        data = open(path, 'rb').read()
    except OSError as e:
        R.add('F.magic', G, 'FBX binary (magic Kaydara)', 'FAIL', 'không đọc được file', str(e))
        return False
    parsed = _parse_fbx(data)
    if parsed is None:
        R.add('F.magic', G, 'FBX binary (magic Kaydara)', 'FAIL', 'sai magic',
              'File không bắt đầu bằng "Kaydara FBX Binary" — có thể là FBX ASCII hoặc file khác')
        R.add('F.version', G, 'Version FBX', 'INFO', 'không đọc được', 'Không parse được header FBX binary')
        R.add('F.bones', G, 'Số xương (LimbNode)', 'INFO', 'không đọc được', '')
        R.add('F.actions', G, 'Số action/take (AnimationStack)', 'INFO', 'không đọc được', '')
        R.add('F.weights', G, 'Có weight skin (Cluster)', 'INFO', 'không đọc được', '')
        R.add('F.names', G, 'Tên xương có ký tự lạ', 'INFO', 'không đọc được', '')
        return False
    version, nodes = parsed
    R.fbx_applies = True
    R.add('F.magic', G, 'FBX binary (magic Kaydara)', 'PASS', 'Kaydara FBX Binary',
          f'{len(data):,} byte')
    R.add('F.version', G, 'Version FBX', 'PASS' if version in (7300, 7400, 7500) else 'WARN',
          str(version), 'Chuẩn thường gặp: 7300 (Blender ≤3.x) / 7400 (Blender 4.x/5.x) / 7500')
    objs = next((c for (n, p, c) in nodes if n == 'Objects'), [])
    bones = []; stacks = 0; clusters = 0; weight_entries = 0; weighted_verts = 0

    def walk(ns):
        nonlocal stacks, clusters, weight_entries, weighted_verts
        for (n, p, c) in ns:
            # Model/Deformer: props = [id, "Tên\0\x01Class", type] — tên ở p[1], loại ở p[2]
            if n == 'Model' and len(p) >= 3 and p[2] in ('LimbNode', 'Root'):
                bones.append(str(p[1]).split('\x00')[0])
            elif n == 'AnimationStack': stacks += 1
            elif n == 'Deformer' and len(p) >= 3 and p[2] == 'Cluster':
                clusters += 1
                for (cn, cp, _cc) in c:
                    if cn == 'Weights' and cp: weight_entries += len(cp[0]) if isinstance(cp[0], list) else 1
                    if cn == 'Indexes' and cp: weighted_verts += len(cp[0]) if isinstance(cp[0], list) else 1
            walk(c)
    walk(objs)
    R.grade('F.bones', G, 'Số xương (LimbNode/Root)', len(bones), 15, 5, '{:.0f}',
            detail=', '.join(bones[:8]) + (' …' if len(bones) > 8 else ''), higher_bad=False)
    R.add('F.actions', G, 'Số action/take (AnimationStack)', 'PASS' if stacks >= 1 else 'FAIL',
          str(stacks), 'Mỗi AnimationStack = 1 take/action trong Blender')
    R.add('F.weights', G, 'Có weight skin (Cluster)', 'PASS' if weight_entries > 0 else 'FAIL',
          f'{weight_entries:,} weight / {weighted_verts:,} đỉnh',
          f'{clusters} Cluster (Deformer) — 0 weight = mesh chưa skin hoặc weight mất khi xuất')
    weird = [b for b in bones if '/' in b or any(ch.isspace() for ch in b) or any(ord(ch) > 127 for ch in b)]
    R.add('F.names', G, 'Tên xương có ký tự lạ (/, khoảng trắng, không-ASCII)', 'PASS' if not weird else 'FAIL',
          str(len(weird)), (', '.join(weird[:6]) if weird else 'Tên sạch [A-Za-z0-9_.-] — GLTFExporter không bỏ animation'))
    return True


def run_fbx_only(path, verbose=True):
    """Input chính là .fbx: chỉ chạy nhóm F (không có mesh glTF để đo S/G/R/A/P/T/H/X)."""
    R = Report(path); R.meta = dict(size=os.path.getsize(path))
    check_fbx(path, R)
    if verbose: print_report(R)
    return R


# ----------------------------------------------------------------------------
# REGRESSION --baseline: so report JSON lần chạy trước với lần chạy hiện tại.
# Khớp theo tên file + (id, clip); chỉ so trạng thái (INFO bỏ qua). Trả dict diff.
# ----------------------------------------------------------------------------
RANK = {'FAIL': 0, 'WARN': 1, 'INFO': 2, 'PASS': 3}


def diff_baseline(reports, baseline_path):
    try:
        base = json.load(open(baseline_path, encoding='utf8'))
    except Exception as e:
        print(f'WARN: không đọc được baseline {baseline_path}: {e}')
        return {}
    by_file = {b['file']: b for b in base}
    out = {}
    for R in reports:
        b = by_file.get(os.path.basename(R.path))
        if b is None:
            print(f'--baseline: {os.path.basename(R.path)}: không có trong baseline, bỏ qua so sánh')
            continue
        bmap = {(i['id'], i.get('clip')): i['status'] for i in b.get('items', [])}
        reg, imp, same = [], [], 0
        for i in R.items:
            old = bmap.get((i['id'], i.get('clip')))
            if old is None or old == 'INFO' or i['status'] == 'INFO': continue
            if RANK[i['status']] < RANK[old]: reg.append((i['id'], i.get('clip'), old, i['status'], i['value']))
            elif RANK[i['status']] > RANK[old]: imp.append((i['id'], i.get('clip'), old, i['status'], i['value']))
            else: same += 1
        s_old = b.get('score'); s_new, _, _ = R.score()
        sn_old = b.get('score_new'); sn_new = R.score_new()
        out[os.path.basename(R.path)] = dict(score_old=s_old, score_new=s_new,
                                             score_new_old=sn_old, score_new_new=sn_new,
                                             regressed=reg, improved=imp, unchanged=same)
        print(f'\n--baseline {os.path.basename(R.path)}: điểm cũ {s_old} → {s_new}'
              + (f' (điểm mới {sn_old} → {sn_new})' if sn_old is not None else '')
              + f' · {len(reg)} mục TỤT · {len(imp)} mục CẢI THIỆN · {same} mục giữ nguyên')
        for cid, clip, o, n, v in reg:
            print(f'   TỤT  {cid} [{clip or "-"}]: {o} → {n}  ({v})')
        for cid, clip, o, n, v in imp:
            print(f'   TỐT  {cid} [{clip or "-"}]: {o} → {n}  ({v})')
    return out


# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# NHOM MOI U/Q/K (dot 3, 2026-12-02, Track B — user yeu cau mo rong them nua)
# U position/don vi (loi Hips x100 vong 15 clip) * Q secondary motion (jitter,
# overshoot, lag tay-vai) * K retarget readiness (phu xuong chuan Mixamo/CMU).
# ----------------------------------------------------------------------------
TH_U = dict(hips_rest_dev_warn=0.20, hips_rest_dev_fail=0.35,  # |hips_rest_y/H - 0,5|
            hips_range_warn=0.50, hips_range_fail=1.50,        # bien do Hips y moi clip / H
            ground_warn=0.01, ground_fail=0.05,                # mesh thap nhat duoi dat (m)
            upaxis_warn=1.20, upaxis_fail=1.50,                # AABB Z/Y (nam ngang/lat)
            drift_warn=0.02, drift_fail=0.10,                  # troi rong clip tai cho / H
            loop_warn=50, loop_fail=250,                       # lech dau-cuoi clip loop (mm)
            start_rest_warn=100, start_rest_fail=250,          # dau clip lech tu the nghi (mm)
            bob_warn=0.15, bob_fail=0.30)                      # bien do Hips y trong 1 clip / H
TH_Q = dict(hand_jitter_warn=8, hand_jitter_fail=20,           # RMS hieu cap 2 tay (mm)
            foot_jitter_warn=8, foot_jitter_fail=20,           # RMS hieu cap 2 chan (mm)
            overshoot_warn=0.15, overshoot_fail=0.30,          # tay di them sau khi vai dung (m)
            lag_warn=5, lag_fail=10,                           # tre tay-vai (frame @30fps)
            hipchest_lag_warn=5, hipchest_lag_fail=10,         # tre hong-nguc (frame)
            jitter_fbx_warn=15, jitter_fbx_fail=30,            # jitter tay o clip _FBX (mm)
            jitter_peak_warn=30, jitter_peak_fail=60)          # hieu cap 2 lon nhat tay (mm)
TH_K = dict(mixamo_cov_warn=90, mixamo_cov_fail=70,            # phu Mixamo 30 xuong (%)
            cmu_cov_warn=90, cmu_cov_fail=70,                  # phu CMU 31 xuong theo role (%)
            missing_core_warn=1, missing_core_fail=3,          # so role loi thieu
            extra_warn=10, extra_fail=20,                      # so xuong thua ngoai chuan
            depth_warn=12, depth_fail=15,                      # do sau hierarchy max
            pairs_warn=1, pairs_fail=3)                        # so xuong le L/R khong doi
CORE_ROLES = ['hips', 'spine', 'chest', 'neck', 'head',
              'shoulder_L', 'shoulder_R', 'upperarm_L', 'upperarm_R',
              'lowerarm_L', 'lowerarm_R', 'hand_L', 'hand_R',
              'upperleg_L', 'upperleg_R', 'lowerleg_L', 'lowerleg_R',
              'foot_L', 'foot_R', 'toe_L', 'toe_R']
CMU_ROLE = {'root': 'hips', 'lowerback': 'spine', 'upperback': 'spine', 'thorax': 'chest',
            'lowerneck': 'neck', 'upperneck': 'neck', 'head': 'head',
            'lclavicle': 'shoulder_L', 'rclavicle': 'shoulder_R',
            'lhumerus': 'upperarm_L', 'rhumerus': 'upperarm_R',
            'lelbow': 'lowerarm_L', 'relbow': 'lowerarm_R',
            'lwrist': 'hand_L', 'rwrist': 'hand_R', 'lhand': 'hand_L', 'rhand': 'hand_R',
            'lfemur': 'upperleg_L', 'rfemur': 'upperleg_R',
            'ltibia': 'lowerleg_L', 'rtibia': 'lowerleg_R',
            'lfoot': 'foot_L', 'rfoot': 'foot_R', 'ltoes': 'toe_L', 'rtoes': 'toe_R',
            'lthumb': 'hand_L', 'rthumb': 'hand_R', 'lfingers': 'hand_L', 'rfingers': 'hand_R'}


# --- Nguong nhom Y (tay xuyen than) ---
TH_Y = dict(pen_warn=15.0, pen_fail=25.0,        # mat do dinh than trong 100mm quanh co tay (dinh/1000 dinh than)
            frames_warn=0.10, frames_fail=0.20,  # ti le frame co tay nam trong than
            fore_warn=60.0, fore_fail=40.0)      # khoang cach giua cang tay - dinh than gan nhat TRONG CLIP XOAY (mm, nho = xau;
                                                 # chi do trong clip xoay vi cang tay buong sat ao luc thuong cung chi 80-197 mm)

# --- Nguong nhom Z (chan trai bien dang, doi chieu L/R) ---
TH_Z = dict(knee_warn=15.0, knee_fail=25.0,      # chenh goi max L/R (do)
            slide_warn=0.05, slide_fail=0.10,    # chenh truot chan L/R / H
            lift_warn=0.05, lift_fail=0.10,      # chenh nhac chan L/R (m)
            ankle_warn=10.0, ankle_fail=20.0,    # chenh xoan co chan L/R (do)
            weight_warn=0.20, weight_fail=0.40,  # chenh so dinh chan L/R chi pho / tong
            flex_warn=120.0, flex_fail=140.0,    # goi trai gap toi da (do)
            bonelen_warn=10.0, bonelen_fail=20.0)  # chenh dai xuong chan L/R luc nghi (mm)

"""VONG 5 (mesh) — nhom test E + TH_E cho rigclaude_test.py.
So do that (meshcheck CLI, cung ham rc.mesh_stats_arrays):
- HT2 15 clip: dup_verts 52,0% FAIL; dup_tris 2 WARN; nonman_weld 5 WARN;
  winding 10 WARN; boundary_raw 13.580 WARN; islands_raw 1.003 FAIL;
  inv_normals 34; selfx 0; uv_overlap 15; aspect 0,30%.
- boss1 v4_fixed: boundary_raw 24.498 FAIL; islands_raw 1.819 FAIL;
  boundary_weld 52 (0,07%); uv_overlap 432 WARN; uv_zero 17 WARN.
- boss1 12_sgyz: boundary_raw 24.326 + islands_raw 1.781 (KHOP EXACT so lieu cu);
  inv_normals 136 WARN.
- LHS: dup_verts_uv 592 FAIL; islands_raw 544 FAIL (so lieu cu 708 do tren
  bien the file khac); boundary_raw 15.990 WARN.
- ThanDieu: ban nhat — dup_tris 196, degen 2.347, degen_weld 2.347,
  nonman_raw 124 / nonman_weld 378, winding 721, inv_normals 394,
  islands_raw 1.814, uv_overlap 543, dup_verts_uv 851 (E ~31).
- Mat suy bien chi dem 1 lan (o degen/degen_weld): khong dem lai o
  canh/dao/aspect/UV-overlap/selfx (ThanDieu nonman_weld 2.350 -> 378
  sau khi loc mat suy bien).
- Nguong TH_E GIONG HET MESH_TH trong rigclaude.py (dong bo tay khi sua).
"""

TH_E = dict(dup_verts_pct_warn=0.30, dup_verts_pct_fail=0.50,   # ti le dinh trung vi tri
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
            texel_ratio_warn=2.0, texel_ratio_fail=4.0)       # ti le texel max/min giua cac prim

_SPIN_RE = re.compile(r'spin|xoay|toan|phong|kick|cuoc|tornado|quay|whirl', re.I)


def _quat_yaw(q):
    """Yaw (xoay quanh truc dung Y) cua 1 quaternion, radian."""
    x, y, z, w = [float(v) for v in q]
    n = math.sqrt(x * x + y * y + z * z + w * w) + 1e-12
    x, y, z, w = x / n, y / n, z / n, w / n
    r20 = 2 * (x * z - y * w)
    r00 = 1 - 2 * (y * y + z * z)
    return math.atan2(-r20, r00)


def _hips_yaw_range(rig, an):
    """Bien do yaw (xoay quanh truc dung) cua Hips trong 1 clip, do — do tu
    kenh xoay LOCAL cua Hips (khong dung ma tran world: khi than nghien/ngua
    trong luc xoay, yaw world dao dong vo nghia — ToanPhongCuoc world 780°,
    local 368° ~ dung 1 vong xoay 360°)."""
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
        yaws.append(_quat_yaw(q))
    yaws = np.unwrap(np.array(yaws))
    return float(np.degrees(yaws.max() - yaws.min())) if len(yaws) else 0.0


def _torso_verts(sm, roles, n_joints, cap=3000):
    """Dinh thuoc ve than (hips/spine/chest), subsample toi da cap dinh.
    Tra (P, J, W, n_torso)."""
    torso_ks = [roles[k] for k in ('hips', 'spine', 'chest') if k in roles]
    if not torso_ks:
        return None, None, None, 0
    D = sm.dense(n_joints)
    dom_v = np.argmax(D, axis=1)
    idx = np.where(np.isin(dom_v, torso_ks))[0]
    if len(idx) == 0:
        return None, None, None, 0
    if len(idx) > cap:
        idx = idx[np.linspace(0, len(idx) - 1, cap).astype(int)]
    return sm.P[idx], sm.J[idx], sm.W[idx], len(idx)


def check_arm_pen(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    """Nhom Y — Tay xuyen than khi xoay/da.
    Phuong phap: pose dinh than (hips/spine/chest) theo tung frame (LBS 5 fps),
    do voi co tay + diem giua cang tay moi ben:
      - mat do xuyen: so dinh than trong hinh cau 100 mm quanh co tay / 1000 dinh than
        (nghi = 0; tay buong sat ao ~10; tay xuyen vao than khi xoay ~33)
      - ti le frame co tay nam trong than (mat do > 20/1000)
      - khoang cach giua cang tay - dinh than gan nhat, CHI TRONG CLIP XOAY
        (cang tay buong sat ao luc thuong cung chi 80-197 mm nen do moi ben moi clip
        bao FAIL gia — Idle L 92 mm, Walk L 80 mm; chi clip xoay moi phan biet:
        ToanPhongCuoc R 10 mm FAIL, L 107 mm PASS)
    Do that file 4 clip: ToanPhongCuoc L 33,5 / R 32,0 (FAIL), frame xuyen 11% L /
    8% R (WARN); giua cang trong clip xoay R 10 mm (FAIL); Idle/Walk/Run <= 13,8 (PASS)."""
    G = 'Y'
    Pt, Jt, Wt, n_torso = _torso_verts(sm, roles, len(rig.joints))
    if Pt is None or n_torso == 0 or 'hand_L' not in roles:
        for cid, name in (('Y.arm_pen_L', 'Tay L xuyên thân lớn nhất (mật độ đỉnh thân quanh cổ tay)'),
                          ('Y.arm_pen_R', 'Tay R xuyên thân lớn nhất (mật độ đỉnh thân quanh cổ tay)'),
                          ('Y.arm_pen_frames', 'Tỉ lệ frame cổ tay nằm trong thân'),
                          ('Y.arm_pen_spin', 'Tay xuyên thân lớn nhất trong clip xoay/đá'),
                          ('Y.forearm_pen_spin', 'Cẳng tay lún vào vùng thân trong clip xoay/đá')):
            R.add(cid, G, name, 'INFO', 'không áp dụng', 'thiếu xương tay hoặc đỉnh thân')
        return
    per_side = {s: dict(pen=0.0, pen_clip='', frames=0.0) for s in ('L', 'R')}
    spin_pen = 0.0; spin_clip = ''; spin_yaw = 0.0
    spin_fore = 1e9; spin_fore_clip = ''; spin_fore_side = ''
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        dur = rig.duration(an)
        n = max(2, int(round(dur * 5)) + 1)
        yaw = _hips_yaw_range(rig, an)
        is_spin = bool(_SPIN_RE.search(name)) or yaw > 150.0
        for s in ('L', 'R'):
            if f'hand_{s}' not in roles or f'lowerarm_{s}' not in roles:
                continue
            kh, kl = roles[f'hand_{s}'], roles[f'lowerarm_{s}']
            dens = []
            fore_min = 1e9
            for t in np.linspace(0, dur, n):
                Wm = joint_world(rig, rig.sample(an, t))
                M = np.array([Wm[k] @ rig.ibm[k] for k in range(len(rig.joints))])
                Pp = rc.lbs(Pt, Jt, Wt, M)
                ph = Wm[kh][:3, 3]
                d = np.linalg.norm(Pp - ph, axis=1)
                dens.append(float((d < 0.100).sum()) / n_torso * 1000.0)
                mid = (Wm[kl][:3, 3] + ph) / 2
                fore_min = min(fore_min, float(np.linalg.norm(Pp - mid, axis=1).min()))
            dens = np.array(dens)
            dmax = float(dens.max())
            ffrac = float((dens > 20.0).mean())
            if dmax > per_side[s]['pen']:
                per_side[s]['pen'], per_side[s]['pen_clip'] = dmax, name
            if ffrac > per_side[s]['frames']:
                per_side[s]['frames'] = ffrac
            if is_spin and dmax > spin_pen:
                spin_pen, spin_clip, spin_yaw = dmax, name, yaw
            if is_spin and fore_min * 1000.0 < spin_fore:
                spin_fore, spin_fore_clip, spin_fore_side = fore_min * 1000.0, name, s
    for s in ('L', 'R'):
        d = per_side[s]
        R.grade(f'Y.arm_pen_{s}', G, f'Tay {s} xuyên thân lớn nhất (mật độ đỉnh thân quanh cổ tay)',
                d['pen'], TH_Y['pen_warn'], TH_Y['pen_fail'], '{:.1f} đỉnh/1000', clip=d['pen_clip'],
                detail=f'clip {d["pen_clip"]} — cổ tay nằm trong khối thân: {d["pen"]:.1f} đỉnh thân/1000 trong bán kính 100 mm (nghỉ = 0, tay buông sát áo ~10)')
    fmax = max(per_side['L']['frames'], per_side['R']['frames'])
    R.grade('Y.arm_pen_frames', G, 'Tỉ lệ frame cổ tay nằm trong thân',
            fmax, TH_Y['frames_warn'], TH_Y['frames_fail'], '{:.0%}',
            detail='frame có mật độ đỉnh thân quanh cổ tay > 20/1000 (tay xuyên hẳn vào khối thân, không chỉ chạm áo)')
    if spin_clip:
        R.grade('Y.arm_pen_spin', G, 'Tay xuyên thân lớn nhất trong clip xoay/đá',
                spin_pen, TH_Y['pen_warn'], TH_Y['pen_fail'], '{:.1f} đỉnh/1000', clip=spin_clip,
                detail=f'clip {spin_clip} — xoay hông {spin_yaw:.0f}°, tay vung xuyên qua thân khi xoay 360°/đá cao')
        R.grade('Y.forearm_pen_spin', G, 'Cẳng tay lún vào vùng thân trong clip xoay/đá',
                spin_fore, TH_Y['fore_warn'], TH_Y['fore_fail'], '{:.0f} mm', clip=spin_fore_clip,
                higher_bad=False,
                detail=f'clip {spin_fore_clip} bên {spin_fore_side} — điểm giữa cẳng tay tới đỉnh thân gần nhất (clip thường 80–197 mm, chỉ lún sâu khi xuyên thân)')
    else:
        R.add('Y.arm_pen_spin', G, 'Tay xuyên thân lớn nhất trong clip xoay/đá', 'PASS', '0,0 đỉnh/1000',
              'không có clip xoay/đá (tên không khớp spin/xoay/kick/cuộc và yaw hông ≤ 150°)')
        R.add('Y.forearm_pen_spin', G, 'Cẳng tay lún vào vùng thân trong clip xoay/đá', 'PASS', '—',
              'không có clip xoay/đá')


def check_leg_asym(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    """Nhom Z — Bien dang chan trai (doi chieu L/R).
    Nguon so: _leg_samples (goi/co chan/nhac/truot tung clip) + weight skin + do dai
    xuong luc nghi. Do that file 4 clip (ToanPhongCuoc_FBX):
      goi max L 124,1° vs R 92,8° (chenh 31,4° FAIL); truot L 0,586 m vs R 0,015 m
      (chenh 28,6%H FAIL — chan trai tru truot khi lam tru xoay); nhac L 0,511 m vs
      R 0,815 m (chenh 0,304 m FAIL); xoan co chan chenh 6,0° (PASS);
      dinh chan L 2.288 vs R 870 (chenh 44,9% FAIL — weight lech han sang trai);
      goi trai gap toi da 124,1° (WARN, gan gioi han 140°)."""
    G = 'Z'
    Hh = sm.height
    try:
        ls = rc._leg_samples(glb)
    except Exception as e:
        R.add('Z.knee_asym', G, 'Chênh góc gối max L/R', 'INFO', 'không áp dụng', f'không đo được chân: {e}')
        return
    clips = ls.get('clips', {})
    knee_asym = 0.0; knee_clip = ''
    slide_asym = 0.0; slide_clip = ''
    lift_asym = 0.0; lift_clip = ''
    ankle_asym = 0.0; ankle_clip = ''
    flex_L = 0.0; flex_clip = ''
    for name, cd in clips.items():
        sides = cd.get('sides', {})
        if 'L' not in sides or 'R' not in sides:
            continue
        L, Rr = sides['L'], sides['R']
        dk = abs(L['th_max'] - Rr['th_max'])
        if dk > knee_asym:
            knee_asym, knee_clip = dk, name
        ds = abs(L['slide'] - Rr['slide']) / Hh
        if ds > slide_asym:
            slide_asym, slide_clip = ds, name
        dl = abs(L['lift'] - Rr['lift'])
        if dl > lift_asym:
            lift_asym, lift_clip = dl, name
        da = abs(L['phi_max'] - Rr['phi_max'])
        if da > ankle_asym:
            ankle_asym, ankle_clip = da, name
        if L['th_max'] > flex_L:
            flex_L, flex_clip = L['th_max'], name
    R.grade('Z.knee_asym', G, 'Chênh góc gối max L/R',
            knee_asym, TH_Z['knee_warn'], TH_Z['knee_fail'], '{:.1f}°', clip=knee_clip,
            detail=f'clip {knee_clip} — gối trái gập sâu hơn gối phải (chân trái chịu tải/xoắn lệch)')
    R.grade('Z.slide_asym', G, 'Chênh trượt chân L/R / H',
            slide_asym, TH_Z['slide_warn'], TH_Z['slide_fail'], '{:.1%}', clip=slide_clip,
            detail=f'clip {slide_clip} — chân trái trượt khi làm trụ, chân phải gần như không trượt')
    R.grade('Z.lift_asym', G, 'Chênh nhấc chân L/R',
            lift_asym, TH_Z['lift_warn'], TH_Z['lift_fail'], '{:.3f} m', clip=lift_clip,
            detail=f'clip {lift_clip} — 2 chân nhấc cao thấp khác nhau (đá lệch biên độ)')
    R.grade('Z.ankle_twist_asym', G, 'Chênh xoắn cổ chân L/R',
            ankle_asym, TH_Z['ankle_warn'], TH_Z['ankle_fail'], '{:.1f}°', clip=ankle_clip,
            detail=f'clip {ankle_clip} — cổ chân trái xoắn lệch so với phải (bàn chân vặn)')
    R.grade('Z.knee_flex_L', G, 'Gối trái gập tối đa',
            flex_L, TH_Z['flex_warn'], TH_Z['flex_fail'], '{:.1f}°', clip=flex_clip,
            detail=f'clip {flex_clip} — gối trái gập sâu khi làm trụ xoay (giới hạn giải phẫu ~140°)')
    # --- weight chan L vs R (tinh) ---
    D = sm.dense(len(rig.joints))
    dom_v = np.argmax(D, axis=1)
    dom_c = {}
    mass = {}
    for s in ('L', 'R'):
        ks = [roles[k] for k in (f'upperleg_{s}', f'lowerleg_{s}', f'foot_{s}') if k in roles]
        dom_c[s] = int(np.isin(dom_v, ks).sum()) if ks else 0
        mass[s] = float(D[:, ks].sum()) if ks else 0.0
    tot = dom_c['L'] + dom_c['R']
    w_asym = abs(dom_c['L'] - dom_c['R']) / tot if tot else 0.0
    R.grade('Z.weight_asym', G, 'Chênh số đỉnh chân L/R chiếm ưu thế',
            w_asym, TH_Z['weight_warn'], TH_Z['weight_fail'], '{:.1%}',
            detail=f'đỉnh chân L {dom_c["L"]} vs R {dom_c["R"]} (khối weight L {mass["L"]:.0f} vs R {mass["R"]:.0f}) — weight lệch hẳn sang chân trái')
    # --- do dai xuong chan L/R luc nghi (giong L.bonelen_LR) ---
    W0 = ls.get('rest', {}).get('W0') or joint_world(rig, {})
    max_lr = 0.0; wname = ''
    for up, lo in (('upperleg', 'lowerleg'), ('lowerleg', 'foot'), ('foot', 'toe')):
        if f'{up}_L' in roles and f'{lo}_L' in roles and f'{up}_R' in roles and f'{lo}_R' in roles:
            ll = float(np.linalg.norm(W0[roles[f'{lo}_L']][:3, 3] - W0[roles[f'{up}_L']][:3, 3]))
            lr = float(np.linalg.norm(W0[roles[f'{lo}_R']][:3, 3] - W0[roles[f'{up}_R']][:3, 3]))
            if abs(ll - lr) * 1000 > max_lr:
                max_lr, wname = abs(ll - lr) * 1000, f'{up}→{lo}'
    R.grade('Z.leg_bonelen_LR', G, 'Chênh dài xương chân L/R lúc nghỉ (đo lại cho nhóm Z)',
            max_lr, TH_Z['bonelen_warn'], TH_Z['bonelen_fail'], '{:.1f} mm', detail=wname)


def check_mesh(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    """Nhom E — Loi mesh (dinh/mat/canh/UV/tu cat).
    Dung chung rc.mesh_stats_arrays() voi lenh `meshcheck` (CLI) nen so lieu
    khop nhau 100%. Chi do tren cac primitive DA SKIN (sm) — giong cac nhom
    khac; muon do toan bo file (ke ca mesh chua skin) dung `meshcheck`.
    Phan biet THO vs SAU HAN: so tho (chua han) phan anh file xuat ra sao
    (UV seam tach dinh); so sau han moi la loi topology that (lo hong,
    non-manifold, winding). Mat suy bien chi dem 1 lan o degen/degen_weld.
    Do that: HT2 E=74 (2 FAIL/4 WARN/15 PASS); boss1 v4_fixed E=67;
    12_sgyz E=76; LHS E=80; ThanDieu E=31 (10 FAIL/3 WARN/8 PASS)."""
    G = 'E'
    g = glb.g
    UV = np.zeros((len(sm.P), 2)); HU = np.zeros(len(sm.P), bool)
    texel = []
    tri_off = 0
    for (mi, pi, off, n) in sm.prims:
        p = g['meshes'][mi]['primitives'][pi]
        at = p['attributes']
        if 'indices' in p:
            ntri = len(glb.acc(p['indices']).ravel()) // 3
        else:
            ntri = n // 3
        if 'TEXCOORD_0' in at:
            uv = glb.acc(at['TEXCOORD_0']).astype(float)
            UV[off:off + n] = uv; HU[off:off + n] = True
            Fp = sm.F[tri_off:tri_off + ntri]
            Pp = sm.P[off:off + n]
            Fl = Fp - off
            v0, v1, v2 = Pp[Fl[:, 0]], Pp[Fl[:, 1]], Pp[Fl[:, 2]]
            a3 = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1).sum()
            u0, u1, u2 = uv[Fl[:, 0]], uv[Fl[:, 1]], uv[Fl[:, 2]]
            au = 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) -
                              (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0])).sum()
            if a3 > 0:
                texel.append((g['meshes'][mi].get('name', f'mesh{mi}') + f'#{pi}',
                              round(float(np.sqrt(au) / np.sqrt(a3)), 4)))
        tri_off += ntri
    eps = max(1e-5 * max(1.0, sm.height), getattr(glb, 'weld_eps_abs', 0.0))
    st = rc.mesh_stats_arrays(sm.P, sm.F, sm.N, UV, HU, eps, texel_per_prim=texel)
    TH = TH_E
    R.grade('E.dup_verts', G, 'Đỉnh trùng vị trí (chưa hàn)', st['dup_verts_pct'],
            TH['dup_verts_pct_warn'], TH['dup_verts_pct_fail'], '{:.1%}',
            detail=f"{st['dup_verts']} đỉnh trùng / {st['verts']} — hàn còn {st['welded_verts']} đỉnh (Blender/Tripo tách đỉnh ở UV seam/hard edge)")
    R.grade('E.dup_verts_uv', G, 'Đỉnh thừa thật (cùng vị trí + cùng UV)', st['dup_verts_uv'],
            TH['dup_verts_uv_warn'], TH['dup_verts_uv_fail'], '{:.0f}',
            detail='đỉnh trùng cả vị trí lẫn UV — thừa 100%, hàn không làm mất chi tiết')
    R.grade('E.dup_tris', G, 'Tam giác trùng (theo vị trí)', st['dup_tris'],
            TH['dup_tris_warn'], TH['dup_tris_fail'], '{:.0f}',
            detail='2 tam giác cùng 3 đỉnh sau khi hàn — mặt đúp che lỗ, xóa 1 cái sẽ lộ lỗ (xem meshfix)')
    R.grade('E.degen', G, 'Mặt suy biến (diện tích ≈ 0)', st['degen'],
            TH['degen_warn'], TH['degen_fail'], '{:.0f}',
            detail='tam giác có diện tích < 1e-12 m² — normal không xác định, gây sọc đen khi render')
    R.grade('E.degen_weld', G, 'Mặt sụp đổ sau khi hàn', st['degen_weld'],
            TH['degen_weld_warn'], TH['degen_weld_fail'], '{:.0f}',
            detail='tam giác có 2 đỉnh trùng nhau sau khi hàn (ThanDieu: 2.347) — rác từ lúc xuất/convert')
    R.grade('E.boundary_raw', G, 'Cạnh biên THÔ (chưa hàn)', st['boundary_raw'],
            TH['boundary_raw_warn'], TH['boundary_raw_fail'], '{:.0f}',
            detail=f"{st['boundary_raw_pct']:.1%} cạnh chỉ thuộc 1 tam giác — gồm cả UV seam (bình thường) lẫn lỗ hở thật")
    R.grade('E.boundary_weld', G, 'Cạnh biên SAU HÀN (lỗ hở thật)', st['boundary_weld_pct'],
            TH['boundary_weld_pct_warn'], TH['boundary_weld_pct_fail'], '{:.2%}',
            detail=f"{st['boundary_weld']} cạnh biên sau khi hàn — lỗ hở thật, nhìn xuyên vào trong (boss1 v4_fixed: 52)")
    R.grade('E.nonman_raw', G, 'Cạnh non-manifold THÔ', st['nonman_raw'],
            TH['nonman_raw_warn'], TH['nonman_raw_fail'], '{:.0f}',
            detail='cạnh thuộc > 2 tam giác (chưa hàn) — vùng mesh chồng đúp')
    R.grade('E.nonman_weld', G, 'Cạnh non-manifold SAU HÀN', st['nonman_weld'],
            TH['nonman_weld_warn'], TH['nonman_weld_fail'], '{:.0f}',
            detail='cạnh thuộc > 2 tam giác sau khi hàn (HT2: 5 — khớp số liệu cũ; ThanDieu: 378)')
    R.grade('E.isolated', G, 'Đỉnh cô lập (không thuộc tam giác)', st['isolated'],
            TH['isolated_warn'], TH['isolated_fail'], '{:.0f}',
            detail='đỉnh không thuộc tam giác nào — rác, xóa không ảnh hưởng hình')
    R.grade('E.islands_raw', G, 'Số đảo THÔ (chưa hàn)', st['islands_raw'],
            TH['islands_raw_warn'], TH['islands_raw_fail'], '{:.0f}',
            detail=f"mảnh rời theo chỉ số thô — chủ yếu do đỉnh chưa hàn (HT2: 1.003; boss1 12_sgyz: 1.781, khớp số liệu cũ; lớn nhất {st['island_max_raw']} đỉnh)")
    R.grade('E.islands_weld', G, 'Số đảo SAU HÀN (mảnh rời thật)', st['islands_weld'],
            TH['islands_weld_warn'], TH['islands_weld_fail'], '{:.0f}',
            detail=f"mảnh rời thật sau khi hàn (HT2: 1; boss1 v4_fixed: 4 — thân + phụ kiện rời là bình thường; lớn nhất {st['island_max_weld']} đỉnh)")
    if st['inv_normals'] < 0:
        R.add('E.inv_normals', G, 'Mặt có normal ngược hướng hình học', 'INFO', 'không có NORMAL', 'file không có NORMAL — không đo được')
    else:
        R.grade('E.inv_normals', G, 'Mặt có normal ngược hướng hình học', st['inv_normals'],
                TH['inv_normals_warn'], TH['inv_normals_fail'], '{:.0f}',
                detail='normal đỉnh trung bình ngược với normal hình học của mặt (ThanDieu: 394; boss1 12_sgyz: 136)')
    R.grade('E.winding', G, 'Cạnh winding không nhất quán (sau hàn)', st['winding'],
            TH['winding_warn'], TH['winding_fail'], '{:.0f}',
            detail='cạnh chung được 2 tam giác duyệt cùng chiều — 1 mặt bị lật (HT2: 10 — khớp số liệu cũ; ThanDieu: 721)')
    sx = st['selfx']
    if sx.get('skipped'):
        R.add('E.selfx', G, 'Cặp tam giác tự cắt (xuyên > 0,5 mm)', 'INFO', 'bỏ qua',
              'không đo được tự cắt: ' + sx.get('note', ''))
    else:
        det = f"đã kiểm {sx['checked']}/{sx['candidates']} cặp ứng viên" + \
              (' (lấy mẫu — quá nhiều cặp)' if sx['sampled'] else '') + \
              (f"; ví dụ tris {sx['examples'][0][0]}×{sx['examples'][0][1]} xuyên {sx['examples'][0][2]} mm" if sx['examples'] else '') + \
              ' — chỉ đếm xuyên sâu > 0,5 mm, chạm nhau tại 1 điểm/cạnh không tính'
        R.grade('E.selfx', G, 'Cặp tam giác tự cắt (xuyên > 0,5 mm)', sx['hits'],
                TH['selfx_warn'], TH['selfx_fail'], '{:.0f}', detail=det)
    R.grade('E.uv_missing', G, 'Tam giác không có UV', st['uv_missing_tris'],
            TH['uv_missing_warn'], TH['uv_missing_fail'], '{:.0f}',
            detail='tam giác thuộc primitive không có TEXCOORD_0 — vùng đó không có texture')
    R.grade('E.uv_out', G, 'Đỉnh UV ngoài [0,1]', st['uv_out'],
            TH['uv_out_warn'], TH['uv_out_fail'], '{:.0f}',
            detail='UV ngoài [0,1] — chỉ lỗi nếu texture không lặp (wrap)')
    R.grade('E.uv_zero', G, 'Tam giác UV diện tích 0', st['uv_zero'],
            TH['uv_zero_warn'], TH['uv_zero_fail'], '{:.0f}',
            detail='tam giác có UV diện tích ~0 — texture bị kéo thành vệt ở vùng đó')
    R.grade('E.uv_overlap', G, 'Cặp tam giác UV chồng nhau (trừ mirror)', st['uv_overlap'],
            TH['uv_overlap_warn'], TH['uv_overlap_fail'], '{:.0f}',
            detail=f"đã kiểm {st['uv_overlap_candidates']} cặp ứng viên — UV mirror giống hệt nhau (tay trái/phải chung UV) đã loại, chỉ đếm chồng từng phần (boss1 v4_fixed: 432; ThanDieu: 543)")
    R.grade('E.aspect', G, 'Tam giác mảnh (tỉ lệ cạnh > 20)', st['aspect_gt20_pct'],
            TH['aspect_pct_warn'], TH['aspect_pct_fail'], '{:.2%}',
            detail=f"{st['aspect_gt20']} tris aspect > 20 ({st['aspect_gt50']} tris > 50) — tam giác dài/mảnh gây sọc khi shading, không tính mặt suy biến")
    R.grade('E.texel', G, 'Tỉ lệ texel max/min giữa các primitive', st['texel_ratio'],
            TH['texel_ratio_warn'], TH['texel_ratio_fail'], '{:.2f}',
            detail='mật độ texel theo primitive (sqrt(UV area)/sqrt(3D area)); file 1 prim = 1,0 — chỉ phân biệt khi có nhiều mesh')


def check_position(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'U'; Hh = sm.height
    try:
        ls = rc._leg_samples(glb)
    except Exception as e:
        R.add('U.error', G, 'Đo position (leg_samples)', 'INFO', 'không đo được', str(e))
        return
    W0 = joint_world(rig, {})
    hips_k = roles.get('hips')
    ground0 = float(sm.P[:, 1].min())
    # --- Hips nghi / bien do Hips (loi x100) ---
    hips_rest_y = float(W0[hips_k][1, 3]) if hips_k is not None else 0.0
    R.grade('U.hips_rest_y', G, 'Hips nghỉ lệch khỏi 50%H (độ lệch đơn vị)', abs(hips_rest_y / Hh - 0.5),
            TH_U['hips_rest_dev_warn'], TH_U['hips_rest_dev_fail'], '{:.2f}',
            detail=f'Hips nghỉ y = {hips_rest_y:.3f} m = {hips_rest_y / Hh:.1%}H '
                   f'(đứng tấn ~37%, đứng thẳng ~50%; <20% hoặc >80% = lệch đơn vị ×100)')
    all_y = np.concatenate([cd['hips_y'] for cd in ls['clips'].values() if len(cd['hips_y'])]) \
        if ls['clips'] else np.array([hips_rest_y])
    R.grade('U.hips_range', G, 'Biên độ Hips y mọi clip / H (lỗi ×100)', (all_y.max() - all_y.min()) / Hh,
            TH_U['hips_range_warn'], TH_U['hips_range_fail'], '{:.2f}',
            detail=f'Hips y {all_y.min():.3f}–{all_y.max():.3f} m — vòng 15 clip từng bị ×100 '
                   f'(0,462 cm đọc thành 0,462 m): biên độ >1,5×H là dấu hiệu chắc chắn')
    # --- dat / up-axis ---
    R.grade('U.ground_rest', G, 'Mesh thấp nhất chìm dưới mặt đất lúc nghỉ (m)', max(0.0, -ground0),
            TH_U['ground_warn'], TH_U['ground_fail'], '{:.3f} m',
            detail=f'mesh min y = {ground0:.3f} m — chìm đất = up-axis sai hoặc ground-lift thiếu')
    aabb = sm.P.max(0) - sm.P.min(0)
    R.grade('U.up_axis', G, 'Tỉ lệ AABB sâu Z / cao Y (nằm ngang/lật ngược)', aabb[2] / max(aabb[1], 1e-9),
            TH_U['upaxis_warn'], TH_U['upaxis_fail'], '{:.2f}',
            detail=f'AABB X {aabb[0]:.2f} × Y {aabb[1]:.2f} × Z {aabb[2]:.2f} m — '
                   f'nhân vật đứng thì cao Y phải lớn hơn sâu Z')
    # --- troi goc o clip tai cho ---
    loco = re.compile(r'walk|run|jog|sprint|jump', re.I)
    drift_max = 0.0; dname = ''
    for n, cd in ls['clips'].items():
        if loco.search(n) or len(cd['hips_xz']) < 2:
            continue
        net = float(np.linalg.norm(cd['hips_xz'][-1] - cd['hips_xz'][0])) / Hh
        if net > drift_max:
            drift_max, dname = net, n
    R.grade('U.root_drift', G, 'Hips trôi ròng lớn nhất ở clip tại chỗ / H', drift_max,
            TH_U['drift_warn'], TH_U['drift_fail'], '{:.1%}', clip=dname,
            detail=f'clip {dname} — clip tại chỗ mà Hips dịch ròng: root motion rò rỉ (xem rootmotion)')
    # --- loop close + dau clip vs nghi ---
    def pose_at(an, t):
        Wm = joint_world(rig, rig.sample(an, t))
        return [Wm[k][:3, 3].copy() for k in range(len(rig.joints))]
    rest_pose = [W0[k][:3, 3].copy() for k in range(len(rig.joints))]
    gap_max = 0.0; gname = ''
    start_max = 0.0; sname = ''
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'
        Pa, Pb = pose_at(an, 0.0), pose_at(an, rig.duration(an))
        d0 = max(float(np.linalg.norm(Pa[k] - rest_pose[k]) * 1000) for k in range(len(rig.joints)))
        if d0 > start_max:
            start_max, sname = d0, name
        if LOOP_RE.search(name):
            d1 = max(float(np.linalg.norm(Pa[k] - Pb[k]) * 1000) for k in range(len(rig.joints)))
            if d1 > gap_max:
                gap_max, gname = d1, name
    R.grade('U.loop_close', G, 'Lệch đầu–cuối clip loop lớn nhất (mm)', gap_max,
            TH_U['loop_warn'], TH_U['loop_fail'], '{:.0f} mm', clip=gname,
            detail=f'clip {gname} — loop không khép: chạy lặp sẽ giật 1 cái mỗi vòng (xem loopfix)')
    R.grade('U.clip_start_rest', G, 'Đầu clip lệch tư thế nghỉ lớn nhất (mm)', start_max,
            TH_U['start_rest_warn'], TH_U['start_rest_fail'], '{:.0f} mm', clip=sname,
            detail=f'clip {sname} — clip bắt đầu ở T-pose tay dang ngang (_FBX) trong khi '
                   f'procedural bắt đầu tay buông: chuyển clip pop (xem clipdiff)')
    bob_max = max((cd['hip_bob'] / Hh for cd in ls['clips'].values()), default=0.0)
    R.grade('U.hips_bob_range', G, 'Biên độ Hips y trong 1 clip lớn nhất / H', bob_max,
            TH_U['bob_warn'], TH_U['bob_fail'], '{:.1%}',
            detail='Hông nhún quá 30%H trong 1 clip = Hips key sai đơn vị hoặc nhảy cóc')


def _secondary_samples(glb, rig, roles):
    """Mau 30 fps: vi tri tay/chan + goc vai. Tra dict clip -> cac chi so secondary
    (cung dinh nghia voi rigclaude.cmd_secondary)."""
    rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
              for k, j in enumerate(rig.joints)}
    out = {}
    for an in glb.g.get('animations', []):
        name = an.get('name') or 'anim'; dur = rig.duration(an)
        n = max(2, int(round(dur * 30)) + 1)
        pos = {k: [] for k in range(len(rig.joints))}
        arm_ang = {s: [] for s in ('L', 'R')}
        hips_y = []; chest_y = []
        chest_k = roles.get('chest') or roles.get('spine')
        hips_k = roles.get('hips')
        for t in np.linspace(0, dur, n):
            ov = rig.sample(an, t)
            Wm = joint_world(rig, ov)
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

        def d2rms(k):
            p = np.array(pos[k])
            if len(p) < 3:
                return 0.0, 0.0
            d2 = np.linalg.norm(p[2:] - 2 * p[1:-1] + p[:-2], axis=1)
            return float(np.sqrt((d2 ** 2).mean()) * 1000), float(d2.max() * 1000)

        def overshoot(s):
            hk = roles.get(f'hand_{s}'); uk = roles.get(f'upperarm_{s}')
            if hk is None or uk is None:
                return 0.0
            a = np.array(arm_ang[s])
            if len(a) < 10:
                return 0.0
            aspd = np.abs(np.diff(a)) * 30
            i_pk = int(np.argmax(aspd)); pk = aspd[i_pk]
            stop = next((i for i in range(i_pk, len(aspd)) if aspd[i] < 0.2 * pk), len(aspd) - 1)
            p = np.array(pos[hk])
            end = min(len(p) - 1, stop + 9)
            return float(np.linalg.norm(p[end] - p[stop]))

        def lag_frames(s):
            hk = roles.get(f'hand_{s}'); uk = roles.get(f'upperarm_{s}')
            if hk is None or uk is None:
                return 0
            p = np.array(pos[hk])
            hspd = np.linalg.norm(np.diff(p, axis=0), axis=1) * 30 if len(p) > 1 else np.array([0.0])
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
                r, rmax = d2rms(hk)
                row[f'hand_jitter_{s}'] = r; row[f'hand_jitter_peak_{s}'] = rmax
                row[f'overshoot_{s}'] = overshoot(s); row[f'lag_{s}'] = lag_frames(s)
            fk = roles.get(f'foot_{s}')
            if fk is not None:
                r, rmax = d2rms(fk)
                row[f'foot_jitter_{s}'] = r; row[f'foot_jitter_peak_{s}'] = rmax
        lag = 0
        if len(hips_y) > 10 and len(chest_y) > 10:
            hy = np.array(hips_y) - np.mean(hips_y); cy = np.array(chest_y) - np.mean(chest_y)
            if np.std(hy) > 1e-6 and np.std(cy) > 1e-6:
                cc = np.correlate(hy / np.std(hy), cy / np.std(cy), mode='full') / len(hy)
                lag = int(np.argmax(cc) - (len(hy) - 1))
        row['hip_chest_lag'] = lag
        out[name] = row
    return out


def check_secondary(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'Q'; Hh = sm.height
    try:
        sec = _secondary_samples(glb, rig, roles)
    except Exception as e:
        R.add('Q.error', G, 'Đo secondary motion', 'INFO', 'không đo được', str(e))
        return
    if not sec:
        R.add('Q.na', G, 'Secondary motion', 'INFO', 'không có clip', 'File không có animation để đo')
        return
    hj = max((v for row in sec.values() for k, v in row.items() if k.startswith('hand_jitter_') and 'peak' not in k), default=0.0)
    R.grade('Q.hand_jitter', G, 'Jitter tay lớn nhất (hiệu cấp 2 vị trí, mm)', hj,
            TH_Q['hand_jitter_warn'], TH_Q['hand_jitter_fail'], '{:.1f} mm',
            detail='Key nhiễu/giật cấp frame: tay rung dù chuyển động chính mượt (xem secondary)')
    for s in ('L', 'R'):
        hj_s = max((row.get(f'hand_jitter_{s}', 0.0) for row in sec.values()), default=0.0)
        R.grade(f'Q.hand_jitter_{s}', G, f'Jitter tay {s} lớn nhất (mm)', hj_s,
                TH_Q['hand_jitter_warn'], TH_Q['hand_jitter_fail'], '{:.1f} mm',
                detail='Jitter riêng từng bên: 1 tay rung, 1 tay mượt = key lỗi 1 bên')
        fj_s = max((row.get(f'foot_jitter_{s}', 0.0) for row in sec.values()), default=0.0)
        R.grade(f'Q.foot_jitter_{s}', G, f'Jitter chân {s} lớn nhất (mm)', fj_s,
                TH_Q['foot_jitter_warn'], TH_Q['foot_jitter_fail'], '{:.1f} mm',
                detail='Jitter riêng từng bên: 1 chân plant kém, 1 chân ổn')
    fj = max((v for row in sec.values() for k, v in row.items() if k.startswith('foot_jitter_') and 'peak' not in k), default=0.0)
    R.grade('Q.foot_jitter', G, 'Jitter chân lớn nhất (hiệu cấp 2 vị trí, mm)', fj,
            TH_Q['foot_jitter_warn'], TH_Q['foot_jitter_fail'], '{:.1f} mm',
            detail='Bàn chân rung cấp frame: plant không ổn định, chân giật khi chạm đất')
    ov = max((max(row.get('overshoot_L', 0.0), row.get('overshoot_R', 0.0)) for row in sec.values()), default=0.0)
    R.grade('Q.overshoot', G, 'Tay vượt quá lớn nhất sau khi vai dừng (m)', ov,
            TH_Q['overshoot_warn'], TH_Q['overshoot_fail'], '{:.3f} m',
            detail='Tay đi thêm sau khi vai đã dừng: secondary chưa kiểm soát, tay văng quá đà')
    lag = max((max(abs(row.get('lag_L', 0)), abs(row.get('lag_R', 0))) for row in sec.values()), default=0)
    R.grade('Q.hand_lag', G, 'Trễ tay–vai lớn nhất (frame @30fps)', lag,
            TH_Q['lag_warn'], TH_Q['lag_fail'], '{:.0f} frame',
            detail='Tay chậm hơn vai >10 frame (0,33 s): tay kéo lê sau vai, thiếu secondary motion đồng bộ')
    hclag = max((abs(row.get('hip_chest_lag', 0)) for row in sec.values()), default=0)
    R.grade('Q.hip_chest_lag', G, 'Trễ hông–ngực lớn nhất (frame @30fps)', hclag,
            TH_Q['hipchest_lag_warn'], TH_Q['hipchest_lag_fail'], '{:.0f} frame',
            detail='Hông và ngực lệch pha: thân trên không theo kịp thân dưới (xem secondary)')
    fbxj = max((v for n, row in sec.items() if '_FBX' in n
                for k, v in row.items() if k.startswith('hand_jitter_') and 'peak' not in k), default=0.0)
    R.grade('Q.jitter_fbx', G, 'Jitter tay lớn nhất ở clip _FBX (mocap, mm)', fbxj,
            TH_Q['jitter_fbx_warn'], TH_Q['jitter_fbx_fail'], '{:.1f} mm',
            detail='Clip mocap thật nhiễu hơn clip procedural: key mocap thưa/lỗi cần làm mượt (xem smooth)')
    peak = max((v for row in sec.values() for k, v in row.items() if 'peak' in k), default=0.0)
    R.grade('Q.jitter_peak', G, 'Hiệu cấp 2 lớn nhất 1 frame tay/chân (mm)', peak,
            TH_Q['jitter_peak_warn'], TH_Q['jitter_peak_fail'], '{:.1f} mm',
            detail='1 frame nhảy vọt: key lỗi đơn lẻ (xem interp để biết xương nào)')


def check_retarget(glb, sm, rig, R, roles, seg, dom, ctype='biped'):
    G = 'K'
    names = rig.names
    norm = {rc._norm_bone(n): n for n in names}
    # --- phu Mixamo (theo ten) ---
    missing_mix = [r for r in rc.MIXAMO_REF if rc._norm_bone(r) not in norm]
    cov_mix = (len(rc.MIXAMO_REF) - len(missing_mix)) / len(rc.MIXAMO_REF) * 100
    R.grade('K.mixamo_cov', G, 'Phủ xương chuẩn Mixamo (theo tên)', cov_mix,
            TH_K['mixamo_cov_warn'], TH_K['mixamo_cov_fail'], '{:.0f}%', higher_bad=False,
            detail='Thiếu: ' + (', '.join(missing_mix) if missing_mix else 'không có') +
                   ' — retarget từ Mixamo sẽ mất khớp đó (xem retarget-check)')
    # --- phu CMU (theo role, khong theo ten vi CMU dat ten khac) ---
    missing_cmu = [c for c, role in CMU_ROLE.items() if role not in roles]
    cov_cmu = (len(CMU_ROLE) - len(missing_cmu)) / len(CMU_ROLE) * 100
    R.grade('K.cmu_cov', G, 'Phủ xương chuẩn CMU (theo vai trò humanoid)', cov_cmu,
            TH_K['cmu_cov_warn'], TH_K['cmu_cov_fail'], '{:.0f}%', higher_bad=False,
            detail='Thiếu vai trò: ' + (', '.join(missing_cmu) if missing_cmu else 'không có') +
                   ' — retarget mocap CMU cần đủ 31 vai trò này')
    # --- role loi thieu + xuong thua + do sau + doi L/R + ngon tay ---
    missing_core = [r for r in CORE_ROLES if r not in roles]
    R.grade('K.missing_core', G, 'Số vai trò lõi thiếu (hông/cột sống/tay/chân)', len(missing_core),
            TH_K['missing_core_warn'], TH_K['missing_core_fail'], '{:.0f}',
            detail='Thiếu: ' + (', '.join(missing_core) if missing_core else 'không có') +
                   ' — thiếu vai trò lõi thì retarget không map được')
    ref_norm = {rc._norm_bone(r) for r in rc.MIXAMO_REF}
    extra = [n for n in names if rc._norm_bone(n) not in ref_norm
             and 'end' not in n.lower() and 'ik' not in n.lower()]
    R.grade('K.extra_bones', G, 'Số xương thừa ngoài chuẩn Mixamo', len(extra),
            TH_K['extra_warn'], TH_K['extra_fail'], '{:.0f}',
            detail='Thừa: ' + (', '.join(extra[:8]) if extra else 'không có') +
                   ' — xương thừa (ngón tay phụ, twist) retarget phải bỏ qua')
    depth = [0] * len(rig.joints)
    for k in range(len(rig.joints)):
        d, p = 0, rig.jparent[k]
        while p >= 0:
            d += 1; p = rig.jparent[p]
        depth[k] = d
    R.grade('K.hierarchy_depth', G, 'Độ sâu hierarchy lớn nhất', max(depth) if depth else 0,
            TH_K['depth_warn'], TH_K['depth_fail'], '{:.0f}',
            detail='Hierarchy quá sâu (>15): retarget/IK chậm, dễ sai tích lũy')
    unpaired = []
    for k, nm in enumerate(names):
        if '_L' in nm or 'Left' in nm:
            mate = nm.replace('_L', '_R').replace('Left', 'Right')
            if mate not in names:
                unpaired.append(nm)
    R.grade('K.name_pairs', G, 'Số xương trái không có đối tác phải', len(unpaired),
            TH_K['pairs_warn'], TH_K['pairs_fail'], '{:.0f}',
            detail='Lẻ: ' + (', '.join(unpaired[:6]) if unpaired else 'không có') +
                   ' — retarget mirror cần cặp L/R đầy đủ')
    fingers = [n for n in names if any(f in n for f in ('Index', 'Middle', 'Thumb', 'Ring', 'Pinky'))]
    st = 'PASS' if fingers else 'WARN'
    R.add('K.fingers', G, 'Có xương ngón tay (retarget cử chỉ tay)', st,
          f'{len(fingers)} xương', 'Ngón tay: ' + (', '.join(fingers[:6]) if fingers else 'không có — tay mitten, không retarget được cử chỉ ngón'))
    ready = cov_mix >= TH_K['mixamo_cov_warn'] and not missing_core and bool(fingers)
    R.add('K.retarget_ready', G, 'Rig sẵn sàng retarget (Mixamo ≥90% + đủ lõi + có ngón)',
          'PASS' if ready else 'WARN', f'Mixamo {cov_mix:.0f}%',
          'Thiếu: ' + ', '.join([x for x in (['phủ Mixamo <90%'] if cov_mix < 90 else []) +
                                 (['vai trò lõi: ' + ', '.join(missing_core)] if missing_core else []) +
                                 (['ngón tay'] if not fingers else [])]) or 'đủ điều kiện retarget Mixamo/CMU')


def run(path, fps=15, images=3, verbose=True, ctype='biped', fbx_path=None):
    glb = rc.GLB(path); R = Report(path); R.ctype = ctype
    th, rom = scaled_thresholds(ctype)
    R.meta = dict(size=os.path.getsize(path), generator=glb.g.get('asset', {}).get('generator'),
                  type=ctype, type_multipliers=TYPE_MULT[ctype],
                  thresholds=dict(strain_warn=th['strain_area_warn'], strain_fail=th['strain_area_fail'],
                                  flip_warn=th['flip_area_warn'], flip_fail=th['flip_area_fail'],
                                  pen_warn=th['pen_warn'], pen_fail=th['pen_fail'],
                                  hyper_warn=th['hyper_warn'], hyper_fail=th['hyper_fail']))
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
    worst = check_animations(glb, sm, rig, R, roles, seg, dom, fps_mesh=fps, TH=th, ROM=rom)
    check_perf(glb, sm, rig, R)
    check_tears(glb, sm, rig, R, roles, seg, dom, ctype)
    check_limbs(glb, sm, rig, R, roles, seg, dom, ctype)
    check_legs(glb, sm, rig, R, roles, seg, dom, ctype)
    check_gait(glb, sm, rig, R, roles, seg, dom, ctype)
    check_deform(glb, sm, rig, R, roles, seg, dom, ctype)
    check_arms(glb, sm, rig, R, roles, seg, dom, ctype)
    check_motion(glb, sm, rig, R, roles, seg, dom, ctype)
    check_transitions(glb, sm, rig, R, roles, seg, dom, ctype)
    check_position(glb, sm, rig, R, roles, seg, dom, ctype)
    check_secondary(glb, sm, rig, R, roles, seg, dom, ctype)
    check_retarget(glb, sm, rig, R, roles, seg, dom, ctype)
    check_arm_pen(glb, sm, rig, R, roles, seg, dom, ctype)
    check_leg_asym(glb, sm, rig, R, roles, seg, dom, ctype)
    check_mesh(glb, sm, rig, R, roles, seg, dom, ctype)
    if fbx_path:
        check_fbx(fbx_path, R)
    else:
        R.add('F.na', 'F', 'Kiểm FBX', 'INFO', 'không áp dụng',
              'Input là .glb — nhóm F chỉ chạy khi input là .fbx hoặc truyền --fbx file.fbx')
    for sev, name, t, kind in worst[:images]:
        if sev < 0.1: break
        img = render_frame(glb, sm, rig, name, t, f'{os.path.basename(path)} | {name} t={t:.2f}s | {kind} (đỏ = vỡ)')
        if img: R.images.append(dict(clip=name, t=t, kind=kind, png=img))
    if verbose: print_report(R)
    return R


ICON = {'PASS': '✔', 'WARN': '!', 'FAIL': '✘', 'INFO': 'i'}


GROUP_TITLES = {'S': 'Cấu trúc glTF', 'G': 'Hình học', 'R': 'Rig/skin', 'A': 'Animation',
                'P': 'Hiệu năng', 'T': 'Vết rách/khe hở (raycast)', 'H': 'Tay/chân',
                'F': 'FBX', 'X': 'Auto Test Pro Gen (ca tự sinh)',
                'L': 'Chân (gối/cổ chân/bàn chân)', 'W': 'Dáng đi/chuyển động', 'D': 'Biến dạng chi dưới',
                'M': 'Tay (cổ tay/khuỷu/vai)', 'V': 'Interpolation/giật', 'C': 'Chuyển clip (pop)',
                'U': 'Position/đơn vị (Hips ×100, lật ngược)', 'Q': 'Secondary motion (jitter/overshoot/lag)',
                'K': 'Retarget readiness (phủ Mixamo/CMU)',
                'Y': 'Tay xuyên thân khi xoay/đá', 'Z': 'Biến dạng chân trái (L/R)',
                'E': 'Mesh (đỉnh/mặt/cạnh/UV/tự cắt)'}


def print_report(R):
    s, f, w = R.score()
    sn = R.score_new()
    print(f'\n=== {os.path.basename(R.path)} — điểm cũ {s}/100 · điểm mới {sn}/100 · {f} FAIL · {w} WARN '
          f'(chỉ tính S/G/R/A/P) · loại {R.ctype}')
    for grp in 'SGRAPTHFXLWDMVCUQKYZE':
        its = [i for i in R.items if i['group'] == grp]
        if not its: continue
        title = GROUP_TITLES[grp]
        if grp in ('A', 'X'):
            bad = [i for i in its if i['status'] in ('FAIL', 'WARN')]
            npass = sum(i['status'] == 'PASS' for i in its)
            print(f' [{title}] {npass} PASS, {len(bad)} lỗi/cảnh báo (tổng {len(its)} mục)')
            for i in sorted(bad, key=lambda x: STATUS_ORDER[x['status']]):
                clip = f'{i["clip"]:14s} ' if i.get('clip') else ''
                print(f'   {ICON[i["status"]]} {clip}{i["name"]}: {i["value"]} {i["detail"]}')
                if 'diagnosis' in i:
                    d = i['diagnosis']
                    print(f'      ↳ [{d["rule"]}|{d["priority"]}] {d["cause"]} Sửa: {d["fix"]}')
            continue
        print(f' [{title}]')
        for i in sorted(its, key=lambda x: STATUS_ORDER[x['status']]):
            print(f'   {ICON[i["status"]]} {i["name"]}: {i["value"]}' + (f'  — {i["detail"]}' if i['detail'] and i['status'] != 'PASS' else ''))
            if 'diagnosis' in i:
                d = i['diagnosis']
                print(f'      ↳ [{d["rule"]}|{d["priority"]}] {d["cause"]} Sửa: {d["fix"]}')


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
        s, f, w = R.score(); sn = R.score_new()
        col = 'var(--good)' if f == 0 and s >= 85 else 'var(--warn)' if f == 0 else 'var(--bad)'
        out.append(f'<div class="card"><div class="m">{esc(os.path.basename(R.path))} · loại {esc(R.meta.get("type", "biped"))}</div>'
                   f'<div class="score" style="color:{col}">{s}<span style="font-size:16px"> / mới {sn}</span></div>'
                   f'<div>{f} FAIL · {w} WARN · {sum(i["status"] == "PASS" for i in R.items)} PASS '
                   f'(điểm cũ chỉ S/G/R/A/P; điểm mới có trọng số tất cả nhóm)</div>'
                   f'<div class="m">{R.meta.get("tris", 0):,} tam giác · {R.meta.get("joints", 0)} xương · {R.meta["size"] / 1e6:.2f} MB · '
                   f'{sum(1 for i in R.items if "diagnosis" in i)} mục có chẩn đoán</div></div>')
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
    names = {'S': 'Cấu trúc glTF', 'G': 'Hình học', 'R': 'Rig / skin', 'P': 'Hiệu năng',
             'T': 'Vết rách/khe hở (raycast)', 'H': 'Tay/chân', 'F': 'FBX', 'X': 'Auto Test Pro Gen',
             'L': 'Chân (gối/cổ chân/bàn chân)', 'W': 'Dáng đi/chuyển động', 'D': 'Biến dạng chi dưới',
             'M': 'Tay (cổ tay/khuỷu/vai)', 'V': 'Interpolation/giật', 'C': 'Chuyển clip (pop)'}
    for grp in 'SGRPTHFXLWDMVC':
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
    # Chẩn đoán: mọi mục FAIL/WARN kèm nguyên nhân + lệnh sửa + ưu tiên (rule-based, không AI)
    bad_all = [(R, i) for R in reports for i in R.items if i['status'] in ('FAIL', 'WARN')]
    if bad_all:
        out.append('<h2>Chẩn đoán (rule-based — nguyên nhân + lệnh sửa + ưu tiên)</h2>'
                   '<div style="overflow:auto"><table><tr><th>File</th><th>Mục</th><th>Trạng thái</th>'
                   '<th>Luật</th><th>Nguyên nhân có thể</th><th>Lệnh sửa</th><th>Ưu tiên</th></tr>')
        for R, i in bad_all:
            d = i.get('diagnosis', {})
            out.append(f'<tr><td>{esc(os.path.basename(R.path))}</td><td>{esc(i["id"])}'
                       + (f' [{esc(i["clip"])}]' if i.get('clip') else '') + f' — {esc(i["name"])}</td>'
                       f'<td><span class="st {i["status"]}">{i["status"]}</span> {esc(i["value"])}</td>'
                       f'<td>{esc(d.get("rule", "—"))}</td><td>{esc(d.get("cause", "—"))}</td>'
                       f'<td><code>{esc(d.get("fix", "—"))}</code></td><td>{esc(d.get("priority", "—"))}</td></tr>')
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
            ('Loop', 'max ‖X(0) − X(T)‖ / H', 'loop'), ('Trôi gốc', '‖hông_xz(T) − hông_xz(0)‖ / H', 'drift'),
            ('Khe nách (raycast)', 'số tia xuyên /20 tia/bên lúc nghỉ (5 tia × 4 mức dưới vai)', None),
            ('Khe chân (raycast)', 'số tia xuyên /21 tia (7 tia × 3 mức y=0,12/0,16/0,20 m)', None),
            ('Texel tấm che', 'sqrt(diện tích UV tấm che × W×H texture) — cạnh texel', None),
            ('Xoắn cổ tay', 'góc xoay local của Hand so với tư thế nghỉ (độ)', None),
            ('Khuỷu/gối gập ngược (H)', 'góc gập ngược lớn nhất mọi clip (độ)', None),
            ('Mắt cá Walk (khoảng đạt lo–hi, m)', 'độ cao mắt cá thấp nhất; ngoài khoảng = WARN, >0,15 m = FAIL', None)]
    extra = {'Gối/khuỷu bẻ ngang': (35, 60), 'Biên độ khớp': (1.0, 1.3),
             'Khe nách (raycast)': (5, 10), 'Khe chân (raycast)': (14, 18),
             'Texel tấm che': (100, 50), 'Xoắn cổ tay': (25, 45), 'Khuỷu/gối gập ngược (H)': (10, 25),
             'Mắt cá Walk (khoảng đạt lo–hi, m)': (0.02, 0.09)}
    for nm, fm, k in rows:
        w, f = (thresholds[k + '_warn'], thresholds[k + '_fail']) if k else extra[nm]
        out.append(f'<tr><td>{nm}</td><td><code>{esc(fm)}</code></td><td class="n">{w:g}</td><td class="n">{f:g}</td></tr>')
    out.append('</table></details><p class="m">Điểm cũ (legacy) = tỉ lệ đạt = (PASS + ½·WARN) / (PASS + WARN + 2·FAIL) × 100 (FAIL tính gấp đôi); '
               'INFO không tính; chỉ tính 5 nhóm S/G/R/A/P để so sánh được với baseline trước vòng mở rộng. '
               'Điểm mới = trung bình có trọng số của điểm từng nhóm (S 0,10 · G 0,10 · R 0,12 · A 0,16 · P 0,04 · T 0,06 · H 0,06 · X 0,08 · L 0,07 · W 0,05 · D 0,05 · M 0,05 · V 0,03 · C 0,03; '
               'khi nhóm F áp dụng, F lấy 0,08 và các nhóm khác ×0,92). Ngưỡng theo loại nhân vật (--type): '
               'biped ×1,0; monster nới strain/flip/xuyên thân/gập ngược ×1,5 và ROM ×1,2; quadruped ngưỡng như biped, nhóm H tách fore/hind. '
               'Ngưỡng giãn/lật được hiệu chuẩn bằng một ống trụ có weight lý tưởng: gập 90° đã cho 2–3% diện tích giãn và 1.5–2% diện tích lật — đó là giới hạn của '
               'Linear Blend Skinning (cách skin của glTF, Unity, Unreal). Vượt FAIL nghĩa là pose quá đà so với một khớp gập 90°; '
               'chỉ sửa được bằng xương phụ (twist/corrective), blend shape sửa dáng hoặc giảm biên độ khớp. '
               'Chẩn đoán trong báo cáo là rule-based theo số đo (xem DIAG_RULES/BOSS_RULES trong rigclaude_test.py), không gọi AI.</p></main></body></html>')
    open(path, 'w', encoding='utf8').write('\n'.join(out))


EPILOG = """Nhóm test: S cấu trúc glTF · G hình học · R rig/skin · A animation · P hiệu năng ·
T vết rách/khe hở (raycast) · H tay/chân · F FBX (chỉ khi input .fbx hoặc --fbx) ·
X Auto Test Pro Gen (ca tự sinh theo từng xương × từng clip × từng vùng mesh) ·
L chân · W dáng đi/chuyển động · D biến dạng chi dưới · M tay · V interpolation/giật ·
C chuyển clip (pop).

Ngưỡng theo loại nhân vật (--type):
  biped:     strain/flip/xuyên thân/gập ngược ×1,0; ROM ×1,0 (mặc định)
  monster:   strain/flip/xuyên thân/gập ngược ×1,5; ROM ×1,2 (quái vật được phép giãn/lật hơn)
  quadruped: ngưỡng như biped; nhóm H tách fore (chân trước = tay) / hind (chân sau)

Điểm: điểm cũ = công thức (PASS + ½·WARN)/(PASS + WARN + 2·FAIL) × 100 chỉ trên 5 nhóm
S/G/R/A/P (giữ nguyên để so sánh baseline); điểm mới = trung bình có trọng số theo nhóm
(S 0,10 · G 0,10 · R 0,12 · A 0,16 · P 0,04 · T 0,06 · H 0,06 · X 0,08 · L 0,07 · W 0,05 ·
D 0,05 · M 0,05 · V 0,03 · C 0,03; khi nhóm F áp dụng, F lấy 0,08 và các nhóm khác ×0,92). Mỗi mục FAIL/WARN trong JSON đều có trường
`diagnosis` {rule, cause, fix, priority} (rule-based, không gọi AI) — RigPython.html
đọc trường này để hiển thị chẩn đoán."""


def main(argv=None):
    ap = argparse.ArgumentParser(description='Bộ test rig/animation cho GLB (+ FBX) — Auto Test Pro Gen',
                                 epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', help='File .glb (hoặc .fbx: chỉ chạy nhóm F)')
    ap.add_argument('--html'); ap.add_argument('--json')
    ap.add_argument('--fps', type=int, default=15); ap.add_argument('--images', type=int, default=3)
    ap.add_argument('--type', dest='ctype', choices=['biped', 'monster', 'quadruped'], default='biped',
                    help='Loại nhân vật — đổi ngưỡng strain/flip/ROM và cách tách nhóm H (mặc định: biped)')
    ap.add_argument('--baseline', help='Report JSON của lần chạy trước (--json) để so sánh regression')
    ap.add_argument('--fbx', help='File .fbx kèm theo để chạy nhóm F cùng lúc với các file .glb')
    A = ap.parse_args(argv)
    reps = []
    for f in A.files:
        if f.lower().endswith('.fbx'):
            reps.append(run_fbx_only(f))
        else:
            reps.append(run(f, A.fps, A.images, ctype=A.ctype, fbx_path=A.fbx))
    if A.json:
        json.dump([r.to_json() for r in reps], open(A.json, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        print('JSON:', A.json)
    if A.html: html_report(reps, A.html); print('HTML:', A.html)
    if A.baseline:
        diff = diff_baseline(reps, A.baseline)
        if A.json and diff:
            rp = A.json + '.regression.json'
            json.dump(diff, open(rp, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
            print('Regression:', rp)
    return reps


if __name__ == '__main__':
    main()
