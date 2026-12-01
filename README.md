# BlenderWeb Studio Pro v5.3 — PixiJS Studio Pro Blender

Engine 3D + 2D chạy ngay trong trình duyệt (điện thoại / máy tính): Auto-Rig Pro AI,
102 clip chuyển động (52 cũ + 50 mới: thêm Idle thở sâu/ngó quanh/mệt/cảnh giác, di chuyển, chiến đấu, võ thuật/wuxia, archetype), trích pose 3D từ video thật
(MediaPipe), retarget Mixamo / CMU / UniRig / ARP, NLA layers, facial rig giả lập,
Export Pro (GLB thật + FBX qua Blender), Claude Pro Chat local, và 9 script Python
chạy thật trên Blender 5.1 để ra file FBX thật.

v5.2 thêm: Mocap target Human/Sói/Rồng/Drone + Mocap → IK + Mocap → Object,
panel FBX Mọi Cách (FBX ASCII 7.4 đầy đủ — chưa kiểm bằng Blender thật),
panel Blender MCP thật (ahujasid/mcp-for-blender, 12 tool), ARP AI+ (ngón tay
30, mắt, twist, IK/FK), Claude API thật (nhập key, chỉ lưu localStorage),
import GLB nén meshopt tự động giải nén (xem mục v5.2 bên dưới), mọi panel
cuộn được + nút thu gọn sidebar trên màn hình hẹp.

v5.3 thêm: **Animation Table** (bảng Dope Sheet: tìm kiếm/lọc/sắp xếp, playlist,
xuất batch JSON, thêm vào NLA, xóa clip import/mocap, timeline scrub chung, blend
sang clip khác), **xem animation GLB + FBX** (FBXLoader r128 — đúng bản three r128
của studio — liệt kê + phát từng clip, báo rõ file chỉ có mesh / lỗi FBX thật),
**mocap video dùng cho mọi animation** (lưu thành clip, blend bằng slider, retarget
sang model GLB/FBX vừa import, gán làm Idle/Run/Attack mặc định), **State Machine**
(Idle→Walk→Run→Jump→Attack, thêm/sửa/xóa state + transition, chạy thử bằng phím
W/Shift+W/Space/Click + log thời gian thật). Xem mục v5.3 bên dưới.

## Cấu trúc

```
Blender/
├── index.html                  # Trang landing kiểu blender.org (hero cam #ea7600)
├── studio.html                 # Studio Pro v5 — file chính (Three r128 + PixiJS 7.3.2)
├── README.md                   # File này
└── scripts/
    ├── auto_rig_pro_blender51.py        # Armature 72 xương (1.8 m) + skin heatmap + IK + ngón tay/mắt/twist
    ├── bvh_to_fbx_mocap.py              # BVH (CMU/mocap) -> retarget -> FBX
    ├── video_mocap_import_blender51.py  # BVH do Studio xuất từ video -> FBX
    ├── fix_elbow_knee.py                # Sửa khuỷu/gối bị xoắn sau retarget
    ├── glb_to_fbx_blender51.py          # [v5.1] GLB do Studio xuất -> FBX 7.4 thật (bake_anim, --mixamo-names)
    ├── bvh_to_fbx_blender51.py          # [v5.2] BVH -> FBX thật (import BVH, đổi tên Mixamo tùy chọn, xuất FBX bake)
    └── fbx_ascii_check_blender51.py     # [v5.2] Kiểm file FBX ASCII đầy đủ do Studio xuất bằng Blender thật
    └── archetype_rigs_blender51.py      # [v5.1] Rig sói 26 xương / rồng 26 xương / drone 14 xương + clip bake thật
```

`studio.html` được mở rộng từ file gốc v4.3 (3236 dòng): giữ nguyên toàn bộ hàm/ID
cũ, chỉ thêm workspace/tab/panel và code JS mới. v5: Motion Library 49 clip, Mocap
Video, Blender Python, NLA & Layers, Retarget, Render, thanh công cụ mobile +
joystick ảo. v5.1 (học từ 2 file user upload `export_fbx.html` + `mcpClaude.html`):
Export Pro, 3 archetype (sói/rồng/drone), Claude Pro Chat local, Text-to-Motion,
2 script Python mới.

## v5.3 — mới (2026-12-01, chưa push)

