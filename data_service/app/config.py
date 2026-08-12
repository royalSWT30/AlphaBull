import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DATA_SERVICE_DATA_DIR", PROJECT_ROOT / "data"))
DB_PATH = Path(os.getenv("DATA_SERVICE_DB_PATH", DATA_DIR / "demo.sqlite"))
RAW_DIR = Path(os.getenv("DATA_SERVICE_RAW_DIR", DATA_DIR / "raw"))
DOCUMENT_DIR = Path(os.getenv("DATA_SERVICE_DOCUMENT_DIR", DATA_DIR / "documents"))
DATA_MODE = os.getenv("DATA_MODE", "hybrid").strip().lower()
APP_VERSION = "0.3.0"

# WeStock is deliberately disabled unless an administrator points the service
# at a reviewed, locally installed launcher.  The service never runs `npx -y`
# on its own in order to avoid downloading executable code at request time.
WESTOCK_CLI_PATH = os.getenv("WESTOCK_CLI_PATH", "").strip()
WESTOCK_PACKAGE_VERSION = os.getenv("WESTOCK_PACKAGE_VERSION", "1.0.4").strip()
WESTOCK_TIMEOUT_SECONDS = int(os.getenv("WESTOCK_TIMEOUT_SECONDS", "30"))

# Optional API-key protection. Format: "reader-key:reader,admin-key:admin".
# Empty means authentication is disabled for local development.
API_KEY_CONFIG = os.getenv("DATA_SERVICE_API_KEYS", "").strip()


def configured_api_keys() -> dict[str, str]:
    result: dict[str, str] = {}
    for entry in API_KEY_CONFIG.split(","):
        entry = entry.strip()
        if not entry:
            continue
        key, separator, role = entry.partition(":")
        result[key.strip()] = role.strip() if separator and role.strip() else "reader"
    return result
