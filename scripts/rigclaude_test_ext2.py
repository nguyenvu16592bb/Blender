"""Bộ test mở rộng đợt 2 (ext2) của Claude Pro — 7 nhóm S2/G2/U2/R2/A2/P2/C2
(~45 loại kiểm tra) + prop-clearance + các sửa phép đo báo sai.

NỘI DUNG (theo link share, đợt nâng cấp ~20:00 ngày 02/12):
- S2 định dạng file: chunk GLB, file ngoài, object không dùng, index 32-bit thừa.
- G2 hình học: mảnh rác bay xa thân, z-fighting, đỉnh gai nhọn.
- U2 texture: viền đảo UV, normal map hợp lệ, độ sáng màu nền.
- R2 rig: gối/khuỷu gập sẵn đúng chiều, weight đối xứng, tổng weight/đỉnh.
- A2 animation: khớp bị xẹp, tư thế cực đoan ngoài ROM, Idle trôi gốc.
- P2 hiệu năng: dung lượng sau nén (gzip thật), bộ nhớ GPU, bộ nhớ animation.
- C2 nền tảng: VRChat/Roblox (20.000 tris/mesh + 4 xương/đỉnh — CHƯA XÁC MINH,
  chỉ chấm INFO), Unity Humanoid, prop-clearance (vật gắn xương không cắm đất,
  không đâm xuyên thân).
- Các sửa phép đo báo sai (áp dụng vào code đo của mình, KHÔNG hạ ngưỡng):
  đo tự cắt bỏ qua cặp kề qua seam UV (rigclaude.py _mesh_selfx + tham số Fw);
  đo rung chuẩn hoá theo bước key (rc.key_dt_median / rc.jitter_key_factor);
  ngưỡng chạm đất thống nhất 10/25 mm (TH_L ankle_sink); ACMR tính theo số đỉnh
  (phía JS, PTCore); lệch tâm khớp chỉ đo ở khuỷu và gối (phía JS, R.joint_offcenter);
  căn lại khớp: mỗi khớp chỉ dời một đoạn nhỏ so với độ dài xương, bỏ qua khớp
  nằm quá sát xương cha (từng dời khuỷu 10,6 cm trên chibi làm tay gập 84° —
  xem docs, KHÔNG có code căn khớp trong rigclaude.py: lệnh recenter chỉ đưa
  gốc về y=0 + giữa 2 chân).

CÁCH TỔ CHỨC: như ext.py — rigclaude_test.py import (guard) + gọi check_ext2()
trong run(), điểm tổng tính chung. Mỗi check có số đo thật + ngưỡng + chẩn đoán.
"""
import gzip
import math

import numpy as np

import rigclaude as rc

try:
    import rigclaude_test as T
except Exception:
    T = None

