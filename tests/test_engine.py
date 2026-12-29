"""Deterministic retrieval invariants, no download or network."""
import unittest

import numpy as np

from engine import Source, normalize, overlap, ranked, assemble

class RankingTests(unittest.TestCase):
    def setUp(self):
        self.src=Source('one',8.,np.arange(8),np.array([[1.,0.]]*4+[[0.,1.]]*4))
        self.a=np.array([1.,0.])
        self.b=np.array([0.,1.])

    def test_swapping_instructions_reverses_scenes(self):
        picks=assemble([self.src],[self.b,self.a],[3,3])
        self.assertGreaterEqual(picks[0][0]['start'],4.)
        self.assertLessEqual(picks[1][0]['start']+3,4.)

    def test_avoids_already_used_region(self):
        occupied={'id':'one','start':0,'length':1}
        out=assemble([self.src],[self.a],[1],[occupied])[0][0]
        self.assertEqual(overlap(out,occupied),0)
        self.assertLess(out['start'],4)

    def test_bounds_and_short_sources(self):
        for length in (.5,1.25,3,8,35):
            for cut in ranked([self.src],self.a,length):
                self.assertGreaterEqual(cut['start'],0)
                self.assertLessEqual(cut['start']+cut['length'],self.src.duration)
                self.assertAlmostEqual(cut['start']*24,round(cut['start']*24))
                self.assertLess(cut['frame'],len(self.src.times))

    def test_duplicate_prompts_prefer_different_videos(self):
        second=Source('two',self.src.duration,self.src.times,self.src.vectors)
        picks=assemble([self.src,second],[self.a,self.a],[8,8])
        self.assertNotEqual(picks[0][0]['id'],picks[1][0]['id'])

    def test_last_frame_stays_inside_fractional_duration(self):
        src = Source('short', 2.03, np.array([0., 1., 2.]), np.array([self.a, self.a, self.b]))
        cut = ranked([src], self.b, 1.)[0]
        self.assertLessEqual(cut['start'] + cut['length'], src.duration)
        self.assertAlmostEqual(cut['start'], 1.)

    def test_normalization(self):
        np.testing.assert_allclose(normalize(np.array([[3.,4.],[0.,0.]])),[[.6,.8],[0,0]])
