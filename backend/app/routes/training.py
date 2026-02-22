from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import SalesData, MenuItem, Location, ModelPerformance, Forecast
from app.schemas import ModelPerformanceResponse
from app.ml.model_orchestrator import ModelOrchestrator
from app.utils.processors import DataProcessor
from app.utils.timezone import ist_today, ist_now_naive
import pandas as pd
import numpy as np
from datetime import date, datetime, timedelta
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)
router = APIRouter()
orchestrator = ModelOrchestrator()


def _build_baseline_metrics(sales_df: pd.DataFrame) -> Dict:
    if sales_df.empty or 'quantity_sold' not in sales_df.columns:
        return {
            'status': 'error',
            'message': 'No sales data for baseline',
            'mae': None,
            'rmse': None,
            'mape': None,
            'validation_score': 0
        }

    y = pd.to_numeric(sales_df['quantity_sold'], errors='coerce').dropna().astype(float).values
    if len(y) < 3:
        return {
            'status': 'error',
            'message': 'Insufficient sales points for baseline',
            'mae': None,
            'rmse': None,
            'mape': None,
            'validation_score': 0
        }

    split_idx = max(1, int(len(y) * 0.8))
    train = y[:split_idx]
    test = y[split_idx:] if split_idx < len(y) else y[-1:]

    baseline_pred = float(np.mean(train)) if len(train) else float(np.mean(y))
    preds = np.full_like(test, baseline_pred, dtype=float)

    mae = float(np.mean(np.abs(test - preds)))
    rmse = float(np.sqrt(np.mean((test - preds) ** 2)))

    mask = test != 0
    if np.any(mask):
        mape = float(np.mean(np.abs((test[mask] - preds[mask]) / test[mask])) * 100)
    else:
        mape = 0.0

    denom = float(np.mean(np.abs(test))) if len(test) else 0.0
    validation_score = float(max(0.0, min(1.0, 1.0 - (mae / (denom + 1e-6)))))

    return {
        'status': 'success',
        'model': None,
        'feature_names': [],
        'mae': mae,
        'rmse': rmse,
        'mape': mape,
        'validation_score': validation_score,
        'train_score': validation_score,
        'training_timestamp': ist_now_naive().isoformat()
    }


