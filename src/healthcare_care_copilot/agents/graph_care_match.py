from __future__ import annotations

from healthcare_care_copilot.domain.care_request import CareRequest
from healthcare_care_copilot.hf.pii_detector import redact_pii
from healthcare_care_copilot.hf.referral_ner import extract_referral_entities
from healthcare_care_copilot.nlp.safety_gate import evaluate_safety
from healthcare_care_copilot.nlp.specialty_classifier import predict_specialty
from healthcare_care_copilot.schemas.match import MatchRequest
from healthcare_care_copilot.services.match_service import MatchService

try:
    from langgraph.graph import END, StateGraph

    LANGGRAPH = True
except ImportError:
    LANGGRAPH = False

from healthcare_care_copilot.agents.state import CareGraphState


def _node_intake(state: CareGraphState) -> CareGraphState:
    intake = state.get("intake") or {}
    text = redact_pii(str(intake.get("complaint_text", "")))
    state["intake"] = {**intake, "complaint_text": text}
    return state


def _node_safety(state: CareGraphState) -> CareGraphState:
    text = state["intake"]["complaint_text"]
    safety = evaluate_safety(text)
    state["safety_label"] = safety.label
    state["blocked"] = safety.blocked
    if safety.blocked:
        state["match_result"] = {
            "status": "emergency_blocked",
            "safety_label": safety.label,
            "message": "Please use emergency services or a crisis helpline. No provider ranking performed.",
        }
        state["hitl_status"] = "not_applicable"
    return state


def _node_classify(state: CareGraphState) -> CareGraphState:
    text = state["intake"]["complaint_text"]
    if state["intake"].get("referral_text"):
        ents = extract_referral_entities(state["intake"]["referral_text"])
        state["referral_entities"] = [{"label": e.label, "text": e.text} for e in ents]
        for e in ents:
            if e.label == "specialty_hint":
                state["specialty"] = e.text
                state["specialty_confidence"] = 0.75
                return state
    spec = predict_specialty(text)
    state["specialty"] = spec.specialty
    state["specialty_confidence"] = spec.confidence
    return state


def _node_match(state: CareGraphState) -> CareGraphState:
    req = MatchRequest(**state["intake"])
    result = MatchService().create_match(req)
    state["match_result"] = result.model_dump(mode="json")
    state["proposal_id"] = str(result.proposal_id) if result.proposal_id else None
    state["hitl_status"] = "pending"
    return state


def _node_hitl(state: CareGraphState) -> CareGraphState:
    if state.get("hitl_status") != "approved":
        state["hitl_status"] = "pending"
    return state


def build_graph():
    if not LANGGRAPH:
        return None
    g = StateGraph(CareGraphState)
    g.add_node("intake", _node_intake)
    g.add_node("safety", _node_safety)
    g.add_node("classify", _node_classify)
    g.add_node("match", _node_match)
    g.add_node("hitl", _node_hitl)

    g.set_entry_point("intake")
    g.add_edge("intake", "safety")

    def route_safety(state: CareGraphState):
        return END if state.get("blocked") else "classify"

    g.add_conditional_edges("safety", route_safety)
    g.add_edge("classify", "match")
    g.add_edge("match", "hitl")
    g.add_edge("hitl", END)
    return g.compile()


def run_care_graph(req: CareRequest, care_request_id: str | None = None) -> dict:
    compiled = build_graph()
    intake = req.model_dump()
    if not compiled:
        result = MatchService().create_match(req)
        return {
            "care_request_id": care_request_id,
            "blocked": False,
            "match_result": result.model_dump(mode="json"),
            "proposal_id": str(result.proposal_id) if result.proposal_id else None,
        }
    state: CareGraphState = {"intake": intake, "care_request_id": care_request_id, "errors": []}
    out = compiled.invoke(state)
    return dict(out)