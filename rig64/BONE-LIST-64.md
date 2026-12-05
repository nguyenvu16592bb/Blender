# BONE-LIST-64 — Danh sách 64 xương rig Studio64

Nguồn duy nhất: `rig64/studio64-rig.js` (`RIG64_BONES`) — bảng dưới sinh bằng máy từ file
đó (`node -e ...`), không chép tay. Mọi rest rotation = identity (0,0,0); hệ tọa độ Y-up,
mét, mặt trước +Z, trái = +X.

## 0. Quyết định (tóm tắt)

- **64 = 41 xương Mixamo gốc + 24 (Middle/Ring/Pinky 4 đốt/ngón × 2 tay) − 1 xương End
  thừa (HeadTop_End)**. KHÔNG áp Standard 64 của Bvh nguyên dạng (lý do đầy đủ trong
  header `studio64-rig.js` §0: khung 27 khớp T-pose không khớp chibi này; DETAIL8 không
  có clip nào điều khiển; ngón Standard 64 chỉ 3 đốt/không đốt ngọn, gãy tương thích
  với bản đồ tay 72 bài + bài 45s).
- **Weapon + cape giữ nguyên, KHÔNG tính vào 64** (tổng pivot trong `bones` = 66;
  + weaponTip Object3D = 67 key). Đếm live lọc theo `userData.rig64 === true`.
- **40 xương ngón là XƯƠNG ẢO (virtual, weight 0)**: tay hero là nắm đấm sphere, không
  có hình học ngón tách riêng (quy ước Bvh 78_armature.js). Pose được (hand forms),
  không deform mesh, không bịa là ngón thật.

## 1. Bảng 64 xương (rest world đo được)

