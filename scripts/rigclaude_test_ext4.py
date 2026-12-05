"""Bo test mo rong dot 1a (ext4) — GOP LUAT MOI vong 1a (2026-12-03).

Nguon (chi lay y tuong + nguong, VIET LAI logic bang Python/numpy tren du lieu GLB,
KHONG import/copy code cua ho):
- animationsight 0.7.2 (VortexJer/AISight, MIT) — 14 muc M1-M14, nhom A/B/L/N/O/J/W.
- vrm-validator (mrxz/vrm-validator, Apache-2.0) — 56 luat VRM-01..56, nhom moi 'VR'.
- assimp ValidateDataStructure + FindInvalidData (BSD 3-clause) — 12/19 luat giu lai.
- trimesh 5.2.2 (MIT) — 14 muc M01-M14 (M05b tach rieng), nhom G/E.

LUAT DA CO -> BO QUA (ghi ro trung voi luat nao, khong do lai):
- assimp M04, M07 (key time khong tang) = GEN_S_anim_input_non_increasing (S, KHRONOS).
- assimp M08 (bone rong 0 weight) = R.unused_joints (INFO; assimp WARN, giu INFO cu).
- assimp M10 (trung ten bone trong mesh) = GEN_S_rig_structure (trung ten xuong).
- assimp M14 (UV NaN/Inf) = GEN_S_accessor_invalid_float (S, moi accessor float).
- assimp M16 (normal do dai 0) = GEN_S_accessor_vec3_non_unit (S, |n|=0 lech 1 > 0.00674).
- assimp M17 phan NaN/Inf cua tangent = GEN_S_accessor_invalid_float; chi giu phan
  "moi tangent giong het nhau" (Warning).
- assimp M19 (texture can UV nhung mesh khong co UV) = E.uv_missing (tam giac khong UV).
- trimesh M04 (winding rieng) = E.winding + G.winding (cung phep dem canh chung cung chieu).
- trimesh M06 phan dinh NaN/Inf = GEN_S_accessor_invalid_float; chi giu phan degree 1-2.
Tong moi thuc te: 14 + 56 + 12 + 14 = 96 luat -> 456 + 96 = 552 luat (dem bang AST).

QUY UOC NHOM: nhom 'VR' moi cho VRM (trong so 0,01 nhu cac nhom ext; 'V' da la nhom
Interpolation/giat nen khong dung 'V'). Cac luat khac dung nhom goc (A/B/G/E/L/N/O/J/R/S/U/W).
File VRM: phat hien bang extensionsUsed (khong bang duoi file). File khong phai VRM ->
toan bo nhom VR bao INFO 'khong ap dung', khong FAIL/WARN. VRM-55/56 chi chay tren file
VRM (lech chuan co chu dich so voi code goc — code goc phat tren moi file co
KHR_texture_transform; GLB thuong dung rotation/texCoord la hop le).
Luu y ky thuat: 'indices' la khoa cua primitive, KHONG phai cua attributes
(code cu tung dem sai so tam giac vi loi nay).
"""
import base64
import math
import re

import numpy as np

import rigclaude as rc

try:
    import rigclaude_test as T
except Exception:  # chay doc lap: mot so check dung T.* se bo qua
    T = None

FPS = 30.0
DT = 1.0 / FPS
GRAV = 9.81

