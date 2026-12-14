import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from validate import load_data, validate_data

class PendingProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.questions, self.sources, self.catalog = copy.deepcopy(load_data())

    def test_pending_source_cannot_claim_company(self):
        next(s for s in self.sources if s['id'] == 'S76')['company'] = '京东'
        with self.assertRaisesRegex(ValueError, 'pending source cannot claim a company'):
            validate_data(self.questions, self.sources, self.catalog)

    def test_pending_question_must_be_visible(self):
        next(q for q in self.questions if q['id'] == 'Q193')['type'] = '面经问题归纳'
        with self.assertRaisesRegex(ValueError, 'pending provenance must be visible'):
            validate_data(self.questions, self.sources, self.catalog)

    def test_pending_followup_must_be_visible(self):
        q = next(q for q in self.questions if q['id'] == 'Q027')
        next(f for f in q['follow_ups'] if f['source_id'] == 'S76')['origin'] = '来源支持的追问变体'
        with self.assertRaisesRegex(ValueError, 'pending follow-up must be visible'):
            validate_data(self.questions, self.sources, self.catalog)
