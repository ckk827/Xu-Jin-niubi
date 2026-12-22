import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT.parent), str(ROOT), *sys.path]):
    from frog_room import FrogRoom
    from Milk_Frog_Qt.soy_art import SoyMilkArtwork
    from Milk_Frog_Qt.mouse_art import MilkMouseArtwork
    from Milk_Frog_Qt.capy_art import MilkCapyArtwork
    from Milk_Frog_Qt.dog_art import MilkDogArtwork
    from Milk_Frog_Qt.egg_art import MilkEggArtwork


class BakeryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.soy = SoyMilkArtwork()
        cls.mouse = MilkMouseArtwork()
        cls.capy = MilkCapyArtwork()
        cls.dog = MilkDogArtwork()
        cls.egg = MilkEggArtwork()

    def setUp(self):
        self.pet = Mock(sound=True, quiet=False)
        self.pet.companion.chat = None
        # A strict renderer exposes none of the frog-only sprite attributes.
        self.pet.art = Mock(spec_set=["render"])
        self.pet.art.render.side_effect = self.egg.render
        self.room = r = FrogRoom(self.pet)
        self.addCleanup(r.close)
        r.setAttribute(Qt.WA_DontShowOnScreen)
        r.resize(600, 600)
        r.show()
        r.timer.stop()
        r.set_character("milk_egg")

    def test_switch(self):
        r = self.room
        rooms = (
            ("milk_egg", "egg-room.png", r.egg_items),
            ("milk_frog", "pond-room.png", r.pond_items),
            ("milk_capy", "capy-room.png", r.capy_items),
            ("milk_dog", "dog-room.png", r.dog_items),
            ("milk_mouse", "mouse-room.png", r.mouse_items),
            ("soy_milk", "soy-room.png", r.soy_items),
        )
        for key, filename, active in rooms + rooms:
            hidden = [item for other, _, group in rooms if other != key for item in group]
            r.set_character(key)
            expected = QPixmap(str(ROOT / "static/milk" / filename))
            self.assertFalse(expected.isNull())
            self.assertEqual(r.scene.toImage(), expected.toImage())
            for item in active + r.shared_items:
                self.assertTrue(item.isVisible() and item.isEnabled())
            for item in hidden:
                self.assertTrue(item.isHidden())
                self.assertFalse(item.isEnabled())
            if key != "soy_milk":
                r.visit_soy_stage()
                self.assertIsNone(r.phase)
            if key == "milk_mouse":
                self.assertIn("奶鼠的墙洞小窝", r.accessibleName())
                for item, (x, y) in zip(active + r.shared_items,
                        [(302,575),(685,515),(195,920),(1005,370),(540,184),(704,190)]):
                    point = QPoint(round(x*600/1254), round(y*600/1254))
                    self.assertTrue(item.hitButton(point-item.pos()))
                self.assertFalse(r.mouse_bed.hitButton(QPoint(90,355)-r.mouse_bed.pos()))
                r.visit_mouse_wheel()
                r.advance()
            else:
                r.visit_mouse_door()
                self.assertIsNone(r.phase)
            if key == "milk_capy":
                self.assertIn("奶豚的蔚蓝贝壳屋", r.accessibleName())
                for item, (x, y) in zip(active + r.shared_items,
                        [(325,695),(596,540),(135,773),(1080,275),(517,219),(676,226)]):
                    point = QPoint(round(x*600/1254), round(y*600/1254))
                    self.assertTrue(item.hitButton(point-item.pos()))
                self.assertFalse(r.capy_shell.hitButton(QPoint(65,370)-r.capy_shell.pos()))
                r.visit_capy_window()
                r.advance()
            if key == "milk_dog":
                self.assertIn("奶狗的阳光木屋", r.accessibleName())
                for item, (x, y) in zip(active + r.shared_items,
                        [(310,530),(550,700),(112,757),(1020,654),(483,192),(644,198)]):
                    point = QPoint(round(x*600/1254), round(y*600/1254))
                    self.assertTrue(item.hitButton(point-item.pos()))
                self.assertFalse(r.dog_house.hitButton(QPoint(70,360)-r.dog_house.pos()))
                self.assertTrue(r.dog_bowl.hitButton(QPoint(330,300)-r.dog_bowl.pos()))
                self.assertTrue(r.dog_door.hitButton(QPoint(501,145)-r.dog_door.pos()))
                r.visit_dog_door()
                r.advance()
            if key == "milk_egg":
                for item, (x,y) in zip(active + r.shared_items,
                        [(265,650),(639,527),(104,751),(1045,295),(475,174),(630,180)]):
                    self.assertTrue(item.hitButton(QPoint(round(x*600/1254), round(y*600/1254))-item.pos()))
                r.visit_egg_nest()
                r.advance()

    def test_visits(self):
        r = self.room
        for item, phases in (
            (r.egg_nest, ["egg_nest","egg_roll","egg_sleep","egg_wake"]),
            (r.egg_oven, ["egg_oven","egg_wait","egg_baked"]),
            (r.egg_roly, ["egg_roly","egg_wobble"]),
            (r.egg_chime, ["egg_chime","egg_hop","egg_bask"]),
        ):
            item.click()
            for phase in phases + ["return"]:
                self.assertEqual(r.phase, phase)
                self.assertTrue(all(i.isHidden() and not i.isEnabled() for i in r.egg_items))
                for fraction in (0, .35, .85):
                    with patch("frog_room.clock", return_value=r.start+int(r.duration*fraction)):
                        self.pet.art.render.reset_mock()
                        r.grab()
                        self.pet.art.render.assert_called_once()
                        if phase == "egg_wobble":
                            self.assertEqual(self.pet.art.render.call_args.args[1], "wobble_hatch")
                with patch("frog_room.clock", return_value=r.start+r.duration):
                    r.step()
            self.assertIsNone(r.phase)
        for sound in ("egg_ding", "egg_chime", "wobble_hatch"):
            self.pet.play_effect.assert_any_call(sound)

    def test_wake(self):
        r = self.room
        for point in (QPoint(126, 290), QPoint(353, 490)):
            r.visit_egg_nest()
            r.advance()
            r.advance()
            QTest.mouseClick(r, Qt.LeftButton, pos=point)
            self.assertEqual(r.phase, "egg_wake")
            r.advance()
            self.assertEqual(r.target, 300 if point.y() < 400 else 353)
            r.advance()

    def test_hidden_desktop_audio_and_quiet(self):
        self.pet.isVisible.return_value = False
        clip = Mock()
        self.pet.clips = {"egg_chime": clip}
        self.pet.stale_effects = set()
        for quiet, sound in [(True, True), (False, False), (False, True)]:
            self.pet.quiet, self.pet.sound = quiet, sound
            self.room.visit_egg_chime()
            self.room.advance()
            self.room.advance()
            self.room.react("idle")
        clip.play.assert_called_once()
        self.room.hide()
        clip.stop.assert_called_once()

    def test_switch_stops_room_clip_only(self):
        clip, other = Mock(), Mock()
        self.pet.clips = {"egg_chime": clip, "other": other}
        self.pet.isVisible.return_value = True
        self.room.play_room_effect("egg_chime")
        self.room.set_character("milk_frog")
        clip.stop.assert_called_once()
        other.stop.assert_not_called()

    def test_autonomous_visits(self):
        r = self.room
        for i, expected in enumerate(("egg_nest", "egg_oven", "egg_roly", "egg_chime")):
            with patch("frog_room.random.choice", side_effect=lambda choices: choices[i]):
                r.idle_activity(r.next_visit, None)
            self.assertEqual(r.phase, expected)
            self.assertTrue(r.autonomous)
            r.react("idle")

    def test_other_characters_use_render_for_pond_furniture(self):
        r = self.room
        r.set_character("soy_milk")
        for visit in (r.visit_bed, r.visit_computer, r.visit_balcony):
            visit()
            while r.phase:
                with patch("frog_room.clock", return_value=r.start+r.duration//2):
                    self.pet.art.render.reset_mock()
                    r.grab()
                    self.pet.art.render.assert_called_once()
                r.advance()

    def use_dog(self):
        self.pet.art.render.side_effect = self.dog.render
        self.room.set_character("milk_dog")
        return self.room

    def test_dog_visits(self):
        r = self.use_dog()
        for item, target, phases in (
            (r.dog_house, (190,405), ("dog_house","dog_settle","dog_sleep","dog_wake")),
            (r.dog_bowl, (275,392), ("dog_bowl","dog_eat","dog_happy")),
            (r.dog_toy, (145,412), ("dog_toy","dog_play")),
            (r.dog_door, (442,385), ("dog_door","dog_watch")),
        ):
            item.click()
            self.assertEqual((r.target, r.to_y), target)
            for phase in (*phases, "return"):
                self.assertEqual(r.phase, phase)
                self.assertTrue(all(i.isHidden() and not i.isEnabled() for i in r.dog_items))
                for fraction in (0, .35, .85):
                    with patch("frog_room.clock", return_value=r.start+int(r.duration*fraction)):
                        r.step()
                        self.pet.art.render.reset_mock()
                        r.grab()
                        self.pet.art.render.assert_called_once()
                        action = self.pet.art.render.call_args.args[1]
                        if phase == "dog_sleep":
                            self.assertEqual(action, "doze")
                        if phase in ("dog_play", "dog_happy"):
                            self.assertEqual(action, "wag_hop")
                with patch("frog_room.clock", return_value=r.start+r.duration):
                    r.step()
            self.assertIsNone(r.phase)
            self.assertTrue(all(i.isVisible() and i.isEnabled() for i in r.dog_items))
        for sound in ("dog_crunch", "dog_bounce", "dog_yard"):
            self.pet.play_effect.assert_any_call(sound)

    def test_dog_wake_and_idle(self):
        r = self.use_dog()
        for point, target in ((QPoint(146,260),300), (QPoint(355,490),355)):
            r.visit_dog_house()
            r.advance()
            r.advance()
            QTest.mouseClick(r, Qt.LeftButton, pos=point)
            self.assertEqual(r.phase, "dog_wake")
            r.advance()
            self.assertEqual(r.target, target)
            r.advance()
        for i, expected in enumerate(("dog_house", "dog_bowl", "dog_toy", "dog_door")):
            with patch("frog_room.random.choice", side_effect=lambda choices: choices[i]):
                r.idle_activity(r.next_visit, None)
            self.assertEqual(r.phase, expected)
            self.assertTrue(r.autonomous)
            r.react("idle")

    def test_dog_audio_and_foreign_visits(self):
        r = self.use_dog()
        for visit in (r.visit_computer, r.visit_bed, r.visit_balcony, r.visit_egg_chime):
            visit()
            self.assertIsNone(r.phase)
        self.pet.isVisible.return_value = False
        self.pet.stale_effects = set()
        for item, sound in zip(r.dog_items[1:], ("dog_crunch", "dog_bounce", "dog_yard")):
            clip = Mock()
            self.pet.clips = {sound: clip}
            for quiet, enabled in ((True, True), (False, False), (False, True)):
                self.pet.quiet, self.pet.sound = quiet, enabled
                item.click()
                r.advance()
                r.react("idle")
            clip.play.assert_called_once()


    def use_capy(self):
        self.pet.art.render.side_effect = self.capy.render
        self.room.set_character("milk_capy")
        return self.room

    def test_capy_visits(self):
        r = self.use_capy()
        for item, target, phases in (
            (r.capy_shell, (195,410), ("capy_shell","capy_settle","capy_sleep","capy_wake")),
            (r.capy_jelly, (368,396), ("capy_jelly","capy_bubbles")),
            (r.capy_ball, (145,415), ("capy_ball","capy_splash")),
            (r.capy_window, (442,392), ("capy_window","capy_reef")),
        ):
            item.click()
            self.assertEqual((r.target, r.to_y), target)
            for phase in (*phases, "return"):
                self.assertEqual(r.phase, phase)
                self.assertTrue(all(i.isHidden() and not i.isEnabled() for i in r.capy_items))
                with patch("frog_room.clock", return_value=r.start+r.duration//2):
                    r.step()
                    self.pet.art.render.reset_mock()
                    r.grab()
                    self.pet.art.render.assert_called_once()
                    args = self.pet.art.render.call_args.args
                    if phase == "capy_sleep":
                        self.assertEqual(args[1], "doze")
                        self.assertEqual(r.pose[7], 0)
                    if phase == "capy_splash":
                        self.assertEqual(args[1], "splash_wave")
                    if phase in ("capy_bubbles", "capy_reef"):
                        self.assertEqual(args[6], -1 if phase == "capy_bubbles" else 1)
                with patch("frog_room.clock", return_value=r.start+r.duration):
                    r.step()
            self.assertIsNone(r.phase)
            self.assertTrue(all(i.isVisible() and i.isEnabled() for i in r.capy_items))
        for sound in ("capy_bubbles", "capy_splash", "capy_reef"):
            self.pet.play_effect.assert_any_call(sound)

    def test_capy_wake_and_idle(self):
        r = self.use_capy()
        for point, target in ((QPoint(150,240),300), (QPoint(355,490),355)):
            r.visit_capy_shell()
            r.advance()
            r.advance()
            QTest.mouseClick(r, Qt.LeftButton, pos=point)
            self.assertEqual(r.phase, "capy_wake")
            r.advance()
            self.assertEqual(r.target, target)
            r.advance()
        for i, phase in enumerate(("capy_shell", "capy_jelly", "capy_ball", "capy_window")):
            with patch("frog_room.random.choice", side_effect=lambda choices: choices[i]):
                r.idle_activity(r.next_visit, None)
            self.assertEqual(r.phase, phase)
            self.assertTrue(r.autonomous)
            r.react("idle")

    def test_capy_audio_and_foreign_visits(self):
        r = self.use_capy()
        for visit in (r.visit_computer, r.visit_bed, r.visit_balcony, r.start_game,
                      r.visit_egg_nest, r.visit_egg_oven, r.visit_egg_roly, r.visit_egg_chime,
                      r.visit_dog_house, r.visit_dog_bowl, r.visit_dog_toy, r.visit_dog_door):
            visit()
            self.assertIsNone(r.phase)
        self.pet.isVisible.return_value = False
        self.pet.stale_effects = set()
        for item, sound in zip(r.capy_items[1:], ("capy_bubbles", "capy_splash", "capy_reef")):
            clip = Mock()
            self.pet.clips = {sound: clip}
            for quiet, enabled in ((True, True), (False, False), (False, True)):
                self.pet.quiet, self.pet.sound = quiet, enabled
                item.click()
                r.advance()
                r.react("idle")
                self.assertEqual(clip.play.call_count, int(enabled and not quiet))

    def use_mouse(self):
        self.pet.art.render.side_effect = self.mouse.render
        self.room.set_character("milk_mouse")
        return self.room

    def test_mouse_visits(self):
        r = self.use_mouse()
        for item, target, phases in (
            (r.mouse_bed, (195,395), ("mouse_bed","mouse_settle","mouse_sleep","mouse_wake")),
            (r.mouse_cheese, (368,396), ("mouse_cheese","mouse_nibble")),
            (r.mouse_wheel, (174,465), ("mouse_wheel","mouse_mount","mouse_run","mouse_dismount")),
            (r.mouse_door, (455,392), ("mouse_door","mouse_peek","mouse_scout")),
        ):
            item.click()
            self.assertEqual((r.target, r.to_y), target)
            for phase in (*phases, "return"):
                self.assertEqual(r.phase, phase)
                self.assertTrue(all(i.isHidden() and not i.isEnabled() for i in r.items))
                with patch("frog_room.clock", return_value=r.start+r.duration//2):
                    r.step()
                    self.pet.art.render.reset_mock()
                    r.grab()
                    self.pet.art.render.assert_called_once()
                    args = self.pet.art.render.call_args.args
                    if phase == "mouse_sleep":
                        self.assertEqual((args[1], r.pose[5]), ("doze", 0))
                    if phase == "mouse_nibble":
                        self.assertEqual((args[1], args[6]), ("nibble_cheese", -1))
                        self.assertLess(r.pose[6], 0)
                    if phase == "mouse_run":
                        self.assertEqual(args[1], "walk")
                    if phase in ("mouse_peek", "mouse_scout"):
                        self.assertEqual(args[1], "glance" if phase == "mouse_peek" else "tilt")
                with patch("frog_room.clock", return_value=r.start+r.duration):
                    r.step()
            self.assertIsNone(r.phase)
            self.assertTrue(all(i.isVisible() and i.isEnabled() for i in r.items))
        for sound in ("mouse_nibble", "mouse_wheel", "mouse_peek"):
            self.pet.play_effect.assert_any_call(sound)

    def test_mouse_wake_and_idle(self):
        r = self.use_mouse()
        for point, target in ((QPoint(145,265),300), (QPoint(355,490),355)):
            r.visit_mouse_bed()
            r.advance()
            r.advance()
            QTest.mouseClick(r, Qt.LeftButton, pos=point)
            self.assertEqual(r.phase, "mouse_wake")
            r.advance()
            self.assertEqual(r.target, target)
            r.advance()
        for i, phase in enumerate(("mouse_bed", "mouse_cheese", "mouse_wheel", "mouse_door")):
            with patch("frog_room.random.choice", side_effect=lambda choices: choices[i]):
                r.idle_activity(r.next_visit, None)
            self.assertEqual(r.phase, phase)
            self.assertTrue(r.autonomous)
            r.react("idle")

    def test_mouse_audio_and_foreign_visits(self):
        r = self.use_mouse()
        for name in dir(r):
            if name.startswith("visit_") and not name.startswith("visit_mouse_") and name != "visit_weights":
                getattr(r, name)()
                self.assertIsNone(r.phase, name)
        r.start_game()
        self.assertIsNone(r.phase)
        self.pet.isVisible.return_value = False
        self.pet.stale_effects = set()
        for item, sound in zip(r.mouse_items, (None, "mouse_nibble", "mouse_wheel", "mouse_peek")):
            clip = Mock()
            self.pet.clips = {sound: clip}
            for quiet, enabled in ((True, True), (False, False), (False, True)):
                self.pet.quiet, self.pet.sound = quiet, enabled
                item.click()
                while r.phase:
                    r.advance()
                self.assertEqual(clip.play.call_count, int(bool(sound) and enabled and not quiet))

    def use_soy(self):
        self.pet.art.render.side_effect = self.soy.render
        self.room.set_character("soy_milk")
        return self.room

    def test_soy_layout_and_foreign_visits(self):
        r = self.use_soy()
        self.assertIn("豆奶的黑胶酒廊", r.accessibleName())
        for item, (x, y) in zip(r.items, ((265, 705), (625, 455), (125, 920),
                                        (1050, 190), (541, 209), (704, 215))):
            point = QPoint(round(x*600/1254), round(y*600/1254))
            self.assertTrue(item.hitButton(point-item.pos()))
        for mic in (QPoint(92, 340), QPoint(92, 413)):
            self.assertTrue(r.soy_stage.hitButton(mic-r.soy_stage.pos()))
            self.assertFalse(r.soy_sofa.hitButton(mic-r.soy_sofa.pos()))
        for name in dir(r):
            if name.startswith("visit_") and not name.startswith("visit_soy_") and name != "visit_weights":
                getattr(r, name)()
                self.assertIsNone(r.phase, name)
        r.start_game()
        self.assertIsNone(r.phase)

    def test_soy_visits(self):
        r = self.use_soy()
        for item, target, phases in (
            (r.soy_sofa, (175, 405), ("soy_sofa", "soy_settle", "soy_sleep", "soy_wake")),
            (r.soy_vinyl, (385, 396), ("soy_vinyl", "soy_jazz")),
            (r.soy_stage, (60, 440), ("soy_stage", "soy_declare")),
            (r.soy_window, (448, 395), ("soy_window", "soy_skyline")),
        ):
            item.click()
            self.assertEqual((r.target, r.to_y), target)
            for phase in phases + ("return",):
                self.assertEqual(r.phase, phase)
                self.assertTrue(all(i.isHidden() and not i.isEnabled() for i in r.items))
                self.pet.art.render.reset_mock()
                with patch("frog_room.clock", return_value=r.start+r.duration//2), \
                        patch.object(r, "draw_soy_speech", wraps=r.draw_soy_speech) as speech:
                    r.grab()
                self.pet.art.render.assert_called_once()
                args = self.pet.art.render.call_args.args
                self.assertEqual(speech.called, phase == "soy_declare")
                if phase == "soy_sleep":
                    self.assertEqual(args[1], "doze")
                    self.assertEqual(r.pose[11:13], (0, 0))
                if phase == "soy_declare":
                    self.assertEqual(args[1], "boss_spin")
                if phase in ("soy_jazz", "soy_skyline"):
                    self.assertEqual(args[6], -1 if phase == "soy_jazz" else 1)
                r.advance()
            self.assertIsNone(r.phase)
            self.assertEqual((r.x, r.y), (300, 470))
        for name in ("soy_jazz", "boss_spin", "soy_skyline"):
            self.pet.play_effect.assert_any_call(name)

    def test_soy_audio(self):
        r = self.use_soy()
        self.pet.isVisible.return_value = False
        self.pet.stale_effects = set()
        for item, sound in zip(r.soy_items, (None, "soy_jazz", "boss_spin", "soy_skyline")):
            if sound:
                self.assertTrue((ROOT.parent / "Milk_Frog_Family/sounds" / (sound+".wav")).is_file())
            for quiet, enabled in ((True, True), (False, False), (False, True)):
                self.pet.quiet, self.pet.sound = quiet, enabled
                clip = Mock()
                self.pet.clips = {sound: clip}
                item.click()
                while r.phase:
                    r.advance()
                self.assertEqual(clip.play.call_count, int(bool(sound) and enabled and not quiet))

    def test_soy_wake_and_idle(self):
        r = self.use_soy()
        for point, target in ((QPoint(160, 298), 300), (QPoint(350, 450), 350)):
            r.visit_soy_sofa()
            r.advance()
            r.advance()
            QTest.mouseClick(r, Qt.LeftButton, pos=point)
            self.assertEqual(r.phase, "soy_wake")
            r.advance()
            self.assertEqual(r.target, target)
            r.advance()
        for i, phase in enumerate(("soy_sofa", "soy_vinyl", "soy_stage", "soy_window")):
            with patch("frog_room.random.choice", side_effect=lambda choices: choices[i]):
                r.idle_activity(r.next_visit, None)
            self.assertEqual(r.phase, phase)
            self.assertTrue(r.autonomous)
            r.react("idle")
