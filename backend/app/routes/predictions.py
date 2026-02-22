from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Location, MenuItem, SalesData, Forecast, ModelPerformance, WastePrediction
from app.services.forecasting import ForecastingService
from app.services.weather import WeatherService
from app.services.model_selection import ModelSelector
from app.ml.model_orchestrator import ModelOrchestrator
from app.utils.processors import DataProcessor
from app.utils.timezone import ist_today
from datetime import date, datetime, timedelta
from typing import List, Dict, Any
import pandas as pd
import logging
import numpy as np

logger = logging.getLogger(__name__)
router = APIRouter()
forecasting_service = ForecastingService()
weather_service = WeatherService()
orchestrator = ModelOrchestrator()
CO2_PER_WASTE_UNIT = 2.5


def _build_features_for_date(
    sales_df: pd.DataFrame,
    prediction_date: date,
    location: Location,
    weather_service_obj: WeatherService
) -> Dict[str, Any]:
    df = sales_df.copy()
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')

    df = DataProcessor.create_time_features(df)
    df = DataProcessor.create_rolling_features(df, window=7)
    df = DataProcessor.create_lag_features(df, lags=[1, 7, 14])
    df = DataProcessor.handle_missing_values(df, strategy='interpolate')

    pred_ts = pd.Timestamp(prediction_date)
    pred_row = pd.DataFrame([{'date': pred_ts}])
    pred_row = DataProcessor.create_time_features(pred_row)

    # Historical derived values (latest known rolling/lag values)
    for col in df.columns:
        if col.startswith('rolling_') or col.startswith('lag_'):
            pred_row[col] = df[col].iloc[-1]

    # Weather features (current/forecast fallback)
    current_weather = weather_service_obj.get_current_weather(
        latitude=location.latitude,
        longitude=location.longitude,
        city=location.city
    )
    if current_weather.get('status') == 'success':
        w = current_weather.get('weather', {})
        pred_row['temperature'] = w.get('temperature')
        pred_row['humidity'] = w.get('humidity')
    else:
        pred_row['temperature'] = df['temperature'].iloc[-1] if 'temperature' in df.columns else None
        pred_row['humidity'] = df['humidity'].iloc[-1] if 'humidity' in df.columns else None

    pred_row = DataProcessor.handle_missing_values(pred_row, strategy='mean')

    exclude_cols = {'date', 'location_id', 'menu_item_id', 'quantity_sold', 'id', 'created_at'}
    feature_columns = [
        c for c in pred_row.columns
        if c not in exclude_cols and pd.api.types.is_numeric_dtype(pred_row[c])
    ]

    features_dict = {c: float(pred_row[c].iloc[0]) if pred_row[c].iloc[0] is not None else 0.0 for c in feature_columns}
    return {
        'feature_columns': feature_columns,
        'feature_vector': pred_row[feature_columns].fillna(0).astype(float).values.reshape(-1),
        'features_dict': features_dict,
        'current_weather': current_weather
    }


def _align_feature_vector(features_dict: Dict[str, Any], feature_names: List[str]) -> np.ndarray:
    values = [float(features_dict.get(name, 0.0) or 0.0) for name in feature_names]
    return np.array(values, dtype=float).reshape(-1)


