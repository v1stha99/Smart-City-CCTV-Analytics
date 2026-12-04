import os
import io
from PIL import Image, ImageDraw, ImageFont
from pygments import highlight
from pygments.lexers import PythonLexer
from pygments.formatters import ImageFormatter

ADDITIONAL_SNIPPETS = [
    {
        "id": "13_bev_radar_mapping",
        "title": "Snapshot 13: 2D Bird's-Eye View (BEV) Radar Synthesis",
        "file": "src/bev_visualizer.py",
        "code": """# Top-Down Bird's-Eye View (BEV) Ground Plane Visualizer
class BEVVisualizer:
    def __init__(self, calibrator: HomographyTransformer, bev_w=600, bev_h=400):
        self.calibrator = calibrator
        self.bev_width = bev_w
        self.bev_height = bev_h
        
        # Determine real-world ground meters per display pixel
        max_x = float(np.max(calibrator.dst_points[:, 0]))
        max_y = float(np.max(calibrator.dst_points[:, 1]))
        self.m_per_px_x = max_x / max(1, (bev_w - 40))
        self.m_per_px_y = max_y / max(1, (bev_h - 40))
        self.meters_per_pixel = max(self.m_per_px_x, self.m_per_px_y)"""
    },
    {
        "id": "14_latency_profiling",
        "title": "Snapshot 14: Granular Latency Profiling & FPS Benchmark",
        "file": "src/benchmark.py",
        "code": """# Pipeline Latency Profiler & Hardware Bottleneck Audit
def run_benchmark(self, video_path: str, max_frames: int = 60) -> Dict:
    stage_timings = {"detect_ms": [], "track_ms": [], "physics_ms": [], "total_ms": []}
    
    for frame_id, frame in stream.stream_frames():
        # Measure YOLOv8 Detection Latency
        t0 = time.perf_counter()
        raw_telemetry = self.pipeline.detector.detect_frame(frame_id, frame)
        stage_timings["detect_ms"].append((time.perf_counter() - t0) * 1000.0)

        # Measure DeepSORT Tracking Latency
        t0 = time.perf_counter()
        tracked = self.pipeline.tracker.update(raw_telemetry.detections, frame, frame_id)
        stage_timings["track_ms"].append((time.perf_counter() - t0) * 1000.0)"""
    },
    {
        "id": "15_geometry_unit_tests",
        "title": "Snapshot 15: Geometric Homography & Verification Unit Tests",
        "file": "tests/test_tracking_calibration.py",
        "code": """# Pytest Geometry Validation: Perspective Inversion & Distance Check
def test_homography_exact_geometry():
    src_points = [(0.0, 0.0), (100.0, 0.0), (100.0, 200.0), (0.0, 200.0)]
    dst_points = [(0.0, 0.0), (10.0, 0.0), (10.0, 20.0), (0.0, 20.0)]
    calibrator = HomographyTransformer(src_points, dst_points)

    # Validate forward & inverse projection
    assert calibrator.transform_point(50.0, 100.0) == (5.0, 10.0)
    assert calibrator.inverse_transform_point(5.0, 10.0) == (50.0, 100.0)

    # Validate ground truth distance within 0.1% error margin
    dist_m = calibrator.compute_ground_distance((0.0, 0.0), (100.0, 0.0))
    assert pytest.approx(dist_m, rel=1e-3) == 10.0"""
    }
]

out_dir = r"d:\Local Disk D_10620261653\TRAFFIC\code_snapshots"
os.makedirs(out_dir, exist_ok=True)

for item in ADDITIONAL_SNIPPETS:
    formatter = ImageFormatter(
        font_name="Consolas",
        font_size=17,
        style="monokai",
        line_numbers=True,
        line_number_start=1
    )
    png_bytes = highlight(item["code"], PythonLexer(), formatter)
    code_img = Image.open(io.BytesIO(png_bytes))

    title_bar_height = 48
    padding = 24
    footer_height = 36
    total_w = code_img.width + (padding * 2)
    total_h = code_img.height + title_bar_height + padding + footer_height

    final_img = Image.new("RGBA", (total_w, total_h), (30, 30, 30, 255))
    draw = ImageDraw.Draw(final_img)

    # Window Header background
    draw.rectangle([(0, 0), (total_w, title_bar_height)], fill=(40, 42, 48, 255))

    # Traffic dots
    dot_radius = 6
    dots = [(20, (255, 95, 86)), (38, (255, 189, 46)), (56, (39, 201, 63))]
    for x_center, color in dots:
        draw.ellipse(
            [(x_center - dot_radius, title_bar_height // 2 - dot_radius),
             (x_center + dot_radius, title_bar_height // 2 + dot_radius)],
            fill=color
        )

    try:
        font_title = ImageFont.truetype("arial.ttf", 15)
        font_footer = ImageFont.truetype("arial.ttf", 13)
    except:
        font_title = ImageFont.load_default()
        font_footer = ImageFont.load_default()

    draw.text((80, 14), item["title"], fill=(220, 220, 220, 255), font=font_title)
    final_img.paste(code_img, (padding, title_bar_height + 12))

    draw.rectangle([(0, total_h - footer_height), (total_w, total_h)], fill=(24, 25, 28, 255))
    draw.text((padding, total_h - 26), f"File: {item['file']}", fill=(140, 145, 155, 255), font=font_footer)

    out_path = os.path.join(out_dir, f"{item['id']}.png")
    final_img.save(out_path)
    print(f"Generated: {out_path}")

print("3 additional snapshots generated.")