@router.post("/train/{location_id}/{menu_item_id}")
async def train_models(
    location_id: int,
    menu_item_id: int,
    db: Session = Depends(get_db),
    background_tasks: BackgroundTasks = None
):
    """Train all ML models for a specific menu item"""
    
    # Verify location and item exist
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Fetch sales data
    sales_records = db.query(SalesData).filter(
        SalesData.location_id == location_id,
        SalesData.menu_item_id == menu_item_id
    ).order_by(SalesData.date).all()
    
    if not sales_records:
        raise HTTPException(status_code=400, detail="No sales data found for this menu item")
    
    # Convert to DataFrame
    sales_list = []
    for record in sales_records:
        sales_list.append({
            'date': record.date,
            'quantity_sold': record.quantity_sold,
            'temperature': record.temperature,
            'humidity': record.humidity,
            'weather_condition': record.weather_condition,
            'day_of_week': record.day_of_week,
            'is_holiday': record.is_holiday,
            'is_weekend': record.is_weekend
        })
    
    sales_df = pd.DataFrame(sales_list)
    
    # Prepare data
    sales_df = DataProcessor.create_time_features(sales_df)
    sales_df = DataProcessor.create_rolling_features(sales_df, window=7)
    sales_df = DataProcessor.create_lag_features(sales_df, lags=[1, 7, 14])
    sales_df = DataProcessor.handle_missing_values(sales_df, strategy='interpolate')
    
    # Get feature columns
    exclude_cols = {'date', 'location_id', 'menu_item_id', 'quantity_sold', 'id', 'created_at'}
    feature_columns = [col for col in sales_df.columns if col not in exclude_cols and sales_df[col].dtype in ['float64', 'int64']]
    
    # Train models
    try:
        training_results = orchestrator.train_all_models(sales_df, feature_columns)

        successful_models = [
            name for name, result in training_results.get('models', {}).items()
            if result.get('status') == 'success'
        ]
        if not successful_models:
            baseline = _build_baseline_metrics(sales_df)
            if baseline.get('status') == 'success':
                training_results.setdefault('models', {})['baseline'] = baseline
                training_results['best_model'] = 'baseline'
            else:
                raise HTTPException(status_code=400, detail='Training failed and baseline metrics unavailable')
        
        if training_results['status'] == 'error':
            raise HTTPException(status_code=400, detail=training_results['message'])
        
        # Save trained model artifacts
        saved_paths = orchestrator.save_trained_models(
            location_id=location_id,
            menu_item_id=menu_item_id,
            training_results=training_results.get('models', {})
        )

        # Save model performance metrics to database
        for model_name, result in training_results['models'].items():
            if result.get('status') == 'success':
                artifact_path = None
                scaler_path = None
                if model_name == 'xgboost':
                    artifact_path = saved_paths.get('xgboost')
                elif model_name == 'sarimax':
                    artifact_path = saved_paths.get('sarimax')
                elif model_name == 'lstm':
                    artifact_path = saved_paths.get('lstm')
                    scaler_path = saved_paths.get('lstm_scaler')

                perf = ModelPerformance(
                    location_id=location_id,
                    menu_item_id=menu_item_id,
                    model_name=model_name,
                    mae=result.get('mae'),
                    rmse=result.get('rmse'),
                    mape=result.get('mape'),
                    validation_score=result.get('validation_score'),
                    artifact_path=artifact_path,
                    scaler_path=scaler_path,
                    feature_names=result.get('feature_names'),
                    params_json={'model_name': model_name},
                    training_timestamp=ist_now_naive()
                )
                db.add(perf)
        
        db.commit()
        
        # Get comparison
        comparison = orchestrator.get_model_comparison(training_results['models'])
        
        return {
            'status': 'success',
            'message': f'Models trained successfully for menu item {menu_item_id}',
            'best_model': training_results['best_model'],
            'models': comparison,
            'training_timestamp': training_results['timestamp']
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Training failed: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Training failed: {str(e)}")


@router.post("/train-location/{location_id}")
async def train_location_models(
    location_id: int,
    db: Session = Depends(get_db)
):
    """Train models for all menu items in a location"""
    
    # Verify location exists
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Get all menu items for location
    menu_items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    
    if not menu_items:
        raise HTTPException(status_code=400, detail="No menu items found for this location")
    
    results = {}
    
    for menu_item in menu_items:
        try:
            # Fetch sales data
            sales_records = db.query(SalesData).filter(
                SalesData.location_id == location_id,
                SalesData.menu_item_id == menu_item.id
            ).order_by(SalesData.date).all()
            
            if not sales_records or len(sales_records) < 10:
                results[menu_item.id] = {
                    'status': 'skipped',
                    'message': 'Insufficient data'
                }
                continue
            
            # Convert to DataFrame
            sales_list = []
            for record in sales_records:
                sales_list.append({
                    'date': record.date,
                    'quantity_sold': record.quantity_sold,
                    'temperature': record.temperature,
                    'humidity': record.humidity,
                    'weather_condition': record.weather_condition,
                    'day_of_week': record.day_of_week,
                    'is_holiday': record.is_holiday,
                    'is_weekend': record.is_weekend
                })
            
            sales_df = pd.DataFrame(sales_list)
            
            # Prepare data
            sales_df = DataProcessor.create_time_features(sales_df)
            sales_df = DataProcessor.create_rolling_features(sales_df)
            sales_df = DataProcessor.create_lag_features(sales_df)
            sales_df = DataProcessor.handle_missing_values(sales_df)
            
            # Get feature columns
            exclude_cols = {'date', 'location_id', 'menu_item_id', 'quantity_sold', 'id', 'created_at'}
            feature_columns = [col for col in sales_df.columns if col not in exclude_cols and sales_df[col].dtype in ['float64', 'int64']]
            
            # Train models
            training_results = orchestrator.train_all_models(sales_df, feature_columns)

            successful_models = [
                name for name, result in training_results.get('models', {}).items()
                if result.get('status') == 'success'
            ]
            if not successful_models:
                baseline = _build_baseline_metrics(sales_df)
                if baseline.get('status') == 'success':
                    training_results.setdefault('models', {})['baseline'] = baseline
                    training_results['best_model'] = 'baseline'

            # Save trained model artifacts
            saved_paths = orchestrator.save_trained_models(
                location_id=location_id,
                menu_item_id=menu_item.id,
                training_results=training_results.get('models', {})
            )
            
            # Save performance metrics
            for model_name, result in training_results['models'].items():
                if result.get('status') == 'success':
                    artifact_path = None
                    scaler_path = None
                    if model_name == 'xgboost':
                        artifact_path = saved_paths.get('xgboost')
                    elif model_name == 'sarimax':
                        artifact_path = saved_paths.get('sarimax')
                    elif model_name == 'lstm':
                        artifact_path = saved_paths.get('lstm')
                        scaler_path = saved_paths.get('lstm_scaler')

                    perf = ModelPerformance(
                        location_id=location_id,
                        menu_item_id=menu_item.id,
                        model_name=model_name,
                        mae=result.get('mae'),
                        rmse=result.get('rmse'),
                        mape=result.get('mape'),
                        validation_score=result.get('validation_score'),
                        artifact_path=artifact_path,
                        scaler_path=scaler_path,
                        feature_names=result.get('feature_names'),
                        params_json={'model_name': model_name},
                        training_timestamp=ist_now_naive()
                    )
                    db.add(perf)
            
            db.commit()
            
            results[menu_item.id] = {
                'status': 'success',
                'best_model': training_results['best_model'],
                'models': orchestrator.get_model_comparison(training_results['models'])
            }
        
        except Exception as e:
            logger.error(f"Training failed for item {menu_item.id}: {str(e)}")
            db.rollback()
            results[menu_item.id] = {
                'status': 'error',
                'message': str(e)
            }
    
    return {
        'status': 'completed',
        'location_id': location_id,
        'results': results
    }


@router.get("/models/performance/{location_id}/{menu_item_id}", response_model=List[ModelPerformanceResponse])
async def get_model_performance(
    location_id: int,
    menu_item_id: int,
    db: Session = Depends(get_db)
):
    """Get model performance history for a menu item"""
    
    performances = db.query(ModelPerformance).filter(
        ModelPerformance.location_id == location_id,
        ModelPerformance.menu_item_id == menu_item_id
    ).order_by(ModelPerformance.training_timestamp.desc()).all()
    
    return performances


@router.get("/models/best/{location_id}/{menu_item_id}")
async def get_best_model_for_item(
    location_id: int,
    menu_item_id: int,
    db: Session = Depends(get_db)
):
    """Get the best performing model for a menu item"""
    
    # Get latest training results
    best_performance = db.query(ModelPerformance).filter(
        ModelPerformance.location_id == location_id,
        ModelPerformance.menu_item_id == menu_item_id
    ).order_by(
        ModelPerformance.training_timestamp.desc(),
        ModelPerformance.validation_score.desc()
    ).first()
    
    if not best_performance:
        raise HTTPException(status_code=404, detail="No model performance data found")
    
    return {
        'model_name': best_performance.model_name,
        'validation_score': best_performance.validation_score,
        'mae': best_performance.mae,
        'rmse': best_performance.rmse,
        'mape': best_performance.mape,
        'training_timestamp': best_performance.training_timestamp
    }


@router.post("/generate-forecasts/{location_id}")
async def generate_forecasts(
    location_id: int,
    forecast_date: date = None,
    db: Session = Depends(get_db)
):
    """Generate forecasts for all menu items in a location"""
    
    if not forecast_date:
        forecast_date = ist_today()
    
    # Verify location exists
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Get menu items
    menu_items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    
    forecasts_created = 0
    
    for menu_item in menu_items:
        try:
            # Get best model for this item
            best_perf = db.query(ModelPerformance).filter(
                ModelPerformance.location_id == location_id,
                ModelPerformance.menu_item_id == menu_item.id
            ).order_by(
                ModelPerformance.training_timestamp.desc(),
                ModelPerformance.validation_score.desc()
            ).first()
            
            if not best_perf:
                continue
            
            # For now, create a simple forecast based on historical average
            sales = db.query(SalesData).filter(
                SalesData.location_id == location_id,
                SalesData.menu_item_id == menu_item.id
            ).all()
            
            if sales:
                avg_quantity = sum(s.quantity_sold for s in sales) / len(sales)
                
                # Create forecast
                forecast = Forecast(
                    location_id=location_id,
                    menu_item_id=menu_item.id,
                    forecast_date=forecast_date,
                    predicted_quantity=avg_quantity,
                    confidence_interval_lower=avg_quantity * 0.8,
                    confidence_interval_upper=avg_quantity * 1.2,
                    model_used=best_perf.model_name
                )
                
                db.add(forecast)
                forecasts_created += 1
        
        except Exception as e:
            logger.error(f"Forecast generation failed for item {menu_item.id}: {str(e)}")
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save forecasts: {str(e)}")
    
    return {
        'status': 'success',
        'location_id': location_id,
        'forecast_date': forecast_date,
        'forecasts_created': forecasts_created
    }
