import json

from healthcare_care_copilot.rag.llm import (
    debug_grounded_explanation,
)

facts = {
    "providers": [
        {
            "name": "Sample Orthopedic Clinic",
            "specialty": "Orthopedics",
            "consultation_fee": 500,
        }
    ],
    "facilities": [],
}

facts_json = json.dumps(facts)

print("Starting LLM debug...")

result = debug_grounded_explanation(facts_json)

print("\n--- DEBUG STATUS ---")
print(result["status"])

print("\n--- MODEL ---")
print(result["model"])

print("\n--- RENDERED PROMPT ---")
print(result["rendered_prompt"])

print("\n--- LLM OUTPUT / ERROR ---")
print(result["output"])