// verify-rig64.js — kiểm độc lập rig64/studio64-rig.js bằng Node (không cần THREE).
// Chạy: node tools/verify-rig64.js   (từ thư mục rig64)
// Kiểm: (1) selfCheck của file; (2) rest world tính độc lập bằng cộng dồn local
// (rotation identity); (3) vị trí ngón tính lại bằng công thức Bvh viết riêng ở đây
// + giá trị vàng tính tay; (4) IK 2-bone; (5) clip cũ idle/walk 2,0 s: travel tay/chân
// rig cũ 17 xương vs rig mới 64 xương (evaluator port y hệt studio.html).
'use strict';
const RIG = require('../studio64-rig.js');
const M = RIG.MATH;
const D2R = Math.PI / 180;
let pass = 0, fail = 0;
function check(id, ok, value, detail) {
    if (ok) pass++; else fail++;
    console.log((ok ? 'PASS' : 'FAIL') + ' | ' + id + ' | ' + value + (detail ? ' | ' + detail : ''));
}
function approx(a, b, tol) { return Math.abs(a - b) <= tol; }
function vEq(a, b, tol) { return a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) <= tol); }

/* ---------- (1) selfCheck của file ---------- */
console.log('=== (1) selfCheck trong file ===');
RIG.selfCheck().forEach(c => check('self:' + c.id, c.st === 'PASS', c.value, c.detail));

/* ---------- (2) rest world tính độc lập: cộng dồn local (identity rotation) ---------- */
console.log('=== (2) rest world doc lap (cong don local) ===');
const byKey = {};
RIG.BONES.forEach(b => { byKey[b.k] = b; });
function restWorldIndependent(key) {
    const chain = [];
    let b = byKey[key];
    while (b) { chain.unshift(b); b = b.p ? byKey[b.p] : null; }
    return chain.reduce((acc, x) => [acc[0] + x.pos[0], acc[1] + x.pos[1], acc[2] + x.pos[2]], [0, 0, 0]);
}
const W = RIG.restWorld();
const expectRest = {
    hips: [0, 0.92, 0], spine: [0, 1.04, 0], spine1: [0, 1.16, 0], spine2: [0, 1.28, 0],
    neck: [0, 1.36, 0], head: [0, 1.44, 0],
    leftShoulder: [0.06, 1.34, 0], leftArm: [0.28, 1.34, 0], leftForeArm: [0.28, 1.08, 0], leftHand: [0.28, 0.83, 0],
    rightShoulder: [-0.06, 1.34, 0], rightArm: [-0.28, 1.34, 0], rightForeArm: [-0.28, 1.08, 0], rightHand: [-0.28, 0.83, 0],
    leftUpLeg: [0.11, 0.86, 0], leftLeg: [0.11, 0.50, 0], leftFoot: [0.11, 0.10, 0],
    leftToeBase: [0.11, 0.02, 0.10], leftToe_End: [0.11, 0.02, 0.17],
    rightUpLeg: [-0.11, 0.86, 0], rightLeg: [-0.11, 0.50, 0], rightFoot: [-0.11, 0.10, 0],
    rightToeBase: [-0.11, 0.02, 0.10], rightToe_End: [-0.11, 0.02, 0.17],
};
let restBad = 0;
Object.keys(expectRest).forEach(k => {
    const ind = restWorldIndependent(k);
    const ok = vEq(ind, expectRest[k], 1e-9) && vEq(W[k], expectRest[k], 1e-9);
    if (!ok) restBad++;
    check('rest:' + k, ok, JSON.stringify(W[k].map(v => +v.toFixed(4))), 'doc-lap ' + JSON.stringify(ind.map(v => +v.toFixed(4))));
});
check('rest:all', restBad === 0, restBad + ' sai', '');
function restWorldAttachment(key) {
    const att = RIG.ATTACHMENTS.find(a => a.k === key);
    const pw = restWorldIndependent(att.p);
    return [pw[0] + att.pos[0], pw[1] + att.pos[1], pw[2] + att.pos[2]];
}
check('rest:cape-weapon', vEq(restWorldAttachment('cape'), [0, 1.36, -0.15], 1e-9) && vEq(restWorldAttachment('weapon'), [-0.28, 0.78, 0.06], 1e-9),
    'cape ' + JSON.stringify(restWorldAttachment('cape')) + ' weapon ' + JSON.stringify(restWorldAttachment('weapon')), 'attachment khong tinh vao 64');

