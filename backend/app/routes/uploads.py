from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import SalesData, MenuItem, Location
from app.schemas import CSVUploadResponse
from app.utils.validators import CSVValidator
import csv
import io
from datetime import datetime

router = APIRouter()


@router.post("/csv", response_model=CSVUploadResponse)
async def upload_csv(
    file: UploadFile = File(...),
    location_id: int = Form(...),
    db: Session = Depends(get_db)
):
    """
    Upload historical sales data via CSV.
    
    Expected CSV format:
    date,menu_item_name,quantity_sold,temperature,humidity,weather_condition,is_holiday,is_weekend
    
    Example:
    2024-01-01,Pasta,45,15.5,60,Sunny,0,1
    """
    
    # Verify location exists
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    errors = []
    records_processed = 0
    
    try:
        # Read CSV file
        contents = await file.read()
        stream = io.StringIO(contents.decode("utf8"))
        reader = csv.DictReader(stream)
        
        if not reader.fieldnames:
            raise HTTPException(status_code=400, detail="CSV file is empty")
        
        csv_format = CSVValidator.detect_format(reader.fieldnames)

        # Validate headers
        valid, msg = CSVValidator.validate_headers(reader.fieldnames)
        if not valid:
            raise HTTPException(status_code=400, detail=msg)
        
        for row_num, row in enumerate(reader, start=2):  # Start at 2 to account for header
            normalized_row = CSVValidator.normalize_row_for_validation(row, csv_format)

            # Validate row data
            valid, parsed_data, row_errors = CSVValidator.validate_row(normalized_row, row_num)
            
            if row_errors:
                errors.extend(row_errors)
            
            if not valid or not parsed_data:
                continue
            
            try:
                # Get or create menu item
                menu_item_name = parsed_data['menu_item_name']
                menu_item = db.query(MenuItem).filter(
                    MenuItem.location_id == location_id,
                    MenuItem.name == menu_item_name
                ).first()
                
                if not menu_item:
                    menu_item = MenuItem(
                        location_id=location_id,
                        name=menu_item_name,
                        category=None,
                        ingredient_cost=parsed_data.get('ingredient_cost')
                    )
                    db.add(menu_item)
                    db.flush()
                elif menu_item.ingredient_cost is None and parsed_data.get('ingredient_cost') is not None:
                    menu_item.ingredient_cost = parsed_data.get('ingredient_cost')
                
                # Create sales data record from validated data
                sale_date = parsed_data['date']
                sales_data = SalesData(
                    location_id=location_id,
                    menu_item_id=menu_item.id,
                    date=sale_date,
                    quantity_sold=parsed_data['quantity_sold'],
                    temperature=parsed_data['temperature'],
                    humidity=parsed_data['humidity'],
                    weather_condition=parsed_data['weather_condition'],
                    day_of_week=sale_date.weekday(),
                    is_holiday=parsed_data['is_holiday'],
                    is_weekend=parsed_data['is_weekend']
                )
                
                db.add(sales_data)
                records_processed += 1
                
            except Exception as e:
                errors.append(f"Row {row_num}: Database error - {str(e)}")
        
        # Commit all records
        db.commit()
        
        return CSVUploadResponse(
            status="success",
            message=f"Processed {records_processed} records",
            records_processed=records_processed,
            errors=errors if errors else None
        )
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to process CSV: {str(e)}")
