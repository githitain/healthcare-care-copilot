import pandas as pd


def provider_documents(providers: pd.DataFrame) -> list[dict]:
    docs = []
    for _, row in providers.iterrows():
        text = (
            f"{row['full_name']} {row['specialty_primary']} {row.get('specialties', '')} "
            f"{row.get('bio_text', '')}"
        )
        docs.append(
            {
                "entity_type": "provider",
                "entity_id": str(row["provider_id"]),
                "text": text.strip(),
                "specialty": str(row["specialty_primary"]),
            }
        )
    return docs


def facility_documents(facilities: pd.DataFrame) -> list[dict]:
    docs = []
    for _, row in facilities.iterrows():
        text = f"{row['name']} {row['facility_type']} {row.get('capabilities', '')}"
        docs.append(
            {
                "entity_type": "facility",
                "entity_id": str(row["facility_id"]),
                "text": text.strip(),
                "specialty": "",
            }
        )
    return docs