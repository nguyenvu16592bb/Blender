# RIG-SPEC — Thay rig hero 17 xương bằng rig 64 xương (studio.html)

**Đội tích hợp đọc file này và làm theo từng mục. Không sửa file rig — file rig là nguồn
duy nhất của dữ liệu xương (`rig64/studio64-rig.js`). Nếu mâu thuẫn giữa spec và file rig,
file rig đúng, báo lại cho đội rig.**

- File rig: `rig64/studio64-rig.js` (~50 KB, UMD: `window.STUDIO64_RIG` + `module.exports`).
- Danh sách xương + số đo: `rig64/BONE-LIST-64.md`.
- Literal thay thế (sinh bằng máy từ file rig, KHÔNG chép tay):
  `integration/BONE_REFERENCE-64.txt` (64 hàng) và `integration/RETARGET_MAPS-64.txt`.
- File gốc cần sửa: `studio.html` (ba r128, main script mở dòng 3184).
- **KHÔNG đẩy GitHub trong vòng này. Mọi thay đổi ở local, kiểm theo §12.**

## 0. Quy ước đếm — đọc trước khi sửa bất kỳ con số nào

| Đếm | Giá trị | Dùng ở đâu |
|---|---|---|
| Xương Mixamo trong `RIG64_BONES` | **64** | Mọi text "Bones: N", self-test, BONE_REFERENCE |
| Pivot trong `bones` (64 + weapon + cape) | 66 | Không hiển thị cho user |
| Key trong `bones` (+ weaponTip Object3D) | 67 | Không hiển thị; **đếm live phải lọc `userData.rig64 === true`** |
| IK target | 4 (2 tay + 2 chân) | OSD "IK Chains: 4" (giữ nguyên) |
| Pole target (mới) | 4 (2 gối + 2 khuỷu) | Hiển thị "+ 4 pole target" |
| Xương ngón (ảo, weight 0) | 40 (5 ngón × 4 đốt × 2 tay) | Nằm trong 64, KHÔNG đếm riêng |

Sai lầm cũ: UI ghi "Bones: 22" trong khi thực tế chỉ 18 key — BONE_REFERENCE có 22 hàng
nhờ `cape` trùng 2 lần. Sau vòng này: **64 = 64 hàng BONE_REFERENCE, 0 trùng, 0 cape**.

Quyết định rig (đầy đủ trong header `studio64-rig.js` §0): **64 = 41 Mixamo + 24
(Middle/Ring/Pinky 4 đốt/ngón × 2 tay) − 1 HeadTop_End thừa**. Không áp Standard 64
của Bvh nguyên dạng. Weapon + cape giữ nguyên vị trí world, nằm ngoài số 64.
(Option C nếu parent muốn tổng pivot = 64: bỏ cả 3 xương End (2 Toe_End + HeadTop_End)
→ 62 Mixamo + weapon + cape = 64 pivot — là thay đổi một dòng trong file rig, đội
tích hợp KHÔNG tự đổi.)

## §1. Nạp file rig — chèn 1 dòng, trước dòng 3183

**Old** (dòng 3183–3184):
```html
    <!-- ==================== 7. ENGINE CORE JAVASCRIPT ==================== -->
    <script>
```

**New** (chèn `<script>` nạp rig ngay trước comment đó):
```html
    <!-- Rig 64 xuong (STUDIO64_RIG): nap truoc ENGINE CORE -->
    <script src="rig64/studio64-rig.js"></script>
    <!-- ==================== 7. ENGINE CORE JAVASCRIPT ==================== -->
    <script>
```
Lưu ý: file rig chỉ định nghĩa dữ liệu + hàm, không chạm DOM lúc nạp, nên đặt ở đây an
toàn. Đường dẫn tương đối `rig64/studio64-rig.js` — cùng repo, cùng thư mục với
`studio.html` (đội đẩy sau này phải đẩy cả thư mục `rig64/`).

## §2. Thay hàm build — `buildRiggedCharacter` (dòng 3477–3611)

### §2.1. Giữ nguyên signature, thay thân hàm

**Old** (dòng 3477, toàn bộ thân hàm tới dòng 3611 — ~135 dòng, gồm helper
`createBone`/`createMesh` lồng trong hàm + `spawnDefaultIKHandles()` ở 3614):
```js
        function buildRiggedCharacter(preset = 'hero') {
            // ... (toan bo than ham cu: clearActiveCharacters, createBone, createMesh,
            //      17 xuong, 4 IK target, spawnDefaultIKHandles)
        }
```