DIAG_RULES_EXT2 = [
    dict(prefix='GEN_S2_chunk_glb', rule='GEN_S2_chunk_glb',
         cause='Header/chunk GLB không nhất quán (độ dài khai báo khác độ dài file thật, chunk không căn 4 byte) — file có thể bị cắt/ghép sai.',
         fix='Export lại GLB, kiểm tra file không bị cắt khi tải lên.', priority='high'),
    dict(prefix='GEN_S2_external', rule='GEN_S2_external',
         cause='File tham chiếu dữ liệu ngoài (buffer/image URI) — mở offline hoặc trên engine khác sẽ thiếu dữ liệu.',
         fix='Nhúng toàn bộ buffer/image vào GLB (embed), không để URI ngoài.', priority='medium'),
    dict(prefix='GEN_S2_unused', rule='GEN_S2_unused',
         cause='Object không dùng (accessor/bufferView/node/material/texture) làm file nặng và rối. Node chỉ tính là "không dùng" khi không phải joint/skeleton của skin, không là con của node khác, không nằm trong scene.nodes và KHÔNG được kênh animation nào trỏ tới — xương cuối là joint và node được animation trỏ tới không tính là thừa.',
         fix='Xoá object không dùng khi export (gltfpack -cc, hoặc Blender "Remove unused").', priority='low'),
    dict(prefix='GEN_S2_index32', rule='GEN_S2_index32',
         cause='Index 32-bit thừa (mesh < 65.536 đỉnh vẫn dùng UNSIGNED_INT) — tốn gấp đôi bộ nhớ index.',
         fix='Export với index 16-bit khi mesh < 65.536 đỉnh.', priority='low'),
    dict(prefix='GEN_S2_node_count', rule='GEN_S2_node_count',
         cause='Quá nhiều node trong cây scene — chunk JSON lớn, tải và duyệt cây chậm.',
         fix='Gộp node rỗng/lá, giảm số node không cần thiết.', priority='low'),
    dict(prefix='GEN_S2_glb_invalid_magic', rule='GEN_S2_glb_invalid_magic',
         cause='Magic GLB ≠ "glTF" (Khronos GLB_INVALID_MAGIC) — file không phải GLB, validator dừng ngay.',
         fix='Xuất lại file GLB đúng định dạng.', priority='high'),
    dict(prefix='GEN_S2_glb_invalid_version', rule='GEN_S2_glb_invalid_version',
         cause='Version GLB ≠ 2 (Khronos GLB_INVALID_VERSION) — chỉ glTF 2.0 được hỗ trợ.',
         fix='Xuất lại file ở glTF 2.0.', priority='high'),
    dict(prefix='GEN_S2_glb_length_too_small', rule='GEN_S2_glb_length_too_small',
         cause='Độ dài GLB khai báo ≤ 12 byte (Khronos GLB_LENGTH_TOO_SMALL) — file rỗng hoặc header hỏng.',
         fix='Xuất lại file; kiểm tra file không bị cắt khi tải.', priority='high'),
    dict(prefix='GEN_S2_glb_unexpected_end_of_header', rule='GEN_S2_glb_unexpected_end_of_header',
         cause='File < 12 byte, không đủ header GLB (Khronos GLB_UNEXPECTED_END_OF_HEADER) — file bị cắt.',
         fix='Tải/xuất lại file đầy đủ.', priority='high'),
    dict(prefix='GEN_S2_glb_unexpected_end_of_chunk_header', rule='GEN_S2_glb_unexpected_end_of_chunk_header',
         cause='Hết file giữa header chunk (Khronos GLB_UNEXPECTED_END_OF_CHUNK_HEADER) — chunk bị cắt ngang.',
         fix='Tải/xuất lại file đầy đủ.', priority='high'),
    dict(prefix='GEN_S2_glb_unexpected_end_of_chunk_data', rule='GEN_S2_glb_unexpected_end_of_chunk_data',
         cause='Hết file giữa dữ liệu chunk (Khronos GLB_UNEXPECTED_END_OF_CHUNK_DATA) — chunk JSON/BIN bị cắt ngang.',
         fix='Tải/xuất lại file đầy đủ.', priority='high'),
    dict(prefix='GEN_S2_glb_chunk_length_unaligned', rule='GEN_S2_glb_chunk_length_unaligned',
         cause='Chunk dài không chia hết cho 4 (Khronos GLB_CHUNK_LENGTH_UNALIGNED) — chunk phải căn 4 byte theo spec.',
         fix='Xuất lại GLB bằng exporter chuẩn (tự căn 4 byte).', priority='high'),
    dict(prefix='GEN_S2_glb_chunk_too_big', rule='GEN_S2_glb_chunk_too_big',
         cause='Chunk vượt độ dài GLB khai báo (Khronos GLB_CHUNK_TOO_BIG) — độ dài chunk sai, file hỏng.',
         fix='Xuất lại file; kiểm tra độ dài chunk trong header.', priority='high'),
    dict(prefix='GEN_S2_glb_unexpected_first_chunk', rule='GEN_S2_glb_unexpected_first_chunk',
         cause='Chunk đầu tiên không phải JSON (Khronos GLB_UNEXPECTED_FIRST_CHUNK) — GLB phải mở đầu bằng chunk JSON.',
         fix='Xuất lại GLB đúng thứ tự chunk (JSON trước, BIN sau).', priority='high'),
    dict(prefix='GEN_S2_glb_unexpected_bin_chunk', rule='GEN_S2_glb_unexpected_bin_chunk',
         cause='Chunk BIN không phải chunk thứ 2 (Khronos GLB_UNEXPECTED_BIN_CHUNK) — BIN phải đứng ngay sau JSON.',
         fix='Xuất lại GLB đúng thứ tự chunk.', priority='high'),
    dict(prefix='GEN_S2_glb_duplicate_chunk', rule='GEN_S2_glb_duplicate_chunk',
         cause='Chunk JSON/BIN xuất hiện 2 lần (Khronos GLB_DUPLICATE_CHUNK) — mỗi loại chunk chỉ được 1 lần.',
         fix='Xuất lại GLB, bỏ chunk trùng.', priority='high'),
    dict(prefix='GEN_S2_glb_empty_chunk', rule='GEN_S2_glb_empty_chunk',
         cause='Chunk JSON dài 0 byte (Khronos GLB_EMPTY_CHUNK) — chunk JSON rỗng, không có dữ liệu scene.',
         fix='Xuất lại file với chunk JSON có dữ liệu.', priority='high'),
    dict(prefix='GEN_S2_glb_empty_bin_chunk', rule='GEN_S2_glb_empty_bin_chunk',
         cause='Chunk BIN dài 0 byte (Khronos GLB_EMPTY_BIN_CHUNK) — chunk BIN rỗng nên bỏ đi (mức validator là Information).',
         fix='Không bắt buộc; bỏ chunk BIN rỗng khi xuất lại.', priority='low'),
    dict(prefix='GEN_S2_glb_unknown_chunk_type', rule='GEN_S2_glb_unknown_chunk_type',
         cause='Kiểu chunk lạ, không phải JSON/BIN (Khronos GLB_UNKNOWN_CHUNK_TYPE) — chunk không rõ, engine bỏ qua.',
         fix='Xuất lại GLB chỉ với chunk JSON + BIN.', priority='medium'),
    dict(prefix='GEN_S2_glb_extra_data', rule='GEN_S2_glb_extra_data',
         cause='Dữ liệu thừa sau độ dài GLB khai báo (Khronos GLB_EXTRA_DATA) — file có bytes thừa ở cuối.',
         fix='Cắt bỏ bytes thừa ở cuối file hoặc xuất lại.', priority='medium'),
    dict(prefix='GEN_S2_glb_length_mismatch', rule='GEN_S2_glb_length_mismatch',
         cause='Đã đọc ≠ độ dài GLB khai báo (Khronos GLB_LENGTH_MISMATCH) — tổng độ dài chunk không khớp header.',
         fix='Xuất lại file; kiểm tra độ dài khai báo trong header.', priority='high'),
    dict(prefix='GEN_G2_debris', rule='GEN_G2_debris',
         cause='Mảnh rác bay xa thân (mảnh mesh rời có tâm xa thân > 30% chiều cao) — thường là đỉnh lạc hoặc mảnh export thừa.',
         fix='Xoá mảnh rác trong Blender, kiểm tra lại export.', priority='medium'),
    dict(prefix='GEN_G2_zfight', rule='GEN_G2_zfight',
         cause='Cặp tam giác gần như trùng nhau (cùng tâm, cùng pháp tuyến) — z-fighting: bề mặt nhấp nháy khi render.',
         fix='Xoá tam giác trùng, tách 2 bề mặt ra một khoảng nhỏ (> 1 mm).', priority='medium'),
    dict(prefix='GEN_G2_spike', rule='GEN_G2_spike',
         cause='Đỉnh gai nhọn (xa tâm vòng 1-ring > 5× cạnh trung vị) — đỉnh lạc làm mesh có gai.',
         fix='Xoá hoặc kéo đỉnh gai về mặt mesh.', priority='medium'),
    dict(prefix='GEN_U2_uv_border', rule='GEN_U2_uv_border',
         cause='Đảo UV chạm viền texture [0,1] — dễ bị lem màu (bleeding) khi mip-map/nén texture.',
         fix='Co đảo UV vào trong 1–2 texel khỏi viền, hoặc thêm padding.', priority='medium'),
    dict(prefix='GEN_U2_normal_map', rule='GEN_U2_normal_map',
         cause='Material có normal map nhưng mesh không có TANGENT — normal map không hiển thị đúng.',
         fix='Export kèm TANGENT, hoặc bỏ normal map.', priority='medium'),
    dict(prefix='GEN_U2_bg_brightness', rule='GEN_U2_bg_brightness',
         cause='Texture nền quá tối (< 0,15) hoặc quá sáng (> 0,9) — nhân vật chìm vào nền hoặc bị cháy sáng.',
         fix='Chỉnh độ sáng texture nền về khoảng 0,3–0,7.', priority='low'),
    dict(prefix='GEN_U2_tex_size', rule='GEN_U2_tex_size',
         cause='Texture quá lớn (> 2048 px) — tốn bộ nhớ GPU và thời gian tải.',
         fix='Downscale texture về 1024/512 (rigclaude.py optimize --tex 512).', priority='medium'),
    dict(prefix='GEN_R2_knee_rest', rule='GEN_R2_knee_rest',
         cause='Gối gập sẵn sai chiều (gập ngược) hoặc gập quá nhiều ở tư thế nghỉ — rig gốc đã sai từ đầu.',
         fix='Chỉnh lại tư thế nghỉ: gối thẳng hoặc gập nhẹ đúng chiều (0–25°).', priority='high'),
    dict(prefix='GEN_R2_elbow_rest', rule='GEN_R2_elbow_rest',
         cause='Khuỷu gập sẵn sai chiều (gập ngược) hoặc gập quá nhiều ở tư thế nghỉ.',
         fix='Chỉnh lại tư thế nghỉ: khuỷu gập nhẹ đúng chiều (0–45°).', priority='high'),
    dict(prefix='GEN_R2_weight_sym', rule='GEN_R2_weight_sym',
         cause='Weight 2 bên trái/phải không đối xứng — cử động 1 bên khác bên kia.',
         fix='Mirror weight từ bên này sang bên kia (Blender Weight Paint → Mirror), kiểm tra lại vùng giữa thân.', priority='medium'),
    dict(prefix='GEN_R2_weight_sum', rule='GEN_R2_weight_sum',
         cause='Tổng weight mỗi đỉnh khác 1 (thiếu hoặc thừa weight) — mesh co/giãn sai khi xương cử động.',
         fix='Normalize weight (Blender: Normalize All), kiểm tra đỉnh có tổng weight ≈ 0.', priority='medium'),
    dict(prefix='GEN_R2_twist_bones', rule='GEN_R2_twist_bones',
         cause='Không có xương twist ở cẳng tay/cẳng chân — xoay tay/chân bị vặn mesh.',
         fix='Thêm xương twist (forearm_twist/shin_twist) nếu rig cần xoay nhiều.', priority='low'),
    dict(prefix='GEN_A2_collapse', rule='GEN_A2_collapse',
         cause='Khớp bị xẹp trong clip — xương co ngắn hơn 10–30% so với lúc nghỉ (thường do scale key sai hoặc retarget lỗi).',
         fix='Kiểm tra key scale của xương, bake lại clip, xoá key scale thừa.', priority='high'),
    dict(prefix='GEN_A2_pose_extreme', rule='GEN_A2_pose_extreme',
         cause='Tư thế vượt quá giới hạn xoay của khớp người thật (vai > 180°, hông > 140°) — pose không thể thực hiện.',
         fix='Giảm góc xoay về trong ROM người thật, kiểm tra lại retarget.', priority='medium'),
    dict(prefix='GEN_A2_idle_drift', rule='GEN_A2_idle_drift',
         cause='Clip Idle bị trôi gốc (Hips dịch chuyển ngang) — Idle phải đứng yên tại chỗ.',
         fix='Khoá root motion của clip Idle, hoặc bake lại với Hips cố định.', priority='medium'),
    dict(prefix='GEN_P2_gzip_size', rule='GEN_P2_gzip_size',
         cause='Dung lượng sau nén gzip vẫn lớn — file nặng khi tải qua mạng.',
         fix='Chạy rigclaude.py optimize (quantize + giảm keyframe + nén texture) để giảm dung lượng.', priority='medium'),
    dict(prefix='GEN_P2_gpu_mem', rule='GEN_P2_gpu_mem',
         cause='Bộ nhớ GPU ước tính quá lớn (đỉnh + index + texture) — máy yếu/điện thoại có thể hết bộ nhớ.',
         fix='Giảm đỉnh (decimate), downscale texture, gộp mesh.', priority='medium'),
    dict(prefix='GEN_P2_anim_mem', rule='GEN_P2_anim_mem',
         cause='Bộ nhớ animation lớn — nhiều clip/keyframe chiếm RAM.',
         fix='Giảm keyframe (optimize), bỏ clip không dùng (--drop-clip).', priority='low'),
    dict(prefix='GEN_C2_vrchat_tris', rule='GEN_C2_vrchat_tris',
         cause='Mesh vượt 20.000 tam giác — CHƯA XÁC MINH (số do Claude Pro đưa, chưa tra lại): nếu đúng thì không đạt chuẩn VRChat/Roblox.',
         fix='Decimate mesh về dưới 20.000 tris nếu cần lên VRChat/Roblox. (Số này CHƯA XÁC MINH — chỉ tham khảo.)', priority='low'),
    dict(prefix='GEN_C2_vrchat_bones', rule='GEN_C2_vrchat_bones',
         cause='Đỉnh chịu hơn 4 xương — CHƯA XÁC MINH (số do Claude Pro đưa, chưa tra lại): nếu đúng thì không đạt chuẩn VRChat/Roblox.',
         fix='Giới hạn tối đa 4 xương/đỉnh (rigclaude.py fix_weights). (Số này CHƯA XÁC MINH — chỉ tham khảo.)', priority='low'),
    dict(prefix='GEN_C2_unity_humanoid', rule='GEN_C2_unity_humanoid',
         cause='Thiếu xương bắt buộc theo chuẩn Unity Humanoid (Hips/Spine/Head/UpperArm/LowerArm/Hand/UpperLeg/LowerLeg/Foot) — không map được Humanoid Avatar trong Unity. Tên Mixamo được map sang tên Unity (Arm→UpperArm, ForeArm→LowerArm, UpLeg→UpperLeg, Leg→LowerLeg).',
         fix='Đặt tên xương theo chuẩn Unity Humanoid hoặc map tên Mixamo sang Unity khi import.', priority='medium'),
    dict(prefix='GEN_C2_prop_ground', rule='GEN_C2_prop_ground',
         cause='Vật gắn xương (kiếm/vũ khí) cắm xuống đất ở tư thế nghỉ — prop-clearance FAIL.',
         fix='Nâng vị trí gắn prop, hoặc xoay prop cho đáy cao hơn mặt đất.', priority='medium'),
    dict(prefix='GEN_C2_prop_body', rule='GEN_C2_prop_body',
         cause='Vật gắn xương đâm xuyên thân ở tư thế nghỉ — prop-clearance FAIL.',
         fix='Dời vị trí gắn prop ra khỏi thân, hoặc xoay prop tránh thân.', priority='medium'),
    dict(prefix='GEN_C2_platform_bones', rule='GEN_C2_platform_bones',
         cause='Số xương dưới tối thiểu nền tảng (axis-foundry: Unity/Unreal ≥ 15, Godot ≥ 17, Roblox ≥ 6) hoặc retarget mapping thiếu xương humanoid bắt buộc (20 xương chuẩn AXIS; Roblox 6) — import/retarget sang nền tảng đó sẽ lỗi hoặc mất khớp.',
         fix='Bổ sung đủ xương humanoid bắt buộc (Hips/Spine/Chest/Neck/Head/tay/chân 2 bên) rồi xuất lại; kiểm mapping tên xương sang chuẩn nền tảng.', priority='high'),
]



