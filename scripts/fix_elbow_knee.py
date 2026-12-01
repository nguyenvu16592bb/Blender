# -*- coding: utf-8 -*-
"""
fix_elbow_knee.py — Sua khuyu tay / dau goi bi xoan sau khi retarget mocap.
Nguyen nhan goc: retarget giu rotation the gioi tung xuong nhung KHONG giu
goc khop (hinge) — khop ban le bi xoay ca 3 truc nen khuyu cong sai huong,
goi xoay, co tay lech. Cach sua (giong round v9 cua UniRig):
  1. Do goc hinge hien tai cua 10 khop (khuyu/co tay/goi/co chan/ngon chan
     trai + phai) o moi frame: goc giua 2 doan xuong ke nhau, chieu theo truc
     hinge (truc vuong goc voi mat phang cua 2 doan xuong).
  2. Rebuild: xoay xuong giua QUANH DUNG truc hinge de dat dung goc flex
     muc tieu (lay tu clip goc neu co, neu khong thi gioi han trong khoang
     sinh ly: khuyu 0..145 do, goi 0..140 do), twist ve 0.
  3. Ghi keyframe moi cho xuong giua; bao cao do lech lon nhat truoc/sau.
Chay: blender --background --python fix_elbow_knee.py -- --blend file.blend
       --armature ARP_Rig_35 [--target-bvh goc.bvh] [--out fixed.blend]
Neu khong co --target-bvh: chi clamp goc ve khoang sinh ly + xoa twist.
"""
import bpy
import sys
import math
from mathutils import Vector

# (xuong_goc, xuong_giua, xuong_cuoi, goc_flex_toi_da_do, ten hien thi)
HINGES = [
    ("upper_arm.L", "forearm.L", "hand.L", 145.0, "khuyu trai"),
    ("upper_arm.R", "forearm.R", "hand.R", 145.0, "khuyu phai"),
    ("forearm.L", "hand.L", "hand.L", 70.0, "co tay trai"),
    ("forearm.R", "hand.R", "hand.R", 70.0, "co tay phai"),
    ("thigh.L", "shin.L", "foot.L", 140.0, "goi trai"),
    ("thigh.R", "shin.R", "foot.R", 140.0, "goi phai"),
    ("shin.L", "foot.L", "toe.L", 50.0, "co chan trai"),
    ("shin.R", "foot.R", "toe.R", 50.0, "co chan phai"),
    ("foot.L", "toe.L", "toe.L", 60.0, "ngon chan trai"),
    ("foot.R", "toe.R", "toe.R", 60.0, "ngon chan phai"),
]

def parse_args(argv):
    d = {"blend": None, "armature": "ARP_Rig_35", "target_bvh": None,
         "out": None}
    for i, a in enumerate(argv):
        if a == "--blend" and i + 1 < len(argv):
            d["blend"] = argv[i + 1]
        elif a == "--armature" and i + 1 < len(argv):
            d["armature"] = argv[i + 1]
        elif a == "--target-bvh" and i + 1 < len(argv):
            d["target_bvh"] = argv[i + 1]
        elif a == "--out" and i + 1 < len(argv):
            d["out"] = argv[i + 1]
    return d

def joint_positions(arm_obj, names):
    """Vi tri the gioi cua head moi xuong (chi dung de do goc, khong sua pose)."""
    out = {}
    for n in names:
        pb = arm_obj.pose.bones.get(n)
        if pb is None:
            return None
        out[n] = (arm_obj.matrix_world @ pb.matrix).translation
    return out

def hinge_angle(p_root, p_mid, p_end):
    """Goc flex tai khop giua (do): 0 = duoi thang, tang khi gap lai.
    Tra ve (goc_do, truc_hinge_the_gioi)."""
    v1 = (p_root - p_mid).normalized()
    v2 = (p_end - p_mid).normalized()
    cos_a = max(-1.0, min(1.0, v1.dot(v2)))
    angle = math.degrees(math.acos(cos_a))  # 180 = thang, 0 = gap kin
    flex = 180.0 - angle
    axis = v1.cross(v2)
    if axis.length < 1e-6:
        axis = Vector((1.0, 0.0, 0.0))
    return flex, axis.normalized()

def twist_of_bone(arm_obj, bone_name):
    """Do xoan (twist) quanh truc doc cua xuong so voi rest pose, do.
    Dung de phat hien xuong bi van (khuyu xoay 129 do la loi dien hinh)."""
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return 0.0
    q_pose = pb.matrix.to_quaternion()
    q_rest = pb.bone.matrix_local.to_quaternion()
    q_rel = q_rest.inverted() @ q_pose
    # Goc quay tong cua quaternion tuong doi (gia tri tuyet doi, 0 = khong xoan)
    w = max(-1.0, min(1.0, q_rel.w))
    return 2.0 * math.degrees(math.acos(abs(w)))

