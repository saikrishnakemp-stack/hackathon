import pandas as pd
from typing import List, Dict, Tuple
from datetime import datetime, date
import numpy as np


class DataProcessor:
    """Process and prepare data for ML models"""
    
    @staticmethod
    def aggregate_sales_data(sales_records: List[Dict]) -> pd.DataFrame:
        """Convert sales records to DataFrame"""
        if not sales_records:
            return pd.DataFrame()
        
        df = pd.DataFrame(sales_records)
        df['date'] = pd.to_datetime(df['date'])
        return df.sort_values('date')
    
    @staticmethod
    def create_time_features(df: pd.DataFrame) -> pd.DataFrame:
        """Create time-based features from date"""
        if df.empty:
            return df
        
        df = df.copy()
        df['date'] = pd.to_datetime(df['date'])
        
        # Extract temporal features
        df['year'] = df['date'].dt.year
        df['month'] = df['date'].dt.month
        df['day'] = df['date'].dt.day
        df['quarter'] = df['date'].dt.quarter
        df['week_of_year'] = df['date'].dt.isocalendar().week
        df['day_of_week'] = df['date'].dt.dayofweek
        df['is_month_start'] = df['date'].dt.is_month_start.astype(int)
        df['is_month_end'] = df['date'].dt.is_month_end.astype(int)
        
        # Cyclical encoding for seasonality
        df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
        df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)
        df['day_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
        df['day_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)
        
        return df
    
    @staticmethod
    def handle_missing_values(df: pd.DataFrame, strategy: str = 'forward_fill') -> pd.DataFrame:
        """Handle missing values in time series data"""
        if df.empty:
            return df
        
        df = df.copy()
        
        if strategy == 'forward_fill':
            df = df.fillna(method='ffill')
            df = df.fillna(method='bfill')
        elif strategy == 'interpolate':
            numeric_columns = df.select_dtypes(include=[np.number]).columns
            for col in numeric_columns:
                numeric_series = pd.to_numeric(df[col], errors='coerce').astype(float)
                df[col] = numeric_series.interpolate(method='linear', limit_direction='both')
        elif strategy == 'mean':
            numeric_columns = df.select_dtypes(include=[np.number]).columns
            for col in numeric_columns:
                df[col] = df[col].fillna(df[col].mean())
        
        return df
    
    @staticmethod
    def create_rolling_features(df: pd.DataFrame, window: int = 7) -> pd.DataFrame:
        """Create rolling statistics features"""
        if df.empty or len(df) < window:
            return df
        
        df = df.copy()
        
        if 'quantity_sold' in df.columns:
            df[f'rolling_mean_{window}d'] = df['quantity_sold'].rolling(window=window, min_periods=1).mean()
            df[f'rolling_std_{window}d'] = df['quantity_sold'].rolling(window=window, min_periods=1).std()
            df[f'rolling_min_{window}d'] = df['quantity_sold'].rolling(window=window, min_periods=1).min()
            df[f'rolling_max_{window}d'] = df['quantity_sold'].rolling(window=window, min_periods=1).max()
        
        return df
    
    @staticmethod
    def create_lag_features(df: pd.DataFrame, lags: List[int] = [1, 7, 14, 30]) -> pd.DataFrame:
        """Create lag features for time series"""
        if df.empty:
            return df
        
        df = df.copy()
        
        if 'quantity_sold' in df.columns:
            for lag in lags:
                df[f'lag_{lag}'] = df['quantity_sold'].shift(lag)
        
        return df
    
    @staticmethod
    def normalize_features(df: pd.DataFrame, columns: List[str] = None) -> Tuple[pd.DataFrame, Dict]:
        """Normalize numerical features using standardization"""
        if df.empty:
            return df, {}
        
        df = df.copy()
        normalizers = {}
        
        if columns is None:
            columns = df.select_dtypes(include=[np.number]).columns
        
        for col in columns:
            if col in df.columns:
                mean = df[col].mean()
                std = df[col].std()
                if std > 0:
                    df[col] = (df[col] - mean) / std
                    normalizers[col] = {'mean': mean, 'std': std}
        
        return df, normalizers
    
    @staticmethod
    def prepare_ml_dataset(
        sales_df: pd.DataFrame,
        test_size: float = 0.2
    ) -> Tuple[pd.DataFrame, pd.DataFrame, List[str]]:
        """Prepare complete dataset for ML training"""
        if sales_df.empty:
            return sales_df, sales_df, []
        
        df = sales_df.copy()
        
        # Create features
        df = DataProcessor.create_time_features(df)
        df = DataProcessor.create_rolling_features(df, window=7)
        df = DataProcessor.create_lag_features(df, lags=[1, 7, 14])
        df = DataProcessor.handle_missing_values(df, strategy='interpolate')
        
        # Select features for modeling (exclude identifiers and target)
        exclude_cols = {'date', 'location_id', 'menu_item_id', 'quantity_sold', 'id', 'created_at'}
        feature_columns = [col for col in df.columns if col not in exclude_cols and df[col].dtype != 'object']
        
        # Train-test split
        split_idx = int(len(df) * (1 - test_size))
        train_df = df.iloc[:split_idx]
        test_df = df.iloc[split_idx:]
        
        return train_df, test_df, feature_columns
    
    @staticmethod
    def get_feature_importance(
        feature_names: List[str],
        feature_importances: List[float]
    ) -> Dict[str, float]:
        """Create feature importance dictionary"""
        return dict(zip(feature_names, feature_importances))
    
    @staticmethod
    def calculate_metrics(
        y_true: List[float],
        y_pred: List[float]
    ) -> Dict[str, float]:
        """Calculate evaluation metrics"""
        y_true = np.array(y_true)
        y_pred = np.array(y_pred)
        
        # Mean Absolute Error
        mae = np.mean(np.abs(y_true - y_pred))
        
        # Root Mean Squared Error
        rmse = np.sqrt(np.mean((y_true - y_pred) ** 2))
        
        # Mean Absolute Percentage Error
        mape = np.mean(np.abs((y_true - y_pred) / (y_true + 1))) * 100
        
        # R-squared
        ss_res = np.sum((y_true - y_pred) ** 2)
        ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        return {
            'mae': float(mae),
            'rmse': float(rmse),
            'mape': float(mape),
            'r2': float(r2)
        }
    
    @staticmethod
    def get_data_statistics(df: pd.DataFrame) -> Dict:
        """Get statistics about the dataset"""
        if df.empty:
            return {}
        
        return {
            'total_records': len(df),
            'date_range': {
                'start': str(df['date'].min()) if 'date' in df.columns else None,
                'end': str(df['date'].max()) if 'date' in df.columns else None
            },
            'quantity_stats': {
                'mean': float(df['quantity_sold'].mean()) if 'quantity_sold' in df.columns else None,
                'std': float(df['quantity_sold'].std()) if 'quantity_sold' in df.columns else None,
                'min': float(df['quantity_sold'].min()) if 'quantity_sold' in df.columns else None,
                'max': float(df['quantity_sold'].max()) if 'quantity_sold' in df.columns else None
            },
            'missing_values': int(df.isnull().sum().sum())
        }
