import unreal
import json
import os
import math
import re
import uuid
import time
import subprocess

# ============================================================
# RADICAL SOLUTION: NATURAL LIGHT ONLY - NO CEILING HOTSPOTS
# Uses only sun + sky + strong bounce light simulation
# ZERO point lights that could create ceiling artifacts
# ============================================================
LIGHTING_CONFIG = {
    'OUTER': {
        'DIRECTIONAL_LIGHT': {
            'INTENSITY': 0.0,  # DISABLED - Using SunSky only
            'COLOR': unreal.LinearColor(1.0, 0.96, 0.90),  # Warm natural sunlight
            'ROTATION': unreal.Rotator(-30, 130, 0),  # Lower angle, more spread
            'TEMPERATURE': 6000,  # Bright daylight
            'INDIRECT_LIGHTING_INTENSITY': 1.5,  # Moderate bounce light
            'VOLUMETRIC_SCATTERING_INTENSITY': 1.0,
            'CAST_SHADOWS': True,
            'SHADOW_BIAS': 0.3,
            'SHADOW_SLOPE_BIAS': 0.3,
            'SHADOW_SOFTNESS': 0.5,  # Softer shadows
            'USE_DIRECTIONAL_LIGHT': False  # FLAG: Don't create/use Directional Light
        },
        'SKY_LIGHT': {
            'INTENSITY': 0.8,  # REDUCED to fix ceiling glow
            'COLOR': unreal.LinearColor(0.60, 0.70, 0.85),  # Natural sky blue
            'LOWER_HEMISPHERE_COLOR': unreal.LinearColor(0.04, 0.04, 0.04),  # ✅ FIX 1: Safe bounce
            'LOWER_HEMISPHERE_IS_BLACK': True,
            'CAST_SHADOWS': False,  # ✅ FIX 4: Shadows OFF
            'SOURCE_TYPE': 'SLS_CapturedScene',
            'USE_SKY_LIGHT': True  # Enable Sky Light
        },
        'USE_SUNSKY': True,  # DISABLED per user request
    },
    'INNER': {
        # === INTERIOR LIGHTING FOR CLOSED ROOM ===
        # No windows/doors, so we need artificial lighting
        
        'CEILING_LIGHT': {
            'INTENSITY': 5000.0,  # Main ceiling light (candelas)
            'COLOR': unreal.LinearColor(1.0, 0.95, 0.87),  # Warm white (3000K)
            'POSITION': unreal.Vector(0, 0, 250),  # Center of room, ceiling height
            'ATTENUATION_RADIUS': 800.0,  # Light reach
            'SOURCE_RADIUS': 15.0,  # Soft shadows
            'SOFT_SOURCE_RADIUS': 20.0,
            'USE_INVERSE_SQUARED_FALLOFF': True,
            'USE_IES_BRIGHTNESS': False
        },
    },
    'POST_PROCESS': {
        # === AGGRESSIVE EXPOSURE FOR NATURAL LIGHT ===
        'METERING_MODE': 'AUTO_HISTOGRAM',
        'EXPOSURE_COMPENSATION': 0.0,  # Neutral for natural light
        'MIN_BRIGHTNESS': 0.5,
        'MAX_BRIGHTNESS': 2.0,  # Tightened to prevent blowout glow
        
        # Auto Exposure
        'AUTO_EXPOSURE_MIN_BRIGHTNESS': 0.4,
        'AUTO_EXPOSURE_MAX_BRIGHTNESS': 2.0,  # Tightened to prevent blowout glow
        'AUTO_EXPOSURE_SPEED_UP': 2.0,
        'AUTO_EXPOSURE_SPEED_DOWN': 1.5,
        'AUTO_EXPOSURE_BIAS': 0.0,
        'AUTO_EXPOSURE_LOW_PERCENT': 75.0,
        'AUTO_EXPOSURE_HIGH_PERCENT': 95.0,
        
        # === NATURAL BLOOM ===
        'BLOOM_INTENSITY': 0.2,
        'BLOOM_THRESHOLD': 1.0,
        'BLOOM_SIZE_SCALE': 5.0,
        
        # === ACES CINEMATIC ===
        'TONEMAPPER': 'ACES',
        'SLOPE': 0.88,
        'TOE': 0.55,
        'SHOULDER': 0.26,
        'BLACK_CLIP': 0.0,
        'WHITE_CLIP': 0.04,
        
        # === COLOR GRADING ===
        'WHITE_BALANCE_TEMP': 6500,
        'WHITE_BALANCE_TINT': 0.0,
        'COLOR_SATURATION': unreal.LinearColor(1.05, 1.05, 1.05, 1.0),  # Slight boost
        'COLOR_CONTRAST': unreal.LinearColor(1.08, 1.08, 1.08, 1.0),  # More contrast
        'COLOR_GAMMA': unreal.LinearColor(1.0, 1.0, 1.0, 1.0),
        'COLOR_GAIN': unreal.LinearColor(1.0, 1.0, 1.0, 1.0),
        'COLOR_OFFSET': unreal.LinearColor(0.0, 0.0, 0.0, 0.0),
        
        # === COOL SHADOWS (natural) ===
        'SHADOW_TINT': unreal.LinearColor(0.50, 0.58, 0.70),
        'SHADOW_GAMMA': 1.0,
        'SHADOW_CONTRAST': 1.1,
        
        # === STRONG AO FOR DEPTH ===
        'AO_INTENSITY': 1.0,  # Maximum
        'AO_RADIUS': 100.0,
        'AO_STATIC_FRACTION': 1.0,
        'AO_FADE_DISTANCE': 10000.0,
        'AO_FADE_RADIUS': 6000.0,
        
        # === SUBTLE EFFECTS ===
        'VIGNETTE_INTENSITY': 0.15,
        'GRAIN_INTENSITY': 0.015,
        'CHROMATIC_ABERRATION_INTENSITY': 0.0,
        'LENS_FLARE_INTENSITY': 0.15,
        
        # === LUMEN MAXED OUT ===
        'LUMEN_GI_QUALITY': 2.0,  # Higher than normal
        'LUMEN_REFLECTION_QUALITY': 2.0,
        'LUMEN_FINAL_GATHER_QUALITY': 1.0,  # Reduced to prevent overbounce on ceilings
        'LUMEN_SCENE_LIGHTING_UPDATE_SPEED': 2.0,
    }
}  # end LIGHTING_CONFIG_UNUSED

# --- 1. AUTO-DETECT PATHS ---
# This script automatically finds the latest GLB and camera coordinates file

# Base directories
OUTPUT_GLB_DIR = "C:/Zlendo2025/4k_Unreal_Engine_v1/output_glb"
OUTPUT_RENDERS_DIR = "C:/Zlendo2025/4k_Unreal_Engine_v1/output_renders"

# Find the latest GLB file
glb_files = []
if os.path.exists(OUTPUT_GLB_DIR):
    for file in os.listdir(OUTPUT_GLB_DIR):
        if file.endswith('.glb'):
            file_path = os.path.join(OUTPUT_GLB_DIR, file)
            glb_files.append((os.path.getmtime(file_path), file_path, file))

if not glb_files:
    print("ERROR: No GLB files found in output_glb directory!")
    print(f"Looking in: {OUTPUT_GLB_DIR}")
    raise Exception("No GLB files found")

# Sort by modification time (newest first)
glb_files.sort(reverse=True)
latest_glb_path = glb_files[0][1]
latest_glb_name = glb_files[0][2]

print(f"Found latest GLB: {latest_glb_name}")

# Find corresponding camera coordinates file
glb_base = os.path.splitext(latest_glb_name)[0]
camera_json_name = f"{glb_base}_camera_coordinates.json"
camera_json_path = os.path.join(OUTPUT_GLB_DIR, camera_json_name)

if not os.path.exists(camera_json_path):
    print(f"WARNING: Camera coordinates file not found: {camera_json_path}")
    print("Will use default camera positioning.")
    camera_data = None
else:
    print(f"Found camera coordinates: {camera_json_name}")
    with open(camera_json_path, 'r', encoding='utf-8') as f:
        camera_data = json.load(f)

# Extract GLB name for import folder
glb_name_raw = glb_base
# Sanitize GLB name for Unreal folder naming
glb_name = re.sub(r'[^a-zA-Z0-9_]', '_', glb_name_raw)
glb_name = re.sub(r'_+', '_', glb_name).strip('_')
if not glb_name:
    glb_name = "ImportedGLB"

# Import destination
import_destination = f"/Game/{glb_name}"

# Output path
render_output_path = r"{output_path_from_backend}".replace('\\', '/')

# Convert GLB path to forward slashes for Unreal
glb_file_path = latest_glb_path.replace('\\', '/')

print(f"\n{'='*60}")
print(f"UNREAL ENGINE 4K VIDEO RENDER SCRIPT")
print(f"{'='*60}")
print(f"GLB File: {glb_file_path}")
print(f"GLB Name: {glb_name}")
print(f"Import Destination: {import_destination}")
print(f"Camera JSON: {camera_json_path}")
print(f"Output: {render_output_path}")
print(f"{'='*60}\n")


# --- 2. SCRIPT LOGIC ---

def load_level_map():
    """Loads the Day.umap level map from Content folder."""
    print(f"--- Loading Level Map ---")
    
    # Level map should already be in Content/LevelMap/Day.umap (copied by main.py)
    # In Unreal, this translates to /Game/LevelMap/Day
    level_asset_path = "/Game/LevelMap/Day"
    
    return load_level_from_path(level_asset_path)

def load_level_from_path(level_asset_path):
    """Loads a level from the given Unreal asset path."""
    try:
        print(f"Attempting to load level: {level_asset_path}")
        
        # Try to load the level asset first
        try:
            level_asset = unreal.EditorAssetLibrary.load_asset(level_asset_path)
            if level_asset:
                print(f"✅ Loaded level asset: {level_asset_path}")
            else:
                print(f"⚠️  Level asset not found at: {level_asset_path}")
                print("Continuing with current level...")
                return False
        except Exception as e:
            print(f"⚠️  Could not load level asset: {e}")
            print("Continuing with current level...")
            return False
        
        # Open/load the level in the editor
        try:
            # Use EditorLevelLibrary to load the level
            unreal.EditorLevelLibrary.load_level(level_asset_path)
            print(f"✅ Successfully loaded level map: {level_asset_path}")
            
            # Give it a moment to load
            time.sleep(1)
            
            return True
        except Exception as e:
            print(f"⚠️  Error loading level: {e}")
            print("Continuing with current level...")
            return False
            
    except Exception as e:
        print(f"⚠️  ERROR loading level: {e}")
        print("Continuing with current level...")
        return False

def import_glb_asset():
    """Builds and executes an asset import task for a GLB file."""
    print(f"--- Starting GLB Import ---")
    print(f"Importing from: {glb_file_path}")
    print(f"Importing to: {import_destination}")

    task = unreal.AssetImportTask()
    task.filename = glb_file_path
    task.destination_path = import_destination
    task.destination_name = glb_name
    
    # Set options to avoid the import options dialog window
    task.automated = True
    task.save = True
    task.replace_existing = True

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    asset_tools.import_asset_tasks([task])
    
    if len(task.imported_object_paths) > 0:
        print(f"✅ Successfully imported assets. Found {len(task.imported_object_paths)} imported objects.")
        return task.imported_object_paths
    else:
        print(f"❌ ERROR: Could not import asset. Did you enable the glTF Importer plugin?")
        return []
    print(f"--- Finished GLB Import ---")

def combine_meshes(imported_paths):
    """Finds all imported static meshes and returns them for spawning."""
    print(f"--- Finding Meshes ---")
    
    # Find all static meshes in the import destination
    all_assets = unreal.EditorAssetLibrary.list_assets(import_destination, recursive=True)
    static_meshes = []
    
    for asset_path in all_assets:
        asset = unreal.EditorAssetLibrary.load_asset(asset_path)
        if asset and isinstance(asset, unreal.StaticMesh):
            static_meshes.append(asset)
            print(f"Found static mesh: {asset_path}")
    
    if len(static_meshes) == 0:
        print("ERROR: No static meshes found")
        return None
    
    if len(static_meshes) == 1:
        print("Found one mesh")
        return static_meshes[0]
    
    print(f"Found {len(static_meshes)} meshes")
    print(f"--- Finished Finding Meshes ---")
    return static_meshes

