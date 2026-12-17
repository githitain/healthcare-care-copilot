import logging

from langchain_ollama import ChatOllama
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser

from healthcare_care_copilot.core.settings import get_settings

logger = logging.getLogger(__name__)

GROUNDED_EXPLANATION_PROMPT = PromptTemplate(
    input_variables=["facts_json"],
    template=(
        "Rewrite the following structured match facts into "
        "3 short patient-friendly sentences. "
        "Do not add providers, fees, or distances not present "
        "in the facts.\n\n"
        "{facts_json}"
    ),
)


def build_grounded_chain(model: str = "llama3.2"):
    settings = get_settings()

    llm = ChatOllama(
        model=model,
        base_url=settings.ollama_base_url,
        temperature=0,
    )

    chain = (
        GROUNDED_EXPLANATION_PROMPT
        | llm
        | StrOutputParser()
    )

    return chain


def debug_grounded_explanation(
    facts_json: str,
    model: str = "llama3.2",
) -> dict:
    rendered_prompt = GROUNDED_EXPLANATION_PROMPT.format(
        facts_json=facts_json
    )

    try:
        chain = build_grounded_chain(model=model)
        output = chain.invoke({"facts_json": facts_json})

        return {
            "status": "success",
            "model": model,
            "prompt_template": GROUNDED_EXPLANATION_PROMPT.template,
            "rendered_prompt": rendered_prompt,
            "output": output,
        }

    except Exception as exc:
        logger.exception("LangChain LLM call failed")

        return {
            "status": "error",
            "model": model,
            "prompt_template": GROUNDED_EXPLANATION_PROMPT.template,
            "rendered_prompt": rendered_prompt,
            "output": str(exc),
        }


def grounded_explanation(facts_json: str) -> str:
    result = debug_grounded_explanation(facts_json)

    if result["status"] == "success" and result["output"]:
        return result["output"]

    return (
        "See ranked providers and facilities in the proposal "
        "for details grounded in our directory."
    )