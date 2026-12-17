from uuid import uuid4

import pandas as pd

from healthcare_care_copilot.domain.care_request import CareRequest
from healthcare_care_copilot.geo.distance import add_distance_km, resolve_patient_location
from healthcare_care_copilot.hf.cross_encoder import score_pairs
from healthcare_care_copilot.match.data_store import GoldenRecordStore, get_store
from healthcare_care_copilot.nlp.safety_gate import evaluate_safety
from healthcare_care_copilot.nlp.specialty_classifier import predict_specialty
from healthcare_care_copilot.pricing.filters import filter_consult_budget
from healthcare_care_copilot.rank.rule_ranker import combine_score
from healthcare_care_copilot.schemas.match import MatchResponse, RankedFacility, RankedProvider
from healthcare_care_copilot.vectorstore.faiss_store import semantic_scores_for_providers


def _clinical_fit(row: pd.Series, specialty: str) -> float:
    if str(row.get("specialty_primary", "")).lower() == specialty.lower():
        return 1.0
    specs = str(row.get("specialties", "")).lower()
    return 0.7 if specialty.lower() in specs else 0.4


def _in_network(
    network: pd.DataFrame, insurer: str | None, provider_id: str, facility_id: str | None = None
) -> bool:
    if not insurer:
        return False
    sub = network[network["insurer_code"].astype(str) == insurer]
    if facility_id:
        return ((sub["provider_id"] == provider_id) | (sub["facility_id"] == facility_id)).any()
    return (sub["provider_id"] == provider_id).any()


class MatchPipeline:
    def __init__(self, store: GoldenRecordStore | None = None):
        self.store = store or get_store()

    def run(self, req: CareRequest, snapshot_id: str) -> MatchResponse:
        safety = evaluate_safety(req.complaint_text)
        if safety.blocked:
            return MatchResponse(
                match_id=uuid4(),
                status="emergency_blocked",
                safety_label=safety.label,
                predicted_specialty="N/A",
                specialty_confidence=1.0,
                constraints={},
                providers=[],
                facilities=[],
                data_snapshot_id=snapshot_id,
            )

        spec = predict_specialty(req.complaint_text)
        patient_lat, patient_lon, _city = resolve_patient_location(
            req.pincode, self.store.pincode_centroids
        )

        prov = self.store.providers.copy()
        prov = prov[prov["specialty_primary"].astype(str).str.lower() == spec.specialty.lower()]
        if prov.empty:
            prov = self.store.providers.copy()
            prov = prov[prov["specialty_primary"].notna()]

        prov = add_distance_km(prov, patient_lat, patient_lon)
        prov = prov[prov["distance_km"] <= req.max_radius_km]
        strict = req.mode == "strict"
        prov = filter_consult_budget(
            prov, req.budget_consult_min_inr, req.budget_consult_max_inr, strict=strict
        )

        relax_suggested = None
        if prov.empty and req.relax_consent:
            from healthcare_care_copilot.pricing.relax_policy import relaxed_request

            req2 = relaxed_request(req, budget=True, radius=True)
            return self.run(req2, snapshot_id)

        if prov.empty:
            relax_suggested = {
                "message": "No providers match constraints.",
                "options": [
                    {"type": "budget", "suggested_max_inr": req.budget_consult_max_inr * 1.1},
                    {"type": "radius", "suggested_max_radius_km": req.max_radius_km + 5},
                ],
            }

        cross_scores = score_pairs(req.complaint_text, prov["bio_text"].astype(str).tolist())
        try:
            sem_map = semantic_scores_for_providers(
                req.complaint_text, prov["provider_id"].astype(str).tolist()
            )
        except Exception:
            sem_map = {}
        prov = prov.copy()
        prov["cross_score"] = cross_scores
        prov["semantic_fit"] = prov["provider_id"].astype(str).map(lambda x: sem_map.get(x, 0.5))
        prov["clinical_fit"] = prov.apply(
            lambda r: max(
                float(r["semantic_fit"]),
                _clinical_fit(r, spec.specialty),
            ),
            axis=1,
        )
        prov["in_network"] = prov.apply(
            lambda r: _in_network(self.store.insurer_network, req.insurer_code, r["provider_id"]),
            axis=1,
        )
        prov["final_score"] = prov.apply(
            lambda r: combine_score(
                float(r["clinical_fit"]),
                float(r["cross_score"]),
                float(r["distance_km"]),
                req.max_radius_km,
                float(r["consult_fee_inr"]),
                req.budget_consult_min_inr,
                req.budget_consult_max_inr,
                bool(r["in_network"]),
                req.preference.value,
            ),
            axis=1,
        )
        prov = prov.sort_values("final_score", ascending=False).head(5)

        fac = add_distance_km(self.store.facilities.copy(), patient_lat, patient_lon)
        fac = fac[fac["distance_km"] <= req.max_radius_km]
        fac = fac.copy()
        fac["in_network"] = fac.apply(
            lambda r: _in_network(self.store.insurer_network, req.insurer_code, "", r["facility_id"]),
            axis=1,
        )
        fac = fac.sort_values("distance_km").head(3)

        ranked_providers: list[RankedProvider] = []
        for i, (_, row) in enumerate(prov.iterrows(), start=1):
            why = (
                f"{spec.specialty} match; {row['distance_km']:.1f} km; "
                f"fee ₹{row['consult_fee_inr']:.0f}"
            )
            ranked_providers.append(
                RankedProvider(
                    rank=i,
                    provider_id=str(row["provider_id"]),
                    full_name=str(row["full_name"]),
                    specialty_primary=str(row["specialty_primary"]),
                    consult_fee_inr=float(row["consult_fee_inr"]),
                    distance_km=round(float(row["distance_km"]), 2),
                    in_network=bool(row["in_network"]),
                    scores={
                        "final": round(float(row["final_score"]), 4),
                        "cross": round(float(row["cross_score"]), 4),
                    },
                    why=why,
                    citations=[f"provider_id:{row['provider_id']}", "tariff_version:2025-11"],
                )
            )

        ranked_facilities: list[RankedFacility] = []
        for i, (_, row) in enumerate(fac.iterrows(), start=1):
            pkg = self.store.facility_packages[
                self.store.facility_packages["facility_id"] == row["facility_id"]
            ]
            pmin = float(pkg["package_min_inr"].min()) if not pkg.empty else None
            pmax = float(pkg["package_max_inr"].max()) if not pkg.empty else None
            ranked_facilities.append(
                RankedFacility(
                    rank=i,
                    facility_id=str(row["facility_id"]),
                    name=str(row["name"]),
                    facility_type=str(row["facility_type"]),
                    package_min_inr=pmin,
                    package_max_inr=pmax,
                    distance_km=round(float(row["distance_km"]), 2),
                    in_network=bool(row["in_network"]),
                    scores={"distance": round(1 - row["distance_km"] / req.max_radius_km, 4)},
                    why=f"Within {req.max_radius_km} km",
                    citations=[f"facility_id:{row['facility_id']}"],
                )
            )

        return MatchResponse(
            match_id=uuid4(),
            status="hitl_pending" if ranked_providers else "no_candidates",
            safety_label=safety.label,
            predicted_specialty=spec.specialty,
            specialty_confidence=spec.confidence,
            constraints={
                "max_radius_km": req.max_radius_km,
                "budget_max_inr": req.budget_consult_max_inr,
                "pincode": req.pincode,
                "insurer_code": req.insurer_code,
            },
            providers=ranked_providers,
            facilities=ranked_facilities,
            relax_suggested=relax_suggested,
            data_snapshot_id=snapshot_id,
        )