"""Local opt-in timing policy for LCM summary calls; no Hermes core-file changes."""
import contextlib

def enabled():
    from hermes_cli.config import load_config_readonly
    config = load_config_readonly() or {}
    return (config.get('lcm') or {}).get('unlimited_summary_time') is True

def call_scope(call_kwargs):
    if not enabled():
        return None
    from agent import auxiliary_client as host
    import httpx
    # A Timeout object disables HTTP read/total deadlines and is intentionally not
    # interpreted as a numeric watchdog budget by the auxiliary client. Its
    # existing protected-cancellation polling and error handling stay in place.
    call_kwargs['timeout'] = httpx.Timeout(None)
    # Callable returning None overrides an inherited wall deadline; a literal
    # None is only passthrough in the host's public deadline context manager.
    return host.aux_stream_deadline(lambda: None)