def _glb_container_issues(glb, R):
    """16 mã GLB container (Khronos GlbError, glb_reader.dart) — đọc raw bytes
    và duyệt từng chunk. Mức độ đúng errors.dart: mặc định Error; Information
    chỉ GLB_EMPTY_BIN_CHUNK; Warning chỉ GLB_UNKNOWN_CHUNK_TYPE + GLB_EXTRA_DATA.
    Lưu ý: validator DỪNG ở INVALID_MAGIC / INVALID_VERSION / LENGTH_TOO_SMALL /
    UNEXPECTED_END_OF_HEADER — luật này vẫn đo tiếp các mã còn lại để báo đủ,
    ghi rõ trong detail khi gặp mã làm validator dừng."""
    import struct
    try:
        raw = open(glb.path, 'rb').read()
    except Exception as e:
        for rid, nm in [('GEN_S2_glb_invalid_magic', 'magic GLB'), ('GEN_S2_glb_invalid_version', 'version GLB'),
                        ('GEN_S2_glb_length_too_small', 'độ dài khai báo'), ('GEN_S2_glb_unexpected_end_of_header', 'header GLB'),
                        ('GEN_S2_glb_unexpected_end_of_chunk_header', 'header chunk'), ('GEN_S2_glb_unexpected_end_of_chunk_data', 'dữ liệu chunk'),
                        ('GEN_S2_glb_chunk_length_unaligned', 'căn 4 byte của chunk'), ('GEN_S2_glb_chunk_too_big', 'chunk vượt độ dài khai báo'),
                        ('GEN_S2_glb_unexpected_first_chunk', 'chunk đầu tiên'), ('GEN_S2_glb_unexpected_bin_chunk', 'vị trí chunk BIN'),
                        ('GEN_S2_glb_duplicate_chunk', 'chunk trùng'), ('GEN_S2_glb_empty_chunk', 'chunk JSON rỗng'),
                        ('GEN_S2_glb_empty_bin_chunk', 'chunk BIN rỗng'), ('GEN_S2_glb_unknown_chunk_type', 'kiểu chunk lạ'),
                        ('GEN_S2_glb_extra_data', 'dữ liệu thừa'), ('GEN_S2_glb_length_mismatch', 'độ dài đã đọc vs khai báo')]:
            R.add(rid, 'S2', f'Kiểm container GLB: {nm} (Khronos)', 'INFO', 'không đo được', str(e)[:120])
        return
    n = len(raw)
    c = {'magic': 0, 'version': 0, 'small': 0, 'eoh': 0, 'eoch': 0, 'eocd': 0,
         'unalign': 0, 'toobig': 0, 'first': 0, 'binpos': 0, 'dup': 0,
         'empty': 0, 'emptybin': 0, 'unknown': 0, 'extra': 0, 'mismatch': 0}
    ex = {}
    if n < 12:
        c['eoh'] = 1; ex['eoh'] = f'file chỉ {n} byte (< 12 byte header)'
        total = None
    else:
        magic, ver, total = struct.unpack('<4sII', raw[:12])
        if magic != b'glTF':
            c['magic'] = 1; ex['magic'] = f'magic {magic!r} ≠ b"glTF" (validator dừng ở đây)'
        if ver != 2:
            c['version'] = 1; ex['version'] = f'version {ver} ≠ 2 (validator dừng ở đây)'
        if total <= 12:
            c['small'] = 1; ex['small'] = f'độ dài khai báo {total} ≤ 12 (validator dừng ở đây)'
    if total is not None and total > 12 and not c['magic'] and not c['version']:
        off = 12; seen = set(); idx = 0
        while off + 8 <= n and off + 8 <= total:
            clen, ctype = struct.unpack('<I4s', raw[off:off + 8])
            if clen % 4 != 0:
                c['unalign'] += 1
                if 'unalign' not in ex:
                    ex['unalign'] = f'chunk #{idx} ({ctype!r}) dài {clen} byte, không chia hết cho 4'
            if off + 8 + clen > total:
                c['toobig'] += 1
                if 'toobig' not in ex:
                    ex['toobig'] = f'chunk #{idx} ({ctype!r}) dài {clen} byte vượt độ dài khai báo {total}'
                break
            if off + 8 + clen > n:
                c['eocd'] += 1
                if 'eocd' not in ex:
                    ex['eocd'] = f'chunk #{idx} ({ctype!r}) dài {clen} byte nhưng file hết ở {n} byte'
                break
            if idx == 0 and ctype != b'JSON':
                c['first'] += 1
                ex['first'] = f'chunk đầu tiên là {ctype!r}, phải là JSON'
            if ctype == b'BIN\x00' and idx != 1:
                c['binpos'] += 1
                if 'binpos' not in ex:
                    ex['binpos'] = f'chunk BIN ở vị trí #{idx}, phải là chunk thứ 2'
            if ctype in seen:
                c['dup'] += 1
                if 'dup' not in ex:
                    ex['dup'] = f'chunk {ctype!r} xuất hiện 2 lần'
            if ctype not in (b'JSON', b'BIN\x00'):
                c['unknown'] += 1
                if 'unknown' not in ex:
                    ex['unknown'] = f'chunk #{idx} kiểu lạ {ctype!r}'
            if ctype == b'JSON' and clen == 0:
                c['empty'] += 1
                if 'empty' not in ex:
                    ex['empty'] = 'chunk JSON dài 0 byte'
            if ctype == b'BIN\x00' and clen == 0:
                c['emptybin'] += 1
                if 'emptybin' not in ex:
                    ex['emptybin'] = 'chunk BIN dài 0 byte (nên bỏ đi)'
            seen.add(ctype)
            off += 8 + clen; idx += 1
        if off + 8 > n and off < min(n, total):
            c['eoch'] += 1
            ex['eoch'] = f'còn {min(n, total) - off} byte ở cuối file, không đủ 8 byte header chunk'
        if off != total:
            c['mismatch'] += 1
            ex['mismatch'] = f'đã đọc {off} byte, khai báo {total} byte'
        if n > total:
            c['extra'] += 1
            ex['extra'] = f'file thật {n} byte, khai báo {total} byte → thừa {n - total} byte'
    def _add(rid, key, name, status_fn, ok_detail):
        v = c[key]
        st = status_fn(v)
        R.add(rid, 'S2', name, st, f'{v} lỗi' if v else '0 lỗi',
              (ex.get(key, '') if v else ok_detail))
    _add('GEN_S2_glb_invalid_magic', 'magic', 'Magic GLB ≠ "glTF" (Khronos GLB_INVALID_MAGIC)',
         lambda v: 'FAIL' if v else 'PASS', 'magic đúng "glTF"')
    _add('GEN_S2_glb_invalid_version', 'version', 'Version GLB ≠ 2 (Khronos GLB_INVALID_VERSION)',
         lambda v: 'FAIL' if v else 'PASS', 'version = 2')
    _add('GEN_S2_glb_length_too_small', 'small', 'Độ dài GLB khai báo ≤ 12 (Khronos GLB_LENGTH_TOO_SMALL)',
         lambda v: 'FAIL' if v else 'PASS', 'độ dài khai báo > 12')
    _add('GEN_S2_glb_unexpected_end_of_header', 'eoh', 'File < 12 byte, không đủ header (Khronos GLB_UNEXPECTED_END_OF_HEADER)',
         lambda v: 'FAIL' if v else 'PASS', 'file đủ 12 byte header')
    _add('GEN_S2_glb_unexpected_end_of_chunk_header', 'eoch', 'Hết file giữa header chunk (Khronos GLB_UNEXPECTED_END_OF_CHUNK_HEADER)',
         lambda v: 'FAIL' if v else 'PASS', 'mọi header chunk đều đủ 8 byte')
    _add('GEN_S2_glb_unexpected_end_of_chunk_data', 'eocd', 'Hết file giữa dữ liệu chunk (Khronos GLB_UNEXPECTED_END_OF_CHUNK_DATA)',
         lambda v: 'FAIL' if v else 'PASS', 'mọi chunk đều đủ dữ liệu')
    _add('GEN_S2_glb_chunk_length_unaligned', 'unalign', 'Chunk dài không chia hết cho 4 (Khronos GLB_CHUNK_LENGTH_UNALIGNED)',
         lambda v: 'FAIL' if v else 'PASS', 'mọi chunk đều căn 4 byte')
    _add('GEN_S2_glb_chunk_too_big', 'toobig', 'Chunk vượt độ dài GLB khai báo (Khronos GLB_CHUNK_TOO_BIG)',
         lambda v: 'FAIL' if v else 'PASS', 'mọi chunk đều nằm trong độ dài khai báo')
    _add('GEN_S2_glb_unexpected_first_chunk', 'first', 'Chunk đầu tiên không phải JSON (Khronos GLB_UNEXPECTED_FIRST_CHUNK)',
         lambda v: 'FAIL' if v else 'PASS', 'chunk đầu tiên là JSON')
    _add('GEN_S2_glb_unexpected_bin_chunk', 'binpos', 'Chunk BIN không phải chunk thứ 2 (Khronos GLB_UNEXPECTED_BIN_CHUNK)',
         lambda v: 'FAIL' if v else 'PASS', 'chunk BIN là chunk thứ 2 (nếu có)')
    _add('GEN_S2_glb_duplicate_chunk', 'dup', 'Chunk JSON/BIN trùng (Khronos GLB_DUPLICATE_CHUNK)',
         lambda v: 'FAIL' if v else 'PASS', 'không có chunk trùng')
    _add('GEN_S2_glb_empty_chunk', 'empty', 'Chunk JSON dài 0 byte (Khronos GLB_EMPTY_CHUNK)',
         lambda v: 'FAIL' if v else 'PASS', 'chunk JSON có dữ liệu')
    _add('GEN_S2_glb_empty_bin_chunk', 'emptybin', 'Chunk BIN dài 0 byte (Khronos GLB_EMPTY_BIN_CHUNK)',
         lambda v: 'INFO' if v else 'PASS', 'không có chunk BIN rỗng (mức validator là Information)')
    _add('GEN_S2_glb_unknown_chunk_type', 'unknown', 'Kiểu chunk lạ, không phải JSON/BIN (Khronos GLB_UNKNOWN_CHUNK_TYPE)',
         lambda v: 'WARN' if v else 'PASS', 'mọi chunk đều là JSON hoặc BIN')
    _add('GEN_S2_glb_extra_data', 'extra', 'Dữ liệu thừa sau độ dài khai báo (Khronos GLB_EXTRA_DATA)',
         lambda v: 'WARN' if v else 'PASS', 'file dài đúng bằng độ dài khai báo')
    _add('GEN_S2_glb_length_mismatch', 'mismatch', 'Đã đọc ≠ độ dài khai báo (Khronos GLB_LENGTH_MISMATCH)',
         lambda v: 'FAIL' if v else 'PASS', 'đã đọc đúng bằng độ dài khai báo')


