from rest_framework import serializers
from .models import HeatmapCheckin


class HeatmapCheckinSerializer(serializers.ModelSerializer):
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)

    class Meta:
        model = HeatmapCheckin
        fields = ['id', 'latitude', 'longitude', 'created_at']
        read_only_fields = ['id', 'created_at']
