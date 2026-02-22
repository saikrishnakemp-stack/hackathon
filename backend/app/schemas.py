from pydantic import BaseModel, ConfigDict
from datetime import datetime, date
from typing import Optional, List


class LocationBase(BaseModel):
    name: str
    city: str
    country: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class LocationCreate(LocationBase):
    pass


class LocationResponse(LocationBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MenuItemBase(BaseModel):
    name: str
    category: Optional[str] = None
    ingredient_cost: Optional[float] = None


class MenuItemCreate(MenuItemBase):
    location_id: int


class MenuItemResponse(MenuItemBase):
    id: int
    location_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SalesDataBase(BaseModel):
    quantity_sold: int
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    weather_condition: Optional[str] = None
    day_of_week: Optional[int] = None
    is_holiday: int = 0
    is_weekend: int = 0


class SalesDataCreate(SalesDataBase):
    location_id: int
    menu_item_id: int
    date: date


class SalesDataResponse(SalesDataBase):
    id: int
    location_id: int
    menu_item_id: int
    date: date
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ForecastBase(BaseModel):
    predicted_quantity: float
    confidence_interval_lower: Optional[float] = None
    confidence_interval_upper: Optional[float] = None
    model_used: str


class ForecastCreate(ForecastBase):
    location_id: int
    menu_item_id: int
    forecast_date: date


class ForecastResponse(ForecastBase):
    id: int
    location_id: int
    menu_item_id: int
    forecast_date: date
    menu_item_name: Optional[str] = None
    recommended_stock: Optional[float] = None
    waste_kg: Optional[float] = None
    cost_savings: Optional[float] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ModelPerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
    
    id: int
    location_id: int
    menu_item_id: int
    model_name: str
    mae: Optional[float] = None
    rmse: Optional[float] = None
    mape: Optional[float] = None
    validation_score: Optional[float] = None
    artifact_path: Optional[str] = None
    scaler_path: Optional[str] = None
    feature_names: Optional[list] = None
    params_json: Optional[dict] = None
    training_timestamp: datetime


class WastePredictionResponse(BaseModel):
    id: int
    location_id: int
    menu_item_id: int
    recommendation_date: date
    predicted_demand: float
    recommended_prep_quantity: float
    estimated_waste_if_overprepared: Optional[float] = None
    estimated_cost_savings: Optional[float] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CSVUploadResponse(BaseModel):
    status: str
    message: str
    records_processed: int
    errors: Optional[List[str]] = []


class ForecastRequest(BaseModel):
    location_id: int
    menu_item_id: int
    date: date
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    weather_condition: Optional[str] = None


class DashboardSummary(BaseModel):
    location_id: int
    total_menu_items: int
    forecasts_today: int
    avg_waste_reduction_potential: float
    best_performing_model: str
    last_training_time: Optional[datetime] = None
