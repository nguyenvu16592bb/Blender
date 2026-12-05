# SPEC TÍCH HỢP — studio64-control.js + 45s/72 clip vào studio.html

Đội tích hợp đọc file này và làm theo từng mục, theo đúng thứ tự. Mỗi mục có:
vị trí (số dòng đo trên `studio.html` bản audit 2026-12-05: 1.066.346 B /
12.955 dòng), đoạn old text (copy y nguyên), new text, và cách kiểm.
**KHÔNG sửa `studio64-control.js`** (file module đã đóng, đã đo bằng Node).
**KHÔNG đẩy GitHub.** Chỉ sửa `studio.html` (bản copy trong
`~/workspace/Blender-studio64/`).

Tài liệu gốc: `../AUDIT-STUDIO64.md` (§4/§5/§6), `../studio64-control.js`
(đọc header + §1–§12), `../motion64/README-45S-72.md`.

## 0. NGUYÊN TẮC TÍCH HỢP (đọc trước khi chạm code)

1. **Module nạp SAU block JS chính** (mục 1) — vì `bones`/`state`/`scene` là
   `let`/`const` ở đầu block chính (dòng 3188–3236), module chỉ được chạm
   chúng lúc CHẠY (qua tham số), không chạm lúc nạp.
2. **Không đổi chữ ký hàm cũ, không đổi rule/ngưỡng test cũ.** Chỉ thay thân
   3 hàm retarget sai + thêm panel/hook mới. Hàm cũ giữ tên để nút cũ còn chạy.
3. **Mọi số đo phải hiện bằng số** (góc pole, sai số snap/bake mm, lún/trượt
   mm, worldErr/basisErr độ) — không toast "verified" giả (audit §3.2 đã có
   1 toast giả ở ARP, không lặp lại).
4. **Không copy code Bvh V10** (vòng sửa lỗi test-target của Bvh vẫn đang
   chạy). Chỉ dùng `studio64-control.js` đã giao.
5. **Không dùng BVH bài 45s, không đưa bài 45s/72 clip vào đường procedural**
   (xem README-45S-72 §0/§2).

## 1. NẠP MODULE — sau `</script>` của block JS chính, trước `</body>`

Vị trí: cuối file, dòng ~12952–12953. Old text (y nguyên):

```html
    </script>
</body>
```

New text:

```html
    </script>
    <!-- studio64-control v1.0: control rig + retarget v2 + thuoc gated (three r128).
         NAP SAU block JS chinh de bien let/const cua trang (bones/state/scene)
         da ton tai; module khong doc bien trang luc nap. -->
    <script src="studio64-control.js"></script>
</body>
```

Kiểm: mở trang, console `typeof Studio64` → `"object"`,
`Studio64.version` → `"studio64-control v1.0 (2026-12-05)"`,
`Studio64.threeRevision` → `"128"`. Nếu `Studio64.loaded === false` thì
three r128 chưa nạp — dừng, không làm tiếp.

## 2. KHỞI TẠO STATE — khai báo + init trong `window.onload`

### 2a. Khai báo state (đặt cạnh `const bones = {}` dòng 3234)

Old text (dòng 3234–3236):

```js
        const bones = {};           // Active armature bones map
```

New text (thêm ngay sau dòng đó):

```js
        const bones = {};           // Active armature bones map
        // studio64: state control rig (xem studio64-control.js §2-§7).
        // Luu rest pose + chain da prepare + CTRL + pole da hieu chuan.
        let studio64State = null;   // { rest, chains, ctrlRig, poleCal, blend, footLock }
```

### 2b. Init sau `buildRiggedCharacter('hero')` trong `window.onload` (~3264)

Old text (dòng ~3260–3266, kiểm lại tên hàm khi sửa):

```js
        buildRiggedCharacter('hero') (3478) → 17 xương + 4 IK target (3608)
```

New text — thêm sau lệnh gọi `buildRiggedCharacter(...)` trong `window.onload`:

```js
        // studio64 init (rig web 17 xuong): chup rest o T-pose TRUOC khi phat clip.
        // Luu y: file luu o POSE — phai clear pose ve T-pose truoc khi captureRest
        // (xem studio64-control.js §2; audit tangnhan1).
        studio64State = {
            rest: Studio64.captureRest(bones, 'hips'),
            chains: {},
            ctrlRig: null,
            poleCal: {},
            blend: Studio64.createBlendState(),
            footLock: { legL: null, legR: null, enabled: true }
        };
        ['armL', 'armR', 'legL', 'legR'].forEach(function (ck) {
            var ch = Studio64.resolveChain(bones, ck, Studio64.CHAINS_WEB17);
            if (ch.ok) { Studio64.prepareChain(ch); studio64State.chains[ck] = ch; }
        });
        studio64State.ctrlRig = Studio64.createCtrlRig(bones, { size: 0.03 });
        Studio64.addCtrlRigToScene(scene, studio64State.ctrlRig);
```

