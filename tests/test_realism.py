import unittest

from indomitus import config, story, story_review


class RealismTests(unittest.TestCase):
    def test_veo_tiers_priced(self):
        self.assertEqual(config.VEO_TIERS["fast"][1], 0.10)
        self.assertEqual(config.VEO_TIERS["premium"][1], 0.40)
        self.assertIn(config.VEO_TIER, config.VEO_TIERS)

    def test_realism_guide_is_fictional_only(self):
        guide = story.REALISM_GUIDE.casefold()
        self.assertIn("original fictional", guide)
        self.assertIn("never depict", guide)
        self.assertNotIn("preserve the exact person", guide)

    def test_photo_profile_rejects_cartoon_look(self):
        self.assertIn("not cartoon", story.PHOTO_LOOK)
        self.assertIn("realistic physics", story.PHOTO_MOTION)
        self.assertIn("NOT cinematic", story.PHOTO_LOOK)

    def test_reviewer_checks_uncanny_only_for_photoreal(self):
        self.assertIn("uncanny_or_cartoonish", story_review.FRAME_DEFECTS)
        self.assertIn("uncanny_or_cartoonish", story_review.MOTION_DEFECTS)
        photo = story_review._prompt("photoreal street scene", story_review.MOTION_DEFECTS)
        cartoon = story_review._prompt("3D cartoon chase", story_review.MOTION_DEFECTS)
        self.assertIn("plastic", photo)
        self.assertNotIn("plastic", cartoon)


if __name__ == "__main__":
    unittest.main()
