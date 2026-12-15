"""Fictional merchants, providers, states, and payment methods for PayGuard synthetic data (D-02, D-18, §7.1)."""

from __future__ import annotations

# 5 featured merchants (D-18) + 35 invented names across the 5 categories = 40 total (§7.1).
MERCHANTS: list[dict[str, object]] = [
    {"merchant_id": "MRC-101", "merchant_name": "UrbanCart", "category": "E-Commerce", "avg_ticket": 4400},
    {"merchant_id": "MRC-102", "merchant_name": "QuickMart", "category": "Grocery", "avg_ticket": 1900},
    {"merchant_id": "MRC-103", "merchant_name": "Kiran Bazaar", "category": "E-Commerce", "avg_ticket": 3200},
    {"merchant_id": "MRC-104", "merchant_name": "TravelNest", "category": "Travel", "avg_ticket": 16400},
    {"merchant_id": "MRC-105", "merchant_name": "MetroFresh", "category": "Grocery", "avg_ticket": 1450},
    {"merchant_id": "MRC-106", "merchant_name": "FoodSquare", "category": "Food Delivery", "avg_ticket": 640},
    {"merchant_id": "MRC-107", "merchant_name": "SpiceRoute Kitchen", "category": "Food Delivery", "avg_ticket": 780},
    {"merchant_id": "MRC-108", "merchant_name": "TechHub", "category": "Electronics", "avg_ticket": 29000},
    {"merchant_id": "MRC-109", "merchant_name": "SkyWay Travels", "category": "Travel", "avg_ticket": 14200},
    {"merchant_id": "MRC-110", "merchant_name": "VoltEdge Tech", "category": "Electronics", "avg_ticket": 21500},
    {"merchant_id": "MRC-111", "merchant_name": "BazaarPulse", "category": "E-Commerce", "avg_ticket": 3800},
    {"merchant_id": "MRC-112", "merchant_name": "GreenBasket", "category": "Grocery", "avg_ticket": 1650},
    {"merchant_id": "MRC-113", "merchant_name": "RailHopper", "category": "Travel", "avg_ticket": 8500},
    {"merchant_id": "MRC-114", "merchant_name": "TiffinBox Express", "category": "Food Delivery", "avg_ticket": 520},
    {"merchant_id": "MRC-115", "merchant_name": "PixelCraft Gear", "category": "Electronics", "avg_ticket": 17900},
    {"merchant_id": "MRC-116", "merchant_name": "LoomCraft Store", "category": "E-Commerce", "avg_ticket": 2900},
    {"merchant_id": "MRC-117", "merchant_name": "HarvestLane", "category": "Grocery", "avg_ticket": 2100},
    {"merchant_id": "MRC-118", "merchant_name": "Coastline Trips", "category": "Travel", "avg_ticket": 19200},
    {"merchant_id": "MRC-119", "merchant_name": "ChaiPoint Pantry", "category": "Food Delivery", "avg_ticket": 450},
    {"merchant_id": "MRC-120", "merchant_name": "CircuitWorks", "category": "Electronics", "avg_ticket": 24500},
    {"merchant_id": "MRC-121", "merchant_name": "ModaVibe", "category": "E-Commerce", "avg_ticket": 4100},
    {"merchant_id": "MRC-122", "merchant_name": "DailyCrate", "category": "Grocery", "avg_ticket": 1350},
    {"merchant_id": "MRC-123", "merchant_name": "PeakStays", "category": "Travel", "avg_ticket": 12800},
    {"merchant_id": "MRC-124", "merchant_name": "TandoorTrail", "category": "Food Delivery", "avg_ticket": 890},
    {"merchant_id": "MRC-125", "merchant_name": "AudioSphere", "category": "Electronics", "avg_ticket": 15200},
    {"merchant_id": "MRC-126", "merchant_name": "CraftedHome", "category": "E-Commerce", "avg_ticket": 5600},
    {"merchant_id": "MRC-127", "merchant_name": "FarmLeaf Mart", "category": "Grocery", "avg_ticket": 1750},
    {"merchant_id": "MRC-128", "merchant_name": "AeroJet Booking", "category": "Travel", "avg_ticket": 22400},
    {"merchant_id": "MRC-129", "merchant_name": "BentoBowl", "category": "Food Delivery", "avg_ticket": 680},
    {"merchant_id": "MRC-130", "merchant_name": "NovaGadgets", "category": "Electronics", "avg_ticket": 19800},
    {"merchant_id": "MRC-131", "merchant_name": "VelvetCart", "category": "E-Commerce", "avg_ticket": 3450},
    {"merchant_id": "MRC-132", "merchant_name": "PurePantry", "category": "Grocery", "avg_ticket": 2250},
    {"merchant_id": "MRC-133", "merchant_name": "NomadRoutes", "category": "Travel", "avg_ticket": 11600},
    {"merchant_id": "MRC-134", "merchant_name": "DosaStop", "category": "Food Delivery", "avg_ticket": 420},
    {"merchant_id": "MRC-135", "merchant_name": "ByteZone", "category": "Electronics", "avg_ticket": 26500},
    {"merchant_id": "MRC-136", "merchant_name": "ThreadLine", "category": "E-Commerce", "avg_ticket": 2700},
    {"merchant_id": "MRC-137", "merchant_name": "VeggieVault", "category": "Grocery", "avg_ticket": 1150},
    {"merchant_id": "MRC-138", "merchant_name": "HorizonSuites", "category": "Travel", "avg_ticket": 15800},
    {"merchant_id": "MRC-139", "merchant_name": "CurryCraft", "category": "Food Delivery", "avg_ticket": 740},
    {"merchant_id": "MRC-140", "merchant_name": "LumenElectro", "category": "Electronics", "avg_ticket": 31000},
]