Kiểm: `Object.keys(studio64State.chains)` → 4 chuỗi; `studio64State.rest.hipHeight`
≈ 0,92 (rig web hero); CTRL xuất hiện trong viewport (màu L xanh / R đỏ /
giữa vàng); `Studio64.stripCtrlFromExport(scene)` phải loại hết CTRL (mục 8).

### 2c. Init lại khi import model GLB/FBX (trong `onLoaded` của `loadExternal3DFile`, ~3696)

Sau khi `importedRoot` đã gán xong và `detectedBones` đếm xong, thêm:

```js
        // studio64: rest + chain cho rig IMPORT (65 xuong Mixamo hoac 34 xuong).
        // Dung CHAINS_MIXAMO65; neu resolve that bai thi dung CHAINS_WEB17.
        (function () {
            var impBones = {};
            importedRoot.traverse(function (o) { if (o.isBone) impBones[o.name] = o; });
            var rest = Studio64.captureRest(impBones, 'Hips');
            var chains = {};
            ['armL', 'armR', 'legL', 'legR'].forEach(function (ck) {
                var ch = Studio64.resolveChain(impBones, ck, Studio64.CHAINS_MIXAMO65);
                if (!ch.ok) ch = Studio64.resolveChain(impBones, ck, Studio64.CHAINS_WEB17);
                if (ch.ok) { Studio64.prepareChain(ch); chains[ck] = ch; }
            });
            studio64State.imported = { bones: impBones, rest: rest, chains: chains };
        })();
```

Kiểm: nạp `TieuHongQuyen_45s.glb` → `studio64State.imported.chains` đủ 4 chuỗi,
`rest.hipHeight` ≈ 0,66 m (hip rest file gộp 660,6 mm — MANIFEST §0).

## 3. THAY 3 HÀM RETARGET SAI — bắt buộc, làm đúng thứ tự

### 3a. `v53ApplyRetargetFrame` (dòng 11560–11566) — SAI: copy thẳng quaternion local

Old text (y nguyên):

```js
        function v53ApplyRetargetFrame(frame) {
            if (!v53RetargetMap || !v53RetargetMap.length) return;
            applyMocapFrameToRig(frame);
            v53RetargetMap.forEach(m => {
                const wb = bones[m.web];
                if (wb) m.imp.quaternion.copy(wb.quaternion);
            });
        }
```

New text:

```js
        function v53ApplyRetargetFrame(frame) {
            if (!v53RetargetMap || !v53RetargetMap.length) return;
            // 1) Mocap landmark -> pose rig web (chi la buoc trich huong,
            //    he so 0.6/0.5 trong applyMocapFrameToRig la heuristic — xem §3c).
            applyMocapFrameToRig(frame);
            // 2) Retarget v2 (studio64-control.js §10, port bvh_to_fbx_mocap.py
            //    retarget() dong 86-126): parent-before-child + delta-from-rest,
            //    chi copy ROTATION (limb-length-aware), hips nhan ti le chieu cao.
            //    KHONG copy thang quaternion local nhu code cu.
            if (!studio64State || !studio64State.imported) return;
            var srcBones = bones; // rig web da pose boi mocap
            var dstBones = studio64State.imported.bones;
            // Map lay tu v53RetargetMap (da co {imp, web, name} — dung chieu
            // web->import; KHONG dung Studio64.buildBoneMap(..., 'web17') o day
            // vi bang MIXAMO65_TO_WEB17 co chieu nguoc (Mixamo->web).
            var boneMap = { mapped: v53RetargetMap.map(function (mm) {
                return { src: mm.web, srcName: mm.web, dst: mm.imp.name, dstName: mm.imp.name };
            }) };
            var r = Studio64.retargetPoseFrame(srcBones, dstBones, boneMap,
                studio64State.rest, studio64State.imported.rest,
                { mode: 'py', moveRoot: true });
            var rep = document.getElementById('v53-retarget-report');
            if (rep && r.ok) {
                var e = Studio64.measureRetargetError(srcBones, dstBones, boneMap,
                    studio64State.rest, studio64State.imported.rest);
                rep.innerHTML += '<br>Retarget v2 (mode py): ap ' + r.applied +
                    ' cap · worldErr max ' + e.maxWorldErrDeg + '° · basisErr max ' +
                    e.maxBasisErrDeg + '° · hipScale ' + r.hipScale;
            }
        }
```

