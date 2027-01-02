import unittest

from demo import APPROVED, IMAGES, OTHER, REPOSITORY, assess


class ImageChecks(unittest.TestCase):
    def check(self, ref, images=IMAGES):
        return assess(ref, REPOSITORY, images, APPROVED)

    def test_unpublished_release_tag(self):
        self.assertEqual(self.check(REPOSITORY + ":release-42"), "REFERENCE_MISSING")

    def test_approved_tag_and_digest(self):
        for suffix in (":build-42", "@" + APPROVED):
            self.assertEqual(self.check(REPOSITORY + suffix), "APPROVED_DIGEST_FOUND")

    def test_untagged_image_can_still_match(self):
        rows = [{"imageDigest": APPROVED}]
        self.assertEqual(self.check(REPOSITORY + "@" + APPROVED, rows), "APPROVED_DIGEST_FOUND")

    def test_valid_tag_points_to_different_artifact(self):
        self.assertEqual(self.check(REPOSITORY + ":release-41"), "WRONG_ARTIFACT")

    def test_other_repository(self):
        self.assertEqual(self.check("other.example/inventory:build-42"), "CHECK_REPOSITORY")

    def test_inconsistent_export(self):
        rows = IMAGES + [{"imageDigest": OTHER, "imageTags": ["build-42"]}]
        self.assertEqual(self.check(REPOSITORY + ":build-42", rows), "RECHECK_SNAPSHOT")


if __name__ == "__main__":
    unittest.main()
