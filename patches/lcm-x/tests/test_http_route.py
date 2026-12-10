"""Exercise installed LCM-X through real Hermes routing, using a local HTTP fixture."""
import os
from pathlib import Path
import importlib
import json
import re
import sys
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

class LCM(unittest.TestCase):
    def test_summary_follows_two_session_models_with_unlimited_timing(self):
        from agent import auxiliary_client as host
        from unittest.mock import patch
        package=types.ModuleType('session_route_lcm');package.__path__=[str(Path(os.environ.get('HERMES_HOME', str(Path.home()/'.hermes')))/'plugins/hermes-lcm-x')];sys.modules[package.__name__]=package
        e=importlib.import_module(package.__name__+'.escalation')
        runtime_scope=importlib.import_module(package.__name__+'.local_session_runtime').compression_runtime
        seen=[]
        class H(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));seen.append(body['model'])
                nonce=re.search(r'<lcm-summary nonce="([^"]+)"',body['messages'][0]['content']).group(1)
                summary=f'<lcm-summary nonce="{nonce}">\nThe user requested preservation of original files.\nExpand for details about: original files.\n</lcm-summary>'
                result={'id':'fixture','object':'chat.completion','created':0,'model':body['model'],'choices':[{'index':0,'message':{'role':'assistant','content':summary},'finish_reason':'stop'}],'usage':{'prompt_tokens':10,'completion_tokens':10,'total_tokens':20}}
                raw=json.dumps(result).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        server=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            route=host._get_auxiliary_task_config('compression');self.assertEqual(route['provider'],'main');self.assertFalse(route.get('model'))
            for model in ['session-local-a','session-local-b']:
                engine=types.SimpleNamespace(provider='custom',model=model,base_url=f'http://127.0.0.1:{server.server_port}/v1',api_key='fixture-only',api_mode='',_session_id=model)
                with host.scoped_runtime_main({'provider':'wrong-provider','model':'wrong-global','base_url':'http://127.0.0.1:1/v1'}):
                    with runtime_scope(engine), host.aux_stream_deadline(time.monotonic()-60):
                        text=e._call_llm_for_summary('Summarize.\n\nCONTENT:\nUser: preserve original files.',256)
                        self.assertIn('preservation of original files',text)
                        self.assertLess(host._current_aux_stream_deadline(),time.monotonic())
                    self.assertEqual(host._RUNTIME_MAIN_CONTEXT.get()['model'],'wrong-global')
            with runtime_scope(engine):
                text=e._call_llm_for_summary('Summarize.\n\nCONTENT:\nUser: preserve original files.',256,model='explicit-summary-model')
                self.assertIn('preservation of original files',text)
            self.assertEqual(seen,['session-local-a','session-local-b','explicit-summary-model'])
        finally:server.shutdown();server.server_close()

if __name__=='__main__':unittest.main()
