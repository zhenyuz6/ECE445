"""Use the canonical DOCX rasterizer with the PDF rendered by native Word.

The standard LibreOffice backend is not installed on this Windows host. The
Word conversion updates TOC and page fields before this same PNG QA workflow.
"""
from pathlib import Path
import importlib.util
import json
from pypdf import PdfReader

base=Path(r'D:\STM32CubeIDE_1.19.0\final')
stem='ECE445_Team29_Zhenyu_Zhang_Individual_Progress_Report'
out=base/'output'/'individual_progress_report'
pdf=out/(stem+'.pdf')
renderer=Path(r'C:\Users\zheny\.codex\plugins\cache\openai-primary-runtime\documents\26.1026.10807\skills\documents\render_docx.py')
spec=importlib.util.spec_from_file_location('canonical_docx_renderer',renderer)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.convert_to_pdf=lambda *args,**kwargs:(str(pdf),'Native Microsoft Word PDF export used in place of unavailable LibreOffice.')
paths=module.rasterize(str(out/(stem+'.docx')),str(base/'tmp'/'ipr_render'),120,False,False)
r=PdfReader(pdf)
summary=[]
for i,page in enumerate(r.pages,1):
    text=page.extract_text() or ''
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    summary.append({'physical_page':i,'words':len(text.split()),'first':lines[:2],'last':lines[-2:]})
(base/'tmp'/'ipr_assets'/'page_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print('Page count:',len(r.pages))
print('Rendered PNGs:',len(paths))
for p in summary:print(p)
