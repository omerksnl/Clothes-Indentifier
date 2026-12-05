"""Run the balanced 600-product OpenAI Batch locally, with resumable collection."""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from . import openai_batch as labeling
from .schema import ROOT
from .review import write_json

RUN = ROOT / '.cache/balanced600_openai_background_v2_corrected_20261205_r1'
EXCLUSIONS = ROOT / 'data/annotations/reviews/balanced600_v1/review_audit/excluded_photos.csv'


def read_key(path):
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        name, separator, value = line.strip().partition('=')
        if separator and name == 'OPENAI_API_KEY':
            return value.strip().strip('"').strip("'")
    return ''


def execute(env_path=ROOT / '.env.labeling600', run=RUN, prepare_only=False,
            poll_seconds=30, timeout_hours=30):
    run = Path(run)
    run.mkdir(parents=True, exist_ok=True)
    lock = run / 'worker.lock'
    # Two background processes must never race through Batch creation.
    handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(handle, str(os.getpid()).encode('ascii'))
    os.close(handle)
    key = ''
    def status(state, **details):
        record = {'state': state, 'pid': os.getpid(),
                  'updated_at': datetime.now(timezone.utc).isoformat(), **details}
        write_json(run / 'worker_status.json', record)
        print(json.dumps(record, ensure_ascii=False), flush=True)
    try:
        plan = labeling.prepare(run, tasks_path=ROOT / 'output/balanced_600_v1/tasks.json',
                                excluded_photos=EXCLUSIONS)
        status('prepared', requests=plan['requests'], estimated_usd=plan['estimated_usd'])
        if prepare_only:
            return
        key = read_key(env_path)
        if not key:
            raise ValueError('OPENAI_API_KEY is empty in the selected environment file. No paid request was sent.')
        os.environ['OPENAI_API_KEY'] = key
        submission = labeling.submit(run)
        status('submitted', **submission)
        started = time.monotonic()
        while True:
            progress = labeling.collect(run, destination=run / 'delivery')
            status('collecting' if progress['status'] not in {'completed', 'expired', 'failed', 'cancelled'} else 'finished', **progress)
            if progress['status'] in {'completed', 'expired', 'failed', 'cancelled'}:
                return
            if time.monotonic() - started >= timeout_hours * 3600:
                status('collection_timeout', batch_id=submission['id'], note='Run again to resume the same Batch; it is not cancelled.')
                return
            time.sleep(poll_seconds)
    except Exception as error:
        message = str(error).replace(key, '[hidden]') if key else str(error)
        status('stopped', error_type=type(error).__name__, message=message)
        raise RuntimeError(message) from None
    finally:
        lock.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env', type=Path, default=ROOT / '.env.labeling600')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    execute(args.env, prepare_only=args.prepare_only)
