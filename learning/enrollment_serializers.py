from rest_framework import serializers

class EnrollmentInput(serializers.Serializer):
    division = serializers.ChoiceField(choices=['ACADEMY','PROFESSIONAL'])
    level_id = serializers.IntegerField(min_value=1, required=False)
    policy_id = serializers.IntegerField(min_value=1, required=False)
    learning_mode = serializers.ChoiceField(choices=['SELF_PACED','LIVE_TEACHER'], required=False)
    promotion = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs['division'] == 'ACADEMY':
            if not {'level_id','learning_mode'} <= attrs.keys() or 'policy_id' in attrs:
                raise serializers.ValidationError('Select a Form and learning mode.')
        elif 'policy_id' not in attrs or 'level_id' in attrs or 'learning_mode' in attrs or attrs['promotion']:
            raise serializers.ValidationError('Select a professional course.')
        return attrs
