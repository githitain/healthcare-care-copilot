import json

from healthcare_care_copilot.hf.pii_detector import redact_pii


def summarize_match_facts(match_dict: dict) -> str:
    """Template summary; HF BART optional when enable_hf."""
    from healthcare_care_copilot.core.settings import get_settings

    settings = get_settings()
    safe = redact_pii(json.dumps(match_dict, default=str)[:2000])
    if settings.enable_hf:
        try:
            from transformers import pipeline

            summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
            text = summarizer(safe[:1024], max_length=120, min_length=30, do_sample=False)[0][
                "summary_text"
            ]
            return text
        except Exception:
            pass
    providers = match_dict.get("providers") or []
    if not providers:
        return "No providers matched the given location and budget constraints."
    p0 = providers[0]
    return (
        f"Top match: {p0.get('full_name')} ({p0.get('provider_id')}) at "
        f"₹{p0.get('consult_fee_inr')} and {p0.get('distance_km')} km."
    )