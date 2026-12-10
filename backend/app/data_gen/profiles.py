MERCHANTS = [
    {"merchant_id": "MRC-101", "merchant_name": "UrbanCart", "category": "E-Commerce", "avg_ticket": 4400},
    {"merchant_id": "MRC-102", "merchant_name": "QuickMart", "category": "Grocery", "avg_ticket": 1900},
    {"merchant_id": "MRC-104", "merchant_name": "TravelNest", "category": "Travel", "avg_ticket": 16400},
    {"merchant_id": "MRC-106", "merchant_name": "FoodSquare", "category": "Food Delivery", "avg_ticket": 640},
    {"merchant_id": "MRC-108", "merchant_name": "TechHub", "category": "Electronics", "avg_ticket": 29000},
]

for sequence, category in enumerate(["E-Commerce", "Grocery", "Travel", "Food Delivery", "Electronics"], start=103):
    if sequence in {103, 105, 107, 109}:
        MERCHANTS.append({
            "merchant_id": f"MRC-{sequence}",
            "merchant_name": f"Demo Merchant {sequence}",
            "category": category,
            "avg_ticket": {"E-Commerce": 2600, "Grocery": 1200, "Travel": 9000, "Food Delivery": 800, "Electronics": 18000}[category],
        })

PROVIDERS = ["DemoPay Core", "Demo UPI Switch", "Demo NetBank Direct", "Demo Wallet Hub", "Demo Card Network"]
STATES = ["Maharashtra", "Karnataka", "Delhi", "Tamil Nadu", "Telangana", "West Bengal", "Gujarat", "Uttar Pradesh", "Rajasthan", "Kerala"]
METHODS = ["UPI", "CREDIT_CARD", "DEBIT_CARD", "WALLET", "NET_BANKING"]
DEVICE_TYPES = ["ANDROID", "IOS", "DESKTOP_WEB"]
