"""Persistence and actual gameplay checks for portal and potion expansion."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json
import tempfile
import unittest
from pathlib import Path
import pygame as pg
from powers import ExpandedGame,POWER_INFO
from game import V
from world import cell_pos

class ExpansionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'adventure.json'
        self.g=ExpandedGame(321,False,self.path)
    def tearDown(self):pg.quit();self.tmp.cleanup()
    def power(self,kind):
        g=self.g;p=dict(pos=g.player.pos.copy(),type=kind,key='test:'+kind,home=(0,0))
        g.pickups.append(p);g.update(.01,V(),False);return p
    def unlock(self):
        self.g.state()['boss_dead']=True;self.g.portal=self.g.player.pos.copy()
    def test_portal_round_trip_keeps_every_level(self):
        g=self.g;g.open_stage(3);g.player.pos=cell_pos(-2,1,12,12);g.ensure_chunks()
        g.visited.add((-2,1));g.cleared.add((-2,1));g.gold=42;g.rank=4
        e=g.enemies[0];e.health-=13;key=e.identity;health=e.health;pos=e.pos.copy()
        drop=dict(pos=g.player.pos.copy()+V(80,0),type='potion',key='left-behind',home=(-2,1),drop=True)
        g.pickups.append(drop);resume=g.player.pos.copy();self.unlock()
        self.assertTrue(g.advance());self.assertEqual(g.stage,4)
        self.assertTrue(g.travel_to(3));self.assertEqual(g.player.pos,resume)
        self.assertEqual(g.gold,42);self.assertEqual(g.rank,4);self.assertIn((-2,1),g.cleared)
        restored=next(e for e in g.enemies if e.identity==key)
        self.assertEqual(restored.health,health);self.assertEqual(restored.pos,pos)
        self.assertIn('left-behind',[p['key'] for p in g.pickups])
    def test_ordinary_enemy_damage_survives_unload_and_save(self):
        g=self.g;e=next(e for e in g.enemies if e.home==(1,0));e.health-=17;key=e.identity;hp=e.health
        g.player.pos=cell_pos(20,0,12,12);g.ensure_chunks()
        g.player.pos=cell_pos(1,0,12,12);g.ensure_chunks()
        self.assertEqual(next(e for e in g.enemies if e.identity==key).health,hp)
        self.assertTrue(g.save());h=ExpandedGame(None,True,self.path)
        self.assertEqual(next(e for e in h.enemies if e.identity==key).health,hp)
    def test_invisibility_prevents_tracking_but_attack_reveals(self):
        g=self.g;self.power('invisible');enemy=g.enemies[0]
        self.assertIsNone(g.combat_target(enemy));g.aim=g.player.pos+V(0,300)
        self.assertTrue(g.cast('bolt'));self.assertIs(g.combat_target(enemy),g.player)
        g.reveal_time=0;self.assertIsNone(g.combat_target(enemy))
        # Invisibility is not invulnerability: an existing shot can still hit.
        g.invulnerable=0;hp=g.player.health;g.take_damage(5);self.assertEqual(g.player.health,hp-5)
    def test_illusions_draw_enemy_attacks_and_absorb_bolts(self):
        g=self.g;self.power('illusion');self.assertEqual(len(g.decoys),2)
        enemy=g.enemies[0];enemy.pos=g.player.pos+V(0,150)
        target=g.combat_target(enemy);self.assertIn(target,g.decoys)
        hp=g.player.health
        g.enemy_shots=[dict(pos=target.pos+V(-3,0),vel=V(1,0),life=2,kind='dark',damage=20)]
        g.update_projectiles(.01);self.assertLess(target.health,45);self.assertEqual(g.player.health,hp)
        g.hit_target(target,100);self.assertNotIn(target,g.decoys)
    def test_transport_potion_teleports_only_to_safe_floor(self):
        g=self.g;g.aim=g.player.pos+V(250,0);self.assertFalse(g.teleport())
        self.power('transport');before=g.player.pos.copy();self.assertTrue(g.teleport())
        self.assertGreater(g.player.pos.distance_to(before),200);self.assertTrue(g.free(g.player.pos))
        self.assertFalse(g.teleport());g.effects['transport']=0;g.teleport_cd=0;self.assertFalse(g.teleport())
    def test_energy_surge_is_actual_three_projectile_spell(self):
        g=self.g;self.power('overcharge');g.shots=[];g.aim=g.player.pos+V(0,300)
        self.assertTrue(g.cast('bolt'));self.assertEqual(len(g.shots),3)
        self.assertEqual(len({round(p['vel'].x,3) for p in g.shots}),3)
        g.effects['overcharge']=0;g.cooldowns['bolt']=0;g.shots=[];g.cast('bolt');self.assertEqual(len(g.shots),1)
    def test_shield_potion_activates_immediately(self):
        g=self.g;g.shield_time=0;g.invulnerable=0;self.power('shield')
        self.assertGreater(g.shield_time,0);self.assertFalse(g.take_damage(30))
    def test_effects_pause_expire_and_save_compatibility(self):
        g=self.g;self.power('transport');g.effects['invisible']=8;g.travel_menu=True
        g.update(2,V(),False);self.assertEqual(g.effects['invisible'],8)
        g.travel_menu=False;g.paused=True;g.update(2,V(),False);self.assertEqual(g.effects['invisible'],8)
        g.paused=False;g.update(.5,V(),False);self.assertEqual(g.effects['invisible'],7.5)
        g.save();h=ExpandedGame(None,True,self.path);self.assertEqual(h.effects['invisible'],7.5)
        data=json.loads(self.path.read_text());data.pop('powers')
        for s in data['progress'].values():
            for key in ('enemy_states','drops','resume','boss_started'):s.pop(key,None)
        self.path.write_text(json.dumps(data));old=ExpandedGame(None,True,self.path)
        self.assertEqual(old.stage,g.stage);self.assertEqual(old.effects['invisible'],0)
    def test_boss_fight_state_survives_portal_trip(self):
        g=self.g;g.open_stage(2);g.summon_boss();boss=next(e for e in g.enemies if e.kind=='pharaoh')
        boss.health=211;boss.phase=2;pos=boss.pos.copy();g.player.health=70;g.mana=54
        self.assertTrue(g.travel_to(1));self.assertTrue(g.travel_to(2))
        boss=next(e for e in g.enemies if e.kind=='pharaoh')
        self.assertEqual(boss.health,211);self.assertEqual(boss.phase,2);self.assertEqual(boss.pos,pos)
        self.assertEqual(g.player.health,70);self.assertEqual(g.mana,54)
    def test_portal_menu_events_and_render(self):
        g=self.g;g.player.pos=g.entrance_gate();g.update_camera();self.unlock()
        g.open_stage(2);g.player.pos=g.entrance_gate();self.assertTrue(g.open_travel())
        g.draw();pg.event.post(pg.event.Event(pg.KEYDOWN,key=pg.K_1));g.events()
        self.assertEqual(g.stage,1);self.assertFalse(g.travel_menu)
        for kind in POWER_INFO:self.power(kind)
        g.draw();g.open_travel();g.draw()
    def test_god_mode_prevents_death_and_supplies_mana(self):
        g=self.g;g.player.health=1;g.invulnerable=0
        g.toggle_god();self.assertTrue(g.god_mode);self.assertEqual(g.player.health,100)
        self.assertFalse(g.take_damage(99999));self.assertFalse(g.dead)
        g.mana=0;g.cast('fire');self.assertEqual(g.mana,100)
        g.save();h=ExpandedGame(None,True,self.path);self.assertTrue(h.god_mode)
        g.toggle_god();g.invulnerable=0;self.assertTrue(g.take_damage(99999));self.assertTrue(g.dead)

    def test_god_level_browser_and_f6_f7_controls(self):
        g=self.g
        pg.event.post(pg.event.Event(pg.KEYDOWN,key=pg.K_F6));g.events();self.assertTrue(g.god_mode)
        pg.event.post(pg.event.Event(pg.KEYDOWN,key=pg.K_F7));g.events();self.assertTrue(g.travel_menu)
        g.travel_page=2;self.assertIn(24,g.travel_choices());g.draw()
        self.assertTrue(g.travel_to(22));self.assertEqual(g.stage,22)
        g.travel_menu=True;g.draw()

    def test_powers_expire_and_decoy_lifetime(self):
        g=self.g;g.enemies=[];g.pickups=[]
        g.effects['illusion']=.01;g.effects['invisible']=.01;g.create_decoys(.01)
        g.update(.02,V(),False)
        self.assertEqual(g.effects['illusion'],0);self.assertEqual(g.effects['invisible'],0);self.assertFalse(g.decoys)

    def test_mouse_menu_selects_level_and_toggles_god(self):
        g=self.g;g.open_controls();g.draw()
        def click_action(action,stage=None):
            rect=next(r for a,s,r,enabled in g.control_layout() if a==action and (stage is None or s==stage))
            pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=rect.center));g.events()
        self.assertTrue(g.control_menu)
        click_action('level',3);self.assertEqual(g.stage,1)  # locked in normal mode
        click_action('god');self.assertTrue(g.god_mode)
        click_action('level',3);self.assertEqual(g.stage,3);self.assertFalse(g.control_menu)
        god_rect=next(r for action,r in g.top_buttons() if action=='god')
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=god_rect.center));g.events()
        self.assertFalse(g.god_mode)
        menu_rect=next(r for action,r in g.top_buttons() if action=='menu')
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=menu_rect.center));g.events();self.assertTrue(g.control_menu)
        click_action('play');self.assertFalse(g.control_menu)

    def test_mouse_energy_balls_deal_damage_and_mouse_mode_saves(self):
        from unittest.mock import patch
        g=self.g;g.enemies=[];g.pickups=[];g.banner_time=0
        g.spawn_enemy('mouse-test','crawler',g.player.pos+V(90,0),g.rng)
        e=g.enemies[0];e.health=e.max_health=1000
        point=(g.screen.get_width()//2+180,g.screen.get_height()//2)
        with patch('pygame.mouse.get_pos',return_value=point),patch('pygame.mouse.get_pressed',return_value=(True,False,False)):
            for _ in range(16):g.update(.016,V(),None)
        self.assertLess(e.health,1000);self.assertGreater(g.mana,0)
        g.open_controls();g.menu_action('mouse');self.assertFalse(g.mouse_fire_mode);g.save()
        h=ExpandedGame(None,True,self.path);self.assertFalse(h.mouse_fire_mode)

    def test_character_portraits_mouse_selection_and_save(self):
        g=self.g;g.gold=45;g.rank=3;g.player.health=73;g.open_controls()
        for index in (1,2,0):
            g.draw()
            rect=next(r for action,value,r,enabled in g.control_layout() if action=='character' and value==index)
            pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=rect.center));g.events()
            self.assertEqual(g.character,index);self.assertTrue(g.control_menu)
            self.assertEqual(g.gold,45);self.assertEqual(g.rank,3);self.assertEqual(g.player.health,73)
        g.menu_action('character',2);g.toggle_god();g.menu_action('level',5)
        self.assertEqual(g.character,2);self.assertEqual(g.stage,5)
        g.save();h=ExpandedGame(None,True,self.path)
        self.assertEqual(h.character,2);self.assertEqual(h.stage,5)
        g.screen=pg.display.set_mode((900,650));g.open_controls();g.draw()
        controls=g.control_layout()
        for i,(_,_,rect,_) in enumerate(controls):
            self.assertTrue(g.screen.get_rect().contains(rect))
            for _,_,other,_ in controls[i+1:]:self.assertFalse(rect.colliderect(other))

    def test_recall_does_not_change_level_or_erase_enemies(self):
        g=self.g;g.player.pos=cell_pos(5,-2,12,12);g.ensure_chunks();g.mana=80
        g.cleared.add((1,1));self.assertTrue(g.recall());self.assertEqual(g.stage,1)
        self.assertIn((1,1),g.cleared);self.assertEqual(g.mana,60);self.assertTrue(g.near_gate())

if __name__=='__main__':unittest.main()
