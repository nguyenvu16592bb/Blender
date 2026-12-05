// probe-builder.js — chạy buildRiggedCharacter64 với THREE r128 thật (không renderer),
// kiểm: đủ pivot, vị trí world khớp bảng, IK + pole target đủ 8, weaponTip, gizmo.
'use strict';
const THREE = require('/tmp/three-r128.min.js');
const RIG = require('../studio64-rig.js');
const scene = new THREE.Scene();
const out = RIG.buildRiggedCharacter64(THREE, scene, { preset: 'hero', overlays: { bones: true, ik: true } });
let pass = 0, fail = 0;
function check(id, ok, value) {
    if (ok) pass++; else fail++;
    console.log((ok ? 'PASS' : 'FAIL') + ' | ' + id + ' | ' + value);
}
const bones = out.bones;
const rig64keys = Object.keys(bones).filter(k => bones[k].userData && bones[k].userData.rig64);
check('builder:rig64-count', rig64keys.length === 64, rig64keys.length + ' xuong rig64');
check('builder:total-keys', Object.keys(bones).length === 67, Object.keys(bones).length + ' key (64 + weapon + cape + weaponTip)');
check('builder:weapon-cape', !!bones.weapon && !!bones.cape, 'weapon=' + !!bones.weapon + ' cape=' + !!bones.cape);
check('builder:weaponTip', !!bones.weaponTip && bones.weaponTip.isObject3D && !bones.weaponTip.isMesh, 'weaponTip Object3D');
check('builder:ik-targets', Object.keys(out.ikTargets).length === 4, Object.keys(out.ikTargets).join(','));
check('builder:pole-targets', Object.keys(out.poleTargets).length === 4, Object.keys(out.poleTargets).join(','));
scene.updateMatrixWorld(true);
const W = RIG.restWorld();
let posBad = 0;
RIG.BONES.forEach(b => {
    const wp = bones[b.k].getWorldPosition(new THREE.Vector3());
    const e = Math.abs(wp.x - W[b.k][0]) + Math.abs(wp.y - W[b.k][1]) + Math.abs(wp.z - W[b.k][2]);
    if (e > 1e-6) { posBad++; console.log('  lech ' + b.k + ': ' + wp.toArray().map(v => +v.toFixed(4)) + ' vs ' + W[b.k]); }
});
check('builder:world-pos', posBad === 0, posBad + ' xuong lech vi tri world');
// Đếm live như updateStatsOSD MỚI (lọc rig64): phải ra 64
const liveCount = Object.keys(bones).filter(k => bones[k] && bones[k].userData && bones[k].userData.rig64).length;
check('builder:osd-count', liveCount === 64, 'dem live = ' + liveCount);
// Đếm live kiểu CŨ (isObject3D && !isMesh): sẽ ra 67 — ghi nhận để spec sửa filter
const oldCount = Object.keys(bones).filter(k => bones[k] && bones[k].isObject3D && !bones[k].isMesh).length;
console.log('  (doi chieu) dem kieu cu = ' + oldCount + ' (64 + weapon + cape + weaponTip) — spec phai doi filter');
// Finger gizmo màu tím (virtual), xương thường màu cam
const fingerOct = out.boneVisuals.leftHandIndex1;
const armOct = out.boneVisuals.leftArm;
check('builder:finger-gizmo', fingerOct && fingerOct.material.color.getHex() === 0xc084fc, 'ngon tim 0xc084fc');
check('builder:arm-gizmo', armOct && armOct.material.color.getHex() === 0xf59e0b, 'tay cam 0xf59e0b');
// Bàn chân: đáy box mesh chạm Y=0 — kiểm qua bounding box của foot mesh
const footMesh = bones.leftFoot.children.find(c => c.isMesh && c.geometry && c.geometry.type === 'BoxGeometry');
let footBottom = null;
if (footMesh) { footMesh.updateWorldMatrix(true, false); const bb = new THREE.Box3().setFromObject(footMesh); footBottom = bb.min.y; }
check('builder:foot-sole', footBottom !== null && Math.abs(footBottom) < 0.001, 'day box ban chan Y = ' + (footBottom === null ? '?' : footBottom.toFixed(4)));
// Cha của weapon là rightHand, cha của cape là spine2
check('builder:parents', bones.weapon.parent === bones.rightHand && bones.cape.parent === bones.spine2, 'weapon->rightHand, cape->spine2');
console.log('\n=== BUILDER: ' + pass + ' PASS / ' + fail + ' FAIL ===');
process.exit(fail ? 1 : 0);