def check_struct2_ext(glb, sm, rig, R, roles):
    import struct
    g = glb.g
    try:
        raw = open(glb.path, 'rb').read()
        magic = raw[:4]; ver, total = struct.unpack('<II', raw[4:12])
        jlen = struct.unpack('<I', raw[12:16])[0]
        ok = (magic == b'glTF' and ver == 2 and total == len(raw) and jlen % 4 == 0)
        R.add('GEN_S2_chunk_glb', 'S2', 'Header/chunk GLB nhất quán', 'PASS' if ok else 'FAIL',
              f'ver {ver}, khai {total} B / thật {len(raw)} B',
              'Độ dài khai báo khác file thật hoặc chunk không căn 4 byte → file bị cắt/ghép sai')
    except Exception as e:
        R.add('GEN_S2_chunk_glb', 'S2', 'Header/chunk GLB nhất quán', 'INFO', 'không đo được', str(e)[:120])
    # URI ngoài
    ext = 0
    for b in g.get('buffers', []):
        if 'uri' in b:
            ext += 1
    for im in g.get('images', []):
        if 'uri' in im:
            ext += 1
    R.add('GEN_S2_external', 'S2', 'Buffer/image tham chiếu ngoài file', 'PASS' if ext == 0 else 'WARN',
          f'{ext} URI ngoài', 'Mở offline/engine khác sẽ thiếu dữ liệu')
    # object không dùng
    used_acc = set(); used_bv = set(); used_node = set(); used_mat = set(); used_tex = set()
    for m in g.get('meshes', []):
        for p in m.get('primitives', []):
            for ai in p.get('attributes', {}).values():
                used_acc.add(ai)
            if 'indices' in p:
                used_acc.add(p['indices'])
            if 'material' in p:
                used_mat.add(p['material'])
    for sk in g.get('skins', []):
        for j in sk.get('joints', []):
            used_node.add(j)
        if sk.get('skeleton') is not None:
            used_node.add(sk['skeleton'])
        if 'inverseBindMatrices' in sk:
            used_acc.add(sk['inverseBindMatrices'])
    for an in g.get('animations', []):
        for smp in an.get('samplers', []):
            used_acc.add(smp['input']); used_acc.add(smp['output'])
        # node được kênh animation trỏ tới là "đang dùng" (cùng họ với
        # GEN_S1_node_empty: không được tính là thừa chỉ vì không có mesh/con)
        for ch in an.get('channels', []):
            nd = ch.get('target', {}).get('node')
            if nd is not None:
                used_node.add(nd)
    for nd in g.get('nodes', []):
        for c in nd.get('children', []):
            used_node.add(c)
    for m in g.get('materials', []):
        for v in m.values():
            if isinstance(v, dict) and 'index' in v:
                used_tex.add(v['index'])
    for sc in g.get('scenes', []):
        for n in sc.get('nodes', []):
            used_node.add(n)
    for acc in g.get('accessors', []):
        if 'bufferView' in acc:
            used_bv.add(acc['bufferView'])
    unused = (len(g.get('accessors', [])) - len(used_acc & set(range(len(g.get('accessors', []))))) +
              len(g.get('bufferViews', [])) - len(used_bv & set(range(len(g.get('bufferViews', []))))) +
              len(g.get('nodes', [])) - len(used_node & set(range(len(g.get('nodes', []))))) +
              len(g.get('materials', [])) - len(used_mat & set(range(len(g.get('materials', []))))) +
              len(g.get('textures', [])) - len(used_tex & set(range(len(g.get('textures', []))))))
    R.add('GEN_S2_unused', 'S2', 'Object không dùng (accessor/bufferView/node/material/texture)',
          'PASS' if unused == 0 else 'INFO', f'{unused} object', 'Xoá object thừa khi export')
    # index 32-bit thừa
    wasted = 0; tot_idx = 0
    for m in g.get('meshes', []):
        for p in m.get('primitives', []):
            if 'indices' not in p:
                continue
            ai = p['indices']; acc = g['accessors'][ai]
            nvert = len(glb.acc(p['attributes']['POSITION']).ravel()) // 3 if 'POSITION' in p['attributes'] else 0
            tot_idx += 1
            if acc.get('componentType') == 5125 and nvert <= 65535:
                wasted += 1
    R.add('GEN_S2_index32', 'S2', 'Primitive dùng index 32-bit thừa (mesh ≤ 65.535 đỉnh)',
          'PASS' if wasted == 0 else 'WARN', f'{wasted}/{tot_idx} primitive',
          'Index 32-bit tốn gấp đôi bộ nhớ index')
    R.add('GEN_S2_node_count', 'S2', 'Số node trong cây scene', 'PASS' if len(g.get('nodes', [])) <= 200 else 'INFO',
          f"{len(g.get('nodes', []))} node", 'Quá nhiều node làm chunk JSON lớn')
    # --- Khronos glTF-Validator: 16 mã GLB container (GlbError) ---
    _glb_container_issues(glb, R)