Lưu ý cho đội tích hợp: `buildBoneMap(srcBones, dstBones, 'web17')` map theo
tên MIXAMO65→WEB17 — ở đây chiều map cần là web→import (ngược bảng). Nếu
`boneMap.mapped` rỗng thì đảo chiều: build map thủ công từ
`v53RetargetMap` (đã có `{imp, web, name}`) thành
`{mapped:[{src: webKey, srcName, dst: imp.name, dstName}]}` và truyền vào
`retargetPoseFrame`. **Kiểm bằng số**: sau khi áp, `maxWorldErrDeg` phải ≤ 1°
khi rest 2 rig gần nhau (trường hợp team C chứng minh: nắm đấm ≤ 9 mm,
hướng lòng bàn tay ≤ 1°); nếu > 5° thì dừng và báo lại (không giấu).

### 3b. `retargetCurrentClip` (dòng 7214–7245) — SAI: không chuyển motion nào (đo travel cùng clip 2 lần)

Old text (đầu hàm, y nguyên — toàn hàm xem audit §4.3):

```js
        function retargetCurrentClip() {
            const src = document.getElementById('retarget-source').value;
            const m = RETARGET_MAPS[src];
            const report = document.getElementById('retarget-report');
            if (!m) return;
            const mapped = m.map.filter(pair => bones[pair[1]]);
            // Travel TRUOC retarget (clip goc dang phat)
            const beforeWL = v5SampleBoneTravel('leftHand', state.endFrame);
            ...
            // Retarget that o day: map rotation theo ten — vi clip procedural
            // da chay truc tiep tren rig dich, phep retarget la xac nhan lai
            // tung cap map va do lai travel SAU khi ap dung (phai bang truoc
            // neu map dung; lech lon = map sai huong).
            const afterWL = v5SampleBoneTravel('leftHand', state.endFrame);
```

New text — thay TOÀN BỘ thân hàm (giữ tên hàm + nút gọi + `#retarget-report`):

```js
        function retargetCurrentClip() {
            const src = document.getElementById('retarget-source').value;
            const m = RETARGET_MAPS[src];
            const report = document.getElementById('retarget-report');
            if (!m || !studio64State || !studio64State.imported) {
                if (report) report.innerText = 'Can import model GLB/FBX co xuong truoc (de co rig dich).';
                return;
            }
            // Retarget THAT clip dang phat (procedural hoac import) sang rig import,
            // frame by frame, bang Studio64.retargetClip (mode py mac dinh).
            // Src pose moi frame: evaluateAnimationAtFrame / evaluateV5ClipAtFrame
            // (procedural) hoac mixer (clip import) — lay pose hien tai cua rig web.
            // Map web->import: dao bang MIXAMO65_TO_WEB17 (Mixamo->web) roi tim
            // xuong import theo ten bang Studio64.findBone (chiu prefix).
            // KHONG dung buildBoneMap(..., 'web17') vi bang do co chieu nguoc.
            var boneMap = { mapped: [], unmapped: [] };
            Object.keys(Studio64.MIXAMO65_TO_WEB17).forEach(function (mixName) {
                var webKey = Studio64.MIXAMO65_TO_WEB17[mixName];
                if (!webKey || !bones[webKey]) return;
                var dst = Studio64.findBone(studio64State.imported.bones, mixName);
                if (dst) boneMap.mapped.push({ src: webKey, srcName: webKey, dst: dst.key, dstName: mixName });
                else boneMap.unmapped.push(mixName);
            });
            var frames = [];
            for (var f = 0; f <= state.endFrame; f++) frames.push(f);
            var res = Studio64.retargetClip(function (f) {
                state.currentFrame = f;
                if (state.activePreset && state.activePreset.indexOf('embedded_') === 0) {
                    if (importedMixer && activeImportedAction) {
                        activeImportedAction.time = f / state.fps; importedMixer.update(0);
                    }
                } else {
                    evaluateAnimationAtFrame(f);
                }
                updateAllIKChains();
            }, frames.length, bones, studio64State.imported.bones, boneMap,
                studio64State.rest, studio64State.imported.rest,
                { mode: 'py', moveRoot: true });
            // Do travel TREN RIG DICH (khong do lai cung clip nhu code cu).
            var travel = Studio64.measureRetargetError(bones, studio64State.imported.bones,
                boneMap, studio64State.rest, studio64State.imported.rest);
            var dead = (travel.endPosErrMm || []).filter(function (x) { return x.errMm < 50; }).length;
            report.innerHTML = 'Source: <b class="text-white">' + m.label + '</b><br>' +
                'Retarget v2 (mode py): ' + (res.ok ? res.frames : 0) + ' frame · ' +
                'worldErr max ' + (res.ok ? res.maxWorldErrDeg : '?') + '° · basisErr max ' +
                (res.ok ? res.maxBasisErrDeg : '?') + '°<br>' +
                'Xuong map duoc: <b class="text-emerald-300">' + boneMap.mapped.length +
                '</b> cap · unmapped: ' + boneMap.unmapped.join(', ') +
                (dead ? '<br><span class="text-amber-400">CANH BAO limb-dead: ' + dead +
                ' xuong dich it di chuyen (endPosErr &lt; 50 mm).</span>' : '');
            showToast(res.ok ? 'Retarget xong: ' + res.frames + ' frame' : 'Retarget loi: ' + (res.reason || ''));
        }
```

