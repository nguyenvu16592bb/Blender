"""
rigclaude_test_ext3.py — bộ kiểm tra mở rộng lần 3 cho rigclaude_test.py (tự nạp nếu nằm cùng thư mục).

S3  tên node/xương (ASCII, ký tự đặc biệt, độ dài), kênh animation trỏ vào node không phải xương,
    kênh kết thúc sớm hơn clip, thời gian âm
R3  ma trận bind bị trượt (shear), weight quá nhỏ sẽ mất khi lượng tử 8 bit, roll xương đổi đột ngột dọc chuỗi
A3  mũi chân quét đất khi vung chân, đi khập khiễng (bước trái ≠ phải), đầu lắc khi chạy, lưng cứng đơ,
    gia tốc gãy ở điểm nối vòng lặp, vượt capsule va chạm, vật cầm tay quay quá nhanh
P3  số xương mỗi primitive (giới hạn uniform GPU skinning)
C3  dạng tư thế nghỉ (T-pose / A-pose) cho Unity Humanoid / retarget
"""
import math
import numpy as np
import rigclaude as rc

SPECIAL = set(':.|/\\ ()[]{}<>"\'`#%&*?!@$^=+,;')


def _names(glb):
    return [(i, n.get('name', '')) for i, n in enumerate(glb.g.get('nodes', []))]


# ============================================================================
# S3
# ============================================================================
def check_struct3(glb, rig, R):
    G = 'S'; g = glb.g; jset = set(rig.joints)
    bones = [n for i, n in _names(glb) if i in jset]
    non_ascii = [n for n in bones if any(ord(c) > 127 for c in n)]
    R.add('S.name_ascii', G, 'Tên xương chỉ dùng ký tự ASCII', 'PASS' if not non_ascii else 'WARN', len(non_ascii),
          (', '.join(non_ascii[:5]) + ' — ') * bool(non_ascii) + 'Ký tự có dấu/Unicode dễ lỗi khi qua FBX, Maya, một số engine')
    spec = [n for n in bones if any(c in SPECIAL for c in n)]
    R.add('S.name_chars', G, 'Tên xương có ký tự đặc biệt (: . khoảng trắng …)', 'PASS' if not spec else 'INFO', len(spec),
          (', '.join(spec[:3]) + ' — ') * bool(spec) + 'Unreal/Godot tự đổi “:” “.” thành “_” → map retarget theo tên phải sửa theo')
    # kênh trỏ vào node không phải xương (mesh, vật cầm tay, node rỗng)
    nonj = set()
    neg = []; short = []
    for an in g.get('animations', []):
        tin = [glb.acc(s['input']).ravel() for s in an['samplers']]
        if not tin: continue
        t1 = max(float(x.max()) for x in tin)
        if min(float(x.min()) for x in tin) < -1e-6: neg.append(an.get('name', ''))
        for c in an['channels']:
            nd = c['target'].get('node')
            if nd is not None and nd not in jset: nonj.add(g['nodes'][nd].get('name', f'node{nd}'))
            T = glb.acc(an['samplers'][c['sampler']]['input']).ravel()
            if len(T) > 1 and t1 - float(T.max()) > 0.1 and t1 > 0.5:
                short.append(f"{an.get('name', '')}:{g['nodes'][nd].get('name', '') if nd is not None else '?'}")
    R.add('S.anim_nonjoint', G, 'Kênh animation trỏ vào node không phải xương', 'PASS' if not nonj else 'INFO', len(nonj),
          ', '.join(sorted(nonj)[:5]) + (' — engine chỉ nhận nếu node đó được xuất cùng (vd. vật cầm tay)' if nonj else ''))
    R.add('S.anim_neg_time', G, 'Clip có thời gian âm', 'PASS' if not neg else 'FAIL', len(neg), ', '.join(neg))
    R.add('S.anim_span', G, 'Kênh kết thúc sớm hơn clip > 0.1 s (khớp đứng im phần cuối)',
          'PASS' if not short else 'WARN', len(short), ', '.join(short[:4]) + (' — thường do key cuối bị xoá khi giảm key/bake thiếu' if short else ''))
    # độ dài tên (Blender giới hạn 63 byte)
    longn = [n for _, n in _names(glb) if len(n.encode('utf8')) > 63]
    R.add('C.name_len', 'C', 'Tên node dài > 63 byte (Blender cắt tên → mất liên kết xương)', 'PASS' if not longn else 'FAIL',
          len(longn), ', '.join(x[:30] + '…' for x in longn[:3]))