@router.get("/demand/{location_id}/{menu_item_id}")
async def predict_demand(
    location_id: int,
    menu_item_id: int,
    prediction_date: date = Query(None),
    db: Session = Depends(get_db)
):
    """Predict demand for a menu item with weather context"""
    
    if not prediction_date:
        prediction_date = ist_today()
    
    # Verify location and item exist
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Fetch historical sales data
    sales_records = db.query(SalesData).filter(
        SalesData.location_id == location_id,
        SalesData.menu_item_id == menu_item_id
    ).order_by(SalesData.date.desc()).limit(90).all()
    
    if not sales_records:
        raise HTTPException(status_code=400, detail="No historical sales data")
    
    # Convert to DataFrame
    sales_list = []
    for record in sales_records:
        sales_list.append({
            'date': record.date,
            'quantity_sold': record.quantity_sold,
            'temperature': record.temperature,
            'humidity': record.humidity,
            'weather_condition': record.weather_condition
        })
    
    historical_df = pd.DataFrame(sales_list).sort_values('date')

    # Best model selection
    best = ModelSelector.select_best_model(location_id=location_id, menu_item_id=menu_item_id, db=db)
    best_model_name = best.get('best_model', 'xgboost')

    perf = db.query(ModelPerformance).filter(
        ModelPerformance.location_id == location_id,
        ModelPerformance.menu_item_id == menu_item_id,
        ModelPerformance.model_name == best_model_name
    ).order_by(ModelPerformance.training_timestamp.desc()).first()

    if not perf:
        raise HTTPException(status_code=400, detail="No trained model artifacts found. Train models first.")

    build = _build_features_for_date(historical_df, prediction_date, location, weather_service)
    feature_vector = build['feature_vector']
    features_dict = build['features_dict']
    current_weather = build['current_weather']

    loaded = orchestrator.load_trained_model(best_model_name, location_id, menu_item_id)
    model_obj = loaded.get('model')
    scaler = loaded.get('scaler')

    if best_model_name == 'lstm':
        last_seq = historical_df['quantity_sold'].values.astype(float)
        last_seq = last_seq[-orchestrator.lstm_trainer.lookback:]
        result = orchestrator.predict_demand(best_model_name, model_obj, last_seq, scaler=scaler)
    elif best_model_name == 'sarimax':
        result = orchestrator.predict_demand(best_model_name, model_obj, feature_vector)
    else:
        expected_features = perf.feature_names or build['feature_columns']
        aligned_vector = _align_feature_vector(features_dict, expected_features)
        result = orchestrator.predict_demand(best_model_name, model_obj, aligned_vector, feature_names=expected_features)

    if result.get('status') != 'success':
        raise HTTPException(status_code=500, detail=result.get('message', 'Prediction failed'))

    predicted_quantity = float(result.get('predicted_quantity'))
    confidence_lower = float(result.get('confidence_interval_lower', predicted_quantity * 0.8))
    confidence_upper = float(result.get('confidence_interval_upper', predicted_quantity * 1.2))

    historical_avg = float(historical_df['quantity_sold'].mean())
    historical_std = float(historical_df['quantity_sold'].std() or 0.0)
    
    # Estimate waste reduction
    waste_estimate = forecasting_service.estimate_waste_reduction(
        predicted_quantity=predicted_quantity,
        historical_avg=historical_avg,
        historical_std=historical_std,
        ingredient_cost_per_unit=menu_item.ingredient_cost
    )
    
    # Get inventory recommendation
    inventory_rec = forecasting_service.get_inventory_recommendation(
        predicted_quantity=predicted_quantity,
        confidence_lower=confidence_lower,
        confidence_upper=confidence_upper,
        ingredient_cost_per_unit=menu_item.ingredient_cost or 0.0
    )
    
    return {
        'status': 'success',
        'location_id': location_id,
        'menu_item_id': menu_item_id,
        'menu_item_name': menu_item.name,
        'prediction_date': prediction_date.isoformat(),
        'predicted_quantity': float(predicted_quantity),
        'confidence_interval': {
            'lower': float(confidence_lower),
            'upper': float(confidence_upper)
        },
        'waste_estimate': waste_estimate,
        'inventory_recommendation': inventory_rec,
        'best_model': best_model_name,
        'best_model_metrics': best.get('metrics'),
        'weather': current_weather
    }


