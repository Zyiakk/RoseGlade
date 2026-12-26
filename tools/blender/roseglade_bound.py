# blender -b --factory-startup --python-exit-code 1 --python tools/blender/roseglade_bound.py -- <fbx dir>
# Unit box of the map border (100 cm, pivot in the centre): import_land.py scales it into invisible walls (as an earlier map).
import bpy, os, sys
out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
bpy.context.scene.unit_settings.scale_length = 0.01      # 1 Blender unit = 1 cm in the FBX
bpy.ops.mesh.primitive_cube_add(size=100.0)
c = bpy.context.object; c.name = "SM_RG_Bound"
bpy.ops.export_scene.fbx(filepath=os.path.join(out, "SM_RG_Bound.fbx"), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                         bake_space_transform=True, object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False)
print("BOUND OK")
