"""A coordination strategy decides WHO deals with WHOM.

The physics (capacity limits, inspection, processing) lives in the model and the
agents and is identical for every strategy.
"""


class Strategy:
    def __init__(self, model):
        self.model = model

    def start_day(self):
        pass

    def match_pickups(self):
        raise NotImplementedError

    def arrange_deliveries(self):
        raise NotImplementedError

    def distribute_compost(self):
        raise NotImplementedError

    def end_day(self):
        pass