Kiểm: chọn source `mixamo`, phát clip `walk` (procedural), bấm nút → report
hiện worldErr/basisErr bằng số; worldErr phải ≤ 1° khi rest gần nhau.
**Không được** giữ lại 2 lần đo `v5SampleBoneTravel` trên cùng clip (đó là
lỗi gốc của hàm này).

### 3c. `applyMocapFrameToRig` (dòng 6888–6923) — SAI: heuristic atan2 ×0,6/0,5

Old text (2 dòng heuristic, y nguyên):

```js
                // Xoay xuong theo huong doan xuong: yaw quanh Y + pitch quanh X
                b.rotation.set(Math.atan2(-d[2], Math.abs(d[1]) + 0.001) * 0.6, Math.atan2(d[0], Math.abs(d[1]) + 0.001), 0);
                // Giu lai do mo theo phuong thang dung de tranh lat xuong
                b.rotation.x = Math.atan2(d[2], -d[1] + 0.001) * 0.5;
```

New text: **GIỮ NGUYÊN 2 dòng** (không đổi hệ số — đổi sẽ phá pose hiện tại),
nhưng thêm comment cảnh báo ngay trên hàm + sau hàm:

```js
        // CANH BAO (studio64): ham nay CHI trich huong landmark MediaPipe
        // thanh pose rig web — he so 0.6/0.5 la heuristic, KHONG phai retarget.
        // Pose ket qua PHAI chay qua Studio64.retargetPoseFrame (muc 3a) truoc
        // khi ap len model import; khong dung truc tiep lam quat xuong dich.
        // MediaPipe KHONG co ngon tay — tay mocap luon la procedural-overlay.
        function applyMocapFrameToRig(frame) {
```

Kiểm: mocap video vẫn phát như cũ trên rig web; khi có model import thì
`v53ApplyRetargetFrame` (mục 3a) chạy thêm bước retarget v2.

### 3d. `v53MapImportedBoneName` (dòng 11540–11558) — sửa nhánh `neck`/`toe`/`finger`

Old text (3 nhánh sai, y nguyên):

```js
            if (/neck/.test(low)) return 'neck';
            ...
                if (/hand|wrist|finger/.test(low)) return side + 'Hand';
```

New text:

```js
            // Rig web 17 xuong KHONG co 'neck'/'leftToe'/'rightToe' — map ve
            // xuong gan nhat co that, va bao ro mat mat (audit §4.3).
            if (/neck/.test(low)) return 'head';              // Neck -> Head (mat rieng co)
            ...
                // Ngon: rig web khong co xuong ngon -> ve Hand (MAT ngon, ghi ro).
                // Neu dich la rig 65 xuong thi dung Studio64.buildBoneMap (map 1-1).
                if (/finger|thumb|index|middle|ring|pinky/.test(low)) return side + 'Hand';
                if (/hand|wrist/.test(low)) return side + 'Hand';
            ...
            if (/toe/.test(low)) return side + 'Foot';        // ToeBase -> Foot (mat ngon chan)
```

Kiểm: `v53RetargetMocapToImported` không còn báo `noWebBone` cho Neck/Toe
nữa (chuyển thành map gộp có ghi rõ mất mát trong report).

