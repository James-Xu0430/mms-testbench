from pathlib import Path
import base64, zlib, json, hashlib, textwrap, html

ROOT = Path(__file__).resolve().parents[1]
files = {
    name: (ROOT / name).read_text(encoding="utf8")
    for name in ["mms.py", "selftest.py", "menu.py", "menu.sh"]
}
payload = zlib.compress(json.dumps(files, ensure_ascii=False).encode(), 9)
b64 = "\n".join(textwrap.wrap(base64.b64encode(payload).decode(), 76))
s = '''python3 - <<'MMS_INSTALL' && bash "$HOME/MMS_Desk/menu.sh"
import base64,hashlib,json,sys,zlib
from pathlib import Path
if sys.version_info < (3,7):sys.exit('Need Python 3.7+')
b=base64.b64decode("""
%s
""")
if hashlib.sha256(b).hexdigest()!='%s':sys.exit('Incomplete paste. Retry.')
files=json.loads(zlib.decompress(b).decode())
d=Path.home()/'MMS_Desk'
d.mkdir(exist_ok=True)
for name,text in files.items():
    p=d/name
    if p.exists() and p.read_bytes()!=text.encode():sys.exit('Existing file differs: '+str(p))
for name,text in files.items():
    p=d/name
    if not p.exists():
        with p.open('x',encoding='utf8') as f:f.write(text)
for name in ['dut','runs']:(d/name).mkdir(exist_ok=True)
print('MMS ready:',d)
MMS_INSTALL
''' % (
    b64,
    hashlib.sha256(payload).hexdigest(),
)
(ROOT / "vnc/MMS_VNC.txt").write_bytes(s.encode("ascii"))
page = (
    """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MMS · 远程测试台</title><style>body{background:#f4f7fa;color:#142c41;font:17px/1.7 system-ui;margin:5vh auto;padding:0 5vw;max-width:840px}section{background:white;padding:24px;border-radius:16px;margin:18px 0}button{background:#006855;color:white;font:bold 17px system-ui;border:none;border-radius:8px;padding:12px 18px;cursor:pointer}button:hover{background:#004c40}textarea{display:block;width:100%;box-sizing:border-box;font:14px/1.5 monospace;margin:14px 0;padding:10px;border:1px solid #ccd8df;border-radius:8px}small,summary{color:#216756}h1,h2{line-height:1.3}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}output{margin-left:12px}</style><small>数字 VLSI　/　MMS　/　ALPS</small><h1>远程测试台</h1><p>在本机复制，在 TEDHub 剪贴板点「发送到远程」，然后到黑色终端右键粘贴并按回车。首次运行只在个人目录创建 MMS_Desk，不联网，不需要密码。脚本内容可在页面底部展开查看。</p><section><h2>首次安装并打开菜单</h2><button onclick="copyIt(1)">复制完整安装命令</button><output id="o1"></output><textarea readonly rows="4" id="t1">"""
    + html.escape(s)
    + """</textarea>安装后输入 1 跑教程反相器。看到 ALPS OK 后输入 2 导入组员网表，输入 3 初测。若终端停在 &gt; 且没有菜单，按 Ctrl+C 后重新完整粘贴。</section><section><h2>下次启动</h2><button onclick="copyIt(2)">复制启动命令</button><output id="o2"></output><textarea id="t2" rows="1" readonly>bash ~/MMS_Desk/menu.sh</textarea>原始网表放在 ~/MMS_Desk/dut/，每次运行结果保存在 ~/MMS_Desk/runs/。首次默认高有效复位、1.0 V、5000 ps，可按 8 修改。9 仅预览。面积为估算值。</section><details><summary>查看安装包内全部源码</summary>"""
    + "".join(
        "<h3>" + k + "</h3><pre>" + html.escape(v) + "</pre>" for k, v in files.items()
    )
    + """</details><script>async function copyIt(n){let a=document.getElementById('t'+n),o=document.getElementById('o'+n);a.focus();a.select();try{await navigator.clipboard.writeText(a.value);o.textContent='已复制，请发送到远程'}catch(e){o.textContent=document.execCommand('copy')?'已复制':'已选中，请按 Ctrl+C'}}</script></html>"""
)
(ROOT / "vnc/MMS_VNC.html").write_bytes(page.encode("utf8"))
print(len(s))
