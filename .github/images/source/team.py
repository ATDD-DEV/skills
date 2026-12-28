"""Draw the fennecs of the README banner, one for each style guide.

Only needed to change the banner, for example when a guide is added or renamed. Needs Python 3.13, Chrome and ImageMagick:

    pip install bpy==5.2.6 --extra-index-url https://download.blender.org/pypi/
    python team.py team.png 3200 16
    google-chrome --headless --hide-scrollbars --window-size=1600,760 --force-device-scale-factor=2 \\
        --virtual-time-budget=8000 --screenshot=banner.png banner.html
    convert banner.png -quality 88 banner.webp

A new guide needs a function that draws what its fennec holds, a line in `team`, and its name in banner.html.
"""
import bpy, math, os, sys, time
from mathutils import Vector
out, W, S = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    return [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c]+[1]
mats={}
def mat(h, rough=.62):
    if h not in mats:
        m=bpy.data.materials.new(h); m.use_nodes=True
        b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value=lin(h); b.inputs['Roughness'].default_value=rough
        mats[h]=m
    return mats[h]
FUR,CREAM,PINK,INK='#eba85f','#fff0da','#f4b896','#0b1033'
NAVY,BRAND,MID,SKY,WHITE='#1a2470','#3345b0','#6474e0','#a3aeff','#ffffff'
root=None
def add(o,color,loc=(0,0,0),scale=(1,1,1),rot=(0,0,0),smooth=True):
    o.location=loc; o.scale=scale; o.rotation_euler=[math.radians(a) for a in rot]
    o.data.materials.clear(); o.data.materials.append(mat(color)); o.parent=root
    if smooth and o.type=='MESH':
        for p in o.data.polygons: p.use_smooth=True
    return o
def ball(c,loc,scale,rot=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24); return add(bpy.context.object,c,loc,scale,rot)
def box(c,loc,size,rot=(0,0,0),bev=.04):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.object
    o.data.transform(__import__('mathutils').Matrix.Diagonal((*size,1)))
    m=o.modifiers.new('b','BEVEL'); m.width=bev; m.segments=5
    return add(o,c,loc,(1,1,1),rot)
def ring(c,loc,R,r,rot=(90,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R,minor_radius=r,major_segments=64,minor_segments=16); return add(bpy.context.object,c,loc,(1,1,1),rot)
def lathe(c,prof,loc,scale=(1,1,1),rot=(0,0,0),n=48):
    # smooth the profile with Catmull-Rom, then spin it
    P=[Vector(p) for p in prof]; P=[P[0]]+P+[P[-1]]; pts=[]
    for i in range(1,len(P)-2):
        for k in range(8):
            t=k/8; a,b,d,e=P[i-1:i+3]
            pts.append(.5*((2*b)+(d-a)*t+(2*a-5*b+4*d-e)*t*t+(3*b-a-3*d+e)*t**3))
    pts.append(P[-1]); v=[];f=[]
    for p in pts:
        for j in range(n):
            w=2*math.pi*j/n; v.append((max(p.x,0)*math.cos(w),max(p.x,0)*math.sin(w),p.y))
    for i in range(len(pts)-1):
        for j in range(n): f.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    me=bpy.data.meshes.new('l'); me.from_pydata(v,[],f); o=bpy.data.objects.new('l',me); sc.collection.objects.link(o)
    return add(o,c,loc,scale,rot)
def tube(c,pts,r):
    cu=bpy.data.curves.new('t','CURVE'); cu.dimensions='3D'; cu.bevel_depth=r; cu.bevel_resolution=8; cu.use_fill_caps=True; cu.resolution_u=24
    s=cu.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1)
    for b,p in zip(s.bezier_points,pts): b.co=p; b.handle_left_type=b.handle_right_type='AUTO'
    o=bpy.data.objects.new('t',cu); sc.collection.objects.link(o); return add(o,c)

def fennec(x,shirt,tilt=0,turn=0,look=0):
    global root
    root=bpy.data.objects.new('body',None); sc.collection.objects.link(root)
    root.location=(x,0,0); root.rotation_euler=(0,0,math.radians(turn)); body=root
    lathe(shirt,[(0,0),(.40,0),(.47,.05),(.46,.25),(.38,.6),(.27,.86),(0,.95)],(0,0,0),(1,.88,1))
    # tail
    ball(FUR,(.47,.22,.26),(.17,.17,.32),(0,38,0)); ball(CREAM,(.64,.22,.47),(.115,.115,.17),(0,35,0))
    # paws
    for s in (-1,1): ball(shirt,(s*.37,-.17,.56),(.13,.2,.13),(25,0,s*18)); ball(FUR,(s*.27,-.38,.49),(.105,.105,.105))
    head=bpy.data.objects.new('head',None); sc.collection.objects.link(head); head.parent=body
    head.location=(0,0,.86); head.rotation_euler=(0,math.radians(tilt),math.radians(look)); root=head
    ball(FUR,(0,0,.36),(.60,.50,.45))
    for s in (-1,1):
        ball(CREAM,(s*.27,-.24,.22),(.29,.25,.21),(0,s*-12,0))
        E=[(0,0),(.24,.02),(.315,.2),(.25,.48),(.12,.74),(.035,.88),(0,.91)]
        lathe(FUR,E,(s*.30,.02,.58),(1,.42,1),(0,s*25,0))
        lathe(PINK,E,(s*.315,-.085,.655),(.70,.2,.78),(0,s*25,0)); ball(CREAM,(s*.33,-.145,.77),(.12,.05,.17),(0,s*12,0))
        ball(INK,(s*.215,-.455,.40),(.062,.035,.085)); ball(WHITE,(s*.215+.022,-.492,.435),(.017,.01,.02))
        ring(NAVY,(s*.215,-.50,.40),.155,.019,(90,0,s*8))
        ball(CREAM,(s*.2,-.40,.64),(.08,.03,.03),(0,s*8,0))
    tube(NAVY,[(-.065,-.515,.42),(0,-.525,.44),(.065,-.515,.42)],.017)
    ball(CREAM,(0,-.44,.20),(.185,.27,.14)); ball(INK,(0,-.70,.245),(.066,.05,.05))
    tube(INK,[(-.07,-.655,.155),(-.035,-.685,.13),(0,-.695,.15),(.035,-.685,.13),(.07,-.655,.155)],.009)
    root=body

