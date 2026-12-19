from datetime import datetime

from pydantic import BaseModel, Field


class ModelInfo(BaseModel):
    model: str = Field(description="Stored name: arima, prophet or seasonal_naive")
    label: str
    plain_label: str = Field(description="The name the model comparison page uses in chart legends and tables, such "
                                         "as 'Seasonal naive (same month last year)'")
    colour: str
    marker: str = Field(description="Marker shape in graphs, so lines differ by more than colour: 'o' circle, "
                                    "'s' square, '^' triangle")
    has_band: bool = Field(description="Whether the model gives an 80% band")
    is_model_shown: bool
    is_yardstick: bool = Field(description="The simple forecast a model must beat (seasonal naive), never shown as a "
                                           "forecast")


class SourceLink(BaseModel):
    label: str
    url: str


class DataSource(BaseModel):
    name: str
    gives: str = Field(description="What the project takes from it")
    via: str = Field(description="Where it comes from")
    links: list[SourceLink]


class PipelineRun(BaseModel):
    run_id: int
    finished_at: datetime
    data_last_month: str | None


class Meta(BaseModel):
    title: str
    data_files: str = Field(description="Which satellite extraction the results come from")
    first_month: str = Field(description="First real month")
    last_month: str = Field(description="Newest real month")
    first_forecast_month: str
    last_forecast_month: str
    horizon_months: int
    interval_width: float = Field(description="The share of real values a band should hold: 0.8 is an 80% band")
    model_shown: str
    models: list[ModelInfo] = Field(description="The model shown first")
    floor_margin_mm: float = Field(description="A month this close to its district's lowest real value is on the floor")
    grace_gap: list[str] = Field(description="First and last month between the GRACE and GRACE-FO missions")
    band_opacity: float = Field(description="How faint a model's 80% band is drawn, in its own colour (0 to 1)")
    last_run: PipelineRun | None = Field(description="The newest successful pipeline run: 'data last updated'")
    source_line: str
    notes: dict[str, str] = Field(description="Notes to show beside the results, by topic")
    datasets: list[str] = Field(description="The three datasets the project joins")
    sources: list[DataSource] = Field(description="Every data source, with links")


class District(BaseModel):
    district_id: int
    name: str
    gaul_code: str | None = Field(description="FAO GAUL code; empty while the v2 files are in use")
    area_km2: float
    boundary_mismatch: bool = Field(description="Map and PBS areas differ by more than 20%")


class MonthlySeries(BaseModel):
    district_id: int
    months: list[str]
    gws_mm: list[float | None]
    rain_mm: list[float | None]
    grace_gap: list[bool]
    gws_flag: list[str]
    rain_flag: list[str]
    on_floor: list[bool | None] = Field(description="Within the floor margin of the district's lowest real value, or "
                                                    "under it")


class ForecastSeries(BaseModel):
    district_id: int
    model: str
    is_model_shown: bool
    trained_until: str = Field(description="The last real month the model saw")
    run_at: datetime
    months: list[str]
    horizon_month: list[int]
    yhat_mm: list[float]
    lower_mm: list[float | None] = Field(description="80% band; empty for seasonal naive")
    upper_mm: list[float | None]
    below_floor: list[bool] = Field(description="Under the district's lowest real value: flagged, never changed")
    on_floor: list[bool | None] = Field(description="On the floor, as in MonthlySeries; for the model shown only")


class ModelScore(BaseModel):
    model: str
    score_mm: float = Field(description="RMSE in each district over every forecast of the group, averaged over "
                                        "the districts")
    mae_mm: float = Field(description="MAE in each district over every forecast of the group, averaged over the "
                                      "districts, the same way as score_mm")
    district_wins: int = Field(description="Districts where this model has the lowest RMSE")


class DistrictScore(BaseModel):
    district_id: int
    model: str
    rmse_mm: float = Field(description="RMSE over every forecast of the group in this district")
    mae_mm: float = Field(description="MAE over every forecast of the group in this district")


class CutoffGroup(BaseModel):
    group: str = Field(description="choosing (chose each model's setting) or reporting (accuracy reported)")
    used_for_tuning: bool
    cutoffs: list[str]
    first_forecast_month: str
    last_forecast_month: str
    districts: int
    models: list[ModelScore]
    by_district: list[DistrictScore] = Field(description="Each district's RMSE and MAE for every model, in "
                                                         "district_id order")


