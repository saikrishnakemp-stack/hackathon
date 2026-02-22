# Food Waste Forecasting Dashboard - Quick Start

## What's Working Now

### ✅ Fully Functional Features

1. **Location Management**
   - Add custom locations with name and city
   - Delete locations
   - Persistent storage using localStorage
   - Select active location

2. **Live Weather Integration**
   - Real-time weather data via WeatherAPI
   - Auto-refresh every 10 minutes
   - Change city by typing and pressing Enter
   - Displays: Temperature, Condition, Humidity, Wind Speed

3. **CSV Data Upload**
   - Drag & drop CSV files or click to browse
   - Validates CSV format automatically
   - Shows record count
   - Keeps history of recent uploads
   - File size limit: 50MB

4. **Dashboard Widgets**
   - Waste Metrics: Shows daily waste reduction, cost savings, CO2 prevented, accuracy
   - Forecasting Panel: Toggle between historical and future forecasts with interactive charts
   - Model Comparison: Shows XGBoost, SARIMAX, LSTM performance
   - Recent Forecasts: Table with predictions, inventory recommendations, confidence levels

5. **Interactive Charts**
   - Historical accuracy comparison (predicted vs actual)
   - Future demand forecasts
   - Smooth animations and hover tooltips

## How to Use

### 1. Add a Location
- Click "Add Location" button
- Enter location name and city
- Data persists across page refreshes

### 2. Check Live Weather
- Type city name in the weather widget
- Press Enter to update
- See current conditions and impacts on demand

### 3. Upload Historical Data
- Click upload area or drag CSV file
- Required columns: date, menu_item_name, quantity_sold
- Optional: temperature, humidity, weather_condition, is_holiday, is_weekend
- See recent uploaded files in the panel

### 4. View Forecasts
- See today's predictions in the table
- Click "Historical" or "Future" buttons to switch views
- Check model performance and confidence levels

## CSV Format Example

```
date,menu_item_name,quantity_sold,temperature,humidity,weather_condition,is_holiday,is_weekend
2024-02-20,Pasta,45,22,65,Cloudy,0,0
2024-02-20,Salad,32,22,65,Cloudy,0,0
2024-02-20,Chicken,58,22,65,Cloudy,0,0
```

## Data Persistence

- **Locations**: Saved in browser localStorage
- **Weather**: Fetched live from WeatherAPI
- **CSV Uploads**: Processed and stored in memory
- **Forecasts**: Generated from ML models (backend)

## API Integration Points

When backend is connected, the following will work:

1. `/api/locations` - CRUD operations for locations
2. `/api/upload` - CSV file upload and processing
3. `/api/forecasts` - Get demand forecasts
4. `/api/training` - Trigger model training
5. `/api/predictions` - Real-time demand predictions with weather context

## Troubleshooting

**Weather not updating?**
- Check internet connection
- Verify city name is spelled correctly
- Wait for auto-refresh (10 minutes)

**CSV upload shows errors?**
- Verify CSV has proper headers
- Check date format is YYYY-MM-DD
- Ensure quantities are numeric

**Locations not saving?**
- Check browser localStorage is enabled
- Clear cache and try again

## Next Steps

1. Backend connection: Configure API endpoints
2. Model training: Upload historical data and trigger training
3. Real-time predictions: Enable weather-aware forecasts
4. Analytics dashboard: View historical performance metrics
