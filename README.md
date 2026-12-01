# BlenderWeb Studio Pro v5.1 — PixiJS Studio Pro Blender

Engine 3D + 2D chạy ngay trong trình duyệt (điện thoại / máy tính): Auto-Rig Pro AI,
52 clip chuyển động (thêm sói 4 chân, rồng, drone), trích pose 3D từ video thật
(MediaPipe), retarget Mixamo / CMU / UniRig / ARP, NLA layers, facial rig giả lập,
Export Pro (GLB thật + FBX qua Blender), Claude Pro Chat local, và 7 script Python
chạy thật trên Blender 5.1 để ra file FBX thật.

## Cấu trúc

```
Blender/
├── index.html                  # Trang landing kiểu blender.org (hero cam #ea7600)
├── studio.html                 # Studio Pro v5 — file chính (Three r128 + PixiJS 7.3.2)
├── README.md                   # File này
└── scripts/
    ├── auto_rig_pro_blender51.py        # Armature 35 xương (1.8 m) + skin heatmap + IK
    ├── bvh_to_fbx_mocap.py              # BVH (CMU/mocap) -> retarget -> FBX
    ├── video_mocap_import_blender51.py  # BVH do Studio xuất từ video -> FBX
    ├── fix_elbow_knee.py                # Sửa khuỷu/gối bị xoắn sau retarget
    ├── glb_to_fbx_blender51.py          # [v5.1] GLB do Studio xuất -> FBX 7.4 thật (bake_anim, --mixamo-names)
    └── archetype_rigs_blender51.py      # [v5.1] Rig sói 26 xương / rồng 26 xương / drone 14 xương + clip bake thật
```

`studio.html` được mở rộng từ file gốc v4.3 (3236 dòng): giữ nguyên toàn bộ hàm/ID
cũ, chỉ thêm workspace/tab/panel và code JS mới. v5: Motion Library 49 clip, Mocap
Video, Blender Python, NLA & Layers, Retarget, Render, thanh công cụ mobile +
joystick ảo. v5.1 (học từ 2 file user upload `export_fbx.html` + `mcpClaude.html`):
Export Pro, 3 archetype (sói/rồng/drone), Claude Pro Chat local, Text-to-Motion,
2 script Python mới.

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
| Mocap Video | Upload video .mp4/.webm/.mov → MediaPipe PoseLandmarker trích pose 33 điểm từng frame (30 fps) → map về rig 22 xương → clip `VideoMocap`. Đo thật: số frame, presence TB, góc khuỷu/gối min–max, travel cổ tay/bàn chân (m). Xuất BVH + FBX JSON. |
| Blender Python | 7 script `.py` thật (nội dung giống hệt file trong `scripts/`), nút Copy + Download từng script. |
| Export Pro | Preset Unity/Unreal/Mixamo/Blender/Godot, 3 mode GLB (full/rig_only/anim_only) bằng GLTFExporter thật + AnimationClip bake thật, preflight đếm tris thật, lịch sử xuất (localStorage), checklist Mixamo. FBX thật chỉ qua script Blender. |
| Claude Pro Chat | Chat local rule-based (KHÔNG gọi API Claude, KHÔNG cần key): nhận từ khóa sói/rồng/drone/người → chọn archetype + clip + sinh script bpy. Text-to-Motion: từ khóa Việt/Anh → clip. Nút Push bpy → Blender MCP gọi fetch thật (timeout 2s) và báo thật khi không thấy MCP. |
| Motion Library | 52 clip (9 cũ + 43 mới, thêm `quad_gallop` sói phi nước đại, `dragon_fly` rồng vỗ cánh, `drone_scan` drone quét radar — solver thật trên viewport), mỗi clip có mô tả chuyển động dài bằng tiếng Việt + keyframe thật bằng xoay xương (sin/cos + phase đặc biệt). |
| NLA & Layers | Track Base / UpperBody / Face / Additive, Add/Mute/Solo, blend weight áp dụng thật khi phát; Facial rig 12 slider (giả lập bằng head/spine — facial thật cần shape key trong Blender). |
| Retarget | Source Mixamo 65 / CMU 31 / UniRig 34 / ARP 22, bảng map tên xương, đo travel trước–sau, cảnh báo limb-dead. |
| Render | Chụp ảnh viewport PNG, turntable 8 góc (8 file PNG). |

## Quy trình video → FBX thật

1. Trong Studio: workspace **Mocap Video** → upload video → “Trích pose từng frame”
   → “Xuất BVH” được `VideoMocap.bvh`.
2. Trên máy có Blender 5.1:
   `blender --background --python scripts/video_mocap_import_blender51.py -- --bvh VideoMocap.bvh --rig arp_rig_35.blend --out VideoMocap.fbx`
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
  có Blender + `uvx blender-mcp`; trên điện thoại không dùng được MCP localhost.
  Trên điện thoại, hãy tải script `.py` rồi chạy trong Blender trên máy tính.
