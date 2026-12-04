import os
import io
from PIL import Image, ImageDraw, ImageFont
from pygments import highlight
from pygments.lexers import PythonLexer, YamlLexer
from pygments.formatters import ImageFormatter

BATCH3_SNIPPETS = [
    {
        "id": "16_cloud_subscriber_stream",
        "title": "Snapshot 16: Cloud Stream Subscriber & Local Replay Listener",
        "file": "src/cloud_subscriber.py",
        "lexer": "python",
        "code": """# Telemetry Stream Consumer (Pub/Sub & Offline JSONL Fallback)
class PubSubTelemetrySubscriber:
    def __init__(self, project_id=None, subscription_id=None, local_stream="data/output/telemetry_stream.jsonl"):
        self.local_stream_path = local_stream
        if project_id and subscription_id:
            try:
                self.subscriber = pubsub_v1.SubscriberClient()
                self.subscription_path = self.subscriber.subscription_path(project_id, subscription_id)
                self.is_cloud_enabled = True
            except Exception as exc:
                logger.warning(f"Auth unavailable: {exc}. Reverting to local stream listener.")
                self.is_cloud_enabled = False"""
    },
    {
        "id": "17_incident_ttc_hazard",
        "title": "Snapshot 17: Time-To-Collision (TTC) & Tailgating Hazard Safety",
        "file": "src/physics.py",
        "lexer": "python",
        "code": """# Highway Safety Analytics: Time-to-Collision (TTC) Hazard Calculation
def compute_ttc(self, detections: List[DetectionRecord]) -> List[Dict]:
    # Group and sort consecutive vehicles along corridor lanes
    for lane_key, vehicles in lane_groups.items():
        vehicles_sorted = sorted(vehicles, key=lambda v: v.world_coords[1])
        for i in range(len(vehicles_sorted) - 1):
            lead = vehicles_sorted[i]
            follow = vehicles_sorted[i + 1]
            rel_speed = (follow.speed_kmh - lead.speed_kmh) / 3.6  # m/s
            distance_m = abs(follow.world_coords[1] - lead.world_coords[1])
            if rel_speed > 0:
                ttc_sec = distance_m / rel_speed
                if ttc_sec < self.ttc_threshold_seconds:
                    incidents.append({"type": "TTC_HAZARD", "ttc_sec": round(ttc_sec, 2)})"""
    },
    {
        "id": "18_carbon_emission_index",
        "title": "Snapshot 18: Smart City Carbon Emission Index (CO2 Estimation)",
        "file": "src/physics.py",
        "lexer": "python",
        "code": """# Environmental Telemetry: Environmental CO2 Emission Index
def calculate_emissions(self, active_count: int, queued_count: int, dt: float) -> float:
    # Baseline cruising vehicle emission vs. Stop-and-go idling penalty
    idling_co2 = queued_count * self.idling_emission_rate_gps * dt
    moving_co2 = (active_count - queued_count) * 0.18 * dt
    total_co2_grams = (idling_co2 * self.congestion_emission_factor) + moving_co2
    
    # Cumulative grams of CO2 emitted across monitored corridor
    self.cumulative_co2 += total_co2_grams
    return round(self.cumulative_co2, 2)"""
    },
    {
        "id": "19_system_configuration",
        "title": "Snapshot 19: Centralized System Configuration & Thresholds",
        "file": "configs/config.yaml",
        "lexer": "yaml",
        "code": """# Centralized Calibration, Physics & Cloud Parameters
calibration:
  src_points: [[400.0, 75.0], [525.0, 75.0], [1322.0, 535.0], [-418.0, 535.0]]
  dst_points: [[0.0, 0.0], [21.0, 0.0], [21.0, 80.0], [0.0, 80.0]]
physics:
  queue:
    speed_threshold_kmh: 5.0
    moderate_threshold: 2
    high_threshold: 4
  incident:
    ttc_threshold_seconds: 1.5
    stalled_speed_threshold_kmh: 3.0"""
    },
    {
        "id": "20_structured_logger",
        "title": "Snapshot 20: Structured Production Console Logging Utility",
        "file": "src/utils/logger.py",
        "lexer": "python",
        "code": """# Standardized Structured Console Logger
def setup_logger(name: str = "traffic_cctv", level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(level)
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger"""
    }
]

out_dir = r"d:\Local Disk D_10620261653\TRAFFIC\code_snapshots"
os.makedirs(out_dir, exist_ok=True)

for item in BATCH3_SNIPPETS:
    formatter = ImageFormatter(
        font_name="Consolas",
        font_size=17,
        style="monokai",
        line_numbers=True,
        line_number_start=1
    )
    lexer = YamlLexer() if item.get("lexer") == "yaml" else PythonLexer()
    png_bytes = highlight(item["code"], lexer, formatter)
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

print("5 additional snapshots generated successfully.")
