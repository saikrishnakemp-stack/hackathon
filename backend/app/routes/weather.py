from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Location
from app.services.weather import WeatherService
from typing import Optional
import requests
import logging
import re

router = APIRouter()
logger = logging.getLogger(__name__)


def _nominatim_headers() -> dict:
    return {
        'User-Agent': 'FoodWasteForecast/1.0 (contact: local-dev)',
        'Accept': 'application/json',
        'Accept-Language': 'en-US,en;q=0.9',
    }

@router.get("/test")
async def test_endpoint():
    """Test endpoint to verify routing works"""
    return {"message": "Weather router is working"}

@router.get("/reverse-geocode")
async def reverse_geocode(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude")
):
    """Reverse geocode coordinates to get location name"""
    logger.info(f"Reverse geocoding coordinates: {lat}, {lon}")
    try:
        last_error = None
        for timeout_secs in (10, 20):
            try:
                response = requests.get(
                    f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}",
                    headers=_nominatim_headers(),
                    timeout=timeout_secs
                )
                if response.status_code == 200:
                    data = response.json()
                    logger.info(f"Reverse geocode success: {data.get('display_name', 'No address')}")
                    return data
                last_error = f"status={response.status_code}"
            except Exception as e:
                last_error = str(e)

        logger.warning(f"Reverse geocode fallback used for {lat},{lon}: {last_error}")
        return {
            "display_name": f"Lat: {lat:.4f}, Lng: {lon:.4f}",
            "address": {
                "city": "Selected Location"
            }
        }
    except Exception as e:
        logger.error(f"Failed to reverse geocode: {str(e)}")
        return {
            "display_name": f"Lat: {lat:.4f}, Lng: {lon:.4f}",
            "address": {
                "city": "Selected Location"
            }
        }


@router.get("/weather/reverse-geocode")
async def reverse_geocode_compat(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude")
):
    """Compatibility route for frontend path /api/weather/reverse-geocode"""
    return await reverse_geocode(lat=lat, lon=lon)

@router.get("/geocode")
async def geocode(q: str = Query(..., description="Query string to search for locations")):
    """Geocode search for locations using live Nominatim API"""
    logger.info(f"Geocoding query: {q}")

    coord_match = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$", q)
    if coord_match:
        lat = float(coord_match.group(1))
        lon = float(coord_match.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return [{
                'lat': str(lat),
                'lon': str(lon),
                'display_name': f'Lat: {lat:.4f}, Lng: {lon:.4f}',
                'name': 'Selected Location'
            }]
    
    try:
        # Primary: Nominatim with retry
        for timeout_secs in (10, 20):
            try:
                response = requests.get(
                    f"https://nominatim.openstreetmap.org/search?format=json&q={q}&limit=5",
                    headers=_nominatim_headers(),
                    timeout=timeout_secs
                )
                if response.status_code == 200:
                    data = response.json()
                    if data and len(data) > 0:
                        logger.info(f"Geocode success (nominatim): {len(data)} results")
                        result = data[0]
                        return [{
                            'lat': result.get('lat', ''),
                            'lon': result.get('lon', ''),
                            'display_name': result.get('display_name', q),
                            'name': result.get('name', q)
                        }]
            except Exception:
                pass

        # Fallback: Open-Meteo geocoding
        fallback = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": q, "count": 1, "language": "en", "format": "json"},
            timeout=12
        )
        if fallback.status_code == 200:
            body = fallback.json() or {}
            results = body.get("results") or []
            if results:
                r = results[0]
                display = f"{r.get('name', q)}, {r.get('country', '')}".strip(', ')
                return [{
                    'lat': str(r.get('latitude', '')),
                    'lon': str(r.get('longitude', '')),
                    'display_name': display,
                    'name': r.get('name', q)
                }]

        raise HTTPException(status_code=404, detail=f"Location '{q}' not found")
            
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=504, detail="Geocoding service timeout")
    except requests.exceptions.ConnectionError:
        raise HTTPException(status_code=503, detail="Geocoding service connection failed")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Nominatim API error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Geocoding service error: {str(e)}")


@router.get("/weather/geocode")
async def geocode_compat(q: str = Query(..., description="Query string to search for locations")):
    """Compatibility route for frontend path /api/weather/geocode"""
    return await geocode(q=q)

@router.get("/weather")
async def get_weather(
    location_id: int = Query(..., description="Location ID to get weather for"),
    db: Session = Depends(get_db)
) -> dict:
    """Get current weather for a location"""
    try:
        # Get location from database
        location = db.query(Location).filter(Location.id == location_id).first()
        if not location:
            raise HTTPException(status_code=404, detail="Location not found")

        # Get weather data
        weather_service = WeatherService()
        weather_data = weather_service.get_current_weather(
            latitude=location.latitude,
            longitude=location.longitude,
            city=location.city
        )

        return weather_data

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch weather: {str(e)}")
