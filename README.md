# HomingSim

A real-time flight data platform for autonomous drone homing and guidance systems.
Telemetry is collected from drone onboard systems during flight tests and streamed
live to a web-based control interface.

---

## Overview

HomingSim provides a live operations dashboard for monitoring autonomous drone homing
missions. The platform ingests telemetry from the vehicle's flight computer at 20 Hz,
processes navigation state in real time, and exposes the data through a multi-page
web interface with full export capability.

The system tracks the drone's approach to a fixed base station using onboard sensor
fusion and a navigation state machine that moves through cruise, approach, and lock
phases as the vehicle closes range.

---

## Interface

The web interface has four pages:

**Live Monitor** — Real-time 2D tactical display showing GPS ground-truth position,
onboard filter estimate, flight path history, and current navigation phase. Updates
at 20 Hz directly from the telemetry feed.

**Analytics** — Flight performance metrics computed from the recorded session.
Includes range-over-time and estimation error charts, phase distribution breakdown,
mean and peak estimation error, total distance flown, and homing progress.

**Data Export** — Download the full recorded flight log in multiple formats.
Supports JSON, CSV, and plain text for trajectory data, state vectors, time series
telemetry, and mission summary reports.

**Settings** — Display configuration, data logging parameters, and system information.

---

## Running Locally

### Requirements

- Python 3.11 or higher
- NumPy
- SciPy

### Install dependencies

```
pip install -r requirements.txt
```

### Start the platform

```
python run_sim_ui.py
```

The server starts on port 8080 and opens the dashboard automatically in your
default browser. Status is printed to the terminal every few seconds.

```
HomingSim — Flight Data Platform
Port: 8080
Server ready -> http://0.0.0.0:8080
```

---

## Docker Deployment

### Using Docker Compose

```bash
docker-compose up -d
```

Access at `http://localhost:8080`

### Using Docker

```bash
docker build -t homingsim .
docker run -d -p 8080:8080 --name homingsim homingsim
```

---

## Kubernetes Deployment

### Using kubectl

```bash
# Build and load image
docker build -t homingsim:latest .

# Apply manifests
kubectl apply -f k8s/

# Get service URL
kubectl get svc homingsim
```

### Using Helm

```bash
# Install chart
helm install homingsim ./helm/homingsim

# Upgrade
helm upgrade homingsim ./helm/homingsim

# Uninstall
helm uninstall homingsim
```

---

## Deploying to Render (Free)

Render gives you a public HTTPS URL at no cost.

1. Push this repository to GitHub.

2. Go to [render.com](https://render.com) and create a free account.

3. Click **New > Web Service** and connect your GitHub repository.

4. Set the following:

   | Field | Value |
   |---|---|
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `python run_sim_ui.py` |
   | Instance Type | Free |

5. Add one environment variable:

   | Key | Value |
   |---|---|
   | `OPEN_BROWSER` | `0` |

6. Click **Deploy**. Render assigns a public URL such as
   `https://homingsim.onrender.com`.

The app reads the `PORT` environment variable automatically, so no code changes
are needed for deployment.

---

## Data Export Formats

All export actions are available from the Data Export page once a flight session
has recorded data.

| Export | Formats | Contents |
|---|---|---|
| Flight Trajectory | JSON, CSV, TXT | Position, estimate, heading, phase, range at every sample |
| State Vectors | JSON, CSV | GPS truth vs onboard filter output with per-sample error |
| Time Series Telemetry | JSON, CSV | Full timestamped stream including Unix millisecond timestamps |
| Mission Report | JSON, TXT | Aggregated session metrics: distance, error stats, final offset |

---

## Navigation Phases

| Phase | Display Label | Condition |
|---|---|---|
| SEARCH | Search | Beacon signal lost for more than 5 seconds |
| LONG_RANGE | Cruise | Range to station greater than 5 m |
| NEAR_FIELD | Approach | Range to station less than 5 m |
| ALIGNED_HOLD | Locked | Within 0.5 m of station at low velocity |

---

## Telemetry Rate

The flight computer logs data at 20 Hz. The dashboard fetches state at 50 ms
intervals. The data log retains up to 10,000 samples per session, covering
approximately 8 minutes of continuous recording.

---

## Project Structure

```
run_sim_ui.py               Server entry point and HTTP handler
sim_standalone.py           Navigation engine and physics integration
requirements.txt            Python dependencies
scenarios/
    s1_clear.json           Flight profile: standard approach
    s2_optical_blocked.json Flight profile: degraded optical channel
web_ui/
    index.html              Live monitor page
    analytics.html          Analytics and charts
    data.html               Data export
    settings.html           Settings
    app.js                  Map rendering and live update logic
    style.css               Shared stylesheet
```

---

## License

MIT
