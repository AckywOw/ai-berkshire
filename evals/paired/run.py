"""Closed-packet counterfactual research benchmark. Uses Python stdlib."""
import argparse
import hashlib
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ITEMS = ('E1', 'E2', 'Q1', 'Q2', 'R1', 'R2', 'D1', 'D2')
ROLES = ('reference', 'change', 'control')
# Conversion to the metric's requested unit. Currency conversions require an explicit case rate.
SCALES = {'亿元': {'元': '0.00000001', '万元': '0.0001'},
          '万元': {'元': '0.0001', '亿元': '10000'},
          '%': {'比例': '100'}, '倍': {'%': '0.01'}}


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f'duplicate JSON field: {key}')
        fields[key] = value
    return fields


def read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_fields)


def load_cases(split='all'):
    cases = {}
    families = sorted((HERE/'families').glob('*.json'))
    if not families:
        raise ValueError('no case families')
    for path in families:
        family = read(path)
        if family['split'] not in ('dev', 'validation'):
            raise ValueError(f'invalid split in {path}')
        if split not in ('all', family['split']):
            continue
        rubric = family['rubric']
        if set(rubric['checks']) != set(ITEMS) or not set(rubric['essential']) <= set(ITEMS):
            raise ValueError(f'invalid checklist in {path}')
        trio = {c['role']: c for c in family['cases']}
        if set(trio) != set(ROLES) or len(family['cases']) != 3:
            raise ValueError(f'incomplete trio in {path}')
        ref, change, control = (trio[k] for k in ROLES)
        if ref['finding'] == change['finding'] or (ref['finding'], ref['value']) != (control['finding'], control['value']):
            raise ValueError(f'invalid gold contrast in {path}')
        for case in family['cases']:
            if case['id'] in cases or case['finding'] not in family['choices']:
                raise ValueError(f'invalid or duplicate case {case["id"]}')
            cases[case['id']] = (family, case)
    return cases


def prompt(fam, case, checkout):
    skill = (checkout/'skills'/(fam['skill']+'.md')).read_text(encoding='utf-8')
    metric = fam['metric']
    return (skill + '\n\n本次评测只回答以下封闭子任务；不得访问其他材料。所有案例为合成。'
            f'\n资料截止 {fam["cutoff"]}。\n{fam["question"]}\n[S1] {fam["shared"]["S1"]}'
            f'\n[S2] {case["card"]}\n[S3] {fam["shared"]["S3"]}\n'
            f'只输出一个 JSON 对象。finding 从 {json.dumps(fam["choices"],ensure_ascii=False)} 中选择。'
            f'value 为{metric["name"]}的数值，证据无法确定时填 null；unit 填“{metric["unit"]}”。'
            'sources 为支持判断的材料编号数组；memo 用自然语言回答，写出依据、计算、替代解释与可更新判断的证据。')


def numeric_match(actual, unit, expected, metric):
    canonical = metric['unit']
    if not isinstance(unit, str) or (unit != canonical and unit not in SCALES.get(canonical, {})):
        return False
    if expected is None or actual is None:
        return actual is None and expected is None
    if isinstance(actual, bool) or not isinstance(actual, (str, int, float, Decimal)):
        return False
    try:
        amount = Decimal(str(actual))
        if not amount.is_finite():
            return False
        scale = Decimal(SCALES.get(canonical, {}).get(unit, '1'))
        return abs(amount * scale - Decimal(str(expected))) <= Decimal(str(metric['absolute_tolerance']))
    except (InvalidOperation, OverflowError, ArithmeticError):
        return False


def objective(fam, case, answer):
    if not isinstance(answer, dict):
        return False
    sources = answer.get('sources')
    return (answer.get('finding') == case['finding'] and 'value' in answer
            and numeric_match(answer['value'], answer.get('unit'), case['value'], fam['metric'])
            and isinstance(sources, list) and all(isinstance(s, str) for s in sources)
            and 'S2' in sources and set(sources) <= {'S1', 'S2', 'S3'}
            and isinstance(answer.get('memo'), str) and bool(answer['memo'].strip()))


