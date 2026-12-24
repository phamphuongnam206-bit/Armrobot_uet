import socket, threading, hashlib, base64, json, time, struct, sys, re, pathlib, subprocess, urllib.parse, tempfile, shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
FW = ROOT / 'firmware'
page_h = (FW / 'src/web_page.h').read_text(encoding='utf-8')
html = page_h.split('R"HTML(', 1)[1].rsplit(')HTML"', 1)[0].strip()
assert 'const SIM_CFG=null;' in html and html.endswith('</body></html>')
test_js = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')
import os
if os.environ.get('THROTTLE'):
    html = html.replace('<head>', '<head><script>{const si=window.setInterval;window.setInterval=(f,t,...a)=>si(f,Math.max(t,1000),...a)}</script>', 1)
PAGE = (html[:-len('</body></html>')] + test_js + '\n</body></html>').encode()
cfg_src = (ROOT / 'docs/web_preview.html').read_text(encoding='utf-8')
CFG = json.loads(re.search(r'const SIM_CFG=(\{.*?\});\n', cfg_src).group(1))
CFG.update(fw=982885, otaMax=1310720, otaTries=5, build='A', chip=9)
OTA_PASS, OTA_MAX_TRIES, OTA_LOCK_S = '2712', 5, 60

T0 = time.time()
L = threading.Lock()
S = dict(clients=[], rx=[], silent_until=0.0, down_until=0.0, ota_busy=False, moving=False,
         be=1, fails=0, locked=False, lock_until=0.0, got=None, conns=0, refused=0, msg='')
done = threading.Event()
result = []
pose = [90, 90, 90, 90, 90, 75]

def us_of(i, a):
    s = CFG['servos'][i]
    return round(s['pmin'] + (s['pmax'] - s['pmin']) * a / 180)

def ms(): return round((time.time() - T0) * 1000)

def auth(pw):
    now = time.time()
    if S['locked'] and S['lock_until'] > now:
        return 423, str(int(S['lock_until'] - now + 0.999))
    S['locked'] = False
    if pw != OTA_PASS:
        S['fails'] += 1
        if S['fails'] >= OTA_MAX_TRIES:
            S['fails'] = 0; S['locked'] = True; S['lock_until'] = now + OTA_LOCK_S
            return 423, str(OTA_LOCK_S)
        return 403, str(OTA_MAX_TRIES - S['fails'])
    S['fails'] = 0
    return 200, 'ok'

def ota_check(pw):
    code, msg = auth(pw)
    if code != 200: return code, msg
    if S['ota_busy']: return 409, 'busy'
    if S['moving']: return 409, 'moving'
    return 200, 'ok'

def state_json():
    m, S['msg'] = S['msg'], ''
    us = [us_of(i, a) for i, a in enumerate(pose)]
    return json.dumps(dict(u=us, ut=us, a=pose, t=pose, rec=0, play=0, estop=0, pca=1, n=0, pi=0, ps=0, spd=100, cd=0,
                           be=S['be'], co=[0] * 6, park=0, ota=1 if S['ota_busy'] else 0, r=0, z=290, msg=m))

def link_json():
    with L: cl = list(S['clients'])
    return json.dumps({'wifi': {'ssid': 'RobotArm', 'n': len(cl), 'sta': [[c.ip, -58] for c in cl], 'web': len(cl),
                                'up': int(time.time() - T0)}})

class Client:
    def __init__(self, conn, ip): self.conn, self.ip, self.wl, self.open = conn, ip, threading.Lock(), True
    def send(self, text, force=False):
        if not self.open or (time.time() < S['silent_until'] and not force): return
        d = text.encode()
        h = bytes([0x81]) + (bytes([len(d)]) if len(d) < 126 else bytes([126]) + struct.pack('>H', len(d)) if len(d) < 65536 else bytes([127]) + struct.pack('>Q', len(d)))
        try:
            with self.wl: self.conn.sendall(h + d)
        except OSError: self.open = False
    def close(self):
        if not self.open: return
        try:
            with self.wl: self.conn.sendall(b'\x88\x02\x03\xe8')
        except OSError: pass
        self.open = False
        try: self.conn.shutdown(socket.SHUT_RDWR)
        except OSError: pass

def broadcast(text):
    with L: cl = list(S['clients'])
    for c in cl: c.send(text)

def respond(conn, code, body, ctype='text/plain; charset=utf-8'):
    if isinstance(body, str): body = body.encode()
    reason = {200: 'OK', 400: 'Bad Request', 403: 'Forbidden', 404: 'Not Found', 409: 'Conflict', 423: 'Locked', 500: 'Error', 503: 'Unavailable'}.get(code, 'X')
    conn.sendall(f'HTTP/1.1 {code} {reason}\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n'.encode() + body)