DIAG_RULES_EXT4 = [
    # --- animationsight (MIT) ---
    dict(prefix='GEN_AS_ground_pen', rule='GEN_AS_ground_pen',
         cause='Khớp chìm dưới sàn > 5 mm (animationsight ground-penetration, FAIL duy nhất của họ) — gót/chân chìm mà mắt thường bỏ qua.',
         fix='Nâng khớp chìm khỏi sàn trong clip (Blender Graph Editor: key vị trí khớp/chân), kiểm lại bằng rigclaude_test.py.', priority='high'),
    dict(prefix='GEN_AS_foot_slide_abs', rule='GEN_AS_foot_slide_abs',
         cause='Chân đang planted (cao < 30 mm, tốc độ < 120 mm/s) mà trôi ngang > 50 mm/s (animationsight foot-sliding) — trượt nhanh tức thời, khác luật A.slide đo tổng độ trượt tương đối.',
         fix='Plant chân khi chạm đất (khóa vị trí bàn chân trong đoạn chạm đất) rồi kiểm lại.', priority='medium'),
    dict(prefix='GEN_AS_contact_def', rule='GEN_AS_contact_def',
         cause='Định nghĩa contact plant/lift chuẩn animationsight (planted: cao < 30 mm và tốc độ < 120 mm/s; on_ground chỉ theo cao độ) — chỉ báo số event, không chấm FAIL/WARN.',
         fix='Không cần sửa (INFO). Dùng làm nền cho các luật trượt/bay.', priority='low'),
    dict(prefix='GEN_AS_motion_pop', rule='GEN_AS_motion_pop',
         cause='Spike gia tốc 1 frame giữa clip (animationsight motion-pop): robust z > 12 và gia tốc ≥ 4× vùng lân cận; ≥ 4 khớp cùng dính = pose snap, ít hơn = joint pop.',
         fix='Xóa/làm mượt key lỗi ở frame báo (Graph Editor: chọn key spike, làm mượt), kiểm lại.', priority='high'),
    dict(prefix='GEN_AS_ballistics', rule='GEN_AS_ballistics',
         cause='Bay sai vật lý (animationsight floaty/heavy-flight): fit parabola cho COM ở đoạn bay ≥ 5 frame, tỉ lệ gia tốc rơi / 9,81 ngoài [0,75; 1,3] — rơi chậm (floaty) hoặc rơi vội (heavy).',
         fix='Sửa đường bay COM cho rơi đúng 1 g (điều chỉnh key Hips theo parabola), hoặc rút ngắn đoạn bay.', priority='medium'),
    dict(prefix='GEN_AS_root_on_rails', rule='GEN_AS_root_on_rails',
         cause='Bay mà COM không rơi (animationsight root-on-rails): đoạn bay ≥ 5 frame mà COM tăng tốc đi lên (r ≤ 0) hoặc gần phẳng (|r| < 0,09 và biên độ dọc < 0,5× độ rơi kỳ vọng) — root bị kéo trên ray, không phải nhảy thật.',
         fix='Làm lại root motion đoạn bay theo parabola rơi tự do, hoặc bỏ đoạn bay giả.', priority='high'),
    dict(prefix='GEN_AS_loop_seam_rel', rule='GEN_AS_loop_seam_rel',
         cause='Mối nối loop lệch so với chuyển động điển hình của chính clip (animationsight loop-discontinuity): gap cuối–đầu (đã trừ root travel) lớn hơn 2× bước frame điển hình (median max step từng frame).',
         fix='python3 rigclaude.py loopfix {f} {f}_loop.glb  (nối frame cuối về tư thế đầu) hoặc bake lại clip loop kín.', priority='medium'),
    dict(prefix='GEN_AS_com_dempster', rule='GEN_AS_com_dempster',
         cause='Trọng tâm COM tính bằng khối lượng đoạn Dempster (animationsight) — chỉ báo số COM (min/max/mean), không chấm FAIL/WARN.',
         fix='Không cần sửa (INFO). Dùng làm nền cho các luật cân bằng/bay.', priority='low'),
    dict(prefix='GEN_AS_floor_p10', rule='GEN_AS_floor_p10',
         cause='Sàn suy luận bằng phân vị 10% của điểm thấp nhất mỗi frame (animationsight) — không lấy min clip (min sẽ nuốt lỗi xuyên sàn). Chỉ báo số, không chấm FAIL/WARN.',
         fix='Không cần sửa (INFO). Dùng làm nền cho luật xuyên sàn khi sàn GLB lệch y=0.', priority='low'),
    dict(prefix='GEN_AS_balance_support', rule='GEN_AS_balance_support',
         cause='Khoảng cách COM tới đế đỡ (animationsight): 1 điểm tiếp xúc = khoảng cách tới điểm; ≥ 2 điểm = khoảng cách tới đoạn thẳng nối 2 điểm cực trị. Không đặt ngưỡng (walk sạch đã 173,8 mm) — chỉ báo max/mean + tỉ lệ frame bay.',
         fix='Không cần sửa (INFO). Đọc kèm tỉ lệ frame bay.', priority='low'),
    dict(prefix='GEN_AS_angular_geodesic', rule='GEN_AS_angular_geodesic',
         cause='Tốc độ góc từng khớp bằng góc geodesic R(f+1)·R(f)ᵀ (animationsight) — không phụ thuộc thứ tự kênh Euler/gimbal. Chỉ báo peak, không chấm FAIL/WARN.',
         fix='Không cần sửa (INFO).', priority='low'),
    dict(prefix='GEN_AS_com_height_guard', rule='GEN_AS_com_height_guard',
         cause='COM mean ngoài [0,45; 0,65]× chiều cao nhân vật — clip có thể sai scale (bản GLB của gravity-unit-suspect; ngưỡng tỉ lệ đề xuất, suy từ COM người thật 900–1100 mm trên người 1,7 m).',
         fix='Kiểm tra scale nhân vật/clip (Hips ×100? root offset?) rồi xuất lại đúng mét.', priority='medium'),
    dict(prefix='GEN_AS_oneshot_flag', rule='GEN_AS_oneshot_flag',
         cause='Cờ intent oneshot (animationsight): GLB không khai báo ý đồ clip nên kiểm loop chạy ở chế độ auto — clip 1 lần (jump/hit/gesture) có thể bị báo loop oan.',
         fix='Không cần sửa (INFO). Nếu clip là oneshot thì bỏ qua cảnh báo loop.', priority='low'),
    dict(prefix='GEN_AS_com_weights_unknown', rule='GEN_AS_com_weights_unknown',
         cause='Tên khớp không nhận ra được (match < max(3; tổng khớp/4)) nên COM dùng trọng số đều thay vì khối lượng đoạn — mọi luật dùng COM chỉ mang tính tham khảo.',
         fix='Đặt tên khớp theo chuẩn Mixamo/VRM để COM tính đúng khối lượng đoạn.', priority='low'),
    # --- VRM validator (Apache-2.0) — nhom VR ---
    dict(prefix='GEN_VR_vrm01', rule='GEN_VR_vrm01',
         cause='File VRM thiếu extension VRMC_vrm (mã VRM1_NO_VRM_EXTENSION) — file có ý định VRM mà không có extension VRM 1.0; chứa VRM 0.x thì chỉ Warning (VRM 0.x không được validate).',
         fix='Xuất lại file theo VRM 1.0 (VRMC_vrm), hoặc bỏ ý định VRM khỏi file.', priority='high'),
    dict(prefix='GEN_VR_vrm02', rule='GEN_VR_vrm02',
         cause='Primitive có TANGENT trong file VRM (mã VRM1_MESH_PRIMITIVE_TANGENTS) — importer VRM tự sinh tangent, không nên lưu sẵn.',
         fix='Xuất lại không kèm TANGENT (để importer tự sinh).', priority='low'),
    dict(prefix='GEN_VR_vrm03', rule='GEN_VR_vrm03',
         cause='specVersion của VRMC_vrm phải đúng "1.0" (regex ^1\\.0$; thiếu → UNDEFINED_PROPERTY, sai → PATTERN_MISMATCH).',
         fix='Sửa extensions.VRMC_vrm.specVersion thành "1.0".', priority='high'),
    dict(prefix='GEN_VR_vrm04', rule='GEN_VR_vrm04',
         cause='meta và humanoid là bắt buộc trong VRMC_vrm (thiếu → UNDEFINED_PROPERTY).',
         fix='Bổ sung meta và humanoid vào extensions.VRMC_vrm.', priority='high'),
    dict(prefix='GEN_VR_vrm05', rule='GEN_VR_vrm05',
         cause='meta.name không được rỗng (regex ".", ≥ 1 ký tự).',
         fix='Đặt tên cho meta.name.', priority='high'),
    dict(prefix='GEN_VR_vrm06', rule='GEN_VR_vrm06',
         cause='meta.authors phải có ít nhất 1 tác giả (rỗng → EMPTY_ENTITY; trùng → DUPLICATE_ELEMENTS).',
         fix='Thêm ít nhất 1 tác giả vào meta.authors.', priority='high'),
    dict(prefix='GEN_VR_vrm07', rule='GEN_VR_vrm07',
         cause='meta.licenseUrl phải đúng "https://vrm.dev/licenses/1.0/" (thiếu → Error; sai giá trị → Warning VALUE_NOT_IN_LIST).',
         fix='Sửa meta.licenseUrl thành đúng URL license VRM 1.0.', priority='high'),
    dict(prefix='GEN_VR_vrm08', rule='GEN_VR_vrm08',
         cause='meta.avatarPermission phải thuộc {onlyAuthor, onlySeparatelyLicensedPerson, everyone} (sai → Warning).',
         fix='Sửa avatarPermission về 1 trong 3 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm09', rule='GEN_VR_vrm09',
         cause='meta.commercialUsage phải thuộc {personalNonProfit, personalProfit, corporation} (sai → Warning).',
         fix='Sửa commercialUsage về 1 trong 3 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm10', rule='GEN_VR_vrm10',
         cause='meta.creditNotation phải thuộc {required, unnecessary} (sai → Warning).',
         fix='Sửa creditNotation về 1 trong 2 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm11', rule='GEN_VR_vrm11',
         cause='meta.modification phải thuộc {prohibited, allowModification, allowModificationRedistribution} (sai → Warning).',
         fix='Sửa modification về 1 trong 3 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm12', rule='GEN_VR_vrm12',
         cause='Thumbnail chỉ nhận JPEG/PNG (mã VRM1_INVALID_THUMBNAIL_IMAGE_MIME_TYPE) — mime thực tế sau khi decode.',
         fix='Đổi thumbnail sang JPEG hoặc PNG.', priority='high'),
    dict(prefix='GEN_VR_vrm13', rule='GEN_VR_vrm13',
         cause='Thumbnail nên đúng 1024×1024 (mã VRM1_NON_RECOMMENDED_THUMBNAIL_RESOLUTION) — khác kích thước thì Warning.',
         fix='Resize thumbnail về 1024×1024.', priority='low'),
    dict(prefix='GEN_VR_vrm14', rule='GEN_VR_vrm14',
         cause='meta.thumbnailImage trỏ tới image không tồn tại (UNRESOLVED_REFERENCE).',
         fix='Sửa thumbnailImage trỏ tới image có thật trong images[].', priority='high'),
    dict(prefix='GEN_VR_vrm15', rule='GEN_VR_vrm15',
         cause='Thiếu xương bắt buộc VRM 1.0 (15 slot: hips, spine, head, left/right UpperLeg/LowerLeg/Foot/UpperArm/LowerArm/Hand) — thiếu 1 slot = 1 Error (file có extension VRM mà thiếu slot bắt buộc là Error, không phải Warning).',
         fix='Bổ sung đủ 15 xương bắt buộc vào humanoid.humanBones.', priority='high'),
    dict(prefix='GEN_VR_vrm16', rule='GEN_VR_vrm16',
         cause='Tên slot humanoid lạ (chỉ 55 tên chuẩn được phép; key lạ → Warning).',
         fix='Đổi tên slot lạ về 1 trong 55 tên chuẩn VRM 1.0.', priority='low'),
    dict(prefix='GEN_VR_vrm17', rule='GEN_VR_vrm17',
         cause='humanBone trỏ tới node không tồn tại (index ngoài [0, số node)).',
         fix='Sửa humanBones.<slot>.node trỏ tới node có thật.', priority='high'),
    dict(prefix='GEN_VR_vrm18', rule='GEN_VR_vrm18',
         cause='Hai slot humanoid dùng chung 1 node (mã VRM1_BONE_NOT_UNIQUE) — mỗi node chỉ ở tối đa 1 slot.',
         fix='Gán node riêng cho mỗi slot humanoid.', priority='high'),
    dict(prefix='GEN_VR_vrm19', rule='GEN_VR_vrm19',
         cause='Hierarchy cha-con humanoid sai theo spec VRM 1.0 (SPEC-ONLY: code validator không kiểm; đã đối chiếu spec — neck←upperChest, shoulder←upperChest, chuỗi dọc hips→spine→chest?→upperChest?→neck→head).',
         fix='Sửa cây xương cho đúng hierarchy VRM 1.0 (cha gần nhất trong cây node phải là xương humanoid đúng theo spec).', priority='high'),
    dict(prefix='GEN_VR_vrm20', rule='GEN_VR_vrm20',
         cause='Scale của node xương humanoid ≤ 0 (SPEC-ONLY: spec cấm scale 0; scale = 0 hoặc âm → xương suy biến).',
         fix='Sửa scale xương humanoid về > 0 cả 3 thành phần.', priority='high'),
    dict(prefix='GEN_VR_vrm21', rule='GEN_VR_vrm21',
         cause='Preset expression dùng tên lạ (chỉ 18 tên chuẩn: aa, angry, blink, blinkLeft, blinkRight, ee, happy, ih, lookDown, lookLeft, lookRight, lookUp, neutral, oh, ou, relaxed, sad, surprised; key lạ → Warning).',
         fix='Đổi preset lạ về tên chuẩn, hoặc chuyển sang expressions.custom (tên tự do).', priority='low'),
    dict(prefix='GEN_VR_vrm22', rule='GEN_VR_vrm22',
         cause='overrideBlink/overrideLookAt/overrideMouth phải thuộc {none, block, blend} (sai → Warning).',
         fix='Sửa override về 1 trong 3 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm23', rule='GEN_VR_vrm23',
         cause='MorphTargetBind trỏ tới node không có mesh (mã VRM1_MORPH_TARGET_NODE_WITHOUT_MESH) hoặc index vượt số morph target của mesh.',
         fix='Sửa morphTargetBinds trỏ tới node có mesh và index < số morph target.', priority='high'),
    dict(prefix='GEN_VR_vrm24', rule='GEN_VR_vrm24',
         cause='MorphTargetBind thiếu weight hoặc weight không phải số (bắt buộc, kiểu số; code gốc không đặt min/max nên không kiểm [0,1]).',
         fix='Bổ sung weight kiểu số cho morphTargetBind.', priority='high'),
    dict(prefix='GEN_VR_vrm25', rule='GEN_VR_vrm25',
         cause='MaterialColorBind: material không tồn tại hoặc targetValue không đúng 4 số (RGBA).',
         fix='Sửa materialColorBinds: material tồn tại, targetValue đúng 4 số.', priority='high'),
    dict(prefix='GEN_VR_vrm26', rule='GEN_VR_vrm26',
         cause='TextureTransformBind: material không tồn tại hoặc scale/offset không đúng 2 số.',
         fix='Sửa textureTransformBinds: material tồn tại, scale/offset đúng 2 số.', priority='high'),
    dict(prefix='GEN_VR_vrm27', rule='GEN_VR_vrm27',
         cause='lookAt.type phải thuộc {bone, expression} (sai → Warning).',
         fix='Sửa lookAt.type về bone hoặc expression.', priority='low'),
    dict(prefix='GEN_VR_vrm28', rule='GEN_VR_vrm28',
         cause='lookAt.offsetFromHeadBone phải đúng 3 số (sai độ dài → Error).',
         fix='Sửa offsetFromHeadBone thành đúng 3 số.', priority='high'),
    dict(prefix='GEN_VR_vrm29', rule='GEN_VR_vrm29',
         cause='rangeMap (horizontalInner/Outer, verticalDown/Up): inputMaxValue/outputScale phải là số (code gốc không đặt min/max nên không kiểm dấu/khoảng).',
         fix='Sửa rangeMap: inputMaxValue và outputScale đều là số.', priority='high'),
    dict(prefix='GEN_VR_vrm30', rule='GEN_VR_vrm30',
         cause='MeshAnnotation: node không tồn tại (Error) hoặc type không thuộc {auto, both, thirdPersonOnly, firstPersonOnly} (Warning).',
         fix='Sửa meshAnnotations: node tồn tại, type đúng enum.', priority='high'),
    dict(prefix='GEN_VR_vrm31', rule='GEN_VR_vrm31',
         cause='specVersion của VRMC_springBone phải đúng "1.0" (regex ^1\\.0$).',
         fix='Sửa extensions.VRMC_springBone.specVersion thành "1.0".', priority='high'),
    dict(prefix='GEN_VR_vrm32', rule='GEN_VR_vrm32',
         cause='Spring có 0 joint (thiếu → UNDEFINED_PROPERTY; rỗng → EMPTY_ENTITY) — mỗi spring cần ít nhất 1 joint.',
         fix='Thêm ít nhất 1 joint vào spring rỗng.', priority='high'),
    dict(prefix='GEN_VR_vrm33', rule='GEN_VR_vrm33',
         cause='Spring joint trỏ tới node không tồn tại.',
         fix='Sửa joints[].node trỏ tới node có thật.', priority='high'),
    dict(prefix='GEN_VR_vrm34', rule='GEN_VR_vrm34',
         cause='Joint hitRadius/stiffness/gravityPower < 0 (mặc định 0/1/0) — phải ≥ 0.',
         fix='Sửa hitRadius/stiffness/gravityPower về ≥ 0.', priority='high'),
    dict(prefix='GEN_VR_vrm35', rule='GEN_VR_vrm35',
         cause='Joint dragForce ngoài [0, 1] (mặc định 0.5).',
         fix='Sửa dragForce về trong [0, 1].', priority='high'),
    dict(prefix='GEN_VR_vrm36', rule='GEN_VR_vrm36',
         cause='Joint gravityDir không đúng 3 số (mặc định [0, -1, 0]).',
         fix='Sửa gravityDir thành đúng 3 số.', priority='high'),
    dict(prefix='GEN_VR_vrm37', rule='GEN_VR_vrm37',
         cause='Spring center trỏ tới node không tồn tại.',
         fix='Sửa springs[].center trỏ tới node có thật (hoặc bỏ center).', priority='high'),
    dict(prefix='GEN_VR_vrm38', rule='GEN_VR_vrm38',
         cause='Spring colliderGroups trỏ tới group không tồn tại hoặc trùng index.',
         fix='Sửa colliderGroups trỏ tới group có thật, không trùng.', priority='high'),
    dict(prefix='GEN_VR_vrm39', rule='GEN_VR_vrm39',
         cause='Collider shape phải đúng 1 trong {sphere, capsule} (0 hoặc 2 shape → ONE_OF_MISMATCH).',
         fix='Cho collider đúng 1 shape: sphere hoặc capsule.', priority='high'),
    dict(prefix='GEN_VR_vrm40', rule='GEN_VR_vrm40',
         cause='Collider thiếu node hoặc node không tồn tại (node là bắt buộc theo code).',
         fix='Bổ sung colliders[].node trỏ tới node có thật.', priority='high'),
    dict(prefix='GEN_VR_vrm41', rule='GEN_VR_vrm41',
         cause='Sphere/capsule thiếu offset/radius/tail hoặc sai độ dài (offset/tail đúng 3 số, radius kiểu số; code gốc không đặt min nên radius ≤ 0 vẫn pass — không kiểm thêm).',
         fix='Bổ sung đủ offset[3]/radius/tail[3] cho shape collider.', priority='high'),
    dict(prefix='GEN_VR_vrm42', rule='GEN_VR_vrm42',
         cause='ColliderGroup colliders thiếu/rỗng, trỏ tới collider không tồn tại, hoặc trùng index.',
         fix='Sửa colliderGroups[].colliders: không rỗng, index tồn tại, không trùng.', priority='high'),
    dict(prefix='GEN_VR_vrm43', rule='GEN_VR_vrm43',
         cause='specVersion của VRMC_materials_mtoon phải đúng "1.0" (regex ^1\\.0$).',
         fix='Sửa material.extensions.VRMC_materials_mtoon.specVersion thành "1.0".', priority='high'),
    dict(prefix='GEN_VR_vrm44', rule='GEN_VR_vrm44',
         cause='MToon renderQueueOffsetNumber ngoài [-9, 9] (mặc định 0).',
         fix='Sửa renderQueueOffsetNumber về trong [-9, 9].', priority='high'),
    dict(prefix='GEN_VR_vrm45', rule='GEN_VR_vrm45',
         cause='MToon shadeColorFactor/matcapFactor/parametricRimColorFactor/outlineColorFactor không đúng 3 số.',
         fix='Sửa 4 color factor MToon thành đúng 3 số mỗi cái.', priority='high'),
    dict(prefix='GEN_VR_vrm46', rule='GEN_VR_vrm46',
         cause='MToon rimLightingMixFactor ngoài [0, 1] (mặc định 1.0).',
         fix='Sửa rimLightingMixFactor về trong [0, 1].', priority='high'),
    dict(prefix='GEN_VR_vrm47', rule='GEN_VR_vrm47',
         cause='MToon parametricRimFresnelPowerFactor < 0 (mặc định 5.0) — phải ≥ 0.',
         fix='Sửa parametricRimFresnelPowerFactor về ≥ 0.', priority='high'),
    dict(prefix='GEN_VR_vrm48', rule='GEN_VR_vrm48',
         cause='MToon outlineWidthMode phải thuộc {none, worldCoordinates, screenCoordinates} (sai → Warning).',
         fix='Sửa outlineWidthMode về 1 trong 3 giá trị enum.', priority='low'),
    dict(prefix='GEN_VR_vrm49', rule='GEN_VR_vrm49',
         cause='Texture MToon (shadeMultiply/shadingShift/matcap/rimMultiply/outlineWidthMultiply/uvAnimationMask) trỏ tới texture không tồn tại.',
         fix='Sửa 6 texture MToon trỏ tới texture có thật.', priority='high'),
    dict(prefix='GEN_VR_vrm50', rule='GEN_VR_vrm50',
         cause='specVersion của VRMC_node_constraint phải đúng "1.0" và constraint là bắt buộc (thiếu → Error).',
         fix='Bổ sung constraint + specVersion "1.0" cho node VRMC_node_constraint.', priority='high'),
    dict(prefix='GEN_VR_vrm51', rule='GEN_VR_vrm51',
         cause='Constraint phải đúng 1 loại trong {roll, aim, rotation} (0 hoặc ≥ 2 loại → ONE_OF_MISMATCH).',
         fix='Để constraint đúng 1 loại duy nhất.', priority='high'),
    dict(prefix='GEN_VR_vrm52', rule='GEN_VR_vrm52',
         cause='rollAxis phải thuộc {X, Y, Z} và aimAxis thuộc {PositiveX, NegativeX, PositiveY, NegativeY, PositiveZ, NegativeZ} (thiếu → Error; sai giá trị → Warning).',
         fix='Sửa rollAxis/aimAxis về đúng enum.', priority='high'),
    dict(prefix='GEN_VR_vrm53', rule='GEN_VR_vrm53',
         cause='Constraint weight ngoài [0, 1] (mặc định 1.0).',
         fix='Sửa weight constraint về trong [0, 1].', priority='high'),
    dict(prefix='GEN_VR_vrm54', rule='GEN_VR_vrm54',
         cause='Constraint source thiếu hoặc trỏ tới node không tồn tại (source là bắt buộc theo code).',
         fix='Bổ sung constraint source trỏ tới node có thật.', priority='high'),
    dict(prefix='GEN_VR_vrm55', rule='GEN_VR_vrm55',
         cause='KHR_texture_transform.rotation ≠ 0 trong file VRM (mã VRM1_TEXTURE_TRANSFORM_ROTATION) — VRM không dùng rotation; chỉ kiểm trên file VRM (lệch chuẩn có chủ đích so với code gốc).',
         fix='Bỏ rotation (để 0.0) trong KHR_texture_transform của file VRM.', priority='low'),
    dict(prefix='GEN_VR_vrm56', rule='GEN_VR_vrm56',
         cause='KHR_texture_transform.texCoord được đặt trong file VRM (mã VRM1_TEXTURE_TRANSFORM_TEXCOORD) — VRM không dùng texCoord; chỉ kiểm trên file VRM.',
         fix='Bỏ texCoord khỏi KHR_texture_transform của file VRM.', priority='low'),
    # --- assimp (BSD) — giu 12/19 ---
    dict(prefix='GEN_AI_anim_empty', rule='GEN_AI_anim_empty',
         cause='Animation không có channel nào (assimp V38: 0 node channel và 0 morph channel) — clip rỗng, không chạy được gì.',
         fix='Xóa animation rỗng hoặc bake lại clip có kênh.', priority='high'),
    dict(prefix='GEN_AI_channel_empty', rule='GEN_AI_channel_empty',
         cause='Node animation channel rỗng: sampler có 0 key (assimp V41) — kênh không làm gì.',
         fix='Xóa channel rỗng hoặc bake lại key cho kênh.', priority='high'),
    dict(prefix='GEN_AI_key_beyond_duration', rule='GEN_AI_key_beyond_duration',
         cause='Keyframe vượt quá duration + 0,001 s (assimp V43; chỉ xét khi duration > 0). Trên GLB duration suy ra từ key nên luật này là guard — luôn PASS trên GLB hợp lệ.',
         fix='Cắt key vượt duration hoặc sửa duration của animation.', priority='high'),
    dict(prefix='GEN_AI_morph_channel_empty', rule='GEN_AI_morph_channel_empty',
         cause='Morph animation channel rỗng: 0 key (assimp V45 — morph rỗng chỉ Warning, khác nodeAnim rỗng là Error).',
         fix='Xóa morph channel rỗng hoặc bake lại key morph.', priority='low'),
    dict(prefix='GEN_AI_morph_key_beyond_duration', rule='GEN_AI_morph_key_beyond_duration',
         cause='Morph keyframe vượt quá duration + 0,001 s (assimp V47). Trên GLB là guard như GEN_AI_key_beyond_duration.',
         fix='Cắt morph key vượt duration.', priority='high'),
    dict(prefix='GEN_AI_weight_vertex_oob', rule='GEN_AI_weight_vertex_oob',
         cause='Weight trỏ đỉnh không tồn tại (assimp V36): số phần tử JOINTS_0/WEIGHTS_0 khác số POSITION của primitive — weight thừa/thiếu so với đỉnh.',
         fix='Xuất lại skin với JOINTS/WEIGHTS đủ số đỉnh.', priority='high'),
    dict(prefix='GEN_AI_face_empty', rule='GEN_AI_face_empty',
         cause='Face rỗng 0 index (assimp V18): primitive TRIANGLES có 0 tam giác — khác tam giác suy biến diện tích ~0 (luật G/E đã có).',
         fix='Xóa primitive rỗng khi export.', priority='high'),
    dict(prefix='GEN_AI_color_gap', rule='GEN_AI_color_gap',
         cause='Kênh màu đỉnh đứt quãng: có COLOR_n mà thiếu COLOR_{n-1} (assimp V29, tối đa 8 set; hạ Error → Warning vì glTF dung thứ hơn aiMesh).',
         fix='Bổ sung kênh màu còn thiếu hoặc bỏ kênh màu lẻ.', priority='low'),
    dict(prefix='GEN_AI_mesh_point', rule='GEN_AI_mesh_point',
         cause='Mesh suy biến toàn bộ: mọi vị trí đỉnh được face tham chiếu đều bằng nhau chính xác (assimp F02) — cả mesh co thành 1 điểm; khác degenerate từng mặt.',
         fix='Kiểm tra lại export — mesh nguồn có thể đã co thành điểm.', priority='high'),
    dict(prefix='GEN_AI_uv_constant', rule='GEN_AI_uv_constant',
         cause='Mọi UV trong 1 set đều giống hệt nhau (assimp F04) — cả mesh map vào 1 texel; chỉ Warning vì UV hằng có thể cố tình dùng cho màu phẳng.',
         fix='Unwrap lại vùng đó nếu không cố tình dùng màu phẳng.', priority='low'),
    dict(prefix='GEN_AI_tangent_identical', rule='GEN_AI_tangent_identical',
         cause='Mọi tangent trong mesh giống hệt nhau (assimp F07, phần tangent; phần NaN/Inf đã có GEN_S_accessor_invalid_float; phần bitangent không gộp vì glTF không có bitangent).',
         fix='Tính lại tangent (Blender: Recalculate Normals/Tangents) hoặc bỏ TANGENT để engine tự sinh.', priority='low'),
    dict(prefix='GEN_AI_static_track', rule='GEN_AI_static_track',
         cause='Track animation tĩnh hoàn toàn: mọi key giống hệt nhau (assimp F10; so sánh chính xác, epsilon 0.0 — không dùng epsilon boolean như quirk Q5, không dùng AND-compare như Q6) — nên gọn về 1 key.',
         fix='Gọn track tĩnh về 1 key (rigclaude.py optimize) để nhẹ file.', priority='low'),
    # --- trimesh (MIT) — 14 muc ---
    dict(prefix='GEN_TM_euler', rule='GEN_TM_euler',
         cause='Số Euler χ = V − E + F ≠ 2 ở 1 thành phần liên thông (trimesh euler_number; mesh kín genus 0 → χ = 2; χ lẻ → chắc chắn non-manifold/hỏng topo). Tính theo từng component vì file có thể gồm nhiều mesh kín rời.',
         fix='Vá lỗ/thừa vỏ/non-manifold ở component báo (Blender: Fill Holes, Merge by Distance).', priority='high'),
    dict(prefix='GEN_TM_volume', rule='GEN_TM_volume',
         cause='Thể tích có dấu ≤ 0 ở component kín (trimesh is_volume/fix_inversion): volume < 0 → normal lật vào trong; |volume| < 1e-13 → mesh phẳng/suy biến. Chỉ tin volume khi component kín nước, không thì WARN "không đo được".',
         fix='Lật normal component bị âm (Blender: Flip Normals / Recalculate Outside).', priority='high'),
    dict(prefix='GEN_TM_watertight2', rule='GEN_TM_watertight2',
         cause='Mesh không kín nước theo định nghĩa trimesh: mọi cạnh phải xuất hiện ĐÚNG 2 lần (cạnh dùng 1 lần = biên/lỗ, ≥ 3 lần = non-manifold). Báo riêng 3 số đếm; khác thành phần watertight 10% trong grade G (chỉ là 1 điểm con, không phải luật riêng).',
         fix='Vá lỗ (cạnh biên) và tách chỗ non-manifold trong Blender.', priority='high'),
    dict(prefix='GEN_TM_unref_verts', rule='GEN_TM_unref_verts',
         cause='Đỉnh không được face nào tham chiếu (trimesh referenced_vertices): > 0 → WARN; > 1% tổng đỉnh → FAIL (ngưỡng đề xuất, trimesh không đặt ngưỡng).',
         fix='Xóa đỉnh thừa khi export (Blender: Delete Loose / Merge by Distance).', priority='medium'),
    dict(prefix='GEN_TM_broken_faces', rule='GEN_TM_broken_faces',
         cause='Mặt gãy (trimesh repair.broken_faces): mặt của mesh kín phải kề đúng 3 mặt; bậc ≠ 3 → mặt ở biên/lỗ (bậc < 3) hoặc dính non-manifold (bậc > 3).',
         fix='Vá lỗ quanh mặt gãy / tách mặt dính non-manifold.', priority='high'),
    dict(prefix='GEN_TM_vertex_degree', rule='GEN_TM_vertex_degree',
         cause='Đỉnh có degree 1–2 mặt trên mesh kín nước (trimesh vertex_degree; ngưỡng đề xuất) — đỉnh "treo", dấu hiệu rách/suy biến. Chỉ đánh giá khi mesh kín nước.',
         fix='Hàn/gắn đỉnh treo vào mesh (Merge by Distance, Fill).', priority='medium'),
    dict(prefix='GEN_TM_vertex_defect', rule='GEN_TM_vertex_defect',
         cause='Defect đỉnh 2π − Σ góc mặt chứa đỉnh (trimesh vertex_defects, độ cong Gauss rời rạc): |defect| > π → WARN (đỉnh kim/nhọn bất thường); Σ defect ≠ 2πχ (Gauss–Bonnet, sai > 1e-6, chỉ khi kín nước) → FAIL.',
         fix='Làm mượt đỉnh kim/nhọn (Blender: Smooth Vertices) hoặc kiểm tra topo.', priority='medium'),
    dict(prefix='GEN_TM_skinny_tri', rule='GEN_TM_skinny_tri',
         cause='Tam giác suy biến theo chiều cao OBB (trimesh nondegenerate_faces): chiều cao min = 2·diện tích/|cạnh| < 1e-8 → FAIL (bắt tam giác dài-mảnh mà luật diện tích < 1e-10 của G bỏ sót); góc trong nhỏ nhất < 1° → WARN (ngưỡng đề xuất).',
         fix='Chia lại/triangulate vùng tam giác mảnh (Blender: Triangulate / Remesh).', priority='medium'),
    dict(prefix='GEN_TM_dihedral', rule='GEN_TM_dihedral',
         cause='Góc nhị diện giữa 2 mặt kề > 150° (trimesh face_adjacency_angles; ngưỡng đề xuất) — nếp gấp gần như gập đôi, thường là normal lật cục bộ hoặc mặt chồng.',
         fix='Kiểm tra normal vùng gấp, tách/lật mặt lật cục bộ.', priority='medium'),
    dict(prefix='GEN_TM_center_mass', rule='GEN_TM_center_mass',
         cause='Tâm khối thể tích (trimesh center_mass): NaN/Inf → FAIL; |volume| < 1e-13 → WARN (không đáng tin); tâm khối ngoài AABB → FAIL (vô lý hình học).',
         fix='Sửa winding/volume (xem GEN_TM_volume) rồi đo lại tâm khối.', priority='high'),
    dict(prefix='GEN_TM_centroid', rule='GEN_TM_centroid',
         cause='Trọng tâm theo diện tích (trimesh centroid): ‖centroid − center_mass‖ > 10% đường chéo AABB trên mesh kín nước → WARN (phân bố khối lượng/thể tích bất thường hoặc winding lỗi cục bộ).',
         fix='Kiểm tra winding/volume, phân bố mesh.', priority='low'),
    dict(prefix='GEN_TM_body_count', rule='GEN_TM_body_count',
         cause='Số body kề-đỉnh ≠ số body kề-mặt (trimesh body_count vs split; ngưỡng đề xuất) — có đỉnh chung nhưng không có mặt chung, dấu hiệu weld thiếu/chưa merge đỉnh.',
         fix='Hàn đỉnh chung (Merge by Distance) để 2 phép đếm khớp nhau.', priority='medium'),
    dict(prefix='GEN_TM_facets', rule='GEN_TM_facets',
         cause='Nhóm mặt đồng phẳng (trimesh facets, (radius/span)² > 5000): chỉ báo số facet + facet lớn nhất (INFO) — phát hiện vùng phẳng bị chia quá nhỏ hoặc mặt phẳng gãy vụn; công thức trimesh tự nhận "very arbitrary" nên không chấm FAIL.',
         fix='Không cần sửa (INFO). Gộp mặt đồng phẳng nếu muốn tối ưu.', priority='low'),
    dict(prefix='GEN_TM_mesh_scale', rule='GEN_TM_mesh_scale',
         cause='Tỉ lệ mesh = đường chéo AABB (trimesh mesh.scale; quy ước M14, không phải luật kiểm tra): ngưỡng tuyệt đối trimesh (1e-8, 1e-5…) giả định mét; mesh khác đơn vị thì nhân ngưỡng với scale/1,8.',
         fix='Không cần sửa (INFO).', priority='low'),
]


