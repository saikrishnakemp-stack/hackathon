# Food Waste Forecasting Platform - Setup Guide

## System Requirements

- **Python**: 3.9+
- **Node.js**: 18+
- **MySQL**: 5.7+
- **npm/pnpm**: Latest version

## Step-by-Step Setup

### Phase 1: Database Setup

```bash
# 1. Install MySQL if not already installed
# macOS: brew install mysql
# Ubuntu: sudo apt-get install mysql-server
# Windows: Download from mysql.com

# 2. Start MySQL service
# macOS: brew services start mysql
# Ubuntu: sudo systemctl start mysql
# Windows: Start MySQL Service

# 3. Create database
mysql -u root -p
CREATE DATABASE food_waste_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
EXIT;

# 4. Verify connection
mysql -u root -p -e "SHOW DATABASES;"
```

### Phase 2: Backend Setup

```bash
# 1. Navigate to backend directory
cd backend

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file
cp .env.example .env

# 5. Edit .env with your credentials
# Important variables:
# - DB_HOST=localhost
# - DB_USER=root
# - DB_PASSWORD=your_mysql_password
# - DB_NAME=food_waste_db
# - WEATHERAPI_KEY=your_api_key (get from weatherapi.com)

# 6. Run database initialization
python -c "from app.database import init_db; init_db()"

# 7. Start FastAPI server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Backend will be available at:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Phase 3: Frontend Setup

```bash
# 1. In project root directory (NOT in backend)
cd ..

# 2. Install dependencies
npm install
# or if using pnpm
pnpm install

# 3. Start development server
npm run dev
# or pnpm dev
```

Frontend will be available at:
- Dashboard: http://localhost:3000

### Phase 4: Initial Data Loading

#### Option A: Using CSV Upload (Recommended for Testing)

1. Prepare CSV file with format:
```csv
date,menu_item_name,quantity_sold,temperature,humidity,weather_condition,is_holiday,is_weekend
2024-01-01,Pasta,45,15.5,60,Sunny,0,1
2024-01-02,Pasta,48,16.2,58,Cloudy,0,0
```

  Alternate supported format:
```csv
date,Daily_Demand,Temperature,Is_Weekend,Rain
2024-03-08,8,29.5,0,0
```

2. Visit dashboard and use "Upload Data" component
3. Select your location and CSV file
4. Click "Upload" to process

#### Option B: Using API

```bash
# 1. Create location
curl -X POST http://localhost:8000/api/locations/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Downtown Cafe",
    "city": "New York",
    "country": "USA",
    "latitude": 40.7128,
    "longitude": -74.0060
  }'

# Note the location_id from response

# 2. Upload CSV
curl -X POST http://localhost:8000/api/upload/csv \
  -F "file=@your_data.csv" \
  -F "location_id=1"
```

### Phase 5: Train ML Models

#### Via API

```bash
# Train models for a specific menu item
curl -X POST http://localhost:8000/api/training/train/1/1

# Train models for all items in location
curl -X POST http://localhost:8000/api/training/train-location/1
```

#### Via Dashboard

1. Navigate to dashboard
2. Select location
3. Upload CSV data
4. Models will train automatically

### Phase 6: Generate Forecasts

```bash
# Generate daily forecasts for location
curl -X POST http://localhost:8000/api/predictions/generate-daily-forecasts/1

# Get demand prediction for item
curl -X GET http://localhost:8000/api/predictions/demand/1/1

# Get weather data
curl -X GET http://localhost:8000/api/predictions/weather/1
```

## Environment Variables

### Required (Backend)

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=food_waste_db
WEATHERAPI_KEY=your_weatherapi_key
```

### Optional

```env
FASTAPI_HOST=0.0.0.0
FASTAPI_PORT=8000
DEBUG=True
MODEL_UPDATE_FREQUENCY=24
MIN_DATA_POINTS=30
```

## Verify Installation

### Backend Health Check

```bash
curl http://localhost:8000/health
# Response: {"status": "healthy"}
```

### Database Connection

```bash
python -c "from app.database import SessionLocal; db = SessionLocal(); print('Connected!')"
```

### Frontend Build

```bash
npm run build
```

## Sample Data

Generate test data quickly:

