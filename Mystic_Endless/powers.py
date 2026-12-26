"""Return portals, persistent encounters and collectible temporary powers."""
import json
import math
import os
import random
from pathlib import Path
import pygame as pg
from game import Game as CoreGame, Actor, V, SPELLS
from world import TILE,THEMES,chunk_of,cell_pos

POWER_INFO={
 'invisible':('Invisibility',18.,(110,225,240)),
 'transport':('Transport',25.,(100,230,160)),
 'illusion':('Illusions',14.,(240,130,240)),
 'overcharge':('Energy surge',20.,(255,220,95)),
 'haste':('Haste',18.,(255,155,90)),
}
ENEMY_FIELDS=('health','max_health','anim','flash','slow','fire_timer','warn','attack','charge_left','phase','attack_number','base_speed','speed')


class ExpandedGame(CoreGame):
    def __init__(self,*args,**kwargs):
        self.effects={k:0. for k in POWER_INFO};self.decoys=[]
        self.god_mode=False
        self.mouse_fire_mode=True
        self.control_menu=False;self.control_page=0;self.menu_buttons=[];self.menu_message=''
        self.teleport_cd=0.;self.recall_cd=0.;self.reveal_time=0.
        self.enemy_memory={};self.drop_memory={};self._arrival=None
        self.travel_menu=False;self.travel_page=0;self.travel_buttons=[]
        super().__init__(*args,**kwargs)

    def state(self):
        s=super().state()
        s.setdefault('enemy_states',{});s.setdefault('drops',{});s.setdefault('resume',None)
        s.setdefault('boss_started',False)
        return s

    def snapshot(self,e):
        return dict(kind=e.kind,pos=list(e.pos),facing=list(e.facing),home=list(e.home),
                    target=list(getattr(e,'target',e.pos)),
                    fields={k:getattr(e,k) for k in ENEMY_FIELDS if hasattr(e,k)})

    def remember_enemy(self,e):
        if e.identity not in self.dead_ids:self.enemy_memory[e.identity]=self.snapshot(e)

    def remember_drop(self,p):
        if p['key'] not in self.taken:
            self.drop_memory[p['key']]=dict(pos=list(p['pos']),type=p['type'],home=list(p['home']) if p.get('home') is not None else None)

    def remember_unloading(self,wanted):
        for e in self.enemies:
            if e.home not in wanted and e.kind!='pharaoh':self.remember_enemy(e)
        for p in self.pickups:
            if p.get('drop') and p.get('home') not in wanted:self.remember_drop(p)

    def restore_enemy(self,e):
        record=self.enemy_memory.get(e.identity)
        if not isinstance(record,dict) or record.get('kind')!=e.kind:return
        try:
            pos=V(record['pos']);facing=V(record['facing']);target=V(record.get('target',pos))
            if not all(math.isfinite(v) and abs(v)<1e12 for vector in (pos,facing,target) for v in vector):return
            fields=record['fields']
            if not isinstance(fields,dict):return
            for k,v in fields.items():
                if k not in ENEMY_FIELDS:return
                if k=='attack':
                    if v not in (None,'charge','slam','royal_slam','wraith','sunfire'):return
                elif not isinstance(v,(int,float)) or not math.isfinite(v):return
            if not self.world.free(pos):return
            if fields.get('health',0)<=0:return
            e.pos=pos;e.facing=facing;e.target=target
            for k,v in fields.items():setattr(e,k,v)
            e.rect.center=e.pos;e.path=[];e.repath=0.
        except (ValueError,KeyError,TypeError,OverflowError):return

    def pack_progress(self):
        super().pack_progress()
        for e in self.enemies:self.remember_enemy(e)
        for p in self.pickups:
            if p.get('drop'):self.remember_drop(p)
        for key in list(self.enemy_memory):
            if key in self.dead_ids:del self.enemy_memory[key]
        for key in list(self.drop_memory):
            if key in self.taken:del self.drop_memory[key]
        self.state().update(enemy_states=self.enemy_memory.copy(),drops=self.drop_memory.copy(),resume=list(self.player.pos))

    def open_stage(self,stage,keep_position=False):
        if hasattr(self,'world') and self.stage==self.world.stage:self.pack_progress()
        self.stage=max(1,int(stage));s=self.state()
        self.enemy_memory=dict(s.get('enemy_states',{}));self.drop_memory=dict(s.get('drops',{}))
        self.decoys=[];self.travel_menu=False;self.control_menu=False
        if self._arrival is not None:
            self.player.pos=V(self._arrival);self._arrival=None;keep_position=True
        super().open_stage(stage,keep_position)
        if s.get('boss_started') and not s.get('boss_dead'):self.summon_boss()
        if self.effects['illusion']>0:self.create_decoys(self.effects['illusion'])

    def ensure_chunks(self):
        old=self.last_active
        super().ensure_chunks()
        if old==self.last_active:return
        present={p['key'] for p in self.pickups}
        # Restore dropped items when revisiting or returning through a portal.
        for key,record in self.drop_memory.items():
            home=tuple(record['home']) if record.get('home') is not None else None
            if key in self.taken or key in present or home not in self.active_keys:continue
            self.pickups.append(dict(pos=V(record['pos']),type=record['type'],key=key,home=home,drop=True));present.add(key)
        # All power types are discoverable in every generated sector. The entrance
        # also has a small demonstration trail that old saves can pick up.
        for cx,cy in sorted(self.active_keys):
            cells=sorted(self.world.chunk(cx,cy)['floor'])
            candidates=[(x,y) for x,y in cells if 5<x<19 and 5<y<19]
            rng=random.Random(f'powers:{self.seed}:{self.stage}:{cx}:{cy}');rng.shuffle(candidates)
            for i,kind in enumerate(POWER_INFO):
                key=f'{cx}:{cy}:power:{kind}'
                if key in self.taken or key in present:continue
                if (cx,cy)==(0,0):
                    x,y=((9,10),(11,10),(13,10),(15,10),(15,14))[i]
                else:x,y=candidates[i]
                self.pickups.append(dict(pos=cell_pos(cx,cy,x,y),type=kind,key=key,home=(cx,cy)));present.add(key)

    def damage_enemy(self,e,amount):
        super().damage_enemy(e,amount)
        if e not in self.enemies:
            self.enemy_memory.pop(e.identity,None)
            for p in self.pickups:
                if p['key']==e.identity+':drop':p['drop']=True;self.remember_drop(p)

    def summon_boss(self):
        if self.boss_active or self.state()['boss_dead']:return
        was_started=self.state()['boss_started'];hp=self.player.health;mana=self.mana
        super().summon_boss();self.state()['boss_started']=True
        if was_started:self.player.health=hp;self.mana=mana

    def save(self):
        try:
            self.pack_progress();self.save_path.parent.mkdir(parents=True,exist_ok=True)
            data=dict(format=1,seed=self.seed,stage=self.stage,rank=self.rank,xp=self.xp,gold=self.gold,kills=self.kills,score=self.score,
                      character=self.character,potions=self.potions,shield_charges=self.shield_charges,mana=self.mana,
                      health=max(1,self.player.health),position=list(self.player.pos),progress=self.progress,shield_time=self.shield_time,
                      powers=dict(effects=self.effects,teleport_cd=self.teleport_cd,recall_cd=self.recall_cd,reveal_time=self.reveal_time,god_mode=self.god_mode,mouse_fire_mode=self.mouse_fire_mode))
            temp=self.save_path.with_suffix('.tmp');temp.write_text(json.dumps(data));os.replace(temp,self.save_path)
            self.notice='Adventure and all level progress saved.';self.notice_time=2;return True
        except (OSError,ValueError,TypeError) as exc:self.notice=f'Could not save: {exc}';self.notice_time=8;return False

    def load(self):
        super().load()
        if self.notice!='Adventure continued.':return
        try:
            powers=json.loads(self.save_path.read_text()).get('powers',{})
            restored={}
            for k,(_,duration,_) in POWER_INFO.items():
                value=float(powers.get('effects',{}).get(k,0))
                if not math.isfinite(value):raise ValueError('Invalid effect')
                restored[k]=max(0,min(duration*2,value))
            cooldowns={k:float(powers.get(k,0)) for k in ('teleport_cd','recall_cd','reveal_time')}
            if not all(math.isfinite(v) for v in cooldowns.values()):raise ValueError('Invalid cooldown')
            self.god_mode=powers.get('god_mode',False) is True
            self.mouse_fire_mode=powers.get('mouse_fire_mode',True) is not False
            self.effects=restored
            for k,v in cooldowns.items():setattr(self,k,max(0,min(12,v)))
        except (OSError,ValueError,TypeError,KeyError):
            self.notice='Adventure loaded; invalid temporary powers were reset.';self.notice_time=6

    def take_damage(self,amount):
        if self.god_mode:return False
        return super().take_damage(amount)

    def toggle_god(self):
        self.god_mode=not self.god_mode
        if self.god_mode:
            self.dead=False;self.player.health=100;self.mana=100
        self.notice='GOD MODE ON — cannot die, unlimited mana. F7: visit any level.' if self.god_mode else 'God mode off — normal damage and mana costs restored.'
        self.notice_time=7

    def objective(self):
        if self.state()['boss_dead']:return 'Portal ready — F near a gate to advance or revisit levels'
        return super().objective()

    def travel_choices(self):
        highest=max([self.stage]+[int(k) for k in self.progress if k.isdigit()])
        choices=list(range(1,highest+1))
        if self.state()['boss_dead'] and self.stage+1 not in choices:choices.append(self.stage+1)
        if self.god_mode:
            choices=list(range(1,max(highest+1,(self.travel_page+1)*8)+1))
        return sorted(choices)

    def entrance_gate(self):return V(12.5*TILE,14.5*TILE)

    def near_gate(self):
        return self.player.pos.distance_to(self.entrance_gate())<=125 or (self.portal is not None and self.player.pos.distance_to(self.portal)<=100)

    def open_travel(self):
        if self.dead or self.paused or self.help:return False
        if not self.god_mode and not self.near_gate():
            self.notice='Find a portal, or press G to recall to the blue entrance gate (20 mana).';self.notice_time=5;return False
        self.travel_menu=True;self.travel_page=0;self.mouse_path=[];self.target=None
        return True

    def travel_to(self,stage):
        if stage not in self.travel_choices() and not (self.god_mode and isinstance(stage,int) and stage>=1):return False
        if stage==self.stage:
            self.travel_menu=False;self.control_menu=False;self.paused=False;self.help=False
            return True
        destination=self.progress.get(str(stage),{})
        resume=destination.get('resume')
        try:
            arrival=V(resume) if resume is not None else V(12.5*TILE,12.5*TILE)
            if not all(math.isfinite(v) and abs(v)<1e12 for v in arrival):raise ValueError('Position')
        except (TypeError,ValueError,OverflowError):arrival=V(12.5*TILE,12.5*TILE)
        self._arrival=arrival;self.open_stage(stage,False)
        self.notice=f'Level {stage}: returned to your saved location. Progress preserved.';self.notice_time=5
        self.save();return True

    def advance(self):
        if self.portal is None or self.player.pos.distance_to(self.portal)>100:return False
        return self.travel_to(self.stage+1)

    def collect_special(self,p):
        kind=p['type']
        if kind not in POWER_INFO and kind!='shield':return False
        if kind=='shield':
            self.shield_time=min(20,max(8,self.shield_time+8));self.shield_charges=min(2,self.shield_charges+1)
            self.notice='Shield potion: protection now, plus a stored shield charge.'
        else:
            label,duration,_=POWER_INFO[kind]
            self.effects[kind]=min(duration*2,max(duration,self.effects[kind]+duration))
            if kind=='illusion':self.create_decoys(self.effects[kind])
            self.notice=f'{label} activated for {self.effects[kind]:.0f}s'+(' — T teleports toward the pointer' if kind=='transport' else '')
        self.notice_time=4;self.taken.add(p['key']);self.drop_memory.pop(p['key'],None)
        if p in self.pickups:self.pickups.remove(p)
        return True

    def create_decoys(self,duration):
        self.decoys=[]
        for offset in (V(-70,20),V(70,20)):
            pos=self.player.pos+offset
            if not self.free(pos):pos=self.player.pos.copy()
            d=Actor(pos,45);d.life=duration;d.is_decoy=True;self.decoys.append(d)

    def combat_target(self,e):
        candidates=[d for d in self.decoys if d.health>0 and d.life>0 and d.pos.distance_to(e.pos)<650]
        if candidates:return min(candidates,key=lambda d:d.pos.distance_squared_to(e.pos))
        if self.effects['invisible']>0 and self.reveal_time<=0:return None
        return self.player

    def hit_target(self,target,damage):
        if target is self.player:return self.take_damage(damage)
        if target in self.decoys:
            target.health-=damage
            if target.health<=0:
                self.burst(target.pos,(230,140,255),10);self.decoys.remove(target)

    def cast(self,name):
        if self.travel_menu or self.control_menu:return False
        if self.god_mode:self.mana=100
        if not super().cast(name):return False
        if name not in ('dash',):self.reveal_time=2.
        if name=='bolt':
            shot=self.shots[-1];self.burst(shot['pos'],(100,220,255),5)
        if name in ('bolt','fire') and self.effects['overcharge']>0:
            shot=self.shots[-1]
            for angle in (-12,12):
                side=dict(shot);side['pos']=shot['pos'].copy();side['vel']=shot['vel'].rotate(angle);side['damage']=shot['damage']*.75
                self.shots.append(side)
        if self.god_mode:self.mana=100
        return True

    def teleport(self):
        if self.paused or self.help or self.dead or self.travel_menu or self.control_menu:return False
        if self.effects['transport']<=0 and not self.god_mode:
            self.notice='Walk over a green Transport tonic first.';self.notice_time=3;return False
        if self.teleport_cd>0:return False
        direction=self.direction();distance=420
        if self.aim is not None:distance=min(420,self.player.pos.distance_to(self.aim))
        # Teleport may cross a wall, but can only land on clear walkable ground.
        target=None
        for length in range(int(distance),35,-8):
            pos=self.player.pos+direction*length
            if self.free(pos):target=pos;break
        if target is None:return False
        self.burst(self.player.pos,(100,240,180),15);self.player.pos=target;self.player.rect.center=target
        self.teleport_cd=1.5;self.invulnerable=max(self.invulnerable,.35);self.mouse_path=[];self.target=None
        self.ensure_chunks();self.update_camera();self.burst(target,(100,240,180),15);return True

    def recall(self):
        if self.paused or self.help or self.dead or self.travel_menu or self.control_menu or self.recall_cd>0:return False
        if self.mana<20 and not self.god_mode:return False
        if not self.god_mode:self.mana-=20;self.recall_cd=8.;self.player.pos=self.entrance_gate()+V(0,-60);self.player.rect.center=self.player.pos
        self.mouse_path=[];self.target=None;self.ensure_chunks();self.update_camera();self.invulnerable=max(self.invulnerable,1.)
        self.notice='Recalled to the blue gate. Press F to choose a level.';self.notice_time=4;return True

    def update(self,dt,movement=None,shooting=None):
        if self.travel_menu or self.control_menu:return
        if self.paused or self.help or self.dead:return super().update(dt,movement,shooting)
        self.teleport_cd=max(0,self.teleport_cd-dt);self.recall_cd=max(0,self.recall_cd-dt);self.reveal_time=max(0,self.reveal_time-dt)
        for k in self.effects:self.effects[k]=max(0,self.effects[k]-dt)
        for d in self.decoys[:]:
            d.life-=dt;d.anim+=dt*6
            if d.life<=0 or d.health<=0:self.decoys.remove(d)
        # Preserve the core's collision/path behavior while speeding up walking.
        if self.effects['haste']>0 and movement is not None:movement=V(movement)*1.5
        if self.god_mode:self.player.health=100;self.mana=100
        before=self.player.pos.copy()
        if shooting is None:
            self.aim=V(pg.mouse.get_pos())+self.camera
            point=pg.mouse.get_pos()
            energy_button=next((r for name,_,r in self.toolbar() if name=='bolt'),None)
            over_energy=energy_button is not None and energy_button.collidepoint(point)
            shooting=(pg.mouse.get_pressed()[0] and (over_energy or (self.mouse_fire_mode and 132<point[1]<self.screen.get_height()-70))) or (not self.mouse_fire_mode and pg.mouse.get_pressed()[2] and 132<point[1]<self.screen.get_height()-70)
            if over_energy:self.aim=None
        super().update(dt,movement,shooting)
        if self.effects['haste']>0 and self.player.pos!=before:
            self.world.move(self.player.pos,(self.player.pos-before)*.5);self.player.rect.center=self.player.pos;self.ensure_chunks();self.update_camera()
        if movement is None and pg.key.get_pressed()[pg.K_1]:self.cast('bolt')
        if self.god_mode:self.player.health=100;self.mana=100

    def actor_image(self,e,name):
        if e is self.player and self.effects['invisible']>0:
            self.draw_ghost(e,95 if self.reveal_time<=0 else 185);return
        super().actor_image(e,name)

    def draw_ghost(self,e,alpha=130):
        name=('count','female_player','g')[self.character]
        row=(1 if e.facing.x>0 else 3) if abs(e.facing.x)>abs(e.facing.y) else (2 if e.facing.y>=0 else 0)
        if name not in self.frames:return
        img=self.frames[name][row][int(e.anim)%3].copy();img.set_alpha(alpha)
        p=self.point(e.pos);self.screen.blit(img,(p[0]-24,p[1]-39));pg.draw.circle(self.screen,(150,225,250),p,21,1)

    def draw_world(self):
        super().draw_world();w,h=self.screen.get_size()
        gate=self.entrance_gate();p=self.point(gate)
        pg.draw.circle(self.screen,(75,190,255),p,36,3);pg.draw.circle(self.screen,(130,230,255),p,27,2)
        self.text('RETURN PORTAL [F]',(p[0],p[1]+51),(140,225,255),center=True,small=True)
        if self.player.pos.distance_to(gate)>min(w,h)*.4:
            direction=(gate-self.player.pos).normalize();marker=V(w/2,h/2)+direction*min(w*.35,h*.3)
            pg.draw.circle(self.screen,(90,190,250),marker,18,2);self.text('GATE',marker,center=True,small=True)
        for d in self.decoys:
            self.draw_ghost(d,155);p=self.point(d.pos);self.text('ILLUSION',(p[0],p[1]-49),(235,145,255),center=True,small=True)
        for shot in self.shots:
            if shot['kind']!='bolt':continue
            p=V(self.point(shot['pos']));direction=shot['vel'].normalize()
            for i in range(1,4):pg.draw.circle(self.screen,(30,90+i*25,150+i*20),p-direction*i*7,9-i)
            pg.draw.circle(self.screen,(80,180,255),p,12);pg.draw.circle(self.screen,(170,240,255),p,8);pg.draw.circle(self.screen,(250,255,255),p,4)
        for pickup in self.pickups:
            if pickup['type'] not in POWER_INFO:continue
            kind=pickup['type'];label,_,color=POWER_INFO[kind];p=self.point(pickup['pos'])
            if not (-40<p[0]<w+40 and -40<p[1]<h+40):continue
            pg.draw.rect(self.screen,color,(p[0]-8,p[1]-10,16,23),border_radius=5);pg.draw.rect(self.screen,(235,240,210),(p[0]-5,p[1]-15,10,6))
            icon={'invisible':'I','transport':'T','illusion':'D','overcharge':'E','haste':'H'}[kind]
            self.text(icon,(p[0],p[1]+1),(20,30,45),center=True,small=True)
            self.text(label,(p[0],p[1]+25),color,center=True,small=True)
        active=[f'{POWER_INFO[k][0]} {t:.0f}s' for k,t in self.effects.items() if t>0]
        if active:
            self.text(' | '.join(active),(18,139),(170,235,245),small=True)
        self.text('F6: God mode ON  |  F7: explore any level' if self.god_mode else 'T teleport tonic | G recall gate | F6 God mode',(18,h-115),(255,220,100) if self.god_mode else (150,235,205),small=True)

    def toolbar(self):
        labels=[('melee','Space Sword'),('bolt','Fire Energy'),('fire','2 Fire'),('frost','3 Frost'),('nova','4 Nova'),('lightning','5 Chain'),('dash','E Dash'),('shield','Q Shield'),('heal','H Heal'),('teleport','T Blink'),('recall','G Gate')]
        w,h=self.screen.get_size();gap=4;bw=max(54,min(110,(w-24-gap*(len(labels)-1))//len(labels)))
        start=(w-(bw*len(labels)+gap*(len(labels)-1)))//2
        return [(name,label,pg.Rect(start+i*(bw+gap),h-64,bw,48)) for i,(name,label) in enumerate(labels)]

    def ability_status(self,name):
        if name=='teleport':return f'{self.teleport_cd:.1f}s' if self.teleport_cd>0 else ('ready' if self.effects['transport']>0 or self.god_mode else 'need tonic')
        if name=='recall':return f'{self.recall_cd:.1f}s' if self.recall_cd>0 else ('free' if self.god_mode else '20 mana')
        cooldown=self.cooldowns.get(name,0)
        if cooldown>0:return f'{cooldown:.1f}s'
        if name=='shield':return f'{self.shield_charges} uses'
        if name=='heal':return f'{self.potions} left'
        return 'free' if self.god_mode else f'{SPELLS[name][1]} mana'

    def action(self,name):
        if name=='teleport':self.teleport()
        elif name=='recall':self.recall()
        else:super().action(name)

    def draw(self):
        # draw_travel is inserted before the single display flip in the core.
        super().draw()

    def draw_travel(self):
        self.draw_mouse_controls()
        if self.control_menu:
            self.draw_control_menu();return
        if not self.travel_menu:return
        w,h=self.screen.get_size();overlay=pg.Surface((w,h),pg.SRCALPHA);overlay.fill((7,17,31,245));self.screen.blit(overlay,(0,0))
        self.text('PORTAL NETWORK',(w//2,92),(125,225,255),big=True,center=True)
        self.text('Return to saved locations. Defeated enemies, loot and progress stay saved.',(w//2,145),center=True)
        choices=self.travel_choices();pages=max(1,math.ceil(len(choices)/8));self.travel_page=max(0,min(pages-1,self.travel_page));self.travel_buttons=[]
        for i,stage in enumerate(choices[self.travel_page*8:self.travel_page*8+8]):
            rect=pg.Rect(w//2-300,195+i*48,600,41)
            pg.draw.rect(self.screen,(29,68,86) if stage==self.stage else (24,43,61),rect,border_radius=6)
            status='here' if stage==self.stage else ('explored' if str(stage) in self.progress else 'new')
            self.text(f'{i+1}. Level {stage} — {THEMES[(stage-1)%5]}  [{status}]',rect.center,center=True)
            self.travel_buttons.append((rect,stage))
        self.text(f'Page {self.travel_page+1}/{pages}  •  Left/right arrows: pages  •  1–8 or click: travel',(w//2,h-120),center=True)
        self.text('GOD MODE — next page reveals more levels' if self.god_mode else 'F or Esc: close portal menu',(w//2,h-85),(255,220,100) if self.god_mode else (160,205,225),center=True)

    def top_buttons(self):
        w,_=self.screen.get_size()
        return [('god',pg.Rect(w-294,94,160,30)),('menu',pg.Rect(w-126,94,108,30))]

    def draw_button(self,rect,label,active=False,enabled=True):
        hover=rect.collidepoint(pg.mouse.get_pos())
        color=(53,95,79) if active else (36,69,88) if enabled else (31,38,48)
        if hover and enabled:color=tuple(min(255,c+15) for c in color)
        pg.draw.rect(self.screen,color,rect,border_radius=6)
        pg.draw.rect(self.screen,(103,182,171) if active else (70,105,128),rect,1,border_radius=6)
        self.text(label,rect.center,(238,234,169) if active else (225,237,245) if enabled else (118,132,148),center=True,small=True)

    def draw_mouse_controls(self):
        w,_=self.screen.get_size()
        pg.draw.rect(self.screen,(13,23,35),(12,94,w-320,32))
        self.text('LEFT: hold to FIRE energy | RIGHT: walk | WASD: move' if self.mouse_fire_mode else 'LEFT: walk | RIGHT: hold to FIRE energy | WASD: move',(18,104),(170,225,235),small=True)
        for action,rect in self.top_buttons():
            self.draw_button(rect,'God mode: ON' if self.god_mode else 'God mode: OFF',self.god_mode) if action=='god' else self.draw_button(rect,'MENU')

    def open_controls(self):
        self.control_menu=True;self.control_page=0;self.travel_menu=False;self.menu_message=''
        self.mouse_path=[];self.target=None

    def menu_choices(self):
        highest=max([self.stage]+[int(k) for k in self.progress if k.isdigit()])
        # Show the five themes even before unlocking them, and allow previews in God mode.
        end=max(5,highest)
        if self.god_mode:end=max(end,(self.control_page+1)*6)
        elif self.state()['boss_dead']:end=max(end,self.stage+1)
        return list(range(1,end+1))

    def control_layout(self):
        w,h=self.screen.get_size();cx=w//2
        choices=self.menu_choices();pages=max(1,math.ceil(len(choices)/6))
        self.control_page=max(0,min(pages-1,self.control_page))
        available=set(self.travel_choices());buttons=[]
        buttons.append(('god',None,pg.Rect(cx-220,100,440,36),True))
        buttons.append(('mouse',None,pg.Rect(cx-290,145,580,32),True))
        for index in range(3):
            buttons.append(('character',index,pg.Rect(cx-290+index*198,190,184,84),True))
        for i,stage in enumerate(choices[self.control_page*6:self.control_page*6+6]):
            enabled=self.god_mode or stage in available
            buttons.append(('level',stage,pg.Rect(cx-290,316+i*30,580,27),enabled))
        y=min(h-120,510)
        buttons.extend([('previous',None,pg.Rect(cx-290,y,135,32),self.control_page>0),
                        ('next',None,pg.Rect(cx+155,y,135,32),self.god_mode or self.control_page+1<pages),
                        ('play',None,pg.Rect(cx-290,h-66,180,42),True),
                        ('save',None,pg.Rect(cx-90,h-66,180,42),True),
                        ('quit',None,pg.Rect(cx+110,h-66,180,42),True)])
        return buttons

    def draw_control_menu(self):
        w,h=self.screen.get_size();cx=w//2
        overlay=pg.Surface((w,h),pg.SRCALPHA);overlay.fill((7,17,30,247));self.screen.blit(overlay,(0,0))
        self.text('MYSTIC ENDLESS',(cx,40),(140,225,235),big=True,center=True)
        self.text(self.menu_message or 'Choose a character, then click a level or Continue / Play.',(cx,78),center=True)
        self.text('LEVEL SELECT — five environments to explore',(cx,296),(158,197,222),center=True)
        self.menu_buttons=self.control_layout()
        for action,stage,rect,enabled in self.menu_buttons:
            if action=='character':
                self.draw_character_card(stage,rect)
                continue
            if action=='god':label='GOD MODE: ON — cannot die' if self.god_mode else 'GOD MODE: OFF — click to turn on'
            elif action=='mouse':label='MOUSE: Left = FIRE energy  |  Right = walk  (click to switch)' if self.mouse_fire_mode else 'MOUSE: Left = walk  |  Right = FIRE energy  (click to switch)'
            elif action=='level':
                status='CURRENT' if stage==self.stage else 'LOCKED' if not enabled else 'EXPLORED' if str(stage) in self.progress else 'NEW'
                label=f'Level {stage}: {THEMES[(stage-1)%5]}   [{status}]'
            else:label={'previous':'< Previous','next':'Next >','play':'Respawn & play' if self.dead else 'Continue / Play','save':'Save adventure','quit':'Save & Quit'}[action]
            self.draw_button(rect,label,(action=='god' and self.god_mode) or (action=='level' and stage==self.stage),enabled)
        page_y=min(h-120,510)+16
        self.text(f'Page {self.control_page+1}',(cx,page_y),center=True,small=True)
        message='God mode lets you visit any level. Next shows more levels.' if self.god_mode else 'Turn God mode ON above to preview locked levels safely.'
        self.text(message,(cx,h-94),(244,215,135) if self.god_mode else (154,194,212),center=True,small=True)

    def draw_character_card(self,index,rect):
        selected=index==self.character
        self.draw_button(rect,'',selected,True)
        name=('count','female_player','g')[index]
        if name in self.frames:
            frame=self.frames[name][2][int(pg.time.get_ticks()/180)%3]
            self.screen.blit(frame,frame.get_rect(midtop=(rect.centerx,rect.y+3)))
        label=('Mystic','Sorceress','Blue Guardian')[index]
        self.text(label+(' [selected]' if selected else ''),(rect.centerx,rect.bottom-12),(245,231,156) if selected else (215,231,242),center=True,small=True)

    def menu_action(self,action,stage=None):
        if action=='god':self.toggle_god()
        elif action=='menu':self.open_controls()
        elif action=='mouse':self.mouse_fire_mode=not self.mouse_fire_mode
        elif action=='character':
            if stage in (0,1,2):
                self.character=stage
                self.menu_message=('Mystic','Sorceress','Blue Guardian')[stage]+' selected. All characters can use every spell.'
        elif action=='play':
            if self.dead:self.respawn()
            self.control_menu=False;self.paused=False;self.help=False
        elif action=='save':self.menu_message='Adventure saved.' if self.save() else 'Could not save — check folder permissions.'
        elif action=='quit':self.save();self.running=False
        elif action=='previous':self.control_page=max(0,self.control_page-1)
        elif action=='next':self.control_page+=1
        elif action=='level':
            if self.god_mode or stage in self.travel_choices():
                if self.dead:self.player.health=100;self.mana=100
                self.dead=False;self.paused=False;self.help=False
                self.travel_to(stage)

    def menu_event(self,event):
        if self.control_menu:
            if event.type in (pg.QUIT,pg.VIDEORESIZE):return False
            if event.type==pg.KEYDOWN:
                if event.key==pg.K_ESCAPE:self.menu_action('play')
                elif event.key==pg.K_F6:self.toggle_god()
                elif event.key==pg.K_F5:self.save()
                elif event.key==pg.K_RIGHT:self.menu_action('next')
                elif event.key==pg.K_LEFT:self.menu_action('previous')
            elif event.type==pg.MOUSEBUTTONDOWN and event.button==1:
                for action,stage,rect,enabled in self.control_layout():
                    if rect.collidepoint(event.pos):
                        if enabled:self.menu_action(action,stage)
                        break
            return True
        if event.type==pg.MOUSEBUTTONDOWN and event.button==1:
            for action,rect in self.top_buttons():
                if rect.collidepoint(event.pos):self.menu_action(action);return True
        return False

    def events(self):
        remaining=[]
        for event in pg.event.get():
            if self.menu_event(event):continue
            if event.type==pg.KEYDOWN and event.key==pg.K_F6:
                self.toggle_god();continue
            if event.type==pg.KEYDOWN and event.key==pg.K_F7 and self.god_mode and not self.help:
                self.paused=False;self.travel_menu=not self.travel_menu;self.travel_page=0;continue
            if self.travel_menu:
                if event.type==pg.QUIT:self.save();self.running=False
                elif event.type==pg.VIDEORESIZE:remaining.append(event)
                elif event.type==pg.KEYDOWN:
                    if event.key in (pg.K_ESCAPE,pg.K_f):self.travel_menu=False
                    elif event.key==pg.K_F5:self.save()
                    elif event.key==pg.K_RIGHT:self.travel_page+=1
                    elif event.key==pg.K_LEFT:self.travel_page=max(0,self.travel_page-1)
                    elif pg.K_1<=event.key<=pg.K_8:
                        choices=self.travel_choices();index=self.travel_page*8+event.key-pg.K_1
                        if index<len(choices):self.travel_to(choices[index])
                elif event.type==pg.MOUSEBUTTONDOWN and event.button==1:
                    choice=next((stage for rect,stage in self.travel_buttons if rect.collidepoint(event.pos)),None)
                    if choice is not None:self.travel_to(choice)
                continue
            if event.type==pg.MOUSEBUTTONDOWN and self.mouse_fire_mode and not (self.paused or self.help or self.dead):
                if event.pos[1]>132 and event.pos[1]<self.screen.get_height()-70:
                    self.aim=V(event.pos)+self.camera
                    if event.button==1:self.cast('bolt');continue
                    if event.button==3:
                        target=V(event.pos)+self.camera;path=self.route(self.player.pos,target)
                        if path:self.mouse_path=path;self.target=target
                        else:self.notice='No clear walking route. Right-click nearer a passage.';self.notice_time=3
                        continue
            if event.type==pg.KEYDOWN and not (self.paused or self.help or self.dead):
                if event.key==pg.K_f:self.open_travel();continue
                if event.key==pg.K_t:self.teleport();continue
                if event.key==pg.K_g:self.recall();continue
            remaining.append(event)
        for event in remaining:pg.event.post(event)
        super().events()
