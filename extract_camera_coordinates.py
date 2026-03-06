"""
Extract all frame coordinates from video_input.json and create camera_coordinate.json
"""
import json
import os

def extract_camera_coordinates(input_json_path, output_json_path):
    """
    Extract all frame coordinates from video_input.json and save to camera_coordinate.json
    """
    print(f"Reading input JSON: {input_json_path}")
    
    with open(input_json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Extract video animation data
    video_animation = data.get('video_animation', {})
    keyframes = video_animation.get('keyframes', [])
    
    if not keyframes:
        print("ERROR: No keyframes found in video_input.json")
        return False
    
    print(f"Found {len(keyframes)} keyframes")
    
    # Extract camera settings from the original JSON
    threejs_camera = data.get('threejs_camera', {})
    coordinate_system = data.get('coordinate_system', 'right_handed_y_up')
    target_coordinate_system = data.get('target_coordinate_system', 'right_handed_z_up')
    aspect_ratio = data.get('aspect_ratio', '16:9')
    render_quality = data.get('render_quality', 'hd')
    
    # Build the camera coordinates structure - include ALL data from original JSON
    camera_coordinates = {
        "video_animation": {
            "duration_seconds": video_animation.get('duration_seconds', 5),
            "fps": video_animation.get('fps', 30),
            "keyframes": keyframes  # All keyframes with position and target
        },
        "threejs_camera": threejs_camera,
        "coordinate_system": coordinate_system,
        "target_coordinate_system": target_coordinate_system,
        "aspect_ratio": aspect_ratio,
        "render_quality": render_quality,
        "timestamp": data.get('timestamp'),
        "ambient_light": data.get('ambient_light', {}),
        "directional_light": data.get('directional_light', {}),
        "floor_plan_data": data.get('floor_plan_data', {})  # Include scene geometry data
    }
    
    # Write to output file
    print(f"Writing camera coordinates to: {output_json_path}")
    with open(output_json_path, 'w', encoding='utf-8') as f:
        json.dump(camera_coordinates, f, indent=2, ensure_ascii=False)
    
    print(f"Successfully extracted {len(keyframes)} frame coordinates")
    print(f"   Frame range: {keyframes[0]['frame']} to {keyframes[-1]['frame']}")
    
    return True

if __name__ == "__main__":
    # Default paths
    input_json = "video_input.json"
    output_json = "camera_coordinate.json"
    
    # Allow command line arguments
    import sys
    if len(sys.argv) > 1:
        input_json = sys.argv[1]
    if len(sys.argv) > 2:
        output_json = sys.argv[2]
    
    extract_camera_coordinates(input_json, output_json)

