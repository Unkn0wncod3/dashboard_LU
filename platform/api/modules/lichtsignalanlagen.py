"""Lichtsignalanlagen."""
from .definitions import Module
from .topic_reference import TopicReference

topic = TopicReference("lsa")
MODULE = Module("lichtsignalanlagen", topic.title, (
    topic.metric(1),
    topic.metric(2),
    topic.metric(3),
    topic.locations(),
    topic.map_standorte(),
    topic.series(),
    topic.table(1),
    topic.table(2),
    topic.table(3),
), topic.description)