- **Thư viện clip 52 → 102 (thêm 50 clip thật):** Idle 16 (thêm thở sâu, ngó
  quanh, mệt, cảnh giác, ngồi bệt, cầu nguyện, run lạnh, vươn vai, đọc sách,
  ngáp), Di chuyển 16 (thêm khập khiễng, chạy nước rút, nhảy 2 lần, đi ngồi
  xồm, lặn xuống nước, đi lùi, nhảy xa), Chiến đấu 30 (thêm lăn né, chém 2 tay,
  đá vòng, đấm liên hoàn, đỡ khiên, gạt đỡ, né trái/phải, đá cao, cùi chỏ,
  phản đòn), Võ thuật 6 (thêm đá xoay lốc), Phép thuật 4, Cảm xúc 12 (thêm
  reo mừng, nhún vai), Hành động 10 (thêm vỗ tay, bê thùng), Archetype 8
  (thêm sói phi chậm, rồng bay lên/đáp xuống, drone bắn/lượn). Mỗi clip mới có
  mô tả tiếng Việt ≥3 câu + params thật + 3 giai đoạn + 2 mục kiểm tra; 13
  clip có hàm special riêng (nhảy 2 lần, lăn né, chém nặng, combo 4, đá vòng,
  đấm liên hoàn, gạt đỡ, múa quyền/kiếm/gậy, phi thân, chưởng, nằm xuống).
- **Animation Table (tab mới):** bảng Dope Sheet liệt kê tất cả clip — cột
  chọn, tên, nhóm, nguồn (built-in/GLB/FBX/mocap), thời lượng (s), frames, số
  xương/track, tốc độ, loop, trạng thái. Tìm kiếm theo tên, lọc theo
  nhóm/nguồn, sắp xếp theo tên/thời lượng, chọn nhiều clip phát playlist nối
  tiếp, xuất batch JSON, thêm clip đã chọn vào track NLA, xóa clip
  import/mocap (clip built-in không xóa được — bảng báo rõ). Thống kê tổng ở
  đầu bảng đếm thật từ thư viện lúc render. Bảng cuộn được (class v52-scroll),
  dùng được trên màn hình 390px (cuộn ngang, hàng cao đủ bấm), có nút thu gọn.
- **Timeline scrub chung:** thanh trượt kéo từng frame của clip đang phát,
  hiện frame hiện tại/tổng frame, Play/Pause, slider tốc độ 0.1–2x, toggle
  Loop, nút Blend sang clip khác (chọn clip đích + thời gian blend ms, nội suy
  quaternion thật). Clip procedural loop theo vòng endFrame; clip GLB/FBX dùng
  LoopRepeat/LoopOnce theo toggle.
- **Xem animation GLB + FBX:** import file .glb/.fbx ở mục Import Model — clip
  trong file được liệt kê trong mục "Clip từ file GLB / FBX" của Animation
  Table (tên file nguồn, tên clip, fps, frames, số track, số xương), bấm Phát
  để xem, Lưu để ghi nhớ thông tin, Xóa để gỡ khỏi bảng. FBX dùng **FBXLoader
  r128** (đúng bản three r128 của studio, không trộn bản three khác). File FBX
  chỉ có mesh (không anim) báo rõ "file này không có animation, chỉ có mesh".
  File FBX quá mới hoặc hỏng báo lỗi thật kèm lý do, không bịa clip. Nút "Thử
  phát clip FBX đầu tiên" phát ngay clip FBX đầu tiên nếu có.
- **Mocap Video dùng cho mọi animation:** clip mocap trích từ video có thể
  (a) phát trực tiếp trên mọi rig target (người/sói/rồng/drone); (b) lưu thành
  clip trong thư viện (đặt tên, gán nhóm Idle/Run/Attack...); (c) trộn (blend)
  với clip có sẵn bằng slider 0–100%; (d) xuất BVH/JSON/GLB như clip thường;
  (e) retarget sang model GLB/FBX vừa import (map xương theo tên, khớp nào
  không map được liệt kê rõ). Nút "Mocap → trạng thái": gán clip mocap vừa
  trích làm Idle/Run/Attack mặc định của State Machine.
