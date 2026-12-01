"""Contrato del CSV y referencias calculadas con enero–agosto de 2023."""
from datetime import datetime

BASE_FEATURES = (
    "Transaction_Amount", "Transaction_Type", "Device_Type", "Location",
    "Merchant_Category", "IP_Address_Flag", "Failed_Transaction_Count_7d",
    "Card_Type", "Card_Age", "Transaction_Distance", "Authentication_Method",
)
REQUIRED_COLUMNS = ("Transaction_ID", "Timestamp", *BASE_FEATURES)
OPTIONAL_COLUMNS = (
    "User_ID", "Account_Balance", "Previous_Fraudulent_Activity", "Daily_Transaction_Count",
    "Avg_Transaction_Amount_7d", "Risk_Score", "Is_Weekend", "Fraud_Label",
)
COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS
DERIVED = {"Mes": "mes", "Hora": "hora", "Dia_semana": "dia_semana",
           "Fin_de_semana": "fin_semana_calculado"}
TO_DB = {**{name: name.lower() for name in COLUMNS}, **DERIVED}
PIPELINE_COLUMNS = (*BASE_FEATURES, *DERIVED)
TEST_START = datetime(2023, 9, 1)
TRAIN_START = datetime(2023, 1, 1)
ID_COLUMNS = {"Transaction_ID", "User_ID"}
ID_MAX_LENGTH = 64
NEW_START = datetime(2024, 1, 1)
MAX_BYTES = 16 * 1024 * 1024

CATEGORIES = {
    "Transaction_Type": ("ATM Withdrawal", "Bank Transfer", "Online", "POS"),
    "Device_Type": ("Laptop", "Mobile", "Tablet"),
    "Location": ("London", "Mumbai", "New York", "Sydney", "Tokyo"),
    "Merchant_Category": ("Clothing", "Electronics", "Groceries", "Restaurants", "Travel"),
    "Card_Type": ("Amex", "Discover", "Mastercard", "Visa"),
    "Authentication_Method": ("Biometric", "OTP", "PIN", "Password"),
}
IMPUTATION = {
    "Transaction_Amount": 70.24, "IP_Address_Flag": 0, "Failed_Transaction_Count_7d": 2,
    "Card_Age": 120, "Transaction_Distance": 2495.33, "Transaction_Type": "Online",
    "Device_Type": "Mobile", "Location": "Tokyo", "Merchant_Category": "Travel",
    "Card_Type": "Mastercard", "Authentication_Method": "Biometric",
}
# Empate de moda Mobile/Tablet: primer valor en orden alfabético.
QUARTILES = {
    "Transaction_Amount": (28.96, 139.21), "Card_Age": (60, 179),
    "Failed_Transaction_Count_7d": (1, 3), "Transaction_Distance": (1266.2, 3755.41),
}
BINARY = {"IP_Address_Flag", "Fraud_Label", "Is_Weekend", "Previous_Fraudulent_Activity"}
INTEGER = BINARY | {"Card_Age", "Failed_Transaction_Count_7d", "Daily_Transaction_Count"}
NUMERIC = INTEGER | {"Transaction_Amount", "Account_Balance", "Avg_Transaction_Amount_7d",
                     "Transaction_Distance", "Risk_Score"}
NONNEGATIVE = {"Transaction_Amount", "Card_Age", "Transaction_Distance", "Failed_Transaction_Count_7d"}
