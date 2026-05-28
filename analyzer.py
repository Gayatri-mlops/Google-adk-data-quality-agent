import pandas as pd
import re
from datetime import datetime
 
 
def profile_csv(file_path):
    df = pd.read_csv(file_path)
 
    return {
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
        "missing_values": df.isnull().sum().to_dict(),
        "numeric_summary": df.describe(include="number").to_dict()
    }
 
 
def detect_sensitive_fields(file_path):
    df = pd.read_csv(file_path)
    sensitive_fields = []
 
    for col in df.columns:
        col_lower = col.lower()
        if any(word in col_lower for word in ["email", "phone", "ssn", "credit", "card", "id"]):
            sensitive_fields.append(col)
 
    return sensitive_fields
 
 
def detect_quality_issues(file_path):
    df = pd.read_csv(file_path)
    issues = []
 
    missing = df.isnull().sum()
    for col, count in missing.items():
        if count > 0:
            issues.append(f"{col} has {count} missing value(s)")
 
    if "email" in df.columns:
        email_pattern = r"^[^@]+@[^@]+\.[^@]+$"
        invalid_emails = df["email"].dropna().apply(
            lambda x: not bool(re.match(email_pattern, str(x)))
        ).sum()
 
        if invalid_emails > 0:
            issues.append(f"email has {invalid_emails} invalid format(s)")
 
    if "age" in df.columns:
        bad_ages = df[(df["age"] < 0) | (df["age"] > 120)]
        if len(bad_ages) > 0:
            issues.append(f"age has {len(bad_ages)} suspicious value(s)")
 
    if "signup_date" in df.columns:
        dates = pd.to_datetime(df["signup_date"], errors="coerce")
        future_dates = dates[dates > pd.Timestamp(datetime.now())]
        if len(future_dates) > 0:
            issues.append(f"signup_date has {len(future_dates)} future date(s)")
 
    return issues
 
 
def generate_pydantic_model(file_path):
    df = pd.read_csv(file_path)
 
    lines = [
        "from pydantic import BaseModel",
        "from typing import Optional",
        "",
        "class Customer(BaseModel):"
    ]
 
    for col in df.columns:
        dtype = df[col].dtype
 
        if "int" in str(dtype):
            py_type = "Optional[int]"
        elif "float" in str(dtype):
            py_type = "Optional[float]"
        else:
            py_type = "Optional[str]"
 
        lines.append(f"    {col}: {py_type} = None")
 
    return "\n".join(lines)
 
 
def generate_report(file_path):
    profile = profile_csv(file_path)
    sensitive_fields = detect_sensitive_fields(file_path)
    issues = detect_quality_issues(file_path)
    model = generate_pydantic_model(file_path)
 
    risk_score = min(100, len(issues) * 8 + len(sensitive_fields) * 5)
    readiness_score = 100 - risk_score
 
    report = f"""
DATA QUALITY AND MIGRATION READINESS REPORT
 
Rows: {profile["rows"]}
Columns: {profile["columns"]}
Column Names: {profile["column_names"]}
 
Sensitive Fields Detected:
{sensitive_fields}
 
Quality Issues:
{issues}
 
Migration Readiness Score:
{readiness_score}/100
 
Generated Pydantic Model:
{model}
 
Recommendations:
1. Fix missing values before migration.
2. Validate email and phone formats.
3. Review suspicious outliers.
4. Mask sensitive fields in non-production environments.
5. Add schema validation before loading data into production.
"""
 
    return report
 
 
if __name__ == "__main__":
    print(generate_report("customers.csv"))