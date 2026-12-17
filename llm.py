import httpx

from healthcare_care_copilot.core.settings import get_settings


def ollama_generate(prompt: str, model: str = "llama3.2") -> str | None:
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, json={"model": model, "prompt": prompt, "stream": False})
            if r.status_code == 200:
                return r.json().get("response", "").strip()
    except Exception:
        return None
    return None


def grounded_explanation(facts_json: str) -> str:
    prompt = (
        "Rewrite the following structured match facts into 3 short patient-friendly sentences. "
        "Do not add providers, fees, or distances not present in the facts.\n\n"
        f"{facts_json}"
    )
    out = ollama_generate(prompt)
    if out:
        return out
    return "See ranked providers and facilities in the proposal for details grounded in our directory."