from sqlalchemy import Column, Integer, String, Float, DateTime, Date, ForeignKey, JSON, Index
from sqlalchemy.orm import DeclarativeBase
from datetime import datetime
from app.utils.timezone import ist_now_naive

class Base(DeclarativeBase):
    pass


class Location(Base):
    """Restaurant/Cafeteria location"""
    __tablename__ = "locations"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    city = Column(String(100), nullable=False)
    country = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=ist_now_naive)


class MenuItem(Base):
    """Menu items for the location"""
    __tablename__ = "menu_items"
    
    id = Column(Integer, primary_key=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=True)  # e.g., Main, Side, Dessert
    ingredient_cost = Column(Float, nullable=True)
    created_at = Column(DateTime, default=ist_now_naive)


class SalesData(Base):
    """Historical sales/consumption data"""
    __tablename__ = "sales_data"
    
    id = Column(Integer, primary_key=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    date = Column(Date, nullable=False)
    quantity_sold = Column(Integer, nullable=False)
    temperature = Column(Float, nullable=True)  # avg temp for the day
    humidity = Column(Float, nullable=True)
    weather_condition = Column(String(50), nullable=True)  # Sunny, Rainy, Cloudy, etc.
    day_of_week = Column(Integer, nullable=True)  # 0-6
    is_holiday = Column(Integer, default=0)  # binary flag
    is_weekend = Column(Integer, default=0)  # binary flag
    created_at = Column(DateTime, default=ist_now_naive)
    
    __table_args__ = (
        Index('idx_location_date', 'location_id', 'date'),
        Index('idx_location_item_date', 'location_id', 'menu_item_id', 'date'),
    )


class Forecast(Base):
    """Forecasted demand for menu items"""
    __tablename__ = "forecasts"
    
    id = Column(Integer, primary_key=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    forecast_date = Column(Date, nullable=False)
    predicted_quantity = Column(Float, nullable=False)
    confidence_interval_lower = Column(Float, nullable=True)
    confidence_interval_upper = Column(Float, nullable=True)
    model_used = Column(String(50), nullable=False)  # xgboost, sarimax, lstm
    created_at = Column(DateTime, default=ist_now_naive)


class ModelPerformance(Base):
    """Track model performance metrics"""
    __tablename__ = "model_performance"
    
    id = Column(Integer, primary_key=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    model_name = Column(String(50), nullable=False)  # xgboost, sarimax, lstm
    mae = Column(Float, nullable=True)  # Mean Absolute Error
    rmse = Column(Float, nullable=True)  # Root Mean Squared Error
    mape = Column(Float, nullable=True)  # Mean Absolute Percentage Error
    validation_score = Column(Float, nullable=True)
    artifact_path = Column(String(500), nullable=True)
    scaler_path = Column(String(500), nullable=True)
    feature_names = Column(JSON, nullable=True)
    params_json = Column(JSON, nullable=True)
    training_timestamp = Column(DateTime, default=ist_now_naive)
    
    __table_args__ = (
        Index('idx_location_item_model', 'location_id', 'menu_item_id', 'model_name'),
    )


class WastePrediction(Base):
    """Predicted waste and inventory recommendations"""
    __tablename__ = "waste_predictions"
    
    id = Column(Integer, primary_key=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    recommendation_date = Column(Date, nullable=False)
    predicted_demand = Column(Float, nullable=False)
    recommended_prep_quantity = Column(Float, nullable=False)
    estimated_waste_if_overprepared = Column(Float, nullable=True)
    estimated_cost_savings = Column(Float, nullable=True)
    created_at = Column(DateTime, default=ist_now_naive)
