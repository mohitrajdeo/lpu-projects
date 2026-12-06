"""Verify paper size, artifact integrity and consistency with the frozen experiment."""
from pathlib import Path
import json,re,hashlib,zipfile
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
PAPER=ROOT/'research_paper'

def test_pdf_is_within_six_page_limit_and_uses_two_column_geometry():
    layout=json.loads((PAPER/'layout_validation.json').read_text())
    pdf=(PAPER/'IEEE_Research_Paper.pdf').read_bytes()
    count=len(re.findall(rb'/Type\s*/Page\b',pdf))
    assert 1<=count<=6 and count==layout['page_count']
    assert layout['body_font_size_pt']==10
    assert layout['column_width_pt']==252 and layout['column_gap_pt']==18
    assert layout['page_size_points']==[612,792]
    assert b'/FontFile' in pdf

def test_paper_tables_match_the_frozen_measured_results():
    source=(PAPER/'experiment_snapshot.json').read_bytes()
    manuscript=json.loads((PAPER/'manuscript.json').read_text())
    assert hashlib.sha256(source).hexdigest()==manuscript['source_sha256']
    assert source==(ROOT/'research/results.json').read_bytes()
    report=json.loads(source);tables=[b for b in manuscript['blocks'] if b['kind']=='table']
    assert len(tables)==4
    for dataset,table in zip(report['datasets'],tables[1:3]):
        values={row[0]:row for row in table['rows']}
        for key,short in [('gru_forecaster','GRU'),('tcn_forecaster','TCN'),('score_fusion','Fusion')]:
            expected=dataset['summary'][key]['balanced_accuracy']['mean']*100
            assert values[short][1].startswith(f'{expected:.2f}')
    assert [r['number'] for r in manuscript['references']]==list(range(1,10))

def test_editable_sources_use_ieee_structure_and_keep_all_content():
    with zipfile.ZipFile(PAPER/'IEEE_Research_Paper.docx') as doc:
        assert doc.testzip() is None
        for name in doc.namelist():
            if name.endswith(('.xml','.rels')):ET.fromstring(doc.read(name))
        content=doc.read('word/document.xml').decode()
        assert 'w:num="2"' in content and 'I. INTRODUCTION' in content
    tex=(PAPER/'paper.tex').read_text()
    assert '\\documentclass[conference,letterpaper]{IEEEtran}' in tex
    assert tex.count('\\bibitem{')==9 and tex.count('\\begin{figure}')==2
    assert '\\begin{equation*}' in tex
    extracted=(PAPER/'pdf_extracted_text.txt').read_text()
    assert '85.54' in extracted and '80.04' in extracted
    assert 'VIII. CONCLUSION' in extracted and '1176344552' in extracted