@router.get("/weather/{location_id}")
async def get_weather(
    location_id: int,
    db: Session = Depends(get_db)
):
    """Get current weather and forecast for a location"""
    
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    fallback_current = {
        'temperature': None,
        'humidity': None,
        'condition': 'Unavailable',
        'wind_speed': None
    }
    latest_sales = db.query(SalesData).filter(SalesData.location_id == location_id).order_by(SalesData.date.desc()).first()
    if latest_sales:
        fallback_current = {
            'temperature': latest_sales.temperature,
            'humidity': latest_sales.humidity,
            'condition': latest_sales.weather_condition or 'Estimated from sales history',
            'wind_speed': None
        }

    current_weather_data = fallback_current
    weather_source = 'fallback'
    warning = None

    try:
        current_weather = weather_service.get_current_weather(
            latitude=location.latitude,
            longitude=location.longitude,
            city=location.city
        )
        if isinstance(current_weather, dict) and current_weather.get('status') == 'success':
            current_weather_data = current_weather.get('weather', fallback_current)
            weather_source = 'live'
    except Exception as e:
        warning = str(e)

    forecast_data = {'status': 'unavailable', 'forecasts': []}
    try:
        forecast = weather_service.get_forecast(
            latitude=location.latitude,
            longitude=location.longitude,
            days=7,
            city=location.city
        )
        if isinstance(forecast, dict):
            forecast_data = forecast
    except Exception:
        pass
    
    return {
        'status': 'success',
        'location': {
            'id': location_id,
            'name': location.name,
            'city': location.city,
            'country': location.country
        },
        'current_weather': current_weather_data,
        'forecast': forecast_data,
        'weather_source': weather_source,
        'warning': warning
    }


