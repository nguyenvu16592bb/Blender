# TEST-SPEC — Tích hợp bộ test RigClaude ext8 vào studio.html

- **Ngày:** 2026-12-05. **Đội viết:** đội 2/5 (cập nhật bộ test). **Đội nhận:** đội tích hợp studio.html.
- **Trạng thái bộ test:** ĐÃ XONG, kiểm bằng CPython (xem §1). Đội tích hợp CHỈ sửa `studio.html` theo spec này — KHÔNG sửa `scripts/`, KHÔNG sửa `RigPython.html`, KHÔNG đổi ngưỡng/rule nào.
- **KHÔNG đẩy GitHub, KHÔNG giao file/link cho user** (quy định vòng này).

## 1. Bộ test mới nhất — con số chuẩn (đo thật, không tin số ghi trong UI cũ)

| Mục | Số đo |
|---|---|
| Phiên bản bộ test | **ext8 / 2026-12-05** (đợt 4) |
| Tổng luật (cách đếm tác giả) | **730 luật = 700 mục list DIAG + 18 luật ext3 thật + 12 luật ext8** (347 GEN + 15 BOSS + 31 ext + 45 ext2 + 18 ext3 + 96 ext4 + 71 ext5 + 35 ext6 + 60 ext7 + **12 ext8**) |
| Đếm độc lập theo ID phát ra (`R.add`/`R.grade`) | **677 ID duy nhất** (665 cũ + 12 ID `GEN_IK_*`) — thấp hơn 730 vì nhiều mục DIAG là chẩn đoán theo số đo, không phát ID riêng |
| Nhóm | **44 nhóm** (43 cũ + **`IK`** mới) |
| Nhóm IK — 12 luật `GEN_IK_*` | chains / pole_calib / pole_stability / snap / bake / reach / foot_slide / floor_pen / copy_rot / limit_rot / finger_driver / summary |
| Lệnh `rigclaude.py` | **59** (cũ ghi 58 — thiếu `fix-rounds`) |
| File `.py` RigPython nạp | **11 file** (`rigclaude.py`, `rigclaude_test.py`, `rigclaude_test_ext.py` … `ext8.py`, `rigclaude_fix_rounds.py`) |
| Nguồn nhóm IK | Bvh **V9** (`~/workspace/Bvh/v9-ikfk-control/src/11_tests.js`, hàm `runV9` + `selfCheck` của 5 module CTRLBONES / IKPOLE / IKFKBLEND / FOOTLOCK / CONSTRAINTS) — chỉ đọc, không copy code |
| **V10 Bvh đang chạy — KHÔNG DÙNG code V10** | V10 là vòng đang chạy song song, code dở, chưa kiểm. Mọi tham chiếu trong spec này chỉ tới V9. Nếu thấy code V10 trong repo Bvh thì bỏ qua. |

### Kiểm chứng đã chạy (CPython, `rigclaude_test.run()`, fps=15, không render ảnh)

| File | Trước (bộ đóng băng `test-frozen/`) | Sau (bộ mới) |
|---|---|---|
| `test-frozen/baseline.glb` (1 clip) | **CRASH** `TypeError` tại `rigclaude_test.py:5964` (`min_gap=None`) — mất toàn bộ báo cáo | **Chạy trọn vẹn, không crash:** 659 mục, điểm cũ 88, điểm mới 88, FAIL 17 / WARN 39 / PASS 381 / INFO 222; nhóm IK 12 mục (chains PASS, pole_calib WARN 11,6 mm, bake PASS 2,98 mm, snap PASS 0,00 mm, summary PASS 89) |
| `hoathuongTL_rigged_4clips_v2.glb` (4 clip) | 745 mục, điểm cũ 76 / mới 66, FAIL 92 / WARN 92 / PASS 373 / INFO 188; 4 FP sống: `GEN_3A_forearm_twist` FAIL −172°, `GEN_3A_bake_check` FAIL 3 clip lệch, `GEN_AS_com_height_guard` WARN 0,44×H, `GEN_AS_root_on_rails` WARN 4 đoạn | **757 mục** (745 + 12 IK đúng), điểm cũ **76** / mới **66** (không đổi — nhóm IK trọng số 0,01), FAIL **95** / WARN **92** / PASS **377** / INFO **193**; 4 FP đều về INFO; nhóm IK 12 mục: chains PASS 4, pole_calib WARN 11,6 mm, **pole_stability FAIL 70°**, **bake FAIL 97,13 mm**, snap PASS 0,00 mm, reach WARN 1,000×, **foot_slide FAIL 36,7 mm**, floor_pen PASS 0,7 mm, copy_rot PASS 0 khớp, **limit_rot FAIL +108°**, finger_driver INFO (4 ngón, không frame nào PIP >20°), summary **FAIL 36**. 4 FAIL mới của IK là đo thật (xác minh độc lập: khuỷu Attack lệch mặt phẳng gập 41 mm TB ngay tại góc tốt nhất; toe–foot lệch hướng nghỉ TB 64° ở Run, max 128°) — không phải artifact |

