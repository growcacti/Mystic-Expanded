"""Mystic Endless: combined abilities, infinite worlds, campaign portals."""
from pathlib import Path
from collections import deque
import argparse
import json
import math
import os
import random
import pygame as pg
from world import World,TILE,SIDE,SPAN,THEMES,chunk_of,cell_pos

ROOT=Path(__file__).resolve().parent
V=pg.Vector2
CELL=TILE
SAVE=Path(os.environ.get('APPDATA',str(Path.home()/'.config')))/'mystic_endless'/'adventure.json'
SPELLS={
 'bolt':('Arcane bolt',4,.18,(95,205,255)),
 'fire':('Fireball',18,.7,(255,150,65)),
 'frost':('Frost nova',30,5.,(130,235,255)),
 'nova':('Mystic nova',35,4.,(180,140,255)),
 'lightning':('Chain lightning',28,2.8,(255,240,120)),
 'dash':('Dash',12,2.,(90,245,210)),
 'melee':('Sword strike',0,.38,(255,220,155)),
}


class Actor:
    def __init__(self,pos,health=100):
        self.pos=V(pos);self.health=health;self.max_health=health
        self.rect=pg.Rect(0,0,24,26);self.rect.center=self.pos
        self.facing=V(0,1);self.anim=0.;self.flash=0.;self.path=[];self.repath=0.


# Reuse Mystic World's actual desert creatures, boss phases, attacks and sprite art.
import desert_combat as desert