**New** — thân hàm mới ủy thác cho builder của file rig (giữ tên hàm + chữ ký để
`window.onload` dòng 3261 và mọi caller khác không đổi):
```js
        function buildRiggedCharacter(preset = 'hero') {
            clearActiveCharacters();
            if (typeof STUDIO64_RIG === 'undefined') {
                showToast('Rig 64 xuong chua nap (rig64/studio64-rig.js) — dung rig cu khong duoc ho tro');
                return;
            }
            const out = STUDIO64_RIG.buildRiggedCharacter64(THREE, scene, { preset, overlays: { bones: true, ik: true } });
            characterRoot = out.characterRoot;
            Object.assign(bones, out.bones);
            Object.assign(ikTargets, out.ikTargets);
            // Pole target la Object3D rieng (khong nam trong bones): luu vao ikTargets
            // voi key leftKneePole/rightKneePole/leftElbowPole/rightElbowPole de
            // updateAllIKChains (§7) va outliner (§10) dung chung.
            Object.assign(ikTargets, out.poleTargets);
            boneVisuals.length = 0;
            out.boneVisualsList.forEach(v => boneVisuals.push(v));
            if (out.boneVisualsList) boneVisuals.push(...out.boneVisualsList); // (xem note §2.2)
            Object.assign(charMaterials, out.materials);
            state.activeModelName = 'Rig 64 xuong — Wuxia Hero';
            selectBone('hips');
            updateStatsOSD();
        }
```
**§2.2 — NOTE (quan trọng, sửa trước khi áp):** file rig hiện trả `boneVisuals` là
**object keyed by bone key** (`out.boneVisuals.leftArm`, ...), KHÔNG có
`boneVisualsList` — đội tích hợp EITHER (a) đổi builder trả thêm
`boneVisualsList: Object.values(boneVisuals)` (khuyến nghị, sửa 1 dòng trong file rig),
OR (b) trong thân hàm mới thay 2 dòng trên bằng
`Object.values(out.boneVisuals).forEach(v => boneVisuals.push(v));` và xóa dòng lặp.
**Không** giữ cả hai (sẽ nhân đôi gizmo). `boneVisuals` gốc là array (dòng 3235).

### §2.3. Xóa hàm `spawnDefaultIKHandles` cũ (dòng 3614)

Builder mới đã tạo đủ 8 handle (4 IK + 4 pole). **Xóa toàn bộ** `spawnDefaultIKHandles`
(dòng 3614–~3630) và mọi lời gọi tới nó. Nếu còn lời gọi ở nơi khác, thay bằng
không làm gì (builder đã tạo handle trong `buildRiggedCharacter64`).

### §2.4. `window.onload` — KHÔNG đổi

Dòng 3261 `buildRiggedCharacter('hero');` giữ nguyên (signature không đổi).

## §3. Đếm live + text tĩnh "Bones: 22" → 64

### §3.1. `updateStatsOSD` (dòng 4609–4611) — BẮT BUỘC sửa filter

**Old** (dòng 4609–4611):
```js
        function updateStatsOSD() {
            const boneCount = Object.keys(bones).filter(k => bones[k] && bones[k].isObject3D && !bones[k].isMesh).length;
```
Lý do phải sửa: với rig mới, filter cũ đếm **67** (64 + weapon + cape + weaponTip).
**New:**
```js
        function updateStatsOSD() {
            // Dem dung 64 xuong Mixamo: weapon/cape/weaponTip nam ngoai so 64 (RIG-SPEC §0)
            const boneCount = Object.keys(bones).filter(k => bones[k] && bones[k].userData && bones[k].userData.rig64).length;
```
Phần còn lại của hàm (OSD text) giữ nguyên — `Bones: ${boneCount}` sẽ tự ra 64.
**Kiểm:** `node rig64/tools/probe-builder.js` đã xác minh đếm mới = 64, đếm cũ = 67.

### §3.2. Text tĩnh — tìm-thay từng dòng (kiểm bằng grep sau khi sửa: `grep -n "22" studio.html` phải còn 0 kết quả liên quan rig)

| Dòng | Old (verbatim) | New |
|---|---|---|
| 528 | `<span id="osd-stats" ...>Model: Wuxia Hero \| Bones: 22 \| IK Chains: 4 \| Skinning: Active</span>` (phần `Bones: 22`) | `Bones: 64` |
| 620 | `<span id="outliner-bone-count" ...>22 Bones</span>` | `64 Bones` |
| 723 | `<option value="biped22">Humanoid Biped (22 Bones + IK)</option>` | `<option value="biped64">Humanoid Biped (64 Bones + IK)</option>` — **đồng thời** đổi mọi `value === 'biped22'` trong JS (grep) thành `'biped64'`. Nếu template biped22 chỉ là preset 17 xương cũ, đổi nhãn thành `Humanoid Biped (64 Bones + IK)` và nối preset này sang builder 64. |
| 296 | `2. Generate 22-Bone Rig & Auto-Skin` (nút ARP) | **KHÔNG đổi thành 64** — xem §8: ARP web chỉ sinh 15 xương. Đổi thành `2. Generate 15-Bone Rig & Auto-Skin` (nói thật) hoặc giữ nguyên nhãn và ghi chú. |
| 960 | `<div class="...">Rig mocap: 22 xuong Mixamo + IK</div>` (xem §3.3) | `Rig mocap: 64 xuong Mixamo + IK` |
| 966 | `<div class="...">Khop mocap voi rig 22 xuong hien tai</div>` | `Khop mocap voi rig 64 xuong hien tai` |
| 997 | `<option value="human">Human — 22 xuong (mac dinh)</option>` | `<option value="human">Human — 64 xuong (mac dinh)</option>` |
| 1034 | `Map 33 landmark MediaPipe -&gt; 22 xuong rig (xem code: MEDIAPIPE_TO_RIG_MAP)` | `Map 33 landmark MediaPipe -&gt; 64 xuong rig (xem code: MEDIAPIPE_TO_RIG_MAP)` — lưu ý: MediaPipe 33 landmark không có ngón tay; 40 xương ngón giữ REST trong mocap (xem §6.3). |
| 1348 | `<option value="arp">Auto-Rig Pro / ARP — 22 bones</option>` | `<option value="arp">Auto-Rig Pro / ARP — 15 bones (web)</option>` — ARP web 15 xương, không phải 64 (xem §8). |
| 2928 | `Tra cuu xuong rig (22 xuong + IK target)` | `Tra cuu xuong rig (64 xuong + 8 IK/pole target)` |
| 3957 | `showToast('✅ Skeleton 15 bones verified | 22-bone armature created...')` (xem §8) | Đổi số theo thực tế ARP (15) hoặc theo rig 64 nếu toast này chạy sau khi build rig mới. |

