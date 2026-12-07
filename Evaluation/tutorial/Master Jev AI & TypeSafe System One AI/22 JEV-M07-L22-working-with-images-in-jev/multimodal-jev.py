from pathlib import Path

from typesafe_sdk import (
    Choice,
    Image,
    Noul,
    Score,
    TypeSafeClient,
)


vehicle_photo = Image(
    Path("images/car-no-damage-ready.jpg")
)


state = {
    "photo": vehicle_photo,
    "context": {
        "application": "Lanco",
        "source": "user_uploaded_photo",
        "inspection_scope": "visible exterior body damage",
        "instruction": (
            "Evaluate only what can be observed "
            "in the supplied photograph."
        ),
    },
}

scratch_reference = Image(
    Path("images/scratch-reference-ready.jpg")
)

questions = {
    "visible_damage": Noul(
        instructions=(
            "Is there visible exterior body damage in `photo`, "
            "such as scratches, dents, cracks, or broken parts? "
            "Judge only the visible evidence."
        )
    ),
    "damage_category": Choice(
        instructions=(
            "Which category best describes the dominant "
            "visible exterior issue in `photo`?"
        ),
        criteria={
            "scratch_or_scuff": {
                "description": (
                    "Visible scratches, abrasion marks, or scuffs "
                    "on the exterior surface or finish."
                ),
                "example_photo": scratch_reference,
            },
            "dent_or_deformation": (
                "Visible changes to the shape of a body panel, "
                "including dents or deformation."
            ),
            "crack_or_broken_part": (
                "A visibly cracked, fractured, separated, "
                "or broken exterior component."
            ),
            "no_clear_damage": (
                "No clearly identifiable exterior damage "
                "is visible in the photograph."
            ),
        },
    ),
    "apparent_damage_level": Score(
        instructions=(
            "How extensive is the visible exterior damage "
            "in `photo`? Assess appearance only, not safety, "
            "repair cost, or hidden mechanical damage."
        ),
        criteria=[
            (
                "No visible exterior damage "
                "in the photographed region."
            ),
            (
                "Minor visible surface marks, scuffs, "
                "or small localized scratches."
            ),
            (
                "Clearly noticeable localized damage, "
                "such as a dent, deeper scratch, "
                "or partially damaged exterior component."
            ),
            (
                "Extensive visible body damage, major "
                "deformation, or a substantially broken "
                "exterior component."
            ),
        ],
    ),
}

with TypeSafeClient() as client:
    response = client.system_one(
        model="jev-latest",
        state=state,
        questions=questions,
        extra_headers={
            "TypeSafe-Danger-Zone-Images": "true"
        },
    )

damage = response.nouls["visible_damage"]
category = response.choices["damage_category"]
level = response.scores["apparent_damage_level"]

print("Model:", response.model)

print("Visible damage:", damage.noul)

print("Damage category:", category.choice)
print("Category probabilities:", category.probabilities)
print("Category confidence:", category.confidence)

print("Apparent damage score:", level.score)
print("Score legend:", level.legend)
print("Score probabilities:", level.probabilities)
print("Score confidence:", level.confidence)

print("Input tokens:", response.usage.input_tokens)
print("Output tokens:", response.usage.output_tokens)


comparison_photo = Image(
    Path("images/scratch-reference-ready.jpg")
)

example_question = Noul(
    instructions={
        "question": (
            "Does the damage visible in `photo` "
            "have the same general visual appearance "
            "as this reference image?"
        ),
        "reference_image": comparison_photo,
    }
)
