# Food Waste Forecasting Backend

## Setup Instructions

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and update with your configuration:

```bash
cp .env.example .env
```

Update the following in `.env`:
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` - Your MySQL database credentials
- `WEATHERAPI_KEY` - Your WeatherAPI key (get free key from https://www.weatherapi.com)

### 3. Create MySQL Database

```bash
mysql -u root -p
CREATE DATABASE food_waste_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
EXIT;
```

### 4. Run FastAPI Server

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Server will start at: `http://localhost:8000`

- API Documentation: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

## API Endpoints

### Locations
- `POST /api/locations/` - Create location
- `GET /api/locations/` - Get all locations
- `GET /api/locations/{location_id}` - Get location
- `PUT /api/locations/{location_id}` - Update location
- `DELETE /api/locations/{location_id}` - Delete location

### Menu Items
- `POST /api/menu_items/` - Create menu item
- `GET /api/menu_items/{location_id}` - Get items for location
- `GET /api/menu_items/item/{item_id}` - Get menu item
- `PUT /api/menu_items/{item_id}` - Update menu item
- `DELETE /api/menu_items/{item_id}` - Delete menu item

### Sales Data
- `POST /api/sales/` - Create sales record
- `GET /api/sales/location/{location_id}` - Get sales for location
- `GET /api/sales/item/{item_id}` - Get sales for item
- `GET /api/sales/{sales_id}` - Get sales record
- `PUT /api/sales/{sales_id}` - Update sales
- `DELETE /api/sales/{sales_id}` - Delete sales

### Forecasts
- `POST /api/forecasts/` - Create forecast
- `GET /api/forecasts/location/{location_id}` - Get forecasts for location
- `GET /api/forecasts/item/{item_id}` - Get forecasts for item
- `GET /api/forecasts/models/performance/{location_id}` - Get model performance

### CSV Upload
- `POST /api/upload/csv` - Upload CSV sales data

## CSV Format

Expected CSV columns:
```
date,menu_item_name,quantity_sold,temperature,humidity,weather_condition,is_holiday,is_weekend
2024-01-01,Pasta,45,15.5,60,Sunny,0,1
```

## Database Schema

- **locations** - Restaurant/cafeteria locations
- **menu_items** - Menu items per location
- **sales_data** - Historical sales data with weather info
- **forecasts** - Demand forecasts
- **model_performance** - ML model performance metrics
- **waste_predictions** - Waste reduction recommendations

## Next Steps

1. Build CSV upload and processing pipeline
2. Develop ML training pipeline (XGBoost, SARIMAX, LSTM)
3. Create forecasting endpoints
4. Integrate weather API
5. Build Vue.js dashboard
