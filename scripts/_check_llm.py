"""Check server configuration without printing any key or key prefix."""
from src.tutor import llm_config

for tier in ("free","premium","research"):
    with llm_config.provider_scope(tier):
        print(f"{tier}: configured={llm_config.is_enabled('research' if tier=='research' else 'conversation')}; "
              f"credential_present={bool(llm_config.get_key())}; hard_off={llm_config.is_forced_off()}")