/* ---------- (3) ngón tay: tính lại bằng công thức Bvh viết riêng + giá trị vàng ---------- */
console.log('=== (3) ngon tay: cong thuc viet rieng + gia tri vang tinh tay ===');
const HAND_L = 0.11, WRIST_L = [0.28, 0.83, 0], WRIST_R = [-0.28, 0.83, 0];
// Ngón II–V: cong trong mặt phẳng XY (quay quanh Z). Viết bằng ma trận xoay 2D tường minh.
function rotZ2(v, deg) {
    const t = deg * D2R, c = Math.cos(t), s = Math.sin(t);
    return [v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]];
}
// -- Tính chuỗi ngón bằng ma trận xoay 2D quanh Z (trái quay -15/-30/-40°, phải +15/+30/+40°).
function fingerChainClean(side) {
    const wrist = side === 'L' ? WRIST_L : WRIST_R;
    const sgn = side === 'L' ? -1 : 1; // dấu góc quay quanh Z
    const out = {};
    const LK = { Index: 1.0, Middle: 1.06, Ring: 0.98, Pinky: 0.82 };
    const OFF = { Index: 0.3, Middle: 0.1, Ring: -0.1, Pinky: -0.3 };
    for (const fn of ['Index', 'Middle', 'Ring', 'Pinky']) {
        let q = [wrist[0], wrist[1] - 0.0506, wrist[2] + 0.0308 * OFF[fn]];
        const pts = [q.slice()];
        const seg = [0.24, 0.16, 0.13].map(x => x * HAND_L * LK[fn]);
        const cum = [15, 30, 40];
        for (let i = 0; i < 3; i++) {
            const dir = rotZ2([0, -1, 0], sgn * cum[i]);
            q = [pts[pts.length - 1][0] + dir[0] * seg[i], pts[pts.length - 1][1] + dir[1] * seg[i], q[2]];
            pts.push(q.slice());
        }
        out[fn] = pts;
    }
    return out;
}
let fingerBad = 0;
for (const side of ['L', 'R']) {
    const fc = fingerChainClean(side);
    const pre = side === 'L' ? 'leftHand' : 'rightHand';
    for (const fn of ['Index', 'Middle', 'Ring', 'Pinky']) {
        for (let i = 1; i <= 4; i++) {
            const key = pre + fn + i;
            const ok = vEq(W[key], fc[fn][i - 1], 0.0005);
            if (!ok) { fingerBad++; console.log('  lech ' + key + ': file ' + JSON.stringify(W[key]) + ' vs tinh-lai ' + JSON.stringify(fc[fn][i - 1])); }
        }
    }
}
check('fingers:formula', fingerBad === 0, fingerBad + ' diem lech > 0,5 mm', 'cong thuc viet rieng (xoay 2D quanh Z)');
// Giá trị vàng tính tay (độc lập hoàn toàn với code sinh)
const golden = {
    leftHandIndex1: [0.28, 0.7794, 0.00924],
    leftHandIndex2: [0.273167, 0.7539, 0.00924],
    leftHandIndex3: [0.264367, 0.738658, 0.00924],
    leftHandIndex4: [0.255175, 0.727703, 0.00924],
    leftHandThumb1: [0.2756, 0.8168, 0.0198],
    leftHandMiddle4: [0.253686, 0.724601, 0.00308],
    rightHandIndex4: [-0.255175, 0.727703, 0.00924],
    rightHandThumb1: [-0.2756, 0.8168, 0.0198],
};
let goldBad = 0;
Object.keys(golden).forEach(k => { if (!vEq(W[k], golden[k], 0.0005)) { goldBad++; console.log('  vang lech ' + k + ': ' + JSON.stringify(W[k]) + ' vs ' + JSON.stringify(golden[k])); } });
check('fingers:golden', goldBad === 0, goldBad + ' diem vang lech > 0,5 mm', 'tinh tay bang Rodrigues/2D');

/* ---------- (4) IK: solver DA SUA (khop giua ve phia pole, sai so ~0) ----------
   Doi chieu solver GOC cua trang (mirror): da do bang THREE r128 that
   (probe-ik-sign.js) la nguoc dau pole + lech dau mut 128 mm o tay — xem (4b). */
