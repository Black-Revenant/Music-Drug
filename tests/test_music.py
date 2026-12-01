import unittest
from music import Track, match, norm
class Matching(unittest.TestCase):
    def test_exact(self):
        t=Track('Song','Artist',video_id='abc'); r=Track('Song','Artist',video_id='abc')
        self.assertIs(match(t,[r]),r)
    def test_wrong_artist(self):
        self.assertIsNone(match(Track('Song','Artist'),[Track('Song','Other')]))
    def test_duration(self):
        self.assertIsNone(match(Track('Song','Artist',duration=100),[Track('Song','Artist',duration=150)]))
    def test_unicode(self): self.assertEqual(norm('HUKUM!'), 'hukum')
