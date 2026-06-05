import os
from phoenix.otel import register
from config import settings

def init_telemetry():
    """
    Initializes Arize Phoenix tracing for the SAM agent.
    Ensures all Gemini 3.5 'Judge' actions are captured.
    """
    if settings.PHOENIX_API_KEY:
        print(f"[*] Initializing Phoenix Telemetry: {settings.PHOENIX_PROJECT_NAME}")
        # Use headers to pass API Key if PHOENIX_CLIENT_HEADERS is not picked up automatically
        os.environ["PHOENIX_CLIENT_HEADERS"] = f"api_key={settings.PHOENIX_API_KEY}"
        
        register(
            project_name=settings.PHOENIX_PROJECT_NAME,
            endpoint=settings.PHOENIX_COLLECTOR_ENDPOINT,
            auto_instrument=True,
            batch=True
        )
    else:
        print("[!] PHOENIX_API_KEY not found. Tracing disabled.")
