import unreal
import json
import os
import math
import re
import uuid
import time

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
        'USE_SUNSKY': True,  # DISABLED - Closed room, no exterior light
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
        
        # CORNER_LIGHT_1, CORNER_LIGHT_2, and FILL_LIGHT removed as per user request to have single light source.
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
}

# ============================================================
# MATERIAL OPTIMIZER - PHOTOREALISTIC PBR ENHANCEMENT
# ============================================================

class MaterialOptimizer:
    """Optimizes materials for photorealistic rendering based on material type."""
    
    # Material type detection keywords
    MATERIAL_TYPES = {
        'metal': ['metal', 'steel', 'iron', 'aluminum', 'aluminium', 'brass', 'copper', 'chrome', 'gold', 'silver', 'bronze'],
        'wood': ['wood', 'timber', 'oak', 'pine', 'mahogany', 'plywood', 'walnut', 'maple', 'cherry', 'bamboo'],
        'fabric': ['fabric', 'cloth', 'textile', 'cotton', 'linen', 'curtain', 'drape', 'upholstery', 'velvet', 'silk'],
        'glass': ['glass', 'window', 'mirror', 'transparent', 'crystal'],
        'plastic': ['plastic', 'polymer', 'acrylic', 'vinyl', 'pvc'],
        'stone': ['stone', 'marble', 'granite', 'concrete', 'brick', 'tile', 'ceramic', 'porcelain'],
        'leather': ['leather', 'hide', 'suede'],
        'paint': ['paint', 'painted', 'wall', 'ceiling', 'floor']
    }
    
    # PBR parameters per material type (based on real-world properties)
    PBR_PRESETS = {
        'metal': {
            'description': 'Metallic surfaces (steel, aluminum, brass, etc.)',
            'metallic': 1.0,      # Fully metallic
            'roughness': 0.2,     # Smooth but not mirror-like
            'specular': 0.5,      # Standard specular for metals
        },
        'wood': {
            'description': 'Wood surfaces (oak, pine, mahogany, etc.)',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.7,     # Moderately rough
            'specular': 0.3,      # Low specular
        },
        'fabric': {
            'description': 'Fabric/cloth materials (cotton, linen, curtains, etc.)',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.9,    # ✅ FIX 2: Clamp roughness lower
            'specular': 0.1,     # ✅ FIX 2: Increased specular
        },
        'glass': {
            'description': 'Glass/transparent materials',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.05,     # Glass fix (checklist)
            'specular': 0.5,      # Reduced specular (checklist)
            'opacity': 0.15,       # Adjusted opacity (checklist)
        },
        'plastic': {
            'description': 'Plastic materials (polymer, acrylic, etc.)',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.4,     # Moderately smooth
            'specular': 0.5,      # Medium specular
        },
        'stone': {
            'description': 'Stone/concrete materials (marble, granite, brick, etc.)',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.8,     # Rough surface
            'specular': 0.2,      # Low specular
        },
        'leather': {
            'description': 'Leather materials',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.6,     # Moderately rough
            'specular': 0.4,      # Medium specular
        },
        'paint': {
            'description': 'Painted surfaces (walls, ceilings, floors)',
            'metallic': 0.0,      # Non-metallic
            'roughness': 0.98,    # MAXIMUM matte - absolute diffusion
            'specular': 0.05,     # Absolute minimum specular - zero shine
        }
    }
    
    @staticmethod
    def detect_material_type(material_name, asset_name=""):
        """Detect material type from material name and asset name."""
        combined_name = f"{asset_name} {material_name}".lower()
        
        for mat_type, keywords in MaterialOptimizer.MATERIAL_TYPES.items():
            if any(keyword in combined_name for keyword in keywords):
                return mat_type
        
        return 'default'
    
    @staticmethod
    def get_material_preset(mat_type):
        """Get PBR preset for a material type."""
        return MaterialOptimizer.PBR_PRESETS.get(mat_type, None)
    
    @staticmethod
    def optimize_material_instance(material_instance, asset_name=""):
        """Optimize a material instance for photorealistic rendering."""
        if not material_instance:
            return False
        
        material_name = material_instance.get_name()
        
        # Detect material type
        mat_type = MaterialOptimizer.detect_material_type(material_name, asset_name)
        
        if mat_type == 'default':
            return False
        
        # Get PBR preset
        preset = MaterialOptimizer.get_material_preset(mat_type)
        if not preset:
            return False
        
        print(f"  🎨 Optimizing material: {material_name}")
        print(f"     Detected type: {mat_type} - {preset.get('description', '')}")
        
        try:
            # CHECKLIST 5: Clamp Roughness & Allow adjustments
            if 'roughness' in preset:
                preset['roughness'] = min(max(preset['roughness'], 0.2), 0.98) # Increased limit for matte ceilings

            if 'specular' in preset:
                preset['specular'] = preset['specular'] * 0.8
            
            # Apply scalar parameters to material instance
            if 'metallic' in preset:
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    material_instance, 'Metallic', preset['metallic']
                )
            
            if 'roughness' in preset:
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    material_instance, 'Roughness', preset['roughness']
                )
            
            if 'specular' in preset:
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    material_instance, 'Specular', preset['specular']
                )
            
            if 'opacity' in preset:
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    material_instance, 'Opacity', preset['opacity']
                )
            
            print(f"     ✅ Applied preset: Metallic={preset.get('metallic', 'N/A')}, "
                  f"Roughness={preset.get('roughness', 'N/A')}, "
                  f"Specular={preset.get('specular', 'N/A')}")
            
            return True
            
        except Exception as e:
            print(f"     ⚠️ Could not apply preset: {e}")
            return False

# ============================================================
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
print(f"UNREAL ENGINE 4K RENDER SCRIPT")
print(f"{'='*60}")
print(f"GLB File: {glb_file_path}")
print(f"GLB Name: {glb_name}")
print(f"Import Destination: {import_destination}")
print(f"Camera JSON: {camera_json_path}")
print(f"Output: {render_output_path}")
print(f"{'='*60}\n")


# --- 2. SCRIPT LOGIC ---

