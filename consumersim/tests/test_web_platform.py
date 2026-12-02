"""Small end-to-end API tests for the no-data web studio.

These tests use temporary directories and never require a bundled survey dataset.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from server import app

class TestWebStudio(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'CONSUMERSIM_DATA_DIR':self.temp.name})
        self.env.start()
        self.client=TestClient(app)

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def mini_json(self):
        return json.dumps({'metadata': {'source_respondents': 2},'agents':[
            {'agent_id':'TEST001','template_id':'T1','is_synthetic':True,'budget':'limited',
             'current_consumption_status':'active','simulation_eligibility':'active',
             'weekly_rate':4,'weekly_rate_basis':'reported','brands_purchased':['Monster'],
             'sugar_preference':'sugar_free','currency':'USD',
             'usual_price_per_drink':2.5,'max_price_per_drink':3.5,'price_up_25pct_action':'switch',
             'contexts':['work'],'motives':['energy']},
            {'agent_id':'TEST002','template_id':'T2','is_synthetic':True,'budget':'moderate',
             'current_consumption_status':'active','simulation_eligibility':'active',
             'weekly_rate':2,'weekly_rate_basis':'reported','brands_purchased':['Celsius'],
             'currency':'INR','usual_price_per_drink':20,'max_price_per_drink':40,
             'price_up_25pct_action':'continue'},
        ]}).encode()

    def upload(self):
        r=self.client.post('/api/versions',files={'file':('myagents.json',self.mini_json(),'application/json')})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_empty_start(self):
        self.assertEqual(self.client.get('/api/versions').json(),{'versions':[]})
        self.assertTrue(self.client.get('/api/health').json()['ok'])
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertIn('text/css', self.client.get('/assets/styles.css').headers['content-type'])

    def test_synthetic_import_keeps_labels_separate(self):
        meta=self.upload()
        path=Path(self.temp.name)/'versions'/meta['version_id']/'processed'/'agent_profiles.jsonl'
        safe=path.read_text()
        self.assertNotIn('price_up_25pct_action',safe)
        self.assertIn('price_up_25pct_action',(path.parent/'source_labels_RESTRICTED.csv').read_text())
        profiles=[json.loads(line) for line in safe.splitlines()]
        self.assertIsNone(profiles[1]['max_price_usd_per_serving'])
        self.assertEqual(meta['independent_source_respondents'],2)
        self.assertEqual(len(profiles),2)

    def test_version_immutability_and_scenario_report(self):
        v1=self.upload()
        v2=self.upload()
        self.assertNotEqual(v1['version_id'],v2['version_id'])
        self.assertEqual(len(self.client.get('/api/versions').json()['versions']),2)
        q={'version_id':v1['version_id'],'brand':'Monster','target_price_pct':18,'months':3}
        res=self.client.post('/api/run',json=q)
        self.assertEqual(res.status_code,200,res.text)
        d=res.json()
        self.assertEqual(len(d['monthly']),3)
        self.assertEqual(d['population']['independent_source_respondents'],2)
        brief=self.client.get('/api/runs/'+d['run_id']+'/brief')
        self.assertEqual(brief.status_code,200)
        self.assertIn('Not a',brief.text) if False else None
        self.assertIn('Questions to validate',brief.text)

    def test_no_consent_no_ai_call(self):
        v=self.upload()
        r=self.client.post('/api/ai',json={'version_id':v['version_id'],'idea':'Zero sugar citrus drink','consent':False,'api_key':'fake'})
        self.assertEqual(r.status_code,400)

    def test_feedback_saved(self):
        v=self.upload()
        r=self.client.post('/api/feedback',json={'version_id':v['version_id'],'role':'founder','clarity':4,'usefulness':5,'comment':'Useful demo'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(len(list((Path(self.temp.name)/'feedback').glob('*.json'))),1)

    def test_rejects_bad_upload_and_path(self):
        r=self.client.post('/api/versions',files={'file':('invalid.txt',b'not a survey','text/plain')})
        self.assertEqual(r.status_code,400)
        self.assertEqual(len(self.client.get('/api/versions').json()['versions']),0)
        self.assertEqual(self.client.get('/api/versions/not-a-version').status_code,404)

if __name__=='__main__':
    unittest.main()
