# BlenderWeb Studio Pro v5 — PixiJS Studio Pro Blender

Engine 3D + 2D chạy ngay trong trình duyệt (điện thoại / máy tính): Auto-Rig Pro AI,
49 clip chuyển động, trích pose 3D từ video thật (MediaPipe), retarget Mixamo / CMU /
UniRig / ARP, NLA layers, facial rig giả lập, và 4 script Python chạy thật trên
Blender 5.1 để ra file FBX thật.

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
    └── fix_elbow_knee.py                # Sửa khuỷu/gối bị xoắn sau retarget
```

`studio.html` được mở rộng từ file gốc v4.3 (3236 dòng): giữ nguyên toàn bộ hàm/ID
cũ, chỉ thêm workspace/tab/panel và code JS mới (Motion Library 49 clip, Mocap Video,
Blender Python, NLA & Layers, Retarget, Render, thanh công cụ mobile + joystick ảo).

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
| Blender Python | 4 script `.py` thật (nội dung giống hệt file trong `scripts/`), nút Copy + Download từng script. |
| Motion Library | 49 clip (9 cũ + 40 mới), mỗi clip có mô tả chuyển động dài bằng tiếng Việt + keyframe thật bằng xoay xương (sin/cos + phase đặc biệt). |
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

## Giới hạn nói thật

- MediaPipe chạy qua CDN jsdelivr — mất mạng thì không trích được pose, Studio sẽ
  báo lỗi thật bằng tiếng Việt, không bịa số liệu.
- BVH từ video chỉ có rotation suy từ hướng đoạn xương (không đo được twist);
  không có ngón tay; clip chỉ chuyển động thân/tay/chân.
- Facial trên web là giả lập (head/spine scale/rotate); facial thật cần shape key
  trong Blender.
- File “FBX JSON” xuất từ Studio **không phải** file `.fbx` thật — nó là JSON trung
  gian để script Python đọc rồi xuất FBX thật trong Blender.
