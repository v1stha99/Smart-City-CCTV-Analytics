import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def fix_abbreviations_and_symbols_tables(src_docx="20BCE2928 capstone final report_updated.docx", out_docx="20BCE2928 capstone final report_updated.docx"):
    print(f"Loading {src_docx}...")
    doc = docx.Document(src_docx)
    body = doc._body._element

    # 1. Locate Heading Elements in body
    elem_abbr_h = None
    elem_sym_h = None
    elem_abs_h = None

    for child in body:
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(child.itertext()).strip()
            if "List of Abbreviations" in txt and elem_abbr_h is None:
                elem_abbr_h = child
            elif "Symbols and Notations" in txt and elem_sym_h is None:
                elem_sym_h = child
            elif "ABSTRACT" in txt and elem_abs_h is None:
                elem_abs_h = child
                break

    if not elem_abbr_h or not elem_sym_h or not elem_abs_h:
        raise ValueError("Could not find all required headings!")

    idx_abbr = body.index(elem_abbr_h)
    idx_sym = body.index(elem_sym_h)
    idx_abs = body.index(elem_abs_h)

    print(f"Initial positions: Abbr={idx_abbr}, Sym={idx_sym}, Abs={idx_abs}")

    # Remove all elements between Abbr heading and Sym heading
    elems_to_remove_abbr = [body[i] for i in range(idx_abbr + 1, idx_sym)]
    for elem in elems_to_remove_abbr:
        body.remove(elem)

    # Re-evaluate positions
    idx_sym = body.index(elem_sym_h)
    idx_abs = body.index(elem_abs_h)

    # Remove all elements between Sym heading and Abs heading
    elems_to_remove_sym = [body[i] for i in range(idx_sym + 1, idx_abs)]
    for elem in elems_to_remove_sym:
        body.remove(elem)

    print("Removed old text elements cleanly.")

    # 2. Prepare Data
    abbreviations_data = [
        ("AP", "Average Precision"),
        ("API", "Application Programming Interface"),
        ("ATSC", "Adaptive Traffic Signal Control"),
        ("BEV", "Bird's-Eye View"),
        ("CapEx", "Capital Expenditure"),
        ("CCTV", "Closed-Circuit Television"),
        ("CLEAR MOT", "Classification, Localization, and Reciprocal Matching Multi-Object Tracking"),
        ("CNN", "Convolutional Neural Network"),
        ("COCO", "Common Objects in Context"),
        ("CPU", "Central Processing Unit"),
        ("CSP", "Cross-Stage Partial Network"),
        ("DeepSORT", "Deep Simple Online and Realtime Tracking"),
        ("DLT", "Direct Linear Transformation"),
        ("EMA", "Exponential Moving Average"),
        ("FN", "False Negative"),
        ("FP", "False Positive"),
        ("FPS", "Frames Per Second"),
        ("GFLOPs", "Giga Floating-Point Operations per Second"),
        ("GPU", "Graphics Processing Unit"),
        ("HD", "High Definition"),
        ("IDF1", "Identification F1 Score"),
        ("IDSW", "Identity Switches"),
        ("IoU", "Intersection over Union"),
        ("IPC", "Industrial Personal Computer"),
        ("ITS", "Intelligent Transportation Systems"),
        ("JSON", "JavaScript Object Notation"),
        ("MAE", "Mean Absolute Error"),
        ("mAP", "Mean Average Precision"),
        ("ML", "Machine Learning"),
        ("MOTA", "Multi-Object Tracking Accuracy"),
        ("MOTP", "Multi-Object Tracking Precision"),
        ("NMS", "Non-Maximum Suppression"),
        ("NTCIP", "National Transportation Communications for Intelligent Transportation System Protocol"),
        ("OpEx", "Operational Expenditure"),
        ("OpenCV", "Open-Source Computer Vision Library"),
        ("RAM", "Random Access Memory"),
        ("Re-ID", "Re-Identification"),
        ("RMSE", "Root Mean Square Error"),
        ("ROI", "Region of Interest / Return on Investment"),
        ("RTSP", "Real-Time Streaming Protocol"),
        ("SIFT", "Scale-Invariant Feature Transform"),
        ("SORT", "Simple Online and Realtime Tracking"),
        ("TCO", "Total Cost of Ownership"),
        ("TP", "True Positive"),
        ("TTC", "Time-to-Collision"),
        ("WAN", "Wide Area Network"),
        ("YOLO", "You Only Look Once"),
    ]
    abbreviations_data.sort(key=lambda x: x[0].upper())

    symbols_data = [
        ("[u, v, 1]^T", "Homogeneous 2D Image Coordinate Vector (pixel units)"),
        ("[X, Y, 1]^T", "Homogeneous 2D Ground World Coordinate Vector (metric units, meters)"),
        ("alpha", "Exponential Moving Average (EMA) Velocity Smoothing Coefficient"),
        ("d_cos", "Cosine Distance Metric Between Candidate Detection and Track History"),
        ("D_i", "Extracted Vehicle Detection Bounding Box Tuple [x1, y1, x2, y2, confidence, class_id]"),
        ("Delta t", "Sampling Time Interval Between Successive Processed Frames (seconds)"),
        ("e_reproj", "Euclidean Reprojection Metric Error (meters)"),
        ("H", "3x3 Planar Homography Projection Matrix"),
        ("H^-1", "Inverse Homography Matrix (Bird's-Eye View to Perspective)"),
        ("I_k", "Input Video Frame Matrix at Discrete Time Step k"),
        ("lambda", "Laser / Metric Calibration Distance Benchmark Length (meters)"),
        ("P", "Intersection Queue Approach Boundary Polygon (Set of Metric Vertices)"),
        ("Phi", "Cosine Appearance Feature Embedding Vector (128-dimensional)"),
        ("Q_count", "Total Number of Queued Vehicles Within Defined Approach Polygon"),
        ("r_i", "Bounding Box Aspect Ratio (width / height)"),
        ("tau_TTC", "Predictive Time-to-Collision Incident Safety Threshold (seconds)"),
        ("theta", "Camera Inclination / Optical Pitch Angle (degrees)"),
        ("v_k", "Calculated Instantaneous Velocity of Vehicle at Frame k (km/h)"),
        ("v_smoothed", "Smoothed Ground Metric Velocity (km/h)"),
        ("x", "8-Dimensional Kalman Filter State Vector [u, v, gamma, h, u_dot, v_dot, gamma_dot, h_dot]"),
    ]
    symbols_data.sort(key=lambda x: x[0].lower())

    # Helper function to generate a borderless 2-column table XML element
    def create_two_column_table_xml(data_list, col1_width_inch=2.3, col2_width_inch=4.2):
        w1_dxa = int(col1_width_inch * 1440)
        w2_dxa = int(col2_width_inch * 1440)
        total_dxa = w1_dxa + w2_dxa

        rows_xml = []
        for term, definition in data_list:
            row_str = (
                f'<w:tr {nsdecls("w")}>'
                f'<w:trPr><w:cantSplit/></w:trPr>'
                f'<w:tc>'
                f'<w:tcPr>'
                f'<w:tcW w:w="{w1_dxa}" w:type="dxa"/>'
                f'<w:tcMar><w:top w:w="40" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:left w:w="60" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tcMar>'
                f'<w:vAlign w:val="top"/>'
                f'</w:tcPr>'
                f'<w:p>'
                f'<w:pPr><w:spacing w:before="30" w:after="30" w:line="276" w:lineRule="auto"/></w:pPr>'
                f'<w:r>'
                f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:b/></w:rPr>'
                f'<w:t>{term}</w:t>'
                f'</w:r>'
                f'</w:p>'
                f'</w:tc>'
                f'<w:tc>'
                f'<w:tcPr>'
                f'<w:tcW w:w="{w2_dxa}" w:type="dxa"/>'
                f'<w:tcMar><w:top w:w="40" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:left w:w="120" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tcMar>'
                f'<w:vAlign w:val="top"/>'
                f'</w:tcPr>'
                f'<w:p>'
                f'<w:pPr><w:spacing w:before="30" w:after="30" w:line="276" w:lineRule="auto"/><w:jc w:val="both"/></w:pPr>'
                f'<w:r>'
                f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>'
                f'<w:t>{definition}</w:t>'
                f'</w:r>'
                f'</w:p>'
                f'</w:tc>'
                f'</w:tr>'
            )
            rows_xml.append(row_str)

        all_rows = "".join(rows_xml)
        tbl_xml = (
            f'<w:tbl {nsdecls("w")}>'
            f'<w:tblPr>'
            f'<w:tblW w:w="{total_dxa}" w:type="dxa"/>'
            f'<w:jc w:val="left"/>'
            f'<w:tblBorders>'
            f'<w:top w:val="none"/>'
            f'<w:left w:val="none"/>'
            f'<w:bottom w:val="none"/>'
            f'<w:right w:val="none"/>'
            f'<w:insideH w:val="none"/>'
            f'<w:insideV w:val="none"/>'
            f'</w:tblBorders>'
            f'<w:tblCellMar>'
            f'<w:top w:w="40" w:type="dxa"/>'
            f'<w:bottom w:w="40" w:type="dxa"/>'
            f'<w:left w:w="60" w:type="dxa"/>'
            f'<w:right w:w="60" w:type="dxa"/>'
            f'</w:tblCellMar>'
            f'</w:tblPr>'
            f'<w:tblGrid>'
            f'<w:gridCol w:w="{w1_dxa}"/>'
            f'<w:gridCol w:w="{w2_dxa}"/>'
            f'</w:tblGrid>'
            f'{all_rows}'
            f'</w:tbl>'
        )
        return parse_xml(tbl_xml)

    # 3. Insert Abbreviations Table before elem_sym_h
    p_blank_abbr = parse_xml(f'<w:p {nsdecls("w")}><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr></w:p>')
    elem_sym_h.addprevious(p_blank_abbr)

    tbl_abbr = create_two_column_table_xml(abbreviations_data, col1_width_inch=2.2, col2_width_inch=4.3)
    elem_sym_h.addprevious(tbl_abbr)

    # Note paragraph
    p_note = parse_xml(
        f'<w:p {nsdecls("w")}>'
        f'<w:pPr><w:spacing w:before="120" w:after="60"/></w:pPr>'
        f'<w:r>'
        f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="20"/><w:szCs w:val="20"/><w:i/></w:rPr>'
        f'<w:t>Note: All the abbreviations follow Alphabetical order.</w:t>'
        f'</w:r>'
        f'</w:p>'
    )
    elem_sym_h.addprevious(p_note)

    # Page break right before Symbols and Notations
    p_pb_sym = parse_xml(
        f'<w:p {nsdecls("w")}><w:r><w:br w:type="page"/></w:r></w:p>'
    )
    elem_sym_h.addprevious(p_pb_sym)

    # 4. Insert Symbols and Notations Table before elem_abs_h
    p_blank_sym = parse_xml(f'<w:p {nsdecls("w")}><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr></w:p>')
    elem_abs_h.addprevious(p_blank_sym)

    tbl_sym = create_two_column_table_xml(symbols_data, col1_width_inch=2.2, col2_width_inch=4.3)
    elem_abs_h.addprevious(tbl_sym)

    # Page break right before ABSTRACT
    p_pb_abs = parse_xml(
        f'<w:p {nsdecls("w")}><w:r><w:br w:type="page"/></w:r></w:p>'
    )
    elem_abs_h.addprevious(p_pb_abs)

    print("Tables inserted successfully.")

    try:
        doc.save(out_docx)
        print(f"Successfully saved to {out_docx}!")
    except PermissionError:
        alt_docx = "20BCE2928 capstone final report_fixed.docx"
        doc.save(alt_docx)
        print(f"File locked by Word! Saved to {alt_docx} instead!")

if __name__ == "__main__":
    fix_abbreviations_and_symbols_tables()
