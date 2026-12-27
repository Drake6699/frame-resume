"""Dependency-free PNG integrity checking and render planning."""
from __future__ import annotations

import hashlib
import json
import os
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MANIFEST = ".frame-resume.json"

@dataclass(frozen=True)
class FrameState:
    frame: int
    path: Path
    valid: bool
    reason: str

def png_dimensions(path: Path) -> tuple[int, int]:
    """Check PNG signature, each chunk CRC, required chunks and end marker.

    This detects truncated/corrupted files without importing an image decoder.
    It does not validate the decoded pixel stream or alpha semantics.
    """
    width = height = 0
    seen_idat = False
    idat_finished = False
    with path.open("rb") as f:
        if f.read(8) != PNG_MAGIC:
            raise ValueError("not a PNG")
        while True:
            header = f.read(8)
            if len(header) != 8:
                raise ValueError("truncated chunk header")
            length, typ = struct.unpack(">I4s", header)
            if length > 256 * 1024 * 1024:
                raise ValueError("unreasonably large PNG chunk")
            data = f.read(length)
            crc = f.read(4)
            if len(data) != length or len(crc) != 4:
                raise ValueError("truncated chunk")
            if zlib.crc32(typ + data) & 0xffffffff != struct.unpack(">I", crc)[0]:
                raise ValueError("CRC mismatch: " + typ.decode("ascii", "replace"))
            if not width:
                if typ != b"IHDR" or length != 13:
                    raise ValueError("missing IHDR")
                width, height = struct.unpack(">II", data[:8])
                if width <= 0 or height <= 0:
                    raise ValueError("invalid dimensions")
            elif typ == b"IHDR":
                raise ValueError("duplicate IHDR")
            elif typ == b"IDAT":
                if idat_finished:
                    raise ValueError("nonconsecutive IDAT")
                seen_idat = True
            elif typ == b"IEND":
                if length or not seen_idat or f.read(1):
                    raise ValueError("invalid PNG ending")
                return width, height
            elif seen_idat:
                idat_finished = True

def frame_path(directory: Path, frame: int, prefix: str = "f", digits: int = 4) -> Path:
    if not 1 <= digits <= 12 or not prefix or "/" in prefix or "\\" in prefix or "\x00" in prefix:
        raise ValueError("invalid prefix or padding")
    return directory / f"{prefix}{frame:0{digits}d}.png"

def scan(directory: Path, first: int, last: int, width: int, height: int,
         prefix: str = "f", digits: int = 4) -> list[FrameState]:
    if first < 0 or last < first or last-first > 1_000_000 or width <= 0 or height <= 0:
        raise ValueError("invalid frame range or dimensions")
    states = []
    for num in range(first,last+1):
        p = frame_path(directory, num, prefix, digits)
        try:
            actual = png_dimensions(p)
            if actual != (width, height):
                raise ValueError(f"wrong dimensions {actual[0]}x{actual[1]}")
            states.append(FrameState(num, p, True, "ok"))
        except FileNotFoundError:
            states.append(FrameState(num, p, False, "missing"))
        except (ValueError, OSError) as exc:
            states.append(FrameState(num, p, False, str(exc)))
    return states

def ranges(states: list[FrameState]) -> list[tuple[int,int]]:
    """Collapse missing or corrupt frames to inclusive contiguous ranges."""
    groups: list[tuple[int,int]] = []
    for state in states:
        if state.valid:
            continue
        f = state.frame
        if groups and groups[-1][1] + 1 == f:
            groups[-1] = (groups[-1][0], f)
        else:
            groups.append((f, f))
    return groups

def digest(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def manifest_data(blend: Path, first: int, last: int, width: int,height: int,
                  prefix: str,digits: int) -> dict:
    return dict(version=1,blend_sha256=digest(blend),first=first,last=last,
                width=width,height=height,prefix=prefix,digits=digits)

def ensure_manifest(directory: Path, expected: dict, allow_new: bool = False,
                    dry_run: bool = False) -> None:
    """Guard against mixing old frames; dry runs validate without writing."""
    p=directory/MANIFEST
    if p.exists():
        with p.open() as f:
            old=json.load(f)
        if old != expected:
            raise ValueError("render manifest differs: choose a new output directory")
        return
    if directory.exists() and any(directory.glob("*.png")) and not allow_new:
        raise ValueError("PNG files without a render manifest; use a new directory or explicit --adopt")
    if dry_run:
        return
    directory.mkdir(parents=True,exist_ok=True)
    temp=directory/(MANIFEST+".tmp")
    with temp.open("w") as f:
        json.dump(expected,f,indent=2,sort_keys=True);f.write("\n")
    os.replace(temp,p)