def check_geom2_ext(glb, sm, rig, R, roles):
    H = sm.height; P = sm.P; F = sm.F
    # mảnh rác: component hàn có tâm xa thân
    try:
        lab = sm.components(); ncomp = int(lab.max()) + 1
        Pw = sm.Pw
        sizes = np.bincount(lab)
        main = int(np.argmax(sizes))
        main_c = Pw[lab == main].mean(axis=0)
        main_min = Pw[lab == main].min(axis=0); main_max = Pw[lab == main].max(axis=0)
        debris_v = 0
        for c in range(ncomp):
            if c == main:
                continue
            cc = Pw[lab == c].mean(axis=0)
            # xa thân nếu tâm nằm ngoài bbox thân mở rộng 30%H
            out = np.any(cc < main_min - 0.3 * H) or np.any(cc > main_max + 0.3 * H)
            if out:
                debris_v += int(sizes[c])
        frac = debris_v / max(sm.nW, 1)
        R.grade('GEN_G2_debris', 'G2', 'Đỉnh thuộc mảnh rác bay xa thân', frac,
                0.005, 0.05, '{:.1%}', detail='Mảnh rời có tâm xa thân > 30% chiều cao')
    except Exception as e:
        R.add('GEN_G2_debris', 'G2', 'Đỉnh thuộc mảnh rác bay xa thân', 'INFO', 'không đo được', str(e)[:120])
    # z-fighting: cặp tam giác cùng tâm (≤1 mm) + cùng pháp tuyến (dot > 0,99)
    try:
        a = P[F[:, 1]] - P[F[:, 0]]; b = P[F[:, 2]] - P[F[:, 0]]
        cr = np.cross(a, b)
        fn = cr / (np.linalg.norm(cr, axis=1, keepdims=True) + 1e-20)
        cen = (P[F[:, 0]] + P[F[:, 1]] + P[F[:, 2]]) / 3
        tree = None
        cen = (P[F[:, 0]] + P[F[:, 1]] + P[F[:, 2]]) / 3
        d, idx = rc.knn(cen, cen, 2)  # k=2: cột 0 là chính nó, cột 1 là tam giác gần nhất
        d = d[:, 1]; idx = idx[:, 1]
        zf = 0
        for i in range(len(cen)):
            j = int(idx[i])
            if j > i and d[i] <= 0.001 and float(fn[i] @ fn[j]) > 0.99:
                zf += 1
        _st = T._prof_status('zfight', 'WARN', zf > 0)
        R.add('GEN_G2_zfight', 'G2', 'Cặp tam giác z-fighting (cùng tâm ≤1 mm, cùng pháp tuyến)',
              _st, f'{zf} cặp', 'Bề mặt trùng nhau gây nhấp nháy khi render (qa_check.py: z-fighting ERROR ở cả 4 profile)')
    except Exception as e:
        R.add('GEN_G2_zfight', 'G2', 'Cặp tam giác z-fighting', 'INFO', 'không đo được', str(e)[:120])
    # đỉnh gai nhọn: xa tâm vòng 1-ring > 5× cạnh trung vị
    try:
        from collections import defaultdict
        nbr = defaultdict(list)
        for tri in sm.Fw:
            for u, v in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                nbr[u].append(v); nbr[v].append(u)
        elen = np.linalg.norm(P[F[:, 1]] - P[F[:, 0]], axis=1)
        med = float(np.median(elen)) if len(elen) else 0.0
        spikes = 0
        Pw = sm.Pw
        for u, vs in nbr.items():
            if len(vs) < 3 or med <= 0:
                continue
            c = Pw[list(set(vs))].mean(axis=0)
            if float(np.linalg.norm(Pw[u] - c)) > 5 * med:
                spikes += 1
        R.add('GEN_G2_spike', 'G2', 'Đỉnh gai nhọn (xa tâm vòng 1-ring > 5× cạnh trung vị)',
              'PASS' if spikes == 0 else 'WARN', f'{spikes} đỉnh', 'Đỉnh lạc làm mesh có gai')
    except Exception as e:
        R.add('GEN_G2_spike', 'G2', 'Đỉnh gai nhọn', 'INFO', 'không đo được', str(e)[:120])