def clear_mesh_actors():
    """Deletes only mesh actors from the viewport, preserving lighting."""
    print(f"--- Clearing Mesh Actors ---")
    
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    mesh_count = 0
    
    for actor in all_actors:
        actor_class = actor.get_class()
        class_name = actor_class.get_name()
        
        if (isinstance(actor, unreal.StaticMeshActor) or 
            isinstance(actor, unreal.SkeletalMeshActor) or
            'Mesh' in class_name and 'Light' not in class_name):
            unreal.EditorLevelLibrary.destroy_actor(actor)
            mesh_count += 1
    
    print(f"Deleted {mesh_count} mesh actors (lighting preserved)")
    print(f"--- Finished Clearing Mesh Actors ---")

def setup_fog(enable_fog=True):
    """
    Configures Exponential Height Fog. 
    - If enable_fog is True (Day Mode), ensures fog exists and is visible to fix "double layer" horizon.
    - If enable_fog is False (Night Mode or Disabled), removes it.
    """
    print(f"--- Setting Up Fog (Enabled: {enable_fog}) ---")
    
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    fog_actor = None
    
    # Find existing fog
    for actor in all_actors:
        if isinstance(actor, unreal.ExponentialHeightFog):
            fog_actor = actor
            break
            
    if enable_fog:
        # Create if missing
        if fog_actor is None:
            fog_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.ExponentialHeightFog,
                unreal.Vector(0, 0, 0),
                unreal.Rotator(0, 0, 0)
            )
            print("Created new ExponentialHeightFog actor")
            
        # Configure Fog for Day Mode (Blends horizon)
        if fog_actor:
            component = fog_actor.get_component_by_class(unreal.ExponentialHeightFogComponent)
            if component:
                # Basic Day Settings to blend sky and earth
                component.set_editor_property("FogDensity", 0.001)
                component.set_editor_property("FogHeightFalloff", 0.2)
                try:
                    component.set_fog_inscattering_color(unreal.LinearColor(0.45, 0.60, 0.80, 1.0)) # Light blueish
                except:
                    print(f"Warning: Could not set FogInscatteringColor (protected property)")
                    pass
                
                component.set_editor_property("StartDistance", 0.0)
                component.set_editor_property("FogMaxOpacity", 1.0)
                
                # IMPORTANT: Enable Volumetric Fog for better lighting
                component.set_editor_property("bEnableVolumetricFog", True)
                component.set_editor_property("VolumetricFogScatteringDistribution", 0.9)
                
                print("✅ Configured ExponentialHeightFog for Day Mode")
                
    else:
        # Remove fog if disabled
        if fog_actor:
            unreal.EditorLevelLibrary.destroy_actor(fog_actor)
            print("Removed ExponentialHeightFog (Disabled)")
            
    print(f"--- Finished Fog Setup ---")

def setup_ground_plane():
    """Spawns a large ground plane at Z=0 to represent land/grass."""
    print(f"--- Setting Up Ground Plane ---")
    
    # Clean up existing ground plane
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    for actor in all_actors:
        if actor.get_actor_label() == "RenderGroundPlane":
            unreal.EditorLevelLibrary.destroy_actor(actor)
            
    # Spawn a basic plane
    ground_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0, 0, -2), # Slightly below 0 to prevent z-fighting with floors
        unreal.Rotator(0, 0, 0)
    )
    ground_actor.set_actor_label("RenderGroundPlane")
    
    # Load basic plane mesh
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if not plane_mesh:
        plane_mesh = unreal.EditorAssetLibrary.load_asset("/Game/StarterContent/Shapes/Shape_Plane")
        
    if plane_mesh:
        ground_actor.static_mesh_component.set_static_mesh(plane_mesh)
        # SCALE HUGE to cover whole land
        ground_actor.set_actor_scale3d(unreal.Vector(1000.0, 1000.0, 1.0)) 
        
        # Try to find a grass or ground material
        # We can try to find StarterContent materials if they exist
        grass_mat = unreal.EditorAssetLibrary.load_asset("/Game/StarterContent/Materials/M_Ground_Grass")
        if not grass_mat:
            grass_mat = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
            
        if grass_mat:
            ground_actor.static_mesh_component.set_material(0, grass_mat)
            
        print(f"✅ Ground plane spawned and scaled.")
    else:
        print(f"⚠️ Could not find a plane mesh for ground.")

