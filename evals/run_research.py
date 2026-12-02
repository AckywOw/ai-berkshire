"""Export closed-packet research tasks and verify evidence-backed human/model reviews."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIMENSIONS = ('evidence', 'quantity', 'reasoning', 'decision')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def indexed(rows):
    result = {r['id']: r for r in rows}
    if not result or len(result) != len(rows):
        raise ValueError('empty or duplicate IDs')
    return result


def grade(answer, review):
    if hashlib.sha256(answer).hexdigest() != review['sha256']:
        raise ValueError('answer changed; a fresh review is required')
    text = answer.decode('utf-8')
    fields = review['dimensions']
    if set(fields) != set(DIMENSIONS) or 'critical' not in review:
        raise ValueError('missing dimension or critical-error assessment')
    scores = []
    for name in DIMENSIONS:
        field = fields[name]
        score, quote = field['score'], field['quote']
        if type(score) is not int or score not in (0, 1, 2) or not field['reason'].strip():
            raise ValueError(f'invalid {name} score or rationale')
        if quote:
            if quote not in text:
                raise ValueError(f'{name} evidence missing from answer')
            if 'line' in field:
                line = field['line']
                if type(line) is not int or not 1 <= line <= len(text.splitlines()) or quote not in text.splitlines()[line-1]:
                    raise ValueError(f'{name} line reference is wrong')
        elif score != 0:
            raise ValueError(f'{name} positive score needs answer evidence')
        scores.append(score)
    critical = review['critical']
    if critical is not None and (not isinstance(critical, dict) or not critical.get('reason', '').strip()
                                 or not critical.get('quote') or critical['quote'] not in text):
        raise ValueError('critical error needs a reason and an exact quotation')
    completion = review['completion']
    if type(completion['met']) is not bool or not completion['reason'].strip():
        raise ValueError('assess the case-specific required answer')
    return dict(score=sum(scores), completed=completion['met'], critical=critical is not None,
                passed=completion['met'] and min(scores) >= 1 and sum(scores) >= 6 and critical is None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    export = sub.add_parser('export', help='write inputs only, one JSON object per line')
    export.add_argument('--checkout', type=Path, default=ROOT, help='workflow version under test')
    export.add_argument('--split', required=True, choices=('dev', 'validation', 'transfer'))
    export.add_argument('--output', type=Path, required=True)
    template = sub.add_parser('review-template', help='bind a blank review to each new answer')
    template.add_argument('--split', choices=('dev', 'validation', 'transfer'), required=True)
    template.add_argument('--answers-dir', type=Path, required=True)
    template.add_argument('--output', type=Path, required=True)
    score = sub.add_parser('score', help='validate evidence and aggregate a review')
    score.add_argument('--split', choices=('archive', 'dev', 'validation', 'transfer'), default='archive')
    score.add_argument('--reviews', type=Path, help='reviewer annotations; defaults to archived reviews')
    score.add_argument('--answers-dir', type=Path, help='new answers named ID.md; omit for archived reports')
    score.add_argument('--output', type=Path)
    args = parser.parse_args()
    tasks = indexed(read(HERE/'research/tasks.json'))
    if args.split == 'archive':
        tasks = {k: t for k, t in tasks.items() if t['split'] != 'transfer'}
    else:
        tasks = {k: t for k, t in tasks.items() if t['split'] == args.split}
    if not tasks:
        parser.error('no cases in this split')
    if args.command == 'export':
        records = []
        for task in tasks.values():
            skill = (args.checkout/'skills'/f"{task['skill']}.md").read_text(encoding='utf-8')
            prompt = ('请按以下工作流完成本题涉及的子任务。题面为封闭材料，限用材料卡，'
                      '注明截面与依据。材料不全时交代缺口。给出可复算结果及改变判断的条件。'
                      '本题可用离线计算，不联网，不读取其他材料。\n\n'
                      + skill + '\n\n公司／对象：' + task['company'] + '\n截止日：' + task['as_of']
                      + '\n题目：' + task['task'] + '\n材料：\n'
                      + '\n'.join(f'[{i}] {card}' for i, card in enumerate(task['packet'], 1)))
            records.append(json.dumps({'id': task['id'], 'prompt': prompt}, ensure_ascii=False))
        args.output.write_text('\n'.join(records)+'\n', encoding='utf-8')
        return
    if args.command == 'review-template':
        records = []
        for case_id in tasks:
            answer = (args.answers_dir/f'{case_id}.md').read_bytes()
            records.append({'id': case_id, 'sha256': hashlib.sha256(answer).hexdigest(),
                            'dimensions': {name: {'score': None, 'quote': '', 'reason': ''} for name in DIMENSIONS},
                            'critical': None, 'completion': {'met': None, 'reason': ''}})
        args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        return
    if args.reviews is None and args.split == 'transfer':
        parser.error('transfer cases need new answers and review annotations')
    reviews = indexed(read(args.reviews or HERE/'research/archive-reviews.json'))
    if args.reviews is None:
        reviews = {k: r for k, r in reviews.items() if k in tasks}
    if set(reviews) != set(tasks):
        parser.error('review IDs must exactly match the requested split')
    anchors = read(HERE/'research/anchors.json')
    outcomes = []
    for case_id, task in tasks.items():
        if not anchors[case_id]['required'] or set(anchors[case_id]['dimensions']) != set(DIMENSIONS):
            parser.error(f'{case_id}: missing anchors')
        r = reviews[case_id]
        path = args.answers_dir/f'{case_id}.md' if args.answers_dir else ROOT/r['answer']
        try:
            result = grade(path.read_bytes(), r)
        except (KeyError, TypeError, ValueError) as e:
            parser.error(f'{case_id}: {e}')
        outcomes.append(dict(id=case_id, split=task['split'], **result))
    counts = Counter(row['passed'] for row in outcomes)
    hard = sum(row['critical'] for row in outcomes)
    points = sum(row['score'] for row in outcomes)
    print(f"{counts[True]}/{len(outcomes)} passed; {hard} critical; {points}/{8*len(outcomes)} points")
    for row in outcomes:
        print(f"  {row['id']}: {row['score']}/8  " + ('PASS' if row['passed'] else 'BLOCK'))
    if args.output:
        payload = dict(passed=counts[True], total=len(outcomes), critical=hard, points=points, cases=outcomes)
        args.output.write_text(json.dumps(payload,indent=2)+'\n', encoding='utf-8')
    # A valid annotation of a failing historical answer is a successful grading run.
    # CI uses the audit classifier as the release gate, not the historical report pass rate.


if __name__ == '__main__':
    main()