# ============================================================================
# R3
# ============================================================================
def check_rig3(glb, sm, rig, R, roles):
    G = 'R'
    # 1. shear trong IBM: 3 cột của phần 3×3 phải vuông góc nhau
    sh = 0.0; shn = ''
    for k, M in enumerate(rig.ibm):
        A = M[:3, :3]; A = A / (np.linalg.norm(A, axis=0) + 1e-12)
        o = max(abs(A[:, 0] @ A[:, 1]), abs(A[:, 1] @ A[:, 2]), abs(A[:, 0] @ A[:, 2]))
        if o > sh: sh, shn = o, rig.names[k]
    R.grade('R.ibm_shear', G, 'Ma trận bind bị trượt (shear) — cos góc lệch giữa các trục', sh, 0.01, 0.05, '{:.3f}',
            detail=shn + ' — shear sinh ra khi cha co giãn không đều; FBX/Unity không biểu diễn được → mesh méo khi import')
    # 2. weight nhỏ hơn ½/255 sẽ thành 0 khi lượng tử 8 bit (WEIGHTS_0 dạng UNSIGNED_BYTE)
    W = sm.W; tiny = ((W > 1e-6) & (W < 0.5 / 255)).any(1)
    R.grade('R.weight_tiny8', G, 'Đỉnh có weight < 0.002 (mất khi nén weight 8 bit)', float(tiny.mean()), 0.02, 0.10, '{:.1%}',
            detail='Weight vụn: không ảnh hưởng hình nhưng tốn influence; nên cắt và chuẩn hoá lại')
    # 3. roll đổi đột ngột dọc chuỗi tay/chân ở tư thế nghỉ (góc giữa trục X của xương con và cha, chiếu ⟂ trục xương)
    Wb = np.linalg.inv(rig.ibm); worst = 0.0; wn = ''
    for s in 'LR':
        chain = [roles.get(f'{r}_{s}') for r in ('upperarm', 'lowerarm', 'hand')] + [None] + \
                [roles.get(f'{r}_{s}') for r in ('upperleg', 'lowerleg', 'foot')]
        for a, b in zip(chain, chain[1:]):
            if a is None or b is None: continue
            Ra, Rb = rc._ortho(Wb[a]), rc._ortho(Wb[b]); y = Rb[:, 1]
            xa = Ra[:, 0] - (Ra[:, 0] @ y) * y; xb = Rb[:, 0] - (Rb[:, 0] @ y) * y
            if np.linalg.norm(xa) < 1e-6 or np.linalg.norm(xb) < 1e-6: continue
            ang = math.degrees(math.acos(np.clip(xa @ xb / np.linalg.norm(xa) / np.linalg.norm(xb), -1, 1)))
            if ang > worst: worst, wn = ang, f'{rig.names[a]}→{rig.names[b]}'
    if wn:
        R.add('R.roll_chain', G, 'Roll xương đổi đột ngột dọc chuỗi tay/chân (độ)', 'PASS' if worst < 45 else 'WARN', f'{worst:.0f}°', wn +
                ' — roll lệch làm IK/retarget xoay sai mặt phẳng gập, khó chỉnh tay trong Blender/Maya')


# ============================================================================
# A3
# ============================================================================
def _worlds(rig, an, fps):
    dur = rig.duration(an); ts = np.linspace(0, dur, max(4, int(round(dur * fps)) + 1)); out = []
    for t in ts:
        ov = rig.sample(an, t); c = {}
        out.append(np.stack([rig.world(j, ov, c) for j in rig.joints]))
    return ts, np.array(out)