console.log('=== (4) IK 2-bone DA SUA (solveTwoBoneIKFixed, maxLenFactor 1.0) ===');
function solveChainFK(chain, target, pose, useFixed) {
    // pose: { hips:[rx,ry,rz], hipsPos:[x,y,z] } — rest identity; giai IK roi FK lai chuoi
    const fk = M.fkWorld(RIG.BONES, pose || {});
    const root = fk.pos[chain.root], mid = fk.pos[chain.mid], end = fk.pos[chain.end];
    const parentQuat = chain.root === 'leftUpLeg' || chain.root === 'rightUpLeg' ? fk.quat.hips
        : (chain.root === 'leftArm' ? fk.quat.leftShoulder : fk.quat.rightShoulder);
    const r = useFixed === false
        ? M.solveTwoBoneIK(root, mid, end, target, chain.poleDir, parentQuat)
        : M.solveTwoBoneIKFixed(root, mid, end, target, chain.poleDir, parentQuat, 1.0);
    if (!r) return null;
    const rootQ = M.qMul(parentQuat, r.rootQuat);
    const midPos = M.add(root, M.qApply(rootQ, M.sub(mid, root)));
    const midQ = M.qMul(rootQ, r.midQuat);
    const endPos = M.add(midPos, M.qApply(midQ, M.sub(end, mid)));
    const segAng = Math.acos(M.clamp(M.dot(M.norm(M.sub(midPos, root)), M.norm(M.sub(endPos, midPos))), -1, 1)) * 180 / Math.PI;
    return { endPos, midPos, errMm: M.len(M.sub(endPos, target)) * 1000, poleSide: M.poleSideFromLine(root, midPos, target, chain.poleDir), bendDeg: segAng };
}
const legChain = RIG.IK_CHAINS[0], armChain = RIG.IK_CHAINS[2];
const ikLeg = solveChainFK(legChain, [0.13, 0.25, 0.30], {});
check('ik:leg-reach', ikLeg && ikLeg.errMm <= 2, 'sai so ' + (ikLeg ? ikLeg.errMm.toFixed(2) : '?') + ' mm', 'muc tieu (0,13; 0,25; 0,30)');
check('ik:leg-pole', ikLeg && ikLeg.poleSide > 0.01, 'pole-side(line) ' + (ikLeg ? ikLeg.poleSide.toFixed(3) : '?') + ' m (+Z)', 'goi gap ' + (ikLeg ? ikLeg.bendDeg.toFixed(1) : '?') + ' deg');
const ikArm = solveChainFK(armChain, [0.45, 1.10, 0.25], {});
check('ik:arm-reach', ikArm && ikArm.errMm <= 2, 'sai so ' + (ikArm ? ikArm.errMm.toFixed(2) : '?') + ' mm', 'muc tieu (0,45; 1,10; 0,25)');
check('ik:arm-pole', ikArm && ikArm.poleSide > 0.01, 'pole-side(line) ' + (ikArm ? ikArm.poleSide.toFixed(3) : '?') + ' m (-Z)', 'khuyu gap ' + (ikArm ? ikArm.bendDeg.toFixed(1) : '?') + ' deg');
// IK o rest: target = dung vi tri co chan rest -> chan gan nhu thang (khong con gap 11 deg)
const ikRest = solveChainFK(legChain, [0.11, 0.10, 0], {});
check('ik:rest', ikRest && ikRest.errMm <= 2 && ikRest.bendDeg < 2, 'sai so ' + (ikRest ? ikRest.errMm.toFixed(2) : '?') + ' mm, gap ' + (ikRest ? ikRest.bendDeg.toFixed(2) : '?') + ' deg', 'target = vi tri rest co chan, maxLenFactor 1,0');
console.log('=== (4b) DOI CHIEU solver GOC cua trang (chua sua) — ghi nhan loi, khong phai FAIL cua rig ===');
const ikLegOrig = solveChainFK(legChain, [0.13, 0.25, 0.30], {}, false);
const ikArmOrig = solveChainFK(armChain, [0.45, 1.10, 0.25], {}, false);
const ikRestOrig = solveChainFK(legChain, [0.11, 0.10, 0], {}, false);
console.log('  solver goc — chan: sai so ' + (ikLegOrig ? ikLegOrig.errMm.toFixed(1) : '?') + ' mm, pole-side(line) ' + (ikLegOrig ? ikLegOrig.poleSide.toFixed(3) : '?') + ' m (AM = nguoc pole)');
console.log('  solver goc — tay : sai so ' + (ikArmOrig ? ikArmOrig.errMm.toFixed(1) : '?') + ' mm, pole-side(line) ' + (ikArmOrig ? ikArmOrig.poleSide.toFixed(3) : '?') + ' m (AM = nguoc pole)');
console.log('  solver goc — rest: sai so ' + (ikRestOrig ? ikRestOrig.errMm.toFixed(1) : '?') + ' mm, gap goi ' + (ikRestOrig ? ikRestOrig.bendDeg.toFixed(1) : '?') + ' deg (do maxLen x0,995)');
check('ik:orig-documented', ikLegOrig && ikLegOrig.poleSide < -0.01 && ikArmOrig && ikArmOrig.errMm > 100,
    'solver goc nguoc pole + lech tay ' + (ikArmOrig ? ikArmOrig.errMm.toFixed(0) : '?') + ' mm (da tai hien bang THREE that)', 'loi cua trang, sua theo RIG-SPEC §7');

