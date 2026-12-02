"""Compare two independent ratings of the same paired-case answers."""
import argparse
import json
from pathlib import Path

from run import ITEMS, load_cases, read, score


def agreement(pairs):
    n = len(pairs)
    same = sum(a == b for a, b in pairs)
    # Expected matches under the two empirical positive marginals; kappa undefined at chance=1.
    a_pos = sum(a for a, _ in pairs)
    b_pos = sum(b for _, b in pairs)
    chance_n = a_pos*b_pos + (n-a_pos)*(n-b_pos)
    denominator = n*n-chance_n
    return dict(n=n, agreed=same, agreement=same/n, kappa=(same*n-chance_n)/denominator if denominator else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--split', required=True, choices=('dev', 'validation', 'all'))
    p.add_argument('--answers-dir', required=True, type=Path)
    p.add_argument('--reviews', required=True, nargs=2, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    if args.reviews[0].resolve() == args.reviews[1].resolve():
        p.error('provide separately recorded ratings')
    cases = load_cases(args.split)
    first, second = [read(path) for path in args.reviews]
    a, b = [score(cases, args.answers_dir, r)['cases'] for r in (first, second)]
    if any('review' not in row for row in a+b):
        p.error('all answers must have traceable ratings')
    fields = {item: agreement([(first[i]['checks'][item]['met'], second[i]['checks'][item]['met'])
                               for i in cases]) for item in ITEMS}
    adjudicate = []
    for x, y in zip(a, b):
        i = x['id']
        diffs = [k for k in ITEMS if first[i]['checks'][k]['met'] != second[i]['checks'][k]['met']]
        if diffs or x['review']['critical'] != y['review']['critical'] or x['passed'] != y['passed']:
            adjudicate.append(dict(id=i, checks=diffs, critical=[x['review']['critical'], y['review']['critical']],
                                   decisions=[x['passed'], y['passed']]))
    result = dict(checks=fields, final=agreement([(x['passed'], y['passed']) for x, y in zip(a,b)]),
                  critical=agreement([(x['review']['critical'], y['review']['critical']) for x,y in zip(a,b)]),
                  disagreements=adjudicate)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
