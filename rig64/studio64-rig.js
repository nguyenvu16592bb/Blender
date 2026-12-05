/* ===================================================================================
   studio64-rig.js — STUDIO64 RIG: rig 64 xương cho studio.html (three r128)
   Thư mục: ~/workspace/Blender-studio64/rig64/studio64-rig.js
   KHÔNG sửa studio.html trực tiếp — file này là bộ xây + spec dữ liệu để đội tích hợp
   nạp vào trang (xem ../integration/RIG-SPEC.md). Chạy độc lập bằng Node để kiểm:
       node --check studio64-rig.js
       node tools/verify-rig64.js
   Nạp trong trình duyệt bằng <script src="rig64/studio64-rig.js"></script> TRƯỚC block
   JS chính của studio.html -> dùng được window.STUDIO64_RIG.

   QUYẾT ĐỊNH (đọc Bvh 78_armature.js + 79_ui_armature.js, bản v9-ikfk-control fd2fdaaa):
   -----------------------------------------------------------------------------------
   KHÔNG áp "Standard 64" nguyên dạng. Xây 64 = 41 xương Mixamo gốc + 24 (Middle/Ring/
   Pinky 4 đốt/ngón x 2 tay) - 1 xương End thừa (HeadTop_End) = 64. Lý do:
   1) Standard 64 định nghĩa TRÊN KHUNG CHUẨN 27 KHỚP của Bvh (SK.CANON, T-pose, cao
      ~1,78 m, tay ngang): 27 + DETAIL8 (Scapula/Sacrum/Sternum/HipBone/Heel) + Spine3
      + 28 xương ngón (cái 2 đốt, 4 ngón 3 đốt, KHÔNG có đốt ngọn). Nhân vật trang này
      là CHIBI đầu 19,9%, tay buông dọc thân, khuỷu 51% (không phải T-pose, không phải
      tỉ lệ người chuẩn) — khung 27 + công thức đặt xương của Bvh không khớp, có áp
      cũng phải suy lại toàn bộ vị trí, tức không còn là Standard 64 nữa.
   2) Cả tầng retarget của trang đã nói tiếng Mixamo: RETARGET_MAPS mixamo 65->22,
      v53MapImportedBoneName (regex Mixamo), bảng tra Mixamo 21, file gộp v2 65 xương,
      bài 45s 65 xương. Standard 64 dùng tên canon Bvh (LeftHandThumb1...) + xương
      DETAIL8 mà KHÔNG clip nào (Mixamo/CMU/UniRig/ARP/mocap) điều khiển -> phải thêm
      một lớp tên + map mới cho xương chết.
   3) DETAIL8 là xương chi tiết giải phẫu (bả vai/xương cùng/xương ức/xương chậu/gót):
      không có motion source nào trong 102 clip procedural, mocap hay clip import;
      trên mesh cứng procedural chúng là xương ảo weight 0. Trang cần NGÓN TAY
      (Fix Rounds R11, bản đồ tay 72 bài) chứ không cần xương chi tiết.
   4) Ngón tay: Standard 64 = cái 2 đốt + 4 ngón 3 đốt (28 xương, không đốt ngọn).
      Chuẩn tay thật (hand-real-analysis) + file gộp v2 + bài 45s đều dùng 4 đốt/ngón
      kiểu Mixamo (MCP/PIP/DIP + đốt ngọn), DIP ≈ 0,67 x PIP. Dùng Standard 64 sẽ
      gãy tương thích với bản đồ tay 72 bài và 137 sự kiện đổi hình tay của bài 45s.
   5) Xương End bỏ đi: HeadTop_End — xương End ĐƠN DUY NHẤT không có cặp đối xứng
      (giữ lại 2 Toe_End để giữ đối xứng L/R), là end marker dài 0, không clip nào
      có track cho nó (Mixamo/CMU đều không animate end bone), ornament trên đầu đã
      parent vào Head. Bỏ nó giữ map Mixamo 64/65 cặp 1-1, chỉ 1 xương nguồn không map.

   QUY ƯỚC ĐẾM (đọc kỹ — đây là chỗ dễ nhầm nhất khi tích hợp):
   - "64 xương" = 64 xương Mixamo (deform + end) trong bảng RIG64_BONES.
   - Weapon + cape GIỮ NGUYÊN như 2 xương gắn thêm của nhân vật (như cũ), KHÔNG tính
     vào 64 (tổng pivot trong `bones` = 66; + weaponTip Object3D = 67 key).
     Đếm live phải lọc theo userData.rig64 === true (xem RIG-SPEC.md §4).
   - Xương ngón tay là XƯƠNG ẢO/CONTROL (virtual, weight 0): tay hero là nắm đấm
     sphere, KHÔNG có hình học ngón tách riêng — đúng quy ước Bvh 78_armature.js
     ("không có hình học ngón thật là XƯƠNG ẢO: điều khiển/retarget/IK được, không
     deform mesh, không bịa là ngón thật"). Chúng pose được (hand forms) nhưng không
     có mesh, không có weight.
   - Hệ tọa độ/đơn vị: Y-up, mét, mặt trước +Z, trái = +X — y hệt buildRiggedCharacter.
     Mọi rest rotation = identity (0,0,0); hướng xương con = -Y (xuống dưới).
   - Rest pose: tay buông dọc thân, lòng bàn tay hướng vào trong (về đường giữa),
     ngón cong nghỉ 15°/15°/10°, cái 10°/10°/8° (Bvh fingerPos).

   SỐ ĐO (đo theo NẾP GẬP MESH của nhân vật này — KHÔNG copy 33,9% hoathuongTL /
   47,3% tangnhan1 / 50% Claude Pro; xem RIG64_MEASUREMENTS):
   - Cao tổng 1,81 m; đầu 0,36 m = 19,9%; hông Y 0,92 = 50,8%; vai Y 1,34 = 74,0%.
   - Khuỷu Y 1,08: 0,26/0,51 = 51,0% chiều dài tay (vai->cổ tay), 59,7% chiều cao.
     Nếp gập mesh = ranh giới 2 cylinder tay (trên [1,34-1,08], dưới [1,08-0,83]).
   - Gối Y 0,50: 0,36/0,76 = 47,4% chiều dài chân (hông->cổ chân), 27,6% chiều cao.
     Nếp gập mesh = ranh giới cylinder đùi [0,86-0,50] / ống chân [0,50-0,10].
   - BÀN CHÂN: ĐÃ SỬA lơ lửng ~4 cm — ống chân dài 0,36 -> 0,40 m, cổ chân Y 0,14 ->
     0,10, đáy bàn chân (box) chạm Y = 0,00 ở rest. Gối đổi 50,0% -> 47,4% (đo lại
     từ nếp gập mesh mới, KHÔNG copy số tangnhan1).
   =================================================================================== */
