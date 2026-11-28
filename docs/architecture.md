# Buea FloodWatch AI v2
Public research demo. Not an official warning service. No telecom delivery, real subscriptions or real evacuation instructions.
## Data
Eight approximate sampling points (seven communities plus upper slopes). Open-Meteo forecast model and historical archive; NASA POWER daily precipitation for two proposal-reported events. NASA POWER is coarse regional data, not GPM IMERG. Cached with SQLite; stale data explicitly labeled. No synthetic values. Background weather ingestion every 30 min, history cached 7 days. Map tile attribution provided. Locations require municipal verification.
## Operations
Run python app.py; PORT defaults to 8080. Mount /data for durable cache. /health checks process and asset startup. /api/status exposes feed freshness. No secrets or citizen records in source.
## Validation
Harris County FWS (harriscountyfws.org), NOAA NWPS (water.noaa.gov), USGS National Water Dashboard (dashboard.waterdata.usgs.gov), USGS FIM (apps.usgs.gov/fim/) informed map and site workflow. US systems have actual gauges and validated inundation products; Buea does not yet.
Pending: authorized Earth Engine, GPM/IMERG, Sentinel-1 SAR pipeline, Council GIS, PostGIS, trained/validated model, OpenAI and telecom accounts, authentication and real deployment approval.

## Version 2.1 live data extension
ECMWF IFS and NOAA GFS comparison retrieved through Open-Meteo. NASA CMR granule metadata for IMERG Early Run V07 and NASA GIBS IMERG browse imagery are separate feeds. Metadata and visualizations are not quantitative GPM pixel ingestion. Image requested time can differ from the nearest returned layer time; blank imagery cannot establish absence of rainfall. Satellite data latency is material (typically about four hours for IMERG Early, longer for browse imagery). All feeds fail closed; no emergency broadcasts. /live and /api/live expose this distinction.
