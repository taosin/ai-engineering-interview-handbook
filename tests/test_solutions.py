"""Keep every question readable locally and reject incomplete daily additions."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from solutions import validate_solutions, render_solutions


class SolutionsTests(unittest.TestCase):
    def setUp(self):
        self.questions = [{'id': 'Q001', 'question': '怎样安全重试？', 'roles': ['Agent 工程师'],
                           'question_type': 'design', 'source_ids': ['S01'],
                           'source_locators': {'S01': '第 1 题'},
                           'follow_ups': [{'question': '结果未知怎么办？', 'source_id': 'S01', 'locator': '追问'}]}]
        self.solutions = [{'question_id': 'Q001', 'title': '怎样安全重试？', 'updated': '2026-12-08',
                           'assumptions': '假定接收方支持幂等键。',
                           'analysis': ['区分超时与失败。', '先确认副作用边界。'],
                           'answer': '持久化业务操作键，再查询或幂等重试；未知结果进入对账。',
                           'pitfalls': ['不要把超时当成未执行。', '不要为重试重新生成操作键。'],
                           'follow_up_answers': [{'question': '结果未知怎么办？', 'answer': '查询接收方记录，仍无法确认时转人工对账。'}],
                           'references': [{'title': '幂等契约', 'url': 'https://example.com/idempotency'}]}]

    def validate(self):
        validate_solutions(self.solutions, self.questions, '2026-12-08')

    def test_valid_complete_collection(self):
        self.validate()

    def test_new_question_requires_local_answer(self):
        self.questions.append(dict(self.questions[0], id='Q002'))
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.validate()

    def test_duplicate_and_unknown_answers_rejected(self):
        self.solutions.append(copy.deepcopy(self.solutions[0]))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.validate()
        self.solutions.pop()
        self.solutions[0]['question_id'] = 'Q999'
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.validate()

    def test_title_cannot_silently_drift(self):
        self.solutions[0]['title'] = '另一道题'
        with self.assertRaisesRegex(ValueError, 'title'):
            self.validate()

    def test_every_source_followup_requires_its_own_answer(self):
        self.solutions[0]['follow_up_answers'] = []
        with self.assertRaisesRegex(ValueError, 'follow-up'):
            self.validate()

    def test_empty_answer_and_redirect_placeholders_rejected(self):
        for text in ['', '   ', 'TODO', '待补充', '请登录查看答案']:
            with self.subTest(text=text):
                self.solutions[0]['answer'] = text
                with self.assertRaises(ValueError):
                    self.validate()

    def test_dates_and_reference_urls_are_validated(self):
        original = copy.deepcopy(self.solutions)
        for date in ['2026-02-30', '2026-12-09', '20261208']:
            self.solutions[0]['updated'] = date
            with self.assertRaises(ValueError):
                self.validate()
        self.solutions = original
        for url in ['http://example.com', 'https://', 'https://user:secret@example.com']:
            self.solutions[0]['references'][0]['url'] = url
            with self.assertRaises(ValueError):
                self.validate()

    def test_page_contains_problem_analysis_answers_and_local_provenance(self):
        sources = [{'id': 'S01', 'title': '公开面经', 'url': 'https://example.com/interview',
                    'date_label': '2026-12-01', 'verification': {'status': 'original', 'checked_on': '2026-12-08'}}]
        views = render_solutions(self.solutions, self.questions, sources, {'answers': []})
        page = '\n'.join(views['questions/by-id/Q001.md'])
        for text in ['怎样安全重试？', '题面', '分析', '参考答案', '未知结果进入对账',
                     '结果未知怎么办？', '人工对账', '../../SOURCES.md#s01', '归纳改写', '无需登录']:
            self.assertIn(text, page)


if __name__ == '__main__':
    unittest.main()
