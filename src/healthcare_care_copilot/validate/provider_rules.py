import pandera.pandas as pa
from pandera.typing import Series


class ProvidersSchema(pa.DataFrameModel):
    provider_id: Series[str] = pa.Field(unique=True)
    full_name: Series[str]
    specialty_primary: Series[str]
    consult_fee_inr: Series[float] = pa.Field(ge=0, nullable=True)
    lat: Series[float]
    lon: Series[float]
    active: Series[bool] = pa.Field(nullable=True)