### 4 false positive đã sửa (không xóa rule khỏi danh sách đếm — vẫn phát 1 mục INFO/ rule)

| Rule | Sửa ở | Lý do (ghi trong code) |
|---|---|---|
| `GEN_3A_forearm_twist` | `scripts/rigclaude_test_ext5.py` (~dòng 1667) | Bug tọa độ: đo lẫn xoay toàn chuỗi tay, không phải xoắn trục cẳng tay. Thay thế: PHYS-33/34 (góc geodesic) |
| `GEN_3A_bake_check` | `scripts/rigclaude_test_ext5.py` (~dòng 1433) | GLB không có clip nguồn nên không đo được "bake-exact"; toe-height chỉ là proxy tư thế |
| `GEN_AS_com_height_guard` | `scripts/rigclaude_test_ext4.py` (~dòng 563) | COM mean theo tư thế (tấn/cúi/quỳ hợp lệ). Thay thế: PHYS-06 (range theo chu kỳ) |
| `GEN_AS_root_on_rails` | `scripts/rigclaude_test_ext4.py` (~dòng 695) | Sàn p10 + tư thế giữ trên không gây báo sai. Thay thế: PHYS-23/25 |

### Crash đã sửa

- `scripts/rigclaude_test.py:5964` — guard `min_gap is None` cho cả detail string (file < 2 clip).
- `run()` — bọc `try/except` cho **23 hàm check gốc** (audit ghi 20 — đếm thật là 23 lời gọi: `check_structure` … `check_anim_ext`); lỗi 1 check chỉ ghi 1 dòng INFO `X.core.<tên hàm>` rồi chạy tiếp. `check_rig`/`check_animations` lỗi thì fallback `seg,dom = {},{}` / `worst = []`.

## 2. Nguyên tắc tích hợp (đọc trước khi sửa)

1. **studio.html KHÔNG chứa bộ test** (audit §2.1: 0 rule) và **không được nhúng bộ test vào studio.html** — bộ test sống ở `RigPython.html` + `scripts/` (Pyodide). Studio chỉ cần: (a) nút/panel MỞ `RigPython.html`, (b) hiển thị đúng phiên bản + số rule + tên nhân vật, (c) kiểm tra nhanh file test có đủ không (fetch HEAD).
2. **Không chạy Pyodide trong studio.html.** Không thêm loader Pyodide thứ hai (nặng, trùng với `RigPython.html`). Nút "Chạy test" = mở `RigPython.html` (tab mới hoặc iframe cùng thư mục — xem §3.2).
3. **Tên nhân vật đang kiểm** lấy từ state sẵn có: `state.activeModelName` (tên file/model đã import; xem dòng 5281) — fallback `state.activePreset` (preset hero/mecha/slime, dòng 3196). KHÔNG hardcode tên nhân vật, KHÔNG bịa tên file.
4. **Số rule hiển thị phải là số đo được** (§1), ghi kèm cách đếm để không trộn số như trước: `730 luật = 700 mục list + 18 ext3 + 12 ext8`.
5. Mọi chuỗi kiểm tra nhanh dùng `fetch(..., {method:'HEAD'})` tương đối (`RigPython.html`, `scripts/rigclaude_test_ext8.py`) — trang mở bằng `file://` sẽ fail fetch (đã ghi trong `RigPython.html`); hiển thị lỗi thật, không toast "verified" giả (xem audit §3.1 về toast giả của nút Auto-Rig).

