import os
from pptx import Presentation

prs = Presentation('poster_template_converted.pptx')
slide = prs.slides[0]
print(f'Total shapes: {len(slide.shapes)}')
for i, s in enumerate(slide.shapes):
    txt = ''
    if s.has_text_frame:
        txt = s.text[:60].replace('\n', ' ')
    elif s.shape_type == 13:
        txt = '[Image/Picture]'
    else:
        txt = f'[Type {s.shape_type}]'
    print(f'Shape {i:02d}: Name="{s.name}", Left={s.left.pt:.1f}, Top={s.top.pt:.1f}, W={s.width.pt:.1f}, H={s.height.pt:.1f} | {txt}')