def check_uv2_ext(glb, sm, rig, R, roles):
    g = glb.g
    # viền đảo UV: tam giác có UV trong 1/512 của biên [0,1]
    border = 0; tot = 0
    max_tex = 0
    tri_off = 0
    for (mi, pi, off, n) in sm.prims:
        # FIX đa-primitive: 'indices' là khóa của primitive, KHÔNG phải của
        # attributes — 'indices' in at luôn False nên ntri rơi về n//3,
        # tri_off lệch, Fl âm → IndexError ở prim sau (như check_geometry).
        p = g['meshes'][mi]['primitives'][pi]
        at = p['attributes']
        if 'indices' in p:
            ntri = len(glb.acc(p['indices']).ravel()) // 3
        else:
            ntri = n // 3
        if 'TEXCOORD_0' in at:
            uv = glb.acc(at['TEXCOORD_0']).astype(float)
            Fp = sm.F[tri_off:tri_off + ntri]
            Fl = Fp - off
            u = uv[Fl]
            near = ((u < 1 / 512) | (u > 1 - 1 / 512)).any(axis=2).any(axis=1)
            border += int(near.sum()); tot += ntri
        tri_off += ntri
    frac = border / tot if tot else 0.0
    R.grade('GEN_U2_uv_border', 'U2', 'Tỉ lệ tam giác có UV chạm viền texture (lem màu)',
            frac, 0.10, 0.30, '{:.1%}', detail='Đảo UV chạm viền [0,1] dễ lem màu khi mip-map')
    # normal map cần TANGENT
    bad_nm = 0; n_nm = 0
    for m in g.get('meshes', []):
        for p in m.get('primitives', []):
            mat = g['materials'][p['material']] if 'material' in p and p['material'] < len(g.get('materials', [])) else None
            if mat and 'normalTexture' in mat:
                n_nm += 1
                if 'TANGENT' not in p.get('attributes', {}):
                    bad_nm += 1
    R.add('GEN_U2_normal_map', 'U2', 'Material có normal map nhưng mesh thiếu TANGENT',
          'PASS' if bad_nm == 0 else 'WARN', f'{bad_nm}/{n_nm} material',
          'Normal map không hiển thị đúng khi thiếu TANGENT')
    # độ sáng màu nền (PIL, guard cho Pyodide)
    try:
        from PIL import Image
        import io
        vals = []
        for im in g.get('images', []):
            if 'bufferView' not in im:
                continue
            bv = g['bufferViews'][im['bufferView']]
            b = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
            try:
                pim = Image.open(io.BytesIO(b)).convert('L').resize((64, 64))
                vals.append(float(np.array(pim).mean()) / 255)
            except Exception:
                continue
        if vals:
            mean_b = float(np.mean(vals))
            st = 'FAIL' if mean_b < 0.15 or mean_b > 0.9 else 'WARN' if mean_b < 0.25 or mean_b > 0.8 else 'PASS'
            R.add('GEN_U2_bg_brightness', 'U2', 'Độ sáng trung bình texture nền', st, f'{mean_b:.2f}',
                  'Quá tối (<0,15) hoặc quá sáng (>0,9) đều khó nhìn')
        else:
            R.add('GEN_U2_bg_brightness', 'U2', 'Độ sáng trung bình texture nền', 'INFO', 'không đọc được ảnh', '')
    except Exception:
        R.add('GEN_U2_bg_brightness', 'U2', 'Độ sáng trung bình texture nền', 'INFO', 'không có PIL', '')
    # kích thước texture lớn nhất
    try:
        mx = 0
        for im in g.get('images', []):
            if 'bufferView' in im:
                bv = g['bufferViews'][im['bufferView']]
                b = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
                W, Hh = rc.image_px_size(b)
                if W and Hh:
                    mx = max(mx, W, Hh)
        max_tex = mx
        R.grade('GEN_U2_tex_size', 'U2', 'Cạnh texture lớn nhất (px)', max_tex,
                2048, 4096, '{:.0f} px', detail='Texture > 2048 px tốn bộ nhớ GPU')
    except Exception as e:
        R.add('GEN_U2_tex_size', 'U2', 'Cạnh texture lớn nhất (px)', 'INFO', 'không đo được', str(e)[:120])


def check_rig2_ext(glb, sm, rig, R, roles, seg):
    # gối/khuỷu gập sẵn ở tư thế nghỉ (đúng chiều, không gập ngược)
    try:
        if T is not None:
            W0 = T.joint_world(rig, {})
            hinges = T._hinge_info(rig, roles, W0, seg)
            knee = [th for (u, l, e, nm, kind, ax, th, ph) in hinges if kind == 'gối']
            elb = [th for (u, l, e, nm, kind, ax, th, ph) in hinges if kind == 'khuỷu']
            if knee:
                worst = min(knee)  # âm = gập ngược (dùng ngưỡng −0,5° để −0,0° do nhiễu số không bị WARN giả)
                st = 'FAIL' if worst < -5 or max(knee) > 25 else 'WARN' if worst < -0.5 or max(knee) > 15 else 'PASS'
                R.add('GEN_R2_knee_rest', 'R2', 'Góc gối gập sẵn ở tư thế nghỉ', st,
                      f'{min(knee):.1f}°…{max(knee):.1f}°', 'Gối phải thẳng hoặc gập nhẹ đúng chiều (0–25°), không gập ngược')
            else:
                R.add('GEN_R2_knee_rest', 'R2', 'Góc gối gập sẵn ở tư thế nghỉ', 'INFO', 'không có gối', '')
            if elb:
                worst = min(elb)
                st = 'FAIL' if worst < -5 or max(elb) > 45 else 'WARN' if worst < -0.5 or max(elb) > 30 else 'PASS'
                R.add('GEN_R2_elbow_rest', 'R2', 'Góc khuỷu gập sẵn ở tư thế nghỉ', st,
                      f'{min(elb):.1f}°…{max(elb):.1f}°', 'Khuỷu gập nhẹ đúng chiều (0–45°), không gập ngược')
            else:
                R.add('GEN_R2_elbow_rest', 'R2', 'Góc khuỷu gập sẵn ở tư thế nghỉ', 'INFO', 'không có khuỷu', '')
        else:
            R.add('GEN_R2_knee_rest', 'R2', 'Góc gối gập sẵn ở tư thế nghỉ', 'INFO', 'không có rigclaude_test', '')
            R.add('GEN_R2_elbow_rest', 'R2', 'Góc khuỷu gập sẵn ở tư thế nghỉ', 'INFO', 'không có rigclaude_test', '')
    except Exception as e:
        R.add('GEN_R2_knee_rest', 'R2', 'Góc gối gập sẵn ở tư thế nghỉ', 'INFO', 'không đo được', str(e)[:120])
        R.add('GEN_R2_elbow_rest', 'R2', 'Góc khuỷu gập sẵn ở tư thế nghỉ', 'INFO', 'không đo được', str(e)[:120])
    # weight đối xứng L/R (mirror qua mặt phẳng giữa). QUAN TRỌNG: vector weight
    # của 2 đỉnh đối xứng nằm ở tọa độ xương KHÁC NHAU (xương trái vs xương phải)
    # nên phải hoán vị xương L/R của đỉnh mirror trước khi so cosine.
    try:
        W = sm.dense(len(rig.joints))
        P = sm.P; H = sm.height
        mid = float(np.median(P[:, 0]))
        # map xương đối xứng theo tên (Left<->Right, _L<->_R, .L<->.R)
        def mirror_bone(nm):
            n = nm.lower()
            if 'left' in n:
                return nm.lower().replace('left', 'right')
            if 'right' in n:
                return nm.lower().replace('right', 'left')
            if '_l' in n:
                return n.replace('_l', '_r')
            if '_r' in n:
                return n.replace('_r', '_l')
            if '.l' in n:
                return n.replace('.l', '.r')
            if '.r' in n:
                return n.replace('.r', '.l')
            return None
        norm = {rc._norm_bone(nm): i for i, nm in enumerate(rig.names)}
        perm = np.arange(len(rig.names))
        for i, nm in enumerate(rig.names):
            m = mirror_bone(nm)
            if m is not None and rc._norm_bone(m) in norm:
                perm[i] = norm[rc._norm_bone(m)]
        Pm = P.copy(); Pm[:, 0] = 2 * mid - Pm[:, 0]
        d, idx = rc.knn(P, Pm, 1)
        d = d.ravel(); idx = idx.ravel()
        ok = d < 0.01 * H
        if ok.sum() > 100:
            a = W[ok]
            b = W[idx[ok]][:, perm]  # hoán vị xương L/R của đỉnh mirror
            num = np.einsum('ij,ij->i', a, b)
            den = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-12
            sim = float((num / den).mean())
            R.grade('GEN_R2_weight_sym', 'R2', 'Độ tương đồng weight L/R (cosine, trung bình)', sim,
                    0.90, 0.70, '{:.2f}', higher_bad=False,
                    detail=f'{int(ok.sum())} cặp đỉnh đối xứng (mirror ≤ 1%H) — weight 2 bên phải đối xứng')
        else:
            R.add('GEN_R2_weight_sym', 'R2', 'Độ tương đồng weight L/R', 'INFO', 'không đủ cặp đối xứng', '')
    except Exception as e:
        R.add('GEN_R2_weight_sym', 'R2', 'Độ tương đồng weight L/R', 'INFO', 'không đo được', str(e)[:120])
    # tổng weight mỗi đỉnh ≈ 1
    try:
        W = sm.dense(len(rig.joints))
        tot = W.sum(axis=1)
        bad = float(((tot < 0.9) | (tot > 1.1)).mean())
        R.grade('GEN_R2_weight_sum', 'R2', 'Tỉ lệ đỉnh có tổng weight ≠ 1 (±10%)', bad,
                0.01, 0.05, '{:.1%}', detail='Tổng weight khác 1 làm mesh co/giãn sai khi xương cử động')
    except Exception as e:
        R.add('GEN_R2_weight_sum', 'R2', 'Tỉ lệ đỉnh có tổng weight ≠ 1', 'INFO', 'không đo được', str(e)[:120])
    # xương twist
    tw = [nm for nm in rig.names if 'twist' in nm.lower()]
    R.add('GEN_R2_twist_bones', 'R2', 'Xương twist (forearm/shin twist)', 'INFO', f'{len(tw)} xương',
          ', '.join(tw[:6]) or 'Không có xương twist — xoay tay/chân nhiều sẽ vặn mesh')