## 3. Từng chỗ sửa trong studio.html (12.955 dòng — số dòng theo bản audit 2026-12-05)

### 3.1 Menu trên — link RigPython (dòng 317–320)

Old text (dòng 317–320, giữ nguyên class):

```html
            <a href="RigPython.html" title="RigClaude — chạy test rig/animation GLB ngay trong trình duyệt (Pyodide) hoặc gửi file cho Muse chạy hộ" class="px-2 py-0.5 rounded hover:bg-blender-hover text-amber-300 font-medium flex items-center space-x-1">
                <i class="fa-solid fa-vial-circle-check text-[10px]"></i>
                <span>RigClaude</span>
            </a>
```

New text — chỉ đổi `title` + nhãn (ghi rõ bản ext8 + 730 luật; KHÔNG đổi `href`, KHÔNG đổi class):

```html
            <a href="RigPython.html" title="RigClaude ext8 (2026-12-05) — chạy test rig/animation GLB ngay trong trình duyệt (Pyodide): 44 nhóm / 730 luật (700 mục list + 18 ext3 + 12 ext8 nhóm IK), hoặc gửi file cho Muse chạy hộ" class="px-2 py-0.5 rounded hover:bg-blender-hover text-amber-300 font-medium flex items-center space-x-1">
                <i class="fa-solid fa-vial-circle-check text-[10px]"></i>
                <span>RigClaude · 730 luật</span>
            </a>
```

### 3.2 Panel mới — thêm section "RigClaude Test (ext8)" vào `prop-panel-python` (dòng 1040–1050)

Vị trí: CUỐI panel `prop-panel-python`, ngay TRƯỚC dòng đóng `</div>` của panel (sau nút `Tai tat ca 16 script (.py)` — nút `v52DownloadAllPy()`, dòng ~1049).

Old text (cuối panel, dòng ~1047–1050):

```html
                        <div class="space-y-2" id="py-scripts-list"></div>
                        <button onclick="v52DownloadAllPy()" class="w-full py-1.5 bg-yellow-600 hover:bg-yellow-500 text-white font-semibold rounded text-[11px]">Tai tat ca 16 script (.py)</button>
                    </div>
```

New text — chèn block sau nút download, TRƯỚC `</div>` đóng panel:

```html
                        <div class="space-y-2" id="py-scripts-list"></div>
                        <button onclick="v52DownloadAllPy()" class="w-full py-1.5 bg-yellow-600 hover:bg-yellow-500 text-white font-semibold rounded text-[11px]">Tai tat ca 16 script (.py)</button>
                        <div class="border-t border-blender-border pt-2 mt-2">
                            <div class="flex items-center justify-between">
                                <span class="font-semibold text-[11px] text-white">RigClaude Test — ext8 (2026-12-05)</span>
                                <span id="v5-rigtest-ver" class="text-[9px] bg-amber-950 text-amber-300 px-1.5 rounded font-mono">44 nhóm · 730 luật</span>
                            </div>
                            <p class="text-[10px] text-blender-muted leading-relaxed mt-1">730 luật = 700 mục list + 18 ext3 + 12 ext8 (nhóm IK: pole/snap/bake/foot-lock/FLOOR/constraint/driver ngón, thích ứng từ V9 Bvh — KHÔNG dùng V10). Bộ test chạy ở <b>RigPython.html</b> (Pyodide), không chạy trong trang này.</p>
                            <div id="v5-rigtest-model" class="text-[10px] font-mono text-cyan-300 mt-1">Nhân vật đang kiểm: (chưa nạp model — import GLB/FBX hoặc chọn preset)</div>
                            <div id="v5-rigtest-status" class="bg-blender-card border border-blender-border rounded p-2 text-[10px] font-mono leading-relaxed text-blender-muted mt-1">Chưa kiểm file test. Bấm "Kiểm tra file test" để fetch HEAD RigPython.html + scripts/rigclaude_test_ext8.py.</div>
                            <div class="flex gap-1 mt-2">
                                <button onclick="v5OpenRigTest()" class="flex-1 py-1.5 bg-amber-600 hover:bg-amber-500 text-white font-semibold rounded text-[11px]">Mở RigPython — Chạy test</button>
                                <button onclick="v5CheckRigTestFiles()" class="flex-1 py-1.5 bg-blender-input hover:bg-blender-hover border border-blender-border rounded text-[11px] font-semibold">Kiểm tra file test</button>
                            </div>
                            <label class="flex items-center gap-1 mt-2 text-[10px] text-blender-muted"><input type="checkbox" id="v5-rigtest-inline"> Nhúng RigPython ngay dưới đây (iframe, cần mở trang qua HTTP)</label>
                            <div id="v5-rigtest-frame-wrap" class="hidden mt-2"><iframe id="v5-rigtest-frame" src="" class="w-full rounded border border-blender-border" style="height:520px"></iframe></div>
                        </div>
                    </div>
```

