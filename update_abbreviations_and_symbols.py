import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def update_abbreviations_and_symbols(src_docx="20BCE2928 capstone final report.docx", out_docx="20BCE2928 capstone final report.docx"):
    print(f"Loading {src_docx}...")
    doc = docx.Document(src_docx)
    body = doc._body._element

    # 1. Locate the paragraph indices for:
    #    - 'List of Abbreviations'
    #    - 'Symbols and Notations'
    #    - 'ABSTRACT'
    idx_abbr_heading = -1
    idx_sym_heading = -1
    idx_abstract_heading = -1

    for i, p in enumerate(doc.paragraphs):
        txt = p.text.strip()
        if txt == "List of Abbreviations":
            idx_abbr_heading = i
        elif txt == "Symbols and Notations":
            idx_sym_heading = i
        elif txt == "ABSTRACT":
            idx_abstract_heading = i
            break

    print(f"Paragraph indices: Abbr={idx_abbr_heading}, Sym={idx_sym_heading}, Abstract={idx_abstract_heading}")
    if idx_abbr_heading == -1 or idx_sym_heading == -1 or idx_abstract_heading == -1:
        raise ValueError("Could not find required section headings in paragraphs!")

    # 2. Extract the body elements to delete:
    # Elements between List of Abbreviations and Symbols and Notations (excluding headings)
    # Note that paragraph 120 contains a page break right before Symbols and Notations!
    p_abbr_h = doc.paragraphs[idx_abbr_heading]
    p_sym_h = doc.paragraphs[idx_sym_heading]
    p_abs_h = doc.paragraphs[idx_abstract_heading]

    elem_abbr_h = p_abbr_h._p
    elem_sym_h = p_sym_h._p
    elem_abs_h = p_abs_h._p

    # Find their index positions in body._element
    b_idx_abbr = body.index(elem_abbr_h)
    b_idx_sym = body.index(elem_sym_h)
    b_idx_abs = body.index(elem_abs_h)

    print(f"Body element indices: Abbr={b_idx_abbr}, Sym={b_idx_sym}, Abstract={b_idx_abs}")

    # Remove template dummy content between b_idx_abbr and b_idx_sym
    # But preserve any page break paragraph immediately before b_idx_sym!
    # Let's inspect the elements between b_idx_abbr + 1 and b_idx_sym
    elems_to_remove_abbr = []
    for i in range(b_idx_abbr + 1, b_idx_sym):
        child = body[i]
        # if child has a page break, don't remove it or we will manage our own clean page break
        elems_to_remove_abbr.append(child)

    for elem in elems_to_remove_abbr:
        body.remove(elem)
    print(f"Removed {len(elems_to_remove_abbr)} old abbreviation elements.")

    # Re-calculate b_idx_sym and b_idx_abs
    b_idx_sym = body.index(elem_sym_h)
    b_idx_abs = body.index(elem_abs_h)

    # Remove template dummy content between b_idx_sym and b_idx_abs
    elems_to_remove_sym = []
    for i in range(b_idx_sym + 1, b_idx_abs):
        child = body[i]
        elems_to_remove_sym.append(child)

    for elem in elems_to_remove_sym:
        body.remove(elem)
    print(f"Removed {len(elems_to_remove_sym)} old symbols elements.")

    # 3. Define the comprehensive, alphabetical Abbreviations list for the Traffic Analytics project
    abbreviations_data = [
        ("API", "Application Programming Interface"),
        ("AP", "Average Precision"),
        ("ATSC", "Adaptive Traffic Signal Control"),
        ("BEV", "Bird's-Eye View"),
        ("CapEx", "Capital Expenditure"),
        ("CCTV", "Closed-Circuit Television"),
        ("CLEAR MOT", "Classification, Localization, and Reciprocal Matching Multi-Object Tracking"),
        ("CNN", "Convolutional Neural Network"),
        ("COCO", "Common Objects in Context"),
        ("CPU", "Central Processing Unit"),
        ("CSP", "Cross-Stage Partial Network"),
        ("DLT", "Direct Linear Transformation"),
        ("DeepSORT", "Deep Simple Online and Realtime Tracking"),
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

    # Sort strictly alphabetically by abbreviation acronym
    abbreviations_data.sort(key=lambda x: x[0].upper())

    # Helper function to create an entry paragraph with tab stop
    def make_entry_p(acronym, expansion, tab_inches=3.25):
        p = parse_xml(
            f'<w:p {nsdecls("w")}>'
            f'<w:pPr>'
            f'<w:pStyle w:val="Normal"/>'
            f'<w:tabs><w:tab w:val="left" w:pos="{int(tab_inches * 1440)}"/></w:tabs>'
            f'<w:spacing w:before="30" w:after="30" w:line="276" w:lineRule="auto"/>'
            f'</w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:b/></w:rPr><w:t>{acronym}</w:t></w:r>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr><w:tab/><w:t>{expansion}</w:t></w:r>'
            f'</w:p>'
        )
        return p

    # Insert blank line and abbreviations right before elem_sym_h
    # First, a blank paragraph after List of Abbreviations
    p_blank1 = parse_xml(f'<w:p {nsdecls("w")}><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr></w:p>')
    elem_sym_h.addprevious(p_blank1)

    for acr, exp in abbreviations_data:
        p_elem = make_entry_p(acr, exp, tab_inches=3.25)
        elem_sym_h.addprevious(p_elem)

    # Note line
    p_note = parse_xml(
        f'<w:p {nsdecls("w")}>'
        f'<w:pPr>'
        f'<w:pStyle w:val="Normal"/>'
        f'<w:spacing w:before="120" w:after="60"/>'
        f'</w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="20"/><w:szCs w:val="20"/><w:i/></w:rPr><w:t>Note: All the abbreviations follow Alphabetical order.</w:t></w:r>'
        f'</w:p>'
    )
    elem_sym_h.addprevious(p_note)

    # Page break right before Symbols and Notations
    p_pagebreak = parse_xml(
        f'<w:p {nsdecls("w")}>'
        f'<w:r><w:br w:type="page"/></w:r>'
        f'</w:p>'
    )
    elem_sym_h.addprevious(p_pagebreak)

    # 4. Define the comprehensive Symbols and Notations list for the Traffic Analytics project
    symbols_data = [
        ("H", "3x3 Planar Homography Projection Matrix"),
        ("H^-1", "Inverse Homography Matrix (Bird's-Eye View to Perspective)"),
        ("[u, v, 1]^T", "Homogeneous 2D Image Coordinate Vector (pixel units)"),
        ("[X, Y, 1]^T", "Homogeneous 2D Ground World Coordinate Vector (metric units, meters)"),
        ("alpha", "Exponential Moving Average (EMA) Velocity Smoothing Coefficient"),
        ("Delta t", "Sampling Time Interval Between Successive Processed Frames (seconds)"),
        ("v_k", "Calculated Instantaneous Velocity of Vehicle at Frame k (km/h)"),
        ("v_smoothed", "Smoothed Ground Metric Velocity (km/h)"),
        ("Q_count", "Total Number of Queued Vehicles Within Defined Approach Polygon"),
        ("P", "Intersection Queue Approach Boundary Polygon (Set of Metric Vertices)"),
        ("x", "8-Dimensional Kalman Filter State Vector [u, v, gamma, h, u_dot, v_dot, gamma_dot, h_dot]"),
        ("D_i", "Extracted Vehicle Detection Bounding Box Tuple [x1, y1, x2, y2, confidence, class_id]"),
        ("theta", "Camera Inclination / Optical Pitch Angle (degrees)"),
        ("lambda", "Laser / Metric Calibration Distance Benchmark Length (meters)"),
        ("tau_TTC", "Predictive Time-to-Collision Incident Safety Threshold (seconds)"),
        ("r_i", "Bounding Box Aspect Ratio (width / height)"),
        ("e_reproj", "Euclidean Reprojection Metric Error (meters)"),
        ("Phi", "Cosine Appearance Feature Embedding Vector (128-dimensional)"),
        ("d_cos", "Cosine Distance Metric Between Candidate Detection and Track History"),
        ("I_k", "Input Video Frame Matrix at Discrete Time Step k"),
    ]

    # Sort symbols by name
    symbols_data.sort(key=lambda x: x[0].lower())

    # Add blank paragraph after Symbols and Notations heading
    p_blank2 = parse_xml(f'<w:p {nsdecls("w")}><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr></w:p>')
    elem_abs_h.addprevious(p_blank2)

    for sym, desc in symbols_data:
        p_elem = make_entry_p(sym, desc, tab_inches=3.25)
        elem_abs_h.addprevious(p_elem)

    # Page break right before ABSTRACT
    p_pagebreak_abs = parse_xml(
        f'<w:p {nsdecls("w")}>'
        f'<w:r><w:br w:type="page"/></w:r>'
        f'</w:p>'
    )
    elem_abs_h.addprevious(p_pagebreak_abs)

    # 5. Synchronize Table of Contents (doc.tables[2]) to include List of Abbreviations & Symbols
    print("Checking Table of Contents...")
    t = doc.tables[2]
    # Check if List of Abbreviations or Symbols are in TOC
    has_abbr = any("Abbreviations" in r.cells[1].text for r in t.rows)
    if not has_abbr:
        # Find where Abstract row is
        abs_row_idx = -1
        for idx, r in enumerate(t.rows):
            if "Abstract" in r.cells[1].text:
                abs_row_idx = idx
                break
        if abs_row_idx != -1:
            abs_tr = t.rows[abs_row_idx]._tr
            # Create rows for List of Abbreviations and Symbols and Notations
            def make_toc_tr(title, page_str):
                xml = (
                    f'<w:tr {nsdecls("w")}>'
                    f'<w:tc><w:tcPr><w:tcW w:w="1000" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t></w:t></w:r></w:p></w:tc>'
                    f'<w:tc><w:tcPr><w:tcW w:w="7000" w:type="dxa"/></w:tcPr><w:p><w:r><w:t>{title}</w:t></w:r></w:p></w:tc>'
                    f'<w:tc><w:tcPr><w:tcW w:w="1000" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:t>{page_str}</w:t></w:r></w:p></w:tc>'
                    f'</w:tr>'
                )
                return parse_xml(xml)

            r_abbr = make_toc_tr("List of Abbreviations", "viii")
            r_sym = make_toc_tr("Symbols and Notations", "ix")
            abs_tr.addprevious(r_abbr)
            abs_tr.addprevious(r_sym)
            print("Added List of Abbreviations (viii) and Symbols and Notations (ix) to TOC!")

    # Save to out_docx
    # If out_docx is locked by another process, save to a clean updated version
    try:
        doc.save(out_docx)
        print(f"Successfully saved to {out_docx}!")
    except PermissionError:
        alt_docx = "20BCE2928 capstone final report_updated.docx"
        doc.save(alt_docx)
        print(f"File locked by Word! Successfully saved to {alt_docx} instead!")

if __name__ == "__main__":
    update_abbreviations_and_symbols()
