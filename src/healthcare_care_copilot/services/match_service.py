import json

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.domain.care_request import CareRequest
from healthcare_care_copilot.hf.summarizer import summarize_match_facts
from healthcare_care_copilot.match.pipeline import MatchPipeline
from healthcare_care_copilot.persistence.repositories import (
    save_match_result,
    save_proposal_record,
)
from healthcare_care_copilot.proposals.composer import write_proposal_markdown
from healthcare_care_copilot.rag.llm import grounded_explanation
from healthcare_care_copilot.schemas.match import MatchResponse


class MatchService:
    def __init__(self, pipeline: MatchPipeline | None = None):
        self.pipeline = pipeline or MatchPipeline()
        self.settings = get_settings()

    def create_match(self, req: CareRequest, care_request_id: str | None = None) -> MatchResponse:
        result = self.pipeline.run(req, snapshot_id=self.settings.data_snapshot_id)
        if result.providers or result.facilities:
            proposal_id, md_path, pdf_path = write_proposal_markdown(result)
            result.proposal_id = proposal_id
            result.proposal_markdown_path = str(md_path)
            save_proposal_record(str(proposal_id), str(result.match_id), str(md_path), str(pdf_path) if pdf_path else None)
            narrative = summarize_match_facts(result.model_dump(mode="json"))
            grounded = grounded_explanation(json.dumps(result.model_dump(mode="json"), default=str)[:1500])
            result.constraints = {
                **result.constraints,
                "summary": narrative,
                "explanation": grounded,
            }
        save_match_result(result, care_request_id=care_request_id)
        return result