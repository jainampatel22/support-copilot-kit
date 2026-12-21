"""The local embedding model is optional. With it, the guard weighs everyday words
less; without it, everything falls back to the hashing embedder."""
import pytest

from copilot import embeddings, guard
from copilot.embeddings import HashingEmbedder, get_embedder, model_dir, word_model

has_model = embeddings._static(str(model_dir())) is not None


def test_falls_back_to_hashing_without_model_files(monkeypatch, tmp_path):
    monkeypatch.setenv("COPILOT_EMBED_MODEL_DIR", str(tmp_path / "nothing-here"))
    assert word_model() is None
    assert isinstance(get_embedder(), HashingEmbedder)
    assert "hashing" in embeddings.static_status()


def test_hashing_can_be_forced(monkeypatch):
    monkeypatch.setenv("COPILOT_EMBEDDER", "hashing")
    assert word_model() is None and isinstance(get_embedder(), HashingEmbedder)


def test_names_keep_full_weight():
    assert guard.names_in("Can clients pay with PayPal or on an iPhone?") >= {"paypal", "iphone"}
    assert guard.names_in("how long does it take") == set()


@pytest.mark.skipif(not has_model, reason="local model not downloaded (make embed-model)")
def test_rarity_ranks_everyday_words_below_specific_ones():
    m = word_model()
    assert m.rarity("back") < m.rarity("payroll")
    assert m.rarity("made") < m.rarity("bitcoin")


@pytest.mark.skipif(not has_model, reason="local model not downloaded (make embed-model)")
def test_static_vectors_know_some_synonyms():
    m = word_model()
    assert float(m.vector("charges") @ m.vector("fees")) > float(m.vector("charges") @ m.vector("logo"))
