"""Panda Cartesian control. Only actuator setpoints change during motion."""
from math import hypot, atan2, degrees, pi, sin, cos
from functools import lru_cache
import numpy as np
import mujoco as mj
from scene import HOME, xml

from curriculum import TASKS, PRECISION
LIMITS = ((-210,210),(-195,195),(17,300),(-105,105))
UNITS = np.array([1000,1000,1000,180/pi])


@lru_cache(maxsize=5)
def model(task):
    if task not in TASKS:
        raise ValueError("과제를 선택하세요.")
    return mj.MjModel.from_xml_string(xml(task))


def command(values):
    if not isinstance(values,list) or len(values) != 4 or any(
        type(v) not in (float,int) or not low <= v <= high for v,(low,high) in zip(values,LIMITS)
    ):
        raise ValueError("이동 범위와 입력값을 확인하세요.")
    return np.array(values,dtype=float) / UNITS


class Lab:
    def __init__(self,task,seed=None):
        self.task = task
        if task not in TASKS:
            raise ValueError("과제를 선택하세요.")
        # Only unseeded models are cached. Seeded models belong to this
        # instance, so a session cannot mutate a later session's model.
        self.m = model(task) if seed is None else mj.MjModel.from_xml_string(xml(task, seed))
        self.d = mj.MjData(self.m)
        self.ik = mj.MjData(self.m)
        self.jac = np.zeros((6,self.m.nv))
        self.reset()

    def solve(self, pose, seed):
        """Damped least squares on a separate kinematic state, with joint limits."""
        q = self.ik.qpos[:7]
        q[:] = seed
        site = self.ik.site("tcp")
        yaw = pose[3]
        goal = np.array([[-sin(yaw),cos(yaw),0],[cos(yaw),sin(yaw),0],[0,0,-1]])
        bounds = self.m.jnt_range[:7]
        for _ in range(60):
            mj.mj_fwdPosition(self.m,self.ik)
            r = goal @ site.xmat.reshape(3,3).T
            err = np.array([*(pose[:3]-site.xpos), (r[2,1]-r[1,2])/2,
                            (r[0,2]-r[2,0])/2, (r[1,0]-r[0,1])/2])
            if np.linalg.norm(err)<.00003 and r.trace()>2.99:
                return q.copy()
            mj.mj_jacSite(self.m,self.ik,self.jac[:3],self.jac[3:],site.id)
            j = self.jac[:,:7]
            dq = j.T @ np.linalg.solve(j@j.T + .0001*np.eye(6), err)
            q[:] = np.clip(q+dq/max(1,np.max(abs(dq))/.2), bounds[:,0]+.01,bounds[:,1]-.01)
        raise ValueError("판다의 관절 범위를 벗어났어요. 위치나 회전각을 줄여 보세요.")

    def reset(self):
        self.judge = None
        mj.mj_resetData(self.m,self.d)
        self.pose = np.array(HOME)
        angles = self.solve(self.pose,[0,-.5,0,-2.2,0,1.7,-.7854])
        self.d.qpos[:7] = self.d.ctrl[:7] = angles
        self.d.qpos[7:9] = .04
        self.d.ctrl[7] = 255
        for _ in self.action("wait"):
            pass
        self.d.time = 0
        if self.task in PRECISION:
            from precision_tasks import Judge
            self.judge = Judge(self)
        elif self.task == "store":
            from storage_task import Judge
            self.judge = Judge(self)
        elif self.task == "missing":
            from scoring import NoSubstitution
            self.judge = NoSubstitution(self)

    def action(self,step):
        start = self.pose.copy()
        target = start
        seconds = .38
        if isinstance(step,list):
            target = command(step)
            seconds = max(.18, np.linalg.norm(target[:3]-start[:3])/.215, abs(target[3]-start[3])/2)
        elif step in ("close","open"):
            self.d.ctrl[7] = 0 if step == "close" else 255
        elif step != "wait":
            raise ValueError("허용되지 않은 동작입니다.")
        # Plan before moving so invalid targets cannot leave a partial trajectory.
        dt = self.m.opt.timestep
        n = round(seconds/(dt*5))
        q = self.d.ctrl[:7].copy()
        path = []
        for i in range(1,n+1):
            t = i/n
            p = start + (target-start)*(t*t*(3-2*t))
            if isinstance(step,list):
                q = self.solve(p,q)
            path.append((p,q))
        if isinstance(step,list):
            path.extend([(target,q)]*27)
        for i,(self.pose,angles) in enumerate(path):
            self.d.ctrl[:7] = angles
            if self.judge is None:
                mj.mj_step(self.m,self.d,nstep=5)
            elif self.task == "store":
                mj.mj_step(self.m,self.d,nstep=5)
                self.judge.update(self)
            else:
                for _ in range(5):
                    mj.mj_step(self.m,self.d)
                    self.judge.update(self)
            if i%4 == 3 or i==len(path)-1:
                mj.mj_forward(self.m,self.d)
                yield

    def status(self):
        site = self.d.site("tcp")
        p = np.rint(np.array([*site.xpos,atan2(site.xmat[4],site.xmat[1])])*UNITS).astype(int).tolist()
        gap = round(1000*sum(self.d.qpos[7:9]))
        state = dict(pose=p,gap=max(0,gap),closed=bool(self.d.ctrl[7]==0),seconds=round(self.d.time,2))
        if self.task in ("store","missing"):
            success, reason = self.judge.result(self)
            return dict(**state, success=bool(success), metric=reason, reason=reason)
        reason = ""
        if self.task in ('laptop','cabinet'):
            angle = degrees(self.d.joint("hinge").qpos[0])
            success = 85 <= angle <= 95 if self.task=='laptop' else angle>=70
            metric = f'{angle:.1f}°'
        else:
            obj = self.d.body("item")
            dx,dy,dz = abs(obj.xpos-self.d.body("target").xpos)
            flat = obj.xmat[8]>.985
            if self.task=='pick' or self.task in PRECISION:
                success = dx<.046 and dy<.037 and abs(dz-.033)<.003
            elif self.task=='stack':
                success = max(dx,dy)<.012 and abs(dz-.05)<.003 and flat and abs(self.d.body("target").xpos[2]-.025)<.003
            else:
                success = max(dx,dy)<.009 and abs(dz-.065)<.003 and flat
            success = success and not state["closed"] and np.linalg.norm(obj.cvel)<.06
            if self.task in PRECISION:
                safe, reason = self.judge.result(self)
                success = success and flat and safe
            metric = f'{round(1000*hypot(dx,dy))} mm'
        return dict(**state,success=bool(success),metric=metric,reason=reason or ("done" if success else "goal"))