- **State Machine:** bảng trạng thái mặc định Idle → Walk → Run → Jump →
  Attack, mỗi state có clip, tốc độ, loop, thời gian chuyển (ms). Nút "Chạy
  thử State Machine": nhân vật tự chuyển state theo phím W (đi), Shift+W
  (chạy), Space (nhảy), Click chuột lên viewport (tấn công); đứng yên 2s tự về
  Idle; hết clip không loop tự về Idle. Hiện state hiện tại + log chuyển state
  (giờ thật, trigger, blend ms). Thêm/sửa/xóa state và transition (từ state →
  tới state + trigger) bằng form ngay dưới bảng. Ghi rõ trong UI: state machine
  lái các clip có sẵn (procedural), không phải AI nhận diện hành động.
- **Giới hạn thật v5.3:** phát clip GLB/FBX import, State Machine và bảng
  Animation Table **chưa được kiểm trên trình duyệt thật / điện thoại thật**
  (máy build không có trình duyệt) — cần kiểm trên điện thoại sau khi push.
  Clip GLB/FBX chỉ phát được khi model của nó đang load. Clip mocap lưu thành
  clip chỉ giữ dữ liệu pose trong phiên làm việc hiện tại (không lưu vĩnh viễn
  xuống file). Retarget mocap dùng map tên xương — model đặt tên xương kiểu lạ
  sẽ map được ít.

## v5.2 — mới (2026-12-01, chưa push)
- **Mocap mở rộng:** chọn target Human / Sói / Rồng / Drone (bảng map landmark
  riêng + ghi rõ khớp nào không map được); Mocap → IK (cổ tay/cổ chân làm IK
  target thật qua solveTwoBoneIK, toggle + slider influence, đo travel + cảnh
  báo limb-dead); Mocap → Object (root motion theo hông, turret theo tay phải,
  xuất clip object riêng JSON/BVH).
- **FBX Mọi Cách:** panel mới liệt kê 5 đường xuất — GLB thật + script Blender;
  BVH → FBX (script mới `bvh_to_fbx_blender51.py`); **FBX ASCII 7.4 đầy đủ**
  (writer mới: Geometry/Vertices/PolygonVertexIndex/Normals/UV + Skin/Cluster +
  BindPose + AnimationStack/Curve bake từ clip đang phát + Connections) —
  **chưa kiểm bằng Blender thật** (máy build không có Blender), chỉ kiểm cấu
  trúc bằng validator trong Studio + script `fbx_ascii_check_blender51.py`;
  **không gọi là "chuẩn Mixamo"**; FBX qua MCP; batch nhiều clip GLB/JSON
  (FBX batch vẫn cần Blender).
- **Blender MCP thật:** panel mới theo README repo `ahujasid/mcp-for-blender`
  (cài `uvx mcp-for-blender setup`, addon nghe localhost:9876, giao thức JSON
  qua TCP socket — không phải HTTP, web trên điện thoại không gọi trực tiếp
  được), nút kiểm tra báo kết quả thật (timeout 2s), Command Builder cho 12
  tool thật (sinh code bpy + lệnh JSON `{type, params}` + prompt Claude).
- **ARP AI+:** ngón tay 30 xương, mắt (eye/brow/jaw), twist cẳng tay/chân,
  pole target, IK/FK switch thật (nội suy trong viewport), stretchy IK,
  mirror pose (cả archetype), symmetrize weights (heuristic), corrective
  shape keys giả lập (shape key thật cần Blender).
- **Claude API thật:** mục Settings trong panel Claude Chat — nhập key
  (password, chỉ lưu localStorage trên trình duyệt của user, không ghi vào
  file/GitHub, không đưa vào lịch sử xuất), chọn model, max_tokens, system
  prompt chuyên rig/bpy; nút gọi `POST api.anthropic.com/v1/messages`; lỗi
  hiện đúng mã 401/402/429/mạng-CORS; code bpy/JSON trả về có nút áp dụng vào
  studio. Không có key mẫu trong code. Key API trả tiền theo token, khác gói
  Claude Pro.
- **Import GLB nén meshopt (v5.2b):** file gltfpack (VD file Drive 1davB937:
  40.245.564 B, `extensionsRequired` = KHR_mesh_quantization +
  EXT_meshopt_compression, BIN chunk chỉ có buffer 0) được giải nén **tự động
  trước khi đưa cho GLTFLoader** bằng MeshoptDecoder từ CDN jsdelivr
  (meshoptimizer@0.25, file tự chứa wasm base64); dequantize normal BYTE →
  float32 (tôn trọng byteStride), tính lại min/max POSITION, bỏ
  extensionsRequired. Đã kiểm bằng file gốc: decode đúng 4 bufferView,
  POSITION/NORMAL/TEXCOORD/indices khớp từng byte với file đã sửa của parent,
  POS min/max khớp, indices max 38710 < 38711 verts, gltf-transform validate:
  **No errors found**. Mục "Import chẩn đoán" trong panel Mocap Video ghi lại
  mỗi lần import: tên file, byte, extensionsRequired, số mesh/skin/anim/tris
  đo được, lỗi (nếu có). Nếu CDN không tải được hoặc decode lỗi thì báo lỗi
  thật, không báo thành công giả.
