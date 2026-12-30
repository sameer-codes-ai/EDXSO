import os


def positive_int(name: str, default: int, *, maximum: int | None = None) -> int:
    value = int(os.getenv(name, str(default)))
    if value < 1 or (maximum is not None and value > maximum):
        raise ValueError(f"Invalid value for {name}")
    return value


GENERATION_COST = positive_int("GENERATION_COST", 10)
GENERATION_SECONDS = positive_int("GENERATION_SECONDS", 30, maximum=90)
MAX_ATTEMPTS = 3
RUNNING_LEASE_SECONDS = 150
QUEUE_LEASE_SECONDS = 300
MAX_JOB_AGE_SECONDS = 1800
