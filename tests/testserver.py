import http.server, time, json, os
store={}
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'),**k)
    def log_message(s,*a): pass
    def do_GET(s):
        if s.path.startswith('/fs/?list='):
            pre=s.path[len('/fs/?list='):]; import urllib.parse; pre=urllib.parse.unquote(pre)
            names=[k[len(pre):] for k in store if k.startswith(pre)]
            s.send_response(200); s.end_headers(); s.wfile.write(json.dumps(names).encode()); return
        if s.path.startswith('/fs/'):
            k=s.path[4:]; v=store.get(k,(b'',0))
            s.send_response(200); s.send_header('X-Mod',str(v[1])); s.end_headers(); s.wfile.write(v[0]); return
        super().do_GET()
    def do_PUT(s):
        k=s.path[4:]; n=int(s.headers['Content-Length']); store[k]=(s.rfile.read(n),int(time.time()*1000))
        s.send_response(200); s.end_headers()
    def do_DELETE(s):
        store.pop(s.path[4:], None); s.send_response(200); s.end_headers()
http.server.ThreadingHTTPServer(('0.0.0.0',8765),H).serve_forever()
