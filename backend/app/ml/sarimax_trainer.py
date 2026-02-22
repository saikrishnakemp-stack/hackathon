import pandas as pd
import numpy as np
from statsmodels.tsa.statespace.sarimax import SARIMAX
from typing import Dict, Tuple, List, Any
import warnings
import joblib
import os
from datetime import datetime
from app.utils.timezone import ist_now

warnings.filterwarnings('ignore')


class SARIMAXTrainer:
    """Train and manage SARIMAX models for seasonal time series forecasting"""
    
    def __init__(self, model_dir: str = "models"):
        self.model_dir = model_dir
        self.order = (1, 1, 1)  # (p, d, q)
        self.seasonal_order = (1, 1, 1, 7)  # (P, D, Q, s) - 7 for weekly seasonality
        
        if not os.path.exists(model_dir):
            os.makedirs(model_dir)
    
    def train(
        self,
        df: pd.DataFrame,
        feature_columns: List[str] = None,
        n_splits: int = 5,
        min_train_size: int = 21
    ) -> Dict[str, Any]:
        """Train SARIMAX model with rolling time series validation"""
        
        # Extract target variable
        if 'quantity_sold' not in df.columns:
            return {
                'status': 'error',
                'message': 'quantity_sold column not found',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
        
        # Prepare data
        if 'date' in df.columns:
            df = df.set_index('date').sort_index()
        
        y = df['quantity_sold'].astype(float)
        
        # Check minimum data requirements
        if len(y) < 30:
            return {
                'status': 'error',
                'message': f'Insufficient data: need at least 30 observations, got {len(y)}',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
        
        try:
            n_splits = int(max(2, min(n_splits, 10)))
            min_train_size = int(max(14, min_train_size))

            fold_metrics = []
            n = len(y)
            fold_size = max(1, (n - min_train_size) // n_splits)

            for i in range(n_splits):
                train_end = min_train_size + i * fold_size
                test_end = min(train_end + fold_size, n)

                if train_end >= n or test_end <= train_end:
                    continue

                train_data = y.iloc[:train_end]
                test_data = y.iloc[train_end:test_end]
                if len(test_data) < 1:
                    continue

                model = SARIMAX(
                    train_data,
                    order=self.order,
                    seasonal_order=self.seasonal_order,
                    enforce_stationarity=False,
                    enforce_invertibility=False
                )
                results = model.fit(low_memory=True, disp=False)
                y_test_pred = results.get_forecast(steps=len(test_data)).predicted_mean
                y_test_pred = np.maximum(y_test_pred, 0)
                metrics = self._calculate_metrics(test_data.values, y_test_pred.values)
                fold_metrics.append(metrics)

            if not fold_metrics:
                return {
                    'status': 'error',
                    'message': 'Insufficient data for rolling validation',
                    'mae': None,
                    'rmse': None,
                    'mape': None,
                    'validation_score': 0
                }

            mae = float(np.mean([m['mae'] for m in fold_metrics]))
            rmse = float(np.mean([m['rmse'] for m in fold_metrics]))
            mape = float(np.mean([m['mape'] for m in fold_metrics]))
            r2 = float(np.mean([m['r2'] for m in fold_metrics]))

            final_model = SARIMAX(
                y,
                order=self.order,
                seasonal_order=self.seasonal_order,
                enforce_stationarity=False,
                enforce_invertibility=False
            )
            final_results = final_model.fit(low_memory=True, disp=False)

            return {
                'status': 'success',
                'model': final_results,
                'feature_names': [],
                'feature_importance': {},
                'mae': mae,
                'rmse': rmse,
                'mape': mape,
                'validation_score': r2,
                'train_score': r2,
                'training_timestamp': ist_now().isoformat(),
                'folds': fold_metrics
            }

        except Exception as e:
            return {
                'status': 'error',
                'message': f'SARIMAX training failed: {str(e)}',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
    
    def predict(
        self,
        model: Any,
        steps: int = 1
    ) -> Dict[str, Any]:
        """Make future predictions"""
        try:
            # Get forecast
            forecast_result = model.get_forecast(steps=steps)
            forecast = forecast_result.predicted_mean
            
            # Get confidence interval
            conf_int = forecast_result.conf_int()
            
            # Handle negative predictions
            forecast = np.maximum(forecast, 0)
            
            predictions = []
            for i in range(steps):
                pred_value = float(forecast.iloc[i]) if i < len(forecast) else 0
                lower = float(conf_int.iloc[i, 0]) if i < len(conf_int) else 0
                upper = float(conf_int.iloc[i, 1]) if i < len(conf_int) else pred_value * 1.5
                
                predictions.append({
                    'step': i + 1,
                    'predicted_quantity': max(0, pred_value),
                    'confidence_interval_lower': max(0, lower),
                    'confidence_interval_upper': max(0, upper)
                })
            
            return {
                'status': 'success',
                'predictions': predictions,
                'primary_prediction': float(np.maximum(forecast.iloc[0], 0))
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e),
                'predicted_quantity': None
            }
    
    def save_model(self, model: Any, model_name: str) -> str:
        """Save trained model to disk"""
        filepath = os.path.join(self.model_dir, f"{model_name}_sarimax.joblib")
        joblib.dump(model, filepath)
        return filepath
    
    def load_model(self, model_name: str) -> Any:
        """Load model from disk"""
        filepath = os.path.join(self.model_dir, f"{model_name}_sarimax.joblib")
        if os.path.exists(filepath):
            return joblib.load(filepath)
        return None
    
    @staticmethod
    def _calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
        """Calculate evaluation metrics"""
        y_true = np.asarray(y_true, dtype=float)
        y_pred = np.asarray(y_pred, dtype=float)
        
        # Ensure same length
        min_len = min(len(y_true), len(y_pred))
        y_true = y_true[:min_len]
        y_pred = y_pred[:min_len]
        
        # Ensure non-negative
        y_pred = np.maximum(y_pred, 0)
        
        # Mean Absolute Error
        mae = float(np.mean(np.abs(y_true - y_pred)))
        
        # Root Mean Squared Error
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        
        # Mean Absolute Percentage Error
        mask = y_true != 0
        if np.any(mask):
            mape = float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)
        else:
            mape = 0.0
        
        # R-squared
        ss_res = np.sum((y_true - y_pred) ** 2)
        ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
        r2 = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
        
        return {
            'mae': mae,
            'rmse': rmse,
            'mape': mape,
            'r2': max(0, r2),  # R² can be negative, but we cap at 0
            'train_r2': max(0, r2)
        }
