import contextlib, io, tempfile, unittest,struct,zlib
from pathlib import Path
from frame_resume.core import png_dimensions,scan,ranges,frame_path,ensure_manifest,manifest_data,MANIFEST
from frame_resume.cli import main

def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
def png(w,h):
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,0,0,0,0))+chunk(b"IDAT",zlib.compress((b"\0"+b"\x7f"*w)*h))+chunk(b"IEND",b"")
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name)
    def tearDown(self):self.t.cleanup()
    def test_png(self):
        p=self.d/"f0001.png";p.write_bytes(png(2,3));self.assertEqual(png_dimensions(p),(2,3))
    def test_crc(self):
        b=bytearray(png(2,3));b[16]^=1;p=self.d/"bad.png";p.write_bytes(b)
        with self.assertRaisesRegex(ValueError,"CRC"):png_dimensions(p)
    def test_truncated(self):
        p=self.d/"bad.png";p.write_bytes(png(2,3)[:-4])
        with self.assertRaisesRegex(ValueError,"truncated"):png_dimensions(p)
    def test_missing_idat(self):
        p=self.d/"bad.png";p.write_bytes(png(2,3)[:33]+chunk(b"IEND",b""))
        with self.assertRaisesRegex(ValueError,"invalid PNG ending"):png_dimensions(p)
    def test_trailing_bytes(self):
        p=self.d/"bad.png";p.write_bytes(png(2,3)+b"garbage")
        with self.assertRaisesRegex(ValueError,"invalid PNG ending"):png_dimensions(p)
    def test_duplicate_ihdr(self):
        data=png(2,3);p=self.d/"bad.png";p.write_bytes(data[:33]+data[8:33]+data[33:])
        with self.assertRaisesRegex(ValueError,"duplicate IHDR"):png_dimensions(p)
    def test_split_idat(self):
        data=png(2,3);compressed=zlib.compress((b"\0"+b"\x7f"*2)*3);p=self.d/"ok.png"
        p.write_bytes(data[:33]+chunk(b"IDAT",compressed[:4])+chunk(b"IDAT",compressed[4:])+chunk(b"IEND",b""))
        self.assertEqual(png_dimensions(p),(2,3))
    def test_nonconsecutive_idat(self):
        data=png(2,3);compressed=zlib.compress((b"\0"+b"\x7f"*2)*3);p=self.d/"bad.png"
        p.write_bytes(data[:33]+chunk(b"IDAT",compressed[:4])+chunk(b"tEXt",b"key\0value")+chunk(b"IDAT",compressed[4:])+chunk(b"IEND",b""))
        with self.assertRaisesRegex(ValueError,"nonconsecutive IDAT"):png_dimensions(p)
    def test_scan_mixed(self):
        for i in (2,5):frame_path(self.d,i).write_bytes(png(2,3))
        frame_path(self.d,3).write_bytes(png(4,3))
        self.assertEqual(ranges(scan(self.d,1,6,2,3)),[(1,1),(3,4),(6,6)])
    def test_manifest(self):
        blend=self.d/"input.blend";blend.write_bytes(b"scene")
        out=self.d/"frames";m=manifest_data(blend,1,3,2,3,"f",4)
        ensure_manifest(out,m);ensure_manifest(out,m)
        blend.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError,"manifest differs"):
            ensure_manifest(out,manifest_data(blend,1,3,2,3,"f",4))
    def test_adopt_explicit(self):
        (self.d/"f0001.png").write_bytes(png(2,3))
        with self.assertRaisesRegex(ValueError,"without a render manifest"):ensure_manifest(self.d,{"v":1})
        ensure_manifest(self.d,{"v":1},True)
    def test_render_dry_run_checks_manifest_without_writing(self):
        blend=self.d/"scene.blend";blend.write_bytes(b"scene")
        out=self.d/"new";args=["render",str(out),"--blend",str(blend),"--first","1","--last","2","--width","2","--height","3","--dry-run"]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),0)
            self.assertFalse(out.exists())
            ensure_manifest(out,manifest_data(blend,1,2,2,3,"f",4))
            original=(out/MANIFEST).read_bytes()
            blend.write_bytes(b"changed")
            self.assertEqual(main(args),2)
            self.assertEqual((out/MANIFEST).read_bytes(),original)
    def test_render_dry_run_requires_explicit_adoption(self):
        blend=self.d/"scene.blend";blend.write_bytes(b"scene")
        out=self.d/"frames";out.mkdir();frame_path(out,1).write_bytes(png(2,3))
        args=["render",str(out),"--blend",str(blend),"--first","1","--last","2","--width","2","--height","3","--dry-run"]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),2)
            self.assertEqual(main(args+["--adopt"]),0)
        self.assertFalse((out/MANIFEST).exists())
    def test_invalid_thread_count_does_not_create_manifest(self):
        blend=self.d/"scene.blend";blend.write_bytes(b"scene")
        out=self.d/"invalid";args=["render",str(out),"--blend",str(blend),"--first","1","--last","2","--width","2","--height","3","--threads","-1"]
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args),2)
        self.assertFalse(out.exists())
    def test_prefix(self):
        with self.assertRaises(ValueError):frame_path(self.d,1,"../bad")
if __name__=="__main__":unittest.main()