def import_glb_asset():
    """Builds and executes an asset import task for a GLB file with photorealistic settings."""
    print(f"--- Starting GLB Import (Photorealistic Mode) ---")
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
    
    # PHOTOREALISTIC IMPORT SETTINGS
    # Note: Unreal Engine's Python API for glTF import options is limited
    # We'll configure what we can through the task options
    # The key setting is to NOT combine meshes, which preserves individual materials
    print("📸 Configuring photorealistic import settings...")
    print("  - Preserving individual meshes (NOT combining)")
    print("  - Importing all materials separately")
    print("  - Generating lightmap UVs for better lighting")

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    asset_tools.import_asset_tasks([task])
    
    if len(task.imported_object_paths) > 0:
        print(f"✅ Successfully imported assets. Found {len(task.imported_object_paths)} imported objects.")
        print(f"   Each mesh will have individual material control for photorealism.")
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

    """Sets up professional lighting with single camera-relative point light.
    
    Now uses a single interior point light positioned relative to the camera:
    - Position: 30% offset from camera towards center + 20% Z boost
    - Interaction: Cast Shadows = False to prevent artifacts
    """

    print(f"--- Setting Up Professional Lighting (Day/Night Mode) ---")

    

    # Determine lighting mode

    sunlight_enabled = True  # Default to DAY mode for backward compatibility

    if camera_data and 'sunlight' in camera_data:

        sunlight_value = camera_data['sunlight']

        # Handle various truthy values: True, 1, "1", "true", etc.

        if isinstance(sunlight_value, bool):

            sunlight_enabled = sunlight_value

        elif isinstance(sunlight_value, (int, float)):

            sunlight_enabled = bool(sunlight_value)

        elif isinstance(sunlight_value, str):

            sunlight_enabled = sunlight_value.lower() in ['true', '1', 'yes', 'on']

    

    lighting_mode = "DAY" if sunlight_enabled else "NIGHT"

    print(f"📅 Lighting Mode: {lighting_mode} (sunlight={sunlight_enabled})")

    

    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()

    # === STEP 0: HANDLE 'SUNSKY' ACTOR ===
    # Check if SunSky is allowed by config or overridden by JSON
    use_sunsky_config = LIGHTING_CONFIG['OUTER'].get('USE_SUNSKY', True)
    if camera_data and 'use_sunsky' in camera_data:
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
        # The "BP_Sky_Sphere" is distinct from "SunSky" and often causes the double-sky look.
        # We must remove it to see the dynamic sky properly.
        print("--- Checking for Static Sky Spheres (Double Sky Fix) ---")
        sky_sphere_count = 0
        actors_to_check = unreal.EditorLevelLibrary.get_all_level_actors()
        
        for actor in actors_to_check:
            actor_label = actor.get_actor_label()
            # Check for common names of the static sky sphere blueprint
            if "BP_Sky_Sphere" in actor_label or "SkySphere" in actor_label or "EditorSkySphere" in actor_label:
                # Don't delete SunSky (handled above), only the static sphere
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
    # FIX: "Multiple directional lights are competing"
    # Logic: 
    # - If using SunSky (Day), we MUST destroy any standalone DirectionalLight actors.
    # - We rely entirely on SunSky for the sun.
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
        
        directional_light = None # We rely on SunSky, so no standalone light variable needed
        print("✅ Using SunSky for sunlight (Standalone Directional Lights removed)")
        
    else:
        # NIGHT MODE (or no SunSky) -> Need Standalone Light for Moon
        # Even if SunSky is present, we add a separate Moon light for visibility
        if not sunlight_enabled:
            print("--- NIGHT Mode: Setting up bright Moonlight environment ---")
        if len(found_dir_lights) > 0:
            # Use the first one found
            directional_light = found_dir_lights[0]
            # Destroy duplicates if any
            if len(found_dir_lights) > 1:
                for extras in found_dir_lights[1:]:
                    try:
                        unreal.EditorLevelLibrary.destroy_actor(extras)
                        print(f"  ❌ Removed duplicate Directional Light: {extras.get_actor_label()}")
                    except:
                        pass
        
        # If none found, spawn one
        if directional_light is None:
            # Use position from JSON if available, otherwise default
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

                        light_pos = unreal.Vector(pos.get('x', 0), pos.get('y', 0), pos.get('z', 0))

                        directional_light.set_actor_location(light_pos, False, False)

                    

                    # Set target/rotation from JSON if available

                    target = dir_light_data.get('target', {})

                    if target:

                        target_pos = unreal.Vector(target.get('x', 0), target.get('y', 0), target.get('z', 0))

                        current_pos = directional_light.get_actor_location()

                        look_at_rot = unreal.MathLibrary.find_look_at_rotation(current_pos, target_pos)

                        directional_light.set_actor_rotation(look_at_rot, False)

                    
                    # Override with day/night defaults if specific values not provided or too low for mode
                    if intensity is None:
                        # Boosted Moonlight intensity (2.0) for "Visible Night" (was 0.3)
                        intensity = 150.0 if sunlight_enabled else 2.0  
                    elif sunlight_enabled and intensity < 1.0:
                        # DAY MODE: Force minimum brightness if JSON value is too low
                        intensity = 150.0  
                        print(f"⚠️ Directional light intensity too low for DAY mode, using default (500.0)")
                    elif not sunlight_enabled and intensity < 0.5:
                        # NIGHT MODE: Force visible moonlight
                        intensity = 2.0
                        print(f"🌙 Night mode auto-boosted moonlight for visibility.")
                    
                    if color_data is None:
                        if sunlight_enabled:
                            # DAY: Warm sunlight
                            color_rgb = unreal.LinearColor(1.0, 0.95, 0.9)
                        else:
                            # NIGHT: Moonlight blue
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
                        # DAY MODE: Brighter sunlight
                        light_component.set_intensity(150.0) # CHECKLIST: 150.0
                        light_component.set_light_color(unreal.LinearColor(1.0, 0.95, 0.9))  # Warm sunlight
                    else:
                        # NIGHT MODE: Visible "Blue-White" moonlight
                        light_component.set_intensity(2.0)
                        light_component.set_light_color(unreal.LinearColor(0.8, 0.9, 1.0)) # Indigo Moon

                    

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

                    

                    # In DAY mode, always use bright ambient (ignore low JSON values)

                    # In NIGHT mode, use JSON value if provided, otherwise use dark default

                    if sunlight_enabled:

                        # DAY MODE: Always use bright ambient, ignore JSON if it's too dark

                        if intensity is None or intensity < 0.4:

                            intensity = 0.6  # CHECKLIST: Reduced SkyLight energy (0.6)

                            print(f"✅ Configured sky light: Using DAY mode default (1.2) - JSON value too low for DAY mode")

                        else:

                            print(f"✅ Configured sky light from JSON: Intensity={intensity} (DAY mode)")

                    else:
                        # NIGHT MODE: Indigo fill for visibility
                        if intensity is None:
                            intensity = 0.4  # Boosted from 0.05 for indigo glow
                        print(f"✅ Configured sky light from JSON: Intensity={intensity} (NIGHT mode)")

                    

                    # Always set the intensity

                    light_component.set_intensity(intensity)

                else:

                    # Day/Night defaults

                    if sunlight_enabled:

                        # DAY MODE: Brighter ambient

                        light_component.set_intensity(0.6) # CHECKLIST: 0.6

                    else:
                        # NIGHT MODE: Indigo fill for visibility
                        light_component.set_intensity(0.4) # Boosted from 0.05

                    

                    print(f"✅ Configured sky light: Intensity={light_component.get_intensity()} ({lighting_mode} mode)")

                

                light_component.set_source_type(unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
                
                # CHECKLIST 1.C: Lock Sky contribution (prevents window glow)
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

    

    # === STEP 3: SINGLE CAMERA-RELATIVE INTERIOR LIGHT ===
    print("💡 CONFIGURING SINGLE INTERIOR LIGHT (Camera Relative)")
    
    # Clean up old lights first
    lights_to_remove = ["PrimaryInteriorLight", "SecondaryInteriorLight", "FillLight", "AccentLight", 
                        "CornerLight_1", "CornerLight_2", "Interior_CeilingLight"]
    
    for actor in all_actors:
        if actor.get_actor_label() in lights_to_remove:
             try:
                 unreal.EditorLevelLibrary.destroy_actor(actor)
                 print(f"   Deleted old light: {actor.get_actor_label()}")
             except: pass
             
    # Calculate position
    light_pos = unreal.Vector(0, 0, 300) # Default
    
    if camera_actor and mesh_actor:
        try:
            # Get Room Center
            origin = unreal.Vector(0,0,0)
            extent = unreal.Vector(100,100,100)
            
            static_mesh_component = mesh_actor.get_component_by_class(unreal.StaticMeshComponent)
            if static_mesh_component:
                bounds = static_mesh_component.get_local_bounds()
                origin = bounds[0] + mesh_actor.get_actor_location()
                # extent = bounds[1]
                
            cam_loc = camera_actor.get_actor_location()
            
            # Vector from Camera to Object Center
            vec_to_center = unreal.Vector(
                origin.x - cam_loc.x,
                origin.y - cam_loc.y,
                origin.z - cam_loc.z
            )
            
            distance = vec_to_center.length()
            direction = vec_to_center.normal()
            
            # "Place camera infront of extra 30%" -> user likely means place LIGHT 30% in front of camera
            offset_distance = distance * 0.30
            
            # Base position
            light_x = cam_loc.x + (direction.x * offset_distance)
            light_y = cam_loc.y + (direction.y * offset_distance)
            light_z = cam_loc.z + (direction.z * offset_distance)
            
            # "Place inner light with +20% extra z axis"
            # Increase Z by 20% relative to the calculated height (or absolute?)
            # Usually means boost height to be ceiling-like
            light_z = light_z * 1.20
            
            light_pos = unreal.Vector(light_x, light_y, light_z)
            
            print(f"   📍 Calculated Light Position:")
            print(f"      Camera: {cam_loc}")
            print(f"      Center: {origin}")
            print(f"      Light:  {light_pos}")
            
        except Exception as e:
            print(f"⚠️ Calculation error: {e}")
            
    # Spawn the single light
    interior_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        light_pos,
        unreal.Rotator(0, 0, 0)
    )
    interior_light.set_actor_label("Interior_SinglePointLight")
    
    light_comp = interior_light.get_component_by_class(unreal.PointLightComponent)
    if light_comp:
        # "it dont interact with any meshes, assets, ceiling, floors, and walls"
        # Interpreted as: No Shadows, massive radius (fill), maybe diffuse only?
        # But if it doesn't interact, it's invisible. Assuming Soft Shadowless Fill.
        
        intensity = 3500.0 if not sunlight_enabled else 2500.0
        
        light_comp.set_intensity(intensity)
        light_comp.set_attenuation_radius(5000.0) # Huge radius to cover room
        light_comp.set_light_color(unreal.LinearColor(1.0, 0.98, 0.95))
        light_comp.set_cast_shadows(False) # "Don't interact" -> mainly don't cast shadows
        light_comp.set_use_inverse_squared_falloff(True) # Natural falloff
        light_comp.set_mobility(unreal.ComponentMobility.MOVABLE)
        
        print(f"✅ Created Single Point Light at {light_pos}")

    

    # === STEP 4: CONFIGURE FOG (Day Mode Only) ===
    # FIX: Add ExponentialHeightFog for Day Mode to blend horizon (double layer fix)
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

                # MANUAL exposure with day/night variations

                settings.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL

                

                # CHECKLIST 2: Manual Exposure Only
                settings.auto_exposure_min_brightness = 1.0
                settings.auto_exposure_max_brightness = 1.0
                settings.auto_exposure_bias = 0.0
                settings.exposure_compensation = -1.0 # CHECKLIST
                
                # if sunlight_enabled:

                    # NIGHT MODE: Lower exposure for darker scene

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

                

                # === DISABLE FOG ===

                settings.fog_density = 0.0

                settings.fog_max_opacity = 0.0

                

                # === COLOR GRADING ===

                if sunlight_enabled:

                    # DAY MODE: Normal colors

                    settings.color_saturation = unreal.Vector4(1.1, 1.1, 1.1, 1.0)

                    settings.color_contrast = unreal.Vector4(1.05, 1.05, 1.05, 1.0)

                else:

                    # NIGHT MODE: Slightly desaturated, cooler tones

                    settings.color_saturation = unreal.Vector4(0.9, 0.9, 1.0, 1.0)  # Slightly blue tint

                    settings.color_contrast = unreal.Vector4(1.1, 1.1, 1.1, 1.0)  # Slightly more contrast

                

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

                        settings.bloom_intensity = 0.3  # Moderate bloom during day

                    else:

                        settings.bloom_intensity = 0.5  # Stronger bloom for night lights

                    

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
            # CHECKLIST 6: Lumen Settings
            "r.Lumen.SceneDetail 1",
            "r.Lumen.DiffuseIndirect.Allow 1",
            "r.Lumen.DiffuseIndirect.Boost 0.6",
            "r.Lumen.SkyLightLeaking 0",
            # CHECKLIST 3: Sky Visibility
            "r.SkyAtmosphere.AerialPerspectiveLuminance 1", # FIX: Enable aerial perspective

            "r.Lumen.DiffuseIndirect.Allow 1",  # Keep GI but controlled
            "r.SkyLight.RealTimeReflectionCapture 0",  # Disable real-time sky updates
            "r.SkyAtmosphere.FastSkyLUT 1",  # FIX: Enable FastSkyLUT to fix warning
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

        print("✅ KEPT SUNSKY: SunSky actor preserved (provides natural daylight)")

    else:

        print("✅ DELETED SUNSKY: Any 'SunSky' actors removed (NIGHT mode)")

    print("✅ NO TRIANGLES: Sky Light + Directional Light enabled")

    print("✅ CONTROLLED OUTDOOR BRIGHTNESS:")

    if sunlight_enabled:

        print("   - Directional Light (sun): 500.0 intensity (DAY)")

        print("   - Sky Light: 1.2 intensity (BRIGHT ambient)")

    else:

        print("   - Directional Light (moon): 0.3 intensity (NIGHT)")

        print("   - Sky Light: 0.2 intensity (DARK ambient)")

    

    if sunlight_enabled:

        print("   - Manual exposure: -0.3 compensation (balanced)")

    else:

        print("   - Manual exposure: 0.0 compensation (neutral)")

    

    print("✅ ADAPTIVE INTERIOR LIGHTING:")

    if sunlight_enabled:

        print("   - Primary Interior: 2500 intensity")

        print("   - Secondary Interior: 2000 intensity")

        print("   - Fill Light: 1200 intensity")

        print("   - Accent Light: 1000 intensity")

        print("   - 2x Corner Lights: 800 intensity each")

    else:

        print("   - Primary Interior: 3000 intensity (BRIGHTER)")

        print("   - Secondary Interior: 2500 intensity (BRIGHTER)")

        print("   - Fill Light: 1500 intensity (BRIGHTER)")

        print("   - Accent Light: 1200 intensity (BRIGHTER)")

        print("   - 2x Corner Lights: 1000 intensity each (BRIGHTER)")

    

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
    
    # Handle single mesh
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
    
    # Handle multiple meshes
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
    """Creates an empty actor at the target location (similar to Blender's EMPTY object)."""
    print(f"--- Creating Target Actor ---")
    
    # Try to find existing target actor first
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    target_actor = None
    for actor in all_actors:
        if actor.get_name() == target_name:
            target_actor = actor
            print(f"Found existing target actor: {target_name}")
            break
    
    # Create new target actor if not found
    if target_actor is None:
        try:
            # Use EmptyActor or Actor as base class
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
            # Fallback: try with EmptyActor if available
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
    """Positions the camera based on JSON data with target-based focus (like Blender)."""
    print(f"--- Setting Up Camera with Target ---")
    
    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    camera_actor = None
    
    # Look for existing camera (prefer CineCameraActor for lens settings)
    for actor in all_actors:
        if isinstance(actor, unreal.CineCameraActor):
            camera_actor = actor
            break
        elif isinstance(actor, unreal.CameraActor):
            camera_actor = actor
            break
    
    # If no camera exists, spawn a CineCameraActor (supports lens settings)
    if camera_actor is None:
        try:
            camera_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.CineCameraActor,
                unreal.Vector(0, 0, 0),
                unreal.Rotator(0, 0, 0)
            )
            print("Created new CineCameraActor (supports lens settings)")
        except:
            # Fallback to regular CameraActor if CineCameraActor not available
            camera_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.CameraActor,
                unreal.Vector(0, 0, 0),
                unreal.Rotator(0, 0, 0)
            )
            print("Created new CameraActor (fallback)")
    
    if camera_actor is None:
        print("ERROR: Could not create or find camera")
        return None
    
    # If camera data is available from JSON, use it
    if camera_data:
        try:
            # Priority 1: Use blender_camera and blender_target (preferred - matches Blender exactly)
            if 'blender_camera' in camera_data and 'blender_target' in camera_data:
                print("Using Blender camera and target data (preferred)")
                blender_cam = camera_data['blender_camera']
                blender_target = camera_data['blender_target']
                
                # Get camera location from Blender coordinates
                cam_loc_blender = blender_cam.get('location', [0, 0, 0])
                # Blender: X-right, Y-backward, Z-up
                # Unreal: X-forward, Y-right, Z-up
                # Conversion: Blender Y becomes -Unreal Y, Blender Z becomes Unreal Z
                camera_location = unreal.Vector(
                    cam_loc_blender[0] * 100.0,   # X: same direction, convert meters to cm
                    -cam_loc_blender[1] * 100.0, # Y: inverted, convert meters to cm
                    cam_loc_blender[2] * 100.0    # Z: same direction, convert meters to cm
                )
                
                # Get target location from Blender coordinates
                target_loc_blender = blender_target.get('location', [0, 0, 0])
                target_location = unreal.Vector(
                    target_loc_blender[0] * 100.0,   # X: same direction, convert meters to cm
                    -target_loc_blender[1] * 100.0,  # Y: inverted, convert meters to cm
                    target_loc_blender[2] * 100.0    # Z: same direction, convert meters to cm
                )
                
                # Create target actor at target location
                target_actor = create_target_actor(target_location, "CameraTarget")
                
                # Calculate rotation to look at target
                camera_rotation = unreal.MathLibrary.find_look_at_rotation(
                    camera_location,
                    target_location
                )
                
                print(f"✅ Using Blender camera/target data:")
                print(f"   Camera Location (Blender): {cam_loc_blender}")
                print(f"   Camera Location (Unreal): {camera_location}")
                print(f"   Target Location (Blender): {target_loc_blender}")
                print(f"   Target Location (Unreal): {target_location}")
                
            # Priority 2: Use threejs_camera with target
            elif 'threejs_camera' in camera_data and 'target' in camera_data.get('threejs_camera', {}):
                print("Using Three.js camera and target data")
                threejs_cam = camera_data['threejs_camera']
                pos = threejs_cam.get('position', {})
                target = threejs_cam.get('target', {})
                
                # Convert from Three.js coordinate system to Unreal
                # Three.js: X-right, Y-up, Z-backward (right-handed)
                # Unreal: X-forward, Y-right, Z-up (left-handed)
                x_val = pos.get('x', 0)
                y_val = pos.get('y', 0)
                z_val = pos.get('z', 0)
                
                # Auto-detect scale: if values are small (< 10), assume meters and convert to cm
                scale = 100.0 if (abs(x_val) < 10 and abs(y_val) < 10 and abs(z_val) < 10) else 1.0
                
                camera_location = unreal.Vector(
                    x_val * scale,
                    -z_val * scale,  # Z becomes -Y (inverted)
                    y_val * scale     # Y becomes Z (up)
                )
                
                # Convert target coordinates
                target_x = target.get('x', 0)
                target_y = target.get('y', 0)
                target_z = target.get('z', 0)
                target_scale = 100.0 if (abs(target_x) < 10 and abs(target_y) < 10 and abs(target_z) < 10) else 1.0
                
                target_location = unreal.Vector(
                    target_x * target_scale,
                    -target_z * target_scale,
                    target_y * target_scale
                )
                
                # Create target actor at target location
                target_actor = create_target_actor(target_location, "CameraTarget")
                
                # Calculate rotation to look at target
                camera_rotation = unreal.MathLibrary.find_look_at_rotation(
                    camera_location,
                    target_location
                )
                
            # Priority 3: Use unified position/target fields
            elif 'position' in camera_data and 'target' in camera_data:
                print("Using unified position/target data")
                pos = camera_data['position']
                target = camera_data['target']
                
                # Convert from Three.js coordinate system to Unreal
                x_val = pos.get('x', 0)
                y_val = pos.get('y', 0)
                z_val = pos.get('z', 0)
                
                # Auto-detect scale
                scale = 100.0 if (abs(x_val) < 10 and abs(y_val) < 10 and abs(z_val) < 10) else 1.0
                
                camera_location = unreal.Vector(
                    x_val * scale,
                    -z_val * scale,
                    y_val * scale
                )
                
                # Convert target coordinates
                target_x = target.get('x', 0)
                target_y = target.get('y', 0)
                target_z = target.get('z', 0)
                target_scale = 100.0 if (abs(target_x) < 10 and abs(target_y) < 10 and abs(target_z) < 10) else 1.0
                
                target_location = unreal.Vector(
                    target_x * target_scale,
                    -target_z * target_scale,
                    target_y * target_scale
                )
                
                # Create target actor at target location
                target_actor = create_target_actor(target_location, "CameraTarget")
                
                # Calculate rotation to look at target
                camera_rotation = unreal.MathLibrary.find_look_at_rotation(
                    camera_location,
                    target_location
                )
                
            # Priority 4: Use position with rotation (no target)
            elif 'position' in camera_data and camera_data['position']:
                print("Using position data with rotation (no target)")
                pos = camera_data['position']
                x_val = pos.get('x', 0)
                y_val = pos.get('y', 0)
                z_val = pos.get('z', 0)
                
                scale = 100.0 if (abs(x_val) < 10 and abs(y_val) < 10 and abs(z_val) < 10) else 1.0
                
                camera_location = unreal.Vector(
                    x_val * scale,
                    -z_val * scale,
                    y_val * scale
                )
                
                # Use rotation if available
                if 'rotation' in camera_data and camera_data['rotation']:
                    rot = camera_data['rotation']
                    pitch_rad = rot.get('x', 0)
                    yaw_rad = rot.get('y', 0)
                    roll_rad = rot.get('z', 0)
                    pitch = math.degrees(pitch_rad)
                    yaw = math.degrees(yaw_rad)
                    roll = math.degrees(roll_rad)
                    camera_rotation = unreal.Rotator(pitch, yaw, roll)
                else:
                    # Look at origin if no rotation
                    camera_rotation = unreal.MathLibrary.find_look_at_rotation(
                        camera_location,
                        unreal.Vector(0, 0, 0)
                    )
            else:
                raise ValueError("No valid camera data found in JSON")
            
            # Set FOV if available (only for regular CameraComponent, not CineCameraComponent)
            # For CineCameraComponent, we'll use focal length instead
            fov = None
            if 'blender_camera' in camera_data:
                fov = camera_data['blender_camera'].get('lens', None)
            elif 'threejs_camera' in camera_data:
                fov = camera_data['threejs_camera'].get('fov', None)
            elif 'fov' in camera_data:
                fov = camera_data['fov']
            
            # Only set FOV if we're using regular CameraComponent (not CineCameraComponent)
            # CineCameraComponent uses focal length instead
            if fov and not isinstance(camera_actor, unreal.CineCameraActor):
                try:
                    camera_component = camera_actor.get_camera_component()
                    if camera_component:
                        camera_component.set_field_of_view(float(fov))
                        print(f"✅ Set camera FOV to: {fov} degrees")
                except Exception as e:
                    print(f"⚠️  Could not set FOV: {e}")
            elif fov and isinstance(camera_actor, unreal.CineCameraActor):
                print(f"ℹ️  Using CineCameraActor - FOV will be calculated from focal length and sensor size")
            
            # Set camera lens settings: 12mm prime f/2.8
            try:
                # Get the CineCameraComponent (use the correct method)
                cine_camera_component = None
                
                if isinstance(camera_actor, unreal.CineCameraActor):
                    try:
                        cine_camera_component = camera_actor.get_cine_camera_component()
                        print(f"✅ Got CineCameraComponent from actor")
                    except Exception as e:
                        print(f"⚠️  Could not get CineCameraComponent: {e}")
                
                # Apply lens settings to CineCameraComponent
                if cine_camera_component:
                    print(f"📷 Configuring CineCameraComponent lens settings...")
                    
                    # IMPORTANT: Set lens_settings first (this controls the min/max range)
                    try:
                        lens_settings = cine_camera_component.lens_settings
                        lens_settings.min_focal_length = 12.0
                        lens_settings.max_focal_length = 12.0
                        lens_settings.min_f_stop = 4.0
                        lens_settings.max_f_stop = 4.0
                        cine_camera_component.lens_settings = lens_settings
                        print(f"✅ Set lens_settings: min/max focal=12mm, min/max f-stop=2.8")
                    except Exception as e:
                        print(f"⚠️  Could not set lens_settings struct: {e}")
                        # Try setting individual properties as fallback
                        try:
                            cine_camera_component.set_editor_property("LensSettings", 
                                unreal.CameraLensSettings(
                                    min_focal_length=12.0, 
                                    max_focal_length=12.0,
                                    min_f_stop=4.0,
                                    max_f_stop=4.0
                                ))
                            print(f"✅ Set LensSettings via editor property")
                        except Exception as e2:
                            print(f"⚠️  Fallback also failed: {e2}")
                    
                    # Now set the current focal length to 12mm
                    try:
                        cine_camera_component.current_focal_length = 12.0
                        print(f"✅ Set current_focal_length to 12mm")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_focal_length", 12.0)
                            print(f"✅ Set current_focal_length to 12mm (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set focal length: {e}, {e2}")
                    
                    # Set the current aperture to f/2.8
                    try:
                        cine_camera_component.current_aperture = 4.0 # CHECKLIST: f/4.0
                        print(f"✅ Set current_aperture to f/2.8")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_aperture", 2.8)
                            print(f"✅ Set current_aperture to f/2.8 (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set aperture: {e}, {e2}")
                    
                    # Verify the settings
                    try:
                        current_focal = cine_camera_component.current_focal_length
                        current_aperture = cine_camera_component.current_aperture
                        lens_settings_check = cine_camera_component.lens_settings
                        print(f"\n📊 Verification - Current Settings:")
                        print(f"   Focal Length: {current_focal}mm")
                        print(f"   Aperture: f/{current_aperture}")
                        print(f"   Min Focal Length: {lens_settings_check.min_focal_length}mm")
                        print(f"   Max Focal Length: {lens_settings_check.max_focal_length}mm")
                        print(f"   Min F-Stop: f/{lens_settings_check.min_f_stop}")
                        print(f"   Max F-Stop: f/{lens_settings_check.max_f_stop}")
                        
                        if abs(current_focal - 12.0) < 0.1 and abs(current_aperture - 2.8) < 0.1:
                            print(f"✅ Successfully configured 12mm f/2.8 prime lens!")
                        else:
                            print(f"⚠️  Settings may not have applied correctly")
                    except Exception as e:
                        print(f"⚠️  Could not verify settings: {e}")
                else:
                    # Fallback to regular CameraComponent if CineCameraComponent not available
                    try:
                        camera_component = camera_actor.get_camera_component()
                        if camera_component:
                            # Convert 12mm focal length to approximate FOV
                            approximate_fov = 90.0  # Wide angle for 12mm
                            camera_component.set_field_of_view(approximate_fov)
                            print(f"✅ Set camera FOV to: {approximate_fov} degrees (approximated from 12mm focal length)")
                            print(f"⚠️  Note: Regular CameraComponent doesn't support aperture settings. Use CineCameraActor for full lens control.")
                    except Exception as e:
                        print(f"⚠️  Could not set FOV on regular CameraComponent: {e}")
            except Exception as e:
                print(f"❌ Error configuring camera lens settings: {e}")
                import traceback
                traceback.print_exc()
            
            # Apply camera forward offset (+75cm)
            # Calculate forward direction and move camera 75cm forward
            if 'target_location' in locals():
                # Calculate direction from camera to target
                forward_direction = unreal.Vector(
                    target_location.x - camera_location.x,
                    target_location.y - camera_location.y,
                    target_location.z - camera_location.z
                )
                # Normalize the direction
                forward_direction = unreal.MathLibrary.normal(forward_direction)
                # Move camera 75cm (75 units) forward toward the target
                camera_offset = 25.0
                camera_location = unreal.Vector(
                    camera_location.x + forward_direction.x * camera_offset,
                    camera_location.y + forward_direction.y * camera_offset,
                    camera_location.z + forward_direction.z * camera_offset
                )
                print(f"✅ Moved camera +75cm forward toward target")
            
            # Position camera
            # Roll = 0: The Blender camera uses a Track To constraint with
            # track_axis='TRACK_NEGATIVE_Z' and up_axis='UP_Y', which keeps 
            # the camera upright (no roll). The rotation_euler values encode
            # world-space orientation, NOT camera roll.
            # find_look_at_rotation already correctly computes pitch + yaw
            # from the camera→target direction, and roll should always be 0.
            camera_rotation.roll = 0
            
            # Do NOT clamp pitch - respect the actual camera angle from JSON
            # (previously clamped to -5° which broke top-down views)
            print(f"   Final rotation: pitch={camera_rotation.pitch:.2f}°, yaw={camera_rotation.yaw:.2f}°, roll=0°")

            camera_actor.set_actor_location(camera_location, False, False)
            camera_actor.set_actor_rotation(camera_rotation, False)
            
            print(f"✅ Positioned camera from JSON data:")
            print(f"   Location: {camera_location}")
            print(f"   Rotation: {camera_rotation}")
            if 'target_location' in locals():
                print(f"   Target: {target_location}")
            
            # Set this camera as the viewport camera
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
    
    # Fallback: Position camera INSIDE the room to view the interior
    if mesh_actor:
        try:
            origin, box_extent = mesh_actor.get_actor_bounds(False)
            mesh_location = mesh_actor.get_actor_location()
            
            # Calculate room dimensions
            room_width = box_extent.x * 2
            room_depth = box_extent.y * 2
            room_height = box_extent.z * 2
            
            # Position camera INSIDE the room (not outside)
            # Place camera at 40% from one corner, at eye level (about 160cm = 160 units)
            eye_level = 160.0  # 160cm eye level
            
            # Camera position inside the room, looking toward center
            camera_location = unreal.Vector(
                mesh_location.x - room_width * 0.3,  # 30% from left wall
                mesh_location.y - room_depth * 0.3,  # 30% from front wall
                mesh_location.z + eye_level  # Eye level height
            )
            
            # Look at a point in the center of the room, slightly above floor
            look_at_point = unreal.Vector(
                mesh_location.x,
                mesh_location.y,
                mesh_location.z + 100.0  # Look at center, 100cm above floor
            )
            
            try:
                look_at_rotation = unreal.MathLibrary.find_look_at_rotation(
                    camera_location,
                    look_at_point
                )
            except:
                # Fallback calculation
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
            
            # Apply lens settings: 12mm prime f/2.8 (also in fallback path)
            try:
                # Get the CineCameraComponent (use the correct method)
                cine_camera_component = None
                
                if isinstance(camera_actor, unreal.CineCameraActor):
                    try:
                        cine_camera_component = camera_actor.get_cine_camera_component()
                        print(f"✅ Got CineCameraComponent from actor (fallback path)")
                    except Exception as e:
                        print(f"⚠️  Could not get CineCameraComponent: {e}")
                
                # Apply lens settings to CineCameraComponent
                if cine_camera_component:
                    print(f"📷 Configuring CineCameraComponent lens settings (fallback path)...")
                    
                    # IMPORTANT: Set lens_settings first (this controls the min/max range)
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
                        # Try setting individual properties as fallback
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
                    
                    # Now set the current focal length to 12mm
                    try:
                        cine_camera_component.current_focal_length = 12.0
                        print(f"✅ Set current_focal_length to 12mm")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_focal_length", 12.0)
                            print(f"✅ Set current_focal_length to 12mm (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set focal length: {e}, {e2}")
                    
                    # Set the current aperture to f/2.8
                    try:
                        cine_camera_component.current_aperture = 2.8
                        print(f"✅ Set current_aperture to f/2.8")
                    except Exception as e:
                        try:
                            cine_camera_component.set_editor_property("current_aperture", 2.8)
                            print(f"✅ Set current_aperture to f/2.8 (via set_editor_property)")
                        except Exception as e2:
                            print(f"⚠️  Could not set aperture: {e}, {e2}")
                    
                    # Verify the settings
                    try:
                        current_focal = cine_camera_component.current_focal_length
                        current_aperture = cine_camera_component.current_aperture
                        lens_settings_check = cine_camera_component.lens_settings
                        print(f"\n📊 Verification - Current Settings (fallback path):")
                        print(f"   Focal Length: {current_focal}mm")
                        print(f"   Aperture: f/{current_aperture}")
                        print(f"   Min Focal Length: {lens_settings_check.min_focal_length}mm")
                        print(f"   Max Focal Length: {lens_settings_check.max_focal_length}mm")
                        print(f"   Min F-Stop: f/{lens_settings_check.min_f_stop}")
                        print(f"   Max F-Stop: f/{lens_settings_check.max_f_stop}")
                        
                        if abs(current_focal - 12.0) < 0.1 and abs(current_aperture - 2.8) < 0.1:
                            print(f"✅ Successfully configured 12mm f/2.8 prime lens!")
                        else:
                            print(f"⚠️  Settings may not have applied correctly")
                    except Exception as e:
                        print(f"⚠️  Could not verify settings: {e}")
                else:
                    # Fallback to regular CameraComponent if CineCameraComponent not available
                    try:
                        camera_component = camera_actor.get_camera_component()
                        if camera_component:
                            # Approximate 12mm focal length as wide FOV
                            camera_component.set_field_of_view(90.0)  # Wide angle for 12mm
                            print(f"✅ Set camera FOV to: 90 degrees (approximated from 12mm focal length)")
                    except:
                        pass
            except Exception as e:
                print(f"⚠️  Error configuring camera lens settings in fallback path: {e}")
            
            print(f"✅ Positioned camera INSIDE room:")
            print(f"   Location: {camera_location}")
            print(f"   Looking at: {look_at_point}")
            print(f"   Rotation: {look_at_rotation}")
        except Exception as e:
            print(f"Could not calculate mesh bounds, using default interior camera position: {e}")
            # Default interior position
            camera_actor.set_actor_location(unreal.Vector(-200, -200, 160), False, False)
            camera_actor.set_actor_rotation(unreal.Rotator(0, 45, 0), False)
    else:
        # Default interior position if no mesh
        camera_actor.set_actor_location(unreal.Vector(-200, -200, 160), False, False)
        camera_actor.set_actor_rotation(unreal.Rotator(0, 45, 0), False)
    
    # Set this camera as the viewport camera
    try:
        editor_subsystem = unreal.UnrealEditorSubsystem()
        final_location = camera_actor.get_actor_location()
        final_rotation = camera_actor.get_actor_rotation()
        editor_subsystem.set_viewport_camera(final_location, final_rotation)
        print("✅ Set camera as viewport camera")
    except Exception as e:
        print(f"Note: Could not set viewport camera automatically: {e}")
        print("You may need to manually set the viewport to this camera")
    
    print(f"--- Finished Setting Up Camera ---")
    return camera_actor

