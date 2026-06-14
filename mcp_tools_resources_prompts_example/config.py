from dotenv import load_dotenv
import os
from pathlib import Path

ROOT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ROOT_ENV_PATH)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL")
POSTGRES_DSN = os.getenv("POSTGRES_DSN")
DEFAULT_PATIENT_ID = os.getenv("DEFAULT_PATIENT_ID", "P-1001")
