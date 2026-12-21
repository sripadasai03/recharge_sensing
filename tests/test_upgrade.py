"""Quick smoke tests: python -m unittest discover -s tests -v"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app

client=TestClient(app)

class UpgradeTests(unittest.TestCase):
    def test_baseline_has_90_cells(self):
        r=client.post('/api/analyze',json={})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['summary']['total_cells'],90)

    def test_known_name_without_web(self):
        r=client.get('/api/places/search',params={'q':'Khairatabad','online':False})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['results'][0]['name'],'Khairatabad')

    def test_grid_id_without_web(self):
        r=client.get('/api/places/search',params={'q':'HYD-0104','online':False})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['results'][0]['kind'],'grid-cell')

    def test_coordinates_without_web(self):
        r=client.get('/api/places/search',params={'q':'17.4289, 78.4594','online':False})
        self.assertEqual(r.status_code,200)
        self.assertAlmostEqual(r.json()['results'][0]['lat'],17.4289)

    def test_remote_geocoder_fallback(self):
        sample={'id':'osm-node-example','kind':'online-osm-place','name':'Sample Locality',
                'label':'Sample Locality, Hyderabad','lat':17.39,'lon':78.45,'well_id':None}
        with patch('backend.observations.photon_search',return_value=[]),patch('backend.observations.nominatim_search',return_value=[sample]) as nom:
            r=client.get('/api/places/search',params={'q':'Sample Locality','online':True})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()['results'][0]['name'],'Sample Locality')
            nom.assert_called_once()

    def test_scenario_diff_and_pdf(self):
        baseline=client.post('/api/analyze',json={}).json()
        scenario=client.post('/api/analyze',json={'rainfall_change':-20}).json()
        top_id=baseline['summary']['top_candidates'][0]['id']
        b=next(f['properties'] for f in baseline['features'] if f['properties']['id']==top_id)
        a=next(f['properties'] for f in scenario['features'] if f['properties']['id']==top_id)
        self.assertNotEqual(b['suitability_score'],a['suitability_score'])
        r=client.post('/api/report.pdf',json={'rainfall_change':-20,'selected_id':top_id,'place_name':'Example'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['content-type'],'application/pdf')
        self.assertTrue(r.content.startswith(b'%PDF'))
        self.assertGreater(len(r.content),2500)


    def test_assistant_returns_grounded_fallback_without_key(self):
        with patch.dict('os.environ',{},clear=True):
            r=client.post('/api/assistant',json={'question':'What does the score mean?','language':'en',
                'location':{'name':'Shaikpet','score':0.66,'classification':'Moderate','factors':{'soil':0.5},'missing':['geology']}})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['mode'],'guided_fallback')
        self.assertIn('not a recharge percentage',r.json()['answer'])

    def test_gemini_provider_returns_ai_answer(self):
        class FakeResponse:
            status_code=200
            def raise_for_status(self):pass
            def json(self):return {'candidates':[{'content':{'parts':[{'text':'తెలుగులో పరీక్ష సమాధానం'}]}}]}
        with patch.dict('os.environ',{'GEMINI_API_KEY':'test-key'},clear=True),patch('backend.main.requests.post',return_value=FakeResponse()) as post:
            r=client.post('/api/assistant',json={'question':'వర్షపు నీటిని ఎలా నిల్వ చేయాలి?','language':'te'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['mode'],'ai')
        self.assertEqual(r.json()['provider'],'gemini')
        self.assertIn('తెలుగులో',r.json()['answer'])
        self.assertIn('generativelanguage.googleapis.com',post.call_args.args[0])

    def test_validation_endpoint_is_available(self):
        r=client.get('/api/innovation/validation')
        self.assertEqual(r.status_code,200)
        self.assertIn('paired_wells',r.json())
        self.assertIn('method',r.json())

    def test_community_report_is_saved_separately(self):
        import sqlite3
        r=client.post('/api/community/reports',json={'type':'Test observation','description':'Automated test only','lat':17.4,'lon':78.4})
        self.assertEqual(r.status_code,200)
        report_id=r.json()['report_id']
        db=sqlite3.connect(Path(__file__).resolve().parents[1]/'data'/'observations.sqlite')
        try:
            row=db.execute('SELECT status,description FROM community_reports WHERE report_id=?',(report_id,)).fetchone()
            self.assertEqual(row,('pending_verification','Automated test only'))
            db.execute('DELETE FROM community_reports WHERE report_id=?',(report_id,));db.commit()
        finally:db.close()

    def test_csv_still_works(self):
        r=client.post('/api/report.csv',json={})
        self.assertEqual(r.status_code,200)
        self.assertIn(b'suitability_score',r.content)

if __name__=='__main__':unittest.main()