### §3.3. Dòng 960 — kiểm lại text đầy đủ trước khi thay

Grep dòng 960–966 trong file gốc để lấy đúng chuỗi (audit chỉ trích tóm tắt). Nguyên tắc:
mọi chuỗi `"22 xuong"` / `"22 Bones"` / `"22-bone"` / `"22 xuong rig"` liên quan rig hero
→ 64; mọi chuỗi liên quan **ARP** → 15 (nói thật, xem §8); mọi chuỗi liên quan
**template claude_python_rig 21 xương / script ARP 72 xương** → không đổi.

## §4. BONE_REFERENCE (dòng 7746–7901) + render + self-test

### §4.1. Thay toàn bộ bảng

**Old:** `const BONE_REFERENCE = [ ... ];` dòng 7746–7901 (22 hàng, trong đó `cape`
trùng 2 lần: dòng 7762 và dòng 7895).

**New:** thay toàn bộ khối bằng nội dung file `integration/BONE_REFERENCE-64.txt`
(64 hàng, sinh bằng máy từ file rig — key, tên Việt, cha, rest world, giới hạn).
Cách áp: xóa khối cũ, paste nội dung file. **Kiểm sau khi paste:**
`node -e "const s=require('fs').readFileSync('studio.html','utf8'); ..."` — hoặc đơn
giản hơn: mở trang, console `BONE_REFERENCE.length === 64` và
`new Set(BONE_REFERENCE.map(r=>r[0])).size === 64` (0 trùng).

### §4.2. `renderBoneReference` (dòng 7914) — sửa text đếm

**Old** (dòng ~7920):
```js
            header.textContent = `Tham chieu xuong — ${BONE_REFERENCE.length} muc | + 5 IK target`;
```
**New:**
```js
            header.textContent = `Tham chieu xuong — ${BONE_REFERENCE.length} muc | + 4 IK target + 4 pole target`;
```
(Số 5 cũ đã sai: chỉ có 4 IK target. Sau vòng này: 4 IK + 4 pole = 8 handle.)

### §4.3. Self-test `v5SelfTest` (dòng 7952) — sửa check đếm + thêm check rig 64

**Old** (dòng 7964 — audit ghi 7968 là SAI, số đúng là 7964):
```js
            t('22 xuong bone reference', BONE_REFERENCE.length === 22);
```
**New:**
```js
            t('64 xuong bone reference', BONE_REFERENCE.length === 64);
            t('64 xuong rig64 (live)', Object.keys(bones).filter(k => bones[k] && bones[k].userData && bones[k].userData.rig64).length === 64);
            t('khong trung key bone reference', new Set(BONE_REFERENCE.map(r => r[0])).size === BONE_REFERENCE.length);
            t('8 handle IK/pole', ['leftFootIK','rightFootIK','leftHandIK','rightHandIK','leftKneePole','rightKneePole','leftElbowPole','rightElbowPole'].every(k => ikTargets[k]));
            // Self-check day du cua file rig (26+ kiem tra: rest, ngon, IK, hand forms)
            if (typeof STUDIO64_RIG !== 'undefined') {
                const sc = STUDIO64_RIG.rig64SelfCheck();
                sc.results.forEach(r => t('rig64: ' + r.id, r.ok, r.detail || ''));
            }
```

## §5. RETARGET_MAPS (dòng 7179–7183) + render/retarget

### §5.1. Thay toàn bộ bảng

**Old** (dòng 7179–7183):
```js
        const RETARGET_MAPS = {
            mixamo: { label: 'Mixamo — 65 bones', total: 65, map: [['Hips', 'hips'], ['Spine', 'spine'], ...] },
            cmu: { label: 'CMU — 31 joints', total: 31, map: [['Hips', 'hips'], ...] },
            unirig: { label: 'UniRig — 34 bones', total: 34, map: [['Hips', 'hips'], ...] },
            arp: { label: 'ARP — 22 bones', total: 22, map: [['hips', 'hips'], ...] }
        };
```
**New:** thay toàn bộ khối bằng nội dung file `integration/RETARGET_MAPS-64.txt`
(mixamo 64 cặp 1–1, cmu 19, unirig 21, arp 21 — sinh bằng máy từ `RIG64_MAPS`).
Lưu ý: label `Mixamo — 65 bones` giữ nguyên (đó là tổng số xương của **file nguồn**
Mixamo, trong đó `HeadTop_End` không map — đúng thiết kế, xem `BONE-LIST-64.md` §5).
Label ARP đổi thành `'ARP — 22 bones'` → **`'ARP — 22 bones (web: 15 deform)'`** hoặc
`'ARP — 15 bones (web)'` tùy §8 quyết (xem §8.2).

### §5.2. `renderRetargetMap` (dòng 7185) — sửa cách đếm

