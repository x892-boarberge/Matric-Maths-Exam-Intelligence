"""Isolated founder rehearsal: historical papers, native marking and optional AI."""
import argparse
import os
import logging
from pathlib import Path
import sys
import webbrowser

try:
    from .founder_credentials import freeai_token, hidden_token, reserved_production_token, CredentialStoreError
except ImportError:  # Direct script invocation on Windows and other platforms.
    from founder_credentials import freeai_token, hidden_token, reserved_production_token, CredentialStoreError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm", action="store_true", help="Synthetic inputs only")
    parser.add_argument("--verify-llm", action="store_true", help="Run ten fixed FreeAI synthetic quality probes before V7 starts")
    credentials = parser.add_mutually_exclusive_group()
    credentials.add_argument("--replace-keys", action="store_true", help="Replace saved founder FreeAI keys for the requested roles")
    credentials.add_argument("--no-save-keys", action="store_true", help="Do not read or save any credentials; hidden process-only prompts")
    parser.add_argument("--use-production-key", action="store_true", help="Explicitly test the reserved FreeAI Production key on synthetic founder V7 inputs only")
    parser.add_argument("--research-llm", action="store_true", help="Separate synthetic research provider")
    parser.add_argument("--premium", action="store_true", help="Use OpenAI for coaching (billed)")
    parser.add_argument("--provider", choices=("freeai", "deepseek"), default="freeai")
    parser.add_argument("--accept-billed-provider", action="store_true")
    parser.add_argument("--v7", action="store_true", help="Approved MethodMarker V7 application")
    parser.add_argument("--review-candidates", action="store_true", help="Isolated synthetic founder review of the audited Paper 2 and corrected Q3.3 candidates; not release authorization")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.use_production_key and (not args.v7 or not args.llm or args.premium or args.provider!="freeai" or args.replace_keys or args.no_save_keys or not args.research_llm):
        parser.error("--use-production-key requires --v7 --llm --research-llm with FreeAI and saved credentials; not for public deployment")
    if (args.replace_keys or args.no_save_keys) and not args.llm:
        parser.error("credential options require --llm")
    if args.verify_llm and (not args.llm or not args.v7 or args.premium or args.provider!="freeai"):
        parser.error("--verify-llm requires --v7 --llm with FreeAI")
    if args.review_candidates and not args.v7:
        parser.error("--review-candidates requires --v7")
    if args.port is None:
        args.port = 8779 if args.v7 else 8765
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    if (args.premium or args.research_llm or args.provider != "freeai") and not args.llm:
        parser.error("provider options require --llm")
    if (args.premium or args.provider == "deepseek") and not args.accept_billed_provider:
        parser.error("billed provider requires explicit --accept-billed-provider")
    if args.llm and os.environ.get("MATRICMATH_LLM_OFF", "").strip().lower() in {"1", "true", "yes"}:
        parser.error("LLM hard-off already set; refusing to override")
    tier = "premium" if args.premium else "free"
    provider = "openai" if args.premium else args.provider
    # A fresh, process-only configuration, not inherited model/URL/secret overrides.
    for name in list(os.environ):
        if name.startswith("MATRICMATH_LLM_"):
            os.environ.pop(name)
    os.environ["MATRICMATH_LLM_OFF"] = "0" if args.llm else "1"
    os.environ["USE_LLM_FALLBACK"] = "true" if args.llm else "false"
    if args.llm:
        print("Use artificial learner inputs only. No names, school identifiers, or actual learner histories.")
        # Transport emits only route metadata, never the key, prompt or response.
        route_logger=logging.getLogger("methodmarker.llm")
        if not route_logger.handlers:
            handler=logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            route_logger.addHandler(handler)
        route_logger.setLevel(logging.INFO)
        try:
            key = (reserved_production_token() if args.use_production_key else
                   freeai_token("development", no_save=args.no_save_keys, replace=args.replace_keys)
                   if provider == "freeai" else hidden_token(f"{provider} API token (hidden, this process only): "))
        except CredentialStoreError as exc:
            parser.error(str(exc))
        prefix = "MATRICMATH_LLM_" + tier.upper() + "_"
        os.environ.update({prefix+"PROVIDER": provider, prefix+"KEY": key,
                           prefix+"MAX_CALLS": "50"})
        if provider == "freeai":
            os.environ[prefix+"ALLOW_CLASSROOM_MODEL_SUBSTITUTION"]="1"
        if provider == "deepseek":
            os.environ[prefix+"ALLOW_BILLED_PROVIDER"] = "1"
        if args.research_llm:
            try:
                research_key = freeai_token("research", no_save=args.no_save_keys, replace=args.replace_keys)
            except CredentialStoreError as exc:
                parser.error(str(exc))
            os.environ.update({"MATRICMATH_LLM_RESEARCH_PROVIDER": "freeai",
                               "MATRICMATH_LLM_RESEARCH_KEY": research_key,
                               "MATRICMATH_LLM_RESEARCH_MAX_CALLS": "20"})
    if args.verify_llm:
        from verify_founder_llm import evaluate,write_report
        # Synthetic preflight only: if no research provider was requested,
        # borrow this token for the single fixed research probe, then remove it.
        temporary = not args.research_llm
        research_prefix="MATRICMATH_LLM_RESEARCH_"
        if temporary:
            os.environ.update({research_prefix+"PROVIDER":"freeai",research_prefix+"KEY":key,
                               research_prefix+"MAX_CALLS":"1"})
        print("Starting ten synthetic LLM quality probes; the classroom opens afterward.",flush=True)
        try:
            report=evaluate()
            write_report(report,ROOT/"results/founder-live-llm.json",
                         [key,os.getenv(research_prefix+"KEY")])
            if report["necessary_checks_passed"]!=report["total"]:
                print("Live quality probes did not all pass. Native assessment is still available.")
        finally:
            if temporary:
                for name in ("PROVIDER","KEY","MAX_CALLS"):
                    os.environ.pop(research_prefix+name,None)
    from tutor.schema_migrations import create_fresh_database
    from tutor.drill_server import create_server
    mode = "offline" if not args.llm else tier + "_" + provider
    if args.use_production_key:
        mode="production_key_rehearsal_"+mode
    if args.review_candidates:
        print("Founder-only synthetic candidate review. No production authorization; separate database.")
        mode = "candidate_review_" + mode
    db = ROOT / "data/learner_store" / (("v7_founder_" if args.v7 else "founder_test_") + mode + ".db")
    if not db.exists():
        create_fresh_database(db)
    if args.v7:
        from tutor.v7_application import create_v7_server
        server = create_v7_server(port=args.port, store_path=db,
                                  operations_path=db.with_name("v7_operations_" + mode + ".db"),
                                  synthetic_llm=args.llm, provider_tier=tier, candidate_review=args.review_candidates)
    else:
        server = create_server(port=args.port, store_path=db, learner_id="founder-rehearsal",
                               synthetic_llm=args.llm, provider_tier=tier, founder_preview=True)
    url = f"http://127.0.0.1:{server.server_port}/" + ("" if args.v7 else "founder")
    print(f"Founder workspace: {url}\nIsolated test database: {db}", flush=True)
    try:
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.tutor_store.close()


if __name__ == "__main__":
    main()
