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

    def test_csv_still_works(self):
        r=client.post('/api/report.csv',json={})
        self.assertEqual(r.status_code,200)
        self.assertIn(b'suitability_score',r.content)

if __name__=='__main__':unittest.main()