- **Panel cuộn được:** mọi panel phải có class `v52-scroll`; nút thu gọn/mở
  sidebar trên màn hình ≤768px; hàm `v52AuditPanels()` đếm trong self-test.
- **Python:** 9 script (thêm 2 script mới ở trên); `auto_rig_pro_blender51.py`
  lên 72 xương; nội dung trong `PY_SCRIPTS` khớp hệt file `scripts/`.



## Cách mở từ điện thoại (sau khi push lên GitHub)

1. Push thư mục này lên repo `nguyenvu16592bb/Blender` (chỉ push file text
   `.html/.py/.md` — **không** push file `.glb/.fbx` nặng).
2. Trên GitHub: Settings → Pages → Source: Deploy from a branch → Branch `main`,
   thư mục `/` (root) → Save.
3. Đợi 1–2 phút, mở trên điện thoại:
   `https://nguyenvu16592bb.github.io/Blender/` (landing) hoặc
   `https://nguyenvu16592bb.github.io/Blender/studio.html` (vào thẳng Studio).
4. Không dùng localhost — mọi link đều là GitHub Pages, mở được trực tiếp từ
   trình duyệt điện thoại.

## Các workspace mới trong Studio

| Workspace | Nội dung |
|---|---|
| Mocap Video | Upload video .mp4/.webm/.mov → MediaPipe PoseLandmarker trích pose 33 điểm từng frame (30 fps) → map về rig 22 xương → clip `VideoMocap`. Đo thật: số frame, presence TB, góc khuỷu/gối min–max, travel cổ tay/bàn chân (m). Xuất BVH + FBX JSON. v5.2: chọn target Human/Sói/Rồng/Drone, Mocap → IK 4 chain, Mocap → Object (JSON/BVH), mục Import chẩn đoán (ghi lại mỗi lần import + tự giải nén GLB meshopt). |
| Blender Python | 9 script `.py` thật (nội dung giống hệt file trong `scripts/`), nút Copy + Download từng script. |
| Export Pro | Preset Unity/Unreal/Mixamo/Blender/Godot, 3 mode GLB (full/rig_only/anim_only) bằng GLTFExporter thật + AnimationClip bake thật, preflight đếm tris thật, lịch sử xuất (localStorage), checklist Mixamo. FBX thật chỉ qua script Blender. |
| FBX Mọi Cách (v5.2) | 5 đường xuất FBX ghi rõ thật/giả: GLB thật + script Blender; BVH → FBX; FBX ASCII 7.4 đầy đủ (chưa kiểm bằng Blender thật, chỉ kiểm cấu trúc); FBX qua MCP; batch nhiều clip GLB/JSON. |
| Blender MCP (v5.2) | Cài đặt `uvx mcp-for-blender setup`, kiểm tra :9876 thật (timeout 2s), Command Builder 12 tool thật (bpy + JSON `{type, params}` + prompt Claude). Web trên điện thoại không gọi trực tiếp được MCP. |
| ARP AI+ (v5.2) | Ngón tay 30, mắt, twist, pole, IK/FK switch, stretchy IK, mirror pose, symmetrize weights (heuristic), corrective shape keys giả lập. Xương thật trong `auto_rig_pro_blender51.py` (72 xương). |
| Claude Pro Chat | Chat local rule-based (KHÔNG gọi API Claude, KHÔNG cần key) + mục Settings gọi Claude API thật (tùy chọn, nhập key, chỉ lưu localStorage): nhận từ khóa sói/rồng/drone/người → chọn archetype + clip + sinh script bpy. Text-to-Motion: từ khóa Việt/Anh → clip. Nút Push bpy → Blender MCP gọi fetch thật (timeout 2s) và báo thật khi không thấy MCP. |
| Motion Library | 102 clip (52 cũ + 50 mới v5.3: 8 Idle, 7 di chuyển, 12 chiến đấu, 6 võ thuật, 4 cảm xúc/hành động, 5 archetype), mỗi clip có mô tả chuyển động dài bằng tiếng Việt + keyframe thật bằng xoay xương (sin/cos + phase đặc biệt). |
| Animation Table (v5.3) | Bảng Dope Sheet: tìm kiếm/lọc/sắp xếp, playlist, xuất batch JSON, thêm vào NLA, xóa clip import/mocap, timeline scrub chung (frame, tốc độ 0.1–2x, loop, blend sang clip khác), thống kê tổng đếm thật. |
| Xem animation GLB/FBX (v5.3) | Import .glb/.fbx → liệt kê + phát từng clip trong file (tên file, tên clip, fps, frames, số track, số xương). FBX dùng FBXLoader r128. File chỉ có mesh báo rõ không có animation; file lỗi báo lý do thật. |
| State Machine (v5.3) | Bảng trạng thái Idle→Walk→Run→Jump→Attack (clip, tốc độ, loop, transition ms), thêm/sửa/xoa state + transition, chạy thử bằng phím W/Shift+W/Space/Click, log giờ thật. Lái clip procedural có sẵn, không phải AI nhận diện hành động. |
| Mocap đa năng (v5.3) | Clip mocap: lưu thành clip trong thư viện, blend với clip có sẵn bằng slider, retarget sang model GLB/FBX vừa import (map tên xương, khớp không map được liệt kê rõ), gán làm Idle/Run/Attack mặc định. |
| NLA & Layers | Track Base / UpperBody / Face / Additive, Add/Mute/Solo, blend weight áp dụng thật khi phát; Facial rig 12 slider (giả lập bằng head/spine — facial thật cần shape key trong Blender). |
| Retarget | Source Mixamo 65 / CMU 31 / UniRig 34 / ARP 22, bảng map tên xương, đo travel trước–sau, cảnh báo limb-dead. |
| Render | Chụp ảnh viewport PNG, turntable 8 góc (8 file PNG). |