## 4. IK + POLE + FOOT-LOCK — thay pole cố định bằng pole đã hiệu chuẩn

### 4a. `updateAllIKChains` (dòng 4189–4202) — pole vector cố định

Old text (y nguyên):

```js
                solveTwoBoneIK(bones.leftThigh, bones.leftShin, bones.leftFoot, ikTargets.leftFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
                solveTwoBoneIK(bones.rightThigh, bones.rightShin, bones.rightFoot, ikTargets.rightFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
```

và:

```js
                    solveTwoBoneIK(bones.leftUpperArm, bones.leftLowerArm, bones.leftHand, ikTargets.leftHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
                    solveTwoBoneIK(bones.rightUpperArm, bones.rightLowerArm, bones.rightHand, ikTargets.rightHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
```

New text: **giữ `solveTwoBoneIK` nguyên** (đừng sửa solver cũ), thêm sau mỗi
khối IK một bước hiệu chuẩn bằng module mới (chạy 1 lần khi user bấm nút,
không chạy mỗi frame):

```js
        // studio64: giai IK bang module moi (pole angle da hieu chuan) khi
        // studio64State.poleCal[chain] co gia tri; chua hieu chuan thi dung
        // pole nghi (restPoleDir — do that o T-pose, KHONG phai (0,0,1)/(0,0,-1)).
        function studio64SolveChain(chainKey, targetPos, influence) {
            var ch = studio64State && studio64State.chains[chainKey];
            if (!ch) return null;
            var cal = studio64State.poleCal[chainKey];
            return Studio64.solveTwoBone64(ch, targetPos, ch.restPoleDir,
                { poleAngleDeg: cal ? cal.bestAngleDeg : 0, influence: influence });
        }
```

Và trong `updateAllIKChains`, sau khối chân/tay cũ, thêm hook foot-lock
(xem 4c). Nút "Hiệu chuẩn pole" (panel mới, mục 5) gọi:

```js
        ['armL', 'armR', 'legL', 'legR'].forEach(function (ck) {
            var ch = studio64State.chains[ck];
            if (ch) studio64State.poleCal[ck] = Studio64.calibratePoleAngle(ch, { stepDeg: 5 });
        });
        // Hien ket qua: goc tot nhat + TB/max + so voi 30/90 do (khong hardcode).
```

Kiểm (trên rig thật, không phải rig tổng hợp của vòng này): góc tốt nhất +
TB/max phải hiện bằng số; trên rig tổng hợp Node đã đo: tay/chân 0°,
TB 20,05 mm, max 180,49 mm, 30° = 42,54 mm, 90° = 77,48 mm (9 mẫu FK,
chuỗi tay 101,4/197,9 mm — số này CHỈ đúng cho rig tổng hợp, phải đo lại
trên rig thật).

### 4b. Blend IK/FK + Snap + Bake — nút mới trong panel (mục 5)

Dùng `studio64State.blend` (`Studio64.createBlendState()`), các hàm
`Studio64.snapIKtoFK(chain)`, `Studio64.snapFKtoIK(chain, poleBase, angle)`,
`Studio64.bakeIKtoFK(chain, frames, poseFn, poleBase, angle)`. Kết quả snap/
bake phải hiện sai số mm (mục tiêu ≤ 0,5 mm; Node đã đo: snap 2 chiều
0,000 mm, bake 5 frame maxErr 0,000 mm, idempotent). Nút Bake phải có nút
Hủy + khôi phục clip về rest nếu hủy giữa chừng (theo mẫu V9 §4.2).

### 4c. Foot-lock + FLOOR — hook sau `updateAllIKChains()` trong `animate()` (dòng 4599)

Old text (dòng ~4597–4599, trong `animate()` dòng 4567):

```js
            evaluateAnimationAtFrame(state.currentFrame);
            updateAllIKChains();
```

New text:

```js
            evaluateAnimationAtFrame(state.currentFrame);
            updateAllIKChains();
            // studio64 foot-lock + FLOOR (chi khi co chan ghim + dang phat clip import):
            if (studio64State && studio64State.footLock.enabled && activeImportedAction) {
                ['legL', 'legR'].forEach(function (ck) {
                    var pin = studio64State.footLock[ck];
                    var ch = (studio64State.imported && studio64State.imported.chains[ck]) || studio64State.chains[ck];
                    if (pin && ch) Studio64.applyFootLockAndFloor(ch, bones.hips || null, pin, { floorY: 0 });
                });
            }
            if (studio64State && studio64State.ctrlRig) {
                Studio64.updateCtrlFromPose(studio64State.ctrlRig, bones, null);
            }
```

