import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile
import pypdfium2 as pdfium
from pypdf import PdfReader
from PIL import Image, ImageOps, ImageDraw

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'output/lab_notebook_20261207/ECE445_Lab_Notebook_Package'
WORK=ROOT/'tmp/lab_notebook_20261207'
STEM='ECE445_Team29_Zhenyu_Zhang_Lab_Notebook'
pdf=OUT/(STEM+'.pdf')
reader=PdfReader(pdf)
rendered=WORK/'rendered'
rendered.mkdir(parents=True,exist_ok=True)
pages=[]
doc=pdfium.PdfDocument(str(pdf))
for i,page in enumerate(reader.pages):
    text=doc[i].get_textpage().get_text_range()
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    record={'page':i+1,'words':len(text.split()),'first':lines[:3],'last':lines[-3:]}
    pages.append(record)
    target=rendered/f'page-{i+1:02d}.png'
    if not target.exists() or target.stat().st_mtime < pdf.stat().st_mtime:
        bitmap=doc[i].render(scale=120/72)
        image=bitmap.to_pil()
        image.save(target)
all_text='\n'.join(doc[i].get_textpage().get_text_range() for i in range(len(reader.pages)))
compact=re.sub(r'\s+', '', all_text)
assert 'recoveredspontaneously' in compact
assert 'Approximately2026-11-02' in compact
assert '1.1-1.2' not in all_text and 'threshold_override' not in all_text
assert not any('\u4e00'<=char<='\u9fff' for char in all_text)
assert not any(token in all_text for token in (':codex-', 'TODO', 'TBD', '411 mV'))
assert len(reader.pages)==20
with ZipFile(OUT/(STEM+'.docx')) as package:
    bad=package.testzip(); assert bad is None,bad
    xml=package.read('word/document.xml').decode()
    assert '<w:drawing>' in xml
for start in range(0,len(pages),6):
    sheet=Image.new('RGB',(1000,1470),'#d9dfe5')
    draw=ImageDraw.Draw(sheet)
    for n in range(start,min(start+6,len(pages))):
        image=Image.open(rendered/f'page-{n+1:02d}.png').convert('RGB')
        image.thumbnail((480,455))
        x=(n-start)%2*500+(500-image.width)//2
        y=(n-start)//2*490+25
        sheet.paste(image,(x,y)); draw.text((x,y-18),f'Page {n+1}',fill='black')
    sheet.save(WORK/f'contact-{start//6+1}.png')
(WORK/'page_review.json').write_text(json.dumps(pages,indent=2),encoding='utf-8')
for page in pages: print(json.dumps(page))
print('Rendered',len(pages),'pages from the native Word PDF.')