## Quy trình video → FBX thật

1. Trong Studio: workspace **Mocap Video** → upload video → “Trích pose từng frame”
   → “Xuất BVH” được `VideoMocap.bvh`.
2. Trên máy có Blender 5.1:
   `blender --background --python scripts/video_mocap_import_blender51.py -- --bvh VideoMocap.bvh --rig arp_rig_72.blend --out VideoMocap.fbx`
   (chưa có rig thì tạo bằng `auto_rig_pro_blender51.py` trước).
3. Nếu khuỷu/gối bị xoắn sau retarget: chạy `fix_elbow_knee.py` lên file `.blend`.

## v5.1 — đã học được gì từ 2 file upload (và cái gì SAI trong file gốc)

**`export_fbx.html` (2315 dòng):**
- ĐÚNG và đã tái dùng: `exportGLB` thật bằng `THREE.GLTFExporter` (mode full/rig_only);
  `synthesizeMotionFromText` map từ khóa (đá/đấm/nhảy/chạy) → profile tham số chuyển động;
  `generateBlenderPythonCode` sinh script bpy tạo armature 17 xương + bake keyframe +
  xuất GLB/FBX bằng `bpy.ops`; tách rig riêng / animation riêng.
- SAI, đã xác minh lại dòng 1552–1580: hàm `exportFBX` CHỈ ghi header FBX 7.4 + các
  `Model LimbNode` với `Lcl Translation` — KHÔNG có Geometry, Vertices,
  PolygonVertexIndex, Deformer/Skin, AnimationCurve, Connections. File đó KHÔNG
  import được vào Blender/Mixamo/Unity dưới dạng model. Toast "chuẩn Mixamo/Tripo3D
  FBX" của file gốc là sai. Studio v5.1 KHÔNG copy hàm này; nút FBX ASCII trong
  Studio chỉ là "skeleton draft" có nhãn cảnh báo đỏ, và đường FBX thật là GLB thật
  + `glb_to_fbx_blender51.py` trong Blender.
- SAI nữa: `extractMocapFromVideo` chỉ là `setTimeout` 900ms rồi tự báo thành công
  và gán clip `kick_3_4` có sẵn — không trích pose thật từ video. Studio dùng
  MediaPipe thật (workspace Mocap Video) thay cho chỗ này.
