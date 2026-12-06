import json
import math
import os


def roas_threshold():
    raw = os.getenv('ROAS_MINIMO', '')
    if not raw:
        return None
    value = float(raw)
    if not math.isfinite(value) or value <= 0:
        raise ValueError('ROAS_MINIMO debe ser un número positivo')
    return value


def kpi_targets():
    targets = json.loads(os.getenv('KPI_TARGETS_JSON') or '{}')
    if not isinstance(targets, dict) or any(
        not isinstance(value, str) or not 1 <= len(value.strip()) <= 120 for value in targets.values()
    ):
        raise ValueError('KPI_TARGETS_JSON debe ser un objeto con metas en texto')
    return targets
