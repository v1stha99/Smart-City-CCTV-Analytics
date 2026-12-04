"""
Smart City CCTV Analytics — Interactive Live Dashboard (Days 31-35).
Visualizes real-time vehicle detections, persistent DeepSORT tracking,
homography metric coordinates, velocity trends, queue buildup, and congestion alerts.
"""

import os
import sys
from pathlib import Path

# Ensure project root is in sys.path so 'src' is always importable
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import json
import time
import pandas as pd
import streamlit as st
import yaml
import cv2
import numpy as np
from src.calibration import HomographyTransformer
from src.bev_visualizer import BEVVisualizer

# Configure page layout and visual styling
st.set_page_config(
    page_title="Smart City CCTV Analytics",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for modern urban intelligence styling
st.markdown("""
<style>
    .metric-card {
        background-color: #1e2130;
        border-radius: 8px;
        padding: 14px 18px;
        border: 1px solid #2d3250;
        margin-bottom: 10px;
    }
    .status-badge-low {
        color: #00e676;
        font-weight: 700;
        background-color: rgba(0, 230, 118, 0.15);
        padding: 4px 10px;
        border-radius: 4px;
    }
    .status-badge-mod {
        color: #ffeb3b;
        font-weight: 700;
        background-color: rgba(255, 235, 59, 0.15);
        padding: 4px 10px;
        border-radius: 4px;
    }
    .status-badge-high {
        color: #ff5252;
        font-weight: 700;
        background-color: rgba(255, 82, 82, 0.15);
        padding: 4px 10px;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)


def load_telemetry_stream(stream_path: str = "data/output/telemetry_stream.jsonl", max_records: int = 0):
    """Reads telemetry records from the local streaming JSON buffer.
    If max_records is 0, reads all records. Otherwise, reads the last max_records."""
    if not os.path.exists(stream_path):
        return []

    records = []
    try:
        with open(stream_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        records.append(json.loads(line.strip()))
                    except json.JSONDecodeError:
                        continue
    except Exception as e:
        st.sidebar.error(f"Error reading stream: {e}")

    if max_records > 0:
        return records[-max_records:] if records else []
    return records


@st.cache_data
def get_video_metadata(video_path: str):
    """Inspects video using OpenCV to extract FPS, total frames, and duration."""
    if not os.path.exists(video_path):
        return 30.0, 0, 0.0
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return 30.0, 0, 0.0
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if fps <= 0 or np.isnan(fps):
        fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = total_frames / fps if fps > 0 else 0.0
    cap.release()
    return float(fps), int(total_frames), float(duration_sec)


def build_duration_options(fps: float, total_frames: int, duration_sec: float):
    """Dynamically builds processing duration options based on video metadata."""
    options = {}

    # 1 Minute preview if video is at least 75 seconds
    if duration_sec >= 75:
        f_1m = int(round(fps * 60))
        est_1m = max(1, int(round(f_1m / 40.0)))
        options[f"1 Minute Preview ({f_1m:,} frames ~ {est_1m}s run)"] = f_1m
    elif 30 <= duration_sec < 75:
        f_30s = int(round(fps * 30))
        est_30s = max(1, int(round(f_30s / 40.0)))
        options[f"30 Seconds Preview ({f_30s:,} frames ~ {est_30s}s run)"] = f_30s

    # 3 Minutes preview if video is at least 210 seconds (3.5 mins)
    if duration_sec >= 210:
        f_3m = int(round(fps * 180))
        est_3m_sec = max(1, int(round(f_3m / 40.0)))
        est_3m_label = f"~ {est_3m_sec}s run" if est_3m_sec < 60 else f"~ {max(1, int(round(est_3m_sec / 60.0)))}m run"
        options[f"3 Minutes ({f_3m:,} frames {est_3m_label})"] = f_3m

    # Full video option
    if total_frames > 0:
        mins = int(duration_sec // 60)
        secs = int(duration_sec % 60)
        dur_str = f"{mins}m {secs}s" if mins > 0 else f"{secs}s"
        est_full_sec = max(1, int(round(total_frames / 40.0)))
        est_full_str = f"~ {max(1, int(round(est_full_sec / 60.0)))}m run" if est_full_sec >= 60 else f"~ {est_full_sec}s run"
        options[f"Full {dur_str} Video ({total_frames:,} frames {est_full_str})"] = None
    else:
        options["Full Video"] = None

    return options


def load_calibration_config():
    """Load calibration configuration from config.yaml."""
    if os.path.exists("configs/config.yaml"):
        with open("configs/config.yaml", "r") as f:
            cfg = yaml.safe_load(f)
        calib_cfg = cfg.get("calibration", {})
        src_pts = calib_cfg.get("src_points", [
            [180.0, 100.0], [460.0, 100.0], [580.0, 440.0], [60.0, 440.0]
        ])
        dst_pts = calib_cfg.get("dst_points", [
            [0.0, 0.0], [7.0, 0.0], [7.0, 30.0], [0.0, 30.0]
        ])
        return HomographyTransformer(src_pts, dst_pts)
    return None

def render_full_bev(detections, show_lane_metrics=None):
    """Render a full Bird's-Eye View visualization using BEVVisualizer."""
    calibrator = load_calibration_config()
    if calibrator is None:
        return None

    # Initialize BEV visualizer
    bev_visualizer = BEVVisualizer(calibrator, bev_width=800, bev_height=600)

    # Convert dictionary detections to DetectionRecord objects
    from src.schema import DetectionRecord, BoundingBox
    detection_records = []
    for det_dict in detections:
        try:
            # Convert bbox dictionary to BoundingBox object
            bbox_dict = det_dict.get('bbox', {})
            bbox = BoundingBox(
                x1=bbox_dict.get('x1', 0.0),
                y1=bbox_dict.get('y1', 0.0),
                x2=bbox_dict.get('x2', 0.0),
                y2=bbox_dict.get('y2', 0.0)
            )

            # Create DetectionRecord
            detection_record = DetectionRecord(
                frame_id=det_dict.get('frame_id', 0),
                timestamp=det_dict.get('timestamp', 0.0),
                track_id=det_dict.get('track_id'),
                class_id=det_dict.get('class_id', 0),
                class_name=det_dict.get('class_name', 'unknown'),
                confidence=det_dict.get('confidence', 0.0),
                bbox=bbox,
                centroid=tuple(det_dict.get('centroid', [0.0, 0.0])),
                world_coords=tuple(det_dict.get('world_coords')) if det_dict.get('world_coords') else None,
                speed_kmh=det_dict.get('speed_kmh'),
                is_queued=det_dict.get('is_queued', False),
                lane_id=det_dict.get('lane_id'),
                direction=det_dict.get('direction'),
                heading_deg=det_dict.get('heading_deg'),
                trajectory=[tuple(t) for t in det_dict.get('trajectory', [])],
                world_trajectory=[tuple(t) for t in det_dict.get('world_trajectory', [])]
            )
            detection_records.append(detection_record)
        except Exception as e:
            # Skip invalid detections
            continue

    if not detection_records:
        return None

    try:
        # Render the BEV
        bev_image = bev_visualizer.render_bev(detection_records, show_lane_metrics)
        # Convert BGR to RGB for Streamlit
        if bev_image is not None:
            bev_image_rgb = cv2.cvtColor(bev_image, cv2.COLOR_BGR2RGB)
            return bev_image_rgb
    except Exception as e:
        st.sidebar.error(f"Error rendering BEV: {e}")
        return None

    return None

def render_interactive_snapshot(show_calib: bool = True, show_queue: bool = True):
    """Dynamically overlays calibration trapezoid and queue zone onto the current frame."""
    candidates = [
        "data/output/latest_clean_frame.jpg",
        "data/output/clean_road_upright.jpg",
        "data/output/latest_frame.jpg",
        "data/output/tracked_bus_bev.jpg"
    ]
    frame_path = None
    for p in candidates:
        if os.path.exists(p):
            frame_path = p
            break

    if not frame_path:
        return None

    import cv2
    import numpy as np
    import yaml

    frame = cv2.imread(frame_path)
    if frame is None:
        return None

    if os.path.exists("configs/config.yaml"):
        with open("configs/config.yaml", "r") as f:
            cfg = yaml.safe_load(f)
        calib_cfg = cfg.get("calibration", {})
        src_pts = calib_cfg.get("src_points", [])
        dst_pts = calib_cfg.get("dst_points", [])

        if src_pts and dst_pts:
            from src.calibration import HomographyTransformer
            calib = HomographyTransformer(src_pts, dst_pts)

            if show_calib:
                calib.draw_calibration_zone(frame)

            if show_queue:
                q_poly = cfg.get("physics", {}).get("queue", {}).get("zone_polygon_meters", [])
                cam_q_pts = []
                for wx, wy in q_poly:
                    u, v = calib.inverse_transform_point(wx, wy)
                    cam_q_pts.append([int(u), int(v)])
                cv2.polylines(frame, [np.array(cam_q_pts, dtype=np.int32)], isClosed=True, color=(0, 165, 255), thickness=2)
                if len(cam_q_pts) > 0:
                    cv2.putText(frame, "QUEUE ZONE", (cam_q_pts[0][0] + 5, cam_q_pts[0][1] + 20),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 165, 255), 2)

    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


# ---------------- SIDEBAR CONTROLS ----------------
with st.sidebar:
    st.title("⚙️ Control Panel")
    stream_source = st.selectbox(
        "Telemetry Stream Source",
        ["Local Buffer (telemetry_stream.jsonl)", "Live Cloud Pub/Sub", "Synthetic Replay"],
        index=2
    )

    if stream_source == "Synthetic Replay":
        st.info("🧪 **Synthetic Replay Active**\nSimulating 120-frame traffic stream with queueing, multi-class vehicles, and safety alerts.")
        if st.button("🎲 Re-generate Synthetic Data", use_container_width=True):
            from src.ingest import generate_synthetic_telemetry, generate_synthetic_traffic_video
            generate_synthetic_telemetry("data/output/synthetic_telemetry.jsonl", num_frames=120)
            generate_synthetic_traffic_video("data/output/synthetic_replay.mp4", num_frames=120)
            st.success("New synthetic data generated!")
            st.rerun()
    elif stream_source == "Live Cloud Pub/Sub":
        if not os.getenv("GCP_PROJECT_ID") or not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            st.warning("⚠️ **GCP Auth not configured.** Falling back to local buffer (`data/output/telemetry_stream.jsonl`). Set `GCP_PROJECT_ID` and credentials to subscribe live.")
    enable_auto_refresh = st.checkbox("Auto-Refresh Telemetry", value=True)
    refresh_rate = st.slider("Auto-Refresh Rate (seconds)", 1, 10, 3)
    queue_alert_threshold = st.number_input("Queue Warning Threshold (Vehicles)", min_value=1, max_value=20, value=3)

    cfg_queue_speed = 20.0
    if os.path.exists("configs/config.yaml"):
        try:
            with open("configs/config.yaml", "r") as f:
                _cfg_temp = yaml.safe_load(f)
            cfg_queue_speed = float(_cfg_temp.get("physics", {}).get("queue", {}).get("speed_threshold_kmh", 20.0))
        except Exception:
            cfg_queue_speed = 20.0

    queue_speed_threshold = st.slider(
        "Queue Speed Threshold (km/h)",
        min_value=2.0,
        max_value=50.0,
        value=cfg_queue_speed,
        step=1.0,
        help="Vehicles moving below this speed inside the queue zone are classified as queued (recommended: 15–25 km/h for highways, 5 km/h for urban red lights)."
    )

    st.markdown("---")
    st.markdown("### 🎬 On-Demand Pipeline Execution")

    # Get all video files from the raw directory
    raw_videos_dir = Path("data/raw")
    video_extensions = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv'}
    video_files = []

    if raw_videos_dir.exists():
        for file_path in raw_videos_dir.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in video_extensions:
                video_files.append(file_path.name)

    # Sort video files cleanly
    video_files = sorted(video_files, key=lambda s: s.lower())

    # Default options if no videos found
    if not video_files:
        video_files = ["input-001.MOV", "car-detection.mp4"]

    # Match initial index with config default if present
    default_vid_idx = 0
    if os.path.exists("configs/config.yaml"):
        try:
            with open("configs/config.yaml", "r") as f:
                cfg_temp = yaml.safe_load(f)
            cfg_default_src = cfg_temp.get("video", {}).get("default_source", "")
            cfg_base = Path(cfg_default_src).name if cfg_default_src else ""
            if cfg_base in video_files:
                default_vid_idx = video_files.index(cfg_base)
        except Exception:
            default_vid_idx = 0

    video_choice = st.selectbox(
        "Select Video Source",
        video_files,
        index=default_vid_idx,
        key="video_source_select"
    )
    chosen_source = str(raw_videos_dir / video_choice)

    # Dynamically extract video metadata for chosen source
    vid_fps, vid_total_frames, vid_duration_sec = get_video_metadata(chosen_source)
    duration_options = build_duration_options(vid_fps, vid_total_frames, vid_duration_sec)
    duration_labels = list(duration_options.keys())

    duration_choice = st.selectbox(
        "Processing Duration",
        duration_labels,
        index=0,
        key=f"duration_select_{video_choice}"
    )
    max_f = duration_options.get(duration_choice)

    stride_mode = st.selectbox(
        "Processing Speed / Stride",
        ["2x - Fast (40 FPS)", "1x - Full Precision (20 FPS)", "3x - Turbo (60 FPS)"],
        index=0
    )
    chosen_stride = 2 if "2x" in stride_mode else (3 if "3x" in stride_mode else 1)

    # Video Orientation / Rotation control
    import yaml
    with open("configs/config.yaml", "r") as f:
        cfg = yaml.safe_load(f)
    curr_rot = cfg.get("video", {}).get("rotation", 0)
    rot_options = ["0° (Normal / Upright)", "180° Flip (Upside Down)", "90° Clockwise", "270° Counter-Clockwise"]
    default_rot_idx = 0 if curr_rot == 0 else (1 if curr_rot == 180 else (2 if curr_rot == 90 else 3))
    rot_mode = st.selectbox(
        "Video Orientation / Rotation",
        rot_options,
        index=default_rot_idx,
        help="Set to 0° for normal upright footage, or 180° if camera was mounted upside-down."
    )
    chosen_rot = 0 if "0°" in rot_mode else (180 if "180°" in rot_mode else (90 if "90°" in rot_mode else 270))

    st.markdown("---")
    st.markdown("### 📐 Overlay & Line Controls")
    import yaml
    with open("configs/config.yaml", "r") as f:
        current_cfg = yaml.safe_load(f)
    default_show_calib = current_cfg.get("calibration", {}).get("show_calibration_lines", True)
    default_show_queue = current_cfg.get("calibration", {}).get("show_queue_zone", True)

    show_calib_lines = st.checkbox(
        "Show Calibration Trapezoid (P1-P4)",
        value=default_show_calib,
        help="Toggle the yellow homography road boundary lines on/off"
    )
    show_queue_lines = st.checkbox(
        "Show Queue Zone Overlay",
        value=default_show_queue,
        help="Toggle the orange queue detection zone lines on/off"
    )

    if st.button("▶️ Run Pipeline on Selected Video", type="primary", width="stretch"):
        with st.spinner(f"Processing {os.path.basename(chosen_source)} with YOLOv8 & DeepSORT (Stride={chosen_stride}, Rot={chosen_rot}°)..."):
            with open("configs/config.yaml", "r") as f:
                cfg = yaml.safe_load(f)
            cfg.setdefault("video", {})["frame_stride"] = chosen_stride
            cfg["video"]["default_source"] = chosen_source
            cfg["video"]["rotation"] = chosen_rot
            cfg.setdefault("calibration", {})["show_calibration_lines"] = show_calib_lines
            cfg["calibration"]["show_queue_zone"] = show_queue_lines
            cfg.setdefault("physics", {}).setdefault("queue", {})["speed_threshold_kmh"] = float(queue_speed_threshold)
            with open("configs/config.yaml", "w") as f:
                yaml.safe_dump(cfg, f)

            from src.pipeline import run_full_pipeline
            run_full_pipeline(
                source_video=chosen_source,
                output_video="data/output/full_pipeline_traffic.mp4",
                config_path="configs/config.yaml",
                max_frames=max_f,
                stride=chosen_stride,
                rotation=chosen_rot,
                show_calibration=show_calib_lines,
                show_queue=show_queue_lines
            )
        st.success(f"Processing complete for {os.path.basename(chosen_source)}! Refreshed live video & telemetry.")
        time.sleep(1)
        st.rerun()

    st.markdown("---")
    st.markdown("### 📐 Spatial Calibration")
    st.caption("Active Matrix: `H (3x3 Perspective Transform)`")
    st.caption("Road Dimensions: `7.0m Width × 30.0m Length`")
    st.caption("Queue Zone: `Y: 15.0m to 30.0m`")

    st.markdown("---")
    if st.button("🔄 Refresh View Now", width="stretch"):
        st.rerun()

# ---------------- DATA INGESTION ----------------
if stream_source == "Synthetic Replay":
    synth_stream_path = "data/output/synthetic_telemetry.jsonl"
    if not os.path.exists(synth_stream_path):
        from src.ingest import generate_synthetic_telemetry
        generate_synthetic_telemetry(synth_stream_path, num_frames=120)
    records = load_telemetry_stream(synth_stream_path)
else:
    records = load_telemetry_stream()

# Initialize latest_frame with default value
latest_frame = {
    "frame_id": 0, "fps": 21.5, "detection_count": 0, "avg_speed_kmh": 0.0,
    "queue_length": 0, "congestion_level": "LOW", "detections": []
}
history_df = pd.DataFrame()

if records:
    history_df = pd.DataFrame([
        {
            "frame": r.get("frame_id", 0),
            "queue_length": r.get("queue_length", 0),
            "avg_speed": r.get("avg_speed_kmh", 0.0),
            "active_vehicles": r.get("detection_count", 0),
            "fps": r.get("fps", 0.0)
        }
        for r in records
    ])

    # Frame selector for dynamic data viewing
    if len(records) > 1:
        st.subheader("🎛️ Frame Selection")
        # Determine default index (first frame with detections, or 0 if none)
        active_frames = [r for r in records if r.get("detection_count", 0) > 0]
        if active_frames:
            default_index = records.index(active_frames[0])  # Index of first frame with detections
        else:
            default_index = 0

        selected_index = st.slider(
            "Select telemetry record to display",
            min_value=0,
            max_value=len(records) - 1,
            value=default_index,
            help="Slide to view data from different frames in the telemetry stream"
        )
        latest_frame = records[selected_index]
    else:
        # Only one record available
        latest_frame = records[0]

# ---------------- HEADER & METRICS ----------------
st.title("🚦 Smart City CCTV Traffic Analytics")
st.markdown("Live edge-to-cloud computer vision telemetry: Object Detection, DeepSORT Tracking, Homography Calibration, and Speed/Queue Analysis.")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("🚗 Active Vehicles", latest_frame.get("detection_count", 0))

with col2:
    st.metric("⚡ Avg Speed", f"{latest_frame.get('avg_speed_kmh', 0.0):.1f} km/h")

with col3:
    st.metric("🛑 Queue Length", f"{latest_frame.get('queue_length', 0)} veh")

with col4:
    congestion = latest_frame.get("congestion_level", "LOW")
    if congestion == "HIGH":
        badge = '<span class="status-badge-high">🔴 HIGH CONGESTION</span>'
    elif congestion == "MODERATE":
        badge = '<span class="status-badge-mod">🟡 MODERATE</span>'
    else:
        badge = '<span class="status-badge-low">🟢 FLOWING (LOW)</span>'
    st.markdown(f"**Congestion Status**<br>{badge}", unsafe_allow_html=True)

with col5:
    st.metric("⏱️ Pipeline FPS", f"{latest_frame.get('fps', 0.0):.1f} FPS")

st.markdown("---")

# ---------------- MAIN CONTENT: VIDEO & CHARTS ----------------
left_col, right_col = st.columns([1.1, 1.0])

with left_col:
    st.subheader("📹 Live CCTV & Bird's-Eye View Stream")

    tab_live, tab_processed, tab_bev = st.tabs(["🎥 Live View", "📹 Processed Video", "🗺️ Full Bird's-Eye View"])

    if stream_source == "Synthetic Replay":
        synth_vid_path = "data/output/synthetic_replay.mp4"
        if not os.path.exists(synth_vid_path):
            from src.ingest import generate_synthetic_traffic_video
            generate_synthetic_traffic_video(synth_vid_path, num_frames=120)
        annotated_video_path = synth_vid_path
    else:
        annotated_video_path = "data/output/full_pipeline_traffic.mp4"

    latest_frame_path = "data/output/latest_frame.jpg"
    tracked_image_path = "data/output/tracked_bus_bev.jpg"

    with tab_live:
        if os.path.exists(annotated_video_path):
            st.video(annotated_video_path)
            if stream_source == "Synthetic Replay":
                st.caption("Synthetic traffic simulation video (120-frame scenario).")
            else:
                st.caption(f"Live video stream. Active Overlay Settings: Calibration Lines: {'ON' if show_calib_lines else 'OFF'} | Queue Zone: {'ON' if show_queue_lines else 'OFF'}. Click '▶️ Run Pipeline' to re-render with new settings.")
        else:
            st.info("Click '▶️ Run Pipeline on Selected Video' in the sidebar to generate the video stream.")

        with st.expander("🔍 Interactive Calibration & Queue Overlay Snapshot", expanded=False):
            dynamic_frame = render_interactive_snapshot(show_calib=show_calib_lines, show_queue=show_queue_lines)
            if dynamic_frame is not None:
                st.image(
                    dynamic_frame,
                    caption="Interactive Frame Snapshot with Dynamic Overlays",
                    width="stretch"
                )
                st.caption(f"Overlay Settings: Calibration Lines: {'ON' if show_calib_lines else 'OFF'} | Queue Zone: {'ON' if show_queue_lines else 'OFF'}. Updates in real-time with sidebar controls.")

    with tab_processed:
        # Processed video - shows video from frame 0 (unprocessed/raw stream or base video)
        st.subheader("Processed Video - Frame 0 Processing")
        if stream_source == "Synthetic Replay":
            live_video_path = "data/output/synthetic_replay.mp4"
        else:
            live_video_path = "data/output/base_pipeline_traffic.mp4"  # Base processed video
        if os.path.exists(live_video_path):
            st.video(live_video_path)
            if stream_source == "Synthetic Replay":
                st.caption("Synthetic simulation replay stream.")
            else:
                st.caption("Base pipeline processed video (shows from frame 0 for live analytics)")
        else:
            st.info("Base video not available. Run pipeline to generate base video.")

    with tab_bev:
        # Render full BEV visualization
        if records:
            # Use the same frame as selected in the main metrics
            detections = latest_frame.get("detections", [])

            if detections:
                bev_image = render_full_bev(detections)
                if bev_image is not None:
                    st.image(
                        bev_image,
                        caption="Full Bird's-Eye View Traffic Scene",
                        width="stretch"
                    )
                else:
                    st.info("Unable to generate BEV visualization. Check calibration configuration.")
            else:
                st.info("No vehicle detections available for BEV rendering.")
        else:
            st.info("Waiting for telemetry data to render BEV visualization...")

with right_col:
    st.subheader("📊 Real-Time Traffic Dynamics")

    if not history_df.empty:
        st.markdown("**Vehicle Detection & Queue Buildup Over Time**")
        chart_data = history_df.set_index("frame")[["active_vehicles", "queue_length"]]
        st.line_chart(chart_data, height=160, color=["#00e676", "#ff5252"])

        st.markdown("**Average Corridor Speed Trend (km/h)**")
        st.line_chart(history_df.set_index("frame")["avg_speed"], height=160, color="#29b6f6")
    else:
        st.info("Waiting for incoming stream telemetry...")

    # 🚨 Highway Safety & Incident Feed
    st.markdown("**🚨 Highway Safety & Incident Feed**")
    incident_alerts = latest_frame.get("incident_alerts", [])
    co2_excess = latest_frame.get("co2_excess_g", 0.0)
    st.metric("Estimated Excess CO2 (g)", f"{co2_excess:.2f}")
    if incident_alerts:
        # Show recent incidents, most recent first
        for inc in reversed(incident_alerts[-5:]):  # Last 5 incidents
            with st.container(border=True):
                ts = time.strftime('%H:%M:%S', time.localtime(inc.get('timestamp', 0)))
                st.caption(f"`{ts}` | Frame {inc.get('frame_id', 0)}")
                st.markdown(f"**{inc.get('type', 'UNKNOWN')}** - {inc.get('description', '')}")
                if inc.get('severity'):
                    sev = inc['severity']
                    color = {"CRITICAL": "red", "WARNING": "orange"}.get(sev, "gray")
                    st.markdown(f":{color}[{sev}]")
    else:
        st.info("No safety incidents detected in recent frames.")



# Auto-refresh loop
if enable_auto_refresh:
    time.sleep(refresh_rate)
    st.rerun()
