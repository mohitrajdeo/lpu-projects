"""Presentation artifact integrity and measured-data consistency, not visual layout."""
import json
from pathlib import Path
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
import pytest
ROOT=Path(__file__).resolve().parents[1]

class DeckParser(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.slides=0;self.reading=False;self.payload='';self.assets=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag=='section' and 'slide' in a.get('class','').split():self.slides+=1
        if tag=='script' and a.get('id')=='deck-data':self.reading=True
        if tag in ('script','img') and a.get('src'):self.assets.append(a['src'])
        if tag=='link' and a.get('rel')=='stylesheet':self.assets.append(a['href'])
    def handle_endtag(self,tag):
        if tag=='script':self.reading=False
    def handle_data(self,data):
        if self.reading:self.payload+=data

def deck():
    parser=DeckParser();parser.feed((ROOT/'presentation/index.html').read_text());return parser,json.loads(parser.payload)

def test_deck_has_28_slides_unique_ids_local_assets_and_notes():
    parser,data=deck()
    assert parser.slides==28 and len(parser.ids)==len(set(parser.ids))
    assert len(data['notes'])==28 and all(len(n)>100 for n in data['notes'])
    for asset in parser.assets:assert (ROOT/'presentation'/asset).is_file()
    for svg in (ROOT/'presentation/assets').glob('*.svg'):ET.fromstring(svg.read_text())

def test_presentation_curves_and_reconstruction_decisions_match_source_artifacts():
    _,data=deck()
    source=json.loads((ROOT/'research/results.json').read_text())['datasets'][1]['runs'][0]['evaluation']
    assert data['curves']==source
    threshold=json.loads((ROOT/'models/model_metrics.json').read_text())['temporal_autoencoder']['validation_anomaly_threshold']
    for view in data['cnn_views'].values():
        assert view['chart'].startswith('<svg')
        assert view['ratio']==pytest.approx(view['score']/threshold,abs=1e-4)
        assert (view['verdict']=='ANOMALY')==(view['score']>threshold)

def test_standalone_deck_embeds_its_runtime_style_and_photo():
    standalone=(ROOT/'presentation/Cloud_Telemetry_Lab_Animated.html').read_text()
    assert 'src="data:image/png;base64,' in standalone
    assert '<link rel="stylesheet" href="deck.css">' not in standalone
    assert '<script src="deck.js" defer>' not in standalone
    parser=DeckParser();parser.feed(standalone)
    assert parser.slides==28
