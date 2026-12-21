"""Local founder-only synthetic preview; keys are never stored or echoed."""
import argparse
import getpass
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("keyboard","cli","research"),default="keyboard")
    parser.add_argument("--provider",choices=("freeai","deepseek","openai"),default="freeai")
    parser.add_argument("--accept-synthetic-only",action="store_true",required=True,
                        help="Only synthetic inputs, no actual learner data.")
    parser.add_argument("--accept-billed-provider",action="store_true")
    args=parser.parse_args()
    if args.provider=="deepseek" and not args.accept_billed_provider:
        parser.error("DeepSeek is billed; explicitly approve the cost.")
    if os.environ.get("MATRICMATH_LLM_OFF","").strip().lower() in {"1","true","yes"}:
        parser.error("LLM hard-off is set; not overriding it.")
    tier="RESEARCH" if args.mode=="research" else "FREE"
    if tier=="FREE" and args.provider=="openai":
        parser.error("OpenAI is reserved for isolated premium configuration")
    key=getpass.getpass("API token (hidden; session only): ")
    if not key.strip(): parser.error("a provider token is required")
    changes={"MATRICMATH_LLM_"+tier+"_PROVIDER":args.provider,
             "MATRICMATH_LLM_"+tier+"_KEY":key}
    if args.mode!="research":
        changes["USE_LLM_FALLBACK"]="true"
    if args.provider=="deepseek" and args.mode!="research":
        changes["MATRICMATH_LLM_FREE_ALLOW_BILLED_PROVIDER"]="1"
    before={name:os.environ.get(name) for name in changes}
    try:
        os.environ.update(changes)
        from src.tutor import llm_config
        if args.mode=="keyboard":
            from src.tutor.drill_server import serve_forever
            serve_forever(synthetic_llm=True)
        elif args.mode=="cli":
            from scripts.cli_tutor import main as tutor_main
            with llm_config.input_scope("synthetic"):
                tutor_main()
        else:
            from src.tutor.research_llm import suggest_checks
            with llm_config.provider_scope("research"),llm_config.input_scope("synthetic"):
                result=suggest_checks(scenario="outcome_dependent_missing",evidence_classification="fragile",
                                      n_schools=20,n_observed=800,n_eligible=1000)
            print(result or "Research provider unavailable; native classification unchanged.")
    finally:
        for name,value in before.items():
            if value is None: os.environ.pop(name,None)
            else: os.environ[name]=value
        key=None

if __name__=="__main__":
    main()
