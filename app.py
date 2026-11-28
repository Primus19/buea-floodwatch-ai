"""FloodWatch research dashboard. No real emergency broadcasts."""
import json, os, sqlite3, threading, time, logging, base64
from live_sources import compare_models, gpm_catalog, satellite_image
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.request import urlopen, Request
from urllib.parse import urlencode, urlsplit
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
VERSION = "2.1.0"
ZONES = [
 {"id":"lower-farms","name":"Lower Farms","lat":4.170,"lon":9.220,"type":"Community"},
 {"id":"bokwaongo","name":"Bokwaongo","lat":4.160,"lon":9.230,"type":"Community"},
 {"id":"buea-town","name":"Buea-Town","lat":4.157,"lon":9.237,"type":"Community"},
 {"id":"bonduma","name":"Bonduma","lat":4.153,"lon":9.258,"type":"Community"},
 {"id":"bokwai","name":"Bokwai","lat":4.155,"lon":9.275,"type":"Community"},
 {"id":"molyko","name":"Molyko","lat":4.149,"lon":9.290,"type":"Community"},
 {"id":"muea","name":"Muea","lat":4.160,"lon":9.310,"type":"Community"},
 {"id":"upper-slope","name":"Mount Fako upper slopes","lat":4.193,"lon":9.192,"type":"Upstream model point"}
]
CURRENT = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code"
HOURLY = "precipitation,temperature_2m,relative_humidity_2m,wind_speed_10m,soil_moisture_0_to_1cm"
ROUTES = {"/","/map","/weather","/risk","/alerts","/response","/history","/evaluation","/integrations","/residents","/live"}
EVENTS = {"2023":{"start":"2023-03-15","end":"2023-03-21"},"2026":{"start":"2026-03-30","end":"2026-04-05"}}
def now(): return datetime.now(timezone.utc).isoformat()
def request_json(base, params):
    url=base+"?"+urlencode(params)
    with urlopen(Request(url,headers={"User-Agent":"BueaFloodWatch/2.0 (research demo)"}), timeout=22) as r:
        data=json.load(r)
    if isinstance(data,dict) and data.get("error"): raise ValueError("Provider error")
    return data
class Cache:
    def __init__(self,path):
        self.path=str(path)
        with self.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS feed (name TEXT PRIMARY KEY, payload TEXT NOT NULL, fetched REAL NOT NULL)")
        self.lock=threading.Lock()
        self.errors={}
    def db(self): return sqlite3.connect(self.path,timeout=10)
    def get(self,name,ttl):
        with self.db() as db:
            row=db.execute("SELECT payload,fetched FROM feed WHERE name=?",(name,)).fetchone()
        if not row: return {"status":"unavailable","data":None,"fetched_at":None,"error":self.errors.get(name,"Awaiting provider")}
        return {"status":"available" if time.time()-row[1]<ttl else "stale","data":json.loads(row[0]),"fetched_at":datetime.fromtimestamp(row[1],timezone.utc).isoformat(),"error":self.errors.get(name)}
    def refresh(self,name,fn):
        try:
            value=fn()
            with self.db() as db:
                db.execute("INSERT OR REPLACE INTO feed VALUES (?,?,?)",(name,json.dumps(value,allow_nan=False),time.time()))
            self.errors.pop(name,None)
        except Exception as exc:
            self.errors[name]="Provider request failed; no synthetic values substituted."
            logging.warning("Provider %s failed: %s",name,exc)
def forecast():
    d=request_json("https://api.open-meteo.com/v1/forecast",{
       "latitude":",".join(str(z["lat"]) for z in ZONES),
       "longitude":",".join(str(z["lon"]) for z in ZONES),
       "current":CURRENT,"hourly":HOURLY,"past_days":2,"forecast_days":4,"timezone":"Africa/Douala"})
    if not isinstance(d,list) or len(d)!=len(ZONES) or any("hourly" not in x for x in d):
        raise ValueError("Unexpected forecast format")
    return [{**z,"weather":w} for z,w in zip(ZONES,d)]
def historical(year):
    e=EVENTS[year]
    d=request_json("https://archive-api.open-meteo.com/v1/archive",{
      "latitude":4.157,"longitude":9.237,"start_date":e["start"],"end_date":e["end"],
      "daily":"precipitation_sum,temperature_2m_max","timezone":"Africa/Douala"})
    if "daily" not in d: raise ValueError("Missing archive")
    return d