Thêm hook tương tự sau `updateAllIKChains()` trong `jumpToFrame` (dòng 4810).
Kiểm: hạ hông 80/150 mm với chân ghim → lún 0,0 mm, trượt 0,0 mm (Node đã
đo trên chuỗi chân 0,36/0,36 m); vượt tầm thì `ok:false` + deficit mm (Node:
reach 720 mm, dist 1501 mm, thiếu 781,2 mm).

## 5. PANEL MỚI — `prop-panel-controlrig` (đặt sau `prop-panel-ik`, dòng ~903)

Thêm 1 panel mới trong sidebar (theo đúng class/style panel hiện có:
`prop-panel v52-scroll hidden space-y-2.5`, header `border-b`, card
`bg-blender-card p-2 rounded border border-blender-border`). Nội dung:

1. **Control rig**: checkbox bật/tắt CTRL (`Use_CTRL`), checkbox ẩn/hiện
   xương deform, nút "Chọn CTRL" (mode `ctrl`, phím `C` — theo mẫu Bvh V9).
   CTRL đã tạo ở mục 2b; kéo CTRL bằng `TransformControls` có sẵn qua
   `Studio64.attachCtrlToTransformControls(transformControls, ctrlObj)`.
2. **IK + Pole**: nút "Hiệu chuẩn pole (quét 0–360°)" + ô hiện kết quả
   (góc tốt nhất / TB / max / 30° / 90°) + thanh tiến trình % + ETA + nút Hủy
   (hiệu chuẩn ~1,6–2,8 s/chuỗi trên Node, ~5,9 s trên trang thật theo V9).
3. **IK/FK Blend + Snap + Bake**: 4 slider blend (armL/armR/legL/legR, 0–1),
   nút Snap IK→FK / FK→IK từng chi, nút Bake + ô hiện sai số mm.
4. **Foot-lock + Floor**: checkbox bật/tắt từng chân, nút "Ghim chân tại vị
   trí hiện tại" (lưu `studio64State.footLock[ck]` = vị trí bàn chân thế giới),
   ô hiện lún/trượt mm.
5. **Constraints + Drivers + Tay**: checkbox COPY/LIMIT_ROTATION
   (`Studio64.constraintsEnabled`), select 10 tư thế tay
   (`Studio64.HAND_FORM_IDS`: fist / palm_strike / buddha_palm /
   sword_finger / tiger_claw / eagle_claw / dragon_claw / crane_beak /
   rest_open / guard) cho từng bên, slider driver nắm tay 0–1
   (`Studio64.fistDriver(bones, side, v)`), nút áp tư thế.
   - Ghi rõ trong panel: tay chỉ có tác dụng khi rig có xương ngón (rig web
     17 xương KHÔNG có ngón → panel báo "rig hiện tại không có xương ngón").
   - Trục gập ngón mặc định X cục bộ (`opts.flexAxis='x'`); đội tích hợp
     PHẢI xác minh bằng 1 frame test trên rig thật trước khi khóa (xem
     `studio64-control.js` §9).
6. **Retarget v2**: ô hiện mode (`py`/`local`) + nút chuyển mode + cảnh báo
   "KHÔNG dùng BVH bài 45s (lỗi chân)".

Kiểm: 5 nhóm panel hiện đủ; mobile 390px không tràn ngang (theo mẫu V9 §6);
mọi nút chạy lâu có % + ETA + Hủy (quy ước của user, xem ALIGNMENT).

## 6. NẠP BÀI 45S / 72 CLIP + CHUẨN HÓA TÊN — sửa `v53RegisterImportedClips` (11049)

Old text (dòng ~11057–11061, trong `clips.forEach`):

```js
            clips.forEach((clip, idx) => {
                const key = 'embedded_' + idx;
                const tracks = clip.tracks || [];
                const boneSet = {};
                tracks.forEach(tr => { const bn = String(tr.name || '').split('.')[0]; if (bn) boneSet[bn] = true; });
                v53ImportedClips[key] = { key: key, file: fileName, format: format, name: clip.name || ('Clip_' + idx), clip: clip, duration: clip.duration || 0, frames: Math.max(1, Math.round((clip.duration || 0) * state.fps)), tracks: tracks.length, bones: Object.keys(boneSet), saved: false, modelName: fileName };
```