| # | key | Tên hiển thị | Mixamo | Cha | Rest world (m) | Dài (m) | Loại |
|---:|---|---|---|---|---|---|---|
| 1 | hips | Bone_Hips (Root) | Hips | characterRoot | (0.000, 0.920, 0.000) | 0.22 | root |
| 2 | spine | Bone_Spine | Spine | hips | (0.000, 1.040, 0.000) | 0.12 | spine |
| 3 | spine1 | Bone_Spine1 | Spine1 | spine | (0.000, 1.160, 0.000) | 0.12 | spine |
| 4 | spine2 | Bone_Spine2 | Spine2 | spine1 | (0.000, 1.280, 0.000) | 0.08 | spine |
| 5 | neck | Bone_Neck | Neck | spine2 | (0.000, 1.360, 0.000) | 0.08 | neck |
| 6 | head | Bone_Head | Head | neck | (0.000, 1.440, 0.000) | 0.35 | head |
| 7 | leftShoulder | Bone_Shoulder.L | LeftShoulder | spine2 | (0.060, 1.340, 0.000) | 0.22 | shoulder |
| 8 | leftArm | Bone_Arm.L | LeftArm | leftShoulder | (0.280, 1.340, 0.000) | 0.26 | arm |
| 9 | leftForeArm | Bone_ForeArm.L | LeftForeArm | leftArm | (0.280, 1.080, 0.000) | 0.25 | arm |
| 10 | leftHand | Bone_Hand.L | LeftHand | leftForeArm | (0.280, 0.830, 0.000) | 0.11 | hand |
| 11 | leftHandThumb1 | Bone_HandThumb1.L | LeftHandThumb1 | leftHand | (0.276, 0.817, 0.020) | 0.022 | finger (ảo) |
| 12 | leftHandThumb2 | Bone_HandThumb2.L | LeftHandThumb2 | leftHandThumb1 | (0.267, 0.805, 0.036) | 0.0187 | finger (ảo) |
| 13 | leftHandThumb3 | Bone_HandThumb3.L | LeftHandThumb3 | leftHandThumb2 | (0.257, 0.795, 0.049) | 0.0154 | finger (ảo) |
| 14 | leftHandThumb4 | Bone_HandThumb4.L | LeftHandThumb4 | leftHandThumb3 | (0.247, 0.788, 0.058) | 0.01 | finger (ảo) |
| 15 | leftHandIndex1 | Bone_HandIndex1.L | LeftHandIndex1 | leftHand | (0.280, 0.779, 0.009) | 0.0264 | finger (ảo) |
| 16 | leftHandIndex2 | Bone_HandIndex2.L | LeftHandIndex2 | leftHandIndex1 | (0.273, 0.754, 0.009) | 0.0176 | finger (ảo) |
| 17 | leftHandIndex3 | Bone_HandIndex3.L | LeftHandIndex3 | leftHandIndex2 | (0.264, 0.739, 0.009) | 0.0143 | finger (ảo) |
| 18 | leftHandIndex4 | Bone_HandIndex4.L | LeftHandIndex4 | leftHandIndex3 | (0.255, 0.728, 0.009) | 0.01 | finger (ảo) |
| 19 | leftHandMiddle1 | Bone_HandMiddle1.L | LeftHandMiddle1 | leftHand | (0.280, 0.779, 0.003) | 0.027984 | finger (ảo) |
| 20 | leftHandMiddle2 | Bone_HandMiddle2.L | LeftHandMiddle2 | leftHandMiddle1 | (0.273, 0.752, 0.003) | 0.018656 | finger (ảo) |
| 21 | leftHandMiddle3 | Bone_HandMiddle3.L | LeftHandMiddle3 | leftHandMiddle2 | (0.263, 0.736, 0.003) | 0.015158 | finger (ảo) |
| 22 | leftHandMiddle4 | Bone_HandMiddle4.L | LeftHandMiddle4 | leftHandMiddle3 | (0.254, 0.725, 0.003) | 0.01 | finger (ảo) |
| 23 | leftHandRing1 | Bone_HandRing1.L | LeftHandRing1 | leftHand | (0.280, 0.779, -0.003) | 0.025872 | finger (ảo) |
| 24 | leftHandRing2 | Bone_HandRing2.L | LeftHandRing2 | leftHandRing1 | (0.273, 0.754, -0.003) | 0.017248 | finger (ảo) |
| 25 | leftHandRing3 | Bone_HandRing3.L | LeftHandRing3 | leftHandRing2 | (0.265, 0.739, -0.003) | 0.014014 | finger (ảo) |
| 26 | leftHandRing4 | Bone_HandRing4.L | LeftHandRing4 | leftHandRing3 | (0.256, 0.729, -0.003) | 0.01 | finger (ảo) |
| 27 | leftHandPinky1 | Bone_HandPinky1.L | LeftHandPinky1 | leftHand | (0.280, 0.779, -0.009) | 0.021648 | finger (ảo) |
| 28 | leftHandPinky2 | Bone_HandPinky2.L | LeftHandPinky2 | leftHandPinky1 | (0.274, 0.758, -0.009) | 0.014432 | finger (ảo) |
| 29 | leftHandPinky3 | Bone_HandPinky3.L | LeftHandPinky3 | leftHandPinky2 | (0.267, 0.746, -0.009) | 0.011726 | finger (ảo) |
| 30 | leftHandPinky4 | Bone_HandPinky4.L | LeftHandPinky4 | leftHandPinky3 | (0.260, 0.737, -0.009) | 0.01 | finger (ảo) |
| 31 | rightShoulder | Bone_Shoulder.R | RightShoulder | spine2 | (-0.060, 1.340, 0.000) | 0.22 | shoulder |
| 32 | rightArm | Bone_Arm.R | RightArm | rightShoulder | (-0.280, 1.340, 0.000) | 0.26 | arm |
| 33 | rightForeArm | Bone_ForeArm.R | RightForeArm | rightArm | (-0.280, 1.080, 0.000) | 0.25 | arm |
| 34 | rightHand | Bone_Hand.R | RightHand | rightForeArm | (-0.280, 0.830, 0.000) | 0.11 | hand |
| 35 | rightHandThumb1 | Bone_HandThumb1.R | RightHandThumb1 | rightHand | (-0.276, 0.817, 0.020) | 0.022 | finger (ảo) |
| 36 | rightHandThumb2 | Bone_HandThumb2.R | RightHandThumb2 | rightHandThumb1 | (-0.267, 0.805, 0.036) | 0.0187 | finger (ảo) |
| 37 | rightHandThumb3 | Bone_HandThumb3.R | RightHandThumb3 | rightHandThumb2 | (-0.257, 0.795, 0.049) | 0.0154 | finger (ảo) |
| 38 | rightHandThumb4 | Bone_HandThumb4.R | RightHandThumb4 | rightHandThumb3 | (-0.247, 0.788, 0.058) | 0.01 | finger (ảo) |
| 39 | rightHandIndex1 | Bone_HandIndex1.R | RightHandIndex1 | rightHand | (-0.280, 0.779, 0.009) | 0.0264 | finger (ảo) |
| 40 | rightHandIndex2 | Bone_HandIndex2.R | RightHandIndex2 | rightHandIndex1 | (-0.273, 0.754, 0.009) | 0.0176 | finger (ảo) |
| 41 | rightHandIndex3 | Bone_HandIndex3.R | RightHandIndex3 | rightHandIndex2 | (-0.264, 0.739, 0.009) | 0.0143 | finger (ảo) |
| 42 | rightHandIndex4 | Bone_HandIndex4.R | RightHandIndex4 | rightHandIndex3 | (-0.255, 0.728, 0.009) | 0.01 | finger (ảo) |
| 43 | rightHandMiddle1 | Bone_HandMiddle1.R | RightHandMiddle1 | rightHand | (-0.280, 0.779, 0.003) | 0.027984 | finger (ảo) |
| 44 | rightHandMiddle2 | Bone_HandMiddle2.R | RightHandMiddle2 | rightHandMiddle1 | (-0.273, 0.752, 0.003) | 0.018656 | finger (ảo) |
| 45 | rightHandMiddle3 | Bone_HandMiddle3.R | RightHandMiddle3 | rightHandMiddle2 | (-0.263, 0.736, 0.003) | 0.015158 | finger (ảo) |
| 46 | rightHandMiddle4 | Bone_HandMiddle4.R | RightHandMiddle4 | rightHandMiddle3 | (-0.254, 0.725, 0.003) | 0.01 | finger (ảo) |
| 47 | rightHandRing1 | Bone_HandRing1.R | RightHandRing1 | rightHand | (-0.280, 0.779, -0.003) | 0.025872 | finger (ảo) |
| 48 | rightHandRing2 | Bone_HandRing2.R | RightHandRing2 | rightHandRing1 | (-0.273, 0.754, -0.003) | 0.017248 | finger (ảo) |
| 49 | rightHandRing3 | Bone_HandRing3.R | RightHandRing3 | rightHandRing2 | (-0.265, 0.739, -0.003) | 0.014014 | finger (ảo) |
| 50 | rightHandRing4 | Bone_HandRing4.R | RightHandRing4 | rightHandRing3 | (-0.256, 0.729, -0.003) | 0.01 | finger (ảo) |
| 51 | rightHandPinky1 | Bone_HandPinky1.R | RightHandPinky1 | rightHand | (-0.280, 0.779, -0.009) | 0.021648 | finger (ảo) |
| 52 | rightHandPinky2 | Bone_HandPinky2.R | RightHandPinky2 | rightHandPinky1 | (-0.274, 0.758, -0.009) | 0.014432 | finger (ảo) |
| 53 | rightHandPinky3 | Bone_HandPinky3.R | RightHandPinky3 | rightHandPinky2 | (-0.267, 0.746, -0.009) | 0.011726 | finger (ảo) |
| 54 | rightHandPinky4 | Bone_HandPinky4.R | RightHandPinky4 | rightHandPinky3 | (-0.260, 0.737, -0.009) | 0.01 | finger (ảo) |
| 55 | leftUpLeg | Bone_Thigh.L | LeftUpLeg | hips | (0.110, 0.860, 0.000) | 0.36 | leg |
| 56 | leftLeg | Bone_Shin.L | LeftLeg | leftUpLeg | (0.110, 0.500, 0.000) | 0.4 | leg |
| 57 | leftFoot | Bone_Foot.L | LeftFoot | leftLeg | (0.110, 0.100, 0.000) | 0.18 | foot |
| 58 | leftToeBase | Bone_ToeBase.L | LeftToeBase | leftFoot | (0.110, 0.020, 0.100) | 0.07 | toe |
| 59 | leftToe_End | Bone_Toe_End.L | LeftToe_End | leftToeBase | (0.110, 0.020, 0.170) | 0.01 | toe |
| 60 | rightUpLeg | Bone_Thigh.R | RightUpLeg | hips | (-0.110, 0.860, 0.000) | 0.36 | leg |
| 61 | rightLeg | Bone_Shin.R | RightLeg | rightUpLeg | (-0.110, 0.500, 0.000) | 0.4 | leg |
| 62 | rightFoot | Bone_Foot.R | RightFoot | rightLeg | (-0.110, 0.100, 0.000) | 0.18 | foot |
| 63 | rightToeBase | Bone_ToeBase.R | RightToeBase | rightFoot | (-0.110, 0.020, 0.100) | 0.07 | toe |
| 64 | rightToe_End | Bone_Toe_End.R | RightToe_End | rightToeBase | (-0.110, 0.020, 0.170) | 0.01 | toe |

