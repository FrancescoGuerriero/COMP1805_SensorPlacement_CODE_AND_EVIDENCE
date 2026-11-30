"""E06 genetic algorithm for budget-constrained cybersecurity sensor placement.

All chromosomes contain exactly k selected eligible nodes after repair. The
fitness function is the existing simulated weighted path coverage; the
objective-evaluation budget counts every call, including repeated solutions
and initial population evaluations. Survivor elitism reuses cached fitness
and therefore does not consume a new fitness evaluation.
"""
from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Callable

from .baselines import PlacementResult
from .scenario import Scenario, coverage


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 20
    evaluation_budget: int = 400
    crossover_rate: float = 0.8
    mutation_rate: float | None = None  # default 1 / number of eligible nodes
    tournament_size: int = 3
    elite_count: int = 2

    def validate(self) -> None:
        if self.population_size < 2:
            raise ValueError("population_size must be >= 2")
        if self.evaluation_budget < self.population_size:
            raise ValueError("evaluation_budget must be >= population_size")
        if not 0 <= self.crossover_rate <= 1:
            raise ValueError("crossover_rate must be between 0 and 1")
        if self.mutation_rate is not None and not 0 <= self.mutation_rate <= 1:
            raise ValueError("mutation_rate must be between 0 and 1")
        if not 2 <= self.tournament_size <= self.population_size:
            raise ValueError("tournament_size must be between 2 and population_size")
        if not 0 <= self.elite_count < self.population_size:
            raise ValueError("elite_count must be between 0 and population_size")


@dataclass(frozen=True)
class GARun:
    result: PlacementResult
    history: tuple[dict, ...]
    final_population: tuple[tuple[int, ...], ...]
    generations_started: int
    effective_mutation_rate: float


def _repair_to_k(bits: list[int], k: int, rng: Random) -> list[int]:
    """Uniformly remove/add bits to obtain a feasible exactly-k placement.

    This repair is a modelling choice; it changes the raw GA mutation/crossover
    transition probabilities and should be acknowledged when interpreting GA.
    """
    if not 1 <= k <= len(bits) or any(b not in (0, 1) for b in bits):
        raise ValueError("Invalid binary chromosome or sensor budget")
    chosen = [i for i, value in enumerate(bits) if value]
    if len(chosen) > k:
        for i in rng.sample(chosen, len(chosen) - k):
            bits[i] = 0
    elif len(chosen) < k:
        available = [i for i, value in enumerate(bits) if not value]
        for i in rng.sample(available, k - len(chosen)):
            bits[i] = 1
    assert sum(bits) == k
    return bits


def _tournament(population: list[list[int]], scores: list[float],
                size: int, rng: Random) -> list[int]:
    candidates = rng.sample(range(len(population)), size)
    # Higher coverage wins, then lexicographically smaller chromosome.
    winner = min(candidates, key=lambda i: (-scores[i], tuple(population[i])))
    return population[winner]


def genetic_algorithm(scenario: Scenario, *, seed: int,
                      config: GAConfig = GAConfig(),
                      scorer: Callable[[tuple[str, ...]], float] | None = None) -> GARun:
    """Run a deterministic-by-seed GA with exact fitness-evaluation accounting."""
    config.validate()
    eligible = scenario.eligible
    dimension = len(eligible)
    k = scenario.sensor_budget
    if not 1 <= k <= dimension:
        raise ValueError("Invalid scenario sensor budget")
    mutation_rate = config.mutation_rate
    if mutation_rate is None:
        mutation_rate = 1.0 / dimension

    rng = Random(seed)
    population: list[list[int]] = []
    scores: list[float] = []
    best_score = -1.0
    best_bits: list[int] | None = None
    evaluation_count = 0
    history: list[dict] = []

    def assess(bits: list[int], generation: int, individual: int) -> float:
        nonlocal evaluation_count, best_score, best_bits
        assert sum(bits) == k
        sensors = tuple(eligible[j] for j, on in enumerate(bits) if on)
        score = coverage(scenario, sensors) if scorer is None else float(scorer(sensors))
        evaluation_count += 1
        if score > best_score + 1e-12 or (
            abs(score - best_score) <= 1e-12 and
            (best_bits is None or tuple(bits) < tuple(best_bits))
        ):
            best_score = score
            best_bits = bits.copy()
        history.append({
            "evaluation": evaluation_count,
            "generation": generation,
            "individual": individual,
            "current_coverage": score,
            "best_coverage": best_score,
            "current_sensor_count": sum(bits),
        })
        return score

    for i in range(config.population_size):
        indices = set(rng.sample(range(dimension), k))
        bits = [int(j in indices) for j in range(dimension)]
        population.append(bits)
        scores.append(assess(bits, generation=0, individual=i))

    generations_started = 0
    while evaluation_count < config.evaluation_budget:
        generations_started += 1
        # Elites carry cached scores, so no uncounted fitness calls occur.
        ranking = sorted(range(len(population)),
                         key=lambda j: (-scores[j], tuple(population[j])))
        new_population = [population[j].copy() for j in ranking[:config.elite_count]]
        new_scores = [scores[j] for j in ranking[:config.elite_count]]
        while len(new_population) < config.population_size and evaluation_count < config.evaluation_budget:
            parent_a = _tournament(population, scores, config.tournament_size, rng)
            parent_b = _tournament(population, scores, config.tournament_size, rng)
            if rng.random() < config.crossover_rate:
                child = [parent_a[j] if rng.random() < 0.5 else parent_b[j]
                         for j in range(dimension)]
            else:
                child = parent_a.copy()
            for j in range(dimension):
                if rng.random() < mutation_rate:
                    child[j] = 1 - child[j]
            _repair_to_k(child, k, rng)
            score = assess(child, generation=generations_started,
                           individual=len(new_population))
            new_population.append(child)
            new_scores.append(score)
        # If the last generation is incomplete, all survivors have fitness.
        population, scores = new_population, new_scores

    assert evaluation_count == config.evaluation_budget and best_bits is not None
    selected = tuple(eligible[j] for j, on in enumerate(best_bits) if on)
    return GARun(
        result=PlacementResult("E06_genetic_algorithm", selected,
                               best_score, evaluation_count, seed),
        history=tuple(history),
        final_population=tuple(tuple(bits) for bits in population),
        generations_started=generations_started,
        effective_mutation_rate=mutation_rate,
    )
