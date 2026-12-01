"""E05 Binary PSO for fixed-cardinality cybersecurity sensor placement.

Educational implementation following the classic binary velocity + sigmoid
transfer idea. A deterministic cardinality repair (using velocity/sigmoid
priorities with random tie breaking) enforces exactly k sensors. Fitness is
always the *existing* weighted-path coverage in scenario.coverage.

An objective evaluation means one direct call to coverage(); repeats count.
The budget counts the initial population, not just subsequent iterations.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import exp
from random import Random
from typing import Callable

from .baselines import PlacementResult
from .scenario import Scenario, coverage


@dataclass(frozen=True)
class BPSOConfig:
    swarm_size: int = 20
    evaluation_budget: int = 400
    inertia: float = 0.7
    cognitive: float = 1.5
    social: float = 1.5
    velocity_limit: float = 4.0

    def validate(self) -> None:
        if self.swarm_size < 2:
            raise ValueError("swarm_size must be >= 2")
        if self.evaluation_budget < self.swarm_size:
            raise ValueError("evaluation_budget must be >= swarm_size")
        if not 0 <= self.inertia <= 1:
            raise ValueError("inertia must be between 0 and 1")
        if self.cognitive < 0 or self.social < 0:
            raise ValueError("cognitive/social coefficients must be nonnegative")
        if self.velocity_limit <= 0:
            raise ValueError("velocity_limit must be positive")


@dataclass(frozen=True)
class BPSORun:
    result: PlacementResult
    history: tuple[dict, ...]
    final_positions: tuple[tuple[int, ...], ...]
    iterations_completed: int


def _sigmoid(x: float) -> float:
    # clipping the argument is numerically safe and does not change the method
    x = max(-40.0, min(40.0, x))
    return 1.0 / (1.0 + exp(-x))


def _repair_to_k(bits: list[int], score: list[float], k: int, rng: Random) -> list[int]:
    """Enforce exactly k without evaluating an infeasible solution.

    If there are too many 1s, retain the k selected locations with the
    highest sigmoid-probability scores. If too few, add the highest scoring
    unselected locations. Random uniform tie-breakers avoid positional bias.
    """
    if len(bits) != len(score) or not 0 < k <= len(bits):
        raise ValueError("Invalid vector dimensions or sensor budget")
    if any(bit not in (0, 1) for bit in bits):
        raise ValueError("bits must be binary")

    selected = [i for i, b in enumerate(bits) if b]
    if len(selected) > k:
        priority = {i: (score[i], rng.random()) for i in selected}
        selected = sorted(selected, key=lambda i: priority[i], reverse=True)[:k]
    elif len(selected) < k:
        excluded = [i for i, b in enumerate(bits) if not b]
        priority = {i: (score[i], rng.random()) for i in excluded}
        selected += sorted(excluded, key=lambda i: priority[i], reverse=True)[:k-len(selected)]

    out = [int(i in selected) for i in range(len(bits))]
    assert sum(out) == k
    return out


def binary_pso(scenario: Scenario, *, seed: int, config: BPSOConfig = BPSOConfig(),
               scorer: Callable[[tuple[str, ...]], float] | None = None) -> BPSORun:
    """Maximise path coverage with an exact objective-evaluation budget.

    Each swarm particle owns a binary placement and a real-valued velocity.
    Personal/global bests are based on evaluated feasible placements only.
    Returns cumulative best coverage after each evaluation so search can be
    inspected or compared with an equal-budget random search.
    """
    config.validate()
    eligible = scenario.eligible
    dimension = len(eligible)
    k = scenario.sensor_budget
    if not 1 <= k <= dimension:
        raise ValueError("Invalid scenario sensor budget")

    rng = Random(seed)
    population: list[list[int]] = []
    velocities: list[list[float]] = []
    personal_positions: list[list[int]] = []
    personal_scores: list[float] = []
    global_position: list[int] | None = None
    global_score = -1.0
    evaluation_count = 0
    history: list[dict] = []

    def assess(bits: list[int], iteration: int, particle: int) -> float:
        nonlocal evaluation_count, global_score, global_position
        sensors = tuple(eligible[j] for j, bit in enumerate(bits) if bit)
        score = coverage(scenario, sensors) if scorer is None else float(scorer(sensors))
        evaluation_count += 1
        if score > global_score + 1e-12:
            global_score = score
            global_position = bits.copy()
        history.append({
            "evaluation": evaluation_count,
            "iteration": iteration,
            "particle": particle,
            "current_coverage": score,
            "best_coverage": global_score,
            "current_sensor_count": sum(bits),  # same as number of deployed sensors
        })
        return score

    # Initialization: feasible uniform random k-subsets; velocity starts at 0.
    for index in range(config.swarm_size):
        chosen = set(rng.sample(range(dimension), k))
        bits = [int(j in chosen) for j in range(dimension)]
        population.append(bits)
        velocities.append([0.0] * dimension)
        score = assess(bits, iteration=0, particle=index)
        personal_positions.append(bits.copy())
        personal_scores.append(score)

    iterations_completed = 0
    iteration = 1
    while evaluation_count < config.evaluation_budget:
        # Snapshot global best so all particles in this iteration see the
        # same social attractor. (The global best may update during scoring.)
        assert global_position is not None
        social_target = global_position.copy()
        for particle in range(config.swarm_size):
            if evaluation_count >= config.evaluation_budget:
                break
            position = population[particle]
            old_v = velocities[particle]
            pbest = personal_positions[particle]
            new_v = []
            for d in range(dimension):
                value = (
                    config.inertia * old_v[d]
                    + config.cognitive * rng.random() * (pbest[d] - position[d])
                    + config.social * rng.random() * (social_target[d] - position[d])
                )
                new_v.append(max(-config.velocity_limit, min(config.velocity_limit, value)))
            probabilities = [_sigmoid(v) for v in new_v]
            proposal = [int(rng.random() < prob) for prob in probabilities]
            feasible_bits = _repair_to_k(proposal, probabilities, k, rng)
            score = assess(feasible_bits, iteration=iteration, particle=particle)
            population[particle] = feasible_bits
            velocities[particle] = new_v
            if score > personal_scores[particle] + 1e-12:
                personal_scores[particle] = score
                personal_positions[particle] = feasible_bits.copy()
        iterations_completed += 1
        iteration += 1

    assert global_position is not None
    selected = tuple(eligible[j] for j, bit in enumerate(global_position) if bit)
    result = PlacementResult(
        "E05_binary_pso", selected, global_score, evaluation_count, seed
    )
    return BPSORun(
        result=result,
        history=tuple(history),
        final_positions=tuple(tuple(b) for b in population),
        iterations_completed=iterations_completed,
    )