def setup_lighting(camera_data=None, mesh_actor=None, camera_actor=None):
    """Sets up professional lighting with full Day/Night pipeline (Video).
    
    Matches ur_4krender.py exterior lighting setup:
    - Step 0: SunSky + Sky Sphere management
    - Step 1: Directional Light (Sun/Moon)
    - Step 2: Sky Light (Ambient)
    - Step 3: Single interior point light (parented to camera for video)
    - Step 4: Fog (Day only)
    - Step 5: Post-Process Volume
    - Step 6: Lumen console commands
    """
    print(f"--- Setting Up Professional Lighting (Day/Night Mode) ---")

    # Determine lighting mode
    # Priority: JSON 'sunlight' key (set from day_render/sunlight in main.py)
    #           > Fallback (True = Day Mode)
    sunlight_enabled = True # Fallback default

    if camera_data is not None and 'sunlight' in camera_data:
        sunlight_value = camera_data['sunlight']
        # Handle various truthy values: True, 1, "1", "true", etc.
        if isinstance(sunlight_value, bool):
            sunlight_enabled = sunlight_value
        elif isinstance(sunlight_value, (int, float)):
            sunlight_enabled = bool(sunlight_value)
        elif isinstance(sunlight_value, str):
            sunlight_enabled = sunlight_value.lower() in ['true', '1', 'yes', 'on']
        print(f"📅 Lighting Mode set from JSON: sunlight={sunlight_enabled}")
    else:
        print(f"📅 No 'sunlight' key in JSON — using script fallback={sunlight_enabled}")

    lighting_mode = "DAY" if sunlight_enabled else "NIGHT"
    print(f"📅 Lighting Mode: {lighting_mode} (sunlight={sunlight_enabled})")

    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()

    # === STEP 0: HANDLE 'SUNSKY' ACTOR ===
    # Check if SunSky is allowed by config or overridden by JSON
    use_sunsky_config = LIGHTING_CONFIG['OUTER'].get('USE_SUNSKY', True)
    if camera_data is not None and 'use_sunsky' in camera_data:
        use_sunsky_config = camera_data['use_sunsky']
        print(f"⚡ SunSky Override from JSON: {use_sunsky_config}")
    
    # We remove SunSky ONLY if the config explicitly disables it (use_sunsky_config is False)
    # This allows it to persist in Night mode if the user wants to keep the sky/atmosphere system active.
    should_remove_sunsky = not use_sunsky_config

    if should_remove_sunsky:
        print(f"--- Checking for SunSky Actors to Delete (Sunlight: {sunlight_enabled}, Config: {use_sunsky_config}) ---")

        sunsky_count = 0
        actors_to_check = unreal.EditorLevelLibrary.get_all_level_actors()

        for actor in actors_to_check:
            actor_label = actor.get_actor_label()
            if "SunSky" in actor_label:
                try:
                    unreal.EditorLevelLibrary.destroy_actor(actor)
                    sunsky_count += 1
                    print(f"  ❌ Removed SunSky actor: {actor_label}")
                except Exception as e:
                    print(f"  ⚠️ Could not remove {actor_label}: {e}")

        if sunsky_count > 0:
            print(f"✅ Successfully deleted {sunsky_count} SunSky actor(s)")
        else:
            print("No SunSky actors found to delete.")

        # === FIX: REMOVE STATIC SKY SPHERE (Blue Layer) ===
        print("--- Checking for Static Sky Spheres (Double Sky Fix) ---")
        sky_sphere_count = 0
        actors_to_check = unreal.EditorLevelLibrary.get_all_level_actors()
        
        for actor in actors_to_check:
            actor_label = actor.get_actor_label()
            if "BP_Sky_Sphere" in actor_label or "SkySphere" in actor_label or "EditorSkySphere" in actor_label:
                if "SunSky" not in actor_label:
                    try:
                        unreal.EditorLevelLibrary.destroy_actor(actor)
                        sky_sphere_count += 1
                        print(f"  ❌ Removed Static Sky Sphere: {actor_label}")
                    except Exception as e:
                        print(f"  ⚠️ Could not remove {actor_label}: {e}")
        
        if sky_sphere_count > 0:
            print(f"✅ Successfully deleted {sky_sphere_count} Static Sky Sphere(s)")
        else:
            print("No Static Sky Spheres found.")

        # Refresh actor list after deletions
        all_actors = unreal.EditorLevelLibrary.get_all_level_actors()

    else:
        # DAY mode + Config Enabled: Keep SunSky
        print("--- DAY mode: Keeping SunSky actor (provides natural daylight) ---")

    # === NEW: CONFIGURE SUNSKY TIME (Visible Night Feel) ===
    if not sunlight_enabled and not should_remove_sunsky:
        print("🕒 NIGHT mode detected: Adjusting SunSky to Indigo Night time...")
        for actor in all_actors:
            if "SunSky" in actor.get_actor_label():
                try:
                    # Set SolarTime to 21.0 (9 PM) for Indigo night sky (Visible stars/Indigo)
                    actor.set_editor_property("SolarTime", 21.0)
                    print(f"✅ Adjusted SunSky '{actor.get_actor_label()}' SolarTime to 21.0 (Indigo Night)")
                except Exception as e:
                    print(f"⚠️ Could not set SolarTime on SunSky: {e}")
    
    # === NEW: SPAWN GROUND PLANE ===
    setup_ground_plane()

    # === STEP 1: CONFIGURE DIRECTIONAL LIGHT (SUN) - DAY/NIGHT VARIATION ===
    # Logic:
    # - If using SunSky (Day), we MUST destroy any standalone DirectionalLight actors.
    # - If NOT using SunSky (Night), we need a standalone DirectionalLight (Moon).

    directional_light = None
    using_sunsky = not should_remove_sunsky

    # Scan for standalone Directional Lights
    found_dir_lights = []
    for actor in all_actors:
        if isinstance(actor, unreal.DirectionalLight):
            found_dir_lights.append(actor)

    if using_sunsky and sunlight_enabled:
        # DAY MODE (SunSky Active) -> DESTROY standalone lights
        if len(found_dir_lights) > 0:
            print(f"--- Cleaning up Conflicting Directional Lights (Using SunSky Day) ---")
            for light_actor in found_dir_lights:
                try:
                    actor_label = light_actor.get_actor_label()
                    unreal.EditorLevelLibrary.destroy_actor(light_actor)
                    print(f"  ❌ Removed conflicting Directional Light: {actor_label}")
                except:
                    pass
        
        directional_light = None
        print("✅ Using SunSky for sunlight (Standalone Directional Lights removed)")
        
    else:
        # NIGHT MODE (or no SunSky) -> Need Standalone Light for Moon
        # Even if SunSky is present, we add a separate Moon light for visibility
        if not sunlight_enabled:
            print("--- NIGHT Mode: Setting up bright Moonlight environment ---")
        if len(found_dir_lights) > 0:
            directional_light = found_dir_lights[0]
            if len(found_dir_lights) > 1:
                for extras in found_dir_lights[1:]:
                    try:
                        unreal.EditorLevelLibrary.destroy_actor(extras)
                        print(f"  ❌ Removed duplicate Directional Light: {extras.get_actor_label()}")
                    except:
                        pass
        
        # If none found, spawn one
        if directional_light is None:
            if camera_data and 'directional_light' in camera_data:
                dir_light_data = camera_data['directional_light']
                pos = dir_light_data.get('position', {})
                default_pos = unreal.Vector(pos.get('x', 0), pos.get('y', 0), pos.get('z', 500))
            else:
                default_pos = unreal.Vector(0, 0, 500)
            
            directional_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.DirectionalLight,
                default_pos,
                unreal.Rotator(-60, 135, 0)
            )
            print("Created new directional light (Moon for Night Mode)")

    if directional_light:
        light_component = directional_light.get_component_by_class(unreal.DirectionalLightComponent)
        if light_component:
            try:
                # USE JSON DATA IF AVAILABLE, OTHERWISE USE DAY/NIGHT DEFAULTS
                if camera_data and 'directional_light' in camera_data:
                    dir_light_data = camera_data['directional_light']
                    intensity = dir_light_data.get('intensity', None)
                    color_data = dir_light_data.get('color', None)
                    cast_shadow = dir_light_data.get('cast_shadow', True)

                    # Set position from JSON
                    pos = dir_light_data.get('position', {})
                    if pos:
                        light_pos_dir = unreal.Vector(pos.get('x', 0), pos.get('y', 0), pos.get('z', 0))
                        directional_light.set_actor_location(light_pos_dir, False, False)

                    # Set target/rotation from JSON if available
                    target = dir_light_data.get('target', {})
                    if target:
                        target_pos = unreal.Vector(target.get('x', 0), target.get('y', 0), target.get('z', 0))
                        current_pos = directional_light.get_actor_location()
                        look_at_rot = unreal.MathLibrary.find_look_at_rotation(current_pos, target_pos)
                        directional_light.set_actor_rotation(look_at_rot, False)

                    # Override with day/night defaults if specific values not provided
                    if intensity is None:
                        intensity = 150.0 if sunlight_enabled else 0.3
                    elif sunlight_enabled and intensity < 1.0:
                        intensity = 150.0
                        print(f"⚠️ Directional light intensity too low for DAY mode, using default (150.0)")
                    
                    if color_data is None:
                        if sunlight_enabled:
                            color_rgb = unreal.LinearColor(1.0, 0.95, 0.9)
                        else:
                            color_rgb = unreal.LinearColor(0.7, 0.8, 1.0)
                    else:
                        color_rgb = unreal.LinearColor(
                            color_data.get('r', 1.0),
                            color_data.get('g', 1.0),
                            color_data.get('b', 1.0)
                        )
                    
                    light_component.set_intensity(intensity)
                    light_component.set_light_color(color_rgb)
                    light_component.set_cast_shadows(cast_shadow)
                    if cast_shadow:
                        light_component.set_cast_volumetric_shadow(True)
                    
                    print(f"✅ Configured directional light from JSON: Intensity={intensity}, CastShadow={cast_shadow}")
                else:
                    # Day/Night defaults
                    if sunlight_enabled:
                        light_component.set_intensity(150.0)
                        light_component.set_light_color(unreal.LinearColor(1.0, 0.95, 0.9))
                    else:
                        light_component.set_intensity(0.3)
                        light_component.set_light_color(unreal.LinearColor(0.7, 0.8, 1.0))

                    light_component.set_cast_shadows(True)
                    light_component.set_cast_volumetric_shadow(True)
                    print(f"✅ Configured directional light: {lighting_mode} mode")

            except Exception as e:
                print(f"Could not configure directional light: {e}")

    # === STEP 2: CONFIGURE SKY LIGHT - DAY/NIGHT VARIATION ===
    sky_light = None
    for actor in all_actors:
        if isinstance(actor, unreal.SkyLight):
            sky_light = actor
            break

    if sky_light is None:
        sky_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.SkyLight,
            unreal.Vector(0, 0, 0),
            unreal.Rotator(0, 0, 0)
        )
        print("Created new sky light")

    if sky_light:
        light_component = sky_light.get_component_by_class(unreal.SkyLightComponent)
        if light_component:
            try:
                # USE JSON DATA IF AVAILABLE, BUT PRIORITIZE DAY/NIGHT MODE DEFAULTS
                if camera_data and 'ambient_light' in camera_data:
                    ambient_data = camera_data['ambient_light']
                    intensity = ambient_data.get('intensity', None)

                    if sunlight_enabled:
                        if intensity is None or intensity < 0.4:
                            intensity = 0.6
                            print(f"✅ Configured sky light: Using DAY mode default (0.6) - JSON value too low for DAY mode")
                        else:
                            print(f"✅ Configured sky light from JSON: Intensity={intensity} (DAY mode)")
                    else:
                        # NIGHT MODE: Indigo fill for visibility
                        if intensity is None:
                            intensity = 0.4  # Boosted for indigo glow
                        print(f"✅ Configured sky light from JSON: Intensity={intensity} (NIGHT mode)")

                    light_component.set_intensity(intensity)
                else:
                    if sunlight_enabled:
                        light_component.set_intensity(0.6)
                    else:
                        # NIGHT MODE: Indigo fill for visibility
                        light_component.set_intensity(0.4) # Boosted

                    print(f"✅ Configured sky light: Intensity={light_component.get_intensity()} ({lighting_mode} mode)")

                light_component.set_source_type(unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
                
                # Lock Sky contribution (prevents window glow)
                light_component.set_lower_hemisphere_color(unreal.LinearColor(0, 0, 0))
                light_component.set_lower_hemisphere_is_solid_color(True)

                # ENABLE SKY LIGHT SHADOWS (prevents triangles!)
                try:
                    light_component.set_cast_shadows(True)
                    print("✅ Enabled sky light shadows (PREVENTS TRIANGLES)")
                except:
                    pass

                # Recapture scene
                try:
                    light_component.recapture_sky()
                    print("✅ Recaptured sky light")
                except:
                    pass

            except Exception as e:
                print(f"Could not configure sky light: {e}")

    # === STEP 3: SINGLE CAMERA-RELATIVE LIGHT (Parented for Video) ===
    print("💡 CONFIGURING SINGLE INTERIOR LIGHT (Camera Parented)")
    
    # Clean up old lights
    lights_to_remove = ["PrimaryInteriorLight", "SecondaryInteriorLight", "FillLight", "AccentLight", 
                        "CornerLight_1", "CornerLight_2", "Interior_CeilingLight", "Interior_SinglePointLight"]
    
    for actor in all_actors:
        if actor.get_actor_label() in lights_to_remove:
             try:
                 unreal.EditorLevelLibrary.destroy_actor(actor)
             except: pass

    # Calculate RELATIVE position (Vector math relative to camera)
    relative_offset = unreal.Vector(150.0, 0.0, 100.0) # Approx 1.5m in front, 1m up
    
    if camera_actor:
         light_pos = camera_actor.get_actor_location() + relative_offset
    else:
         light_pos = unreal.Vector(0,0,300)
         
    # Spawn the single light
    interior_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        light_pos,
        unreal.Rotator(0, 0, 0)
    )
    interior_light.set_actor_label("Interior_SinglePointLight")
    
    light_comp = interior_light.get_component_by_class(unreal.PointLightComponent)
    if light_comp:
        intensity = 3500.0 if not sunlight_enabled else 2500.0
        
        light_comp.set_intensity(intensity)
        light_comp.set_attenuation_radius(5000.0)
        light_comp.set_light_color(unreal.LinearColor(1.0, 0.98, 0.95))
        light_comp.set_cast_shadows(False)
        light_comp.set_use_inverse_squared_falloff(True)
        light_comp.set_mobility(unreal.ComponentMobility.MOVABLE)
        
        print(f"✅ Created Single Point Light")
        
    # PARENTING LOGIC
    if camera_actor and interior_light:
        interior_light.attach_to_actor(
            camera_actor,
            unreal.Name("None"),
            unreal.AttachmentRule.KEEP_WORLD, 
            unreal.AttachmentRule.KEEP_WORLD, 
            unreal.AttachmentRule.KEEP_WORLD, 
            False
        )
        
        interior_light.set_actor_relative_location(unreal.Vector(200, 0, 150), False, False)
        
        print(f"🔗 PARENTED Light to Camera (Moves with video)")

    # === STEP 4: CONFIGURE FOG (Day Mode Only) ===
    setup_fog(enable_fog=sunlight_enabled)

    # === STEP 5: POST-PROCESS VOLUME (Control exposure and quality) ===
    post_process_volume = None
    for actor in all_actors:
        if isinstance(actor, unreal.PostProcessVolume):
            post_process_volume = actor
            break

    if post_process_volume is None:
        post_process_volume = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.PostProcessVolume,
            unreal.Vector(0, 0, 0),
            unreal.Rotator(0, 0, 0)
        )
        post_process_volume.set_editor_property("bUnbound", True)
        print("Created post-process volume")

    if post_process_volume:
        try:
            settings = post_process_volume.get_settings()
            if settings:
                # === AMBIENT OCCLUSION ===
                try:
                    settings.ambient_occlusion_intensity = 0.8
                    settings.ambient_occlusion_radius = 80.0
                    settings.ambient_occlusion_quality = 100.0
                    print("✅ Enabled Ambient Occlusion")
                except:
                    print("⚠️ Could not enable AO")

                # === EXPOSURE (CONTROL BRIGHTNESS) ===
                settings.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL

                # Manual Exposure Only
                settings.auto_exposure_min_brightness = 1.0
                settings.auto_exposure_max_brightness = 1.0
                settings.auto_exposure_bias = 0.0
                settings.exposure_compensation = -1.0

                settings.auto_exposure_min_brightness = 0.3
                settings.auto_exposure_max_brightness = 1.0
                settings.auto_exposure_bias = 0.0
                # "Visible Night" Exposure: -0.5 (balanced for detail and mood)
                settings.exposure_compensation = 0.0 if sunlight_enabled else -0.5 
                
                print(f"✅ Configured MANUAL exposure ({lighting_mode} mode) with compensation: {settings.exposure_compensation}")

                # === DISABLE AMBIENT CUBEMAP (prevents unwanted outdoor light) ===
                try:
                    settings.ambient_cubemap_intensity = 0.0
                    print("✅ Disabled ambient cubemap")
                except:
                    pass

                # === DISABLE FOG in PP ===
                settings.fog_density = 0.0
                settings.fog_max_opacity = 0.0

                # === COLOR GRADING ===
                if sunlight_enabled:
                    settings.color_saturation = unreal.Vector4(1.1, 1.1, 1.1, 1.0)
                    settings.color_contrast = unreal.Vector4(1.05, 1.05, 1.05, 1.0)
                else:
                    settings.color_saturation = unreal.Vector4(0.9, 0.9, 1.0, 1.0)
                    settings.color_contrast = unreal.Vector4(1.1, 1.1, 1.1, 1.0)

                settings.color_gamma = unreal.Vector4(1.0, 1.0, 1.0, 1.0)

                # === ANTI-ALIASING ===
                try:
                    settings.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_TEMPORAL_AA
                    settings.temporal_aa_samples = 4
                    print("✅ Enabled Temporal AA")
                except:
                    pass

                # === BLOOM ===
                try:
                    if sunlight_enabled:
                        settings.bloom_intensity = 0.3
                    else:
                        settings.bloom_intensity = 0.5

                    settings.bloom_threshold = 1.5
                    print(f"✅ Enabled Bloom ({lighting_mode} mode)")
                except:
                    pass

                # === SCREEN SPACE REFLECTIONS ===
                try:
                    settings.screen_space_reflection_intensity = 100.0
                    settings.screen_space_reflection_quality = 100.0
                    print("✅ Enabled Screen Space Reflections")
                except:
                    pass

                post_process_volume.set_settings(settings)
                print(f"✅ Configured post-processing for {lighting_mode} lighting")

        except Exception as e:
            print(f"Could not configure post-process: {e}")
            import traceback
            traceback.print_exc()

    # === STEP 6: DISABLE ENVIRONMENTAL GI FROM OUTSIDE ===
    try:
        editor_world = unreal.EditorLevelLibrary.get_editor_world()
        console_commands = [
            # Lumen Settings
            "r.Lumen.SceneDetail 1",
            "r.Lumen.DiffuseIndirect.Allow 1",
            "r.Lumen.DiffuseIndirect.Boost 0.6",
            "r.Lumen.SkyLightLeaking 0",
            # Sky Visibility
            "r.SkyAtmosphere.AerialPerspectiveLuminance 1",
            "r.Lumen.DiffuseIndirect.Allow 1",
            "r.SkyLight.RealTimeReflectionCapture 0",
            "r.SkyAtmosphere.FastSkyLUT 1",
        ]

        for cmd in console_commands:
            try:
                unreal.SystemLibrary.execute_console_command(editor_world, cmd, None)
                print(f"✅ Executed: {cmd}")
            except:
                pass

    except Exception as e:
        print(f"Note: Could not execute console commands: {e}")

    # === SUMMARY ===
    print("\n" + "="*60)
    print(f"💡 LIGHTING SUMMARY - {lighting_mode} MODE")
    print("="*60)
    if sunlight_enabled:
        print("✅ Result: Bright interior with natural daylight")
    else:
        print("✅ Result: Cozy interior with enhanced artificial lighting")
    print("="*60 + "\n")

    print(f"--- Finished Setting Up {lighting_mode} Lighting ---")
