from typing import List
from langchain_chroma import Chroma
from langchain_core.documents import Document
from .shared.config_loader import get_config

VECTORS_SUBDIR = "vectors"
CHROMA_SUBDIR = "chroma"

cfg = get_config()
BASE_VECTORS_DIR = cfg.get_data_root() / VECTORS_SUBDIR
BASE_VECTORS_DIR.mkdir(parents=True, exist_ok=True)


def chroma_from_documents(docs: List[Document], embeddings):
    vectorstore = chroma_persistent(embeddings)
    vectorstore.reset_collection()
    ids = [str(index) for index in range(len(docs))]
    vectorstore.add_documents(docs, ids=ids)
    return vectorstore


def chroma_persistent(embeddings):
    persist_directory = str(BASE_VECTORS_DIR / CHROMA_SUBDIR)
    return Chroma(
        collection_name=cfg.get_collection_name(),
        persist_directory=persist_directory,
        embedding_function=embeddings
    )


def chroma_from_existing(embeddings):
    return chroma_persistent(embeddings)
