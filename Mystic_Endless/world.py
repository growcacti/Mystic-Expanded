"""Deterministic endless worlds. No coordinate clamps or finite map rectangles."""
from collections import OrderedDict, deque
import heapq
import math
import random
import pygame as pg

TILE=40
SIDE=24
SPAN=TILE*SIDE
THEMES=('Mystic Halls','Stormwilds','Desert Ruins','Frost Caverns','Ancient Gardens')
V=pg.Vector2


class World:
    def __init__(self,seed,stage):
        self.seed,self.stage=seed,stage
        self.cache=OrderedDict()

    def chunk(self,cx,cy):
        key=(cx,cy)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        rng=random.Random(f'{self.seed}:{self.stage}:{cx}:{cy}')
        theme=(self.stage-1)%5
        floors={(x,y) for x in range(SIDE) for y in range(SIDE)}
        if theme in (0,3):
            floors=set()
            for _ in range(rng.randint(3,5)):
                x,y=rng.randint(2,11),rng.randint(2,11)
                w,h=rng.randint(8,11),rng.randint(8,11)
                floors.update((a,b) for a in range(x,min(x+w,23)) for b in range(y,min(y+h,23)))
        else:
            # Obstacle clusters stay away from chunk boundaries and transit lanes.
            for _ in range(rng.randint(6,11)):
                x,y=rng.randint(3,20),rng.randint(3,20)
                for dx in range(-rng.randint(1,2),rng.randint(1,2)+1):
                    for dy in range(-1,2):
                        if 1<x+dx<22 and 1<y+dy<22:floors.discard((x+dx,y+dy))
        # Wide, aligned exits connect all generated chunks in every direction.
        for i in range(SIDE):
            for j in (11,12,13):floors.add((i,j));floors.add((j,i))
        floors.update((x,y) for x in range(9,16) for y in range(9,16))
        seen={(12,12)};pending=deque(seen)
        while pending:
            x,y=pending.popleft()
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                p=x+dx,y+dy
                if p in floors and p not in seen:seen.add(p);pending.append(p)
        floors=seen
        spawns=sorted(p for p in floors if 3<=p[0]<=20 and 3<=p[1]<=20 and abs(p[0]-12)+abs(p[1]-12)>5)
        rng.shuffle(spawns)
        data={'floor':floors,'spawns':spawns[:5], 'treasure':spawns[5:9]}
        self.cache[key]=data
        if len(self.cache)>96:self.cache.popitem(last=False)
        return data

    def tile_free(self,tx,ty):
        cx,x=divmod(tx,SIDE);cy,y=divmod(ty,SIDE)
        return (x,y) in self.chunk(cx,cy)['floor']

    def free(self,pos,radius=11):
        return all(self.tile_free(math.floor((pos[0]+dx)/TILE), math.floor((pos[1]+dy)/TILE))
                   for dx in (-radius,radius) for dy in (-radius,radius))

    def move(self,pos,delta,radius=11):
        # Small substeps prevent dash tunneling through walls.
        steps=max(1,math.ceil(max(abs(delta.x),abs(delta.y))/7))
        for _ in range(steps):
            for axis in (0,1):
                candidate=pos.copy();candidate[axis]+=delta[axis]/steps
                if self.free(candidate,radius):pos[axis]=candidate[axis]

    def line_clear(self,a,b):
        distance=V(a).distance_to(b)
        return all(self.free(V(a).lerp(b,i/max(1,math.ceil(distance/10))),11)
                   for i in range(max(1,math.ceil(distance/10))+1))

    def route(self,start,goal,budget=5000):
        if not self.free(goal):return []
        a=math.floor(start.x/TILE),math.floor(start.y/TILE)
        b=math.floor(goal.x/TILE),math.floor(goal.y/TILE)
        if self.line_clear(start,goal):return [V(goal)]
        queue=[(0,0,a)];cost={a:0};came={};end=None
        for _ in range(budget):
            if not queue:break
            _,g,p=heapq.heappop(queue)
            if g!=cost.get(p):continue
            if p==b:end=p;break
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                q=p[0]+dx,p[1]+dy
                if self.tile_free(*q) and g+1<cost.get(q,10**9):
                    cost[q]=g+1;came[q]=p
                    heapq.heappush(queue,(g+1+abs(q[0]-b[0])+abs(q[1]-b[1]),g+1,q))
        if end is None:return []
        path=[]
        while end!=a:
            path.append(V((end[0]+.5)*TILE,(end[1]+.5)*TILE));end=came[end]
        path.reverse();path.append(V(goal))
        return path


def chunk_of(pos):return math.floor(pos[0]/SPAN),math.floor(pos[1]/SPAN)
def cell_pos(cx,cy,x,y):return V((cx*SIDE+x+.5)*TILE,(cy*SIDE+y+.5)*TILE)
