import unittest
from server import validate, safe_audio_url
class Validation(unittest.TestCase):
    def test_custom(self):
        p=validate(dict(prompt='jazz',lyrics='original lyrics',duration=30,bpm=120))
        self.assertEqual(p['lyrics'],'original lyrics'); self.assertEqual(p['audio_duration'],30)
    def test_idea(self): self.assertTrue(validate(dict(prompt='jazz',mode='idea'))['sample_mode'])
    def test_instrumental(self): self.assertEqual(validate(dict(prompt='jazz',mode='instrumental'))['lyrics'],'[Instrumental]')
    def test_invalid(self):
        for d in [dict(prompt=''),dict(prompt='jazz'),dict(prompt='jazz',mode='idea',duration=999),dict(prompt='jazz',mode='bogus')]:
            with self.assertRaises(ValueError): validate(d)
    def test_audio(self):
        self.assertEqual(safe_audio_url('/v1/audio?path=%2Ftmp%2Fa.mp3'),'/v1/audio?path=%2Ftmp%2Fa.mp3')
        for p in ['https://bad.example/v1/audio?path=x','//bad.example/v1/audio?path=x','/other?path=x','/v1/audio']:
            with self.assertRaises(ValueError): safe_audio_url(p)
if __name__=='__main__': unittest.main()
