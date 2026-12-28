"""Prospective power approximation using independently derived Welch parameters."""

import json
from math import sqrt

from scipy.stats import nct, t


def power(n, baseline, effect, rho, alpha):
    current = baseline - effect
    components = [
        max(0.025**2, p * (1 - p) * (1 + rho) / 2) / n for p in (baseline, current)
    ]
    variance = sum(components)
    degrees = variance**2 / sum(x**2 / (n - 1) for x in components)
    threshold = t.isf(alpha / 2, degrees)
    noncentrality = effect / sqrt(variance)
    return float(
        nct.sf(threshold, degrees, noncentrality)
        + nct.cdf(-threshold, degrees, noncentrality)
    )


def plan(baseline, effect, rho, hypotheses):
    screen_alpha = 0.05 / (20 * hypotheses)
    confirm_alpha = 0.05 / 2

    def stages(n):
        return (
            power(n, baseline, effect, rho, screen_alpha),
            power(n, baseline, effect, rho, confirm_alpha),
        )

    def needed(target, joint):
        for n in range(8, 1000):
            screen, confirmation = stages(n)
            if screen * (confirmation if joint else 1) >= target:
                return n
        raise ValueError("Power target outside search range")

    return dict(
        baseline=baseline,
        effect=effect,
        rho=rho,
        screen_hypotheses=hypotheses,
        screen_alpha=screen_alpha,
        confirmation_alpha=confirm_alpha,
        screen_blocks={str(target): needed(target, False) for target in (0.8, 0.9)},
        joint_blocks={str(target): needed(target, True) for target in (0.8, 0.9)},
        power_at_40=dict(zip(("screen", "confirmation"), stages(40), strict=True)),
    )


if __name__ == "__main__":
    print(
        json.dumps(
            [
                plan(p, effect, rho, m)
                for p, effect, rho, m in (
                    (1.0, 0.25, 0.0, 2),
                    (0.95, 0.25, 0.0, 2),
                    (0.95, 0.20, 0.0, 2),
                    (0.95, 0.25, 0.25, 2),
                    (0.95, 0.25, 0.0, 14),
                )
            ],
            indent=2,
        )
    )
