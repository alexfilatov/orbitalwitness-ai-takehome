from __future__ import annotations

from takehome.services.retrieval import reciprocal_rank_fusion


def test_rrf_rewards_items_ranked_high_in_both_lists():
    dense = ["a", "b", "c"]
    keyword = ["b", "a", "d"]
    fused = reciprocal_rank_fusion([dense, keyword], k=60)
    ranked_ids = [cid for cid, _ in fused]
    assert set(ranked_ids[:2]) == {"a", "b"}
    assert ranked_ids.index("a") < ranked_ids.index("c")
    assert ranked_ids.index("b") < ranked_ids.index("d")


def test_rrf_handles_disjoint_lists():
    fused = reciprocal_rank_fusion([["x"], ["y"]], k=60)
    assert {cid for cid, _ in fused} == {"x", "y"}
