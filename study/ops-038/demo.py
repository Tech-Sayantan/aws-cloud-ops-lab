"""Compare one image reference with a fictional single-platform ECR snapshot."""

REPOSITORY = "registry.example/inventory"
APPROVED = "sha256:" + "a" * 64
OTHER = "sha256:" + "b" * 64
IMAGES = [
    {"imageTags": ["build-42"], "imageDigest": APPROVED},
    {"imageTags": ["release-41"], "imageDigest": OTHER},
]


def assess(reference, repository, images, approved):
    """Accept one complete tag or digest reference. Never select a nearby tag."""
    if "@" in reference:
        name, digest = reference.rsplit("@", 1)
        tag = None
    else:
        name, _, tag = reference.rpartition(":")
        digest = None
    if name != repository:
        return "CHECK_REPOSITORY"

    # ECR can retain an untagged image. It can still match by digest.
    matches = set()
    for image in images:
        if tag is not None and tag in image.get("imageTags", []):
            matches.add(image["imageDigest"])
        elif digest is not None and digest == image["imageDigest"]:
            matches.add(digest)
    if not matches:
        return "REFERENCE_MISSING"
    if len(matches) > 1:
        return "RECHECK_SNAPSHOT"
    if approved not in matches:
        return "WRONG_ARTIFACT"
    return "APPROVED_DIGEST_FOUND"


if __name__ == "__main__":
    for suffix in (":release-42", ":release-41", ":build-42", "@" + APPROVED):
        result = assess(REPOSITORY + suffix, REPOSITORY, IMAGES, APPROVED)
        print(f"{suffix[:14]:14} -> {result}")
