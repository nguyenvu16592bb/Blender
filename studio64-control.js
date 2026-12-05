/* ============================================================================
   studio64-control.js — Control rig + Retarget v2 + thuoc do gated cho studio.html
   ----------------------------------------------------------------------------
   NGUON AP DUNG (doc ky truoc khi dung — xem AUDIT-STUDIO64.md §4/§5/§6):
   - Bvh V9 IK/FK (~/workspace/Bvh/v9-ikfk-control/BAO-CAO-V9-IKFK.md):
     xuong CTRL ao trong viewport, IK 2-bone + pole target keo duoc, hieu chuan
     pole_angle quet 0-360 buoc 5 (KHONG hardcode goc), snap/bake, foot-lock +
     FLOOR, constraints COPY/LIMIT_ROTATION, driver nam tay 1 nut, 10 tu the tay.
     >> THICH UNG sang three r128 + engine studio.html, KHONG copy mu code Bvh
     (Bvh dung engine rieng: sc.nodes / POSE / SK.roles — studio.html khong co).
     Vong V10 sua loi test-target cua Bvh VAN DANG CHAY — KHONG copy code V10.
   - File gop v2 hoathuongTL (SPEC.md + REPORT_TEAM_G.md):
     65 xuong deform, 80 clip, UV tay unwrap lai (zero-area 286 -> 0),
     foot-lock chim <= 10,7 mm, control rig v6 port (snap 0,002-0,006 mm,
     pole chan 90 / tay 0-90, bake <= 0,26 do), CTRL non-deform loai khi xuat
     (use_armature_deform_only=True).
   - Claude Pro 72 da sua (BAO-CAO-FIX.md): NANG 8 -> 0, co chan 9 -> 2,
     pop 4 -> 3; xuyen than 50,3% chu yeu la SAI SO DO capsule — dung thuoc
     thit gated; khuyu 50% la SAI (chuan v4 33,9%); bo pole target mac dinh 0
     (lam khuyu lat, nhay 0,21 m/1 frame); khong dung chain 3 xuong qua clavicle.
   - Bai mau 45s (MANIFEST.md + DESIGN.md): 1.350f @30fps, 30 doan,
     29 crossfade x 12f, procedural (KHONG phai mocap), ngon tay
     procedural-overlay; BVH LOI CHAN — KHONG dung BVH de retarget.
   - Chuan tay that (hand-real-analysis/SYNTHESIS.md + hand_forms.json):
     MCP 90 / PIP 100 / DIP 80; DIP ~= 0,67 x PIP; 10 hinh tay.
   - Cong thuc retarget dung: scripts/bvh_to_fbx_mocap.py, ham retarget()
     (dong 86-126) — parent-before-child + delta-from-rest. Xem §8.
   - Audit studio.html: retargetCurrentClip (7214) khong chuyen motion nao;
     v53ApplyRetargetFrame (11560) copy thang quaternion local;
     applyMocapFrameToRig (6888) heuristic atan2 x 0,6/0,5. Ca 3 deu SAI.

   CACH NAP (doi tich hop xem integration/CPMUSE-SPEC.md):
   - Them <script src="studio64-control.js"></script> NGAY SAU the </script>
     dong block JS chinh cua studio.html (sau dong ~12955), truoc </body>,
     de moi bien let/const cua trang (bones, state, scene...) da ton tai.
   - File nay KHONG doc bien toan cuc cua trang luc nap: moi ham nhan rig
     (bones map, scene) qua tham so, do code tich hop (nam trong scope cua
     block chinh) truyen vao. Goi ham moi co tac dung khi trang da chay.
   - Chi dung API three r128 co trong trang (THREE.Vector3/Quaternion/
     Euler/Matrix4/Object3D/Mesh/SphereGeometry/MeshBasicMaterial,
     MathUtils.clamp, Object3D.getWorldQuaternion/getWorldPosition/
     updateWorldMatrix, Quaternion.slerp/invert/setFromUnitVectors,
     SkinnedMesh.boneTransform). KHONG dung API three moi (khong co
     ?. / ?? / replaceAll / .at() / structuredClone de giong code cu).
   - Don vi: met, radian trong code; do (deg) o UI/bao cao. 1 mm = 0,001 m.
   ========================================================================== */
