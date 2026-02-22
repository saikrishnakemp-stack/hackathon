from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from app.database import init_db
import os
from dotenv import load_dotenv

load_dotenv()

# Initialize FastAPI app with lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    print("FastAPI server started. Database initialized.")
    yield
    # Shutdown
    print("FastAPI server shutting down.")

app = FastAPI(
    title="Food Waste Forecasting API",
    description="AI-powered system for reducing food waste in restaurants and cafeterias",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import routes
from app.routes import locations, menu_items, sales_data, forecasts, uploads, training, predictions, model_selection, weather
app.include_router(locations.router, prefix="/api/locations", tags=["Locations"])
app.include_router(menu_items.router, prefix="/api/menu_items", tags=["Menu Items"])
app.include_router(sales_data.router, prefix="/api/sales", tags=["Sales Data"])
app.include_router(forecasts.router, prefix="/api/forecasts", tags=["Forecasts"])
app.include_router(uploads.router, prefix="/api/upload", tags=["Upload"])
app.include_router(training.router, prefix="/api/training", tags=["Model Training"])
app.include_router(predictions.router, prefix="/api/predictions", tags=["Predictions"])
app.include_router(model_selection.router, prefix="/api/models", tags=["Model Selection"])
app.include_router(weather.router, prefix="/api", tags=["Weather"])

@app.get("/")
async def root():
    return {
        "message": "Food Waste Forecasting API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=os.getenv("FASTAPI_HOST", "0.0.0.0"),
        port=int(os.getenv("FASTAPI_PORT", 8000)),
        reload=os.getenv("DEBUG", "True").lower() == "true"
    )
