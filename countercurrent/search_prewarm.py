"""Build and store the default league pools used by hosted team search."""
from .durable_cache import open_experiment_cache
from .experiments import source_pool
from .rulesets import ruleset_preflight

PREWARM_RULESETS = (
    ("ordinary_great_1500_v1", "great-hypothesis"),
    ("ordinary_ultra_2500_v1", "ultra-hypothesis"),
    ("ordinary_master_uncapped_v1", "master-hypothesis"),
    ("ordinary_little_500_v1", "little-hypothesis"),
    ("mega_great_1500_v1", "great-mega-hypothesis"),
    ("mega_ultra_2500_v1", "ultra-mega-hypothesis"),
    ("mega_master_uncapped_v1", "master-mega-hypothesis"),
)


def prewarm_pools(catalog, data_dir):
    warmed = []
    with open_experiment_cache(data_dir) as cache:
        for ruleset_id, format_id in PREWARM_RULESETS:
            ruleset = ruleset_preflight({"format_id": format_id, "ruleset_id": ruleset_id}, catalog=catalog)
            source_pool(catalog, eligibility=ruleset["eligibility_mode"], ruleset=ruleset, cache=cache)
            warmed.append(ruleset_id)
    return {"warmed_rulesets": warmed}
