"""Check installer files against tracked source, independent of zlib version."""

from pathlib import Path
import base64, zlib, json, hashlib, re, html

root = Path(__file__).resolve().parents[1]
cmd = (root / "vnc/MMS_VNC.txt").read_text(encoding="ascii")
page = (root / "vnc/MMS_VNC.html").read_text(encoding="utf8")
assert html.escape(cmd) in page
blob = base64.b64decode(cmd.split(chr(34) * 3)[1])
assert hashlib.sha256(blob).hexdigest() in cmd
files = json.loads(zlib.decompress(blob))
assert set(files) == {"menu.sh", "menu.py", "mms.py", "selftest.py"}
for n, s in files.items():
    assert (root / n).read_text(encoding="utf8") == s, n
print("VNC payload matches source")