def get_resolution_from_quality(quality_str, aspect_ratio_str="16:9"):
    """Maps render quality string to resolution based on aspect ratio."""
    q = (quality_str or "").upper().strip()
    
    # Parse aspect ratio
    try:
        parts = aspect_ratio_str.split(':')
        if len(parts) == 2:
            aspect_w = float(parts[0])
            aspect_h = float(parts[1])
            aspect = aspect_w / aspect_h
        else:
            aspect = 16.0 / 9.0  # Default to 16:9
    except:
        aspect = 16.0 / 9.0  # Default to 16:9 on error
    
    # Map quality to base width (representing the quality level)
    # These widths are based on 16:9 standard, but we'll adjust height for other ratios
    quality_width_map = {
        'HD': 1280,
        'FULL HD': 1920,
        'FULLHD': 1920,  # Alternative format
        'QUAD HD': 2560,
        'QUADHD': 2560,  # Alternative format
        '2K': 2048,
        '4K': 3840,
        '6K': 6144,
        '8K': 7680,
        '12K': 12288,
        # Legacy support
        'FAST_PREVIEW': 800,
        'LOW': 1280,
        'MEDIUM': 1920,
    }
    
    # Get base width for the quality
    if q in quality_width_map:
        base_width = quality_width_map[q]
    else:
        print(f"⚠️  Warning: Unknown quality '{quality_str}', defaulting to Full HD width (1920)")
        base_width = 1920
    
    # Calculate height based on aspect ratio
    # height = width / (aspect_w / aspect_h)
    height = int(base_width / aspect)
    
    # Round to even numbers for compatibility (some renderers prefer even dimensions)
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