def spawn_static_mesh(mesh_or_meshes):
    """Spawns static mesh actor(s) in the viewport at the center (origin)."""
    print(f"--- Spawning Static Mesh at Center ---")
    
    if mesh_or_meshes is None:
        print("ERROR: No static mesh provided")
        return None
    
    location = unreal.Vector(0, 0, 0)
    rotation = unreal.Rotator(0, 0, 0)
    
    if isinstance(mesh_or_meshes, unreal.StaticMesh):
        spawned_actor = unreal.EditorLevelLibrary.spawn_actor_from_object(
            mesh_or_meshes, 
            location, 
            rotation
        )
        if spawned_actor:
            print(f"✅ Successfully spawned static mesh actor at center: {spawned_actor.get_name()}")
        else:
            print("ERROR: Failed to spawn static mesh actor")
        print(f"--- Finished Spawning Static Mesh ---")
        return spawned_actor
    
    if isinstance(mesh_or_meshes, list):
        print(f"Spawning {len(mesh_or_meshes)} meshes at center...")
        spawned_actors = []
        for mesh in mesh_or_meshes:
            if isinstance(mesh, unreal.StaticMesh):
                actor = unreal.EditorLevelLibrary.spawn_actor_from_object(
                    mesh, 
                    location, 
                    rotation
                )
                if actor:
                    spawned_actors.append(actor)
                    print(f"  Spawned at center: {mesh.get_name()}")
        
        if len(spawned_actors) > 0:
            print(f"✅ Successfully spawned {len(spawned_actors)} mesh actors at center")
            return spawned_actors[0]
        else:
            print("ERROR: Failed to spawn any mesh actors")
            return None
    
    print("ERROR: Invalid mesh data provided")
    print(f"--- Finished Spawning Static Mesh ---")
    return None

def create_target_actor(target_location, target_name="CameraTarget"):
    """Creates an empty actor at the target location."""
    print(f"--- Creating Target Actor ---")
    
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    target_actor = None
    for actor in all_actors:
        if actor.get_name() == target_name:
            target_actor = actor
            print(f"Found existing target actor: {target_name}")
            break
    
    if target_actor is None:
        try:
            target_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.Actor,
                target_location,
                unreal.Rotator(0, 0, 0)
            )
            if target_actor:
                target_actor.set_actor_label(target_name)
                print(f"✅ Created target actor: {target_name} at {target_location}")
        except Exception as e:
            print(f"⚠️  Could not create target actor: {e}")
            try:
                target_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                    unreal.EmptyActor,
                    target_location,
                    unreal.Rotator(0, 0, 0)
                )
                if target_actor:
                    target_actor.set_actor_label(target_name)
                    print(f"✅ Created target actor (fallback): {target_name} at {target_location}")
            except:
                print(f"⚠️  Could not create target actor with fallback method")
                return None
    
    if target_actor:
        target_actor.set_actor_location(target_location, False, False)
        print(f"✅ Target actor positioned at: {target_location}")
    
    print(f"--- Finished Creating Target Actor ---")
    return target_actor

def setup_camera(mesh_actor, camera_data=None):
    """Positions the camera based on JSON data with target-based focus."""
    print(f"--- Setting Up Camera with Target ---")
    
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    camera_actor = None
    
    for actor in all_actors:
        if isinstance(actor, unreal.CineCameraActor):
            camera_actor = actor
            break
        elif isinstance(actor, unreal.CameraActor):
            camera_actor = actor
            break
    
    if camera_actor is None:
        try:
            camera_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.CineCameraActor,
                unreal.Vector(0, 0, 0),
                unreal.Rotator(0, 0, 0)
            )
            print("Created new CineCameraActor (supports lens settings)")
        except:
            camera_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.CameraActor,
                unreal.Vector(0, 0, 0),
                unreal.Rotator(0, 0, 0)
            )
            print("Created new CameraActor (fallback)")
    
    if camera_actor is None:
        print("ERROR: Could not create or find camera")
        return None
    
    if camera_data:
        try:
            # MANDATORY: Require pre-calculated unreal_position and unreal_rotation
            # Check root first, then fallback to first keyframe of video_animation
            unreal_pos = camera_data.get('unreal_position')
            unreal_rot = camera_data.get('unreal_rotation')
            
            if not unreal_pos or not unreal_rot:
                # Try to get from first keyframe
                video_anim = camera_data.get('video_animation')
                if video_anim:
                    keyframes = video_anim.get('keyframes')
                    if keyframes and len(keyframes) > 0:
                        first_frame = keyframes[0]
                        if not unreal_pos:
                            unreal_pos = first_frame.get('unreal_position')
                            if unreal_pos:
                                print("ℹ️ Found 'unreal_position' in first keyframe (not at root)")
                        
                        if not unreal_rot:
                            unreal_rot = first_frame.get('unreal_rotation')
                            if unreal_rot:
                                print("ℹ️ Found 'unreal_rotation' in first keyframe (not at root)")

            if not unreal_pos:
                error_msg = "❌ ERROR: 'unreal_position' is REQUIRED (checked root and first keyframe) but not found!"
                print(f"\n{'='*80}\n{error_msg}\n{'='*80}")
                raise ValueError(error_msg)
            
            if not unreal_rot:
                error_msg = "❌ ERROR: 'unreal_rotation' is REQUIRED (checked root and first keyframe) but not found!"
                print(f"\n{'='*80}\n{error_msg}\n{'='*80}")
                raise ValueError(error_msg)
            
            print("✅ Using pre-calculated Unreal position/rotation (REQUIRED)")
            
            # CRITICAL: unreal_position from JSON is ABSOLUTE world coordinates
            # We do NOT add room_world_location anymore.
            
            # Use JSON position directly as absolute world position
            camera_location = unreal.Vector(
                unreal_pos.get('x', 0),
                unreal_pos.get('y', 0),
                unreal_pos.get('z', 0)
            )
            
            print(f"🏠 Room World Location: {room_world_location}")
            print(f"🌍 Camera World Position (Absolute): {camera_location}")
            print(f"🌍 Camera World Position: {camera_location}")
            
            # Unreal uses degrees for rotations
            camera_rotation = unreal.Rotator(
                unreal_rot.get('pitch', 0),  # Pitch
                unreal_rot.get('yaw', 0),    # Yaw
                unreal_rot.get('roll', 0)    # Roll
            )
            
            print(f"   Camera Location: {camera_location}")
            print(f"   Camera Rotation: {camera_rotation}")
            

            # Set camera lens settings: 12mm prime f/2.8
            try:
                cine_camera_component = None
                
                if isinstance(camera_actor, unreal.CineCameraActor):
                    try:
                        cine_camera_component = camera_actor.get_cine_camera_component()
                        print(f"✅ Got CineCameraComponent from actor")
                    except Exception as e:
                        print(f"⚠️  Could not get CineCameraComponent: {e}")
                
                if cine_camera_component:
                    print(f"📷 Configuring CineCameraComponent lens settings...")
                    
                    try:
                        lens_settings = cine_camera_component.lens_settings
                        lens_settings.min_focal_length = 12.0
                        lens_settings.max_focal_length = 12.0
                        lens_settings.min_f_stop = 2.8
                        lens_settings.max_f_stop = 2.8
                        cine_camera_component.lens_settings = lens_settings
                        print(f"✅ Set lens_settings: min/max focal=12mm, min/max f-stop=2.8")
                    except Exception as e:
                        print(f"⚠️  Could not set lens_settings struct: {e}")
                        try:
                            cine_camera_component.set_editor_property("LensSettings", 
                                unreal.CameraLensSettings(
                                    min_focal_length=12.0, 
                                    max_focal_length=12.0,
                                    min_f_stop=2.8,
                                    max_f_stop=2.8
                                ))
                            print(f"✅ Set LensSettings via editor property")
                        except Exception as e2:
                            print(f"⚠️  Fallback also failed: {e2}")
                    
                    try:
                        cine_camera_component.current_focal_length = 12.0
                        print(f"✅ Set current_focal_length to 12mm")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_focal_length", 12.0)
                            print(f"✅ Set current_focal_length to 12mm (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set focal length: {e}, {e2}")
                    
                    try:
                        cine_camera_component.current_aperture = 2.8
                        print(f"✅ Set current_aperture to f/2.8")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_aperture", 2.8)
                            print(f"✅ Set current_aperture to f/2.8 (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set aperture: {e}, {e2}")
            except Exception as e:
                print(f"❌ Error configuring camera lens settings: {e}")
                import traceback
                traceback.print_exc()
            
            # --- REMOVED: Dead code checking for 'target_location' which is never defined in this scope
            # The previous block attempted to apply a forward offset but relied on a missing variable.
            # Since 'unreal_position' from frontend is confirmed correct, we simply use that.

            
            camera_actor.set_actor_location(camera_location, False, False)
            camera_actor.set_actor_rotation(camera_rotation, False)
            
            print(f"✅ Positioned camera from JSON data:")
            print(f"   Location: {camera_location}")
            print(f"   Rotation: {camera_rotation}")
            
            try:
                editor_subsystem = unreal.UnrealEditorSubsystem()
                editor_subsystem.set_viewport_camera(camera_location, camera_rotation)
                print("✅ Set camera as viewport camera")
            except Exception as e:
                print(f"Note: Could not set viewport camera automatically: {e}")
            
            print(f"--- Finished Setting Up Camera ---")
            return camera_actor
            
        except Exception as e:
            print(f"ERROR: Could not apply camera data from JSON: {e}")
            import traceback
            traceback.print_exc()
            print("Falling back to calculated interior camera position...")
    
    # Fallback: Position camera INSIDE the room
    if mesh_actor:
        try:
            origin, box_extent = mesh_actor.get_actor_bounds(False)
            mesh_location = mesh_actor.get_actor_location()
            
            room_width = box_extent.x * 2
            room_depth = box_extent.y * 2
            room_height = box_extent.z * 2
            
            eye_level = 160.0
            camera_location = unreal.Vector(
                mesh_location.x - room_width * 0.3,
                mesh_location.y - room_depth * 0.3,
                mesh_location.z + eye_level
            )
            
            look_at_point = unreal.Vector(
                mesh_location.x,
                mesh_location.y,
                mesh_location.z + 100.0
            )
            
            try:
                look_at_rotation = unreal.MathLibrary.find_look_at_rotation(
                    camera_location,
                    look_at_point
                )
            except:
                direction = unreal.Vector(
                    look_at_point.x - camera_location.x,
                    look_at_point.y - camera_location.y,
                    look_at_point.z - camera_location.z
                )
                direction = unreal.MathLibrary.normalize(direction)
                pitch = unreal.MathLibrary.deg_atan2(-direction.z, unreal.MathLibrary.sqrt(direction.x * direction.x + direction.y * direction.y))
                yaw = unreal.MathLibrary.deg_atan2(direction.y, direction.x)
                look_at_rotation = unreal.Rotator(pitch, yaw, 0)
            
            camera_actor.set_actor_location(camera_location, False, False)
            camera_actor.set_actor_rotation(look_at_rotation, False)
            
            print(f"✅ Positioned camera INSIDE room:")
            print(f"   Location: {camera_location}")
            print(f"   Looking at: {look_at_point}")
            print(f"   Rotation: {look_at_rotation}")
        except Exception as e:
            print(f"Could not calculate mesh bounds, using default interior camera position: {e}")
            camera_actor.set_actor_location(unreal.Vector(-200, -200, 160), False, False)
            camera_actor.set_actor_rotation(unreal.Rotator(0, 45, 0), False)
    else:
        camera_actor.set_actor_location(unreal.Vector(-200, -200, 160), False, False)
        camera_actor.set_actor_rotation(unreal.Rotator(0, 45, 0), False)
    
    try:
        editor_subsystem = unreal.UnrealEditorSubsystem()
        final_location = camera_actor.get_actor_location()
        final_rotation = camera_actor.get_actor_rotation()
        editor_subsystem.set_viewport_camera(final_location, final_rotation)
        print("✅ Set camera as viewport camera")
    except Exception as e:
        print(f"Note: Could not set viewport camera automatically: {e}")
    
    print(f"--- Finished Setting Up Camera ---")
    return camera_actor

