"""Real FAISS file round-trip using tiny deterministic vectors, without model downloads."""
import json

import numpy as np
import pytest

from medibot_app.core import Passage
from medibot_app.indexing import SemanticRetriever, build_index, pdf_passages


class TinyEmbedder:
    def encode(self, texts, normalize_embeddings=True):
        return np.asarray([[1., 0.] if 'alpha' in t else [0., 1.] for t in texts], dtype='float32')

    def get_sentence_embedding_dimension(self):
        return 2


def test_faiss_index_round_trip_and_metadata_integrity(tmp_path):
    docs = [Passage('a', 'Alpha', 'alpha knowledge', 'example.pdf', page=1),
            Passage('b', 'Beta', 'beta knowledge', 'example.pdf', page=2)]
    build_index(docs, tmp_path, model_name='test-vector-fixture', embedder=TinyEmbedder())
    retriever = SemanticRetriever(tmp_path, embedder=TinyEmbedder())
    hits = retriever.search('alpha', 3)
    assert len(hits) == 1 and hits[0].passage.page == 1
    assert hits[0].passage.source == 'example.pdf'
    assert not (tmp_path / 'index.pkl').exists()
    (tmp_path / 'passages.json').write_text('[]')
    with pytest.raises(ValueError, match='manifest'):
        SemanticRetriever(tmp_path, embedder=TinyEmbedder())


def test_pdf_page_numbers_and_empty_scanned_pages(tmp_path, monkeypatch):
    import pypdf
    (tmp_path / 'sample.pdf').touch()
    class Page:
        def __init__(self, text):
            self.text = text
        def extract_text(self):
            return self.text
    class Reader:
        def __init__(self, path):
            self.pages = [Page(''), Page('This is sample document text.')]
    monkeypatch.setattr(pypdf, 'PdfReader', Reader)
    docs = pdf_passages(tmp_path)
    assert len(docs) == 1 and docs[0].page == 2
    assert docs[0].source == 'sample.pdf'
    assert '/' not in docs[0].source
