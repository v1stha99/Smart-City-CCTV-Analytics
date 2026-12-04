import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
import os

def update_presentation():
    src_pptx = "review 2 ppt.pptx"
    out_pptx = "review 2 ppt_updated.pptx"

    print(f"Loading {src_pptx}...")
    prs = pptx.Presentation(src_pptx)

    # Helper to style paragraphs
    def format_para(p, text, bold_prefix="", font_size=14, space_after=6, bold=False, color_rgb=(50, 50, 50)):
        p.text = ""
        p.space_after = Pt(space_after)
        p.space_before = Pt(2)
        if bold_prefix:
            r_bold = p.add_run()
            r_bold.text = bold_prefix + " "
            r_bold.font.bold = True
            r_bold.font.name = "Calibri"
            r_bold.font.size = Pt(font_size)
            r_bold.font.color.rgb = RGBColor(0, 51, 102) # Navy Blue
        
        r_text = p.add_run()
        r_text.text = text
        r_text.font.bold = bold
        r_text.font.name = "Calibri"
        r_text.font.size = Pt(font_size)
        r_text.font.color.rgb = RGBColor(*color_rgb)

    # ----------------------------------------------------
    # SLIDE 2: AIM (Fix minor typos)
    # ----------------------------------------------------
    s2 = prs.slides[1]
    for shp in s2.shapes:
        if shp.name == "Content Placeholder 2":
            tf = shp.text_frame
            tf.clear()
            items = [
                ("Core Purpose:", "Develop an automated edge-to-cloud computer vision and telemetry pipeline to transform standard, angled 2D CCTV surveillance feeds into calibrated, real-world metric traffic intelligence."),
                ("Non-Intrusive Sensing:", "Eliminate the reliance on expensive, high-maintenance road sensors (such as inductive loops) by leveraging existing municipal camera infrastructure."),
                ("Spatial Transformation:", "Overcome camera perspective distortion by applying planar homography transformations, mapping 2D ground-contact coordinates to an orthogonal Bird's-Eye View (BEV)."),
                ("Actionable Analytics:", "Perform continuous corridor velocity profiling with jitter rejection (EMA) and evaluate intersection queue congestion states in real time."),
                ("Scalable Delivery:", "Stream real-time traffic telemetry to Google Cloud Pub/Sub with resilient local failover, delivering live operational KPIs via an interactive Streamlit dashboard.")
            ]
            for idx, (prefix, body) in enumerate(items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                format_para(p, body, bold_prefix=prefix, font_size=14, space_after=8)
            print("Slide 2 (Aim) updated.")

    # ----------------------------------------------------
    # SLIDE 3: ABSTRACT (Fix typo and format into clean points)
    # ----------------------------------------------------
    s3 = prs.slides[2]
    for shp in s3.shapes:
        if shp.name == "Content Placeholder 2":
            tf = shp.text_frame
            tf.clear()
            abstract_items = [
                ("Urban Surveillance Problem:", "Rapid urbanization has increased traffic congestion; conventional municipal CCTV systems act purely as passive video recorders requiring labor-intensive manual observation without real-time spatial intelligence."),
                ("Automated End-to-End Pipeline:", "This capstone introduces 'Smart City CCTV Analytics', an edge-to-cloud computer vision system that automatically transforms angled CCTV video into calibrated, real-world vehicular telemetry."),
                ("Detection & Tracking:", "Ultralytics YOLOv8 Nano performs high-throughput multi-class vehicle detection, while DeepSORT maintains robust track identities across consecutive frames using Kalman motion filtering and cosine appearance embeddings."),
                ("Spatial Homography & Kinematics:", "A 4-point planar Homography transformation converts the camera's perspective view into an orthogonal Bird's-Eye View (BEV). An adaptive EMA physics engine (alpha=0.30) calculates stable metric velocities and monitors geometric queue zones."),
                ("Cloud Telemetry & Operations Dashboard:", "Real-time traffic metrics are streamed to Google Cloud Pub/Sub with automatic local in-memory fallback, and rendered on an interactive Streamlit operations dashboard for traffic engineers.")
            ]
            for idx, (prefix, body) in enumerate(abstract_items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                format_para(p, body, bold_prefix=prefix, font_size=13, space_after=8)
            print("Slide 3 (Abstract) updated.")

    # ----------------------------------------------------
    # SLIDE 6: RESEARCH GAP (Format into structured points per user request)
    # ----------------------------------------------------
    s6 = prs.slides[5]
    for shp in s6.shapes:
        if shp.name == "Content Placeholder 2":
            tf = shp.text_frame
            tf.clear()
            gap_items = [
                ("Perspective Distortion vs. Metric Ground Truth:", "Conventional CCTV vision estimates speed from uncalibrated 2D pixel displacements (u, v), ignoring perspective foreshortening instead of applying planar homography for metric ground coordinates (X, Y)."),
                ("Tracker ID Instability & Occlusion Drift:", "Standard tracking models depend solely on spatial overlap (IoU) without appearance re-identification embeddings, leading to frequent ID switches and broken trajectories during vehicular occlusions."),
                ("Trajectory Noise & Numerical Jitter:", "Frame-by-frame projective velocity differentiation suffers from severe bounding-box jitter (+/- 25 km/h) without adaptive smoothing (EMA) coupled with metric calibration."),
                ("Coarse Density vs. Dynamic Queue Detection:", "Existing systems count total vehicles across full frames rather than evaluating point-in-polygon containment coupled with velocity thresholds (<5.0 km/h) to measure actual queue lengths."),
                ("Heavy Compute vs. Edge Real-Time Feasibility:", "State-of-the-art vision models require high-end server GPUs, leaving an operational gap for lightweight architectures (YOLOv8 Nano) sustaining 20+ FPS on edge CPUs."),
                ("Decoupled Telemetry & Resilient Buffering:", "Academic prototypes process video offline in notebooks without non-blocking edge-to-cloud streaming (Google Cloud Pub/Sub) and automatic local disk fallback during network outages.")
            ]
            for idx, (prefix, body) in enumerate(gap_items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                format_para(p, body, bold_prefix=prefix, font_size=12.5, space_after=7)
            print("Slide 6 (Research Gap) updated with structured bullet points.")

    # ----------------------------------------------------
    # SLIDE 9: DFD LEVEL 0 (Embed Diagram)
    # ----------------------------------------------------
    s9 = prs.slides[8]
    # Update title
    for shp in s9.shapes:
        if shp.name == "TextBox 8":
            shp.text_frame.clear()
            p = shp.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = "Data Flow Diagram - Level 0"
            r.font.bold = True
            r.font.size = Pt(24)
            r.font.color.rgb = RGBColor(0, 51, 102)
            shp.left = Inches(0.92)
            shp.top = Inches(0.65)
            shp.width = Inches(11.5)
            shp.height = Inches(0.8)

    dfd0_img = os.path.join("extracted_diagrams", "dfd0_diagram.png")
    if os.path.exists(dfd0_img):
        # Remove any existing picture
        for shp in list(s9.shapes):
            if shp.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.PICTURE:
                s9.shapes._spTree.remove(shp._element)
        s9.shapes.add_picture(dfd0_img, Inches(1.2), Inches(1.6), Inches(10.8), Inches(4.8))
        print("Slide 9: Level 0 DFD diagram embedded.")

    # ----------------------------------------------------
    # SLIDE 11: USE CASE DIAGRAM (Embed Diagram)
    # ----------------------------------------------------
    s11 = prs.slides[10]
    for shp in s11.shapes:
        if shp.name == "Title 1":
            shp.top = Inches(0.65)
            shp.height = Inches(0.8)
    usecase_img = os.path.join("extracted_diagrams", "usecase_diagram.png")
    if os.path.exists(usecase_img):
        for shp in list(s11.shapes):
            if shp.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.PICTURE:
                s11.shapes._spTree.remove(shp._element)
        s11.shapes.add_picture(usecase_img, Inches(3.2), Inches(1.5), Inches(7.0), Inches(5.3))
        print("Slide 11: Use Case Diagram embedded.")

    # ----------------------------------------------------
    # SLIDE 12: SEQUENCE DIAGRAM (Embed Diagram)
    # ----------------------------------------------------
    s12 = prs.slides[11]
    for shp in s12.shapes:
        if shp.name == "Title 1":
            shp.top = Inches(0.65)
            shp.height = Inches(0.8)
    seq_img = os.path.join("extracted_diagrams", "sequence_diagram.png")
    if os.path.exists(seq_img):
        for shp in list(s12.shapes):
            if shp.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.PICTURE:
                s12.shapes._spTree.remove(shp._element)
        s12.shapes.add_picture(seq_img, Inches(1.2), Inches(1.5), Inches(10.8), Inches(5.2))
        print("Slide 12: Sequence Diagram embedded.")

    # ----------------------------------------------------
    # SLIDE 15: EXPERIMENTS AND RESULTS (Comprehensive final report metrics)
    # ----------------------------------------------------
    s15 = prs.slides[14]
    for shp in s15.shapes:
        if shp.name == "Content Placeholder 2":
            tf = shp.text_frame
            tf.clear()
            results_items = [
                ("Object Detection Accuracy (YOLOv8 Nano):", "Achieved 85.6% mAP@0.50 and 79.4% mAP@0.50:0.95 across core traffic classes (Cars: 96.1%, Buses: 97.5%, Trucks: 94.8%, Two-wheelers: 88.4%), outperforming Faster R-CNN (78.6%) and YOLOv5s (71.2%) with only 3.2M parameters."),
                ("Tracking Persistence (DeepSORT + BEV Re-ID):", "Achieved 84.7% MOTA and 83.9% IDF1; ground-contact anchor association reduced total identity switches by 73.5% (from 34 down to 9 switches across 4,500 continuous evaluation frames)."),
                ("Spatial Homography Precision:", "Planar metric reprojection error bounded within 0.08 m (near field) to 0.32 m (far approach), achieving <0.70% relative distance error across the core 65m corridor."),
                ("Kinematics & Queue Analytics:", "Adaptive EMA velocity filter (alpha=0.30) achieved 1.58 km/h RMSE against ground truth with 1-frame lag and under 2 us latency; ray-casting polygon containment reliably identified queue build-up."),
                ("End-to-End Latency & Throughput:", "Delivered 20.7 ms total latency (52.6 FPS) on edge GPU, and 43.7 ms latency (23.4 FPS) on commodity quad-core CPU, comfortably satisfying real-time 30 FPS video rates."),
                ("Economic & Bandwidth Efficiency:", "Rs. 0 prototype development cost using open-source tools; single-junction pilot costs Rs. 36,200 (vs. Rs. 74,000 cloud API / Rs. 45,000 manual); 99.98% bandwidth reduction (0.8 KB/s JSON vs 4 Mbps video)."),
                ("Software Reliability & Resilience:", "100% test pass rate across 30+ Pytest unit and integration test suites; zero data loss during cloud connection dropouts via local memory buffer spooling.")
            ]
            for idx, (prefix, body) in enumerate(results_items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                format_para(p, body, bold_prefix=prefix, font_size=11.5, space_after=6)
            print("Slide 15 (Experiments and Results) updated with final benchmarks.")

    # ----------------------------------------------------
    # SLIDE 16: CONCLUSION (Structured synthesis from Chapter 8)
    # ----------------------------------------------------
    s16 = prs.slides[15]
    for shp in s16.shapes:
        if shp.name == "Content Placeholder 2":
            tf = shp.text_frame
            tf.clear()
            conclusion_items = [
                ("Non-Intrusive Spatial Intelligence:", "Successfully demonstrated that commodity, angled 2D CCTV cameras can be converted into metric traffic intelligence sensors using YOLOv8n, DeepSORT, and Planar Homography, eliminating the need for disruptive road-embedded sensors."),
                ("High Precision & Real-Time Edge Throughput:", "Achieved 85.6% detection mAP, 84.7% tracking MOTA, <0.30 m spatial calibration error, and 1.58 km/h velocity RMSE, sustaining real-time processing on standard edge CPUs (23.4 FPS) and GPUs (52.6 FPS)."),
                ("Economic & Operational Viability:", "Eliminated software licensing overhead (Rs. 0 prototype cost) and reduced WAN transmission bandwidth by 99.98% via structured JSON telemetry, reaching operational cost breakeven within 2.4 months."),
                ("Future Research Scope:", "Future extensions will focus on dynamic keypoint auto-calibration to cancel wind-induced pole sway, multi-camera vehicle re-identification (Re-ID) for corridor travel-time matrices, and ATSC adaptive traffic signal split optimization.")
            ]
            for idx, (prefix, body) in enumerate(conclusion_items):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                format_para(p, body, bold_prefix=prefix, font_size=13, space_after=8)
            print("Slide 16 (Conclusion) updated.")

    # ----------------------------------------------------
    # SLIDE 17: REFERENCES (Format into 10 IEEE Citations matching template)
    # ----------------------------------------------------
    s17 = prs.slides[16]
    for shp in s17.shapes:
        if shp.name == "Rectangle 3":
            tf = shp.text_frame
            tf.clear()
            ieee_refs = [
                "[1] J. Redmon, S. Divvala, R. Girshick, and A. Farhadi, 'You only look once: Unified, real-time object detection,' in Proc. IEEE CVPR, 2016, pp. 779-788.",
                "[2] A. Bochkovskiy, C.-Y. Wang, and H.-Y. M. Liao, 'YOLOv4: Optimal speed and accuracy of object detection,' arXiv:2004.10934, 2020.",
                "[3] C.-Y. Wang, A. Bochkovskiy, and H.-Y. M. Liao, 'YOLOv7: Trainable bag-of-freebies sets new state-of-the-art,' in Proc. IEEE/CVF CVPR, 2023, pp. 7464-7475.",
                "[4] A. Bewley, Z. Ge, L. Ott, F. Ramos, and B. Upcroft, 'Simple online and realtime tracking,' in Proc. IEEE ICIP, 2016, pp. 3464-3468.",
                "[5] N. Wojke, A. Bewley, and D. Paulus, 'Simple online and realtime tracking with a deep association metric,' in Proc. IEEE ICIP, 2017, pp. 3645-3649.",
                "[6] R. Hartley and A. Zisserman, Multiple View Geometry in Computer Vision, 2nd ed. Cambridge: Cambridge Univ. Press, 2004.",
                "[7] Z. Zhang, Z. He, and Y. Xiao, 'A traffic surveillance system for obtaining comprehensive information based on instance segmentation,' IEEE Trans. Intell. Transp. Syst., vol. 22, no. 11, pp. 7040-7055, 2021.",
                "[8] Y. Liu, P. Sun, S. Wambura, and Z. Ding, 'A robust vehicle detection scheme for intelligent traffic surveillance,' IEEE Access, vol. 8, pp. 139299-139312, 2020.",
                "[9] M. A. B. Zuraimi and F. H. K. Zaman, 'Vehicle detection and tracking using YOLO and DeepSORT,' in Proc. IEEE ISCAIE, 2021, pp. 23-29.",
                "[10] Z. Miao, X. Chen, C. Chen, and X. Luan, 'Efficient edge computing device for traffic monitoring using deep learning detectors,' IEEE Can. J. Electr. Comput. Eng., vol. 46, no. 4, pp. 371-379, 2023."
            ]
            for idx, ref in enumerate(ieee_refs):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = ref
                p.space_after = Pt(4)
                p.space_before = Pt(1)
                for r in p.runs:
                    r.font.name = "Calibri"
                    r.font.size = Pt(10.5)
                    r.font.color.rgb = RGBColor(50, 50, 50)
            print("Slide 17 (References) updated with IEEE citations.")

    # Save to out_pptx
    prs.save(out_pptx)
    print(f"Successfully saved updated presentation to {out_pptx}!")

if __name__ == "__main__":
    update_presentation()