def django():
    box(BRAND,(-.15,-.56,.13),(.26,.24,.26)); box(SKY,(.15,-.56,.13),(.26,.24,.26)); box(WHITE,(0,-.56,.39),(.26,.24,.26),(0,0,10))
def security():
    box(SKY,(0,-.56,.36),(.46,.2,.36),bev=.07); tube(WHITE,[(-.14,-.56,.5),(-.14,-.56,.62),(0,-.56,.76),(.14,-.56,.62),(.14,-.56,.5)],.038)
    ball(INK,(0,-.665,.40),(.045,.02,.045)); box(INK,(0,-.662,.33),(.035,.03,.11),bev=.012)
def issue():
    ring(WHITE,(.05,-.58,.54),.20,.04); o=ball(SKY,(.05,-.57,.54),(.19,.02,.19)); tube(BRAND,[(-.10,-.58,.38),(-.18,-.58,.28),(-.27,-.58,.17)],.05)
def task():
    tube(WHITE,[(-.13,-.57,.17),(-.13,-.57,.45),(-.13,-.57,.72)],.034); tube(WHITE,[(-.13,-.57,.32),(.04,-.57,.40),(.15,-.57,.58)],.034)
    ball(SKY,(-.13,-.57,.15),(.09,)*3); ball(SKY,(-.13,-.57,.72),(.09,)*3); ball(BRAND,(.16,-.57,.62),(.09,)*3)
def changelog():
    lathe(WHITE,[(.075,0),(.085,.05),(.12,.2),(.22,.38),(.25,.42),(.21,.41),(.05,.2)],(-.13,-.60,.47),(1.15,)*3,(0,62,-28))
    lathe(BRAND,[(0,0),(.09,.0),(.10,.04),(.10,.10),(0,.12)],(-.20,-.565,.435),(1.1,)*3,(0,62,-28)); tube(BRAND,[(-.05,-.62,.46),(-.03,-.62,.36),(-.02,-.62,.27)],.04)
def release():
    lathe(WHITE,[(0,.0),(.10,.0),(.15,.18),(.14,.40),(.07,.60),(0,.68)],(0,-.58,.18)); lathe(SKY,[(.115,.0),(.075,.13),(0,.21)],(0,-.58,.655))
    ring(BRAND,(0,-.725,.50),.05,.018); ball(SKY,(0,-.72,.50),(.045,.02,.045))
    for a in (-1,1): box(MID,(a*.16,-.58,.24),(.12,.05,.2),(0,a*22,0),.02)
    ball(FUR,(0,-.58,.13),(.07,.07,.10))
def docs():
    from mathutils import Euler
    for s in (-1,1):
        e=Euler((math.radians(-18),0,math.radians(-s*20)))
        def at(x,y,z): v=e.to_matrix()@Vector((s*x,y,z)); return (v.x,v.y-.60,v.z+.46)
        rot=(-18,0,-s*20)
        box(NAVY,at(.19,.03,0),(.40,.045,.48),rot,.02); box(WHITE,at(.18,-.01,.005),(.35,.05,.43),rot,.02)
        for k in range(4): box(SKY,at(.18,-.037,.13-.085*k),(.24 if k<3 else .15,.012,.026),rot,.005)
team=[(MID,django,3,8),(NAVY,security,0,5),(SKY,issue,-4,4),(BRAND,task,0,0),(SKY,changelog,4,-4),(NAVY,release,-3,-5),(MID,docs,0,-8)]
GAP=1.68
for i,(shirt,prop,tilt,turn) in enumerate(team):
    fennec((i-3)*GAP,shirt,tilt,turn); prop()

bpy.ops.mesh.primitive_plane_add(size=80); bpy.context.object.is_shadow_catcher=True
def area(loc,size,e):
    l=bpy.data.lights.new('a','AREA'); l.energy=e; l.size=size; o=bpy.data.objects.new('a',l); o.location=loc; sc.collection.objects.link(o)
    o.rotation_euler=(Vector((0,0,.8))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-7,-8,9),6,1180); area((8,-7,5),8,330)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(1,1,1,1); bg.inputs[1].default_value=.55
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=12.0; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
co.location=(0,-14,3.1); co.rotation_euler=(Vector((0,0,1.12))-co.location).to_track_quat('-Z','Y').to_euler()
r=sc.render; r.engine='CYCLES'; r.resolution_x=W; r.resolution_y=int(W*.27); r.film_transparent=True; r.filepath=out
r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGBA'; sc.view_settings.view_transform='Standard'
sc.cycles.samples=S; sc.cycles.use_denoising=True; sc.cycles.max_bounces=5; r.threads_mode='FIXED'; r.threads=10
t=time.time(); bpy.ops.render.render(write_still=True); print('render s',round(time.time()-t,1))