# ============================================================================
# ANIMATIONSIGHT (MIT) — M1..M14
# ============================================================================
# Bang khoi luong doan Dempster (metrics.py:17-32). Khop dai nhat trong ten thang.
_DEMPSTER = [
    ('upperchest', 0.216), ('upperarm', 0.028), ('upperleg', 0.100),
    ('lowerarm', 0.016), ('lowerleg', 0.0465), ('shoulder', 0.028),
    ('forearm', 0.016), ('abdomen', 0.139), ('pelvis', 0.142),
    ('spine', 0.139), ('chest', 0.216), ('torso', 0.355),
    ('thigh', 0.100), ('elbow', 0.016), ('wrist', 0.006),
    ('ankle', 0.0145), ('hand', 0.006), ('head', 0.081),
    ('neck', 0.081), ('shin', 0.0465), ('calf', 0.0465),
    ('foot', 0.0145), ('hips', 0.142), ('toe', 0.0145),
    ('leg', 0.0465), ('arm', 0.028),
]
_DEMPSTER.sort(key=lambda kv: -len(kv[0]))


def _dempster_w(name):
    """Trong so Dempster theo ten khop (khop dai nhat thang); None neu khong nhan ra."""
    n = name.lower().replace('mixamorig:', '').replace('mixamorig_', '')
    n = re.sub(r'^(left|right|_l|_r)', '', n)
    n = re.sub(r'(left|right)$', '', n)
    for key, w in _DEMPSTER:
        if key in n:
            return w
    return None


def _as_samples(glb, rig, roles, R):
    """Lay mau 30fps dung chung cho ca nhom animationsight (cache cua T)."""
    if T is None:
        return None
    try:
        return T._motion_samples(glb, rig, roles)
    except Exception as e:
        R.add('GEN_AS_ground_pen', 'L', 'Xuyen san (animationsight)', 'INFO',
              'không đo được', str(e)[:120])
        return None


def _stack_pos(d):
    """{k: (n,3)} -> (n, J, 3)."""
    ks = sorted(d['pos'].keys())
    return np.stack([d['pos'][k] for k in ks], axis=1), ks


def _clip_floor(P):
    """San suy luan M9: phan vi 10% cua diem thap nhat moi frame."""
    low = P[:, :, 1].min(axis=1)
    return float(np.percentile(low, 10)), low


def _contact_thresholds(rig, roles, feet):
    """Nguong tiep xuc theo tung ben: {side: (cth, rest_y)}.
    cth = max(30 mm, rest_y + 15 mm) — nguong tuyet doi 30 mm lam chan dung
    yen cua boss1 bi tinh la 'bay' (toe nghi 30 mm; Attack_Slash: toe dung
    yen 0,030 m trong 39/39 frame -> M6 bao sai).
    rest_y = cao do toe luc nghi — dung lam cross-check: chan chi tinh la
    BAY khi vua cao hon floor+cth VUA cao hon rest_y+20 mm (chong floor bi
    keo xuong khi toe-end chim, vd LHS DocCoCuuKiem floor −69 mm); chan
    tinh la PLANTED khi thoa 1 trong 2 (chong floor keo xuong + clip tren
    be cao). Nguong ap floor + cth nen root dich doc khong anh huong."""
    try:
        Wm = T.joint_world(rig, {})
    except Exception:
        return {s: (0.03, 0.0) for s, _ in feet}
    out = {}
    for s, ji in feet:
        try:
            ry = float(Wm[ji][1, 3])
        except Exception:
            ry = 0.0
        out[s] = (max(0.03, ry + 0.015), ry)
    return out


def _foot_keys(roles):
    """Khop tiep xuc dat moi ben: UU TIEN toe (ToeBase, y ~1 cm) vi ankle (Foot)
    o Mixamo cao ~12 cm — dung ankle lam moc 30 mm thi chan khong bao gio
    'planted' va clip dung yen bi tinh la 'bay'. Chi dung Foot khi khong co Toe."""
    out = []
    for side in ('L', 'R'):
        toe = roles.get(f'toe_{side}')
        foot = roles.get(f'foot_{side}')
        if toe is not None:
            out.append((side, toe))
        elif foot is not None:
            out.append((side, foot))
    return out


def check_animationsight(glb, sm, rig, R, roles):
    g = glb.g
    H = sm.height
    nJ = len(rig.joints)
    # --- COM Dempster (M8/M14): tinh 1 lan, dung cho M5/M6/M10/M12 ---
    wts = np.array([_dempster_w(nm) or 0.0 for nm in rig.names], dtype=float)
    matched = int((wts > 0).sum())
    com_unknown = matched < max(3, nJ / 4)
    R.add('GEN_AS_com_weights_unknown', 'O', 'COM dung trong so deu (khop khong nhan ra)',
          'WARN' if com_unknown else 'PASS', f'{matched}/{nJ} khop match',
          ('Chi match %d/%d khop (nguong max(3, nJ/4) = %d) — COM dung trong so deu, '
           'mọi luat dung COM chi mang tinh tham khao' % (matched, nJ, max(3, nJ / 4)))
          if com_unknown else 'du khop match de tinh COM Dempster (nguong max(3, nJ/4))')
    R.add('GEN_AS_oneshot_flag', 'B', 'Co intent oneshot (tat kiem loop)',
          'INFO', 'auto (khong khai bao)',
          'GLB khong co truong intent — kiem loop chay o che do auto; clip 1 lan '
          '(jump/hit/gesture) neu bi bao loop thi bo qua')
    ms = _as_samples(glb, rig, roles, R)
    if not ms:
        for cid, grp, nm in [
                ('GEN_AS_ground_pen', 'L', 'Xuyen san (animationsight ground-penetration)'),
                ('GEN_AS_foot_slide_abs', 'A', 'Truot chan tuyet doi khi planted'),
                ('GEN_AS_contact_def', 'W', 'Event plant/lift tung chan'),
                ('GEN_AS_motion_pop', 'N', 'Motion pop (spike 1 frame, pose snap vs joint pop)'),
                ('GEN_AS_ballistics', 'A', 'Bay sai vat ly (floaty/heavy-flight)'),
                ('GEN_AS_root_on_rails', 'B', 'Bay ma COM khong roi (root-on-rails)'),
                ('GEN_AS_loop_seam_rel', 'B', 'Moi noi loop tuong doi theo clip'),
                ('GEN_AS_com_dempster', 'O', 'COM bang khoi luong doan Dempster'),
                ('GEN_AS_floor_p10', 'L', 'San suy luan bang phan vi 10%'),
                ('GEN_AS_balance_support', 'J', 'Khoang cach COM toi de do + tach airborne'),
                ('GEN_AS_angular_geodesic', 'N', 'Toc do goc geodesic tung khop'),
                ('GEN_AS_com_height_guard', 'O', 'Guard COM height theo chieu cao')]:
            R.add(cid, grp, nm, 'INFO', 'không có clip', 'File không có animation để đo')
        return
    feet = _foot_keys(roles)
    cth = _contact_thresholds(rig, roles, feet)
    hips_k = roles.get('hips')
    # --- M1/M9/M10/M12: quet tung clip ---
    worst_pen = (0.0, '', 0, 0.0)   # (max_depth, clip, n_frames, floor)
    worst_floor = None               # (frames_below, clip, floor, clip_min, spread)
    worst_bal = (0.0, 0.0, '', 0.0)  # (max_dist, mean_dist, clip, airborne_ratio)
    worst_comh = (0.0, '', 0.0)      # (dev, clip, ratio) — chi doi khi vuot nguong
    worst_ratio = (0.0, '', 0.55)    # (do lech khoi 0,55, clip, ratio) — de bao PASS dung
    worst_com = None                 # (clip, mean, min, max) COM height
    for name, d in ms.items():
        P, ks = _stack_pos(d)
        kidx = {k: i for i, k in enumerate(ks)}
        floor, low = _clip_floor(P)
        clip_min = float(low.min())
        below = int((low < floor - 0.005).sum())
        spread = float(np.percentile(low, 90) - floor)
        if worst_floor is None or below > worst_floor[0]:
            worst_floor = (below, name, floor, clip_min, spread)
        # M1: xuyen san — moi khop
        depth = floor - P[:, :, 1]
        md = float(depth.max())
        nf = int((depth > 0.005).any(axis=1).sum())
        if md > worst_pen[0]:
            worst_pen = (md, name, nf, floor)
        # COM Dempster theo frame
        if matched:
            wsel = np.array([wts[k] for k in ks], dtype=float)
            com = (P * wsel[None, :, None]).sum(axis=1) / wsel.sum()
            com_h = com[:, 1]
            ratio = float(com_h.mean() / H)
            dev = max(0.0, 0.45 - ratio, ratio - 0.65)
            if dev > worst_comh[0]:
                worst_comh = (dev, name, ratio)
            if abs(ratio - 0.55) > worst_ratio[0]:
                worst_ratio = (abs(ratio - 0.55), name, ratio)
            if worst_com is None or (com_h.max() - com_h.min()) > (worst_com[3] - worst_com[2]):
                worst_com = (name, float(com_h.mean()), float(com_h.min()), float(com_h.max()))
            # M10: balance — support tu chan on_ground (chi cao do, M3)
            if feet:
                pts = []
                for _s, fk in feet:
                    pts.append(P[:, kidx[fk], :][:, [0, 2]])
                sup = np.stack(pts, axis=1)  # (n, nfeet, 2)
                on = np.stack([(P[:, kidx[fk], 1] < floor + cth[_s][0])
                               | (P[:, kidx[fk], 1] < cth[_s][1] + 0.02)
                               for _s, fk in feet], axis=1)
                dists = np.zeros(len(P))
                air = 0
                for t in range(len(P)):
                    on_t = np.where(on[t])[0]
                    c = com[t, [0, 2]]
                    if len(on_t) == 0:
                        air += 1
                        dists[t] = 0.0
                    elif len(on_t) == 1:
                        dists[t] = float(np.linalg.norm(c - sup[t, on_t[0]]))
                    else:
                        a, b = sup[t, on_t[0]], sup[t, on_t[-1]]
                        ab = b - a
                        tt = float(np.clip(np.dot(c - a, ab) / (ab @ ab + 1e-12), 0, 1))
                        dists[t] = float(np.linalg.norm(c - (a + tt * ab)))
                # mean chi tren frame co chan cham dat (frame bay khong tinh)
                air_mask = ~on.any(axis=1)
                mx = float(dists.max())
                mn = float(dists[~air_mask].mean()) if (~air_mask).any() else 0.0
                if mx > worst_bal[0]:
                    worst_bal = (mx, mn, name, air / len(P))
    md, mclip, mnf, mfloor = worst_pen
    R.add('GEN_AS_ground_pen', 'L', 'Xuyen san (animationsight ground-penetration)',
          'FAIL' if md > 0.005 else 'PASS', f'{md * 1000:.1f} mm',
          (f'clip {mclip}: khop chim sau nhat {md * 1000:.1f} mm (> 5 mm), {mnf} frame bi anh huong, san suy luan {mfloor:.3f} m'
           if md > 0.005 else f'khop sau nhat {md * 1000:.1f} mm o clip {mclip} (nguong 5 mm), san suy luan {mfloor:.3f} m'))
    b, bclip, bfloor, bmin, bspread = worst_floor
    R.add('GEN_AS_floor_p10', 'L', 'San suy luan bang phan vi 10%',
          'INFO', f'san {bfloor:.3f} m',
          f'clip {bclip}: clip_min {bmin:.3f} m, {b} frame thap hon san − 5 mm, spread p90−san {bspread * 1000:.1f} mm')
    if worst_com is not None:
        R.add('GEN_AS_com_dempster', 'O', 'COM bang khoi luong doan Dempster',
              'INFO', f'COM mean {worst_com[1]:.3f} m',
              f'clip {worst_com[0]}: COM height min {worst_com[2]:.3f} / max {worst_com[3]:.3f} m (bang Dempster, {matched}/{nJ} khop match)')
    else:
        R.add('GEN_AS_com_dempster', 'O', 'COM bang khoi luong doan Dempster',
              'INFO', 'không tính được', 'không khop nao match bang Dempster')
    mx, mn, bclip2, airr = worst_bal
    R.add('GEN_AS_balance_support', 'J', 'Khoang cach COM toi de do + tach airborne',
          'INFO', f'max {mx * 1000:.0f} mm',
          (f'clip {bclip2}: max {mx * 1000:.0f} mm, mean {mn * 1000:.0f} mm, airborne {airr:.0%} frame '
           f'(khong dat nguong — walk sach da 173,8 mm; doc kem airborne_ratio)'
           if feet else 'không có khớp bàn chân để tính đế đỡ'))
    dev, dclip, ratio = worst_comh
    _dr, dclip2, ratio2 = worst_ratio
    # FIX 2026-12-05 — FALSE POSITIVE, KHÔNG CHẤM NỮA (giữ rule trong danh sách
    # đếm: vẫn phát 1 mục INFO với đúng ID này, không xóa khỏi DIAG_RULES_EXT4).
    # Lý do: COM mean là đại lượng THEO TƯ THẾ — clip tấn/cúi/quỳ (vd bài quyền
    # Thiếu Lâm) hạ COM thật xuống dưới 0,45×H một cách hợp lệ, còn clip nhảy
    # nâng COM lên; lấy mean của clip tệ nhất rồi WARN cả file là báo sai.
    # Thêm nữa COM Dempster trên tỉ lệ chibi lệch khỏi người thật. Thay thế:
    # PHYS-06 (ext7) đo RANGE COM theo chu kỳ gait, không dùng ngưỡng mean.
    # Số đo cũ vẫn ghi trong detail để đối chiếu, không dùng để chấm.
    R.add('GEN_AS_com_height_guard', 'O', 'Guard COM height theo chieu cao',
          'INFO', 'không chấm (false positive đã biết)',
          (f'COM mean {ratio:.2f}×H o clip {dclip} (khoang cu [0,45; 0,65]×H) — '
           f'chi ghi de doi chieu, KHONG cham: COM mean phu thuoc tu the (tan/cui/quy '
           f'la hop le). Xem PHYS-06 (ext7) do range COM theo chu ky thay the.'))
    # --- M2/M3: contact + foot slide ---
    if not feet:
        R.add('GEN_AS_foot_slide_abs', 'A', 'Truot chan tuyet doi khi planted',
              'INFO', 'không có khớp bàn chân', '')
        R.add('GEN_AS_contact_def', 'W', 'Event plant/lift tung chan',
              'INFO', 'không có khớp bàn chân', '')
    else:
        worst_slip = (0.0, '', '', 0.0, 0)  # (total_slip, clip, side, peak, nframes)
        tot_events = 0; ev_ex = ''
        for name, d in ms.items():
            P, ks = _stack_pos(d)
            kidx = {k: i for i, k in enumerate(ks)}
            floor, _low = _clip_floor(P)
            for side, fk in feet:
                Fp = P[:, kidx[fk], :]
                V = np.gradient(Fp, DT, axis=0)
                hsp = np.linalg.norm(V[:, [0, 2]], axis=1)
                tsp = np.linalg.norm(V, axis=1)
                planted = ((Fp[:, 1] < floor + cth[side][0]) | (Fp[:, 1] < cth[side][1] + 0.02)) & (tsp < 0.12)
                slipping = planted & (hsp > 0.05)
                total_slip = float(hsp[slipping].sum() * DT)
                if total_slip > worst_slip[0]:
                    worst_slip = (total_slip, name, side,
                                  float(hsp[slipping].max()) if slipping.any() else 0.0,
                                  int(slipping.sum()))
                # M3: plant/lift events (planted: cao < 30mm VA toc do < 120mm/s)
                pl = planted.astype(int)
                ev = int(((np.diff(pl) == 1).sum() + (np.diff(pl) == -1).sum()))
                tot_events += ev
                if ev and not ev_ex:
                    ev_ex = f'{name} chan {side}: {ev} event'
        ts, tclip, tside, tpeak, tnf = worst_slip
        R.add('GEN_AS_foot_slide_abs', 'A', 'Truot chan tuyet doi khi planted',
              'WARN' if ts > 0.05 else 'PASS', f'{ts * 1000:.1f} mm',
              (f'clip {tclip} chan {tside}: tong truot {ts * 1000:.1f} mm / {tnf} frame, peak {tpeak * 1000:.0f} mm/s (> 50 mm/s khi planted)'
               if ts > 0.05 else
               f'truot lon nhat {ts * 1000:.1f} mm o clip {tclip} chan {tside} (nguong WARN 50 mm tong truot, peak {tpeak * 1000:.0f} mm/s)'))
        R.add('GEN_AS_contact_def', 'W', 'Event plant/lift tung chan',
              'INFO', f'{tot_events} event',
              f'tong event plant/lift (planted: cao < 30 mm VA toc do < 120 mm/s) tren moi clip/chan'
              + (f' — vd {ev_ex}' if ev_ex else ''))
    # --- M4: motion pop ---
    _check_pop(glb, rig, ms, R)
    # --- M5/M6: ballistics (M6 truoc M5 — tranh gan nham) ---
    _check_ballistics(glb, rig, roles, ms, R, wts, matched)
    # --- M7: loop seam tuong doi ---
    _check_loop_rel(glb, rig, roles, ms, R)
    # --- M11: angular speed geodesic ---
    _check_geodesic(glb, rig, roles, ms, R)


def _check_pop(glb, rig, ms, R):
    """M4: spike gia toc 1 frame. MAD chan duoi o 10% clip-scale (clip-scale =
    median p95 gia toc cac khop trong clip); z > 12 VA accel >= 4x vung lan can
    (f-6..f-3 va f+4..f+7, san 2% max khop do). Cum spike trong <= 2 frame = 1 event."""
    try:
        worst = []  # (z, clip, frame, njoints, worst_joint, kind)
        for name, d in ms.items():
            P, ks = _stack_pos(d)
            n, J, _ = P.shape
            if n < 10:
                continue
            V = np.gradient(P, DT, axis=0)
            A = np.gradient(V, DT, axis=0)
            acc = np.linalg.norm(A, axis=2)  # (n, J)
            p95 = np.percentile(acc, 95, axis=0)
            clip_scale = float(np.median(p95)) or 1e-9
            med = np.median(acc, axis=0)
            mad = np.median(np.abs(acc - med[None, :]), axis=0)
            mad_eff = np.maximum(mad, 0.10 * clip_scale)
            z = (acc - med[None, :]) / (1.4826 * mad_eff[None, :] + 1e-12)
            jmax = acc.max(axis=0)
            cand = np.argwhere(z > 12)
            # loc theo vung lan can (vector hoa theo frame, lap tren ung vien)
            spikes = []  # (frame, joint, z)
            for f, j in cand:
                f = int(f); j = int(j)
                lo = acc[max(0, f - 6):max(0, f - 2), j]
                hi = acc[f + 4:f + 8, j]
                neigh = np.concatenate([lo, hi]) if len(lo) + len(hi) else np.array([0.0])
                floor = 0.02 * jmax[j]
                if acc[f, j] >= 4 * max(float(neigh.max(initial=0.0)), floor):
                    spikes.append((f, j, float(z[f, j])))
            if not spikes:
                continue
            # cum spike trong <= 2 frame = 1 event
            spikes.sort()
            events = []
            cur = [spikes[0]]
            for s in spikes[1:]:
                if s[0] - cur[-1][0] <= 2:
                    cur.append(s)
                else:
                    events.append(cur); cur = [s]
            events.append(cur)
            for ev in events:
                frames = [s[0] for s in ev]
                joints = {s[1] for s in ev}
                wz = max(s[2] for s in ev)
                wj = max(ev, key=lambda s: s[2])[1]
                kind = 'pose snap' if len(joints) >= 4 else 'joint pop'
                worst.append((wz, name, frames[0], len(joints),
                              rig.names[ks[wj]], kind))
        worst.sort(reverse=True)
        if worst:
            top = worst[:12]
            det = '; '.join(f'{c} f{f} {k} ({n} khop, z={z:.0f}, {jn})'
                            for z, c, f, n, jn, k in top)
            R.add('GEN_AS_motion_pop', 'N', 'Motion pop (spike 1 frame, pose snap vs joint pop)',
                  'WARN', f'{len(worst)} event',
                  f'event te nhat: {det}')
        else:
            R.add('GEN_AS_motion_pop', 'N', 'Motion pop (spike 1 frame, pose snap vs joint pop)',
                  'PASS', '0 event', 'khong co spike gia toc z > 12 kem 4x vung lan can')
    except Exception as e:
        R.add('GEN_AS_motion_pop', 'N', 'Motion pop (spike 1 frame)', 'INFO',
              'không đo được', str(e)[:120])


