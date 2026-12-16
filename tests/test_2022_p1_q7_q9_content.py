from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TUTOR = ROOT / 'data/processed/tutor'
EXAM_SHA = '4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC'
MEMO_SHA = 'CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A'
DIAG_SHA = '1236F2BE498F82CB0FD1D2DD8056191EAF343CA20CB8071C6684690C7940E296'


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def test_2022_p1_q7_q9_source_coverage_marks_and_formative_status():
    expected = {
        'Q7': ({'7.1', '7.2', '7.3'}, 12, [7], [15]),
        'Q8': ({'8.1', '8.2.1', '8.2.2', '8.3.1', '8.3.2'}, 17, [8], [18, 19]),
        'Q9': ({'9.1'}, 8, [9], [20]),
    }
    for q, (parts, total, exam_pages, memo_pages) in expected.items():
        template = load(TUTOR / 'question_templates' / f'template_2022_P1_{q}.json')
        playbook = load(TUTOR / 'playbooks' / f'2022_P1_{q}.json')
        tparts = {item['n']: item for item in template['subquestions']}
        pparts = playbook['subquestions']
        assert set(tparts) == parts
        assert set(pparts) == parts
        assert sum(item['marks'] for item in tparts.values()) == total
        assert sum(tparts[n]['marks'] for n in parts) == sum(len(pparts[n]['memo_marks']) for n in parts)
        assert template['content_state'] == 'draft_formative_only'
        assert template['source']['content_status'] == 'draft_formative_only'
        assert playbook['content_state'] == 'draft_formative_only'
        assert playbook['independent_review_status'] == 'pending'
        for source in (template['source'], playbook['source']):
            assert source['exam_sha256'] == EXAM_SHA
            assert source['memo_sha256'] == MEMO_SHA
        assert template['source']['exam_pages'] == exam_pages
        assert template['source']['memo_pages'] == memo_pages
        assert playbook['source']['exam_pages'] == exam_pages
        assert playbook['source']['memo_pages'] == memo_pages
        assert 'memo-step CSV was not consulted' in playbook['marking_source_note']
        for n, part in pparts.items():
            assert part['question_id'] == f'2022_P1_Q{q[1:]}.{n.split(".", 1)[1]}'
            assert part['expected'] and part['demonstration'] and part['memo_marks']
            assert part['teaching_objective_ids'] == tparts[n]['teaching_objective_ids']
            assert part['skill_id'] == tparts[n]['skill_id']


def test_2022_p1_q7_q9_objectives_are_source_linked_and_bounded():
    for q in ('Q7', 'Q8', 'Q9'):
        template = load(TUTOR / 'question_templates' / f'template_2022_P1_{q}.json')
        playbook = load(TUTOR / 'playbooks' / f'2022_P1_{q}.json')['subquestions']
        tparts = {item['n']: item for item in template['subquestions']}
        for n, part in playbook.items():
            assert part['common_observable_errors'] is not None
            assert part['diagnosis']['missing_work'] == 'unclassified'
            for objective_id in part['teaching_objective_ids']:
                objective = load(TUTOR / 'teaching_objectives' / f'{objective_id}.json')
                assert objective['objective_id'] == objective_id
                assert objective['question_id'] == part['question_id']
                assert objective['skill_id'] == tparts[n]['skill_id']
                assert objective['source']['exam_sha256'] == EXAM_SHA
                assert objective['source']['memo_sha256'] == MEMO_SHA
                assert objective['source']['exam_file'] == 'data/raw/exams/2022_nov_p1_exam_maths.pdf'
                assert objective['source']['memo_file'] == 'data/raw/memos/2022_nov_p1_memo_maths.pdf'
                expected_exam_page = {'Q7': 7, 'Q8': 8, 'Q9': 9}[q]
                expected_memo_page = 15 if q == 'Q7' else (18 if n in {'8.1', '8.2.1'} else (19 if q == 'Q8' else 20))
                assert objective['source']['exam_page'] == expected_exam_page
                assert objective['source']['memo_page'] == expected_memo_page
                assert objective['source']['diagnostic_sha256'] == DIAG_SHA
                assert objective['lesson']['probe']['expected']
                assert objective['diagnostic_policy']['missing_work'] == 'unclassified'
                if objective['trigger_misconception']:
                    assert objective['diagnostic_policy']['population_evidence']


def test_2022_p1_q8_marks_and_graphical_answers_match_memo():
    template = load(TUTOR / 'question_templates' / 'template_2022_P1_Q8.json')
    playbook = load(TUTOR / 'playbooks' / '2022_P1_Q8.json')['subquestions']
    marks = {item['n']: item['marks'] for item in template['subquestions']}
    assert marks == {'8.1': 6, '8.2.1': 3, '8.2.2': 5, '8.3.1': 1, '8.3.2': 2}
    assert playbook['8.1']['expected'] == 'm=-3, n=2, k=1'
    assert len(playbook['8.1']['memo_marks']) == 6
    assert len(playbook['8.1']['official_memo_alternative_routes'][0]['memo_marks']) == 6
    assert playbook['8.2.1']['expected'] == 'Turning points at (-1/3,49/27) and (1,3)'
    assert 'x=2 is the only real root' in playbook['8.2.2']['demonstration']
    assert playbook['8.3.1']['expected'] == 'a=1/3'
    assert playbook['8.3.2']['expected'] == 'b<4/3'


def test_2022_p1_q9_has_one_exam_item_and_preserves_memo_alternative_route():
    template = load(TUTOR / 'question_templates' / 'template_2022_P1_Q9.json')
    playbook = load(TUTOR / 'playbooks' / '2022_P1_Q9.json')
    assert [item['n'] for item in template['subquestions']] == ['9.1']
    q91 = playbook['subquestions']['9.1']
    assert q91['expected'] == 'Minimum distance = 2*sqrt(17), approximately 8.25'
    assert len(q91['memo_marks']) == 8
    alt = q91['official_memo_alternative_routes'][0]
    assert len(alt['memo_marks']) == 8
    assert 'not a separate exam item' in alt['route']
    assert 'discriminant is -96' in q91['demonstration']
    assert 'discriminant is -24' in q91['demonstration']
    assert '9.2' in playbook['marking_source_note']


def test_2022_p1_q7_q9_source_hashes_match_the_read_only_originals():
    exam = ROOT / 'data/raw/exams/2022_nov_p1_exam_maths.pdf'
    memo = ROOT / 'data/raw/memos/2022_nov_p1_memo_maths.pdf'
    diagnostic = ROOT / 'data/raw/diagnostic_reports/2022_maths_diagnostic_part1.pdf'
    assert hashlib.sha256(exam.read_bytes()).hexdigest().upper() == EXAM_SHA
    assert hashlib.sha256(memo.read_bytes()).hexdigest().upper() == MEMO_SHA
    assert hashlib.sha256(diagnostic.read_bytes()).hexdigest().upper() == DIAG_SHA
