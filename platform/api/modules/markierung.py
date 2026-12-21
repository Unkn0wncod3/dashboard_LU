"""Markierung und Beschilderung."""
from .definitions import Module
from .topic_reference import TopicReference

topic = TopicReference("markierung")
MODULE = Module("markierung", topic.title, (
    topic.metric(1),
    topic.metric(2),
    topic.metric(3),
    topic.locations(),
    topic.map_standorte(),
    topic.table(1),
    topic.table(2),
), topic.description)