@router.get("/waste-reduction-report/{location_id}")
async def get_waste_reduction_report(
    location_id: int,
    report_date: date = Query(None),
    db: Session = Depends(get_db)
):
    """Get waste reduction potential report for a location"""
    
    if not report_date:
        report_date = ist_today()
    
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Get menu items
    menu_items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    
    if not menu_items:
        return {
            'date': report_date.isoformat(),
            'location_id': location_id,
            'total_items_forecasted': 0,
            'total_waste_reduction_potential': 0.0,
            'total_cost_savings_potential': 0.0,
            'co2_prevented_kg': 0.0,
            'high_impact_items': [],
            'summary': 'No menu items found for this location yet. Upload CSV data to generate metrics.'
        }

    persisted_rows = db.query(WastePrediction).filter(
        WastePrediction.location_id == location_id,
        WastePrediction.recommendation_date == report_date
    ).all()

    if persisted_rows:
        total_waste = 0.0
        total_cost = 0.0
        high_impact_items = []
        menu_by_id = {m.id: m for m in menu_items}

        for row in persisted_rows:
            waste_val = float(row.estimated_waste_if_overprepared or 0.0)
            demand_val = float(row.predicted_demand or 0.0)
            total_waste += max(0.0, waste_val)

            menu = menu_by_id.get(row.menu_item_id)
            ingredient_cost = float(menu.ingredient_cost) if menu and menu.ingredient_cost is not None else 0.0
            total_cost += max(0.0, waste_val) * ingredient_cost

            reduction_pct = (waste_val / demand_val * 100.0) if demand_val > 0 else 0.0
            if reduction_pct > 20:
                high_impact_items.append({
                    'menu_item_id': row.menu_item_id,
                    'reduction_percentage': reduction_pct,
                    'quantity': demand_val
                })

        return {
            'date': report_date.isoformat(),
            'location_id': location_id,
            'total_items_forecasted': len(persisted_rows),
            'total_waste_reduction_potential': float(total_waste),
            'total_cost_savings_potential': float(total_cost),
            'co2_prevented_kg': float(max(0.0, total_waste) * CO2_PER_WASTE_UNIT),
            'high_impact_items': high_impact_items,
            'summary': f"Potential to reduce {total_waste:.1f} units of waste ({total_cost:.2f}$ savings)"
        }
    
    forecasts = []
    
    # Get predictions for each menu item
    for menu_item in menu_items:
        try:
            # Fetch historical data
            sales_records = db.query(SalesData).filter(
                SalesData.location_id == location_id,
                SalesData.menu_item_id == menu_item.id
            ).order_by(SalesData.date.desc()).limit(90).all()
            
            if not sales_records:
                continue
            
            sales_df = pd.DataFrame([{
                'date': r.date,
                'quantity_sold': r.quantity_sold,
                'temperature': r.temperature,
                'humidity': r.humidity
            } for r in sales_records]).sort_values('date')

            best = ModelSelector.select_best_model(location_id=location_id, menu_item_id=menu_item.id, db=db)
            best_model_name = best.get('best_model', 'xgboost')
            perf = db.query(ModelPerformance).filter(
                ModelPerformance.location_id == location_id,
                ModelPerformance.menu_item_id == menu_item.id,
                ModelPerformance.model_name == best_model_name
            ).order_by(ModelPerformance.training_timestamp.desc()).first()

            if not perf:
                continue

            build = _build_features_for_date(sales_df, report_date, location, weather_service)
            feature_vector = build['feature_vector']
            features_dict = build['features_dict']

            loaded = orchestrator.load_trained_model(best_model_name, location_id, menu_item.id)
            model_obj = loaded.get('model')
            scaler = loaded.get('scaler')

            if best_model_name == 'lstm':
                last_seq = sales_df['quantity_sold'].values.astype(float)
                last_seq = last_seq[-orchestrator.lstm_trainer.lookback:]
                result = orchestrator.predict_demand(best_model_name, model_obj, last_seq, scaler=scaler)
            elif best_model_name == 'sarimax':
                result = orchestrator.predict_demand(best_model_name, model_obj, feature_vector)
            else:
                expected_features = perf.feature_names or build['feature_columns']
                aligned_vector = _align_feature_vector(features_dict, expected_features)
                result = orchestrator.predict_demand(best_model_name, model_obj, aligned_vector, feature_names=expected_features)

            if result.get('status') != 'success':
                continue

            predicted_quantity = float(result.get('predicted_quantity'))

            avg = float(sales_df['quantity_sold'].mean())
            std = float(sales_df['quantity_sold'].std() or 0.0)
            waste = forecasting_service.estimate_waste_reduction(
                predicted_quantity=predicted_quantity,
                historical_avg=avg,
                historical_std=std,
                ingredient_cost_per_unit=menu_item.ingredient_cost
            )

            forecasts.append({
                'menu_item_id': menu_item.id,
                'menu_item_name': menu_item.name,
                'predicted_demand': float(predicted_quantity),
                'best_model': best_model_name,
                **waste
            })
        
        except Exception as e:
            logger.error(f"Error processing item {menu_item.id}: {str(e)}")
            continue
    
    # Generate report
    report = forecasting_service.get_daily_report(
        location_id=location_id,
        menu_items=menu_items,
        forecasts=forecasts
    )

    report['co2_prevented_kg'] = float(max(0.0, float(report.get('total_waste_reduction_potential', 0.0))) * CO2_PER_WASTE_UNIT)
    
    return report