Hàm JS mới — thêm vào block JS chính, ngay SAU hàm `v52DownloadAllPy()` (tìm bằng grep `function v52DownloadAllPy`):

```js
        // RigClaude Test ext8 — chi mo trang test + kiem tra file, KHONG chay Pyodide o day.
        function v5RigTestModelName() {
            return (typeof state !== 'undefined' && state.activeModelName) ? state.activeModelName
                : ((typeof state !== 'undefined' && state.activePreset) ? ('preset: ' + state.activePreset) : '(chưa nạp model — import GLB/FBX hoặc chọn preset)');
        }
        function v5RefreshRigTestModel() {
            const el = document.getElementById('v5-rigtest-model');
            if (el) el.textContent = 'Nhân vật đang kiểm: ' + v5RigTestModelName();
        }
        function v5OpenRigTest() {
            v5RefreshRigTestModel();
            if (document.getElementById('v5-rigtest-inline') && document.getElementById('v5-rigtest-inline').checked) {
                const w = document.getElementById('v5-rigtest-frame-wrap');
                const f = document.getElementById('v5-rigtest-frame');
                if (w && f) { w.classList.remove('hidden'); if (!f.src) f.src = 'RigPython.html'; }
            } else {
                window.open('RigPython.html', '_blank');
            }
        }
        async function v5CheckRigTestFiles() {
            const el = document.getElementById('v5-rigtest-status');
            v5RefreshRigTestModel();
            const files = ['RigPython.html', 'scripts/rigclaude_test.py', 'scripts/rigclaude_test_ext8.py', 'scripts/rigclaude.py'];
            const lines = [];
            for (const f of files) {
                try { const r = await fetch(f, { method: 'HEAD' }); lines.push((r.ok ? '✓ ' : '✗ ') + f + ' — HTTP ' + r.status); }
                catch (e) { lines.push('✗ ' + f + ' — KHÔNG TẢI ĐƯỢC (' + e.message + '). Mở trang qua HTTP (GitHub Pages / python -m http.server), không dùng file://.'); }
            }
            lines.push('Bộ test ext8: 44 nhóm / 730 luật (700 list + 18 ext3 + 12 ext8). Nhóm IK chạy ở RigPython.html.');
            if (el) el.innerHTML = lines.join('<br>');
        }
```

Bổ sung — gọi `v5RefreshRigTestModel()` ở 2 chỗ đã có (KHÔNG viết lại logic nạp model):
- Cuối `loadExternal3DFile` / `onLoaded` (dòng ~3693): sau khi gán tên file import xong, thêm 1 dòng `if (typeof v5RefreshRigTestModel === 'function') v5RefreshRigTestModel();`
- Cuối `loadPresetAnimation` (dòng ~5042): thêm cùng 1 dòng (đổi preset thì tên nhân vật đổi theo).
- Nếu không tìm được đúng điểm chèn trong 2 hàm trên thì gọi trong `switchPropTab('python')` thay thế (khi mở tab Python thì refresh tên) — ghi rõ lựa chọn đã dùng trong báo cáo tích hợp.

### 3.3 `v5RunDiagnostics()` — thêm 2 dòng kiểm tra bộ test (dòng 7924–7951)