def check_anim2_ext(glb, sm, rig, R, roles, seg):
    if T is None:
        for cid in ('GEN_A2_collapse', 'GEN_A2_pose_extreme', 'GEN_A2_idle_drift'):
            R.add(cid, 'A2', cid, 'INFO', 'không có rigclaude_test', '')
        return
    try:
        sam = T._motion_samples(glb, rig, roles)
    except Exception as e:
        R.add('GEN_A2_collapse', 'A2', 'Khớp bị xẹp trong clip', 'INFO', 'không đo được', str(e)[:120])
        return
    # khớp bị xẹp: độ dài xương trong clip / lúc nghỉ
    try:
        W0 = T.joint_world(rig, {})
        rest_len = {}
        for k in range(len(rig.joints)):
            p = rig.jparent[k]
            if p >= 0:
                rest_len[k] = float(np.linalg.norm(W0[k][:3, 3] - W0[p][:3, 3]))
        worst = 1.0; worst_nm = ''
        for name, d in sam.items():
            pos = d['pos']
            for k2, rl in rest_len.items():
                if rl < 1e-6:
                    continue
                p = rig.jparent[k2]
                if k2 not in pos or p not in pos:
                    continue
                dd = np.linalg.norm(pos[k2] - pos[p], axis=1) / rl
                m = float(dd.min())
                if m < worst:
                    worst = m; worst_nm = f'{rig.names[k2]}@{name}'
        R.grade('GEN_A2_collapse', 'A2', 'Tỉ lệ độ dài xương ngắn nhất trong clip / lúc nghỉ', worst,
                0.90, 0.70, '{:.2f}', higher_bad=False,
                detail=f'Xương xẹp nhất: {worst_nm} — thường do key scale sai hoặc retarget lỗi')
    except Exception as e:
        R.add('GEN_A2_collapse', 'A2', 'Khớp bị xẹp trong clip', 'INFO', 'không đo được', str(e)[:120])
    # tư thế cực đoan: góc khớp tối đa vs ROM người thật (vai 180°, hông 140°)
    try:
        worst = 0.0; worst_nm = ''
        for name, d in sam.items():
            angs = d['angs']
            # vai: upperarm vs thân; hông: upperleg vs thân — dùng góc tuyệt đối của xương
            for kk, lim, nm in ((roles.get('upperarm_L'), 180, 'vai L'), (roles.get('upperarm_R'), 180, 'vai R'),
                                (roles.get('upperleg_L'), 140, 'hông L'), (roles.get('upperleg_R'), 140, 'hông R')):
                if kk is None or kk not in angs:
                    continue
                m = float(angs[kk].max())
                if m / lim > worst:
                    worst = m / lim; worst_nm = f'{nm}@{name} {m:.0f}°/{lim}°'
        R.grade('GEN_A2_pose_extreme', 'A2', 'Tư thế cực đoan nhất / giới hạn ROM người thật', worst,
                1.0, 1.3, '{:.2f}×', detail=f'Vượt ROM nhất: {worst_nm}')
    except Exception as e:
        R.add('GEN_A2_pose_extreme', 'A2', 'Tư thế cực đoan nhất / ROM', 'INFO', 'không đo được', str(e)[:120])
    # Idle trôi gốc
    try:
        hips_k = roles.get('hips')
        drift = None
        if hips_k is not None:
            for name, d in sam.items():
                if 'idle' not in name.lower():
                    continue
                pos = d['pos']
                if hips_k not in pos:
                    continue
                xy = pos[hips_k][:, [0, 2]]
                dd = float(np.linalg.norm(xy.max(axis=0) - xy.min(axis=0)))
                if drift is None or dd > drift:
                    drift = dd
        if drift is not None:
            R.grade('GEN_A2_idle_drift', 'A2', 'Hips trôi ngang trong clip Idle (mm)', drift * 1000,
                    0.05 * sm.height * 1000, 0.15 * sm.height * 1000, '{:.0f} mm',
                    detail='Idle phải đứng yên tại chỗ — trôi gốc là lỗi root motion')
        else:
            R.add('GEN_A2_idle_drift', 'A2', 'Hips trôi ngang trong clip Idle', 'INFO', 'không có clip Idle', '')
    except Exception as e:
        R.add('GEN_A2_idle_drift', 'A2', 'Hips trôi ngang trong clip Idle', 'INFO', 'không đo được', str(e)[:120])


def check_perf2_ext(glb, sm, rig, R, roles):
    import os
    try:
        raw = open(glb.path, 'rb').read()
        gz = len(gzip.compress(raw, compresslevel=6))
        R.grade('GEN_P2_gzip_size', 'P2', 'Dung lượng sau nén gzip (thật)', gz,
                2 * 1024 * 1024, 5 * 1024 * 1024, '{:.0f} B',
                detail=f'Gốc {len(raw) / 1024:.0f} KB → gzip {gz / 1024:.0f} KB')
    except Exception as e:
        R.add('GEN_P2_gzip_size', 'P2', 'Dung lượng sau nén gzip (thật)', 'INFO', 'không đo được', str(e)[:120])
    try:
        nV = len(sm.P); nF = len(sm.F)
        vbytes = nV * (12 + 12 + 8 + 8)  # pos+normal+uv+joints+weights
        ibytes = nF * 3 * (4 if nV > 65535 else 2)
        tbytes = 0
        for im in glb.g.get('images', []):
            if 'bufferView' in im:
                bv = glb.g['bufferViews'][im['bufferView']]
                b = glb.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
                W, Hh = rc.image_px_size(b)
                if W and Hh:
                    tbytes += W * Hh * 4
        gpu = vbytes + ibytes + tbytes
        R.grade('GEN_P2_gpu_mem', 'P2', 'Bộ nhớ GPU ước tính (đỉnh+index+texture)', gpu,
                50 * 1024 * 1024, 200 * 1024 * 1024, '{:.0f} B',
                detail=f'Đỉnh {vbytes / 1024:.0f} KB + index {ibytes / 1024:.0f} KB + texture {tbytes / 1024:.0f} KB')
    except Exception as e:
        R.add('GEN_P2_gpu_mem', 'P2', 'Bộ nhớ GPU ước tính', 'INFO', 'không đo được', str(e)[:120])
    try:
        anim_bytes = 0
        for an in glb.g.get('animations', []):
            for smp in an.get('samplers', []):
                for k in ('input', 'output'):
                    ai = smp.get(k)
                    if ai is not None and ai < len(glb.g.get('accessors', [])):
                        bv = glb.g['accessors'][ai].get('bufferView')
                        if bv is not None and bv < len(glb.g.get('bufferViews', [])):
                            anim_bytes += glb.g['bufferViews'][bv].get('byteLength', 0)
        R.add('GEN_P2_anim_mem', 'P2', 'Bộ nhớ animation (accessor input/output)', 'INFO',
              f'{anim_bytes / 1024:.0f} KB', 'Nhiều clip/keyframe chiếm RAM')
    except Exception as e:
        R.add('GEN_P2_anim_mem', 'P2', 'Bộ nhớ animation', 'INFO', 'không đo được', str(e)[:120])


