"""Compare real saved-request results through Python, CLI and authenticated HTTP."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from countercurrent.app import Application, make_server
from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool
from countercurrent.run_search import main, run_request

ROOT=Path(__file__).resolve().parents[1]


class EngineAdapterTests(unittest.TestCase):
    def test_three_entry_points_agree_on_all_existing_search_kinds(self):
        catalog=Catalog.pinned()
        raw=json.loads((ROOT/'examples/review.json').read_text())
        raw.update(max_candidates=2,own_policies=['shield_tree_cheap'],opponent_policies=['shield_tree_cheap'],seeds=[0])
        guided={k:v for k,v in raw.items() if k not in {'team','scenarios'}}
        guided.update(mode='search',candidate_species=['quagsire','melmetal','altaria'])
        cases=[('experiment',raw),('optimize',{'experiment':raw,'rounds':2,'beam_width':1,'proposal_strategy':'mixed'}),
               ('optimize',{'experiment':raw,'rounds':2,'beam_width':1,'proposal_strategy':'random'}),
               ('guided-search',{'experiment':guided,'rounds':2,'scenario_count':1,'scenario_seed':8,'proposal_strategy':'mixed'})]
        pool=source_pool(catalog,['quagsire','melmetal','altaria','dunsparce'])
        with tempfile.TemporaryDirectory() as temp, patch('countercurrent.guided_search.source_pool',return_value=pool):
            app=Application(Path(temp)/'http',catalog=catalog)
            server=make_server(app,0)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def call_http(path,payload=None):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                conn.request('GET' if payload is None else 'POST',path,
                             None if payload is None else json.dumps(payload),
                             {'Content-Type':'application/json','X-Countercurrent-Token':app.token})
                response=conn.getresponse()
                value=json.loads(response.read())
                status=response.status
                conn.close()
                self.assertEqual(status,200,value)
                return value
            try:
                for index,(route,request) in enumerate(cases):
                    with self.subTest(route=route):
                        python_result=run_request(catalog,request)
                        path=Path(temp)/f'input-{index}.json'
                        path.write_text(json.dumps(request))
                        output=Path(temp)/f'cli-{index}'
                        with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                            self.assertEqual(main(['--request',str(path),'--output-dir',str(output),
                                                   '--db',str(Path(temp)/'cli-cache.sqlite3')]),0)
                        cli_result=json.loads((output/'report.json').read_text())
                        job=call_http('/api/'+route,request)
                        deadline=time.monotonic()+10
                        while True:
                            state=call_http('/api/jobs/'+job['job_id'])
                            if state['status'] in {'complete','failed','cancelled'}:
                                break
                            self.assertLess(time.monotonic(),deadline)
                            time.sleep(.01)
                        self.assertEqual(state['status'],'complete',state)
                        http_result=state['result']
                        for result in (cli_result,http_result):
                            for field in ('run_id','request','results','dependencies','coverage'):
                                self.assertEqual(result[field],python_result[field],field)
                        kind='guided' if route=='guided-search' else route
                        versioned={'schema_version':1,'kind':kind,'request':request}
                        path=Path(temp)/f'versioned-{index}.json'
                        path.write_text(json.dumps(versioned))
                        output=Path(temp)/f'versioned-cli-{index}'
                        with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                            self.assertEqual(main(['--request',str(path),'--output-dir',str(output),
                                                   '--db',str(Path(temp)/'cli-cache.sqlite3')]),0)
                        job=call_http('/api/team-builder',versioned)
                        deadline=time.monotonic()+10
                        while True:
                            state=call_http('/api/jobs/'+job['job_id'])
                            if state['status'] in {'complete','failed','cancelled'}:
                                break
                            self.assertLess(time.monotonic(),deadline)
                            time.sleep(.01)
                        self.assertEqual(state['status'],'complete',state)
                        for result in (run_request(catalog,versioned),state['result'],json.loads((output/'report.json').read_text())):
                            self.assertEqual(result['interface'],{'request_schema_version':1,'kind':kind})
                            for field in ('run_id','request','results','dependencies','coverage'):
                                self.assertEqual(result[field],python_result[field],field)
                self.assertEqual(call_http('/api/capabilities')['supported_cp_caps'],[500,1500,2500,None])
                bad=call_http('/api/experiment',{'experiment':raw,'rounds':2})
                deadline=time.monotonic()+10
                while True:
                    state=call_http('/api/jobs/'+bad['job_id'])
                    if state['status'] in {'failed','complete'}:
                        break
                    self.assertLess(time.monotonic(),deadline)
                    time.sleep(.01)
                self.assertEqual(state['status'],'failed')
            finally:
                server.shutdown()
                server.server_close()
                app.close()

    def test_unknown_explicit_kind_fails_before_search(self):
        with self.assertRaisesRegex(ValueError,'Search kind'):
            run_request(Catalog.pinned(),{},kind='unrecognized')