Anchor chính xác (đã đọc): sau dòng kiểm Python scripts trong hàm.

Old text (dòng ~7937):

```js
            ok('Python scripts', Object.keys(PY_SCRIPTS).length >= 4, Object.keys(PY_SCRIPTS).length + ' script: ' + Object.keys(PY_SCRIPTS).join(', '));
```

New text — chèn NGAY SAU dòng trên (giữ nguyên các dòng còn lại của hàm):

```js
            ok('Python scripts', Object.keys(PY_SCRIPTS).length >= 4, Object.keys(PY_SCRIPTS).length + ' script: ' + Object.keys(PY_SCRIPTS).join(', '));
            ok('RigClaude Test ext8', true, '44 nhóm / 730 luật (700 list + 18 ext3 + 12 ext8, nhóm IK) — chạy ở RigPython.html, không chạy trong trang này');
            ok('Nhan vat dang kiem', true, v5RigTestModelName());
```

Ghi chú: 2 dòng này là THÔNG TIN (luôn `true`), không phải kiểm tra pass/fail thật — kiểm tra file thật nằm ở nút "Kiểm tra file test" (§3.2). KHÔNG được đổi thành `ok(..., cond)` với điều kiện giả (xem audit §3.1 về toast "verified" giả).

### 3.4 `v5SelfTest()` — thêm kiểm tra file test tồn tại (dòng 7952 trở đi)

Anchor: trong hàm `v5SelfTest()`, sau khối kiểm panel (dòng ~7956: `['prop-panel-mocap', 'prop-panel-python', ...].forEach(...)`) — thêm kiểm tra async bằng fetch HEAD. Vì `v5SelfTest` hiện là hàm đồng bộ, đổi chữ ký thành `async function v5SelfTest()` và thêm đoạn sau dòng kiểm panel:

Old text (đầu hàm, dòng 7952–7955):

```js
        function v5SelfTest() {
            const el = document.getElementById('v5-selftest');
            const checks = [];
            function ck(name, cond) { checks.push((cond ? 'PASS' : 'FAIL') + ' — ' + name); return cond; }
            let pass = 0, total = 0;
```

New text:

```js
        async function v5SelfTest() {
            const el = document.getElementById('v5-selftest');
            const checks = [];
            function ck(name, cond) { checks.push((cond ? 'PASS' : 'FAIL') + ' — ' + name); return cond; }
            let pass = 0, total = 0;
            async function ckFile(name, url) {
                total++;
                try { const r = await fetch(url, { method: 'HEAD' }); if (ck(name + ' ton tai (HTTP ' + r.status + ')', r.ok)) pass++; }
                catch (e) { checks.push('FAIL — ' + name + ' khong tai duoc (' + e.message + ')'); }
            }
```

Và thêm 2 lời gọi `await ckFile(...)` NGAY TRƯỚC dòng tổng kết cuối hàm (tìm dòng `el.innerHTML` / `pass + '/' + total` cuối `v5SelfTest` — chèn trước nó):

```js
            await ckFile('RigPython.html (bo test ext8: 44 nhom / 730 luat)', 'RigPython.html');
            await ckFile('scripts/rigclaude_test_ext8.py (nhom IK, 12 luat)', 'scripts/rigclaude_test_ext8.py');
```

Cảnh báo: nút gọi hàm ở dòng 2923 là `onclick="v5SelfTest()"` — hàm async vẫn chạy được qua onclick (promise bị bỏ qua, kết quả ghi vào `#v5-selftest` khi fetch xong). KHÔNG đổi onclick. Nếu trang mở bằng `file://`, fetch fail là ĐÚNG (hiển thị FAIL thật + ghi chú mở qua HTTP) — không được bắt lỗi rồi báo PASS.

### 3.5 KHÔNG sửa

