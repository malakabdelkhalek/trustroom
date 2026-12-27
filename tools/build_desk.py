"""Renders the desk in Blender: the wood, the light from the window, and the things on it.

Needs: pip install bpy. Usage: python build_desk.py -- 1600 1000 48 OUT.png desk|light|things
"""
import bpy, math, random, sys
from mathutils import Vector
args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
W,H,SPP,OUT=int(args[0]),int(args[1]),int(args[2]),args[3]; MODE=args[4]  # lit, dark or people
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection
def srgb(h):
    h=h.lstrip('#'); v=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return [(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in v]+[1]
def mat(name,col,rough=.7,emit=0,metal=0,noise=0,bump=0,scale=4,coat=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree; b=n.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=srgb(col); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    if coat: b.inputs["Coat Weight"].default_value=coat
    if emit: b.inputs["Emission Color"].default_value=srgb(col); b.inputs["Emission Strength"].default_value=emit
    if noise or bump:
        t=n.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value=scale; t.inputs["Detail"].default_value=9
        g=n.nodes.new("ShaderNodeTexCoord"); mp=n.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value=(1,1,.28)
        n.links.new(g.outputs["Object"],mp.inputs[0]); n.links.new(mp.outputs[0],t.inputs["Vector"])
        if noise:
            r=n.nodes.new("ShaderNodeValToRGB"); c=srgb(col)
            r.color_ramp.elements[0].position=.3; r.color_ramp.elements[0].color=[x*(1-noise) for x in c[:3]]+[1]
            r.color_ramp.elements[1].position=.68; r.color_ramp.elements[1].color=c
            n.links.new(t.outputs["Fac"],r.inputs[0]); n.links.new(r.outputs[0],b.inputs["Base Color"])
        if bump:
            u=n.nodes.new("ShaderNodeBump"); u.inputs["Strength"].default_value=bump; u.inputs["Distance"].default_value=.05
            n.links.new(t.outputs["Fac"],u.inputs["Height"]); n.links.new(u.outputs[0],b.inputs["Normal"])
    return m
M=dict(
 wall=mat("wall","#efe9dc",.85,noise=.16,bump=.25,scale=1.3), stone=mat("stone","#d9bf92",.8,noise=.18,bump=.3,scale=3),
 blue=mat("blue","#1f63b5",.45,noise=.15,scale=3), blued=mat("blued","#164a8c",.5), white=mat("white","#f6f3ea",.7),
 glass=mat("glass","#ff9420",.4,emit=1.9), glass2=mat("glass2","#ffa92e",.4,emit=1.9), curtain=mat("curtain","#d96a18",.9,emit=.8), secret=mat("secret","#fff3b0",.4,emit=5.5), off=mat("off","#17233f",.12,coat=.6),
 inner=mat("inner","#ffd79a",.8), lamp=mat("lamp","#ffa93a",.4,emit=7), iron=mat("iron","#20242e",.45,metal=.7),
 gold=mat("gold","#d9a12c",.28,metal=1), trunk=mat("trunk","#8a5a3a",.9,noise=.4,bump=.8,scale=9), leaf=mat("leaf","#3f7d3f",.55), leafd=mat("leafd","#2c5f35",.6),
 pink=mat("pink","#d42a72",.6), terra=mat("terra","#b9603a",.8,noise=.2), red=mat("red","#c4312b",.55), wood=mat("wood","#8b5a33",.6,noise=.25,scale=6),
 skin=mat("skin","#eebd97",.5), ink=mat("ink","#11131c",.15,coat=1), eye=mat("eye","#ffffff",.15,coat=1), far=mat("far","#e6d9d0",.9,noise=.1), clock=mat("clock","#fff1cf",.5,emit=1.7))
def add(o,m=None,parent=None):
    C.objects.link(o)
    if m: o.data.materials.clear(); o.data.materials.append(M[m] if isinstance(m,str) else m)
    if parent: o.parent=parent
    return o
cache={}
def box(x,y,z,sx,sy,sz,m,bev=.03,parent=None,rot=0):
    k=("b",round(sx,3),round(sy,3),round(sz,3),m if isinstance(m,str) else m.name,bev)
    if k not in cache:
        me=bpy.data.meshes.new("b"); a,b,c=sx/2,sy/2,sz/2
        me.from_pydata([(i*a,j*b,l*c) for i in(-1,1) for j in(-1,1) for l in(-1,1)],[],[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]); me.materials.append(M[m] if isinstance(m,str) else m); cache[k]=me
    o=bpy.data.objects.new("b",cache[k]); o.location=(x,y,z); o.rotation_euler[2]=rot; C.objects.link(o)
    if bev: d=o.modifiers.new("v","BEVEL"); d.width=min(bev,sx/3,sy/3,sz/3); d.segments=3; d.harden_normals=False
    if parent:o.parent=parent
    return o
def lathe(pts,m,x=0,y=0,z=0,seg=48,parent=None,sm=True):
    vs=[];fs=[]
    for r,h in pts:
        for i in range(seg): a=2*math.pi*i/seg; vs.append((r*math.cos(a),r*math.sin(a),h))
    for j in range(len(pts)-1):
        for i in range(seg): fs.append((j*seg+i,j*seg+(i+1)%seg,(j+1)*seg+(i+1)%seg,(j+1)*seg+i))
    if pts[0]!=pts[-1]: fs.append(tuple(reversed(range(seg)))); fs.append(tuple(range((len(pts)-1)*seg,len(pts)*seg)))
    me=bpy.data.meshes.new("l"); me.from_pydata(vs,[],fs); me.materials.append(M[m] if isinstance(m,str) else m)
    if sm: me.shade_smooth()
    o=bpy.data.objects.new("l",me); o.location=(x,y,z); C.objects.link(o); o.parent=parent; return o
def ball(x,y,z,r,m,parent=None,s=(1,1,1)):
    pts=[(max(.001,r*math.sin(math.pi*i/20)),-r*math.cos(math.pi*i/20)) for i in range(21)]
    o=lathe(pts,m,x,y,z,40,parent); o.scale=s; return o
def light(kind,x,y,z,e,col,size=.3,rot=None):
    l=bpy.data.lights.new("l",kind); l.energy=e; l.color=srgb(col)[:3]
    if kind=="AREA": l.size=size
    elif kind=="SUN": l.angle=size
    else: l.shadow_soft_size=size
    o=bpy.data.objects.new("l",l); o.location=(x,y,z); 
    if rot:o.rotation_euler=rot
    C.objects.link(o); return o

random.seed(7); X=lambda px:(px-800)/100; Y=lambda py:(500-py)/100   # 100 px = 1 unit, seen from above
def wood():
    m=bpy.data.materials.new("wood2"); m.use_nodes=True; n=m.node_tree; b=n.nodes["Principled BSDF"]; L=n.links.new
    g=n.nodes.new("ShaderNodeTexCoord"); mp=n.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value=(.16,1.5,1); L(g.outputs["Object"],mp.inputs[0])
    a=n.nodes.new("ShaderNodeTexNoise"); a.inputs["Scale"].default_value=2.2; a.inputs["Detail"].default_value=12; a.inputs["Distortion"].default_value=1.1; L(mp.outputs[0],a.inputs["Vector"])
    mp2=n.nodes.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value=(.5,26,1); L(g.outputs["Object"],mp2.inputs[0]); f=n.nodes.new("ShaderNodeTexNoise"); f.inputs["Scale"].default_value=3; f.inputs["Detail"].default_value=8; L(mp2.outputs[0],f.inputs["Vector"])
    r=n.nodes.new("ShaderNodeValToRGB"); e=r.color_ramp.elements; e[0].position=.3; e[0].color=srgb("#8a5a34"); e[1].position=.72; e[1].color=srgb("#c08a56"); q=e.new(.5); q.color=srgb("#a87244"); L(a.outputs["Fac"],r.inputs[0])
    mx=n.nodes.new("ShaderNodeMixRGB"); mx.blend_type="MULTIPLY"; mx.inputs[0].default_value=.55; L(r.outputs[0],mx.inputs[1]); r2=n.nodes.new("ShaderNodeValToRGB"); r2.color_ramp.elements[0].position=.36; r2.color_ramp.elements[0].color=(.35,.3,.27,1); r2.color_ramp.elements[1].position=.52; L(f.outputs["Fac"],r2.inputs[0]); L(r2.outputs[0],mx.inputs[2]); L(mx.outputs[0],b.inputs["Base Color"])
    bu=n.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value=.22; bu.inputs["Distance"].default_value=.02; L(f.outputs["Fac"],bu.inputs["Height"]); L(bu.outputs[0],b.inputs["Normal"]); b.inputs["Roughness"].default_value=.42; return m
def plane(m,z=0):
    me=bpy.data.meshes.new("g"); me.from_pydata([(-20,-14,z),(20,-14,z),(20,14,z),(-20,14,z)],[],[(0,1,2,3)]); me.materials.append(m); o=bpy.data.objects.new("g",me); C.objects.link(o); return o
if MODE=="desk":
    plane(wood())
    for y in(-3.35,1.55): box(0,y,0,40,.018,.01,mat("gap","#2d1a0d",.9),0)
elif MODE=="light": plane(mat("paper","#ffffff",1))
else:
    p=plane(mat("sc","#ffffff",1)); p.is_shadow_catcher=True
    def glassm(n,col,rough=0,ior=1.45):
        m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=srgb(col); b.inputs["Transmission Weight"].default_value=1; b.inputs["Roughness"].default_value=rough; b.inputs["IOR"].default_value=ior; return m
    # glass of mint tea on a small plate
    x,y=X(1497),Y(870); lathe([(.001,.03),(.78,.03),(.98,.12),(1.0,.15),(.97,.16),(.76,.08),(.001,.07)],mat("plate","#f5f2ea",.2,coat=1),x,y,0,72); lathe([(.93,.135),(.985,.16),(.985,.17),(.93,.145),(.93,.135)],mat("rim","#2b62ad",.3),x,y,0,72); lathe([(.68,.085),(.72,.085),(.72,.095),(.68,.095),(.68,.085)],mat("rim2","#2b62ad",.3),x,y,0,72)
    lathe([(.4,.08),(.42,.1),(.52,1.45),(.54,1.47),(.5,1.47),(.385,.17),(.001,.16)],glassm("gl","#ffffff"),x,y,0,72); lathe([(.38,.18),(.485,1.22),(.001,1.22)],mat("tea","#d9862a",.05,coat=1),x,y,0,72)
    gr=mat("mint","#3f8f3c",.5,noise=.3); 
    for k in range(7):
        a=k*.95; r=.12+.05*(k%3); c=(x+r*math.cos(a),y+r*math.sin(a),1.24+.03*k); vs=[];fs=[]
        for t in range(9):
            u=t/8; w=.095*math.sin(math.pi*min(1,u*.93+.07)); cx=c[0]+math.cos(a)*u*.3; cy=c[1]+math.sin(a)*u*.3; z=c[2]+.05*math.sin(u*3)
            vs+=[(cx-math.sin(a)*w,cy+math.cos(a)*w,z+.03),(cx,cy,z),(cx+math.sin(a)*w,cy-math.cos(a)*w,z+.03)]
        for t in range(8): i=t*3; fs+=[(i,i+1,i+4,i+3),(i+1,i+2,i+5,i+4)]
        me=bpy.data.meshes.new("l"); me.from_pydata(vs,[],fs); me.materials.append(gr); me.shade_smooth(); C.objects.link(bpy.data.objects.new("l",me))
    def stick(px,py,rot,parts,z):
        e=bpy.data.objects.new("e",None); C.objects.link(e); e.location=(X(px),Y(py),z); e.rotation_euler=(0,math.pi/2,rot)
        for pts,m in parts: lathe(pts,m,parent=e,seg=36)
    redp=mat("rp","#c3201c",.25,coat=1); wh=mat("whp","#f4f2ee",.3,coat=1); met=mat("met","#c9ccd1",.22,metal=1)
    stick(596,856,.36,[([(.001,-1.55),(.02,-1.53),(.03,-1.45)],met),([(.03,-1.45),(.085,-1.2),(.1,-1.1),(.1,.75)],wh),([(.112,.7),(.115,1.5),(.1,1.56),(.001,1.57)],redp),([(.103,-1.1),(.108,-1.05),(.108,-.7),(.103,-.65)],redp)],.115)
    stick(572,936,.12,[([(.001,-1.5),(.018,-1.42)],mat("lead","#222222",.5)),([(.018,-1.42),(.075,-1.17)],mat("bare","#e3bd8b",.8)),([(.078,-1.17),(.078,1.2)],mat("yel","#d9a21c",.4,coat=.5)),([(.082,1.2),(.082,1.36)],met),([(.074,1.36),(.074,1.52),(.05,1.56),(.001,1.57)],mat("er","#d98a86",.8))],.08)
    # rubber stamp, standing
    x,y=X(1150),Y(900); box(x,y,.12,1.15,.6,.2,mat("rub","#7a1f1b",.8),.04,rot=.3); box(x,y,.32,1.2,.66,.24,"wood",.06,rot=.3); lathe([(.12,.4),(.1,.62),(.15,.85),(.23,1.05),(.24,1.2),(.17,1.36),(.001,1.42)],mat("knob","#3b2115",.25,coat=1),x,y,0,48)
    # paper clips
    def clip(px,py,rot,z=.02):
        P=[(-.3,.09),(.24,.09),(.3,.0),(.24,-.09),(-.2,-.09),(-.25,-.02),(-.2,.045),(.16,.045)]; cu=bpy.data.curves.new("c","CURVE"); cu.dimensions="3D"; cu.bevel_depth=.013; sp=cu.splines.new("NURBS"); sp.points.add(len(P)-1); sp.use_endpoint_u=True; sp.order_u=3
        for k,(a,b) in enumerate(P): sp.points[k].co=(a,b,0,1)
        o=bpy.data.objects.new("c",cu); cu.materials.append(met); o.location=(X(px),Y(py),z); o.rotation_euler[2]=rot; C.objects.link(o)
    clip(1330,962,.6); clip(1372,935,-.5)
# late-morning sun through a window, which is out of the picture
w=bpy.data.worlds.new("w"); S.world=w; w.use_nodes=True; bg=w.node_tree.nodes["Background"]; bg.inputs[0].default_value=srgb("#cfdcec"); bg.inputs[1].default_value=1.0
sun=light("SUN",0,0,30,2.7,"#ffe9cc",.05); d=Vector((-.62,.5,1.0)); sun.rotation_euler=d.to_track_quat("Z","Y").to_euler()
blk=mat("blk","#ffffff",1); H0=9
TILT=.3
def bar(x0,y0,x1,y1):
    cx,cy=(x0+x1)/2,(y0+y1)/2; o=box(cx*math.cos(TILT)-cy*math.sin(TILT)+d.x*H0,cx*math.sin(TILT)+cy*math.cos(TILT)+d.y*H0,H0,abs(x1-x0),abs(y1-y0),.05,blk,0,rot=TILT); o.visible_camera=False; o.visible_diffuse=False; o.visible_glossy=False; o.visible_transmission=False
if MODE!="things": bar(-40,7.2,40,40); bar(-40,-40,40,-5.6); bar(-1.9,-30,-1.45,30); bar(5.2,-30,5.65,30); bar(-9.0,-30,-8.55,30); bar(-30,1.9,30,2.3)
cam=bpy.data.cameras.new("c"); cam.type="ORTHO"; cam.ortho_scale=16; o=bpy.data.objects.new("c",cam); C.objects.link(o); S.camera=o; o.location=(0,0,20)
S.render.engine="CYCLES"; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.max_bounces=8; S.cycles.use_adaptive_sampling=True; S.cycles.adaptive_threshold=.02
S.render.resolution_x=W; S.render.resolution_y=H; S.view_settings.view_transform="Standard"; S.view_settings.exposure=-.42; S.render.image_settings.file_format="PNG"
if MODE=="things": S.render.film_transparent=True; S.render.image_settings.color_mode="RGBA"
S.render.filepath=OUT; bpy.ops.render.render(write_still=True)