- `generateSeparatedRigOnly` / `generateSeparatedAnimOnly` /
  `retargetSeparatedAnimToRig` trong file gốc chỉ đổi cờ + toast, không tách gì
  thật. Trong v5.1, mode rig_only thật sự clone rig rồi gỡ mesh, mode anim_only
  thật sự bake `THREE.AnimationClip` từ evaluator.

**`mcpClaude.html` (1330 dòng):**
- ĐÚNG và đã tái dùng: multi-archetype rig (human / quadruped 26 khớp / creature
  rồng cánh 6 đốt + đuôi Spline / object drone turret + 4 càng); solver
  `updateCharacterPose` theo từng archetype (gallop lệch pha, vỗ cánh, quét radar);
  `generateBlenderPythonScript` sinh bone defs theo archetype + export theo engine
  (Unity/Unreal/Godot); chat rule-based nhận từ khóa chọn archetype + clip.
- SAI, đã xác minh: file gốc KHÔNG hề có `fetch(` nào — các nút MCP chỉ đổi text
  ("MCP Ping thành công", "Đã gửi 68 dòng Python") mà không hề gọi Blender. Nút
  "kết nối MCP" chỉ lật một biến boolean. Trong v5.1, nút Ping/Push gọi `fetch`
  thật tới `http://localhost:9876` (timeout 2s, `no-cors`) và báo thật khi không thấy
  MCP; đồng thời nói rõ fetch thường KHÔNG gọi được MCP protocol — cần MCP client
  thật (Claude Desktop / `uvx blender-mcp`) trên máy tính.

## Giới hạn nói thật

- MediaPipe chạy qua CDN jsdelivr — mất mạng thì không trích được pose, Studio sẽ
  báo lỗi thật bằng tiếng Việt, không bịa số liệu.
- BVH từ video chỉ có rotation suy từ hướng đoạn xương (không đo được twist);
  không có ngón tay; clip chỉ chuyển động thân/tay/chân.
- Facial trên web là giả lập (head/spine scale/rotate); facial thật cần shape key
  trong Blender.
- File “FBX JSON” xuất từ Studio **không phải** file `.fbx` thật — nó là JSON trung
  gian để script Python đọc rồi xuất FBX thật trong Blender.
- File “FBX ASCII skeleton draft” (.fbx) trong Export Pro **không phải** FBX đầy đủ —
  chỉ có khung xương, KHÔNG import được vào Blender/Mixamo/Unity dưới dạng model.
  Nó chỉ dùng để xem cấu trúc xương bằng text.
- Claude Pro Chat trong Studio là rule-based local — KHÔNG phải Claude thật, không
  gọi API, không cần key. Nó chỉ nhận từ khóa để chọn archetype/clip có sẵn.
- Nút Blender MCP chỉ thử kết nối tới `localhost:9876` — MCP chỉ chạy trên máy tính
  có Blender + `uvx mcp-for-blender`; trên điện thoại không dùng được MCP localhost.
  Trên điện thoại, hãy tải script `.py` rồi chạy trong Blender trên máy tính.

- File “FBX ASCII 7.4 đầy đủ” do Studio v5.2 xuất **chưa được kiểm bằng Blender
  thật** (máy build không có Blender) — chỉ kiểm cấu trúc bằng validator trong
  Studio (`v52ValidateFbxText`: đếm Objects/Connections, mọi Connection trỏ tới
  ID tồn tại, KeyTime/KeyValueFloat khớp nhau) + kiểm bằng file mẫu qua Node
  (cube 8 đỉnh/12 tam giác/2 xương/3 keyframe: validator trong trình duyệt và
  validator Python độc lập đều PASS). Muốn chắc: mở trong Blender 5.1 hoặc chạy
  `scripts/fbx_ascii_check_blender51.py`. Không gọi là "chuẩn Mixamo".
- Import GLB meshopt cần mạng để tải MeshoptDecoder từ CDN jsdelivr — mất mạng
  thì decode thất bại và Studio báo lỗi thật (file không hỏng, chỉ chưa giải nén
  được). File đã giải nén rồi thì nạp thẳng không cần decoder.
- Key Claude API chỉ lưu trong localStorage trên trình duyệt của user — key trong
  trình duyệt có thể bị đọc bởi extension/page khác, chỉ dùng trên máy của mình.
  Key API trả tiền theo token, khác gói Claude Pro (gói Pro không bao gồm tiền API).
