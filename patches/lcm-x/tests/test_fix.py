import os
from pathlib import Path
import importlib,sys,types,tempfile,unittest,concurrent.futures,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(os.environ.get('HERMES_SOURCE', str(Path.home()/'.hermes/hermes-agent')))))
pkg=types.ModuleType('binding_fix_lcm');pkg.__path__=[str(Path(os.environ.get('HERMES_HOME', str(Path.home()/'.hermes')))/'plugins/hermes-lcm-x')];sys.modules[pkg.__name__]=pkg
from binding_fix_lcm.engine import LCMEngine
from binding_fix_lcm.config import LCMConfig
from binding_fix_lcm.compaction import CompactionMixin
from binding_fix_lcm.local_session_runtime import compression_runtime
from agent import auxiliary_client as host

class Fix(unittest.TestCase):
 def engine(self,home,model='local-a'):
  e=LCMEngine(config=LCMConfig(database_path=str(Path(home)/'lcm.db'),embeddings_enabled=False,temporal_rollups_enabled=False,fresh_tail_count=2,leaf_chunk_tokens=1000),hermes_home=home)
  e.update_model(model,4000,provider='custom',base_url='http://127.0.0.1:9/v1',api_key='fixture-'+model)
  self.addCleanup(e.shutdown);return e
 def test_cold_bind_and_real_compaction(self):
  with tempfile.TemporaryDirectory() as home:
   e=self.engine(home);e.bind_session_state(session_id='fixture-cold')
   self.assertEqual(e._session_id,'fixture-cold')
   rows=[{'role':'user' if i%2==0 else 'assistant','content':f'Unique turn {i}: '+('Preserve the original document and the latest correction. '*90)} for i in range(30)]
   seen=[]
   def summary(*a,**kw):
    seen.append(dict(host._RUNTIME_MAIN_CONTEXT.get() or {}))
    return 'The user requires preserving original documents and applying the latest correction.\nExpand for details about: original documents and corrections.'
   with patch('binding_fix_lcm.escalation._call_llm_for_summary',side_effect=summary):
    out=e.compress(rows,force=True,current_tokens=20000)
   self.assertTrue(seen,'No actual summary attempt');self.assertLess(len(out),len(rows))
   self.assertTrue(all(x['model']=='local-a' and x['session_id']=='fixture-cold' for x in seen))
   e.shutdown()
 def test_auxiliary_stateless_and_closed_are_not_bound(self):
  for guard in ['_thread_context_stateless','_thread_context_has_auxiliary_session','_is_live_auxiliary_child_session','_in_process_parent_session_id']:
   with tempfile.TemporaryDirectory() as home:
    e=self.engine(home)
    with patch.object(e,guard,return_value=True):e.bind_session_state(session_id='blocked')
    self.assertEqual(e._session_id,'');e.shutdown()
  with tempfile.TemporaryDirectory() as home:
   e=self.engine(home);e.shutdown();e.bind_session_state(session_id='closed');self.assertEqual(e._session_id,'')
 def test_existing_session_cannot_be_hijacked(self):
  with tempfile.TemporaryDirectory() as home:
   e=self.engine(home);e.on_session_start('original',platform='desktop');e.bind_session_state(session_id='other')
   self.assertEqual(e._session_id,'original')
   with self.assertRaises(NotImplementedError):e.bind_session_state(session_id='')
   e.shutdown()
 def test_concurrent_background_routes_and_restore(self):
  barrier=threading.Barrier(2)
  def run(model):
   with tempfile.TemporaryDirectory() as home:
    e=self.engine(home,model);e.bind_session_state(session_id=model)
    with host.scoped_runtime_main({'model':'wrong-global','provider':'wrong','api_key':'wrong-key'}):
     with compression_runtime(e):
      barrier.wait(timeout=3);r=dict(host._RUNTIME_MAIN_CONTEXT.get());self.assertEqual(r['model'],model);self.assertEqual(r['api_key'],'fixture-'+model)
     self.assertEqual(host._RUNTIME_MAIN_CONTEXT.get()['model'],'wrong-global')
    e.shutdown();return model
  with concurrent.futures.ThreadPoolExecutor() as pool:self.assertEqual(set(pool.map(run,['a','b'])),{'a','b'})
 def test_cold_bind_recovers_existing_conversation(self):
  with tempfile.TemporaryDirectory() as home:
   first=self.engine(home);first.on_session_start('persisted',platform='desktop',conversation_id='agent:main:local:dm:persisted')
   first.ingest([{'role':'user','content':'Original request remains stored.'}]);first.shutdown()
   second=self.engine(home);second.bind_session_state(session_id='persisted')
   self.assertEqual(second._conversation_id,'agent:main:local:dm:persisted')
   self.assertEqual(len(second._store.get_session_messages('persisted')),1)
   second.shutdown()
 def test_exception_restores_scope_and_missing_route_refused(self):
  e=types.SimpleNamespace(model='a',provider='custom',base_url='',api_key='test',api_mode='',_session_id='a')
  with host.scoped_runtime_main({'model':'outer'}):
   with self.assertRaises(ValueError):
    with compression_runtime(e):raise ValueError('test')
   self.assertEqual(host._RUNTIME_MAIN_CONTEXT.get()['model'],'outer')
  with self.assertRaises(RuntimeError):
   with compression_runtime(types.SimpleNamespace()):pass

if __name__=='__main__':unittest.main(verbosity=2)