def _check_ballistics(glb, rig, roles, ms, R, wts, matched):
    """M5/M6: doan bay (ca 2 chan roi san, >= 5 frame), fit parabola cho COM.
    M6 (root-on-rails) kiem TRUOC M5 de khong gan nham floaty/sai don vi."""
    try:
        feet = _foot_keys(roles)
        cth = _contact_thresholds(rig, roles, feet)
        if not feet or not matched:
            R.add('GEN_AS_ballistics', 'A', 'Bay sai vat ly (floaty/heavy-flight)',
                  'INFO', 'không đo được', 'thiếu khớp bàn chân hoặc COM Dempster')
            R.add('GEN_AS_root_on_rails', 'B', 'Bay ma COM khong roi (root-on-rails)',
                  'INFO', 'không đo được', 'thiếu khớp bàn chân hoặc COM Dempster')
            return
        rails = []   # (clip, seg_start, r, range, expected)
        bad = []     # (dev, clip, seg_start, kind, r, apex, dur)
        for name, d in ms.items():
            P, ks = _stack_pos(d)
            kidx = {k: i for i, k in enumerate(ks)}
            floor, _low = _clip_floor(P)
            air = np.ones(len(P), bool)
            for _s, fk in feet:
                air &= (P[:, kidx[fk], 1] > floor + cth[_s][0]) & (P[:, kidx[fk], 1] > cth[_s][1] + 0.02)
            wsel = np.array([wts[k] for k in ks], dtype=float)
            com = (P * wsel[None, :, None]).sum(axis=1) / wsel.sum()
            cy = com[:, 1]
            # tach doan bay lien tuc
            segs = []
            s = None
            for t, a in enumerate(air):
                if a and s is None:
                    s = t
                elif not a and s is not None:
                    segs.append((s, t - 1)); s = None
            if s is not None:
                segs.append((s, len(P) - 1))
            for a, b in segs:
                if b - a + 1 < 5:
                    continue
                tt = np.arange(a, b + 1) * DT
                c2, c1, _c0 = np.polyfit(tt - tt[0], cy[a:b + 1], 2)
                r = (-2 * c2) / GRAV
                vrange = float(cy[a:b + 1].max() - cy[a:b + 1].min())
                dur = (b - a) * DT
                exp_drop = 0.5 * GRAV * (dur / 2) ** 2
                apex = float(cy[a:b + 1].max() - cy[a])
                if r <= 0 or (abs(r) < 0.09 and vrange < 0.5 * exp_drop):
                    rails.append((name, a, r, vrange, exp_drop))
                elif r < 0.75:
                    bad.append((0.75 - r, name, a, 'floaty', r, apex, dur))
                elif r > 1.3:
                    bad.append((r - 1.3, name, a, 'heavy', r, apex, dur))
        # FIX 2026-12-05 — FALSE POSITIVE, KHÔNG CHẤM NỮA (giữ rule trong danh
        # sách đếm: vẫn phát 1 mục INFO với đúng ID này). Lý do: "air" suy từ
        # sàn p10 — clip chỉ có tư thế bay/giữ (nhảy giữ, wire-fu, ngồi/không
        # chạm đất) làm sàn suy luận sai nên cả 2 chân bị tính là "bay" trong
        # khi COM phẳng là đúng tư thế giữ, không phải root bị kéo trên ray;
        # fit parabola trên đoạn bay ngắn cũng không ổn định. Thay thế: PHYS-23
        # (vận tốc ngang COM lúc bay phải không đổi) + PHYS-25 (v_takeoff so
        # với độ cao đỉnh, v² = 2·g·h) đo trực tiếp, không dùng logic rails.
        # Số đo cũ vẫn ghi trong detail để đối chiếu, không dùng để chấm.
        if rails:
            c, f0, r, vr, ed = rails[0]
            R.add('GEN_AS_root_on_rails', 'B', 'Bay ma COM khong roi (root-on-rails)',
                  'INFO', f'{len(rails)} doan (không chấm — false positive đã biết)',
                  f'te nhat clip {c} frame {f0}: r={r:.2f}, bien do doc {vr * 1000:.0f} mm '
                  f'(ky vong roi {ed * 1000:.0f} mm) — chi ghi de doi chieu, KHONG cham: '
                  f'san p10 / tu the giu tren khong deu co the gay bao sai. Xem PHYS-23/25 (ext7).')
        else:
            R.add('GEN_AS_root_on_rails', 'B', 'Bay ma COM khong roi (root-on-rails)',
                  'INFO', '0 doan (không chấm — false positive đã biết)',
                  'khong co doan bay nao COM phang/bay nguoc — rule nay khong cham nua, xem PHYS-23/25 (ext7).')
        if bad:
            bad.sort(reverse=True)
            dev, c, f0, kind, r, apex, dur = bad[0]
            R.add('GEN_AS_ballistics', 'A', 'Bay sai vat ly (floaty/heavy-flight)',
                  'WARN', f'{len(bad)} doan',
                  f'te nhat clip {c} frame {f0}: {kind} r={r:.2f} (khoang [0,75; 1,3]), '
                  f'apex +{apex * 1000:.0f} mm, dai {dur:.2f} s')
        else:
            R.add('GEN_AS_ballistics', 'A', 'Bay sai vat ly (floaty/heavy-flight)',
                  'PASS', '0 doan', 'moi doan bay (neu co) roi dung ~1 g')
    except Exception as e:
        R.add('GEN_AS_ballistics', 'A', 'Bay sai vat ly (floaty/heavy-flight)',
              'INFO', 'không đo được', str(e)[:120])
        R.add('GEN_AS_root_on_rails', 'B', 'Bay ma COM khong roi (root-on-rails)',
              'INFO', 'không đo được', str(e)[:120])


def _check_loop_rel(glb, rig, roles, ms, R):
    """M7: gap cuoi-dau (da tru root travel) so voi buoc frame dien hinh."""
    try:
        loop_re = T.LOOP_RE if T is not None else re.compile(r'idle|run|walk|loop|cycle', re.I)
        hips_k = roles.get('hips')
        worst = None  # (ratio, clip, gap, typical, kind)
        n_loop = 0
        for name, d in ms.items():
            if not loop_re.search(name):
                continue
            n_loop += 1
            P, ks = _stack_pos(d)
            kidx = {k: i for i, k in enumerate(ks)}
            steps = np.linalg.norm(np.diff(P, axis=0), axis=2).max(axis=1)
            typical = float(np.median(steps))
            root_travel = (P[-1, kidx[hips_k]] - P[0, kidx[hips_k]]) if hips_k in kidx else np.zeros(3)
            gap = float(np.linalg.norm(P[-1] - P[0] - root_travel[None, :], axis=1).max())
            vel_gap = float(np.linalg.norm(
                (P[-1] - P[-2]) - (P[1] - P[0]), axis=1).max())  # m/frame (wrap-around)
            if gap <= max(0.002, 0.25 * typical):
                kind = 'overlap (sach)'
            elif gap <= 2.0 * max(typical, 0.001):
                kind = 'full (sach)'
            else:
                kind = 'discontinuous'
            ratio = gap / max(typical, 1e-9)
            if worst is None or ratio > worst[0]:
                worst = (ratio, name, gap, typical, kind, vel_gap)
        if worst is None:
            R.add('GEN_AS_loop_seam_rel', 'B', 'Moi noi loop tuong doi theo clip',
                  'INFO', 'không có clip loop', 'không clip nao ten loop (idle/walk/run/cycle...)')
            return
        ratio, name, gap, typical, kind, vel_gap = worst
        R.add('GEN_AS_loop_seam_rel', 'B', 'Moi noi loop tuong doi theo clip',
              'WARN' if kind == 'discontinuous' else 'PASS',
              f'gap {gap * 1000:.1f} mm',
              f'clip {name}: gap {gap * 1000:.1f} mm vs buoc dien hinh {typical * 1000:.1f} mm/frame '
              f'(ti le {ratio:.2f}x) -> {kind}; velocity gap {vel_gap * 1000:.1f} mm/frame (chi bao so)')
    except Exception as e:
        R.add('GEN_AS_loop_seam_rel', 'B', 'Moi noi loop tuong doi theo clip',
              'INFO', 'không đo được', str(e)[:120])


def _check_geodesic(glb, rig, roles, ms, R):
    """M11: toc do goc geodesic tu R(f+1).R(f)^T — goc = 2*acos(|dot(q1,q2)|)."""
    try:
        if T is None:
            raise RuntimeError('khong co rigclaude_test')
        rest_q = {k: np.array(glb.g['nodes'][j].get('rotation', [0, 0, 0, 1]), float)
                  for k, j in enumerate(rig.joints)}
        peak = (0.0, '', '', 0)  # (deg/s, clip, joint, frame)
        for an in glb.g.get('animations', []):
            name = an.get('name') or 'anim'
            dur = rig.duration(an)
            n = max(2, int(round(dur * FPS)) + 1)
            prev = None
            for fi, t in enumerate(np.linspace(0, dur, n)):
                ov = rig.sample(an, t)
                qs = []
                for k, j in enumerate(rig.joints):
                    q = np.array(ov.get(j, {}).get('rotation', rest_q[k]), float)
                    q = q / (np.linalg.norm(q) + 1e-12)
                    qs.append(q)
                qs = np.array(qs)
                if prev is not None:
                    dots = np.abs(np.einsum('ij,ij->i', prev, qs))
                    ang = 2 * np.degrees(np.arccos(np.clip(dots, -1, 1)))
                    spd = ang * FPS
                    j = int(np.argmax(spd))
                    if spd[j] > peak[0]:
                        peak = (float(spd[j]), name, rig.names[j], fi)
                prev = qs
        R.add('GEN_AS_angular_geodesic', 'N', 'Toc do goc geodesic tung khop',
              'INFO', f'peak {peak[0]:.0f} do/s',
              f'clip {peak[1]}: khop {peak[2]} frame {peak[3]} — chi bao so (khong nguong)')
    except Exception as e:
        R.add('GEN_AS_angular_geodesic', 'N', 'Toc do goc geodesic tung khop',
              'INFO', 'không đo được', str(e)[:120])


# ============================================================================
# VRM VALIDATOR (Apache-2.0) — VRM-01..56, nhom 'VR'
# ============================================================================
_VRM_REQUIRED_15 = ['hips', 'spine', 'head',
                    'leftUpperLeg', 'leftLowerLeg', 'leftFoot',
                    'rightUpperLeg', 'rightLowerLeg', 'rightFoot',
                    'leftUpperArm', 'leftLowerArm', 'leftHand',
                    'rightUpperArm', 'rightLowerArm', 'rightHand']
_VRM_SLOTS_55 = frozenset([
    'chest', 'head', 'hips', 'jaw', 'leftEye', 'leftFoot', 'leftHand',
    'leftIndexDistal', 'leftIndexIntermediate', 'leftIndexProximal',
    'leftLittleDistal', 'leftLittleIntermediate', 'leftLittleProximal',
    'leftLowerArm', 'leftLowerLeg', 'leftMiddleDistal', 'leftMiddleIntermediate',
    'leftMiddleProximal', 'leftRingDistal', 'leftRingIntermediate',
    'leftRingProximal', 'leftShoulder', 'leftThumbDistal', 'leftThumbMetacarpal',
    'leftThumbProximal', 'leftToes', 'leftUpperArm', 'leftUpperLeg', 'neck',
    'rightEye', 'rightFoot', 'rightHand', 'rightIndexDistal',
    'rightIndexIntermediate', 'rightIndexProximal', 'rightLittleDistal',
    'rightLittleIntermediate', 'rightLittleProximal', 'rightLowerArm',
    'rightLowerLeg', 'rightMiddleDistal', 'rightMiddleIntermediate',
    'rightMiddleProximal', 'rightRingDistal', 'rightRingIntermediate',
    'rightRingProximal', 'rightShoulder', 'rightThumbDistal',
    'rightThumbMetacarpal', 'rightThumbProximal', 'rightToes',
    'rightUpperArm', 'rightUpperLeg', 'spine', 'upperChest'])
_VRM_PRESETS_18 = frozenset(['aa', 'angry', 'blink', 'blinkLeft', 'blinkRight',
                             'ee', 'happy', 'ih', 'lookDown', 'lookLeft', 'lookRight',
                             'lookUp', 'neutral', 'oh', 'ou', 'relaxed', 'sad', 'surprised'])
# Cha theo spec VRM 1.0 humanoid.md (xac minh: neck <- upperChest, shoulder <- upperChest).
_VRM_PARENT = {
    'hips': None, 'spine': 'hips', 'chest': 'spine', 'upperChest': 'chest',
    'neck': 'upperChest', 'head': 'neck',
    'leftShoulder': 'upperChest', 'rightShoulder': 'upperChest',
    'leftUpperArm': 'leftShoulder', 'rightUpperArm': 'rightShoulder',
    'leftLowerArm': 'leftUpperArm', 'rightLowerArm': 'rightUpperArm',
    'leftHand': 'leftLowerArm', 'rightHand': 'rightLowerArm',
    'leftUpperLeg': 'hips', 'rightUpperLeg': 'hips',
    'leftLowerLeg': 'leftUpperLeg', 'rightLowerLeg': 'rightUpperLeg',
    'leftFoot': 'leftLowerLeg', 'rightFoot': 'rightLowerLeg',
    'leftToes': 'leftFoot', 'rightToes': 'rightFoot',
    'leftEye': 'head', 'rightEye': 'head', 'jaw': 'head',
}
for _s in ('left', 'right'):
    for _f in ('Index', 'Middle', 'Ring', 'Little'):
        _VRM_PARENT[f'{_s}{_f}Proximal'] = f'{_s}Hand'
        _VRM_PARENT[f'{_s}{_f}Intermediate'] = f'{_s}{_f}Proximal'
        _VRM_PARENT[f'{_s}{_f}Distal'] = f'{_s}{_f}Intermediate'
    _VRM_PARENT[f'{_s}ThumbMetacarpal'] = f'{_s}Hand'
    _VRM_PARENT[f'{_s}ThumbProximal'] = f'{_s}ThumbMetacarpal'
    _VRM_PARENT[f'{_s}ThumbDistal'] = f'{_s}ThumbProximal'


def _vrm_na(R, cid, name):
    R.add(cid, 'VR', name, 'INFO', 'không áp dụng',
          'không phải file VRM (không có extension VRMC tương ứng)')


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_vec(v, n):
    return isinstance(v, list) and len(v) == n and all(_is_num(x) for x in v)


def _idx_ok(v, n):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n


def _img_bytes(glb, im):
    """Bytes + mime cua image (bufferView hoac data URI)."""
    try:
        if 'bufferView' in im:
            bv = glb.g['bufferViews'][im['bufferView']]
            off = bv.get('byteOffset', 0)
            buf = glb.bin[off:off + bv['byteLength']]
            return buf, im.get('mimeType')
        if 'uri' in im and im['uri'].startswith('data:'):
            head, data = im['uri'].split(',', 1)
            mime = head.split(':')[1].split(';')[0] if ':' in head else None
            return base64.b64decode(data), mime or im.get('mimeType')
    except Exception:
        return None, None
    return None, None


