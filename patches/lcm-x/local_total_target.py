"""Whole-request target policy. Keeps all summarization and publication in LCM's DAG."""
import contextvars
import json
import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass
from .tokens import count_messages_tokens

_current=contextvars.ContextVar('lcm_whole_request_target',default=None)
log=logging.getLogger(__name__)

@dataclass
class Goal:
    engine: object
    ratio: float
    limit: int
    estimate: object
    protection: int
    known: bool
    before: int
    pass_budget: int
    def size(self, messages): return int(self.estimate(messages))

def current(engine):
    goal=_current.get()
    return goal if goal is not None and goal.engine is engine else None

def protected_count(engine):
    goal=current(engine)
    return goal.protection if goal else engine._config.fresh_tail_count

def _build_goal(engine,messages):
    from hermes_cli.config import load_config_readonly
    from agent.model_metadata import estimate_request_tokens_rough
    from agent.tool_snapshot import pinned_tool_defs
    config=load_config_readonly() or {}; options=config.get('compression') or {}
    ratio=float(options.get('target_ratio',.2));window=int(engine.context_length or 0)
    if not 0<ratio<1 or window<=0:raise ValueError('LCM total target requires a valid ratio and session context length')
    row=None;db=getattr(engine,'_host_session_db',None)
    if db is not None and callable(getattr(db,'get_session',None)):
        row=db.get_session(engine._session_id)
    known=isinstance(row,dict)
    prompt=(row or {}).get('system_prompt') or ''
    pin=(row or {}).get('tool_names')
    if isinstance(pin,str):
        try:pin=json.loads(pin) if pin else None
        except (TypeError,ValueError):pin=None;known=False
    tools=pinned_tool_defs(pin) if pin is not None else None
    # An unresolved pin must never be certified as zero tool overhead.
    if pin and not tools:known=False
    def estimate(rows):return estimate_request_tokens_rough(rows,system_prompt=prompt,tools=tools)
    protection=max(0,int(options.get('protect_last_n',engine._config.fresh_tail_count)))
    goal=Goal(engine,ratio,int(window*ratio),estimate,protection,known,estimate(messages),max(12,2*len(messages)+8))
    return goal

@contextmanager
def total_target(engine,messages):
    try:
        goal=_build_goal(engine,messages)
    except Exception as error:
        # Target tuning must never turn a usable compression path into a refusal.
        log.warning('Whole-request target unavailable; using normal LCM policy (%s)',type(error).__name__)
        engine._last_total_target={'target_met':False,'reason':'target_policy_unavailable','best_effort':True}
        goal=None
    token=_current.set(goal)
    try:yield goal
    finally:_current.reset(token)

def prepare(engine,state):
    goal=current(engine)
    if goal is None or state.force_overflow:return
    state.threshold_full_sweep_active=True
    # Reserve the whole protected suffix plus fixed instructions/tools. Leave
    # at least one token for a summary, even when the target is impossible.
    tail=state.working_messages[engine._fresh_tail_start(state.working_messages):]
    fixed=goal.size([]);tail_cost=max(0,goal.size(tail)-fixed)
    available=max(2000,goal.limit-fixed-tail_cost-512)
    # Condensation uses LCM token counts; convert the remaining host budget
    # conservatively using this invocation's observed estimator ratio.
    local=max(1,count_messages_tokens(state.working_messages))
    host=max(1,goal.size(state.working_messages)-fixed)
    state.sweep_target_tokens=max(2000,int(available*min(1,local/host)))

def reached(engine,state):
    goal=current(engine)
    if goal is None:return False
    # Assemble the actual summary + remaining raw tail, not a subtraction of
    # differently measured host/source tokens.
    assembled=engine._assemble_committed_compaction_context(state.working_messages,state.anchor_source_messages,state.recovery_assembly_cap)
    if goal.size(assembled)<=goal.limit:
        state.sweep_stop_reason='whole_request_target_reached'
        return True
    return False

def report(engine,goal,result):
    after=goal.size(result);fixed=goal.size([])
    tail=result[engine._fresh_tail_start(result):]
    floor=goal.size(tail)
    met=goal.known and after<=goal.limit
    reason=('target_reached' if met else 'overhead_unverified' if not goal.known else
            'protected_context_exceeds_target' if floor>goal.limit else 'remaining_context_or_summary_limit')
    data={'best_effort':True,'ratio':goal.ratio,'context_window':int(engine.context_length),'target_tokens':goal.limit,
          'before_tokens':goal.before,'after_tokens':after,'fixed_overhead_tokens':fixed,
          'protected_with_overhead_tokens':floor,'protected_message_count':len(tail),
          'overhead_verified':goal.known,'target_met':met,'reason':reason,
          'measurement':'Hermes request token estimate, not provider-billed usage',
          'scope':'engine result; canonical host publication is separate','recorded_at':time.time()}
    engine._last_total_target=data
    store=getattr(engine,'_store',None)
    if store is not None:
        try:store.write_metadata_json(['whole_request_target:'+engine._conversation_id],json.dumps(data))
        except Exception:log.warning('Could not persist whole-request target diagnostics',exc_info=True)
    log.info('LCM whole-request target: %s',json.dumps(data,sort_keys=True))


def pass_limit(engine, default):
    goal=current(engine)
    return goal.pass_budget if goal else default


def last_report(engine):
    result=getattr(engine,'_last_total_target',None)
    if result is not None:return result
    try:return engine._store.read_metadata_json('whole_request_target:'+engine._conversation_id)
    except Exception:return None