New text (chỉ đổi 2 chỗ: tên chuẩn hóa + bone tách prefix):

```js
            clips.forEach((clip, idx) => {
                const key = 'embedded_' + idx;
                const tracks = clip.tracks || [];
                const boneSet = {};
                tracks.forEach(tr => { const bn = String(tr.name || '').split('.')[0].split('|').pop().split(':').pop(); if (bn) boneSet[bn] = true; });
                // studio64: chuan hoa ten clip (bo Armature.001|... / mixamorig: / .001).
                var dispName = Studio64.normalizeClipName(clip.name, 'Clip_' + idx);
                // Clip FBX bai 45s ten goc 'Armature.001|Scene' -> 'Scene': doi ten
                // hien thi theo ten file de user biet la bai nao.
                if (dispName === 'Scene' && /TieuHongQuyen_45s/i.test(fileName)) dispName = 'TieuHongQuyen_45s';
                v53ImportedClips[key] = { key: key, file: fileName, format: format, name: dispName, clip: clip, duration: clip.duration || 0, frames: Math.max(1, Math.round((clip.duration || 0) * state.fps)), tracks: tracks.length, bones: Object.keys(boneSet), saved: false, modelName: fileName };
```

Thêm: khi phát nối tiếp 72 clip (hàng đợi phát nối tiếp, panel Hoạt ảnh),
đặt blend = **400 ms** (12f @30fps) thay vì mặc định 300 ms: ô
`#v53-blend-ms` (dòng 1144) và `#v56-blend-ms` (dòng 1281) — khi user chọn
"Phát bài 45s / Phát nối tiếp 72 clip" thì set `value=400` + gọi
`v53BlendToClip(key, 400)`. Bài 45s là 1 clip đã bake sẵn 29 crossfade × 12f
bên trong — phát bằng mixer, không áp crossfade runtime cho bài này.

Kiểm (xem README-45S-72 §7): nạp `fixed_final.glb` → 174 hàng Animation
Table (102 + 72); nạp `TieuHongQuyen_45s.glb` → 1 clip 45,0 s / 1350f;
tên đã chuẩn hóa; frame 1 và 1350 đứng thở.

### Self-test cập nhật (bắt buộc — không thì test báo sai sau khi nạp)

- Dòng 10753: `sel.querySelectorAll('option').length >= 102` → đổi thành
  kiểm động: `>= 102 + Object.keys(v53ImportedClips).length` (sau khi nạp
  72 clip thì ≥ 174).
- Dòng 7968: `BONE_REFERENCE.length === 22` — KHÔNG đổi trong vòng này
  (rig 64/65 xương là vòng riêng, audit §6.1). Ghi chú trong code là test này
  vẫn đếm rig web 17 xương + cape trùng.

## 7. XUẤT FILE — loại CTRL trước khi xuất

Trước `exportGLTFScene` (dòng 5256) và `v51ExportGLB` (gọi trong panel Export,
dòng ~1386), thêm:

```js
        // studio64: loai CTRL ao khoi scene truoc khi xuat (khong lot file).
        var removedCtrls = Studio64.stripCtrlFromExport(scene);
        // ... goi export ...
        // (Khoi phuc CTRL sau khi xuat xong neu can: add lai tu studio64State.ctrlRig.)
```

Kiểm: file GLB xuất ra không chứa node `CTRL_*` (kiểm bằng cách đọc JSON
chunk như vòng này đã làm với 2 file GLB).

## 8. KHÔNG LÀM TRONG VÒNG TÍCH HỢP NÀY (ghi rõ để khỏi làm thừa)

- Không nâng rig web 17 xương lên 64/65 xương (audit §6.1: 15 vị trí code
  phải sửa — vòng riêng).
- Không đưa bài 45s/72 clip vào Motion Library procedural (endFrame toàn cục
  60f — vòng riêng nếu user yêu cầu loại clip "keyframed" mới).
- Không sửa 4 false positive RigClaude / crash `min_gap` (audit §2.5–2.6 —
  thuộc RigPython.html / scripts/, không phải studio.html).
- Không sửa số "Bones: 22" / "22 Bones" (dòng 528/620) và `BONE_REFERENCE`
  (dòng 7746) trong vòng này — trừ khi vòng rig 64 xương bắt đầu.
- Không đẩy GitHub, không giao file/link cho user (theo task).

## 9. KIỂM SAU TÍCH HỢP (đội tích hợp chạy + báo số)

