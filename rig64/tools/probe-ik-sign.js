// probe-ik-sign.js — chạy solveTwoBoneIK Y HỆT studio.html (dòng 4146-4187, copy verbatim)
// với THREE r128 thật, để xác minh dấu pole: gối có về phía pole (+Z) hay ngược lại.
// KHÔNG dùng math mirror của rig file — kiểm độc lập bằng thư viện thật.
'use strict';
const THREE = require('/tmp/three-r128.min.js');

// ---- copy verbatim từ studio.html:4146 (chỉ đổi tên hàm) ----
function solveTwoBoneIK(rootJoint, midJoint, endJoint, targetWorldPos, poleDir, influence = 1.0) {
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

function makeChain(rootPos, midPos, endPos) {
    const scene = new THREE.Group();
    const root = new THREE.Group(); root.position.set(...rootPos);
    const mid = new THREE.Group(); mid.position.set(midPos[0] - rootPos[0], midPos[1] - rootPos[1], midPos[2] - rootPos[2]);
    const end = new THREE.Group(); end.position.set(endPos[0] - midPos[0], endPos[1] - midPos[1], endPos[2] - midPos[2]);
    root.add(mid); mid.add(end); scene.add(root);
    scene.updateMatrixWorld(true);
    return { scene, root, mid, end };
}
function report(label, chain, target, pole) {
    const t = new THREE.Vector3(...target);
    solveTwoBoneIK(chain.root, chain.mid, chain.end, t, new THREE.Vector3(...pole), 1.0);
    chain.scene.updateMatrixWorld(true);
    const midW = chain.mid.getWorldPosition(new THREE.Vector3());
    const endW = chain.end.getWorldPosition(new THREE.Vector3());
    console.log(label);
    console.log('  goi/khuyu world =', midW.toArray().map(v => +v.toFixed(4)), ' (z ' + (midW.z >= 0 ? '+' : '') + midW.z.toFixed(3) + ')');
    console.log('  end world       =', endW.toArray().map(v => +v.toFixed(4)), ' sai so vs target = ' + (endW.distanceTo(t) * 1000).toFixed(1) + ' mm');
    console.log('  ket luan: khop giua ve phia ' + (midW.z > 0.01 ? '+Z (TRUOC)' : midW.z < -0.01 ? '-Z (SAU)' : 'giua') + ' | pole truyen vao = (' + pole.join(',') + ')');
}

// Chân mới: đùi (0.11,0.86,0) - gối (0.11,0.50,0) - cổ chân (0.11,0.10,0); target bước tới trước
report('CHAN MOI — target (0.13, 0.25, 0.30), pole (0,0,1):',
    makeChain([0.11, 0.86, 0], [0.11, 0.50, 0], [0.11, 0.10, 0]), [0.13, 0.25, 0.30], [0, 0, 1]);
// Tay mới: vai (0.28,1.34,0) - khuỷu (0.28,1.08,0) - cổ tay (0.28,0.83,0); target với tới trước
report('TAY MOI — target (0.45, 1.10, 0.25), pole (0,0,-1):',
    makeChain([0.28, 1.34, 0], [0.28, 1.08, 0], [0.28, 0.83, 0]), [0.45, 1.10, 0.25], [0, 0, -1]);
// Rest: target = đúng vị trí cổ chân rest
report('CHAN MOI REST — target = co chan rest (0.11, 0.10, 0), pole (0,0,1):',
    makeChain([0.11, 0.86, 0], [0.11, 0.50, 0], [0.11, 0.10, 0]), [0.11, 0.10, 0], [0, 0, 1]);
// Chân cũ: đùi 0.36 + ống 0.36, cổ chân rest (0.11,0.14,0)
report('CHAN CU — target = co chan rest (0.11, 0.14, 0), pole (0,0,1):',
    makeChain([0.11, 0.86, 0], [0.11, 0.50, 0], [0.11, 0.14, 0]), [0.11, 0.14, 0], [0, 0, 1]);
