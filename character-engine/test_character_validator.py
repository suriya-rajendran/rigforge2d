from PIL import Image, ImageDraw

from engine.detection.character_validator import character_validator


def make_single_character() -> Image.Image:
    image = Image.new("RGBA", (220, 180), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((85, 18, 135, 68), fill=(80, 80, 80, 255))
    draw.rectangle((78, 66, 142, 138), fill=(40, 80, 160, 255))
    draw.rectangle((55, 78, 80, 138), fill=(40, 80, 160, 255))
    draw.rectangle((140, 78, 165, 138), fill=(40, 80, 160, 255))
    draw.rectangle((82, 135, 106, 172), fill=(30, 30, 30, 255))
    draw.rectangle((114, 135, 138, 172), fill=(30, 30, 30, 255))
    return image


def make_two_characters() -> Image.Image:
    image = Image.new("RGBA", (320, 180), (0, 0, 0, 0))
    left = make_single_character()
    right = make_single_character()
    image.alpha_composite(left, (0, 0))
    image.alpha_composite(right, (120, 0))
    return image


def test_single_character_passes_validation():
    character_validator.validate_single_character(make_single_character())


def test_multiple_characters_are_rejected():
    try:
        character_validator.validate_single_character(make_two_characters())
    except ValueError as exc:
        assert "Multiple characters detected" in str(exc)
    else:
        raise AssertionError("Expected multi-character image to be rejected")


if __name__ == "__main__":
    test_single_character_passes_validation()
    test_multiple_characters_are_rejected()
    print("character validator tests passed")