class Game:
    def __init__(self,seed=None,load=True,save_path=None):
        pg.init();self.screen=pg.display.set_mode((1180,820),pg.RESIZABLE)
        pg.display.set_caption('Mystic Endless — Worlds Without Edges')
        self.clock=pg.time.Clock();self.font=pg.font.Font(None,23);self.small=pg.font.Font(None,19);self.big=pg.font.Font(None,54)
        self.seed=seed if seed is not None else random.randrange(10**9)
        self.rng=random.Random(self.seed);self.save_path=Path(save_path) if save_path else SAVE
        self.frames={};self.wall_art={};self.original_attack=None;self.load_art()
        self.stage=1;self.rank=1;self.xp=0;self.gold=0;self.kills=0;self.score=0
        self.character=0;self.potions=3;self.shield_charges=2;self.shield_time=0.;self.mana=100.
        self.player=Actor((12.5*TILE,12.5*TILE));self.progress={}
        self.paused=False;self.help=False;self.dead=False;self.running=True;self.debug=False;self.map_open=True
        self.camera=V();self.elapsed=0.;self.invulnerable=0.;self.attack_left=0.
        self.cooldowns={k:0. for k in SPELLS};self.enemy_shots=[];self.shots=[];self.particles=[];self.pulses=[];self.pickups=[];self.enemies=[]
        self.mouse_path=[];self.target=None;self.aim=None;self.notice='Welcome! Explore, master both games’ abilities, and open the level portal.';self.notice_time=7
        self.banner='';self.banner_time=0.;self.last_active=None;self.active_keys=set();self.portal=None;self.boss_active=False
        self.warning='';self.auto_save=0.
        if load and self.save_path.exists():self.load()
        self.open_stage(self.stage,keep_position=True)

    def load_art(self):
        for name in ('count','countattack','female_player','g','monster01','monster2','force','bat02','dark_nme2'):
            path=ROOT/'assets'/f'{name}.png'
            if not path.exists():continue
            sheet=pg.image.load(str(path)).convert_alpha()
            self.frames[name]=[[pg.transform.scale(sheet.subsurface((x*32,y*36,32,36)),(48,54)) for x in range(3)] for y in range(4)]
        self.ground={}
        for theme,filename,area in ((1,'outdoormap.png',(500,400,80,80)),(2,'Level3.webp',(500,500,80,80)),(4,'level5.webp',(500,400,80,80))):
            path=ROOT/'assets'/filename
            if path.exists():
                image=pg.image.load(str(path)).convert()
                self.ground[theme]=pg.transform.scale(image.subsurface(area),(TILE,TILE))
                if theme==4:self.wall_art[4]=pg.transform.scale(image.subsurface((800,690,40,40)),(TILE,TILE))

    def state(self):
        key=str(self.stage)
        if key not in self.progress:
            self.progress[key]={'visited':[],'cleared':[],'dead':[],'taken':[],'boss_dead':False,'portal':None}
        return self.progress[key]

    def open_stage(self,stage,keep_position=False):
        self.stage=max(1,int(stage));self.world=World(self.seed,self.stage)
        s=self.state();self.visited={tuple(p) for p in s['visited']};self.cleared={tuple(p) for p in s['cleared']}
        self.dead_ids=set(s['dead']);self.taken=set(s['taken'])
        self.portal=V(s['portal']) if s.get('portal') else None
        self.enemies=[];self.enemy_shots=[];self.shots=[];self.pickups=[];self.particles=[];self.pulses=[]
        self.mouse_path=[];self.target=None;self.active_keys=set();self.last_active=None;self.boss_active=False
        if not keep_position or not self.world.free(self.player.pos):self.player.pos.update(12.5*TILE,12.5*TILE)
        self.player.rect.center=self.player.pos;self.player.path=[]
        self.invulnerable=2.;self.banner=f'LEVEL {self.stage} — {THEMES[(self.stage-1)%5]}';self.banner_time=4
        self.ensure_chunks();self.update_camera()

    def pack_progress(self):
        s=self.state();s.update(visited=sorted(self.visited),cleared=sorted(self.cleared),dead=sorted(self.dead_ids),taken=sorted(self.taken),portal=list(self.portal) if self.portal is not None else None)

    def save(self):
        try:
            self.pack_progress();self.save_path.parent.mkdir(parents=True,exist_ok=True)
            data=dict(format=1,seed=self.seed,stage=self.stage,rank=self.rank,xp=self.xp,gold=self.gold,kills=self.kills,score=self.score,
                character=self.character,potions=self.potions,shield_charges=self.shield_charges,mana=self.mana,
                health=max(1,self.player.health),position=list(self.player.pos),progress=self.progress,shield_time=self.shield_time)
            temp=self.save_path.with_suffix('.tmp');temp.write_text(json.dumps(data));os.replace(temp,self.save_path)
            self.notice='Adventure saved.';self.notice_time=2
            return True
        except (OSError,ValueError,TypeError) as exc:
            self.notice=f'Could not save: {exc}';self.notice_time=8;return False

    def load(self):
        try:
            data=json.loads(self.save_path.read_text())
            if data.get('format')!=1:raise ValueError('Unknown save format')
            pos=V(data['position'])
            if not all(math.isfinite(v) and abs(v)<1e12 for v in pos):raise ValueError('Invalid position')
            # Validate the complete record before applying it.
            stage=max(1,int(data['stage']));seed=int(data['seed']);progress=data['progress']
            if not isinstance(progress,dict):raise ValueError('Invalid progression')
            for entry in progress.values():
                for field in ('visited','cleared'):
                    if not all(isinstance(p,list) and len(p)==2 and all(type(v)==int for v in p) for p in entry[field]):raise ValueError('Invalid room record')
                if not all(isinstance(entry[k],list) and all(isinstance(v,str) for v in entry[k]) for k in ('dead','taken')):raise ValueError('Invalid item record')
                portal=entry.get('portal')
                if portal is not None and (len(portal)!=2 or not all(math.isfinite(float(v)) for v in portal)):raise ValueError('Invalid portal')
            values={k:max(0,int(data[k])) for k in ('rank','xp','gold','kills','score','potions','shield_charges')}
            health=float(data['health']);mana=float(data['mana'])
            if not math.isfinite(health) or not math.isfinite(mana):raise ValueError('Invalid health or mana')
            character=int(data['character'])%3
            shield_time=float(data.get('shield_time',0))
            if not math.isfinite(shield_time):raise ValueError('Invalid shield time')
            self.seed=seed;self.stage=stage;self.progress=progress;self.player.pos=pos
            for k,v in values.items():setattr(self,k,v)
            self.rank=max(1,self.rank);self.character=character;self.player.health=max(1,min(100,health));self.mana=max(0,min(100,mana))
            self.shield_charges=min(2,self.shield_charges);self.shield_time=max(0,min(5,shield_time));self.notice='Adventure continued.'
        except (OSError,ValueError,TypeError,KeyError,OverflowError):
            self.notice='Save could not be loaded. A new adventure has started.';self.notice_time=8

    def update_camera(self):
        # Deliberately no finite bounds: works at positive and negative coordinates.
        self.camera=self.player.pos-V(self.screen.get_size())/2

    def free(self,pos):return self.world.free(pos)
    def line_clear(self,a,b):return self.world.line_clear(a,b)
    def route(self,a,b):return self.world.route(a,b)
    def point(self,pos):return round(pos[0]-self.camera.x),round(pos[1]-self.camera.y)

    def spawn_enemy(self,key,kind,pos,rng):
        if key in self.dead_ids:return
        if kind in desert.DESERT_TYPES:
            e=desert.make_enemy(self,kind,pos,1+(self.stage-1)*2)
        else:
            hp={'crawler':40,'brute':105,'bat':38,'dark':70,'runner':30,'imp':42}[kind]+(self.stage-1)*8
            e=Actor(pos,hp);e.kind=kind;e.base_speed={'crawler':90,'brute':55,'bat':130,'dark':75,'runner':155,'imp':95}[kind]
            e.speed=e.base_speed;e.fire_timer=1+rng.random();e.warn=0.;e.slow=0.
        e.identity=key;e.home=chunk_of(pos);e.slow=0.;e.repath=rng.random();e.path=[]
        self.restore_enemy(e)
        self.enemies.append(e)

    def ensure_chunks(self):
        center=chunk_of(self.player.pos)
        if center==self.last_active:return
        self.last_active=center
        wanted={(center[0]+dx,center[1]+dy) for dx in (-1,0,1) for dy in (-1,0,1)}
        leaving=self.active_keys-wanted
        self.remember_unloading(wanted)
        # Stream nearby actors; expanded saves preserve their state.
        self.enemies[:]=[e for e in self.enemies if e.kind=='pharaoh' or e.home in wanted]
        self.pickups[:]=[p for p in self.pickups if p.get('home') is None or p['home'] in wanted]
        for cx,cy in sorted(wanted-self.active_keys):
            rng=random.Random(f'encounter:{self.seed}:{self.stage}:{cx}:{cy}')
            chunk=self.world.chunk(cx,cy)
            if (cx,cy)!=(0,0):
                pools={0:['crawler','brute','bat','dark','imp'],1:['bat','runner','dark','crawler'],2:['scarab','wraith','golem'],3:['dark','brute','wraith','runner'],4:['scarab','bat','golem','imp']}
                count=min(3+(self.stage-1)//2,5)
                for i,(x,y) in enumerate(chunk['spawns'][:count]):
                    kind=rng.choice(pools[(self.stage-1)%5]);self.spawn_enemy(f'{cx}:{cy}:enemy:{i}',kind,cell_pos(cx,cy,x,y),rng)
            for i,(x,y) in enumerate(chunk['treasure']):
                key=f'{cx}:{cy}:treasure:{i}'
                if key not in self.taken:self.pickups.append(dict(pos=cell_pos(cx,cy,x,y),type=('gold','health','mana','shield')[i%4],key=key,home=(cx,cy)))
        self.active_keys=wanted

    def remember_unloading(self,wanted):
        pass

    def restore_enemy(self,e):
        pass

    def combat_target(self,e):
        return self.player

    def hit_target(self,target,damage):
        if target is self.player:self.take_damage(damage)

    def collect_special(self,pickup):
        return False

    def burst(self,pos,color,count=12):
        for _ in range(min(count,30)):
            self.particles.append(dict(pos=V(pos),vel=V(self.rng.uniform(-1,1),self.rng.uniform(-1,1))*self.rng.uniform(40,170),life=self.rng.uniform(.2,.55),color=color))
        self.particles=self.particles[-350:]

    def damage_enemy(self,e,amount):
        if e not in self.enemies:return
        e.health-=amount;e.flash=.12
        if e.health>0:return
        self.enemies.remove(e);self.dead_ids.add(e.identity);self.kills+=1;self.score+=100;self.xp+=20;self.gold+=3
        self.burst(e.pos,(255,160,75),20)
        if e.kind=='pharaoh':
            self.state()['boss_dead']=True;self.boss_active=False
            self.portal=self.player.pos.copy()+V(55,0)
            if not self.free(self.portal):self.portal=self.player.pos.copy()
            self.player.health=min(100,self.player.health+40);self.mana=100
            self.enemy_shots.clear();self.score+=900
            self.notice='Boss defeated! Stand by the violet portal and press F for the next level.';self.notice_time=9
        else:
            key=e.identity+':drop'
            if key not in self.taken:
                kind=('potion' if self.kills%5==0 else ('health','mana','shield')[self.kills%3])
                self.pickups.append(dict(pos=e.pos.copy(),type=kind,key=key,home=e.home))

    def take_damage(self,amount):
        if self.dead or self.invulnerable>0 or self.shield_time>0:return False
        self.player.health=max(0,self.player.health-amount);self.invulnerable=.85
        self.burst(self.player.pos,(255,85,110),8)
        if self.player.health<=0:self.dead=True;self.mouse_path=[];self.target=None
        return True

    def direction(self):
        delta=(self.aim-self.player.pos) if self.aim is not None else self.player.facing.copy()
        return delta.normalize() if delta.length_squared()>1 else self.player.facing.copy()

    def cast(self,name):
        if self.paused or self.help or self.dead or name not in SPELLS:return False
        label,cost,cool,color=SPELLS[name]
        if self.cooldowns[name]>0 or self.mana<cost:return False
        self.mana-=cost;self.cooldowns[name]=cool;direction=self.direction();self.player.facing=direction
        pos=self.player.pos.copy();power=1+(self.rank-1)*.12
        if name in ('bolt','fire'):
            self.shots.append(dict(pos=pos,vel=direction*(650 if name=='bolt' else 420),life=1.8,
                damage=(30 if name=='bolt' else 55)*power,kind=name,color=color))
            self.attack_left=.2
        elif name=='melee':
            self.attack_left=.3;self.pulses.append(dict(pos=pos+direction*34,life=.2,maxlife=.2,radius=45,color=color))
            for e in self.enemies[:]:
                delta=e.pos-pos
                if delta.length()<90 and (delta.length()<25 or delta.normalize().dot(direction)>.15) and self.line_clear(pos,e.pos):self.damage_enemy(e,35*power)
        elif name in ('frost','nova'):
            radius=185 if name=='frost' else 175
            self.pulses.append(dict(pos=pos,life=.5,maxlife=.5,radius=radius,color=color))
            for e in self.enemies[:]:
                if e.pos.distance_to(pos)<radius and self.line_clear(pos,e.pos):
                    if name=='frost':e.slow=4.
                    self.damage_enemy(e,(25 if name=='frost' else 80)*power)
        elif name=='lightning':
            origin=pos;remaining=list(self.enemies);damage=65*power
            for _ in range(4):
                candidates=[e for e in remaining if e.pos.distance_to(origin)<300 and self.line_clear(origin,e.pos)]
                if not candidates:break
                e=min(candidates,key=lambda e:e.pos.distance_squared_to(origin));remaining.remove(e)
                self.pulses.append(dict(pos=origin.copy(),end=e.pos.copy(),life=.22,maxlife=.22,radius=0,color=color))
                origin=e.pos.copy();self.damage_enemy(e,damage);damage*=.8
        elif name=='dash':
            self.world.move(self.player.pos,direction*150);self.invulnerable=max(self.invulnerable,.3)
            self.mouse_path=[];self.target=None;self.ensure_chunks();self.update_camera()
        return True

    def use_shield(self):
        if self.paused or self.help or self.dead or self.shield_charges<=0 or self.shield_time>0:return False
        self.shield_charges-=1;self.shield_time=5.;return True

    def heal(self):
        if self.paused or self.help or self.dead or self.potions<=0 or self.player.health>=100:return False
        self.potions-=1;self.player.health=min(100,self.player.health+45);return True

    def objective(self):
        count=len(self.cleared)
        if self.state()['boss_dead']:return 'Portal ready — F near portal to advance, or keep exploring'
        if self.boss_active:return 'Defeat the Sunken Pharaoh — dodge the marked attacks'
        return f'Clear encounters in 3 sectors to summon the boss: {min(3,count)}/3'

    def summon_boss(self):
        if self.boss_active or self.state()['boss_dead']:return
        cx,cy=chunk_of(self.player.pos)
        options=[cell_pos(cx+dx,cy+dy,12,12) for dx,dy in ((0,0),(1,0),(-1,0),(0,1),(0,-1))]
        near=[p for p in options if 220<p.distance_to(self.player.pos)<1200]
        pos=min(near,key=lambda p:p.distance_to(self.player.pos)) if near else options[0]
        self.spawn_enemy('boss','pharaoh',pos,self.rng);self.boss_active=True
        self.player.health=min(100,self.player.health+20);self.mana=100
        self.notice='The Sunken Pharaoh has arrived! Follow the BOSS marker.';self.notice_time=7

    def advance(self):
        if self.portal is None or self.player.pos.distance_to(self.portal)>100:return False
        self.pack_progress();self.player.health=min(100,self.player.health+35);self.mana=100
        self.open_stage(self.stage+1);self.save();return True

    def respawn(self):
        self.dead=False;self.player.health=100;self.mana=100;self.player.pos.update(12.5*TILE,12.5*TILE)
        self.open_stage(self.stage,True);self.notice='Returned to the safe entrance. Progress preserved.';self.notice_time=5

    def update(self,dt,movement=None,shooting=None):
        if self.paused or self.help or self.dead:return
        self.elapsed+=dt;self.notice_time=max(0,self.notice_time-dt);self.banner_time=max(0,self.banner_time-dt)
        self.invulnerable=max(0,self.invulnerable-dt);self.shield_time=max(0,self.shield_time-dt);self.attack_left=max(0,self.attack_left-dt)
        for name in self.cooldowns:self.cooldowns[name]=max(0,self.cooldowns[name]-dt)
        self.mana=min(100,self.mana+12*dt)
        keys=pg.key.get_pressed()
        mouse_move=False
        if movement is None:
            movement=V(int(keys[pg.K_d] or keys[pg.K_RIGHT])-int(keys[pg.K_a] or keys[pg.K_LEFT]),int(keys[pg.K_s] or keys[pg.K_DOWN])-int(keys[pg.K_w] or keys[pg.K_UP]))
            if movement.length_squared():self.mouse_path=[];self.target=None
            else:
                while self.mouse_path and self.player.pos.distance_to(self.mouse_path[0])<7:self.mouse_path.pop(0)
                movement=self.mouse_path[0]-self.player.pos if self.mouse_path else V();mouse_move=True
                if not self.mouse_path:self.target=None
        movement=V(movement)
        if movement.length_squared():
            speed=235
            if mouse_move:speed=min(speed,movement.length()/max(dt,1e-6))
            delta=movement.normalize()*speed*dt
            self.player.facing=movement.normalize();self.player.anim+=dt*9
            self.world.move(self.player.pos,delta)
        else:self.player.anim=1
        self.player.rect.center=self.player.pos;self.update_camera();self.ensure_chunks()
        current=chunk_of(self.player.pos);self.visited.add(current)
        if shooting is None:
            self.aim=V(pg.mouse.get_pos())+self.camera
            shooting=pg.mouse.get_pressed()[2]
        if shooting:self.cast('bolt')
        for e in self.enemies[:]:
            if e.pos.distance_to(self.player.pos)>1450:continue
            e.anim+=dt*7;e.flash=max(0,e.flash-dt);e.repath-=dt;e.slow=max(0,e.slow-dt)
            combatant=self.combat_target(e)
            if combatant is None:
                e.path=[];e.warn=0.;e.attack=None
                continue
            if e.kind in desert.DESERT_TYPES:
                desert.update_enemy(self,e,dt)
            else:
                e.fire_timer-=dt;e.speed=e.base_speed
                distance=e.pos.distance_to(combatant.pos)
                if e.kind in ('bat','dark','imp') and distance<520 and e.fire_timer<=0 and self.line_clear(e.pos,combatant.pos):
                    delta=combatant.pos-e.pos
                    if delta.length_squared()>1:
                        self.enemy_shots.append(dict(pos=e.pos.copy(),vel=delta.normalize()*(390 if e.kind=='dark' else 260),life=3.,kind=e.kind,damage=28 if e.kind=='dark' else 16))
                    e.fire_timer=2.+self.rng.random()
                if e.kind in ('dark','imp') and 130<distance<280 and self.line_clear(e.pos,combatant.pos):e.speed=0
            target=combatant.pos
            if not self.line_clear(e.pos,target):
                if e.repath<=0:
                    e.path=self.route(e.pos,combatant.pos);e.repath=1.4+self.rng.random()
                while e.path and e.pos.distance_to(e.path[0])<10:e.path.pop(0)
                target=e.path[0] if e.path else e.pos
            delta=target-e.pos
            if delta.length_squared()>1:
                e.facing=delta.normalize();self.world.move(e.pos,e.facing*e.speed*dt*(.35 if e.slow else 1))
            e.rect.center=e.pos
            if e.pos.distance_to(combatant.pos)<29:self.hit_target(combatant,18 if e.kind in ('golem','brute','pharaoh') else 12)
            if combatant is not self.player and e.pos.distance_to(self.player.pos)<29:self.take_damage(12)
            if self.dead:break
        self.update_projectiles(dt)
        for p in self.pickups[:]:
            if p['pos'].distance_to(self.player.pos)>32:continue
            if self.collect_special(p):continue
            kind=p['type']
            if kind=='shield':
                if self.shield_charges>0 or self.shield_time>0:continue
                self.shield_charges=2
            elif kind=='health':
                if self.player.health>=100:continue
                self.player.health=min(100,self.player.health+30)
            elif kind=='mana':
                if self.mana>=100:continue
                self.mana=min(100,self.mana+40)
            elif kind=='potion':self.potions+=1
            else:self.gold+=10
            self.taken.add(p['key']);self.pickups.remove(p)
        for p in self.particles[:]:
            p['life']-=dt;p['pos']+=p['vel']*dt
            if p['life']<=0:self.particles.remove(p)
        for p in self.pulses[:]:
            p['life']-=dt
            if p['life']<=0:self.pulses.remove(p)
        count=min(3+(self.stage-1)//2,5)
        for cx,cy in self.active_keys:
            if (cx,cy)==(0,0) or (cx,cy) in self.cleared:continue
            if all(f'{cx}:{cy}:enemy:{i}' in self.dead_ids for i in range(count)):
                self.cleared.add((cx,cy));self.player.health=min(100,self.player.health+10)
                self.notice='Sector cleared! +10 health';self.notice_time=3
        if len(self.cleared)>=3:self.summon_boss()
        while self.xp>=self.rank*60:
            self.xp-=self.rank*60;self.rank+=1;self.player.health=min(100,self.player.health+20)
            self.notice=f'Hero rank {self.rank}! All attacks are stronger.';self.notice_time=4
        self.auto_save+=dt
        if self.auto_save>=45:self.auto_save=0;self.save()

    def update_projectiles(self,dt):
        for hostile,collection in ((False,self.shots),(True,self.enemy_shots)):
            for shot in collection[:]:
                shot['life']-=dt
                steps=max(1,math.ceil(shot['vel'].length()*dt/7))
                for _ in range(steps):
                    shot['pos']+=shot['vel']*dt/steps
                    if not self.world.free(shot['pos'],4):shot['life']=0;break
                    if hostile:
                        decoy=next((d for d in getattr(self,'decoys',[]) if d.pos.distance_to(shot['pos'])<21),None)
                        if decoy is not None:self.hit_target(decoy,shot['damage']);shot['life']=0;break
                        if shot['pos'].distance_to(self.player.pos)<19:self.take_damage(shot['damage']);shot['life']=0;break
                    else:
                        enemy=next((e for e in self.enemies if e.pos.distance_to(shot['pos'])<(30 if e.kind=='pharaoh' else 23)),None)
                        if enemy:
                            self.damage_enemy(enemy,shot['damage']);shot['life']=0
                            if shot['kind']=='fire':
                                self.pulses.append(dict(pos=shot['pos'].copy(),life=.3,maxlife=.3,radius=85,color=(255,150,65)))
                                for other in self.enemies[:]:
                                    if other.pos.distance_to(shot['pos'])<85 and self.line_clear(shot['pos'],other.pos):self.damage_enemy(other,shot['damage']*.45)
                            break
                if shot['life']<=0:collection.remove(shot)

    def text(self,value,pos,color=(225,234,241),big=False,center=False,small=False):
        image=(self.big if big else self.small if small else self.font).render(str(value),True,color)
        rect=image.get_rect(center=pos) if center else image.get_rect(topleft=pos)
        self.screen.blit(image,rect)

    def bar(self,rect,value,color):
        pg.draw.rect(self.screen,(35,45,61),rect,border_radius=4)
        fill=pg.Rect(rect);fill.width=round(fill.width*max(0,min(1,value)))
        if fill.width:pg.draw.rect(self.screen,color,fill,border_radius=4)

    def actor_image(self,e,name):
        if name not in self.frames:
            pg.draw.circle(self.screen,(120,220,190),self.point(e.pos),16);return
        row=(1 if e.facing.x>0 else 3) if abs(e.facing.x)>abs(e.facing.y) else (2 if e.facing.y>=0 else 0)
        img=self.frames[name][row][int(e.anim)%3]
        if e.flash>0:img=img.copy();img.fill((80,50,40,0),special_flags=pg.BLEND_RGBA_ADD)
        p=self.point(e.pos);self.screen.blit(img,(p[0]-24,p[1]-39))

    def draw_world(self):
        self.screen.fill((15,22,31));w,h=self.screen.get_size();theme=(self.stage-1)%5
        x0,y0=math.floor(self.camera.x/TILE),math.floor(self.camera.y/TILE)
        floors=[(53,53,64),(51,83,55),(155,125,76),(50,77,97),(62,87,46)]
        walls=[(29,34,46),(30,50,38),(88,71,50),(34,52,74),(45,56,38)]
        for ty in range(y0,y0+h//TILE+2):
            for tx in range(x0,x0+w//TILE+2):
                rect=pg.Rect(round(tx*TILE-self.camera.x),round(ty*TILE-self.camera.y),TILE,TILE)
                free=self.world.tile_free(tx,ty)
                if free and theme in self.ground:
                    self.screen.blit(self.ground[theme],rect)
                    # Native asset crops supply a repeatable ground texture; obstacles use geometry.
                else:
                    base=floors[theme] if free else walls[theme];j=(tx*17+ty*23)%9
                    pg.draw.rect(self.screen,tuple(min(255,c+j) for c in base),rect)
                    if free:pg.draw.rect(self.screen,tuple(max(0,c-8) for c in base),rect,1)
                if not free:
                    if theme in self.wall_art:self.screen.blit(self.wall_art[theme],rect)
                    pg.draw.rect(self.screen,tuple(min(255,c+30) for c in walls[theme]),rect,2)
                    pg.draw.line(self.screen,tuple(min(255,c+45) for c in walls[theme]),rect.topleft,rect.topright,3)
                    if theme in (0,3):pg.draw.line(self.screen,(55,61,76),(rect.x,rect.y+20),(rect.right,rect.y+20),1)
        for p in self.pickups:
            point=self.point(p['pos'])
            if not (-30<point[0]<w+30 and -30<point[1]<h+30):continue
            if p['type'] not in ('gold','health','mana','shield','potion'):continue
            color={'gold':(255,210,85),'health':(255,95,120),'mana':(80,190,255),'shield':(190,120,255),'potion':(100,235,155)}[p['type']]
            if p['type']=='gold':pg.draw.circle(self.screen,color,point,8)
            else:
                pg.draw.rect(self.screen,color,(point[0]-7,point[1]-9,14,20),border_radius=4)
                pg.draw.rect(self.screen,(225,225,195),(point[0]-4,point[1]-14,8,6))
                self.text('+' if p['type']=='health' else 'S' if p['type']=='shield' else '*',(point[0]-4,point[1]-8),(25,35,45),small=True)
        if self.portal is not None:
            p=self.point(self.portal)
            for r in (24,34,43):pg.draw.circle(self.screen,(130+int(35*math.sin(self.elapsed*3)),95,240),p,r,3)
            self.text(f'LEVEL {self.stage+1}  [F]',(p[0],p[1]-65),center=True)
        entities=[(e.pos.y,False,e) for e in self.enemies if e.pos.distance_to(self.player.pos)<1600]+[(self.player.pos.y,True,self.player)]
        for _,player,e in sorted(entities,key=lambda p:p[0]):
            p=self.point(e.pos)
            pg.draw.ellipse(self.screen,(20,26,30),(p[0]-18,p[1]-5,36,14))
            if player:
                name=('count','female_player','g')[self.character]
                if self.attack_left>0 and self.character==0:name='countattack'
                self.actor_image(e,name)
                if self.invulnerable>0 and int(self.elapsed*12)%2:
                    pg.draw.circle(self.screen,(120,235,225),p,25,2)
            elif e.kind in desert.DESERT_TYPES:desert.draw_enemy(self,e)
            else:
                name={'crawler':'monster01','brute':'monster2','bat':'bat02','dark':'dark_nme2','runner':'g','imp':'monster01'}[e.kind]
                self.actor_image(e,name);self.bar((p[0]-20,p[1]-48,40,5),e.health/e.max_health,(110,225,245) if e.slow else (240,100,115))
        if self.shield_time>0:pg.draw.circle(self.screen,(185,135,255),self.point(self.player.pos),34,3)
        for shot in self.shots+self.enemy_shots:
            p=self.point(shot['pos']);color=shot.get('color',(245,160,65) if shot['kind'] in ('bat','sunfire') else (210,125,255))
            pg.draw.circle(self.screen,color,p,8);pg.draw.circle(self.screen,(250,250,220),p,3)
            if shot['kind']=='dark':
                d=shot['vel'].normalize()*22
                pg.draw.lines(self.screen,(230,220,255),False,[V(p)-d,V(p)+V(5,-3),V(p)+d],3)
        for pulse in self.pulses:
            p=self.point(pulse['pos'])
            if 'end' in pulse:pg.draw.line(self.screen,pulse['color'],p,self.point(pulse['end']),4)
            else:pg.draw.circle(self.screen,pulse['color'],p,max(1,int(pulse['radius']*(1-pulse['life']/pulse['maxlife']))),3)
        for particle in self.particles:pg.draw.circle(self.screen,particle['color'],self.point(particle['pos']),max(1,int(particle['life']*6)))
        if self.target is not None:
            pg.draw.circle(self.screen,(95,245,205),self.point(self.target),13,2)
        for e in self.enemies:
            if e.kind=='pharaoh' and e.pos.distance_to(self.player.pos)>400:
                direction=(e.pos-self.player.pos).normalize();point=V(w/2,h/2)+direction*min(w*.35,h*.3)
                pg.draw.circle(self.screen,(255,130,80),point,20,2);self.text('BOSS',point,center=True,small=True)

    def toolbar(self):
        w,h=self.screen.get_size();labels=[('melee','Space Sword'),('bolt','RMB Bolt'),('fire','2 Fire'),('frost','3 Frost'),('nova','4 Nova'),('lightning','5 Chain'),('dash','E Dash'),('shield','Q Shield'),('heal','H Heal')]
        gap=5;bw=max(54,min(110,(w-36-(len(labels)-1)*gap)//len(labels)))
        start=(w-(bw*len(labels)+gap*(len(labels)-1)))//2
        return [(name,label,pg.Rect(start+i*(bw+gap),h-64,bw,48)) for i,(name,label) in enumerate(labels)]

    def draw_map(self):
        w,h=self.screen.get_size();cx,cy=chunk_of(self.player.pos);rect=pg.Rect(w-188,153,170,178)
        pg.draw.rect(self.screen,(16,28,39),rect,border_radius=8);self.text('NEARBY SECTORS',(rect.x+12,rect.y+9),small=True)
        for dx in range(-4,5):
            for dy in range(-4,5):
                key=cx+dx,cy+dy
                if key in self.visited or key in self.cleared:
                    color=(78,146,123) if key in self.cleared else (63,83,107)
                    pg.draw.rect(self.screen,color,(rect.x+78+dx*15,rect.y+93+dy*15,13,13))
        pg.draw.rect(self.screen,(255,213,110),(rect.x+78,rect.y+93,13,13))
        self.text(f'{cx}, {cy}',(rect.x+12,rect.bottom-18),small=True)

    def draw(self):
        self.draw_world();w,h=self.screen.get_size()
        pg.draw.rect(self.screen,(13,23,35),(0,0,w,132))
        self.text('MYSTIC ENDLESS',(18,13),(130,220,230));self.text(f'LEVEL {self.stage}  /  {THEMES[(self.stage-1)%5]}',(260,13),(255,213,145))
        self.text(f'Hero {self.rank}   Gold {self.gold}   Kills {self.kills}',(w-320,13))
        self.text('Health',(18,43));self.bar((80,47,175,12),self.player.health/100,(235,90,115));self.text(f'{int(self.player.health)}',(260,43))
        self.text('Mana',(320,43));self.bar((370,47,175,12),self.mana/100,(85,180,245));self.text(f'{int(self.mana)}',(550,43))
        self.text(f'Shield: {self.shield_charges} uses  {self.shield_time:.1f}s   Potions: {self.potions}',(620,43))
        self.text(self.objective(),(18,76),(160,230,190))
        self.text('LMB walk | RMB energy | WASD move | C hero | M map | F portal',(18,104),(145,163,183),small=True)
        if self.map_open:self.draw_map()
        for name,label,rect in self.toolbar():
            cooldown=self.cooldowns.get(name,0)
            color=(35,65,81) if cooldown<=0 else (36,41,54)
            pg.draw.rect(self.screen,color,rect,border_radius=6);pg.draw.rect(self.screen,(76,104,125),rect,1,border_radius=6)
            self.text(label,(rect.centerx,rect.y+14),center=True,small=True)
            status=self.ability_status(name) if hasattr(self,'ability_status') else (f'{cooldown:.1f}s' if cooldown>0 else (f'{self.shield_charges} uses' if name=='shield' else str(self.potions)+' left' if name=='heal' else str(SPELLS[name][1])+' mana'))
            self.text(status,(rect.centerx,rect.y+34),(170,210,223),center=True,small=True)
        if self.notice_time>0:
            msg=self.small.render(self.notice,True,(255,225,161));box=msg.get_rect(midbottom=(w//2,h-77)).inflate(20,12)
            pg.draw.rect(self.screen,(15,24,36),box,border_radius=6);self.screen.blit(msg,msg.get_rect(center=box.center))
        if self.banner_time>0:self.text(self.banner,(w//2,155),(255,215,145),big=False,center=True)
        boss=next((e for e in self.enemies if e.kind=='pharaoh'),None)
        if boss:
            self.text(f'SUNKEN PHARAOH — phase {boss.phase}/3',(w//2,184),(255,190,130),center=True)
            self.bar((w//2-210,201,420,12),boss.health/boss.max_health,(235,95,70))
        if self.paused or self.help or self.dead:self.draw_overlay()
        if hasattr(self,'draw_travel'):self.draw_travel()
        pg.display.flip()

    def draw_overlay(self):
        w,h=self.screen.get_size();shade=pg.Surface((w,h),pg.SRCALPHA);shade.fill((6,13,24,235));self.screen.blit(shade,(0,0))
        heading='DEFEATED' if self.dead else 'ABILITIES & CONTROLS' if self.help else 'PAUSED'
        self.text(heading,(w//2,125),(170,230,240),big=True,center=True)
        if self.dead:
            lines=['R: return to this level’s safe entrance','Your hero rank, gold and cleared sectors are preserved.','Esc: pause • F5: save • close window to save and quit']
        elif self.help:
            lines=['Left: hold to FIRE energy • Right: click to walk • WASD: move' if getattr(self,'mouse_fire_mode',False) else 'Left-click to walk • Right: hold to FIRE energy • WASD: move',
              'Space: close-range sword strike (gold ring), not an energy ball',
              '1: arcane bolt • 2: explosive fireball • 3: slowing frost nova',
              '4 / middle click: Mystic nova • 5: chain lightning',
              'E / Shift: dash • Q: five-second shield • H: healing potion',
              'Purple potions protect you; Q uses stored shield charges.',
              'C: switch hero • M: map • F5: save • Esc: pause',
              'Clear 3 sectors, defeat the boss, press F near the portal.',
              'F: portal network • G: recall gate • T: transport tonic teleport',
              'Potion powers: invisibility, illusions, energy surge and haste.',
              'Click MENU / God mode at top right • F6 / F7 also work',
              'F1 or Esc: return']
        else:lines=['Esc or click Resume: continue','F1: controls and abilities','F5: save adventure','N: new adventure (then Y to confirm)','Q: save and quit']
        spacing=min(33,max(18,(h-350)/max(1,len(lines)-1)))
        for i,line in enumerate(lines):self.text(line,(w//2,200+i*spacing),center=True)
        if self.warning:self.text(self.warning,(w//2,h-150),(255,170,140),center=True)
        self.resume_button=pg.Rect(w//2-100,h-110,200,44)
        pg.draw.rect(self.screen,(35,83,98),self.resume_button,border_radius=6);self.text('Respawn' if self.dead else 'Resume',self.resume_button.center,center=True)

    def action(self,name):
        if name=='shield':self.use_shield()
        elif name=='heal':self.heal()
        else:self.cast(name)

    def events(self):
        for event in pg.event.get():
            if event.type==pg.QUIT:self.save();self.running=False
            elif event.type==pg.VIDEORESIZE:
                self.screen=pg.display.set_mode((max(900,event.w),max(650,event.h)),pg.RESIZABLE);self.update_camera()
            elif event.type==pg.MOUSEMOTION:self.aim=V(event.pos)+self.camera
            elif event.type==pg.MOUSEBUTTONDOWN:
                self.aim=V(event.pos)+self.camera
                if self.paused or self.help or self.dead:
                    if event.button==1 and getattr(self,'resume_button',pg.Rect(0,0,0,0)).collidepoint(event.pos):
                        if self.dead:self.respawn()
                        self.paused=False;self.help=False;self.warning=''
                    continue
                if event.button==1:
                    clicked=next((name for name,_,r in self.toolbar() if r.collidepoint(event.pos)),None)
                    if clicked:
                        self.aim=None
                        self.action(clicked)
                    elif event.pos[1]>132:
                        target=V(event.pos)+self.camera;path=self.route(self.player.pos,target)
                        if path:self.mouse_path=path;self.target=target
                        else:self.notice='No clear route. Click nearer to a passage.';self.notice_time=3
                elif event.button==2:self.cast('nova')
                elif event.button==3:self.cast('bolt')
            elif event.type==pg.KEYDOWN:
                key=event.key
                if key==pg.K_F5:self.save()
                elif key==pg.K_ESCAPE:
                    if self.help:self.help=False
                    else:self.paused=not self.paused
                    self.warning=''
                elif key==pg.K_F1:self.help=not self.help
                elif key==pg.K_q and self.paused:self.save();self.running=False
                elif key==pg.K_n and self.paused:self.warning='Start a new adventure? Y confirms, Esc cancels.'
                elif key==pg.K_y and self.paused and self.warning:
                    self.__init__(seed=random.randrange(10**9),load=False,save_path=self.save_path)
                elif key==pg.K_r and self.dead:self.respawn()
                elif not (self.paused or self.help or self.dead):
                    mapping={pg.K_SPACE:'melee',pg.K_1:'bolt',pg.K_2:'fire',pg.K_3:'frost',pg.K_4:'nova',pg.K_5:'lightning',pg.K_e:'dash',pg.K_LSHIFT:'dash',pg.K_RSHIFT:'dash'}
                    if key in mapping:self.cast(mapping[key])
                    elif key==pg.K_q:self.use_shield()
                    elif key==pg.K_h:self.heal()
                    elif key==pg.K_c:self.character=(self.character+1)%3
                    elif key==pg.K_m:self.map_open=not self.map_open
                    elif key==pg.K_f:self.advance()

    def run(self,frames=None):
        n=0
        try:
            while self.running:
                dt=min(self.clock.tick(60)/1000,.04)
                self.aim=V(pg.mouse.get_pos())+self.camera
                self.events()
                self.update(dt);self.draw();n+=1
                if frames and n>=frames:break
        finally:pg.quit()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--seed',type=int);parser.add_argument('--smoke-test',action='store_true');parser.add_argument('--level',type=int,default=None)
    args=parser.parse_args()
    from powers import ExpandedGame
    game=ExpandedGame(args.seed,load=args.seed is None and not args.smoke_test)
    if args.level is not None:game.open_stage(max(1,args.level))
    if not args.smoke_test:game.open_controls()
    game.run(5 if args.smoke_test else None)

if __name__=='__main__':main()
