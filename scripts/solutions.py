"""Self-contained question pages; technical answers are independent editorial content."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def load_solutions(root):
    result = []
    for path in sorted((Path(root) / 'data/solutions').glob('*.json')):
        item = json.loads(path.read_text(encoding='utf-8'))
        if path.stem != item.get('question_id'):
            raise ValueError(f'Solutions: filename differs from question id: {path.name}')
        result.append(item)
    return result


def validate_solutions(solutions, questions, curated_through):
    def require(condition, message):
        if not condition:
            raise ValueError('Solutions: ' + message)

    def text(value):
        return (isinstance(value, str) and bool(value.strip())
                and value.strip() not in {'TODO', 'TBD', '待补充', '待完善', '请登录查看答案'})

    def texts(value, minimum=2):
        return isinstance(value, list) and len(value) >= minimum and all(text(x) for x in value)

    require(isinstance(solutions, list), 'expected list')
    required = {'question_id', 'title', 'updated', 'assumptions', 'analysis', 'answer',
                'pitfalls', 'follow_up_answers', 'references'}
    for item in solutions:
        require(isinstance(item, dict) and required <= item.keys(), 'missing fields')
        require(isinstance(item['question_id'], str) and re.fullmatch(r'Q\d{3,}', item['question_id']), 'invalid id')
    ids = [s['question_id'] for s in solutions]
    require(len(ids) == len(set(ids)), 'duplicate question answer')
    qmap = {q['id']: q for q in questions}
    require(set(ids) == set(qmap), f'coverage mismatch: missing={sorted(set(qmap)-set(ids))}, unknown={sorted(set(ids)-set(qmap))}')
    for item in solutions:
        qid = item['question_id']
        q = qmap[qid]
        require(item['title'] == q['question'], qid + ': title differs')
        date = item['updated']
        require(isinstance(date, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date), qid + ': invalid date')
        require(dt.date.fromisoformat(date) <= dt.date.fromisoformat(curated_through), qid + ': future date')
        for key in ('assumptions', 'answer'):
            require(text(item[key]), qid + ': empty or placeholder ' + key)
        for key in ('analysis', 'pitfalls'):
            require(texts(item[key]), qid + ': incomplete ' + key)
        followups = item['follow_up_answers']
        require(isinstance(followups, list) and all(isinstance(f, dict) and text(f.get('question')) and text(f.get('answer')) for f in followups), qid + ': incomplete follow-up')
        require([f['question'] for f in followups] == [f['question'] for f in q.get('follow_ups', [])], qid + ': follow-up coverage/order differs')
        refs = item['references']
        require(isinstance(refs, list) and bool(refs), qid + ': missing technical references')
        urls = []
        for ref in refs:
            require(isinstance(ref, dict) and text(ref.get('title')) and text(ref.get('url')), qid + ': invalid reference')
            if 'supports' in ref:
                require(text(ref['supports']), qid + ': empty reference scope')
            url = ref['url']
            parsed = urlsplit(url)
            require(parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username and not parsed.password and not re.search(r'\s', url), qid + ': invalid HTTPS reference')
            urls.append(url)
        require(len(urls) == len(set(urls)), qid + ': duplicate reference')


def render_solutions(solutions, questions, sources, deep_answers):
    smap = {s['id']: s for s in sources}
    qmap = {q['id']: q for q in questions}
    deep = {a['question_id']: a for a in deep_answers['answers']}
    views = {}
    for item in solutions:
        qid = item['question_id']
        q = qmap[qid]
        lines = [f"# {qid} · {q['question']}", '',
                 '[全部题目](../README.md) · [公司索引](../../indexes/by-company.md) · [学习路线](../../roadmap/README.md)', '',
                 '**阅读说明**：本页自带题面、分析与参考答案，无需登录外部网站。题面来自公开面经的归纳改写，'
                 '不是逐字原文或企业官方试题；分析与答案由本仓库原创整理，不代表面试官标准答案。', '',
                 '## 题面', '', q['question'], '',
                 '**适用岗位（编者建议）**：' + '、'.join(q['roles']), '',
                 '**条件与边界**：' + item['assumptions'], '']
        if q.get('type') == '出处待核实':
            lines[4] = '**出处待核实**：本页仅作研习参考，不能证明公司实际出题。保留题面和原创答案，无需登录外站。'
        if q.get('temporal_scope') == '边界补充':
            lines += [
                '**时间边界**：该题保留为历史边界补充，不能确认实际面试发生在当前半年窗口内。', '']
        lines += ['## 分析', '']
        lines += [f'{i}. {point}' for i, point in enumerate(item['analysis'], 1)]
        lines += ['', '## 参考答案', '', item['answer'], '', '## 易错点', '']
        lines += ['- ' + point for point in item['pitfalls']]
        if item['follow_up_answers']:
            lines += ['', '## 来源支持的追问与解答', '', ('各问法的出处状态分别标注；解答为编者撰写，不增加题目数量。' if any(f.get('origin') == '出处待核实的练习变体' for f in q['follow_ups']) else '以下问法有面经来源支持；解答为编者撰写，不增加题目数量。'), '']
            for index, (answer, evidence) in enumerate(zip(item['follow_up_answers'], q['follow_ups']), 1):
                sid = evidence['source_id']
                lines += [f"### {index}. {answer['question']}", '', answer['answer'], '',
                          f"问法依据：[{sid}](../../SOURCES.md#{sid.lower()}) — {evidence['locator']}", '']
        if qid in deep:
            lines += ['', '## 深入练习', '', f"[完整展开、反例、评议判据与练习](../../learning/answers/{deep[qid]['slug']}.md)", '']
        lines += ['', '## 题目来源与正文定位', '',
                  '来源用于核对出题背景；即使外站需要登录，也不影响阅读本页。原帖未披露或本仓库未核实的细节，不作为已知题目条件。', '']
        for sid in q['source_ids']:
            source = smap[sid]
            lines += [f"- [{sid} · {source['title']}](../../SOURCES.md#{sid.lower()})：{q['source_locators'][sid].rstrip('。')}。"
                      f" [原始链接]({source['url']})；日期口径：{source['date_label']}。"]
        lines += ['', '## 技术参考', '', '以下资料支持机制解释，阅读本页答案不依赖访问这些链接；它们不是公司出题证据。', '']
        lines += [f"- [{ref['title']}]({ref['url']})" + (f" — {ref['supports']}" if ref.get('supports') else '') for ref in item['references']]
        lines += ['', f"答案整理日期：{item['updated']}。开放题可有其他满足约束的方案；项目题中的示例不能代替个人真实经历。"]
        views[f'questions/by-id/{qid}.md'] = lines
    return views
