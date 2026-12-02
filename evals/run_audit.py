"""Replay labeled cases against an arbitrary checkout of the production audit CLI."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICTS = ('PASS', 'FAIL', 'REVIEW')


def run_split(checkout, split):
    dataset = (HERE / f'audit-{split}.json').read_bytes()
    cases = json.loads(dataset)
    ids = [case['id'] for case in cases]
    if not ids or len(set(ids)) != len(ids) or {c['expected'] for c in cases} != set(VERDICTS):
        raise ValueError(f'Incomplete or duplicated case set: {split}')
    results = []
    for case in cases:
        command = [sys.executable, str(checkout / 'tools/report_audit.py'), 'verdict',
                   '--results', json.dumps(case['rows'], ensure_ascii=False), '--output-json']
        actual, exit_code, diagnostic = 'ERROR', None, ''
        try:
            proc = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=15)
            exit_code = proc.returncode
            # The public CLI prints a human report followed by a JSON object, also on rejection.
            summary = json.loads(proc.stdout[proc.stdout.rindex('\n{') + 1:])
            actual = summary['verdict']
        except UnicodeError as exc:
            diagnostic = type(exc).__name__
        except (ValueError, KeyError, TypeError):
            diagnostic = (proc.stderr or proc.stdout).strip().splitlines()[-1:]
        except (OSError, subprocess.TimeoutExpired) as exc:
            diagnostic = type(exc).__name__
        expected = case['expected']
        ok = actual == expected and exit_code == (0 if expected == 'PASS' else 1)
        result = dict(id=case['id'], expected=expected, actual=actual, exit=exit_code, ok=ok)
        if actual == 'ERROR':
            result['diagnostic'] = diagnostic
        results.append(result)
    return dict(split=split, dataset_sha256=hashlib.sha256(dataset).hexdigest(),
                tool_sha256=hashlib.sha256((checkout/'tools/report_audit.py').read_bytes()).hexdigest(),
                correct=sum(r['ok'] for r in results), total=len(results),
                false_release=sum(r['actual']=='PASS' and r['expected']!='PASS' for r in results),
                errors=sum(r['actual']=='ERROR' for r in results), cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, default=HERE.parent)
    parser.add_argument('--split', choices=('dev', 'validation'), required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = run_split(args.checkout.resolve(), args.split)
    print(f"{args.split}: {report['correct']}/{report['total']} correct, "
          f"{report['false_release']} false releases, {report['errors']} errors")
    for row in report['cases']:
        if not row['ok']:
            print(f"  {row['id']}: expected {row['expected']}, got {row['actual']} (exit {row['exit']})")
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return int(report['correct'] != report['total'])


if __name__ == '__main__':
    sys.exit(main())
