import bpy
bpy.ops.wm.open_mainfile(filepath=r"E:/hy3d/镜湖天阙/JadeGate_Film.blend")
s = bpy.context.scene
print("CAM", s.camera.name if s.camera else None)
for c in bpy.data.collections:
    print("=== COLL", c.name, "hide_render", c.hide_render, "hide_viewport", c.hide_viewport)
    for ob in c.objects:
        print("  ", ob.name, "|", ob.type, "| hide_render", ob.hide_render, "| mats", [m.name if m else None for m in ob.data.materials] if hasattr(ob.data,'materials') else [])
print("WORLD", s.world.name if s.world else None)
if s.world and s.world.use_nodes:
    for n in s.world.node_tree.nodes:
        print("  WNODE", n.type, n.name, [(i.name, getattr(i,'default_value',None)) for i in n.inputs if hasattr(i,'default_value')][:3])
