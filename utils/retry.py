import random, time
from functools import wraps

def retryable(is_retryable, max_retries=5, base_backoff_ms=300, max_backoff_ms=6000, jitter_ms=250):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            attempt = 0
            while True:
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    if attempt >= max_retries or not is_retryable(e):
                        raise
                    sleep_ms = min(max_backoff_ms, base_backoff_ms*(2**attempt)) + random.randint(0, jitter_ms)
                    time.sleep(sleep_ms/1000.0); attempt += 1
        return wrapped
    return deco
