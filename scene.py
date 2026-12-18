"""MuJoCo scenes. Coordinates in metres, +Z up, +Y away from the operator."""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from curriculum import PRECISION

HOME = (-.065, 0, .21, 0)
WHITE = ".88 .91 .96"
DARK = ".075 .105 .16"
METAL = ".34 .407 .52"
BLUE = ".085 .325 .94"
GOLD = "1 .55 .04"
RED = ".94 .105 .095"
MINT = ".07 .69 .54"


def vec(vals):
    return " ".join(f"{v:.7g}" for v in vals)


def geom(kind, p, size, color, extra="", contact=False):
    collision = '' if contact else 'contype="0" conaffinity="0" mass="0"'
    return f'<geom type="{kind}" pos="{vec(p)}" size="{vec(size)}" rgba="{color} 1" {collision} {extra}/>'


def box(p, size, color, *args, **kw):
    return geom('box', p, size, color, *args, **kw)


def cyl(p, r, h, color, *args, **kw):
    return geom('cylinder', p, [r,h], color, *args, **kw)


def table():
    s = '<geom type="plane" pos="0 0 -.09" size="0 0 .1" rgba=".76 .8 .865 1"/>'
    s += box((-.09,0,-.045),(.535,.365,.034),METAL)
    s += box((-.09,0,-.021),(.54,.37,.003),DARK)
    s += box((-.09,0,-.009),(.54,.37,.009),".86 .89 .935",contact=True)
    for i in range(-5,6):
        shade = ".69 .735 .81" if i else ".54 .61 .715"
        s += box((i*.05,0,.00005),(.0004,.25,.00005),shade)
        s += box((0,i*.05,.00005),(.25,.0004,.00005),shade)
    for x in (-1,1):
        for y in (-1,1):
            s += box((x*.23,y*.25,.0002),(.02,.0018,.0001),METAL)
            s += box((x*.25,y*.23,.0002),(.0018,.02,.0001),METAL)
            s += cyl((-.09+x*.505,y*.335,.0002),.008,.0003,METAL)
    return s


def block(name, x, y, color):
    s = f'<body name="{name}" pos="{x} {y} .025"><freejoint/>'
    s += box((0,0,0),(.025,)*3,color,'mass=".055"',True)
    return s + '</body>'


def objects(task):
    if task == 'pick':
        s = block('item',-.1,-.05,RED)
        s += '<body name="target" pos=".1 .05 0">'
        s += box((0,0,.004),(.081,.072,.004),BLUE,contact=True)
        s += box((0,0,.008),(.071,.062,.0002),".22 .51 .98")
        for d in (-1,1):
            s += box((0,d*.067,.02),(.081,.005,.02),BLUE,contact=True)
            s += box((d*.076,0,.02),(.005,.062,.02),BLUE,contact=True)
    elif task == 'stack':
        s = block('item',-.1,-.05,RED) + block('target',.1,0,MINT)[:-7]
    elif task == 'peg':
        s = '<body name="item" pos="-.1 -.05 .075"><freejoint/>'
        s += cyl((0,0,-.029),.014,.034,GOLD,'mass=".035" condim="4"',True)
        s += box((0,0,-.063),(.0095,.0095,.002),GOLD,contact=True)
        s += box((0,0,.01),(.02,.02,.02),GOLD,'mass=".03"',True)
        s += '</body><body name="target" pos=".1 .05 0">'
        for d in (-1,1):
            s += box((0,d*.043,.025),(.064,.021,.025),BLUE,contact=True)
            s += box((d*.043,0,.025),(.021,.022,.025),BLUE,contact=True)
            for b in (-1,1):
                s += cyl((d*.05,b*.05,.05),.004,.0002,DARK)
    elif task == 'cabinet':
        s = box((0,.216,.12),(.136,.009,.12),DARK,contact=True)
        for d in (-1,1):
            s += box((d*.128,.162,.12),(.008,.045,.12),METAL,contact=True)
            s += box((0,.162,.12+d*.112),(.12,.045,.008),METAL,contact=True)
        s += box((0,.164,.10),(.12,.042,.005),WHITE,contact=True)
        s += '<body name="door" pos="-.12 .10 0"><joint name="hinge" axis="0 0 -1" range="0 1.85" damping=".05" frictionloss=".035"/>'
        s += box((.12,0,.12),(.12,.009,.117),".42 .65 .98",'mass=".25"',True)
        s += box((.12,-.01,.12),(.109,.002,.106),BLUE)
        for z in [.055,.185]:
            s += cyl((0,-.008,z),.009,.021,DARK)
        s += box((.20,-.031,.13),(.007,.023,.007),DARK,contact=True)
        s += cyl((.20,-.05,.15),.015,.033,GOLD,'mass=".025"',True)
    elif task == 'laptop':
        s = box((0,0,.009),(.144,.1,.009),METAL,contact=True)
        s += box((0,-.059,.018),(.044,.025,.0006),DARK)
        for i in range(12):
            for j in range(5):
                s += box(((i-5.5)*.021,j*.019-.014,.019),(.009,.008,.001),DARK)
        s += '<body name="door" pos="0 .1 .03"><joint name="hinge" axis="-1 0 0" range="0 1.82" damping=".025" frictionloss=".113"/>'
        s += box((0,-.10,0),(.144,.100,.006),DARK,'mass=".052"',True)
        s += box((0,-.10,-.006),(.136,.092,.0002),".13 .41 .88")
        s += box((0,-.1,.006),(.143,.099,.001),METAL)
        s += cyl((0,-.1,.007),.017,.0003,WHITE)
        s += box((0,-.216,0),(.009,.018,.004),DARK,contact=True)
        s += geom("sphere",(0,-.24,0),(.016,),GOLD,'mass=".012"',True)
    else:
        raise ValueError(task)
    return s + '</body>'


