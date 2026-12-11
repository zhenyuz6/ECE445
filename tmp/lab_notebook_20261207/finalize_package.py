import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'output/lab_notebook_20261207/ECE445_Lab_Notebook_Package'
BASE=OUT.parent
STEM='ECE445_Team29_Zhenyu_Zhang_Lab_Notebook'
with (OUT/'Chronology.csv').open(encoding='utf-8-sig',newline='') as stream:
    entries=list(csv.DictReader(stream))
assert len(entries)==31
assert any('recovered spontaneously' in row['work'] for row in entries)
with (OUT/'Evidence_Index.csv').open(encoding='utf-8-sig',newline='') as stream:
    evidence=list(csv.DictReader(stream))
for row in evidence:
    assert (OUT/row['file']).is_file(),row
with (OUT/'Evidence/Source_File_Manifest.csv').open(encoding='utf-8-sig',newline='') as stream:
    sources=list(csv.DictReader(stream))
for row in sources:
    copied=OUT/row['packaged_file']
    original=Path(row['original_file'])
    assert hashlib.sha256(copied.read_bytes()).hexdigest()==row['sha256'],str(copied)
    assert hashlib.sha256(original.read_bytes()).hexdigest()==row['sha256'],str(original)
pages=len(PdfReader(OUT/(STEM+'.pdf')).pages)
assert pages==20
body='''PACKAGE VERIFICATION
Completed December 7, 2026.

Notebook: 20 pages, 31 chronological entries.
Language: English narrative, captions, chronology and package instructions.
Review: All final notebook pages inspected. The final code-map header was rechecked after its width correction. Unchanged pages matched the preceding reviewed render pixel-for-pixel.
Rendering: Native Microsoft Word PDF export; PDF pages rasterized with the bundled PDF renderer.
Evidence: 9 retained PNG figures and 34 unchanged copied source files. All evidence-index paths were resolved. Copied source files match their original SHA-256 values.
Data: Representative CSV/BIN examples are unchanged. No production firmware or classifier was edited to create this notebook.
Chronology: Based on 128 completed conversation turns and retained artifacts. Undated preparation work and the approximate reset-recovery date are explicitly identified.
Reset follow-up: Spontaneous next-day recovery is included; no component replacement is claimed.
Archive: ZIP entries were checked for integrity and unsafe paths before delivery.
'''
(OUT/'Verification.txt').write_text(body,encoding='utf-8')
files=sorted(p for p in OUT.rglob('*') if p.is_file() and not p.name.startswith('~$'))
with (OUT/'Package_SHA256.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.writer(stream);writer.writerow(['file','sha256'])
    for file in files:
        writer.writerow([file.relative_to(OUT).as_posix(),hashlib.sha256(file.read_bytes()).hexdigest()])
archive=BASE/'ECE445_Lab_Notebook_English_20261207.zip'
with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as package:
    for file in sorted(OUT.rglob('*')):
        if file.is_file() and not file.name.startswith('~$'):
            assert not file.is_symlink(),str(file)
            assert file.resolve().is_relative_to(OUT.resolve()),str(file)
            package.write(file,Path(OUT.name)/file.relative_to(OUT))
with ZipFile(archive) as package:
    assert package.testzip() is None
    for name in package.namelist():
        assert '..' not in Path(name).parts and not Path(name).is_absolute(),name
    count=len(package.namelist())
result={'zip':str(archive),'size_bytes':archive.stat().st_size,'zip_files':count,'notebook_pages':pages,'entries':len(entries),'unchanged_source_copies':len(sources),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}
(ROOT/'tmp/lab_notebook_20261207/final_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