def _prop_clearance(glb, sm, rig, roles):
    """Prop-clearance (ext2): vật gắn xương không skin — đáy cắm đất / đâm xuyên thân.
    Trả (n_props, worst_ground_m, worst_body_m, tên_prop_xấu_nhất)."""
    props = rc._find_props(glb, rig)
    if not props or T is None:
        return 0, 0.0, 0.0, ''
    try:
        W0 = T.joint_world(rig, {})
        hips_k = roles.get('hips'); chest_k = roles.get('chest') or roles.get('spine')
        spine0 = W0[hips_k][:3, 3]; spine1 = W0[chest_k][:3, 3] if chest_k is not None else spine0 + np.array([0, 0.3, 0])
        # bán kính thân: p98 khoảng cách từ đoạn Hips→Chest tới đỉnh thân (mẫu 3000 đỉnh)
        Pw = sm.P
        idx = np.linspace(0, len(Pw) - 1, min(3000, len(Pw))).astype(int)
        P0 = Pw[idx]
        ab = spine1 - spine0; ab2 = float(ab @ ab) + 1e-12
        tt = np.clip(((P0 - spine0) @ ab) / ab2, 0, 1)
        proj = spine0 + tt[:, None] * ab
        d = np.linalg.norm(P0 - proj, axis=1)
        r_body = float(np.percentile(d, 98))
        worst_g = 0.0; worst_b = 0.0; worst_nm = ''
        for (node, c, r, mat) in props:
            bottom = c[1] - r
            if bottom < -worst_g:
                worst_g = -bottom; worst_nm = glb.g['nodes'][node].get('name', f'node{node}')
            # khoảng cách tâm prop tới đoạn Hips→Chest
            t = float(np.clip(((c - spine0) @ ab) / ab2, 0, 1))
            q = spine0 + t * ab
            dist = float(np.linalg.norm(c - q))
            pen = (r + r_body) - dist
            if pen > worst_b:
                worst_b = pen; worst_nm = glb.g['nodes'][node].get('name', f'node{node}')
        return len(props), worst_g, worst_b, worst_nm
    except Exception:
        return len(props), 0.0, 0.0, ''


def check_compat2_ext(glb, sm, rig, R, roles):
    g = glb.g
    # VRChat/Roblox — CHƯA XÁC MINH: chỉ chấm INFO, ghi rõ chưa xác minh
    max_tris = 0
    for m in g.get('meshes', []):
        for p in m.get('primitives', []):
            if 'indices' in p:
                ntri = len(glb.acc(p['indices']).ravel()) // 3
            else:
                ntri = len(glb.acc(p['attributes']['POSITION']).ravel()) // 9
            max_tris = max(max_tris, ntri)
    R.add('GEN_C2_vrchat_tris', 'C2', 'Tam giác/mesh nhiều nhất (giới hạn VRChat/Roblox 20.000 — CHƯA XÁC MINH)',
          'INFO', f'{max_tris} tris', 'Số 20.000 do Claude Pro đưa, chưa tra lại — chỉ tham khảo, không chấm PASS/FAIL')
    try:
        W = sm.dense(len(rig.joints))
        inf = int((W > 1e-4).sum(axis=1).max())
    except Exception:
        inf = 0
    R.add('GEN_C2_vrchat_bones', 'C2', 'Xương/đỉnh nhiều nhất (giới hạn VRChat/Roblox 4 — CHƯA XÁC MINH)',
          'INFO', f'{inf} xương/đỉnh', 'Số 4 do Claude Pro đưa, chưa tra lại — chỉ tham khảo, không chấm PASS/FAIL')
    # Unity Humanoid — xương BẮT BUỘC tối thiểu: Hips, Spine, Head, UpperArm,
    # LowerArm, Hand, UpperLeg, LowerLeg, Foot (mỗi bên tính 1 lần). Tên Mixamo
    # phải map sang tên Unity (Arm→UpperArm, ForeArm→LowerArm, UpLeg→UpperLeg,
    # Leg→LowerLeg) sau khi bỏ tiền tố bên Left/Right. Neck/Chest/Shoulder/Toes
    # là tùy chọn — chỉ ghi trong detail.
    unity_req = ['hips', 'spine', 'head', 'upperarm', 'lowerarm', 'hand',
                 'upperleg', 'lowerleg', 'foot']
    _MAP = {'arm': 'upperarm', 'forearm': 'lowerarm', 'hand': 'hand',
            'upleg': 'upperleg', 'leg': 'lowerleg', 'foot': 'foot',
            'hips': 'hips', 'spine': 'spine', 'spine1': 'spine', 'spine2': 'chest',
            'neck': 'neck', 'head': 'head', 'shoulder': 'shoulder',
            'toes': 'toes', 'toe': 'toes'}

    def _unity_base(nm):
        n = rc._norm_bone(nm)  # vd 'leftforearm'
        for p in ('left', 'right'):
            if n.startswith(p):
                n = n[len(p):]
                break
        return _MAP.get(n, n)
    have_set = {_unity_base(nm) for nm in rig.names}
    have = sum(1 for req in unity_req if req in have_set)
    opt = [o for o in ('neck', 'chest', 'shoulder', 'toes') if o in have_set]
    cov = have / len(unity_req) if unity_req else 0.0
    R.grade('GEN_C2_unity_humanoid', 'C2', 'Độ phủ xương bắt buộc chuẩn Unity Humanoid', cov,
            0.90, 0.70, '{:.0%}', higher_bad=False,
            detail=f'{have}/{len(unity_req)} xương bắt buộc có mặt (map tên Mixamo→Unity); tùy chọn có mặt: {", ".join(opt) or "không có"}')
    # prop-clearance
    n_props, wg, wb, wnm = _prop_clearance(glb, sm, rig, roles)
    if n_props == 0:
        R.add('GEN_C2_prop_ground', 'C2', 'Prop gắn xương cắm xuống đất', 'INFO', 'không có prop', '')
        R.add('GEN_C2_prop_body', 'C2', 'Prop gắn xương đâm xuyên thân', 'INFO', 'không có prop', '')
    else:
        R.grade('GEN_C2_prop_ground', 'C2', 'Prop cắm xuống đất sâu nhất (mm)', wg * 1000,
                0, 50, '{:.0f} mm', detail=f'{n_props} prop — xấu nhất: {wnm}')
        R.grade('GEN_C2_prop_body', 'C2', 'Prop đâm xuyên thân sâu nhất (mm)', wb * 1000,
                0, 50, '{:.0f} mm', detail=f'{n_props} prop — xấu nhất: {wnm}')

    # --- axis-foundry: số xương tối thiểu theo nền tảng + retarget mapping phủ
    # đủ xương humanoid bắt buộc (20 xương chuẩn AXIS cho Unity/Unreal/Godot,
    # 6 xương cho Roblox). GLB không có object retarget mapping riêng như
    # contract của họ — bản local dùng chính phép map tên xương sang tên chuẩn
    # AXIS (T._axis_canon) làm mapping; FAIL khi thiếu xương bắt buộc.
    if T is not None:
        canon = {c for c in (T._axis_canon(nm) for nm in rig.names) if c}
        nJ = len(rig.joints)
        worst = 'PASS'; parts = []
        for plat, mn in (('unity', 15), ('unreal', 15), ('godot', 17), ('roblox', 6)):
            req = T._AXIS_REQUIRED_20 if plat != 'roblox' else T._AXIS_ROBLOX_REQUIRED
            missing = sorted(req - canon)
            ok_count = nJ >= mn
            ok_map = not missing
            if not (ok_count and ok_map):
                worst = 'FAIL'
            parts.append(f"{plat}: {nJ} xương (tối thiểu {mn}, {'đủ' if ok_count else 'THIẾU'}) + map {len(req) - len(missing)}/{len(req)} xương bắt buộc" + ('' if ok_map else ' — thiếu: ' + ', '.join(missing)))
        R.add('GEN_C2_platform_bones', 'C2', 'Số xương tối thiểu theo nền tảng + retarget mapping phủ đủ xương humanoid bắt buộc (axis-foundry)',
              worst, f'{nJ} xương', '; '.join(parts))
    else:
        R.add('GEN_C2_platform_bones', 'C2', 'Số xương tối thiểu theo nền tảng (axis-foundry)', 'INFO', 'không đo được', 'rigclaude_test chưa nạp')


def check_ext2(glb, sm, rig, R, roles, seg, dom):
    """Entry point — chạy toàn bộ nhóm ext2 (S2/G2/U2/R2/A2/P2/C2)."""
    check_struct2_ext(glb, sm, rig, R, roles)
    check_geom2_ext(glb, sm, rig, R, roles)
    check_uv2_ext(glb, sm, rig, R, roles)
    check_rig2_ext(glb, sm, rig, R, roles, seg)
    check_anim2_ext(glb, sm, rig, R, roles, seg)
    check_perf2_ext(glb, sm, rig, R, roles)
    check_compat2_ext(glb, sm, rig, R, roles)
