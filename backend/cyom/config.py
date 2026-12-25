import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://cyom:local@127.0.0.1:5432/cyom")
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
