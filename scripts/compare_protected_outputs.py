"""Fixed fixture output capture; no live LLM, no learner database."""
import ast, dataclasses, enum, json, os, pathlib, sys
from unittest.mock import patch, Mock
from types import ModuleType
os.environ["USE_LLM_FALLBACK"]="true"
sys.path.insert(0,str(pathlib.Path.cwd()))
from src.tutor.step_grader import grade_steps
from src.tutor.math_grader import grade
from src.tutor.diagnosis import diagnose
def cases(path):
    tree=ast.parse(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    return ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="CASES" for t in n.targets)))
def encode(o):
    if dataclasses.is_dataclass(o): return dataclasses.asdict(o)
    if isinstance(o,enum.Enum): return o.value
    raise TypeError(type(o).__name__)
def save(name,rows):
    pathlib.Path(sys.argv[1],name+".json").write_text(json.dumps(rows,default=encode,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2),encoding="utf-8")
mark=[]
for i,(name,qid,working,*rest) in enumerate(cases("tests/test_step_grader.py")):
    mark.append(dict(id=i,name=name,question_id=qid,working=working,output=grade_steps(qid,working)))
mark.append(dict(id=len(mark),question_id="2023_P1_Q1.1.1",output=grade_steps("2023_P1_Q1.1.1",["x = (-1 +/- sqrt(49))/2","x = (-1 +/- 7)/2","x = 3 or x = -4"])))
save("marking",mark)
save("answer_matching",[dict(id=i,learner=a,expected=b,output=grade(a,b)) for i,(a,b) in enumerate(cases("scripts/test_grader_all.py"))])
diag=[]
# Mock fallback to abstain deterministically, including explicit call count.
stub = ModuleType("src.tutor.llm_diagnoser")
stub.diagnose_unknown = Mock(return_value=None)
llm = stub.diagnose_unknown
with patch.dict(sys.modules, {"src.tutor.llm_diagnoser": stub}):
    for i,(skill,response,expected,want) in enumerate(cases("tests/test_diagnosis_v1_2.py")):
        before=llm.call_count
        result=diagnose(skill,response,expected)
        diag.append(dict(id=i,skill=skill,response=response,expected=expected,output=result,llm_calls=llm.call_count-before))
    # Existing question-specific evidence fixtures, captured by wrapping the helper.
    import runpy
    ns=runpy.run_path("tests/test_2025_diagnostic_evidence.py")
    def capture(*args,**kwargs):
        before=llm.call_count
        result=diagnose(args[1],args[2],args[3],args[5] if len(args)>5 else "",question_id=args[0],learner_lines=args[4])
        diag.append(dict(id=len(diag),inputs=args,output=result,llm_calls=llm.call_count-before))
        return result
    for name in ("test_supported_geometric_as_arithmetic_error_requires_explicit_working","test_infinite_series_error_patterns_and_correct_solution","test_term_difference_error_is_not_confused_with_valid_method","test_sigma_endpoint_error_and_equivalent_inclusive_count","test_valid_alternative_2025_answers_are_not_diagnosed"):
        fn=ns[name]; fn.__globals__["_diagnose"]=capture; fn()
save("diagnosis",diag)
assert llm.call_count > 0, "LLM mock was never invoked"
