from skills.exemple_romain import romain  # romain(n: int)

def annee_romaine(date: str) -> str:
    year = int(date[:4])
    return romain(year)