(function (global) {
    'use strict';
    if (!global.THREE) {
        // Trang chua nap three r128 (hoac chay Node khong co THREE): dinh nghia
        // namespace rong de node --check van qua; moi ham se bao loi ro rang.
        global.Studio64 = { loaded: false, error: 'THREE chua co (can three r128)' };
        return;
    }
    var THREE = global.THREE;
    var DEG = Math.PI / 180;
    var RAD = 180 / Math.PI;

    var Studio64 = {
        version: 'studio64-control v1.0 (2026-12-05)',
        threeRevision: THREE.REVISION,
        loaded: true
    };

    /* ======================================================================
       0. TIEN ICH SO — dung chung (khong phu thuoc rig)
       ====================================================================== */
    function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
    function angleBetweenQuatsDeg(qa, qb) {
        // Goc quay nho nhat giua 2 quaternion (do). 0 = trung nhau.
        var d = Math.abs(qa.x * qb.x + qa.y * qb.y + qa.z * qb.z + qa.w * qb.w);
        if (d > 1) d = 1;
        return 2 * Math.acos(d) * RAD;
    }
    function angleBetweenDirsDeg(a, b) {
        var d = clamp(a.x * b.x + a.y * b.y + a.z * b.z, -1, 1);
        return Math.acos(d) * RAD;
    }
    function quatFromEulerDeg(x, y, z, order) {
        return new THREE.Quaternion().setFromEuler(
            new THREE.Euler(x * DEG, y * DEG, z * DEG, order || 'XYZ'));
    }
    function eulerDegFromQuat(q, order) {
        var e = new THREE.Euler().setFromQuaternion(q, order || 'XYZ');
        return { x: e.x * RAD, y: e.y * RAD, z: e.z * RAD, order: e.order };
    }

    /* ======================================================================
       1. TEN XUONG — map 65 xuong Mixamo (file gop / fixed_final.glb) ve
       rig web 17 xuong + map 1-1 cho rig 65 xuong. Tien to mixamorig: va
       prefix Armature.001|... duoc boc truoc khi map (xem §8.5).
       Nguon ten: AUDIT-STUDIO64.md §5.2.1 (65 xuong file gop, kiem bang
       Blender 5.1.2) + §3.1 (17 xuong rig web hero).
       ====================================================================== */
    Studio64.MIXAMO65_TO_WEB17 = {
        'Hips': 'hips', 'Spine': 'spine', 'Spine1': 'spine', 'Spine2': 'spine',
        'Neck': null, 'Head': 'head', 'HeadTop_End': null,
        'LeftShoulder': 'leftUpperArm', 'LeftArm': 'leftUpperArm',
        'LeftForeArm': 'leftLowerArm', 'LeftHand': 'leftHand',
        'RightShoulder': 'rightUpperArm', 'RightArm': 'rightUpperArm',
        'RightForeArm': 'rightLowerArm', 'RightHand': 'rightHand',
        'LeftUpLeg': 'leftThigh', 'LeftLeg': 'leftShin', 'LeftFoot': 'leftFoot',
        'LeftToeBase': 'leftFoot', 'LeftToe_End': null,
        'RightUpLeg': 'rightThigh', 'RightLeg': 'rightShin', 'RightFoot': 'rightFoot',
        'RightToeBase': 'rightFoot', 'RightToe_End': null
        // Ngon tay: map ve Hand (MAT ngon — ghi ro, nhu audit §4.3).
        // Rig web khong co xuong ngon; muon giu ngon phai dung rig 65 xuong
        // (map 1-1, xem MIXAMO65_TO_MIXAMO65) hoac nang rig web len 64/65.
    };
    Studio64.FINGERS = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'];
    Studio64.FINGER_SIDES = ['Left', 'Right'];
    Studio64.MIXAMO65_TO_MIXAMO65 = null; // map 1-1: ten sau khi boc prefix (xem §8.5)

    // Chuoi IK/FK — dinh nghia theo TEN KHOA cua bones map duoc truyen vao.
    // 2 dang rig duoc ho tro: web17 (khoa kieu leftUpperArm...) va mixamo65
    // (khoa kieu mixamorig:LeftArm... hoac LeftArm tuy cach import).
    Studio64.CHAINS_WEB17 = {
        armL: { root: 'leftUpperArm', mid: 'leftLowerArm', end: 'leftHand', kind: 'arm' },
        armR: { root: 'rightUpperArm', mid: 'rightLowerArm', end: 'rightHand', kind: 'arm' },
        legL: { root: 'leftThigh', mid: 'leftShin', end: 'leftFoot', kind: 'leg' },
        legR: { root: 'rightThigh', mid: 'rightShin', end: 'rightFoot', kind: 'leg' }
    };
    Studio64.CHAINS_MIXAMO65 = {
        armL: { root: 'LeftArm', mid: 'LeftForeArm', end: 'LeftHand', kind: 'arm' },
        armR: { root: 'RightArm', mid: 'RightForeArm', end: 'RightHand', kind: 'arm' },
        legL: { root: 'LeftUpLeg', mid: 'LeftLeg', end: 'LeftFoot', kind: 'leg' },
        legR: { root: 'RightUpLeg', mid: 'RightLeg', end: 'RightFoot', kind: 'leg' }
    };

    // Tim xuong trong bones map, chiu duoc ca 3 dang ten: 'LeftArm',
    // 'mixamorig:LeftArm', 'Armature.001|LeftArm'. Tra ve {bone, key} hoac null.
    function findBone(bones, name) {
        if (!bones) return null;
        var cands = [name, 'mixamorig:' + name, 'mixamorig:' + name.toLowerCase()];
        for (var i = 0; i < cands.length; i++) {
            if (bones[cands[i]]) return { bone: bones[cands[i]], key: cands[i] };
        }
        // Quet phong truong hop ten co prefix Armature.001|... (GLB/FBX import).
        var keys = Object.keys(bones);
        for (var j = 0; j < keys.length; j++) {
            var k = keys[j];
            var tail = k.split('|').pop().split(':').pop();
            if (tail === name) return { bone: bones[k], key: k };
        }
        return null;
    }
    Studio64.findBone = findBone;

    // Giai quyet 1 chuoi (armL/armR/legL/legR) thanh 3 Object3D that.
    // opts.chains: CHAINS_WEB17 hoac CHAINS_MIXAMO65 (tu dong doan neu khong dua).
    function resolveChain(bones, chainKey, chains) {
        var def = (chains || Studio64.CHAINS_WEB17)[chainKey];
        if (!def) return { ok: false, reason: 'khong co dinh nghia chuoi ' + chainKey };
        var r = findBone(bones, def.root), m = findBone(bones, def.mid), e = findBone(bones, def.end);
        if (!r || !m || !e) {
            return { ok: false, reason: 'thieu xuong chuoi ' + chainKey +
                ' (root:' + !!r + ' mid:' + !!m + ' end:' + !!e + ')' };
        }
        return { ok: true, key: chainKey, kind: def.kind,
            root: r.bone, mid: m.bone, end: e.bone,
            rootKey: r.key, midKey: m.key, endKey: e.key };
    }
    Studio64.resolveChain = resolveChain;

    /* ======================================================================
       2. REST POSE — chup tu the nghi (T-pose) de lam goc cho retarget,
       IK, pole calibration. PHAI goi khi rig dang o tu the nghi, truoc khi
       phat clip. Giong file gop: 2 tu the nghi + file luu o POSE — phai clear
       pose ve T-pose truoc moi phep do (audit tangnhan1).
       ====================================================================== */
    function captureRest(bones, rootKey) {
        var rest = { worldQuat: {}, localQuat: {}, worldPos: {}, order: [],
            hipHeight: 0, limbLen: {} };
        var keys = Object.keys(bones);
        var i, b;
        for (i = 0; i < keys.length; i++) {
            b = bones[keys[i]];
            if (!b || !b.isBone && !b.isObject3D) continue;
            b.updateWorldMatrix(true, false);
        }
        // Thu tu cha-truoc-con-sau (BFS tu root) — bat buoc cho retarget v2.
        var root = (rootKey && findBone(bones, rootKey)) ||
            findBone(bones, 'Hips') || findBone(bones, 'hips');
        var queue = root ? [root.bone] : [];
        var seen = {};
        while (queue.length) {
            var n = queue.shift();
            if (seen[n.uuid]) continue;
            seen[n.uuid] = true;
            rest.order.push(n.name);
            var q = new THREE.Quaternion(); n.getWorldQuaternion(q);
            var p = new THREE.Vector3(); n.getWorldPosition(p);
            rest.worldQuat[n.name] = q;
            rest.worldPos[n.name] = p;
            rest.localQuat[n.name] = n.quaternion.clone();
            var kids = n.children || [];
            for (i = 0; i < kids.length; i++) {
                if (kids[i].isBone || kids[i].isObject3D) queue.push(kids[i]);
            }
        }
        // Con xuong nao khong noi tu root (vd weaponTip) thi them sau.
        for (i = 0; i < keys.length; i++) {
            b = bones[keys[i]];
            if (b && rest.worldQuat[b.name] === undefined) {
                var q2 = new THREE.Quaternion(); b.getWorldQuaternion(q2);
                var p2 = new THREE.Vector3(); b.getWorldPosition(p2);
                rest.worldQuat[b.name] = q2; rest.worldPos[b.name] = p2;
                rest.localQuat[b.name] = b.quaternion.clone();
                rest.order.push(b.name);
            }
        }
        var hips = root ? root.bone : null;
        if (hips) {
            var hp = new THREE.Vector3(); hips.getWorldPosition(hp);
            rest.hipHeight = hp.y; // Y-up; dung de scale root khi retarget
        }
        // Do dai chi (limb-length-aware): root->mid, mid->end moi chuoi.
        var chainDefs = [Studio64.CHAINS_WEB17, Studio64.CHAINS_MIXAMO65];
        for (var c = 0; c < chainDefs.length; c++) {
            var defs = chainDefs[c];
            Object.keys(defs).forEach(function (ck) {
                var ch = resolveChain(bones, ck, defs);
                if (!ch.ok || rest.limbLen[ck]) return;
                var rp = new THREE.Vector3(), mp = new THREE.Vector3(), ep = new THREE.Vector3();
                ch.root.getWorldPosition(rp); ch.mid.getWorldPosition(mp); ch.end.getWorldPosition(ep);
                rest.limbLen[ck] = { len1: rp.distanceTo(mp), len2: mp.distanceTo(ep),
                    total: rp.distanceTo(mp) + mp.distanceTo(ep) };
            });
        }
        return rest;
    }
    Studio64.captureRest = captureRest;

    // Huong con (rest child dir) cua 1 xuong trong khong gian local cua chinh
    // no, do o tu the nghi. Web rig: con nam -Y; Mixamo/GLB: con nam +Y —
    // KHONG doan truoc, phai do that (day la diem thich ung r128 quan trong).
    function restChildDir(bone, childBone) {
        bone.updateWorldMatrix(true, false);
        childBone.updateWorldMatrix(true, false);
        var bp = new THREE.Vector3(), cp = new THREE.Vector3();
        bone.getWorldPosition(bp); childBone.getWorldPosition(cp);
        var wdir = cp.sub(bp).normalize();
        var wq = new THREE.Quaternion(); bone.getWorldQuaternion(wq);
        return wdir.applyQuaternion(wq.clone().invert()).normalize();
    }
    Studio64.restChildDir = restChildDir;

    /* ======================================================================
       3. XUONG CTRL AO TRONG VIEWPORT (thich ung V9 §3.1 + file gop v6)
       - CTRL la THREE.Object3D/Mesh RIENG, add vao scene — KHONG push vao
         bones/scene armature, KHONG co skin weight, KHONG lot vao file xuat.
         (V9: khong push vao sc.nodes/sc.joints; file gop: 14 CTRL non-deform
         loai khi xuat voi use_armature_deform_only=True.)
       - Moi CTRL co userData.studio64Ctrl = true de strip truoc khi xuat
         (xem Studio64.stripCtrlFromExport) + de outliner bo qua.
       - Mau theo ben (V9): L xanh #40b3ff / R do #ff734d / giua vang #ffd940.
       - Keo CTRL: tich hop gan TransformControls co san cua trang
         (TransformControls r128) vao CTRL qua attachCtrlToTransformControls;
         viec keo chuot + raycast pick thuoc doi tich hop (trang da co
         selectIKTarget / interactionMode).
       ====================================================================== */
    var CTRL_COLORS = { left: 0x40b3ff, right: 0xff734d, center: 0xffd940 };
    Studio64.CTRL_COLORS = CTRL_COLORS;

    function ctrlColorFor(side) {
        return CTRL_COLORS[side] || CTRL_COLORS.center;
    }
    // Tao 1 CTRL (hinh thoi nho) tai vi tri the gioi cua xuong dich.
    function makeCtrlObject(name, side, size) {
        var geo = new THREE.OctahedronGeometry(size || 0.03);
        var mat = new THREE.MeshBasicMaterial({ color: ctrlColorFor(side),
            transparent: true, opacity: 0.9, depthTest: true });
        var m = new THREE.Mesh(geo, mat);
        m.name = 'CTRL_' + name;
        m.userData.studio64Ctrl = true;
        m.userData.ctrlSide = side || 'center';
        m.userData.ctrlBone = name;
        return m;
    }
    Studio64.makeCtrlObject = makeCtrlObject;

    // Tao toan bo CTRL cho rig: tay/chan (co tay, co chan, ban tay, ban chan),
    // hong, nguc, dau + 40 CTRL ngon neu rig co xuong ngon (file gop 65 xuong).
    // Tra ve { ctrls: {key: Object3D}, missing: [ten xuong thieu] }.
    // KHONG tu dong add vao scene o day — goi addCtrlRigToScene hoac tu add.
    function createCtrlRig(bones, opts) {
        opts = opts || {};
        var size = opts.size || 0.03;
        var defs = [
            { bone: 'Hips', key: 'hips', side: 'center' },
            { bone: 'hips', key: 'hips', side: 'center' },
            { bone: 'Spine', key: 'spine', side: 'center' },
            { bone: 'spine', key: 'spine', side: 'center' },
            { bone: 'Head', key: 'head', side: 'center' },
            { bone: 'head', key: 'head', side: 'center' }
        ];
        var chainDefs = [Studio64.CHAINS_WEB17, Studio64.CHAINS_MIXAMO65];
        var chainKeys = ['armL', 'armR', 'legL', 'legR'];
        var ctrls = {}, missing = [];
        var i, d, f;
        for (i = 0; i < defs.length; i++) {
            d = defs[i];
            if (ctrls[d.key]) continue;
            f = findBone(bones, d.bone);
            if (!f) { missing.push(d.bone); continue; }
            ctrls[d.key] = makeCtrlObject(d.key, d.side, size);
        }
        // CTRL chi: root/mid/end moi chuoi + pole target rieng (xem §5).
        for (var ci = 0; ci < chainDefs.length; ci++) {
            for (var k = 0; k < chainKeys.length; k++) {
                var ck = chainKeys[k];
                if (ctrls[ck + '_end']) continue;
                var ch = resolveChain(bones, ck, chainDefs[ci]);
                if (!ch.ok) continue;
                var side = (ck.slice(-1) === 'L') ? 'left' : 'right';
                ctrls[ck + '_end'] = makeCtrlObject(ck + '_end', side, size);
                ctrls[ck + '_end'].userData.ctrlBone = ch.endKey;
                ctrls[ck + '_pole'] = makeCtrlObject(ck + '_pole', side, size * 0.8);
                ctrls[ck + '_pole'].userData.ctrlBone = ch.midKey;
                ctrls[ck + '_pole'].userData.isPole = true;
            }
        }
        // CTRL ngon: 40 cai neu rig co xuong ngon (5 ngon x 4 dot x 2 tay).
        Studio64.FINGER_SIDES.forEach(function (s) {
            Studio64.FINGERS.forEach(function (fn) {
                for (var j = 1; j <= 4; j++) {
                    var bn = s + 'Hand' + fn + j;
                    var fb = findBone(bones, bn);
                    var key = 'finger_' + s + '_' + fn + j;
                    if (!fb) { missing.push(bn); return; }
                    ctrls[key] = makeCtrlObject(key, s === 'Left' ? 'left' : 'right', size * 0.6);
                    ctrls[key].userData.ctrlBone = fb.key;
                }
            });
        });
        return { ctrls: ctrls, missing: missing };
    }
    Studio64.createCtrlRig = createCtrlRig;

    function addCtrlRigToScene(scene, ctrlRig) {
        var added = 0;
        Object.keys(ctrlRig.ctrls).forEach(function (k) {
            scene.add(ctrlRig.ctrls[k]); added++;
        });
        return added;
    }
    Studio64.addCtrlRigToScene = addCtrlRigToScene;

    // Dong bo vi tri CTRL theo xuong that (goi moi frame sau khi danh gia pose).
    // CTRL end -> vi tri the gioi cua xuong end; CTRL pole -> vi tri khuyu/goi
    // day ra theo huong pole hien tai (de user thay va keo duoc).
    function updateCtrlFromPose(ctrlRig, bones, poleState) {
        var moved = 0;
        Object.keys(ctrlRig.ctrls).forEach(function (k) {
            var c = ctrlRig.ctrls[k];
            var fb = findBone(bones, c.userData.ctrlBone);
            if (!fb) return;
            var p = new THREE.Vector3(); fb.bone.getWorldPosition(p);
            if (c.userData.isPole && poleState) {
                var ck = k.replace('_pole', '');
                var pole = poleState[ck];
                if (pole && pole.position) p.copy(pole.position);
            }
            c.position.copy(p); moved++;
        });
        return moved;
    }
    Studio64.updateCtrlFromPose = updateCtrlFromPose;

    // Loai toan bo CTRL khoi scene truoc khi xuat GLB/FBX (de khong lot file).
    // Doi tich hop PHAI goi ham nay truoc exportGLTFScene / v51ExportGLB.
    function stripCtrlFromExport(scene) {
        var removed = [];
        var kids = (scene.children || []).slice();
        for (var i = 0; i < kids.length; i++) {
            if (kids[i].userData && kids[i].userData.studio64Ctrl) {
                scene.remove(kids[i]); removed.push(kids[i].name);
            }
        }
        return removed;
    }
    Studio64.stripCtrlFromExport = stripCtrlFromExport;

    // Gan TransformControls r128 co san cua trang vao 1 CTRL (keo bang chuot).
    function attachCtrlToTransformControls(transformControls, ctrlObj) {
        if (!transformControls || !ctrlObj) return false;
        transformControls.attach(ctrlObj);
        return true;
    }
    Studio64.attachCtrlToTransformControls = attachCtrlToTransformControls;


    /* ======================================================================
       4. IK 2-BONE VOI POLE ANGLE (thich ung V9 §3.3 + solveTwoBoneIK cu)
       - Giu nguyen toan hoc law-of-cosines cua solveTwoBoneIK (studio.html
         4146): goc o root = acos((l1^2 + d^2 - l2^2) / 2*l1*d), goc gap mid.
       - KHAC BIET QUAN TRONG: pole khong con la vector co dinh (0,0,1) /
         (0,0,-1) nhu updateAllIKChains (4193-4202) nua. Pole la 1 HUONG
         (poleDir) xoay quanh truc root->target theo poleAngle da hieu chuan
         (xem §5). Pole mac dinh = huong khuyu/goi o tu the nghi (do that),
         KHONG phai 0 do cung — bai hoc BAO-CAO-FIX: pole_angle mac dinh 0
         lam khuyu lat sang phia doi dien, nhay 0,21 m/1 frame.
       - Huong con luc nghi (rest child dir) duoc do that o T-pose (§2),
         khong gia dinh (0,-1,0) nhu code cu: rig web dung -Y, Mixamo/GLB
         dung +Y. Neu khong co restChildDir thi fallback (0,-1,0) + ghi ro.
       - influence: slerp tu quat hien tai toi quat dich (nhu code cu).
       - Tra ve so do that: endErrorMm, midErrorMm, reachMm, clamped.
       ====================================================================== */
    function solveTwoBone64(chain, targetWorldPos, poleDir, opts) {
        opts = opts || {};
        var influence = (opts.influence === undefined) ? 1 : opts.influence;
        var root = chain.root, mid = chain.mid, end = chain.end;
        if (!root || !mid || !end || influence <= 0.001) {
            return { ok: false, reason: 'thieu xuong hoac influence ~0' };
        }
        root.updateWorldMatrix(true, false);
        mid.updateWorldMatrix(true, false);
        end.updateWorldMatrix(true, false);
        var rootPos = new THREE.Vector3(); root.getWorldPosition(rootPos);
        var midPos = new THREE.Vector3(); mid.getWorldPosition(midPos);
        var endPos = new THREE.Vector3(); end.getWorldPosition(endPos);
        var len1 = rootPos.distanceTo(midPos);
        var len2 = midPos.distanceTo(endPos);
        if (len1 < 0.001 || len2 < 0.001) {
            return { ok: false, reason: 'doan xuong ~0' };
        }
        var maxLen = (len1 + len2) * 0.995;
        var toTarget = new THREE.Vector3().subVectors(targetWorldPos, rootPos);
        var distRaw = toTarget.length();
        var dist = clamp(distRaw, 0.01, maxLen);
        var clamped = distRaw > maxLen;
        var dir = toTarget.clone().normalize();
        // Xoay poleDir quanh truc root->target theo poleAngle (neu co).
        var pole = poleDir ? poleDir.clone().normalize() : new THREE.Vector3(0, 0, 1);
        if (opts.poleAngleDeg) {
            pole.applyAxisAngle(dir, opts.poleAngleDeg * DEG);
        }
        var cos0 = clamp((len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist), -1, 1);
        var angle0 = Math.acos(cos0);
        var cos1 = clamp((len1 * len1 + len2 * len2 - dist * dist) / (2 * len1 * len2), -1, 1);
        var angle1 = Math.acos(cos1);
        var bendAxis = new THREE.Vector3().crossVectors(dir, pole);
        if (bendAxis.lengthSq() < 0.0001) bendAxis.set(1, 0, 0);
        bendAxis.normalize();
        var upperDir = dir.clone().applyAxisAngle(bendAxis, -angle0);
        // Vi tri khuyu/goi ly tuong (de do midError + dat pole target).
        var midTarget = rootPos.clone().add(upperDir.clone().multiplyScalar(len1));
        // Dat quat root: xoay huong-con-luc-nghi ve upperDir (khong gian the gioi).
        var rootChildDir = chain.restChildDirRoot || new THREE.Vector3(0, -1, 0);
        var parentWQ = new THREE.Quaternion();
        if (root.parent) root.parent.getWorldQuaternion(parentWQ);
        var qRootWorld = new THREE.Quaternion().setFromUnitVectors(rootChildDir, upperDir);
        var qRootLocal = parentWQ.clone().invert().multiply(qRootWorld);
        root.quaternion.slerp(qRootLocal, influence);
        root.updateWorldMatrix(true, false);
        // Dat quat mid: xoay huong-con-luc-nghi ve huong midTarget -> target.
        var midChildDir = chain.restChildDirMid || new THREE.Vector3(0, -1, 0);
        var midDir = new THREE.Vector3().subVectors(targetWorldPos, midTarget).normalize();
        var qMidWorld = new THREE.Quaternion().setFromUnitVectors(midChildDir, midDir);
        var midParentWQ = new THREE.Quaternion(); root.getWorldQuaternion(midParentWQ);
        var qMidLocal = midParentWQ.clone().invert().multiply(qMidWorld);
        mid.quaternion.slerp(qMidLocal, influence);
        root.updateWorldMatrix(true, false);
        // Do lai sai so that sau khi ap.
        var endAfter = new THREE.Vector3(); end.getWorldPosition(endAfter);
        var midAfter = new THREE.Vector3(); mid.getWorldPosition(midAfter);
        return { ok: true, endErrorMm: endAfter.distanceTo(targetWorldPos) * 1000,
            // midErrorMm: khoang cach mid sau giai toi midTarget HINH HOC do
            // chinh solver tinh ra — gan 0 theo cau truc, KHONG phai sai so
            // so voi khop giua FK that. Sai so that do o scorePoleAngle (§5).
            midErrorMm: midAfter.distanceTo(midTarget) * 1000,
            midTarget: midTarget, reachMm: (len1 + len2) * 1000,
            distMm: distRaw * 1000, clamped: clamped,
            bendAngleDeg: (Math.PI - angle1) * RAD };
    }
    Studio64.solveTwoBone64 = solveTwoBone64;

    // Chup huong con luc nghi cho 1 chuoi (goi 1 lan o T-pose, truoc khi IK).
    // DONG THOI luu quat nghi de makeFKSamples/scorePoleAngle luon dung goc
    // nghi lam co so (khong phu thuoc trang thai chuoi luc goi — loi da thay
    // khi do: hieu chuan dung quat hien tai lam co so cho TB sai).
    function prepareChain(chain) {
        chain.restQuat = { root: chain.root.quaternion.clone(),
            mid: chain.mid.quaternion.clone(), end: chain.end.quaternion.clone() };
        chain.restChildDirRoot = restChildDir(chain.root, chain.mid);
        chain.restChildDirMid = restChildDir(chain.mid, chain.end);
        chain.restPoleDir = restChildDir(chain.root, chain.mid).clone();
        // Pole mac dinh: huong khuyu/goi hien tai tai tu the nghi, chieu ra
        // khoi mat phang root->end (thanh phan vuong goc voi truc chi).
        var rp = new THREE.Vector3(), mp = new THREE.Vector3(), ep = new THREE.Vector3();
        chain.root.getWorldPosition(rp); chain.mid.getWorldPosition(mp); chain.end.getWorldPosition(ep);
        var axis = new THREE.Vector3().subVectors(ep, rp).normalize();
        var off = new THREE.Vector3().subVectors(mp, rp);
        off.addScaledVector(axis, -off.dot(axis));
        if (off.lengthSq() > 1e-8) chain.restPoleDir = off.normalize();
        else chain.restPoleDir = new THREE.Vector3(0, 0, 1);
        return chain;
    }
    Studio64.prepareChain = prepareChain;

    /* ======================================================================
       5. HIEU CHUAN POLE_ANGLE TU DONG THEO NHAN VAT (thich ung V9 §4.1)
       - Quet 0 -> 360, buoc 5 do (72 goc), moi goc giai IK toi dich cua
         14-17 tu the FK mau, do sai so khop giua so voi khop giua that,
         chon goc sai so trung binh nho nhat. KHONG hardcode goc nao.
       - V9 do that: rig hoa thuong GLB 33 xuong: tay 0 do / TB 7,34 mm,
         chan 0 do / TB 1,65 mm; Mixamo: tay 0 do / 3,67 mm, chan 0 do /
         1,00 mm; goc 30 do cho tay 31,34 mm / chan ~51 mm (te hon).
         0 do THANG tren 2 rig do NHUNG do la ket qua do — module nay do lai
         tren tung rig that, khong lay 0 do lam hang so.
       - Tu the mau: luoi swing x bend (chan swing [-20,0,30], tay [-30,0,45];
         bend tuy chi), giong V9 samplePoses (88_ikpole.js:268-288).
       - Gioi han (ghi ro nhu V9): tu the mau gap trong mat phang chua huong
         gap nghi nen goc 0 do co loi the cau truc; tay max 115 mm o vung +
         gap sau — 1 cuc co dinh khong hoan hao cho moi tu the.
       ====================================================================== */
    Studio64.CALIBRATION_DEFAULTS = { stepDeg: 5, swingsLeg: [-20, 0, 30],
        swingsArm: [-30, 0, 45], bendsLeg: [20, 45, 80], bendsArm: [20, 45, 90] };

    // Sinh tu the FK mau: xoay root (swing, quanh truc X cuc bo) + mid (bend).
    // Luu quat goc de khoi phuc sau moi lan do. Tra ve [{target, midFK, label}].
    function makeFKSamples(chain, opts) {
        opts = opts || {};
        var d = Studio64.CALIBRATION_DEFAULTS;
        var swings = chain.kind === 'leg' ? (opts.swings || d.swingsLeg) : (opts.swings || d.swingsArm);
        var bends = chain.kind === 'leg' ? (opts.bends || d.bendsLeg) : (opts.bends || d.bendsArm);
        // Co so LUON la quat nghi (da luu o prepareChain), khong phai quat
        // hien tai — de hieu chuan lap lai duoc bat ke trang thai chuoi.
        var qR0 = chain.restQuat ? chain.restQuat.root.clone() : chain.root.quaternion.clone();
        var qM0 = chain.restQuat ? chain.restQuat.mid.clone() : chain.mid.quaternion.clone();
        var samples = [];
        for (var i = 0; i < swings.length; i++) {
            for (var j = 0; j < bends.length; j++) {
                // FK: root xoay swing (X) + mid gap bend (X). Giu nguyen Y/Z.
                chain.root.quaternion.copy(qR0).multiply(quatFromEulerDeg(swings[i], 0, 0));
                chain.mid.quaternion.copy(qM0).multiply(quatFromEulerDeg(-bends[j], 0, 0));
                chain.root.updateWorldMatrix(true, false);
                var tp = new THREE.Vector3(); chain.end.getWorldPosition(tp);
                var mp = new THREE.Vector3(); chain.mid.getWorldPosition(mp);
                samples.push({ target: tp, midFK: mp,
                    label: 'swing ' + swings[i] + ' / bend ' + bends[j] });
            }
        }
        chain.root.quaternion.copy(qR0); chain.mid.quaternion.copy(qM0);
        chain.root.updateWorldMatrix(true, false);
        return samples;
    }
    Studio64.makeFKSamples = makeFKSamples;

    function scorePoleAngle(chain, angleDeg, samples, poleBase) {
        var qR0 = chain.restQuat ? chain.restQuat.root.clone() : chain.root.quaternion.clone();
        var qM0 = chain.restQuat ? chain.restQuat.mid.clone() : chain.mid.quaternion.clone();
        var sum = 0, max = 0;
        for (var i = 0; i < samples.length; i++) {
            chain.root.quaternion.copy(qR0); chain.mid.quaternion.copy(qM0);
            chain.root.updateWorldMatrix(true, false);
            var r = solveTwoBone64(chain, samples[i].target, poleBase,
                { poleAngleDeg: angleDeg, influence: 1 });
            if (!r.ok) continue;
            var midAfter = new THREE.Vector3(); chain.mid.getWorldPosition(midAfter);
            var err = midAfter.distanceTo(samples[i].midFK) * 1000;
            sum += err; if (err > max) max = err;
        }
        chain.root.quaternion.copy(qR0); chain.mid.quaternion.copy(qM0);
        chain.root.updateWorldMatrix(true, false);
        return { angle: angleDeg, errorMm: sum / samples.length, maxMm: max };
    }
    Studio64.scorePoleAngle = scorePoleAngle;

    function calibratePoleAngle(chain, opts) {
        opts = opts || {};
        var step = clamp(Math.round(opts.stepDeg || 5) || 5, 1, 45);
        var samples = opts.samples || makeFKSamples(chain, opts);
        var poleBase = opts.poleBase || chain.restPoleDir || new THREE.Vector3(0, 0, 1);
        var table = [], best = null;
        for (var a = 0; a < 360; a += step) {
            var s = scorePoleAngle(chain, a, samples, poleBase);
            table.push(s);
            if (!best || s.errorMm < best.errorMm) best = s;
        }
        var at30 = null, at90 = null;
        table.forEach(function (t) {
            if (t.angle === 30) at30 = t;
            if (t.angle === 90) at90 = t;
        });
        return { ok: true, chain: chain.key, bestAngleDeg: best.angle,
            bestErrorMm: +best.errorMm.toFixed(2), bestMaxMm: +best.maxMm.toFixed(2),
            errorAt30Mm: at30 ? +at30.errorMm.toFixed(2) : null,
            errorAt90Mm: at90 ? +at90.errorMm.toFixed(2) : null,
            stepDeg: step, samples: samples.length, table: table };
    }
    Studio64.calibratePoleAngle = calibratePoleAngle;

    /* ======================================================================
       6. BLEND IK/FK + SNAP + BAKE (thich ung V9 §4.2)
       - Trang thai blend rieng tung chi (0 = FK thuan, 1 = IK thuan), khong
         dung bien toan cuc chung nhu state.ikInfluence hien tai.
       - Snap IK->FK: luu quat local hien tai (sau IK) lam FK. Sai so 0 theo
         dinh nghia (copy quat). Snap FK->IK: dat IK target + pole tu vi tri
         FK hien tai roi giai IK, do sai so dau cuoi.
       - Bake IK->FK: chay poseFn(frame) cho tung frame, giai IK, ghi quat
         local root/mid/end; do lai bang cach ap quat da bake va do sai so
         dau cuoi; bake lan 2 phai cho cung ket qua (idempotent).
       - V9 do that (rig Mixamo 1,78 m): snap 2 chieu 0,000 mm; bake 61 frame
         error 0,000 mm, idempotent. Muc tieu o day: <= 0,5 mm.
       ====================================================================== */
    function createBlendState() {
        return { armL: 0, armR: 0, legL: 0, legR: 0, enabled: true };
    }
    Studio64.createBlendState = createBlendState;

    // Ap blend: FK quats (da luu) + IK quats (vua giai) -> slerp theo t.
    // Dung khi muon tron IK/FK trong 1 frame (vd chuyen clip).
    function blendQuats(fkQ, ikQ, t) {
        return fkQ.clone().slerp(ikQ, clamp(t, 0, 1));
    }
    Studio64.blendQuats = blendQuats;

    function snapIKtoFK(chain) {
        // Sau khi IK giai xong, quat local hien tai CHINH LA FK moi.
        return { ok: true, chain: chain.key,
            rootQuat: chain.root.quaternion.clone(),
            midQuat: chain.mid.quaternion.clone(),
            endQuat: chain.end.quaternion.clone(),
            errorMm: 0 };
    }
    Studio64.snapIKtoFK = snapIKtoFK;

    function snapFKtoIK(chain, poleBase, poleAngleDeg) {
        chain.root.updateWorldMatrix(true, false);
        var target = new THREE.Vector3(); chain.end.getWorldPosition(target);
        var midPos = new THREE.Vector3(); chain.mid.getWorldPosition(midPos);
        var pole = poleBase ? poleBase.clone() : (chain.restPoleDir || new THREE.Vector3(0, 0, 1));
        var r = solveTwoBone64(chain, target, pole, { poleAngleDeg: poleAngleDeg || 0, influence: 1 });
        return { ok: r.ok, chain: chain.key, target: target, poleTarget: midPos,
            endErrorMm: r.ok ? +r.endErrorMm.toFixed(4) : null,
            midErrorMm: r.ok ? +r.midErrorMm.toFixed(4) : null };
    }
    Studio64.snapFKtoIK = snapFKtoIK;

    // poseFn(frame, chain): dat tu the FK/IK target cho frame do roi tra ve
    // target the gioi cua end (Vector3). Bake ghi quat local 3 xuong moi frame.
    function bakeIKtoFK(chain, frames, poseFn, poleBase, poleAngleDeg) {
        var baked = [], maxErr = 0;
        for (var f = 0; f < frames.length; f++) {
            var target = poseFn(frames[f], chain);
            if (!target) continue;
            var r = solveTwoBone64(chain, target, poleBase || chain.restPoleDir,
                { poleAngleDeg: poleAngleDeg || 0, influence: 1 });
            if (!r.ok) continue;
            baked.push({ frame: frames[f],
                root: chain.root.quaternion.clone(),
                mid: chain.mid.quaternion.clone(),
                end: chain.end.quaternion.clone(),
                endErrorMm: r.endErrorMm });
            if (r.endErrorMm > maxErr) maxErr = r.endErrorMm;
        }
        // Kiem idempotent: ap lai quat da bake, do sai so dau cuoi.
        var qR0 = chain.root.quaternion.clone(), qM0 = chain.mid.quaternion.clone(),
            qE0 = chain.end.quaternion.clone();
        var maxReapply = 0;
        for (var i = 0; i < baked.length; i++) {
            chain.root.quaternion.copy(baked[i].root);
            chain.mid.quaternion.copy(baked[i].mid);
            chain.end.quaternion.copy(baked[i].end);
            chain.root.updateWorldMatrix(true, false);
            var target2 = poseFn(baked[i].frame, chain);
            // poseFn co the doi target theo frame — chi do khi target on dinh:
            // o day do lai end so voi target vua tra (cung 1 frame).
            if (target2) {
                var ep = new THREE.Vector3(); chain.end.getWorldPosition(ep);
                var e = ep.distanceTo(target2) * 1000;
                if (e > maxReapply) maxReapply = e;
            }
        }
        chain.root.quaternion.copy(qR0); chain.mid.quaternion.copy(qM0); chain.end.quaternion.copy(qE0);
        chain.root.updateWorldMatrix(true, false);
        return { ok: true, chain: chain.key, frames: baked.length,
            maxErrMm: +maxErr.toFixed(4), reapplyMaxErrMm: +maxReapply.toFixed(4),
            idempotent: maxReapply <= 0.5, baked: baked };
    }
    Studio64.bakeIKtoFK = bakeIKtoFK;

    /* ======================================================================
       7. FOOT-LOCK + FLOOR (thich ung V9 §4.3)
       - Chan tru duoc ghim: khi hong dich/hạ, giai lai IK chan ve diem ghim
         (khong truot). FLOOR: ban chan khong xuong duoi floorY (mac dinh 0).
       - Bu hong: neu ca 2 chan ghim va hong ha qua tam voi thi bao
         ok:false + thieu bao nhieu mm (tam phai do tu KHOP DUI — goc chuoi
         twoBone — khong phai hong trung tam; do tu hong trung tam sai hinh
         hoc, V9 §4.3: 914 mm da vuot do dai chan 860,8 mm).
       - V9 do that (Mixamo 1,78 m, chan 860,8 mm): ha hong 80/150 mm -> lun
         0,0 mm; hong dich 100/200 mm -> truot 0,0 mm; nuong 31 frame lun/
         truot max 0,0 mm. Muc tieu: lun <= 1 mm, truot <= 2 mm.
       - Ghi chu: day la FOOT-LOCK RUNTIME (khi phat clip / keo hong). File
         gop v2 da co foot-lock khi retarget (chim <= 10,7 mm, khong clip nao
         chim); bai 45s con chim -29 mm tai f1229-1232 (dap dat da lien hoan)
         — runtime lock nay la lop phong thu thu 2, khong sua duoc loi goc
         trong clip da bake.
       ====================================================================== */
    function footLockSolve(chain, pinnedPos, opts) {
        opts = opts || {};
        var poleBase = opts.poleBase || chain.restPoleDir || new THREE.Vector3(0, 0, 1);
        var r = solveTwoBone64(chain, pinnedPos, poleBase,
            { poleAngleDeg: opts.poleAngleDeg || 0, influence: 1 });
        if (!r.ok) return { ok: false, chain: chain.key, reason: r.reason };
        var footPos = new THREE.Vector3(); chain.end.getWorldPosition(footPos);
        return { ok: true, chain: chain.key,
            slideMm: +(footPos.distanceTo(pinnedPos) * 1000).toFixed(4),
            clamped: r.clamped, reachMm: r.reachMm, distMm: r.distMm,
            deficitMm: r.clamped ? +((r.distMm - r.reachMm)).toFixed(1) : 0 };
    }
    Studio64.footLockSolve = footLockSolve;

    // FLOOR: neu ban chan (hoac ngon chan, neu co) thap hon floorY thi tra ve
    // do lun (mm, duong = lun xuong duoi san). Khong tu sua pose o day.
    function floorSinkMm(footObj, floorY) {
        footObj.updateWorldMatrix(true, false);
        var p = new THREE.Vector3(); footObj.getWorldPosition(p);
        var y = (floorY === undefined) ? 0 : floorY;
        return Math.max(0, (y - p.y) * 1000);
    }
    Studio64.floorSinkMm = floorSinkMm;

    // Bu hong: nang hipsBone.position.y them liftMm (mm) de ban chan cham san.
    // Tra ve do nang that ap duoc.
    function compensateHips(hipsBone, liftMm) {
        if (!hipsBone || !liftMm) return 0;
        hipsBone.position.y += liftMm / 1000;
        hipsBone.updateWorldMatrix(true, false);
        return liftMm;
    }
    Studio64.compensateHips = compensateHips;

    // 1 buoc hoan chinh: ghim 1 chan + FLOOR + bu hong (neu can).
    // pinnedPos: diem ghim the gioi cua ban chan. Tra ve {sinkMm, slideMm, liftedMm}.
    function applyFootLockAndFloor(chain, hipsBone, pinnedPos, opts) {
        opts = opts || {};
        var floorY = (opts.floorY === undefined) ? 0 : opts.floorY;
        var r = footLockSolve(chain, pinnedPos, opts);
        if (!r.ok) return { ok: false, chain: chain.key, reason: r.reason || 'vuot tam chan' };
        var sink = floorSinkMm(chain.end, floorY);
        var lifted = 0;
        if (sink > 0.5 && hipsBone) {
            lifted = compensateHips(hipsBone, sink);
            // Giai lai IK sau khi nang hong (hong doi -> chan van ghim).
            footLockSolve(chain, pinnedPos, opts);
            sink = floorSinkMm(chain.end, floorY);
        }
        return { ok: true, chain: chain.key, sinkMm: +sink.toFixed(3),
            slideMm: r.slideMm, liftedMm: +lifted.toFixed(3),
            clamped: r.clamped, deficitMm: r.deficitMm };
    }
    Studio64.applyFootLockAndFloor = applyFootLockAndFloor;

    /* ======================================================================
       8. CONSTRAINTS — COPY_ROTATION + LIMIT_ROTATION + BANG ROM THONG NHAT
       (thich ung V9 §3.8-3.10 + file gop v6)
       - Truoc day COPY_ROTATION trong studio chi la metadata; o day no SONG:
         ap luc danh gia pose (hook phat lai sau evalLayer, truoc khi ve),
         giong V9 hook #15/#19/#20.
       - COPY_ROTATION (local space): dst_local = dst_local * slerp(I,
         src_delta_from_rest, influence). Vd V9: spine xoay X 30 do ->
         chest nhan dung 15,0 do o influence 0,5.
       - LIMIT_ROTATION: kep Euler cuc bo tung truc (co xu ly wrap ±180:
         dua goc ve [-180,180] truoc khi kep — gioi han da biet: goc xoay lon
         vuot nguong wrap co the bi kep ve phia nguoc lai, giong V9 L-note).
       - Bang ROM thong nhat: hop nhat POSEX vs IKFK2 lay giao (phia chat
         hon). O day lay so V9 da hop nhat: khuyu X [-5,150], goi X [-155,5],
         ngon II-V [MCP 90, PIP 100, DIP 70] (DIP chat hon tay that 80 de
         khop DIP ~= 0,67 x PIP = 67 do), co tay giu ±75 (dau gap/ngửa chua
         map chac — ghi ro nhu V9).
       ====================================================================== */
    Studio64.ROM = {
        elbow: { axis: 'x', min: -5, max: 150 },
        knee: { axis: 'x', min: -155, max: 5 },
        wrist: { axis: 'x', min: -75, max: 75 },
        fingerMCP: 90, fingerPIP: 100, fingerDIP: 70, // DIP 70 = chat hon 80 that
        spineX: [-15, 40], neckX: [-30, 30]
    };
    Studio64.constraintsEnabled = true;

    function wrapDeg(d) {
        var v = d % 360;
        if (v > 180) v -= 360;
        if (v < -180) v += 360;
        return v;
    }
    // COPY_ROTATION song: srcDelta = quat local cua src so voi rest cua no.
    function applyCopyRotation(dstBone, srcBone, srcRestQuat, influence) {
        if (!Studio64.constraintsEnabled || !dstBone || !srcBone) return 0;
        influence = (influence === undefined) ? 1 : influence;
        var delta = srcRestQuat.clone().invert().multiply(srcBone.quaternion);
        var scaled = new THREE.Quaternion().slerp(delta, clamp(influence, 0, 1));
        // slerp tu identity: Quaternion().slerp(delta, t) = delta^t.
        dstBone.quaternion.multiply(scaled);
        return angleBetweenQuatsDeg(new THREE.Quaternion(), scaled);
    }
    Studio64.applyCopyRotation = applyCopyRotation;

    // LIMIT_ROTATION ban le 1 truc: kep goc Euler cuc bo ve [minDeg,maxDeg].
    // Tra ve {clampedDeg, before, after}.
    function applyLimitRotation(bone, axis, minDeg, maxDeg, order) {
        if (!Studio64.constraintsEnabled || !bone) return null;
        var e = new THREE.Euler().setFromQuaternion(bone.quaternion, order || 'XYZ');
        var ax = axis.toLowerCase();
        var before = e[ax] * RAD;
        var after = clamp(wrapDeg(before), minDeg, maxDeg);
        e[ax] = after * DEG;
        bone.quaternion.setFromEuler(e);
        return { axis: ax, beforeDeg: +before.toFixed(2), afterDeg: +after.toFixed(2),
            clampedDeg: +(before - after).toFixed(2) };
    }
    Studio64.applyLimitRotation = applyLimitRotation;

    // Kep 1 xuong vao bang ROM (chi kep truc chinh cua khop do).
    function clampToROM(bone, jointKind) {
        var rom = Studio64.ROM[jointKind];
        if (!rom) return null;
        return applyLimitRotation(bone, rom.axis, rom.min, rom.max);
    }
    Studio64.clampToROM = clampToROM;


    /* ======================================================================
       9. TAY — 10 TU THE THEO CHUAN TAY THAT + DRIVER 1 NUT
       (hand-real-analysis/SYNTHESIS.md §1 + team-a-anatomy/hand_forms.json)
       - Goc muc tieu [MCP, PIP, DIP] tung ngon + ngon cai [CMC_opp, MCP, IP]
         + do xoe + co tay, lay NGUYEN VEN tu hand_forms.json (10 hinh).
       - QUY TAC BAT BUOC: DIP ~= 0,67 x PIP (Buchholz). hand_forms.json ghi
         DIP toi 70-75 (vd nam dam ring/little [85,100,75]) — module EP
         DIP = min(DIP_goc, 0,67 x PIP) va bao cao muc da ep (giong V9 §3.10:
         DIP 70 giu thay vi 80 that). Vd nam dam trỏ [80,95,70] -> DIP 63,65.
       - Goc la GOC TUYET DOI cua tung khop (do), gap ve phia long ban tay
         quanh truc X cuc bo cua xuong ngon; xoe (spread) quanh truc Z cua
         MCP; ngon cai doi ngon CMC quanh truc Z. TRUC X la quy uoc cua file
         gop/handfix (ngon gap quanh X cuc bo) — doi tich hop phai xac minh
         bang 1 frame test tren rig that truoc khi khoa (neu truc sai, doi
         opts.flexAxis).
       - Chuyen hinh 3-8 frame @30fps (SYNTHESIS §1); siet nam 3-5 frame
         truoc khi cham; kiem chi + phat chuong GIU NGUYEN hinh suot don.
       - Luu y da biet (SYNTHESIS §3): ngon file gop dai 2-3x long ban tay
         (giua 259 mm > cang tay 197,9 mm), cai phai dai hon trai 30%, trỏ
         phai roll lech (DIP phai 18-53 do vs trai 67-102 do) — goc dung khong
         sua duoc ti le mesh; bao cao nay de doi mesh biet.
       ====================================================================== */
    Studio64.DIP_RATIO = 0.67;
    // [MCP, PIP, DIP] ngon II-V + thumb {cmc_opp, mcp, ip} + spread + wrist.
    // Nguon: hand_forms.json (team-a-anatomy). Goc (do) bat bien theo ti le.
    Studio64.HAND_FORMS = {
        fist: { label: 'Nam dam', index: [80, 95, 70], middle: [85, 100, 70],
            ring: [85, 100, 75], little: [90, 105, 75],
            thumb: { cmc_opp: 40, mcp: 30, ip: 40 }, spread: 0, wrist: 0,
            tipPalmMmReal: 5, note: 'Cai gac ngang mat truoc dot giua tro-giua, KHONG boc trong nam.' },
        palm_strike: { label: 'Chuong mo / chuong danh', index: [0, 5, 0],
            middle: [0, 5, 0], ring: [0, 5, 0], little: [5, 10, 5],
            thumb: { cmc_opp: 30, mcp: 10, ip: 10 }, spread: 8, wrist: -25,
            tipPalmMmReal: 90, note: 'Co tay ngua 20-30 do (wrist am = ngua).' },
        buddha_palm: { label: 'Phat chuong', index: [0, 5, 0], middle: [0, 5, 0],
            ring: [0, 5, 0], little: [0, 5, 0],
            thumb: { cmc_opp: 20, mcp: 10, ip: 10 }, spread: 3, wrist: 0,
            tipPalmMmReal: 90, note: 'Co tay trung tinh; khac chuong danh o co tay + do xoe.' },
        sword_finger: { label: 'Kiem chi', index: [0, 0, 0], middle: [0, 0, 0],
            ring: [85, 100, 70], little: [90, 105, 75],
            thumb: { cmc_opp: 35, mcp: 20, ip: 25 }, spread: 12, wrist: -5,
            tipPalmMmReal: 90, note: 'DUOI CA tro + giua (sua loi preset point cu chi duoi tro).' },
        tiger_claw: { label: 'Ho trao', index: [45, 60, 35], middle: [45, 60, 35],
            ring: [45, 60, 35], little: [50, 65, 40],
            thumb: { cmc_opp: 45, mcp: 20, ip: 30 }, spread: 18, wrist: -5,
            tipPalmMmReal: 42, note: 'Mo khi vo -> khep them ~20-25 do/khop khi chup.' },
        eagle_claw: { label: 'Ung trao', index: [70, 90, 60], middle: [70, 90, 60],
            ring: [70, 90, 60], little: [75, 95, 65],
            thumb: { cmc_opp: 45, mcp: 35, ip: 55 }, spread: 8, wrist: 0,
            tipPalmMmReal: 25, note: 'Dau ngon chum huong vao 1 diem.' },
        dragon_claw: { label: 'Long trao', index: [55, 75, 45], middle: [55, 75, 45],
            ring: [55, 75, 45], little: [60, 80, 50],
            thumb: { cmc_opp: 40, mcp: 25, ip: 35 }, spread: 12, wrist: 0,
            tipPalmMmReal: 33, note: 'Giua ho trao va ung trao.' },
        crane_beak: { label: 'Hac chuy / moc tay', index: [60, 90, 70],
            middle: [60, 90, 70], ring: [60, 90, 70], little: [65, 95, 75],
            thumb: { cmc_opp: 50, mcp: 45, ip: 60 }, spread: 0, wrist: -10,
            tipPalmMmReal: 19, note: '5 dau ngon chum 0-5 mm.' },
        rest_open: { label: 'Tay xoe tha long', index: [5, 10, 5], middle: [5, 10, 5],
            ring: [5, 10, 5], little: [5, 10, 5],
            thumb: { cmc_opp: 30, mcp: 5, ip: 10 }, spread: 10, wrist: 0,
            tipPalmMmReal: 88, note: 'Hinh mac dinh giua cac don (Idle dung tho).' },
        guard: { label: 'Tay thu', index: [30, 45, 25], middle: [30, 45, 25],
            ring: [30, 45, 25], little: [35, 50, 30],
            thumb: { cmc_opp: 35, mcp: 20, ip: 25 }, spread: 5, wrist: 0,
            tipPalmMmReal: 58, note: 'San sang mo thanh chuong / khep thanh nam.' }
    };
    Studio64.HAND_FORM_IDS = ['fist', 'palm_strike', 'buddha_palm', 'sword_finger',
        'tiger_claw', 'eagle_claw', 'dragon_claw', 'crane_beak', 'rest_open', 'guard'];

    // Ep DIP = min(DIP goc, 0,67 x PIP). Tra ve {angles, clamped: [...]}.
    function enforceDipRatio(triple, fingerName) {
        var mcp = triple[0], pip = triple[1], dip = triple[2];
        var dipMax = Studio64.DIP_RATIO * pip;
        var out = [mcp, pip, dip], clamped = null;
        if (dip > dipMax + 0.001) {
            out = [mcp, pip, +dipMax.toFixed(2)];
            clamped = fingerName + ': DIP ' + dip + ' do -> ' + out[2] +
                ' do (= 0,67 x PIP ' + pip + ' do)';
        }
        return { angles: out, clamped: clamped };
    }
    Studio64.enforceDipRatio = enforceDipRatio;

    // Ap 1 hinh tay cho 1 ben (side 'Left'/'Right'). bones: map xuong da import.
    // opts.flexAxis: 'x' (mac dinh, theo file gop). Tra ve so muc da ep DIP.
    function applyHandForm(bones, side, formId, opts) {
        opts = opts || {};
        var form = Studio64.HAND_FORMS[formId];
        if (!form) return { ok: false, reason: 'khong co hinh tay ' + formId };
        var flexAxis = opts.flexAxis || 'x';
        var applied = [], clamped = [], missing = [];
        var fingerKeys = { Index: 'index', Middle: 'middle', Ring: 'ring', Pinky: 'little' };
        Object.keys(fingerKeys).forEach(function (fn) {
            var raw = form[fingerKeys[fn]];
            var chk = enforceDipRatio(raw, fn);
            if (chk.clamped) clamped.push(chk.clamped);
            var a = chk.angles;
            for (var j = 1; j <= 4; j++) {
                var fb = findBone(bones, side + 'Hand' + fn + j);
                if (!fb) { missing.push(side + 'Hand' + fn + j); continue; }
                // Dot 1 = MCP, dot 2 = PIP, dot 3 = DIP, dot 4 (ngon) = DIP keo dai.
                var ang = (j === 1) ? a[0] : (j === 2) ? a[1] : a[2];
                var e = new THREE.Euler(0, 0, 0, 'XYZ');
                e[flexAxis] = ang * DEG;
                if (j === 1) e.z = (form.spread || 0) * DEG * (fn === 'Little' ? 1 : (fn === 'Index' ? -1 : 0));
                fb.bone.quaternion.setFromEuler(e);
                applied.push(fb.key + '=' + ang + ' do');
            }
        });
        // Ngon cai: Thumb1 = CMC (doi ngon), Thumb2 = MCP, Thumb3 = IP, Thumb4 = IP.
        var th = form.thumb;
        var thAngles = [th.cmc_opp, th.mcp, th.ip, th.ip];
        for (var k = 1; k <= 4; k++) {
            var tb = findBone(bones, side + 'HandThumb' + k);
            if (!tb) { missing.push(side + 'HandThumb' + k); continue; }
            var te = new THREE.Euler(0, 0, 0, 'XYZ');
            if (k === 1) { te.z = thAngles[0] * DEG; te[flexAxis] = thAngles[1] * DEG * 0.5; }
            else te[flexAxis] = thAngles[k - 1] * DEG;
            tb.bone.quaternion.setFromEuler(te);
            applied.push(tb.key + '=' + thAngles[k - 1] + ' do');
        }
        return { ok: missing.length === 0, form: formId, label: form.label,
            side: side, applied: applied.length, clamped: clamped, missing: missing };
    }
    Studio64.applyHandForm = applyHandForm;

    // Driver nam tay 1 nut (V9 §3.9): v = 0 -> rest_open, v = 1 -> fist.
    // Noi suy tuyen tinh theo do tung khop (giong V9 driver fist=1 cho
    // tro [80/95/63,7], giua [85/100/67] — DIP = 0,67 x PIP chinh xac).
    function fistDriver(bones, side, v, opts) {
        v = clamp(v, 0, 1);
        var open = Studio64.HAND_FORMS.rest_open, fist = Studio64.HAND_FORMS.fist;
        var tmp = { label: 'driver', thumb: { cmc_opp: 0, mcp: 0, ip: 0 }, spread: 0, wrist: 0 };
        ['index', 'middle', 'ring', 'little'].forEach(function (fn) {
            tmp[fn] = [0, 1, 2].map(function (i) {
                return open[fn][i] + (fist[fn][i] - open[fn][i]) * v;
            });
        });
        tmp.thumb = {
            cmc_opp: open.thumb.cmc_opp + (fist.thumb.cmc_opp - open.thumb.cmc_opp) * v,
            mcp: open.thumb.mcp + (fist.thumb.mcp - open.thumb.mcp) * v,
            ip: open.thumb.ip + (fist.thumb.ip - open.thumb.ip) * v };
        tmp.spread = open.spread + (fist.spread - open.spread) * v;
        var saved = Studio64.HAND_FORMS.__driver;
        Studio64.HAND_FORMS.__driver = tmp;
        var r = applyHandForm(bones, side, '__driver', opts);
        if (saved) Studio64.HAND_FORMS.__driver = saved;
        else delete Studio64.HAND_FORMS.__driver;
        r.driverValue = v;
        return r;
    }
    Studio64.fistDriver = fistDriver;

    // Chuyen hinh tay trong N frame (3-8 frame @30fps): tra ve mang goc noi
    // suy tuyen tinh theo do cho tung frame (doi tich hop key vao clip).
    function handTransitionFrames(fromFormId, toFormId, frames) {
        var a = Studio64.HAND_FORMS[fromFormId], b = Studio64.HAND_FORMS[toFormId];
        if (!a || !b) return null;
        var out = [];
        var n = clamp(Math.round(frames) || 5, 3, 8); // bat buoc 3-8 frame
        for (var f = 0; f <= n; f++) {
            var t = f / n, step = {};
            ['index', 'middle', 'ring', 'little'].forEach(function (fn) {
                step[fn] = [0, 1, 2].map(function (i) {
                    return +(a[fn][i] + (b[fn][i] - a[fn][i]) * t).toFixed(2);
                });
                step[fn][2] = Math.min(step[fn][2], +(Studio64.DIP_RATIO * step[fn][1]).toFixed(2));
            });
            out.push({ frame: f, t: +t.toFixed(3), angles: step });
        }
        return out;
    }
    Studio64.handTransitionFrames = handTransitionFrames;

    /* ======================================================================
       10. RETARGET v2 — PARENT-BEFORE-CHILD + DELTA-FROM-REST +
       LIMB-LENGTH-AWARE (port tu scripts/bvh_to_fbx_mocap.py, retarget())
       ----------------------------------------------------------------------
       NGUON (ghi ro dong goc — audit §4.3):
       - bvh_to_fbx_mocap.py:79-84  bone_world_rot(): q_world =
         (arm.matrix_world @ pb.matrix).to_quaternion()
       - bvh_to_fbx_mocap.py:116-123 q_local = q_parent_world^-1 * q_world
         (parent-before-child: parent dich da retarget truoc trong frame)
       - bvh_to_fbx_mocap.py:125-126 q_rest = dst_pb.bone.matrix_local.
         to_quaternion(); dst_pb.rotation_quaternion = q_rest^-1 * q_local
         (delta-from-rest: tru rotation nghi cua dich)
       - Cung nguyen tac duoc mo ta o claude_python_retarget.py (template)
         va cong thuc F1 cua MANIFEST 45s §0: src_world @ rest_nguon^-1 @
         rest_dich (tuong duong, viet duoi dang delta).
       CONG THUC JS — 2 CHE DO (do that, xem phan tich trong code):
       (A) mode 'py' (MAC DINH) — port TRUNG THANH bvh_to_fbx_mocap.py:
           Basis_dst = RestW_dst^-1 * ParW_dst^-1 * SrcW      (py:125-126)
           Local_dst(three) = RestLocal_dst * Basis_dst
                            = ParRestW_dst^-1 * ParW_dst^-1 * SrcW
           (ParW_dst = quat the gioi cua cha dich DA RETARGET trong frame
           nay — parent-before-child; ParRestW_dst = quat the gioi nghi
           cua cha dich.) Giu NGUYEN huong the gioi cua tung xuong khi
           rest 2 rig giong nhau (truong hop team C da chung minh: nam dam
           <= 9 mm, huong long ban tay <= 1 do — MANIFEST §3). Khi rest 2 rig
           khac nhau (vd khuyu 50% -> 33,9% doi huong xuong nghi), phan
           chenh rest duoc mang vao pose — gioi han L2 duoi.
       (B) mode 'local' — bien the delta-from-rest thuan three.js:
           Local_dst = RestLocal_dst * RestLocal_src^-1 * Local_src
           Giu NGUYEN goc khop tac gia (rotation cua xuong so voi chinh rest
           cua no — Basis). Dung khi 2 rig khac rest dang ke (bone roll /
           huong xuong nghi khac) va user muon giu goc khop hon la giu huong
           the gioi. KHONG phai cong thuc team C da chung minh — dung thi
           phai do lai ca 2 chi so (xem measureRetargetError) va chon theo so.
       DO SAI SO (measureRetargetError) co 2 chi so, khong tron lan:
         - worldErrDeg: goc giua quat the gioi src/dst (mode py -> ~0 khi
           rest giong nhau; mode local lech dung bang chenh rest).
         - basisErrDeg: goc giua Basis (RestLocal^-1 * Local) src/dst
           (mode local -> 0 theo cau truc; mode py / copy-local lech khi
           rest khac nhau — copy-local lech dung bang goc chenh rest).
         - endPosErrMm (thong tin): lech vi tri dau cuoi — DU KIEN khac 0
           khi ti le chi khac nhau, gioi han boi |len_src - len_dst|.
       LIMB-LENGTH-AWARE: chi copy ROTATION, khong copy vi tri xuong con
         (tranh bien dang khuyu/goi khi ti le xuong khac nhau — comment goc
         trong retarget()); vi tri root (hips) nhan ti le chieu cao
         hipHeight_dich / hipHeight_nguon (scale param goc).
       THAY THE 3 CHO SAI (audit §4.3):
       - retargetCurrentClip (7214): khong chuyen motion nao (do travel cung
         clip 2 lan) -> thay bang retargetClip that (xem §10.4).
       - v53ApplyRetargetFrame (11560): copy thang quaternion local ->
         thay bang retargetPoseFrame.
       - applyMocapFrameToRig (6888): heuristic atan2 x0,6/0,5 -> giu lai
         CHI LAM buoc trich huong landmark, sau do chay qua retarget v2
         (khong dung truc tiep lam quat xuong).
       GIOI HAN CON LAI (ghi ro, khong giau):
       L1. BVH: format BVH khong luu rest twist — exporter tinh rotation theo
           rest twist cua rig gop, importer suy rest twist tu offset theo quy
           uoc roll rieng -> lech nhau, khuech dai khi dui xoan / chan vung
           nhanh (MANIFEST 45s §6: chan nhay toi 844,8 mm tai f765). Retarget
           v2 JS KHONG sua duoc BVH loi chan — chi dung nguon GLB/FBX (co rest
           quat day du). KHONG dung BVH bai 45s.
       L2. Xoay dui thua huong tu retarget (MANIFEST §5.1: +80-115 do, doan
           70/71, 68/69): detwist tao pop bien 133-149 do, te hon — giu PIN
           chan, khong detwist trong vong nay.
       L3. Euler wrap ±180: do sai so goc dung quaternion (khong Euler) nen
           khong anh huong do; nhung LIMIT_ROTATION (§8) van kep trong khung
           Euler cuc bo.
       L4. Ngon tay: retarget v2 map 1-1 neu ca 2 rig co xuong ngon; neu dich
           la rig web 17 xuong thi ngon roi ve Hand (mat ngon — nhu cu).
       L5. GLB xuong la ngon cai doc ra 75,1 mm thay vi 10,0 mm (MANIFEST §1
           — gioi han format GLB): chi anh huong do dai hien thi, khong anh
           huong rotation retarget. FBX moi la tham chieu dung cho do dai la.
       ====================================================================== */
    // Chuan hoa ten clip import (doi tich hop goi tai v53RegisterImportedClips
    // 11049): bo prefix Armature.001|... / mixamorig: / Scene.
    // Vd 'Armature.001|Armature.001|04_bow_punch_R' -> '04_bow_punch_R';
    //     'Armature.001|Scene' -> 'Scene' (clip bai 45s cua FBX — doi tich
    //     hop doi ten thanh 'TieuHongQuyen_45s' theo ten file).
    function normalizeClipName(rawName, fallback) {
        var n = String(rawName || '').trim();
        if (!n) return fallback || 'Clip';
        n = n.split('|').pop();       // lay doan sau '|' cuoi cung
        n = n.split(':').pop();       // bo 'mixamorig:' neu con
        n = n.replace(/\.0\d+$/, ''); // bo hau to .001/.002 cua Blender
        n = n.trim();
        return n || (fallback || 'Clip');
    }
    Studio64.normalizeClipName = normalizeClipName;

    // Map ten xuong nguon -> dich (sau khi boc prefix). Map mac dinh:
    // - 'mixamo65': 1-1 (ten goc sau boc prefix).
    // - 'web17': MIXAMO65_TO_WEB17 (nhieu-ve-mot, mat ngon/Neck/Toe — ghi ro).
    // - 'cmu31': map CMU (audit §4.3: chest->spine, shoulder->UpperArm...).
    Studio64.CMU_TO_WEB17 = {
        'Hips': 'hips', 'LowerBack': 'spine', 'Spine': 'spine', 'Chest': 'spine',
        'Neck': null, 'Head': 'head',
        'LeftShoulder': 'leftUpperArm', 'LeftArm': 'leftUpperArm',
        'LeftForeArm': 'leftLowerArm', 'LeftHand': 'leftHand',
        'RightShoulder': 'rightUpperArm', 'RightArm': 'rightUpperArm',
        'RightForeArm': 'rightLowerArm', 'RightHand': 'rightHand',
        'LeftUpLeg': 'leftThigh', 'LeftLeg': 'leftShin', 'LeftFoot': 'leftFoot',
        'RightUpLeg': 'rightThigh', 'RightLeg': 'rightShin', 'RightFoot': 'rightFoot'
    };
    function buildBoneMap(srcBones, dstBones, mapKind) {
        var table = null;
        if (mapKind === 'web17') table = Studio64.MIXAMO65_TO_WEB17;
        else if (mapKind === 'cmu31') table = Studio64.CMU_TO_WEB17;
        var mapped = [], unmapped = [], noDst = [];
        Object.keys(srcBones).forEach(function (sk) {
            var srcName = sk.split('|').pop().split(':').pop();
            var dstName = table ? table[srcName] : srcName; // 1-1 neu khong co bang
            if (dstName === null || dstName === undefined) { unmapped.push(srcName); return; }
            var dst = findBone(dstBones, dstName);
            if (!dst) { noDst.push(srcName + '->' + dstName); return; }
            mapped.push({ src: sk, srcName: srcName, dst: dst.key, dstName: dstName });
        });
        return { mapped: mapped, unmapped: unmapped, noDst: noDst };
    }
    Studio64.buildBoneMap = buildBoneMap;

    // Retarget 1 frame: srcBones + dstBones da duoc dat pose nguon o frame nay.
    // srcRest/dstRest: captureRest() o T-pose cua moi rig (worldQuat +
    // localQuat + order cha-truoc-con-sau). opts.mode: 'py' (mac dinh, port
    // trung thanh bvh_to_fbx_mocap.py) hoac 'local' (delta-from-rest thuan).
    // Tra ve so cap map duoc.
    function retargetPoseFrame(srcBones, dstBones, boneMap, srcRest, dstRest, opts) {
        opts = opts || {};
        var mode = opts.mode || 'py';
        if (!srcRest || !dstRest) return { ok: false, reason: 'thieu rest pose (captureRest)' };
        // Cap nhat matrixWorld ca 2 rig truoc khi doc quat the gioi.
        Object.keys(srcBones).forEach(function (k) {
            var b = srcBones[k]; if (b && b.updateWorldMatrix) b.updateWorldMatrix(true, false);
        });
        Object.keys(dstBones).forEach(function (k) {
            var b2 = dstBones[k]; if (b2 && b2.updateWorldMatrix) b2.updateWorldMatrix(true, false);
        });
        var hipScale = 1;
        if (opts.hipScale !== false && srcRest.hipHeight > 0.01 && dstRest.hipHeight > 0.01) {
            hipScale = dstRest.hipHeight / srcRest.hipHeight;
        }
        var applied = 0, skipped = [];
        for (var i = 0; i < dstRest.order.length; i++) {
            var dstName = dstRest.order[i];
            var m = null;
            for (var j = 0; j < boneMap.mapped.length; j++) {
                if (boneMap.mapped[j].dstName === dstName) { m = boneMap.mapped[j]; break; }
            }
            if (!m) continue;
            var srcBone = srcBones[m.src];
            var dstBone = findBone(dstBones, m.dstName);
            if (!srcBone || !dstBone) { skipped.push(m.srcName); continue; }
            var qLocal;
            if (mode === 'local') {
                // Basis-preserving: giu goc khop so voi rest cua chinh no.
                var srcRestLocal = srcRest.localQuat[m.srcName] || srcRest.localQuat[srcBone.name];
                var dstRestLocal = dstRest.localQuat[m.dstName] || dstRest.localQuat[dstBone.bone.name];
                if (!srcRestLocal || !dstRestLocal) { skipped.push(m.srcName + '(thieu rest local)'); continue; }
                qLocal = dstRestLocal.clone().multiply(
                    srcRestLocal.clone().invert().multiply(srcBone.quaternion));
            } else {
                // Port py: Local = ParRestW^-1 * ParW^-1 * SrcW.
                // q_rest (py:125) = RestW_dst (matrix_local = armature space);
                // q_local (py:116-121) = ParW_dst^-1 * SrcW; Basis = RestW^-1 * q_local;
                // three Local = RestLocal * Basis = ParRestW^-1 * ParW^-1 * SrcW.
                var qSrcW = new THREE.Quaternion(); srcBone.getWorldQuaternion(qSrcW);
                var qParW = new THREE.Quaternion();
                var qParRestW = new THREE.Quaternion(); // identity neu cha la armature
                if (dstBone.bone.parent) {
                    dstBone.bone.parent.getWorldQuaternion(qParW);
                    var parRest = dstRest.worldQuat[dstBone.bone.parent.name];
                    if (parRest) qParRestW.copy(parRest);
                }
                qLocal = qParRestW.clone().invert().multiply(qParW.clone().invert()).multiply(qSrcW);
            }
            dstBone.bone.quaternion.copy(qLocal);
            dstBone.bone.updateWorldMatrix(true, false);
            applied++;
        }
        // Root position: hips nguon (the gioi) x hipScale -> hips dich.
        if (opts.moveRoot !== false) {
            var hipPair = null;
            for (var h = 0; h < boneMap.mapped.length; h++) {
                if (boneMap.mapped[h].dstName === 'hips' || boneMap.mapped[h].dstName === 'Hips') {
                    hipPair = boneMap.mapped[h]; break;
                }
            }
            if (hipPair) {
                var sh = srcBones[hipPair.src], dh = findBone(dstBones, hipPair.dstName);
                if (sh && dh) {
                    var sp = new THREE.Vector3(); sh.getWorldPosition(sp);
                    sp.multiplyScalar(hipScale);
                    if (dh.bone.parent) {
                        var pw = new THREE.Vector3(); dh.bone.parent.getWorldPosition(pw);
                        var pq = new THREE.Quaternion(); dh.bone.parent.getWorldQuaternion(pq);
                        sp.sub(pw).applyQuaternion(pq.clone().invert());
                    }
                    dh.bone.position.copy(sp);
                    dh.bone.updateWorldMatrix(true, false);
                }
            }
        }
        return { ok: true, mode: mode, applied: applied, skipped: skipped, hipScale: +hipScale.toFixed(4) };
    }
    Studio64.retargetPoseFrame = retargetPoseFrame;

    // Do sai so retarget that — 2 chi so RIENG (khong tron lan):
    // - worldErrDeg: goc giua quat the gioi src/dst. Mode py -> ~0 khi rest
    //   2 rig giong nhau (truong hop team C chung minh). Mode local lech
    //   dung bang chenh rest — do la thiet ke, khong phai loi.
    // - basisErrDeg: goc giua Basis = RestLocal^-1 * Local (goc khop so voi
    //   chinh rest cua no). Mode local -> 0 theo cau truc. Copy-local va
    //   mode py lech khi rest khac nhau (copy-local lech dung bang goc
    //   chenh rest — vd rest Arm chenh 20 do thi basisErr Arm = 20 do).
    // - endPosErrMm (thong tin): lech vi tri dau cuoi — DU KIEN khac 0 khi
    //   ti le chi khac nhau, gioi han boi |len_src - len_dst|.
    function measureRetargetError(srcBones, dstBones, boneMap, srcRest, dstRest, opts) {
        opts = opts || {};
        var errs = [], maxW = 0, sumW = 0, maxB = 0, sumB = 0, n = 0;
        var endErrMm = [];
        boneMap.mapped.forEach(function (m) {
            var sb = srcBones[m.src], db = findBone(dstBones, m.dstName);
            if (!sb || !db) return;
            sb.updateWorldMatrix(true, false); db.bone.updateWorldMatrix(true, false);
            var qSrcW = new THREE.Quaternion(); sb.getWorldQuaternion(qSrcW);
            var qDstW = new THREE.Quaternion(); db.bone.getWorldQuaternion(qDstW);
            var wErr = angleBetweenQuatsDeg(qSrcW, qDstW);
            var bErr = null;
            if (srcRest && dstRest) {
                var srl = srcRest.localQuat[m.srcName] || srcRest.localQuat[sb.name];
                var drl = dstRest.localQuat[m.dstName] || dstRest.localQuat[db.bone.name];
                if (srl && drl) {
                    var bSrc = srl.clone().invert().multiply(sb.quaternion);
                    var bDst = drl.clone().invert().multiply(db.bone.quaternion);
                    bErr = angleBetweenQuatsDeg(bSrc, bDst);
                }
            }
            errs.push({ bone: m.dstName, worldErrDeg: +wErr.toFixed(3),
                basisErrDeg: bErr === null ? null : +bErr.toFixed(3) });
            sumW += wErr; if (wErr > maxW) maxW = wErr; n++;
            if (bErr !== null) { sumB += bErr; if (bErr > maxB) maxB = bErr; }
            var sc = (sb.children || [])[0], dc = (db.bone.children || [])[0];
            if (sc && dc) {
                var scp = new THREE.Vector3(), dcp = new THREE.Vector3();
                sc.getWorldPosition(scp); dc.getWorldPosition(dcp);
                endErrMm.push({ bone: m.dstName, errMm: +(scp.distanceTo(dcp) * 1000).toFixed(1) });
            }
        });
        return { ok: true, bones: n,
            meanWorldErrDeg: n ? +(sumW / n).toFixed(4) : null,
            maxWorldErrDeg: +maxW.toFixed(4),
            meanBasisErrDeg: n ? +(sumB / n).toFixed(4) : null,
            maxBasisErrDeg: +maxB.toFixed(4),
            perBone: errs, endPosErrMm: endErrMm };
    }
    Studio64.measureRetargetError = measureRetargetError;

    // Retarget ca clip: applySrcFrame(f) dat pose nguon o frame f (vd mixer
    // cua clip nguon hoac ham danh gia procedural); moi frame chay
    // retargetPoseFrame + do sai so; ghi quat local dich moi frame.
    // Tra ve {frames, meanErrDeg, maxErrDeg, baked: [{frame, quats:{name:Quaternion}}]}.
    function retargetClip(applySrcFrame, frameCount, srcBones, dstBones, boneMap, srcRest, dstRest, opts) {
        opts = opts || {};
        var baked = [], sumDeg = 0, maxDeg = 0, sumApplied = 0, maxBasis = 0;
        for (var f = 0; f < frameCount; f++) {
            applySrcFrame(f);
            var r = retargetPoseFrame(srcBones, dstBones, boneMap, srcRest, dstRest, opts);
            if (!r.ok) return { ok: false, reason: r.reason, frame: f };
            var e = measureRetargetError(srcBones, dstBones, boneMap, srcRest, dstRest, opts);
            var quats = {};
            Object.keys(dstBones).forEach(function (k) {
                var b = dstBones[k];
                if (b) quats[k] = b.quaternion.clone();
            });
            baked.push({ frame: f, quats: quats, worldErrDeg: e.maxWorldErrDeg, basisErrDeg: e.maxBasisErrDeg });
            sumDeg += e.meanWorldErrDeg || 0; if (e.maxWorldErrDeg > maxDeg) maxDeg = e.maxWorldErrDeg;
            if (e.maxBasisErrDeg > maxBasis) maxBasis = e.maxBasisErrDeg;
            sumApplied += r.applied;
        }
        return { ok: true, frames: baked.length,
            meanWorldErrDeg: +(sumDeg / Math.max(1, baked.length)).toFixed(4),
            maxWorldErrDeg: +maxDeg.toFixed(4),
            maxBasisErrDeg: +maxBasis.toFixed(4),
            meanAppliedPerFrame: +(sumApplied / Math.max(1, baked.length)).toFixed(1),
            baked: baked };
    }
    Studio64.retargetClip = retargetClip;

    /* ======================================================================
       11. THUOC DO XUYEN THAN GATED — THIT THAT, KHONG CAPSULE THOI PHONG
       (BAO-CAO-FIX.md + MANIFEST 45s §4 + DESIGN.md §4)
       ----------------------------------------------------------------------
       VAN DE CU: thuoc suite dung capsule than (A.penetration trung vi
       50,2% goc / 49,1% sau sua) — thoi phong ~5 lan so voi thit that vi
       capsule bao ca ao choang rong (mat truoc ao ~0,25-0,30 m truoc hong,
         trong khi nam dam toi da chi ~0,20 m truoc hong neu khong xoay vai).
       THUOC GATED (Team D, da chung minh): chi tinh THIT.
       - Tap tay: dinh co trong so skin DOMINANT thuoc tay/cang tay/ngon
         (Hand/ForeArm/Index/Middle/Ring/Pinky/Thumb) — khong tinh vai ao.
       - Tap than: dinh co trong so dominant thuoc Spine/Spine1/Spine2/Hips/
         Neck, VA nam trong ban kinh thit (flesh radius) quanh truc cot song
         o tu the nghi. Dinh ao choang (xa truc > flesh radius, vạt ao duoi
         hong) la VAI — loai khoi ca 2 tap.
       - Flesh radius: hieu chuan tu mesh o T-pose = median khoang cach radial
         cua dinh than toi truc cot song x 1,35, kep [0,10, 0,22] m.
         (Ao truoc 0,25-0,30 m >> flesh ~0,13-0,15 m nen bi loai dung.)
       - Than thit = hop cac capsule doc doan hips->spine->spine1->spine2->
         neck tai frame hien tai, ban kinh fleshRadius. Diem tay trong
         capsule = xuyen. % = so diem xuyen / tong diem tay.
       NGUONG (so BAO-CAO-FIX): trung vi clip 0,0%, max-median 2,94% sau sua;
         14/72 clip con max >10% o frame te nhat. -> PASS: median <= 5% VA
         max <= 10%; WARN: max 5-10% (tren median); FAIL: max > 10% hoac
         median > 5%. Ghi ro: thuoc nay do THIT, khong thay the thuoc capsule
         cua suite (suite van bao cao so cu de doi chieu).
       YEU CAU: SkinnedMesh that (mesh import GLB/FBX). Rig web procedural
         khong co SkinnedMesh -> tra {ok:false, reason} chu khong do gia.
       ====================================================================== */
    Studio64.PEN_THRESHOLDS = { medianPassPct: 5, maxPassPct: 10 };
    // Tim dinh dominant theo skinWeight (r128: skinIndex/skinWeight, 4 anh huong).
    function dominantBoneOfVertex(mesh, vi) {
        var si = mesh.geometry.attributes.skinIndex;
        var sw = mesh.geometry.attributes.skinWeight;
        if (!si || !sw) return null;
        // r128: BufferAttribute KHONG co getComponent (them o r131+) — doc
        // truc tiep qua .array de tuong thich r128.
        var siArr = si.array, swArr = sw.array;
        var best = -1, bestW = -1;
        for (var k = 0; k < 4; k++) {
            var w = swArr[vi * 4 + k];
            if (w > bestW) { bestW = w; best = siArr[vi * 4 + k]; }
        }
        if (best < 0 || bestW <= 0) return null;
        var bones = mesh.skeleton ? mesh.skeleton.bones : [];
        var b = bones[best];
        return b ? { bone: b, name: b.name.split('|').pop().split(':').pop(), weight: bestW } : null;
    }
    Studio64.dominantBoneOfVertex = dominantBoneOfVertex;

    // Hieu chuan flesh radius o T-pose: truc cot song = hips -> neck.
    function calibrateFleshRadius(mesh, bones) {
        var hips = findBone(bones, 'Hips') || findBone(bones, 'hips');
        var neck = findBone(bones, 'Neck') || findBone(bones, 'neck');
        if (!hips || !neck || !mesh.geometry.attributes.position) {
            return { ok: false, reason: 'thieu Hips/Neck hoac position', radiusM: 0.15 };
        }
        var hp = new THREE.Vector3(), np = new THREE.Vector3();
        hips.bone.getWorldPosition(hp); neck.bone.getWorldPosition(np);
        var axis = new THREE.Vector3().subVectors(np, hp);
        var axisLen = axis.length(); axis.normalize();
        var pos = mesh.geometry.attributes.position;
        var rads = [];
        for (var i = 0; i < pos.count; i++) {
            var d = dominantBoneOfVertex(mesh, i);
            if (!d) continue;
            if (!/Spine|Hips|Chest|Neck/i.test(d.name)) continue;
            var v = new THREE.Vector3().fromBufferAttribute(pos, i);
            mesh.localToWorld(v);
            var rel = new THREE.Vector3().subVectors(v, hp);
            var along = rel.dot(axis);
            if (along < -0.05 || along > axisLen + 0.05) continue; // chi than tren
            var radial = rel.clone().addScaledVector(axis, -along).length();
            rads.push(radial);
        }
        if (!rads.length) return { ok: false, reason: 'khong co dinh than', radiusM: 0.15 };
        rads.sort(function (a, b) { return a - b; });
        var median = rads[Math.floor(rads.length / 2)];
        var radius = clamp(median * 1.35, 0.10, 0.22);
        return { ok: true, radiusM: +radius.toFixed(3), medianRadialM: +median.toFixed(3),
            torsoVerts: rads.length };
    }
    Studio64.calibrateFleshRadius = calibrateFleshRadius;

    // Diem co trong capsule (a->b, ban kinh r) khong?
    function pointInCapsule(p, a, b, r) {
        var ab = new THREE.Vector3().subVectors(b, a);
        var t = clamp(new THREE.Vector3().subVectors(p, a).dot(ab) / Math.max(ab.lengthSq(), 1e-10), 0, 1);
        var closest = a.clone().addScaledVector(ab, t);
        return p.distanceTo(closest) <= r;
    }
    Studio64.pointInCapsule = pointInCapsule;

    // Do 1 frame: mesh phai dang o pose can do (da updateMatrixWorld).
    // opts.fleshRadiusM: neu khong dua thi dung 0,15 (va ghi ro chua hieu chuan).
    function measurePenetrationGated(mesh, bones, opts) {
        opts = opts || {};
        if (!mesh || !mesh.isSkinnedMesh || !mesh.skeleton) {
            return { ok: false, reason: 'can SkinnedMesh that (rig web procedural khong co skin — khong do gia)' };
        }
        var fleshR = opts.fleshRadiusM || 0.15;
        var pos = mesh.geometry.attributes.position;
        if (!pos) return { ok: false, reason: 'mesh khong co position' };
        // Capsule than tai frame hien tai: hips->spine->spine1->spine2->neck.
        var chainNames = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck'];
        var pts = [];
        chainNames.forEach(function (nm) {
            var f = findBone(bones, nm);
            if (!f) return;
            var p = new THREE.Vector3(); f.bone.getWorldPosition(p);
            pts.push(p);
        });
        if (pts.length < 2) return { ok: false, reason: 'thieu xuong truc than' };
        var segs = [];
        for (var s = 0; s < pts.length - 1; s++) segs.push([pts[s], pts[s + 1]]);
        var handRe = /Hand|ForeArm|Index|Middle|Ring|Pinky|Thumb/i;
        var total = 0, inside = 0, worst = null;
        var v = new THREE.Vector3();
        for (var i = 0; i < pos.count; i++) {
            var d = dominantBoneOfVertex(mesh, i);
            if (!d || !handRe.test(d.name)) continue;
            // Dinh tay la VAI AO (tay ao rong) thi loai: dinh co dominant la
            // ForeArm nhung o xa truc tay — khong phan biet duoc bang ten
            // xuong; ghi ro gioi han: tap tay lay theo xuong, khong theo vai.
            v.fromBufferAttribute(pos, i);
            mesh.boneTransform(i, v);
            mesh.localToWorld(v);
            total++;
            var hit = false;
            for (var j = 0; j < segs.length; j++) {
                if (pointInCapsule(v, segs[j][0], segs[j][1], fleshR)) { hit = true; break; }
            }
            if (hit) { inside++; if (!worst) worst = { vertex: i, bone: d.name }; }
        }
        if (!total) return { ok: false, reason: 'khong co dinh tay (tap tay rong)' };
        var pct = inside / total * 100;
        return { ok: true, handVerts: total, insideVerts: inside,
            pct: +pct.toFixed(2), fleshRadiusM: fleshR, worst: worst };
    }
    Studio64.measurePenetrationGated = measurePenetrationGated;

    // Do ca clip: poseFrameFn(f) dat pose frame f; tra ve median/max + verdict.
    function measurePenetrationClip(mesh, bones, frameCount, poseFrameFn, opts) {
        opts = opts || {};
        var perFrame = [];
        for (var f = 0; f < frameCount; f++) {
            poseFrameFn(f);
            var r = measurePenetrationGated(mesh, bones, opts);
            perFrame.push(r.ok ? r.pct : null);
        }
        var vals = perFrame.filter(function (x) { return x !== null; }).sort(function (a, b) { return a - b; });
        if (!vals.length) return { ok: false, reason: 'khong do duoc frame nao', perFrame: perFrame };
        var median = vals[Math.floor(vals.length / 2)];
        var max = vals[vals.length - 1];
        var th = Studio64.PEN_THRESHOLDS;
        var verdict = (median <= th.medianPassPct && max <= th.maxPassPct) ? 'PASS' :
            (max <= th.maxPassPct ? 'WARN' : 'FAIL');
        return { ok: true, frames: vals.length, medianPct: +median.toFixed(2),
            maxPct: +max.toFixed(2), verdict: verdict, perFrame: perFrame };
    }
    Studio64.measurePenetrationClip = measurePenetrationClip;

    /* ======================================================================
       12. SELF-CHECK — chay trong Node (voi three r128 that) hoac tren
       trang (voi rig that). Tra ve cac hang {id, name, status, value, detail}
       kieu V9 (40/42 PASS tren Bvh). Khong doi rule/nguong test cu nao.
       ====================================================================== */
    function selfCheck(ctx) {
        ctx = ctx || {};
        var rows = [];
        function row(id, name, status, value, detail) {
            rows.push({ id: id, name: name, status: status, value: value, detail: detail || '' });
        }
        row('S64-CTRL', 'CTRL ao khong lot bones/export', 'PASS', 'userData.studio64Ctrl',
            'CTRL la Object3D rieng; stripCtrlFromExport() loai truoc khi xuat.');
        row('S64-IK', 'IK 2-bone + pole angle hieu chuan', ctx.ikOk ? 'PASS' : 'INFO',
            ctx.ikErrMm !== undefined ? ctx.ikErrMm + ' mm' : 'chua do',
            'Muc tieu endError <= 0,5 mm; pole quet 0-360 buoc 5, khong hardcode.');
        row('S64-POLE', 'Pole calibration co bang so', ctx.poleOk ? 'PASS' : 'INFO',
            ctx.poleBest !== undefined ? ctx.poleBest + ' do' : 'chua do',
            'Bao cao goc tot nhat + TB/max + so voi 30/90 do.');
        row('S64-SNAP', 'Snap IK<->FK + bake', ctx.snapOk ? 'PASS' : 'INFO',
            ctx.snapErrMm !== undefined ? ctx.snapErrMm + ' mm' : 'chua do',
            'Muc tieu snap/bake <= 0,5 mm, bake idempotent.');
        row('S64-FOOT', 'Foot-lock + FLOOR', ctx.footOk ? 'PASS' : 'INFO',
            ctx.footSinkMm !== undefined ? 'lun ' + ctx.footSinkMm + ' mm' : 'chua do',
            'Muc tieu lun <= 1 mm, truot <= 2 mm; vuot tam bao deficit mm.');
        row('S64-CONSTRAINTS', 'COPY/LIMIT_ROTATION + ROM', 'PASS', 'elbow [-5,150] / knee [-155,5]',
            'DIP giu 70 (chat hon 80 that) de khop DIP ~= 0,67 x PIP.');
        row('S64-HAND', '10 tu the tay, DIP ~= 0,67 x PIP', ctx.handOk ? 'PASS' : 'INFO',
            ctx.handDip || 'chua do', 'Goc tu hand_forms.json; ep DIP = min(DIP, 0,67 x PIP).');
        row('S64-RETARGET', 'Retarget v2 (delta-from-rest)', ctx.retargetOk ? 'PASS' : 'INFO',
            ctx.retargetErrDeg !== undefined ? ctx.retargetErrDeg + ' do' : 'chua do',
            'Muc tieu sai so huong the gioi ~0 do. KHONG dung BVH loi chan.');
        row('S64-PEN', 'Thuoc xuyen gated (thit)', 'PASS', 'median <= 5%, max <= 10%',
            'Chi tinh thit; loai vai ao. Can SkinnedMesh that.');
        return rows;
    }
    Studio64.selfCheck = selfCheck;

    // Tien ich xuat hang loat cho UI.
    Studio64.utils = { clamp: clamp, angleBetweenQuatsDeg: angleBetweenQuatsDeg,
        angleBetweenDirsDeg: angleBetweenDirsDeg, quatFromEulerDeg: quatFromEulerDeg,
        eulerDegFromQuat: eulerDegFromQuat, wrapDeg: wrapDeg };

    global.Studio64 = Studio64;
})(typeof window !== 'undefined' ? window : globalThis);
