"""Collect one UTF-8 answer per exported prompt using a caller-supplied stdin/stdout adapter."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--model', required=True, help='model and settings used by the adapter')
    parser.add_argument('--timeout', type=int, default=180, help='seconds per case')
    parser.add_argument('adapter', nargs=argparse.REMAINDER, help='-- executable [args...]')
    args = parser.parse_args()
    command = args.adapter[1:] if args.adapter[:1] == ['--'] else args.adapter
    if not command or args.timeout <= 0:
        parser.error('provide a model adapter and a positive timeout')
    packets = [json.loads(line) for line in args.input.read_text(encoding='utf-8').splitlines()]
    ids = [p['id'] for p in packets]
    if not ids or len(ids) != len(set(ids)) or not all(isinstance(i, str) and i.isascii() and i.isalnum() for i in ids):
        parser.error('expected unique alphanumeric case IDs')
    target = args.output_dir.resolve()
    target.mkdir(parents=True, exist_ok=False)
    manifest = {'model': args.model, 'timeout': args.timeout, 'cases': []}
    for p in packets:
        prompt = p['prompt'].encode('utf-8')
        start = time.monotonic()
        with tempfile.TemporaryDirectory() as cwd:
            try:
                proc = subprocess.run(command, cwd=cwd, input=prompt, capture_output=True, timeout=args.timeout)
                answer = proc.stdout
                success = proc.returncode == 0 and bool(answer.decode('utf-8').strip())
                error = None if success else f'empty answer or adapter exit {proc.returncode}'
            except (OSError, UnicodeDecodeError, subprocess.TimeoutExpired) as exc:
                success, error = False, type(exc).__name__
        row = dict(id=p['id'], prompt_sha256=digest(prompt), seconds=round(time.monotonic()-start, 3),
                   success=success)
        if success:
            (target/f"{p['id']}.md").write_bytes(answer)
            row['sha256'] = digest(answer)
        else:
            row['error'] = error
        print(f"{p['id']} {'OK' if success else error}", flush=True)
        manifest['cases'].append(row)
        (target/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return int(not all(row['success'] for row in manifest['cases']))


if __name__ == '__main__':
    sys.exit(main())
