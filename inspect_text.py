from pptx import Presentation

prs = Presentation('poster_template_converted.pptx')
slide = prs.slides[0]

for i, s in enumerate(slide.shapes):
    print(f'=== Shape {i:02d}: Name="{s.name}", Left={s.left.pt:.1f}, Top={s.top.pt:.1f}, W={s.width.pt:.1f}, H={s.height.pt:.1f} ===')
    if s.has_text_frame:
        for p_idx, p in enumerate(s.text_frame.paragraphs):
            runs = [r.text for r in p.runs]
            print(f'  P{p_idx:02d} [font={p.font.name}, size={p.font.size.pt if p.font.size else "None"}, bold={p.font.bold}]: {"".join(runs)}')
