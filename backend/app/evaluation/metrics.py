from __future__ import annotations

import math
from typing import Iterable


def precision_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    hits = sum(1 for doc_id in top if doc_id in relevant_ids)
    return round(hits / k, 4)


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    top = retrieved_ids[:k]
    hits = sum(1 for doc_id in top if doc_id in relevant_ids)
    return round(hits / len(relevant_ids), 4)


def mean_reciprocal_rank(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in relevant_ids:
            return round(1.0 / rank, 4)
    return 0.0


def ndcg_at_k(
    retrieved_ids: list[str],
    graded_relevance: dict[str, int | float],
    k: int,
) -> float:
    if k <= 0 or not graded_relevance:
        return 0.0

    def _dcg(rels: Iterable[float]) -> float:
        total = 0.0
        for idx, rel in enumerate(rels, start=1):
            total += (pow(2.0, float(rel)) - 1.0) / math.log2(idx + 1)
        return total

    actual_rels = [graded_relevance.get(doc_id, 0.0) for doc_id in retrieved_ids[:k]]
    ideal_rels = sorted(graded_relevance.values(), reverse=True)[:k]
    idcg = _dcg(ideal_rels)
    if idcg <= 0.0:
        return 0.0
    return round(_dcg(actual_rels) / idcg, 4)
