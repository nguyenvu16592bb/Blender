# -*- coding: utf-8 -*-
"""
claude_python_optimize.py — [v5.4 Claude Python] Template: toi uu mesh < 1 MB.
Giam tam giac bang Decimate (Collapse, ti le tuy chon), giam texture anh xuong
kich thuoc nho hon (neu co), roi xuat GLB nhe. In so do truoc/sau (verts, tris,
dung luong file) de kiem tra that.
Chay headless: blender --background --python claude_python_optimize.py -- --blend /duong/scene.blend --ratio 0.5 --tex 512 --out //optimized.glb
Neu khong truyen --blend: toi uu mesh dang chon trong scene hien tai.
Ghi chu: Decimate Collapse la heuristic — co the lam mat chi tiet nho; luon giu
ban goc, chi xuat file moi.
"""
import argparse
import os
import sys

import bpy


def parse_args(argv):
    p = argparse.ArgumentParser(description="Toi uu mesh < 1MB")
    p.add_argument("--blend", default="", help="File .blend mo truoc khi toi uu")
    p.add_argument("--mesh", default="", help="Ten mesh can toi uu (de trong = tat ca mesh)")
    p.add_argument("--ratio", type=float, default=0.5, help="Ti le tam giac giu lai (0.1..1.0)")
    p.add_argument("--tex", type=int, default=512, help="Kich thuoc texture toi da (px, 0 = giu nguyen)")
    p.add_argument("--out", default="//optimized.glb", help="Duong dan file GLB xuat ra")
    return p.parse_args(argv)


def mesh_stats(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    n_verts, n_tris = len(me.vertices), len(me.loop_triangles)
    ev.to_mesh_clear()
    return n_verts, n_tris


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        print("[opt] mo %s" % args.blend)
    ratio = max(0.05, min(1.0, args.ratio))

    targets = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if args.mesh:
        targets = [o for o in targets if o.name == args.mesh]
    if not targets:
        raise SystemExit("Khong tim thay mesh nao de toi uu")
    print("[opt] %d mesh, ti le giu tam giac = %.2f" % (len(targets), ratio))

    total_v0 = total_t0 = total_v1 = total_t1 = 0
    for obj in targets:
        v0, t0 = mesh_stats(obj)
        total_v0 += v0
        total_t0 += t0
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        mod = obj.modifiers.new(name="Decimate_Opt", type="DECIMATE")
        mod.ratio = ratio
        mod.decimate_type = "COLLAPSE"
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
        v1, t1 = mesh_stats(obj)
        total_v1 += v1
        total_t1 += t1
        print("[opt] %-24s verts %d -> %d, tris %d -> %d" % (obj.name, v0, v1, t0, t1))
    print("[opt] TONG: verts %d -> %d, tris %d -> %d" % (total_v0, total_v1, total_t0, total_t1))

    resized = 0
    if args.tex and args.tex > 0:
        for img in bpy.data.images:
            if img.size[0] > args.tex or img.size[1] > args.tex:
                img.scale(args.tex, args.tex)
                resized += 1
        print("[opt] giam %d texture ve <= %d px" % (resized, args.tex))

    out = bpy.path.abspath(args.out)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
    size = os.path.getsize(out)
    print("[opt] DONE — %s (%d byte = %.2f MB) %s" % (
        out, size, size / 1048576.0, "DAT <1MB" if size < 1048576 else "VAN TREN 1MB — giam ratio/them nua"))


if __name__ == "__main__":
    main()
