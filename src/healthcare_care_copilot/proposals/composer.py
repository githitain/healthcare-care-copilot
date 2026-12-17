from pathlib import Path
from uuid import UUID, uuid4

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.proposals.render_pdf import markdown_to_pdf
from healthcare_care_copilot.schemas.match import MatchResponse

TEMPLATE = """# Care Navigation Proposal (Draft)

**Proposal ID:** {proposal_id}  
**Match ID:** {match_id}  
**Specialty suggested:** {specialty} (confidence {confidence:.0%})  
**Data snapshot:** {snapshot_id}

## Your constraints

- **Location pincode:** {pincode}
- **Search radius:** {radius} km
- **Consult budget:** ₹{budget_min:.0f} – ₹{budget_max:.0f}
- **Insurance:** {insurer}

## Recommended providers

{providers_section}

## Recommended facilities

{facilities_section}

## Disclaimer

{disclaimer}
"""


def _format_providers(match: MatchResponse) -> str:
    if not match.providers:
        return "_No providers matched current constraints._"
    lines = []
    for p in match.providers:
        net = "in-network" if p.in_network else "not listed in-network"
        lines.append(
            f"### #{p.rank} {p.full_name} ({p.provider_id})\n"
            f"- Specialty: {p.specialty_primary}\n"
            f"- Consult fee: ₹{p.consult_fee_inr:.0f}\n"
            f"- Distance: {p.distance_km} km\n"
            f"- Network: {net}\n"
            f"- Why: {p.why}\n"
        )
    return "\n".join(lines)


def _format_facilities(match: MatchResponse) -> str:
    if not match.facilities:
        return "_No facilities in radius._"
    lines = []
    for f in match.facilities:
        pkg = ""
        if f.package_min_inr is not None:
            pkg = f"₹{f.package_min_inr:.0f} – ₹{f.package_max_inr:.0f}"
        lines.append(
            f"### #{f.rank} {f.name} ({f.facility_id})\n"
            f"- Type: {f.facility_type}\n"
            f"- Distance: {f.distance_km} km\n"
            f"- Package band: {pkg or 'N/A'}\n"
            f"- Why: {f.why}\n"
        )
    return "\n".join(lines)


def write_proposal_markdown(match: MatchResponse) -> tuple[UUID, Path, Path | None]:
    settings = get_settings()
    proposal_id = uuid4()
    c = match.constraints
    body = TEMPLATE.format(
        proposal_id=proposal_id,
        match_id=match.match_id,
        specialty=match.predicted_specialty,
        confidence=match.specialty_confidence,
        snapshot_id=match.data_snapshot_id,
        pincode=c.get("pincode", ""),
        radius=c.get("max_radius_km", ""),
        budget_min=0,
        budget_max=c.get("budget_max_inr", 0),
        insurer=c.get("insurer_code") or "Not specified",
        providers_section=_format_providers(match),
        facilities_section=_format_facilities(match),
        disclaimer=match.disclaimer,
    )
    out_dir = settings.proposals_dir
    path = out_dir / f"{proposal_id}.md"
    path.write_text(body, encoding="utf-8")
    pdf_path = out_dir / f"{proposal_id}.pdf"
    pdf_ok = markdown_to_pdf(path, pdf_path)
    return proposal_id, path, pdf_path if pdf_ok else None