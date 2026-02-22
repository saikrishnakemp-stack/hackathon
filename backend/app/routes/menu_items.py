from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import MenuItem, Location
from app.schemas import MenuItemCreate, MenuItemResponse
from typing import List

router = APIRouter()


@router.post("/", response_model=MenuItemResponse)
async def create_menu_item(item: MenuItemCreate, db: Session = Depends(get_db)):
    """Create a new menu item"""
    # Verify location exists
    location = db.query(Location).filter(Location.id == item.location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    db_item = MenuItem(**item.dict())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item


@router.get("/{location_id}", response_model=List[MenuItemResponse])
async def get_menu_items(location_id: int, db: Session = Depends(get_db)):
    """Get all menu items for a location"""
    items = db.query(MenuItem).filter(MenuItem.location_id == location_id).all()
    return items


@router.get("/item/{item_id}", response_model=MenuItemResponse)
async def get_menu_item(item_id: int, db: Session = Depends(get_db)):
    """Get menu item by ID"""
    item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item


@router.put("/{item_id}", response_model=MenuItemResponse)
async def update_menu_item(item_id: int, item: MenuItemCreate, db: Session = Depends(get_db)):
    """Update menu item"""
    db_item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not db_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    for key, value in item.dict().items():
        setattr(db_item, key, value)
    
    db.commit()
    db.refresh(db_item)
    return db_item


@router.delete("/{item_id}")
async def delete_menu_item(item_id: int, db: Session = Depends(get_db)):
    """Delete menu item"""
    db_item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not db_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    db.delete(db_item)
    db.commit()
    return {"message": "Menu item deleted"}