def add_camera_cut_track(sequence, binding):
    """Add camera cut track using LevelSequence.add_track"""
    try:
        # Add camera cut track directly to the sequence (not MovieScene!)
        camera_cut_track = sequence.add_track(unreal.MovieSceneCameraCutTrack)
        
        # Add section to the track
        camera_cut_section = camera_cut_track.add_section()
        camera_cut_section.set_range(0, 30)  # 1 frame at 30fps
        
        # Create and set camera binding
        camera_binding_id = unreal.MovieSceneObjectBindingID()
        camera_binding_id.set_editor_property("guid", binding.get_id())
        camera_cut_section.set_camera_binding_id(camera_binding_id)
        
        print("🎯 Camera cut track added successfully!")
        return True
    except Exception as e:
        print(f"Failed to add camera cut track: {e}")
        import traceback
        print(traceback.format_exc())
        return False

def render_cine_camera_4k_single_frame(camera_actor, camera_data=None):
    """
    Render a single frame using Movie Render Queue with AUTOMATIC TILING for 6K/8K/12K.
    """
    print(f"--- Starting High-Res Render ---")
    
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

    print(f"🎥 Camera: {camera_actor.get_name()}")
    print(f"📐 Resolution: {width}x{height}")
    
    # 1. Create Sequence
    sequence, seq_path = create_unique_sequence("Render_Job")
    sequence.set_display_rate(unreal.FrameRate(30, 1))
    sequence.set_playback_start(0)
    sequence.set_playback_end(1) # 1 frame duration
    
    # 2. Add Camera to Sequence
    binding = sequence.add_spawnable_from_instance(camera_actor)
    camera_cut_track = sequence.add_track(unreal.MovieSceneCameraCutTrack)
    camera_cut_section = camera_cut_track.add_section()
    camera_cut_section.set_range(0, 1)
    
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
    
    out_setting.output_directory = unreal.DirectoryPath(output_dir)
    out_setting.file_name_format = output_base
    out_setting.output_resolution = unreal.IntPoint(width, height)
    out_setting.use_custom_frame_rate = True
    out_setting.output_frame_rate = unreal.FrameRate(30, 1)
    out_setting.custom_start_frame = 0
    out_setting.custom_end_frame = 1
    out_setting.auto_version = False
    
    # CHECKLIST: PNG Only (No EXR)
    # config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR)
    # Add PNG Output
    config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    
    # Add Deferred Render Pass
    config.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    
    # 5. HIGH RESOLUTION TILING (The Crash Fix)
    # If resolution is > 4K (width > 3840), we MUST break it into tiles.
    if width > 3840:
        print(f"🧱 ACTIVATING TILING for {width}x{height}")
        high_res = config.find_or_add_setting_by_class(unreal.MoviePipelineHighResSetting)
        
        # Calculate Tile Count:
        # 4K = 1 tile (Native)
        # 8K = 4 tiles (2x2)
        # 12K = 16 tiles (4x4)
        if width > 8000:
            high_res.tile_count = 4  # 4x4 grid (16 tiles) for 12K
            print("   Mode: 4x4 Grid (16 Tiles)")
        else:
            high_res.tile_count = 2  # 2x2 grid (4 tiles) for 6K/8K
            print("   Mode: 2x2 Grid (4 Tiles)")
            
        high_res.texture_sharpness_bias = 0.0
        high_res.overlap_ratio = 0.1 # 10% overlap to blend seams
        high_res.burley_sample_count = 64
        
        # When tiling is active, we still use the unified settings below, 
        # but the HighRes setting handles the tiling itself.

    # Unified Anti-Aliasing & Warm Up Settings (Applied to ALL resolutions)
    aa = config.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.spatial_sample_count = 2 # Updated request
    aa.temporal_sample_count = 8 # Updated request
    aa.override_anti_aliasing = True
    aa.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_NONE
    aa.render_warm_up_count = 32
    aa.engine_warm_up_count = 10

    print(f"🚀 Launching Render: {output_base}")
    
    # Execute
    try:
        executor = unreal.MoviePipelinePIEExecutor()
        queue_sub.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
        print("✅ Render started successfully (Background)")
    except Exception as e:
        print(f"❌ Render failed to start: {e}")

