import os
from pathlib import Path

class Settings:
    def __init__(self):
        default_root = Path(__file__).resolve().parents[3]
        self.scan_root = Path(os.getenv("CODEGRAPH_SCAN_ROOT", str(default_root))).expanduser().resolve()
        self.max_files = int(os.getenv("CODEGRAPH_MAX_FILES", "5000"))
        self.max_file_bytes = int(os.getenv("CODEGRAPH_MAX_FILE_BYTES", "1000000"))
        self.cors_origins = [
            origin.strip()
            for origin in os.getenv(
                "CODEGRAPH_CORS_ORIGINS",
                "http://127.0.0.1:5173,http://localhost:5173",
            ).split(",")
            if origin.strip()
        ]

settings = Settings()
