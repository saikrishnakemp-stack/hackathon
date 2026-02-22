from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import SalesData, MenuItem, Location
from app.schemas import SalesDataCreate, SalesDataResponse
from typing import List
from datetime import date

router = APIRouter()


@router.post("/", response_model=SalesDataResponse)
async def create_sales_data(data: SalesDataCreate, db: Session = Depends(get_db)):
    """Create sales record"""
    # Verify location and menu item exist
    location = db.query(Location).filter(Location.id == data.location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    menu_item = db.query(MenuItem).filter(MenuItem.id == data.menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    db_data = SalesData(**data.dict())
    db.add(db_data)
    db.commit()
    db.refresh(db_data)
    return db_data


@router.get("/location/{location_id}", response_model=List[SalesDataResponse])
async def get_sales_data(
    location_id: int,
    start_date: date = Query(None),
    end_date: date = Query(None),
    db: Session = Depends(get_db)
):
    """Get sales data for a location (optionally filtered by date range)"""
    query = db.query(SalesData).filter(SalesData.location_id == location_id)
    
    if start_date:
        query = query.filter(SalesData.date >= start_date)
    if end_date:
        query = query.filter(SalesData.date <= end_date)
    
    return query.order_by(SalesData.date.desc()).all()


@router.get("/item/{item_id}", response_model=List[SalesDataResponse])
async def get_item_sales(item_id: int, db: Session = Depends(get_db)):
    """Get sales data for a specific menu item"""
    sales = db.query(SalesData).filter(SalesData.menu_item_id == item_id).order_by(SalesData.date.desc()).all()
    return sales


@router.get("/{sales_id}", response_model=SalesDataResponse)
async def get_sales_record(sales_id: int, db: Session = Depends(get_db)):
    """Get specific sales record"""
    record = db.query(SalesData).filter(SalesData.id == sales_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Sales record not found")
    return record


@router.put("/{sales_id}", response_model=SalesDataResponse)
async def update_sales_data(sales_id: int, data: SalesDataCreate, db: Session = Depends(get_db)):
    """Update sales record"""
    db_data = db.query(SalesData).filter(SalesData.id == sales_id).first()
    if not db_data:
        raise HTTPException(status_code=404, detail="Sales record not found")
    
    for key, value in data.dict().items():
        setattr(db_data, key, value)
    
    db.commit()
    db.refresh(db_data)
    return db_data


@router.delete("/{sales_id}")
async def delete_sales_data(sales_id: int, db: Session = Depends(get_db)):
    """Delete sales record"""
    db_data = db.query(SalesData).filter(SalesData.id == sales_id).first()
    if not db_data:
        raise HTTPException(status_code=404, detail="Sales record not found")
    
    db.delete(db_data)
    db.commit()
    return {"message": "Sales record deleted"}
