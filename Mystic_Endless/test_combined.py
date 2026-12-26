"""Functional checks for the merged worlds. Run with SDL dummy drivers in CI."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json
import tempfile
import unittest
from pathlib import Path
import pygame as pg
from world import World,TILE,SIDE,SPAN,chunk_of,cell_pos
from game import Game,Actor,V


class WorldTests(unittest.TestCase):
    def test_connected_exit_network_and_negative_coordinates(self):
        for stage in range(1,6):
            world=World(123,stage)
            for cx in range(-3,4):
                for cy in range(-3,4):
                    chunk=world.chunk(cx,cy);floor=chunk['floor']
                    self.assertTrue(all(p in floor for p in ((0,12),(23,12),(12,0),(12,23))))
                    self.assertGreaterEqual(len(chunk['spawns']),5)
                    reached={(12,12)};pending=[(12,12)]
                    while pending:
                        x,y=pending.pop()
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                            p=x+dx,y+dy
                            if p in floor and p not in reached:reached.add(p);pending.append(p)
                    self.assertEqual(reached,floor)
                    self.assertEqual(chunk,World(123,stage).chunk(cx,cy))
            for boundary in (-24,0,24):
                p=V(boundary*TILE,12.5*TILE)
                self.assertTrue(world.free(p));world.move(p,V(-60,0));self.assertTrue(world.free(p))
        self.assertEqual(chunk_of((-1,-1)),(-1,-1))

    def test_travel_beyond_old_map_edges(self):
        world=World(42,1);pos=V(12.5*TILE,12.5*TILE)
        for _ in range(1000):world.move(pos,V(-13,0))
        self.assertLess(pos.x,-10000);self.assertTrue(world.free(pos))
        for _ in range(2000):world.move(pos,V(13,0))
        self.assertGreater(pos.x,10000);self.assertTrue(world.free(pos))

    def test_cache_is_bounded(self):
        world=World(1,1);first=world.chunk(0,0)
        for i in range(150):world.chunk(i,0)
        self.assertLessEqual(len(world.cache),96)
        self.assertEqual(world.chunk(0,0),first)


class GameTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.save=Path(self.temp.name)/'save.json'
        self.game=Game(321,False,self.save)
        self.game.enemies=[];self.game.enemy_shots=[]

    def tearDown(self):pg.quit();self.temp.cleanup()

    def enemy(self,offset=(0,55),kind='crawler',identity='test'):
        self.game.spawn_enemy(identity,kind,self.game.player.pos+V(offset),self.game.rng)
        e=self.game.enemies[-1];e.health=e.max_health=1000
        return e

    def test_melee_and_wall_protected_damage(self):
        g=self.game;e=self.enemy();g.aim=g.player.pos+V(0,200)
        self.assertTrue(g.cast('melee'));self.assertLess(e.health,1000)
        self.assertFalse(g.cast('melee'))
        # Place an enemy in a known wall, verifying AOE can't penetrate geometry.
        wall=next((p for p in g.world.chunk(0,0)['floor'] if (p[0]+1,p[1]) not in g.world.chunk(0,0)['floor']),None)
        self.assertIsNotNone(wall)
        floor=sorted(g.world.chunk(0,0)['floor']);pair=None
        for a in floor[::4]:
            for b in floor[::4]:
                p1,p2=cell_pos(0,0,*a),cell_pos(0,0,*b)
                if 40<p1.distance_to(p2)<170 and not g.line_clear(p1,p2):pair=(p1,p2);break
            if pair:break
        self.assertIsNotNone(pair);g.player.pos=pair[0];e.pos=pair[1];hp=e.health;g.mana=100
        g.cast('nova');self.assertEqual(e.health,hp)

    def test_spell_effects_and_pickups(self):
        g=self.game;e=self.enemy();g.aim=e.pos.copy()
        self.assertTrue(g.cast('fire'));self.assertEqual(g.shots[-1]['kind'],'fire')
        for _ in range(20):g.update_projectiles(.016)
        self.assertLess(e.health,1000)
        g.mana=100;self.assertTrue(g.cast('frost'));self.assertGreater(e.slow,0)
        g.mana=100;hp=e.health;self.assertTrue(g.cast('nova'));self.assertLess(e.health,hp)
        g.mana=100;hp=e.health;self.assertTrue(g.cast('lightning'));self.assertLess(e.health,hp)
        g.mana=100;old=g.player.pos.copy();self.assertTrue(g.cast('dash'));self.assertGreater(g.player.pos.distance_to(old),100)
        g.player.health=40;self.assertTrue(g.heal());self.assertEqual(g.player.health,85)

    def test_shield_two_uses_and_no_waste(self):
        g=self.game;self.assertTrue(g.use_shield());self.assertEqual(g.shield_charges,1)
        self.assertFalse(g.use_shield());self.assertEqual(g.shield_charges,1)
        self.assertFalse(g.take_damage(99));self.assertEqual(g.player.health,100)
        g.shield_time=0;self.assertTrue(g.use_shield());self.assertEqual(g.shield_charges,0)
        g.shield_time=0;g.invulnerable=0;self.assertTrue(g.take_damage(10))

    def test_sector_objectives_boss_and_portal(self):
        g=self.game;g.open_stage(3)
        for cx,cy in ((1,0),(-1,0),(0,1)):
            for i in range(4):g.dead_ids.add(f'{cx}:{cy}:enemy:{i}')
        g.enemies=[];g.update(.016,V(),False)
        self.assertEqual(len(g.cleared),3);self.assertTrue(g.boss_active)
        boss=next(e for e in g.enemies if e.kind=='pharaoh')
        boss.health=1;g.damage_enemy(boss,10);self.assertIsNotNone(g.portal)
        g.player.pos=g.portal+V(200,0);self.assertFalse(g.advance());g.player.pos=g.portal.copy();self.assertTrue(g.advance())
        self.assertEqual(g.stage,4);self.assertEqual(g.rank,1)

    def test_no_repeat_kills_on_chunk_reload(self):
        g=self.game;g.open_stage(1);g.player.pos=cell_pos(1,0,12,12);g.ensure_chunks()
        e=next(e for e in g.enemies if e.home==(1,0));key=e.identity;g.damage_enemy(e,99999)
        g.player.pos=cell_pos(10,0,12,12);g.ensure_chunks()
        g.player.pos=cell_pos(1,0,12,12);g.ensure_chunks()
        self.assertNotIn(key,[e.identity for e in g.enemies])

    def test_save_load_and_old_saves_untouched(self):
        g=self.game;g.stage=5;g.open_stage(5);g.rank=4;g.gold=91;g.character=1
        g.player.pos=cell_pos(-2,-3,12,12);g.visited.add((-2,-3));g.dead_ids.add('record');g.shield_time=3.5
        g.portal=g.player.pos+V(10,0);self.assertTrue(g.save())
        h=Game(None,True,self.save)
        self.assertEqual(h.stage,5);self.assertEqual(h.rank,4);self.assertEqual(h.gold,91)
        self.assertEqual(h.character,1);self.assertIn('record',h.dead_ids)
        self.assertEqual(h.player.pos,g.player.pos);self.assertEqual(h.portal,g.portal);self.assertEqual(h.shield_time,3.5)

    def test_mouse_and_enemy_route(self):
        g=self.game
        # Pick reachable floor cells with a solid obstruction between them.
        cells=sorted(g.world.chunk(0,0)['floor']);pair=None
        for a in cells[::7]:
            for b in cells[::9]:
                start=cell_pos(0,0,*a);end=cell_pos(0,0,*b)
                if not g.line_clear(start,end):pair=(start,end);break
            if pair:break
        self.assertIsNotNone(pair);path=g.route(*pair);self.assertTrue(path)
        pos=pair[0].copy()
        for target in path:
            self.assertTrue(g.world.free(target));self.assertTrue(g.line_clear(pos,target));pos=target

    def test_render_all_levels_and_boss_phases(self):
        g=self.game
        for stage in range(1,7):
            g.open_stage(stage);g.draw()
        for kind in ('crawler','bat','dark','brute','runner','imp','scarab','wraith','golem','pharaoh'):
            g.enemies=[];e=self.enemy((120,0),kind,kind)
            for fraction in (1.,.5,.2):
                e.health=e.max_health*fraction
                if kind=='pharaoh':
                    import desert_combat
                    desert_combat.update_enemy(g,e,.01)
                g.draw()
        g.help=True;g.draw();g.help=False;g.paused=True;g.draw();g.paused=False
        g.player.health=1;g.invulnerable=0;g.take_damage(100);self.assertTrue(g.dead);g.draw();g.respawn();self.assertFalse(g.dead)

if __name__=='__main__':unittest.main()
