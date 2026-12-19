import math

from rest_framework import serializers


class FiniteFloatField(serializers.FloatField):

    def to_internal_value(self, data):

        value = super().to_internal_value(data)

        if not math.isfinite(value):
            raise serializers.ValidationError(
                "A finite number is required."
            )

        return value


class SequenceClipSerializer(serializers.Serializer):

    id = serializers.UUIDField(required=False)

    asset_id = serializers.UUIDField()

    start = FiniteFloatField(min_value=0)

    end = FiniteFloatField(min_value=0)

    speed = FiniteFloatField(
        min_value=0.5,
        max_value=2,
        default=1,
    )

    volume = FiniteFloatField(
        min_value=0,
        max_value=2,
        default=1,
    )

    mute = serializers.BooleanField(default=False)

    # CLIP_TRANSITIONS_V1

    transition = serializers.ChoiceField(
        choices=['none', 'fade-black', 'fade-white', 'blur', 'dark-dissolve', 'cinematic-dissolve', 'slow-dissolve', 'film-fade', 'soft-flash', 'focus-shift', 'push-left', 'push-right', 'push-up', 'push-down', 'smooth-left', 'smooth-right', 'smooth-up', 'smooth-down', 'cinematic-zoom', 'cover-left', 'cover-right', 'reveal-left', 'reveal-right', 'diagonal-sweep', 'circular-reveal', 'horizontal-opening', 'vertical-opening'],
        default="none",
    )

    transition_duration = FiniteFloatField(
        min_value=0.1,
        max_value=3,
        default=0.6,
    )


    def validate(self, data):

        if data["end"] - data["start"] < 0.1:
            raise serializers.ValidationError(
                "Clip must be at least 0.1 seconds."
            )

        data["asset_id"] = str(data["asset_id"])

        if data.get("id"):
            data["id"] = str(data["id"])

        return data


class AudioTrackSerializer(serializers.Serializer):

    asset_id = serializers.UUIDField()

    volume = FiniteFloatField(
        min_value=0,
        max_value=2,
        default=0.3,
    )

    offset = FiniteFloatField(
        min_value=0,
        default=0,
    )

    fade_in = FiniteFloatField(
        min_value=0,
        max_value=30,
        default=0,
    )

    fade_out = FiniteFloatField(
        min_value=0,
        max_value=30,
        default=0,
    )

    loop = serializers.BooleanField(default=False)

    source_start = FiniteFloatField(
        min_value=0,
        max_value=7200,
        default=0,
    )

    play_duration = FiniteFloatField(
        min_value=0.001,
        max_value=7200,
        required=False,
        allow_null=True,
        default=None,
    )

    envelope_duration = FiniteFloatField(
        min_value=0.001,
        max_value=7200,
        required=False,
        allow_null=True,
        default=None,
    )


    def validate(self, data):

        data["asset_id"] = str(data["asset_id"])

        return data
