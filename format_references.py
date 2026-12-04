import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def update_references_cleanly(src_docx="project review 2_final.docx", out_docx="project review 2_with_references.docx"):
    print(f"Loading {src_docx}...")
    doc = docx.Document(src_docx)
    body = doc._body._element

    # 1. Locate start of REFERENCES section in body elements
    ref_idx = -1
    for idx, child in enumerate(body):
        tag = child.tag.split("}")[-1]
        if tag == "p":
            txt = "".join(child.itertext()).strip()
            if "9. REFERENCES" in txt or "8. REFERENCES" in txt or "7. REFERENCES" in txt or "5. REFERENCES" in txt:
                ref_idx = idx
                break

    if ref_idx == -1:
        raise ValueError("Could not find REFERENCES heading in document body!")

    print(f"Found REFERENCES start at body index {ref_idx}")

    # Remove all body elements from ref_idx to the end of the document
    elems_to_remove = [body[i] for i in range(ref_idx, len(body))]
    for elem in elems_to_remove:
        body.remove(elem)
    print(f"Removed {len(elems_to_remove)} old reference elements.")

    # 2. Add Heading: 7. REFERENCES
    p_break = doc.add_paragraph()
    p_break.paragraph_format.page_break_before = True
    p_break.paragraph_format.space_before = Pt(0)
    p_break.paragraph_format.space_after = Pt(0)

    p_head = doc.add_paragraph()
    p_head.paragraph_format.space_before = Pt(16)
    p_head.paragraph_format.space_after = Pt(14)
    p_head.paragraph_format.line_spacing = 1.15
    r_head = p_head.add_run("7. REFERENCES")
    r_head.bold = True
    r_head.font.name = "Times New Roman"
    r_head.font.size = Pt(14)
    r_head.font.color.rgb = RGBColor(0, 51, 102)

    # 3. Exactly 10 Standard IEEE / Harvard Scholarly References for the Project
    references_list = [
        (
            "1.",
            "Redmon, J., Divvala, S., Girshick, R. and Farhadi, A., 2016. "
            "You only look once: Unified, real-time object detection. "
            "In Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR), pp. 779-788. "
            "https://doi.org/10.1109/CVPR.2016.91"
        ),
        (
            "2.",
            "Bochkovskiy, A., Wang, C.Y. and Liao, H.Y.M., 2020. "
            "YOLOv4: Optimal speed and accuracy of object detection. "
            "arXiv preprint arXiv:2004.10934. "
            "https://doi.org/10.48550/arXiv.2004.10934"
        ),
        (
            "3.",
            "Wang, C.Y., Bochkovskiy, A. and Liao, H.Y.M., 2023. "
            "YOLOv7: Trainable bag-of-freebies sets new state-of-the-art for real-time object detectors. "
            "In Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR), pp. 7464-7475. "
            "https://doi.org/10.1109/CVPR52729.2023.00721"
        ),
        (
            "4.",
            "Bewley, A., Ge, Z., Ott, L., Ramos, F. and Upcroft, B., 2016. "
            "Simple online and realtime tracking. "
            "In 2016 IEEE International Conference on Image Processing (ICIP), pp. 3464-3468. IEEE. "
            "https://doi.org/10.1109/ICIP.2016.7533003"
        ),
        (
            "5.",
            "Wojke, N., Bewley, A. and Paulus, D., 2017. "
            "Simple online and realtime tracking with a deep association metric. "
            "In 2017 IEEE International Conference on Image Processing (ICIP), pp. 3645-3649. IEEE. "
            "https://doi.org/10.1109/ICIP.2017.8296962"
        ),
        (
            "6.",
            "Hartley, R. and Zisserman, A., 2004. "
            "Multiple View Geometry in Computer Vision. 2nd ed. "
            "Cambridge: Cambridge University Press. "
            "https://doi.org/10.1017/CBO9780511811685"
        ),
        (
            "7.",
            "Zhang, Z., He, Z. and Xiao, Y., 2021. "
            "A traffic surveillance system for obtaining comprehensive information of the passing vehicles based on instance segmentation. "
            "IEEE Transactions on Intelligent Transportation Systems, 22(11), pp. 7040-7055. "
            "https://doi.org/10.1109/TITS.2020.3001154"
        ),
        (
            "8.",
            "Liu, Y., Sun, P., Wambura, S. and Ding, Z., 2020. "
            "A robust vehicle detection scheme for intelligent traffic surveillance systems in smart cities. "
            "IEEE Access, 8, pp. 139299-139312. "
            "https://doi.org/10.1109/ACCESS.2020.3012995"
        ),
        (
            "9.",
            "Zuraimi, M.A.B. and Zaman, F.H.K., 2021. "
            "Vehicle detection and tracking using YOLO and DeepSORT. "
            "In 2021 IEEE 11th IEEE Symposium on Computer Applications & Industrial Electronics (ISCAIE), pp. 23-29. IEEE. "
            "https://doi.org/10.1109/ISCAIE51753.2021.9431784"
        ),
        (
            "10.",
            "Miao, Z., Chen, X., Chen, C. and Luan, X., 2023. "
            "Efficient edge computing device for traffic monitoring using deep learning detectors. "
            "IEEE Canadian Journal of Electrical and Computer Engineering, 46(4), pp. 371-379. "
            "https://doi.org/10.1109/ICJECE.2023.3305323"
        )
    ]

    for num_str, ref_text in references_list:
        p_ref = doc.add_paragraph()
        p_ref.paragraph_format.space_before = Pt(4)
        p_ref.paragraph_format.space_after = Pt(8)
        p_ref.paragraph_format.line_spacing = 1.15
        p_ref.paragraph_format.left_indent = Inches(0.35)
        p_ref.paragraph_format.first_line_indent = Inches(-0.35)
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        # Format: Times New Roman 12, line spacing 1.15
        r_num = p_ref.add_run(num_str + " ")
        r_num.bold = True
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(12)

        r_body = p_ref.add_run(ref_text)
        r_body.font.name = "Times New Roman"
        r_body.font.size = Pt(12)

    # 4. Synchronize Table of Contents (doc.tables[2])
    print("Synchronizing Table of Contents...")
    t = doc.tables[2]

    # Find where REFERENCES and redundant subheadings are
    rows_to_remove = []
    for r in t.rows:
        txt = r.cells[1].text.strip()
        if any(k in txt for k in ["JOURNALS", "CONFERENCE", "BOOK"]):
            rows_to_remove.append(r)
        elif "REFERENCES" in txt:
            r.cells[0].text = "7."
            r.cells[1].text = "REFERENCES"
            r.cells[2].text = "REFERENCES"
            r.cells[-1].text = "27"

    for r in rows_to_remove:
        tr = r._tr
        tr.getparent().remove(tr)

    doc.save(out_docx)
    print(f"Successfully generated {out_docx} with clean 10 IEEE/Harvard references!")

if __name__ == "__main__":
    update_references_cleanly()