Hàm này đếm `Object.keys(bones).length` (sẽ ra 67). Tìm dòng tương tự:
```js
            const total = Object.keys(bones).length;
```
**New:**
```js
            const total = Object.keys(bones).filter(k => bones[k] && bones[k].userData && bones[k].userData.rig64).length;
```
(Mọi chỗ khác trong file đếm `Object.keys(bones).length` để hiển thị số xương — grep
`Object.keys(bones).length` và áp cùng filter.)

### §5.3. `retargetCurrentClip` (dòng 7214) — KHÔNG đổi logic

Hàm kiểm tra limb-dead bằng travel của `leftHand/rightHand/leftFoot/rightFoot`
(các key này giữ nguyên). Không đổi. Chỉ kiểm lại sau tích hợp: clip import
Mixamo phải map đủ 64/64 (xem §6.1).

## §6. Import / retarget — `v53MapImportedBoneName` (dòng 11540–11558)

### §6.1. Thay map

**Old** (dòng 11540–11558, tóm tắt — xem file gốc để lấy đủ):
```js
        function v53MapImportedBoneName(name) {
            const n = String(name || '').replace(/^mixamorig:/, '').trim();
            if (n === 'Hips') return 'hips';
            if (n === 'Spine') return 'spine';
            if (n === 'Spine1') return 'spine1';
            if (n === 'Spine2') return 'spine2';
            if (n === 'Neck') return 'neck';
            if (n === 'Head') return 'head';
            const side = /^(Left|Right)/.test(n) ? (/^Left/.test(n) ? 'left' : 'right') : null;
            if (side) {
                const base = n.replace(/^(Left|Right)/, '');
                if (base === 'Shoulder') return side + 'Shoulder';
                if (base === 'Arm') return side + 'UpperArm';          // ← ĐỔI
                if (base === 'ForeArm') return side + 'LowerArm';      // ← ĐỔI
                if (base === 'Hand') return side + 'Hand';
                if (base === 'UpLeg') return side + 'Thigh';           // ← ĐỔI
                if (base === 'Leg') return side + 'Shin';              // ← ĐỔI
                if (base === 'Foot') return side + 'Foot';
                if (base === 'ToeBase') return side + 'ToeBase';       // (moi: dung, giu)
            }
            return null;
        }
```
**New** — thay 5 nhánh đánh dấu + **thêm 2 nhánh ngón tay** (dòng mới, chèn trước
`return null`):
```js
                if (base === 'Arm') return side + 'Arm';
                if (base === 'ForeArm') return side + 'ForeArm';
                if (base === 'UpLeg') return side + 'UpLeg';
                if (base === 'Leg') return side + 'Leg';
                // Ngon tay Mixamo (4 dot/ngon): LeftHandIndex1..4, LeftHandThumb1..4, ...
                if (/^Hand(Thumb|Index|Middle|Ring|Pinky)[1-4]$/.test(base)) return side + base;
                // HeadTop_End: khong map (da bo khoi rig 64 — xem BONE-LIST-64.md §0)
                if (base === 'HeadTop_End') return null;
```
Các nhánh còn lại (`Shoulder`, `Hand`, `Foot`, `ToeBase`) giữ nguyên — `ToeBase`
đã đúng vì rig mới dùng `leftToeBase` (không còn `Toe_End` mapping từ import;
`LeftToe_End` của file nguồn cũng map về `null` — đúng, vì Toe_End là end marker
không có track).

**Kiểm:** import file GLB/FBX Mixamo 65 xương → console `v53MapImportedBoneName`
trả non-null cho 64/65 tên (chỉ `HeadTop_End` null). Clip import phải chạy đủ
64 xương (không rớt ngón).

### §6.2. `v53ApplyRetargetFrame` (dòng 11560) + `v53RetargetMocapToImported` (11568)

KHÔNG đổi logic (copy quaternion local theo map — ngoài phạm vi vòng này). Chỉ ghi
chú: vì map mới trả key rig64, frame import sẽ ghi đúng xương ngón (nếu clip nguồn
có track ngón).

### §6.3. Mocap MediaPipe — ngón tay giữ REST

`applyMocapFrameToRig` (dòng 6888) và `MEDIAPIPE_TO_RIG_MAP` không có dữ liệu ngón
tay (33 landmark không có khớp ngón). Sau khi đổi key (§7.2), trong lúc mocap
40 xương ngón giữ nguyên pose REST (cong nghỉ 15°/15°/10°) — **không** tự sinh
nắm đấm/chưởng. Muốn hình tay trong mocap: gọi `STUDIO64_RIG.handFormPose(formName)`
rồi gán rotation cho xương ngón theo form (xem `studio64-rig.js` §7 + `RIG64_HAND_FORMS`).

## §7. SỬA SOLVER IK — BẮT BUỘC (lỗi đã đo bằng THREE r128 thật)

### §7.1. Bằng chứng lỗi (đo bằng THREE r128 thật, `rig64/tools/probe-ik-sign.js`)

Solver `solveTwoBoneIK` hiện tại **đặt khớp giữa NGƯỢC phía pole**:
- Chân: pole (0,0,+1) nhưng gối về −Z (sau) — pole-side đo từ đường root→target = **−0,152 m**.
- Tay: pole (0,0,−1) nhưng khuỷu về +Z (trước) — pole-side = **−0,127 m**.
- Target tay lệch mặt phẳng Y–Z: đầu mút lệch **128,1 mm** (mid quat giả định trục
  gập là X local).