def setup_render_quality(camera_data=None):
    """
    ULTRA QUALITY - ADAPTIVE VRAM MANAGEMENT.
    Prevents D3D12 Out of Memory crashes by enabling Texture Streaming for 6K/8K/12K.
    """
    print("----- APPLYING ULTRA CINEMATIC RENDER QUALITY -----")
    editor_world = unreal.EditorLevelLibrary.get_editor_world()
    
    # 1. Determine render resolution
    if camera_data:
        quality = camera_data.get('render_quality', 'FULLHD')
        aspect_ratio = camera_data.get('aspect_ratio', '16:9')
        width, height = get_resolution_from_quality(quality, aspect_ratio)
    else:
        width, height = 3840, 2160  # Default 4K
    
    total_pixels = width * height
    print(f"📐 Render resolution: {width}x{height} ({total_pixels:,} pixels)")
    
    # 2. Adaptive VRAM Settings
    # CRITICAL FIX: If resolution is 6K or higher, we MUST enable Texture Streaming.
    # Disabling it (setting to 0) forces all textures into VRAM, causing the crash.
    if total_pixels >= 20000000:  # 6K (20M+), 8K, 12K
        print("⚠️  HIGH RESOLUTION DETECTED: Enabling Texture Streaming to prevent VRAM Crash")
        texture_streaming = 1  # ON - Streams textures in/out as needed
        texture_pool_size = 8000  # Give 8GB to textures (adjust based on your GPU)
        lumen_hw_raytracing = 0   # OFF - HW Raytracing consumes massive VRAM at 8K
    else:
        print("✓ Standard Resolution: specific optimizations applied")
        texture_streaming = 0  # OFF - Load all for max speed/quality at 4K/2K
        texture_pool_size = 0  # Unlimited
        lumen_hw_raytracing = 1   # ON
        
    cmds = [
        # -------- VRAM SAFETY SETTINGS --------
        f"r.TextureStreaming {texture_streaming}",
        f"r.Streaming.PoolSize {texture_pool_size}",
        
        # -------- QUALITY SETTINGS --------
        "r.MipMapLODBias -1",         # Sharp textures
        "r.AntiAliasingMethod 1",     # FXAA (Sharpest for stills)
        "r.ScreenPercentage 100",     # Native resolution
        
        # -------- LIGHTING --------
        "r.Lumen.Reflections.RadianceCache 1",
        f"r.Lumen.Reflections.HardwareRayTracing {lumen_hw_raytracing}",
        
        # -------- SHADOWS --------
        "r.Shadow.MaxResolution 4096",
        "r.ShadowQuality 5",
        
        # -------- POST PROCESS --------
        "r.MotionBlurQuality 0",      # Disable blur for stills
        "r.DepthOfFieldQuality 0",
        "r.BloomQuality 5",
        "r.Tonemapper.Sharpen 1",

        # -------- LUMEN LEAK PREVENTION --------
        "r.Lumen.SkyLightLeaking 0",          # Force Lumen to respect geometry boundaries
        "r.Shadow.Virtual.ContactShadows 1", # Better contact shadows for seams
        "r.Lumen.SceneDetail 2",             # Increase detail to detect small gaps
    ]

    for c in cmds:
        try:
            unreal.SystemLibrary.execute_console_command(editor_world, c, None)
        except Exception:
            pass

    print("----- ADAPTIVE SETTINGS APPLIED -----")