## 2. Xương gắn thêm (ngoài 64 — giữ nguyên từ rig cũ)

ATTACHMENTS (ngoài 64):
- weapon | Bone_Weapon_Blade | cha rightHand | local [0, -0.05, 0.06] | len 0.75
- cape | Bone_Cape | cha spine2 | local [0, 0.08, -0.15] | len 0.55

## 3. IK target (4) + pole target (4, mới)

IK TARGETS:
- leftFootIK | IK_Target_Foot.L | [0.13, 0.1, 0] | ik
- rightFootIK | IK_Target_Foot.R | [-0.13, 0.1, 0] | ik
- leftHandIK | IK_Target_Hand.L | [0.36, 0.85, 0.15] | ik
- rightHandIK | IK_Target_Hand.R | [-0.36, 0.88, 0.22] | ik
- leftKneePole | IK_Pole_Knee.L | [0.11, 0.5, 0.45] | pole
- rightKneePole | IK_Pole_Knee.R | [-0.11, 0.5, 0.45] | pole
- leftElbowPole | IK_Pole_Elbow.L | [0.28, 1.08, -0.45] | pole
- rightElbowPole | IK_Pole_Elbow.R | [-0.28, 1.08, -0.45] | pole

Pole target đặt trên tia pháp tuyến của mặt phẳng gập, qua khớp giữa, ở rest — nên
pole vector hiệu chuẩn TRÙNG vector cố định cũ: chân (0,0,1), tay (0,0,-1).
(CẢNH BÁO: solver gốc của trang đặt khớp giữa NGƯỢC phía pole — xem §6.)

