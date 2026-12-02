"""One local-model request, with useful HTTP diagnostics, before long evaluation."""
import json
import urllib.error

from dotenv import load_dotenv
from audioqa.model import LMStudioModel

load_dotenv()
context = {"files": ["input.wav"], "request": "Check this recording including hum.",
           "history": [], "repair_requested": False, "target_rate": None}
try:
    proposal, usage = LMStudioModel().decide(context)
    print(json.dumps({"proposal": proposal, "usage": usage}, indent=2))
except urllib.error.HTTPError as error:
    print(error.code, error.read().decode("utf-8", errors="replace"))
    raise SystemExit(1)
