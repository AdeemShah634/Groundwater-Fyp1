# The fields in each API answer.

from pydantic import BaseModel, Field


class ModelInfo(BaseModel):
    model: str = Field(description="Stored name: arima, prophet or seasonal_naive")
    label: str
    plain_label: str = Field(description="Longer name for chart legends and tables")
    colour: str
    marker: str = Field(description="Point shape in charts: 'o' circle, 's' square, '^' triangle")
    has_band: bool = Field(description="Whether the model gives an 80% band")
    is_model_shown: bool
    is_yardstick: bool = Field(description="The simple forecast a model must beat")


class Meta(BaseModel):
    title: str
    first_month: str = Field(description="First real month")
    last_month: str = Field(description="Newest real month")
    horizon_months: int = Field(description="Months forecast ahead")
    interval_width: float = Field(description="0.8 means an 80% band")
    models: list[ModelInfo] = Field(description="The model shown first")
    grace_gap: list[str] = Field(description="First and last month without GRACE measurements")
    band_opacity: float = Field(description="How faint the band is drawn, 0 to 1")
    datasets: list[str]


class District(BaseModel):
    district_id: int
    name: str
    gaul_code: str = Field(description="FAO GAUL code")
    area_km2: float


class MonthlySeries(BaseModel):
    months: list[str]
    gws_mm: list[float | None] = Field(description="Stored groundwater")
    rain_mm: list[float | None]
    grace_gap: list[bool]
    on_floor: list[bool | None] = Field(description="Close to the district's lowest value")


class ForecastSeries(BaseModel):
    months: list[str]
    yhat_mm: list[float] = Field(description="The forecast")
    lower_mm: list[float | None] = Field(description="80% band; empty for seasonal naive")
    upper_mm: list[float | None]
    below_floor: list[bool] = Field(description="Below the district's lowest real value")
    on_floor: list[bool | None] = Field(description="Close to the lowest value; for the model shown only")


class ModelScore(BaseModel):
    model: str
    score_mm: float = Field(description="Average RMSE of the 35 districts")
    mae_mm: float = Field(description="Average MAE of the 35 districts")
    district_wins: int = Field(description="Districts where this model has the lowest RMSE")


class CutoffGroup(BaseModel):
    group: str = Field(description="choosing or reporting")
    used_for_tuning: bool = Field(description="True for the dates that chose the settings")
    cutoffs: list[str] = Field(description="The test dates")
    districts: int
    models: list[ModelScore]


class YearAccuracy(BaseModel):
    horizon_year: int
    model: str
    median_rmse_mm: float = Field(description="RMSE of the middle district")
    coverage_pct: float | None = Field(description="Share of real values inside the 80% band")


class DistrictTrend(BaseModel):
    sen_slope_mm_per_year: float = Field(description="Sen's slope of groundwater")
    line_start_mm: float = Field(description="Trend line at the first month")
    line_end_mm: float = Field(description="Trend line at the newest month")


class DataQuality(BaseModel):
    months: int
    missing_groundwater: int
    missing_rainfall: int


class DistrictDemand(BaseModel):
    population_2023: int
    tubewells_total: int
    tubewells_estimated: bool


class DistrictData(BaseModel):
    district_id: int
    name: str
    latest_mm: float = Field(description="Groundwater in the newest month")
    difference_mm: float = Field(description="Last 12 months minus the long-term average")
    below_long_term: bool
    trend: DistrictTrend
    floor_mm: float = Field(description="Lowest real value")
    quality: DataQuality
    demand: DistrictDemand
    notes: list[str]


class Dataset(BaseModel):
    latest_month: str
    below_long_term: int = Field(description="Number of districts below their long-term average")
    districts: list[DistrictData]


class ReliableHorizon(BaseModel):
    horizon_months: int = Field(description="H: months ahead that pass both rules")
    min_districts: int = Field(description="Rule a: districts where ARIMA must beat seasonal naive")
    min_coverage_pct: int = Field(description="Rule b: share of real values the 80% band must hold")


class ModelComparison(BaseModel):
    groups: list[CutoffGroup]
    by_horizon_year: list[YearAccuracy]
    reliable_horizon: ReliableHorizon