```python
# scripts/generate_sample_data.py
from app.database import SessionLocal
from app.models import Location, MenuItem, SalesData
from datetime import datetime, timedelta
import random

db = SessionLocal()

# Create location
loc = Location(
    name="Sample Cafe",
    city="Boston",
    country="USA",
    latitude=42.3601,
    longitude=-71.0589
)
db.add(loc)
db.commit()

# Create menu items
items = []
for name in ["Pasta", "Salad", "Soup", "Sandwich", "Dessert"]:
    item = MenuItem(
        location_id=loc.id,
        name=name,
        category="Main",
        ingredient_cost=2.5
    )
    db.add(item)
    items.append(item)

db.commit()

# Generate 90 days of sales data
for days_back in range(90, 0, -1):
    date = datetime.now().date() - timedelta(days=days_back)
    for item in items:
        sale = SalesData(
            location_id=loc.id,
            menu_item_id=item.id,
            date=date,
            quantity_sold=random.randint(20, 80),
            temperature=random.uniform(10, 30),
            humidity=random.uniform(30, 90),
            weather_condition=random.choice(["Sunny", "Rainy", "Cloudy"]),
            day_of_week=date.weekday(),
            is_weekend=1 if date.weekday() >= 5 else 0,
            is_holiday=0
        )
        db.add(sale)

db.commit()
print("Sample data generated successfully!")
db.close()
```

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'app'"
**Solution**: Make sure you're running from the backend directory

### Issue: "MySQL Connection Error"
**Solution**: 
1. Check MySQL is running: `mysql -u root -p`
2. Verify database exists: `SHOW DATABASES;`
3. Check `.env` credentials

### Issue: "WEATHERAPI_KEY not set"
**Solution**:
1. Sign up at https://www.weatherapi.com (free tier available)
2. Add key to `.env` file
3. Restart FastAPI server

### Issue: "Models show low accuracy"
**Solution**:
1. Ensure you have at least 30-60 data points
2. Check for missing values in data
3. Verify weather conditions are spelled correctly
4. Try retraining with more data

### Issue: "Port 8000 or 3000 already in use"
**Solution**:
```bash
# Change port for backend
uvicorn app.main:app --port 8001

# Change port for frontend in .env.local
NEXT_PUBLIC_API_URL=http://localhost:8001
```

## Production Deployment

### Before Deploying

1. Set `DEBUG=False` in `.env`
2. Use strong database password
3. Configure CORS properly
4. Set up HTTPS/SSL
5. Use environment-specific `.env` files
6. Create database backups

### Using Docker

```bash
# Build and run
docker-compose up -d

# Check logs
docker-compose logs -f
```

### Using Vercel (Frontend Only)

```bash
# Login to Vercel
vercel login

# Deploy
vercel deploy

# Set environment variables in Vercel dashboard
# - NEXT_PUBLIC_API_URL=your_backend_url
```

### Using Heroku/AWS (Backend)

```bash
# Configure for production
pip install gunicorn
export WORKERS=4

# Run with Gunicorn
gunicorn -w $WORKERS app.main:app
```

## Next Steps

1. **Explore Dashboard**: Navigate to http://localhost:3000
2. **Upload Sample Data**: Use CSV uploader component
3. **Train Models**: Click "Train Models" button
4. **View Forecasts**: Check forecast charts and recommendations
5. **Monitor Performance**: Compare model metrics

## Support & Documentation

- **API Docs**: http://localhost:8000/docs (Swagger UI)
- **Main README**: See README.md for full documentation
- **Backend Setup**: See backend/README.md

## Architecture Overview

```
┌─────────────────────────────────────────────────┐
│          Frontend (Next.js Dashboard)            │
│     - Location Management                        │
│     - CSV Upload                                 │
│     - Forecast Visualization                     │
│     - Waste Reduction Metrics                    │
└──────────────────┬──────────────────────────────┘
                   │ HTTP/REST API
                   ▼
┌─────────────────────────────────────────────────┐
│       Backend (FastAPI + Python)                │
│  ┌──────────────────────────────────────────┐  │
│  │ Routes (11 modules):                     │  │
│  │ - Locations, Menu Items, Sales Data      │  │
│  │ - Forecasts, Model Training              │  │
│  │ - Predictions, Model Selection           │  │
│  └──────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────┐  │
│  │ ML Pipeline (3 Model Types):             │  │
│  │ - XGBoost (Primary)                      │  │
│  │ - SARIMAX (Seasonal)                     │  │
│  │ - LSTM (Deep Learning)                   │  │
│  └──────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────┐  │
│  │ Services:                                │  │
│  │ - Weather Integration                    │  │
│  │ - Forecasting & Waste Estimation         │  │
│  │ - Model Performance Tracking              │  │
│  └──────────────────────────────────────────┘  │
└──────────────────┬──────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   ┌─────────────┐    ┌──────────────────┐
   │MySQL Database│    │WeatherAPI Service│
   │             │    │(Real-time weather)│
   └─────────────┘    └──────────────────┘
```

Good luck! Happy forecasting!
