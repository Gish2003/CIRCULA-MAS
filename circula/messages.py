"""Agent communication: typed messages and the log shown in the dashboard."""

from collections import Counter, deque
from dataclasses import dataclass
from enum import Enum


class Performative(str, Enum):
    REQUEST = "REQUEST"
    PROPOSE = "PROPOSE"
    COUNTER = "COUNTER"
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    CONFIRM = "CONFIRM"
    INFORM = "INFORM"


# Topics used to filter the log
PICKUP, DELIVERY, COMPOST, POLICY, EVENT = "pickup", "delivery", "compost", "policy", "event"
TOPICS = (PICKUP, DELIVERY, COMPOST, POLICY, EVENT)


@dataclass(frozen=True)
class Message:
    day: int
    sender: str
    receiver: str
    performative: Performative
    topic: str
    text: str
    sender_pos: tuple | None = None
    receiver_pos: tuple | None = None


class MessageBus:
    def __init__(self, history=1500):
        self.today = []
        self.log = deque(maxlen=history)
        self.counts = Counter()
        self.day = 0

    def new_day(self, day):
        self.day = day
        self.today = []

    def send(self, sender, receiver, performative, topic, text):
        """sender / receiver are agents (with name and pos) or plain strings."""
        message = Message(
            day=self.day,
            sender=getattr(sender, "name", sender),
            receiver=getattr(receiver, "name", receiver),
            performative=performative,
            topic=topic,
            text=text,
            sender_pos=getattr(sender, "pos", None),
            receiver_pos=getattr(receiver, "pos", None),
        )
        self.today.append(message)
        self.log.append(message)
        self.counts[performative] += 1
        return message
