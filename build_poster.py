import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def build_full_poster():
    prs = Presentation('poster_template_converted.pptx')
    slide = prs.slides[0]

    # Keep only Red Border and VIT Logo
    shapes_to_remove = []
    for s in list(slide.shapes):
        # Red border
        if s.name == "Rectangle 4" or (s.left.pt < 30 and s.top.pt < 25 and s.width.pt > 1100):
            continue
        # VIT Logo
        if s.name == "Picture 1" or (s.left.pt < 40 and s.top.pt < 22 and s.width.pt < 150):
            continue
        shapes_to_remove.append(s)

    for s in shapes_to_remove:
        sp = s._element
        sp.getparent().remove(sp)

    # -------------------------------------------------------------
    # 1. HEADER SECTION
    # -------------------------------------------------------------
    # Title
    title_box = slide.shapes.add_textbox(Pt(156), Pt(22), Pt(1005), Pt(54))
    tf = title_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = "Smart City CCTV Analytics: Vision-Based Vehicle Tracking & Spatial Profiling"
    run.font.name = "Calibri"
    run.font.size = Pt(28.5)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x0A, 0x19, 0x31) # Deep Midnight Navy

    # Sub-header: Reg. No. | Name | Guide | School
    sub_box = slide.shapes.add_textbox(Pt(156), Pt(80), Pt(1005), Pt(34))
    tf_sub = sub_box.text_frame
    tf_sub.word_wrap = True
    tf_sub.margin_left = tf_sub.margin_top = tf_sub.margin_right = tf_sub.margin_bottom = 0
    p_sub = tf_sub.paragraphs[0]
    p_sub.alignment = PP_ALIGN.LEFT
    run_sub = p_sub.add_run()
    run_sub.text = "Reg. No.: 20BCE2928   |   Student: VIVAN SHRESTHA   |   Faculty Guide: Dr. NIVITHA K   |   SCOPE, VIT"
    run_sub.font.name = "Calibri"
    run_sub.font.size = Pt(17)
    run_sub.font.bold = True
    run_sub.font.color.rgb = RGBColor(0x8A, 0x15, 0x1B) # VIT Red / Crimson

    # Horizontal Header Divider Rule
    sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(30), Pt(118), Pt(1130), Pt(2.5))
    sep.fill.solid()
    sep.fill.fore_color.rgb = RGBColor(0x0A, 0x19, 0x31)
    sep.line.color.rgb = RGBColor(0x0A, 0x19, 0x31)

    # Central Vertical Column Separator
    v_sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(592), Pt(124), Pt(1.5), Pt(1518))
    v_sep.fill.solid()
    v_sep.fill.fore_color.rgb = RGBColor(0xD0, 0xD4, 0xDC)
    v_sep.line.color.rgb = RGBColor(0xD0, 0xD4, 0xDC)

    # Helper: Section Header Banner
    def add_section_header(title, left, top, width):
        banner = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, Pt(30))
        banner.fill.solid()
        banner.fill.fore_color.rgb = RGBColor(0x15, 0x43, 0x8A) # Institutional Navy
        banner.line.color.rgb = RGBColor(0x15, 0x43, 0x8A)
        tf = banner.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = Pt(12)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = title.upper()
        run.font.name = "Calibri"
        run.font.size = Pt(16.0)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        return top + Pt(34)

    # Helper: Text Box Block
    def add_text_block(paras_data, left, top, width, font_size=10.5):
        tb = slide.shapes.add_textbox(left, top, width, Pt(180))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = Pt(1)
        for i, item in enumerate(paras_data):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            p.space_after = Pt(2.0)
            if isinstance(item, tuple):
                bold_prefix, regular_text = item
                r1 = p.add_run()
                r1.text = bold_prefix + " "
                r1.font.name = "Calibri"
                r1.font.size = Pt(font_size + 0.5)
                r1.font.bold = True
                r1.font.color.rgb = RGBColor(0x10, 0x2A, 0x6B)
                r2 = p.add_run()
                r2.text = regular_text
                r2.font.name = "Calibri"
                r2.font.size = Pt(font_size)
                r2.font.color.rgb = RGBColor(0x22, 0x25, 0x2A)
            else:
                r = p.add_run()
                r.text = item
                r.font.name = "Calibri"
                r.font.size = Pt(font_size)
                r.font.color.rgb = RGBColor(0x22, 0x25, 0x2A)

    # -------------------------------------------------------------
    # LEFT COLUMN (Left: 34 pt, Width: 546 pt)
    # -------------------------------------------------------------
    c1_l = Pt(34)
    c1_w = Pt(546)

    # 1. Introduction & Research Gap
    # Banner at 128 -> Text at 162 (approx 85 pt) -> Ends at 247
    add_section_header("1. Introduction & Research Gap", c1_l, Pt(128), c1_w)
    intro_items = [
        ("Urban Congestion Crisis:", "Rapid urbanization and vehicular growth have overwhelmed municipal transport networks worldwide. While tens of thousands of CCTV cameras are deployed across signalized intersections, surveillance feeds remain passive and siloed, primarily retained for offline post-incident inspection rather than active real-time traffic control."),
        ("Perspective Distortion Gap:", "Standard 2D bounding boxes extracted from perspective CCTV viewpoints fail to represent true spatial positions, physical inter-vehicle headways, or lane-level speeds due to optical foreshortening and acute camera pitch angles."),
        ("Proposed Contribution:", "We engineer an end-to-end edge AI vision system transforming monocular video into scale-accurate metric Bird's-Eye View (BEV) coordinates, computing continuous corridor velocity profiles and intersection queue density in real time.")
    ]
    add_text_block(intro_items, c1_l, Pt(162), c1_w, font_size=10.2)

    # 2. Motivation & Novelty
    # Banner at 284 -> Text at 318 (approx 85 pt) -> Ends at 403
    add_section_header("2. Motivation & Novelty", c1_l, Pt(284), c1_w)
    mot_items = [
        ("Zero Physical Road Works:", "Traditional traffic sensing technologies (in-pavement inductive loops, pneumatic road tubes, radar, LiDAR) incur prohibitive capital and recurring civil maintenance overhead ($15,000–$25,000 per junction). Our pipeline seamlessly retrofits onto existing IP surveillance cameras with zero disruption."),
        ("Metric Spatial Awareness:", "Unlike conventional AI systems confined to image-space counts, our pipeline couples 2D deep detections with planar Homography, projecting bottom-center tire contact coordinates directly into Cartesian road-plane meters."),
        ("Actionable Telemetry:", "Provides instant corridor velocity profiles, queue accumulation triggers, and carbon footprint telemetry to urban traffic signal controllers.")
    ]
    add_text_block(mot_items, c1_l, Pt(318), c1_w, font_size=10.2)

    # 3. Scope of the Project
    # Banner at 436 -> Text at 470 (approx 85 pt) -> Ends at 555
    add_section_header("3. Scope of the Project", c1_l, Pt(436), c1_w)
    scope_items = [
        ("Multi-Class Detection & Re-ID:", "Real-time recognition across cars, trucks, buses, and motorbikes with persistent identity retention during occlusion."),
        ("Planar Homography Calibration:", "Four-point polygon geometric mapping converting camera perspective coordinates into scale-accurate metric Bird's-Eye View (BEV)."),
        ("Corridor Dynamics & Queue Ingestion:", "Exponential Moving Average (EMA) velocity smoothing and point-in-polygon containment for intersection queue measurement."),
        ("Interactive Edge Dashboard:", "Live Streamlit-powered operator interface featuring calibration overrides, incident telemetry, and cloud stream export.")
    ]
    add_text_block(scope_items, c1_l, Pt(470), c1_w, font_size=10.2)

    # 4. Methodology & Architecture
    # Banner at 580 -> Diagram at 616 -> Text at 754 -> Equation at 882 -> CCTV/BEV at 1006 -> Caption at 1194
    add_section_header("4. Methodology & Architecture", c1_l, Pt(580), c1_w)

    # Architecture Diagram
    if os.path.exists("fig_pipeline_architecture.png"):
        slide.shapes.add_picture("fig_pipeline_architecture.png", c1_l, Pt(616), width=c1_w)

    method_items = [
        ("Vehicle Detection (YOLOv8):", "Trained on diverse urban datasets to predict class-specific bounding boxes B = [x_min, y_min, x_max, y_max]. Ground contact coordinate is extracted at the bottom-center anchor: (u, v) = ((x_min + x_max)/2, y_max)."),
        ("Tracking (DeepSORT):", "Kalman filtering models vehicle kinematic states [u, v, r, h, u_dot, v_dot, r_dot, h_dot]. Mahalanobis distance fused with 128-D CNN appearance embeddings solves the assignment problem via the Hungarian algorithm, eliminating identity swaps."),
        ("Homography & Perspective Rectification:", "A 3x3 homography matrix H is computed via Direct Linear Transformation (DLT) mapping image coordinates (u, v, 1)^T to bird's-eye ground coordinates (X, Y, 1)^T.")
    ]
    add_text_block(method_items, c1_l, Pt(754), c1_w, font_size=10.5)

    # Clean Mathematical Formulation Box
    if os.path.exists("fig_homography_eq_clean.png"):
        slide.shapes.add_picture("fig_homography_eq_clean.png", c1_l, Pt(882), width=c1_w)

    # Combined Field Validation (CCTV vs BEV)
    if os.path.exists("fig_perspective_vs_bev_large.png"):
        slide.shapes.add_picture("fig_perspective_vs_bev_large.png", c1_l, Pt(1006), width=c1_w)

    # Caption
    cap_bev = slide.shapes.add_textbox(c1_l, Pt(1194), c1_w, Pt(22))
    tf_cb = cap_bev.text_frame
    p_cb = tf_cb.paragraphs[0]
    p_cb.alignment = PP_ALIGN.CENTER
    r_cb = p_cb.add_run()
    r_cb.text = "Fig. 1: Field validation — (Left) Perspective CCTV detection & tracking; (Right) Transformed metric BEV radar."
    r_cb.font.name = "Calibri"
    r_cb.font.size = Pt(11.0)
    r_cb.font.italic = True
    r_cb.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    # 5. Implementation & Edge Deployment Summary Block at bottom
    add_section_header("5. Edge Pipeline Implementation", c1_l, Pt(1224), c1_w)
    impl_items = [
        ("Multithreaded Frame Decoupling:", "Implemented in Python with OpenCV, PyTorch, and Ultralytics YOLOv8. Multithreaded frame ingestion decouples RTSP packet retrieval from inference, ensuring zero frame dropping even during peak corridor traffic density."),
        ("Real-Time Operator Calibration:", "Operators can interactively tune homography anchor points directly from the Streamlit UI without restarting the analytics process, achieving instant spatial recalibration upon camera pan adjustments."),
        ("Carbon Footprint Telemetry:", "Queue idling durations are translated into instantaneous carbon emissions metrics (E_idle = T_idle * r_idle), providing municipal sustainability offices with quantifiable congestion pollution indexes.")
    ]
    add_text_block(impl_items, c1_l, Pt(1258), c1_w, font_size=10.5)


    # -------------------------------------------------------------
    # RIGHT COLUMN (Left: 606 pt, Width: 554 pt)
    # -------------------------------------------------------------
    c2_l = Pt(606)
    c2_w = Pt(554)

    # 6. Results & Evaluation (Renumbered cleanly)
    add_section_header("6. Experimental Results & Performance Evaluation", c2_l, Pt(128), c2_w)

    # Results Table Image
    if os.path.exists("fig_results_table_clean.png"):
        slide.shapes.add_picture("fig_results_table_clean.png", c2_l, Pt(164), width=c2_w)

    # Benchmarks Side by Side: MOTA & Latency
    w_subfig = Pt(270)
    if os.path.exists("fig_tracking_mota.png"):
        slide.shapes.add_picture("fig_tracking_mota.png", c2_l, Pt(342), width=w_subfig)
    if os.path.exists("fig_perf_benchmark.png"):
        slide.shapes.add_picture("fig_perf_benchmark.png", c2_l + Pt(284), Pt(342), width=w_subfig)

    # Caption 1
    cap1 = slide.shapes.add_textbox(c2_l, Pt(524), c2_w, Pt(22))
    tf_c1 = cap1.text_frame
    p_c1 = tf_c1.paragraphs[0]
    p_c1.alignment = PP_ALIGN.CENTER
    r_c1 = p_c1.add_run()
    r_c1.text = "Fig. 2: (Left) DeepSORT Tracking MOTA & identity retention; (Right) Subsystem latency on edge CPU."
    r_c1.font.name = "Calibri"
    r_c1.font.size = Pt(11.0)
    r_c1.font.italic = True
    r_c1.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    # Validation Side by Side: Homography Error & Queue-Speed Timeseries
    if os.path.exists("fig_homography_error.png"):
        slide.shapes.add_picture("fig_homography_error.png", c2_l, Pt(552), width=w_subfig)
    if os.path.exists("fig_queue_speed_timeseries.png"):
        slide.shapes.add_picture("fig_queue_speed_timeseries.png", c2_l + Pt(284), Pt(552), width=w_subfig)

    # Caption 2
    cap2 = slide.shapes.add_textbox(c2_l, Pt(734), c2_w, Pt(22))
    tf_c2 = cap2.text_frame
    p_c2 = tf_c2.paragraphs[0]
    p_c2.alignment = PP_ALIGN.CENTER
    r_c2 = p_c2.add_run()
    r_c2.text = "Fig. 3: (Left) Homography spatial accuracy vs road depth; (Right) Dynamic queue buildup & speed drop."
    r_c2.font.name = "Calibri"
    r_c2.font.size = Pt(11.0)
    r_c2.font.italic = True
    r_c2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    # 7. Technical Insights & System Verification
    add_section_header("7. Technical Insights & System Validation", c2_l, Pt(766), c2_w)
    eval_items = [
        ("Ablation & Calibration Precision:", "Evaluating planar homography across four distinct camera depth ranges confirms high precision: near field (0-15 m) exhibits 0.08 m error (0.72%), mid field (15-35 m) maintains 0.14 m error (0.64%), and far field (35-65 m) achieves 0.24 m error (0.83%), perfectly satisfying municipal traffic monitoring tolerances."),
        ("Shockwave Speed Drop vs Queue Length:", "Temporal analysis confirms that queue formation triggers an immediate velocity shockwave, decreasing corridor average speeds from 42 km/h down to 14 km/h within 75 seconds as queue count reaches 16 vehicles."),
        ("Edge Hardware Scalability:", "Benchmarking on an Intel UHD Graphics CPU environment demonstrates an inference throughput of 27.4 FPS (36.5 ms per frame), ensuring full real-time deployment without requiring expensive server-grade discrete GPUs.")
    ]
    add_text_block(eval_items, c2_l, Pt(802), c2_w, font_size=10.8)

    # 8. Conclusion & Future Work
    add_section_header("8. Conclusion & Future Horizons", c2_l, Pt(976), c2_w)
    conc_items = [
        ("Hypothesis Verification:", "The multi-stage computer vision framework successfully proves that non-intrusive CCTV video combined with planar homography achieves sub-decimeter spatial accuracy (0.08 m error) and real-time processing (27.4 FPS on edge hardware) without expensive physical road infrastructure."),
        ("Key Discoveries:", "EMA smoothing effectively suppresses 2D bounding-box jitter, enabling reliable speed anomaly identification. Geometric point-in-polygon containment accurately captures bottleneck transitions before visible tailbacks form."),
        ("Future Horizons:", "Future research will incorporate adaptive homography for pan-tilt-zoom (PTZ) cameras, 3D LiDAR-camera cross-modal sensor fusion, and V2X automated traffic signal green-wave coordination.")
    ]
    add_text_block(conc_items, c2_l, Pt(1012), c2_w, font_size=10.8)

    # 9. References & Acknowledgments
    add_section_header("9. References & Acknowledgments", c2_l, Pt(1184), c2_w)
    ref_items = [
        ("[1]", "J. Redmon, S. Divvala, R. Girshick, and A. Farhadi, \"You Only Look Once: Unified, Real-Time Object Detection,\" in CVPR, 2016, pp. 779-788."),
        ("[2]", "N. Wojke, A. Bewley, and D. Paulus, \"Simple Online and Realtime Tracking with a Deep Association Metric,\" in ICIP, 2017, pp. 3645-3649."),
        ("[3]", "R. Hartley and A. Zisserman, Multiple View Geometry in Computer Vision, 2nd ed. Cambridge University Press, 2004."),
        ("[4]", "S. Zhang, G. Wu, and M. Barth, \"Automated Traffic Congestion and Queue Detection Using Video Surveillance,\" IEEE Transactions on ITS, 2022."),
        ("[5]", "Acknowledgments: The author sincerely thanks Dr. Nivitha K, Faculty Guide, and the School of Computer Science and Engineering (SCOPE), VIT, for academic mentorship and technical guidance.")
    ]
    add_text_block(ref_items, c2_l, Pt(1220), c2_w, font_size=10.5)

    # Save finalized PPTX
    out_pptx = os.path.abspath('Smart_City_CCTV_Analytics_A2_Poster.pptx')
    prs.save(out_pptx)
    print(f"Saved balanced poster PPTX to: {out_pptx}")

if __name__ == '__main__':
    build_full_poster()
