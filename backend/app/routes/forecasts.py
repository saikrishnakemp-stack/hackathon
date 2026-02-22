from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Forecast, MenuItem, Location, ModelPerformance, WastePrediction
from app.schemas import ForecastCreate, ForecastResponse, ModelPerformanceResponse
from typing import List
from datetime import date

router = APIRouter()


@router.post("/", response_model=ForecastResponse)
async def create_forecast(forecast: ForecastCreate, db: Session = Depends(get_db)):
    """Create a forecast"""
    # Verify location and menu item exist
    location = db.query(Location).filter(Location.id == forecast.location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == forecast.menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    db_forecast = Forecast(**forecast.dict())
    db.add(db_forecast)
    db.commit()
    db.refresh(db_forecast)
    return db_forecast


@router.get("/location/{location_id}", response_model=List[ForecastResponse])
async def get_forecasts(
    location_id: int,
    start_date: date = Query(None),
    end_date: date = Query(None),
    db: Session = Depends(get_db)
):
    """Get forecasts for a location"""
    query = db.query(Forecast).filter(Forecast.location_id == location_id)
    
    if start_date:
        query = query.filter(Forecast.forecast_date >= start_date)
    if end_date:
        query = query.filter(Forecast.forecast_date <= end_date)
    
    forecast_rows = query.order_by(Forecast.forecast_date.desc()).all()
    if not forecast_rows:
        return []

    menu_item_ids = list({row.menu_item_id for row in forecast_rows})
    menu_items = db.query(MenuItem).filter(MenuItem.id.in_(menu_item_ids)).all()
    menu_name_by_id = {item.id: item.name for item in menu_items}
    ingredient_cost_by_id = {
        item.id: float(item.ingredient_cost) if item.ingredient_cost is not None else 0.0
        for item in menu_items
    }

    waste_query = db.query(WastePrediction).filter(WastePrediction.location_id == location_id)
    if start_date:
        waste_query = waste_query.filter(WastePrediction.recommendation_date >= start_date)
    if end_date:
        waste_query = waste_query.filter(WastePrediction.recommendation_date <= end_date)
    waste_rows = waste_query.all()

    waste_by_key = {
        (row.menu_item_id, row.recommendation_date): row
        for row in waste_rows
    }

    enriched_rows = []
    for row in forecast_rows:
        waste_row = waste_by_key.get((row.menu_item_id, row.forecast_date))
        waste_val = float(waste_row.estimated_waste_if_overprepared) if (waste_row and waste_row.estimated_waste_if_overprepared is not None) else None
        cost_val = None
        if waste_val is not None:
            cost_val = max(0.0, waste_val) * ingredient_cost_by_id.get(row.menu_item_id, 0.0)

        enriched_rows.append({
            'id': row.id,
            'location_id': row.location_id,
            'menu_item_id': row.menu_item_id,
            'menu_item_name': menu_name_by_id.get(row.menu_item_id),
            'forecast_date': row.forecast_date,
            'predicted_quantity': row.predicted_quantity,
            'confidence_interval_lower': row.confidence_interval_lower,
            'confidence_interval_upper': row.confidence_interval_upper,
            'model_used': row.model_used,
            'recommended_stock': waste_row.recommended_prep_quantity if waste_row else None,
            'waste_kg': waste_val,
            'cost_savings': cost_val,
            'created_at': row.created_at
        })

    return enriched_rows


@router.get("/item/{item_id}", response_model=List[ForecastResponse])
async def get_item_forecasts(item_id: int, db: Session = Depends(get_db)):
    """Get forecasts for a specific menu item"""
    forecasts = db.query(Forecast).filter(Forecast.menu_item_id == item_id).order_by(Forecast.forecast_date.desc()).all()
    return forecasts


@router.get("/{forecast_id}", response_model=ForecastResponse)
async def get_forecast(forecast_id: int, db: Session = Depends(get_db)):
    """Get specific forecast"""
    forecast = db.query(Forecast).filter(Forecast.id == forecast_id).first()
    if not forecast:
        raise HTTPException(status_code=404, detail="Forecast not found")
    return forecast


@router.get("/models/performance/{location_id}", response_model=List[ModelPerformanceResponse])
async def get_model_performance(location_id: int, db: Session = Depends(get_db)):
    """Get model performance metrics for a location"""
    performances = db.query(ModelPerformance).filter(
        ModelPerformance.location_id == location_id
    ).order_by(ModelPerformance.training_timestamp.desc()).all()
    return performances


@router.get("/models/best/{location_id}/{item_id}")
async def get_best_model(location_id: int, item_id: int, db: Session = Depends(get_db)):
    """Get the best performing model for a menu item"""
    performances = db.query(ModelPerformance).filter(
        ModelPerformance.location_id == location_id,
        ModelPerformance.menu_item_id == item_id
    ).order_by(ModelPerformance.validation_score.desc()).first()
    
    if not performances:
        raise HTTPException(status_code=404, detail="No model performance data found")
    
    return {
        "model_name": performances.model_name,
        "validation_score": performances.validation_score,
        "mae": performances.mae,
        "rmse": performances.rmse,
        "mape": performances.mape
    }


@router.delete("/{forecast_id}")
async def delete_forecast(forecast_id: int, db: Session = Depends(get_db)):
    """Delete forecast"""
    forecast = db.query(Forecast).filter(Forecast.id == forecast_id).first()
    if not forecast:
        raise HTTPException(status_code=404, detail="Forecast not found")
    
    db.delete(forecast)
    db.commit()
    return {"message": "Forecast deleted"}