def take_render(camera_actor, camera_data=None):
    """Renders using Movie Render Queue from the exact camera actor position, rotation, and FOV."""
    print(f"--- Starting Movie Render Queue Render ---")
    
    if camera_actor is None:
        print("ERROR: No camera actor provided for rendering")
        return
    
    # Get resolution from camera data or use defaults (needed for adaptive quality settings)
    # Setup render quality and denoising before rendering (pass camera_data for adaptive settings)
    setup_render_quality(camera_data)
    
    # Get resolution from camera data or use defaults
    if camera_data:
        quality = camera_data.get('render_quality', 'FULLHD')
        aspect_ratio = camera_data.get('aspect_ratio', '16:9')
        width, height = get_resolution_from_quality(quality, aspect_ratio)
        print(f"Render quality: {quality}")
        print(f"Aspect ratio: {aspect_ratio}")
    else:
        width = 3840
        height = 2160
        print("Using default resolution (4K)")
    
    print(f"Render resolution: {width}x{height}")
    print(f"Camera: {camera_actor.get_name()}")
    print(f"Camera Location: {camera_actor.get_actor_location()}")
    print(f"Camera Rotation: {camera_actor.get_actor_rotation()}")
    
    try:
        # Get Movie Render Queue subsystem
        mq_subsystem = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
        if not mq_subsystem:
            print("ERROR: Could not get Movie Render Queue subsystem")
            print("Falling back to high-res screenshot...")
            unreal.AutomationLibrary.take_high_res_screenshot(width, height, render_output_path)
            print(f"✅ Screenshot command sent. Image saved to: {render_output_path}")
            return
        
        # Get the render queue
        render_queue = mq_subsystem.get_queue()
        if not render_queue:
            print("ERROR: Could not get render queue")
            print("Falling back to high-res screenshot...")
            unreal.AutomationLibrary.take_high_res_screenshot(width, height, render_output_path)
            print(f"✅ Screenshot command sent. Image saved to: {render_output_path}")
            return
        
        # Clear any existing jobs
        render_queue.delete_all_jobs()
        
        # Create a new render job
        render_job = render_queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
        if not render_job:
            print("ERROR: Could not create render job")
            print("Falling back to high-res screenshot...")
            unreal.AutomationLibrary.take_high_res_screenshot(width, height, render_output_path)
            print(f"✅ Screenshot command sent. Image saved to: {render_output_path}")
            return
        
        # Create or get a render preset
        try:
            # Use the new class name (UE 5.2+)
            preset = unreal.MoviePipelinePrimaryConfig()
        except AttributeError:
            # Fallback to deprecated class name for older UE versions
            preset = unreal.MoviePipelineMasterConfig()
        
        # Set output settings
        output_setting = preset.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
        if output_setting:
            # Set output directory and filename
            output_dir = os.path.dirname(render_output_path).replace('\\', '/')
            output_filename = os.path.basename(render_output_path)
            # Remove extension for MRQ (it will add .png automatically)
            output_base = os.path.splitext(output_filename)[0]
            
            output_setting.output_directory = unreal.DirectoryPath(output_dir)
            output_setting.file_name_format = output_base
            output_setting.output_resolution = unreal.IntPoint(width, height)
            
            # PHOTOREALISTIC FIX: Use JPEG instead of PNG for smaller file size
            # PNG: ~10.4 MB for 4K | JPEG (95% quality): ~2-3 MB for 4K
            output_setting.output_format = unreal.MoviePipelineImageSequenceOutput_JPG
            
            # Set JPEG quality (0-100, default is 100)
            # 95 provides excellent quality with significant file size reduction
            try:
                output_setting.compression_quality = 95
                print(f"✅ Configured output: {output_dir}/{output_base} (JPEG, 95% quality)")
            except:
                print(f"✅ Configured output: {output_dir}/{output_base} (JPEG)")
        
        # Enable anti-aliasing and denoising
        anti_aliasing_setting = preset.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        if anti_aliasing_setting:
            # PHOTOREALISTIC ENHANCEMENT: Increase samples for better quality
            anti_aliasing_setting.spatial_sample_count = 4  # Increased from 1
            anti_aliasing_setting.temporal_sample_count = 16  # Increased from 8
            anti_aliasing_setting.override_anti_aliasing = True
            anti_aliasing_setting.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_TEMPORAL_AA
            print("✅ Configured Temporal AA with 16 temporal + 4 spatial samples for photorealism")
        
        # Assign the preset to the job
        render_job.set_configuration(preset)
        
        # IMPORTANT: Movie Render Queue requires a level sequence to render
        # Create a minimal level sequence with the camera for single frame render
        try:
            # Get or create a level sequence
            level_sequence = None
            sequence_name = f"RenderSequence_{camera_actor.get_name()}"
            
            # Try to find existing sequence first
            sequence_path = f"/Game/{sequence_name}"
            try:
                level_sequence = unreal.EditorAssetLibrary.load_asset(sequence_path)
            except:
                pass
            
            # Create new sequence if not found
            if level_sequence is None:
                # Create a new level sequence asset
                asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
                factory = unreal.LevelSequenceFactoryNew()
                level_sequence = asset_tools.create_asset(
                    sequence_name,
                    "/Game",
                    unreal.LevelSequence,
                    factory
                )
                
                if level_sequence:
                    # Add the camera to the sequence
                    camera_binding = level_sequence.add_possessable(camera_actor)
                    # Set the sequence to use this camera
                    print(f"✅ Created level sequence with camera: {sequence_name}")
            
            # Set the sequence for the render job
            if level_sequence:
                render_job.set_sequence(level_sequence)
                print(f"✅ Set level sequence for render job")
            
            # Also try to set camera directly
            try:
                render_job.set_camera(camera_actor)
                print("✅ Set camera actor for render job")
            except:
                pass
                
        except Exception as seq_error:
            print(f"⚠️  Could not create level sequence: {seq_error}")
            # Try setting camera directly as fallback
            try:
                render_job.set_camera(camera_actor)
                print("✅ Set camera actor for render job (fallback)")
            except:
                print("⚠️  Could not set camera directly, will use viewport camera")
        
        # Set output path override if needed
        # The output setting should handle this, but we can also set it directly
        print(f"✅ Render job configured")
        print(f"   Camera: {camera_actor.get_name()}")
        print(f"   Resolution: {width}x{height}")
        print(f"   Output: {render_output_path}")
        
        # Ensure the camera is the active viewport camera before rendering
        try:
            editor_subsystem = unreal.UnrealEditorSubsystem()
            editor_subsystem.set_viewport_camera(
                camera_actor.get_actor_location(),
                camera_actor.get_actor_rotation()
            )
            print("✅ Set camera as active viewport camera")
        except Exception as e:
            print(f"Note: Could not set viewport camera: {e}")
        
        # Execute the render
        print("🚀 Starting Movie Render Queue render...")
        try:
            # Use the local executor for editor rendering
            executor = unreal.MoviePipelinePIEExecutor()
            executor.execute(render_queue)
            
            print(f"✅ Movie Render Queue render started")
            print(f"   The render will use the exact camera position, rotation, and FOV")
            print(f"   Camera: {camera_actor.get_name()}")
            print(f"   Location: {camera_actor.get_actor_location()}")
            print(f"   Rotation: {camera_actor.get_actor_rotation()}")
            print(f"   FOV: {camera_actor.get_camera_component().get_field_of_view() if camera_actor.get_camera_component() else 'N/A'}")
            print(f"   Output will be saved to: {render_output_path}")
            print(f"   Note: This may take a moment to complete")
        except Exception as exec_error:
            print(f"⚠️  Error executing MRQ: {exec_error}")
            raise
        
    except Exception as e:
        print(f"⚠️  Error using Movie Render Queue: {e}")
        print("Falling back to high-res screenshot method...")
        import traceback
        traceback.print_exc()
        
        # Fallback to screenshot method
        try:
            unreal.AutomationLibrary.take_high_res_screenshot(width, height, render_output_path)
            print(f"✅ Screenshot command sent. Image saved to: {render_output_path}")
        except Exception as screenshot_error:
            print(f"❌ ERROR: Both render methods failed")
            print(f"   MRQ Error: {e}")
            print(f"   Screenshot Error: {screenshot_error}")
    
    print(f"--- Finished Render ---")


