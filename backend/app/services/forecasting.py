import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import date, datetime, timedelta
from app.services.weather import WeatherService
from app.utils.processors import DataProcessor
from app.utils.timezone import ist_today
import logging

logger = logging.getLogger(__name__)


class ForecastingService:
    """Service for generating demand forecasts with real-time data"""
    
    def __init__(self):
        self.weather_service = WeatherService()
    
    def predict_demand_with_weather(
        self,
        current_date: date,
        location_latitude: float,
        location_longitude: float,
        location_city: str,
        historical_data: pd.DataFrame,
        model_obj: Any = None,
        model_type: str = 'xgboost'
    ) -> Dict[str, Any]:
        """
        Predict demand considering weather conditions
        """
        
        try:
            # Get current and forecast weather
            current_weather = self.weather_service.get_current_weather(
                location_latitude,
                location_longitude,
                location_city
            )
            
            weather_forecast = self.weather_service.get_forecast(
                location_latitude,
                location_longitude,
                days=7,
                city=location_city
            )
            
            if current_weather['status'] != 'success':
                logger.warning("Could not fetch current weather")
            
            if weather_forecast['status'] != 'success':
                logger.warning("Could not fetch weather forecast")
            
            # Create features from current date
            prediction_date = pd.Timestamp(current_date)
            features = self._create_date_features(prediction_date)
            
            # Add weather features from current weather
            if current_weather['status'] == 'success':
                weather = current_weather.get('weather', {})
                features.update({
                    'temperature': weather.get('temperature'),
                    'humidity': weather.get('humidity'),
                    'weather_condition': weather.get('condition'),
                    'rainfall': weather.get('rainfall'),
                    'wind_speed': weather.get('wind_speed')
                })
            
            # Add historical statistics
            if not historical_data.empty:
                features.update(self._extract_historical_features(historical_data))
            
            # Make prediction
            prediction_result = {
                'date': current_date.isoformat(),
                'features': features,
                'model_type': model_type
            }
            
            # Add weather forecast for next 7 days
            if weather_forecast['status'] == 'success':
                forecasts = weather_forecast.get('forecasts', [])
                prediction_result['weather_forecast'] = forecasts[:7]
            
            return prediction_result
        
        except Exception as e:
            logger.error(f"Error in demand prediction: {str(e)}")
            return {
                'status': 'error',
                'message': str(e)
            }
    
    def estimate_waste_reduction(
        self,
        predicted_quantity: float,
        historical_avg: float,
        historical_std: float,
        historical_waste_ratio: float = 0.15,
        ingredient_cost_per_unit: float | None = None
    ) -> Dict[str, Any]:
        """
        Estimate potential waste reduction based on accurate prediction
        
        waste_ratio: typical waste percentage (default 15%)
        """
        
        # Current waste with average overpreparing
        overprepare_factor = 1.2  # Typically prepare 20% extra
        current_prep = historical_avg * overprepare_factor
        current_waste = (current_prep - historical_avg) * historical_waste_ratio
        
        # Potential waste with accurate prediction
        accurate_prep = predicted_quantity * 1.05  # 5% safety margin
        potential_waste = max(0, (accurate_prep - predicted_quantity) * 0.05)
        
        # Calculate savings
        waste_reduction = current_waste - potential_waste
        waste_reduction_percentage = (waste_reduction / current_waste * 100) if current_waste > 0 else 0
        
        cost_savings = None
        if ingredient_cost_per_unit is not None:
            cost_savings = float(waste_reduction * max(0.0, float(ingredient_cost_per_unit)))

        return {
            'current_waste_estimate': float(current_waste),
            'potential_waste_estimate': float(potential_waste),
            'estimated_waste_reduction': float(waste_reduction),
            'waste_reduction_percentage': float(waste_reduction_percentage),
            'cost_savings_potential': cost_savings
        }
    
    def get_inventory_recommendation(
        self,
        predicted_quantity: float,
        confidence_lower: float,
        confidence_upper: float,
        ingredient_cost_per_unit: float = 2.0,
        holding_cost_per_unit: float = 0.5
    ) -> Dict[str, Any]:
        """
        Provide inventory optimization recommendation
        """
        
        # Recommended purchase should cover predicted demand with safety margin
        recommended_quantity = predicted_quantity * 1.1  # 10% safety buffer
        
        # Calculate cost implications
        purchase_cost = recommended_quantity * ingredient_cost_per_unit
        holding_cost = holding_cost_per_unit * recommended_quantity
        total_cost = purchase_cost + holding_cost
        
        # Cost of stockout
        stockout_cost = (confidence_upper - predicted_quantity) * 5  # Assume $5 lost revenue per unit
        
        return {
            'recommended_quantity': float(recommended_quantity),
            'confidence_range': {
                'lower': float(confidence_lower),
                'upper': float(confidence_upper)
            },
            'costs': {
                'ingredient_cost': float(purchase_cost),
                'holding_cost': float(holding_cost),
                'total_cost': float(total_cost),
                'stockout_risk_cost': float(stockout_cost)
            },
            'recommendation': self._get_recommendation_text(
                predicted_quantity,
                confidence_lower,
                confidence_upper
            )
        }
    
    def get_daily_report(
        self,
        location_id: int,
        menu_items: List[Dict[str, Any]],
        forecasts: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate daily waste reduction report"""
        
        total_waste_reduction = 0
        total_cost_savings = 0.0
        has_cost_savings = False
        items_with_high_reduction = []
        
        for forecast in forecasts:
            if forecast.get('estimated_waste_reduction', 0) > 0:
                total_waste_reduction += forecast['estimated_waste_reduction']
                cost = forecast.get('cost_savings_potential')
                if cost is not None:
                    total_cost_savings += float(cost)
                    has_cost_savings = True
                
                if forecast.get('waste_reduction_percentage', 0) > 20:
                    items_with_high_reduction.append({
                        'menu_item_id': forecast['menu_item_id'],
                        'reduction_percentage': forecast['waste_reduction_percentage'],
                        'quantity': forecast['predicted_demand']
                    })
        
        return {
            'date': ist_today().isoformat(),
            'location_id': location_id,
            'total_items_forecasted': len(forecasts),
            'total_waste_reduction_potential': float(total_waste_reduction),
            'total_cost_savings_potential': float(total_cost_savings) if has_cost_savings else None,
            'high_impact_items': items_with_high_reduction,
            'summary': (
                f"Potential to reduce {total_waste_reduction:.1f} units of waste ({total_cost_savings:.2f}$ savings)"
                if has_cost_savings
                else f"Potential to reduce {total_waste_reduction:.1f} units of waste (cost savings unavailable: ingredient cost missing)"
            )
        }
    
    @staticmethod
    def _create_date_features(timestamp: pd.Timestamp) -> Dict[str, Any]:
        """Create temporal features from date"""
        
        return {
            'date': timestamp.date().isoformat(),
            'year': timestamp.year,
            'month': timestamp.month,
            'day': timestamp.day,
            'day_of_week': timestamp.dayofweek,
            'quarter': timestamp.quarter,
            'week_of_year': timestamp.isocalendar()[1],
            'is_weekend': int(timestamp.dayofweek >= 5),
            'is_month_start': int(timestamp.is_month_start),
            'is_month_end': int(timestamp.is_month_end)
        }
    
    @staticmethod
    def _extract_historical_features(df: pd.DataFrame) -> Dict[str, float]:
        """Extract features from historical data"""
        
        if df.empty or 'quantity_sold' not in df.columns:
            return {}
        
        quantities = df['quantity_sold'].dropna()
        
        if len(quantities) == 0:
            return {}
        
        return {
            'historical_average': float(quantities.mean()),
            'historical_std': float(quantities.std()),
            'historical_min': float(quantities.min()),
            'historical_max': float(quantities.max()),
            'historical_median': float(quantities.median()),
            'data_points': len(quantities)
        }
    
    @staticmethod
    def _get_recommendation_text(
        predicted: float,
        lower: float,
        upper: float
    ) -> str:
        """Generate human-readable recommendation"""
        
        confidence_range = upper - lower
        confidence_pct = ((confidence_range) / predicted * 100) if predicted > 0 else 0
        
        if confidence_pct < 10:
            return "High confidence prediction: Prepare exactly as forecasted"
        elif confidence_pct < 25:
            return "Good confidence prediction: Prepare slightly above forecast for safety"
        else:
            return "Lower confidence prediction: Add safety buffer to forecast"
