"""Models the school and its characters in Blender. See build_school.sh for how to run it."""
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
def arch(x,y,z,w,h,d,m,th=0,seg=24,parent=None):
    """arched slab (th=0) or arched frame of thickness th"""
    def outline(r,hh): return [(-r,0)]+[(-r*math.cos(math.pi*i/seg),hh+r*math.sin(math.pi*i/seg)) for i in range(seg+1)]+[(r,0)]
    A=outline(w/2,h-w/2); vs=[];fs=[]
    if not th:
        n=len(A); vs=[(p,-d/2,q) for p,q in A]+[(p,d/2,q) for p,q in A]; fs=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    else:
        B=outline(w/2+th,h-w/2); n=len(A); vs=[(p,yy,q) for yy in(-d/2,d/2) for P in(A,B) for p,q in P]
        for i in range(n-1): fs+= [(i,i+1,n+i+1,n+i),(2*n+i,3*n+i,3*n+i+1,2*n+i+1),(i,2*n+i,2*n+i+1,i+1),(n+i,n+i+1,3*n+i+1,3*n+i)]
    me=bpy.data.meshes.new("a"); me.from_pydata(vs,[],fs); me.update(); me.materials.append(M[m] if isinstance(m,str) else m)
    o=bpy.data.objects.new("a",me); o.location=(x,y,z); C.objects.link(o); o.parent=parent
    return o
def light(kind,x,y,z,e,col,size=.3,rot=None):
    l=bpy.data.lights.new("l",kind); l.energy=e; l.color=srgb(col)[:3]
    if kind=="AREA": l.size=size
    elif kind=="SUN": l.angle=size
    else: l.shadow_soft_size=size
    o=bpy.data.objects.new("l",l); o.location=(x,y,z); 
    if rot:o.rotation_euler=rot
    C.objects.link(o); return o

# ---------- school. y=0 is the front wall, -y is towards the camera
P=1.42; FL=2.45; BASE=4.5
def wallbox(x0,x1,z0,z1,y=0,d=5): box((x0+x1)/2,y+d/2,(z0+z1)/2,x1-x0,d,z1-z0,"wall",.05)
wallbox(-21.6,-7.4,BASE-.35,BASE+4*FL+.2); wallbox(7.4,21.6,BASE-.35,BASE+4*FL+.2); wallbox(-7.4,7.4,BASE-.35,BASE+4*FL+3.1,-.7,5.7)
top=BASE+4*FL
for x0,x1 in((-21.9,-7.4),(7.4,21.9)):
    box((x0+x1)/2,2.2,top+.32,x1-x0,5.3,.32,"stone",.06); box((x0+x1)/2,-.02,top+.02,x1-x0-.3,.3,.16,"white",.03)
    box((x0+x1)/2,-.05,BASE-.25,x1-x0,.4,.3,"stone",.06)
box(0,1.6,top+3.2,15.4,6.2,.34,"stone",.06); box(0,-.85,BASE-.25,15.1,.4,.3,"stone",.06); box(0,-.75,top+.35,15,.24,.18,"stone",.04)
# zellige band under the cornice of the centre
for i in range(30):
    for j in range(2): box(-7.0+i*.482,-.73,top+2.55+j*.22,.44,.06,.19,random.choice(["blue","blued","white","blue","gold"]),.01)
wins=[]
def window(x,z,y,lit,big=1):
    w,h=.66,1.18
    box(x,y-.02,z,w+.26,.2,h+.26,"stone",.03); g=box(x,y-.10,z,w,.1,h,random.choice(["glass","glass","glass2"]) if lit else "off",0)
    box(x,y-.17,z,.045,.05,h,"blue",.008); box(x,y-.17,z+.14,w,.05,.045,"blue",.008); box(x,y-.17,z-.24,w,.05,.035,"blue",.008)
    if lit and random.random()<.35: box(x+random.choice([-1,1])*w*.32,y-.155,z,w*.3,.01,h*.96,"curtain",0)
    for s in(-1,1):
        o=box(x+s*(w/2+.17),y-.14,z,.235,.05,h+.06,"blue",.012); 
        for k in range(6): box(x+s*(w/2+.17),y-.175,z-h/2+.14+k*.18,.17,.02,.085,"blued",.006)
    box(x,y-.16,z-h/2-.16,w+.42,.3,.09,"stone",.02); wins.append((x,z))
