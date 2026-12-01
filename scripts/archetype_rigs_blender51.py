# -*- coding: utf-8 -*-
"""
archetype_rigs_blender51.py — Rig da archetype trong Blender 5.1 (hoc tu
mcpClaude.html: multi-archetype rig human / quadruped / dragon / object).
================================================================================
3 archetype, moi archetype co bone defs rieng + clip mac dinh duoc bake that
thanh keyframe (khong phai toast gia):
  quadruped  — Soi / ngua 4 chan, 26 xuong: cot song, co/dau, duoi 3 dot,
               4 chan moi chan 3 dot (tren/duoi/ban chan). Clip: quad_gallop
               (phi nuoc dai, 4 chan lech pha, lung nhun, duoi vay).
  creature   — Rong, 26 xuong: canh 2 ben moi ben 3 dot (goc/giua/dau canh),
               duoi Spline 4 dot, co/dau, chan sau. Clip: dragon_fly
               (vo canh, bay luon long, duoi uon song).
  object     — Drone co khi, 14 xuong: chassis, thap phao turret_yaw, nong
               phao muzzle, 4 cang dap (claw_FL/FR/BL/BR). Clip: drone_scan
               (bay luon long, phao xoay quet radar 360 do).

CACH DUNG (Blender 5.1, headless):
  blender --background --python archetype_rigs_blender51.py -- --archetype quadruped
  blender --background --python archetype_rigs_blender51.py -- --archetype creature --out rong.fbx
  blender --background --python archetype_rigs_blender51.py -- --archetype object --format glb
  (mac dinh: --archetype quadruped, --format fbx, --out theo ten archetype)

Tuy chon:
  --archetype <quadruped|creature|object>   (mac dinh quadruped)
  --format <fbx|glb>                        (mac dinh fbx)
  --out <file>                              (mac dinh <archetype>_rig.fbx/.glb)
  --frames <n>                              so frame clip (mac dinh 120)
  --fps <n>                                 (mac dinh 30)

Luu y that: day la rig XUONG + keyframe that trong Blender. Mesh chi la
hinh khoi don gian de thay duoc rig (capsule/box/cone) — muon dep thi
thay mesh bang model that roi skin lai (parent With Automatic Weights).
Don vi: met. Truc len: Z.
"""
import argparse
import math
import os
import sys

import bpy

