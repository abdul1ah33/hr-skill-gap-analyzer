"""
Pilot item analysis (layer 3 of the defensibility pipeline), for real employee
data once pilot testing runs.

Input is a persons x items matrix of item scores (0-100) for one construct.
    cronbach_alpha        k/(k-1) * (1 - sum of item variances / total variance)
    mcdonald_omega        one-factor model fitted by iterated principal axis factoring
                          on the correlation matrix; omega = (sum l)^2 / ((sum l)^2 + sum(1 - l^2))
    corrected_item_total  correlation of each item with the total of the other items
    alpha_if_deleted      alpha of the scale without each item
Items with zero variance are excluded (and reported) because correlations are undefined.

Expect modest values: SJT items are heterogeneous by design, and 3 items per construct
is a short scale. Use the results to find weak items (low or negative item-total
correlation, options nobody picks), not as a pass/fail gate on their own.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from app.soft_skills.schemas import SJTItem, SoftSkillScoringResult


def cronbach_alpha(m: np.ndarray) -> float:
    m = np.asarray(m, dtype=float)
    k = m.shape[1]
    item_var = m.var(axis=0, ddof=1).sum()
    total_var = m.sum(axis=1).var(ddof=1)
    return float(k / (k - 1) * (1 - item_var / total_var))


def mcdonald_omega(m: np.ndarray, max_iter: int = 500, tol: float = 1e-6) -> float:
    r = np.corrcoef(np.asarray(m, dtype=float), rowvar=False)
    # Start from squared multiple correlations
    communalities = 1 - 1 / np.diag(np.linalg.pinv(r))
    communalities = np.clip(communalities, 0.0, 0.999)
    loadings = np.sqrt(communalities)
    for _ in range(max_iter):
        reduced = r.copy()
        np.fill_diagonal(reduced, communalities)
        values, vectors = np.linalg.eigh(reduced)
        top = int(np.argmax(values))
        loadings = vectors[:, top] * np.sqrt(max(values[top], 0.0))
        new = np.clip(loadings ** 2, 0.0, 0.999)  # keep away from Heywood cases
        if np.max(np.abs(new - communalities)) < tol:
            communalities = new
            break
        communalities = new
    if loadings.sum() < 0:
        loadings = -loadings
    common = loadings.sum() ** 2
    unique = (1 - loadings ** 2).sum()
    return float(common / (common + unique))


def corrected_item_total(m: np.ndarray) -> list[float]:
    m = np.asarray(m, dtype=float)
    total = m.sum(axis=1)
    return [float(np.corrcoef(m[:, j], total - m[:, j])[0, 1]) for j in range(m.shape[1])]


@dataclass
class ScaleAnalysis:
    n_persons: int
    items_used: list[str]
    excluded_zero_variance: list[str]
    alpha: Optional[float]
    omega: Optional[float]
    item_total: dict[str, float] = field(default_factory=dict)
    alpha_if_deleted: dict[str, float] = field(default_factory=dict)
    item_means: dict[str, float] = field(default_factory=dict)
    scale_mean: Optional[float] = None
    scale_sd: Optional[float] = None


def analyse_scale(m: np.ndarray, item_ids: Sequence[str]) -> ScaleAnalysis:
    m = np.asarray(m, dtype=float)
    n = m.shape[0]
    variances = m.var(axis=0, ddof=1) if n > 1 else np.zeros(m.shape[1])
    keep = [j for j in range(m.shape[1]) if variances[j] > 0]
    excluded = [item_ids[j] for j in range(m.shape[1]) if j not in keep]
    used = [item_ids[j] for j in keep]
    sub = m[:, keep]

    analysis = ScaleAnalysis(
        n_persons=n,
        items_used=used,
        excluded_zero_variance=excluded,
        alpha=None,
        omega=None,
        item_means={item_ids[j]: float(m[:, j].mean()) for j in range(m.shape[1])},
    )
    if n < 3 or len(keep) < 2:
        return analysis

    totals = sub.sum(axis=1)
    analysis.scale_mean = float(totals.mean())
    analysis.scale_sd = float(totals.std(ddof=1))
    if totals.var(ddof=1) == 0:
        return analysis
    analysis.alpha = cronbach_alpha(sub)
    analysis.omega = mcdonald_omega(sub) if len(keep) >= 3 else None
    analysis.item_total = dict(zip(used, corrected_item_total(sub)))
    if len(keep) >= 3:
        analysis.alpha_if_deleted = {
            used[j]: cronbach_alpha(np.delete(sub, j, axis=1)) for j in range(len(keep))
        }
    return analysis


def score_matrix(results: Iterable[SoftSkillScoringResult], construct_id: str) -> tuple[np.ndarray, list[str]]:
    """
    Persons x items scores for one construct. Uses the items every person answered
    for this construct (one test form); run it per form when forms differ.
    """
    rows: list[dict[str, float]] = []
    for result in results:
        for construct in result.constructs:
            if construct.construct_id == construct_id:
                rows.append({s.item_id: s.score for s in construct.item_scores})
    if not rows:
        return np.empty((0, 0)), []
    common = sorted(set.intersection(*(set(r) for r in rows)))
    return np.array([[r[i] for i in common] for r in rows], dtype=float), common


def option_endorsement(responses: Iterable[tuple[SJTItem, Optional[Sequence[str]]]]) -> dict[str, dict]:
    """Per item and option: share of people who placed it first, and its mean position."""
    stats: dict[str, dict] = {}
    for item, ranking in responses:
        if ranking is None:
            continue
        entry = stats.setdefault(
            item.item_id, {"n": 0, **{o.option_id: {"first": 0, "position_sum": 0} for o in item.options}}
        )
        entry["n"] += 1
        for position, option_id in enumerate(ranking, start=1):
            entry[option_id]["position_sum"] += position
            if position == 1:
                entry[option_id]["first"] += 1
    out: dict[str, dict] = {}
    for item_id, entry in stats.items():
        n = entry.pop("n")
        out[item_id] = {"n": n}
        for option_id, s in entry.items():
            out[item_id][option_id] = {
                "first_choice_rate": s["first"] / n,
                "mean_position": s["position_sum"] / n,
            }
    return out
