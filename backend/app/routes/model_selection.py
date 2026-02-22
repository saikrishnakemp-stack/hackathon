from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Location, MenuItem, ModelPerformance
from app.services.model_selection import ModelSelector
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/best/{location_id}/{menu_item_id}")
async def get_best_model(
    location_id: int,
    menu_item_id: int,
    db: Session = Depends(get_db)
):
    """Get the automatically selected best model for a menu item"""
    
    # Verify location and item exist
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Select best model
    result = ModelSelector.select_best_model(location_id, menu_item_id, db)
    
    return result


@router.get("/comparison/{location_id}/{menu_item_id}")
async def get_model_comparison(
    location_id: int,
    menu_item_id: int,
    days: int = 30,
    db: Session = Depends(get_db)
):
    """Get detailed comparison of all models for a menu item"""
    
    # Verify location and item exist
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Get comparison
    comparison = ModelSelector.get_model_comparison(
        location_id=location_id,
        menu_item_id=menu_item_id,
        days=days,
        db=db
    )
    
    # Get recommendations
    recommendations = ModelSelector.get_model_recommendations(comparison['models'])
    comparison['recommendations'] = recommendations
    
    return comparison


@router.get("/recommendations/{location_id}/{menu_item_id}")
async def get_recommendations(
    location_id: int,
    menu_item_id: int,
    days: int = 30,
    db: Session = Depends(get_db)
):
    """Get recommendations for model improvement"""
    
    # Get comparison data
    comparison = ModelSelector.get_model_comparison(
        location_id=location_id,
        menu_item_id=menu_item_id,
        days=days,
        db=db
    )
    
    # Get recommendations
    recommendations = ModelSelector.get_model_recommendations(comparison['models'])
    
    # Add additional insights
    insights = []
    
    for model_name, stats in comparison['models'].items():
        if stats['num_trainings'] < 3:
            insights.append({
                'model': model_name,
                'insight': f'Only {stats["num_trainings"]} trainings - need more data for stability',
                'priority': 'medium'
            })
        
        if stats['validation_score']['avg'] and stats['validation_score']['avg'] > 0.90:
            insights.append({
                'model': model_name,
                'insight': f'Excellent performance - validation score {stats["validation_score"]["avg"]:.2%}',
                'priority': 'low'
            })
    
    return {
        'location_id': location_id,
        'menu_item_id': menu_item_id,
        'recommendations': recommendations,
        'insights': insights
    }


@router.post("/retrain/{location_id}/{menu_item_id}")
async def request_retraining(
    location_id: int,
    menu_item_id: int,
    reason: str = None,
    db: Session = Depends(get_db)
):
    """
    Request retraining of models for a menu item
    (In production, would trigger background job)
    """
    
    # Verify location and item exist
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Log retraining request
    logger.info(f"Retraining requested for location {location_id}, item {menu_item_id}. Reason: {reason}")
    
    return {
        'status': 'queued',
        'message': f'Retraining queued for {menu_item.name}',
        'location_id': location_id,
        'menu_item_id': menu_item_id,
        'reason': reason
    }


@router.get("/status/{location_id}")
async def get_location_model_status(
    location_id: int,
    db: Session = Depends(get_db)
):
    """Get overall model status for all menu items in a location"""
    
    # Verify location exists
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Get all menu items for location
    menu_items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    
    if not menu_items:
        raise HTTPException(status_code=400, detail="No menu items for location")
    
    status_by_item = {}
    
    for menu_item in menu_items:
        try:
            # Get best model
            best = ModelSelector.select_best_model(location_id, menu_item.id, db)
            
            # Get model count
            perf_count = db.query(ModelPerformance).filter(
                ModelPerformance.location_id == location_id,
                ModelPerformance.menu_item_id == menu_item.id
            ).distinct(ModelPerformance.model_name).count()
            
            status_by_item[menu_item.id] = {
                'menu_item_name': menu_item.name,
                'best_model': best.get('best_model'),
                'models_trained': perf_count,
                'status': best.get('status')
            }
        
        except Exception as e:
            logger.error(f"Error getting status for item {menu_item.id}: {str(e)}")
            status_by_item[menu_item.id] = {
                'menu_item_name': menu_item.name,
                'status': 'error',
                'message': str(e)
            }
    
    return {
        'location_id': location_id,
        'location_name': location.name,
        'total_items': len(menu_items),
        'items_status': status_by_item,
        'summary': {
            'trained': sum(1 for s in status_by_item.values() if s.get('status') != 'no_models'),
            'pending': sum(1 for s in status_by_item.values() if s.get('status') == 'no_models')
        }
    }