- `maxLen × 0,995`: gối gập **~11,5° ngay ở rest** dù target = đúng vị trí cổ chân rest
  (thiếu 3,8 mm). IK bật mặc định (`state.ikEnabled` legs/arms = true, dòng 3213)
  và `updateAllIKChains()` chạy trong `animate()` (dòng 4599) → **gối gập ngược ~11°
  ở rest là hành vi LIVE hiện tại của trang**. Sửa solver là điều kiện tiên quyết
  của vòng 64 xương (nếu không, rig mới vẫn gập ngược gối ngay khi mở trang).

### §7.2. Thay `solveTwoBoneIK` (dòng 4146–4187) — Fix B (đã xác minh)

**Old** (trích 3 đoạn quyết định — xem file gốc để lấy đủ):
```js
            const maxLen = (len1 + len2) * 0.995;
            ...
            const targetRootQuat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), localTargetDir);
            ...
            const bendAngle = (Math.PI - angle1);
            const sign = poleDir.z >= 0 ? -1 : 1;
            const targetMidQuat = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), sign * bendAngle);
```
**New** — port `solveTwoBoneIKFixed` trong `studio64-rig.js` (`RIG64_MATH`), 3 thay đổi:
1. `const maxLen = (len1 + len2) * 1.0;` — bỏ độ lún 0,995 (đã kiểm: duỗi thẳng
   không NaN, angle0 = 0, bend = 0).
2. Đảo dấu root: `upperDir` xoay **+angle0** thay vì −angle0 quanh trục gập
   (xem `RIG64_MATH.solveTwoBoneIKFixed` để lấy đúng thứ tự quaternion).
3. Mid quat: **không** dùng trục X local cố định; tính từ hướng ống chân đích
   (`shinDir` = hướng từ khớp giữa đích tới target, trong local của mid joint) —
   đây là phần sửa lỗi lệch 128 mm ở tay.
   Cách áp nhanh nhất, ít rủi ro nhất: **thay toàn bộ thân `solveTwoBoneIK` bằng
   bản port của `RIG64_MATH.solveTwoBoneIKFixed`** (đã kiểm bằng THREE thật:
   sai số end 0,0 mm, pole-side +0,152/+0,127 m, rest 0,0 mm/0,0°).
   Giữ nguyên chữ ký hàm `(rootJoint, midJoint, endJoint, targetWorldPos, poleDir, influence = 1.0)`
   để mọi caller không đổi.

### §7.3. `updateAllIKChains` (dòng 4189–4210) — pole từ pole target + đổi key

**Old** (dòng 4192–4202, tóm tắt):
```js
            if (state.ikEnabled.legs && bones.leftThigh && ikTargets.leftFootIK && ikTargets.rightFootIK) {
                solveTwoBoneIK(bones.leftThigh, bones.leftShin, bones.leftFoot, ikTargets.leftFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
                solveTwoBoneIK(bones.rightThigh, bones.rightShin, bones.rightFoot, ikTargets.rightFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
                ...
            }
            if (state.ikEnabled.arms && bones.leftUpperArm && ikTargets.leftHandIK && ikTargets.rightHandIK) {
                if (state.interactionMode === 'ik') {
                    solveTwoBoneIK(bones.leftUpperArm, bones.leftLowerArm, bones.leftHand, ikTargets.leftHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
                    solveTwoBoneIK(bones.rightUpperArm, bones.rightLowerArm, bones.rightHand, ikTargets.rightHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
                } else { ... }
            }
```
**New:**
```js
        function poleVec(poleKey, fallback) {
            // Pole vector = huong tu khop goc toi pole target (world), chuan hoa.
            // Tai rest, ket qua trung vector co dinh cu: chan (0,0,1), tay (0,0,-1).
            const p = ikTargets[poleKey];
            if (!p) return fallback;
            const v = p.position.clone().sub(new THREE.Vector3(0, 0, 0)); // (xem note)
            return v.lengthSq() > 1e-9 ? v.normalize() : fallback;
        }
```
**NOTE — sửa trước khi áp:** `poleVec` trên là khung; vector pole đúng phải là
`poleTargetWorld − rootJointWorld` (không phải trừ gốc tọa độ). Vì pole target đã
đặt trên tia qua khớp giữa ở rest, cách đúng và đơn giản nhất trong
`updateAllIKChains` là **giữ vector cố định** `(0,0,1)` / `(0,0,-1)` (đã trùng
pole target ở rest — xem `BONE-LIST-64.md` §3) và chỉ đổi key xương:
```js
            if (state.ikEnabled.legs && bones.leftUpLeg && ikTargets.leftFootIK && ikTargets.rightFootIK) {
                solveTwoBoneIK(bones.leftUpLeg, bones.leftLeg, bones.leftFoot, ikTargets.leftFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
                solveTwoBoneIK(bones.rightUpLeg, bones.rightLeg, bones.rightFoot, ikTargets.rightFootIK.position, new THREE.Vector3(0, 0, 1), state.ikInfluence.legs);
                updateIKGuideLine('leftFootIK', bones.leftFoot, ikTargets.leftFootIK.position);
                updateIKGuideLine('rightFootIK', bones.rightFoot, ikTargets.rightFootIK.position);
            }
            if (state.ikEnabled.arms && bones.leftArm && ikTargets.leftHandIK && ikTargets.rightHandIK) {
                if (state.interactionMode === 'ik') {
                    solveTwoBoneIK(bones.leftArm, bones.leftForeArm, bones.leftHand, ikTargets.leftHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
                    solveTwoBoneIK(bones.rightArm, bones.rightForeArm, bones.rightHand, ikTargets.rightHandIK.position, new THREE.Vector3(0, 0, -1), state.ikInfluence.arms);
                } else { ... (giu nguyen, chi doi key neu co) ... }
            }
```
Pole target dùng cho: (a) kéo bằng chuột để đổi hướng gập (khi đó tính pole vector
từ vị trí pole target hiện tại: `pole = poleTargetWorld − midJointWorld`,
chuẩn hóa, truyền vào `solveTwoBoneIK` thay cho vector cố định); (b) hiển thị
trong outliner (§10). **Không** cần `poleVec` nếu chưa làm (a) — để (a) cho vòng sau,
ghi chú trong code.