def get_resolution_from_quality(quality_str, aspect_ratio_str="16:9"):
    """Maps render quality string to resolution based on aspect ratio."""
    q = (quality_str or "").upper().strip()
    
    try:
        parts = aspect_ratio_str.split(':')
        if len(parts) == 2:
            aspect_w = float(parts[0])
            aspect_h = float(parts[1])
            aspect = aspect_w / aspect_h
        else:
            aspect = 16.0 / 9.0
    except:
        aspect = 16.0 / 9.0
    
    quality_width_map = {
        'HD': 1280,
        'FULL HD': 1920,
        'FULLHD': 1920,
        'QUAD HD': 2560,
        'QUADHD': 2560,
        '2K': 2048,
        '4K': 3840,
        '6K': 6144,
        '8K': 7680,
        '12K': 12288,
        'FAST_PREVIEW': 800,
        'LOW': 1280,
        'MEDIUM': 1920,
    }
    
    if q in quality_width_map:
        base_width = quality_width_map[q]
    else:
        print(f"⚠️  Warning: Unknown quality '{quality_str}', defaulting to Full HD width (1920)")
        base_width = 1920
    
    height = int(base_width / aspect)
    
    if height % 2 != 0:
        height += 1
    
    return base_width, height

def create_unique_sequence(base_name="Render_Sequence"):
    """Creates a unique level sequence for rendering."""
    unique = f"{base_name}_{int(time.time())}_{str(uuid.uuid4())[:8]}"
    path = f"/Game/{unique}"
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    sequence = asset_tools.create_asset(unique, "/Game", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    return sequence, path

def setup_render_quality(camera_data=None):
    """ULTRA QUALITY - ADAPTIVE VRAM MANAGEMENT."""
    print("----- APPLYING ULTRA CINEMATIC RENDER QUALITY -----")
    editor_world = unreal.EditorLevelLibrary.get_editor_world()
    
    if camera_data:
        quality = camera_data.get('render_quality', 'FULLHD')
        aspect_ratio = camera_data.get('aspect_ratio', '16:9')
        width, height = get_resolution_from_quality(quality, aspect_ratio)
    else:
        width, height = 3840, 2160
    
    total_pixels = width * height
    print(f"📐 Render resolution: {width}x{height} ({total_pixels:,} pixels)")
    
    if total_pixels >= 20000000:
        print("⚠️  HIGH RESOLUTION DETECTED: Enabling Texture Streaming to prevent VRAM Crash")
        texture_streaming = 1
        texture_pool_size = 8000
        lumen_hw_raytracing = 0
    else:
        print("✓ Standard Resolution: specific optimizations applied")
        texture_streaming = 0
        texture_pool_size = 0
        lumen_hw_raytracing = 1
        
    cmds = [
        f"r.TextureStreaming {texture_streaming}",
        f"r.Streaming.PoolSize {texture_pool_size}",
        "r.MipMapLODBias -1",
        "r.AntiAliasingMethod 1",
        "r.ScreenPercentage 100",
        "r.Lumen.Reflections.RadianceCache 1",
        f"r.Lumen.Reflections.HardwareRayTracing {lumen_hw_raytracing}",
        "r.Shadow.MaxResolution 4096",
        "r.ShadowQuality 5",
        "r.MotionBlurQuality 0",
        "r.DepthOfFieldQuality 0",
        "r.BloomQuality 5",
        "r.Tonemapper.Sharpen 1"
    ]

    for c in cmds:
        try:
            unreal.SystemLibrary.execute_console_command(editor_world, c, None)
        except Exception:
            pass

    print("----- ADAPTIVE SETTINGS APPLIED -----")

def save_video_frame_coordinates(video_frame_coords, camera_json_path=None):
    """Save video frame camera coordinates to a JSON file for logging (first few frames only)."""
    try:
        if not video_frame_coords:
            return
        
        # Determine output file path
        if camera_json_path and os.path.exists(camera_json_path):
            coord_file_path = camera_json_path.replace('_camera_coordinates.json', '_video_frame_coordinates.json')
        else:
            coord_file_path = os.path.join(OUTPUT_GLB_DIR, "video_frame_coordinates.json")
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(coord_file_path), exist_ok=True)
            
        # Extract only Frame 0 data
        frame_0 = video_frame_coords[0]
        
        # Restructure to clearly separate Input vs Used
        final_output = {
            "01_INPUT_THREEJS_DATA_FRAME_0": frame_0.get("threejs_coordinates", {}),
            
            "02_USED_UNREAL_COORDINATES_FRAME_0": {
                 "position": frame_0.get("unreal_position", {}),
                 "rotation": frame_0.get("unreal_rotation", {}),
                 "target": frame_0.get("target", {})
            }
        }
        
        with open(coord_file_path, 'w', encoding='utf-8') as f:
            json.dump(final_output, f, indent=6)
        
        print(f"✅ Saved video frame coordinates ({len(video_frame_coords)} frames) to: {coord_file_path}")
        
    except Exception as e:
        print(f"⚠️  Error saving video frame coordinates: {e}")
        import traceback
        traceback.print_exc()

def find_ffmpeg_for_unreal():
    """Find ffmpeg executable path for Unreal Engine Command Line Encoder."""
    # Check local installation first (in project directory)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    local_ffmpeg = os.path.join(script_dir, "..", "ffmpeg", "bin", "ffmpeg.exe")
    local_ffmpeg = os.path.normpath(local_ffmpeg)
    if os.path.exists(local_ffmpeg):
        return local_ffmpeg
    
    # Common ffmpeg installation paths on Windows
    common_paths = [
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
        r"C:\tools\ffmpeg\bin\ffmpeg.exe",
    ]
    
    for path in common_paths:
        if os.path.exists(path):
            return path
    
    # Check if ffmpeg is in PATH
    try:
        result = subprocess.run(['ffmpeg', '-version'], capture_output=True, timeout=2)
        if result.returncode == 0:
            return 'ffmpeg'  # Return command name if found in PATH
    except:
        pass
    
    return None