dark=set(range(120)) if MODE=='dark' else set()
n=0
for f in range(4):
    for c in range(30):
        x=(c-14.5)*P; y=-.7 if abs(x)<7.2 else 0
        window(x,BASE+.95+f*FL,y,n not in dark); n+=1
for c in range(10): # attic row: shutters that open only for the secret students
    x=(-1 if c<5 else 1)*(1.92+(4-c if c<5 else c-5)*1.2); z=top+1.5; wins.append((x,z))
    box(x,-.72,z,.94,.2,1.36,"stone",.03)
    if MODE=="lit":
        box(x,-.8,z,.68,.08,1.1,"secret",.0); box(x,-.86,z,.04,.05,1.1,"blue",.008); box(x,-.86,z+.1,.68,.05,.04,"blue",.008)
    else:
        box(x,-.8,z,.68,.08,1.1,"blue",.02)
        for k in range(7): box(x,-.85,z-.42+k*.14,.56,.03,.075,"blued",.006)
# clock
o=lathe([(1.02,0),(1.02,.2),(.9,.26)],"stone",0,-.72,top+1.55,64); o.rotation_euler[0]=math.pi/2
o=lathe([(.86,0),(.86,.3)],"clock",0,-.72,top+1.55,64); o.rotation_euler[0]=math.pi/2
box(0,-1.05,top+1.83,.07,.03,.6,"ink",.01); q=box(-.2,-1.05,top+1.44,.09,.03,.46,"ink",.01); q.rotation_euler[1]=1.05
for i in range(12): a=i*math.pi/6; box(.72*math.sin(a),-1.04,top+1.55+.72*math.cos(a),.05,.02,.05,"ink",0)
# bell tower
box(0,1,top+4.15,3,2.4,1.6,"wall",.05); box(0,1,top+5,3.4,2.8,.2,"stone",.04)
for x in(-1.1,1.1): box(x,1,top+6.1,.5,1.8,2.1,"wall",.04)
arch(0,.0,top+5.1,1.7,2.0,.3,"stone",.25); box(0,1,top+7.3,3.3,2.7,.26,"stone",.05)
lathe([(1.45,0),(1.4,.35),(1.15,.85),(.7,1.25),(.2,1.5),(.06,1.75),(.05,2.2),(.001,2.25)],"blue",0,1,top+7.4,56)
lathe([(.001,.95),(.16,.93),(.26,.75),(.32,.4),(.44,.1),(.5,0)],"gold",0,.6,top+5.45,40); light("POINT",0,-.2,top+5.9,60,"#ffb660",.2)
# ground floor arcade
wallbox(-21.6,21.6,0,BASE-.3,2.4,2.6)
box(0,1.6,.1,43.6,4.6,.2,"stone",.04)
for i in range(15):
    x=(i-7)*2.86; c=abs(x)<7.4; y=-.55 if c else .15
    if i==7: continue
    arch(x,y,.2,2.05,3.75,.75,"stone",.13)
    light("POINT",x,1.3,3.0,34,"#ffad55",.25); box(x,1.3,3.45,.22,.22,.34,"lamp",.04)
    for s in(-1,1): box(x+s*1.24,y,2.1,.42,.7,4.2,"wall",.04)
    # spandrel above each arch
    for k in range(24):
        a=math.pi*(k+.5)/24; hh=2.725+1.15*math.sin(a)+.02; xx=-1.15*math.cos(a); box(x+xx,y,(hh+BASE-.2)/2,.17,.68,BASE-.2-hh,"wall",0)
    if i%2: # classroom doors inside the arcade
        arch(x,2.36,.2,1.15,2.7,.1,"blue"); arch(x,2.33,.2,1.15,2.7,.12,"stone",.1)
    else: box(x,2.36,1.9,1.25,.08,1.25,"glass2",0); box(x,2.33,1.9,.06,.08,1.25,"blue",0); box(x,2.33,1.9,1.25,.08,.06,"blue",0)
