import json
from pathlib import Path
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from ...domain.entities.candidate_record import CandidateRecord
from ...domain.configuration.vector_metadata_config import DEFAULT_VECTOR_METADATA_CONFIG
from ...infrastructure.embeddings.http_embeddings_client import HttpEmbeddingsClient
from ...infrastructure.llm.llm import load_llm_instruction_records
from ...infrastructure.shared.vector_provider_factory import VectorProviderFactory
from ...infrastructure.shared.config_loader import get_config
from ..services.candidate_factory import CandidateFactory
from ..services.vector_metadata_builder import VectorMetadataBuilder
from ..services.skill_document_builder import SkillDocumentBuilder

INSTRUCTIONS_SUBDIR = "instructions"
EMBEDDING_INSTRUCTION_FILE = "embeddings.jsonl"
LLM_INSTRUCTION_FILE = "llm.jsonl"
JSON_FILE_PATTERN = "*.json"

CHUNK_SIZE = 600
CHUNK_OVERLAP = 60

ENGLISH_LEVEL_MAP = {
    "A1": 1,
    "A2": 2,
    "B1": 3,
    "B2": 4,
    "C1": 5,
    "C2": 6,
    "BASIC": 2,
    "CONVERSATIONAL": 3,
    "FLUENT": 5,
    "NATIVE": 6,
    "ADVANCED": 5,
}

FIELD_INSTRUCTION = "instruction"
FIELD_INPUT = "input"
FIELD_OUTPUT = "output"
FIELD_ROW_ID = "_row_id"

LLM_PREFIX = "[LLMInstruction]"
UNKNOWN_VALUE = "unknown"
EMPTY_STRING = ""
JSON_SEPARATORS = (",", ":")

cfg = get_config()
DATA_DIR = cfg.get_data_root()
INPUT_DIR = cfg.get_input_dir()

METADATA_CONFIG = DEFAULT_VECTOR_METADATA_CONFIG
METADATA_BUILDER = VectorMetadataBuilder(METADATA_CONFIG)
SKILL_DOCUMENT_BUILDER = SkillDocumentBuilder(METADATA_CONFIG)
CANDIDATE_FACTORY = CandidateFactory(validate_schema=True)

__all__ = ["to_documents", "load_candidate_records", "build_index"]


def _english_to_num(level: str) -> int:
    return ENGLISH_LEVEL_MAP.get((level or EMPTY_STRING).upper(), 0)


def load_candidate_records() -> list:
    return _load_candidate_records_from_dir(INPUT_DIR)


def _load_candidate_records_from_dir(input_dir: Path) -> list:
    candidate_records = []

    for file_path in sorted(input_dir.glob(JSON_FILE_PATTERN)):
        try:
            candidate_record = CANDIDATE_FACTORY.from_json_file(file_path)
            candidate_records.append(candidate_record)
        except Exception as e:
            print(f"Error loading {file_path} (schema validation failed): {e}")
            continue

    return candidate_records


def to_documents(records: list) -> list:
    docs = []
    for record in records:
        docs.extend(_candidate_to_documents(record))
    return _split_documents(docs)


def _candidate_to_documents(candidate_record: CandidateRecord) -> list:
    general_info = candidate_record.GeneralInfo

    candidate_id = (general_info.CandidateId if general_info else None) or UNKNOWN_VALUE
    english_level = (general_info.EnglishLevel if general_info else None) or UNKNOWN_VALUE
    seniority_level = general_info.SeniorityLevel.value if general_info and general_info.SeniorityLevel else UNKNOWN_VALUE
    years_experience = general_info.YearsExperience if general_info and general_info.YearsExperience is not None else 0

    candidate = CANDIDATE_FACTORY.create_candidate(candidate_record, candidate_id)

    candidate_metadata = METADATA_BUILDER.build_candidate_metadata(
        candidate=candidate.candidate_record,
        candidate_id=candidate.candidate_id,
        english_level=english_level,
        english_level_num=_english_to_num(english_level)
    )

    documents = [
        Document(page_content=block, metadata=candidate_metadata)
        for block in candidate.to_text_blocks()
    ]

    skill_documents = SKILL_DOCUMENT_BUILDER.build_skill_documents(
        candidate=candidate.candidate_record,
        candidate_id=candidate.candidate_id,
        seniority_level=seniority_level,
        years_experience=years_experience
    )

    documents.extend(skill_documents)

    return documents


def _split_documents(documents: list) -> list:
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    return splitter.split_documents(documents)


def build_index() -> dict:
    records = load_candidate_records()
    docs = to_documents(records)

    instr_path = DATA_DIR / INSTRUCTIONS_SUBDIR / EMBEDDING_INSTRUCTION_FILE
    if instr_path.exists():
        docs += _load_and_split_instruction_docs()

    llm_instr_path = DATA_DIR / INSTRUCTIONS_SUBDIR / LLM_INSTRUCTION_FILE
    if llm_instr_path.exists():
        docs += _load_and_split_llm_instruction_docs(llm_instr_path)

    provider = VectorProviderFactory.create_provider()
    result = provider.index_documents(docs)

    print(f"✅ Indexed {len(docs)} documents using {provider.get_provider_name()}")

    return {
        "candidates": len(records),
        "chunks": len(docs),
        "points": result.get("points", len(docs)),
        "provider": provider.get_provider_name()
    }


def _load_and_split_instruction_docs() -> list:
    http_client = HttpEmbeddingsClient(base_url=cfg.get_embeddings_base_url())
    pairs = http_client.get_instruction_pairs()
    extra_docs = [Document(page_content=text, metadata=meta) for (text, meta) in pairs]
    return _split_documents(extra_docs)


def _load_and_split_llm_instruction_docs(path: Path) -> list:
    records = load_llm_instruction_records(path)
    docs = []
    for r in records:
        content = f"{LLM_PREFIX} Instruction: {r.get(FIELD_INSTRUCTION, EMPTY_STRING)}\nInput:\n{_to_json(r.get(FIELD_INPUT, EMPTY_STRING))}\nOutput:\n{_to_json(r.get(FIELD_OUTPUT, EMPTY_STRING))}"
        meta = {
            METADATA_CONFIG.FIELD_TYPE: METADATA_CONFIG.TYPE_LLM_INSTRUCTION,
            FIELD_ROW_ID: r.get(FIELD_ROW_ID)
        }
        docs.append(Document(page_content=content, metadata=meta))
    return _split_documents(docs)


def _to_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=JSON_SEPARATORS)