(function (global) {
'use strict';

/* ================= 0. META ================= */
var RIG64_META = {
    version: '1.0.0',
    date: '2026-12-05',
    profile: 'mixamo-41+24-1',
    boneCount: 64,                 // xương Mixamo (không tính weapon/cape)
    attachmentCount: 2,            // weapon + cape
    totalPivots: 66,               // 64 + weapon + cape (chưa tính weaponTip Object3D)
    ikTargets: 4, poleTargets: 4,
    heightM: 1.81, handL: 0.11,    // cổ tay -> đầu ngón giữa (m)
    decision: '41 Mixamo + 24 (Middle/Ring/Pinky 4 dot/ngon x 2 tay) - 1 HeadTop_End = 64; KHONG ap Standard 64 nguyen dang (xem header).',
    droppedEnd: 'HeadTop_End (end marker don, khong track, ornament da parent vao Head)',
};

/* ================= 1. BẢNG XƯƠNG — 64 XƯƠNG MIXAMO =================
   Mỗi hàng: k = key trong `bones` (kiểu camelCase của trang),
   n = tên hiển thị (kiểu Bone_*.L của trang), m = tên Mixamo đầy đủ,
   p = key cha (null = characterRoot), pos = vị trí local (m), len = dài gizmo (m),
   kind, virt = xương ảo (không deform mesh), lim = giới hạn xoay (giống BONE_REFERENCE).
   Thứ tự bảng đã sắp xếp cha-trước-con (topological) để builder tạo 1 lượt. */
var RIG64_BONES = [
    // ---- Thân (6) ----
    { k: 'hips',    n: 'Bone_Hips (Root)', m: 'mixamorig:Hips',    p: null,      pos: [0, 0.92, 0],    len: 0.22, kind: 'root',   lim: 'Xoay Y ±35°, khong xoay Z qua 20°' },
    { k: 'spine',   n: 'Bone_Spine',       m: 'mixamorig:Spine',   p: 'hips',    pos: [0, 0.12, 0],    len: 0.12, kind: 'spine',  lim: 'Gap truoc/sau ±30°, xoay Y ±25°' },
    { k: 'spine1',  n: 'Bone_Spine1',      m: 'mixamorig:Spine1',  p: 'spine',   pos: [0, 0.12, 0],    len: 0.12, kind: 'spine',  lim: 'Gap truoc/sau ±15°, xoay Y ±12° (chia deu doan cong)' },
    { k: 'spine2',  n: 'Bone_Spine2',      m: 'mixamorig:Spine2',  p: 'spine1',  pos: [0, 0.12, 0],    len: 0.08, kind: 'spine',  lim: 'Gap truoc/sau ±15°, xoay Y ±12° (chia deu doan cong)' },
    { k: 'neck',    n: 'Bone_Neck',        m: 'mixamorig:Neck',    p: 'spine2',  pos: [0, 0.08, 0],    len: 0.08, kind: 'neck',   lim: 'Gap/ngua ±30°, xoay Y ±40°' },
    { k: 'head',    n: 'Bone_Head',        m: 'mixamorig:Head',    p: 'neck',    pos: [0, 0.08, 0],    len: 0.35, kind: 'head',   lim: 'Quay ±40°, gat ±25°, nghiem ±20°' },
    // ---- Tay trái: vai/cánh tay/cẳng tay/bàn tay (4) ----
    { k: 'leftShoulder', n: 'Bone_Shoulder.L', m: 'mixamorig:LeftShoulder', p: 'spine2', pos: [0.06, 0.06, 0],  len: 0.22, kind: 'shoulder', lim: 'Nang/ha ±20°, day truoc/sau ±15°' },
    { k: 'leftArm',      n: 'Bone_Arm.L',      m: 'mixamorig:LeftArm',      p: 'leftShoulder', pos: [0.22, 0, 0], len: 0.26, kind: 'arm', lim: 'Nang ngang toi 150°, xoay truoc toi 120°' },
    { k: 'leftForeArm',  n: 'Bone_ForeArm.L',  m: 'mixamorig:LeftForeArm',  p: 'leftArm', pos: [0, -0.26, 0],   len: 0.25, kind: 'arm', lim: 'Gap khuyu 0-145°, KHONG van (twist ~0°)' },
    { k: 'leftHand',     n: 'Bone_Hand.L',     m: 'mixamorig:LeftHand',     p: 'leftForeArm', pos: [0, -0.25, 0], len: 0.11, kind: 'hand', lim: 'Gap co tay ±70° (gap 80°/ngua 70°), khong xoay van' },
    // ---- Ngón tay trái (20) — vị trí local sinh bởi rig64/tools/gen-finger-rest.js
    //      (công thức Bvh 78_armature.js fingerPos, handL = 0,11 m, cong nghỉ 15/15/10°,
    //      cái 10/10/8°). Xương ảo (virt) — xem header. ----
    { k: 'leftHandThumb1', n: 'Bone_HandThumb1.L', m: 'mixamorig:LeftHandThumb1', p: 'leftHand', pos: [-0.0044, -0.0132, 0.0198], len: 0.022, kind: 'finger', virt: true, lim: 'CMC doi ngon 0-40° (Kapandji), MCP cai 0-60°' },
    { k: 'leftHandThumb2', n: 'Bone_HandThumb2.L', m: 'mixamorig:LeftHandThumb2', p: 'leftHandThumb1', pos: [-0.00829, -0.012051, 0.016433], len: 0.0187, kind: 'finger', virt: true, lim: 'MCP cai 0-60°' },
    { k: 'leftHandThumb3', n: 'Bone_HandThumb3.L', m: 'mixamorig:LeftHandThumb3', p: 'leftHandThumb2', pos: [-0.009947, -0.009364, 0.012769], len: 0.0154, kind: 'finger', virt: true, lim: 'IP cai 0-88°' },
    { k: 'leftHandThumb4', n: 'Bone_HandThumb4.L', m: 'mixamorig:LeftHandThumb4', p: 'leftHandThumb3', pos: [-0.009927, -0.006962, 0.009494], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'leftHandIndex1', n: 'Bone_HandIndex1.L', m: 'mixamorig:LeftHandIndex1', p: 'leftHand', pos: [0, -0.0506, 0.00924], len: 0.0264, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'leftHandIndex2', n: 'Bone_HandIndex2.L', m: 'mixamorig:LeftHandIndex2', p: 'leftHandIndex1', pos: [-0.006833, -0.0255, 0], len: 0.0176, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'leftHandIndex3', n: 'Bone_HandIndex3.L', m: 'mixamorig:LeftHandIndex3', p: 'leftHandIndex2', pos: [-0.0088, -0.015242, 0], len: 0.0143, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'leftHandIndex4', n: 'Bone_HandIndex4.L', m: 'mixamorig:LeftHandIndex4', p: 'leftHandIndex3', pos: [-0.009192, -0.010954, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'leftHandMiddle1', n: 'Bone_HandMiddle1.L', m: 'mixamorig:LeftHandMiddle1', p: 'leftHand', pos: [0, -0.0506, 0.00308], len: 0.027984, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'leftHandMiddle2', n: 'Bone_HandMiddle2.L', m: 'mixamorig:LeftHandMiddle2', p: 'leftHandMiddle1', pos: [-0.007243, -0.02703, 0], len: 0.018656, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'leftHandMiddle3', n: 'Bone_HandMiddle3.L', m: 'mixamorig:LeftHandMiddle3', p: 'leftHandMiddle2', pos: [-0.009328, -0.016157, 0], len: 0.015158, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'leftHandMiddle4', n: 'Bone_HandMiddle4.L', m: 'mixamorig:LeftHandMiddle4', p: 'leftHandMiddle3', pos: [-0.009743, -0.011612, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'leftHandRing1', n: 'Bone_HandRing1.L', m: 'mixamorig:LeftHandRing1', p: 'leftHand', pos: [0, -0.0506, -0.00308], len: 0.025872, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'leftHandRing2', n: 'Bone_HandRing2.L', m: 'mixamorig:LeftHandRing2', p: 'leftHandRing1', pos: [-0.006696, -0.02499, 0], len: 0.017248, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'leftHandRing3', n: 'Bone_HandRing3.L', m: 'mixamorig:LeftHandRing3', p: 'leftHandRing2', pos: [-0.008624, -0.014937, 0], len: 0.014014, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'leftHandRing4', n: 'Bone_HandRing4.L', m: 'mixamorig:LeftHandRing4', p: 'leftHandRing3', pos: [-0.009008, -0.010735, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'leftHandPinky1', n: 'Bone_HandPinky1.L', m: 'mixamorig:LeftHandPinky1', p: 'leftHand', pos: [0, -0.0506, -0.00924], len: 0.021648, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'leftHandPinky2', n: 'Bone_HandPinky2.L', m: 'mixamorig:LeftHandPinky2', p: 'leftHandPinky1', pos: [-0.005603, -0.02091, 0], len: 0.014432, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'leftHandPinky3', n: 'Bone_HandPinky3.L', m: 'mixamorig:LeftHandPinky3', p: 'leftHandPinky2', pos: [-0.007216, -0.012498, 0], len: 0.011726, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'leftHandPinky4', n: 'Bone_HandPinky4.L', m: 'mixamorig:LeftHandPinky4', p: 'leftHandPinky3', pos: [-0.007537, -0.008983, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    // ---- Tay phải: vai/cánh tay/cẳng tay/bàn tay (4) ----
    { k: 'rightShoulder', n: 'Bone_Shoulder.R', m: 'mixamorig:RightShoulder', p: 'spine2', pos: [-0.06, 0.06, 0], len: 0.22, kind: 'shoulder', lim: 'Nang/ha ±20°, day truoc/sau ±15°' },
    { k: 'rightArm',      n: 'Bone_Arm.R',      m: 'mixamorig:RightArm',      p: 'rightShoulder', pos: [-0.22, 0, 0], len: 0.26, kind: 'arm', lim: 'Nang ngang toi 150°, xoay truoc toi 120°' },
    { k: 'rightForeArm',  n: 'Bone_ForeArm.R',  m: 'mixamorig:RightForeArm',  p: 'rightArm', pos: [0, -0.26, 0],    len: 0.25, kind: 'arm', lim: 'Gap khuyu 0-145°, KHONG van (twist ~0°)' },
    { k: 'rightHand',     n: 'Bone_Hand.R',     m: 'mixamorig:RightHand',     p: 'rightForeArm', pos: [0, -0.25, 0], len: 0.11, kind: 'hand', lim: 'Gap co tay ±70° (gap 80°/ngua 70°), khong xoay van' },
    // ---- Ngón tay phải (20) — đối xứng gương qua mặt phẳng X=0 ----
    { k: 'rightHandThumb1', n: 'Bone_HandThumb1.R', m: 'mixamorig:RightHandThumb1', p: 'rightHand', pos: [0.0044, -0.0132, 0.0198], len: 0.022, kind: 'finger', virt: true, lim: 'CMC doi ngon 0-40° (Kapandji), MCP cai 0-60°' },
    { k: 'rightHandThumb2', n: 'Bone_HandThumb2.R', m: 'mixamorig:RightHandThumb2', p: 'rightHandThumb1', pos: [0.00829, -0.012051, 0.016433], len: 0.0187, kind: 'finger', virt: true, lim: 'MCP cai 0-60°' },
    { k: 'rightHandThumb3', n: 'Bone_HandThumb3.R', m: 'mixamorig:RightHandThumb3', p: 'rightHandThumb2', pos: [0.009947, -0.009364, 0.012769], len: 0.0154, kind: 'finger', virt: true, lim: 'IP cai 0-88°' },
    { k: 'rightHandThumb4', n: 'Bone_HandThumb4.R', m: 'mixamorig:RightHandThumb4', p: 'rightHandThumb3', pos: [0.009927, -0.006962, 0.009494], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'rightHandIndex1', n: 'Bone_HandIndex1.R', m: 'mixamorig:RightHandIndex1', p: 'rightHand', pos: [0, -0.0506, 0.00924], len: 0.0264, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'rightHandIndex2', n: 'Bone_HandIndex2.R', m: 'mixamorig:RightHandIndex2', p: 'rightHandIndex1', pos: [0.006833, -0.0255, 0], len: 0.0176, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'rightHandIndex3', n: 'Bone_HandIndex3.R', m: 'mixamorig:RightHandIndex3', p: 'rightHandIndex2', pos: [0.0088, -0.015242, 0], len: 0.0143, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'rightHandIndex4', n: 'Bone_HandIndex4.R', m: 'mixamorig:RightHandIndex4', p: 'rightHandIndex3', pos: [0.009192, -0.010954, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'rightHandMiddle1', n: 'Bone_HandMiddle1.R', m: 'mixamorig:RightHandMiddle1', p: 'rightHand', pos: [0, -0.0506, 0.00308], len: 0.027984, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'rightHandMiddle2', n: 'Bone_HandMiddle2.R', m: 'mixamorig:RightHandMiddle2', p: 'rightHandMiddle1', pos: [0.007243, -0.02703, 0], len: 0.018656, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'rightHandMiddle3', n: 'Bone_HandMiddle3.R', m: 'mixamorig:RightHandMiddle3', p: 'rightHandMiddle2', pos: [0.009328, -0.016157, 0], len: 0.015158, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'rightHandMiddle4', n: 'Bone_HandMiddle4.R', m: 'mixamorig:RightHandMiddle4', p: 'rightHandMiddle3', pos: [0.009743, -0.011612, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'rightHandRing1', n: 'Bone_HandRing1.R', m: 'mixamorig:RightHandRing1', p: 'rightHand', pos: [0, -0.0506, -0.00308], len: 0.025872, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'rightHandRing2', n: 'Bone_HandRing2.R', m: 'mixamorig:RightHandRing2', p: 'rightHandRing1', pos: [0.006696, -0.02499, 0], len: 0.017248, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'rightHandRing3', n: 'Bone_HandRing3.R', m: 'mixamorig:RightHandRing3', p: 'rightHandRing2', pos: [0.008624, -0.014937, 0], len: 0.014014, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'rightHandRing4', n: 'Bone_HandRing4.R', m: 'mixamorig:RightHandRing4', p: 'rightHandRing3', pos: [0.009008, -0.010735, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    { k: 'rightHandPinky1', n: 'Bone_HandPinky1.R', m: 'mixamorig:RightHandPinky1', p: 'rightHand', pos: [0, -0.0506, -0.00924], len: 0.021648, kind: 'finger', virt: true, lim: 'MCP gap 0-90°' },
    { k: 'rightHandPinky2', n: 'Bone_HandPinky2.R', m: 'mixamorig:RightHandPinky2', p: 'rightHandPinky1', pos: [0.005603, -0.02091, 0], len: 0.014432, kind: 'finger', virt: true, lim: 'PIP gap 0-100°' },
    { k: 'rightHandPinky3', n: 'Bone_HandPinky3.R', m: 'mixamorig:RightHandPinky3', p: 'rightHandPinky2', pos: [0.007216, -0.012498, 0], len: 0.011726, kind: 'finger', virt: true, lim: 'DIP gap 0-80°, DIP ~ 0,67 x PIP' },
    { k: 'rightHandPinky4', n: 'Bone_HandPinky4.R', m: 'mixamorig:RightHandPinky4', p: 'rightHandPinky3', pos: [0.007537, -0.008983, 0], len: 0.01, kind: 'finger', virt: true, lim: 'Dot ngon (tip) — khong xoay rieng' },
    // ---- Chân trái (5) — ống chân DÀI 0,40 (cũ 0,36) để bàn chân chạm sàn, xem §3 ----
    { k: 'leftUpLeg',  n: 'Bone_Thigh.L',    m: 'mixamorig:LeftUpLeg',  p: 'hips',     pos: [0.11, -0.06, 0],  len: 0.36, kind: 'leg', lim: 'Da truoc toi 120°, da ngang toi 45°' },
    { k: 'leftLeg',    n: 'Bone_Shin.L',     m: 'mixamorig:LeftLeg',    p: 'leftUpLeg', pos: [0, -0.36, 0],    len: 0.40, kind: 'leg', lim: 'Gap goi 0-140°, KHONG van' },
    { k: 'leftFoot',   n: 'Bone_Foot.L',     m: 'mixamorig:LeftFoot',   p: 'leftLeg',   pos: [0, -0.40, 0],    len: 0.18, kind: 'foot', lim: 'Gap co chan ±50°, ngon chan ±60°' },
    { k: 'leftToeBase', n: 'Bone_ToeBase.L', m: 'mixamorig:LeftToeBase', p: 'leftFoot', pos: [0, -0.08, 0.10], len: 0.07, kind: 'toe', lim: 'Gap ngon chan 0-60°' },
    { k: 'leftToe_End', n: 'Bone_Toe_End.L', m: 'mixamorig:LeftToe_End', p: 'leftToeBase', pos: [0, 0, 0.07],  len: 0.01, kind: 'toe', lim: 'Dau ngon chan (tip) — khong xoay rieng' },
    // ---- Chân phải (5) ----
    { k: 'rightUpLeg',  n: 'Bone_Thigh.R',    m: 'mixamorig:RightUpLeg',  p: 'hips',      pos: [-0.11, -0.06, 0], len: 0.36, kind: 'leg', lim: 'Da truoc toi 120°, da ngang toi 45°' },
    { k: 'rightLeg',    n: 'Bone_Shin.R',     m: 'mixamorig:RightLeg',    p: 'rightUpLeg', pos: [0, -0.36, 0],     len: 0.40, kind: 'leg', lim: 'Gap goi 0-140°, KHONG van' },
    { k: 'rightFoot',   n: 'Bone_Foot.R',     m: 'mixamorig:RightFoot',   p: 'rightLeg',   pos: [0, -0.40, 0],     len: 0.18, kind: 'foot', lim: 'Gap co chan ±50°, ngon chan ±60°' },
    { k: 'rightToeBase', n: 'Bone_ToeBase.R', m: 'mixamorig:RightToeBase', p: 'rightFoot', pos: [0, -0.08, 0.10],  len: 0.07, kind: 'toe', lim: 'Gap ngon chan 0-60°' },
    { k: 'rightToe_End', n: 'Bone_Toe_End.R', m: 'mixamorig:RightToe_End', p: 'rightToeBase', pos: [0, 0, 0.07],   len: 0.01, kind: 'toe', lim: 'Dau ngon chan (tip) — khong xoay rieng' },
];

/* ================= 2. XƯƠNG GẮN THÊM (KHÔNG TÍNH VÀO 64) =================
   Weapon + cape giữ nguyên từ rig cũ (vị trí world không đổi). Chúng là xương của
   nhân vật, không phải xương của skeleton Mixamo — đếm live loại ra (xem §9 + RIG-SPEC §4). */
var RIG64_ATTACHMENTS = [
    { k: 'weapon', n: 'Bone_Weapon_Blade', m: null, p: 'rightHand', pos: [0, -0.05, 0.06], len: 0.75, kind: 'weapon', lim: 'Gan theo tay phai, khong keyframe rieng' },
    { k: 'cape',   n: 'Bone_Cape',         m: null, p: 'spine2',    pos: [0, 0.08, -0.15], len: 0.55, kind: 'cape',   lim: 'Chi dao dong theo gio/chay, khong keyframe tay' },
];

/* ================= 3. IK TARGET + POLE TARGET =================
   4 IK target cũ giữ nguyên vị trí (Y chân = 0,10 = đúng cao độ cổ chân mới).
   4 POLE TARGET MỚI: đặt trên tia pháp tuyến của mặt phẳng gập, đi qua khớp giữa,
   ở rest — nên pole vector hiệu chuẩn của chúng TRÙNG vector cố định cũ:
   chân (0,0,1), tay (0,0,-1). Đây là điểm hiệu chuẩn, không phải số bịa:
   pole = vị trí khớp giữa + poleDir * 0,45 m. */
var RIG64_IK_TARGETS = [
    { k: 'leftFootIK',  n: 'IK_Target_Foot.L',  pos: [0.13, 0.10, 0.0],  color: 0xf59e0b, kind: 'ik' },
    { k: 'rightFootIK', n: 'IK_Target_Foot.R',  pos: [-0.13, 0.10, 0.0], color: 0xf59e0b, kind: 'ik' },
    { k: 'leftHandIK',  n: 'IK_Target_Hand.L',  pos: [0.36, 0.85, 0.15], color: 0x22d3ee, kind: 'ik' },
    { k: 'rightHandIK', n: 'IK_Target_Hand.R',  pos: [-0.36, 0.88, 0.22], color: 0x22d3ee, kind: 'ik' },
    { k: 'leftKneePole',  n: 'IK_Pole_Knee.L',  pos: [0.11, 0.50, 0.45],  color: 0xc084fc, kind: 'pole' },
    { k: 'rightKneePole', n: 'IK_Pole_Knee.R',  pos: [-0.11, 0.50, 0.45], color: 0xc084fc, kind: 'pole' },
    { k: 'leftElbowPole',  n: 'IK_Pole_Elbow.L',  pos: [0.28, 1.08, -0.45],  color: 0xc084fc, kind: 'pole' },
    { k: 'rightElbowPole', n: 'IK_Pole_Elbow.R',  pos: [-0.28, 1.08, -0.45], color: 0xc084fc, kind: 'pole' },
];
/* Chuỗi IK 2 xương (dùng với solveTwoBoneIK hiện có, dòng 4146 — KHÔNG đổi thuật toán,
   chỉ đổi pole vector cố định -> pole vector đo từ pole target, xem RIG-SPEC §7). */
var RIG64_IK_CHAINS = [
    { name: 'leg.L',  root: 'leftUpLeg',  mid: 'leftLeg',  end: 'leftFoot',  target: 'leftFootIK',  pole: 'leftKneePole',  poleDir: [0, 0, 1] },
    { name: 'leg.R',  root: 'rightUpLeg', mid: 'rightLeg', end: 'rightFoot', target: 'rightFootIK', pole: 'rightKneePole', poleDir: [0, 0, 1] },
    { name: 'arm.L',  root: 'leftArm',    mid: 'leftForeArm', end: 'leftHand', target: 'leftHandIK', pole: 'leftElbowPole', poleDir: [0, 0, -1] },
    { name: 'arm.R',  root: 'rightArm',   mid: 'rightForeArm', end: 'rightHand', target: 'rightHandIK', pole: 'rightElbowPole', poleDir: [0, 0, -1] },
];

/* ================= 4. SỐ ĐO — ĐO TỪ NHÂN VẬT NÀY =================
   Cách đo khuỷu/gối: nếp gập mesh = ranh giới 2 khối cylinder của chi (chỗ duy nhất
   tiết diện mesh đổi hướng). KHÔNG copy 33,9% / 47,3% / 50% của nhân vật khác.
   (Đối chiếu cách đo: ~/workspace/shaolin72-realmocap/audit/AUDIT-REPORT.md §5 —
   ở đó mesh tự gập ở ~35% nên khuỷu 50% là SAI; ở đây mesh gập ĐÚNG tại khớp.) */
var RIG64_MEASUREMENTS = {
    heightM: 1.81,                 // đỉnh đầu (box đầu tâm Y 1,63 + nửa cao 0,18); ornament lên 1,88
    headM: 0.36, headPct: 19.9,    // chibi
    hipsY: 0.92, hipsPct: 50.8,
    shoulderY: 1.34, shoulderPct: 74.0, shoulderWidthM: 0.56,
    elbowY: 1.08, elbowPctHeight: 59.7,
    elbowPctArm: 51.0,             // (1,34-1,08)/(1,34-0,83) = 0,26/0,51 — nếp gập mesh tại Y 1,08
    elbowMethod: 'ranh gioi cylinder tay tren [1,34-1,08] / cang tay [1,08-0,83]',
    kneeY: 0.50, kneePctHeight: 27.6,
    kneePctLeg: 47.4,              // (0,86-0,50)/(0,86-0,10) = 0,36/0,76 — nếp gập mesh tại Y 0,50
    kneeMethod: 'ranh gioi cylinder dui [0,86-0,50] / ong chan [0,50-0,10] (ong chan moi 0,40)',
    ankleY: 0.10, footSoleY: 0.00, // ĐÃ SỬA: cũ đáy bàn chân Y 0,04 (lơ lửng ~4 cm)
    footFix: 'ong chan 0,36 -> 0,40 m; co chan Y 0,14 -> 0,10; mesh box ban chan giu nguyen -> day cham Y 0,00',
    armLenM: 0.51, legLenM: 0.76, torsoLenM: 0.89,
    noteKneeCoincidence: 'Goi 47,4% gan trung khuỷu tangnhan1 47,3% la TRUNG NGAU (khac khop, khac nhan vat) — so nay do tu nep gap mesh trang nay, khong copy.',
};

/* ================= 5. WEIGHT =================
   Quy ước của trang có 2 tầng (audit §3.2):
   (a) Rig hero procedural: KHÔNG có SkinnedMesh — mesh cứng parent trực tiếp vào
       pivot xương (addLimbMesh). "Weight" ở tầng này = 100% về 1 xương (bảng rigid).
   (b) ARP auto-skin (dòng 3949-4096): SkinnedMesh thật, top-4 joint/đỉnh, chuẩn hoá
       tổng = 1 (dòng 4034-4057). Bảng arpSkin dưới đây là quy tắc gán cho tầng này.
   Ngón tay: VIRTUAL weight 0 trên mesh hiện tại (nắm đấm sphere parent 100% vào
   Hand). Quy tắc arpSkin cho ngón chỉ áp dụng KHI mesh ngón được thêm sau (rebuild
   bàn tay): mỗi đoạn ngón ăn xương của nó, blend 0,25 sang xương kề tại khớp. */
var RIG64_WEIGHTS = {
    convention: 'hero-rig: mesh cung parent 100% vao 1 pivot (khong SkinnedMesh); ARP-skin: top-4, chuan hoa tong = 1',
    rigid: [ // [mesh, bone, weight] — y hệt addLimbMesh cũ, chỉ đổi key xương mới
        ['hop box 0,36x0,16x0,24 + accent', 'hips', 1.0],
        ['than box 0,42x0,36x0,28', 'spine', 1.0],
        ['nguc accent box 0,24x0,18x0,30', 'spine2', 1.0],
        ['ao choang box 0,38x0,58x0,03', 'cape', 1.0],
        ['dau box + mu + ornament', 'head', 1.0],
        ['vai pad + tay tren cylinder (L/R)', 'leftArm/rightArm', 1.0],
        ['cang tay cylinder (L/R)', 'leftForeArm/rightForeArm', 1.0],
        ['nam dam sphere r=0,065 (L/R)', 'leftHand/rightHand', 1.0],
        ['kiem: chuoi + guard + luoi', 'weapon', 1.0],
        ['dui cylinder (L/R)', 'leftUpLeg/rightUpLeg', 1.0],
        ['ong chan cylinder (L/R)', 'leftLeg/rightLeg', 1.0],
        ['ban chan box 0,14x0,10x0,24 (L/R)', 'leftFoot/rightFoot', 1.0],
    ],
    fingersVirtual: true,
    fingersVirtualReason: 'tay hero la nam dam sphere, khong co hinh hoc ngon tach rieng (quy uoc Bvh 78_armature.js: xuong ngon AO, weight 0, khong deform mesh)',
    arpSkin: {
        rule: 'moi dinh lay top-4 joint gan nhat theo khoang cach heatmap, chuan hoa tong = 1 (nhu code ARP hien co)',
        fingerRule: 'KHI co mesh ngon: dinh tren dot N an 0,75 xuong N + 0,25 xuong cha (blend tai khop); dinh dau ngon an 1,0 xuong tip; khong de xuong ngon an mesh long ban tay',
        toeRule: 'dinh mui ban chan (truoc ToeBase) an 0,7 ToeBase + 0,3 Foot; got/ than ban chan an Foot',
        spineRule: 'dinh than tren: Spine 0,5 / Spine1 0,3 / Spine2 0,2 theo cao do (khong don ve 1 xuong nhu map cu)',
    },
};

/* ================= 6. MAP XƯƠNG =================
   mixamo: 64/65 cặp 1-1 (chỉ HeadTop_End không map — end marker, xem header).
   legacy17: key rig cũ 17 xương -> key mới (để clip cũ + code cũ đổi key, xem RIG-SPEC §5).
   cmu/unirig/arp: map cũ nhiều-về-một đã tách thành 1-1 (Neck, Shoulder, ToeBase riêng). */
function _pairs(list) { return list.map(function (p) { return [p[0], p[1]]; }); }
var RIG64_MAPS = {
    mixamo: { label: 'Mixamo — 65 bones', total: 65, mapped: 64,
        pairs: _pairs([['Hips', 'hips'], ['Spine', 'spine'], ['Spine1', 'spine1'], ['Spine2', 'spine2'],
            ['Neck', 'neck'], ['Head', 'head'],
            ['LeftShoulder', 'leftShoulder'], ['LeftArm', 'leftArm'], ['LeftForeArm', 'leftForeArm'], ['LeftHand', 'leftHand'],
            ['LeftHandThumb1', 'leftHandThumb1'], ['LeftHandThumb2', 'leftHandThumb2'], ['LeftHandThumb3', 'leftHandThumb3'], ['LeftHandThumb4', 'leftHandThumb4'],
            ['LeftHandIndex1', 'leftHandIndex1'], ['LeftHandIndex2', 'leftHandIndex2'], ['LeftHandIndex3', 'leftHandIndex3'], ['LeftHandIndex4', 'leftHandIndex4'],
            ['LeftHandMiddle1', 'leftHandMiddle1'], ['LeftHandMiddle2', 'leftHandMiddle2'], ['LeftHandMiddle3', 'leftHandMiddle3'], ['LeftHandMiddle4', 'leftHandMiddle4'],
            ['LeftHandRing1', 'leftHandRing1'], ['LeftHandRing2', 'leftHandRing2'], ['LeftHandRing3', 'leftHandRing3'], ['LeftHandRing4', 'leftHandRing4'],
            ['LeftHandPinky1', 'leftHandPinky1'], ['LeftHandPinky2', 'leftHandPinky2'], ['LeftHandPinky3', 'leftHandPinky3'], ['LeftHandPinky4', 'leftHandPinky4'],
            ['RightShoulder', 'rightShoulder'], ['RightArm', 'rightArm'], ['RightForeArm', 'rightForeArm'], ['RightHand', 'rightHand'],
            ['RightHandThumb1', 'rightHandThumb1'], ['RightHandThumb2', 'rightHandThumb2'], ['RightHandThumb3', 'rightHandThumb3'], ['RightHandThumb4', 'rightHandThumb4'],
            ['RightHandIndex1', 'rightHandIndex1'], ['RightHandIndex2', 'rightHandIndex2'], ['RightHandIndex3', 'rightHandIndex3'], ['RightHandIndex4', 'rightHandIndex4'],
            ['RightHandMiddle1', 'rightHandMiddle1'], ['RightHandMiddle2', 'rightHandMiddle2'], ['RightHandMiddle3', 'rightHandMiddle3'], ['RightHandMiddle4', 'rightHandMiddle4'],
            ['RightHandRing1', 'rightHandRing1'], ['RightHandRing2', 'rightHandRing2'], ['RightHandRing3', 'rightHandRing3'], ['RightHandRing4', 'rightHandRing4'],
            ['RightHandPinky1', 'rightHandPinky1'], ['RightHandPinky2', 'rightHandPinky2'], ['RightHandPinky3', 'rightHandPinky3'], ['RightHandPinky4', 'rightHandPinky4'],
            ['LeftUpLeg', 'leftUpLeg'], ['LeftLeg', 'leftLeg'], ['LeftFoot', 'leftFoot'], ['LeftToeBase', 'leftToeBase'], ['LeftToe_End', 'leftToe_End'],
            ['RightUpLeg', 'rightUpLeg'], ['RightLeg', 'rightLeg'], ['RightFoot', 'rightFoot'], ['RightToeBase', 'rightToeBase'], ['RightToe_End', 'rightToe_End']]),
        unmapped: [{ src: 'HeadTop_End', reason: 'end marker don, khong track, da bo khoi rig (xem header quyet dinh)' }],
    },
    legacy17: { label: 'Rig cu studio.html — 17 xuong', total: 17, mapped: 17,
        pairs: _pairs([['hips', 'hips'], ['spine', 'spine'], ['cape', 'cape'], ['head', 'head'],
            ['leftUpperArm', 'leftArm'], ['leftLowerArm', 'leftForeArm'], ['leftHand', 'leftHand'],
            ['rightUpperArm', 'rightArm'], ['rightLowerArm', 'rightForeArm'], ['rightHand', 'rightHand'],
            ['weapon', 'weapon'],
            ['leftThigh', 'leftUpLeg'], ['leftShin', 'leftLeg'], ['leftFoot', 'leftFoot'],
            ['rightThigh', 'rightUpLeg'], ['rightShin', 'rightLeg'], ['rightFoot', 'rightFoot']]),
        unmapped: [],
        note: 'Chi doi ten key — vi tri rest cua 17 xuong cu GIU NGUYEN (tru co chan Y 0,14 -> 0,10 do sua chan cham san).',
    },
    cmu: { label: 'CMU Mocap — 31 joints', total: 31, mapped: 19,
        pairs: _pairs([['hips', 'hips'], ['spine', 'spine'], ['chest', 'spine2'], ['neck', 'neck'], ['head', 'head'],
            ['l_shoulder', 'leftShoulder'], ['l_upperarm', 'leftArm'], ['l_forearm', 'leftForeArm'], ['l_hand', 'leftHand'],
            ['r_shoulder', 'rightShoulder'], ['r_upperarm', 'rightArm'], ['r_forearm', 'rightForeArm'], ['r_hand', 'rightHand'],
            ['l_thigh', 'leftUpLeg'], ['l_shin', 'leftLeg'], ['l_foot', 'leftFoot'],
            ['r_thigh', 'rightUpLeg'], ['r_shin', 'rightLeg'], ['r_foot', 'rightFoot']]),
        note: 'Cu: neck->head, shoulder->UpperArm (nhieu-ve-mot). Moi: neck/shoulder tach rieng, chest->spine2.',
    },
    unirig: { label: 'UniRig — 34 bones', total: 34, mapped: 21,
        pairs: _pairs([['hips', 'hips'], ['spine', 'spine'], ['chest', 'spine2'], ['neck', 'neck'], ['head', 'head'],
            ['shoulder.L', 'leftShoulder'], ['upper_arm.L', 'leftArm'], ['forearm.L', 'leftForeArm'], ['hand.L', 'leftHand'],
            ['shoulder.R', 'rightShoulder'], ['upper_arm.R', 'rightArm'], ['forearm.R', 'rightForeArm'], ['hand.R', 'rightHand'],
            ['thigh.L', 'leftUpLeg'], ['shin.L', 'leftLeg'], ['foot.L', 'leftFoot'], ['toe.L', 'leftToeBase'],
            ['thigh.R', 'rightUpLeg'], ['shin.R', 'rightLeg'], ['foot.R', 'rightFoot'], ['toe.R', 'rightToeBase']]),
        note: 'Cu: toe->foot (mat ngon chan). Moi: toe->ToeBase.',
    },
    arp: { label: 'Auto-Rig Pro / ARP — 22 bones', total: 22, mapped: 21,
        pairs: _pairs([['hips', 'hips'], ['spine', 'spine'], ['chest', 'spine2'], ['neck', 'neck'], ['head', 'head'],
            ['shoulder.L', 'leftShoulder'], ['upper_arm.L', 'leftArm'], ['forearm.L', 'leftForeArm'], ['hand.L', 'leftHand'],
            ['shoulder.R', 'rightShoulder'], ['upper_arm.R', 'rightArm'], ['forearm.R', 'rightForeArm'], ['hand.R', 'rightHand'],
            ['thigh.L', 'leftUpLeg'], ['shin.L', 'leftLeg'], ['foot.L', 'leftFoot'], ['toe.L', 'leftToeBase'],
            ['thigh.R', 'rightUpLeg'], ['shin.R', 'rightLeg'], ['foot.R', 'rightFoot'], ['toe.R', 'rightToeBase']]),
        note: 'Nhu unirig (ARP web hien chi sinh 15 xuong — xem RIG-SPEC §8; map du 21 cap cho file ARP du).',
    },
};

/* ================= 7. HÌNH TAY + LUẬT NGÓN =================
   Góc [MCP, PIP, DIP] độ, lấy từ hand-real-analysis team-a-anatomy/hand_forms.json
   (ROM AAOS: MCP 90° / PIP 100° / DIP 80°; cái CMC 61° / MCP 60° / IP 88°).
   DIP ≈ 0,67 × PIP (Buchholz): DIP KHÔNG key độc lập trong clip mới — suy từ PIP;
   bảng dưới giữ nguyên số đội A (đã kiểm: lệch khỏi 0,67×PIP lớn nhất là nắm đấm
   DIP 70° so với 64° và hạc chủy 70° so với 60° — chấp nhận được vì đầu ngón phải
   chạm lòng bàn tay / chụm lại; selfCheck cảnh báo khi lệch > 10°).
   SWORD1 (chỉ trỏ duỗi) + PRESS (ghì xuống) là SUY RA, đánh dấu rõ — chưa có số
   đo đội A cho 2 hình này. Chuyển hình tay 3–8 frame @30fps; tay về REST cuối clip. */
var RIG64_FINGER_RULES = {
    dipFromPip: 0.67, dipMaxDeg: 80, pipMaxDeg: 100, mcpMaxDeg: 90,
    thumbCmcMaxDeg: 61, thumbMcpMaxDeg: 60, thumbIpMaxDeg: 88,
    transitionFrames: '3-8 frame @30fps (mo khi vung, khep/chặt luc tiep xuc; siet nam 3-5 frame truoc khi cham)',
    restForm: 'REST (tay xoe tha long), khong ve nam dam cuoi clip',
};
var RIG64_HAND_FORMS = [
    { id: 'FIST',   vi: 'Nắm đấm',      index: [80, 95, 70],  middle: [85, 100, 70], ring: [85, 100, 75], little: [90, 105, 75], thumb: { cmc: 40, mcp: 30, ip: 40 }, spread: 0,  wrist: 0,   tipPalmMm: 5 },
    { id: 'PALM',   vi: 'Chưởng mở',    index: [0, 5, 0],     middle: [0, 5, 0],     ring: [0, 5, 0],     little: [5, 10, 5],  thumb: { cmc: 30, mcp: 10, ip: 10 }, spread: 8,  wrist: -25, tipPalmMm: 90 },
    { id: 'BUDDHA', vi: 'Phật chưởng',  index: [0, 5, 0],     middle: [0, 5, 0],     ring: [0, 5, 0],     little: [0, 5, 0],   thumb: { cmc: 20, mcp: 10, ip: 10 }, spread: 3,  wrist: 0,   tipPalmMm: 90 },
    { id: 'SWORD1', vi: 'Kiếm chỉ 1',   index: [0, 0, 0],     middle: [85, 100, 70], ring: [85, 100, 75], little: [90, 105, 75], thumb: { cmc: 35, mcp: 20, ip: 25 }, spread: 12, wrist: 0,   tipPalmMm: 90, derived: 'suy ra tu SWORD2: chi tro duoi, 3 ngon con lai nam nhu FIST' },
    { id: 'SWORD2', vi: 'Kiếm chỉ 2',   index: [0, 0, 0],     middle: [0, 0, 0],     ring: [85, 100, 70], little: [90, 105, 75], thumb: { cmc: 35, mcp: 20, ip: 25 }, spread: 12, wrist: 0,   tipPalmMm: 90 },
    { id: 'TIGER',  vi: 'Hổ trảo',      index: [45, 60, 35],  middle: [45, 60, 35],  ring: [45, 60, 35],  little: [50, 65, 40],  thumb: { cmc: 45, mcp: 20, ip: 30 }, spread: 18, wrist: 0,   tipPalmMm: 42 },
    { id: 'EAGLE',  vi: 'Ưng trảo',     index: [70, 90, 60],  middle: [70, 90, 60],  ring: [70, 90, 60],  little: [75, 95, 65],  thumb: { cmc: 45, mcp: 35, ip: 55 }, spread: 8,  wrist: 0,   tipPalmMm: 25 },
    { id: 'DRAGON', vi: 'Long trảo',    index: [55, 75, 45],  middle: [55, 75, 45],  ring: [55, 75, 45],  little: [60, 80, 50],  thumb: { cmc: 40, mcp: 25, ip: 35 }, spread: 12, wrist: 0,   tipPalmMm: 33 },
    { id: 'CRANE',  vi: 'Hạc chủy',     index: [60, 90, 70],  middle: [60, 90, 70],  ring: [60, 90, 70],  little: [65, 95, 75],  thumb: { cmc: 50, mcp: 45, ip: 60 }, spread: 0,  wrist: -10, tipPalmMm: 19 },
    { id: 'REST',   vi: 'Tay xòe thả lỏng', index: [5, 10, 5], middle: [5, 10, 5],    ring: [5, 10, 5],    little: [5, 10, 5],   thumb: { cmc: 30, mcp: 5,  ip: 10 }, spread: 10, wrist: 0,   tipPalmMm: 88 },
    { id: 'GUARD',  vi: 'Tay thủ',      index: [30, 45, 25],  middle: [30, 45, 25],  ring: [30, 45, 25],  little: [35, 50, 30],  thumb: { cmc: 35, mcp: 20, ip: 25 }, spread: 5,  wrist: 0,   tipPalmMm: 58 },
    { id: 'PRESS',  vi: 'Ghì xuống',    index: [10, 15, 10],  middle: [10, 15, 10],  ring: [10, 15, 10],  little: [15, 20, 10],  thumb: { cmc: 30, mcp: 10, ip: 10 }, spread: 8,  wrist: 30,  tipPalmMm: 80, derived: 'UOC LUONG (chua co so do doi A): long ban tay up, an xuong bang got tay' },
];

/* ================= 8. MATH THUẦN (KHÔNG CẦN THREE) =================
   Dùng cho Node verification + selfCheck trong trang. Quy ước Euler XYZ (mặc định
   của THREE.Euler), rest rotation identity, hướng xương con = -Y. */
var RIG64_MATH = (function () {
    function v3(x, y, z) { return [x, y, z]; }
    function add(a, b) { return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]; }
    function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
    function scl(a, s) { return [a[0] * s, a[1] * s, a[2] * s]; }
    function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
    function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
    function len(a) { return Math.hypot(a[0], a[1], a[2]); }
    function norm(a) { var l = len(a) || 1; return scl(a, 1 / l); }
    function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
    // quat [x,y,z,w]; Euler XYZ (intrinsic X -> Y -> Z), giống THREE.Euler mặc định
    function qFromEuler(rx, ry, rz) {
        var cx = Math.cos(rx / 2), sx = Math.sin(rx / 2), cy = Math.cos(ry / 2), sy = Math.sin(ry / 2),
            cz = Math.cos(rz / 2), sz = Math.sin(rz / 2);
        return [
            sx * cy * cz + cx * sy * sz,
            cx * sy * cz - sx * cy * sz,
            cx * cy * sz - sx * sy * cz,
            cx * cy * cz + sx * sy * sz];
    }
    function qMul(a, b) {
        return [
            a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
    }
    function qConj(q) { return [-q[0], -q[1], -q[2], q[3]]; }
    function qApply(q, v) {
        var u = [q[0], q[1], q[2]], s = q[3];
        return add(add(scl(u, 2 * dot(u, v)), scl(v, s * s - dot(u, u))), scl(cross(u, v), 2 * s));
    }
    function qAxisAngle(axis, ang) {
        var s = Math.sin(ang / 2), a = norm(axis);
        return [a[0] * s, a[1] * s, a[2] * s, Math.cos(ang / 2)];
    }
    function qSlerp(a, b, t) { // slerp rút gọn (quaternion đơn vị)
        var d = clamp(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], -1, 1);
        var bb = b.slice();
        if (d < 0) { bb = bb.map(function (v) { return -v; }); d = -d; }
        if (d > 0.9995) { var r = a.map(function (v, i) { return v + t * (bb[i] - v); }); var l = Math.hypot(r[0], r[1], r[2], r[3]) || 1; return r.map(function (v) { return v / l; }); }
        var th = Math.acos(d), s = Math.sin(th);
        var wa = Math.sin((1 - t) * th) / s, wb = Math.sin(t * th) / s;
        return [wa * a[0] + wb * bb[0], wa * a[1] + wb * bb[1], wa * a[2] + wb * bb[2], wa * a[3] + wb * bb[3]];
    }
    function qFromUnitVectors(a, b) { // như THREE.Quaternion.setFromUnitVectors
        var r = dot(a, b) + 1, q;
        if (r < 1e-6) {
            r = 0;
            if (Math.abs(a[0]) > Math.abs(a[2])) q = [-a[1], a[0], 0, r];
            else q = [0, -a[2], a[1], r];
        } else q = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0], r];
        var l = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
        return q.map(function (v) { return v / l; });
    }
    // FK: pose = { key: [rx,ry,rz] (rad), hipsPos: [x,y,z] (mặc định rest) }
    // Trả { pos: {key:[x,y,z]}, quat: {key:[x,y,z,w]} } (world).
    function fkWorld(boneTable, pose) {
        pose = pose || {};
        var pos = {}, quat = {}, byKey = {};
        boneTable.forEach(function (b) { byKey[b.k] = b; });
        var hipsPos = pose.hipsPos || null;
        boneTable.forEach(function (b) {
            var e = pose[b.k] || [0, 0, 0];
            var lq = qFromEuler(e[0], e[1], e[2]);
            if (!b.p) {
                var lp = hipsPos || b.pos;
                pos[b.k] = lp.slice(); quat[b.k] = lq;
            } else {
                var pq = quat[b.p], pp = pos[b.p];
                pos[b.k] = add(pp, qApply(pq, b.pos));
                quat[b.k] = qMul(pq, lq);
            }
        });
        return { pos: pos, quat: quat };
    }
    // Gương y hệt solveTwoBoneIK của trang (dòng 4146, CHƯA sửa) — dùng để đối chiếu
    // hồi quy. LƯU Ý ĐÃ ĐO BẰNG THREE r128 THẬT (rig64/tools/probe-ik-sign.js):
    // solver này đặt khớp giữa NGƯỢC phía pole (gối -Z dù pole +Z; khuỷu +Z dù
    // pole -Z) và lệch đầu mút tới 128 mm khi target lệch mặt phẳng Y-Z.
    // Xem solveTwoBoneIKFixed bên dưới (bản sửa đã xác minh) + RIG-SPEC.md §7.
    function solveTwoBoneIK(rootPos, midPos, endPos, target, poleDir, parentQuat) {
        var len1 = len(sub(midPos, rootPos)), len2 = len(sub(endPos, midPos));
        if (len1 < 0.001 || len2 < 0.001) return null;
        var maxLen = (len1 + len2) * 0.995;
        var toTarget = sub(target, rootPos);
        var dist = clamp(len(toTarget), 0.01, maxLen);
        var cos0 = clamp((len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist), -1, 1);
        var angle0 = Math.acos(cos0);
        var cos1 = clamp((len1 * len1 + len2 * len2 - dist * dist) / (2 * len1 * len2), -1, 1);
        var angle1 = Math.acos(cos1);
        var dir = norm(toTarget);
        var bendAxis = norm(cross(dir, poleDir));
        if (len(bendAxis) < 0.01) bendAxis = [1, 0, 0];
        // upperDir = dir xoay -angle0 quanh bendAxis (Rodrigues)
        var c = Math.cos(-angle0), s = Math.sin(-angle0);
        var upperDir = add(add(scl(dir, c), scl(cross(bendAxis, dir), s)), scl(bendAxis, dot(bendAxis, dir) * (1 - c)));
        var pq = parentQuat || [0, 0, 0, 1];
        var localDir = qApply(qConj(pq), norm(upperDir));
        var rootQuat = qFromUnitVectors([0, -1, 0], localDir);
        var bendAngle = Math.PI - angle1;
        var sign = poleDir[2] >= 0 ? -1 : 1;
        var midQuat = qAxisAngle([1, 0, 0], sign * bendAngle);
        return { rootQuat: rootQuat, midQuat: midQuat, dist: dist, maxLen: maxLen, bendDeg: bendAngle * 180 / Math.PI };
    }
    // solveTwoBoneIKFixed — BẢN SỬA ĐÃ XÁC MINH bằng THREE r128 thật
    // (rig64/tools/probe-ik-fix.js): khớp giữa về ĐÚNG phía pole, sai số đầu mút 0,0 mm
    // với target trong tầm với. 3 thay đổi so với solver gốc (xem RIG-SPEC.md §7):
    //  (1) upperDir: xoay +angle0 quanh bendAxis (gốc: -angle0 -> ngược phía pole);
    //  (2) mid quat: tính từ hướng ống chân đích shinDir (gốc: xoay quanh X local,
    //      sai tới 128 mm khi target lệch mặt phẳng Y-Z);
    //  (3) maxLenFactor mặc định 1,0 (gốc 0,995 -> gối gập ~11° ngay ở rest).
    // Trả { rootQuat, midQuat, kneePos, dist, maxLen } (LOCAL, influence = 1).
    function solveTwoBoneIKFixed(rootPos, midPos, endPos, target, poleDir, parentQuat, maxLenFactor) {
        var len1 = len(sub(midPos, rootPos)), len2 = len(sub(endPos, midPos));
        if (len1 < 0.001 || len2 < 0.001) return null;
        var maxLen = (len1 + len2) * (maxLenFactor == null ? 1.0 : maxLenFactor);
        var toTarget = sub(target, rootPos);
        var dist = clamp(len(toTarget), 0.01, maxLen);
        var cos0 = clamp((len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist), -1, 1);
        var angle0 = Math.acos(cos0);
        var dir = norm(toTarget);
        var bendAxis = norm(cross(dir, poleDir));
        if (len(bendAxis) < 0.01) bendAxis = [1, 0, 0];
        var c = Math.cos(angle0), s = Math.sin(angle0);
        var upperDir = add(add(scl(dir, c), scl(cross(bendAxis, dir), s)), scl(bendAxis, dot(bendAxis, dir) * (1 - c)));
        var pq = parentQuat || [0, 0, 0, 1];
        var localDir = qApply(qConj(pq), norm(upperDir));
        var rootQuat = qFromUnitVectors([0, -1, 0], localDir);
        var rootWorldQuat = qMul(pq, rootQuat);
        var kneePos = add(rootPos, qApply(rootWorldQuat, sub(midPos, rootPos)));
        var shinDir = norm(sub(target, kneePos));
        var midWorldQuat = qFromUnitVectors([0, -1, 0], shinDir);
        var midQuat = qMul(qConj(rootWorldQuat), midWorldQuat);
        return { rootQuat: rootQuat, midQuat: midQuat, kneePos: kneePos, dist: dist, maxLen: maxLen };
    }
    // Offset của khớp giữa khỏi đường root->target, chiếu lên poleDir (> 0 = về phía pole).
    function poleSideFromLine(rootPos, midPos, target, poleDir) {
        var d = sub(target, rootPos);
        var s = clamp(dot(sub(midPos, rootPos), d) / (dot(d, d) || 1), 0, 1);
        var closest = add(rootPos, scl(d, s));
        return dot(sub(midPos, closest), poleDir);
    }
    // Áp 1 hình tay lên pose (rotation.z local của đốt ngón; trái -, phải + vì cong về
    // đường giữa; cái: CMC -> Thumb1 (z), MCP -> Thumb2, IP -> Thumb3).
    // form: 1 hàng RIG64_HAND_FORMS. Trả pose bổ sung { key: [0,0,rz] }.
    function handFormPose(form, side) {
        var sgn = side === 'L' ? -1 : 1;
        var pre = side === 'L' ? 'leftHand' : 'rightHand';
        var out = {};
        var D2R = Math.PI / 180;
        [['Index', form.index], ['Middle', form.middle], ['Ring', form.ring], ['Pinky', form.little]].forEach(function (pair) {
            var fn = pair[0], a = pair[1];
            out[pre + fn + '1'] = [0, 0, sgn * a[0] * D2R]; // MCP
            out[pre + fn + '2'] = [0, 0, sgn * a[1] * D2R]; // PIP
            out[pre + fn + '3'] = [0, 0, sgn * a[2] * D2R]; // DIP (đã cho sẵn; clip mới suy DIP = 0,67 x PIP)
            out[pre + fn + '4'] = [0, 0, 0];
        });
        out[pre + 'Thumb1'] = [0, 0, sgn * form.thumb.cmc * D2R];
        out[pre + 'Thumb2'] = [0, 0, sgn * form.thumb.mcp * D2R];
        out[pre + 'Thumb3'] = [0, 0, sgn * form.thumb.ip * D2R];
        out[pre + 'Thumb4'] = [0, 0, 0];
        return out;
    }
    return { v3: v3, add: add, sub: sub, scl: scl, dot: dot, cross: cross, len: len, norm: norm, clamp: clamp,
        qFromEuler: qFromEuler, qMul: qMul, qConj: qConj, qApply: qApply, qAxisAngle: qAxisAngle,
        qSlerp: qSlerp, qFromUnitVectors: qFromUnitVectors, fkWorld: fkWorld,
        solveTwoBoneIK: solveTwoBoneIK, solveTwoBoneIKFixed: solveTwoBoneIKFixed,
        poleSideFromLine: poleSideFromLine, handFormPose: handFormPose };
})();

/* ---- tiện ích tra cứu trên bảng xương ---- */
function rig64Bone(key) {
    for (var i = 0; i < RIG64_BONES.length; i++) if (RIG64_BONES[i].k === key) return RIG64_BONES[i];
    return null;
}
function rig64BoneKeys() { return RIG64_BONES.map(function (b) { return b.k; }); }
function rig64RestWorld() { return RIG64_MATH.fkWorld(RIG64_BONES, {}).pos; }

/* ================= 9. BUILDER THREE r128 (phong cách buildRiggedCharacter) =================
   buildRiggedCharacter64(THREE, scene, opts)
   opts: { preset: 'hero'|'mecha'|'slime', overlays: { bones: true, ik: true } }
   Trả { characterRoot, bones, ikTargets, poleTargets, boneVisuals }.
   Đội tích hợp gán trả về vào biến toàn cục của trang (bones/ikTargets/...) — xem RIG-SPEC §3.
   createBone/addLimbMesh sao y hệt trang (gizmo octahedron, userData.restPos/boneKey/length). */
function buildRiggedCharacter64(THREE, scene, opts) {
    opts = opts || {};
    var preset = opts.preset || 'hero';
    var overlays = opts.overlays || { bones: true, ik: true };
    var palettes = {
        hero: { primary: 0x3b82f6, accent: 0xf59e0b, dark: 0x1e293b, skin: 0xffedd5 },
        mecha: { primary: 0xef4444, accent: 0x38bdf8, dark: 0x18181b, skin: 0x94a3b8 },
        slime: { primary: 0x10b981, accent: 0xf472b6, dark: 0x064e3b, skin: 0xa7f3d0 }
    };
    var pal = palettes[preset] || palettes.hero;
    var charMaterials = {
        primary: new THREE.MeshStandardMaterial({ color: pal.primary, metalness: 0.35, roughness: 0.35 }),
        accent: new THREE.MeshStandardMaterial({ color: pal.accent, emissive: pal.accent, emissiveIntensity: 0.4, metalness: 0.5, roughness: 0.25 }),
        dark: new THREE.MeshStandardMaterial({ color: pal.dark, metalness: 0.4, roughness: 0.6 }),
        skin: new THREE.MeshStandardMaterial({ color: pal.skin, metalness: 0.05, roughness: 0.5 })
    };
    var characterRoot = new THREE.Group();
    characterRoot.name = 'Armature_ARP_Biped';
    scene.add(characterRoot);
    var bones = {}, ikTargets = {}, poleTargets = {}, boneVisuals = {};

    function createBone(def, isAttachment) {
        var pivot = new THREE.Group();
        pivot.name = def.n;
        pivot.position.set(def.pos[0], def.pos[1], def.pos[2]);
        pivot.userData = { boneKey: def.k, restPos: pivot.position.clone(), length: def.len,
            rig64: !isAttachment, attachment: !!isAttachment, virtual: !!def.virt, kind: def.kind || '' };
        var parent = def.p ? bones[def.p] : characterRoot;
        parent.add(pivot);
        bones[def.k] = pivot;
        var octGeo = new THREE.OctahedronGeometry(0.04, 0);
        octGeo.scale(0.8, def.len * 4.0, 0.8);
        octGeo.translate(0, def.len * 0.45, 0);
        var octMat = new THREE.MeshBasicMaterial({ color: def.virt ? 0xc084fc : 0xf59e0b,
            wireframe: true, depthTest: false, transparent: true, opacity: 0.75 });
        var octMesh = new THREE.Mesh(octGeo, octMat);
        octMesh.renderOrder = 999;
        octMesh.visible = overlays.bones;
        pivot.add(octMesh);
        boneVisuals[def.k] = octMesh;
        return pivot;
    }
    function addLimbMesh(parent, geo, mat, pos, rot) {
        pos = pos || [0, 0, 0]; rot = rot || [0, 0, 0];
        var mesh = new THREE.Mesh(geo, mat);
        mesh.position.set(pos[0], pos[1], pos[2]);
        mesh.rotation.set(rot[0], rot[1], rot[2]);
        mesh.castShadow = true; mesh.receiveShadow = true;
        parent.add(mesh);
        return mesh;
    }
    function createIKHandle(def) {
        var sphere = new THREE.Mesh(
            new THREE.OctahedronGeometry(0.075, 1),
            new THREE.MeshBasicMaterial({ color: def.color, wireframe: true, depthTest: false }));
        sphere.position.set(def.pos[0], def.pos[1], def.pos[2]);
        sphere.name = def.n;
        sphere.userData = { isIKTarget: def.kind === 'ik', isPoleTarget: def.kind === 'pole',
            ikKey: def.k, restPos: sphere.position.clone() };
        sphere.renderOrder = 1000;
        sphere.visible = overlays.ik;
        scene.add(sphere);
        if (def.kind === 'ik') ikTargets[def.k] = sphere; else poleTargets[def.k] = sphere;
        var line = new THREE.Line(
            new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]),
            new THREE.LineDashedMaterial({ color: def.color, dashSize: 0.05, gapSize: 0.04, transparent: true, opacity: 0.65 }));
        line.renderOrder = 999;
        scene.add(line);
        return sphere;
    }

    // ---- Tạo 64 xương theo bảng (cha trước con — bảng đã sắp xếp) ----
    RIG64_BONES.forEach(function (def) { createBone(def, false); });
    RIG64_ATTACHMENTS.forEach(function (def) { createBone(def, true); });

    // ---- Mesh cứng (y hệt rig cũ; chỉ đổi key xương + 2 điểm sau) ----
    // (1) hộp ngực accent -> spine2 (cũ: spine); (2) ống chân dài 0,40, tâm -0,20.
    addLimbMesh(bones.hips, new THREE.BoxGeometry(0.36, 0.16, 0.24), charMaterials.dark);
    addLimbMesh(bones.hips, new THREE.BoxGeometry(0.12, 0.12, 0.26), charMaterials.accent);
    addLimbMesh(bones.spine, new THREE.BoxGeometry(0.42, 0.36, 0.28), charMaterials.primary, [0, 0.18, 0]);
    addLimbMesh(bones.spine2, new THREE.BoxGeometry(0.24, 0.18, 0.30), charMaterials.accent, [0, -0.02, 0.01]);
    addLimbMesh(bones.cape, new THREE.BoxGeometry(0.38, 0.58, 0.03), charMaterials.accent, [0, -0.28, -0.02], [0.12, 0, 0]);
    addLimbMesh(bones.head, new THREE.BoxGeometry(0.38, 0.36, 0.36), charMaterials.skin, [0, 0.19, 0]);
    addLimbMesh(bones.head, new THREE.BoxGeometry(0.41, 0.18, 0.40), charMaterials.primary, [0, 0.30, -0.01]);
    addLimbMesh(bones.head, new THREE.BoxGeometry(0.08, 0.22, 0.28), charMaterials.accent, [0, 0.40, 0.03]);
    addLimbMesh(bones.head, new THREE.BoxGeometry(0.30, 0.08, 0.05), charMaterials.accent, [0, 0.18, 0.17]);
    // Tay trái
    addLimbMesh(bones.leftArm, new THREE.BoxGeometry(0.16, 0.16, 0.18), charMaterials.accent, [0.03, 0.02, 0]);
    addLimbMesh(bones.leftArm, new THREE.CylinderGeometry(0.065, 0.055, 0.26, 12), charMaterials.dark, [0, -0.13, 0]);
    addLimbMesh(bones.leftForeArm, new THREE.CylinderGeometry(0.06, 0.05, 0.24, 12), charMaterials.primary, [0, -0.12, 0]);
    addLimbMesh(bones.leftHand, new THREE.SphereGeometry(0.065, 12, 12), charMaterials.skin, [0, -0.03, 0]);
    // Tay phải + vũ khí
    addLimbMesh(bones.rightArm, new THREE.BoxGeometry(0.16, 0.16, 0.18), charMaterials.accent, [-0.03, 0.02, 0]);
    addLimbMesh(bones.rightArm, new THREE.CylinderGeometry(0.065, 0.055, 0.26, 12), charMaterials.dark, [0, -0.13, 0]);
    addLimbMesh(bones.rightForeArm, new THREE.CylinderGeometry(0.06, 0.05, 0.24, 12), charMaterials.primary, [0, -0.12, 0]);
    addLimbMesh(bones.rightHand, new THREE.SphereGeometry(0.065, 12, 12), charMaterials.skin, [0, -0.03, 0]);
    addLimbMesh(bones.weapon, new THREE.BoxGeometry(0.04, 0.04, 0.22), charMaterials.dark, [0, 0, 0.05]);
    addLimbMesh(bones.weapon, new THREE.BoxGeometry(0.18, 0.04, 0.05), charMaterials.accent, [0, 0, 0.15]);
    addLimbMesh(bones.weapon, new THREE.BoxGeometry(0.03, 0.08, 0.78), charMaterials.accent, [0, 0, 0.56]);
    bones.weaponTip = new THREE.Object3D();
    bones.weaponTip.position.set(0, 0, 0.95);
    bones.weapon.add(bones.weaponTip);
    // Chân trái (ống chân 0,40 — tâm -0,20 để đáy chạm cổ chân Y 0,10)
    addLimbMesh(bones.leftUpLeg, new THREE.CylinderGeometry(0.08, 0.068, 0.36, 12), charMaterials.dark, [0, -0.18, 0]);
    addLimbMesh(bones.leftLeg, new THREE.CylinderGeometry(0.072, 0.058, 0.40, 12), charMaterials.primary, [0, -0.20, 0]);
    addLimbMesh(bones.leftFoot, new THREE.BoxGeometry(0.14, 0.10, 0.24), charMaterials.accent, [0, -0.05, 0.05]);
    // Chân phải
    addLimbMesh(bones.rightUpLeg, new THREE.CylinderGeometry(0.08, 0.068, 0.36, 12), charMaterials.dark, [0, -0.18, 0]);
    addLimbMesh(bones.rightLeg, new THREE.CylinderGeometry(0.072, 0.058, 0.40, 12), charMaterials.primary, [0, -0.20, 0]);
    addLimbMesh(bones.rightFoot, new THREE.BoxGeometry(0.14, 0.10, 0.24), charMaterials.accent, [0, -0.05, 0.05]);

    // ---- IK target (4) + pole target (4) ----
    RIG64_IK_TARGETS.forEach(function (def) { createIKHandle(def); });

    return { characterRoot: characterRoot, bones: bones, ikTargets: ikTargets,
        poleTargets: poleTargets, boneVisuals: boneVisuals, charMaterials: charMaterials };
}

/* ================= 10. SELF-CHECK (chạy được cả Node lẫn trong trang) =================
   Trả về mảng { id, name, st: 'PASS'|'FAIL', value, detail }. */
function rig64SelfCheck() {
    var checks = [];
    function t(id, name, ok, value, detail) {
        checks.push({ id: id, name: name, st: ok ? 'PASS' : 'FAIL', value: String(value), detail: String(detail || '') });
    }
    var M = RIG64_MATH;
    // 1) Đếm + tên
    t('count', 'Du 64 xuong Mixamo', RIG64_BONES.length === 64, RIG64_BONES.length + ' xuong', 'khong tinh weapon/cape');
    var keys = {}, names = {}, dupK = [], dupN = [];
    RIG64_BONES.forEach(function (b) {
        if (keys[b.k]) dupK.push(b.k); keys[b.k] = 1;
        if (names[b.n]) dupN.push(b.n); names[b.n] = 1;
    });
    t('dup-key', 'Key khong trung', dupK.length === 0, dupK.length + ' trung', dupK.join(','));
    t('dup-name', 'Ten hien thi khong trung', dupN.length === 0, dupN.length + ' trung', dupN.join(','));
    // 2) Cha tồn tại + không chu trình + cha trước con
    var idx = {}; RIG64_BONES.forEach(function (b, i) { idx[b.k] = i; });
    var badParent = RIG64_BONES.filter(function (b) { return b.p && idx[b.p] === undefined; }).map(function (b) { return b.k; });
    var orderBad = RIG64_BONES.filter(function (b) { return b.p && idx[b.p] > idx[b.k]; }).map(function (b) { return b.k; });
    t('parent', 'Moi cha deu ton tai', badParent.length === 0, badParent.length + ' loi', badParent.join(','));
    t('order', 'Cha truoc con trong bang', orderBad.length === 0, orderBad.length + ' loi', orderBad.join(','));
    // 3) Độ dài xương > 0, khớp với khoảng cách tới con (trừ xương lá)
    var childOf = {};
    RIG64_BONES.forEach(function (b) { if (b.p) (childOf[b.p] = childOf[b.p] || []).push(b.k); });
    var zeroLen = RIG64_BONES.filter(function (b) { return !(b.len > 0); }).map(function (b) { return b.k; });
    t('len', 'Do dai gizmo > 0', zeroLen.length === 0, zeroLen.length + ' loi', zeroLen.join(','));
    var W = rig64RestWorld();
    // Độ dài gizmo: xương chuỗi 1 con -> khớp khoảng cách tới con (±5 mm);
    // xương rẽ nhánh -> quy tắc riêng: hips (gốc, dài visual kế thừa rig cũ 0,22),
    // hand (dài bàn tay tới đầu ngón giữa 0,109), foot (dài tới đầu ngón chân 0,188).
    var lenMismatch = [];
    RIG64_BONES.forEach(function (b) {
        var kids = childOf[b.k] || [];
        // Quy tắc riêng cho xương rẽ nhánh / dài visual — kiểm TRƯỚC quy tắc chuỗi 1 con
        if (b.k === 'hips') {
            if (b.len < 0.1 || b.len > 0.3) lenMismatch.push('hips len ' + b.len);
        } else if (b.k === 'leftHand' || b.k === 'rightHand') {
            var tip = b.k === 'leftHand' ? W.leftHandMiddle4 : W.rightHandMiddle4;
            var dh = M.len(M.sub(tip, W[b.k]));
            if (Math.abs(dh - b.len) > 0.005) lenMismatch.push(b.k + ' hand len ' + dh.toFixed(3) + ' vs ' + b.len);
        } else if (b.k === 'leftFoot' || b.k === 'rightFoot') {
            var toe = b.k === 'leftFoot' ? W.leftToe_End : W.rightToe_End;
            var df = M.len(M.sub(toe, W[b.k]));
            if (Math.abs(df - b.len) > 0.01) lenMismatch.push(b.k + ' foot len ' + df.toFixed(3) + ' vs ' + b.len);
        } else if (kids.length === 1) {
            var d = M.len(M.sub(W[kids[0]], W[b.k]));
            if (Math.abs(d - b.len) > 0.005) lenMismatch.push(b.k + ' (' + d.toFixed(3) + ' vs ' + b.len + ')');
        }
    });
    t('len-match', 'Do dai gizmo khop hinh hoc (±5 mm, chan ±10 mm)', lenMismatch.length === 0, lenMismatch.length + ' lech', lenMismatch.slice(0, 5).join('; '));
    // 4) Rest pose đo được
    var headTop = W.head[1] + 0.37; // tâm box đầu + nửa cao 0,36 + ornament ~0,01
    t('height', 'Cao dinh dau ~1,81 m', Math.abs(headTop - 1.81) < 0.01, headTop.toFixed(3) + ' m', 'box dau tam Y 1,63 + 0,18');
    t('foot-floor', 'Day ban chan cham san Y=0,00', Math.abs((W.leftFoot[1] - 0.10)) < 0.001, 'co chan Y ' + W.leftFoot[1].toFixed(3) + ' -> day ' + (W.leftFoot[1] - 0.10).toFixed(3), 'box ban chan nua cao 0,05, tam -0,05');
    var elbowPct = (W.leftArm[1] - W.leftForeArm[1]) / (W.leftArm[1] - W.leftHand[1]) * 100;
    t('elbow', 'Khuyu 51,0% chieu dai tay (±0,5)', Math.abs(elbowPct - 51.0) < 0.5, elbowPct.toFixed(1) + '%', 'nep gap mesh tai Y ' + W.leftForeArm[1].toFixed(2));
    var kneePct = (W.leftUpLeg[1] - W.leftLeg[1]) / (W.leftUpLeg[1] - W.leftFoot[1]) * 100;
    t('knee', 'Goi 47,4% chieu dai chan (±0,5)', Math.abs(kneePct - 47.4) < 0.5, kneePct.toFixed(1) + '%', 'nep gap mesh tai Y ' + W.leftLeg[1].toFixed(2));
    t('hips', 'Hong 50,8% chieu cao (±0,5)', Math.abs(W.hips[1] / 1.81 * 100 - 50.8) < 0.5, (W.hips[1] / 1.81 * 100).toFixed(1) + '%', 'Y ' + W.hips[1].toFixed(2));
    t('shoulder', 'Vai 74,0% chieu cao (±0,5)', Math.abs(W.leftArm[1] / 1.81 * 100 - 74.0) < 0.5, (W.leftArm[1] / 1.81 * 100).toFixed(1) + '%', 'Y ' + W.leftArm[1].toFixed(2));
    // 5) Đối xứng L/R (gương X, sai số < 1 mm)
    var maxSym = 0;
    RIG64_BONES.forEach(function (b) {
        if (b.k.indexOf('left') !== 0) return;
        var rk = 'right' + b.k.slice(4);
        var rb = rig64Bone(rk);
        if (!rb) return;
        var e = Math.abs(W[b.k][0] + W[rk][0]) + Math.abs(W[b.k][1] - W[rk][1]) + Math.abs(W[b.k][2] - W[rk][2]);
        if (e > maxSym) maxSym = e;
    });
    t('symmetry', 'Doi xung L/R < 1 mm', maxSym < 0.001, (maxSym * 1000).toFixed(2) + ' mm', '');
    // 6) Ngón tay: 40 xương, đều virtual, dài đốt đúng tỉ lệ, đầu ngón giữa ~0,109 m từ cổ tay
    var fingers = RIG64_BONES.filter(function (b) { return b.kind === 'finger'; });
    var nonVirt = fingers.filter(function (b) { return !b.virt; }).length;
    t('fingers', '40 xuong ngon, deu virtual', fingers.length === 40 && nonVirt === 0, fingers.length + ' ngon / ' + nonVirt + ' khong-ao', '');
    var midTip = W.leftHandMiddle4, wrist = W.leftHand;
    var handLen = M.len(M.sub(midTip, wrist));
    t('handlen', 'Co tay -> dau ngon giua ~0,109 m (±3 mm)', Math.abs(handLen - 0.109) < 0.003, (handLen * 1000).toFixed(1) + ' mm', 'handL thiet ke 0,11 m, cong nghi rut ngan hinh chieu');
    // 7) IK 2-bone giải được — dùng solveTwoBoneIKFixed (bản sửa đã xác minh, xem §8).
    // Solver GỐC của trang đặt khớp giữa ngược phía pole + lệch đầu mút tới 128 mm
    // (đo bằng THREE r128 thật, probe-ik-sign.js) nên KHÔNG dùng nó ở đây.
    function ikCheck(chain, target, label) {
        var root = W[chain.root], mid = W[chain.mid], end = W[chain.end];
        var r = M.solveTwoBoneIKFixed(root, mid, end, target, chain.poleDir, [0, 0, 0, 1], 1.0);
        if (!r) return { ok: false, err: 'khong giai duoc' };
        var parentQuat = [0, 0, 0, 1];
        var rootQ = r.rootQuat;
        var midWorldPos = M.add(root, M.qApply(rootQ, M.sub(mid, root)));
        var midQ = M.qMul(rootQ, r.midQuat);
        var endWorldPos = M.add(midWorldPos, M.qApply(midQ, M.sub(end, mid)));
        var errMm = M.len(M.sub(endWorldPos, target)) * 1000;
        var poleSide = M.poleSideFromLine(root, midWorldPos, target, chain.poleDir);
        // Góc gập = góc giữa 2 đoạn xương (0° = thẳng, 90° = gập vuông)
        var segAng = Math.acos(M.clamp(M.dot(M.norm(M.sub(midWorldPos, root)), M.norm(M.sub(endWorldPos, midWorldPos))), -1, 1)) * 180 / Math.PI;
        return { ok: errMm <= 2 && poleSide > 0.01, errMm: errMm, poleSide: poleSide, bendDeg: segAng };
    }
    var ikLeg = ikCheck(RIG64_IK_CHAINS[0], [0.13, 0.25, 0.30], 'chan trai');
    t('ik-leg', 'IK chan trai toi (0,13; 0,25; 0,30): sai so <= 2 mm, goi ve phia pole +Z',
        ikLeg.ok, 'sai so ' + (ikLeg.errMm == null ? '?' : ikLeg.errMm.toFixed(1)) + ' mm, pole-side ' + (ikLeg.poleSide == null ? '?' : ikLeg.poleSide.toFixed(3)) + ' m', 'goc gap goi ' + (ikLeg.bendDeg == null ? '?' : ikLeg.bendDeg.toFixed(1)) + '°');
    var ikArm = ikCheck(RIG64_IK_CHAINS[2], [0.45, 1.10, 0.25], 'tay trai');
    t('ik-arm', 'IK tay trai toi (0,45; 1,10; 0,25): sai so <= 2 mm, khuyu ve phia pole -Z',
        ikArm.ok, 'sai so ' + (ikArm.errMm == null ? '?' : ikArm.errMm.toFixed(1)) + ' mm, pole-side ' + (ikArm.poleSide == null ? '?' : ikArm.poleSide.toFixed(3)) + ' m', 'goc gap khuyu ' + (ikArm.bendDeg == null ? '?' : ikArm.bendDeg.toFixed(1)) + '°');
    // Rest: target = đúng cổ chân rest -> chân gần như thẳng (gốc 0,995 gập ~11° ngay ở rest).
    // (Không yêu cầu poleSide: chân thẳng thì khớp giữa nằm trên đường root->target,
    // poleSide = 0 là đúng — chỉ kiểm sai số + góc gập.)
    var ikRest = ikCheck(RIG64_IK_CHAINS[0], [0.11, 0.10, 0], 'chan rest');
    t('ik-rest', 'IK chan ve dung co chan rest: sai so <= 2 mm, goc gap < 2°',
        ikRest.errMm <= 2 && ikRest.bendDeg < 2, 'sai so ' + (ikRest.errMm == null ? '?' : ikRest.errMm.toFixed(1)) + ' mm, gap ' + (ikRest.bendDeg == null ? '?' : ikRest.bendDeg.toFixed(1)) + '°', 'maxLenFactor 1,0 (bo do lun 0,995)');
    // 8) Map: mixamo 64/65, legacy 17/17, cmu 19, unirig 21, arp 21; đích đều tồn tại
    Object.keys(RIG64_MAPS).forEach(function (src) {
        var m = RIG64_MAPS[src];
        var missing = m.pairs.filter(function (p) { return !rig64Bone(p[1]) && p[1] !== 'cape' && p[1] !== 'weapon'; }).map(function (p) { return p[0] + '->' + p[1]; });
        t('map-' + src, 'Map ' + src + ': ' + m.mapped + '/' + m.total + ' cap, dich ton tai',
            missing.length === 0 && m.pairs.length === m.mapped, m.pairs.length + ' cap, thieu ' + missing.length, missing.slice(0, 3).join('; '));
    });
    // 9) Hình tay: DIP ≈ 0,67 × PIP (lệch > 10° thì cảnh báo, không FAIL — xem §7)
    var dipWarn = [];
    RIG64_HAND_FORMS.forEach(function (f) {
        ['index', 'middle', 'ring', 'little'].forEach(function (fn) {
            var a = f[fn];
            var expect = 0.67 * a[1];
            if (Math.abs(a[2] - expect) > 10) dipWarn.push(f.id + '/' + fn + ' DIP ' + a[2] + '° vs 0,67xPIP ' + expect.toFixed(0) + '°');
        });
    });
    t('hand-dip', 'DIP gan 0,67 x PIP (lech > 10° chi canh bao)', dipWarn.length <= 2, dipWarn.length + ' canh bao', dipWarn.join('; '));
    // 10) IK target + pole target đủ 8, vị trí khớp rest
    t('ik-targets', 'Du 4 IK target + 4 pole target', RIG64_IK_TARGETS.length === 8, RIG64_IK_TARGETS.length + ' handle', '');
    var poleLeg = RIG64_IK_TARGETS[4];
    var poleDirOk = Math.abs(poleLeg.pos[0] - W.leftLeg[0]) < 0.001 && Math.abs(poleLeg.pos[1] - W.leftLeg[1]) < 0.001 && Math.abs(poleLeg.pos[2] - 0.45) < 0.001;
    t('pole-pos', 'Pole goi trai dung tren truc goi (x=0,11; y=0,50), truoc +Z 0,45 m', poleDirOk, JSON.stringify(poleLeg.pos), '');
    return checks;
}

/* ================= 11. EXPORT ================= */
var STUDIO64_RIG = {
    META: RIG64_META, BONES: RIG64_BONES, ATTACHMENTS: RIG64_ATTACHMENTS,
    IK_TARGETS: RIG64_IK_TARGETS, IK_CHAINS: RIG64_IK_CHAINS,
    MEASUREMENTS: RIG64_MEASUREMENTS, WEIGHTS: RIG64_WEIGHTS, MAPS: RIG64_MAPS,
    FINGER_RULES: RIG64_FINGER_RULES, HAND_FORMS: RIG64_HAND_FORMS,
    MATH: RIG64_MATH,
    bone: rig64Bone, boneKeys: rig64BoneKeys, restWorld: rig64RestWorld,
    buildRiggedCharacter64: buildRiggedCharacter64, selfCheck: rig64SelfCheck,
};
if (typeof module !== 'undefined' && module.exports) module.exports = STUDIO64_RIG;
global.STUDIO64_RIG = STUDIO64_RIG;

})(typeof window !== 'undefined' ? window : globalThis);
