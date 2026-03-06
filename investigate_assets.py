import requests
import json
import os

ASSET_ENDPOINT = "http://216.48.182.24:4050/api/v1/AssetMaster/GetAllAssets3D"
API_KEY = "zrsk_dev_41fbb72c9a0e5f1c8d2a9b6d4e8f3c2"
API_HEADER_NAME = "ZRealtyServiceApiKey"

def investigate():
    headers = { API_HEADER_NAME: API_KEY, "Content-Type": "application/json" }
    try:
        resp = requests.get(ASSET_ENDPOINT, headers=headers, verify=False, timeout=60)
        assets = resp.json()
        
        lp_target = "MinimalistTVTable_LP.glb"
        results = {
            "lp_matches": [
                a for a in assets 
                if lp_target in str(a.get('lowPoly_Glb', '')) 
                or lp_target in str(a.get('mediumPoly_Glb', ''))
                or lp_target in str(a.get('highPoly_Glb', ''))
            ],
            "all_assets_count": len(assets)
        }
        
        with open("investigate_results.json", "w") as f:
            json.dump(results, f, indent=2)
        print("Results written to investigate_results.json")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    investigate()