- `v51RunPreflight()` (dòng 8532) + nút dòng 1412: giữ nguyên (đếm tris/clip trước khi xuất FBX — không liên quan bộ test).
- `PY_SCRIPTS` (dòng ~7332): KHÔNG thêm `rigclaude_test*.py` vào chuỗi nhúng (16 script Blender là đủ; bộ test chạy qua `RigPython.html`, không qua `blender --background`).
- `BONE_REFERENCE` / self-test `length === 22` (dòng 7968) / text "Bones: 22" (dòng 528, 620): KHÔNG sửa trong vòng này (thuộc vòng rig 64 xương, audit §6.1). Chỉ ghi chú: self-test vẫn PASS nhờ hàng `cape` trùng — đã biết, không phải việc của vòng test.
- `RETARGET_MAPS`, `solveTwoBoneIK`, pole vector cố định: KHÔNG sửa (thuộc vòng retarget/IK — công thức đúng chỉ có trong script Blender nhúng, audit §4.3).

## 4. Kiểm thử chấp nhận (đội tích hợp tự chạy trên trình duyệt thật, qua HTTP)

1. Mở `studio.html` qua HTTP (GitHub Pages hoặc `python -m http.server`) — KHÔNG dùng `file://`.
2. Menu trên hiện `RigClaude · 730 luật`; title hover ghi `ext8 (2026-12-05) … 44 nhóm / 730 luật`.
3. Tab Blender Python → section "RigClaude Test — ext8" hiện: `44 nhóm · 730 luật`, tên nhân vật đúng file/preset đang mở (đổi preset/import file khác → tên đổi theo).
4. Bấm "Kiểm tra file test" → 4 dòng `✓` (RigPython.html, rigclaude_test.py, rigclaude_test_ext8.py, rigclaude.py). Xóa/đổi tên tạm `scripts/rigclaude_test_ext8.py` → phải hiện `✗` thật (không báo PASS giả), rồi khôi phục file.
5. Bấm "Mở RigPython — Chạy test" → mở `RigPython.html` (tab mới, hoặc iframe nếu tick ô nhúng). Trong `RigPython.html`: pill ghi `44 nhóm`, nút chạy ghi `đủ 44 nhóm`, mục 03 ghi `44 nhóm / 730 luật`, bảng lệnh ghi `59 lệnh`.
6. Bấm "Chay kiem tra" (diagnostics, dòng 2918) → có 2 dòng mới: `RigClaude Test ext8 … 44 nhóm / 730 luật` và `Nhan vat dang kiem …` đúng tên.
7. Bấm "Chay self-test" (dòng 2923) → có thêm 2 dòng PASS `RigPython.html … ton tai` và `rigclaude_test_ext8.py … ton tai`.
8. Chạy 1 file GLB mẫu trong `RigPython.html` → nhóm `IK` xuất hiện trong bảng nhóm với 12 mục (không crash, không nhóm trống).
9. Không có lỗi đỏ (pageerror) mới trong console; các nút/dòng cũ vẫn chạy như trước (diagnostics, self-test, preflight).

## 5. Rủi ro / ghi chú cho đội tích hợp

- `RigPython.html` phải nằm CÙNG thư mục với `studio.html` và `scripts/` (fetch tương đối) — nếu deploy tách thư mục thì fetch HEAD sẽ fail thật; khi đó sửa đường dẫn tương đối ở §3.2/§3.4, không được hardcode domain.
- Thời gian chạy test trong trình duyệt chậm ~5× so với CPython (ghi trong `RigPython.html` mục 03) — nút mở trang không chờ kết quả; không thêm spinner giả.
- `diagnosis_rules.json` trong `scripts/` vẫn ghi `total: 718` — file dữ liệu này CHƯA được cập nhật lên 730 trong vòng này (đội 2/5 ghi nhận là việc còn tồn; đội tích hợp KHÔNG tự sửa số này nếu không biết quy trình sinh file).
- Bộ đóng băng `~/workspace/hoathuongTL-work/test-frozen/` là chuẩn đối chiếu — KHÔNG sửa rule/threshold trong đó (đội tích hợp không đụng tới).
- Nếu `v5SelfTest` đổi thành async gây lỗi ở chỗ khác gọi nó (grep `v5SelfTest(` — chỉ có nút dòng 2923), thì giữ nguyên hàm đồng bộ và chạy `ckFile` không await (ghi kết quả khi fetch xong), KHÔNG được bỏ kiểm tra file.
