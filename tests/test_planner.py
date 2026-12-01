from copy import deepcopy
from http.server import ThreadingHTTPServer
from pathlib import Path
import json
import random
import threading
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from resource_planner.core import calculate, usage_at
from resource_planner.web import make_handler

DEMO = json.loads(Path('data/demo.json').read_text())


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(DEMO)

    def test_control_plan_and_energy(self):
        r = calculate(self.data)
        self.assertEqual(r['summary'], {'jobs':5,'proposed':4,'deferred':1,'peak_group_w':1540,
                                       'peak_energy_kwh':12.32,'model_energy_kwh':6.0475})
        self.assertEqual([(x['job_id'],x['node_id'],x['start'],x['end']) for x in r['recommendations']],
                         [('job-01','srv-b',0,120),('job-02','srv-c',0,180),
                          ('job-03','srv-c',60,150),('job-04','srv-c',180,300),('job-05',None,None,None)])

    def test_permutation_and_input_preservation(self):
        before = deepcopy(self.data)
        expected = calculate(self.data)
        self.assertEqual(before, self.data)
        self.data['jobs'].reverse(); self.data['nodes'].reverse()
        self.assertEqual(calculate(self.data), expected)

    def test_all_allocations_obey_constraints(self):
        rng = random.Random(23)
        for _ in range(50):
            data = deepcopy(DEMO)
            data['jobs'] = [{'id':f'j{i}', 'cpu':rng.randint(1,20),'ram_gb':rng.randint(1,40),
                             'disk_gb':rng.randint(1,600),'duration_minutes':rng.randint(1,300),
                             'release_minutes':rng.randint(0,120),'deadline_minutes':480,
                             'priority':rng.randint(1,3)} for i in range(30)]
            result = calculate(data)
            jobs = {j['id']:j for j in data['jobs']}
            for node in data['nodes']:
                allocations = result['allocations'][node['id']]
                for a in allocations:
                    job = jobs[a['job_id']]
                    self.assertGreaterEqual(a['start'], job['release_minutes'])
                    self.assertLessEqual(a['end'], job['deadline_minutes'])
                    self.assertEqual(a['end']-a['start'],job['duration_minutes'])
                    self.assertTrue(all(v <= node[k] for k,v in usage_at(allocations,a['start']).items()))

    def small(self):
        self.data['nodes'] = [dict(DEMO['nodes'][0],cpu=1,ram_gb=1,disk_gb=1)]
        self.data['jobs'] = [dict(DEMO['jobs'][0],cpu=1,ram_gb=1,disk_gb=1,duration_minutes=60,deadline_minutes=120)]

    def test_touching_intervals_are_allowed(self):
        self.small()
        self.data['jobs'].append(dict(self.data['jobs'][0],id='j2'))
        r = calculate(self.data)['recommendations']
        self.assertEqual([x['start'] for x in r],[0,60])

    def test_exact_deadline_accepted(self):
        self.small(); self.data['jobs'][0]['deadline_minutes'] = 60
        self.assertEqual(calculate(self.data)['summary']['proposed'],1)

    def test_too_short_window_deferred(self):
        self.small(); self.data['jobs'][0]['deadline_minutes'] = 59
        self.assertEqual(calculate(self.data)['summary']['deferred'],1)

    def test_no_nodes(self):
        self.data['nodes'] = []
        self.assertEqual(calculate(self.data)['summary']['deferred'],5)

    def test_disabled_nodes_not_used_or_powered(self):
        for node in self.data['nodes']: node['enabled']=False
        r = calculate(self.data)['summary']
        self.assertEqual(r['proposed'],0)
        self.assertEqual(r['model_energy_kwh'],1.36)

    def test_no_jobs_still_consumes_idle_power(self):
        self.data['jobs']=[]
        self.assertEqual(calculate(self.data)['summary']['model_energy_kwh'],4)

    def test_priority_precedes_identifier(self):
        self.small(); j=self.data['jobs'][0]; j['priority']=3; j['deadline_minutes']=60
        self.data['jobs'].append(dict(j,id='zzz',priority=1))
        r=calculate(self.data)['recommendations']
        self.assertEqual(r[0]['job_id'],'zzz'); self.assertEqual(r[1]['status'],'no_capacity')

    def test_ram_and_disk_independently_block(self):
        self.small()
        for key in ['ram_gb','disk_gb']:
            data=deepcopy(self.data); data['jobs'][0][key]=2
            self.assertEqual(calculate(data)['summary']['proposed'],0)

    def test_future_allocation_is_considered(self):
        self.small()
        self.data['jobs']=[dict(self.data['jobs'][0],id='first',release_minutes=30,deadline_minutes=90),
                           dict(self.data['jobs'][0],id='second',priority=2,deadline_minutes=120)]
        r=calculate(self.data)['recommendations']
        self.assertEqual(r[0]['start'],30); self.assertEqual(r[1]['status'],'no_capacity')

    def test_missing_duplicate_nonfinite_negative_and_boolean_rejected(self):
        cases=[]
        d=deepcopy(self.data); del d['jobs'][0]['ram_gb']; cases.append(d)
        d=deepcopy(self.data); d['nodes'].append(deepcopy(d['nodes'][0])); cases.append(d)
        for value in [float('nan'),float('inf'),-1,True,0,'8']:
            d=deepcopy(self.data); d['jobs'][0]['cpu']=value; cases.append(d)
        d=deepcopy(self.data); d['jobs'][0]['release_minutes']=0.5; cases.append(d)
        d=deepcopy(self.data); d['nodes'][0]['peak_w']=1; cases.append(d)
        d=deepcopy(self.data); d['jobs'][0]['deadline_minutes']=500; cases.append(d)
        for d in cases:
            with self.subTest(data=d),self.assertRaises(ValueError): calculate(d)


class WebTests(unittest.TestCase):
    def setUp(self):
        self.server=ThreadingHTTPServer(('127.0.0.1',0),make_handler('data/demo.json'))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()

    def test_health_plan_and_metrics(self):
        with urlopen(self.url+'/health') as r: self.assertEqual(json.load(r)['status'],'ok')
        with urlopen(self.url+'/plan') as r: self.assertEqual(json.load(r)['summary']['proposed'],4)
        with urlopen(self.url+'/metrics') as r: self.assertIn(b'planner_model_energy_kwh 6.0475',r.read())

    def test_unknown_route(self):
        with self.assertRaises(HTTPError) as err: urlopen(self.url+'/no-such-page')
        self.assertEqual(err.exception.code,404)


if __name__=='__main__': unittest.main()
