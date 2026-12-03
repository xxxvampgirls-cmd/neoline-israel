"""Runs inside Blender 4+. No dynamic code execution, only mesh/camera data."""
import bpy, json, sys, math
from pathlib import Path
from mathutils import Matrix
p=Path(sys.argv[sys.argv.index('--')+1]); d=json.loads(p.read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
# Three.js Y-up to Blender Z-up; retain local mesh and camera conventions.
C=Matrix.Rotation(math.pi/2,4,'X')
def mat(a):return C @ Matrix([[a[col*4+row] for col in range(4)] for row in range(4)])
def transforms(o,matrices):
    o.rotation_mode='QUATERNION';last=None
    for frame,a in enumerate(matrices,1):
        loc,q,scale=mat(a).decompose()
        if last is not None and q.dot(last)<0:q.negate()
        o.location=loc;o.rotation_quaternion=q;o.scale=scale;last=q.copy()
        if len(matrices)>1:
            for path in ('location','rotation_quaternion','scale'):o.keyframe_insert(data_path=path,frame=frame)
for row in d['meshes']:
    v=row['vertices'];i=row['indices'];m=bpy.data.meshes.new(row['name']);m.from_pydata([v[j:j+3] for j in range(0,len(v),3)],[],[i[j:j+3] for j in range(0,len(i),3)]);m.update()
    o=bpy.data.objects.new(row['name'],m);s.collection.objects.link(o)
    material=bpy.data.materials.new(row['name']+' color');material.diffuse_color=(*row['color'],1);material.use_nodes=True;material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*row['color'],1);m.materials.append(material)
    transforms(o,row['matrices'])
cam=bpy.data.cameras.new('Cinema camera');o=bpy.data.objects.new('Cinema camera',cam);s.collection.objects.link(o);s.camera=o;cam.sensor_width=36;cam.sensor_fit='HORIZONTAL';cam.clip_end=1000
transforms(o,[x['matrix'] for x in d['camera']]);
for frame,x in enumerate(d['camera'],1):cam.lens=x['focal'];cam.keyframe_insert(data_path='lens',frame=frame)
world=bpy.data.worlds.new('Studio');world.use_nodes=True;world.node_tree.nodes.get('Background').inputs[0].default_value=(.5,.62,.75,1);world.node_tree.nodes.get('Background').inputs[1].default_value=.65;s.world=world
for name,pos,power,size in [('Key',(4,-4,7),1800,5),('Fill',(-4,2,5),1000,4)]:
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=size;l=bpy.data.objects.new(name,data);s.collection.objects.link(l);l.location=pos;l.rotation_euler=(-l.location).to_track_quat('-Z','Y').to_euler()
s.render.engine='BLENDER_EEVEE_NEXT' if bpy.app.version>=(4,2,0) else 'BLENDER_EEVEE';s.render.resolution_x=d['width'];s.render.resolution_y=d['height'];s.render.resolution_percentage=100;s.render.fps=d['fps'];s.frame_start=1;s.frame_end=d['frames'];s.frame_set(1)
s.render.image_settings.file_format='FFMPEG';s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264';s.render.ffmpeg.constant_rate_factor='MEDIUM';s.render.filepath=str(p.parent/'reference.mp4');s.render.use_file_extension=False
bpy.ops.wm.save_as_mainfile(filepath=str(p.parent/'scene.blend'))
bpy.ops.render.render(animation=True)
