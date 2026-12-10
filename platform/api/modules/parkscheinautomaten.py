"""Parkscheinautomaten."""
from .definitions import Module
from .topic_reference import TopicReference

topic = TopicReference("parkschein")
MODULE = Module("parkscheinautomaten", topic.title, (
    topic.metric(1),
    topic.metric(2),
    topic.metric(3),
    topic.series(),
    topic.table(1),
    topic.table(2),
    topic.table(3),
    topic.table(4),
), topic.description)
