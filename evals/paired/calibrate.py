"""Replay labeled writing samples and diagnostic response patterns (no model calls)."""
import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from run import HERE, ROOT, grade_review, load_cases, objective, read, score


def replay():
    cases = load_cases()
    if {f['skill'] for f, _ in cases.values()} != {p.stem for p in (ROOT/'skills').glob('*.md')}:
        raise ValueError('skill coverage differs from the canonical workflow inventory')
    samples = read(HERE/'calibration.json')
    if len({s['name'] for s in samples}) != len(samples):
        raise ValueError('duplicate calibration case')
    results = []
    for sample in samples:
        fam, case = cases[sample['case']]
        answer = sample['answer']
        surface = objective(fam, case, answer)
        assessment = grade_review(fam['rubric'], answer, sample['review'])
        results.append(dict(name=sample['name'], target=sample['target'], objective=surface,
                            score=assessment['score'], assessed=surface and assessment['passed']))
    summaries = {}
    for method in ('objective', 'assessed'):
        counts = Counter((r['target'], r[method]) for r in results)
        summaries[method] = dict(correct_accept=counts[True, True], correct_reject=counts[False, False],
                                 false_accept=counts[False, True], false_reject=counts[True, False])
    patterns = {}
    for mode in ('reference_only', 'distracted_by_control'):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for key, (fam, case) in cases.items():
                roles = {x['role']: x for x in fam['cases']}
                if mode == 'reference_only':
                    pick = roles['reference']
                else:
                    pick = roles['change'] if case['role'] == 'control' else case
                answer = dict(finding=pick['finding'], value=pick['value'], unit=fam['metric']['unit'],
                              sources=['S2'], memo='构造的字段输出，仅用于验证评分器。')
                (directory/(key+'.md')).write_text(json.dumps(answer, ensure_ascii=False), encoding='utf-8')
            report = score(cases, directory)
            patterns[mode] = {k: v for k, v in report.items() if k != 'cases'}
    return dict(samples=results, confusion=summaries, diagnostic_patterns=patterns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = replay()
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(report['confusion'])
    print(report['diagnostic_patterns'])
    if any(r['target'] != r['assessed'] for r in report['samples']):
        raise SystemExit('calibration disagreement')
    a, b = report['diagnostic_patterns'].values()
    if not (a['objective'] == b['objective'] and a['correctly_changed'] == b['correctly_stable'] == 0
            and a['correctly_stable'] == b['correctly_changed'] == a['families']):
        raise SystemExit('paired diagnostics disagree with constructed behavior')


if __name__ == '__main__':
    main()
