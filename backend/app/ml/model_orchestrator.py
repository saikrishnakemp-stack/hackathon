import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple
try:
    from app.ml.xgboost_trainer import XGBoostTrainer
except Exception:
    XGBoostTrainer = None
try:
    from app.ml.sarimax_trainer import SARIMAXTrainer
except Exception:
    SARIMAXTrainer = None
try:
    from app.ml.lstm_trainer import LSTMTrainer
except Exception:
    LSTMTrainer = None
from app.utils.processors import DataProcessor
import logging
import os

logger = logging.getLogger(__name__)


class ModelOrchestrator:
    """Orchestrate training and selection of multiple models"""
    
    def __init__(self, model_dir: str = "models"):
        os.makedirs(model_dir, exist_ok=True)
        self.xgboost_trainer = XGBoostTrainer(model_dir) if XGBoostTrainer else None
        self.sarimax_trainer = SARIMAXTrainer(model_dir) if SARIMAXTrainer else None
        self.lstm_trainer = LSTMTrainer(model_dir) if LSTMTrainer else None
        self.model_dir = model_dir

    @staticmethod
    def build_model_stem(location_id: int, menu_item_id: int) -> str:
        return f"location_{location_id}_item_{menu_item_id}"

    def load_trained_model(self, model_name: str, location_id: int, menu_item_id: int):
        stem = self.build_model_stem(location_id, menu_item_id)
        if model_name == 'xgboost':
            if not self.xgboost_trainer:
                return {'model': None}
            return {'model': self.xgboost_trainer.load_model(f"{stem}_xgboost")}
        if model_name == 'sarimax':
            if not self.sarimax_trainer:
                return {'model': None}
            return {'model': self.sarimax_trainer.load_model(stem)}
        if model_name == 'lstm':
            if not self.lstm_trainer:
                return {'model': None}
            model, scaler = self.lstm_trainer.load_model(stem)
            return {'model': model, 'scaler': scaler}
        return {'model': None}
    
    def train_all_models(
        self,
        sales_data: pd.DataFrame,
        feature_columns: List[str] = None
    ) -> Dict[str, Any]:
        """Train all available models and compare performance"""
        
        if sales_data.empty:
            return {
                'status': 'error',
                'message': 'No sales data provided',
                'models': {}
            }
        
        results = {
            'status': 'success',
            'models': {},
            'best_model': None,
            'timestamp': pd.Timestamp.now().isoformat()
        }
        
        # Train XGBoost
        logger.info("Training XGBoost model...")
        if self.xgboost_trainer:
            xgb_result = self.xgboost_trainer.train(sales_data, feature_columns or [])
        else:
            xgb_result = {
                'status': 'error',
                'message': 'xgboost trainer unavailable',
                'validation_score': float('-inf')
            }
        results['models']['xgboost'] = xgb_result
        
        # Train SARIMAX
        logger.info("Training SARIMAX model...")
        if self.sarimax_trainer:
            sarimax_result = self.sarimax_trainer.train(sales_data, feature_columns or [])
        else:
            sarimax_result = {
                'status': 'error',
                'message': 'sarimax trainer unavailable',
                'validation_score': float('-inf')
            }
        results['models']['sarimax'] = sarimax_result
        
        # Train LSTM
        logger.info("Training LSTM model...")
        if self.lstm_trainer:
            lstm_result = self.lstm_trainer.train(sales_data, feature_columns or [])
        else:
            lstm_result = {
                'status': 'error',
                'message': 'lstm trainer unavailable',
                'validation_score': float('-inf')
            }
        results['models']['lstm'] = lstm_result
        
        # Select best model
        best_model = self._select_best_model(results['models'])
        results['best_model'] = best_model
        
        return results
    
    def train_location_models(
        self,
        location_id: int,
        sales_data_by_item: Dict[int, pd.DataFrame],
        feature_columns: List[str] = None
    ) -> Dict[int, Dict[str, Any]]:
        """Train models for all menu items in a location"""
        
        models_by_item = {}
        
        for menu_item_id, sales_df in sales_data_by_item.items():
            logger.info(f"Training models for item {menu_item_id}...")
            
            result = self.train_all_models(sales_df, feature_columns)
            models_by_item[menu_item_id] = result
        
        return models_by_item
    
    def predict_demand(
        self,
        model_name: str,
        model_obj: Any,
        current_features: np.ndarray,
        feature_names: List[str] = None,
        scaler: Any = None
    ) -> Dict[str, Any]:
        """Make predictions using specified model"""
        
        if model_name == 'xgboost':
            if not self.xgboost_trainer:
                return {'status': 'error', 'message': 'xgboost trainer unavailable'}
            return self.xgboost_trainer.predict(model_obj, current_features, feature_names or [])
        elif model_name == 'sarimax':
            if not self.sarimax_trainer:
                return {'status': 'error', 'message': 'sarimax trainer unavailable'}
            return self.sarimax_trainer.predict(model_obj, steps=1)
        elif model_name == 'lstm':
            if not self.lstm_trainer:
                return {'status': 'error', 'message': 'lstm trainer unavailable'}
            return self.lstm_trainer.predict(model_obj, scaler, current_features)
        else:
            return {
                'status': 'error',
                'message': f'Unknown model type: {model_name}'
            }
    
    def get_model_comparison(
        self,
        training_results: Dict[str, Any]
    ) -> Dict[str, Dict[str, float]]:
        """Get comparison metrics for all models"""
        
        comparison = {}
        
        for model_name, result in training_results.items():
            if result.get('status') == 'success':
                comparison[model_name] = {
                    'mae': result.get('mae'),
                    'rmse': result.get('rmse'),
                    'mape': result.get('mape'),
                    'validation_score': result.get('validation_score'),
                    'train_score': result.get('train_score')
                }
        
        return comparison
    
    @staticmethod
    def _select_best_model(models_results: Dict[str, Dict[str, Any]]) -> str:
        """Select best model based on validation score"""
        
        best_score = -float('inf')
        best_model = None
        
        for model_name, result in models_results.items():
            if result.get('status') == 'success':
                score = result.get('validation_score', -float('inf'))
                if score > best_score:
                    best_score = score
                    best_model = model_name
        
        return best_model or 'xgboost'  # Default to XGBoost if all fail
    
    def forecast_multiple_steps(
        self,
        model_name: str,
        model_obj: Any,
        steps: int = 7,
        historical_data: np.ndarray = None,
        feature_names: List[str] = None,
        scaler: Any = None
    ) -> List[Dict[str, float]]:
        """Forecast multiple steps ahead"""
        
        forecasts = []
        
        # For models that support multi-step, use direct method
        if model_name == 'sarimax':
            if not self.sarimax_trainer:
                return forecasts
            result = self.sarimax_trainer.predict(model_obj, steps=steps)
            return result.get('predictions', [])
        
        # For other models, use iterative forecasting
        # This is a simplified approach - in production, use proper multi-step strategies
        for _ in range(steps):
            if model_name == 'xgboost' and historical_data is not None:
                if not self.xgboost_trainer:
                    pred = {'predicted_quantity': 0, 'status': 'error'}
                else:
                    pred = self.xgboost_trainer.predict(model_obj, historical_data, feature_names or [])
            elif model_name == 'lstm' and historical_data is not None:
                if not self.lstm_trainer:
                    pred = {'predicted_quantity': 0, 'status': 'error'}
                else:
                    pred = self.lstm_trainer.predict(model_obj, scaler, historical_data)
            else:
                pred = {'predicted_quantity': 0, 'status': 'error'}
            
            if pred.get('status') == 'success':
                forecasts.append({
                    'step': len(forecasts) + 1,
                    'predicted_quantity': pred.get('predicted_quantity'),
                    'confidence_interval_lower': pred.get('confidence_interval_lower'),
                    'confidence_interval_upper': pred.get('confidence_interval_upper')
                })
        
        return forecasts
    
    def save_trained_models(
        self,
        location_id: int,
        menu_item_id: int,
        training_results: Dict[str, Any]
    ) -> Dict[str, str]:
        """Save all trained models"""
        
        saved_paths = {}
        
        # Save XGBoost
        if training_results.get('xgboost', {}).get('status') == 'success':
            model = training_results['xgboost'].get('model')
            if model and self.xgboost_trainer:
                model_name = f"{self.build_model_stem(location_id, menu_item_id)}_xgboost"
                path = self.xgboost_trainer.save_model(model, model_name)
                saved_paths['xgboost'] = path
        
        # Save SARIMAX
        if training_results.get('sarimax', {}).get('status') == 'success':
            model = training_results['sarimax'].get('model')
            if model and self.sarimax_trainer:
                model_name = self.build_model_stem(location_id, menu_item_id)
                path = self.sarimax_trainer.save_model(model, model_name)
                saved_paths['sarimax'] = path
        
        # Save LSTM
        if training_results.get('lstm', {}).get('status') == 'success':
            model = training_results['lstm'].get('model')
            scaler = training_results['lstm'].get('scaler')
            if model and scaler and self.lstm_trainer:
                model_name = self.build_model_stem(location_id, menu_item_id)
                model_path, scaler_path = self.lstm_trainer.save_model(model, scaler, model_name)
                saved_paths['lstm'] = model_path
                saved_paths['lstm_scaler'] = scaler_path
        
        return saved_paths
