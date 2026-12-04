import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def update_toc_cleanly():
    doc = docx.Document("project review 2.docx")
    t = doc.tables[2]
    
    # Remove last row if it has 'RESULTS AND DISCUSSION'
    for r in list(t.rows):
        if "RESULTS AND DISCUSSION" in r.cells[1].text:
            tr = r._tr
            tr.getparent().remove(tr)

    # Find the row for REFERENCES
    ref_idx = -1
    for idx, r in enumerate(t.rows):
        if "REFERENCES" in r.cells[1].text:
            ref_idx = idx
            break
            
    if ref_idx == -1:
        print("Could not find REFERENCES in TOC")
        return

    ref_tr = t.rows[ref_idx]._tr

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

    entries = [
        ("7.", "RESULTS AND DISCUSSION", "17", True),
        ("", "7.1 Experimental Results and Analysis", "17", False),
        ("", "7.1.1 Object Detection Accuracy and Benchmark Comparison", "17", False),
        ("", "7.1.2 Multi-Object Tracking (DeepSORT) and Identity Persistence", "18", False),
        ("", "7.1.3 Homography Calibration and Bird's-Eye View Precision", "19", False),
        ("", "7.1.4 Traffic Kinematics: Velocity Smoothing and Queue Analytics", "20", False),
        ("", "7.1.5 End-to-End Latency Profiling and Edge Throughput", "21", False),
        ("", "7.1.6 System Reliability and Cloud Failover Resilience", "22", False),
        ("", "7.2 Discussion and Architectural Implications", "22", False),
        ("", "7.3 Comprehensive Cost Analysis and Economic Feasibility", "23", False),
        ("", "7.3.1 Baseline Architecture Profiles for Cost Benchmarking", "23", False),
        ("", "7.3.2 Capital Expenditure (CapEx) Breakdown", "23", False),
        ("", "7.3.3 Operational Expenditure (OpEx) Breakdown", "24", False),
        ("", "7.3.4 Total Cost of Ownership (TCO) and ROI", "24", False),
        ("", "7.3.5 Broader Societal and Environmental Dividends", "25", False),
    ]

    for entry in entries:
        new_tr = make_tr(*entry)
        ref_tr.addprevious(new_tr)

    # Renumber REFERENCES and subsequent sections in TOC
    for r in t.rows:
        txt = r.cells[1].text.strip()
        last_cell = r.cells[-1]
        if txt == "REFERENCES":
            r.cells[0].text = "8."
            last_cell.text = "26"
        elif txt == "JOURNALS":
            r.cells[0].text = "9."
            last_cell.text = "26"
        elif txt == "CONFERENCE":
            r.cells[0].text = "10."
            last_cell.text = "27"
        elif txt == "BOOK":
            r.cells[0].text = "11."
            last_cell.text = "28"

    # Also update paragraph heading in document
    for p in doc.paragraphs:
        if p.text.strip() == "5. REFERENCES":
            p.text = "8. REFERENCES"
            if p.runs:
                p.runs[0].bold = True
                p.runs[0].font.size = docx.shared.Pt(14)
            break

    doc.save("project review 2.docx")
    print("Successfully updated TOC and headings in project review 2.docx!")

if __name__ == "__main__":
    update_toc_cleanly()
