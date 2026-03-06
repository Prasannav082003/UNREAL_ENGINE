import bpy
import os
import sys
import tempfile
import uuid

def log(msg):
    print(f"[REPAIR] {msg}")

def repair_glb(input_path, output_path):
    log(f"Loading GLB: {input_path}")
    
    # Clear existing data
    bpy.ops.wm.read_factory_settings(use_empty=True)
    
    # Import GLB
    try:
        bpy.ops.import_scene.gltf(filepath=input_path)
    except Exception as e:
        log(f"FAILED to import GLB: {e}")
        return False

    # Create a temporary directory for textures
    temp_texture_dir = os.path.join(tempfile.gettempdir(), f"repair_tex_{uuid.uuid4().hex[:8]}")
    os.makedirs(temp_texture_dir, exist_ok=True)
    
    conversion_count = 0
    
    # Scan all images
    for img in list(bpy.data.images):
        if img.source == 'VIEWER':
            continue
            
        # Check if it needs conversion (WebP or packed with WebP-like properties)
        is_webp = img.filepath.lower().endswith('.webp') or img.file_format == 'WEBP'
        
        # Access pixels to force load data
        if not img.has_data:
            try: _ = img.pixels[0]
            except: pass
            
        if not img.has_data:
            log(f"Skipping '{img.name}' - no pixel data")
            continue
            
        # We convert ALL images to PNG to be 100% safe
        log(f"Converting '{img.name}' to PNG...")
        
        # Safe filename
        safe_name = "".join([c for c in img.name if c.isalnum() or c in (' ', '.', '_', '-')]).rstrip()
        if not safe_name: safe_name = f"tex_{uuid.uuid4().hex[:6]}"
        safe_name = os.path.splitext(safe_name)[0]
        
        new_path = os.path.join(temp_texture_dir, f"{safe_name}_{uuid.uuid4().hex[:4]}.png")
        
        # Change format and save
        original_format = img.file_format
        img.file_format = 'PNG'
        
        try:
            img.save_render(new_path) # save_render is more robust for packed files
            img.filepath = new_path
            img.reload()
            conversion_count += 1
            log(f"Saved: {new_path}")
        except Exception as e:
            log(f"Error saving '{img.name}': {e}")
            img.file_format = original_format

    log(f"Converted {conversion_count} textures.")

    # Export repaired GLB
    log(f"Exporting to: {output_path}")
    try:
        bpy.ops.export_scene.gltf(
            filepath=output_path,
            export_format='GLB',
            export_image_format='AUTO', # Will use the PNGs we just assigned
            export_apply=True
        )
        log("Export successful.")
        return True
    except Exception as e:
        log(f"Export failed: {e}")
        return False

if __name__ == "__main__":
    # Get arguments after "--"
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if len(args) >= 2:
            input_glb = args[0]
            output_glb = args[1]
            success = repair_glb(input_glb, output_glb)
            sys.exit(0 if success else 1)
        else:
            log("Usage: blender --background --python repair_glb.py -- <input.glb> <output.glb>")
            sys.exit(1)
    else:
        log("No arguments provided. Usage: blender --background --python repair_glb.py -- <input.glb> <output.glb>")
        sys.exit(1)