# ---------------------------------------------------------------------------
# 1. Bone defs theo archetype — (ten, head(x,y,z), tail, parent)
#    (x = trai/phai, y = truoc/sau, z = cao; mat huong -Y, chuan Blender)
# ---------------------------------------------------------------------------
ARCHETYPES = {
    "quadruped": {
        "label": "Soi 4 chan — 26 xuong",
        "clip": "quad_gallop",
        "bones": [
            ("root", (0, 0, 0), (0, 0, 0.2), None),
            ("pelvis", (0, -0.32, 0.78), (0, 0, 0.80), "root"),
            ("spine", (0, -0.10, 0.79), (0, 0.10, 0.81), "pelvis"),
            ("chest", (0, 0, 0.80), (0, 0.32, 0.82), "spine"),
            ("neck", (0, 0.32, 0.82), (0, 0.44, 0.90), "chest"),
            ("head", (0, 0.44, 0.90), (0, 0.56, 0.98), "neck"),
            ("snout", (0, 0.56, 0.98), (0, 0.68, 0.94), "head"),
            ("ear_L", (-0.06, 0.48, 1.00), (-0.10, 0.48, 1.10), "head"),
            ("ear_R", (0.06, 0.48, 1.00), (0.10, 0.48, 1.10), "head"),
            ("tail_01", (0, -0.32, 0.78), (0, -0.52, 0.85), "pelvis"),
            ("tail_02", (0, -0.52, 0.85), (0, -0.72, 0.95), "tail_01"),
            ("tail_tip", (0, -0.72, 0.95), (0, -0.88, 1.02), "tail_02"),
            ("front_upper_L", (-0.14, 0.32, 0.80), (-0.14, 0.32, 0.45), "chest"),
            ("front_lower_L", (-0.14, 0.32, 0.45), (-0.14, 0.32, 0.12), "front_upper_L"),
            ("front_foot_L", (-0.14, 0.32, 0.12), (-0.14, 0.40, 0.04), "front_lower_L"),
            ("front_upper_R", (0.14, 0.32, 0.80), (0.14, 0.32, 0.45), "chest"),
            ("front_lower_R", (0.14, 0.32, 0.45), (0.14, 0.32, 0.12), "front_upper_R"),
            ("front_foot_R", (0.14, 0.32, 0.12), (0.14, 0.40, 0.04), "front_lower_R"),
            ("back_upper_L", (-0.14, -0.32, 0.78), (-0.14, -0.32, 0.42), "pelvis"),
            ("back_lower_L", (-0.14, -0.32, 0.42), (-0.14, -0.32, 0.10), "back_upper_L"),
            ("back_foot_L", (-0.14, -0.32, 0.10), (-0.14, -0.40, 0.04), "back_lower_L"),
            ("back_upper_R", (0.14, -0.32, 0.78), (0.14, -0.32, 0.42), "pelvis"),
            ("back_lower_R", (0.14, -0.32, 0.42), (0.14, -0.32, 0.10), "back_upper_R"),
            ("back_foot_R", (0.14, -0.32, 0.10), (0.14, -0.40, 0.04), "back_lower_R"),
        ],
    },
    "creature": {
        "label": "Rong — 26 xuong (canh 6 dot + duoi Spline)",
        "clip": "dragon_fly",
        "bones": [
            ("root", (0, 0, 0), (0, 0, 0.2), None),
            ("pelvis", (0, -0.08, 0.92), (0, 0.08, 1.10), "root"),
            ("spine", (0, 0.08, 1.10), (0, 0.08, 1.28), "pelvis"),
            ("chest", (0, 0.08, 1.28), (0, 0.08, 1.42), "spine"),
            ("neck", (0, 0.08, 1.42), (0, 0.20, 1.52), "chest"),
            ("head", (0, 0.20, 1.52), (0, 0.30, 1.60), "neck"),
            ("jaw", (0, 0.22, 1.54), (0, 0.34, 1.52), "head"),
            ("horn_L", (-0.05, 0.22, 1.58), (-0.12, 0.10, 1.72), "head"),
            ("horn_R", (0.05, 0.22, 1.58), (0.12, 0.10, 1.72), "head"),
            ("wing_base_L", (-0.15, 0, 1.32), (-0.45, -0.04, 1.40), "chest"),
            ("wing_mid_L", (-0.45, -0.04, 1.40), (-0.75, -0.06, 1.48), "wing_base_L"),
            ("wing_tip_L", (-0.75, -0.06, 1.48), (-1.05, -0.08, 1.52), "wing_mid_L"),
            ("wing_base_R", (0.15, 0, 1.32), (0.45, -0.04, 1.40), "chest"),
            ("wing_mid_R", (0.45, -0.04, 1.40), (0.75, -0.06, 1.48), "wing_base_R"),
            ("wing_tip_R", (0.75, -0.06, 1.48), (1.05, -0.08, 1.52), "wing_mid_R"),
            ("tail_01", (0, -0.08, 0.92), (0, -0.30, 0.80), "pelvis"),
            ("tail_02", (0, -0.30, 0.80), (0, -0.52, 0.66), "tail_01"),
            ("tail_03", (0, -0.52, 0.66), (0, -0.70, 0.52), "tail_02"),
            ("tail_tip", (0, -0.70, 0.52), (0, -0.85, 0.44), "tail_03"),
            ("leg_upper_L", (-0.12, -0.05, 0.90), (-0.14, -0.05, 0.50), "pelvis"),
            ("leg_lower_L", (-0.14, -0.05, 0.50), (-0.14, -0.05, 0.12), "leg_upper_L"),
            ("leg_foot_L", (-0.14, -0.05, 0.12), (-0.14, 0.05, 0.04), "leg_lower_L"),
            ("leg_upper_R", (0.12, -0.05, 0.90), (0.14, -0.05, 0.50), "pelvis"),
            ("leg_lower_R", (0.14, -0.05, 0.50), (0.14, -0.05, 0.12), "leg_upper_R"),
            ("leg_foot_R", (0.14, -0.05, 0.12), (0.14, 0.05, 0.04), "leg_lower_R"),
        ],
    },
    "object": {
        "label": "Drone co khi — 14 xuong (turret + 4 cang)",
        "clip": "drone_scan",
        "bones": [
            ("root", (0, 0, 0), (0, 0, 0.2), None),
            ("chassis", (0, 0, 1.05), (0, 0, 1.20), "root"),
            ("turret_yaw", (0, 0, 1.26), (0, 0, 1.34), "chassis"),
            ("muzzle", (0, 0, 1.30), (0, 0.50, 1.28), "turret_yaw"),
            ("sensor", (0, 0, 1.34), (0, -0.10, 1.44), "turret_yaw"),
            ("rotor", (0, 0, 1.20), (0, 0, 1.42), "chassis"),
            ("claw_FL", (-0.25, 0.25, 1.02), (-0.45, 0.45, 0.52), "chassis"),
            ("claw_FR", (0.25, 0.25, 1.02), (0.45, 0.45, 0.52), "chassis"),
            ("claw_BL", (-0.25, -0.25, 1.02), (-0.45, -0.45, 0.52), "chassis"),
            ("claw_BR", (0.25, -0.25, 1.02), (0.45, -0.45, 0.52), "chassis"),
            ("claw_tip_FL", (-0.45, 0.45, 0.52), (-0.55, 0.55, 0.30), "claw_FL"),
            ("claw_tip_FR", (0.45, 0.45, 0.52), (0.55, 0.55, 0.30), "claw_FR"),
            ("claw_tip_BL", (-0.45, -0.45, 0.52), (-0.55, -0.55, 0.30), "claw_BL"),
            ("claw_tip_BR", (0.45, -0.45, 0.52), (0.55, -0.55, 0.30), "claw_BR"),
        ],
    },
}