def nasa(year):
    e=EVENTS[year]
    d=request_json("https://power.larc.nasa.gov/api/temporal/daily/point",{
      "latitude":4.157,"longitude":9.237,"start":e["start"].replace("-",""),"end":e["end"].replace("-",""),
      "parameters":"PRECTOTCORR,T2M","community":"AG","format":"JSON","time-standard":"UTC"})
    p=d["properties"]["parameter"]["PRECTOTCORR"]
    return {"days":[{"date":k[:4]+"-"+k[4:6]+"-"+k[6:],"rain":v if v>=0 else None} for k,v in sorted(p.items())],"source":"NASA POWER daily precipitation, coarse regional estimate"}
def worker(name,fn,interval):
    while True:
        if CACHE.get(name,interval)["status"]!="available": CACHE.refresh(name,fn)
        time.sleep(interval if CACHE.get(name,interval)["status"]=="available" else 300)
class Handler(BaseHTTPRequestHandler):
    def send(self,data,kind="application/json; charset=utf-8",status=200):
        if not isinstance(data,bytes): data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","strict-origin-when-cross-origin")
        self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass
    def do_GET(self):
        p=urlsplit(self.path).path
        try:
            if p=="/health":
                return self.send({"status":"ok","version":VERSION,"assets":True})
            if p=="/api/forecast":
                return self.send(CACHE.get("forecast",3600))
            if p=="/api/zones":
                return self.send({"zones":ZONES,"coordinates":"Approximate model sampling locations; not surveyed community boundaries."})
            if p.startswith("/api/history/"):
                year=p.split("/")[-1]
                if year not in EVENTS: return self.send({"error":"Unknown event"},status=404)
                return self.send({"archive":CACHE.get("archive"+year,86400*7),"nasa":CACHE.get("nasa"+year,86400*7)})
            if p=="/api/live":
                sat=CACHE.get("satellite_image",7200)
                meta={**sat,"data":{k:v for k,v in sat["data"].items() if k!="image_b64"} if sat["data"] else None}
                return self.send({"models":CACHE.get("model_compare",3600),"gpm_catalog":CACHE.get("gpm_catalog",3600),"imagery":meta,"server_time":now()})
            if p=="/api/live/satellite.png":
                sat=CACHE.get("satellite_image",7200)
                if not sat["data"]: return self.send({"error":"Satellite browse image unavailable"},status=503)
                return self.send(base64.b64decode(sat["data"]["image_b64"]),"image/png")
            if p=="/api/status":
                return self.send({"version":VERSION,"server_time":now(),"feeds":{k:{j:v for j,v in CACHE.get(k,3600 if k=="forecast" else 86400*7).items() if j!="data"} for k in ["forecast","archive2023","archive2026","nasa2023","nasa2026"]},"persistent":PERSISTENT,"broadcast_enabled":False})
            if p in ROUTES:
                return self.send((STATIC/"index.html").read_bytes(),"text/html; charset=utf-8")
            if p in {"/static/app.js","/static/styles.css","/static/live.js"}:
                return self.send((ROOT/p.lstrip("/")).read_bytes(),"text/javascript; charset=utf-8" if p.endswith(".js") else "text/css; charset=utf-8")
            return self.send({"error":"Not found"},status=404)
        except Exception:
            logging.exception("Request failed")
            return self.send({"error":"Application request failed"},status=500)
def start():
    global CACHE,PERSISTENT
    logging.basicConfig(level=logging.INFO)
    for f in ["index.html","app.js","styles.css","live.js"]:
        if not (STATIC/f).is_file(): raise RuntimeError("Missing frontend asset: "+f)
    data=Path(os.environ.get("DATA_DIR","/data"))
    PERSISTENT=data.is_dir() and os.path.ismount(data)
    if not data.is_dir(): data=ROOT/"data";data.mkdir(exist_ok=True)
    CACHE=Cache(data/"floodwatch.sqlite")
    threading.Thread(target=worker,args=("forecast",forecast,1800),daemon=True).start()
    for name,fn,interval in [("model_compare",compare_models,1800),("gpm_catalog",gpm_catalog,1800),("satellite_image",satellite_image,3600)]:
        threading.Thread(target=worker,args=(name,fn,interval),daemon=True).start()
    for y in EVENTS:
        for prefix,fn in [("archive",historical),("nasa",nasa)]:
            threading.Thread(target=worker,args=(prefix+y,lambda fn=fn,y=y:fn(y),86400*7),daemon=True).start()
    port=int(os.environ.get("PORT","8080"))
    logging.info("FloodWatch %s ready on port %s",VERSION,port)
    ThreadingHTTPServer(("0.0.0.0",port),Handler).serve_forever()
if __name__=="__main__": start()