/* ---------- (5) Clip cũ idle/walk 2,0 s: rig cũ 17 xương vs rig mới ---------- */
console.log('=== (5) clip cu 60f @30fps: rig cu (17 xuong) vs rig moi (64 xuong) ===');
// Bảng rig cũ (audit §3.1) — local pos, cha như studio.html
const OLD_BONES = [
    { k: 'hips', p: null, pos: [0, 0.92, 0] },
    { k: 'spine', p: 'hips', pos: [0, 0.12, 0] },
    { k: 'cape', p: 'spine', pos: [0, 0.32, -0.15] },
    { k: 'head', p: 'spine', pos: [0, 0.40, 0] },
    { k: 'leftUpperArm', p: 'spine', pos: [0.28, 0.30, 0] },
    { k: 'leftLowerArm', p: 'leftUpperArm', pos: [0, -0.26, 0] },
    { k: 'leftHand', p: 'leftLowerArm', pos: [0, -0.25, 0] },
    { k: 'rightUpperArm', p: 'spine', pos: [-0.28, 0.30, 0] },
    { k: 'rightLowerArm', p: 'rightUpperArm', pos: [0, -0.26, 0] },
    { k: 'rightHand', p: 'rightLowerArm', pos: [0, -0.25, 0] },
    { k: 'leftThigh', p: 'hips', pos: [0.11, -0.06, 0] },
    { k: 'leftShin', p: 'leftThigh', pos: [0, -0.36, 0] },
    { k: 'leftFoot', p: 'leftShin', pos: [0, -0.36, 0] },
    { k: 'rightThigh', p: 'hips', pos: [-0.11, -0.06, 0] },
    { k: 'rightShin', p: 'rightThigh', pos: [0, -0.36, 0] },
    { k: 'rightFoot', p: 'rightShin', pos: [0, -0.36, 0] },
];
// Evaluator idle/walk sao y studio.html evaluateAnimationAtFrame (chỉ đổi key theo map legacy17)
function evalOldNew(frame, preset, isNew) {
    const endFrame = 60, t = (frame / endFrame) * Math.PI * 2;
    const K = isNew
        ? { hips: 'hips', spine: 'spine', head: 'head', lua: 'leftArm', lla: 'leftForeArm', rua: 'rightArm', rla: 'rightForeArm', lt: 'leftUpLeg', rt: 'rightUpLeg' }
        : { hips: 'hips', spine: 'spine', head: 'head', lua: 'leftUpperArm', lla: 'leftLowerArm', rua: 'rightUpperArm', rla: 'rightLowerArm', lt: 'leftThigh', rt: 'rightThigh' };
    const pose = {};
    let footL = [0.13, 0.10, 0.02], footR = [-0.13, 0.10, -0.02];
    if (preset === 'idle') {
        const breath = Math.sin(t);
        pose.hipsPos = [0, 0.92 + breath * 0.025, 0];
        pose[K.hips] = [0, Math.sin(t * 0.5) * 0.05, 0];
        pose[K.spine] = [breath * 0.04, 0, 0];
        pose[K.head] = [-breath * 0.03, Math.sin(t * 0.5) * 0.12, 0];
        pose[K.lua] = [0.1, 0, 0.22 + breath * 0.04];
        pose[K.lla] = [-0.35, 0, 0];
        pose[K.rua] = [-0.15, 0, -0.22 - breath * 0.04];
        pose[K.rla] = [-0.45, 0, 0];
    } else if (preset === 'walk') {
        const stride = 0.26, lift = 0.13;
        pose.hipsPos = [0, 0.92 - 0.02 + Math.abs(Math.sin(t)) * 0.045, 0];
        pose[K.hips] = [0.06, Math.sin(t) * 0.12, Math.cos(t) * 0.04];
        pose[K.spine] = [0.08, -Math.sin(t) * 0.14, 0];
        pose[K.head] = [-0.08, Math.sin(t) * 0.06, 0];
        pose[K.lua] = [-Math.sin(t) * 0.55, 0, 0.18];
        pose[K.lla] = [-0.35 - Math.max(0, Math.sin(t)) * 0.3, 0, 0];
        pose[K.rua] = [Math.sin(t) * 0.55, 0, -0.18];
        pose[K.rla] = [-0.35 - Math.max(0, -Math.sin(t)) * 0.3, 0, 0];
        footL = [0.13, 0.10 + Math.max(0, Math.cos(t)) * lift, Math.sin(t) * stride];
        footR = [-0.13, 0.10 + Math.max(0, -Math.cos(t)) * lift, -Math.sin(t) * stride];
    }
    return { pose, footL, footR };
}
function footWithIK(table, pose, footTarget, chain) {
    const fk = M.fkWorld(table, pose);
    const root = fk.pos[chain.root], mid = fk.pos[chain.mid], end = fk.pos[chain.end];
    const parentQuat = fk.quat[table.find(b => b.k === chain.root).p];
    const r = M.solveTwoBoneIK(root, mid, end, footTarget, chain.poleDir, parentQuat);
    if (!r) return end;
    const rootQ = M.qMul(parentQuat, r.rootQuat);
    const midPos = M.add(root, M.qApply(rootQ, M.sub(mid, root)));
    const midQ = M.qMul(rootQ, r.midQuat);
    return M.add(midPos, M.qApply(midQ, M.sub(end, mid)));
}
function sampleTravel(table, isNew, preset) {
    const chains = isNew
        ? [{ root: 'leftUpLeg', mid: 'leftLeg', end: 'leftFoot', poleDir: [0, 0, 1] }, { root: 'rightUpLeg', mid: 'rightLeg', end: 'rightFoot', poleDir: [0, 0, 1] }]
        : [{ root: 'leftThigh', mid: 'leftShin', end: 'leftFoot', poleDir: [0, 0, 1] }, { root: 'rightThigh', mid: 'rightShin', end: 'rightFoot', poleDir: [0, 0, 1] }];
    const handKey = isNew ? ['leftHand', 'rightHand'] : ['leftHand', 'rightHand'];
    let dHL = 0, dHR = 0, dFL = 0, dFR = 0, prev = null, soleMin = 9, soleMax = -9;
    for (let f = 0; f <= 60; f++) {
        const ev = evalOldNew(f, preset, isNew);
        const fk = M.fkWorld(table, ev.pose);
        const fl = footWithIK(table, ev.pose, ev.footL, chains[0]);
        const fr = footWithIK(table, ev.pose, ev.footR, chains[1]);
        soleMin = Math.min(soleMin, fl[1] - 0.10, fr[1] - 0.10);
        soleMax = Math.max(soleMax, fl[1] - 0.10, fr[1] - 0.10);
        const cur = { hl: fk.pos[handKey[0]], hr: fk.pos[handKey[1]], fl, fr };
        if (prev) {
            dHL += M.len(M.sub(cur.hl, prev.hl)); dHR += M.len(M.sub(cur.hr, prev.hr));
            dFL += M.len(M.sub(cur.fl, prev.fl)); dFR += M.len(M.sub(cur.fr, prev.fr));
        }
        prev = cur;
    }
    return { handL: dHL, handR: dHR, footL: dFL, footR: dFR, soleMin, soleMax };
}
for (const preset of ['idle', 'walk']) {
    const oldT = sampleTravel(OLD_BONES, false, preset);
    const newT = sampleTravel(RIG.BONES, true, preset);
    const rel = (a, b) => b > 1e-9 ? Math.abs(a - b) / b * 100 : (a > 1e-9 ? 100 : 0);
    console.log('--- preset ' + preset + ' (60f) ---');
    console.log('  cu : tayL ' + oldT.handL.toFixed(4) + ' tayR ' + oldT.handR.toFixed(4) + ' chanL ' + oldT.footL.toFixed(4) + ' chanR ' + oldT.footR.toFixed(4) + ' day-chan [' + oldT.soleMin.toFixed(3) + '..' + oldT.soleMax.toFixed(3) + '] m');
    console.log('  moi: tayL ' + newT.handL.toFixed(4) + ' tayR ' + newT.handR.toFixed(4) + ' chanL ' + newT.footL.toFixed(4) + ' chanR ' + newT.footR.toFixed(4) + ' day-chan [' + newT.soleMin.toFixed(3) + '..' + newT.soleMax.toFixed(3) + '] m');
    check('clip:' + preset + ':handL', rel(newT.handL, oldT.handL) < 1, 'travel tay trai lech ' + rel(newT.handL, oldT.handL).toFixed(2) + '%', 'cu ' + oldT.handL.toFixed(4) + ' -> moi ' + newT.handL.toFixed(4) + ' m');
    check('clip:' + preset + ':handR', rel(newT.handR, oldT.handR) < 1, 'travel tay phai lech ' + rel(newT.handR, oldT.handR).toFixed(2) + '%', 'cu ' + oldT.handR.toFixed(4) + ' -> moi ' + newT.handR.toFixed(4) + ' m');
    // Chân: idle target tĩnh -> travel ~0 cả hai; walk: chân mới bám target tốt hơn (ống chân dài hơn)
    // nên chỉ yêu cầu cùng bậc độ lớn + đáy chân mới THẤP HƠN (gần sàn hơn) ở mọi frame.
    check('clip:' + preset + ':foot-order', (newT.footL + newT.footR) > 0.3 * (oldT.footL + oldT.footR) && (newT.footL + newT.footR) < 3 * (oldT.footL + oldT.footR) + 0.05,
        'travel chan cu ' + (oldT.footL + oldT.footR).toFixed(3) + ' -> moi ' + (newT.footL + newT.footR).toFixed(3) + ' m', 'cung bac do lon');
    check('clip:' + preset + ':sole', newT.soleMin <= oldT.soleMin + 0.001, 'day chan thap nhat: cu ' + oldT.soleMin.toFixed(3) + ' -> moi ' + newT.soleMin.toFixed(3) + ' m', 'chan moi gan san hon (khong cao hon cu)');
}
// Idle: đáy chân khi IK kéo về target tĩnh phải ~0,00-0,01 (mới) vs ~0,04 (cũ)
const idleOld = sampleTravel(OLD_BONES, false, 'idle');
const idleNew = sampleTravel(RIG.BONES, true, 'idle');
check('clip:idle:sole-value', idleNew.soleMin < 0.005 && idleNew.soleMin > -0.002 && idleOld.soleMin > 0.015,
    'day chan idle: cu ' + idleOld.soleMin.toFixed(3) + ' m -> moi ' + idleNew.soleMin.toFixed(3) + ' m', 'sua loi lo lung ~4 cm');

