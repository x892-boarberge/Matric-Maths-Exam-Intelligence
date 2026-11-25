import sys
sys.path.insert(0, '.')
from src.tutor.question_loader import load_year_questions
qs = load_year_questions("2024", paper="1")
if qs:
    # Find Q1.1.1
    for q in qs:
        if "1.1.1" in q.problem_id:
            print(f"Problem ID: {q.problem_id}")
            print(f"skill_id: {q.skill_id}")
            print(f"prompt: {q.prompt[:120]}")
            print(f"expected_answer: {q.expected_answer[:60]}")
            print(f"---")
            print(f"All attributes: {[a for a in dir(q) if not a.startswith('_')]}")
            break
