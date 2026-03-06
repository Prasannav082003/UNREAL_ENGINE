import requests
import json

ASSET_ENDPOINT = "http://216.48.182.24:4050/api/v1/AssetMaster/GetAllAssets3D"
API_KEY = "zrsk_dev_41fbb72c9a0e5f1c8d2a9b6d4e8f3c2"
API_HEADER_NAME = "ZRealtyServiceApiKey"

def export_target_assets():
    headers = {
        API_HEADER_NAME: API_KEY,
        "Content-Type": "application/json"
    }
    
    print(f"Fetching assets from {ASSET_ENDPOINT}...")
    try:
        resp = requests.get(ASSET_ENDPOINT, headers=headers, verify=False, timeout=60)
        assets = resp.json()
        
        target_ids = [155, 157]
        results = {}
        
        for asset in assets:
            asset_id = asset.get('asset3D_Id')
            if asset_id in target_ids:
                results[f"Asset_{asset_id}"] = asset

        output_file = "tv_and_coffee_table_details.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        
        print(f"Details saved to {output_file}")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    export_target_assets()
