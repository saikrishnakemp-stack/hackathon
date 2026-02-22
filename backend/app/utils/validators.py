from datetime import datetime, date
from typing import Dict, List, Tuple, Any
import re


class CSVValidator:
    """Validates CSV data before processing"""
    
    REQUIRED_FIELDS = {
        'date', 'menu_item_name', 'quantity_sold',
        'temperature', 'humidity', 'weather_condition',
        'is_holiday', 'is_weekend'
    }

    ALT_REQUIRED_FIELDS = {
        'date', 'daily_demand'
    }
    
    DATE_FORMAT = '%Y-%m-%d'
    
    VALID_WEATHER_CONDITIONS = {
        'Sunny', 'Rainy', 'Cloudy', 'Snowy', 'Foggy',
        'Stormy', 'Partly Cloudy', 'Clear', 'Overcast'
    }

    @staticmethod
    def _normalize_key(key: str) -> str:
        return key.strip().lower().lstrip('\ufeff')

    @staticmethod
    def _normalized_row_keys(row: Dict[str, str]) -> Dict[str, str]:
        return {CSVValidator._normalize_key(k): v for k, v in row.items() if k is not None}

    @staticmethod
    def detect_format(headers: List[str]) -> str:
        """Detect whether CSV is in canonical or aggregate daily-demand format"""
        normalized_headers = {CSVValidator._normalize_key(h) for h in headers}
        if CSVValidator.REQUIRED_FIELDS.issubset(normalized_headers):
            return 'canonical'
        if CSVValidator.ALT_REQUIRED_FIELDS.issubset(normalized_headers):
            return 'daily_demand_aggregate'
        return 'unknown'
    
    @staticmethod
    def validate_headers(headers: List[str]) -> Tuple[bool, str]:
        """Validate CSV headers"""
        normalized_headers = {CSVValidator._normalize_key(h) for h in headers}
        detected_format = CSVValidator.detect_format(headers)

        if detected_format == 'canonical':
            return True, "Headers valid (canonical format)"

        if detected_format == 'daily_demand_aggregate':
            return True, "Headers valid (daily demand aggregate format)"

        missing_canonical = CSVValidator.REQUIRED_FIELDS - normalized_headers
        missing_alt = CSVValidator.ALT_REQUIRED_FIELDS - normalized_headers
        return False, (
            "Unsupported CSV schema. "
            f"Missing canonical fields: {missing_canonical}. "
            f"Missing aggregate fields: {missing_alt}."
        )

    @staticmethod
    def normalize_row_for_validation(row: Dict[str, str], csv_format: str) -> Dict[str, str]:
        """Normalize incoming rows into canonical keys expected by validation."""
        normalized = CSVValidator._normalized_row_keys(row)

        if csv_format == 'canonical':
            return {
                'date': normalized.get('date', ''),
                'menu_item_name': normalized.get('menu_item_name', ''),
                'quantity_sold': normalized.get('quantity_sold', ''),
                'temperature': normalized.get('temperature', ''),
                'humidity': normalized.get('humidity', ''),
                'weather_condition': normalized.get('weather_condition', ''),
                'is_holiday': normalized.get('is_holiday', '0'),
                'is_weekend': normalized.get('is_weekend', '0'),
                'ingredient_cost': (
                    normalized.get('ingredient_cost', '')
                    or normalized.get('cost_per_unit', '')
                    or normalized.get('unit_cost', '')
                )
            }

        if csv_format == 'daily_demand_aggregate':
            rain_value = str(normalized.get('rain', '')).strip()
            weather_condition = 'Rainy' if rain_value == '1' else 'Clear'

            return {
                'date': normalized.get('date', ''),
                'menu_item_name': normalized.get('menu_item_name', 'Daily Demand'),
                'quantity_sold': normalized.get('daily_demand', ''),
                'temperature': normalized.get('temperature', ''),
                'humidity': normalized.get('humidity', ''),
                'weather_condition': normalized.get('weather_condition', weather_condition),
                'is_holiday': normalized.get('is_holiday', '0'),
                'is_weekend': normalized.get('is_weekend', '0'),
                'ingredient_cost': (
                    normalized.get('ingredient_cost', '')
                    or normalized.get('cost_per_unit', '')
                    or normalized.get('unit_cost', '')
                )
            }

        return row

    @staticmethod
    def validate_optional_float(value_str: str, field_name: str) -> Tuple[bool, Any, str]:
        """Validate optional float value"""
        if value_str is None:
            return True, None, f"{field_name} is optional"
        text = str(value_str).strip()
        if text == '':
            return True, None, f"{field_name} is optional"
        try:
            value = float(text)
            if value < 0:
                return False, None, f"{field_name} cannot be negative"
            return True, value, f"{field_name} valid"
        except ValueError:
            return False, None, f"Invalid {field_name}: {value_str}. Must be a number"
    
    @staticmethod
    def validate_date(date_str: str) -> Tuple[bool, Any, str]:
        """Validate and parse date"""
        try:
            parsed_date = datetime.strptime(date_str.strip(), CSVValidator.DATE_FORMAT).date()
            return True, parsed_date, "Date valid"
        except ValueError:
            return False, None, f"Invalid date format: {date_str}. Use YYYY-MM-DD"
    
    @staticmethod
    def validate_menu_item_name(name: str) -> Tuple[bool, str, str]:
        """Validate menu item name"""
        name = name.strip()
        if not name:
            return False, None, "Menu item name is required"
        if len(name) > 255:
            return False, None, "Menu item name too long (max 255 characters)"
        return True, name, "Menu item name valid"
    
    @staticmethod
    def validate_quantity(qty_str: str) -> Tuple[bool, Any, str]:
        """Validate quantity sold"""
        try:
            quantity = int(qty_str)
            if quantity < 0:
                return False, None, "Quantity cannot be negative"
            return True, quantity, "Quantity valid"
        except ValueError:
            return False, None, f"Invalid quantity: {qty_str}. Must be an integer"
    
    @staticmethod
    def validate_temperature(temp_str: str) -> Tuple[bool, Any, str]:
        """Validate temperature"""
        if not temp_str or temp_str.strip() == '':
            return True, None, "Temperature is optional"
        try:
            temperature = float(temp_str)
            if temperature < -100 or temperature > 100:
                return False, None, f"Temperature out of reasonable range: {temperature}"
            return True, temperature, "Temperature valid"
        except ValueError:
            return False, None, f"Invalid temperature: {temp_str}. Must be a number"
    
    @staticmethod
    def validate_humidity(humidity_str: str) -> Tuple[bool, Any, str]:
        """Validate humidity"""
        if not humidity_str or humidity_str.strip() == '':
            return True, None, "Humidity is optional"
        try:
            humidity = float(humidity_str)
            if humidity < 0 or humidity > 100:
                return False, None, f"Humidity must be between 0-100: {humidity}"
            return True, humidity, "Humidity valid"
        except ValueError:
            return False, None, f"Invalid humidity: {humidity_str}. Must be a number"
    
    @staticmethod
    def validate_weather_condition(condition: str) -> Tuple[bool, Any, str]:
        """Validate weather condition"""
        condition = condition.strip()
        if not condition:
            return True, None, "Weather condition is optional"
        if condition not in CSVValidator.VALID_WEATHER_CONDITIONS:
            return True, condition, f"Unknown weather condition: {condition}. Accepted: {CSVValidator.VALID_WEATHER_CONDITIONS}"
        return True, condition, "Weather condition valid"
    
    @staticmethod
    def validate_boolean(value_str: str, field_name: str) -> Tuple[bool, Any, str]:
        """Validate binary flag (0 or 1)"""
        try:
            value = int(value_str)
            if value not in [0, 1]:
                return False, None, f"{field_name} must be 0 or 1, got {value}"
            return True, value, f"{field_name} valid"
        except ValueError:
            return False, None, f"Invalid {field_name}: {value_str}. Must be 0 or 1"
    
    @staticmethod
    def validate_row(row: Dict[str, str], row_num: int) -> Tuple[bool, Dict[str, Any], List[str]]:
        """Validate entire row and return parsed data"""
        errors = []
        parsed_row = {}
        
        # Validate date
        valid, date_val, msg = CSVValidator.validate_date(row.get('date', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['date'] = date_val
        
        # Validate menu item name
        valid, name_val, msg = CSVValidator.validate_menu_item_name(row.get('menu_item_name', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['menu_item_name'] = name_val
        
        # Validate quantity
        valid, qty_val, msg = CSVValidator.validate_quantity(row.get('quantity_sold', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['quantity_sold'] = qty_val
        
        # Validate temperature
        valid, temp_val, msg = CSVValidator.validate_temperature(row.get('temperature', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['temperature'] = temp_val
        
        # Validate humidity
        valid, hum_val, msg = CSVValidator.validate_humidity(row.get('humidity', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['humidity'] = hum_val
        
        # Validate weather condition
        valid, weather_val, msg = CSVValidator.validate_weather_condition(row.get('weather_condition', ''))
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['weather_condition'] = weather_val
        
        # Validate is_holiday
        valid, holiday_val, msg = CSVValidator.validate_boolean(row.get('is_holiday', '0'), 'is_holiday')
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['is_holiday'] = holiday_val
        
        # Validate is_weekend
        valid, weekend_val, msg = CSVValidator.validate_boolean(row.get('is_weekend', '0'), 'is_weekend')
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['is_weekend'] = weekend_val

        # Validate ingredient_cost (optional)
        valid, ingredient_cost_val, msg = CSVValidator.validate_optional_float(
            row.get('ingredient_cost', ''),
            'ingredient_cost'
        )
        if not valid:
            errors.append(f"Row {row_num}: {msg}")
        else:
            parsed_row['ingredient_cost'] = ingredient_cost_val
        
        # Only return success if no critical errors (missing required fields)
        success = len(errors) == 0
        return success, parsed_row, errors
