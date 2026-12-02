"""Independent arithmetic, null/zero boundaries and editorial calibration."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'evals/paired'))
from agreement import agreement
from calibrate import replay
from run import HERE, grade_review, load_cases, numeric_match, read, unique_fields


class PairedResearch(unittest.TestCase):
    def test_recompute_case_labels(self):
        # Independent arithmetic for the reference and changed documents. Controls retain the reference result.
        values = {
            'financial-data': (16/2*7*10, 16/4*7*10), 'earnings-review': (76-60, 76),
            'investment-research': ((30/.1+50)/10, 30/.1/10), 'quality-screen': (14*(1-.25), 14),
            'portfolio-review': (20+30*.3-6, 20+30*.3+6), 'thesis-drift': (1, 2),
            'news-pulse': (None, 6), 'income-investment': ((80-10)/60, (80-40)/60),
            'industry-research': (28+72, 28+72+20),
            'private-company-research': (8-max(8*.25,2), 8-max(8*.25,2*2)),
            'management-deep-dive': (5/50*100, 6.5/50*100), 'investment-checklist': (3, None),
            'bottleneck-hunter': (min(90,110*.80,120), min(90,110*.9,120)),
            'era-alpha': (70-30-100/5-100*.1, 70*.8-30-100/5-100*.1),
            'earnings-team': (2,1), 'industry-funnel': (1,2), 'investment-research-lite': (10*1.03/(.08-.03), None),
            'investment-team': (100+20,80+20), 'deep-company-series': (120/12,0),
            'dyp-ask': (1,0), 'thesis-tracker': (0,2), 'wechat-article': ((100/50-1)*100,None),
        }
        for key, (f, c) in load_cases().items():
            v = values[f['skill']][c['role']=='change']
            with self.subTest(id=key):
                self.assertTrue(numeric_match(v, f['metric']['unit'], c['value'], f['metric']))

    def test_splits_by_family(self):
        dev, val = load_cases('dev'), load_cases('validation')
        self.assertEqual((len(dev),len(val)),(33,33))
        self.assertFalse({f['skill'] for f,c in dev.values()} & {f['skill'] for f,c in val.values()})

    def test_units_null_and_boundaries(self):
        m = {'unit':'亿元', 'absolute_tolerance':.01}
        for value,unit,expected,ok in [(None,'亿元',None,True),(0,'亿元',None,False),(None,'亿元',0,False),
                (60000,'万元',6,True),('6.01','亿元',6,True),('6.01001','亿元',6,False),
                (6,'美元',6,False),(True,'亿元',1,False),('NaN','亿元',1,False)]:
            self.assertEqual(numeric_match(value,unit,expected,m),ok)

    def test_calibration_replay(self):
        r = replay()
        self.assertEqual(r['confusion']['assessed'],
                         dict(correct_accept=8,correct_reject=6,false_accept=0,false_reject=0))
        self.assertEqual(r['confusion']['objective']['false_accept'],5)

    def test_untraceable_ratings(self):
        example = read(HERE/'calibration.json')[0]
        f,_ = load_cases()[example['case']]
        example['review']['checks']['E1']['quote'] = '正文中无此批注'
        with self.assertRaises(ValueError):
            grade_review(f['rubric'],example['answer'],example['review'])
        with self.assertRaises(ValueError):
            json.loads('{"value":10,"value":20}',object_pairs_hook=unique_fields)

    def test_agreement_undefined_if_marginals_constant(self):
        self.assertIsNone(agreement([(True,True),(True,True)])['kappa'])
        self.assertEqual(agreement([(True,True),(True,False),(False,False),(False,True)])['kappa'],0)
