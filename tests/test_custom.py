import requests
import json
import time

# ==============================================================================
# 🛠️ CUSTOM TEST PAYLOAD 🛠️
# Change any values in this dictionary to test how the AI reacts to different scenarios!
# ==============================================================================
custom_payload = {
  "wazuh_alert": {
    "id": "1337",
    "timestamp": "2026-08-10T23:00:00.000Z",
    "level": 12,
    "description": "SQL Injection attempt detected (UNION SELECT)",
    "src_ip": "203.0.113.1",
    "dst_ip": "10.0.0.5",
    "agent": {
      "id": "002",
      "name": "web-server-prod",
      "ip": "10.0.0.5"
    },
    "full_raw": {
      "rule": {
        "groups": ["web", "sqli", "attack"]
      }
    }
  },
  "threat_intelligence": {
    "misp": {
      "found": False
    },
    "opencti": {
      "found": False,
      "full_response": {
        "data": {
          "stixCyberObservables": {
            "edges": [
              {
                "node": {
                  "entity_type": "IPv4-Addr",
                  "observable_value": "203.0.113.1",
                  "x_opencti_score": 100,
                  "x_opencti_description": "Known malicious actor (AbuseIPDB)"
                }
              }
            ]
          }
        }
      }
    }
  }
}

# ==============================================================================
# RUNNER SCRIPT
# ==============================================================================
url = "http://localhost:8000/qualifier-alerte"

print("============================================================")
print("  🛠️ FIRING CUSTOM TEST PAYLOAD")
print("============================================================")
print(f"Targeting: {url}")
print(f"Description: {custom_payload['wazuh_alert']['description']}")
print(f"Source IP: {custom_payload['wazuh_alert']['src_ip']}")
print("Sending to API...")

t0 = time.time()
try:
    response = requests.post(url, json=custom_payload, timeout=120)
    elapsed = time.time() - t0
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Success in {elapsed:.1f}s!\n")
        print("🤖 AI RESPONSE:")
        print(json.dumps(result, indent=2))
        print("\n============================================================")
        print("Now check your dashboard at http://localhost:5050 to see how it looks!")
    else:
        print(f"❌ Error {response.status_code}: {response.text}")
except requests.exceptions.RequestException as e:
    print(f"❌ Connection Error: {e}")
