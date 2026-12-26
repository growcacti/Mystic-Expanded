"""Original desert enemies, sprite art, and recurring boss encounters."""
import math
from game import Actor, V, pg

DESERT_TYPES = ('scarab', 'wraith', 'golem', 'pharaoh')
COLORS = {'scarab': (246, 188, 65), 'wraith': (56, 228, 195),
          'golem': (190, 140, 83), 'pharaoh': (248, 98, 61)}
NAMES = {'scarab': 'Dune Scarab', 'wraith': 'Sand Wraith',
         'golem': 'Stone Sentinel', 'pharaoh': 'The Sunken Pharaoh'}


def make_enemy(game, kind, pos, wave):
    """Build an enemy with its own stats and attack state."""
    rank = min(12, max(0, wave-1))
    stats = {'scarab': (55 + rank*4, 138+rank*2),
             'wraith': (70 + rank*5, 92+rank*2),
             'golem': (150 + rank*7, 65+rank),
             'pharaoh': (650 + max(0,wave//4-1)*100, 85+rank)}
    hp, speed = stats[kind]
    e = Actor(pos, hp)
    e.kind = kind
    e.hit_size = (46,48) if kind=="pharaoh" else (32,34) if kind=="golem" else (28,30)
    e.base_speed = e.speed = speed
    e.fire_timer = 1.0 + game.rng.random()
    e.repath = game.rng.random()
    e.warn = 0.0
    e.attack = None
    e.target = e.pos.copy()
    e.charge_left = 0.0
    e.phase = 1
    e.attack_number = 0
    return e


def spawn_desert_wave(game):
    game.wave += 1
    local = game.level_wave
    boss_wave = local % 4 == 0
    kinds = ['scarab','wraith','golem']
    if boss_wave:
        # A shorter boss wave: the Pharaoh and two escorts.
        kinds = ['pharaoh','scarab','wraith']
        game.banner = 'BOSS: The Sunken Pharaoh — dodge the marked attacks!'
        game.banner_time = 5
        game.player.health = min(100,game.player.health+20)
        game.mana = 100
        nearby=[p for p in game.level3_spawn_cells
                if 45 <= p.distance_to(game.player.pos) <= 120
                and game.line_clear(p,game.player.pos)]
        potion_pos=min(nearby,key=lambda p:p.distance_squared_to(game.player.pos)).copy() if nearby else game.safe_pos()
        game.shield_potions.append({'pos':potion_pos})
    else:
        kinds = [kinds[i%3] for i in range(min(6 + (local-1)*2, 20))]
        game.banner = f'Desert wave {local} — Pharaoh in {4-local%4} wave(s)'
        game.banner_time = 3
    used = []
    for i, kind in enumerate(kinds):
        preferred = game.spawn_points[i] if i < len(game.spawn_points) else None
        if kind == 'pharaoh':
            # Prefer a visible, reachable spawn in a clear open area.
            near = [p for p in game.level3_spawn_cells
                    if 370 < p.distance_to(game.player.pos) < 650
                    and game.line_clear(p,game.player.pos)]
            if near:
                preferred = min(near, key=lambda p: p.distance_squared_to(game.player.pos))
        pos = game.safe_pos(preferred, far=True)
        for _ in range(30):
            if all(pos.distance_to(other)>44 for other in used):
                break
            pos = game.safe_pos(far=True)
        used.append(pos)
        game.enemies.append(make_enemy(game,kind,pos,local))
    game.next_wave = 3.0


def bolt(game, enemy, direction, speed, damage, kind):
    game.enemy_shots.append({'pos':enemy.pos.copy(),'vel':direction.normalize()*speed,
                             'life':3.0,'kind':kind,'damage':damage})


def begin_attack(enemy, attack, target, duration):
    enemy.attack = attack
    enemy.target = V(target)
    enemy.warn = duration
    enemy.speed = 0


def blast(game, enemy, radius, damage, color):
    game.burst(enemy.pos,color,26)
    # Shockwaves can hit the hero and illusion decoys, but solid terrain protects both.
    for target in [game.player]+list(getattr(game,'decoys',[])):
        if target.pos.distance_to(enemy.pos)<=radius and game.line_clear(enemy.pos,target.pos):
            game.hit_target(target,damage)


def update_enemy(game, e, dt):
    """Choose an attack; actual movement stays in the shared collision engine."""
    target = game.combat_target(e)
    if target is None:return
    distance = e.pos.distance_to(target.pos)
    clear = game.line_clear(e.pos,target.pos)
    e.fire_timer = max(0,e.fire_timer-dt)
    e.speed = e.base_speed
    if e.kind == 'pharaoh':
        phase = 3 if e.health <= e.max_health*.30 else 2 if e.health <= e.max_health*.65 else 1
        if phase != e.phase:
            e.phase = phase
            game.banner = ('The Pharaoh is enraged!' if phase == 3 else 'The Pharaoh summons fiercer magic!')
            game.banner_time = 3
        e.speed = e.base_speed + 12*(e.phase-1)
    if e.charge_left > 0:
        e.charge_left = max(0,e.charge_left-dt)
        # Short fast pursuit, still resolved by wall collision.
        e.speed = 310
        return
    if e.warn > 0:
        e.speed = 0
        e.warn = max(0,e.warn-dt)
        if e.warn > 0: return
        attack = e.attack
        e.attack = None
        if attack == 'charge':
            e.charge_left = .45
            e.fire_timer = 3.2
        elif attack == 'slam':
            blast(game,e,115,25,COLORS['golem'])
            e.fire_timer = 3.0
        elif attack == 'royal_slam':
            blast(game,e,165,34,COLORS['pharaoh'])
            # A ring of slow fire orbs accompanies the shockwave.
            for i in range(8 if e.phase<3 else 12):
                bolt(game,e,V(1,0).rotate(i*360/(8 if e.phase<3 else 12)),210,18,'sunfire')
            e.fire_timer = 2.2 if e.phase==3 else 3.0
        elif attack in ('wraith', 'sunfire'):
            direction = e.target-e.pos
            if direction.length_squared() > 1:
                direction.normalize_ip()
                angles = (0,) if attack=='wraith' else ((-24,0,24) if e.phase==1 else (-40,-20,0,20,40))
                for angle in angles:
                    bolt(game,e,direction.rotate(angle), 290 if attack=='wraith' else 260+35*e.phase,
                         20 if attack=='wraith' else 22,attack)
            e.fire_timer = 2.0 if attack=='wraith' else 2.5-.4*(e.phase-1)
        return
    if e.kind == 'scarab':
        if clear and 55<distance<240 and e.fire_timer<=0:
            begin_attack(e,'charge',target.pos,.38)
    elif e.kind == 'wraith':
        if clear and 150<distance<350:
            e.speed=0
        if clear and distance<550 and e.fire_timer<=0:
            begin_attack(e,'wraith',target.pos,.42)
    elif e.kind == 'golem':
        if clear and distance<125 and e.fire_timer<=0:
            begin_attack(e,'slam',e.pos,.75)
    else:
        if clear and 185<distance<360: e.speed=0
        if clear and distance<600 and e.fire_timer<=0:
            e.attack_number += 1
            if distance<170 or (e.phase>=2 and e.attack_number%3==0):
                begin_attack(e,'royal_slam',e.pos,.85)
            else:
                begin_attack(e,'sunfire',target.pos,.6 if e.phase==1 else .45)


def sprite(kind, facing, anim, flash):
    """Small original game sprites, drawn at pixel resolution and enlarged."""
    size = 32
    t = int(anim)%3-1
    s=pg.Surface((size,size),pg.SRCALPHA)
    d=pg.draw
    dark=(45,30,32)
    if kind == 'scarab':
        # jointed legs, golden armoured shell and turquoise eyes
        for y in (10,16,22):
            d.lines(s,dark,False,[(10,y),(5,y+t),(2,y+3)],3)
            d.lines(s,dark,False,[(22,y),(27,y-t),(30,y+3)],3)
            d.lines(s,(174,115,47),False,[(10,y),(5,y+t),(2,y+3)],1)
            d.lines(s,(174,115,47),False,[(22,y),(27,y-t),(30,y+3)],1)
        d.ellipse(s,dark,(7,4,18,24))
        d.ellipse(s,(171,103,36),(9,5,14,21))
        d.ellipse(s,(228,171,60),(10,6,12,18))
        d.line(s,(255,230,124),(16,7),(16,24),2)
        d.ellipse(s,(64,42,30),(10,21,12,8))
        d.circle(s,(88,255,218),(12,24),2);d.circle(s,(88,255,218),(20,24),2)
        d.line(s,dark,(11,27),(7,30),2);d.line(s,dark,(21,27),(25,30),2)
    elif kind=='wraith':
        # floating torn robe with glowing eyes and sand magic
        d.polygon(s,(22,45,62),[(16,2),(7,9),(8,18),(3,25),(9,24),(8,30),(15,26+t),(21,31),(22,25),(29,27),(24,18),(25,9)])
        d.polygon(s,(45,114,118),[(16,4),(10,10),(11,21),(7,25),(16,22),(23,26),(21,10)])
        d.polygon(s,(88,186,173),[(16,6),(11,11),(13,18),(16,14),(19,18),(21,11)])
        d.ellipse(s,(18,42,51),(11,10,10,8))
        d.line(s,(154,255,227),(13,13),(15,13),2);d.line(s,(154,255,227),(18,13),(20,13),2)
        d.circle(s,(30,99,97),(5,19+t),4);d.circle(s,(123,255,207),(5,19+t),2)
        d.circle(s,(30,99,97),(27,19-t),4);d.circle(s,(123,255,207),(27,19-t),2)
    else:
        boss=kind=='pharaoh'
        # Carved stone sentinel / ornate jackal-like desert monarch
        outline=(46,35,36); mid=(99,101,92) if not boss else (125,65,35)
        gold=(178,155,110) if not boss else (220,156,53)
        glow=(154,215,210) if not boss else (255,221,94)
        d.rect(s,outline,(9,21,6,10));d.rect(s,outline,(18,21,6,10))
        d.rect(s,mid,(10,22,4,8));d.rect(s,mid,(19,22,4,8))
        d.polygon(s,outline,[(7,10),(25,10),(29,15),(28,24),(22,26),(10,26),(4,24),(3,15)])
        d.polygon(s,mid,[(8,12),(24,12),(26,23),(19,25),(11,24),(6,20)])
        for x,y in ((4,14+t),(24,14-t)):
            d.rect(s,outline,(x,y,5,11));d.rect(s,gold,(x+1,y+1,3,7))
        d.rect(s,gold,(10,12,12,5));d.rect(s,outline,(13,14,6,8));d.rect(s,glow,(15,15,2,5))
        d.rect(s,outline,(10,3,12,11));d.rect(s,gold,(11,4,10,8))
        d.rect(s,outline,(12,7,8,3));d.rect(s,glow,(13,8,2,1));d.rect(s,glow,(18,8,2,1))
        if boss:
            d.polygon(s,outline,[(9,5),(8,0),(14,4),(18,4),(24,0),(23,6)])
            d.polygon(s,gold,[(10,1),(14,5),(18,5),(22,1),(22,6),(10,6)])
            d.line(s,(247,208,103),(26,9),(27,29),2)
            d.circle(s,(240,118,48),(26,7),4);d.circle(s,(255,231,121),(26,7),2)
        else:
            for a,b in [((12,4),(15,7)),((20,18),(17,21)),((10,22),(14,23))]:
                d.line(s,outline,a,b,1)
    if kind=='scarab':
        s=pg.transform.rotate(s, math.degrees(math.atan2(facing.x,facing.y)))
    elif facing.x<-.2: s=pg.transform.flip(s,True,False)
    if flash>0: s.fill((72,58,46,0),special_flags=pg.BLEND_RGBA_ADD)
    out= 64 if kind=='pharaoh' else 46 if kind=='golem' else 38
    return pg.transform.scale(s,(out,out))


def draw_enemy(game,e):
    x,y=game.point(e.pos)
    width=46 if e.kind=='pharaoh' else 30
    pg.draw.ellipse(game.screen,(69,53,43),(x-width//2,y+6,width,12))
    img=sprite(e.kind,e.facing,e.anim,e.flash)
    game.screen.blit(img,img.get_rect(center=(x,y-5)))
    top=y-(42 if e.kind=='pharaoh' else 32)
    pg.draw.rect(game.screen,(45,30,30),(x-width//2,top,width,5))
    pg.draw.rect(game.screen,COLORS[e.kind],(x-width//2,top,round(width*max(0,e.health/e.max_health)),5))
    if e.kind=='pharaoh' and e.phase>1:
        pg.draw.circle(game.screen,(255,140,50) if e.phase==2 else (231,65,54),(x,y),31,2)
    if e.warn>0:
        color=(255,107,58)
        if e.attack in ('slam','royal_slam'):
            radius=165 if e.attack=='royal_slam' else 115
            pg.draw.circle(game.screen,color,(x,y),radius,3)
            pg.draw.circle(game.screen,(246,207,110),(x,y),radius-5,1)
        else:
            target=game.point(e.target)
            pg.draw.line(game.screen,color,(x,y),target,2)
            pg.draw.circle(game.screen,color,target,13,2)
        pg.draw.circle(game.screen,color,(x,y),20,2)
    if game.debug:
        pg.draw.rect(game.screen,(0,255,220),e.rect.move(-game.camera.x,-game.camera.y),1)


def draw_boss_hud(game):
    boss=next((e for e in game.enemies if getattr(e,'kind','')=='pharaoh'),None)
    if not boss:return
    w,h=game.screen.get_size()
    bar_width=min(460,max(120,w-230))
    x=(w-bar_width)//2
    pg.draw.rect(game.screen,(32,25,38),(x-9,128,bar_width+18,48),border_radius=6)
    game.text(f'THE SUNKEN PHARAOH   •   PHASE {boss.phase}/3', (w//2,141), (255,218,145),center=True)
    pg.draw.rect(game.screen,(86,36,43),(x,154,bar_width,14),border_radius=4)
    pg.draw.rect(game.screen,(221,73,56),(x,154,round(bar_width*max(0,boss.health/boss.max_health)),14),border_radius=4)
    game.text(f'{boss.health} / {boss.max_health}',(w//2,161),(255,245,225),center=True)
