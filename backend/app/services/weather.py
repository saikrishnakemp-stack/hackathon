import requests
import os
from datetime import datetime, date
from typing import Dict, Optional, Any
import logging
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

logger = logging.getLogger(__name__)


class WeatherService:
    """Service for fetching weather data from WeatherAPI"""
    
    BASE_URL = "https://api.weatherapi.com/v1"
    
    def __init__(self):
        self.api_key = os.getenv("WEATHERAPI_KEY")
        if not self.api_key:
            logger.warning("WEATHERAPI_KEY not set. Weather features will be unavailable.")
    
    def get_current_weather(
        self,
        latitude: float,
        longitude: float,
        city: str = None
    ) -> Dict[str, Any]:
        """Get current weather for a location"""
        
        if not self.api_key:
            raise HTTPException(status_code=503, detail="Weather service unavailable - API key not configured")
        
        try:
            # Validate coordinates
            if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
                raise HTTPException(status_code=400, detail=f"Invalid coordinates: {latitude}, {longitude}")
            
            # Try coordinates first
            location_query = f"{latitude},{longitude}"
            
            response = requests.get(
                f"{self.BASE_URL}/current.json",
                params={
                    "key": self.api_key,
                    "q": location_query,
                    "aqi": "yes"
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return self._parse_weather_response(data)
            elif response.status_code == 400:
                # If coordinates fail, try with city name if available
                if city and city.strip() and city.lower() not in ['selected location', 'location', 'unknown']:
                    logger.warning(f"WeatherAPI 400 for coordinates {latitude}, {longitude} - trying with city: {city}")
                    return self._try_city_weather(city)
                else:
                    # Try reverse geocoding to get a location name
                    logger.warning(f"WeatherAPI 400 for coordinates {latitude}, {longitude} - trying reverse geocoding")
                    return self._try_reverse_geocoding_weather(latitude, longitude)
            elif response.status_code == 401:
                raise HTTPException(status_code=401, detail="WeatherAPI authentication failed - invalid API key")
            elif response.status_code == 403:
                raise HTTPException(status_code=403, detail="WeatherAPI access forbidden - API limit exceeded")
            else:
                raise HTTPException(status_code=response.status_code, detail=f"WeatherAPI error: {response.status_code}")
        
        except requests.exceptions.Timeout:
            raise HTTPException(status_code=504, detail="Weather service timeout")
        except requests.exceptions.ConnectionError:
            raise HTTPException(status_code=503, detail="Weather service connection failed")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Failed to fetch weather: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Weather service error: {str(e)}")
    
    def _try_city_weather(self, city: str) -> Dict[str, Any]:
        """Try to get weather using city name"""
        try:
            # Skip generic city names
            if city.lower() in ['selected location', 'location', 'unknown']:
                raise HTTPException(status_code=400, detail="Generic location name cannot be used for weather lookup")
                
            response = requests.get(
                f"{self.BASE_URL}/current.json",
                params={
                    "key": self.api_key,
                    "q": city,
                    "aqi": "yes"
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return self._parse_weather_response(data)
            else:
                raise HTTPException(status_code=400, detail=f"WeatherAPI unable to find location for city '{city}'")
        except Exception as e:
            logger.error(f"City weather fallback failed: {str(e)}")
            raise HTTPException(status_code=400, detail=f"Unable to get weather for this location")
    
    def _try_reverse_geocoding_weather(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """Try reverse geocoding to get location name, then get weather"""
        try:
            # Use Nominatim reverse geocoding
            response = requests.get(
                f"https://nominatim.openstreetmap.org/reverse?format=json&lat={latitude}&lon={longitude}",
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                city = data.get('address', {}).get('city') or data.get('address', {}).get('town') or data.get('address', {}).get('village')
                
                if city:
                    logger.info(f"Reverse geocoded {latitude}, {longitude} to {city}")
                    return self._try_city_weather(city)
                else:
                    # Use country as fallback
                    country = data.get('address', {}).get('country')
                    if country:
                        logger.info(f"Using country as fallback: {country}")
                        return self._try_city_weather(country)
                    else:
                        # Final fallback for extreme locations
                        logger.warning(f"No reverse geocoding data for {latitude}, {longitude} - using regional fallback")
                        return self._get_regional_weather_fallback(latitude, longitude)
            else:
                # Final fallback for extreme locations
                logger.warning(f"Reverse geocoding failed for {latitude}, {longitude} - using regional fallback")
                return self._get_regional_weather_fallback(latitude, longitude)
                
        except Exception as e:
            logger.error(f"Reverse geocoding fallback failed: {str(e)}")
            # Final fallback for extreme locations
            logger.warning(f"Reverse geocoding error for {latitude}, {longitude} - using regional fallback")
            return self._get_regional_weather_fallback(latitude, longitude)
    
    def _get_regional_weather_fallback(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """Get weather for extreme locations using regional approximation"""
        try:
            # Determine region based on coordinates
            if latitude > 60:
                # Arctic region - try weather for major Arctic cities
                arctic_cities = ["Longyearbyen", "Nuuk", "Tromso", "Barrow", "Alert"]
                for city in arctic_cities:
                    try:
                        return self._try_city_weather(city)
                    except:
                        continue
            elif latitude < -60:
                # Antarctic region - try weather for Antarctic research stations
                antarctic_stations = ["McMurdo", "Vostok", "Amundsen-Scott", "Palmer"]
                for station in antarctic_stations:
                    try:
                        return self._try_city_weather(station)
                    except:
                        continue
            elif abs(longitude) > 150:
                # Pacific region - try major Pacific cities
                pacific_cities = ["Honolulu", "Suva", "Apia", "Nuku'alofa"]
                for city in pacific_cities:
                    try:
                        return self._try_city_weather(city)
                    except:
                        continue
            
            # Ultimate fallback - return error with explanation
            raise HTTPException(status_code=400, detail=f"Unable to get weather for this remote location ({latitude:.2f}, {longitude:.2f}). No nearby weather stations available.")
            
        except Exception as e:
            logger.error(f"Regional weather fallback failed: {str(e)}")
            raise HTTPException(status_code=400, detail=f"Weather unavailable for this remote location")
    
    def get_forecast(
        self,
        latitude: float,
        longitude: float,
        days: int = 7,
        city: str = None
    ) -> Dict[str, Any]:
        """Get weather forecast for next N days"""
        
        if not self.api_key:
            raise HTTPException(status_code=503, detail="Weather service unavailable - API key not configured")
        
        try:
            # Validate coordinates
            if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
                raise HTTPException(status_code=400, detail=f"Invalid coordinates: {latitude}, {longitude}")
            
            location_query = f"{latitude},{longitude}" if latitude and longitude else city
            
            response = requests.get(
                f"{self.BASE_URL}/forecast.json",
                params={
                    "key": self.api_key,
                    "q": location_query,
                    "days": min(days, 10),  # WeatherAPI free tier max 10 days
                    "aqi": "yes"
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return self._parse_forecast_response(data)
            elif response.status_code == 400:
                raise HTTPException(status_code=400, detail=f"WeatherAPI unable to find location for coordinates {latitude}, {longitude}")
            elif response.status_code == 401:
                raise HTTPException(status_code=401, detail="WeatherAPI authentication failed - invalid API key")
            elif response.status_code == 403:
                raise HTTPException(status_code=403, detail="WeatherAPI access forbidden - API limit exceeded")
            else:
                raise HTTPException(status_code=response.status_code, detail=f"WeatherAPI error: {response.status_code}")
        
        except requests.exceptions.Timeout:
            raise HTTPException(status_code=504, detail="Weather service timeout")
        except requests.exceptions.ConnectionError:
            raise HTTPException(status_code=503, detail="Weather service connection failed")
        except Exception as e:
            logger.error(f"Failed to fetch forecast: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Weather service error: {str(e)}")
    
    def get_historical_weather(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
        city: str = None
    ) -> Dict[str, Any]:
        """Get historical weather data (requires paid plan)"""
        
        if not self.api_key:
            return {"status": "unavailable", "data": []}
        
        try:
            location_query = f"{latitude},{longitude}" if latitude and longitude else city
            
            response = requests.get(
                f"{self.BASE_URL}/history.json",
                params={
                    "key": self.api_key,
                    "q": location_query,
                    "dt": str(start_date)
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "status": "success",
                    "data": self._parse_weather_response(data)
                }
            else:
                # Historical data requires paid plan
                logger.info("Historical weather requires paid WeatherAPI plan")
                return {"status": "unavailable", "data": []}
        
        except Exception as e:
            logger.error(f"Failed to fetch historical weather: {str(e)}")
            return {"status": "error", "data": []}
    
    @staticmethod
    def _parse_weather_response(data: Dict) -> Dict[str, Any]:
        """Parse WeatherAPI response"""
        try:
            current = data.get('current', {})
            location = data.get('location', {})
            
            return {
                "status": "success",
                "location": {
                    "city": location.get('name'),
                    "region": location.get('region'),
                    "country": location.get('country'),
                    "latitude": location.get('lat'),
                    "longitude": location.get('lon')
                },
                "weather": {
                    "temperature": current.get('temp_c'),
                    "humidity": current.get('humidity'),
                    "condition": current.get('condition', {}).get('text', 'Unknown'),
                    "wind_speed": current.get('wind_kph'),
                    "pressure": current.get('pressure_mb'),
                    "rainfall": current.get('precip_mm'),
                    "uv_index": current.get('uv'),
                    "feels_like": current.get('feelslike_c'),
                    "is_day": current.get('is_day'),
                    "last_updated": current.get('last_updated_epoch')
                }
            }
        except Exception as e:
            logger.error(f"Error parsing weather response: {str(e)}")
            return {"status": "error", "weather": {}}
    
    @staticmethod
    def _parse_forecast_response(data: Dict) -> Dict[str, Any]:
        """Parse WeatherAPI forecast response"""
        try:
            location = data.get('location', {})
            forecast_days = data.get('forecast', {}).get('forecastday', [])
            
            forecasts = []
            for day in forecast_days:
                day_data = day.get('day', {})
                forecasts.append({
                    "date": day.get('date'),
                    "condition": day_data.get('condition', {}).get('text', 'Unknown'),
                    "avg_temp": day_data.get('avgtemp_c'),
                    "max_temp": day_data.get('maxtemp_c'),
                    "min_temp": day_data.get('mintemp_c'),
                    "avg_humidity": day_data.get('avghumidity'),
                    "rainfall": day_data.get('totalprecip_mm'),
                    "rain_chance": day_data.get('daily_chance_of_rain'),
                    "uv_index": day_data.get('uv')
                })
            
            return {
                "status": "success",
                "location": {
                    "city": location.get('name'),
                    "region": location.get('region'),
                    "country": location.get('country'),
                    "latitude": location.get('lat'),
                    "longitude": location.get('lon')
                },
                "forecasts": forecasts
            }
        except Exception as e:
            logger.error(f"Error parsing forecast response: {str(e)}")
            return {"status": "error", "forecasts": []}
    
    def map_condition_to_category(self, condition: str) -> str:
        """Map WeatherAPI condition to simplified category"""
        condition_lower = condition.lower()
        
        if 'rain' in condition_lower or 'drizzle' in condition_lower:
            return 'Rainy'
        elif 'snow' in condition_lower or 'sleet' in condition_lower:
            return 'Snowy'
        elif 'cloud' in condition_lower or 'overcast' in condition_lower:
            return 'Cloudy'
        elif 'clear' in condition_lower or 'sunny' in condition_lower:
            return 'Sunny'
        elif 'fog' in condition_lower or 'mist' in condition_lower:
            return 'Foggy'
        elif 'thunder' in condition_lower or 'storm' in condition_lower:
            return 'Stormy'
        else:
            return 'Partly Cloudy'
