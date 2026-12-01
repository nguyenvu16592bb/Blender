# -*- coding: utf-8 -*-
"""
video_mocap_import_blender51.py — Nhan BVH do Studio Pro (web) xuat ra tu video
(MediaPipe Pose 33 diem) roi import vao Blender 5.1, gan len rig dich.
QUY TRINH DAY DU (khong co buoc nao bi "fake"):
  1. Tren web Studio Pro: mo workspace "Mocap Video" -> upload .mp4 -> bam
     "Trich pose tung frame" -> bam "Xuat BVH" -> duoc file VideoMocap.bvh.
  2. Chay script nay trong Blender 5.1 (Text Editor > Run, hoac background):
       blender --background --python video_mocap_import_blender51.py --
           --bvh VideoMocap.bvh --rig arp_rig_35.blend --out VideoMocap.fbx
  3. Script import BVH, retarget theo ban map 22 xuong (giong
     bvh_to_fbx_mocap.py), xuat FBX. Mo FBX trong Blender de kiem tra that.
Luu y that: BVH tu video chi co 22 xuong, khong co ngon tay; cac clip xuat ra
se chi chuyen dong than/tay/chan — dung nhu du lieu MediaPipe do duoc.
"""
import bpy
import sys
import os

# Tai su dung toan bo logic retarget cua bvh_to_fbx_mocap.py neu file do o cung
# thu muc; neu khong, dung ban map rut gon ngay trong file nay.
try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
    if _HERE not in sys.path:
        sys.path.append(_HERE)
    import bvh_to_fbx_mocap as retarget_mod
    HAVE_MOD = True
except Exception as e:  # noqa: BLE001 - chay doc lap van phai duoc
    print(f"[VIDEO-MOCAP] Khong nap duoc bvh_to_fbx_mocap ({e}); dung map noi bo.")
    retarget_mod = None
    HAVE_MOD = False

# Ban map 22 xuong cua BVH do Studio Pro xuat (ten giong rig web) -> rig dich.
VIDEO_MAP = {
    "hips": "hips", "spine": "spine", "chest": "chest", "neck": "neck",
    "head": "head", "shoulder.L": "shoulder.L",
    "upper_arm.L": "upper_arm.L", "forearm.L": "forearm.L", "hand.L": "hand.L",
    "shoulder.R": "shoulder.R",
    "upper_arm.R": "upper_arm.R", "forearm.R": "forearm.R", "hand.R": "hand.R",
    "thigh.L": "thigh.L", "shin.L": "shin.L", "foot.L": "foot.L",
    "toe.L": "toe.L",
    "thigh.R": "thigh.R", "shin.R": "shin.R", "foot.R": "foot.R",
    "toe.R": "toe.R",
}

def parse_args(argv):
    d = {"bvh": None, "rig": None, "out": "VideoMocap.fbx",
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
        raise ValueError("Thieu --bvh <file VideoMocap.bvh do Studio Pro xuat>")
    if not os.path.exists(d["bvh"]):
        raise FileNotFoundError(f"Khong thay file BVH: {d['bvh']}")
    return d

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if HAVE_MOD:
        # Dung lai toan bo pipeline chuan: mo rig -> import BVH -> retarget -> FBX
        dst_arm = retarget_mod.load_rig(args["rig"])
        src_arm = retarget_mod.import_bvh(args["bvh"], args["fps"])
        # BVH tu Studio Pro dung ten xuong giong rig web nen bo sung map rieng
        retarget_mod.NAME_MAP.update(VIDEO_MAP)
        n_mapped, n_frames = retarget_mod.retarget(src_arm, dst_arm, args["scale"])
        src_arm.hide_render = True
        for o in bpy.context.scene.objects:
            o.select_set(False)
        dst_arm.select_set(True)
        for child in dst_arm.children:
            child.select_set(True)
        bpy.context.view_layer.objects.active = dst_arm
        bpy.ops.export_scene.fbx(filepath=args["out"], use_selection=True,
                                 bake_anim=True, bake_anim_use_all_bones=True,
                                 add_leaf_bones=False)
        print(f"[VIDEO-MOCAP] XONG: {args['out']} ({n_frames} frame, "
              f"{n_mapped} xuong map). Kiem tra bang cach mo FBX trong Blender.")
    else:
        # Duong dan du phong khi chay doc lap: chi import BVH, de user tu retarget
        bpy.ops.import_anim.bvh(filepath=args["bvh"], axis_forward='-Z',
                                axis_up='Y', target='ARMATURE')
        print("[VIDEO-MOCAP] Da import BVH (khong retarget vi thieu module). "
              "Dung Constraint 'Copy Rotation' theo VIDEO_MAP de retarget tay.")

if __name__ == "__main__":
    main()
