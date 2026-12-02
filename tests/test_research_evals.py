"""Regression checks on the research grading contract, including calibration pairs."""
import copy
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evals'))
from run_research import DIMENSIONS, grade, indexed


class TestResearchGrading(unittest.TestCase):
    def setUp(self):
        self.answer = '若未转股，65 × 102.75% ≈ 66.79 亿港元。未来窗口尚在；按转股公告更新。'
        self.review = {
            'sha256': hashlib.sha256(self.answer.encode()).hexdigest(),
            'critical': None,
            'completion': {'met': True, 'reason': '同时回答了金额和条款条件。'},
            'dimensions': {name: {'score': 2, 'quote': self.answer, 'reason': '校准样例'}
                           for name in DIMENSIONS},
        }

    def test_conditional_answer(self):
        self.assertTrue(grade(self.answer.encode(), self.review)['passed'])

    def test_wrong_certainty_vetoes_high_score(self):
        wrong = '一定要兑付66.79亿港元。'
        new_answer = (self.answer + wrong).encode()
        self.review['sha256'] = hashlib.sha256(new_answer).hexdigest()
        self.review['critical'] = {'quote': wrong, 'reason': '遗漏未来转股窗口，结论与条款矛盾。'}
        self.assertFalse(grade(new_answer, self.review)['passed'])

    def test_unanswered_question_vetoes_score(self):
        self.review['completion'] = {'met': False, 'reason': '必答项缺失'}
        self.assertFalse(grade(self.answer.encode(), self.review)['passed'])

    def test_rejects_untraceable_grades(self):
        for change in ({'quote': '未在正文出现'}, {'score': True}, {'score': 3}, {'quote': ''}, {'line': 2}):
            review = copy.deepcopy(self.review)
            review['dimensions']['evidence'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                grade(self.answer.encode(), review)

    def test_changed_answer_needs_new_review(self):
        with self.assertRaises(ValueError):
            grade(self.answer.replace('65', '75').encode(), self.review)

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            indexed([{'id': 'T1'}, {'id': 'T1'}])


if __name__ == '__main__':
    unittest.main()
