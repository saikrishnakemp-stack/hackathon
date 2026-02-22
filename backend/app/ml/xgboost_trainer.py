import pandas as pd
import numpy as np
from xgboost import XGBRegressor
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from typing import Dict, Tuple, List, Any
import joblib
import os
from datetime import datetime, timedelta
from app.utils.timezone import ist_now


class XGBoostTrainer:
    """Train and manage XGBoost models for demand forecasting"""
    
    def __init__(self, model_dir: str = "models"):
        self.model_dir = model_dir
        self.scaler = StandardScaler()
        self.best_params = {
            'n_estimators': 100,
            'max_depth': 6,
            'learning_rate': 0.1,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'objective': 'reg:squarederror',
            'random_state': 42
        }
        
        # Create models directory if it doesn't exist
        if not os.path.exists(model_dir):
            os.makedirs(model_dir)
    
    def prepare_features(
        self,
        df: pd.DataFrame,
        feature_columns: List[str]
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Prepare features and target for training"""
        if df.empty or 'quantity_sold' not in df.columns:
            return np.array([]), np.array([]), []
        
        # Handle NaN values
        df = df.dropna(subset=['quantity_sold'])
        
        # Select available features
        available_features = [col for col in feature_columns if col in df.columns]
        
        if not available_features:
            # Fallback to basic features if none available
            available_features = []
            for col in df.columns:
                if df[col].dtype in [np.float64, np.int64] and col not in ['quantity_sold', 'id', 'location_id', 'menu_item_id']:
                    available_features.append(col)
        
        X = df[available_features].fillna(0).values
        y = df['quantity_sold'].values
        
        return X, y, available_features
    
    def train(
        self,
        df: pd.DataFrame,
        feature_columns: List[str],
        test_size: float = 0.2,
        n_splits: int = 5
    ) -> Dict[str, Any]:
        """Train XGBoost model with rolling time series validation"""
        
        # Prepare data
        X, y, used_features = self.prepare_features(df, feature_columns)
        
        if X.size == 0 or y.size == 0:
            return {
                'status': 'error',
                'message': 'Insufficient data for training',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
        
        try:
            # Rolling validation
            min_train_size = max(10, int(len(X) * (1 - test_size)))
            n_splits = int(max(2, min(n_splits, 10)))
            tscv = TimeSeriesSplit(n_splits=n_splits)

            fold_metrics = []
            fold_train_scores = []

            for train_idx, test_idx in tscv.split(X):
                if len(train_idx) < min_train_size or len(test_idx) < 3:
                    continue

                X_train, X_test = X[train_idx], X[test_idx]
                y_train, y_test = y[train_idx], y[test_idx]

                fold_model = XGBRegressor(**self.best_params)
                fold_model.fit(X_train, y_train, verbose=False)

                y_pred_train = fold_model.predict(X_train)
                y_pred_test = fold_model.predict(X_test)

                test_metrics = self._calculate_metrics(y_test, y_pred_test)
                train_metrics = self._calculate_metrics(y_train, y_pred_train)

                fold_metrics.append(test_metrics)
                fold_train_scores.append(train_metrics.get('r2'))

            if not fold_metrics:
                return {
                    'status': 'error',
                    'message': 'Insufficient training data for rolling validation',
                    'mae': None,
                    'rmse': None,
                    'mape': None,
                    'validation_score': 0
                }

            mae = float(np.mean([m['mae'] for m in fold_metrics]))
            rmse = float(np.mean([m['rmse'] for m in fold_metrics]))
            mape = float(np.mean([m['mape'] for m in fold_metrics]))
            r2 = float(np.mean([m['r2'] for m in fold_metrics]))
            train_r2 = float(np.mean([s for s in fold_train_scores if s is not None])) if fold_train_scores else r2

            # Train final model on full data
            model = XGBRegressor(**self.best_params)
            model.fit(X, y, verbose=False)

            feature_importance = dict(zip(used_features, model.feature_importances_))

            return {
                'status': 'success',
                'model': model,
                'feature_names': used_features,
                'feature_importance': feature_importance,
                'mae': mae,
                'rmse': rmse,
                'mape': mape,
                'validation_score': r2,
                'train_score': train_r2,
                'training_timestamp': ist_now().isoformat(),
                'folds': fold_metrics
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e),
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
    
    def predict(
        self,
        model: XGBRegressor,
        features: np.ndarray,
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """Make predictions with confidence intervals"""
        try:
            prediction = model.predict(features.reshape(1, -1))[0]
            
            # Estimate confidence interval (basic approach)
            # Using prediction ± 20% as rough confidence bounds
            confidence_lower = max(0, prediction * 0.8)
            confidence_upper = prediction * 1.2
            
            return {
                'predicted_quantity': float(prediction),
                'confidence_interval_lower': float(confidence_lower),
                'confidence_interval_upper': float(confidence_upper),
                'status': 'success'
            }
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e),
                'predicted_quantity': None
            }
    
    def save_model(self, model: XGBRegressor, model_name: str) -> str:
        """Save trained model to disk"""
        filepath = os.path.join(self.model_dir, f"{model_name}.joblib")
        joblib.dump(model, filepath)
        return filepath
    
    def load_model(self, model_name: str) -> XGBRegressor:
        """Load model from disk"""
        filepath = os.path.join(self.model_dir, f"{model_name}.joblib")
        if os.path.exists(filepath):
            return joblib.load(filepath)
        return None
    
    @staticmethod
    def _calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
        """Calculate evaluation metrics"""
        y_true = np.asarray(y_true)
        y_pred = np.asarray(y_pred)
        
        # Ensure non-negative predictions
        y_pred = np.maximum(y_pred, 0)
        
        # Mean Absolute Error
        mae = float(np.mean(np.abs(y_true - y_pred)))
        
        # Root Mean Squared Error
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        
        # Mean Absolute Percentage Error (avoid division by zero)
        mask = y_true != 0
        if np.any(mask):
            mape = float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)
        else:
            mape = 0.0
        
        # R-squared
        ss_res = np.sum((y_true - y_pred) ** 2)
        ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
        r2 = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
        
        # Train R-squared (for multi-metric return)
        train_r2 = r2  # This is placeholder; in real scenario, pass train scores separately
        
        return {
            'mae': mae,
            'rmse': rmse,
            'mape': mape,
            'r2': r2,
            'train_r2': train_r2
        }