### §7.4. `v52MocapIkTick` (dòng 9043–9064) — đổi key + pole cố định giữ nguyên

**Old** (dòng 9062–9064):
```js
    if (bones.leftUpperArm && bones.leftLowerArm && bones.leftHand) solveTwoBoneIK(bones.leftUpperArm, bones.leftLowerArm, bones.leftHand, lwT, poleArm, inf);
    if (bones.rightUpperArm && bones.rightLowerArm && bones.rightHand) solveTwoBoneIK(bones.rightUpperArm, bones.rightLowerArm, bones.rightHand, rwT, poleArm, inf);
    if (bones.leftThigh && bones.leftShin && bones.leftFoot) solveTwoBoneIK(bones.leftThigh, bones.leftShin, bones.leftFoot, laT, poleLeg, inf);
    if (bones.rightThigh && bones.rightShin && bones.rightFoot) solveTwoBoneIK(bones.rightThigh, bones.rightShin, bones.rightFoot, raT, poleLeg, inf);
```
**New:** thay `leftUpperArm→leftArm`, `leftLowerArm→leftForeArm`,
`rightUpperArm→rightArm`, `rightLowerArm→rightForeArm`,
`leftThigh→leftUpLeg`, `leftShin→leftLeg`, `rightThigh→rightUpLeg`,
`rightShin→rightLeg`. `poleArm = (0,0,-1)`, `poleLeg = (0,0,1)` giữ nguyên
(đã trùng pole target ở rest). Solver mới (§7.2) tự sửa hướng gập.

### §7.5. Guard sàn (P2 — khuyến nghị, làm sau §7.2)

Ống chân mới dài 0,40 m → walk: đáy chân thấp nhất **−4 mm** (xuyên sàn nhẹ khi
hông hạ + chân sau duỗi). Sau khi IK giải xong trong `updateAllIKChains`,
kẹp cổ chân: `if (bones.leftFoot) bones.leftFoot.position.y = Math.max(...)` —
**KHÔNG** kẹp trực tiếp `position.y` của xương (sẽ phá FK); cách đúng: kẹp
**IK target** trước khi gọi solver: `ikTargets.leftFootIK.position.y = Math.max(0.10, y)`
(vì cổ chân rest Y = 0,10; đáy box bàn chân chạm 0,00 khi cổ chân ở 0,10).
Trường hợp xấu nhất (duỗi thẳng + hông hạ) có thể −20 mm nếu không kẹp — nên làm
guard này trước khi giao cho user test trên điện thoại.

## §8. ARP auto-skin (dòng 3949–4017) — KHÔNG nâng lên 64 trong vòng này

### §8.1. Thực trạng

`arpGenerateSkeletonAndBind` (dòng 3949) sinh **15 xương** (hàm `makeThreeBone`
dòng 3980), nhưng nút (dòng 296) ghi "22-Bone" và toast (dòng 3957) ghi
"22-bone armature". Cả hai đều sai. **Rig 64 xương hero và rig ARP là hai rig
khác nhau** (hero = procedural cứng; ARP = skin thật cho mesh import). Vòng này
KHÔNG đổi ARP thành 64 xương (cần vòng riêng: sinh 64 xương + skin weight theo
`RIG64_WEIGHTS` §5 trong file rig).

### §8.2. Việc phải làm trong vòng này (chỉ sửa nhãn + ghi chú)

| Dòng | Old | New |
|---|---|---|
| 296 | `2. Generate 22-Bone Rig & Auto-Skin` | `2. Generate 15-Bone Rig & Auto-Skin` |
| 723 | (đã sửa ở §3.2 — preset biped, không phải ARP) | — |
| 1348 | `Auto-Rig Pro / ARP — 22 bones` | `Auto-Rig Pro / ARP — 15 bones (web)` |
| 3957 | `showToast('✅ Skeleton 15 bones verified \| 22-bone armature created...')` | `showToast('✅ Skeleton 15 bones verified \| 15-bone armature created (ARP web — khac rig hero 64 xuong)...')` — giữ phần còn lại của toast. |

Thêm ghi chú 1 dòng vào panel ARP (gần dòng 296): `Rig hero 64 xuong (procedural) — ARP web 15 xuong (skin that cho mesh import).`

### §8.3. Weight ngón cho ARP (khi vòng ARP-64 làm sau)

Quy ước đã ghi trong file rig (`RIG64_WEIGHTS.arp`, §5): mesh ngón tương lai
0,75 xương đốt + 0,25 xương cha tại khớp; ngón chân 0,7 ToeBase + 0,3 Foot;
cột sống 0,5/0,3/0,2 theo cao độ; top-4 joint/đỉnh, chuẩn hoá tổng = 1.
Ngón virtual hiện tại weight 0 — không skin gì cả.

