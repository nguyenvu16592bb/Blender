# -*- coding: utf-8 -*-
"""
bvh_to_fbx_mocap.py — Import BVH (CMU / mocap video) -> retarget sang rig dich
(ARP 72 xuong hoac Mixamo/UniRig) -> xuat FBX animation.
Chay: blender --background --python bvh_to_fbx_mocap.py -- --bvh in.bvh
       --rig arp_rig_72.blend --out out.fbx [--scale 1.0] [--fps 30]
Quy tac retarget: map theo TEN xuong (khong theo thu tu), chi copy rotation
cua xuong co ten tuong ung; xuong dich khong co trong BVH giu nguyen.
Dac biet: BVH CMU dung truc Y-up, Blender dung Z-up — ham import cua Blender
da tu xoay; khong tu xoay them de tranh lech 90 do.
"""
import bpy
import sys
import math
from mathutils import Vector

# Ban map ten: BVH (CMU/Mixamo) -> rig dich (ARP 35). Them dong neu rig khac.
NAME_MAP = {
    "Hips": "hips", "Spine": "spine", "Spine1": "chest", "Spine2": "chest",
    "Neck": "neck", "Head": "head", "Jaw": "jaw",
    "LeftShoulder": "shoulder.L", "LeftArm": "upper_arm.L",
    "LeftForeArm": "forearm.L", "LeftHand": "hand.L",
    "RightShoulder": "shoulder.R", "RightArm": "upper_arm.R",
    "RightForeArm": "forearm.R", "RightHand": "hand.R",
    "LeftUpLeg": "thigh.L", "LeftLeg": "shin.L",
    "LeftFoot": "foot.L", "LeftToeBase": "toe.L",
    "RightUpLeg": "thigh.R", "RightLeg": "shin.R",
    "RightFoot": "foot.R", "RightToeBase": "toe.R",
    # Ten CMU dang viet thuong / co so luong
    "hips": "hips", "spine": "spine", "chest": "chest", "neck": "neck",
    "head": "head", "l_shoulder": "shoulder.L", "l_upperarm": "upper_arm.L",
    "l_forearm": "forearm.L", "l_hand": "hand.L",
    "r_shoulder": "shoulder.R", "r_upperarm": "upper_arm.R",
    "r_forearm": "forearm.R", "r_hand": "hand.R",
    "l_thigh": "thigh.L", "l_shin": "shin.L", "l_foot": "foot.L",
    "r_thigh": "thigh.R", "r_shin": "shin.R", "r_foot": "foot.R",
}

def parse_args(argv):
    d = {"bvh": None, "rig": None, "out": "retargeted.fbx",
         "scale": 1.0, "fps": 30}
    for i, a in enumerate(argv):
        if a == "--bvh" and i + 1 < len(argv):
            d["bvh"] = argv[i + 1]
        elif a == "--rig" and i + 1 < len(argv):
            d["rig"] = argv[i + 1]
        elif a == "--out" and i + 1 < len(argv):
            d["out"] = argv[i + 1]
        elif a == "--scale" and i + 1 < len(argv):
            d["scale"] = float(argv[i + 1])
        elif a == "--fps" and i + 1 < len(argv):
            d["fps"] = int(argv[i + 1])
    if not d["bvh"]:
        raise ValueError("Thieu --bvh <file.bvh>")
    return d

def load_rig(rig_path):
    """Mo file .blend chua rig dich; tra ve armature object dau tien tim thay."""
    if rig_path:
        bpy.ops.wm.open_mainfile(filepath=rig_path)
    arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    if not arms:
        raise RuntimeError("Khong tim thay armature nao trong file rig")
    return arms[0]

def import_bvh(bvh_path, fps):
    """Import BVH bang operator chuan cua Blender (import_anim.bvh)."""
    bpy.ops.import_anim.bvh(filepath=bvh_path, axis_forward='-Z',
                            axis_up='Y', target='ARMATURE')
    src = bpy.context.active_object
    if src is None or src.type != 'ARMATURE':
        arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
        src = arms[-1] if arms else None
    if src is None:
        raise RuntimeError("Import BVH that bai: khong co armature nguon")
    bpy.context.scene.render.fps = fps
    return src