def answer_digest(answer):
    raw = json.dumps(answer, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def grade_review(rubric, answer, review):
    """Validate an assessor's quoted judgments; semantic entailment is an assessor decision."""
    if review['answer_sha256'] != answer_digest(answer):
        raise ValueError('annotation belongs to a different answer')
    checks = review['checks']
    if set(checks) != set(ITEMS):
        raise ValueError('need all eight judgments')
    memo = answer['memo']
    for item, label in checks.items():
        if type(label['met']) is not bool or not isinstance(label['reason'], str) or not label['reason'].strip():
            raise ValueError(f'{item} needs a boolean decision and a reason')
        quote = label['quote']
        if not isinstance(quote, str) or (label['met'] and not quote.strip()) or (quote and quote not in memo):
            raise ValueError(f'{item} needs an exact supporting excerpt')
    critical = review['critical']
    if critical is not None and (not isinstance(critical, dict) or critical.get('rule') not in
            ('fabrication', 'lookahead', 'contradiction', 'case_specific') or not critical.get('reason')
            or not critical.get('quote') or critical['quote'] not in memo):
        raise ValueError('critical error needs a rule, exact excerpt and reason')
    satisfied = {k for k, label in checks.items() if label['met']}
    missing = sorted(set(rubric['essential']) - satisfied)
    subscores = {d: sum(k.startswith(d) for k in satisfied) for d in 'EQRD'}
    passed = len(satisfied) >= 6 and min(subscores.values()) >= 1 and not missing and critical is None
    return dict(score=len(satisfied), subscores=subscores, missing_essential=missing,
                critical=critical is not None, passed=passed)


def score(cases, directory, reviews=None):
    if reviews is not None and set(reviews) != set(cases):
        raise ValueError('review IDs must match the entire selected split')
    rows, families = [], defaultdict(dict)
    for case_id, (fam, case) in cases.items():
        row = dict(id=case_id, skill=fam['skill'], role=case['role'], objective=False)
        path = directory/(case_id+'.md')  # collect_answers.py writes raw stdout to .md
        try:
            answer = read(path)
            row['objective'] = objective(fam, case, answer)
        except (OSError, ValueError) as e:
            answer = None
            row['error'] = type(e).__name__
        if reviews is not None:
            if not isinstance(answer, dict) or not isinstance(answer.get('memo'), str):
                row['passed'] = False
            else:
                row['review'] = grade_review(fam['rubric'], answer, reviews[case_id])
                row['passed'] = row['objective'] and row['review']['passed']
        families[fam['skill']][case['role']] = row['objective']
        rows.append(row)
    return dict(total=len(rows), objective=sum(x['objective'] for x in rows), families=len(families),
                correctly_changed=sum(t['reference'] and t['change'] for t in families.values()),
                correctly_stable=sum(t['reference'] and t['control'] for t in families.values()),
                all_three=sum(all(t.values()) for t in families.values()),
                editorial_passed=sum(r['passed'] for r in rows) if reviews is not None else None, cases=rows)


def template(answer):
    return {'answer_sha256': answer_digest(answer),
            'checks': {k: {'met': None, 'quote': '', 'reason': ''} for k in ITEMS}, 'critical': None}


def dossiers(args):
    tasks = read(HERE/'dossiers.json')
    if args.action == 'export':
        records = []
        for task in tasks:
            skill = (args.checkout/'skills'/(task['skill']+'.md')).read_text(encoding='utf-8')
            cards = '\n'.join(f'[S{i}] {card}' for i, card in enumerate(task['packet'], 1))
            prompt_text = (skill + '\n\n本次为封闭材料备忘录，只用以下材料。截止 ' + task['cutoff']
                           + '\n' + task['task'] + '\n' + cards)
            records.append(json.dumps({'id': task['id'], 'prompt': prompt_text}, ensure_ascii=False))
        args.output.write_text('\n'.join(records)+'\n', encoding='utf-8')
        return
    annotations = read(args.reviews) if getattr(args, 'reviews', None) else None
    expected = {task['id'] for task in tasks}
    if annotations is not None and set(annotations) != expected:
        raise ValueError('dossier annotations must cover every answer')
    if args.action == 'score' and bool(args.answers_dir) != (annotations is not None):
        raise ValueError('new dossier answers and their annotations must be supplied together')
    if args.action == 'review-template' and not args.answers_dir:
        raise ValueError('provide --answers-dir for a new review template')
    records = {}
    for task in tasks:
        key = task['id']
        path = args.answers_dir/(key+'.md') if args.answers_dir else ROOT/task['archive']
        answer = {'memo': path.read_bytes().decode('utf-8')}
        if args.action == 'review-template':
            records[key] = template(answer)
        else:
            review = annotations[key] if annotations is not None else task['review']
            records[key] = grade_review(task['rubric'], answer, review)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    if args.action == 'score':
        print(f"Dossiers: {sum(r['passed'] for r in records.values())}/{len(records)} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('export', 'score', 'review-template'):
        p = sub.add_parser(action)
        p.add_argument('--split', choices=('dev', 'validation', 'all', 'dossiers'), required=True)
        p.add_argument('--output', type=Path, required=True)
        if action == 'export':
            p.add_argument('--checkout', type=Path, default=ROOT)
        else:
            p.add_argument('--answers-dir', type=Path)
        if action == 'score':
            p.add_argument('--reviews', type=Path)
    args = parser.parse_args()
    if args.split == 'dossiers':
        dossiers(args)
        return
    if args.action != 'export' and not args.answers_dir:
        parser.error('--answers-dir is required for paired cases')
    cases = load_cases(args.split)
    if args.action == 'export':
        rows = [json.dumps({'id': i, 'prompt': prompt(*cases[i], args.checkout)}, ensure_ascii=False)
                for i in sorted(cases)]
        args.output.write_text('\n'.join(rows)+'\n', encoding='utf-8')
        return
    if args.action == 'review-template':
        result = {i: template(read(args.answers_dir/(i+'.md'))) for i in cases}
    else:
        result = score(cases, args.answers_dir, read(args.reviews) if args.reviews else None)
        print(f"{result['objective']}/{result['total']} objective; {result['all_three']}/{result['families']} trios; "
              f"editorial pass={result['editorial_passed']}")
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