def camera(name, pos, target, fovy, ortho=False):
    forward = np.subtract(target,pos)
    x = np.cross(forward,[0,0,1]) if forward[0] or forward[1] else np.array([1,0,0])
    y = np.cross(x,forward)
    return f'<camera name="{name}" pos="{vec(pos)}" xyaxes="{vec([*x,*y])}" fovy="{fovy}" orthographic="{str(ortho).lower()}"/>'


def layout_offsets(task, seed):
    """Small reproducible XY offsets, sampled without changing global RNG state."""
    if seed is None:
        return {}
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer or None")
    rng = np.random.default_rng(seed)
    if task in ('cabinet', 'laptop'):
        return {'assembly': rng.uniform(-.008, .008, 2)}
    # Move the source farther from the home gripper. The displacement is larger
    # than a grasp tolerance, while keeping both objects inside the workspace.
    item = rng.uniform(.025, .035, 2)
    item[0] *= rng.choice((-1, 1))
    item[1] *= -1
    target = rng.uniform(.025, .035, 2) * rng.choice((-1, 1), 2)
    return {'item': item, 'target': target}


def xml(task, seed=None):
    folder = Path(__file__).resolve().parent / "panda"
    robot = ET.parse(folder / "panda.xml").getroot()
    robot.find(".//body[@name='link0']").set("pos","-.44 .055 0")
    hand = robot.find(".//body[@name='hand']")
    ET.SubElement(hand,"site",name="tcp",pos="0 0 .103",size=".001",rgba="0 0 0 0")
    for body in robot.iter("body"):
        body.set("gravcomp","1")
    for g in robot.iter("geom"):
        if g.get("class","").startswith("fingertip"):
            g.attrib.update(friction="3 .01 .001", condim="4", priority="1", solref=".004 1")
    grip = robot.find(".//general[@name='actuator8']")
    grip.attrib.update(gainprm=".31372549", biasprm="0 -2000 -35", forcerange="-25 25")
    scene = ET.fromstring(f'''<mujoco>
    <compiler angle="radian" autolimits="true"/>
    <option timestep=".002" integrator="implicitfast" cone="elliptic" impratio="10" gravity="0 0 -9.81"/>
    <visual>
      <global offwidth="960" offheight="720"/>
      <quality shadowsize="1536" offsamples="2"/>
      <map znear=".01" zfar="12"/>
      <headlight ambient=".40 .40 .42" diffuse=".32 .32 .32" specular=".12 .12 .12"/>
    </visual>
    <default>
      <geom solref=".006 1" friction="1.1 .005 .001" solimp=".95 .99 .001"/>

    </default>
    <worldbody>
      <light pos="-.5 -.55 1.65" dir=".28 .35 -1" diffuse=".45 .44 .42" specular=".2 .2 .2" cutoff="37"/>
      <light pos="1 .25 1" dir="-1 -.25 -1" diffuse=".22 .23 .26" castshadow="false"/>
      {camera('main',(.57,-1.34,1.04),(-.075,0,.225),26)}
      {camera('top',(0,0,1),(0,0,0),33.39848847)}
      {camera('front',(0,-1,.18),(0,0,.18),33.39848847)}
      {table()}
    </worldbody>
    </mujoco>''')
    scene.find("compiler").set("meshdir",str(folder / "assets"))
    scene.find("default").extend(robot.find("default"))
    scene.find("worldbody").extend(robot.find("worldbody"))
    if task in PRECISION:
        import precision_tasks
        content, offsets = precision_tasks.objects(task, seed), {}
    elif task == "store":
        import storage_task
        content, offsets = storage_task.objects(seed), {}
    else:
        base = "pick" if task == "missing" else task
        content, offsets = objects(base), layout_offsets(base, seed)
    task_objects = ET.fromstring(f'<root>{content}</root>')
    for element in task_objects:
        offset = offsets.get('assembly', offsets.get(element.get('name')))
        if offset is not None:
            pos = np.fromstring(element.get('pos', '0 0 0'), sep=' ')
            pos[:2] += offset
            element.set('pos', vec(pos))
    scene.find("worldbody").extend(task_objects)
    for tag in ("asset","tendon","equality","actuator","contact"):
        scene.append(robot.find(tag))
    return ET.tostring(scene,encoding="unicode")
