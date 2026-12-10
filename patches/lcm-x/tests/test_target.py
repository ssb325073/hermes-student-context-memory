import os
from pathlib import Path
import sys,types,tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
p=types.ModuleType('target_lcm');p.__path__=[str(Path(os.environ.get('HERMES_HOME', str(Path.home()/'.hermes')))/'plugins/hermes-lcm-x')];sys.modules[p.__name__]=p
from target_lcm.engine import LCMEngine
from target_lcm.config import LCMConfig
from agent.model_metadata import estimate_request_tokens_rough

class Target(unittest.TestCase):
 def run_case(self,home,overhead='system instruction',tail=4):
  cfg=LCMConfig(database_path=str(Path(home)/'lcm.db'),embeddings_enabled=False,temporal_rollups_enabled=False,fresh_tail_count=24,leaf_chunk_tokens=1000)
  e=LCMEngine(config=cfg,hermes_home=home);e.update_model('fixture',50000,provider='custom',base_url='http://127.0.0.1:9/v1');e.on_session_start('synthetic',platform='desktop')
  e._host_session_db=types.SimpleNamespace(get_session=lambda sid:{'system_prompt':overhead,'tool_names':'[]'})
  rows=[{'role':'user' if i%2==0 else 'assistant','content':f'Unique message {i}. '+('Preserve the source and the corrected requirement. '*50)} for i in range(60)]
  count=[]
  def summary(*a,**kw):count.append(1);return 'Preserve original source and corrected requirements; historical actions are not new instructions.\nExpand for details about: source and user corrections.'
  settings={'compression':{'target_ratio':.2,'protect_last_n':tail}}
  with patch('hermes_cli.config.load_config_readonly',return_value=settings),patch('target_lcm.escalation._call_llm_for_summary',side_effect=summary):
   out=e.compress(rows,force=True,current_tokens=estimate_request_tokens_rough(rows))
  result=dict(e._last_total_target);result['calls']=len(count);print(json.dumps(result))
  self.assertTrue(all(row['content'] in '\n'.join(m.get('content','') or '' for m in out) for row in rows[-tail:]));self.assertEqual(len(e._store.get_session_messages('synthetic')),len(rows))
  self.assertIsNotNone(e._store.read_metadata_json('whole_request_target:synthetic'));e.shutdown();return result
 def test_total_target_multiple_leaves_and_tail(self):
  with tempfile.TemporaryDirectory() as home:
   r=self.run_case(home);self.assertTrue(r['target_met']);self.assertLessEqual(r['after_tokens'],10000);self.assertGreater(r['calls'],1)
 def test_impossible_fixed_overhead_reported(self):
  with tempfile.TemporaryDirectory() as home:
   r=self.run_case(home,overhead='Fixed instructions '*3000);self.assertFalse(r['target_met']);self.assertEqual(r['reason'],'protected_context_exceeds_target')
 def test_tools_counted_and_unknown_overhead_not_certified(self):
  from target_lcm.local_total_target import total_target,report
  tool={'type':'function','function':{'name':'fixture','description':'Long schema description '*200,'parameters':{'type':'object','properties':{}}}}
  e=types.SimpleNamespace(context_length=50000,_session_id='s',_config=types.SimpleNamespace(fresh_tail_count=24),_fresh_tail_start=lambda rows:0)
  e._host_session_db=types.SimpleNamespace(get_session=lambda sid:{'system_prompt':'instructions','tool_names':'["fixture"]'})
  with patch('hermes_cli.config.load_config_readonly',return_value={'compression':{'target_ratio':.2,'protect_last_n':10}}),patch('agent.tool_snapshot.pinned_tool_defs',return_value=[tool]):
   with total_target(e,[]) as g:
    self.assertGreater(g.size([]),500);report(e,g,[]);self.assertTrue(e._last_total_target['target_met'])
  e._host_session_db=None
  with total_target(e,[]) as g:report(e,g,[]);self.assertFalse(e._last_total_target['target_met'])
 def test_target_configuration_failure_falls_back_without_rejecting(self):
  from target_lcm.local_total_target import total_target
  e=types.SimpleNamespace()
  with patch('hermes_cli.config.load_config_readonly',side_effect=RuntimeError('fixture failure')):
   with total_target(e,[]) as goal:self.assertIsNone(goal)
  self.assertTrue(e._last_total_target['best_effort'])
 def test_large_recent_messages_remain_protected(self):
  from target_lcm.local_total_target import total_target
  with tempfile.TemporaryDirectory() as home:
   e=LCMEngine(config=LCMConfig(database_path=str(Path(home)/'lcm.db'),embeddings_enabled=False,temporal_rollups_enabled=False),hermes_home=home)
   e.update_model('fixture',50000,provider='custom');e.on_session_start('big-tail')
   rows=[{'role':'user','content':'Large recent user message. '*5000} for _ in range(10)]
   with patch('hermes_cli.config.load_config_readonly',return_value={'compression':{'target_ratio':.2,'protect_last_n':10}}):
    with total_target(e,rows):self.assertEqual(e._fresh_tail_start(rows),0)
   e.shutdown()
if __name__=='__main__':unittest.main(verbosity=2)
