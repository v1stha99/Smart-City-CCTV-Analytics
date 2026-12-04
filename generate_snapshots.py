import os
import io
from PIL import Image, ImageDraw, ImageFont
from pygments import highlight
from pygments.lexers import PythonLexer
from pygments.formatters import ImageFormatter

SNIPPETS = [
    {
        "id": "01_video_ingestion",
        "title": "Snapshot 1: Video Ingestion & Dynamic Resolution Scaling",
        "file": "src/ingest.py",
        "code": """# Video Ingestion Engine & Resolution Downscaling
self.cap = cv2.VideoCapture(source_path)
self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
self.fps = float(self.cap.get(cv2.CAP_PROP_FPS)) or 30.0

# Downscale high-res CCTV to max width 960 to maintain >20 FPS on CPU
self.max_width = 960
if self.width > self.max_width:
    scale = self.max_width / float(self.width)
    self.target_size = (self.max_width, int(self.height * scale))
    self.width, self.height = self.target_size"""
    },
    {
        "id": "02_traffic_detection",
        "title": "Snapshot 2: YOLOv8 Traffic Target Filtering",
        "file": "src/detect.py",
        "code": """# Restricted Object Detection Model Initialization
class TrafficDetector:
    def __init__(self, weights="models/yolov8n.pt", conf_thresh=0.40, iou_thresh=0.45):
        self.conf_threshold = conf_thresh
        self.iou_threshold = iou_threshold
        self.model = YOLO(weights)
        
        # Filter for traffic-specific classes only
        self.target_classes = {0: "person", 1: "bicycle", 2: "car", 
                               3: "motorcycle", 5: "bus", 7: "truck"}
        self.class_indices = list(self.target_classes.keys())"""
    },
    {
        "id": "03_ground_contact",
        "title": "Snapshot 3: Ground-Contact Point & Bounding Box Extraction",
        "file": "src/detect.py",
        "code": """# Extract Ground Contact Coordinates for Homography Mapping
for box in results[0].boxes:
    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
    conf = float(box.conf[0].cpu().numpy())
    cls_id = int(box.cls[0].cpu().numpy())

    # Footpoint = bottom center of vehicle footprint
    foot_u = float((x1 + x2) / 2.0)
    foot_v = float(y2)
    bbox = BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2, foot_u=foot_u, foot_v=foot_v)"""
    },
    {
        "id": "04_deepsort_tracking",
        "title": "Snapshot 4: DeepSORT Multi-Object Tracking & Feature Embeddings",
        "file": "src/tracker.py",
        "code": """# DeepSORT Tracker with Appearance Embeddings & Bounded Trajectories
class TrafficTracker:
    def __init__(self, max_age=30, n_init=3, max_cosine_dist=0.3):
        self.trajectories = collections.defaultdict(lambda: collections.deque(maxlen=30))
        self.ground_trajectories = collections.defaultdict(lambda: collections.deque(maxlen=30))
        
        self.tracker = DeepSort(
            max_age=max_age,
            n_init=n_init,
            max_cosine_distance=max_cosine_dist,
            nn_budget=100,
            embedder="mobilenet"
        )"""
    },
    {
        "id": "05_homography_calibration",
        "title": "Snapshot 5: Perspective Homography Matrix Computation",
        "file": "src/calibration.py",
        "code": """# Homography Calibration: Camera Pixels -> Metric Ground Plane (Meters)
class HomographyCalibrator:
    def __init__(self, src_points: np.ndarray, dst_points: np.ndarray):
        # src_points: 4 road polygon coordinates in image pixels
        # dst_points: Corresponding metric coordinates in meters
        self.H, status = cv2.findHomography(src_points, dst_points, cv2.RANSAC, 5.0)
        if self.H is None:
            raise ValueError("Homography computation failed - collinear points.")
        self.H_inv = np.linalg.inv(self.H)"""
    },
    {
        "id": "06_spatial_projection",
        "title": "Snapshot 6: Coordinate Projection (u, v) -> (X, Y)",
        "file": "src/calibration.py",
        "code": """# Homogeneous Coordinate Normalization
def pixel_to_metric(self, u: float, v: float) -> Tuple[float, float]:
    pixel_vec = np.array([u, v, 1.0], dtype=np.float64).reshape(3, 1)
    metric_proj = np.matmul(self.H, pixel_vec)
    
    # Perspective scale division
    w = metric_proj[2, 0]
    if abs(w) < 1e-6:
        return 0.0, 0.0
    
    X = float(metric_proj[0, 0] / w)
    Y = float(metric_proj[1, 0] / w)
    return X, Y"""
    },
    {
        "id": "07_velocity_ema",
        "title": "Snapshot 7: Velocity Calculation via Exponential Moving Average",
        "file": "src/physics.py",
        "code": """# Physics Engine: Metric Velocity with Exponential Moving Average
def compute_velocity(self, track_id: int, current_pos: Tuple[float, float], timestamp: float) -> float:
    hist = self.track_history[track_id]
    if len(hist) < 2:
        return 0.0
    
    # Distance in meters over elapsed seconds
    (x0, y0, t0), (x1, y1, t1) = hist[0], hist[-1]
    dt = t1 - t0
    dist = math.hypot(x1 - x0, y1 - y0)
    raw_speed_kmh = (dist / dt) * 3.6 if dt > 0 else 0.0
    
    # EMA filter to eliminate tracking jitter: alpha * raw + (1 - alpha) * prev
    smoothed_speed = self.alpha * raw_speed_kmh + (1.0 - self.alpha) * self.prev_speed.get(track_id, raw_speed_kmh)
    self.prev_speed[track_id] = smoothed_speed
    return smoothed_speed"""
    },
    {
        "id": "08_queue_detection",
        "title": "Snapshot 8: Point-in-Polygon Intersection Queue Detection",
        "file": "src/physics.py",
        "code": """# Queue Zone Containment & Speed Threshold Check
def evaluate_queue(self, vehicle_pos: Tuple[float, float], speed_kmh: float) -> bool:
    point = Point(vehicle_pos[0], vehicle_pos[1])
    is_inside_zone = self.queue_polygon.contains(point)
    
    # Classified as queued if inside waiting zone and velocity < 5.0 km/h
    is_stopped = speed_kmh < self.speed_threshold_kmh
    return is_inside_zone and is_stopped"""
    },
    {
        "id": "09_telemetry_schema",
        "title": "Snapshot 9: Telemetry Schema Validation",
        "file": "src/schema.py",
        "code": """# Structured Telemetry Frame Payload
@dataclass
class FrameTelemetry:
    frame_id: int
    timestamp: float
    vehicle_count: int
    queued_count: int
    avg_speed_kmh: float
    congestion_level: str  # "LOW", "MODERATE", "HIGH"
    detections: List[Dict[str, Any]]

    def to_json(self) -> str:
        return json.dumps(asdict(self))"""
    },
    {
        "id": "10_cloud_publisher",
        "title": "Snapshot 10: Resilient Edge-to-Cloud Publisher with Fallback",
        "file": "src/cloud_publisher.py",
        "code": """# Resilient Cloud Telemetry Dispatcher with Local Buffer
def publish_telemetry(self, payload: dict):
    data_bytes = json.dumps(payload).encode("utf-8")
    try:
        # Publish asynchronously to GCP Pub/Sub Topic
        future = self.publisher.publish(self.topic_path, data_bytes)
        future.add_done_callback(self._ack_callback)
    except Exception as e:
        logger.warning(f"Cloud dispatch failed: {e}. Writing to offline disk buffer.")
        self.local_buffer.append(payload)  # Resilient store-and-forward fallback"""
    },
    {
        "id": "11_orchestration_pipeline",
        "title": "Snapshot 11: End-to-End Orchestration Loop",
        "file": "src/pipeline.py",
        "code": """# Unified End-to-End Frame Processing Loop
for frame_id, frame in ingestion.stream_frames():
    # 1. Detection
    detections = detector.detect(frame, frame_id)
    # 2. Tracking
    tracked = tracker.update(detections, frame, frame_id)
    # 3. Spatial projection & physics calculation
    for trk in tracked:
        X, Y = calibrator.pixel_to_metric(trk.bbox.foot_u, trk.bbox.foot_v)
        spd = physics.compute_velocity(trk.track_id, (X, Y), timestamp)
        is_queued = physics.evaluate_queue((X, Y), spd)
    # 4. Telemetry publication
    cloud_pub.publish_telemetry(frame_summary)"""
    },
    {
        "id": "12_dashboard_kpis",
        "title": "Snapshot 12: Streamlit Live Analytics Dashboard",
        "file": "dashboard/app.py",
        "code": """# Streamlit Live Telemetry Dashboard KPIs
col1, col2, col3, col4 = st.columns(4)
col1.metric("Active Vehicles", current_vehicle_count)
col2.metric("Queue Count", queued_count)
col3.metric("Avg Speed", f"{avg_speed:.1f} km/h")

# Dynamic Congestion Severity Alert Badge
badge_color = {"LOW": "green", "MODERATE": "orange", "HIGH": "red"}[congestion_level]
col4.markdown(f":{badge_color}[**CONGESTION: {congestion_level}**]")

# Real-time velocity distribution chart
fig = px.histogram(df_vehicles, x="speed_kmh", nbins=20, title="Corridor Velocity Distribution")
st.plotly_chart(fig, use_container_width=True)"""
    }
]