def _sniff_mime(buf):
    if buf is None:
        return None
    if buf[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if buf[:2] == b'\xff\xd8':
        return 'image/jpeg'
    if buf[:4] == b'RIFF' and buf[8:12] == b'WEBP':
        return 'image/webp'
    return None


def check_vrm(glb, sm, rig, R, roles):
    g = glb.g
    nodes = g.get('nodes', [])
    n_nodes = len(nodes)
    used = set(g.get('extensionsUsed', []))
    is_vrm = 'VRMC_vrm' in used
    ext = g.get('extensions', {})
    vrm = ext.get('VRMC_vrm') if isinstance(ext.get('VRMC_vrm'), dict) else None
    # --- VRM-01: cong vao ---
    if 'VRM' in used and not is_vrm:
        R.add('GEN_VR_vrm01', 'VR', 'File VRM thieu extension VRMC_vrm',
              'WARN', 'VRM 0.x', 'extensionsUsed co VRM (0.x) thay cho VRMC_vrm — VRM 0.x khong duoc validate')
    elif not is_vrm:
        R.add('GEN_VR_vrm01', 'VR', 'File VRM thieu extension VRMC_vrm',
              'INFO', 'không áp dụng', 'không có VRMC_vrm trong extensionsUsed — không phải file VRM')
    else:
        R.add('GEN_VR_vrm01', 'VR', 'File VRM thieu extension VRMC_vrm',
              'PASS', 'có VRMC_vrm', 'file VRM 1.0 có extension VRMC_vrm')
    # --- VRM-02: TANGENT ---
    if not is_vrm:
        _vrm_na(R, 'GEN_VR_vrm02', 'Primitive co TANGENT trong file VRM')
    else:
        n_tan = 0
        for m in g.get('meshes', []):
            for p in m.get('primitives', []):
                if 'TANGENT' in p.get('attributes', {}):
                    n_tan += 1
        R.add('GEN_VR_vrm02', 'VR', 'Primitive co TANGENT trong file VRM',
              'WARN' if n_tan else 'PASS', f'{n_tan} primitive',
              'importer VRM tu sinh tangent — khong nen luu san TANGENT' if n_tan else
              'khong primitive nao co TANGENT')
    if not is_vrm:
        # cac luat con lai can VRMC_vrm — bao INFO khong ap dung
        for cid, nm in [
                ('GEN_VR_vrm03', 'specVersion cua VRMC_vrm phai la 1.0'),
                ('GEN_VR_vrm04', 'meta va humanoid bat buoc'),
                ('GEN_VR_vrm05', 'meta.name khong rong'),
                ('GEN_VR_vrm06', 'meta.authors co it nhat 1 tac gia'),
                ('GEN_VR_vrm07', 'meta.licenseUrl dung URL license VRM 1.0'),
                ('GEN_VR_vrm08', 'meta.avatarPermission thuoc enum'),
                ('GEN_VR_vrm09', 'meta.commercialUsage thuoc enum'),
                ('GEN_VR_vrm10', 'meta.creditNotation thuoc enum'),
                ('GEN_VR_vrm11', 'meta.modification thuoc enum'),
                ('GEN_VR_vrm12', 'Thumbnail chi nhan JPEG/PNG'),
                ('GEN_VR_vrm13', 'Thumbnail nen dung 1024x1024'),
                ('GEN_VR_vrm14', 'meta.thumbnailImage tro toi image ton tai'),
                ('GEN_VR_vrm15', '15 xuong bat buoc VRM 1.0'),
                ('GEN_VR_vrm16', 'Ten slot humanoid hop le (55 slot)'),
                ('GEN_VR_vrm17', 'Moi humanBone tro toi node ton tai'),
                ('GEN_VR_vrm18', 'Hai slot khong dung chung 1 node'),
                ('GEN_VR_vrm19', 'Hierarchy cha-con co dinh theo VRM 1.0 [SPEC-ONLY]'),
                ('GEN_VR_vrm20', 'Scale cua node xuong humanoid phai > 0 [SPEC-ONLY]')]:
            _vrm_na(R, cid, nm)
        _vrm_expr_look_first(glb, R, None)
        _vrm_spring(glb, R)
        _vrm_mtoon(glb, R)
        _vrm_constraint(glb, R)
        _vrm_tex_transform(glb, R, False)
        return
    if vrm is None:
        vrm = {}  # co VRMC_vrm trong extensionsUsed nhung khong phai object -> cac luat con se FAIL thieu field
    # --- VRM-03: specVersion ---
    sv = vrm.get('specVersion')
    R.add('GEN_VR_vrm03', 'VR', 'specVersion cua VRMC_vrm phai la 1.0',
          'PASS' if sv == '1.0' else 'FAIL', f'{sv!r}',
          'dung "1.0"' if sv == '1.0' else
          ('thieu specVersion (UNDEFINED_PROPERTY)' if sv is None else
           'specVersion phai khop regex ^1\\.0$ (khong "1.0.0", khong "0.x")'))
    # --- VRM-04..14: meta ---
    meta = vrm.get('meta')
    hum = vrm.get('humanoid')
    R.add('GEN_VR_vrm04', 'VR', 'meta va humanoid bat buoc',
          'PASS' if isinstance(meta, dict) and isinstance(hum, dict) else 'FAIL',
          f"meta {'co' if isinstance(meta, dict) else 'thieu'}, humanoid {'co' if isinstance(hum, dict) else 'thieu'}",
          'ca hai deu bat buoc; firstPerson/lookAt/expressions tuy chon')
    if not isinstance(meta, dict):
        meta = {}
        for cid, nm in [('GEN_VR_vrm05', 'meta.name khong rong'),
                        ('GEN_VR_vrm06', 'meta.authors co it nhat 1 tac gia'),
                        ('GEN_VR_vrm07', 'meta.licenseUrl dung URL license VRM 1.0'),
                        ('GEN_VR_vrm08', 'meta.avatarPermission thuoc enum'),
                        ('GEN_VR_vrm09', 'meta.commercialUsage thuoc enum'),
                        ('GEN_VR_vrm10', 'meta.creditNotation thuoc enum'),
                        ('GEN_VR_vrm11', 'meta.modification thuoc enum'),
                        ('GEN_VR_vrm12', 'Thumbnail chi nhan JPEG/PNG'),
                        ('GEN_VR_vrm13', 'Thumbnail nen dung 1024x1024'),
                        ('GEN_VR_vrm14', 'meta.thumbnailImage tro toi image ton tai')]:
            R.add(cid, 'VR', nm, 'FAIL' if cid in ('GEN_VR_vrm05', 'GEN_VR_vrm06', 'GEN_VR_vrm07') else 'INFO',
                  'không đo được', 'thieu meta')
    else:
        nm = meta.get('name')
        R.add('GEN_VR_vrm05', 'VR', 'meta.name khong rong',
              'PASS' if isinstance(nm, str) and len(nm) >= 1 else 'FAIL',
              f'{nm!r}'[:60], 'name phai la chuoi ≥ 1 ky tu')
        au = meta.get('authors')
        if not isinstance(au, list) or not au:
            R.add('GEN_VR_vrm06', 'VR', 'meta.authors co it nhat 1 tac gia',
                  'FAIL', 'thieu/rong', 'authors bat buoc, ≥ 1 phan tu')
        else:
            dup = len(au) != len(set(au))
            badt = any(not isinstance(a, str) for a in au)
            R.add('GEN_VR_vrm06', 'VR', 'meta.authors co it nhat 1 tac gia',
                  'FAIL' if dup or badt else 'PASS', f'{len(au)} tac gia',
                  'authors trung nhau' if dup else ('authors co phan tu khong phai string' if badt else 'du 1 tac gia tro len'))
        lic = meta.get('licenseUrl')
        if lic is None:
            R.add('GEN_VR_vrm07', 'VR', 'meta.licenseUrl dung URL license VRM 1.0',
                  'FAIL', 'thieu', 'licenseUrl bat buoc')
        elif lic != 'https://vrm.dev/licenses/1.0/':
            R.add('GEN_VR_vrm07', 'VR', 'meta.licenseUrl dung URL license VRM 1.0',
                  'WARN', f'{lic!r}'[:80], 'sai gia tri (chi chap nhan dung https://vrm.dev/licenses/1.0/)')
        else:
            R.add('GEN_VR_vrm07', 'VR', 'meta.licenseUrl dung URL license VRM 1.0',
                  'PASS', 'dung', 'dung URL license VRM 1.0')
        for cid, nm2, field, enum in [
                ('GEN_VR_vrm08', 'meta.avatarPermission thuoc enum', 'avatarPermission',
                 ('onlyAuthor', 'onlySeparatelyLicensedPerson', 'everyone')),
                ('GEN_VR_vrm09', 'meta.commercialUsage thuoc enum', 'commercialUsage',
                 ('personalNonProfit', 'personalProfit', 'corporation')),
                ('GEN_VR_vrm10', 'meta.creditNotation thuoc enum', 'creditNotation',
                 ('required', 'unnecessary')),
                ('GEN_VR_vrm11', 'meta.modification thuoc enum', 'modification',
                 ('prohibited', 'allowModification', 'allowModificationRedistribution'))]:
            v = meta.get(field)
            if v is None:
                R.add(cid, 'VR', nm2, 'PASS', 'không đặt', 'tuy chon — vang mat la hop le')
            elif v in enum:
                R.add(cid, 'VR', nm2, 'PASS', f'{v!r}', 'dung enum')
            else:
                R.add(cid, 'VR', nm2, 'WARN', f'{v!r}',
                      f'sai gia tri — chi chap nhan {", ".join(enum)}')
        # thumbnail
        ti = meta.get('thumbnailImage')
        if ti is None:
            R.add('GEN_VR_vrm12', 'VR', 'Thumbnail chi nhan JPEG/PNG', 'PASS',
                  'không có thumbnail', 'thumbnail khong bat buoc')
            R.add('GEN_VR_vrm13', 'VR', 'Thumbnail nen dung 1024x1024', 'PASS',
                  'không có thumbnail', 'thumbnail khong bat buoc')
            R.add('GEN_VR_vrm14', 'VR', 'meta.thumbnailImage tro toi image ton tai', 'PASS',
                  'không có thumbnail', 'thumbnail khong bat buoc')
        elif not _idx_ok(ti, len(g.get('images', []))):
            R.add('GEN_VR_vrm12', 'VR', 'Thumbnail chi nhan JPEG/PNG', 'INFO',
                  'không đo được', 'thumbnailImage tro toi image khong ton tai (xem VRM-14)')
            R.add('GEN_VR_vrm13', 'VR', 'Thumbnail nen dung 1024x1024', 'INFO',
                  'không đo được', 'thumbnailImage tro toi image khong ton tai (xem VRM-14)')
            R.add('GEN_VR_vrm14', 'VR', 'meta.thumbnailImage tro toi image ton tai', 'FAIL',
                  f'index {ti}', f'thumbnailImage {ti} vuot so image ({len(g.get("images", []))})')
        else:
            R.add('GEN_VR_vrm14', 'VR', 'meta.thumbnailImage tro toi image ton tai', 'PASS',
                  f'image {ti}', 'index hop le')
            buf, mime = _img_bytes(glb, g['images'][ti])
            mime = mime or _sniff_mime(buf)
            if mime in ('image/jpeg', 'image/png'):
                R.add('GEN_VR_vrm12', 'VR', 'Thumbnail chi nhan JPEG/PNG', 'PASS', mime, 'mime hop le')
            elif mime is None:
                R.add('GEN_VR_vrm12', 'VR', 'Thumbnail chi nhan JPEG/PNG', 'INFO',
                      'không đọc được ảnh', 'khong doc duoc mime thumbnail — bao rieng, khong bao sai mime')
            else:
                R.add('GEN_VR_vrm12', 'VR', 'Thumbnail chi nhan JPEG/PNG', 'FAIL', mime,
                      'chi chap nhan image/jpeg hoac image/png')
            sz = rc.image_px_size(buf) if buf else (None, None)
            if sz[0] and sz[1]:
                R.add('GEN_VR_vrm13', 'VR', 'Thumbnail nen dung 1024x1024',
                      'WARN' if sz != (1024, 1024) else 'PASS', f'{sz[0]}x{sz[1]}',
                      'nen dung 1024x1024' if sz != (1024, 1024) else 'dung 1024x1024')
            else:
                R.add('GEN_VR_vrm13', 'VR', 'Thumbnail nen dung 1024x1024', 'INFO',
                      'không đọc được kích thước', 'khong decode duoc thumbnail — bao rieng, khong bao sai kich thuoc')
    # --- VRM-15..20: humanoid ---
    _vrm_humanoid(glb, R, vrm, nodes, n_nodes)
    _vrm_expr_look_first(glb, R, vrm)
    _vrm_spring(glb, R)
    _vrm_mtoon(glb, R)
    _vrm_constraint(glb, R)
    _vrm_tex_transform(glb, R, True)


def _vrm_humanoid(glb, R, vrm, nodes, n_nodes):
    hum = vrm.get('humanoid')
    if not isinstance(hum, dict):
        for cid, nm in [('GEN_VR_vrm15', '15 xuong bat buoc VRM 1.0'),
                        ('GEN_VR_vrm16', 'Ten slot humanoid hop le (55 slot)'),
                        ('GEN_VR_vrm17', 'Moi humanBone tro toi node ton tai'),
                        ('GEN_VR_vrm18', 'Hai slot khong dung chung 1 node'),
                        ('GEN_VR_vrm19', 'Hierarchy cha-con co dinh theo VRM 1.0 [SPEC-ONLY]'),
                        ('GEN_VR_vrm20', 'Scale cua node xuong humanoid phai > 0 [SPEC-ONLY]')]:
            R.add(cid, 'VR', nm, 'FAIL' if cid == 'GEN_VR_vrm15' else 'INFO',
                  'không đo được', 'thieu humanoid')
        return
    hb = hum.get('humanBones')
    if not isinstance(hb, dict):
        R.add('GEN_VR_vrm15', 'VR', '15 xuong bat buoc VRM 1.0', 'FAIL', 'thieu humanBones',
              'humanBones bat buoc trong humanoid')
        for cid, nm in [('GEN_VR_vrm16', 'Ten slot humanoid hop le (55 slot)'),
                        ('GEN_VR_vrm17', 'Moi humanBone tro toi node ton tai'),
                        ('GEN_VR_vrm18', 'Hai slot khong dung chung 1 node'),
                        ('GEN_VR_vrm19', 'Hierarchy cha-con co dinh theo VRM 1.0 [SPEC-ONLY]'),
                        ('GEN_VR_vrm20', 'Scale cua node xuong humanoid phai > 0 [SPEC-ONLY]')]:
            R.add(cid, 'VR', nm, 'INFO', 'không đo được', 'thieu humanBones')
        return
    missing = [s for s in _VRM_REQUIRED_15 if s not in hb]
    R.add('GEN_VR_vrm15', 'VR', '15 xuong bat buoc VRM 1.0',
          'FAIL' if missing else 'PASS', f'{15 - len(missing)}/15 slot',
          ('thieu slot: ' + ', '.join(missing) + ' — file co extension VRM ma thieu slot bat buoc la Error, khong phai Warning')
          if missing else 'du 15 xuong bat buoc')
    strange = sorted(set(hb) - _VRM_SLOTS_55)
    R.add('GEN_VR_vrm16', 'VR', 'Ten slot humanoid hop le (55 slot)',
          'WARN' if strange else 'PASS', f'{len(hb)} slot',
          ('slot la: ' + ', '.join(strange)) if strange else 'moi slot deu hop le')
    bad_node = []
    node_of = {}
    for slot, b in hb.items():
        if not isinstance(b, dict):
            bad_node.append(f'{slot} (khong phai object)')
            continue
        nd = b.get('node')
        if not _idx_ok(nd, n_nodes):
            bad_node.append(f'{slot} node={nd!r}')
        else:
            node_of[slot] = nd
    R.add('GEN_VR_vrm17', 'VR', 'Moi humanBone tro toi node ton tai',
          'FAIL' if bad_node else 'PASS', f'{len(node_of)}/{len(hb)} slot hop le',
          ('slot loi: ' + '; '.join(bad_node[:6])) if bad_node else 'moi slot tro toi node ton tai')
    seen = {}
    dup = []
    for slot, nd in node_of.items():
        if nd in seen:
            dup.append(f'node {nd} dung chung boi {seen[nd]} va {slot}')
        else:
            seen[nd] = slot
    R.add('GEN_VR_vrm18', 'VR', 'Hai slot khong dung chung 1 node',
          'FAIL' if dup else 'PASS', f'{len(dup)} cap trung',
          ('; '.join(dup[:6])) if dup else 'moi slot dung node rieng')
    # VRM-19: hierarchy — cha humanoid gan nhat trong cay node phai dung spec
    parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get('children', []):
            parent[c] = i
    slot_of_node = {nd: s for s, nd in node_of.items()}

    def nearest_hum(node_idx):
        p = parent.get(node_idx)
        while p is not None:
            if p in slot_of_node:
                return slot_of_node[p]
            p = parent.get(p)
        return None

    wrong = []
    for slot, nd in node_of.items():
        exp = _VRM_PARENT.get(slot)
        while exp is not None and exp not in node_of:
            exp = _VRM_PARENT.get(exp)
        act = nearest_hum(nd)
        if act != exp:
            wrong.append(f'{slot}: cha thuc {act}, spec yeu cau {exp}')
    R.add('GEN_VR_vrm19', 'VR', 'Hierarchy cha-con co dinh theo VRM 1.0 [SPEC-ONLY]',
          'FAIL' if wrong else 'PASS', f'{len(wrong)} xuong sai cha',
          ('; '.join(wrong[:6])) if wrong else 'hierarchy dung spec VRM 1.0')
    # VRM-20: scale > 0
    bad_scale = []
    for slot, nd in node_of.items():
        sc = nodes[nd].get('scale', [1, 1, 1])
        if not _is_vec(sc, 3) or any(s <= 0 for s in sc):
            bad_scale.append(f'{slot} scale={sc}')
    R.add('GEN_VR_vrm20', 'VR', 'Scale cua node xuong humanoid phai > 0 [SPEC-ONLY]',
          'FAIL' if bad_scale else 'PASS', f'{len(bad_scale)} xuong loi',
          ('; '.join(bad_scale[:6])) if bad_scale else 'moi xuong humanoid co scale > 0')


def _vrm_expr_look_first(glb, R, vrm):
    g = glb.g
    if vrm is None:
        for cid, nm in [('GEN_VR_vrm21', 'Preset expression chi dung 18 ten chuan'),
                        ('GEN_VR_vrm22', 'overrideBlink/overrideLookAt/overrideMouth thuoc enum'),
                        ('GEN_VR_vrm23', 'MorphTargetBind tro toi node co mesh va dung morph target'),
                        ('GEN_VR_vrm24', 'MorphTargetBind weight bat buoc, kieu so'),
                        ('GEN_VR_vrm25', 'MaterialColorBind: material ton tai + targetValue dung 4 so'),
                        ('GEN_VR_vrm26', 'TextureTransformBind: material ton tai + scale/offset dung 2 so'),
                        ('GEN_VR_vrm27', 'lookAt.type thuoc enum'),
                        ('GEN_VR_vrm28', 'lookAt.offsetFromHeadBone dung 3 so'),
                        ('GEN_VR_vrm29', '4 rangeMap chi kiem kieu so'),
                        ('GEN_VR_vrm30', 'MeshAnnotation: node ton tai + type thuoc enum')]:
            _vrm_na(R, cid, nm)
        return
    expr = vrm.get('expressions')
    if not isinstance(expr, dict):
        for cid, nm in [('GEN_VR_vrm21', 'Preset expression chi dung 18 ten chuan'),
                        ('GEN_VR_vrm22', 'overrideBlink/overrideLookAt/overrideMouth thuoc enum'),
                        ('GEN_VR_vrm23', 'MorphTargetBind tro toi node co mesh va dung morph target'),
                        ('GEN_VR_vrm24', 'MorphTargetBind weight bat buoc, kieu so'),
                        ('GEN_VR_vrm25', 'MaterialColorBind: material ton tai + targetValue dung 4 so'),
                        ('GEN_VR_vrm26', 'TextureTransformBind: material ton tai + scale/offset dung 2 so')]:
            R.add(cid, 'VR', nm, 'PASS', 'không có expressions', 'expressions tuy chon')
    else:
        preset = expr.get('preset', {})
        strange = sorted(set(preset) - _VRM_PRESETS_18) if isinstance(preset, dict) else []
        R.add('GEN_VR_vrm21', 'VR', 'Preset expression chi dung 18 ten chuan',
              'WARN' if strange else 'PASS', f'{len(preset) if isinstance(preset, dict) else 0} preset',
              ('preset la: ' + ', '.join(strange)) if strange else 'moi preset deu chuan (custom tu do)')
        bad_ov = []
        bad_morph = []
        bad_w = []
        bad_mat = []
        bad_tex = []
        n_morph = n_mat = n_tex = 0
        groups = []
        if isinstance(preset, dict):
            groups += list(preset.values())
        if isinstance(expr.get('custom'), dict):
            groups += list(expr['custom'].values())
        for ex in groups:
            if not isinstance(ex, dict):
                continue
            for f in ('overrideBlink', 'overrideLookAt', 'overrideMouth'):
                v = ex.get(f)
                if v is not None and v not in ('none', 'block', 'blend'):
                    bad_ov.append(f'{f}={v!r}')
            for b in ex.get('morphTargetBinds', []) or []:
                n_morph += 1
                if not isinstance(b, dict):
                    bad_morph.append('bind khong phai object'); continue
                nd = b.get('node')
                if not _idx_ok(nd, len(g.get('nodes', []))):
                    bad_morph.append(f'node={nd!r} khong ton tai'); continue
                node = g['nodes'][nd]
                if 'mesh' not in node:
                    bad_morph.append(f'node {nd} khong co mesh (VRM1_MORPH_TARGET_NODE_WITHOUT_MESH)')
                    continue
                mi = node['mesh']
                if mi >= len(g.get('meshes', [])):
                    bad_morph.append(f'node {nd} mesh={mi} khong ton tai'); continue
                idx = b.get('index')
                ntargets = min((len(p.get('targets', [])) for p in g['meshes'][mi].get('primitives', [])), default=0)
                if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx >= ntargets:
                    bad_morph.append(f'node {nd} index={idx!r} vuot {ntargets} morph target')
                w = b.get('weight')
                if not _is_num(w):
                    bad_w.append(f'node {nd} weight={w!r} thieu/sai kieu')
            for b in ex.get('materialColorBinds', []) or []:
                n_mat += 1
                if not isinstance(b, dict):
                    bad_mat.append('bind khong phai object'); continue
                if not _idx_ok(b.get('material'), len(g.get('materials', []))):
                    bad_mat.append(f"material={b.get('material')!r} khong ton tai")
                if not _is_vec(b.get('targetValue'), 4):
                    bad_mat.append('targetValue khong dung 4 so')
            for b in ex.get('textureTransformBinds', []) or []:
                n_tex += 1
                if not isinstance(b, dict):
                    bad_tex.append('bind khong phai object'); continue
                if not _idx_ok(b.get('material'), len(g.get('materials', []))):
                    bad_tex.append(f"material={b.get('material')!r} khong ton tai")
                if 'scale' in b and not _is_vec(b['scale'], 2):
                    bad_tex.append('scale khong dung 2 so')
                if 'offset' in b and not _is_vec(b['offset'], 2):
                    bad_tex.append('offset khong dung 2 so')
        R.add('GEN_VR_vrm22', 'VR', 'overrideBlink/overrideLookAt/overrideMouth thuoc enum',
              'WARN' if bad_ov else 'PASS', f'{len(bad_ov)} loi',
              ('; '.join(bad_ov[:6])) if bad_ov else 'moi override deu dung enum (mac dinh none)')
        R.add('GEN_VR_vrm23', 'VR', 'MorphTargetBind tro toi node co mesh va dung morph target',
              'FAIL' if bad_morph else 'PASS', f'{n_morph} bind, {len(bad_morph)} loi',
              ('; '.join(bad_morph[:6])) if bad_morph else 'moi morph bind deu hop le')
        R.add('GEN_VR_vrm24', 'VR', 'MorphTargetBind weight bat buoc, kieu so',
              'FAIL' if bad_w else 'PASS', f'{len(bad_w)} loi',
              ('; '.join(bad_w[:6])) if bad_w else 'moi morph bind deu co weight so (khong kiem [0,1] theo code goc)')
        R.add('GEN_VR_vrm25', 'VR', 'MaterialColorBind: material ton tai + targetValue dung 4 so',
              'FAIL' if bad_mat else 'PASS', f'{n_mat} bind, {len(bad_mat)} loi',
              ('; '.join(bad_mat[:6])) if bad_mat else 'moi material color bind deu hop le')
        R.add('GEN_VR_vrm26', 'VR', 'TextureTransformBind: material ton tai + scale/offset dung 2 so',
              'FAIL' if bad_tex else 'PASS', f'{n_tex} bind, {len(bad_tex)} loi',
              ('; '.join(bad_tex[:6])) if bad_tex else 'moi texture transform bind deu hop le')
    look = vrm.get('lookAt')
    if not isinstance(look, dict):
        R.add('GEN_VR_vrm27', 'VR', 'lookAt.type thuoc enum', 'PASS', 'không có lookAt', 'lookAt tuy chon')
        R.add('GEN_VR_vrm28', 'VR', 'lookAt.offsetFromHeadBone dung 3 so', 'PASS', 'không có lookAt', 'lookAt tuy chon')
        R.add('GEN_VR_vrm29', 'VR', '4 rangeMap chi kiem kieu so', 'PASS', 'không có lookAt', 'lookAt tuy chon')
    else:
        t = look.get('type')
        if t is None:
            R.add('GEN_VR_vrm27', 'VR', 'lookAt.type thuoc enum', 'PASS', 'không đặt', 'type tuy chon, khong co mac dinh')
        elif t in ('bone', 'expression'):
            R.add('GEN_VR_vrm27', 'VR', 'lookAt.type thuoc enum', 'PASS', f'{t!r}', 'dung enum')
        else:
            R.add('GEN_VR_vrm27', 'VR', 'lookAt.type thuoc enum', 'WARN', f'{t!r}', 'chi chap nhan bone/expression')
        off = look.get('offsetFromHeadBone')
        if off is None:
            R.add('GEN_VR_vrm28', 'VR', 'lookAt.offsetFromHeadBone dung 3 so', 'PASS', 'không đặt', 'tuy chon')
        elif _is_vec(off, 3):
            R.add('GEN_VR_vrm28', 'VR', 'lookAt.offsetFromHeadBone dung 3 so', 'PASS', 'dung 3 so', '')
        else:
            R.add('GEN_VR_vrm28', 'VR', 'lookAt.offsetFromHeadBone dung 3 so', 'FAIL', f'{off!r}', 'phai dung 3 so')
        bad_rm = []
        for rm in ('rangeMapHorizontalInner', 'rangeMapHorizontalOuter',
                   'rangeMapVerticalDown', 'rangeMapVerticalUp'):
            v = look.get(rm)
            if v is None:
                continue
            if not isinstance(v, dict):
                bad_rm.append(f'{rm} khong phai object'); continue
            for f in ('inputMaxValue', 'outputScale'):
                if f in v and not _is_num(v[f]):
                    bad_rm.append(f'{rm}.{f}={v[f]!r} khong phai so')
        R.add('GEN_VR_vrm29', 'VR', '4 rangeMap chi kiem kieu so',
              'FAIL' if bad_rm else 'PASS', f'{len(bad_rm)} loi',
              ('; '.join(bad_rm[:6])) if bad_rm else 'moi rangeMap deu dung kieu so (khong kiem min/max theo code goc)')
    fp = vrm.get('firstPerson')
    if not isinstance(fp, dict):
        R.add('GEN_VR_vrm30', 'VR', 'MeshAnnotation: node ton tai + type thuoc enum',
              'PASS', 'không có firstPerson', 'firstPerson tuy chon')
    else:
        bad = []
        n = 0
        for a in fp.get('meshAnnotations', []) or []:
            n += 1
            if not isinstance(a, dict):
                bad.append('annotation khong phai object'); continue
            if not _idx_ok(a.get('node'), len(g.get('nodes', []))):
                bad.append(f"node={a.get('node')!r} khong ton tai")
            t = a.get('type')
            if t is None:
                bad.append('thieu type')
            elif t not in ('auto', 'both', 'thirdPersonOnly', 'firstPersonOnly'):
                bad.append(f'type={t!r} sai enum (Warning)')
        is_warn_only = bad and all('sai enum' in b for b in bad)
        R.add('GEN_VR_vrm30', 'VR', 'MeshAnnotation: node ton tai + type thuoc enum',
              'PASS' if not bad else ('WARN' if is_warn_only else 'FAIL'),
              f'{n} annotation, {len(bad)} loi', ('; '.join(bad[:6])) if bad else 'moi annotation deu hop le')


def _vrm_spring(glb, R):
    g = glb.g
    sb = g.get('extensions', {}).get('VRMC_springBone')
    if not isinstance(sb, dict):
        for cid, nm in [('GEN_VR_vrm31', 'specVersion cua VRMC_springBone phai la 1.0'),
                        ('GEN_VR_vrm32', 'Moi spring co it nhat 1 joint'),
                        ('GEN_VR_vrm33', 'Joint node ton tai'),
                        ('GEN_VR_vrm34', 'Joint: hitRadius, stiffness, gravityPower >= 0'),
                        ('GEN_VR_vrm35', 'Joint: dragForce trong [0, 1]'),
                        ('GEN_VR_vrm36', 'Joint: gravityDir dung 3 so'),
                        ('GEN_VR_vrm37', 'Spring center (neu co) tro toi node ton tai'),
                        ('GEN_VR_vrm38', 'Spring colliderGroups tro toi group ton tai, khong trung'),
                        ('GEN_VR_vrm39', 'Collider shape dung 1 trong {sphere, capsule}'),
                        ('GEN_VR_vrm40', 'Collider node bat buoc va ton tai'),
                        ('GEN_VR_vrm41', 'Sphere/Capsule: offset/radius/tail du va dung do dai'),
                        ('GEN_VR_vrm42', 'ColliderGroup colliders bat buoc, khong rong, index ton tai')]:
            _vrm_na(R, cid, nm)
        return
    sv = sb.get('specVersion')
    R.add('GEN_VR_vrm31', 'VR', 'specVersion cua VRMC_springBone phai la 1.0',
          'PASS' if sv == '1.0' else 'FAIL', f'{sv!r}',
          'dung "1.0"' if sv == '1.0' else 'specVersion phai khop regex ^1\\.0$')
    n_nodes = len(g.get('nodes', []))
    springs = sb.get('springs', []) or []
    colliders = sb.get('colliders', []) or []
    groups = sb.get('colliderGroups', []) or []
    empty = 0
    bad_joint_node = []
    bad_range = []
    bad_drag = []
    bad_gdir = []
    bad_center = []
    bad_cg = []
    for si, s in enumerate(springs):
        if not isinstance(s, dict):
            empty += 1; continue
        js = s.get('joints')
        if not isinstance(js, list) or not js:
            empty += 1
        else:
            for j in js:
                if not isinstance(j, dict):
                    bad_joint_node.append(f'spring {si} joint khong phai object'); continue
                if not _idx_ok(j.get('node'), n_nodes):
                    bad_joint_node.append(f'spring {si} joint node={j.get("node")!r}')
                for f, dv in (('hitRadius', 0), ('stiffness', 1), ('gravityPower', 0)):
                    v = j.get(f, dv)
                    if not _is_num(v) or v < 0:
                        bad_range.append(f'spring {si} {f}={v!r} < 0/sai kieu')
                df = j.get('dragForce', 0.5)
                if not _is_num(df) or df < 0 or df > 1:
                    bad_drag.append(f'spring {si} dragForce={df!r}')
                if 'gravityDir' in j and not _is_vec(j['gravityDir'], 3):
                    bad_gdir.append(f'spring {si} gravityDir sai do dai')
        if 'center' in s and not _idx_ok(s.get('center'), n_nodes):
            bad_center.append(f'spring {si} center={s.get("center")!r}')
        cgs = s.get('colliderGroups', []) or []
        if not isinstance(cgs, list):
            bad_cg.append(f'spring {si} colliderGroups khong phai list')
        else:
            for ci in cgs:
                if not _idx_ok(ci, len(groups)):
                    bad_cg.append(f'spring {si} colliderGroup={ci!r} khong ton tai')
            if len(cgs) != len(set(cgs)):
                bad_cg.append(f'spring {si} colliderGroups trung index')
    R.add('GEN_VR_vrm32', 'VR', 'Moi spring co it nhat 1 joint',
          'FAIL' if empty else 'PASS', f'{len(springs)} spring, {empty} rong',
          ('co spring thieu/rong joints' if empty else 'moi spring deu co joint'))
    R.add('GEN_VR_vrm33', 'VR', 'Joint node ton tai',
          'FAIL' if bad_joint_node else 'PASS', f'{len(bad_joint_node)} loi',
          ('; '.join(bad_joint_node[:6])) if bad_joint_node else 'moi joint node deu ton tai')
    R.add('GEN_VR_vrm34', 'VR', 'Joint: hitRadius, stiffness, gravityPower >= 0',
          'FAIL' if bad_range else 'PASS', f'{len(bad_range)} loi',
          ('; '.join(bad_range[:6])) if bad_range else 'moi gia tri deu >= 0')
    R.add('GEN_VR_vrm35', 'VR', 'Joint: dragForce trong [0, 1]',
          'FAIL' if bad_drag else 'PASS', f'{len(bad_drag)} loi',
          ('; '.join(bad_drag[:6])) if bad_drag else 'moi dragForce deu trong [0, 1]')
    R.add('GEN_VR_vrm36', 'VR', 'Joint: gravityDir dung 3 so',
          'FAIL' if bad_gdir else 'PASS', f'{len(bad_gdir)} loi',
          ('; '.join(bad_gdir[:6])) if bad_gdir else 'moi gravityDir deu dung 3 so')
    R.add('GEN_VR_vrm37', 'VR', 'Spring center (neu co) tro toi node ton tai',
          'FAIL' if bad_center else 'PASS', f'{len(bad_center)} loi',
          ('; '.join(bad_center[:6])) if bad_center else 'moi center deu ton tai')
    R.add('GEN_VR_vrm38', 'VR', 'Spring colliderGroups tro toi group ton tai, khong trung',
          'FAIL' if bad_cg else 'PASS', f'{len(bad_cg)} loi',
          ('; '.join(bad_cg[:6])) if bad_cg else 'moi colliderGroups deu hop le')
    bad_shape = []
    bad_cnode = []
    bad_sc = []
    for ci, c in enumerate(colliders):
        if not isinstance(c, dict):
            bad_shape.append(f'collider {ci} khong phai object'); continue
        sh = c.get('shape', {})
        if not isinstance(sh, dict):
            bad_shape.append(f'collider {ci} shape khong phai object'); continue
        has_s, has_c = 'sphere' in sh, 'capsule' in sh
        if has_s == has_c:
            bad_shape.append(f'collider {ci} co {("ca 2" if has_s else "0")} shape')
        else:
            s = sh.get('sphere') if has_s else sh.get('capsule')
            if not isinstance(s, dict):
                bad_sc.append(f'collider {ci} shape khong phai object'); continue
            if not _is_vec(s.get('offset'), 3):
                bad_sc.append(f'collider {ci} offset khong dung 3 so')
            if not _is_num(s.get('radius')):
                bad_sc.append(f'collider {ci} radius thieu/sai kieu')
            if not has_s and not _is_vec(s.get('tail'), 3):
                bad_sc.append(f'collider {ci} tail khong dung 3 so')
        if not _idx_ok(c.get('node'), n_nodes):
            bad_cnode.append(f'collider {ci} node={c.get("node")!r}')
    R.add('GEN_VR_vrm39', 'VR', 'Collider shape dung 1 trong {sphere, capsule}',
          'FAIL' if bad_shape else 'PASS', f'{len(colliders)} collider, {len(bad_shape)} loi',
          ('; '.join(bad_shape[:6])) if bad_shape else 'moi collider co dung 1 shape')
    R.add('GEN_VR_vrm40', 'VR', 'Collider node bat buoc va ton tai',
          'FAIL' if bad_cnode else 'PASS', f'{len(bad_cnode)} loi',
          ('; '.join(bad_cnode[:6])) if bad_cnode else 'moi collider node deu ton tai')
    R.add('GEN_VR_vrm41', 'VR', 'Sphere/Capsule: offset/radius/tail du va dung do dai',
          'FAIL' if bad_sc else 'PASS', f'{len(bad_sc)} loi',
          ('; '.join(bad_sc[:6])) if bad_sc else 'moi shape deu du offset/radius/tail (khong kiem radius > 0 theo code goc)')
    bad_grp = []
    for gi, grp in enumerate(groups):
        if not isinstance(grp, dict):
            bad_grp.append(f'group {gi} khong phai object'); continue
        cs = grp.get('colliders')
        if not isinstance(cs, list) or not cs:
            bad_grp.append(f'group {gi} colliders thieu/rong'); continue
        for ci in cs:
            if not _idx_ok(ci, len(colliders)):
                bad_grp.append(f'group {gi} collider={ci!r} khong ton tai')
        if len(cs) != len(set(cs)):
            bad_grp.append(f'group {gi} colliders trung index')
    R.add('GEN_VR_vrm42', 'VR', 'ColliderGroup colliders bat buoc, khong rong, index ton tai',
          'FAIL' if bad_grp else 'PASS', f'{len(groups)} group, {len(bad_grp)} loi',
          ('; '.join(bad_grp[:6])) if bad_grp else 'moi collider group deu hop le')


def _vrm_mtoon(glb, R):
    g = glb.g
    mats = [m for m in g.get('materials', [])
            if isinstance(m.get('extensions', {}).get('VRMC_materials_mtoon'), dict)]
    if not mats:
        for cid, nm in [('GEN_VR_vrm43', 'specVersion cua VRMC_materials_mtoon phai la 1.0'),
                        ('GEN_VR_vrm44', 'renderQueueOffsetNumber trong [-9, 9]'),
                        ('GEN_VR_vrm45', '4 color factor dung 3 so'),
                        ('GEN_VR_vrm46', 'rimLightingMixFactor trong [0, 1]'),
                        ('GEN_VR_vrm47', 'parametricRimFresnelPowerFactor >= 0'),
                        ('GEN_VR_vrm48', 'outlineWidthMode thuoc enum'),
                        ('GEN_VR_vrm49', '6 texture MToon tro toi texture ton tai')]:
            _vrm_na(R, cid, nm)
        return
    n_tex = len(g.get('textures', []))
    bad_sv = []
    bad_rq = []
    bad_col = []
    bad_rim = []
    bad_fres = []
    bad_owm = []
    bad_tex = []
    for m in mats:
        mt = m['extensions']['VRMC_materials_mtoon']
        sv = mt.get('specVersion')
        if sv != '1.0':
            bad_sv.append(f"material {m.get('name', '?')!r} specVersion={sv!r}")
        rq = mt.get('renderQueueOffsetNumber', 0)
        if not isinstance(rq, int) or isinstance(rq, bool) or rq < -9 or rq > 9:
            bad_rq.append(f"material {m.get('name', '?')!r} renderQueueOffsetNumber={rq!r}")
        for f in ('shadeColorFactor', 'matcapFactor', 'parametricRimColorFactor', 'outlineColorFactor'):
            if f in mt and not _is_vec(mt[f], 3):
                bad_col.append(f"{f}={mt[f]!r}")
        rim = mt.get('rimLightingMixFactor', 1.0)
        if not _is_num(rim) or rim < 0 or rim > 1:
            bad_rim.append(f'rimLightingMixFactor={rim!r}')
        fr = mt.get('parametricRimFresnelPowerFactor', 5.0)
        if not _is_num(fr) or fr < 0:
            bad_fres.append(f'parametricRimFresnelPowerFactor={fr!r}')
        owm = mt.get('outlineWidthMode', 'none')
        if owm not in ('none', 'worldCoordinates', 'screenCoordinates'):
            bad_owm.append(f'outlineWidthMode={owm!r}')
        for f in ('shadeMultiplyTexture', 'shadingShiftTexture', 'matcapTexture',
                  'rimMultiplyTexture', 'outlineWidthMultiplyTexture', 'uvAnimationMaskTexture'):
            t = mt.get(f)
            if isinstance(t, dict) and 'index' in t and not _idx_ok(t['index'], n_tex):
                bad_tex.append(f"{f} index={t['index']!r}")
    R.add('GEN_VR_vrm43', 'VR', 'specVersion cua VRMC_materials_mtoon phai la 1.0',
          'FAIL' if bad_sv else 'PASS', f'{len(mats)} material MToon, {len(bad_sv)} loi',
          ('; '.join(bad_sv[:6])) if bad_sv else 'moi MToon deu specVersion 1.0')
    R.add('GEN_VR_vrm44', 'VR', 'renderQueueOffsetNumber trong [-9, 9]',
          'FAIL' if bad_rq else 'PASS', f'{len(bad_rq)} loi',
          ('; '.join(bad_rq[:6])) if bad_rq else 'moi renderQueueOffsetNumber deu trong [-9, 9]')
    R.add('GEN_VR_vrm45', 'VR', '4 color factor dung 3 so',
          'FAIL' if bad_col else 'PASS', f'{len(bad_col)} loi',
          ('; '.join(bad_col[:6])) if bad_col else 'moi color factor deu dung 3 so')
    R.add('GEN_VR_vrm46', 'VR', 'rimLightingMixFactor trong [0, 1]',
          'FAIL' if bad_rim else 'PASS', f'{len(bad_rim)} loi',
          ('; '.join(bad_rim[:6])) if bad_rim else 'moi rimLightingMixFactor deu trong [0, 1]')
    R.add('GEN_VR_vrm47', 'VR', 'parametricRimFresnelPowerFactor >= 0',
          'FAIL' if bad_fres else 'PASS', f'{len(bad_fres)} loi',
          ('; '.join(bad_fres[:6])) if bad_fres else 'moi fresnel power deu >= 0')
    R.add('GEN_VR_vrm48', 'VR', 'outlineWidthMode thuoc enum',
          'WARN' if bad_owm else 'PASS', f'{len(bad_owm)} loi',
          ('; '.join(bad_owm[:6])) if bad_owm else 'moi outlineWidthMode deu dung enum')
    R.add('GEN_VR_vrm49', 'VR', '6 texture MToon tro toi texture ton tai',
          'FAIL' if bad_tex else 'PASS', f'{len(bad_tex)} loi',
          ('; '.join(bad_tex[:6])) if bad_tex else 'moi texture MToon deu ton tai')


def _vrm_constraint(glb, R):
    g = glb.g
    nodes = [n for n in g.get('nodes', [])
             if isinstance(n.get('extensions', {}).get('VRMC_node_constraint'), dict)]
    if not nodes:
        for cid, nm in [('GEN_VR_vrm50', 'specVersion cua VRMC_node_constraint phai la 1.0, constraint bat buoc'),
                        ('GEN_VR_vrm51', 'Constraint dung 1 loai trong {roll, aim, rotation}'),
                        ('GEN_VR_vrm52', 'rollAxis / aimAxis thuoc enum, bat buoc'),
                        ('GEN_VR_vrm53', 'Constraint weight trong [0, 1]'),
                        ('GEN_VR_vrm54', 'Constraint source bat buoc va ton tai')]:
            _vrm_na(R, cid, nm)
        return
    n_nodes = len(g.get('nodes', []))
    bad_sv = []
    bad_kind = []
    bad_axis = []
    bad_w = []
    bad_src = []
    for n in nodes:
        nc = n['extensions']['VRMC_node_constraint']
        sv = nc.get('specVersion')
        if sv != '1.0':
            bad_sv.append(f"node {n.get('name', '?')!r} specVersion={sv!r}")
        c = nc.get('constraint')
        if not isinstance(c, dict):
            bad_kind.append(f"node {n.get('name', '?')!r} thieu constraint")
            continue
        kinds = [k for k in ('roll', 'aim', 'rotation') if k in c]
        if len(kinds) != 1:
            bad_kind.append(f"node {n.get('name', '?')!r} co {len(kinds)} loai constraint")
            continue
        kind = kinds[0]
        cc = c[kind]
        if not isinstance(cc, dict):
            bad_kind.append(f'constraint {kind} khong phai object'); continue
        if kind == 'roll':
            ax = cc.get('rollAxis')
            if ax is None:
                bad_axis.append('rollAxis thieu (bat buoc)')
            elif ax not in ('X', 'Y', 'Z'):
                bad_axis.append(f'rollAxis={ax!r} sai enum (Warning)')
        elif kind == 'aim':
            ax = cc.get('aimAxis')
            if ax is None:
                bad_axis.append('aimAxis thieu (bat buoc)')
            elif ax not in ('PositiveX', 'NegativeX', 'PositiveY', 'NegativeY', 'PositiveZ', 'NegativeZ'):
                bad_axis.append(f'aimAxis={ax!r} sai enum (Warning)')
        w = cc.get('weight', 1.0)
        if not _is_num(w) or w < 0 or w > 1:
            bad_w.append(f'{kind} weight={w!r}')
        if not _idx_ok(cc.get('source'), n_nodes):
            bad_src.append(f"{kind} source={cc.get('source')!r}")
    R.add('GEN_VR_vrm50', 'VR', 'specVersion cua VRMC_node_constraint phai la 1.0, constraint bat buoc',
          'FAIL' if bad_sv or bad_kind else 'PASS', f'{len(nodes)} node, {len(bad_sv) + len(bad_kind)} loi',
          ('; '.join((bad_sv + bad_kind)[:6])) if (bad_sv or bad_kind) else 'moi node constraint deu dung specVersion + co constraint')
    R.add('GEN_VR_vrm51', 'VR', 'Constraint dung 1 loai trong {roll, aim, rotation}',
          'FAIL' if bad_kind else 'PASS', f'{len(bad_kind)} loi',
          ('; '.join(bad_kind[:6])) if bad_kind else 'moi constraint deu dung 1 loai')
    R.add('GEN_VR_vrm52', 'VR', 'rollAxis / aimAxis thuoc enum, bat buoc',
          'FAIL' if any('thieu' in b for b in bad_axis) else ('WARN' if bad_axis else 'PASS'),
          f'{len(bad_axis)} loi', ('; '.join(bad_axis[:6])) if bad_axis else 'moi axis deu dung enum')
    R.add('GEN_VR_vrm53', 'VR', 'Constraint weight trong [0, 1]',
          'FAIL' if bad_w else 'PASS', f'{len(bad_w)} loi',
          ('; '.join(bad_w[:6])) if bad_w else 'moi weight deu trong [0, 1]')
    R.add('GEN_VR_vrm54', 'VR', 'Constraint source bat buoc va ton tai',
          'FAIL' if bad_src else 'PASS', f'{len(bad_src)} loi',
          ('; '.join(bad_src[:6])) if bad_src else 'moi source deu ton tai')


def _vrm_tex_transform(glb, R, is_vrm):
    """VRM-55/56: chi chay tren file VRM (lech chuan co chu dich — xem docstring file)."""
    if not is_vrm:
        _vrm_na(R, 'GEN_VR_vrm55', 'KHR_texture_transform.rotation khong dung voi VRM')
        _vrm_na(R, 'GEN_VR_vrm56', 'KHR_texture_transform.texCoord khong dung voi VRM')
        return
    g = glb.g
    bad_rot = []
    bad_tc = []
    n = 0
    for m in g.get('materials', []):
        for _k, v in m.items():
            if isinstance(v, dict):
                tt = v.get('extensions', {}).get('KHR_texture_transform')
                if isinstance(tt, dict):
                    n += 1
                    if 'rotation' in tt and tt['rotation'] != 0.0:
                        bad_rot.append(f"material {m.get('name', '?')!r} rotation={tt['rotation']!r}")
                    if 'texCoord' in tt:
                        bad_tc.append(f"material {m.get('name', '?')!r} texCoord={tt['texCoord']!r}")
    R.add('GEN_VR_vrm55', 'VR', 'KHR_texture_transform.rotation khong dung voi VRM',
          'WARN' if bad_rot else 'PASS', f'{n} transform, {len(bad_rot)} loi',
          ('; '.join(bad_rot[:6])) if bad_rot else 'khong rotation nao != 0')
    R.add('GEN_VR_vrm56', 'VR', 'KHR_texture_transform.texCoord khong dung voi VRM',
          'WARN' if bad_tc else 'PASS', f'{n} transform, {len(bad_tc)} loi',
          ('; '.join(bad_tc[:6])) if bad_tc else 'khong texCoord nao duoc dat')


# ============================================================================
# ASSIMP (BSD 3-clause) — giu 12/19 (M04/M07/M08/M10/M14/M16/M19 da co -> bo)
# ============================================================================
def check_assimp(glb, sm, rig, R, roles):
    g = glb.g
    anims = g.get('animations', [])
    # --- M01: animation rong ---
    empty = [a.get('name') or f'anim{i}' for i, a in enumerate(anims)
             if not a.get('channels')]
    R.add('GEN_AI_anim_empty', 'A', 'Animation rong (khong co channel nao)',
          'FAIL' if empty else 'PASS', f'{len(empty)}/{len(anims)} animation rong',
          ('animation rong: ' + ', '.join(empty[:6])) if empty else 'moi animation deu co channel')
    # --- M02/M03/M05/M06/M18: quet sampler theo path ---
    n_ch_empty = 0
    n_morph_empty = 0
    over = 0.0
    over_ex = ''
    morph_over = 0.0
    morph_ex = ''
    n_static = 0
    static_ex = []
    for ai, an in enumerate(anims):
        try:
            dur = rig.duration(an)
        except Exception:
            dur = 0.0
        for ch in an.get('channels', []):
            smp = an['samplers'][ch['sampler']] if ch.get('sampler') is not None and ch['sampler'] < len(an.get('samplers', [])) else None
            if smp is None:
                continue
            path = ch.get('target', {}).get('path')
            try:
                t = glb.acc(smp['input']).ravel().astype(float)
            except Exception:
                continue
            if len(t) == 0:
                if path == 'weights':
                    n_morph_empty += 1
                else:
                    n_ch_empty += 1
                continue
            if dur > 0:
                m = float(t.max() - dur)
                if path == 'weights':
                    if m > morph_over:
                        morph_over = m
                        morph_ex = f"anim {ai} '{an.get('name')}' key {t.max():.4f} > duration {dur:.4f}"
                else:
                    if m > over:
                        over = m
                        over_ex = f"anim {ai} '{an.get('name')}' key {t.max():.4f} > duration {dur:.4f}"
            # M18: track tinh — moi key giong het nhau (so sanh chinh xac, epsilon 0.0)
            try:
                out = glb.acc(smp['output']).astype(float)
                if smp.get('interpolation') == 'CUBICSPLINE' and len(out) % 3 == 0 and len(out):
                    out = out.reshape(-1, 3, out.shape[1])[:, 1, :]
                if len(out) >= 2 and bool((out == out[0]).all()):
                    n_static += 1
                    if len(static_ex) < 6:
                        nd = ch.get('target', {}).get('node')
                        nm = g['nodes'][nd].get('name', f'node{nd}') if nd is not None and nd < len(g.get('nodes', [])) else '?'
                        static_ex.append(f"{an.get('name')}:{nm}/{path} ({len(out)} key giong nhau)")
            except Exception:
                pass
    R.add('GEN_AI_channel_empty', 'A', 'Node animation channel rong (0 key)',
          'FAIL' if n_ch_empty else 'PASS', f'{n_ch_empty} channel rong',
          'channel co sampler 0 key — khong lam gi' if n_ch_empty else 'moi channel deu co key')
    R.add('GEN_AI_key_beyond_duration', 'A', 'Keyframe vuot qua duration + 0,001 s',
          'FAIL' if over > 0.001 else 'PASS', f'vuot toi da {over * 1000:.1f} ms',
          (over_ex + ' (vuot duration + 1 ms)') if over > 0.001 else
          'khong key nao vuot duration (GLB: duration suy ra tu key nen day la guard)')
    R.add('GEN_AI_morph_channel_empty', 'A', 'Morph animation channel rong (0 key)',
          'WARN' if n_morph_empty else 'PASS', f'{n_morph_empty} morph channel rong',
          'morph channel rong chi la Warning (khac nodeAnim rong la Error)' if n_morph_empty else 'moi morph channel deu co key')
    R.add('GEN_AI_morph_key_beyond_duration', 'A', 'Morph keyframe vuot qua duration + 0,001 s',
          'FAIL' if morph_over > 0.001 else 'PASS', f'vuot toi da {morph_over * 1000:.1f} ms',
          (morph_ex + ' (vuot duration + 1 ms)') if morph_over > 0.001 else
          'khong morph key nao vuot duration (guard nhu GEN_AI_key_beyond_duration)')
    R.add('GEN_AI_static_track', 'A', 'Track animation tinh hoan toan (moi key giong nhau)',
          'WARN' if n_static else 'PASS', f'{n_static} track tinh',
          ('nen gon ve 1 key: ' + '; '.join(static_ex)) if n_static else 'khong co track tinh')
    # --- M09: weight tro dinh khong ton tai (JOINTS/WEIGHTS count vs POSITION) ---
    bad_w = []
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m.get('primitives', [])):
            at = p.get('attributes', {})
            if 'POSITION' not in at:
                continue
            try:
                npos = g['accessors'][at['POSITION']].get('count', 0)
            except Exception:
                continue
            for sem in ('JOINTS_0', 'WEIGHTS_0'):
                if sem in at:
                    try:
                        cnt = g['accessors'][at[sem]].get('count', 0)
                    except Exception:
                        continue
                    if cnt != npos:
                        bad_w.append(f'mesh {mi} prim {pi} {sem}={cnt} != POSITION={npos}')
    R.add('GEN_AI_weight_vertex_oob', 'R', 'Weight tro dinh khong ton tai (JOINTS/WEIGHTS count != POSITION)',
          'FAIL' if bad_w else 'PASS', f'{len(bad_w)} primitive loi',
          ('; '.join(bad_w[:6])) if bad_w else 'moi primitive co JOINTS/WEIGHTS du so dinh')
    # --- M11: face rong (primitive TRIANGLES 0 tam giac) ---
    empty_prim = 0
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m.get('primitives', [])):
            if p.get('mode', 4) != 4:
                continue
            if 'indices' in p:
                try:
                    nidx = g['accessors'][p['indices']].get('count', 0)
                except Exception:
                    nidx = -1
                if nidx == 0:
                    empty_prim += 1
            elif 'POSITION' in p.get('attributes', {}):
                try:
                    if g['accessors'][p['attributes']['POSITION']].get('count', 0) == 0:
                        empty_prim += 1
                except Exception:
                    pass
    R.add('GEN_AI_face_empty', 'G', 'Face rong (primitive TRIANGLES 0 tam giac)',
          'FAIL' if empty_prim else 'PASS', f'{empty_prim} primitive rong',
          'primitive co 0 tam giac — khong phai tam giac suy bien dien tich ~0' if empty_prim else
          'khong co primitive rong')
    # --- M12: kenh mau dinh dut quang ---
    bad_c = []
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m.get('primitives', [])):
            sets = sorted(int(a.split('_')[1]) for a in p.get('attributes', {})
                          if a.startswith('COLOR_') and a.split('_')[1].isdigit())
            for n in sets:
                if n >= 1 and (n - 1) not in sets:
                    bad_c.append(f'mesh {mi} prim {pi} co COLOR_{n} thieu COLOR_{n - 1}')
                    break
    R.add('GEN_AI_color_gap', 'S', 'Kenh mau dinh dut quang (co COLOR_n thieu COLOR_n-1)',
          'WARN' if bad_c else 'PASS', f'{len(bad_c)} primitive loi',
          ('; '.join(bad_c[:6])) if bad_c else 'khong co kenh mau dut quang (toi da 8 set)')
    # --- M13/M15/M17: quet theo primitive (chi dinh duoc tham chieu, F13) ---
    bad_point = []
    bad_uv = []
    bad_tan = []
    for mi, m in enumerate(g.get('meshes', [])):
        for pi, p in enumerate(m.get('primitives', [])):
            at = p.get('attributes', {})
            if 'POSITION' not in at:
                continue
            try:
                pos = glb.acc(at['POSITION']).astype(float)
            except Exception:
                continue
            if 'indices' in p:
                try:
                    idx = glb.acc(p['indices']).ravel().astype(int)
                    ref = np.unique(idx[(idx >= 0) & (idx < len(pos))])
                except Exception:
                    ref = np.arange(len(pos))
            else:
                ref = np.arange(len(pos))
            if len(ref) == 0:
                continue
            # M13: moi dinh duoc tham chieu bang nhau chinh xac
            if bool((pos[ref] == pos[ref[0]]).all()):
                bad_point.append(f'mesh {mi} prim {pi} ({len(ref)} dinh trung nhau)')
            # M15: UV hang toan set
            for n in range(8):
                sem = f'TEXCOORD_{n}'
                if sem not in at:
                    continue
                try:
                    uv = glb.acc(at[sem]).astype(float)
                except Exception:
                    continue
                if len(uv) == 0 or len(ref) >= len(uv):
                    uv_r = uv[ref] if len(ref) < len(uv) else uv
                else:
                    uv_r = uv[ref]
                if len(uv_r) and bool((uv_r == uv_r[0]).all()):
                    bad_uv.append(f'mesh {mi} prim {pi} {sem} hang ({len(uv_r)} dinh -> 1 texel)')
            # M17: moi tangent giong het nhau (chi phan identical; NaN da co S)
            if 'TANGENT' in at:
                try:
                    tan = glb.acc(at['TANGENT']).astype(float)
                    tan_r = tan[ref] if len(ref) < len(tan) else tan
                    if len(tan_r) and bool((tan_r == tan_r[0]).all()):
                        bad_tan.append(f'mesh {mi} prim {pi} ({len(tan_r)} tangent giong nhau)')
                except Exception:
                    pass
    R.add('GEN_AI_mesh_point', 'G', 'Mesh suy bien toan bo (moi dinh trung nhau)',
          'FAIL' if bad_point else 'PASS', f'{len(bad_point)} primitive loi',
          ('; '.join(bad_point[:6])) if bad_point else 'khong co mesh co thanh 1 diem')
    R.add('GEN_AI_uv_constant', 'U', 'UV hang toan set (ca mesh map vao 1 texel)',
          'WARN' if bad_uv else 'PASS', f'{len(bad_uv)} set hang',
          ('; '.join(bad_uv[:6])) if bad_uv else 'khong co UV set hang')
    R.add('GEN_AI_tangent_identical', 'G', 'Moi tangent trong mesh giong het nhau',
          'WARN' if bad_tan else 'PASS', f'{len(bad_tan)} primitive loi',
          ('; '.join(bad_tan[:6])) if bad_tan else 'khong co mesh tangent hang')


