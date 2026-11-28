# Buea FloodWatch AI
A municipal flood preparedness and weather intelligence research prototype for Buea, Cameroon.
## Run locally
Requires Python 3.12 or compatible Python 3.10+. Run `python app.py` and visit http://localhost:8080. No package installation required. External feeds and maps need internet access.
## Deployment
Dockerfile copies application assets explicitly. Railway listens on PORT, default 8080. Set DATA_DIR=/data and mount a persistent volume. Deploy from main. Health endpoint: /health. Feed status: /api/status.
## Limitations
Weather and historical estimates are not gauges. Neighborhood coordinates approximate. No validated flood forecast, inundation map, real emergency alerts or citizen data collection. All scenario calculations are illustrative. See docs/architecture.md.