## §9. Đổi key xương trong evaluator — bảng 8 cặp + phạm vi chính xác

### §9.1. Bảng đổi tên (áp cho MỌI chỗ liệt kê ở §9.2 — toàn từ, không đổi chuỗi con)

| Key cũ (17 xương) | Key mới (64 xương) |
|---|---|
| `leftUpperArm` | `leftArm` |
| `leftLowerArm` | `leftForeArm` |
| `rightUpperArm` | `rightArm` |
| `rightLowerArm` | `rightForeArm` |
| `leftThigh` | `leftUpLeg` |
| `leftShin` | `leftLeg` |
| `rightThigh` | `rightUpLeg` |
| `rightShin` | `rightLeg` |

Các key còn lại **giữ nguyên**: `hips`, `spine`, `spine1`, `spine2` (mới),
`neck`, `head`, `leftHand`, `rightHand`, `leftFoot`, `rightFoot`, `cape`, `weapon`.
**CẤM** tìm-thay mù toàn file: các chuỗi cũ còn xuất hiện trong
`RETARGET_MAPS` cũ (§5 thay toàn khối), `BONE_REFERENCE` cũ (§4 thay toàn khối),
comment, và log — chỉ đổi trong phạm vi §9.2.

### §9.2. Phạm vi (đã đếm bằng grep trên file gốc)

| Vị trí | Dòng | Số chỗ | Ghi chú |
|---|---|---|---|
| `updateAllIKChains` | 4192–4202 | 8 | Xem §7.3 (đã cho new text đầy đủ) |
| `evaluateAnimationAtFrame` | 4247–4358 | ~30 (`bones.*`) | Các nhánh idle/walk/run/combat/... — chỉ đổi key, giữ nguyên mọi góc xoay (đã kiểm: travel tay lệch 0,00% — xem §11) |
| `V5_SPECIAL` handlers + `evaluateV5ClipAtFrame` | 6299–10991 | 135 (`v5SetRot('...')`) | Kể cả `V5_SPECIAL['lie_down']` (dòng 10981–10991) |
| `applyNLALayers` | 7119–7144 | 5 (`bones.*` + `blend('leftUpperArm', ...)`) | Dòng 7140–7144: `blend('leftUpperArm', ...)` → `blend('leftArm', ...)` + 4 dòng `if (bones.leftUpperArm)` tương tự |
| `applyMocapFrameToRig` | 6888–6923 | ~10 | Hàm dùng `setArmRot`/`setLegRot` với key cũ — đổi theo bảng §9.1; `bones.leftFoot/rightFoot` giữ nguyên |
| `v52MocapIkTick` | 9062–9064 | 4 | Xem §7.4 (đã cho new text) |
| `v5SetFootIK` (dòng 6256) | — | 0 | Chỉ dùng `ikTargets` + `bones.leftFoot/rightFoot` — **không đổi** |

### §9.3. Cột sống 3 đốt — P1 (tùy chọn, không bắt buộc cho vòng này)

Evaluator cũ xoay `spine` một lần (cả thân cứng). Rig mới có `spine/spine1/spine2`.
Giữ nguyên `v5SetRot('spine', ...)` vẫn đúng hình (con cháu xoay theo cứng).
Muốn thân mềm hơn: thay mỗi `v5SetRot('spine', x, y, z)` trong V5_SPECIAL bằng
3 lệnh chia đều: `v5SetRot('spine', x/3, y/3, z/3); v5SetRot('spine1', x/3, y/3, z/3);
v5SetRot('spine2', x/3, y/3, z/3);` — làm sau khi §9.2 xong và test lại, vì đổi
cả 135 chỗ là rủi ro cao. **Không** làm trong cùng commit với §9.2.

## §10. Outliner (dòng 4615) + selectBone (dòng 4658)

`populateOutliner` (dòng 4615) liệt kê `Object.keys(bones)` — với 64 xương + 8 handle,
cây sẽ dài gấp ~4 lần. Việc phải làm:
1. **Nhóm/collapse:** gom xương ngón dưới `leftHand/rightHand` (mặc định thu gọn),
   gom `spine/spine1/spine2/neck/head` dưới `hips`. Xương ngón hiển thị với icon
   khác (màu tím 0xc084fc, khớp gizmo trong builder) + nhãn `(ao)` để user không
   tưởng là xương deform thật.
2. **Pole target:** thêm 4 pole target vào outliner (nhóm "IK / Pole"), cho phép
   chọn + kéo (khi kéo pole target, tính lại pole vector — xem §7.3(a)).
3. `selectBone` (dòng 4658): **không đổi** — dùng key, tương thích 64 xương.
   Kiểm: chọn `leftHandIndex2` trong outliner → inspector hiện đúng xương, gizmo tím.

## §11. Kiểm chứng sau tích hợp (đội tích hợp chạy, báo lại kết quả)

### §11.1. Node (không cần trình duyệt) — phải PASS hết trước khi mở trình duyệt

```bash
cd ~/workspace/Blender-studio64/rig64
node --check studio64-rig.js                 # OK (da PASS truoc tich hop)
node tools/verify-rig64.js                   # 72 PASS / 0 FAIL (da PASS)
node tools/probe-builder.js                  # 12 PASS / 0 FAIL (THREE r128 that)
node tools/probe-ik-fix.js                   # Fix B: sai so end 0,0 mm; pole +0,152/+0,127 m
```

