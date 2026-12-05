// probe-ik-fix.js — kiểm bản SỬA đề xuất cho solveTwoBoneIK (dùng THREE r128 thật).
// Fix A (tối thiểu, 2 dòng): upperDir -angle0 -> +angle0; mid sign flip.
// Fix B (đầy đủ): Fix A + mid quat tính từ hướng ống chân đích (trục gập đúng local).
'use strict';
const THREE = require('/tmp/three-r128.min.js');

function solveOrig(rootJoint, midJoint, endJoint, targetWorldPos, poleDir, influence = 1.0) {
    if (!rootJoint || !midJoint || !endJoint || influence <= 0.001) return;
    rootJoint.updateWorldMatrix(true, false);
    midJoint.updateWorldMatrix(true, false);
    endJoint.updateWorldMatrix(true, false);
    const rootPos = rootJoint.getWorldPosition(new THREE.Vector3());
    const midPos = midJoint.getWorldPosition(new THREE.Vector3());
    const endPos = endJoint.getWorldPosition(new THREE.Vector3());
    const len1 = rootPos.distanceTo(midPos);
    const len2 = midPos.distanceTo(endPos);
    if (len1 < 0.001 || len2 < 0.001) return;
    const maxLen = (len1 + len2) * 0.995;
    const toTarget = new THREE.Vector3().subVectors(targetWorldPos, rootPos);
    let dist = Math.max(0.01, Math.min(toTarget.length(), maxLen));
    const cosAngle0 = THREE.MathUtils.clamp((len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist), -1, 1);
    const angle0 = Math.acos(cosAngle0);
    const cosAngle1 = THREE.MathUtils.clamp((len1 * len1 + len2 * len2 - dist * dist) / (2 * len1 * len2), -1, 1);
    const angle1 = Math.acos(cosAngle1);
    const dir = toTarget.clone().normalize();
    const bendAxis = new THREE.Vector3().crossVectors(dir, poleDir).normalize();
    if (bendAxis.lengthSq() < 0.0001) bendAxis.set(1, 0, 0);
    const upperDir = dir.clone().applyAxisAngle(bendAxis, -angle0);
    const parentWorldQuat = new THREE.Quaternion();
    if (rootJoint.parent) rootJoint.parent.getWorldQuaternion(parentWorldQuat);
    const localTargetDir = upperDir.clone().applyQuaternion(parentWorldQuat.clone().invert()).normalize();
    const targetRootQuat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), localTargetDir);
    rootJoint.quaternion.slerp(targetRootQuat, influence);
    const bendAngle = (Math.PI - angle1);
    const sign = poleDir.z >= 0 ? -1 : 1;
    const targetMidQuat = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), sign * bendAngle);
    midJoint.quaternion.slerp(targetMidQuat, influence);
}

