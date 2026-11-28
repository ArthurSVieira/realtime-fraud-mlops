from dataclasses import dataclass

import numpy as np

CITIES = {
    "Sao Paulo": {"lat": -23.5505, "lon": -46.6333, "country": "BR"},
    "Rio de Janeiro": {"lat": -22.9068, "lon": -43.1729, "country": "BR"},
    "Brasilia": {"lat": -15.7975, "lon": -47.8919, "country": "BR"},
    "Salvador": {"lat": -12.9714, "lon": -38.5014, "country": "BR"},
    "Fortaleza": {"lat": -3.7172, "lon": -38.5433, "country": "BR"},
    "Belo Horizonte": {"lat": -19.9167, "lon": -43.9345, "country": "BR"},
    "Curitiba": {"lat": -25.4284, "lon": -49.2733, "country": "BR"},
    "Recife": {"lat": -8.0476, "lon": -34.8770, "country": "BR"},
    "Porto Alegre": {"lat": -30.0346, "lon": -51.2177, "country": "BR"},
    "Aracaju": {"lat": -10.9472, "lon": -37.0731, "country": "BR"},
    "Paris": {"lat": 48.8566, "lon": 2.3522, "country": "FR"},
    "Marseille": {"lat": 43.2965, "lon": 5.3698, "country": "FR"},
    "Lyon": {"lat": 45.7640, "lon": 4.8357, "country": "FR"},
    "New York": {"lat": 40.7128, "lon": -74.0060, "country": "US"},
    "Los Angeles": {"lat": 34.0522, "lon": -118.2437, "country": "US"},
    "Chicago": {"lat": 41.8781, "lon": -87.6298, "country": "US"},
}

MCCS = {
    "GeneralStore": "5411",
    "Dinner": "5812",
    "GasStation": "5732",
    "Electronics": "5999",
    "E-commerce": "3291",
    "AirCompany": "4125",
}


@dataclass(frozen=True)
class CardProfile:
    card_id: str
    user_id: str
    home_lat: float
    home_lon: float
    card_country: str
    avg_ticket: float


@dataclass(frozen=True)
class MerchantProfile:
    merchant_id: str
    mcc: str
    lat: float
    lon: float
    country: str


def create_cards(n_cards: int, rng: np.random.Generator) -> list[CardProfile]:
    card_batch = []
    for n in range(n_cards):
        c_info = rng.choice(list(CITIES.values()))
        card = CardProfile(
            card_id=f"card_{n:05d}",
            user_id=f"user_{n:05d}",
            home_lat=c_info["lat"],
            home_lon=c_info["lon"],
            card_country=c_info["country"],
            avg_ticket=float(round(rng.lognormal(mean=np.log(120), sigma=0.6), 2)),
        )
        card_batch.append(card)
    return card_batch


def create_merchants(n_merch: int, rng: np.random.Generator) -> list[MerchantProfile]:
    merch_batch = []
    for n in range(n_merch):
        c_info = rng.choice(list(CITIES.values()))
        merchant = MerchantProfile(
            merchant_id=f"merchant_{n:05d}",
            mcc=str(rng.choice(list(MCCS.values()))),
            lat=c_info["lat"],
            lon=c_info["lon"],
            country=c_info["country"],
        )
        merch_batch.append(merchant)
    return merch_batch
