from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .candidate_record import CandidateRecord
from .skill import Skill

SUMMARY_PREFIX = "Summary: "
STRENGTHS_PREFIX = "Strengths: "
AREAS_TO_IMPROVE_PREFIX = "Areas to Improve: "
SKILLS_PREFIX = "Skills: "
ITEM_SEPARATOR = "; "


@dataclass
class Candidate:
    candidate_record: CandidateRecord
    candidate_id: str
    raw: Dict[str, Any]

    @classmethod
    def from_candidate_record(cls, candidate_record: CandidateRecord, candidate_id: str, raw_data: Optional[Dict[str, Any]] = None) -> 'Candidate':
        if raw_data is None:
            raw_data = candidate_record.to_dict()
        return cls(
            candidate_record=candidate_record,
            candidate_id=candidate_id,
            raw=raw_data
        )

    @property
    def summary(self) -> str:
        return self.candidate_record.Summary

    @property
    def general_info(self):
        return self.candidate_record.GeneralInfo

    @property
    def skill_matrix(self):
        return self.candidate_record.SkillMatrix or []

    @property
    def scores(self):
        return self.candidate_record.Scores

    @property
    def languages(self):
        return self.candidate_record.Languages or []

    @property
    def strengths(self):
        return self.candidate_record.Strengths or []

    @property
    def areas_to_improve(self):
        return self.candidate_record.AreasToImprove or []

    @property
    def tips(self):
        return self.candidate_record.Tips or []

    @property
    def cleaned_resume_text(self):
        return self.candidate_record.CleanedResumeText

    def to_text_blocks(self) -> List[str]:
        blocks = []

        if self.summary:
            blocks.append(f"{SUMMARY_PREFIX}{self.summary}")

        if self.cleaned_resume_text:
            blocks.append(self.cleaned_resume_text)

        if self.strengths:
            blocks.append(f"{STRENGTHS_PREFIX}{ITEM_SEPARATOR.join(self.strengths)}")

        if self.areas_to_improve:
            blocks.append(f"{AREAS_TO_IMPROVE_PREFIX}{ITEM_SEPARATOR.join(self.areas_to_improve)}")

        if self.skill_matrix:
            skills = ITEM_SEPARATOR.join(self._describe_skill(skill) for skill in self.skill_matrix)
            blocks.append(f"{SKILLS_PREFIX}{skills}")

        return [block for block in blocks if block.strip()]

    @staticmethod
    def _describe_skill(skill: Skill) -> str:
        description = skill.SkillName or ""

        if skill.SkillLevel:
            description += f" ({skill.SkillLevel})"

        if skill.Evidence:
            description += f": {skill.Evidence}"

        return description
