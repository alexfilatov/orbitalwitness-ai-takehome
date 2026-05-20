from __future__ import annotations

from takehome.services.embeddings import LocalEmbeddingProvider, get_embedding_provider


def test_local_provider_embeds_with_expected_dimension():
    provider = LocalEmbeddingProvider("BAAI/bge-small-en-v1.5", dimension=384)
    vecs = provider.embed_documents(["the tenant must give twelve months notice"])
    assert len(vecs) == 1
    assert len(vecs[0]) == 384
    assert all(isinstance(x, float) for x in vecs[0])


def test_local_provider_query_and_doc_are_similar_for_related_text():
    provider = LocalEmbeddingProvider("BAAI/bge-small-en-v1.5", dimension=384)
    [doc] = provider.embed_documents(["The break clause requires 12 months written notice."])
    q = provider.embed_query("How much notice is needed to break the lease?")
    unrelated = provider.embed_query("What colour is the title plan edging?")

    def cos(a, b):
        import math
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb)

    assert cos(q, doc) > cos(unrelated, doc)


def test_factory_returns_singleton():
    assert get_embedding_provider() is get_embedding_provider()
