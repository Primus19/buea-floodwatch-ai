"""Live external feeds. Catalog availability and satellite imagery are not local rain gauges."""
import base64,json
from datetime import datetime,timezone,timedelta
from urllib.parse import urlencode
from urllib.request import Request,urlopen

AGENT="BueaFloodWatch/2.1 (noncommercial weather research)"
def get_json(url,params):
    with urlopen(Request(url+"?"+urlencode(params),headers={"User-Agent":AGENT,"Accept":"application/json"}),timeout=25) as r:
        d=json.load(r)
    if isinstance(d,dict) and d.get("error"): raise ValueError("Provider error")
    return d

def compare_models():
    d=get_json("https://api.open-meteo.com/v1/forecast",{
        "latitude":"4.157,4.193","longitude":"9.237,9.192","hourly":"precipitation",
        "models":"ecmwf_ifs,gfs_seamless","forecast_days":3,"timezone":"Africa/Douala"})
    if not isinstance(d,list) or len(d)!=2: raise ValueError("Invalid forecast shape")
    keys=("precipitation_ecmwf_ifs","precipitation_gfs_seamless")
    for item in d:
        h=item["hourly"]
        if not h["time"] or any(len(h[k])!=len(h["time"]) for k in keys): raise ValueError("Incomplete model comparison")
    return {"source":"ECMWF IFS and NOAA GFS via Open-Meteo","locations":[{"name":n,"data":v} for n,v in zip(("Buea-Town","Mount Fako upper slopes"),d)]}

def gpm_catalog():
    d=get_json("https://cmr.earthdata.nasa.gov/search/granules.json",{
      "short_name":"GPM_3IMERGHHE","version":"07","sort_key":"-start_date","page_size":1})
    e=d["feed"]["entry"][0]
    # CMR is metadata only, not a precipitation measurement.
    return {"source":"NASA Earthdata CMR","dataset":"GPM IMERG Early Run V07","granule_id":e["producer_granule_id"],
      "time_start":e["time_start"],"time_end":e["time_end"],"catalog_updated":e.get("updated"),
      "spatial_resolution":"0.1 degree (~10 km)","temporal_resolution":"30 minutes","type":"catalog metadata only"}

def satellite_image():
    # GIBS public browse imagery is published after IMERG itself. Request an earlier half-hour
    # and do not infer precipitation from pixel colors or assert exact observation time.
    e=gpm_catalog()
    end=datetime.fromisoformat(e["time_start"].replace("Z","+00:00"))
    requested=(end-timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    params={"SERVICE":"WMS","REQUEST":"GetMap","VERSION":"1.1.1","LAYERS":"IMERG_Rain_Rate","STYLES":"",
      "SRS":"EPSG:4326","BBOX":"8.55,3.6,9.95,4.85","WIDTH":"560","HEIGHT":"500",
      "FORMAT":"image/png","TRANSPARENT":"TRUE","TIME":requested}
    url="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?"+urlencode(params)
    with urlopen(Request(url,headers={"User-Agent":AGENT}),timeout=28) as r:
        image=r.read(2000001)
        content=r.headers.get("Content-Type","")
    if not image.startswith(b"\x89PNG\r\n\x1a\n") or len(image)>2000000 or "image/png" not in content.lower():
        raise ValueError("No valid GIBS PNG returned")
    return {"source":"NASA GIBS IMERG_Rain_Rate","requested_time":requested,"bounds":[[3.6,8.55],[4.85,9.95]],
      "image_b64":base64.b64encode(image).decode("ascii"),"type":"browse imagery, not quantitative ingestion"}
