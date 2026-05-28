import os
import pandas as pd
import numpy as np

def generate_synthetic_data(output_path):
    np.random.seed(42)
    rows = 200

    # Base valid columns
    customer_ids = [f"CUST-{i:03d}" for i in range(1, rows + 1)]
    
    # Base valid emails
    emails = [f"user_{i}@example.com" for i in range(1, rows + 1)]
    
    # Base valid names
    names = [f"Customer Name {i}" for i in range(1, rows + 1)]
    
    # Base valid companies
    companies = [f"Company {i}" for i in range(1, rows + 1)]
    
    # Base valid signup dates and last seen dates
    signup_dates = [pd.Timestamp(2023, 1, 1) + pd.Timedelta(days=i) for i in range(rows)]
    signup_dates_str = [d.strftime("%Y-%m-%d") for d in signup_dates]
    
    last_seen_dates_str = [(d + pd.Timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S") for d in signup_dates]
    
    plan_tiers = np.random.choice(["Free", "Growth", "Enterprise"], size=rows)
    mrr = [float(np.random.randint(0, 10000)) for _ in range(rows)]
    
    # Base valid phones
    phones = [f"+1-555-{i:04d}" for i in range(1, rows + 1)]
    
    countries = np.random.choice(["US", "CA", "GB", "DE", "FR"], size=rows)
    notes = ["Regular active account." for _ in range(rows)]
    
    # Create pandas DataFrame
    df = pd.DataFrame({
        "customer_id": customer_ids,
        "email": emails,
        "full_name": names,
        "company": companies,
        "signup_date": signup_dates_str,
        "last_seen": last_seen_dates_str,
        "plan_tier": plan_tiers,
        "mrr": mrr,
        "phone": phones,
        "country": countries,
        "notes": notes
    })
    
    # PLANT ANOMALIES & COMPLIANCE RISKS
    
    # 1. 3 rows with SSN-pattern strings in the `notes` field
    ssn_rows = [15, 88, 142]
    for r in ssn_rows:
        df.at[r, "notes"] = f"Requested support with SSN 123-45-{np.random.randint(1000, 9999)}"
        
    # 2. ~12% null in `email` (exactly 8 nulls)
    email_null_rows = [5, 25, 45, 65, 105, 125, 145, 185]
    for r in email_null_rows:
        df.at[r, "email"] = None
        
    # 3. ~10% null in `phone` (exactly 20 nulls)
    phone_null_rows = list(range(10, 210, 10))  # 10, 20, ..., 200
    for r in phone_null_rows:
        if r < rows:
            df.at[r, "phone"] = None
            
    # 4. 5 rows with malformed dates ("2024/03/15")
    malformed_date_rows = [33, 67, 102, 137, 172]
    for r in malformed_date_rows:
        df.at[r, "signup_date"] = "2024/03/15"
        
    # 5. 3 exact duplicate rows
    # We will copy rows 50, 100, 150 and append them, but to keep rows around 200, we'll overwrite row 51, 101, 151
    df.iloc[51] = df.iloc[50]
    df.iloc[101] = df.iloc[100]
    df.iloc[151] = df.iloc[150]
    
    # 6. 2 fuzzy duplicates (same email, slightly different name)
    # Row 10: original
    # Row 11: change name slightly but same email
    df.at[11, "email"] = df.at[10, "email"]
    df.at[11, "full_name"] = df.at[10, "full_name"] + " Junior"
    
    # Row 120: original
    # Row 121: change name slightly but same email
    df.at[121, "email"] = df.at[120, "email"]
    df.at[121, "full_name"] = df.at[120, "full_name"] + " Sr."
    
    # 7. 1 row with full home address in `company` field
    df.at[75, "company"] = "123 Maple Street, San Francisco, CA 94102"
    
    # 8. 3 rows with unparseable phone formats
    unparseable_phone_rows = [42, 99, 166]
    for r in unparseable_phone_rows:
        df.at[r, "phone"] = "CALL-ME-NOW-123"
        
    # 9. 1 row with `mrr` of -500
    df.at[115, "mrr"] = -500.0
    
    # 10. 1 row with `signup_date` in future
    df.at[188, "signup_date"] = "2099-01-01"
    
    # Save CSV
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Successfully generated synthetic dataset with {len(df)} rows at: {output_path}")

if __name__ == "__main__":
    generate_synthetic_data("fixtures/customer_export.csv")
