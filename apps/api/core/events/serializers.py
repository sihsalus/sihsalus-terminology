from rest_framework import serializers

from core.events.models import Event
from core.users.serializers import UserListSerializer


class EventListSerializer(serializers.ListSerializer):  # pylint: disable=abstract-method
    """Loads what all the events of the list need before serializing them."""
    def to_representation(self, data):
        events = list(data)
        Event.load_resources(events)
        return super().to_representation(events)


class EventSerializer(serializers.ModelSerializer):
    actor = UserListSerializer(read_only=True)
    referenced_object = serializers.SerializerMethodField()
    object = serializers.SerializerMethodField()

    class Meta:
        model = Event
        list_serializer_class = EventListSerializer
        fields = (
            'id', 'type', 'event_type', 'description', 'object', 'referenced_object',
            'actor', 'public', 'url', 'created_at'
        )

    @staticmethod
    def get_referenced_object(obj):
        referenced_object = obj.referenced_object
        if referenced_object:
            data = referenced_object.get_brief_serializer()(referenced_object).data
        else:
            data = obj._referenced_object
        return data

    @staticmethod
    def get_object(obj):
        resource_object = obj.object
        data = None
        if resource_object:
            data = resource_object.get_brief_serializer()(resource_object).data
        return data
