import requests
import json
import time

url = "http://localhost:8000/qualifier-alerte"

# This is your exact raw payload, cleaned up (removed the markdown link formatting from the IP addresses)
# Notice how we removed the list brackets [ ] so it is a direct JSON dictionary as the API expects.
payload = {
  "wazuh_alert": {
    "id": "86601",
    "timestamp": "2026-07-27T15:20:00.000+0000",
    "level": 3,
    "description": "Suricata: Alert - test enrichment réel",
    "src_ip": "45.120.216.232",
    "dst_ip": "100.64.0.20",
    "agent": {
      "id": "001",
      "name": "vulnerable-machine-linux",
      "ip": "100.64.0.20"
    },
    "full_raw": {
      "timestamp": "2026-07-27T15:20:00.000+0000",
      "rule": {
        "id": "86601",
        "level": 3,
        "description": "Suricata: Alert - test enrichment réel",
        "groups": [
          "ids",
          "suricata"
        ]
      },
      "agent": {
        "id": "001",
        "name": "vulnerable-machine-linux",
        "ip": "100.64.0.20"
      },
      "data": {
        "srcip": "45.120.216.232",
        "dstip": "100.64.0.20",
        "srcport": "54321",
        "dstport": "22",
        "proto": "TCP"
      },
      "full_log": "Suricata: Alert - test enrichment réel from 45.120.216.232"
    }
  },
  "threat_intelligence": {
    "misp": {
      "found": True,
      "event": {
        "id": "6271",
        "info": "Wazuh Alert [N/A] - Unknown",
        "threat_level_id": "3"
      }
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
                  "observable_value": "45.120.216.232",
                  "x_opencti_score": 100,
                  "x_opencti_description": "Agressive IP known malicious on AbuseIPDB"
                }
              }
            ]
          }
        }
      }
    }
  },
  "correlation_summary": {
    "total_matches": 1,
    "preliminary_verdict": "intel_found"
  }
}

print("============================================================")
print("  🚀 FIRING ULTIMATE TEST PAYLOAD (N8N SURICATA EXEMPLE)")
print("============================================================")
print(f"Targeting: {url}")
print(f"Source IP: {payload['wazuh_alert']['src_ip']}")
print(f"Rule Groups: {payload['wazuh_alert']['full_raw']['rule']['groups']}")
print("Sending to API...")

t0 = time.time()
try:
    response = requests.post(url, json=payload, timeout=120)
    elapsed = time.time() - t0
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Success in {elapsed:.1f}s!\n")
        print("API Response:")
        print(json.dumps(result, indent=2))
        print("\n============================================================")
        print("Now open the dashboard at http://localhost:5050 and check the Attack Type!")
    else:
        print(f"❌ Error {response.status_code}: {response.text}")
except requests.exceptions.RequestException as e:
    print(f"❌ Connection Error: {e}")
