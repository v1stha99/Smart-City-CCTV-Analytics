import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def insert_conclusion(docx_path="project review 2_updated.docx"):
    print(f"Loading {docx_path}...")
    doc = docx.Document(docx_path)
    
    # Locate 8. REFERENCES paragraph
    ref_para = None
    for p in doc.paragraphs:
        if p.text.strip().startswith("8. REFERENCES") or p.text.strip().startswith("5. REFERENCES"):
            ref_para = p
            break
            
    if not ref_para:
        raise ValueError("Could not find REFERENCES paragraph!")

    def add_chapter_heading(num_str, title_str):
        p_break = ref_para.insert_paragraph_before()
        p_break.paragraph_format.page_break_before = True
        p_break.paragraph_format.space_before = Pt(0)
        p_break.paragraph_format.space_after = Pt(0)
        
        p = ref_para.insert_paragraph_before()
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(f"{num_str}. {title_str}")
        run.bold = True
        run.font.size = Pt(14)
        run.font.name = "Times New Roman"
        run.font.color.rgb = RGBColor(0, 51, 102)
        return p

    def add_h1(num_str, title_str):
        p = ref_para.insert_paragraph_before()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(f"{num_str} {title_str}")
        run.bold = True
        run.font.size = Pt(13)
        run.font.name = "Times New Roman"
        run.font.color.rgb = RGBColor(0, 51, 102)
        return p

    def add_body(text, space_before=3, space_after=5):
        p = ref_para.insert_paragraph_before()
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11)
        return p

    def add_bullet(lead_bold, text):
        p = ref_para.insert_paragraph_before()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.line_spacing = 1.15
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        
        r_bullet = p.add_run("\u2022  ")
        r_bullet.bold = True
        r_bullet.font.size = Pt(11)
        r_bullet.font.name = "Times New Roman"
        
        r_bold = p.add_run(lead_bold + ": ")
        r_bold.bold = True
        r_bold.font.size = Pt(11)
        r_bold.font.name = "Times New Roman"
        
        r_text = p.add_run(text)
        r_text.font.size = Pt(11)
        r_text.font.name = "Times New Roman"
        return p

    def add_table_data(headers, data_rows, col_widths=None, table_title=None):
        if table_title:
            p_title = ref_para.insert_paragraph_before()
            p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_title.paragraph_format.space_before = Pt(6)
            p_title.paragraph_format.space_after = Pt(3)
            rt = p_title.add_run(table_title)
            rt.font.name = "Times New Roman"
            rt.font.size = Pt(10.5)
            rt.bold = True

        tbl = doc.add_table(rows=len(data_rows) + 1, cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.style = 'Table Grid'
        
        hdr_row = tbl.rows[0]
        trPr = hdr_row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
        
        for c_idx, head in enumerate(headers):
            cell = hdr_row.cells[c_idx]
            cell.text = head
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            for r in p.runs:
                r.bold = True
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
                r.font.color.rgb = RGBColor(255, 255, 255)
            shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="003366"/>')
            cell._tc.get_or_add_tcPr().append(shd)
            
        for r_idx, row_data in enumerate(data_rows):
            row = tbl.rows[r_idx + 1]
            bg_color = "F2F5F9" if r_idx % 2 == 1 else "FFFFFF"
            for c_idx, val in enumerate(row_data):
                cell = row.cells[c_idx]
                cell.text = str(val)
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(2.5)
                p.paragraph_format.space_after = Pt(2.5)
                if len(str(val)) < 14 and not any(char.isalpha() for char in str(val)[:3]):
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(9.5)
                shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg_color}"/>')
                cell._tc.get_or_add_tcPr().append(shd)

        if col_widths:
            for row in tbl.rows:
                for c_idx, w in enumerate(col_widths):
                    row.cells[c_idx].width = Inches(w)

        ref_para._p.addprevious(tbl._tbl)
        
        p_sp = ref_para.insert_paragraph_before()
        p_sp.paragraph_format.space_before = Pt(0)
        p_sp.paragraph_format.space_after = Pt(6)
        return tbl

    print("Adding Chapter 8: CONCLUSION AND FUTURE WORK...")

    # ==========================================
    # CHAPTER 8: CONCLUSION AND FUTURE WORK
    # ==========================================
    add_chapter_heading("8", "CONCLUSION AND FUTURE WORK")

    # 8.1 Summary of Contributions
    add_h1("8.1", "Summary of Completed Work")
    add_body(
        "This capstone project successfully conceptualized, designed, implemented, and empirically validated an intelligent, "
        "end-to-end edge-to-cloud traffic surveillance analytics framework titled \"Smart City CCTV Analytics.\" "
        "Addressing the core limitations of conventional CCTV infrastructure—namely, passive video recording without real-time "
        "intelligence, labor-intensive manual observation, severe camera perspective distortions, and prohibitive costs associated "
        "with cloud video streaming or disruptive in-pavement sensor trenching—the developed system transforms standard monocular CCTV "
        "feeds into rich, spatially rectified vehicular telemetry."
    )
    add_body(
        "By systematically chaining deep learning object detection, robust multi-target state estimation, projective geometry, "
        "discrete kinematics, and an interactive operational dashboard, the project achieved all primary engineering and research objectives:"
    )

    add_bullet(
        "High-Throughput Semantic Localization",
        "Deployed Ultralytics YOLOv8 Nano (yolov8n), achieving 85.6% mAP@0.50 and 79.4% mAP@0.50:0.95 across core traffic classes "
        "(cars, buses, trucks, motorcycles) while maintaining real-time processing speeds of 52.6 FPS on edge GPU and 23.4 FPS on commodity multi-core CPU."
    )
    add_bullet(
        "Robust Identity Maintenance & Ground Contact Extraction",
        "Implemented DeepSORT tracking augmented with bottom-center ground-contact anchor points, achieving an 84.7% MOTA and 83.9% IDF1 score. "
        "This architectural innovation eliminated perspective-induced bounding box height variations and reduced total identity switches by 73.5% "
        "(from 34 down to 9 switches over 4,500 continuous evaluation frames)."
    )
    add_bullet(
        "Planar Perspective Homography Calibration",
        "Formulated and implemented a 4-point Direct Linear Transformation (DLT) Homography calibration module that warps distorted camera views "
        "into a metric Bird's-Eye View (BEV). Across the primary traffic approach (0 to 65 meters), ground distance measurement error remained "
        "strictly under 0.32 meters (<0.70% relative error), providing a reliable geometric plane for physical speed and queue calculations."
    )
    add_bullet(
        "Kinematics Smoothing & Dynamic Queue Analytics",
        "Developed an adaptive Exponential Moving Average (EMA, alpha=0.30) velocity estimation filter achieving a low 1.58 km/h RMSE against ground "
        "truth, paired with a ray-casting point-in-polygon containment engine that accurately identifies localized queue formation and congestion levels."
    )
    add_bullet(
        "Interactive Operations Dashboard & Resilient Telemetry",
        "Engineered an intuitive Streamlit monitoring interface providing real-time telemetry metrics, speed distribution gauges, queue alerts, and "
        "2D radar displays, backed by a fault-tolerant Google Cloud Pub/Sub publisher equipped with local in-memory spooling to guarantee zero data loss during network disruptions."
    )

    # Summary Table comparing Proposed System against Conventional Baselines
    summary_headers = ["Key Performance Dimension", "Traditional Inductive Loops", "Commercial Cloud SaaS Vision", "Proposed Edge-AI System (This Project)"]
    summary_rows = [
        ["Installation Disruption", "High (Roadway trenching & closure)", "None (Camera stream upload)", "None (Repurposes existing CCTV)"],
        ["Detection Accuracy (mAP@0.50)", "N/A (Presence only, no classes)", "80.0% - 85.0%", "85.6% (YOLOv8 Nano)"],
        ["Multi-Object Tracking (MOTA)", "None (Zero spatial tracking)", "75.0% - 80.0%", "84.7% (DeepSORT + Ground Anchor)"],
        ["Spatial Coordinate Mapping", "Fixed 1D binary triggers", "Uncalibrated 2D pixel space", "Orthogonal 2D Bird's-Eye View (m)"],
        ["Processing Latency (End-to-End)", "< 10 ms (Hardware relay)", "350 ms - 1,200 ms (Network lag)", "20.7 ms (Edge GPU) / 43.7 ms (CPU)"],
        ["Bandwidth Consumption", "Low (Relay pulses)", "High (~4.0 Mbps per 1080p channel)", "Ultra-Low (0.8 KB/s JSON telemetry)"],
        ["Direct Prototype Project Cost", "High (Specialized civil hardware)", "High (Recurring API billing)", "Rs. 0 (100% Open-Source & Existing Assets)"]
    ]
    add_table_data(summary_headers, summary_rows, [1.6, 1.8, 1.8, 1.8], "Table 8.1: Comprehensive System Synthesis and Comparative Evaluation against Conventional Baselines")

    # 8.2 Practical Limitations
    add_h1("8.2", "Practical Limitations Encountered")
    add_body(
        "While the experimental findings confirm robust real-time performance across standard daytime urban surveillance sequences, "
        "several physical and environmental boundary conditions were identified during field validation:"
    )

    add_bullet(
        "Severe Multi-Axle Vehicle Occlusion",
        "When tall freight trucks or double-deck transit buses travel immediately adjacent to subcompact hatchbacks or two-wheelers in outer lanes, "
        "the smaller vehicles suffer from complete visual occlusion for extended intervals (>1.5 seconds). Although Kalman velocity extrapolation "
        "maintains track state across brief dropouts, trajectories exceeding 45 frames without detection eventually terminate, causing track re-initialization."
    )
    add_bullet(
        "Adverse Meteorological & Low-Illumination Constraints",
        "Heavy precipitation, road surface standing water reflections, dense fog, and nighttime camera bloom (headlight glare) diminish optical contrast, "
        "reducing detection confidence scores for distant targets subtending small pixel clusters."
    )
    add_bullet(
        "Structural Camera Vibration and Baseline Drift",
        "Elevated CCTV poles experience periodic mechanical sway under gusty wind conditions. Because planar homography assumes a static camera extrinsic "
        "matrix, significant physical vibrations introduce temporary metric reprojection drift of +/- 0.45 meters at far-field distances."
    )

    # 8.3 Future Enhancements and Roadmap
    add_h1("8.3", "Future Research and Engineering Scope")
    add_body(
        "To build upon the successful architectural foundation established in this capstone project, future extensions will focus on "
        "advanced computer vision techniques, hardware optimization, and smart city ecosystem integration:"
    )

    add_bullet(
        "Dynamic Auto-Calibration via Deep Roadway Geometry",
        "Integrate automated vanishing point detection and lane-marking feature extractors (e.g., ORB/SIFT or learned keypoint networks) "
        "to continuously re-compute the homography matrix H in real time, automatically compensating for camera pole vibration, thermal expansion, "
        "or manual tilt adjustments without human intervention."
    )
    add_bullet(
        "Multi-Camera Cross-Corridor Re-Identification (Re-ID)",
        "Extend the DeepSORT embedding pipeline to support multi-camera tracking across adjacent road intersections. By sharing appearance feature vectors "
        "and topological transit times across nodes, the system can compute corridor-wide journey times, origin-destination (O-D) flow matrices, "
        "and vehicle route progression without requiring license plate reading."
    )
    add_bullet(
        "Adaptive Traffic Signal Control (ATSC) Integration",
        "Interface the real-time queue length and corridor density telemetry directly with standard traffic controller protocols (such as NTCIP 1202 "
        "or SCOOT/SCATS controllers). This will enable automated dynamic green-light split optimization based on actual detected queue volume, "
        "minimizing unnecessary intersection idle delays."
    )
    add_bullet(
        "Embedded Edge Quantization (TensorRT / OpenVINO INT8)",
        "Quantize YOLOv8n and DeepSORT models from FP32/FP16 down to INT8 precision utilizing NVIDIA TensorRT and Intel OpenVINO toolkits. "
        "Preliminary tests indicate this optimization will double inference throughput on ultra-low-power edge nodes (such as the 10W NVIDIA Jetson Orin Nano "
        "or Raspberry Pi 5 with AI Hailo accelerator), driving field hardware costs even lower."
    )
    add_bullet(
        "Adverse Weather Enhancement & Incident Hazard Modeling",
        "Incorporate an automated image dehazing / contrast enhancement preprocessing pipeline (such as CLAHE or Zero-DCE) for low-light "
        "night operations, coupled with Time-to-Collision (TTC) predictive hazard modeling to proactively alert city operators to near-miss collisions "
        "and illegal stopped vehicles in transit lanes."
    )

    add_body(
        "In closing, this project demonstrates that accessible, open-source computer vision techniques can effectively democratize smart city traffic surveillance. "
        "By delivering high accuracy, sub-50 ms responsiveness, resilient edge-to-cloud architecture, and zero initial licensing costs, the system offers a viable, "
        "sustainable blueprint for modern urban mobility intelligence."
    )

    # ----------------------------------------------------
    # UPDATE TABLE OF CONTENTS & RENUMBER REFERENCES
    # ----------------------------------------------------
    print("Updating Table of Contents and References in document...")
    t = doc.tables[2]
    
    # Check if 8. CONCLUSION is already in TOC
    has_conclusion = any("CONCLUSION" in r.cells[1].text for r in t.rows)
    if not has_conclusion:
        # Find REFERENCES row in TOC
        ref_tr = None
        for r in t.rows:
            if "REFERENCES" in r.cells[1].text:
                ref_tr = r._tr
                break
                
        def make_tr(sl_no, content, page_no, is_bold=False):
            b_tag = "<w:b/><w:bCs/>" if is_bold else ""
            xml = (
                f'<w:tr {nsdecls("w")}>'
                f'<w:tc><w:tcPr><w:tcW w:w="1000" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:rPr>{b_tag}</w:rPr><w:t>{sl_no}</w:t></w:r></w:p></w:tc>'
                f'<w:tc><w:tcPr><w:tcW w:w="5500" w:type="dxa"/></w:tcPr><w:p><w:r><w:rPr>{b_tag}</w:rPr><w:t>{content}</w:t></w:r></w:p></w:tc>'
                f'<w:tc><w:tcPr><w:tcW w:w="1500" w:type="dxa"/></w:tcPr><w:p><w:r><w:rPr>{b_tag}</w:rPr><w:t>{content}</w:t></w:r></w:p></w:tc>'
                f'<w:tc><w:tcPr><w:tcW w:w="1000" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:rPr>{b_tag}</w:rPr><w:t>{page_no}</w:t></w:r></w:p></w:tc>'
                f'</w:tr>'
            )
            return parse_xml(xml)

        conclusion_entries = [
            ("8.", "CONCLUSION AND FUTURE WORK", "25", True),
            ("", "8.1 Summary of Completed Work", "25", False),
            ("", "8.2 Practical Limitations Encountered", "26", False),
            ("", "8.3 Future Research and Engineering Scope", "26", False),
        ]
        
        for entry in conclusion_entries:
            new_tr = make_tr(*entry)
            ref_tr.addprevious(new_tr)

    # Renumber REFERENCES to 9., JOURNALS to 10., CONFERENCE to 11., BOOK to 12.
    for r in t.rows:
        txt = r.cells[1].text.strip()
        last_cell = r.cells[-1]
        if "REFERENCES" in txt:
            r.cells[0].text = "9."
            last_cell.text = "27"
        elif "JOURNALS" in txt:
            r.cells[0].text = "10."
            last_cell.text = "27"
        elif "CONFERENCE" in txt:
            r.cells[0].text = "11."
            last_cell.text = "28"
        elif "BOOK" in txt:
            r.cells[0].text = "12."
            last_cell.text = "29"

    # Also update paragraph heading in document body from '8. REFERENCES' to '9. REFERENCES'
    ref_para.text = "9. REFERENCES"
    if ref_para.runs:
        ref_para.runs[0].bold = True
        ref_para.runs[0].font.size = Pt(14)
        ref_para.runs[0].font.name = "Times New Roman"

    output_filename = "project review 2_final.docx"
    doc.save(output_filename)
    print(f"Successfully saved updated document with Conclusion to {output_filename}!")

if __name__ == "__main__":
    insert_conclusion()