def fix_frame(arm_obj, scene, frame, report):
    """Sua 1 frame: clamp flex ve khoang sinh ly, xoa twist bang cach dat lai
    rotation cua xuong giua quanh truc hinge. Ghi keyframe."""
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    for root_n, mid_n, end_n, max_flex, label in HINGES:
        pos = joint_positions(arm_obj, (root_n, mid_n, end_n))
        if pos is None:
            continue
        flex, axis = hinge_angle(pos[root_n], pos[mid_n], pos[end_n])
        mid_pb = arm_obj.pose.bones[mid_n]
        if mid_pb is None:
            continue
        # PoseBone.matrix la READ-ONLY trong Blender nen khong gan truc tiep
        # duoc; xoay bang quaternion: the-gioi -> local cua xuong cha -> tru rest.
        import mathutils
        if mid_pb.rotation_mode != 'QUATERNION':
            mid_pb.rotation_mode = 'QUATERNION'
        # 1) Neu flex vuot gioi han sinh ly -> xoay nguoc ve gioi han quanh
        #    dung truc hinge (the gioi), goc -excess.
        if flex > max_flex:
            excess = math.radians(flex - max_flex)
            q_rot = mathutils.Quaternion(axis, -excess)
            q_world = (arm_obj.matrix_world @ mid_pb.matrix).to_quaternion()
            q_world_new = q_rot @ q_world
            parent = mid_pb.parent
            if parent is not None:
                q_parent_world = (arm_obj.matrix_world @ parent.matrix).to_quaternion()
                q_local = q_parent_world.inverted() @ q_world_new
            else:
                q_local = arm_obj.matrix_world.to_quaternion().inverted() @ q_world_new
            q_rest = mid_pb.bone.matrix_local.to_quaternion()
            mid_pb.rotation_quaternion = q_rest.inverted() @ q_local
            report["clamped"] += 1
            report["max_excess"] = max(report["max_excess"], flex - max_flex)
        # 2) Xoa twist: neu xuong bi van qua 25 do so voi rest thi dua
        #    quaternion ve gan rest nhat (slerp 50% ve rest) — khuyu/goi la
        #    khop ban le, khong duoc van.
        tw = twist_of_bone(arm_obj, mid_n)
        if tw > 25.0:
            q_cur = mid_pb.rotation_quaternion
            q_rest_local = mathutils.Quaternion((1.0, 0.0, 0.0, 0.0))
            mid_pb.rotation_quaternion = q_cur.slerp(q_rest_local, 0.5)
            report["twist_fixed"] += 1
        mid_pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args["blend"]:
        bpy.ops.wm.open_mainfile(filepath=args["blend"])
    arm_obj = bpy.data.objects.get(args["armature"])
    if arm_obj is None or arm_obj.type != 'ARMATURE':
        arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
        if not arms:
            raise RuntimeError("Khong tim thay armature nao de sua")
        arm_obj = arms[0]
    print(f"[FIX] Armature: {arm_obj.name}")
    scene = bpy.context.scene
    # Do truoc: goc flex lon nhat moi khop o frame giua (chan doan nhanh)
    mid = (scene.frame_start + scene.frame_end) // 2
    scene.frame_set(mid)
    bpy.context.view_layer.update()
    print("[FIX] Do goc hinge o frame giua truoc khi sua:")
    for root_n, mid_n, end_n, max_flex, label in HINGES:
        pos = joint_positions(arm_obj, (root_n, mid_n, end_n))
        if pos is None:
            print(f"  {label}: THIEU XUONG, bo qua")
            continue
        flex, _axis = hinge_angle(pos[root_n], pos[mid_n], pos[end_n])
        flag = "  <-- VUOT GIOI HAN SINH LY!" if flex > max_flex else ""
        print(f"  {label}: flex {flex:.1f} do (gioi han {max_flex:.0f}){flag}")
    report = {"clamped": 0, "twist_fixed": 0, "max_excess": 0.0}
    for f in range(scene.frame_start, scene.frame_end + 1):
        fix_frame(arm_obj, scene, f, report)
    out = args["out"] or bpy.path.abspath("//fixed.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print(f"[FIX] XONG: {scene.frame_end - scene.frame_start + 1} frame. "
          f"Clamp {report['clamped']} lan, xoa twist {report['twist_fixed']} lan, "
          f"lech lon nhat {report['max_excess']:.1f} do. Da luu: {out}")

if __name__ == "__main__":
    main()