out_dir = r"d:\Local Disk D_10620261653\TRAFFIC\code_snapshots"
os.makedirs(out_dir, exist_ok=True)

for i, item in enumerate(SNIPPETS, start=1):
    # Highlight with pygments
    formatter = ImageFormatter(
        font_name="Consolas",
        font_size=17,
        style="monokai",
        line_numbers=True,
        line_number_start=1
    )
    png_bytes = highlight(item["code"], PythonLexer(), formatter)
    code_img = Image.open(io.BytesIO(png_bytes))

    # Window wrapper
    title_bar_height = 48
    padding = 24
    footer_height = 36
    total_w = code_img.width + (padding * 2)
    total_h = code_img.height + title_bar_height + padding + footer_height

    final_img = Image.new("RGBA", (total_w, total_h), (30, 30, 30, 255))
    draw = ImageDraw.Draw(final_img)

    # Window Header background
    draw.rectangle([(0, 0), (total_w, title_bar_height)], fill=(40, 42, 48, 255))

    # Mac/IDE style traffic dots
    dot_radius = 6
    dots = [(20, (255, 95, 86)), (38, (255, 189, 46)), (56, (39, 201, 63))]
    for x_center, color in dots:
        draw.ellipse(
            [(x_center - dot_radius, title_bar_height // 2 - dot_radius),
             (x_center + dot_radius, title_bar_height // 2 + dot_radius)],
            fill=color
        )

    # Title text
    try:
        font_title = ImageFont.truetype("arial.ttf", 15)
        font_footer = ImageFont.truetype("arial.ttf", 13)
    except:
        font_title = ImageFont.load_default()
        font_footer = ImageFont.load_default()

    draw.text((80, 14), item["title"], fill=(220, 220, 220, 255), font=font_title)

    # Paste code
    final_img.paste(code_img, (padding, title_bar_height + 12))

    # Footer with filename
    draw.rectangle([(0, total_h - footer_height), (total_w, total_h)], fill=(24, 25, 28, 255))
    draw.text((padding, total_h - 26), f"File: {item['file']}", fill=(140, 145, 155, 255), font=font_footer)

    out_path = os.path.join(out_dir, f"{item['id']}.png")
    final_img.save(out_path)
    print(f"Generated: {out_path}")

print("All 12 screenshots generated successfully.")
