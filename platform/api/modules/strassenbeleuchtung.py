"""Straßenbeleuchtung."""
from .definitions import Module
from .topic_reference import TopicReference

topic = TopicReference("beleuchtung")
MODULE = Module("strassenbeleuchtung", topic.title, (
    topic.metric(1),
    topic.metric(2),
    topic.metric(3),
    topic.series(),
    topic.table(1),
    topic.table(2),
), topic.description)