# main door
box(0,-.35,2.2,4.0,1.1,4.4,"stone",.06); arch(0,-.93,.45,2.5,3.6,.12,"blue"); arch(0,-.98,.45,2.5,3.6,.2,"white",.16)
box(0,-1.02,2.05,.05,.06,3.2,"blued",0)
for s in(-1,1):
    for a in range(3):
        for b in range(6):
            if abs(.22+a*.33)<1.1: ball(s*(.22+a*.33),-1.0,.8+b*.43,.045,"gold")
    ring=lathe([(.13,0),(.16,.03),(.13,.06),(.10,.03),(.13,0)],"gold",s*.2,-1.06,1.75,24); ring.rotation_euler[0]=math.pi/2
    box(s*1.75,-1.15,3.2,.3,.3,.55,"lamp",.05); box(s*1.75,-1.15,3.52,.4,.4,.08,"iron",.02); light("POINT",s*1.75,-1.6,3.1,70,"#ffb35c",.2)
for i in range(3): box(0,-1.6-i*.32,.35-i*.13,5.2+i*.7,1.6,.16,"stone",.03)
# sign
cu=bpy.data.curves.new("t","FONT"); cu.body="SCHOOL"; cu.size=.62; cu.extrude=.03; cu.align_x="CENTER"; cu.align_y="CENTER"; cu.space_character=1.25
# ---------- courtyard
g=mat("tiles","#b9aa93",.32,noise=.25,bump=.1,scale=2)
nt=g.node_tree; b=nt.nodes["Principled BSDF"]; br=nt.nodes.new("ShaderNodeTexBrick"); br.offset=0; br.inputs["Scale"].default_value=1; br.inputs["Brick Width"].default_value=1.1; br.inputs["Row Height"].default_value=1.1; br.inputs["Mortar Size"].default_value=.018
br.inputs["Color1"].default_value=srgb("#c5b59c"); br.inputs["Color2"].default_value=srgb("#ab9b86"); br.inputs["Mortar"].default_value=srgb("#6f665b")
tc=nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"],br.inputs["Vector"]); nt.links.new(br.outputs[0],b.inputs["Base Color"])
me=bpy.data.meshes.new("g"); me.from_pydata([(-90,-60,0),(90,-60,0),(90,60,0),(-90,60,0)],[],[(0,1,2,3)]); me.materials.append(g); C.objects.link(bpy.data.objects.new("g",me))
# leaves
def leafcloud(cx,cy,cz,rx,ry,rz,n,ms,size=.13):
    for m in ms:
        vs=[];fs=[]
        for i in range(n//len(ms)):
            u=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized()*random.uniform(.72,1)
            p=Vector((cx+u.x*rx,cy+u.y*ry,cz+u.z*rz)); a=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized(); q=a.orthogonal().normalized(); s=size*random.uniform(.6,1.25)
            k=len(vs); vs+=[p-a*s,p+q*s*.55,p+a*s,p-q*s*.55]; fs.append((k,k+1,k+2,k+3))
        me=bpy.data.meshes.new("lf"); me.from_pydata(vs,[],fs); me.materials.append(M[m]); C.objects.link(bpy.data.objects.new("lf",me))
def palm(x,y,h,s=1):
    pts=[(.32*s-.12*s*i/12+(.035 if i%2 else 0),h*i/12) for i in range(13)]; lathe(pts,"trunk",x,y,0,20)
    for i in range(24):
        a=i*2*math.pi/24+random.random()*.2; up=random.uniform(.2,1.15); L=random.uniform(3,3.9)*s; vs=[];fs=[]
        for t in range(46):
            u=t/45; r=L*u; z=h+up*r*.95-r*r*.2/s; c=Vector((x+math.cos(a)*r,y+math.sin(a)*r,z)); side=Vector((-math.sin(a),math.cos(a),0)); w=.95*s*math.sin(math.pi*min(1,.12+u*.88))
            for sd in(-1,1):
                k=len(vs); d=Vector((math.cos(a),math.sin(a),-.3))*.16*s; vs+=[c,c+d*.75,c+side*sd*w+d*1.4+Vector((0,0,-.32*w))]; fs.append((k,k+1,k+2))
        me=bpy.data.meshes.new("p"); me.from_pydata(vs,[],fs); me.materials.append(M["leaf" if i%3 else "leafd"]); C.objects.link(bpy.data.objects.new("p",me))
palm(-24.2,-2.2,11.5,1.35); palm(24.6,-1.5,12.6,1.35); palm(-27.5,3,9,1.1); palm(28,2.5,9.5,1.1)
for x in(-20.2,20.3):
    leafcloud(x,-.7,3.15,1.55,1.2,1.75,5600,["pink","pink","pink","leafd"],.15); lathe([(.55,0),(.75,.9),(.82,.95),(.82,1.08),(.6,1.08)],"terra",x,-1.2,0)
for x in(-3.6,3.6,-9.6,9.6):
    lathe([(.36,0),(.52,.62),(.58,.66),(.58,.78),(.4,.78)],"terra",x,-1.9,0); leafcloud(x,-1.9,1.35,.62,.6,.68,1500,["leaf","leafd"],.12)
for x in(-13.2,13.2):
    lathe([(.3,0),(.26,.12),(.09,.3),(.07,4.7),(.12,4.8)],"iron",x,-4.4,0,24); box(x,-4.4,5.15,.44,.44,.62,"lamp",.06); lathe([(.42,0),(.3,.2),(.05,.42)],"iron",x,-4.4,5.46,24); light("POINT",x,-5,5.1,420,"#ffb765",.3)
def bench(x,y,r):
    for k in range(4): o=box(x,y-.0+k*.17-.25,.72,2.5,.13,.07,"blue",.02,rot=r)
    for s in(-1,1): box(x+s*.95,y,.35,.1,.6,.7,"iron",.02)
bench(-15.8,-2.9,0); bench(16,-2.9,0)
ball(17.9,-4.6,.36,.36,"white")
for i in range(9):
    a=Vector((random.gauss(0,1),-abs(random.gauss(0,1))-.4,random.gauss(0,1))).normalized()*.335; ball(17.9+a.x,-4.6+a.y,.36+a.z,.085,"ink",s=(1,1,1))
# city behind
for i in range(26):
    x=random.uniform(-62,62); h=random.uniform(5,13); y=random.uniform(16,34); box(x,y,h/2,random.uniform(5,9),5,h,"far",.05)
    for k in range(random.randint(4,8)): box(x+random.uniform(-2,2),y-2.53,random.uniform(2,h-1),.6,.06,.8,"glass2",0)
box(-31,30,10,3.2,3.2,20,"far",.05); box(-31,30,20.2,4,4,.5,"far",.05); box(-31,30,22,1.9,1.9,3.5,"far",.05); lathe([(1.2,0),(1.1,.6),(.5,1.5),(.05,2.1),(.04,3)],"leafd",-31,30,23.7)
# ---------- people
from mathutils import Euler
def person(col,hat,turn=0,mouth="smile",eyes="open",arm="down"):
    e=bpy.data.objects.new("e",None); C.objects.link(e); e.rotation_euler[2]=turn
    cl=mat("cl"+hat,col,.8,noise=.12,bump=.35,scale=14); cd=mat("cd"+hat,col,.85); hood=hat in("hood","hood2","fan")
    lathe([(.02,0),(.6,0),(.64,.05),(.62,.14),(.53,.5),(.43,.85),(.36,1.08),(.27,1.24),(.12,1.3)],cl,parent=e)
    lathe([(.645,.02),(.66,.05),(.65,.10),(.635,.12)],"gold",parent=e)
    H=bpy.data.objects.new("H",None); C.objects.link(H); H.parent=e
    if mouth=="sad": H.rotation_euler[0]=.16
    ball(0,0,1.62,.42,"skin",H,(1,.95,.96))
    lathe([(.24,0),(.33,.03),(.36,.1),(.33,.17),(.24,.2)],"red" if not hood else cd,0,0,1.18,parent=e); box(.2,-.3,1.05,.13,.06,.34,"red" if not hood else cd,.03,e,.15)
    look=.02*(1 if turn>0 else -1 if turn<0 else 0)
    for sx in(-1,1):
        if eyes=="open":
            ball(sx*.145,-.355,1.66,.105,"eye",H,(1,.55,1.12)); ball(sx*.135+look,-.415,1.66,.055,"ink",H,(1,.5,1.1)); ball(sx*.115+look,-.445,1.69,.016,"eye",H)
        else: curve(H,[(sx*.145+.085*math.cos(a),-.425,1.655+(-1 if eyes=="blink" else 1)*.045*math.sin(a)) for a in [math.pi*k/10 for k in range(11)]],.013)
        if mouth in("sad","open") or hat in("hood","hood2"):
            t=(.34 if mouth=="sad" else -.36 if hood else .1)*sx
            b_=box(sx*.15,-.425,1.85 if not hood else 1.8,.16,.03,.032,"ink",.01,H); b_.rotation_euler[1]=t
        ball(sx*.42,-.02,1.6,.075,"skin",H,(.5,1,1.2)); ball(sx*.27,-.33,1.52,.062,mat("ch"+hat,"#e58a74",.7),H,(1,.3,.7))
        rot=Euler((2.15,0,.16)) if sx>0 else Euler({"down":(2.55 if hat not in("cap","tall") else 1.95,0,-.16),"up":(.75,-.75,0),"both":(.35,-.95,0)}[arm])
        a=lathe([(.03,0),(.11,.02),(.135,.22),(.12,.5),(.09,.57),(.02,.58)],cl,sx*.34,-.05,1.12,24,e); a.rotation_euler=rot
        v=rot.to_matrix()@Vector((0,0,.62)); hx,hy,hz=sx*.36+v.x,-.05+v.y,1.12+v.z; ball(hx,hy,hz,.095,"skin",e)
        if sx<0 and hat=="cap":
            q=lathe([(.085,0),(.085,.92)],"white",0,0,0,20,e); q.rotation_euler=(0,1.25,0); q.location=(hx-.4,hy-.08,hz-.12)
        if sx<0 and hat=="tall":
            q=lathe([(.17,0),(.2,.02),(.17,.05),(.15,.02),(.17,0)],"gold",hx,hy-.08,hz+.3,30,e); q.rotation_euler[0]=math.pi/2; box(hx,hy-.06,hz+.04,.05,.05,.3,"wood",.01,e)
    ball(0,-.41,1.575,.045,"skin",H)
    if mouth=="open":
        ball(0,-.375,1.46,.075,"ink",H,(1,.5,.95)); ball(0,-.40,1.435,.045,"red",H,(1,.45,.6))
    else:
        P_=[]
        for k in range(13):
            a=math.radians(200+k*140/12); xx=.1*math.cos(a)
            zz={"smile":.075*math.sin(a),"sad":-.07-.06*math.sin(a),"smirk":-.03+.085*(k/12)**2,"happy":.1*math.sin(a)}[mouth]
            P_.append((xx,-math.sqrt(max(0,.40**2-xx**2))-.004,1.50+zz))
        curve(H,P_,.013 if mouth!="happy" else .018)
    hair=mat("hair"+hat,{"bun":"#3b221c","glass":"#6b3a1e","cap":"#a3512a","tall":"#25222a"}.get(hat,"#1c1418"),.6)
    if not hood:
        pts=[(max(.001,.45*math.sin(math.pi*i/20)),.45*math.cos(math.pi*i/20)) for i in range(0,11)][::-1]
        h=lathe(pts,hair,0,.05,1.66,40,H); h.rotation_euler[0]=-.5
    if hat=="bun": ball(0,.1,2.17,.19,hair,H); [ball(sx*.42,-.02,1.48,.03,"gold",H) for sx in(-1,1)]
    if hat=="glass":
        for sx in(-1,1):
            q=lathe([(.125,0),(.145,.02),(.125,.04),(.108,.02),(.125,0)],"ink",sx*.15,-.43,1.66,28,H); q.rotation_euler[0]=math.pi/2
        box(0,-.455,1.67,.08,.025,.025,"ink",0,H); q=ball(.1,-.2,2.05,.2,hair,H,(1.5,.9,.5)); q.rotation_euler[1]=.3
    if hat=="cap":
        pts=[(max(.001,.475*math.sin(math.pi*i/20)),.475*math.cos(math.pi*i/20)) for i in range(0,9)][::-1]
        k=lathe(pts,cl,0,.02,1.72,40,H); k.rotation_euler[0]=-.16; ball(0,-.44,1.93,.3,cd,H,(1,.95,.13)); ball(0,.02,2.2,.045,"gold",H)
    if hat=="tall":
        lathe([(.02,0),(.6,0),(.62,.03),(.6,.06),(.39,.07),(.37,.35),(.41,.72),(.4,.75),(.02,.75)],"ink",0,.03,1.9,48,H).rotation_euler[0]=.06; lathe([(.392,0),(.388,.13)],"gold",0,.03,1.98,48,H)
    if hood:
        pts=[(max(.001,.52*math.sin(math.pi*i/20)),.55*math.cos(math.pi*i/20)) for i in range(0,14)][::-1]
        k=lathe(pts,cl,0,.14,1.68,48,H); k.rotation_euler[0]=-.42; t=lathe([(.2,0),(.12,.2),(.03,.42),(.001,.46)],cl,0,.3,2.08,24,H); t.rotation_euler[0]=-.9
    L=bpy.data.objects.new("L",None); C.objects.link(L); L.parent=e; L.location=(.44,-.63,.3)
    lathe([(.13,0),(.15,.03),(.13,.05)],"iron",0,0,0,20,L); lathe([(.10,.05),(.125,.16),(.10,.29)],"pane",0,0,0,20,L); lathe([(.14,.29),(.15,.31),(.07,.39),(.02,.41)],"iron",0,0,0,20,L)
    q=lathe([(.085,0),(.095,.01),(.085,.02),(.075,.01),(.085,0)],"iron",0,.01,.47,20,L); q.rotation_euler[0]=math.pi/2
def curve(parent,pts,w):
    cu=bpy.data.curves.new("m","CURVE"); cu.dimensions="3D"; cu.bevel_depth=w; cu.bevel_resolution=4; cu.use_fill_caps=True; sp=cu.splines.new("POLY"); sp.points.add(len(pts)-1)
    for k,p_ in enumerate(pts): sp.points[k].co=(*p_,1)
    o=bpy.data.objects.new("m",cu); cu.materials.append(M["ink"]); C.objects.link(o); o.parent=parent
CAST={"Principal":("#7d3f8f","bun"),"Analyst":("#2a6fd1","glass"),"Planner":("#1f9a74","cap"),"Auditor":("#e9e6dd","tall"),"Mallory":("#a8202a","hood"),"Trudy":("#8a4a22","hood2"),"Fan":("#5a5568","fan")}
def poses(name):
    m="smirk" if name in("Mallory","Trudy") else "smile"
    return [dict(turn=t,mouth=q,arm=a) for t in(-.75,0,.75) for q,a in((m,"down"),("open","up"))]+[dict(mouth=m,eyes="blink"),dict(mouth="happy",eyes="joy",arm="both"),dict(mouth="sad")]
if MODE=="people":
    import numpy as np
    for o in list(C.objects): bpy.data.objects.remove(o)
    M["pane"]=mat("pane","#6b5a3c",.25,coat=.8)

# ---------- light, sky, camera
w=bpy.data.worlds.new("w"); S.world=w; w.use_nodes=True; n=w.node_tree; bg=n.nodes["Background"]
tc=n.nodes.new("ShaderNodeTexCoord"); sp=n.nodes.new("ShaderNodeSeparateXYZ"); r=n.nodes.new("ShaderNodeValToRGB"); n.links.new(tc.outputs["Generated"],sp.inputs[0]); n.links.new(sp.outputs["Z"],r.inputs[0])
el=r.color_ramp.elements; el[0].position=0; el[0].color=srgb("#e79a7c"); el[1].position=.42; el[1].color=srgb("#101d4d")
for p,c in((.05,"#c98395"),(.12,"#7f6ba6"),(.22,"#38498f")): q=el.new(p); q.color=srgb(c)
n.links.new(r.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.62
for i in range(16):
    x=(i-7.5)*2.86; light("POINT",x,-1.7 if abs(x)<7.4 else -1.0,BASE+.05,16,"#ff9d45",.15)
light("SUN",0,0,30,.95,"#a9bcff",.12,(math.radians(48),0,math.radians(-34)))
light("AREA",0,-26,13,900,"#9fb1ff",22,(math.radians(66),0,0))
cam=bpy.data.cameras.new("c"); cam.lens=46; cam.shift_y=.103; cam.sensor_width=36; o=bpy.data.objects.new("c",cam); C.objects.link(o); S.camera=o
o.location=(0,-78,6); o.rotation_euler=(math.radians(90),0,0); cam.clip_end=400
S.render.engine="CYCLES"; S.cycles.device="CPU"; S.cycles.samples=SPP; S.cycles.use_adaptive_sampling=True; S.cycles.adaptive_threshold=.03; S.cycles.use_denoising=True
S.cycles.max_bounces=5; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=2; S.cycles.sample_clamp_indirect=4; S.cycles.use_light_tree=True
S.render.resolution_x=W; S.render.resolution_y=H; S.view_settings.view_transform="AgX"; S.view_settings.look="AgX - Medium High Contrast"; S.view_settings.exposure=.35
S.render.image_settings.file_format="PNG"
if MODE!="people":
    from bpy_extras.object_utils import world_to_camera_view as wv
    import json; bpy.context.view_layer.update()
    pos=[wv(S,o,Vector((x,-.7,z))) for x,z in wins]; json.dump([[round(v.x,5),round(1-v.y,5)] for v in pos],open("windows.json","w"))
    S.render.filepath=OUT; bpy.ops.render.render(write_still=True)
else:
    o.data.type="ORTHO"; o.data.shift_y=0; o.data.ortho_scale=3.05; o.location=(0,-20,1.4)
    S.render.film_transparent=True; S.render.image_settings.color_mode="RGBA"
    light("AREA",0,6,5,260,"#ff9d4d",5,(math.radians(-60),0,0)); light("AREA",-5,-7,4,430,"#ffd2a0",4,(math.radians(65),0,math.radians(-35)))
    keep=set(C.objects)
    for name,(col,hat) in CAST.items():
        for k,q in enumerate(poses(name)):
            if name=="Fan" and k not in(2,3,8): continue
            for ob in [ob for ob in C.objects if ob not in keep]: bpy.data.objects.remove(ob)
            cache.clear(); person(col,hat,**q); S.render.filepath=f"{OUT}/{name}_{k}.png"; bpy.ops.render.render(write_still=True)
