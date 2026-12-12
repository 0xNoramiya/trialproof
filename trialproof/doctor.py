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


if __name__ == "__main__":
    configured_budget()
    if not os.environ.get("MODEL_API_KEY"):
        raise SystemExit("MODEL_API_KEY is unset")
    print("Pricing fields and spending cap supplied. Confirm source before purchase.")
