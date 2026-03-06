import requests
import json
import os

ASSET_ENDPOINT = "http://216.48.182.24:4050/api/v1/AssetMaster/GetAllAssets3D"
API_KEY = "zrsk_dev_41fbb72c9a0e5f1c8d2a9b6d4e8f3c2"
API_HEADER_NAME = "ZRealtyServiceApiKey"

def find_asset_data_issue():
    headers = {
        API_HEADER_NAME: API_KEY,
        "Content-Type": "application/json"
    }
    
    print(f"Fetching assets from {ASSET_ENDPOINT}...")
    try:
        resp = requests.get(ASSET_ENDPOINT, headers=headers, verify=False, timeout=60)
        assets = resp.json()
        
        # Track which HP each LP filename maps to
        lp_to_hp_map = {}
        issues = []

        for asset in assets:
            asset_id = asset.get('asset3D_Id')
            name = asset.get('asset3D_Name')
            hp = asset.get('highPoly_Glb')
            lp = asset.get('lowPoly_Glb')
            
            if not lp or not hp:
                continue
                
            lp_filename = os.path.basename(lp)
            
            if lp_filename in lp_to_hp_map:
                prev_asset = lp_to_hp_map[lp_filename]
                if prev_asset['hp'] != hp:
                    issues.append({
                        "lp_filename": lp_filename,
                        "conflict_1": {
                            "id": prev_asset['id'],
                            "name": prev_asset['name'],
                            "lp_path": prev_asset['lp_path'],
                            "hp_path": prev_asset['hp']
                        },
                        "conflict_2": {
                            "id": asset_id,
                            "name": name,
                            "lp_path": lp,
                            "hp_path": hp
                        }
                    })
            else:
                lp_to_hp_map[lp_filename] = {
                    "id": asset_id,
                    "name": name,
                    "lp_path": lp,
                    "hp": hp
                }

        report = []
        if issues:
            report.append(f"[FOUND {len(issues)} ISSUES] Assets sharing the same LP filename but having different HP models:")
            for issue in issues:
                report.append(f"\nLP Filename: {issue['lp_filename']}")
                report.append(f"  Asset A (ID {issue['conflict_1']['id']}): {issue['conflict_1']['name']}")
                report.append(f"    LP Path: {issue['conflict_1']['lp_path']}")
                report.append(f"    HP Path: {issue['conflict_1']['hp_path']}")
                report.append(f"  Asset B (ID {issue['conflict_2']['id']}): {issue['conflict_2']['name']}")
                report.append(f"    LP Path: {issue['conflict_2']['lp_path']}")
                report.append(f"    HP Path: {issue['conflict_2']['hp_path']}")
        else:
            report.append("No filename conflicts found.")

        with open("asset_conflicts_report.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(report))
        print("Report written to asset_conflicts_report.txt")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    find_asset_data_issue()
