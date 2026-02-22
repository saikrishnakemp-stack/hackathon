import pandas as pd
import numpy as np
from typing import Dict, List, Any
from sqlalchemy.orm import Session
from app.models import ModelPerformance
from datetime import datetime, timedelta
from app.utils.timezone import ist_now_naive
import logging

logger = logging.getLogger(__name__)


class ModelSelector:
    """Service for automatic model selection based on performance metrics"""
    
    # Weight for scoring models
    WEIGHTS = {
        'mae': 0.2,  # Lower is better
        'rmse': 0.15,  # Lower is better
        'mape': 0.15,  # Lower is better
        'validation_score': 0.5  # Higher is better
    }
    
    # Threshold values for model consideration
    MIN_VALIDATION_SCORE = 0.60  # Minimum R² score
    
    @staticmethod
    def select_best_model(
        location_id: int,
        menu_item_id: int,
        db: Session
    ) -> Dict[str, Any]:
        """
        Select the best model for a menu item based on recent performance metrics
        """
        
        # Get recent training results
        performances = db.query(ModelPerformance).filter(
            ModelPerformance.location_id == location_id,
            ModelPerformance.menu_item_id == menu_item_id
        ).order_by(ModelPerformance.training_timestamp.desc()).limit(10).all()
        
        if not performances:
            return {
                'status': 'no_models',
                'message': 'No trained models found',
                'best_model': 'xgboost',  # Default fallback
                'reason': 'No models trained yet'
            }
        
        # Group performances by model name (latest for each)
        latest_by_model = {}
        for perf in performances:
            if perf.model_name not in latest_by_model:
                latest_by_model[perf.model_name] = perf
        
        # Score each model
        model_scores = {}
        
        for model_name, perf in latest_by_model.items():
            if perf.validation_score is None or perf.validation_score < ModelSelector.MIN_VALIDATION_SCORE:
                logger.warning(f"Model {model_name} below minimum threshold")
                continue
            
            score = ModelSelector._calculate_model_score(
                mae=perf.mae,
                rmse=perf.rmse,
                mape=perf.mape,
                validation_score=perf.validation_score
            )
            
            model_scores[model_name] = {
                'score': score,
                'mae': perf.mae,
                'rmse': perf.rmse,
                'mape': perf.mape,
                'validation_score': perf.validation_score,
                'training_timestamp': perf.training_timestamp
            }
        
        if not model_scores:
            return {
                'status': 'no_valid_models',
                'message': 'No models meet minimum performance threshold',
                'best_model': 'xgboost',
                'reason': 'All models below minimum validation score'
            }
        
        # Select best model
        best_model = max(model_scores.items(), key=lambda x: x[1]['score'])
        model_name = best_model[0]
        model_info = best_model[1]
        
        return {
            'status': 'success',
            'best_model': model_name,
            'metrics': {
                'score': model_info['score'],
                'mae': model_info['mae'],
                'rmse': model_info['rmse'],
                'mape': model_info['mape'],
                'validation_score': model_info['validation_score']
            },
            'alternative_models': [
                {
                    'name': name,
                    'score': info['score'],
                    'validation_score': info['validation_score']
                }
                for name, info in sorted(
                    model_scores.items(),
                    key=lambda x: x[1]['score'],
                    reverse=True
                )[1:]  # All except the best
            ],
            'last_trained': model_info['training_timestamp'].isoformat(),
            'reason': f'{model_name} model selected with {model_info["score"]:.2%} score'
        }
    
    @staticmethod
    def get_model_comparison(
        location_id: int,
        menu_item_id: int,
        days: int = 30,
        db: Session = None
    ) -> Dict[str, Any]:
        """Get detailed comparison of model performance over time"""
        
        # Get historical performances
        cutoff_date = ist_now_naive() - timedelta(days=days)
        
        performances = db.query(ModelPerformance).filter(
            ModelPerformance.location_id == location_id,
            ModelPerformance.menu_item_id == menu_item_id,
            ModelPerformance.training_timestamp >= cutoff_date
        ).order_by(ModelPerformance.training_timestamp).all()
        
        # Group by model
        model_history = {}
        
        for perf in performances:
            if perf.model_name not in model_history:
                model_history[perf.model_name] = []
            
            model_history[perf.model_name].append({
                'timestamp': perf.training_timestamp.isoformat(),
                'mae': perf.mae,
                'rmse': perf.rmse,
                'mape': perf.mape,
                'validation_score': perf.validation_score
            })
        
        # Calculate statistics
        model_stats = {}
        
        for model_name, history in model_history.items():
            if not history:
                continue
            
            mae_values = [h['mae'] for h in history if h['mae'] is not None]
            rmse_values = [h['rmse'] for h in history if h['rmse'] is not None]
            mape_values = [h['mape'] for h in history if h['mape'] is not None]
            score_values = [h['validation_score'] for h in history if h['validation_score'] is not None]
            
            model_stats[model_name] = {
                'history': history,
                'mae': {
                    'avg': float(np.mean(mae_values)) if mae_values else None,
                    'min': float(np.min(mae_values)) if mae_values else None,
                    'max': float(np.max(mae_values)) if mae_values else None
                },
                'rmse': {
                    'avg': float(np.mean(rmse_values)) if rmse_values else None,
                    'min': float(np.min(rmse_values)) if rmse_values else None,
                    'max': float(np.max(rmse_values)) if rmse_values else None
                },
                'mape': {
                    'avg': float(np.mean(mape_values)) if mape_values else None,
                    'min': float(np.min(mape_values)) if mape_values else None,
                    'max': float(np.max(mape_values)) if mape_values else None
                },
                'validation_score': {
                    'avg': float(np.mean(score_values)) if score_values else None,
                    'min': float(np.min(score_values)) if score_values else None,
                    'max': float(np.max(score_values)) if score_values else None,
                    'trend': 'improving' if len(score_values) > 1 and score_values[-1] > score_values[0] else 'declining'
                },
                'num_trainings': len(history)
            }
        
        return {
            'location_id': location_id,
            'menu_item_id': menu_item_id,
            'period_days': days,
            'models': model_stats
        }
    
    @staticmethod
    def get_model_recommendations(
        model_stats: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Get recommendations based on model performance"""
        
        recommendations = []
        
        for model_name, stats in model_stats.items():
            score = stats['validation_score']
            
            if score['avg'] is None:
                continue
            
            if score['avg'] < 0.70:
                recommendations.append({
                    'model': model_name,
                    'severity': 'warning',
                    'message': f'{model_name} is underperforming (score: {score["avg"]:.2%})',
                    'action': 'Consider retraining with more recent data'
                })
            
            if score['trend'] == 'declining':
                recommendations.append({
                    'model': model_name,
                    'severity': 'warning',
                    'message': f'{model_name} performance is declining',
                    'action': 'Retrain with updated data'
                })
        
        # Recommendation for data
        if len(model_stats) < 2:
            recommendations.append({
                'model': 'system',
                'severity': 'info',
                'message': 'Only one model available',
                'action': 'Train additional models for better comparison'
            })
        
        return recommendations
    
    @staticmethod
    def _calculate_model_score(
        mae: float,
        rmse: float,
        mape: float,
        validation_score: float
    ) -> float:
        """
        Calculate composite score for a model
        
        Returns score between 0 and 1, where 1 is perfect
        """
        
        # Normalize metrics to 0-1 scale (lower is better for error metrics)
        mae_score = 1 - min(mae / 10, 1)  # Assume MAE > 10 is bad
        rmse_score = 1 - min(rmse / 15, 1)  # Assume RMSE > 15 is bad
        mape_score = max(0, 1 - mape / 100)  # MAPE is already percentage
        
        # Validation score is already 0-1
        validation_score = max(0, min(validation_score, 1))
        
        # Calculate weighted score
        composite_score = (
            ModelSelector.WEIGHTS['mae'] * mae_score +
            ModelSelector.WEIGHTS['rmse'] * rmse_score +
            ModelSelector.WEIGHTS['mape'] * mape_score +
            ModelSelector.WEIGHTS['validation_score'] * validation_score
        )
        
        return max(0, min(composite_score, 1))