function solveFixed(rootJoint, midJoint, endJoint, targetWorldPos, poleDir, influence = 1.0, fullMid) {
    if (!rootJoint || !midJoint || !endJoint || influence <= 0.001) return;
    rootJoint.updateWorldMatrix(true, false);
    midJoint.updateWorldMatrix(true, false);
    endJoint.updateWorldMatrix(true, false);
    const rootPos = rootJoint.getWorldPosition(new THREE.Vector3());
    const midPos = midJoint.getWorldPosition(new THREE.Vector3());
    const endPos = endJoint.getWorldPosition(new THREE.Vector3());
    const len1 = rootPos.distanceTo(midPos);
    const len2 = midPos.distanceTo(endPos);
    if (len1 < 0.001 || len2 < 0.001) return;
    const maxLen = (len1 + len2) * 0.995;
    const toTarget = new THREE.Vector3().subVectors(targetWorldPos, rootPos);
    let dist = Math.max(0.01, Math.min(toTarget.length(), maxLen));
    const cosAngle0 = THREE.MathUtils.clamp((len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist), -1, 1);
    const angle0 = Math.acos(cosAngle0);
    const cosAngle1 = THREE.MathUtils.clamp((len1 * len1 + len2 * len2 - dist * dist) / (2 * len1 * len2), -1, 1);
    const angle1 = Math.acos(cosAngle1);
    const dir = toTarget.clone().normalize();
    const bendAxis = new THREE.Vector3().crossVectors(dir, poleDir).normalize();
    if (bendAxis.lengthSq() < 0.0001) bendAxis.set(1, 0, 0);
    const upperDir = dir.clone().applyAxisAngle(bendAxis, angle0); // FIX: -angle0 -> +angle0
    const parentWorldQuat = new THREE.Quaternion();
    if (rootJoint.parent) rootJoint.parent.getWorldQuaternion(parentWorldQuat);
    const localTargetDir = upperDir.clone().applyQuaternion(parentWorldQuat.clone().invert()).normalize();
    const targetRootQuat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), localTargetDir);
    rootJoint.quaternion.slerp(targetRootQuat, influence);
    const bendAngle = (Math.PI - angle1);
    if (fullMid) {
        // FIX đầy đủ: mid quat từ hướng ống chân đích (không giả định trục X local)
        rootJoint.updateWorldMatrix(true, false);
        midJoint.updateWorldMatrix(true, false);
        const kneePos = midJoint.getWorldPosition(new THREE.Vector3());
        const shinDir = new THREE.Vector3().subVectors(targetWorldPos, kneePos).normalize();
        const rootWorldQuat = new THREE.Quaternion();
        rootJoint.getWorldQuaternion(rootWorldQuat);
        const targetMidWorldQuat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), shinDir);
        const targetMidQuat = rootWorldQuat.clone().invert().multiply(targetMidWorldQuat);
        midJoint.quaternion.slerp(targetMidQuat, influence);
    } else {
        const sign = poleDir.z >= 0 ? 1 : -1; // FIX: dao dau
        const targetMidQuat = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), sign * bendAngle);
        midJoint.quaternion.slerp(targetMidQuat, influence);
    }
}

