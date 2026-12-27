"""Command line interface — no shell evaluation or external services."""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
from pathlib import Path
from .core import scan,ranges,manifest_data,ensure_manifest

def parser():
    p=argparse.ArgumentParser(prog="frame-resume",description="Safely resume a Blender PNG image-sequence render.")
    s=p.add_subparsers(dest="command",required=True)
    for command in ("scan","render"):
        q=s.add_parser(command)
        q.add_argument("directory",type=Path)
        q.add_argument("--first",type=int,required=True);q.add_argument("--last",type=int,required=True)
        q.add_argument("--width",type=int,required=True);q.add_argument("--height",type=int,required=True)
        q.add_argument("--prefix",default="f");q.add_argument("--digits",type=int,default=4)
        if command=="scan":q.add_argument("--json",action="store_true")
        else:
            q.add_argument("--blend",type=Path,required=True)
            q.add_argument("--blender",default="blender")
            q.add_argument("--threads",type=int,default=0)
            q.add_argument("--adopt",action="store_true",help="Explicitly adopt a pre-existing sequence; you assert scene matches.")
            q.add_argument("--dry-run",action="store_true")
    return p

def main(argv=None):
    a=parser().parse_args(argv)
    try:
        states=scan(a.directory,a.first,a.last,a.width,a.height,a.prefix,a.digits)
        todo=ranges(states)
        if a.command=="scan":
            result=dict(total=len(states),valid=sum(s.valid for s in states),missing_or_invalid=len([s for s in states if not s.valid]),ranges=todo,issues=[dict(frame=s.frame,reason=s.reason) for s in states if not s.valid])
            if a.json:print(json.dumps(result,indent=2))
            else:
                print(f"{result['valid']}/{result['total']} verified PNG frames; {result['missing_or_invalid']} need render")
                if todo:print("Render ranges: "+", ".join(f"{x}-{y}" for x,y in todo))
            return int(bool(todo))
        if not a.blend.is_file():raise ValueError("blend file does not exist")
        expected=manifest_data(a.blend,a.first,a.last,a.width,a.height,a.prefix,a.digits)
        if a.threads <0:raise ValueError("thread count cannot be negative")
        ensure_manifest(a.directory,expected,a.adopt,dry_run=a.dry_run)
        if a.dry_run:
            print("Would render:",todo);return 0
        worker=Path(__file__).with_name("blender_worker.py")
        # One Blender process per contiguous missing span, never overwriting verified frames.
        for f,l in todo:
            cmd=[a.blender,"-b",str(a.blend.resolve()),"--python-exit-code","1"]
            if a.threads:cmd+=["-t",str(a.threads)]
            cmd+=["-P",str(worker),"--","--output",str(a.directory.resolve()),"--prefix",a.prefix,"--digits",str(a.digits),"--first",str(f),"--last",str(l),"--width",str(a.width),"--height",str(a.height)]
            subprocess.run(cmd,check=True)
        remaining=ranges(scan(a.directory,a.first,a.last,a.width,a.height,a.prefix,a.digits))
        print("Complete" if not remaining else f"Unverified ranges: {remaining}")
        return int(bool(remaining))
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print(f"frame-resume: {exc}",file=sys.stderr);return 2

if __name__=="__main__":
    raise SystemExit(main())
