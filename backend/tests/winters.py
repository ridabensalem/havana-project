"""Invented nights at invented shelters, for the forecast.

What drives them: a usual number that wanders, weekdays, cold spells that nobody announces, and
chance. The forecast knows none of this. Real shelters may behave in another way.
"""

from random import Random

# We chose HALF_LIFE and DOUBT with the first ones. The others stayed unseen until the end.
SEEN = range(100)
UNSEEN = range(1000, 1200)


def nights(seed: int, count: int = 120) -> list[int]:
    random = Random(seed)  # noqa: S311 Nothing here is a secret.
    level = usual = random.uniform(12, 70)
    strength = random.uniform(0, 0.12)
    weekday = [random.gauss(0, strength) for _ in range(7)]
    cold = 0
    found = []
    for night in range(count):
        level += 0.05 * (usual - level) + random.gauss(0, 0.02 * usual)
        cold = cold - 1 if cold else (random.randint(3, 6) if random.random() < 0.04 else 0)
        mean = level * (1 + weekday[night % 7]) * (1.18 if cold else 1)
        found.append(max(0, round(random.gauss(mean, 0.7 * mean**0.5))))
    return found