function makeChain(rootPos, midPos, endPos) {
    const scene = new THREE.Group();
    const root = new THREE.Group(); root.position.set(...rootPos);
    const mid = new THREE.Group(); mid.position.set(midPos[0] - rootPos[0], midPos[1] - rootPos[1], midPos[2] - rootPos[2]);
    const end = new THREE.Group(); end.position.set(endPos[0] - midPos[0], endPos[1] - midPos[1], endPos[2] - midPos[2]);
    root.add(mid); mid.add(end); scene.add(root);
    scene.updateMatrixWorld(true);
    return { scene, root, mid, end };
}
function run(label, solver, rootPos, midPos, endPos, target, pole) {
    const c = makeChain(rootPos, midPos, endPos);
    solver(c.root, c.mid, c.end, new THREE.Vector3(...target), new THREE.Vector3(...pole), 1.0);
    c.scene.updateMatrixWorld(true);
    const midW = c.mid.getWorldPosition(new THREE.Vector3());
    const endW = c.end.getWorldPosition(new THREE.Vector3());
    const err = endW.distanceTo(new THREE.Vector3(...target)) * 1000;
    console.log(label + ' | goi/khuyu z=' + midW.z.toFixed(3) + ' (' + (midW.z > 0.005 ? 'TRUOC +Z' : midW.z < -0.005 ? 'SAU -Z' : 'giua') + ') | sai so end ' + err.toFixed(1) + ' mm');
}
const LEG = [[0.11, 0.86, 0], [0.11, 0.50, 0], [0.11, 0.10, 0]];
const ARM = [[0.28, 1.34, 0], [0.28, 1.08, 0], [0.28, 0.83, 0]];
console.log('--- Fix A: dao dau 2 cho (upperDir +angle0, mid sign flip) ---');
run('A chan target (0.13,0.25,0.30) pole +Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, false), ...LEG, [0.13, 0.25, 0.30], [0, 0, 1]);
run('A tay  target (0.45,1.10,0.25) pole -Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, false), ...ARM, [0.45, 1.10, 0.25], [0, 0, -1]);
run('A chan rest target (0.11,0.10,0) pole +Z', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, false), ...LEG, [0.11, 0.10, 0], [0, 0, 1]);
console.log('--- Fix B: Fix A + mid quat tu huong ong chan dich ---');
run('B chan target (0.13,0.25,0.30) pole +Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...LEG, [0.13, 0.25, 0.30], [0, 0, 1]);
run('B tay  target (0.45,1.10,0.25) pole -Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...ARM, [0.45, 1.10, 0.25], [0, 0, -1]);
run('B chan rest target (0.11,0.10,0) pole +Z', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...LEG, [0.11, 0.10, 0], [0, 0, 1]);
// Thêm: target tay lệch hẳn sang bên (ngoài mặt phẳng Y-Z) — ca khó nhất của solver cũ
run('B tay  target (0.60,1.20,0.40) pole -Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...ARM, [0.60, 1.20, 0.40], [0, 0, -1]);
run('A tay  target (0.60,1.20,0.40) pole -Z ', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, false), ...ARM, [0.60, 1.20, 0.40], [0, 0, -1]);

// ---- Bổ sung: đo pole-side ĐÚNG (offset của khớp giữa khỏi đường root->target, chiếu lên pole)
// ---- và maxLen 1.0 cho trường hợp rest (bỏ độ lún 0.995 gây gập gối 11° ở rest).
function poleSideFromLine(rootPos, midPos, target, poleDir) {
    const R = new THREE.Vector3(...rootPos), M = new THREE.Vector3(...midPos), T = new THREE.Vector3(...target);
    const P = new THREE.Vector3(...poleDir);
    const d = T.clone().sub(R); const s = THREE.MathUtils.clamp(M.clone().sub(R).dot(d) / d.lengthSq(), 0, 1);
    const closest = R.clone().add(d.clone().multiplyScalar(s));
    return M.clone().sub(closest).dot(P); // >0: khớp giữa lệch về phía pole
}
function run2(label, solver, rootPos, midPos, endPos, target, pole, maxLenFactor) {
    const c = makeChain(rootPos, midPos, endPos);
    // monkey-patch maxLen qua solver wrapper: solveFixed dùng 0.995 cứng — test riêng ở dưới
    solver(c.root, c.mid, c.end, new THREE.Vector3(...target), new THREE.Vector3(...pole), 1.0);
    c.scene.updateMatrixWorld(true);
    const midW = c.mid.getWorldPosition(new THREE.Vector3());
    const endW = c.end.getWorldPosition(new THREE.Vector3());
    const err = endW.distanceTo(new THREE.Vector3(...target)) * 1000;
    const ps = poleSideFromLine(rootPos, midW.toArray(), target, pole);
    console.log(label + ' | pole-side(line) ' + (ps >= 0 ? '+' : '') + ps.toFixed(3) + ' m | sai so end ' + err.toFixed(1) + ' mm | goi z=' + midW.z.toFixed(3));
}
console.log('--- Fix B + do pole-side tu duong root->target ---');
run2('B chan (0.13,0.25,0.30) pole +Z', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...LEG, [0.13, 0.25, 0.30], [0, 0, 1]);
run2('B tay  (0.45,1.10,0.25) pole -Z', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...ARM, [0.45, 1.10, 0.25], [0, 0, -1]);
run2('B tay  (0.60,1.20,0.40) pole -Z [vuot tam voi]', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...ARM, [0.60, 1.20, 0.40], [0, 0, -1]);
run2('B chan rest (0.11,0.10,0) pole +Z', (r, m, e, t, p, i) => solveFixed(r, m, e, t, p, i, true), ...LEG, [0.11, 0.10, 0], [0, 0, 1]);
console.log('--- Solver GOC (de doi chieu, cung thuoc do) ---');
run2('GOC chan (0.13,0.25,0.30) pole +Z', (r, m, e, t, p, i) => solveOrig(r, m, e, t, p, i), ...LEG, [0.13, 0.25, 0.30], [0, 0, 1]);
run2('GOC tay  (0.45,1.10,0.25) pole -Z', (r, m, e, t, p, i) => solveOrig(r, m, e, t, p, i), ...ARM, [0.45, 1.10, 0.25], [0, 0, -1]);