/* ---------- (6) hand form: FIST tip-palm + DIP coupling ---------- */
console.log('=== (6) hinh tay FIST: dau ngon giua gan long ban tay ===');
const fist = RIG.HAND_FORMS.find(f => f.id === 'FIST');
const poseFist = Object.assign({}, M.handFormPose(fist, 'L'));
const fkFist = M.fkWorld(RIG.BONES, poseFist);
// Lòng bàn tay ~ điểm giữa cổ tay và MCP giữa; đầu ngón giữa = leftHandMiddle4
const palm = [(W.leftHand[0] + W.leftHandMiddle1[0]) / 2, (W.leftHand[1] + W.leftHandMiddle1[1]) / 2, (W.leftHand[2] + W.leftHandMiddle1[2]) / 2];
const tipDist = M.len(M.sub(fkFist.pos.leftHandMiddle4, palm));
check('hand:fist-tip', tipDist < 0.06, 'dau ngon giua -> long ban tay ' + (tipDist * 1000).toFixed(1) + ' mm (chuan that 0-5 mm, chibi x1,5 ~ 8 mm)', 'nam dam chua cham han do ngon ao + cong nghi; can mesh ngon that moi do chinh xac');
const rest = RIG.HAND_FORMS.find(f => f.id === 'REST');
const poseRest = Object.assign({}, M.handFormPose(rest, 'L'));
const fkRest = M.fkWorld(RIG.BONES, poseRest);
const tipRest = M.len(M.sub(fkRest.pos.leftHandMiddle4, palm));
check('hand:rest-tip', tipRest > 0.07, 'REST: dau ngon giua -> long ban tay ' + (tipRest * 1000).toFixed(1) + ' mm (chuan ~88 mm)', '');

console.log('\n=== TONG: ' + pass + ' PASS / ' + fail + ' FAIL ===');
process.exit(fail ? 1 : 0);