def parse_args(argv):
    p = argparse.ArgumentParser(description="Tao rig archetype (Blender 5.1, bpy)")
    p.add_argument("--archetype", default="quadruped",
                   choices=list(ARCHETYPES.keys()))
    p.add_argument("--format", default="fbx", choices=["fbx", "glb"])
    p.add_argument("--out", default="")
    p.add_argument("--frames", type=int, default=120)
    p.add_argument("--fps", type=int, default=30)
    return p.parse_args(argv)


def build_armature(spec, name):
    arm_data = bpy.data.armatures.new(name + "_Data")
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")
    created = {}
    for b_name, head, tail, parent in spec["bones"]:
        eb = arm_data.edit_bones.new(b_name)
        eb.head = head
        eb.tail = tail
        if parent:
            eb.parent = created[parent]
        created[b_name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def bake_clip(arm_obj, archetype, frames, fps):
    """Bake clip mac dinh that thanh keyframe (hoc solver cua mcpClaude.html,
    chuyen tu vi tri tuyet doi sang xoay xuong + location root)."""
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = frames
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    def key(bone, path, frame):
        if bone:
            bone.keyframe_insert(data_path=path, frame=frame)

    for f in range(0, frames + 1, 2):
        scene.frame_set(f)
        t = (f / frames) * math.pi * 2
        if archetype == "quadruped":
            # 4 chan lech pha (0 / 0.6 / PI / PI+0.6), lung nhun, duoi vay.
            phases = {"front_upper_L": 0.0, "front_upper_R": 0.6,
                      "back_upper_L": math.pi, "back_upper_R": math.pi + 0.6}
            for bone_name, ph in phases.items():
                b = pb.get(bone_name)
                if b:
                    b.rotation_euler[0] = math.sin(t * 2 + ph) * 0.55
                    key(b, "rotation_euler", f)
            root = pb.get("root")
            if root:
                root.location.z = abs(math.sin(t * 2)) * 0.07
                key(root, "location", f)
            tail = pb.get("tail_02")
            if tail:
                tail.rotation_euler[1] = math.sin(t * 3) * 0.35
                key(tail, "rotation_euler", f)
        elif archetype == "creature":
            flap = math.sin(t * 2)
            for side in ("L", "R"):
                base = pb.get(f"wing_base_{side}")
                mid = pb.get(f"wing_mid_{side}")
                tip = pb.get(f"wing_tip_{side}")
                if base:
                    base.rotation_euler[1] = (0.35 if side == "L" else -0.35) + flap * 0.30
                    key(base, "rotation_euler", f)
                if mid:
                    mid.rotation_euler[1] = (0.25 if side == "L" else -0.25) + flap * 0.35
                    key(mid, "rotation_euler", f)
                if tip:
                    tip.rotation_euler[1] = (0.20 if side == "L" else -0.20) + flap * 0.45
                    key(tip, "rotation_euler", f)
            root = pb.get("root")
            if root:
                root.location.z = math.cos(t * 2) * 0.09
                key(root, "location", f)
            for i, bn in enumerate(("tail_01", "tail_02", "tail_03", "tail_tip")):
                b = pb.get(bn)
                if b:
                    b.rotation_euler[1] = math.sin(t * 2 - i * 0.8) * (0.12 + i * 0.06)
                    key(b, "rotation_euler", f)
        else:  # object / drone_scan
            turret = pb.get("turret_yaw")
            if turret:
                turret.rotation_euler[2] = math.sin(t) * 0.8
                key(turret, "rotation_euler", f)
            root = pb.get("root")
            if root:
                root.location.z = math.sin(t * 2) * 0.08
                key(root, "location", f)
            rotor = pb.get("rotor")
            if rotor:
                rotor.rotation_euler[2] = t * 8
                key(rotor, "rotation_euler", f)
            for i, bn in enumerate(("claw_FL", "claw_FR", "claw_BL", "claw_BR")):
                b = pb.get(bn)
                if b:
                    b.rotation_euler[0] = math.sin(t * 2 + i) * 0.10
                    key(b, "rotation_euler", f)
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"[archetype_rigs] Da bake clip '{ARCHETYPES[archetype]['clip']}' "
          f"({frames + 1} frame, buoc 2) len {len(pb)} xuong.")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    spec = ARCHETYPES[args.archetype]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = f"StudioPro_{args.archetype.capitalize()}_Rig"
    arm = build_armature(spec, name)
    print(f"[archetype_rigs] {spec['label']} — {len(spec['bones'])} xuong.")
    bake_clip(arm, args.archetype, args.frames, args.fps)
    out = os.path.abspath(args.out) if args.out else os.path.abspath(
        f"{args.archetype}_rig.{args.format}")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    if args.format == "glb":
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB",
                                   use_selection=True)
    else:
        bpy.ops.export_scene.fbx(filepath=out, use_selection=True,
                                 bake_anim=True, add_leaf_bones=False)
    print(f"[archetype_rigs] XONG: {out} ({os.path.getsize(out)} byte).")
    print("[archetype_rigs] Mesh trong file la khoi don gian de thay rig; "
          "thay bang model that + skin lai neu muon dung that.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
