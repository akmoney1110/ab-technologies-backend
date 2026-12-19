import hashlib
import json
import fcntl

from pathlib import Path
from copy import deepcopy

from PIL import Image

from media_studio.services.storage import (
    storage_root,
)

from media_studio.services.educational_visuals import (
    generate_visual,
    image_model,
)

from media_studio.services.educational_textbooks import (
    validate_textbook,
)


ILLUSTRATION_PROFILES = {
    "none": 0,
    "essential": 3,
    "standard": 6,
    "comprehensive": 12,
    "full": 20,
}


def illustration_fingerprint(
    title,
    section,
    curriculum,
):

    payload = {
        "version": 1,
        "model": image_model(),
        "lesson_title": title,
        "section_title": section["title"],
        "visual_direction": section["visual_direction"],
        "curriculum": curriculum,
        "visual_standard": (
            "Realistic technical educational illustration"
        ),
    }

    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def verify_image(path):

    path = Path(path)

    if not path.is_file():
        return False

    try:

        with Image.open(path) as image:

            if image.format != "PNG":
                return False

            if image.width < 400 or image.height < 300:
                return False

            if image.width * image.height > 16000000:
                return False

            image.verify()

        return True

    except Exception:

        return False


def select_sections(sections, profile):

    if profile not in ILLUSTRATION_PROFILES:
        raise ValueError(
            "Unsupported illustration profile."
        )

    maximum = ILLUSTRATION_PROFILES[profile]

    candidates = [
        index
        for index, section in enumerate(sections)
        if section.get("visual_direction", "").strip()
    ]

    if maximum == 0:
        return []

    if len(candidates) <= maximum:
        return candidates

    if maximum == 1:
        return candidates[:1]

    # Distribute illustrations throughout the textbook.

    return [
        candidates[
            round(
                index * (len(candidates) - 1)
                / (maximum - 1)
            )
        ]
        for index in range(maximum)
    ]


def produce_textbook_illustrations(
    textbook,
    owner,
    profile="standard",
    regenerate=False,
    progress=None,
):

    if not owner.is_active or not (
        owner.is_staff or owner.is_superuser
    ):
        raise ValueError(
            "Administrator authorization required."
        )

    if not isinstance(textbook, dict):
        raise ValueError("Invalid textbook.")

    title = str(
        textbook.get("title", "")
    ).strip()

    if not 1 <= len(title) <= 255:
        raise ValueError("Invalid textbook title.")

    curriculum = textbook.get("curriculum", {})

    if not isinstance(curriculum, dict):
        raise ValueError("Invalid curriculum context.")

    content = validate_textbook(
        textbook["content"]
    )

    sections = content["sections"]

    selected = select_sections(
        sections,
        profile,
    )

    # Private, owner-specific illustration cache.

    folder = (
        storage_root()
        / "textbook_illustrations"
        / str(owner.pk)
    )

    folder.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    folder.chmod(0o700)

    generated = 0
    reused = 0
    illustrations = []

    for position, index in enumerate(
        selected,
        start=1,
    ):

        section = sections[index]

        fingerprint = illustration_fingerprint(
            title,
            section,
            curriculum,
        )

        destination = folder / (
            fingerprint + ".png"
        )

        lock_path = folder / (
            fingerprint + ".lock"
        )

        if progress:

            progress(
                position,
                len(selected),
                section["title"],
            )

        with lock_path.open("a") as lock:

            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX,
            )

            if (
                not regenerate
                and verify_image(destination)
            ):

                reused += 1

                source = "reused"

            else:

                temporary = folder / (
                    fingerprint + ".pending.png"
                )

                temporary.unlink(
                    missing_ok=True
                )

                try:

                    generate_visual(
                        output=temporary,
                        lesson_title=title,
                        scene_title=section["title"],
                        visual_direction=(
                            section["visual_direction"]
                            + "\nCreate a technically accurate "
                            "educational textbook illustration. "
                            "Use clear composition, realistic "
                            "objects, appropriate scale, and "
                            "a clean background. "
                            "Avoid decorative distractions, "
                            "human presenters and invented labels."
                        ),
                        curriculum=curriculum,
                    )

                    if not verify_image(temporary):
                        raise ValueError(
                            "Generated illustration is invalid."
                        )

                    temporary.chmod(0o600)

                    temporary.replace(destination)

                    generated += 1

                    source = "generated"

                finally:

                    temporary.unlink(
                        missing_ok=True
                    )

        section["image"] = str(destination)

        illustrations.append({
            "section_index": index,
            "section_title": section["title"],
            "fingerprint": fingerprint,
            "source": source,
            "file_size": destination.stat().st_size,
        })

    result = deepcopy(textbook)

    result["content"] = content

    result["illustrations"] = illustrations

    result["illustration_statistics"] = {
        "profile": profile,
        "requested": len(selected),
        "generated": generated,
        "reused": reused,
        "total": len(illustrations),
    }

    result["requires_academic_review"] = True

    return result