def check_anim3(glb, sm, rig, R, roles, fps=30):
    import rigclaude_test as T
    G = 'A'; g = glb.g; H = sm.height
    X0 = rc.lbs(sm.P, sm.J, sm.W, rig.skin_mats({})); ground = float(X0[:, 1].min())
    dom = np.asarray(sm.dense(len(rig.joints)).argmax(1)).ravel()
    # capsule va chạm: bán kính ngang của thân (không tính tay) ở tư thế nghỉ
    arm_roles = [roles[k] for k in roles if k.split('_')[0] in ('upperarm', 'lowerarm', 'hand', 'shoulder')]
    core = ~np.isin(dom, arm_roles)
    c0 = X0[core][:, [0, 2]].mean(0); r_caps = float(np.percentile(np.linalg.norm(X0[core][:, [0, 2]] - c0, axis=1), 98))
    # vật cầm tay
    jset = set(rig.joints); par = {c: i for i, n_ in enumerate(g['nodes']) for c in n_.get('children', [])}
    props = []
    for ni, nd in enumerate(g['nodes']):
        if 'mesh' in nd and 'skin' not in nd:
            b = par.get(ni)
            while b is not None and b not in jset: b = par.get(b)
            if b is not None: props.append((nd.get('name', f'node{ni}'), ni))
    for an in g.get('animations', []):
        name = an.get('name', ''); ts, Ws = _worlds(rig, an, fps); n = len(ts)
        if n < 4: continue
        dt = ts[1] - ts[0]
        loco = bool(rc.LOCO.search(name)); loop = bool(T.LOOP_RE.search(name))
        hip = roles.get('hips')
        # ---- toe drag + khập khiễng (clip đi/chạy)
        if loco and all(f'{r}_{s}' in roles for r in ('foot', 'toe') for s in 'LR') and hip is not None:
            HP = Ws[:, hip, :3, 3]; drag = 0.0; side = {}
            for s in 'LR':
                F = Ws[:, roles[f'foot_{s}'], :3, 3]; To = Ws[:, roles[f'toe_{s}'], :3, 3]
                rel = F - HP; v = np.linalg.norm(np.gradient(rel[:, [0, 2]], dt, axis=0), axis=1)
                swing = v > np.percentile(v, 60)             # pha vung chân (bàn chân di chuyển nhanh so với hông)
                toe_h = (To[:, 1] - To[:, 1].min()) / H
                if swing.any(): drag = max(drag, float((toe_h[swing] < 0.003).mean()))
                fwd = rel @ (rc._ortho(Ws[0, hip])[:, 2])
                side[s] = (float(np.ptp(fwd)) / H, float(np.ptp(F[:, 1])) / H)
            R.grade('A.toe_drag', G, 'Mũi chân quét sát đất khi đang vung chân (% thời gian vung)', drag, 0.25, 0.5, '{:.0%}',
                    clip=name, detail='Chân không nhấc → mũi chân cày xuống sàn; nâng gối/gập cổ chân ở pha vung')
            sl, sr = side['L'], side['R']
            asym = max(abs(sl[0] - sr[0]) / (max(sl[0], sr[0]) + 1e-9), abs(sl[1] - sr[1]) / (max(sl[1], sr[1]) + 1e-9))
            R.grade('A.limp', G, 'Bước trái/phải không đều (độ dài sải, độ nhấc chân)', asym, 0.25, 0.5, '{:.0%}', clip=name,
                    detail=f'sải L {sl[0]:.0%}H / R {sr[0]:.0%}H, nhấc L {sl[1]:.0%}H / R {sr[1]:.0%}H — trông như đi khập khiễng')
        # ---- đầu lắc khi di chuyển; lưng cứng
        if loco and 'head' in roles and hip is not None:
            Rh = np.array([rc._ortho(W[hip]).T @ rc._ortho(W[roles['head']]) for W in Ws])
            fw = Rh[:, :, 2]; up = Rh[:, :, 1]
            pitch = np.degrees(np.arctan2(fw[:, 1], np.hypot(fw[:, 0], fw[:, 2])))
            roll = np.degrees(np.arctan2(up[:, 0], up[:, 1]))
            wob = float(max(np.ptp(pitch), np.ptp(roll)))
            R.grade('A.head_wobble', G, 'Đầu gật/lắc so với hông khi di chuyển (độ)', wob, 25, 45, '{:.0f}°', clip=name,
                    detail='Đầu thật được giữ ổn định khi chạy; lắc mạnh gây chóng mặt với camera góc nhìn thứ nhất/thứ ba')
            sp = [roles[k] for k in ('spine', 'chest') if k in roles]
            if sp:
                rng = 0.0
                for k in sp:
                    pk = rig.jparent[k]
                    if pk < 0: continue
                    L = np.array([rc._ortho(W[pk]).T @ rc._ortho(W[k]) for W in Ws])
                    rng = max(rng, max(math.degrees(math.acos(np.clip((np.trace(L[0].T @ Li) - 1) / 2, -1, 1))) for Li in L))
                R.add('A.stiff_spine', G, 'Lưng có chuyển động khi đi/chạy (xoay cột sống)', 'PASS' if rng > 1.5 else 'WARN',
                      f'{rng:.1f}°', 'Lưng đứng im hoàn toàn khi chạy trông như robot; cần xoay vai/hông ngược nhau 5–15°', clip=name)
        # ---- gia tốc gãy ở điểm nối vòng lặp
        if loop and n > 8:
            P = Ws[:, :, :3, 3]
            acc = np.linalg.norm(P[2:] - 2 * P[1:-1] + P[:-2], axis=2).mean(1) / H
            seam = float(np.linalg.norm(P[1] - 2 * P[0] + P[-2], axis=1).mean() / H)
            # so với p90 (không dùng trung vị: clip đã giảm key là đường gấp khúc, gia tốc = 0 giữa các key);
            # gia tốc tuyệt đối < 0.1%H/frame² thì không thấy được bằng mắt → bỏ qua
            ref = max(float(np.percentile(acc, 90)), 1e-4)
            ratio = seam / ref if seam > 0.001 else 0.0
            R.grade('A.loop_acc', G, 'Gia tốc ở điểm nối vòng lặp so với p90 của clip (×)', ratio, 3, 8, '{:.1f}×',
                    clip=name, detail='Nối liền vị trí và vận tốc nhưng gia tốc gãy → khựng nhẹ mỗi vòng')
        # ---- capsule va chạm
        if hip is not None:
            mx = 0.0
            for i in range(0, n, max(1, n // 20)):
                ov = rig.sample(an, ts[i]); X = rc.lbs(sm.P[core], sm.J[core], sm.W[core], rig.skin_mats(ov))
                ctr = Ws[i, hip, :3, 3][[0, 2]]
                mx = max(mx, float(np.percentile(np.linalg.norm(X[:, [0, 2]] - ctr, axis=1), 98)))
            R.grade('A.capsule', G, 'Thân + chân vượt capsule va chạm (bán kính so với tư thế nghỉ, ×)', mx / (r_caps + 1e-9),
                    1.6, 2.5, '{:.2f}×', clip=name, detail='Capsule của engine đặt theo tư thế nghỉ; vượt xa → chân/thân xuyên tường')
        # ---- vật cầm tay quay quá nhanh
        for pn, ni in props:
            Rp = []
            for t in ts:
                Rp.append(rc._ortho(rig.world(ni, rig.sample(an, t), {})))
            w = [math.degrees(math.acos(np.clip((np.trace(a.T @ b) - 1) / 2, -1, 1))) / dt for a, b in zip(Rp, Rp[1:])]
            R.grade('A.prop_spin', G, f'Tốc độ quay vật cầm tay ({pn}, °/s)', max(w) if w else 0, 1080, 2160, '{:.0f}°/s', clip=name,
                    detail='> 3 vòng/s ở 30 fps: lưỡi kiếm nhảy cóc giữa các frame, cần motion blur/trail hoặc giảm tốc')


# ============================================================================
# P3 + C3
# ============================================================================
def check_perf3(glb, sm, rig, R, roles):
    g = glb.g; mx = 0
    for m in g.get('meshes', []):
        for p in m['primitives']:
            if 'JOINTS_0' not in p['attributes']: continue
            J = glb.acc(p['attributes']['JOINTS_0'], raw=True); Wt = glb.acc(p['attributes']['WEIGHTS_0']).astype(float)
            mx = max(mx, len(np.unique(J[Wt > 1e-6])))
    R.grade('P.joints_per_prim', 'P', 'Số xương thực dùng trong một primitive', mx, 64, 128, '{:.0f}',
            detail='GPU skinning bằng uniform: WebGL1/mobile cũ ~ 60–64 xương/drawcall; vượt phải tách mesh')
    # dạng tư thế nghỉ
    Wb = np.linalg.inv(rig.ibm); el = []
    for s in 'LR':
        if f'upperarm_{s}' in roles and f'lowerarm_{s}' in roles:
            v = Wb[roles[f'lowerarm_{s}']][:3, 3] - Wb[roles[f'upperarm_{s}']][:3, 3]
            el.append(math.degrees(math.asin(np.clip(-v[1] / (np.linalg.norm(v) + 1e-12), -1, 1))))
    if el:
        a = float(np.mean(el)); kind = 'T-pose' if a < 15 else 'A-pose' if a < 55 else 'tay buông'
        R.add('C.rest_pose_type', 'C', 'Dạng tư thế nghỉ (tay hạ dưới phương ngang)', 'PASS' if a < 55 else 'WARN',
              f'{kind} ({a:.0f}°)', 'Unity Humanoid/retarget Mixamo cần T- hoặc A-pose; tay buông sát thân làm skin nách khó và '
              'retarget sai vai')