class YearAccuracy(BaseModel):
    horizon_year: int
    model: str
    median_rmse_mm: float = Field(description="The middle district's RMSE, reporting cut-offs")
    median_mae_mm: float
    coverage_pct: float | None = Field(description="Share of real values inside the 80% band; empty without a band")


class DistrictTrend(BaseModel):
    sen_slope_mm_per_year: float = Field(description="Sen's slope of groundwater storage (Seasonal Mann-Kendall)")
    mk_p_value: float = Field(description="p-value of the plain seasonal test, which is overconfident")
    trend: str = Field(description="increasing, decreasing or no trend from the plain test, kept for reference")
    significant: bool = Field(description="Plain p-value below 0.05")
    corrected_p_value: float = Field(description="p-value of the corrected seasonal test (Hirsch and Slack), which "
                                                 "allows for neighbouring months being alike")
    corrected_trend: str = Field(description="The label the dashboard shows: decreasing or increasing when the "
                                             "corrected p-value is below 0.05, by the sign of Sen's slope, otherwise "
                                             "no trend (see notes.trend)")
    line_start_mm: float = Field(description="The trend line at the first month: the stored slope through the median "
                                             "value at the median month, as pymannkendall draws it")
    line_end_mm: float = Field(description="The trend line at the newest month")


class DataQuality(BaseModel):
    months: int
    missing_groundwater: int
    missing_rainfall: int
    flagged_months: int = Field(description="Months whose groundwater or rainfall the cleaning step flagged")
    grace_gap_months: int = Field(description="Months between the GRACE and GRACE-FO missions")


class DistrictDemand(BaseModel):
    population_2023: int
    tubewells_total: int
    pop_density_per_km2: float
    tubewells_per_100_km2: float
    pct_individually_owned: float | None = Field(description="Empty where PBS has no figure; never zero")
    tubewells_estimated: bool = Field(description="PBS has no count: estimated and flagged")
    shares_pbs_figures_with: str | None = Field(description="The districts PBS counts as one, such as 'Lehri+Sibi'")


class DistrictData(BaseModel):
    district_id: int
    name: str
    boundary_mismatch: bool = Field(description="Map and PBS areas differ by more than 20%")
    latest_mm: float = Field(description="Groundwater storage in the newest month, mm")
    last_12_months_mm: float = Field(description="The average of the newest 12 months")
    long_term_mm: float = Field(description="The average of every whole 12-month period ending in the same calendar "
                                            "month, the newest included")
    difference_mm: float = Field(description="The newest 12 months minus the long-term average: below 0 is below it")
    below_long_term: bool
    trend: DistrictTrend
    floor_mm: float = Field(description="The district's lowest real value")
    floor_months: int = Field(description="Real months within the floor margin of the lowest value, or under it")
    quality: DataQuality
    demand: DistrictDemand
    notes: list[str] = Field(description="What the district's figures mean, where PBS counts it differently")


class Dataset(BaseModel):
    latest_month: str
    latest_period: list[str] = Field(description="First and last of the newest 12 months")
    long_term_period: list[str] = Field(description="First and last month of the 12-month periods averaged")
    long_term_years: int = Field(description="How many 12-month periods the long-term average holds")
    below_long_term: int = Field(description="Districts whose newest 12 months are below their long-term average")
    districts: list[DistrictData] = Field(description="In district_id order")


class ReliableHorizon(BaseModel):
    horizon_months: int = Field(description="H: the months ahead, counted from month 1, before the first block that "
                                            "fails a rule on either group of cut-offs")
    block_months: int = Field(description="Months in one block")
    min_districts: int = Field(description="Rule (a): districts where the model shown must have a lower RMSE than "
                                           "seasonal naive; a tie is no win")
    min_coverage_pct: int = Field(description="Rule (b): share of real values the 80% band must hold")
    reason: str = Field(description="Why H ends where it does")


class ModelComparison(BaseModel):
    groups: list[CutoffGroup] = Field(description="The choosing cut-offs first")
    by_horizon_year: list[YearAccuracy]
    verdict: str = Field(description="What the reporting cut-offs show about the model shown")
    choice_check: str = Field(description="Whether the choosing cut-offs back the model shown")
    reliable_horizon: ReliableHorizon
