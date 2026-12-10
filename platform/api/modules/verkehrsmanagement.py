"""Umweltsensitives Verkehrsmanagement."""
from .definitions import Module
from .topic_reference import TopicReference

topic = TopicReference("uvm")
MODULE = Module("verkehrsmanagement", topic.title, (
    topic.metric(1),
    topic.metric(2),
    topic.metric(3),
    topic.locations(),
    topic.table(1),
    topic.table(2),
    topic.table(3),
), topic.description)