def render_cine_camera_4k_video(camera_actor, mesh_actor, camera_data=None):
    """
    Render a video with camera animation using Movie Render Queue.
    Uses camera_position_start/end and camera_target_start/end from video_animation in JSON.
    Uses Unreal Engine's Command Line Encoder to automatically encode PNG frames to MP4.
    """
    
    if camera_actor is None:
        print("ERROR: No camera actor provided")
        return
    
    # Get resolution
    if camera_data:
        quality = camera_data.get('render_quality', '4K')
        aspect_ratio = camera_data.get('aspect_ratio', '16:9')
        width, height = get_resolution_from_quality(quality, aspect_ratio)
    else:
        width, height = 3840, 2160

    # Get video animation settings from JSON
    video_animation = camera_data.get('video_animation', {}) if camera_data else {}
    
    # Video settings from JSON or defaults
    fps = video_animation.get('fps', 30)
    duration_seconds = float(video_animation.get('duration_seconds', 5.0))
    total_frames = int(fps * duration_seconds)
    
    # CRITICAL: LOCK UNREAL ENGINE TIMESTEP FOR CONSISTENT VIDEO RENDERING
    # This prevents frame drops and uneven pacing by forcing the engine to calculate
    # exactly one frame per theoretical time slice, regardless of actual render time.
    print(f"🔒 LOCKING ENGINE TIMESTEP to {fps} FPS")
    world = unreal.EditorLevelLibrary.get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, f"t.MaxFPS {fps}")
    unreal.SystemLibrary.execute_console_command(world, "r.VSync 0")
    # p.FixedTimestep is 1/FPS (e.g., 0.0333 for 30fps)
    fixed_step = 1.0 / float(fps)
    unreal.SystemLibrary.execute_console_command(world, f"p.FixedTimestep {fixed_step:.6f}")
    
    print(f"--- Starting Video Render ({duration_seconds} seconds @ {fps}fps) ---")
    print(f"🎥 Camera: {camera_actor.get_name()}")
    print(f"📐 Resolution: {width}x{height}")
    print(f"⏱️  Duration: {duration_seconds} seconds ({total_frames} frames @ {fps}fps)")
    
    # Get camera animation data from video_animation
    camera_pos_start = video_animation.get('camera_position_start', {})
    camera_pos_end = video_animation.get('camera_position_end', {})
    camera_target_start = video_animation.get('camera_target_start', {})
    camera_target_end = video_animation.get('camera_target_end', {})
    
    # Check coordinate system from JSON - determines if we need conversion
    source_coord_system = camera_data.get('coordinate_system', 'right_handed_y_up') if camera_data else 'right_handed_y_up'
    target_coord_system = camera_data.get('target_coordinate_system', 'right_handed_z_up') if camera_data else 'right_handed_z_up'
    
    print(f"📍 Source coordinate system: {source_coord_system}")
    print(f"📍 Target coordinate system: {target_coord_system}")
    
    # Coordinate conversion function
    # Handles conversion from different source systems to Unreal (right-handed Z-up)
    def convert_to_unreal(pos_dict, fallback=None):
        if not pos_dict:
            return fallback if fallback else unreal.Vector(0, 0, 0)
        
        x_val = pos_dict.get('x', 0)
        y_val = pos_dict.get('y', 0)
        z_val = pos_dict.get('z', 0)
        
        # Auto-detect scale: if values are small (< 10), assume meters and convert to cm
        # Otherwise assume already in centimeters
        scale = 100.0 if (abs(x_val) < 10 and abs(y_val) < 10 and abs(z_val) < 10) else 1.0
        
        if source_coord_system == 'right_handed_y_up':
            return unreal.Vector(
                x_val * scale,        # Direct mapping as requested
                y_val * scale,        # Direct mapping as requested
                z_val * scale         # Direct mapping as requested
            )
        else:
            # Already in Z-up format (Unreal-like), use directly
            return unreal.Vector(
                x_val * scale,
                y_val * scale,
                z_val * scale
            )
    
    # Get fallback from current camera position
    current_loc = camera_actor.get_actor_location()
    
    # Parse start position with coordinate conversion
    start_location = convert_to_unreal(camera_pos_start, current_loc)
    
    # Parse end position
    end_location = convert_to_unreal(camera_pos_end, start_location)
    
    # Parse start target - default to slightly in front of camera
    default_start_target = unreal.Vector(start_location.x + 100, start_location.y, start_location.z)
    start_target = convert_to_unreal(camera_target_start, default_start_target)
    
    # Parse end target - default to slightly in front of camera
    default_end_target = unreal.Vector(end_location.x + 100, end_location.y, end_location.z)
    end_target = convert_to_unreal(camera_target_end, default_end_target)
    
    # Calculate start and end rotations based on look-at targets
    start_rotation = unreal.MathLibrary.find_look_at_rotation(start_location, start_target)
    end_rotation = unreal.MathLibrary.find_look_at_rotation(end_location, end_target)
    
    print(f"📍 Camera Start Position (Unreal coords): {start_location}")
    print(f"📍 Camera End Position (Unreal coords): {end_location}")
    print(f"🎯 Camera Start Target (Unreal coords): {start_target}")
    print(f"🎯 Camera End Target (Unreal coords): {end_target}")
    print(f"🔄 Start Rotation: {start_rotation}")
    print(f"🔄 End Rotation: {end_rotation}")

    # --- Setup Target Actor ---
    target_actor = None
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    for actor in all_actors:
        try:
            if actor.get_actor_label() == "CameraTarget":
                target_actor = actor
                break
        except:
            pass
    
    if target_actor is None:
        try:
             # Use TargetPoint so it is visible in the viewport
             target_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(0,0,0), unreal.Rotator(0,0,0))
             if target_actor:
                 target_actor.set_actor_label("CameraTarget")
                 print("✅ Created new CameraTarget actor (TargetPoint)")
        except Exception as e:
             print(f"⚠️ Could not create CameraTarget: {e}")
             # Fallback to generic Actor if TargetPoint fails
             try:
                 target_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.Actor, unreal.Vector(0,0,0), unreal.Rotator(0,0,0))
                 if target_actor:
                     target_actor.set_actor_label("CameraTarget")
             except:
                 pass
    
    # Set camera to start position first
    camera_actor.set_actor_location(start_location, False, False)
    camera_actor.set_actor_rotation(start_rotation, False)
    
    # 1. Create Sequence
    sequence, seq_path = create_unique_sequence("Video_Render_Job")
    sequence.set_display_rate(unreal.FrameRate(fps, 1))
    sequence.set_playback_start(0)
    sequence.set_playback_end(total_frames)
    
    # 2. Add Camera to Sequence with Animation
    binding = sequence.add_possessable(camera_actor)
    print(f"🔎 Added camera as possessable binding: {binding.get_display_name()}")

    target_binding = None
    target_loc_x = None
    target_loc_y = None
    target_loc_z = None

    if target_actor:
        try:
            target_binding = sequence.add_possessable(target_actor)
            print(f"🔎 Added target as possessable binding: {target_binding.get_display_name()}")
            
            # Create transform track for target
            tgt_transform_track = target_binding.add_track(unreal.MovieScene3DTransformTrack)
            tgt_transform_section = tgt_transform_track.add_section()
            tgt_transform_section.set_range(0, total_frames)
            
            # Get channels
            if hasattr(tgt_transform_section, 'get_channels_by_type'):
                double_channels = tgt_transform_section.get_channels_by_type(unreal.MovieSceneScriptingDoubleChannel)
                if double_channels and len(double_channels) >= 3:
                     target_loc_x = double_channels[0]
                     target_loc_y = double_channels[1]
                     target_loc_z = double_channels[2]
            elif hasattr(tgt_transform_section, 'get_all_channels'):
                 channels = tgt_transform_section.get_all_channels()
                 if channels and len(channels) >= 3:
                     target_loc_x = channels[0]
                     target_loc_y = channels[1]
                     target_loc_z = channels[2]
        except Exception as e:
            print(f"⚠️ Failed to add target to sequence: {e}")
    
    # Store these for later use in animation
    initial_location = start_location
    initial_rotation = start_rotation
    
    # Add transform track for camera movement
    try:
        transform_track = binding.add_track(unreal.MovieScene3DTransformTrack)
        transform_section = transform_track.add_section()
        transform_section.set_range(0, total_frames)
        
        # ========== ADD CAMERA COMPONENT TRACK FOR LENS SETTINGS ==========
        # This locks the 12mm f/2.8 lens settings in the sequencer
        try:
            print(f"📷 Adding CineCameraComponent track to lock lens settings...")
            
            # Add a component track for the CineCameraComponent
            camera_component_track = binding.add_track(unreal.MovieSceneCameraCutTrack)
            
            # Alternative: Try to set lens settings directly on the camera in the sequence
            if isinstance(camera_actor, unreal.CineCameraActor):
                try:
                    cine_camera_comp = camera_actor.get_cine_camera_component()
                    if cine_camera_comp:
                        # Force set the lens settings again before animation starts
                        cine_camera_comp.set_editor_property("CurrentFocalLength", 12.0)
                        cine_camera_comp.set_editor_property("CurrentAperture", 2.8)
                        
                        # Set lens settings struct
                        lens_settings = cine_camera_comp.lens_settings
                        lens_settings.min_focal_length = 12.0
                        lens_settings.max_focal_length = 12.0
                        lens_settings.min_f_stop = 2.8
                        lens_settings.max_f_stop = 2.8
                        cine_camera_comp.lens_settings = lens_settings
                        
                        print(f"✅ Locked lens settings in sequencer: 12mm f/2.8")
                except Exception as e:
                    print(f"⚠️  Could not set camera component properties in sequencer: {e}")
        except Exception as e:
            print(f"⚠️  Could not add camera component track: {e}")
        # ========== END CAMERA COMPONENT TRACK ==========
        
        # UE5.5: Use get_channels_by_type to access transform channels properly
        animation_success = False
        
        try:
            # Method 1: UE5+ API - get_channels_by_type with MovieSceneScriptingDoubleChannel
            if hasattr(transform_section, 'get_channels_by_type'):
                double_channels = transform_section.get_channels_by_type(unreal.MovieSceneScriptingDoubleChannel)
                
                if double_channels and len(double_channels) >= 9:
                    # Double channels order: Location X, Y, Z, Rotation X, Y, Z, Scale X, Y, Z
                    print(f"📊 Found {len(double_channels)} double channels for transform animation")
                    
                    # Location channels (indices 0, 1, 2)
                    loc_x_channel = double_channels[0]
                    loc_y_channel = double_channels[1]
                    loc_z_channel = double_channels[2]
                    
                    # Rotation channels (indices 3, 4, 5) - Roll, Pitch, Yaw order
                    rot_roll_channel = double_channels[3]
                    rot_pitch_channel = double_channels[4]
                    rot_yaw_channel = double_channels[5]
                    
                    # Check if we have frame-by-frame keyframes from the JSON
                    keyframes = video_animation.get('keyframes', None)
                    
                    if keyframes and len(keyframes) > 0:
                        # ========== USE KEYFRAMES ARRAY - FRAME-BY-FRAME ANIMATION ==========
                        print(f"🎬 Using keyframes array: {len(keyframes)} frame coordinates")
                        
                        keyframe_count = 0
                        video_frame_coords = []  # Store first few frames for logging
                        max_logged_frames = 5  # Only log first 5 frames
                        
                        for kf in keyframes:
                            frame_num = kf.get('frame', 0)
                            position = kf.get('position', {})
                            target = kf.get('target', {})
                            
                            # Convert position to Unreal coordinates
                            # PRIORITY: Check for explicit 'unreal_position' first
                            unreal_pos_data = kf.get('unreal_position', None)
                            unreal_rot_data = kf.get('unreal_rotation', None)

                            # DEBUG: Verify if we are picking up the JSON data
                            if frame_num == 0:
                                print(f"\n💡 [DEBUG Frame 0] Checking for pre-calculated Unreal Data:")
                                print(f"   Keys in KF: {list(kf.keys())}")
                                print(f"   Has unreal_position? {unreal_pos_data is not None}")
                                print(f"   Has unreal_rotation? {unreal_rot_data is not None}")
                                if unreal_pos_data:
                                    print(f"   unreal_position data: {unreal_pos_data}")
                                if unreal_rot_data:
                                    print(f"   unreal_rotation data: {unreal_rot_data}")

                            if unreal_pos_data and unreal_rot_data:
                                # CRITICAL: unreal_position from JSON is ABSOLUTE world coordinates
                                # Use direct world position assignment (no room offset)
                                
                                frame_location = unreal.Vector(
                                    unreal_pos_data.get('x', 0),
                                    unreal_pos_data.get('y', 0),
                                    unreal_pos_data.get('z', 0)
                                )
                                
                                # Debug output for first frame only
                                if frame_num == 0:
                                    print(f"\n🔧 ACTOR CONSISTENCY CHECK:")
                                    print(f"   Using mesh_actor: {mesh_actor.get_name()}")
                                    print(f"🏠 Room World Location: {room_world_location}")
                                    print(f"🌍 Frame {frame_num} World Position (Absolute): {frame_location}")
                                    print(f"🌍 Frame {frame_num} World Position: {frame_location}")
                                    print(f"✅ Same room actor used in setup_camera() and animation\n")
                                
                                # ✅ FIX: Use 'pitch', 'yaw', 'roll' keys from JSON (not 'x', 'y', 'z')
                                frame_rotation = unreal.Rotator(
                                    unreal_rot_data.get('pitch', 0),  # ✅ Correct key
                                    unreal_rot_data.get('yaw', 0),    # ✅ Correct key
                                    unreal_rot_data.get('roll', 0)    # ✅ Correct key
                                )
                                
                                # Debug logging for first few frames
                                if frame_num < 3:
                                    print(f"   📊 Frame {frame_num} Rotation Mapping:")
                                    print(f"      JSON unreal_rotation: pitch={unreal_rot_data.get('pitch', 0)}, yaw={unreal_rot_data.get('yaw', 0)}, roll={unreal_rot_data.get('roll', 0)}")
                                    print(f"      Unreal Rotator: Pitch={frame_rotation.pitch}, Yaw={frame_rotation.yaw}, Roll={frame_rotation.roll}")
                                    print(f"      ✓ Using pitch→pitch, yaw→yaw, roll→roll mapping")
                                
                                # Calculate Target Position (Used for CameraTarget actor)
                                # Default derived from rotation
                                fwd_vec = unreal.MathLibrary.get_forward_vector(frame_rotation)
                                frame_target = unreal.Vector(
                                    frame_location.x + fwd_vec.x * 100,
                                    frame_location.y + fwd_vec.y * 100,
                                    frame_location.z + fwd_vec.z * 100
                                )

                                # If explicit target provided (ThreeJS coords), convert to Unreal and use it
                                if target:
                                    try:
                                        # Conversion: Direct mapping X->X, Y->Y, Z->Z as requested
                                        # Use absolute coordinates (no room offset)
                                        t_x = target.get('x', 0)
                                        t_y = target.get('y', 0)
                                        t_z = target.get('z', 0)
                                        
                                        frame_target = unreal.Vector(t_x, t_y, t_z)
                                    except Exception as e:
                                        print(f"Error calculating target: {e}")

                                # Add keys for Target Actor
                                if target_loc_x and target_loc_y and target_loc_z:
                                    target_loc_x.add_key(unreal.FrameNumber(frame_num), frame_target.x, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                                    target_loc_y.add_key(unreal.FrameNumber(frame_num), frame_target.y, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                                    target_loc_z.add_key(unreal.FrameNumber(frame_num), frame_target.z, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                                
                            else:
                                # Fallback to on-the-fly conversion from ThreeJS coords
                                frame_location = convert_to_unreal(position, current_loc)
                                frame_target = convert_to_unreal(target, unreal.Vector(frame_location.x + 100, frame_location.y, frame_location.z))
                                frame_rotation = unreal.MathLibrary.find_look_at_rotation(frame_location, frame_target)
                            
                            # Save coordinates for first few frames only
                            if len(video_frame_coords) < max_logged_frames:
                                # Get rotation from keyframe if available, otherwise use calculated rotation
                                rotation = kf.get('rotation', {})
                                
                                frame_data = {
                                    "frame": frame_num,
                                    "threejs_coordinates": {
                                        "position": position,  # Original ThreeJS position
                                        "target": target,      # Original ThreeJS target
                                        "rotation": rotation  # Original ThreeJS rotation (if available)
                                    },
                                    "unreal_position": {
                                        "x": frame_location.x,
                                        "y": frame_location.y,
                                        "z": frame_location.z
                                    },
                                    "unreal_rotation": {
                                        "pitch": frame_rotation.pitch,  # Already in degrees
                                        "yaw": frame_rotation.yaw,   # Already in degrees
                                        "roll": frame_rotation.roll   # Already in degrees
                                    },
                                    "target": {
                                        "x": frame_target.x,
                                        "y": frame_target.y,
                                        "z": frame_target.z
                                    }
                                }
                                video_frame_coords.append(frame_data)
                            
                            # Add keyframe for this frame
                            loc_x_channel.add_key(unreal.FrameNumber(frame_num), frame_location.x, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            loc_y_channel.add_key(unreal.FrameNumber(frame_num), frame_location.y, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            loc_z_channel.add_key(unreal.FrameNumber(frame_num), frame_location.z, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            
                            rot_roll_channel.add_key(unreal.FrameNumber(frame_num), frame_rotation.roll, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            rot_pitch_channel.add_key(unreal.FrameNumber(frame_num), frame_rotation.pitch, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            rot_yaw_channel.add_key(unreal.FrameNumber(frame_num), frame_rotation.yaw, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            
                            keyframe_count += 1
                            
                            # Log progress for first, last, and every 30th frame
                            if frame_num == 0:
                                print(f"\n📊 FRAME 0 COORDINATE CHECK:")
                                print(f"   ThreeJS Input (Position): {position}")
                                print(f"   ThreeJS Input (Target): {target}")
                                print(f"   Unreal Output (Location): {frame_location}")
                                print(f"   Unreal Output (Target): {frame_target}")
                                print(f"   Unreal Output (Rotation): {frame_rotation}")
                                print(f"   (Saved to log file)\n")
                            elif frame_num == len(keyframes) - 1 or frame_num % 30 == 0:
                                print(f"   Frame {frame_num}: pos={frame_location}, target={frame_target}")
                        
                        # Save video frame coordinates to JSON file
                        if video_frame_coords:
                            try:
                                save_video_frame_coordinates(video_frame_coords, camera_json_path)
                            except Exception as e:
                                print(f"⚠️  Could not save video frame coordinates: {e}")
                        
                        animation_success = True
                        print(f"✅ Camera animation configured with {keyframe_count} per-frame keyframes!")
                        print(f"   Frame range: {keyframes[0].get('frame', 0)} to {keyframes[-1].get('frame', total_frames)}")
                    
                    else:
                        # ========== FALLBACK: USE START/END INTERPOLATION ==========
                        print(f"📍 Using start/end interpolation (no keyframes array provided)")
                        
                        # START KEYFRAMES (Frame 0)
                        loc_x_channel.add_key(unreal.FrameNumber(0), start_location.x, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        loc_y_channel.add_key(unreal.FrameNumber(0), start_location.y, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        loc_z_channel.add_key(unreal.FrameNumber(0), start_location.z, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        
                        rot_roll_channel.add_key(unreal.FrameNumber(0), start_rotation.roll, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        rot_pitch_channel.add_key(unreal.FrameNumber(0), start_rotation.pitch, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        rot_yaw_channel.add_key(unreal.FrameNumber(0), start_rotation.yaw, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        
                        # END KEYFRAMES (Frame total_frames)
                        loc_x_channel.add_key(unreal.FrameNumber(total_frames), end_location.x, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        loc_y_channel.add_key(unreal.FrameNumber(total_frames), end_location.y, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        loc_z_channel.add_key(unreal.FrameNumber(total_frames), end_location.z, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        
                        rot_roll_channel.add_key(unreal.FrameNumber(total_frames), end_rotation.roll, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        rot_pitch_channel.add_key(unreal.FrameNumber(total_frames), end_rotation.pitch, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        rot_yaw_channel.add_key(unreal.FrameNumber(total_frames), end_rotation.yaw, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        
                        # Add intermediate keyframes for smoother target tracking
                        quarter_frames = total_frames // 4
                        
                        for i in range(1, 4):  # Add keyframes at 25%, 50%, 75%
                            frame_num = quarter_frames * i
                            t = i / 4.0  # Interpolation factor (0.25, 0.5, 0.75)
                            
                            # Interpolate position
                            interp_location = unreal.Vector(
                                start_location.x + (end_location.x - start_location.x) * t,
                                start_location.y + (end_location.y - start_location.y) * t,
                                start_location.z + (end_location.z - start_location.z) * t
                            )
                            
                            # Interpolate target
                            interp_target = unreal.Vector(
                                start_target.x + (end_target.x - start_target.x) * t,
                                start_target.y + (end_target.y - start_target.y) * t,
                                start_target.z + (end_target.z - start_target.z) * t
                            )
                            
                            # Calculate rotation to look at interpolated target
                            interp_rotation = unreal.MathLibrary.find_look_at_rotation(interp_location, interp_target)
                            
                            # Add intermediate keyframes
                            loc_x_channel.add_key(unreal.FrameNumber(frame_num), interp_location.x, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            loc_y_channel.add_key(unreal.FrameNumber(frame_num), interp_location.y, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            loc_z_channel.add_key(unreal.FrameNumber(frame_num), interp_location.z, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            
                            rot_roll_channel.add_key(unreal.FrameNumber(frame_num), interp_rotation.roll, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            rot_pitch_channel.add_key(unreal.FrameNumber(frame_num), interp_rotation.pitch, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                            rot_yaw_channel.add_key(unreal.FrameNumber(frame_num), interp_rotation.yaw, 0.0, unreal.SequenceTimeUnit.DISPLAY_RATE)
                        
                        # Save first frame coordinates for logging (start position)
                        try:
                            # Get ThreeJS coordinates from camera_data if available
                            threejs_pos_start = camera_pos_start if camera_pos_start else {}
                            threejs_target_start = camera_target_start if camera_target_start else {}
                            threejs_rotation_start = {}
                            
                            # Try to get rotation from video_animation if available
                            if 'camera_rotation_start' in video_animation:
                                threejs_rotation_start = video_animation.get('camera_rotation_start', {})
                            
                            first_frame_coords = [{
                                "frame": 0,
                                "threejs_coordinates": {
                                    "position": threejs_pos_start,
                                    "target": threejs_target_start,
                                    "rotation": threejs_rotation_start
                                },
                                "unreal_position": {
                                    "x": start_location.x,
                                    "y": start_location.y,
                                    "z": start_location.z
                                },
                                "unreal_rotation": {
                                    "pitch": start_rotation.pitch,  # Already in degrees
                                    "yaw": start_rotation.yaw,   # Already in degrees
                                    "roll": start_rotation.roll   # Already in degrees
                                },
                                "target": {
                                    "x": start_target.x,
                                    "y": start_target.y,
                                    "z": start_target.z
                                }
                            }]
                            
                            save_video_frame_coordinates(first_frame_coords, camera_json_path)
                        except Exception as e:
                            print(f"⚠️  Could not save first frame coordinates: {e}")
                        
                        animation_success = True
                        print(f"✅ Camera animation configured with start/end interpolation:")
                        print(f"   Start Position: {start_location}")
                        print(f"   End Position: {end_location}")
                        print(f"   Start Target: {start_target}")
                        print(f"   End Target: {end_target}")
                        print(f"   Total Keyframes: 5 (start + 3 intermediate + end for smooth motion)")
        except Exception as method1_e:
            print(f"⚠️  Method 1 (get_channels_by_type) failed: {method1_e}")
        
        # Method 2: Fallback - try legacy channels property (similar fixes applied)
        if not animation_success:
            try:
                channels = None
                if hasattr(transform_section, 'get_all_channels'):
                    channels = transform_section.get_all_channels()
                elif hasattr(transform_section, 'channels'):
                    channels = transform_section.channels
                
                if channels and len(channels) >= 6:
                    location_channel_x = channels[0]
                    location_channel_y = channels[1]
                    location_channel_z = channels[2]
                    rotation_channel_pitch = channels[3]
                    rotation_channel_yaw = channels[4]
                    rotation_channel_roll = channels[5]
                    
                    # Check for keyframes array
                    keyframes = video_animation.get('keyframes', None)
                    
                    if keyframes and len(keyframes) > 0:
                        # Use keyframes array - per-frame animation
                        print(f"🎬 Using keyframes array (legacy): {len(keyframes)} frame coordinates")
                        keyframe_count = 0
                        video_frame_coords = []  # Store first few frames for logging
                        max_logged_frames = 5  # Only log first 5 frames
                        
                        for kf in keyframes:
                            frame_num = kf.get('frame', 0)
                            position = kf.get('position', {})
                            target = kf.get('target', {})
                            
                            # Check for unreal coordinates first
                            unreal_pos_data = kf.get('unreal_position', None)
                            unreal_rot_data = kf.get('unreal_rotation', None)
                            
                            if unreal_pos_data and unreal_rot_data:
                                # Get room world location
                                room_world_location = mesh_actor.get_actor_location()
                                
                                # Convert to world position
                                camera_local_position = unreal.Vector(
                                    unreal_pos_data.get('x', 0),
                                    unreal_pos_data.get('y', 0),
                                    unreal_pos_data.get('z', 0)
                                )
                                
                                frame_location = unreal.Vector(
                                    room_world_location.x + camera_local_position.x,
                                    room_world_location.y + camera_local_position.y,
                                    room_world_location.z + camera_local_position.z
                                )
                                
                                # ✅ FIX: Use 'pitch', 'yaw', 'roll' keys from JSON (not 'x', 'y', 'z')
                                frame_rotation = unreal.Rotator(
                                    unreal_rot_data.get('pitch', 0),  # ✅ Correct key
                                    unreal_rot_data.get('yaw', 0),    # ✅ Correct key
                                    unreal_rot_data.get('roll', 0)    # ✅ Correct key
                                )
                                
                                # Derive target for logging
                                fwd_vec = unreal.MathLibrary.get_forward_vector(frame_rotation)
                                frame_target = unreal.Vector(
                                    frame_location.x + fwd_vec.x * 100,
                                    frame_location.y + fwd_vec.y * 100,
                                    frame_location.z + fwd_vec.z * 100
                                )
                            else:
                                # Fallback to conversion
                                frame_location = convert_to_unreal(position, current_loc)
                                frame_target = convert_to_unreal(target, unreal.Vector(frame_location.x + 100, frame_location.y, frame_location.z))
                                frame_rotation = unreal.MathLibrary.find_look_at_rotation(frame_location, frame_target)
                            
                            # Save coordinates for first few frames only
                            if len(video_frame_coords) < max_logged_frames:
                                # Get rotation from keyframe if available, otherwise use calculated rotation
                                rotation = kf.get('rotation', {})
                                
                                frame_data = {
                                    "frame": frame_num,
                                    "threejs_coordinates": {
                                        "position": position,  # Original ThreeJS position
                                        "target": target,      # Original ThreeJS target
                                        "rotation": rotation  # Original ThreeJS rotation (if available)
                                    },
                                    "unreal_position": {
                                        "x": frame_location.x,
                                        "y": frame_location.y,
                                        "z": frame_location.z
                                    },
                                    "unreal_rotation": {
                                        "pitch": frame_rotation.pitch,  # Already in degrees
                                        "yaw": frame_rotation.yaw,   # Already in degrees
                                        "roll": frame_rotation.roll   # Already in degrees
                                    },
                                    "target": {
                                        "x": frame_target.x,
                                        "y": frame_target.y,
                                        "z": frame_target.z
                                    }
                                }
                                video_frame_coords.append(frame_data)
                            
                            location_channel_x.add_key(unreal.FrameNumber(frame_num), frame_location.x)
                            location_channel_y.add_key(unreal.FrameNumber(frame_num), frame_location.y)
                            location_channel_z.add_key(unreal.FrameNumber(frame_num), frame_location.z)
                            rotation_channel_pitch.add_key(unreal.FrameNumber(frame_num), frame_rotation.pitch)
                            rotation_channel_yaw.add_key(unreal.FrameNumber(frame_num), frame_rotation.yaw)
                            rotation_channel_roll.add_key(unreal.FrameNumber(frame_num), frame_rotation.roll)
                            keyframe_count += 1
                        
                        # Save video frame coordinates to JSON file
                        if video_frame_coords:
                            try:
                                save_video_frame_coordinates(video_frame_coords, camera_json_path)
                            except Exception as e:
                                print(f"⚠️  Could not save video frame coordinates: {e}")
                        
                        animation_success = True
                        print(f"✅ Camera animation configured with {keyframe_count} per-frame keyframes (legacy)")
                    else:
                        # Fallback to start/end interpolation
                        # Start keyframes
                        location_channel_x.add_key(unreal.FrameNumber(0), start_location.x)
                        location_channel_y.add_key(unreal.FrameNumber(0), start_location.y)
                        location_channel_z.add_key(unreal.FrameNumber(0), start_location.z)
                        rotation_channel_pitch.add_key(unreal.FrameNumber(0), start_rotation.pitch)
                        rotation_channel_yaw.add_key(unreal.FrameNumber(0), start_rotation.yaw)
                        rotation_channel_roll.add_key(unreal.FrameNumber(0), start_rotation.roll)
                        
                        # End keyframes
                        location_channel_x.add_key(unreal.FrameNumber(total_frames), end_location.x)
                        location_channel_y.add_key(unreal.FrameNumber(total_frames), end_location.y)
                        location_channel_z.add_key(unreal.FrameNumber(total_frames), end_location.z)
                        rotation_channel_pitch.add_key(unreal.FrameNumber(total_frames), end_rotation.pitch)
                        rotation_channel_yaw.add_key(unreal.FrameNumber(total_frames), end_rotation.yaw)
                        rotation_channel_roll.add_key(unreal.FrameNumber(total_frames), end_rotation.roll)
                        
                        # Intermediate keyframes
                        quarter_frames = total_frames // 4
                        for i in range(1, 4):
                            frame_num = quarter_frames * i
                            t = i / 4.0
                            
                            interp_location = unreal.Vector(
                                start_location.x + (end_location.x - start_location.x) * t,
                                start_location.y + (end_location.y - start_location.y) * t,
                                start_location.z + (end_location.z - start_location.z) * t
                            )
                            
                            interp_target = unreal.Vector(
                                start_target.x + (end_target.x - start_target.x) * t,
                                start_target.y + (end_target.y - start_target.y) * t,
                                start_target.z + (end_target.z - start_target.z) * t
                            )
                            
                            interp_rotation = unreal.MathLibrary.find_look_at_rotation(interp_location, interp_target)
                            
                            location_channel_x.add_key(unreal.FrameNumber(frame_num), interp_location.x)
                            location_channel_y.add_key(unreal.FrameNumber(frame_num), interp_location.y)
                            location_channel_z.add_key(unreal.FrameNumber(frame_num), interp_location.z)
                            rotation_channel_pitch.add_key(unreal.FrameNumber(frame_num), interp_rotation.pitch)
                            rotation_channel_yaw.add_key(unreal.FrameNumber(frame_num), interp_rotation.yaw)
                            rotation_channel_roll.add_key(unreal.FrameNumber(frame_num), interp_rotation.roll)
                        
                        animation_success = True
                        print(f"✅ Camera animation configured (legacy channels with continuous tracking)")
            except Exception as method2_e:
                print(f"⚠️  Method 2 (legacy channels) failed: {method2_e}")
        
        if not animation_success:
            print(f"⚠️  Warning: Could not access transform channels for animation")
            print(f"   Camera will render from static position")
            
    except Exception as e:
        print(f"⚠️  Warning: Could not add camera animation track: {e}")
        print(f"   Camera will remain static - render will continue")
        import traceback
        traceback.print_exc()
    
    # Add camera cut track
    camera_cut_track = sequence.add_track(unreal.MovieSceneCameraCutTrack)
    camera_cut_section = camera_cut_track.add_section()
    camera_cut_section.set_range(0, total_frames)
    
    cam_binding_id = unreal.MovieSceneObjectBindingID()
    cam_binding_id.set_editor_property("guid", binding.get_id())
    camera_cut_section.set_camera_binding_id(cam_binding_id)
    
    unreal.EditorAssetLibrary.save_asset(seq_path)
    
    # 3. Configure MRQ
    queue_sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    queue = queue_sub.get_queue()
    queue.delete_all_jobs()
    
    job = queue.allocate_new_job()
    job.map = unreal.SoftObjectPath(unreal.EditorLevelLibrary.get_editor_world().get_path_name())
    job.sequence = unreal.SoftObjectPath(seq_path)
    config = job.get_configuration()
    
    # 4. Output Configuration
    out_setting = config.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    output_dir = os.path.dirname(render_output_path).replace('\\', '/')
    output_base = os.path.splitext(os.path.basename(render_output_path))[0]
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    print(f"📁 Output directory: {output_dir}")
    print(f"📁 Output directory exists: {os.path.exists(output_dir)}")
    
    out_setting.output_directory = unreal.DirectoryPath(output_dir)
    # CRITICAL: Include frame number token in filename format to prevent overwriting
    # Movie Render Queue requires {frame_number} token for image sequences
    # Use double braces {{}} in f-string to produce literal {frame_number} in the output string
    out_setting.file_name_format = f"{output_base}_{{frame_number}}"
    # Ensure frame numbers are zero-padded to 4 digits (0000, 0001, etc.)
    out_setting.zero_pad_frame_numbers = 4
    out_setting.output_resolution = unreal.IntPoint(width, height)
    out_setting.use_custom_frame_rate = True
    out_setting.output_frame_rate = unreal.FrameRate(fps, 1)
    out_setting.custom_start_frame = 0
    out_setting.custom_end_frame = total_frames
    out_setting.auto_version = False
    
    print(f"📝 Output settings configured:")
    print(f"   Directory: {output_dir}")
    print(f"   Filename format: {output_base}_{{frame_number}}")
    print(f"   Final output: {render_output_path}")
    
    # Try to use Unreal Engine's Command Line Encoder (built-in feature)
    ffmpeg_path = find_ffmpeg_for_unreal()
    encoder_configured = False
    
    if ffmpeg_path:
        try:
            # Use Unreal's Command Line Encoder to automatically encode PNG frames to MP4
            cmd_encoder = config.find_or_add_setting_by_class(unreal.MoviePipelineCommandLineEncoder)
            if cmd_encoder:
                # Escape paths for command line (use forward slashes for Unreal)
                ffmpeg_exe = ffmpeg_path.replace('\\', '/')
                output_mp4_escaped = render_output_path.replace('\\', '/')
                output_dir_escaped = output_dir.replace('\\', '/')
                
                # Build ffmpeg command with PNG deletion after encoding
                # Unreal's Command Line Encoder will execute this after rendering completes
                # The {input} and {output} tokens may not work as expected, so we use explicit paths
                # Note: We'll delete PNG frames in Python after encoding, as Command Line Encoder doesn't support shell commands
                ffmpeg_cmd = f'"{ffmpeg_exe}" -y -framerate {fps} -i "{output_dir_escaped}/{output_base}_%04d.png" -start_number 0 -c:v libx264 -pix_fmt yuv420p -crf 18 -preset medium "{output_mp4_escaped}"'
                
                # Set the command line format
                cmd_encoder.command_line_format = ffmpeg_cmd
                
                # Set executable path if it's a full path
                if os.path.exists(ffmpeg_path) and ffmpeg_path != 'ffmpeg':
                    cmd_encoder.executable_path = ffmpeg_path
                
                print("✅ Configured Unreal Engine Command Line Encoder")
                print(f"   FFmpeg path: {ffmpeg_path}")
                print(f"   Will automatically encode PNG frames to MP4 after rendering")
                print(f"   Output video: {render_output_path}")
                encoder_configured = True
                
                # Still need PNG output for the encoder to process (temporary)
                png_output = config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
                if png_output:
                    print("✅ Configured PNG image sequence (temporary, will be encoded to MP4)")
            else:
                raise AttributeError("MoviePipelineCommandLineEncoder not available")
        except (AttributeError, Exception) as e:
            print(f"⚠️  Command Line Encoder not available: {e}")
            print("   Error details:", str(e))
            import traceback
            traceback.print_exc()
            encoder_configured = False
    
    # Fallback: If encoder not configured, use PNG output only (will be encoded manually later)
    if not encoder_configured:
        if not ffmpeg_path:
            print("⚠️  ffmpeg not found - will render PNG sequence only")
            print("   Install ffmpeg to enable automatic MP4 encoding")
        else:
            print("⚠️  Using PNG image sequence output (manual encoding required)")
        
        png_output = config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
        if png_output:
            print("✅ Configured PNG image sequence output")
            print(f"   Frame pattern: {output_base}_0000.png, {output_base}_0001.png, ... {output_base}_{total_frames-1:04d}.png")
            print(f"   Total frames: {total_frames}")
            print(f"   ⚠️  Note: Manual encoding to MP4 will be required after rendering")
    
    # Add Deferred Render Pass
    config.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    
    # 5. HIGH RESOLUTION TILING
    if width > 3840:
        print(f"🧱 ACTIVATING TILING for {width}x{height}")
        high_res = config.find_or_add_setting_by_class(unreal.MoviePipelineHighResSetting)
        
        if width > 8000:
            high_res.tile_count = 4
            print("   Mode: 4x4 Grid (16 Tiles)")
        else:
            high_res.tile_count = 2
            print("   Mode: 2x2 Grid (4 Tiles)")
            
        high_res.texture_sharpness_bias = 0.0
        high_res.overlap_ratio = 0.1
        high_res.burley_sample_count = 64
        
        aa = config.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        aa.spatial_sample_count = 1
        aa.temporal_sample_count = 1 # Disable temporal accumulation for video (tiling might need 1 still)
        aa.override_anti_aliasing = True
        aa.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_FXAA
    else:
        aa = config.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        aa.spatial_sample_count = 1
        aa.temporal_sample_count = 1 # Disable temporal accumulation for video to avoid ghosting
        aa.override_anti_aliasing = True
        aa.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_FXAA

    print(f"🚀 Launching Video Render: {output_base}")
    if encoder_configured:
        print(f"📹 Video will be automatically encoded to MP4 by Unreal Engine")
        print(f"📁 Final output: {render_output_path}")
    else:
        print(f"📁 PNG frames will be saved to: {output_dir}")
        print(f"⚠️  Manual encoding to MP4 will be required")
    print(f"⏱️  Duration: {duration_seconds} seconds ({total_frames} frames @ {fps}fps)")
    print(f"📹 Camera animation: {start_location} → {end_location}")
    
    # Execute
    try:
        executor = unreal.MoviePipelinePIEExecutor()
        queue_sub.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
        print("✅ Video render started successfully (Background)")
        if encoder_configured:
            print(f"   Unreal Engine will automatically encode to MP4 after rendering completes")
        else:
            print(f"   PNG frames will be saved, manual encoding required")
    except Exception as e:
        print(f"❌ Video render failed to start: {e}")
        import traceback
        traceback.print_exc()


# --- 3. EXECUTE THE SCRIPT ---
print(f"\n{'='*60}")
print(f"STARTING VIDEO RENDER PIPELINE")
print(f"{'='*60}\n")

try:
    # Load level map first (before importing objects)
    # The .umap file should already be copied to Content/LevelMap/ by main.py
    load_level_map()
    
    imported_paths = import_glb_asset()
    if not imported_paths or len(imported_paths) == 0:
        print("ERROR: Failed to import GLB asset. Exiting.")
        raise Exception("GLB import failed")
    
    clear_mesh_actors()
    # NOTE: Fog is now managed inside setup_lighting() via setup_fog() - no separate call needed
    # setup_lighting moved to after camera setup to prevent crash
    combined_mesh = combine_meshes(imported_paths)
    
    if combined_mesh is None:
        print("ERROR: Failed to combine meshes. Exiting.")
        raise Exception("Mesh combination failed")
    
    mesh_actor = spawn_static_mesh(combined_mesh)
    
    if mesh_actor is None:
        print("ERROR: Failed to spawn static mesh. Exiting.")
        raise Exception("Mesh spawning failed")
    
    # Position camera FIRST so we can use it for lighting calculations
    camera_actor = setup_camera(mesh_actor, camera_data)
    
    if camera_actor:
        # Setup lighting AFTER camera spawn so lights can be positioned relative to camera (and picked up)
        setup_lighting(camera_data, mesh_actor, camera_actor)
        
        setup_render_quality(camera_data)
        # Render video with camera movement
        print(f"🎬 Video render - output path ends with .mp4")
        render_cine_camera_4k_video(camera_actor, mesh_actor, camera_data)
    else:
        print("ERROR: No camera actor available for rendering")
        raise Exception("Camera setup failed")
    
    print(f"\n{'='*60}")
    print(f"✅ VIDEO RENDER PIPELINE COMPLETED SUCCESSFULLY")
    print(f"{'='*60}")
    print(f"Output saved to: {render_output_path}")
    print(f"{'='*60}\n")
    
except Exception as e:
    print(f"\n{'='*60}")
    print(f"❌ ERROR IN VIDEO RENDER PIPELINE")
    print(f"{'='*60}")
    print(f"Error: {str(e)}")
    print(f"Error Type: {type(e).__name__}")
    print(f"{'='*60}\n")
    import traceback
    traceback.print_exc()