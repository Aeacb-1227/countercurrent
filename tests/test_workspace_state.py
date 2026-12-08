"""Private workspace restart, revision, corruption, and adapter checks."""
from contextlib import closing, redirect_stdout
from copy import deepcopy
from io import StringIO
import http.client
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from countercurrent.app import Application,make_server
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import canonical,digest
from countercurrent.experiments import parse_team,team_json
from countercurrent.workspace_state import WorkspaceStore,main
from test_experiments import team

class WorkspaceStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=Catalog.pinned()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=WorkspaceStore(self.root/'workspace.sqlite3')
        self.roster={'flags':[{'species_id':'quagsire','ownership_state':'owned_confirmed'}],'specimens':[]}
    def tearDown(self):self.temp.cleanup()
    def selection(self):
        build=team_json(parse_team(self.catalog,team()))
        return {'team_id':digest(build),'format_id':'great-hypothesis','team':build,'notes':'private selection'}

    def test_empty_without_inferred_ownership_and_exact_restart_roundtrip(self):
        self.assertEqual(self.store.read('roster')['value'],{'flags':[],'specimens':[]})
        saved=self.store.save('roster',self.roster,expected_revision=0)
        self.roster['flags'].clear()
        self.assertEqual(WorkspaceStore(self.store.path).read('roster'),saved)
        self.assertEqual(saved['revision'],1)
        self.assertEqual(os.stat(self.store.path).st_mode & 0o777,0o600)
        self.assertFalse(self.store.read_all()['eligible_for_strategic_ranking'])

    def test_optimistic_revision_preserves_competing_tab_save(self):
        self.store.save('roster',self.roster,expected_revision=0)
        other=WorkspaceStore(self.store.path)
        with self.assertRaisesRegex(ValueError,'another tab'):other.save('roster',{'flags':[],'specimens':[]},expected_revision=0)
        self.assertEqual(other.read('roster')['value'],self.roster)
        with self.assertRaises(ValueError):other.save('roster',self.roster,expected_revision=True)

    def test_clear_is_explicit_and_other_section_survives(self):
        selected=[self.selection()]
        self.store.save('teams',selected,expected_revision=0,catalog=self.catalog)
        self.store.save('roster',self.roster,expected_revision=0)
        self.store.save('roster',{'flags':[],'specimens':[]},expected_revision=1)
        self.assertEqual(self.store.read('teams')['value'],selected)
        self.assertEqual(self.store.read('roster')['revision'],2)

    def test_bad_section_cannot_be_silently_replaced_and_does_not_disable_other_section(self):
        self.store.save('roster',self.roster,expected_revision=0)
        self.store.save('teams',[self.selection()],expected_revision=0,catalog=self.catalog)
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("UPDATE workspace SET payload='{}' WHERE kind='roster'")
        result=self.store.read_all()
        self.assertEqual(result['sections']['roster']['status'],'unavailable')
        self.assertEqual(result['sections']['teams']['status'],'available')
        with self.assertRaisesRegex(ValueError,'checksum'):self.store.save('roster',{'flags':[],'specimens':[]},expected_revision=0)
        with closing(sqlite3.connect(self.store.path)) as db, db:
            self.assertEqual(db.execute("SELECT payload FROM workspace WHERE kind='roster'").fetchone()[0],'{}')

    def test_matching_checksum_does_not_bypass_semantic_revision_validation(self):
        saved=self.store.save('roster',self.roster,expected_revision=0)
        saved['revision']=True
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute('UPDATE workspace SET payload=?,sha256=?',(canonical(saved),digest(saved)))
        with self.assertRaisesRegex(ValueError,'revision'):self.store.read('roster')

    def test_future_schema_is_preserved_and_refused(self):
        self.store.read('roster')
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute('UPDATE workspace_schema SET version=99')
        with self.assertRaisesRegex(ValueError,'storage version'):self.store.read('roster')
        with closing(sqlite3.connect(self.store.path)) as db, db:
            self.assertEqual(db.execute('SELECT version FROM workspace_schema').fetchone()[0],99)

    def test_selected_teams_preserve_equipment_and_move_commitment(self):
        row=self.selection();row['charge_allowlists']=[['AQUA_TAIL'],['ROCK_SLIDE'],['SKY_ATTACK']];row['policy']='protect_cheap'
        original=deepcopy(row)
        saved=self.store.save('teams',[row],expected_revision=0,catalog=self.catalog)
        row['team'][0]['charged_moves'].clear()
        self.assertEqual(saved['value'],[original])
        self.assertTrue(self.store.read_all()['saved_teams_are_historical_selections'])

    def test_historical_selection_can_export_after_source_changes(self):
        row=self.selection();self.store.save('teams',[row],expected_revision=0,catalog=self.catalog)
        raw=deepcopy(self.catalog.raw);raw['pokemon']=[p for p in raw['pokemon'] if p['speciesId']!='quagsire']
        self.assertEqual(self.store.read('teams')['value'],[row])
        with self.assertRaises(ValueError):self.store.save('teams',[row],expected_revision=1,catalog=Catalog(raw))

    def test_malformed_selection_or_roster_cannot_overwrite_saved_data(self):
        row=self.selection()
        for bad in ([{**row,'team_id':'wrong'}],[row,row],[{**row,'charge_allowlists':[[],[],[]]}]):
            with self.subTest(bad=bad),self.assertRaises(ValueError):self.store.save('teams',bad,expected_revision=0,catalog=self.catalog)
        with self.assertRaises(ValueError):self.store.save('roster',{'flags':{},'specimens':[]},expected_revision=0)
        self.assertEqual(self.store.read('teams')['revision'],0)

    def test_private_path_and_symlink_guards(self):
        with self.assertRaisesRegex(ValueError,'outside'):WorkspaceStore(Path(__file__).resolve().parents[1]/'workspace-test.sqlite')
        link=self.root/'link';link.symlink_to(self.root/'real')
        with self.assertRaisesRegex(ValueError,'symlink'):WorkspaceStore(link)

    def test_cli_import_export_and_clear_roundtrip(self):
        source=self.root/'roster.json';source.write_text(json.dumps(self.roster));dest=self.root/'export.json'
        with redirect_stdout(StringIO()):
            self.assertEqual(main(['--data-dir',str(self.root),'--kind','roster','--import-file',str(source)]),0)
            self.assertEqual(main(['--data-dir',str(self.root),'--kind','roster','--output',str(dest)]),0)
        self.assertEqual(json.loads(dest.read_text()),self.roster)
        other=self.root/'other'
        with redirect_stdout(StringIO()):
            self.assertEqual(main(['--data-dir',str(other),'--kind','roster','--import-file',str(dest)]),0)
        self.assertEqual(WorkspaceStore(other/'workspace.sqlite3').read('roster')['value'],self.roster)
        self.assertEqual(main(['--data-dir',str(self.root),'--kind','roster','--clear','--output',str(dest)]),0)
        self.assertEqual(json.loads(dest.read_text()),{'flags':[],'specimens':[]})

    def test_authenticated_http_and_application_restart(self):
        app=Application(self.root/'app',catalog=self.catalog);server=make_server(app,0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def call_http(path,payload=None,token=None):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            conn.request('GET' if payload is None else 'POST',path,None if payload is None else json.dumps(payload),
                         {'Content-Type':'application/json','X-Countercurrent-Token':token or ''})
            response=conn.getresponse();value=json.loads(response.read());status=response.status;conn.close();return status,value
        try:
            self.assertEqual(call_http('/api/workspace')[0],403)
            self.assertEqual(call_http('/api/workspace',token=app.token)[1]['sections']['roster']['revision'],0)
            status,saved=call_http('/api/workspace-save',{'kind':'roster','value':self.roster,'expected_revision':0},app.token)
            self.assertEqual(status,200)
            self.assertEqual(call_http('/api/workspace-save',{'kind':'roster','value':{},'expected_revision':0})[0],403)
        finally:server.shutdown();server.server_close();app.close()
        restarted=Application(self.root/'app',catalog=self.catalog)
        try:self.assertEqual(WorkspaceStore(restarted.data_dir/'workspace.sqlite3').read('roster'),saved)
        finally:restarted.close()
