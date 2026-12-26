"""Executed inside Blender using -P. Render individual frames atomically."""
import argparse
import os
import sys
from pathlib import Path
import bpy

args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
p=argparse.ArgumentParser()
p.add_argument("--output",required=True);p.add_argument("--prefix",required=True)
p.add_argument("--digits",required=True,type=int);p.add_argument("--first",required=True,type=int)
p.add_argument("--last",required=True,type=int);p.add_argument("--width",required=True,type=int)
p.add_argument("--height",required=True,type=int)
a=p.parse_args(args)
scene=bpy.context.scene
scene.render.image_settings.file_format="PNG"
scene.render.resolution_x=a.width;scene.render.resolution_y=a.height
scene.render.resolution_percentage=100
for f in range(a.first,a.last+1):
    final=Path(a.output)/f"{a.prefix}{f:0{a.digits}d}.png"
    temp=final.with_name(final.stem+".partial.png")
    scene.frame_set(f)
    scene.render.filepath=str(temp)
    bpy.ops.render.render(write_still=True)
    os.replace(temp,final)
    print(f"FRAME_RESUME_DONE {f}",flush=True)
