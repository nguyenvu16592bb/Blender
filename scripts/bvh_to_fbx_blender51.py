# -*- coding: utf-8 -*-
"""
bvh_to_fbx_blender51.py — BVH -> FBX that (Blender 5.1, bpy). [MOI v5.2]
================================================================================
DUONG BVH -> FBX DON GIAN, KHONG RETARGET:
  1. Studio Pro xuat BVH (panel Mocap Video > "Xuat BVH", hoac mocap object BVH).
  2. Script nay import BVH bang operator chuan cua Blender (import_anim.bvh),
     (tuy chon) doi ten xuong sang chuan Mixamo, roi xuat FBX 7.4 bake_anim.

KHAC BIET VOI bvh_to_fbx_mocap.py: file do RETARGET BVH sang rig dich (ARP 35
xuong) theo ban map ten; file nay GIU NGUYEN rig cua BVH, chi doi ten + xuat FBX.
Dung file nay khi muon FBX co dung skeleton goc cua BVH (22 xuong mocap video,
hoac 2 xuong chassis/turret cua mocap object). Dung bvh_to_fbx_mocap.py khi muon
gan mocap len rig ARP/Mixamo/UniRig co san.

CACH DUNG (Blender 5.1, headless):
  blender --background --python bvh_to_fbx_blender51.py -- --bvh VideoMocap.bvh --out VideoMocap.fbx
  blender --background --python bvh_to_fbx_blender51.py -- --bvh in.bvh --out out.fbx --mixamo-names --fps 30
  blender --background --python bvh_to_fbx_blender51.py -- --bvh MocapObject_drone.bvh --out drone_mocap.fbx

Tuy chon:
  --bvh <file>        file .bvh nguon (bat buoc)
  --out <file>        file .fbx dich (mac dinh: cung ten, duoi .fbx)
  --rig <file.blend>  (tuy chon) mo file .blend truoc roi moi import BVH
  --mixamo-names      doi ten xuong mocap (hips, spine, ...) sang ten Mixamo
                      (Hips, Spine, Spine1, Neck, Head, LeftUpLeg...)
  --fps <n>           fps scene khi xuat (mac dinh 30)
  --no-bake           tat bake_anim khi xuat FBX (mac dinh: bake = True)

Luu y that: BVH tu video mocap chi co rotation suy tu huong doan xuong (khong co
twist, khong co ngon tay) — FBX xuat ra cung chi co dung nhung gi BVH co.
Kiem tra bang cach mo FBX trong Blender: File > Import > FBX.
"""

import argparse
import os
import sys

import bpy

# Map ten xuong mocap video (Studio Pro) -> Mixamo. Chi doi ten khi --mixamo-names.
MIXAMO_RENAME = {
    "hips": "Hips",
    "spine": "Spine",
    "chest": "Spine1",
    "neck": "Neck",
    "head": "Head",
    "shoulder.L": "LeftShoulder",
    "upper_arm.L": "LeftArm",
    "forearm.L": "LeftForeArm",
    "hand.L": "LeftHand",
    "shoulder.R": "RightShoulder",
    "upper_arm.R": "RightArm",
    "forearm.R": "RightForeArm",
    "hand.R": "RightHand",
    "thigh.L": "LeftUpLeg",
    "shin.L": "LeftLeg",
    "foot.L": "LeftFoot",
    "toe.L": "LeftToeBase",
    "thigh.R": "RightUpLeg",
    "shin.R": "RightLeg",
    "foot.R": "RightFoot",
    "toe.R": "RightToeBase",
    # Mocap object (drone): giu nguyen ten, khong map Mixamo.
    "chassis": "chassis",
    "turret_yaw": "turret_yaw",
}


def parse_args(argv):
    p = argparse.ArgumentParser(description="BVH -> FBX that (Blender 5.1, bpy)")
    p.add_argument("--bvh", required=True, help="file .bvh nguon")
    p.add_argument("--out", default="", help="file .fbx dich")
    p.add_argument("--rig", default="", help="file .blend mo truoc (tuy chon)")
    p.add_argument("--mixamo-names", action="store_true",
                   help="doi ten xuong sang chuan Mixamo")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--no-bake", action="store_true", help="tat bake_anim")
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)

    bvh = os.path.abspath(args.bvh)
    if not os.path.isfile(bvh):
        print(f"[bvh_to_fbx] LOI: khong tim thay file BVH: {bvh}")
        print("[bvh_to_fbx] Hay xuat BVH trong Studio Pro (Mocap Video > Xuat BVH) truoc.")
        return 1
    out = os.path.abspath(args.out) if args.out else os.path.splitext(bvh)[0] + ".fbx"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    if args.rig:
        rig = os.path.abspath(args.rig)
        if not os.path.isfile(rig):
            print(f"[bvh_to_fbx] LOI: khong tim thay file rig: {rig}")
            return 1
        bpy.ops.wm.open_mainfile(filepath=rig)
        print(f"[bvh_to_fbx] Da mo rig: {rig}")

    # 1. Import BVH bang operator chuan (axis_forward='-Z', axis_up='Y' giong
    #    bvh_to_fbx_mocap.py — khong tu xoay them de tranh lech 90 do).
    bpy.ops.import_anim.bvh(filepath=bvh, axis_forward='-Z',
                            axis_up='Y', target='ARMATURE')
    src = bpy.context.active_object
    if src is None or src.type != 'ARMATURE':
        arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
        src = arms[-1] if arms else None
    if src is None:
        print("[bvh_to_fbx] LOI: import BVH that bai — khong co armature nguon.")
        return 1
    scene = bpy.context.scene
    scene.render.fps = args.fps
    n_bones = len(src.pose.bones)
    print(f"[bvh_to_fbx] Da import BVH: {bvh} -> {src.name} "
          f"({n_bones} xuong, frame {scene.frame_start}–{scene.frame_end}, fps={args.fps})")

    # 2. Tuy chon: doi ten xuong sang Mixamo (chi doi ten, khong doi cau truc).
    renamed = 0
    if args.mixamo_names:
        for bone in src.data.bones:
            new = MIXAMO_RENAME.get(bone.name)
            if new and new != bone.name:
                bone.name = new
                renamed += 1
        print(f"[bvh_to_fbx] Da doi ten {renamed} xuong theo chuan Mixamo.")

    # 3. Xuat FBX THAT (co geometry neu BVH kem mesh — thuong BVH mocap chi co
    #    armature; FBX van co skeleton + animation day du).
    for o in bpy.context.scene.objects:
        o.select_set(False)
    src.select_set(True)
    for child in src.children:
        child.select_set(True)
    bpy.context.view_layer.objects.active = src
    bpy.ops.export_scene.fbx(
        filepath=out,
        use_selection=True,
        bake_anim=not args.no_bake,
        bake_anim_use_all_bones=not args.no_bake,
        bake_anim_use_nla_strips=False,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        apply_scale_options='FBX_SCALE_ALL',
    )
    size = os.path.getsize(out)
    print(f"[bvh_to_fbx] XONG: {out} ({size} byte) — FBX that, "
          f"{n_bones} xuong, {scene.frame_end - scene.frame_start + 1} frame.")
    print("[bvh_to_fbx] Kiem tra nhanh: mo file FBX trong Blender, xem co "
          "armature + animation khong truoc khi dua len Mixamo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
