import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from hmrc import HmrcClient, HmrcError
try:
    print(HmrcClient.from_env().hello_application())
except (HmrcError, ValueError) as e:
    sys.exit(f"Smoke test failed: {e}")
