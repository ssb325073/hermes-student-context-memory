"""Bind the compressing engine's runtime for foreground AND idle/manual routes.

Context-local, never a process-global model change. Explicit auxiliary/LCM
model overrides remain authoritative in Hermes' existing auxiliary router.
"""
from contextlib import contextmanager

@contextmanager
def compression_runtime(engine):
    from agent import auxiliary_client as host
    model = str(getattr(engine, 'model', '') or '')
    provider = str(getattr(engine, 'provider', '') or '')
    if not model or not provider:
        raise RuntimeError('LCM-X compression needs update_model with an explicit session model and provider; refusing the global default')
    session_id = str(getattr(engine, '_session_id', '') or '')
    current = host._RUNTIME_MAIN_CONTEXT.get() or {}
    same = (current.get('model') == model and current.get('provider') == provider
            and current.get('base_url', '') == (getattr(engine, 'base_url', '') or '')
            and current.get('session_id', '') == session_id)
    runtime = dict(current) if same else {}
    runtime.update(provider=provider, model=model, session_id=session_id,
                   base_url=getattr(engine, 'base_url', '') or '',
                   api_mode=getattr(engine, 'api_mode', '') or '')
    # Matching live context can contain a fresher credential after pool rotation.
    if not same or not current.get('api_key'):
        runtime['api_key'] = getattr(engine, 'api_key', '') or ''
    with host.scoped_runtime_main(runtime):
        yield
