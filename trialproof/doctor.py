import os
from decimal import Decimal

from .verify import Budget, Pricing


def configured_budget():
    def setting(key):
        if not os.environ.get(key):
            raise ValueError(f"Missing {key}")
        return os.environ[key]

    pricing = Pricing(
        setting("MODEL_REVISION"),
        setting("PRICE_SOURCE"),
        setting("PRICE_DATE"),
        *(Decimal(setting(k + "_PER_MILLION")) for k in ("INPUT", "CACHED", "OUTPUT")),
    )
    return Budget(Decimal(setting("MAX_USD")), pricing)


def check_local():
    import json
    from pathlib import Path

    from .eval.official import source
    from .local import budget
    from .models import ALIAS, SERVER
    config=json.loads(Path("configs/local.json").read_text())
    if config["model"]!=ALIAS or config["server"]!=SERVER:
        raise ValueError("wrong local model revision")
    prices=Pricing(config["model"],config["source"], config["pricing_date"],
                   *(Decimal(config["per_million_usd"][k]) for k in ("inputs","cached","outputs")))
    if (prices.price(100,50,20)!=0 or Decimal(config["MAX_USD"])!=0 or budget().remaining!=0):
        raise ValueError("only zero-cost loopback inference configured")
    source(1)
    source(2)
    print("Verified local pricing, zero API cap and official evaluators")


if __name__=="__main__":
    check_local()