@router.post("/generate-daily-forecasts/{location_id}")
async def generate_daily_forecasts(
    location_id: int,
    forecast_date: date = Query(None),
    db: Session = Depends(get_db)
):
    """Generate forecasts for all menu items and save to database"""
    
    if not forecast_date:
        forecast_date = ist_today()
    
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    
    if not menu_items:
        raise HTTPException(status_code=400, detail="No menu items for location")
    
    forecasts_created = 0
    errors = []
    
    for menu_item in menu_items:
        try:
            # Get historical data
            sales_records = db.query(SalesData).filter(
                SalesData.location_id == location_id,
                SalesData.menu_item_id == menu_item.id
            ).order_by(SalesData.date.desc()).limit(90).all()
            
            if not sales_records or len(sales_records) < 7:
                continue
            
            sales_df = pd.DataFrame([{
                'date': r.date,
                'quantity_sold': r.quantity_sold,
                'temperature': r.temperature,
                'humidity': r.humidity
            } for r in sales_records]).sort_values('date')

            best = ModelSelector.select_best_model(location_id=location_id, menu_item_id=menu_item.id, db=db)
            best_model_name = best.get('best_model', 'xgboost')
            perf = db.query(ModelPerformance).filter(
                ModelPerformance.location_id == location_id,
                ModelPerformance.menu_item_id == menu_item.id,
                ModelPerformance.model_name == best_model_name
            ).order_by(ModelPerformance.training_timestamp.desc()).first()
            if not perf:
                continue

            build = _build_features_for_date(sales_df, forecast_date, location, weather_service)
            feature_vector = build['feature_vector']
            features_dict = build['features_dict']

            loaded = orchestrator.load_trained_model(best_model_name, location_id, menu_item.id)
            model_obj = loaded.get('model')
            scaler = loaded.get('scaler')

            if best_model_name == 'lstm':
                last_seq = sales_df['quantity_sold'].values.astype(float)
                last_seq = last_seq[-orchestrator.lstm_trainer.lookback:]
                result = orchestrator.predict_demand(best_model_name, model_obj, last_seq, scaler=scaler)
            elif best_model_name == 'sarimax':
                result = orchestrator.predict_demand(best_model_name, model_obj, feature_vector)
            else:
                expected_features = perf.feature_names or build['feature_columns']
                aligned_vector = _align_feature_vector(features_dict, expected_features)
                result = orchestrator.predict_demand(best_model_name, model_obj, aligned_vector, feature_names=expected_features)

            if result.get('status') != 'success':
                continue

            predicted_quantity = float(result.get('predicted_quantity'))
            ci_lower = float(result.get('confidence_interval_lower', predicted_quantity * 0.8))
            ci_upper = float(result.get('confidence_interval_upper', predicted_quantity * 1.2))

            forecast = Forecast(
                location_id=location_id,
                menu_item_id=menu_item.id,
                forecast_date=forecast_date,
                predicted_quantity=predicted_quantity,
                confidence_interval_lower=max(0, ci_lower),
                confidence_interval_upper=max(0, ci_upper),
                model_used=best_model_name
            )
            
            db.add(forecast)
            forecasts_created += 1

            # Waste prediction persistence
            hist_avg = float(sales_df['quantity_sold'].mean())
            hist_std = float(sales_df['quantity_sold'].std() or 0.0)
            waste = forecasting_service.estimate_waste_reduction(
                predicted_quantity=predicted_quantity,
                historical_avg=hist_avg,
                historical_std=hist_std,
                ingredient_cost_per_unit=menu_item.ingredient_cost
            )
            inv = forecasting_service.get_inventory_recommendation(
                predicted_quantity=predicted_quantity,
                confidence_lower=ci_lower,
                confidence_upper=ci_upper,
                ingredient_cost_per_unit=menu_item.ingredient_cost or 0.0
            )

            waste_row = WastePrediction(
                location_id=location_id,
                menu_item_id=menu_item.id,
                recommendation_date=forecast_date,
                predicted_demand=predicted_quantity,
                recommended_prep_quantity=inv.get('recommended_quantity', predicted_quantity),
                estimated_waste_if_overprepared=waste.get('estimated_waste_reduction'),
                estimated_cost_savings=waste.get('cost_savings_potential')
            )
            db.add(waste_row)
        
        except Exception as e:
            logger.error(f"Error creating forecast for item {menu_item.id}: {str(e)}")
            errors.append(f"Item {menu_item.id}: {str(e)}")
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save forecasts: {str(e)}")
    
    return {
        'status': 'success',
        'location_id': location_id,
        'forecast_date': forecast_date.isoformat(),
        'forecasts_created': forecasts_created,
        'errors': errors if errors else None
    }
