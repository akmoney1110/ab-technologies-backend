from rest_framework import serializers


class OverlaySerializer(serializers.Serializer):
    type = serializers.ChoiceField(
        choices=["text", "image"]
    )

    text = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
    )

    asset_id = serializers.UUIDField(required=False)

    x = serializers.FloatField(
        min_value=0, max_value=1, default=0.5
    )

    y = serializers.FloatField(
        min_value=0, max_value=1, default=0.5
    )

    opacity = serializers.FloatField(
        min_value=0, max_value=1, default=1
    )

    size = serializers.IntegerField(
        min_value=12, max_value=300, default=48
    )

    scale = serializers.FloatField(
        min_value=0.02, max_value=1, default=0.15
    )

    color = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        default="#FFFFFF",
    )


    # MOTION_GRAPHICS_V1

    visible = serializers.BooleanField(default=True)

    rotation = serializers.FloatField(
        min_value=-180, max_value=180, default=0
    )

    start = serializers.FloatField(
        min_value=0, max_value=7200, default=0
    )

    end = serializers.FloatField(
        min_value=0, max_value=7200,
        required=False, allow_null=True, default=None
    )

    font = serializers.ChoiceField(
        choices=["Arial", "Verdana", "Georgia", "Courier New"],
        default="Arial",
    )

    bold = serializers.BooleanField(default=True)
    italic = serializers.BooleanField(default=False)

    alignment = serializers.ChoiceField(
        choices=["left", "center", "right"],
        default="center",
    )

    background = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        default="#101D35",
    )

    backgroundOpacity = serializers.FloatField(
        min_value=0, max_value=1, default=0
    )

    outlineColor = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        default="#000000",
    )

    outline = serializers.FloatField(
        min_value=0, max_value=.15, default=.03
    )

    shadow = serializers.FloatField(
        min_value=0, max_value=.2, default=0
    )

    padding = serializers.FloatField(
        min_value=0, max_value=1, default=.25
    )

    animation = serializers.ChoiceField(
        choices=[
            "none", "fade", "slide-left",
            "slide-right", "slide-up",
        ],
        default="none",
    )

    exitAnimation = serializers.ChoiceField(
        choices=[
            "none", "fade", "slide-left",
            "slide-right", "slide-up",
        ],
        default="none",
    )

    animationDuration = serializers.FloatField(
        min_value=.1, max_value=5, default=.5
    )

    def validate(self, data):
        import math

        for key, value in data.items():
            if isinstance(value, float) and not math.isfinite(value):
                raise serializers.ValidationError(
                    {key: "A finite number is required."}
                )

        if data.get("end") is not None:
            if data["end"] <= data.get("start", 0):
                raise serializers.ValidationError(
                    "Graphic end must follow its start."
                )


        if data["type"] == "image":
            if not data.get("asset_id"):
                raise serializers.ValidationError(
                    "An image asset is required."
                )

            data["asset_id"] = str(data["asset_id"])

        elif not data.get("text", "").strip():
            raise serializers.ValidationError(
                "Enter overlay text."
            )

        return data


class TitlePageSerializer(serializers.Serializer):
    enabled = serializers.BooleanField(default=False)

    title = serializers.CharField(
        max_length=150,
        default="Welcome",
    )

    organization = serializers.CharField(
        max_length=100,
        default="FIRST TECH ACADEMY",
    )

    subtitle = serializers.CharField(
        max_length=200,
        allow_blank=True,
        default="",
    )

    tagline = serializers.CharField(
        max_length=100,
        allow_blank=True,
        default="Education. simplified.",
    )

    duration = serializers.FloatField(
        min_value=1, max_value=30, default=5
    )

    primary = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        default="#101D35",
    )

    secondary = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        default="#D5B36A",
    )
