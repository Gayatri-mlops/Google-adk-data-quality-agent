import pandas as pd
import re
import numpy as np
import warnings
from pydantic import BaseModel, Field
from typing import List, Any, Dict

warnings.simplefilter(action='ignore', category=UserWarning)

class ColumnProfile(BaseModel):
    name: str
    inferred_type: str  # "string", "integer", "float", "date", "email", "phone", "boolean"
    null_count: int
    null_percent: float
    unique_count: int
    sample_values: List[Any]

class DataProfile(BaseModel):
    columns: List[ColumnProfile]
    row_count: int
    sample_rows: List[Dict[str, Any]]

def infer_column_type(series: pd.Series) -> str:
    non_null_series = series.dropna()
    if len(non_null_series) == 0:
        return "string"
    
    # Check if boolean
    unique_vals = set(non_null_series.unique())
    unique_vals_lower = {str(x).lower().strip() for x in unique_vals}
    boolean_candidates = {"true", "false", "yes", "no", "y", "n", "1", "0", "1.0", "0.0"}
    if unique_vals_lower.issubset(boolean_candidates) and len(unique_vals_lower) <= 2:
        return "boolean"
        
    # Check if email
    email_regex = re.compile(r"^[^@]+@[^@]+\.[^@]+$")
    if all(isinstance(val, str) and bool(email_regex.match(val)) for val in non_null_series.sample(min(10, len(non_null_series)), random_state=42)):
        return "email"
        
    # Check if date
    date_regex = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}(?:\s+\d{2}:\d{2}:\d{2})?$")
    if all(isinstance(val, str) and bool(date_regex.match(val)) for val in non_null_series.sample(min(10, len(non_null_series)), random_state=42)):
        return "date"

    # Check if phone
    phone_regex = re.compile(r"^\+?[\d\s\-\(\)\.]{7,20}$")
    # Make sure we don't accidentally match dates as phones (e.g. 2024-03-15)
    def looks_like_phone(val):
        if not isinstance(val, str):
            return False
        if re.match(r"^\d{4}[-/]\d{2}[-/]\d{2}$", val):
            return False
        return bool(phone_regex.match(val))
    if all(looks_like_phone(val) for val in non_null_series.sample(min(10, len(non_null_series)), random_state=42)):
        return "phone"
        
    # Standard pandas dtypes
    dtype_str = str(series.dtype)
    if "int" in dtype_str:
        return "integer"
    if "float" in dtype_str:
        # Check if float values are actually integers
        if all(val.is_integer() for val in non_null_series):
            return "integer"
        return "float"
        
    # Fallback checks if stored as object
    try:
        pd.to_numeric(non_null_series, downcast="integer")
        if all(float(val).is_integer() for val in non_null_series):
            return "integer"
        return "float"
    except Exception:
        pass
        
    try:
        pd.to_datetime(non_null_series, errors="raise")
        return "date"
    except Exception:
        pass
        
    return "string"

def profile_csv(file_path: str) -> DataProfile:
    df = pd.read_csv(file_path)
    row_count = len(df)
    
    # Extract sample rows (first 5 + 5 random)
    first_5 = df.head(5)
    remaining = df.iloc[5:] if len(df) > 5 else pd.DataFrame()
    
    if len(remaining) > 0:
        random_5 = remaining.sample(min(5, len(remaining)), random_state=42)
        samples_df = pd.concat([first_5, random_5])
    else:
        samples_df = first_5
        
    sample_rows = samples_df.to_dict(orient="records")
    
    columns = []
    for col in df.columns:
        series = df[col]
        null_count = int(series.isnull().sum())
        null_percent = float(null_count / row_count) if row_count > 0 else 0.0
        unique_count = int(series.nunique())
        
        # Inferred type
        inferred_type = infer_column_type(series)
        
        # Up to 10 sample non-null values
        non_null_series = series.dropna()
        sample_values = list(non_null_series.sample(min(10, len(non_null_series)), random_state=42))
        
        # Convert any numpy/pandas types to standard python types for JSON serialization
        sample_values = [
            int(v) if isinstance(v, (int, np.integer))
            else float(v) if isinstance(v, (float, np.floating))
            else str(v)
            for v in sample_values
        ]
        
        columns.append(ColumnProfile(
            name=col,
            inferred_type=inferred_type,
            null_count=null_count,
            null_percent=null_percent,
            unique_count=unique_count,
            sample_values=sample_values
        ))
        
    return DataProfile(columns=columns, row_count=row_count, sample_rows=sample_rows)
