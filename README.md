# 🚦 Smart City CCTV Analytics

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://python.org)
[![YOLOv8](https://img.shields.io/badge/Ultralytics-YOLOv8-green.svg)](https://ultralytics.com)
[![DeepSORT](https://img.shields.io/badge/Tracker-DeepSORT-orange.svg)](https://github.com/levan92/deep_sort_realtime)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-red.svg)](https://streamlit.io)
[![Tests](https://img.shields.io/badge/Tests-16%2F16%20Passed-brightgreen.svg)]()

An end-to-end edge-to-cloud computer vision and telemetry streaming pipeline for real-time smart city traffic monitoring, automated queue detection, and corridor velocity analytics. Built following the **8-Week / 40-Day Google Antigravity Capstone Blueprint**.

---

## 🏗️ System Architecture

```text
CCTV Video Source (MP4 / RTSP)
        │
        ▼
[1] Video Ingestion Engine (OpenCV VideoCapture)
        │
        ▼
[2] Object Detection (YOLOv8 Nano @ CPU 20+ FPS)
        │  Restricted to: Cars, Buses, Trucks, Motorcycles, Bicycles, Pedestrians
        ▼
[3] Multi-Object Tracking (DeepSORT)
        │  Kalman Filter Motion + Cosine Appearance Embeddings (Persistent IDs)
        ▼
[4] Spatial Calibration (Homography Matrix H)
        │  Ground contact projection (u, v) -> Metric (X, Y) in meters
        ▼
[5] Physics Engine (Speed & Queue Analytics)
        │  - Smoothed Velocity (EMA alpha=0.35)
        │  - Point-in-Polygon Queue Zone Containment
        ▼
[6] Cloud Streaming (Google Cloud Pub/Sub)
        │  Asynchronous JSON dispatch with resilient local buffer fallback
        ▼
[7] Live Analytics Dashboard (Streamlit & BEV Radar)
```

---

## 📁 Project Structure

```text
.
├── configs/
│   └── config.yaml               # Centralized parameters, thresholds, and calibration
├── dashboard/
│   └── app.py                    # Interactive Streamlit live analytics dashboard
├── data/
│   ├── raw/                      # CCTV video sources & test imagery
│   └── output/                   # Benchmark metrics, stream buffers, and annotated MP4s
├── models/
│   └── yolov8n.pt                # YOLOv8 nano model weights
├── src/
│   ├── ingest.py                 # OpenCV video ingestion & synthetic traffic generator
│   ├── detect.py                 # YOLOv8 vehicle & pedestrian detector
│   ├── tracker.py                # DeepSORT multi-object tracker with sliding window memory
│   ├── calibration.py            # Homography perspective matrix & distance verification
│   ├── physics.py                # Velocity calculation (EMA) & queue length estimation
│   ├── cloud_publisher.py        # Cloud Pub/Sub telemetry publisher with local fallback
│   ├── cloud_subscriber.py       # Telemetry consumer and stream listener
│   ├── pipeline.py               # Unified end-to-end analytics pipeline
│   ├── benchmark.py              # Frame latency profiler & performance benchmark
│   └── utils/
│       └── logger.py             # Structured logging utilities
├── tests/
│   ├── test_detection.py         # Ingestion, schema, and YOLOv8 inference tests
│   ├── test_tracking_calibration.py # DeepSORT persistence and homography math tests
│   ├── test_physics_cloud.py     # Speed (EMA), queue zone, cloud, and memory audit tests
│   └── test_dashboard_e2e.py     # Dashboard stream parsing and DataFrame transformation tests
├── pyproject.toml                # Pytest configuration
├── requirements.txt              # Pinned production dependencies
└── README.md                     # Capstone documentation
```

---

## 🧮 Mathematical Foundations

### 1. Spatial Homography Projection
Camera perspective distortion is rectified via a planar homography matrix $H$:
$$\begin{bmatrix} x' \\ y' \\ w' \end{bmatrix} = H \begin{bmatrix} u \\ v \\ 1 \end{bmatrix}, \quad X = \frac{x'}{w'}, \quad Y = \frac{y'}{w'}$$
Where $(u, v)$ is the vehicle ground contact point (bottom-center of bounding box) and $(X, Y)$ is the planar real-world coordinate in meters.

### 2. Velocity Estimation with Exponential Moving Average (EMA)
Raw speed calculated across sliding window $(X_0, Y_0, t_0) \to (X_k, Y_k, t_k)$:
$$v_{\text{raw}} = \frac{\sqrt{(X_k - X_0)^2 + (Y_k - Y_0)^2}}{t_k - t_0} \times 3.6 \quad (\text{km/h})$$
Filtered via EMA to reject high-frequency camera jitter:
$$v_{\text{smoothed}} = \alpha \cdot v_{\text{raw}} + (1 - \alpha) \cdot v_{\text{prev}} \quad (\alpha = 0.35)$$

### 3. Queue Detection & Congestion
A monitored metric polygon defines the waiting zone in front of an intersection. Vehicles inside the zone with $v < 5.0\text{ km/h}$ are classified as queued:
- **LOW Congestion**: $0 - 1$ queued vehicles
- **MODERATE Congestion**: $2 - 3$ queued vehicles
- **HIGH Congestion**: $\ge 4$ queued vehicles

---

## ⚡ Performance Profiling Benchmark (Day 37)

Tested across 60 frames on Intel(R) UHD Graphics (CPU Mode):

| Pipeline Stage | Mean Latency | Median Latency | P95 Latency | % Bottleneck |
|---|---|---|---|---|
| **Object Detection (YOLOv8)** | **48.38 ms** | 45.66 ms | 56.69 ms | **98.8%** |
| **DeepSORT Tracking** | 0.06 ms | 0.06 ms | 0.09 ms | 0.1% |
| **Homography Calibration** | < 0.01 ms | < 0.01 ms | < 0.01 ms | < 0.01% |
| **Physics (Speed & Queue)**| < 0.01 ms | < 0.01 ms | < 0.01 ms | < 0.01% |
| **Streaming Dispatch** | 0.52 ms | 0.50 ms | 0.71 ms | 1.1% |
| **Total End-to-End** | **48.96 ms** | **46.21 ms** | **57.10 ms** | **20.4 FPS** |

---

## 🚀 Quickstart & Commands

### 1. Environment Setup
```powershell
uv venv .venv --python 3.11
.venv\Scripts\activate
uv pip install -r requirements.txt
```

### 2. Run All Automated Unit & Integration Tests (16 Tests)
```powershell
.venv\Scripts\pytest tests/ -v
```

### 3. Run End-to-End CCTV Pipeline
Processes video with YOLOv8 detection, DeepSORT tracking, Homography calibration, speed estimation, and saves annotated video with Top-Down Bird's-Eye View (BEV) radar mini-map:
```powershell
.venv\Scripts\python -m src.pipeline --source data/raw/sample_traffic.mp4 --output data/output/full_pipeline_traffic.mp4 --max-frames 120
```

### 4. Run Latency Profiling Benchmark
```powershell
.venv\Scripts\python -m src.benchmark --frames 60
```

### 5. Launch Live Streamlit Dashboard
```powershell
.venv\Scripts\streamlit run dashboard/app.py
```
Open [http://localhost:8501](http://localhost:8501) in your browser to view live KPIs, real-time queue graphs, speed trends, and fleet inventory.

---

## ☁️ Google Cloud Pub/Sub Integration (Optional Cloud Mode)

To stream telemetry live to Google Cloud Platform:
1. Set your GCP environment variables:
   ```powershell
   $env:GOOGLE_APPLICATION_CREDENTIALS = "C:\path\to\service-account.json"
   $env:GCP_PROJECT_ID = "your-gcp-project-id"
   $env:GCP_PUBSUB_TOPIC = "cctv-traffic-telemetry"
   $env:GCP_PUBSUB_SUB = "cctv-traffic-telemetry-sub"
   ```
2. When configured, `src.cloud_publisher` automatically streams live JSON messages to your topic.
3. When offline or unconfigured, the system automatically falls back to local buffer streaming (`data/output/telemetry_stream.jsonl`) with **zero crashes**.
