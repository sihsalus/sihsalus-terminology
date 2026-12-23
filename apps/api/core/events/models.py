from django.apps import apps
from django.db import models
from pydash import has, compact

# The resources an event can refer to, with the relations their descriptions read. The URL of a concept also
# contains those of its source and owner, so the most specific ones go first.
RESOURCES = (
    ('/mappings/', 'mappings.Mapping', ('parent__organization', 'parent__user')),
    ('/concepts/', 'concepts.Concept', ('parent__organization', 'parent__user')),
    ('/sources/', 'sources.Source', ('organization', 'user')),
    ('/collections/', 'collections.Collection', ('organization', 'user')),
    ('/orgs/', 'orgs.Organization', ()),
    ('/users/', 'users.UserProfile', ()),
)


def get_resources(urls):
    """Returns the resources with these URLs, or None for the ones that are gone. Makes one query per type."""
    pending = set(compact(urls))
    resources = dict.fromkeys(pending)
    for path, model, relations in RESOURCES:
        matching = {url for url in pending if path in url}
        if matching:
            queryset = apps.get_model(model).objects.filter(uri__in=matching)
            if relations:
                queryset = queryset.select_related(*relations)
            resources.update((resource.uri, resource) for resource in queryset)
            pending -= matching
    return resources


class Event(models.Model):
    object_url = models.CharField(max_length=255)
    referenced_object_url = models.CharField(max_length=255, null=True, blank=True)
    event_type = models.CharField(max_length=255)
    actor = models.ForeignKey('users.UserProfile', on_delete=models.DO_NOTHING, related_name='actor_events')
    created_at = models.DateTimeField(auto_now_add=True)
    public = models.BooleanField(default=True)  # private events are shown to creator/staff/org members only
    _referenced_object = models.JSONField(null=True, blank=True)

    CREATED = 'Created'
    RELEASED = 'Released'
    DELETED = 'Deleted'
    FOLLOWED = 'Followed'
    UNFOLLOWED = 'Unfollowed'
    JOINED = 'Joined'
    HIGHLIGHT_EVENT_TYPES = [CREATED, RELEASED]

    _resources = {}  # by URL, set by load_resources

    @classmethod
    def load_resources(cls, events):
        """Loads what a list of events reads at once, instead of making several queries for each event."""
        models.prefetch_related_objects(events, 'actor')
        resources = get_resources(url for event in events for url in (event.object_url, event.referenced_object_url))
        for event in events:
            event._resources = resources  # pylint: disable=protected-access

    def _get_resource(self, url):
        """Returns the resource loaded with the list, or queries it when the event was read on its own."""
        resources = self._resources if url in self._resources else get_resources([url])
        return resources.get(url)

    @property
    def is_joined_ocl(self):
        return self.event_type == self.JOINED and not self.referenced_object_url

    @staticmethod
    def object_criteria(url):
        return models.Q(object_url=url) | models.Q(referenced_object_url=url)

    @classmethod
    def get_two_way_events_for(cls, object_url):
        return cls.objects.filter(cls.object_criteria(object_url))

    @classmethod
    def get_user_following_events(cls, user, private=False, **event_kwargs):
        return cls.get_events_for_following(user.following.filter(), private, **event_kwargs)

    @classmethod
    def get_events_for_following(cls, following_queryset, private=False, **event_kwargs):
        queryset = cls.objects.none()
        for following in following_queryset:
            events = following.following.events.filter(**event_kwargs)
            # private events only for objects the follower can still view
            if not private or not following.follower.can_view(following.following):
                events = events.filter(public=True)
            queryset = queryset.union(events)
        return queryset

    @classmethod
    def get_user_organization_events(cls, user, private=False):
        org_uris = list(user.organizations.values_list('uri', flat=True))
        source_uris = compact(user.organizations.values_list('source__uri', flat=True))
        collection_uris = compact(user.organizations.values_list('collection__uri', flat=True))

        queryset = Event.objects.filter(
            models.Q(object_url__in=org_uris) |
            models.Q(referenced_object_url__in=[*org_uris, *source_uris, *collection_uris])
        )

        return queryset if private else queryset.filter(public=True)

    @classmethod
    def get_user_all_events(cls, user, private=False):
        return cls.get_user_organization_events(user, private).union(
            cls.get_user_following_events(user, private)
        ).union(user.get_repo_events(private))

    @property
    def type(self):
        return 'Event'

    @property
    def url(self):
        return f"{self.object_url}events/{self.id}/"

    @property
    def object(self):
        return self._get_resource(self.object_url)

    @property
    def referenced_object(self):
        return self._get_resource(self.referenced_object_url)

    @property
    def referenced_object_repr(self):
        return self.get_object_repr(self.referenced_object or self._referenced_object)

    @property
    def object_repr(self):
        return self.get_object_repr(self.object)

    @staticmethod
    def get_object_repr(object_instance):
        if isinstance(object_instance, dict):
            return f"{object_instance.get('type', None)}:{object_instance.get('id', None)}"
        return repr(object_instance) if object_instance else None

    @property
    def description(self):
        if self.is_joined_ocl:
            return self.event_type
        return f"{self.event_type} {self.referenced_object_repr}"

    def clean_fields(self, exclude=None):
        if self.public is None:
            self.public = False
        super().clean_fields(exclude=exclude)

    @classmethod
    def record(cls, reference_object, event_type=CREATED, object_instance=None, actor=None, **kwargs):
        if reference_object.id:
            if event_type == cls.JOINED and reference_object.__class__.__name__ == 'UserProfile':
                cls.record_joined_ocl(reference_object)
                return None
            public_can_view = reference_object.public_can_view if has(
                reference_object, 'public_can_view') else True
            object_instance = object_instance or reference_object.updated_by
            actor = actor or reference_object.updated_by
            return cls.objects.create(
                object_url=object_instance.url, event_type=event_type, actor=actor,
                referenced_object_url=reference_object.url, public=public_can_view,
                _referenced_object=reference_object.get_brief_serializer()(reference_object).data,
                **kwargs
            )
        return None

    @classmethod
    def record_joined_ocl(cls, user, **kwargs):
        return cls.objects.create(
            object_url=user.url, event_type=cls.JOINED, actor=user,
            public=True,
            **kwargs
        )
