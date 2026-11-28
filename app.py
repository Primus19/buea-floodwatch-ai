import os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.request,time
from pathlib import Path
cache=None
stamp=0
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  global cache,stamp
  status=200
  kind='text/html; charset=utf-8'
  if self.path=='/health': data=b'OK';kind='text/plain'
  elif self.path=='/api/weather':
   kind='application/json'
   try:
    if cache is None or time.time()-stamp>1800:
     url='https://api.open-meteo.com/v1/forecast?latitude=4.17,4.16,4.157,4.153,4.155,4.149,4.16&longitude=9.22,9.23,9.237,9.258,9.275,9.29,9.31&current=temperature_2m,precipitation&hourly=precipitation&forecast_days=2&timezone=Africa%2FDouala'
     with urllib.request.urlopen(url,timeout=20) as r: cache=r.read();stamp=time.time()
    data=cache
   except Exception: status=503;data=b'{"error":"Weather feed unavailable"}'
  else: data=(os.environ.get('APP_HTML') or (Path(__file__).resolve().parent / 'static/index.html').read_text()).encode()
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
