from pathlib import Path

from media_studio.services.storage import (
    storage_root,
)

from media_studio.services.textbook_illustrations import (
    produce_textbook_illustrations,
)

from media_studio.engines.educational_pdf import (
    render_educational_pdf,
)


def render_illustrated_textbook(
    textbook,
    owner,
    output,
    profile="standard",
    paper="A4",
    regenerate=False,
    illustrated_cover=True,
    progress=None,
):

    output = Path(output)

    if output.exists():
        raise FileExistsError(output)

    result = produce_textbook_illustrations(
        textbook=textbook,
        owner=owner,
        profile=profile,
        regenerate=regenerate,
        progress=progress,
    )

    curriculum = result.get("curriculum", {})

    professional = (
        curriculum.get("programme")
        == "professional"
    )

    logo_name = (
        "academy-crest.png"
        if professional
        else "academy-logo.png"
    )

    logo = (
        storage_root()
        / "branding"
        / logo_name
    )

    context = " · ".join(
        str(curriculum[key])
        for key in [
            "form",
            "term",
            "course",
            "subject",
            "module",
        ]
        if curriculum.get(key)
    )

    cover_image = None

    if illustrated_cover:

        cover_image = next(
            (
                section["image"]
                for section in result["content"]["sections"]
                if section.get("image")
            ),
            None,
        )

    pdf = render_educational_pdf(
        output=output,
        title=result["title"],
        logo=logo,
        content=result["content"],
        context=context,
        paper=paper,
        cover_image=cover_image,
    )

    return {
        "textbook": result,
        "pdf": pdf,
        "branding_asset": logo_name,
        "requires_academic_review": True,
    }
