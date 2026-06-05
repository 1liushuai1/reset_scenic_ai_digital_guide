from rest_framework import serializers
from .models import HeatmapCheckin


class HeatmapCheckinSerializer(serializers.ModelSerializer):
    class Meta:
        model = HeatmapCheckin
        fields = ['id', 'latitude', 'longitude', 'created_at']
        read_only_fields = ['id', 'created_at']
