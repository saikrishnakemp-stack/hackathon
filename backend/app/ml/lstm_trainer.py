import pandas as pd
import numpy as np
from tensorflow import keras
from tensorflow.keras import layers, Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from sklearn.preprocessing import MinMaxScaler
from typing import Dict, Tuple, List, Any
import joblib
import os
from datetime import datetime
import warnings
from app.utils.timezone import ist_now

warnings.filterwarnings('ignore')
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Suppress TensorFlow logging


class LSTMTrainer:
    """Train and manage LSTM models for demand forecasting"""
    
    def __init__(self, model_dir: str = "models"):
        self.model_dir = model_dir
        self.scaler = MinMaxScaler(feature_range=(0, 1))
        self.lookback = 7  # Use 7 days of history
        
        if not os.path.exists(model_dir):
            os.makedirs(model_dir)
    
    def prepare_sequences(
        self,
        data: np.ndarray,
        lookback: int = 7
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Prepare sequences for LSTM"""
        X, y = [], []
        
        for i in range(len(data) - lookback):
            X.append(data[i:i + lookback])
            y.append(data[i + lookback])
        
        return np.array(X), np.array(y)
    
    def train(
        self,
        df: pd.DataFrame,
        feature_columns: List[str] = None,
        epochs: int = 50,
        batch_size: int = 16,
        n_splits: int = 5,
        min_train_size: int = 21
    ) -> Dict[str, Any]:
        """Train LSTM model with rolling time series validation"""
        
        if 'quantity_sold' not in df.columns:
            return {
                'status': 'error',
                'message': 'quantity_sold column not found',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
        
        try:
            data = df['quantity_sold'].values.reshape(-1, 1).astype(float)

            if len(data) < self.lookback + 10:
                return {
                    'status': 'error',
                    'message': f'Insufficient data: need at least {self.lookback + 10} observations, got {len(data)}',
                    'mae': None,
                    'rmse': None,
                    'mape': None,
                    'validation_score': 0
                }

            n_splits = int(max(2, min(n_splits, 8)))
            min_train_size = int(max(self.lookback + 7, min_train_size))

            fold_metrics = []
            n = len(data)
            fold_size = max(1, (n - min_train_size) // n_splits)

            fold_epochs = max(5, min(epochs, 15))

            for i in range(n_splits):
                train_end = min_train_size + i * fold_size
                test_end = min(train_end + fold_size, n)
                if train_end >= n or test_end <= train_end:
                    continue

                train_data = data[:train_end]
                test_data = data[train_end - self.lookback:test_end]
                if len(test_data) <= self.lookback:
                    continue

                scaler = MinMaxScaler(feature_range=(0, 1))
                train_scaled = scaler.fit_transform(train_data)
                test_scaled = scaler.transform(test_data)

                X_train, y_train = self.prepare_sequences(train_scaled, self.lookback)
                X_test, y_test = self.prepare_sequences(test_scaled, self.lookback)
                if len(X_train) < 5 or len(X_test) < 1:
                    continue

                model = Sequential([
                    LSTM(64, activation='relu', input_shape=(self.lookback, 1), return_sequences=True),
                    Dropout(0.2),
                    LSTM(32, activation='relu', return_sequences=False),
                    Dropout(0.2),
                    Dense(16, activation='relu'),
                    Dense(1)
                ])
                model.compile(optimizer='adam', loss='mse', metrics=['mae'])

                model.fit(
                    X_train, y_train,
                    epochs=fold_epochs,
                    batch_size=batch_size,
                    validation_split=0.1,
                    verbose=0
                )

                y_pred_scaled = model.predict(X_test, verbose=0)
                y_test_unscaled = scaler.inverse_transform(y_test.reshape(-1, 1))
                y_pred_unscaled = scaler.inverse_transform(y_pred_scaled)

                metrics = self._calculate_metrics(y_test_unscaled.flatten(), y_pred_unscaled.flatten())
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

            # Train final model on full data
            self.scaler = MinMaxScaler(feature_range=(0, 1))
            data_scaled = self.scaler.fit_transform(data)
            X, y = self.prepare_sequences(data_scaled, self.lookback)

            final_model = Sequential([
                LSTM(64, activation='relu', input_shape=(self.lookback, 1), return_sequences=True),
                Dropout(0.2),
                LSTM(32, activation='relu', return_sequences=False),
                Dropout(0.2),
                Dense(16, activation='relu'),
                Dense(1)
            ])
            final_model.compile(optimizer='adam', loss='mse', metrics=['mae'])
            final_model.fit(
                X, y,
                epochs=epochs,
                batch_size=batch_size,
                validation_split=0.1,
                verbose=0
            )

            return {
                'status': 'success',
                'model': final_model,
                'scaler': self.scaler,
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
                'message': f'LSTM training failed: {str(e)}',
                'mae': None,
                'rmse': None,
                'mape': None,
                'validation_score': 0
            }
    
    def predict(
        self,
        model: keras.Model,
        scaler: MinMaxScaler,
        last_sequence: np.ndarray
    ) -> Dict[str, Any]:
        """Make predictions with LSTM"""
        try:
            # Ensure correct shape
            last_sequence = np.asarray(last_sequence).reshape(1, self.lookback, 1)
            
            # Predict
            prediction_scaled = model.predict(last_sequence, verbose=0)
            prediction = scaler.inverse_transform(prediction_scaled)[0, 0]
            
            # Ensure non-negative
            prediction = max(0, float(prediction))
            
            return {
                'predicted_quantity': prediction,
                'confidence_interval_lower': max(0, prediction * 0.85),
                'confidence_interval_upper': prediction * 1.15,
                'status': 'success'
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e),
                'predicted_quantity': None
            }
    
    def save_model(self, model: keras.Model, scaler: MinMaxScaler, model_name: str) -> Tuple[str, str]:
        """Save trained model and scaler to disk"""
        model_path = os.path.join(self.model_dir, f"{model_name}_lstm.h5")
        scaler_path = os.path.join(self.model_dir, f"{model_name}_lstm_scaler.joblib")
        
        model.save(model_path)
        joblib.dump(scaler, scaler_path)
        
        return model_path, scaler_path
    
    def load_model(self, model_name: str) -> Tuple[keras.Model, MinMaxScaler]:
        """Load model and scaler from disk"""
        model_path = os.path.join(self.model_dir, f"{model_name}_lstm.h5")
        scaler_path = os.path.join(self.model_dir, f"{model_name}_lstm_scaler.joblib")
        
        model = None
        scaler = None
        
        if os.path.exists(model_path):
            model = keras.models.load_model(model_path)
        
        if os.path.exists(scaler_path):
            scaler = joblib.load(scaler_path)
        
        return model, scaler
    
    @staticmethod
    def _calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
        """Calculate evaluation metrics"""
        y_true = np.asarray(y_true, dtype=float)
        y_pred = np.asarray(y_pred, dtype=float)
        
        # Ensure non-negative
        y_pred = np.maximum(y_pred, 0)
        
        # Mean Absolute Error
        mae = float(np.mean(np.abs(y_true - y_pred)))
        
        # Root Mean Squared Error
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        
        # Mean Absolute Percentage Error
        mask = y_true > 0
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
            'r2': max(0, r2),
            'train_r2': max(0, r2)
        }