def ws_session(conn, f, hd, ip):
    acc = base64.b64encode(hashlib.sha1((hd['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
    conn.sendall(f'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {acc}\r\n\r\n'.encode())
    c = Client(conn, ip)
    with L: S['clients'].append(c); S['conns'] += 1
    c.send(json.dumps({'cfg': CFG})); c.send(json.dumps({'you': ip})); c.send(state_json())
    try:
        while c.open:
            b = f.read(2)
            if len(b) < 2: break
            op, n = b[0] & 15, b[1] & 127
            if n == 126: n = struct.unpack('>H', f.read(2))[0]
            elif n == 127: n = struct.unpack('>Q', f.read(8))[0]
            mk = f.read(4) if b[1] & 128 else b'\0\0\0\0'
            d = bytes(x ^ mk[i % 4] for i, x in enumerate(f.read(n)))
            if op == 8: break
            if op == 1:
                with L: S['rx'].append([ms(), d.decode()])
    except OSError: pass
    c.open = False
    with L:
        if c in S['clients']: S['clients'].remove(c)

def restart():
    time.sleep(1.0)
    with L: cl = list(S['clients'])
    S['down_until'] = time.time() + 3.0
    for c in cl: c.close()
    CFG['build'] = 'B'
    S.update(fails=0, locked=False, ota_busy=False)

def upload(conn, f, hd, q):
    n = int(hd.get('content-length', 0)); left = n
    bnd = b'--' + re.search(r'boundary=(.+)', hd['content-type']).group(1).encode()
    buf = b''; code, msg, started = None, None, False
    while left:
        chunk = f.read(min(8192, left)); left -= len(chunk); buf += chunk
        if code is None and b'\r\n\r\n' in buf:
            code, msg = ota_check(q.get('pw', [None])[0])
            if code == 200:
                body = buf.split(b'\r\n\r\n', 1)[1]
                if not body or body[0] != 0xE9: code, msg = 400, 'bad'
                else:
                    S['ota_busy'] = started = True; S['msg'] = 'Dang nap firmware - dung tat nguon'; broadcast(state_json())
        if started: time.sleep(0.05)
    S['read_ms'] = ms()
    data = buf.split(b'\r\n\r\n', 1)[1].rsplit(b'\r\n' + bnd, 1)[0] if b'\r\n\r\n' in buf else b''
    if code == 200:
        S['got'] = dict(len=len(data), sha1=hashlib.sha1(data).hexdigest(), end=S['read_ms'])
        S['ota_busy'] = False; S['msg'] = 'Nap xong - ESP32 dang khoi dong lai'; broadcast(state_json())
        respond(conn, 200, 'ok'); threading.Thread(target=restart, daemon=True).start()
    else:
        respond(conn, code or 400, msg or 'nofile')

def handle(conn, addr):
    try:
        f = conn.makefile('rb')
        line = f.readline().decode()
        if not line: return
        method, target = line.split(' ')[:2]
        hd = {}
        while True:
            l = f.readline().decode()
            if l in ('\r\n', '\n', ''): break
            k, v = l.split(':', 1); hd[k.strip().lower()] = v.strip()
        u = urllib.parse.urlsplit(target); q = urllib.parse.parse_qs(u.query, keep_blank_values=True); p = u.path
        now = time.time()
        if not p.startswith('/mock/') and (now < S['down_until'] or (p == '/ws' and now < S['silent_until'])):
            S['refused'] += 1; return
        if p == '/ws': return ws_session(conn, f, hd, addr[0])
        if p == '/': return respond(conn, 200, PAGE, 'text/html; charset=utf-8')
        if p == '/ota': c, m = ota_check(q.get('pw', [None])[0]); return respond(conn, c, m)
        if p == '/update' and method == 'POST': return upload(conn, f, hd, q)
        if p == '/mock/silence': S['silent_until'] = time.time() + int(q['ms'][0]) / 1000; return respond(conn, 200, 'ok')
        if p == '/mock/phone': return respond(conn, 200, '<!DOCTYPE html><html><body style="margin:0;background:#444"><iframe src="/" style="width:390px;height:844px;border:0;display:block"></iframe></body></html>', 'text/html; charset=utf-8')
        if p == '/mock/stream':
            def st(n=int(q['n'][0]), dt=int(q['ms'][0]) / 1000):
                for _ in range(n): broadcast(state_json()); time.sleep(dt)
            threading.Thread(target=st, daemon=True).start(); return respond(conn, 200, 'ok')
        if p == '/mock/be': S['be'] = int(q['v'][0]); broadcast(state_json()); return respond(conn, 200, 'ok')
        if p == '/mock/moving': S['moving'] = q['v'][0] == '1'; return respond(conn, 200, 'ok')
        if p == '/mock/rx':
            with L: return respond(conn, 200, json.dumps(dict(now=ms(), rx=S['rx'], conns=S['conns'], refused=S['refused'], got=S['got'])), 'application/json')
        if p == '/mock/result':
            result.append(f.read(int(hd.get('content-length', 0))).decode()); respond(conn, 200, 'ok'); done.set(); return
        respond(conn, 404, 'not found')
    except Exception as e:
        print('loi server:', repr(e), file=sys.stderr)
    finally:
        try: conn.close()
        except OSError: pass

def pusher():
    while not done.is_set():
        time.sleep(1.0)
        broadcast(link_json())

srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192); srv.bind(('127.0.0.1', 0)); srv.listen(32)
port = srv.getsockname()[1]
def acceptor():
    while True:
        c, a = srv.accept(); threading.Thread(target=handle, args=(c, a), daemon=True).start()
threading.Thread(target=acceptor, daemon=True).start()
threading.Thread(target=pusher, daemon=True).start()
prof = tempfile.mkdtemp()
shot = os.environ.get('SHOT')
extra = [f'--screenshot={shot}', '--window-size=' + os.environ.get('WIN', '1280,900'), '--hide-scrollbars', '--virtual-time-budget=' + os.environ.get('VTB', '8000')] if shot else []
edge = subprocess.Popen(['/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', '--headless=new', '--disable-gpu', '--no-first-run',
                         f'--user-data-dir={prof}', *extra, f'http://127.0.0.1:{port}/' + ('mock/phone' if os.environ.get('PHONE') else '')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if shot:
    edge.wait(120); done.set(); result.append('chup xong: ' + shot)
ok = done.wait(float(sys.argv[2]) if len(sys.argv) > 2 else 150)
edge.terminate()
try: edge.wait(10)
except subprocess.TimeoutExpired: edge.kill()
shutil.rmtree(prof, ignore_errors=True)
print(result[0] if ok else 'HET GIO - khong nhan duoc ket qua')