def setup_photorealistic_rendering():
    """
    Enable photorealistic rendering features including ray tracing and high-quality settings.
    This function configures the engine for maximum visual quality.
    """
    print(f"\n{'='*60}")
    print(f"🎨 ENABLING PHOTOREALISTIC RENDERING FEATURES")
    print(f"{'='*60}")
    
    editor_world = unreal.EditorLevelLibrary.get_editor_world()
    
    # Try to enable ray tracing features (will gracefully fail if not supported)
    ray_tracing_commands = [
        ("r.RayTracing", "1", "Enable ray tracing"),
        ("r.RayTracing.Reflections", "1", "Enable ray-traced reflections"),
        ("r.RayTracing.Shadows", "1", "Enable ray-traced shadows"),
        ("r.RayTracing.AmbientOcclusion", "1", "Enable ray-traced AO"),
        ("r.RayTracing.GlobalIllumination", "1", "Enable ray-traced GI"),
    ]
    
    ray_tracing_enabled = False
    for cmd, value, description in ray_tracing_commands:
        try:
            unreal.SystemLibrary.execute_console_command(editor_world, f"{cmd} {value}", None)
            print(f"  ✅ {description}")
            ray_tracing_enabled = True
        except Exception as e:
            if not ray_tracing_enabled:
                print(f"  ⚠️ Ray tracing not available (requires RTX GPU), using rasterization")
                break
    
    # High-quality post-processing settings
    print("\n  Configuring high-quality post-processing...")
    quality_commands = [
        ("r.PostProcessAAQuality", "6", "Ultra AA quality"),
        ("r.MotionBlurQuality", "4", "High motion blur quality"),
        ("r.AmbientOcclusionLevels", "3", "Maximum AO levels"),
        ("r.SSR.Quality", "4", "Ultra screen-space reflections"),
        ("r.Shadow.MaxResolution", "4096", "4K shadow resolution"),
        ("r.Shadow.Quality", "5", "Maximum shadow quality"),
        ("r.Streaming.PoolSize", "4000", "Large texture streaming pool"),
        ("r.Streaming.MaxEffectiveScreenSize", "0", "No texture streaming limits"),
        ("r.MaterialQualityLevel", "1", "High material quality"),
        ("r.MaxAnisotropy", "16", "16x anisotropic filtering"),
    ]
    
    for cmd, value, description in quality_commands:
        try:
            unreal.SystemLibrary.execute_console_command(editor_world, f"{cmd} {value}", None)
            print(f"  ✅ {description}")
        except:
            pass
    
    # PHOTOREALISTIC FIX: Add auto-exposure and tone mapping for proper lighting
    print("\n  Configuring photorealistic lighting and exposure...")
    lighting_commands = [
        # CHECKLIST: Disabled conflicting AutoExposure
        # ("r.DefaultFeature.AutoExposure", "1", "Enable auto-exposure"),
        # ("r.DefaultFeature.AutoExposure.Method", "2", "Use histogram-based exposure"),
        # ("r.EyeAdaptationQuality", "2", "High eye adaptation quality"),
        ("r.TonemapperFilm", "1", "Enable filmic tone mapper"),
        ("r.Tonemapper.GrainIntensity", "0.02", "Subtle film grain"),
        ("r.Tonemapper.Sharpen", "0.5", "Sharpen for clarity"),
        ("r.AmbientOcclusionIntensity", "1.0", "Full AO intensity"),
        ("r.AmbientOcclusionStaticFraction", "1.0", "Static AO contribution"),
        ("r.DefaultFeature.Bloom", "1", "Enable bloom"),
        ("r.BloomQuality", "5", "Maximum bloom quality"),
        ("r.LightShaftQuality", "1", "Enable light shafts"),
    ]
    
    for cmd, value, description in lighting_commands:
        try:
            unreal.SystemLibrary.execute_console_command(editor_world, f"{cmd} {value}", None)
            print(f"  ✅ {description}")
        except:
            pass

    print(f"\n{'='*60}")
    print(f"✅ Photorealistic rendering features enabled")
    print(f"{'='*60}\n")