# Fictional providers only (D-02)
PROVIDERS = [
    "DemoPay Core",
    "Demo UPI Switch",
    "Demo NetBank Direct",
    "Demo Wallet Hub",
    "Demo Card Network",
]

METHOD_TO_PROVIDERS: dict[str, list[str]] = {
    "UPI": ["Demo UPI Switch", "DemoPay Core"],
    "CREDIT_CARD": ["Demo Card Network", "DemoPay Core"],
    "DEBIT_CARD": ["Demo Card Network", "DemoPay Core"],
    "WALLET": ["Demo Wallet Hub", "DemoPay Core"],
    "NET_BANKING": ["Demo NetBank Direct"],
}

STATES = [
    "Maharashtra",
    "Karnataka",
    "Delhi NCR",
    "Tamil Nadu",
    "Telangana",
    "West Bengal",
    "Gujarat",
    "Uttar Pradesh",
    "Rajasthan",
    "Kerala",
]

STATE_CODES = {
    "Maharashtra": "MH",
    "Karnataka": "KA",
    "Delhi NCR": "DL",
    "Tamil Nadu": "TN",
    "Telangana": "TG",
    "West Bengal": "WB",
    "Gujarat": "GJ",
    "Uttar Pradesh": "UP",
    "Rajasthan": "RJ",
    "Kerala": "KL",
}

STATE_CITIES = {
    "Maharashtra": ["Mumbai", "Pune", "Nagpur"],
    "Karnataka": ["Bengaluru", "Mysuru"],
    "Delhi NCR": ["New Delhi", "Gurugram", "Noida"],
    "Tamil Nadu": ["Chennai", "Coimbatore"],
    "Telangana": ["Hyderabad", "Warangal"],
    "West Bengal": ["Kolkata", "Siliguri"],
    "Gujarat": ["Ahmedabad", "Surat"],
    "Uttar Pradesh": ["Lucknow", "Kanpur"],
    "Rajasthan": ["Jaipur", "Udaipur"],
    "Kerala": ["Kochi", "Thiruvananthapuram"],
}

METHODS = ["UPI", "CREDIT_CARD", "DEBIT_CARD", "WALLET", "NET_BANKING"]
METHOD_WEIGHTS = [44, 22, 16, 10, 8]
DEVICE_TYPES = ["ANDROID", "IOS", "DESKTOP_WEB"]
DEVICE_WEIGHTS = [62, 22, 16]