## 4. Số đo (đo theo NẾP GẬP MESH của nhân vật này — KHÔNG copy số nhân vật khác)

| Mục | Số đo | Cách đo |
|---|---|---|
| Cao tổng | 1,81 m (ornament 1,88 m) | đỉnh box đầu Y 1,63 + 0,18 |
| Đầu | 0,36 m = **19,9%** | box đầu 0,36 / 1,81 |
| Hông | Y 0,92 = **50,8%** | vị trí hips |
| Vai | Y 1,34 = **74,0%**; rộng 0,56 m | vị trí upperArm |
| **Khuỷu** | Y 1,08 = **51,0% chiều dài tay** (0,26/0,51); 59,7% chiều cao | ranh giới cylinder tay trên [1,34–1,08] / cẳng tay [1,08–0,83] |
| **Gối** | Y 0,50 = **47,4% chiều dài chân** (0,36/0,76); 27,6% chiều cao | ranh giới cylinder đùi [0,86–0,50] / ống chân [0,50–0,10] |
| Cổ chân | Y 0,10 | ống chân mới 0,40 m |
| Đáy bàn chân | **Y 0,00 — ĐÃ SỬA lơ lửng ~4 cm** | ống chân 0,36 → 0,40; cổ chân 0,14 → 0,10; mesh box giữ nguyên |
| Tay (vai→cổ tay) | 0,51 m | 0,26 + 0,25 |
| Chân (hông→cổ chân) | 0,76 m | 0,36 + 0,40 |
| Thân (hông→đỉnh đầu) | 0,89 m | 1,81 − 0,92 |
| Tay (cổ tay→đầu ngón giữa) | 0,109 m (thiết kế 0,11; cong nghỉ rút ngắn hình chiếu) | cổ tay → Middle4 |

Lưu ý: gối 47,4% gần trùng khuỷu tangnhan1 47,3% là **TRÙNG NGẪU** (khác khớp, khác
nhân vật) — số này đo từ nếp gập mesh trang này, không copy.

