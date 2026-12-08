from typing import Dict, Any, Optional
from ...domain.entities.candidate_record import CandidateRecord
from ...domain.configuration.vector_metadata_config import VectorMetadataConfig
from ...domain.enums.seniority_level import SeniorityLevel
from .primary_skills_extractor import PrimarySkillsExtractor

MIN_PREPARED_SCORE = 60
PRIMARY_SKILLS_SEPARATOR = ","
PREPARED_SENIORITY_LEVELS = (
    SeniorityLevel.MID,
    SeniorityLevel.SENIOR,
    SeniorityLevel.LEAD,
    SeniorityLevel.PRINCIPAL,
    SeniorityLevel.STAFF,
)


class VectorMetadataBuilder:
    def __init__(self, config: VectorMetadataConfig):
        self.config = config
        self.skills_extractor = PrimarySkillsExtractor(config)
    
    def build_candidate_metadata(
        self,
        candidate: CandidateRecord,
        candidate_id: str,
        english_level: str,
        english_level_num: int
    ) -> Dict[str, Any]:
        metadata = {
            self.config.FIELD_TYPE: self.config.TYPE_CANDIDATE,
            self.config.FIELD_CANDIDATE_ID: candidate_id,
            self.config.FIELD_ENGLISH_LEVEL: english_level,
            self.config.FIELD_ENGLISH_LEVEL_NUM: english_level_num,
            self.config.FIELD_PREPARED: self._is_prepared(candidate),
        }
        
        if candidate.GeneralInfo and candidate.GeneralInfo.Fullname and candidate.GeneralInfo.Fullname.strip():
            fullname = candidate.GeneralInfo.Fullname.strip()
            if fullname != candidate_id:
                metadata[self.config.FIELD_FULLNAME] = fullname
            else:
                print(f"[WARNING] Fullname equals candidate_id for {candidate_id}, NOT storing in metadata")
        
        if candidate.GeneralInfo:
            if candidate.GeneralInfo.SeniorityLevel:
                metadata[self.config.FIELD_SENIORITY_LEVEL] = candidate.GeneralInfo.SeniorityLevel.value

            if candidate.GeneralInfo.YearsExperience is not None:
                metadata[self.config.FIELD_YEARS_EXPERIENCE] = candidate.GeneralInfo.YearsExperience

            if candidate.GeneralInfo.RelevantYears is not None:
                metadata[self.config.FIELD_RELEVANT_YEARS] = candidate.GeneralInfo.RelevantYears

            if candidate.GeneralInfo.MainIndustry:
                metadata[self.config.FIELD_MAIN_INDUSTRY] = candidate.GeneralInfo.MainIndustry
        
        primary_skills = self.skills_extractor.extract(candidate)
        metadata[self.config.FIELD_PRIMARY_SKILLS] = PRIMARY_SKILLS_SEPARATOR.join(primary_skills)
        
        return metadata

    @staticmethod
    def _is_prepared(candidate: CandidateRecord) -> bool:
        general_score = candidate.Scores.GeneralScore if candidate.Scores else None
        seniority_level = candidate.GeneralInfo.SeniorityLevel if candidate.GeneralInfo else None

        has_prepared_score = general_score is not None and general_score >= MIN_PREPARED_SCORE
        has_prepared_seniority = seniority_level in PREPARED_SENIORITY_LEVELS

        return has_prepared_score or has_prepared_seniority
