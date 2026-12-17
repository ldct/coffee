import sys, json, time, subprocess, base64, urllib.request, websocket
url, out, wait = sys.argv[1], sys.argv[2], float(sys.argv[3])
p = subprocess.Popen(['/headless-shell/headless-shell','--no-sandbox','--headless','--use-gl=angle','--use-angle=swiftshader-webgl',
  '--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist','--window-size=1280,760','--remote-debugging-port=9333','about:blank'],
  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try: tabs = json.load(urllib.request.urlopen('http://127.0.0.1:9333/json')); break
    except Exception: time.sleep(0.2)
ws = websocket.create_connection([t for t in tabs if t['type']=='page'][0]['webSocketDebuggerUrl'], suppress_origin=True)
n = 0
def send(m, **params):
    global n; n += 1; ws.send(json.dumps({'id': n, 'method': m, 'params': params}))
    while True:
        d = json.loads(ws.recv())
        if d.get('id') == n: return d.get('result', {})
send('Page.navigate', url=url); time.sleep(wait)
for js in sys.argv[4:]:
    print(send('Runtime.evaluate', expression=js, awaitPromise=True, returnByValue=True).get('result', {}).get('value')); time.sleep(3)
open(out, 'wb').write(base64.b64decode(send('Page.captureScreenshot', format='png')['data']))
p.kill()