### 9a. Node (không cần trình duyệt — đã chạy trong vòng này, chạy lại sau tích hợp nếu đổi module)

```bash
node --check ~/workspace/Blender-studio64/studio64-control.js
node ~/workspace/.shot-studio64/test-studio64.js   # 30+ check, hien ALL CHECKS PASSED
```

Kết quả vòng này (rig tổng hợp Node + three r128 thật, KHÔNG phải rig thật
trong trang — phải đo lại trên rig thật sau tích hợp):

| Hạng mục | Kết quả Node | Mục tiêu |
|---|---|---|
| IK 2-bone endError (pole 0°) | 0,0000 mm | ≤ 0,5 mm |
| Pole calibration (chuỗi tay 101,4/197,9 mm, 9 mẫu FK) | tốt nhất **0°**, TB **20,05 mm**, max **180,49 mm**; 30° = 42,54 mm, 90° = 77,48 mm; 72 góc | không hardcode; tốt nhất ≤ 30°/90° |
| Snap FK→IK / IK→FK | 0 / 0 mm | ≤ 0,5 mm |
| Bake 5 frame + idempotent | maxErr 0,000 mm, reapply 0,000 mm | ≤ 0,5 mm |
| Foot-lock hạ hông 80/150 mm | lún 0,0 mm, trượt 0,0 mm | lún ≤ 1 mm, trượt ≤ 2 mm |
| Vượt tầm chân | reach 720 mm, dist 1501 mm, thiếu 781,2 mm, `ok:false` | báo deficit |
| Retarget S1 (Spine rest chênh 15°): py worldErr / copy-local worldErr | **0°** / **15°** | py ~0° |
| Retarget S2 (Arm rest chênh 20°): local basisErr / copy-local basisErr / py basisErr (giới hạn) | **0°** / **20°** / 20° | local ~0° |
| Retarget S3 (rest giống nhau): py worldErr | 0° | ~0° |
| Tay: fist 20 xương, DIP trỏ 63,65° (= 0,67×95), kiếm chỉ duỗi cả trỏ+giữa | PASS | DIP = 0,67×PIP |
| Gated (SkinnedMesh tổng hợp): 4 đỉnh tay, 2 xuyên | 50% | đếm đúng |
| GLB: fixed_final 72 anim / 34 joints; 45s 1 anim / 1350f / 65 joints | PASS | khớp README |
| selfCheck | 9/9 PASS | — |

Lưu ý: số pole calibration (TB 20,05 mm, max 180,49 mm) là của rig tổng hợp
Node (lưới mẫu swing ±30/45° + bend tới 90°) — KHÔNG phải số của rig thật.
V9 đo trên rig GLB hòa thượng thật: tay 0°/TB 7,34 mm, chân 0°/TB 1,65 mm.
Đội tích hợp PHẢI chạy hiệu chuẩn lại trên rig import thật và báo số mới.

### 9b. Trình duyệt thật (đội tích hợp — vòng này chưa chạy)

- [ ] Trang nạp không lỗi đỏ; `Studio64.loaded === true`.
- [ ] CTRL hiện trong viewport, kéo được bằng TransformControls; chọn CTRL
      bằng chuột (mode `ctrl`).
- [ ] Hiệu chuẩn pole xong có % + ETA + Hủy; góc tốt nhất + TB/max hiện số.
- [ ] Snap/bake hiện sai số mm; bake idempotent (bake lần 2 = 0).
- [ ] Foot-lock: hạ hông 80/150 mm → lún/trượt 0,0 mm (đo trên rig thật).
- [ ] Tư thế tay: fist/kiếm chỉ áp đúng; rig web báo "không có xương ngón".
- [ ] Nạp 2 GLB (§6 kiểm) + phát bài 45s đủ 1350f; blend nối tiếp 400 ms.
- [ ] Xuất GLB không chứa node `CTRL_*`.
- [ ] Mobile 390×844: panel mới không tràn ngang.

## 10. FILE GIAO CỦA VÒNG NÀY (đội 4/5 — không đẩy, không giao user)

- `~/workspace/Blender-studio64/studio64-control.js` (1.493 dòng, 83.782 B)
- `~/workspace/Blender-studio64/motion64/README-45S-72.md`
- `~/workspace/Blender-studio64/integration/CPMUSE-SPEC.md` (file này)
- Script đo: `~/workspace/.shot-studio64/test-studio64.js` (dùng three r128
  tại `~/workspace/node_modules/three` — chỉ là công cụ đo, không phải file giao)
