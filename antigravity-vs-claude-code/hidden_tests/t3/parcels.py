from datetime import datetime

from parcelhub.models import Address, Parcel

A = Address("Acme Ltd", "1 Mill Lane", "Leeds", "LS1 4AP")
B = Address("J Rao", "22 Rose St", "Edinburgh", "EH2 2PR")
C = Address("Brightside Retail Warehouse Number Two", "Unit 7, Riverside Industrial Estate", "Cardiff", "CF10 5AL", "GB")
D = Address("M. O'Neill", "3 Quay", "Dublin", "D02 X285", "IE")

PARCELS = [
    Parcel("PH000042", "acme", A, B, 2300, datetime(2026, 12, 11, 10, 0)),
    Parcel("PH000043", "acme", A, C, 24_500, datetime(2026, 12, 9, 18, 5), "express"),
    Parcel("PH000044", "brightside", C, A, 750, datetime(2026, 12, 12, 9, 0), "economy"),
    Parcel("PH000045", "acme", B, D, 1200, datetime(2026, 12, 10, 16, 59)),
    Parcel("PH999999", "acme", B, B, 30_000, datetime(2026, 12, 12, 23, 0), "courier"),
]