## 5. Map xương (tóm tắt — đầy đủ trong `studio64-rig.js` §6)

MAPS:
- mixamo: 64/65 cap; unmapped: HeadTop_End
- legacy17: 17/17 cap; unmapped: khong
- cmu: 19/31 cap; unmapped: khong
- unirig: 21/34 cap; unmapped: khong
- arp: 21/22 cap; unmapped: khong

- mixamo 64/65: chỉ `HeadTop_End` không map (end marker đã bỏ, xem §0).
- legacy17 17/17: key cũ → key mới (`leftUpperArm`→`leftArm`, `leftLowerArm`→`leftForeArm`,
  `leftThigh`→`leftUpLeg`, `leftShin`→`leftLeg`, còn lại giữ nguyên key).
- cmu 19, unirig 21, arp 21: đã tách nhiều-về-một thành 1–1 (Neck, Shoulder, ToeBase riêng).

## 6. Kiểm chứng (Node, `tools/verify-rig64.js` — 72/72 PASS)

- Đủ 64 xương, key/tên không trùng, cha tồn tại, cha trước con, dài gizmo khớp hình học.
- Rest world khớp cộng dồn local độc lập; đối xứng L/R sai số 0,00 mm.
- Ngón tay: 40 xương, đều virtual; vị trí khớp công thức Bvh viết riêng + 8 giá trị vàng
  tính tay (sai số < 0,5 mm); cổ tay → đầu ngón giữa 108,7 mm.
- IK (solver ĐÃ SỬA, xem `RIG-SPEC.md` §7): chân tới (0,13; 0,25; 0,30) sai số 0,0 mm,
  pole-side +0,152 m; tay tới (0,45; 1,10; 0,25) sai số 0,0 mm, pole-side +0,127 m;
  rest: sai số 0,0 mm, gập 0,0°.
- Clip cũ idle/walk 60f @30fps: travel tay trái/phải lệch **0,00%** so với rig cũ 17 xương;
  travel chân cùng bậc độ lớn (idle 0,20→0,14 m; walk 1,98→2,10 m — chân mới bám target
  tốt hơn); đáy chân idle: cũ 0,019 m → mới −0,000 m; walk: cũ 0,020 m → mới −0,004 m.
- Hình tay FIST: đầu ngón giữa → lòng bàn tay 12,1 mm (chuẩn thật 0–5 mm, chibi ×1,5 ≈ 8 mm);
  REST: 80,8 mm (chuẩn ~88 mm).

## 7. Lỗi còn tồn (ghi rõ, không giấu)

1. **Solver IK gốc của trang bị ngược dấu pole** (đo bằng THREE r128 thật): gối về −Z dù
   pole +Z; khuỷu về +Z dù pole −Z; tay lệch đầu mút 128 mm khi target lệch mặt phẳng Y–Z;
   rest gập gối ~11,5° do `maxLen ×0,995`. ĐÃ CÓ bản sửa xác minh trong `RIG-SPEC.md` §7
   (đội tích hợp áp dụng; rig file đã chứa `solveTwoBoneIKFixed`).
2. **Walk: đáy chân thấp nhất −4 mm** (xuyên sàn nhẹ khi hông hạ + chân sau) — hệ quả của
   ống chân dài thêm; đề xuất guard ở evaluator (xem `RIG-SPEC.md` §7 cuối).
3. **FIST chưa chạm hẳn lòng bàn tay** (12,1 mm vs chuẩn chibi ~8 mm) — do ngón là xương ảo
   trên nắm đấm sphere, chưa có mesh ngón thật để đo chính xác; cần rebuild bàn tay mới
   đo được đúng (như kết luận đội hand-real-analysis).
4. **CRANE/little DIP 75° vs 0,67×PIP = 64°** (lệch 11°) — 1 cảnh báo duy nhất trong 12 hình
   tay; chấp nhận được (đầu ngón phải chụm lại), ghi rõ trong file.
5. **Chưa kiểm bằng trình duyệt thật** — mọi số trên đo bằng Node + THREE r128 headless;
   cần đội tích hợp chạy thử trên Pages + điện thoại (xem `RIG-SPEC.md` §9).
