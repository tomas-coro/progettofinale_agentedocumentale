import os

DATABASE_URL = os.environ.get("DATABASE_URL", "")
AGENTE_URL = os.environ.get("AGENTE_URL", "http://agente:8001")
MESSAGGIO_MAX_CARATTERI = 4000