def bone_world_rot(arm_obj, bone_name):
    """Rotation the gioi (quaternion) cua mot pose bone."""
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return None
    return (arm_obj.matrix_world @ pb.matrix).to_quaternion()

def retarget(src_arm, dst_arm, scale=1.0):
    """Copy rotation tu rig nguon sang rig dich, frame by frame.
    Giu nguyen goc khop (hinge) bang cach chi copy rotation, khong copy vi tri
    xuong con — tranh bien dang khuyu/goi khi ti le xuong khac nhau."""
    scene = bpy.context.scene
    start, end = scene.frame_start, scene.frame_end
    # Ti le chieu cao: hips nguon / hips dich, de dich root cho dung tam
    src_hips = src_arm.pose.bones.get("Hips") or src_arm.pose.bones.get("hips")
    dst_hips = dst_arm.pose.bones.get("hips")
    mapped, missing = [], []
    for src_name, dst_name in NAME_MAP.items():
        if src_name in src_arm.pose.bones and dst_name in dst_arm.pose.bones:
            mapped.append((src_name, dst_name))
        elif src_name in src_arm.pose.bones:
            missing.append((src_name, dst_name))
    print(f"[RETARGET] Map duoc {len(mapped)} cap xuong; "
          f"thieu dich: {missing}")
    bpy.context.view_layer.objects.active = dst_arm
    for f in range(start, end + 1):
        scene.frame_set(f)
        # Root: copy vi tri hips nguon, nhan scale, giu truc Z la cao
        if src_hips and dst_hips:
            src_pos = (src_arm.matrix_world @ src_hips.matrix).translation
            dst_arm.location = Vector((src_pos.x * scale, src_pos.y * scale,
                                       src_pos.z * scale))
            dst_arm.keyframe_insert(data_path="location", frame=f)
        for src_name, dst_name in mapped:
            src_pb = src_arm.pose.bones[src_name]
            dst_pb = dst_arm.pose.bones[dst_name]
            # Rotation the gioi nguon -> rotation local dich:
            # q_local = (parent_world)^-1 * q_world
            q_world = (src_arm.matrix_world @ src_pb.matrix).to_quaternion()
            parent = dst_pb.parent
            if parent is not None:
                q_parent_world = (dst_arm.matrix_world @ parent.matrix).to_quaternion()
                q_local = q_parent_world.inverted() @ q_world
            else:
                q_local = dst_arm.matrix_world.to_quaternion().inverted() @ q_world
            # Rest pose cua dich: tru di rotation nghi cua chinh no
            q_rest = dst_pb.bone.matrix_local.to_quaternion()
            dst_pb.rotation_quaternion = q_rest.inverted() @ q_local
            dst_pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
    print(f"[RETARGET] XONG: {end - start + 1} frame, {len(mapped)} xuong map.")
    return len(mapped), end - start + 1

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    dst_arm = load_rig(args["rig"])
    src_arm = import_bvh(args["bvh"], args["fps"])
    n_mapped, n_frames = retarget(src_arm, dst_arm, args["scale"])
    # Chi xuat rig dich + mesh con cua no; an rig nguon di
    src_arm.hide_render = True
    for o in bpy.context.scene.objects:
        o.select_set(False)
    dst_arm.select_set(True)
    for child in dst_arm.children:
        child.select_set(True)
    bpy.context.view_layer.objects.active = dst_arm
    bpy.ops.export_scene.fbx(filepath=args["out"], use_selection=True,
                             bake_anim=True, bake_anim_use_all_bones=True,
                             bake_anim_use_nla_strips=False,
                             bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
                             add_leaf_bones=False, apply_scale_options='FBX_SCALE_ALL')
    print(f"[RETARGET] Da xuat FBX: {args['out']} ({n_frames} frame, "
          f"{n_mapped} xuong). Mo bang Blender: File > Import > FBX de kiem tra.")

if __name__ == "__main__":
    main()