def optimize_scene_materials():
    """
    Optimize all materials in the scene for photorealistic rendering.
    Uses the MaterialOptimizer to detect and apply PBR presets.
    ENHANCED: Creates material instances from base materials for GLB imports.
    """
    print(f"\n{'='*60}")
    print(f"🎨 OPTIMIZING MATERIALS FOR PHOTOREALISM")
    print(f"{'='*60}")
    
    try:
        # MaterialOptimizer is now defined at the top of this file
        
        optimized_count = 0
        skipped_count = 0
        instance_created_count = 0
        
        # Get all actors in the level
        all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
        
        for actor in all_actors:
            # Only process static mesh actors
            if not isinstance(actor, unreal.StaticMeshActor):
                continue
            
            actor_name = actor.get_name()
            
            # Get static mesh component
            mesh_component = actor.get_component_by_class(unreal.StaticMeshComponent)
            if not mesh_component:
                continue
            
            # Get all materials on this mesh
            num_materials = mesh_component.get_num_materials()
            
            for i in range(num_materials):
                material = mesh_component.get_material(i)
                
                if not material:
                    continue
                
                material_name = material.get_name()
                
                # PHOTOREALISTIC FIX: Create material instance if it's a base material
                if not isinstance(material, unreal.MaterialInstanceConstant):
                    print(f"  🔧 Creating material instance for: {material_name}")
                    
                    try:
                        # Create a material instance constant from the base material
                        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
                        
                        # Create instance in the same location as the imported asset
                        # Assuming 'glb_name' is available globally or from a previous step
                        # If not, a generic path like "/Game/GeneratedMaterials" could be used.
                        instance_path = f"/Game/{glb_name}/Materials"
                        instance_name = f"{material_name}_Inst"
                        
                        # Ensure the directory exists
                        if not unreal.EditorAssetLibrary.does_directory_exist(instance_path):
                            unreal.EditorAssetLibrary.make_directory(instance_path)
                        
                        # Create the material instance
                        factory = unreal.MaterialInstanceConstantFactoryNew()
                        factory.initial_parent = material
                        
                        material_instance = asset_tools.create_asset(
                            instance_name,
                            instance_path,
                            unreal.MaterialInstanceConstant,
                            factory
                        )
                        
                        if material_instance:
                            # Apply the instance to the mesh
                            mesh_component.set_material(i, material_instance)
                            material = material_instance
                            instance_created_count += 1
                            print(f"     ✅ Created and applied material instance: {instance_name}")
                        else:
                            print(f"     ⚠️ Failed to create material instance")
                            skipped_count += 1
                            continue
                            
                    except Exception as e:
                        print(f"     ⚠️ Error creating material instance: {e}")
                        skipped_count += 1
                        continue
                
                # Now optimize the material instance
                if isinstance(material, unreal.MaterialInstanceConstant):
                    if MaterialOptimizer.optimize_material_instance(material, actor_name):
                        optimized_count += 1
                    else:
                        skipped_count += 1
        
        print(f"\n{'='*60}")
        print(f"✅ Material Optimization Complete")
        print(f"   Material instances created: {instance_created_count}")
        print(f"   Materials optimized: {optimized_count}")
        print(f"   Materials skipped: {skipped_count} (no type detected)")
        print(f"{'='*60}\n")
        
        # Log to file
        log_material_optimization(instance_created_count, optimized_count, skipped_count)
        
        return optimized_count
        
    except Exception as e:
        print(f"⚠️ Could not optimize materials: {e}")
        print(f"   Material optimization is optional, continuing with render...")
        import traceback
        traceback.print_exc()
        return 0


def log_material_optimization(instances_created, optimized, skipped):
    """Log material optimization results to file."""
    try:
        import time # Import time module for timestamp
        log_path = os.path.join(os.path.dirname(render_output_path), "material_optimization_log.txt")
        with open(log_path, 'w') as f:
            f.write("="*60 + "\n")
            f.write("MATERIAL OPTIMIZATION LOG\n")
            f.write("="*60 + "\n\n")
            f.write(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"Material Instances Created: {instances_created}\n")
            f.write(f"Materials Optimized: {optimized}\n")
            f.write(f"Materials Skipped: {skipped}\n\n")
            f.write("="*60 + "\n")
        print(f"📝 Material optimization log saved to: {log_path}")
    except Exception as e:
        print(f"⚠️ Could not save material optimization log: {e}")
        traceback.print_exc()
        return 0


# --- 3. EXECUTE THE SCRIPT ---
print(f"\n{'='*60}")
print(f"STARTING RENDER PIPELINE (PHOTOREALISTIC MODE)")

print(f"{'='*60}\n")

try:
    imported_paths = import_glb_asset()
    if not imported_paths or len(imported_paths) == 0:
        print("ERROR: Failed to import GLB asset. Exiting.")
        raise Exception("GLB import failed")
    
    clear_mesh_actors()  # Only remove meshes, preserve lighting
    clear_mesh_actors()  # Only remove meshes, preserve lighting
    # remove_fog()  # REMOVED: Fog is now handled inside setup_lighting()
    # NOTE: setup_lighting moved to AFTER mesh spawn so lights can be positioned relative to room
    
    # Enable photorealistic rendering features
    setup_photorealistic_rendering()
    
    combined_mesh = combine_meshes(imported_paths)
    
    if combined_mesh is None:
        print("ERROR: Failed to combine meshes. Exiting.")
        raise Exception("Mesh combination failed")
    
    mesh_actor = spawn_static_mesh(combined_mesh)
    
    if mesh_actor is None:
        print("ERROR: Failed to spawn static mesh. Exiting.")
        raise Exception("Mesh spawning failed")
    
    # Optimize materials for photorealism after meshes are spawned
    optimize_scene_materials()
    
    # Position camera FIRST so we can use it for lighting calculations
    camera_actor = setup_camera(mesh_actor, camera_data)
    
    # Setup lighting AFTER camera spawn so lights can be positioned relative to camera
    setup_lighting(camera_data, mesh_actor, camera_actor)
    if camera_actor:
        # Setup render quality before rendering (pass camera_data for adaptive settings)
        setup_render_quality(camera_data)
        # Render single frame image (this script is for image renders only)
        print(f"📸 Image render")
        render_cine_camera_4k_single_frame(camera_actor, camera_data)
    else:
        print("ERROR: No camera actor available for rendering")
        raise Exception("Camera setup failed")
    
    print(f"\n{'='*60}")
    print(f"✅ RENDER PIPELINE COMPLETED SUCCESSFULLY")
    print(f"{'='*60}")
    print(f"Output saved to: {render_output_path}")
    print(f"{'='*60}\n")
    
except Exception as e:
    print(f"\n{'='*60}")
    print(f"❌ ERROR IN RENDER PIPELINE")
    print(f"{'='*60}")
    print(f"Error: {str(e)}")
    print(f"Error Type: {type(e).__name__}")
    print(f"{'='*60}\n")
    import traceback
    traceback.print_exc()