# ============================================================================
# TRIMESH (MIT) — M01..M14 (M04 da co -> bo; M05b tach rieng)
# ============================================================================
def _tri_geom(sm):
    """Hinh hoc dung chung: face normal/area/goc, ke mat, component.
    Tra dict; tinh 1 lan cho ca nhom trimesh."""
    Pw, Fw = sm.Pw, sm.Fw
    nW, nF = sm.nW, len(Fw)
    a = Pw[Fw[:, 1]] - Pw[Fw[:, 0]]
    b = Pw[Fw[:, 2]] - Pw[Fw[:, 0]]
    cr = np.cross(a, b)
    area2 = np.linalg.norm(cr, axis=1)
    area = area2 / 2
    fn = np.zeros_like(cr)
    ok = area2 > 0
    fn[ok] = cr[ok] / area2[ok, None]
    # goc trong moi mat (radian), mat suy bien -> 0
    def _ang(u, v):
        lu = np.linalg.norm(u, axis=1)
        lv = np.linalg.norm(v, axis=1)
        d = np.einsum('ij,ij->i', u, v) / (lu * lv + 1e-20)
        return np.arccos(np.clip(d, -1, 1))
    v0, v1, v2 = Pw[Fw[:, 0]], Pw[Fw[:, 1]], Pw[Fw[:, 2]]
    ang0 = _ang(v1 - v0, v2 - v0)
    ang1 = _ang(v0 - v1, v2 - v1)
    ang2 = _ang(v0 - v2, v1 - v2)
    ang = np.stack([ang0, ang1, ang2], axis=1)
    ang[~ok] = 0.0
    # canh: (u<v, face) — dung 'indices' cua primitive KHONG lien quan o day (Fw da han)
    # CHU Y: concatenate xep [0,1] cua moi mat truoc, roi [1,2], roi [2,0] ->
    # face_of_edge phai la tile (0..nF-1, 0..nF-1, 0..nF-1), KHONG phai repeat
    # (repeat gan sai mat cho canh -> cap mat ke sai -> goc nhi dien ngau nhien).
    E = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    E = np.sort(E, axis=1)
    face_of_edge = np.tile(np.arange(nF), 3)
    key = E[:, 0].astype(np.int64) * nW + E[:, 1]
    order = np.argsort(key, kind='stable')
    sk, sf = key[order], face_of_edge[order]
    bounds = np.flatnonzero(np.r_[True, sk[1:] != sk[:-1], True])
    counts = np.diff(bounds)
    # cap mat ke qua canh dung dung 2 lan
    f1_list, f2_list, eu_list, ev_list = [], [], [], []
    for s, e in zip(bounds[:-1], bounds[1:]):
        if e - s == 2:
            f1_list.append(sf[s]); f2_list.append(sf[s + 1])
            eu_list.append(int(sk[s] // nW)); ev_list.append(int(sk[s] % nW))
    pairs = (np.array(f1_list, dtype=int), np.array(f2_list, dtype=int),
             np.array(eu_list, dtype=int), np.array(ev_list, dtype=int))
    # component dinh (sm.components) + component mat (qua cap ke)
    vlab = sm.components()
    flab = vlab[Fw[:, 0]]
    # canh theo component: moi canh duy nhat lay component cua face dau tien
    from collections import Counter
    ecnt = Counter()
    for s, e in zip(bounds[:-1], bounds[1:]):
        ecnt[(int(flab[sf[s]]), int(e - s))] += 1
    return dict(Pw=Pw, Fw=Fw, nW=nW, nF=nF, area=area, area2=area2, fn=fn,
                ang=ang, ok=ok, pairs=pairs, vlab=vlab, flab=flab,
                edge_counts=counts, edge_key=sk, edge_comp_counts=ecnt)


def _face_components(nF, pairs):
    """So component theo ke-mat (union-find tren cap mat ke)."""
    par = np.arange(nF)

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for a, b in zip(pairs[0].tolist(), pairs[1].tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[rb] = ra
    return len({find(i) for i in range(nF)})


def check_trimesh(glb, sm, rig, R, roles):
    try:
        tg = _tri_geom(sm)
    except Exception as e:
        for cid, grp, nm in [
                ('GEN_TM_euler', 'G', 'So Euler (Euler characteristic)'),
                ('GEN_TM_volume', 'G', 'Dau the tich + cong is_volume'),
                ('GEN_TM_watertight2', 'G', 'Watertight theo dinh nghia canh-dung-dung-2-lan'),
                ('GEN_TM_unref_verts', 'E', 'Dinh khong duoc tham chieu'),
                ('GEN_TM_broken_faces', 'E', 'Broken faces (mat gay)'),
                ('GEN_TM_vertex_degree', 'E', 'Vertex degree bat thuong'),
                ('GEN_TM_vertex_defect', 'G', 'Vertex defect / do cong Gauss roi rac'),
                ('GEN_TM_skinny_tri', 'G', 'Tam giac suy bien theo chieu cao OBB + goc nhon'),
                ('GEN_TM_dihedral', 'G', 'Goc nhi dien giua mat ke'),
                ('GEN_TM_center_mass', 'G', 'Tam khoi (center_mass) hop le + nam trong bounds'),
                ('GEN_TM_centroid', 'G', 'Centroid (trong tam theo dien tich)'),
                ('GEN_TM_body_count', 'E', 'Body count theo ke-dinh vs ke-mat'),
                ('GEN_TM_facets', 'G', 'Facets: nhom mat dong phang'),
                ('GEN_TM_mesh_scale', 'G', 'Nguong tuong doi theo ti le (mesh.scale)')]:
            R.add(cid, grp, nm, 'INFO', 'không đo được', str(e)[:120])
        return
    Pw, Fw, nW, nF = tg['Pw'], tg['Fw'], tg['nW'], tg['nF']
    vlab, flab = tg['vlab'], tg['flab']
    # --- chi so theo component dinh ---
    comps = {}
    for c in np.unique(vlab):
        m = flab == c
        comps[int(c)] = dict(F=int(m.sum()),
                             V=int(len(np.unique(Fw[m].ravel()))))
    # canh theo component: lay tu _tri_geom (da dung tile dung, xem ghi chu o do)
    ecnt = tg['edge_comp_counts']
    for c in comps:
        comps[c]['E'] = sum(v for (cc, _k), v in ecnt.items() if cc == c)
        comps[c]['bnd'] = sum(v for (cc, k), v in ecnt.items() if cc == c and k == 1)
        comps[c]['nman'] = sum(v for (cc, k), v in ecnt.items() if cc == c and k >= 3)
        comps[c]['chi'] = comps[c]['V'] - comps[c]['E'] + comps[c]['F']
    # --- M01: Euler theo component ---
    bad_chi = [(c, d['chi']) for c, d in comps.items() if d['chi'] != 2]
    chi_tot = sum(d['chi'] for d in comps.values())
    R.add('GEN_TM_euler', 'G', 'So Euler (Euler characteristic)',
          'FAIL' if bad_chi else 'PASS',
          f'χ={chi_tot} ({len(comps)} component)',
          ('component sai χ: ' + ', '.join(f'#{c} χ={v} (genus {(2 - v) / 2:.1f})' if v % 2 == 0 else f'#{c} χ={v} (le -> non-manifold chac chan)' for c, v in bad_chi[:6]))
          if bad_chi else 'moi component deu χ=2 (mesh kin genus 0)')
    # --- M03: watertight exact-2 (toan mesh) ---
    n_bnd = int((sm.Ecount == 1).sum())
    n_nman = int((sm.Ecount > 2).sum())
    n_ok2 = int((sm.Ecount == 2).sum())
    R.add('GEN_TM_watertight2', 'G', 'Watertight theo dinh nghia canh-dung-dung-2-lan',
          'FAIL' if (n_bnd or n_nman) else 'PASS',
          f'{n_ok2}/{len(sm.Ecount)} canh dung 2 lan',
          (f'canh bien (dung 1 lan): {n_bnd}; canh non-manifold (≥ 3 lan): {n_nman}')
          if (n_bnd or n_nman) else 'moi canh deu dung dung 2 lan')
    watertight = (n_bnd == 0 and n_nman == 0)
    # --- M02: the tich theo component (chi tin khi component kin) ---
    v0, v1, v2 = Pw[Fw[:, 0]], Pw[Fw[:, 1]], Pw[Fw[:, 2]]
    vol6 = np.einsum('ij,ij->i', v0, np.cross(v1, v2))
    vol_c = {}
    for c, d in comps.items():
        m = flab == c
        vol_c[c] = float(vol6[m].sum() / 6.0)
    neg = [(c, v) for c, v in vol_c.items()
           if comps[c]['bnd'] == 0 and comps[c]['nman'] == 0 and v < 0]
    zero = [(c, v) for c, v in vol_c.items()
            if comps[c]['bnd'] == 0 and comps[c]['nman'] == 0 and abs(v) < 1e-13]
    unmeas = [c for c in comps if comps[c]['bnd'] or comps[c]['nman']]
    tot_vol = sum(vol_c.values())
    if neg:
        R.add('GEN_TM_volume', 'G', 'Dau the tich + cong is_volume',
              'FAIL', f'the tich {tot_vol:.4f} m³',
              'component volume am (normal lat vao trong): ' +
              ', '.join(f'#{c} {v:.4f} m³' for c, v in neg[:6]))
    elif zero:
        R.add('GEN_TM_volume', 'G', 'Dau the tich + cong is_volume',
              'FAIL', f'the tich {tot_vol:.4f} m³',
              'component co |volume| < 1e-13 (mesh phang/suy bien): ' +
              ', '.join(f'#{c}' for c, _v in zero[:6]))
    elif unmeas:
        R.add('GEN_TM_volume', 'G', 'Dau the tich + cong is_volume',
              'WARN', f'the tich {tot_vol:.4f} m³ (khong tin)',
              f'{len(unmeas)} component khong kin nuoc — volume la "garbage" theo trimesh, khong FAIL oan')
    else:
        R.add('GEN_TM_volume', 'G', 'Dau the tich + cong is_volume',
              'PASS', f'the tich {tot_vol:.4f} m³',
              'moi component kin deu volume > 0 (is_volume: watertight + winding + center_mass huu han + volume > 0)')
    # --- M05: dinh tho khong duoc tham chieu ---
    ref = np.unique(sm.F.ravel())
    n_unref = len(sm.P) - len(ref)
    frac_unref = n_unref / max(len(sm.P), 1)
    R.grade('GEN_TM_unref_verts', 'E', 'Dinh khong duoc tham chieu (unreferenced vertices)',
            frac_unref, 0.0, 0.01, '{:.1%}',
            detail=f'{n_unref}/{len(sm.P)} dinh tho khong thuoc face nao'
                   + (' — > 1% tong dinh la FAIL (nguong de xuat)' if frac_unref > 0.01 else
                      (' — > 0 dinh la WARN (nguong de xuat)' if n_unref > 0 else '')))
    # --- M05b: broken faces (bac ke-mat != 3) ---
    f1, f2, _eu, _ev = tg['pairs']
    deg = np.zeros(nF, dtype=int)
    if len(f1):
        np.add.at(deg, f1, 1)
        np.add.at(deg, f2, 1)
    broken = np.flatnonzero(deg != 3)
    R.add('GEN_TM_broken_faces', 'E', 'Broken faces (mat gay, bac ke-mat != 3)',
          'FAIL' if len(broken) else 'PASS', f'{len(broken)}/{nF} mat gay',
          (f'vd mat {", ".join(str(int(i)) for i in broken[:8])} (bac {", ".join(str(int(deg[i])) for i in broken[:8])})'
           if len(broken) else 'moi mat deu ke dung 3 mat (mesh kin binh thuong)'))
    # --- M06: vertex degree ---
    vdeg = np.bincount(Fw.ravel(), minlength=nW)
    if watertight:
        low = int(((vdeg == 1) | (vdeg == 2)).sum())
        R.add('GEN_TM_vertex_degree', 'E', 'Vertex degree bat thuong (1-2 tren mesh kin)',
              'WARN' if low else 'PASS', f'{low} dinh degree 1-2',
              (f'degree min {int(vdeg.min())} / median {int(np.median(vdeg))} / max {int(vdeg.max())} — dinh treo, dau hieu rach/suy bien'
               if low else f'degree min {int(vdeg.min())} / median {int(np.median(vdeg))} / max {int(vdeg.max())}'))
    else:
        R.add('GEN_TM_vertex_degree', 'E', 'Vertex degree bat thuong (1-2 tren mesh kin)',
              'INFO', 'không đánh giá', 'mesh khong kin nuoc — dinh bien co degree 1-2 la binh thuong')
    # --- M07: vertex defect ---
    ang = tg['ang']
    defect = np.full(nW, 2 * math.pi)
    np.add.at(defect, Fw[:, 0], -ang[:, 0])
    np.add.at(defect, Fw[:, 1], -ang[:, 1])
    np.add.at(defect, Fw[:, 2], -ang[:, 2])
    # dinh khong thuoc mat nao co defect 2π — loai khoi dem (khong phai gai nhon)
    has_face = np.zeros(nW, bool)
    has_face[np.unique(Fw.ravel())] = True
    spike = int(((np.abs(defect) > math.pi) & has_face).sum())
    worst_d = float(np.abs(defect[has_face]).max()) if has_face.any() else 0.0
    if watertight:
        ssum = float(defect[has_face].sum())
        gb_err = abs(ssum - 2 * math.pi * chi_tot)
        st = 'FAIL' if gb_err > 1e-6 else ('WARN' if spike else 'PASS')
        det = (f'Σ defect = {ssum:.4f}, 2πχ = {2 * math.pi * chi_tot:.4f}, sai {gb_err:.2g} (> 1e-6 la FAIL Gauss-Bonnet); '
               f'{spike} dinh |defect| > π (te nhat {worst_d:.2f} rad)')
        R.add('GEN_TM_vertex_defect', 'G', 'Vertex defect / do cong Gauss roi rac', st,
              f'{spike} dinh |defect| > π', det)
    else:
        R.add('GEN_TM_vertex_defect', 'G', 'Vertex defect / do cong Gauss roi rac',
              'WARN' if spike else 'PASS', f'{spike} dinh |defect| > π',
              f'{spike} dinh kim/nhon bat thuong (te nhat {worst_d:.2f} rad); mesh khong kin nen khong kiem Gauss-Bonnet Σ=2πχ')
    # --- M08: skinny tri (OBB height + goc trong) ---
    area, area2 = tg['area'], tg['area2']
    e0 = np.linalg.norm(Pw[Fw[:, 1]] - Pw[Fw[:, 0]], axis=1)
    e1 = np.linalg.norm(Pw[Fw[:, 2]] - Pw[Fw[:, 1]], axis=1)
    e2 = np.linalg.norm(Pw[Fw[:, 0]] - Pw[Fw[:, 2]], axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        h0 = 2 * area / np.where(e0 > 0, e0, np.nan)
        h1 = 2 * area / np.where(e1 > 0, e1, np.nan)
        h2 = 2 * area / np.where(e2 > 0, e2, np.nan)
    hstack = np.stack([h0, h1, h2], axis=1)
    hstack = np.where(np.isfinite(hstack), hstack, 0.0)
    hmin = hstack.min(axis=1)
    n_skinny = int((hmin < 1e-8).sum())
    n_zero = int((area2 <= 1e-13).sum())
    min_ang = ang.min(axis=1)
    n_sharp = int(((min_ang < math.radians(1)) & tg['ok']).sum())
    if n_skinny or n_zero:
        R.add('GEN_TM_skinny_tri', 'G', 'Tam giac suy bien theo chieu cao OBB + goc nhon',
              'FAIL', f'{n_skinny} mat chieu cao < 1e-8',
              f'{n_skinny} mat chieu cao OBB min < 1e-8 (tam giac dai-manh); {n_zero} mat dien tich = 0; {n_sharp} mat goc trong < 1°')
    elif n_sharp:
        R.add('GEN_TM_skinny_tri', 'G', 'Tam giac suy bien theo chieu cao OBB + goc nhon',
              'WARN', f'{n_sharp} mat goc trong < 1°',
              f'{n_sharp} mat co goc trong nho nhat < 1° (tam giac kim — nguong de xuat)')
    else:
        R.add('GEN_TM_skinny_tri', 'G', 'Tam giac suy bien theo chieu cao OBB + goc nhon',
              'PASS', '0 mat suy bien', 'khong co tam giac dai-manh hay goc < 1°')
    # --- M09: dihedral ---
    f1, f2, eu, ev = tg['pairs']
    if len(f1):
        fn = tg['fn']
        ok_pair = tg['ok'][f1] & tg['ok'][f2]
        dots = np.einsum('ij,ij->i', fn[f1], fn[f2])
        dang_all = np.degrees(np.arccos(np.clip(dots, -1, 1)))
        dang = dang_all[ok_pair]
        mx = float(dang.max()) if len(dang) else 0.0
        over150 = int((dang > 150).sum())
        over90 = float((dang > 90).mean()) if len(dang) else 0.0
        R.add('GEN_TM_dihedral', 'G', 'Goc nhi dien giua mat ke',
              'WARN' if over150 else 'PASS', f'max {mx:.1f}°',
              f'{over150}/{len(dang)} cap ke goc > 150° (nep gap gan gap doi); {over90:.0%} cap ke goc > 90°')
        # --- M13: facets (dung chung cap ke) ---
        w1 = Fw[f1].sum(axis=1) - eu - ev
        w2 = Fw[f2].sum(axis=1) - eu - ev
        edge_vec = Pw[ev] - Pw[eu]
        elen = np.linalg.norm(edge_vec, axis=1)
        edir = edge_vec / (elen[:, None] + 1e-20)
        span = np.abs(np.einsum('ij,ij->i', Pw[w2] - Pw[w1], edir))
        theta = np.radians(dang_all)  # do day du cap ke (khong loc) de khop shape span
        # cap song song: theta <= 0.01 do, hoac span == 0, hoac (R/span)^2 > 5000
        # voi R = span/(2 sinθ) -> (1/(2 sinθ))^2 > 5000 <-> θ < ~0.405 do
        with np.errstate(divide='ignore', invalid='ignore'):
            par = (theta <= math.radians(0.01)) | (span <= 1e-13) | (np.sin(theta) < 1 / (2 * math.sqrt(5000)))
        par = par & ok_pair
        # connected components tren cap song song
        par_idx = np.flatnonzero(par)
        fpar = {}
        # union-find tren face qua cap song song
        par_arr = np.arange(nF)

        def _find(x):
            while par_arr[x] != x:
                par_arr[x] = par_arr[par_arr[x]]
                x = par_arr[x]
            return x
        for i in par_idx:
            a, b = int(f1[i]), int(f2[i])
            ra, rb = _find(a), _find(b)
            if ra != rb:
                par_arr[rb] = ra
        roots = {}
        for i in range(nF):
            r = _find(i)
            roots.setdefault(r, []).append(i)
        facets = [v for v in roots.values() if len(v) >= 2]
        if facets:
            big = max(facets, key=len)
            big_area = float(area[big].sum())
            R.add('GEN_TM_facets', 'G', 'Facets: nhom mat dong phang',
                  'INFO', f'{len(facets)} facet',
                  f'facet lon nhat {len(big)} mat / {big_area:.4f} m² — vung phang bi chia nho hoac mat phang gay vun (khong cham FAIL)')
        else:
            R.add('GEN_TM_facets', 'G', 'Facets: nhom mat dong phang',
                  'INFO', '0 facet', 'khong co nhom mat ke dong phang (≥ 2 mat)')
    else:
        R.add('GEN_TM_dihedral', 'G', 'Goc nhi dien giua mat ke',
              'INFO', 'không có cặp kề', 'mesh khong co cap mat ke nhau')
        R.add('GEN_TM_facets', 'G', 'Facets: nhom mat dong phang',
              'INFO', 'không có cặp kề', 'mesh khong co cap mat ke nhau')
    # --- M10: center_mass ---
    tot_v6 = float(vol6.sum())
    tot_vol = tot_v6 / 6.0
    if abs(tot_vol) < 1e-13:
        R.add('GEN_TM_center_mass', 'G', 'Tam khoi (center_mass) hop le + nam trong bounds',
              'WARN', 'không đáng tin', '|volume| < 1e-13 — tam khoi khong dang tin (trimesh fallback sang centroid)')
    else:
        cm = ((v0 + v1 + v2) * vol6[:, None]).sum(axis=0) / (24 * tot_vol)
        if not np.all(np.isfinite(cm)):
            R.add('GEN_TM_center_mass', 'G', 'Tam khoi (center_mass) hop le + nam trong bounds',
                  'FAIL', 'NaN/Inf', 'center_mass chua NaN/Inf — 1 trong 4 dieu kien is_volume sai')
        else:
            mn, mx = Pw.min(axis=0), Pw.max(axis=0)
            outside = bool(np.any(cm < mn - 1e-9) or np.any(cm > mx + 1e-9))
            R.add('GEN_TM_center_mass', 'G', 'Tam khoi (center_mass) hop le + nam trong bounds',
                  'FAIL' if outside else 'PASS',
                  f'({cm[0]:.3f}, {cm[1]:.3f}, {cm[2]:.3f})',
                  ('tam khoi nam NGOAI AABB — vo ly hinh hoc' if outside else
                   f'tam khoi nam trong AABB; the tich {tot_vol:.4f} m³'))
    # --- M11: centroid ---
    tot_area = float(area.sum())
    if tot_area <= 0:
        R.add('GEN_TM_centroid', 'G', 'Centroid (trong tam theo dien tich)',
              'INFO', 'không tính được', 'tong dien tich = 0')
    else:
        cen = ((v0 + v1 + v2) / 3 * area[:, None]).sum(axis=0) / tot_area
        if watertight and abs(tot_vol) >= 1e-13:
            cm = ((v0 + v1 + v2) * vol6[:, None]).sum(axis=0) / (24 * tot_vol)
            diag = float(np.linalg.norm(Pw.max(axis=0) - Pw.min(axis=0)))
            d = float(np.linalg.norm(cen - cm))
            R.add('GEN_TM_centroid', 'G', 'Centroid (trong tam theo dien tich)',
                  'WARN' if d > 0.10 * diag else 'PASS',
                  f'lech center_mass {d * 1000:.0f} mm',
                  (f'‖centroid − center_mass‖ = {d:.4f} m > 10% duong cheo AABB ({0.10 * diag:.4f} m) — phan bo khoi luong bat thuong hoac winding loi cuc bo'
                   if d > 0.10 * diag else
                   f'centroid ({cen[0]:.3f}, {cen[1]:.3f}, {cen[2]:.3f}); lech center_mass {d * 1000:.0f} mm (nguong 10% duong cheo AABB)'))
        else:
            R.add('GEN_TM_centroid', 'G', 'Centroid (trong tam theo dien tich)',
                  'INFO', f'({cen[0]:.3f}, {cen[1]:.3f}, {cen[2]:.3f})',
                  'mesh khong kin hoac volume ~0 — chi bao centroid, khong so voi center_mass')
    # --- M12: body count ke-dinh vs ke-mat ---
    n_vbody = len(np.unique(vlab))
    n_fbody = _face_components(nF, tg['pairs'])
    R.add('GEN_TM_body_count', 'E', 'Body count theo ke-dinh vs ke-mat',
          'WARN' if n_vbody != n_fbody else 'PASS',
          f'{n_vbody} body ke-dinh / {n_fbody} body ke-mat',
          ('so body khac nhau — co dinh chung nhung khong co mat chung (weld thieu/chua merge dinh)'
           if n_vbody != n_fbody else
           '2 phep dem khop nhau' + (f' — mesh co {n_vbody} body roi (islands)' if n_vbody > 1 else ' — mesh 1 body')))
    # --- M14: mesh.scale (quy uoc, INFO) ---
    diag = float(np.linalg.norm(Pw.max(axis=0) - Pw.min(axis=0)))
    R.add('GEN_TM_mesh_scale', 'G', 'Nguong tuong doi theo ti le (mesh.scale = duong cheo AABB)',
          'INFO', f'scale {diag:.3f} m',
          f'duong cheo AABB {diag:.3f} m (nhan vat chuan ~1,8 m) — nguong tuyet doi trimesh gia dinh met; doi don vi thi nhan nguong voi scale/1,8')


def check_ext4(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chay toan bo nhom ext4 (dot 1a: animationsight + VRM + assimp + trimesh)."""
    check_animationsight(glb, sm, rig, R, roles)
    check_vrm(glb, sm, rig, R, roles)
    check_assimp(glb, sm, rig, R, roles)
    check_trimesh(glb, sm, rig, R, roles)
