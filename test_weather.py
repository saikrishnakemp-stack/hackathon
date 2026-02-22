import os
os.chdir('backend')
import sys
sys.path.append('.')
from app.services.weather import WeatherService

service = WeatherService()
result = service.get_current_weather(14.4493717, 79.9873763, "Nellore")
print(result)