### §11.2. Trình duyệt (Pages, kiểm trên máy tính trước — user test lại bằng điện thoại)

1. Mở trang: không lỗi console đỏ; `BONE_REFERENCE.length === 64`;
   OSD hiện `Bones: 64`; outliner đếm `64 Bones`.
2. Rest pose: gối **thẳng** (không gập ngược ~11° như bản cũ — bằng chứng solver
   §7.2 đã áp); đáy bàn chân chạm sàn (không lơ lửng ~4 cm).
3. Kéo IK target tay/chân: khớp giữa gập **đúng phía pole** (gối về trước, khuỷu
   về sau); kéo pole target đổi được hướng gập.
4. Chạy preset idle 2,0 s và walk 2,0 s: travel tay **lệch 0,00%** so với rig cũ
   (số tham chiếu: idle tay trái 0,1474 m, tay phải 0,1302 m; walk tay 1,3216 m);
   đáy chân idle ≥ −0,001 m, walk ≥ −0,004 m (nếu có guard §7.5: ≥ 0,000 m).
5. Import 1 file GLB Mixamo 65 xương: map 64/65 (chỉ `HeadTop_End` null);
   clip chạy đủ ngón (không rớt track ngón).
6. Self-test trong trang (nút Diagnostics): tất cả check §4.3 PASS, kể cả
   `rig64: ...` (26+ check từ file rig).
7. Chọn hình tay FIST trong panel (nếu có UI hand form): đầu ngón giữa → lòng
   bàn tay ~12 mm (chưa chạm hẳn — xem §12.3, không phải lỗi tích hợp).

### §11.3. Điện thoại (user kiểm cuối, qua Pages)

Mở Pages trên TECNO SPARK 20: trang load, rig 64 xương hiển thị, preset idle/walk
chạy, không lỗi đỏ. (Không dùng localhost/desktop-only — quy ước phone-first.)

## §12. Lỗi còn tồn + việc chưa làm (ghi rõ cho parent)

1. **Solver IK gốc ngược pole** — đã có bản sửa xác minh (§7.2). Nếu đội tích hợp
   quên §7.2, rig mới vẫn gập ngược gối ở rest. Đây là mục bắt buộc #1.
2. **Walk xuyên sàn −4 mm** (không guard) / −20 mm worst-case — guard §7.5 (P2).
3. **FIST chưa chạm hẳn lòng bàn tay** (12,1 mm vs chuẩn chibi ~8 mm) — ngón là
   xương ảo trên nắm đấm sphere; cần rebuild bàn tay có mesh ngón thật mới đo
   đúng (kết luận đội hand-real-analysis). Không phải lỗi tích hợp.
4. **CRANE/little DIP 75° vs 0,67×PIP = 64°** — 1 cảnh báo trong 12 hình tay,
   chấp nhận được (đầu ngón chụm lại).
5. **SWORD1/PRESS là suy ra/ước lượng** (không có trong `hand_forms.json` gốc) —
   đã đánh dấu `derived`/`estimated` trong file rig; khi có mocap tay thật thì
   hiệu chuẩn lại.
6. **Chưa kiểm bằng trình duyệt thật** — mọi số trong spec này đo bằng Node +
   THREE r128 headless. Cần §11.2 + §11.3 sau tích hợp.
7. **ARP vẫn 15 xương** (§8) — vòng riêng nếu muốn ARP-64 + skin weight ngón.
8. **`v53ApplyRetargetFrame` vẫn copy quaternion local** — ngoài phạm vi; ghi chú
   trong code, không sửa trong vòng này.
9. **"Skinning: Active" ở OSD (dòng 528)** vẫn là mỹ từ (rig hero không có
   SkinnedMesh; mesh cứng parent 100% vào pivot). Tùy chọn: đổi thành
   `Skinning: Rigid` khi sửa dòng 528 — không bắt buộc.
10. **§2.2 `boneVisualsList`** — file rig chưa trả field này; đội tích hợp chọn
    (a) hoặc (b) trước khi áp §2.1 (không giữ cả hai).

## Phụ lục — File giao trong vòng này

| File | Nội dung |
|---|---|
| `rig64/studio64-rig.js` | Rig 64 xương + builder + IK fixed + hand forms + self-check (UMD) |
| `rig64/BONE-LIST-64.md` | 64 tên xương + % đo được + map tóm tắt + kiểm chứng |
| `rig64/tools/verify-rig64.js` | Kiểm độc lập 72 check (Node) |
| `rig64/tools/probe-builder.js` | Kiểm builder bằng THREE r128 thật (12 check) |
| `rig64/tools/probe-ik-sign.js` | Tái hiện lỗi solver gốc bằng THREE thật |
| `rig64/tools/probe-ik-fix.js` | Xác minh Fix A + Fix B |
| `rig64/tools/gen-finger-rest.js` | Sinh vị trí nghỉ 40 xương ngón (công thức Bvh) |
| `integration/RIG-SPEC.md` | File này |
| `integration/BONE_REFERENCE-64.txt` | Literal thay thế §4.1 (64 hàng) |
| `integration/RETARGET_MAPS-64.txt` | Literal thay thế §5.1 (mixamo 64, cmu 19, unirig 21, arp 21) |
