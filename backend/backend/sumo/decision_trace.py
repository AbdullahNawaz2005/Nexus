"""Opt-in decision evidence. All times use simulation seconds."""
from itertools import groupby

from backend.controllers.fuzzy import MamdaniFuzzyController, _priority, _DIRECTION_PRIORITY
from backend.schemas.models import Direction


class DecisionTrace:
    def __init__(self):
        self.events = []
        self.intervals = []
        self.metadata = {}

    def start(self, network, version, step, supervisor, duration, controller):
        self.metadata.update(network_sha256=network, sumo_version=version, step_s=step)
        empty = dict.fromkeys(Direction, 0)
        self.green(0, supervisor, empty, empty, duration, controller)

    def event(self, now, kind, supervisor, queues, waits, **details):
        self.events.append(dict(time_s=now, kind=kind, phase=supervisor.phase,
                                current=supervisor.authorized_approach,
                                reservation=supervisor.active_reservation_vehicle_id,
                                inbound=list(self.intervals[-1]['state']['inbound']) if self.intervals else [],
                                queues=dict(queues), max_wait_s=dict(waits), **details))

    def green(self, now, supervisor, queues, waits, duration, controller):
        details = {}
        if isinstance(controller, MamdaniFuzzyController):
            active = supervisor.authorized_approach
            others = [d for d in Direction if d != active]
            inputs = (queues[active], max(queues[d] for d in others), max(waits[d] for d in others))
            rules = []
            extension = controller._fis.evaluate(*inputs, activations=rules)
            details.update(extension_inputs=inputs, extension_s=extension, active_rules=rules)
        self.event(now, "green_budget", supervisor, queues, waits, requested_s=duration, **details)

    def selection(self, now, supervisor, queues, waits, target, controller):
        details = {}
        if isinstance(controller, MamdaniFuzzyController):
            scores = {d: _priority(min(queues[d], 20), min(waits[d], 60))
                      for d in _DIRECTION_PRIORITY if d != supervisor.authorized_approach}
            details.update(scores=scores, tied_in_priority_order=[d for d in scores if scores[d] == max(scores.values())])
        self.event(now, "request", supervisor, queues, waits, target=target, **details)

    def observe(self, now, supervisor, queues, leaders):
        # Signals governing the elapsed step; demand sampled at its right endpoint.
        state = dict(phase=supervisor.phase, current=supervisor.authorized_approach,
                     inbound=list(d for d in Direction if d in leaders),
                     queued=list(d for d in Direction if queues[d]))
        if self.intervals and self.intervals[-1]["state"] == state:
            self.intervals[-1]["end"] = now
        else:
            start = self.intervals[-1]["end"] if self.intervals else 0
            self.intervals.append(dict(start=start, end=now, state=state))

    def spans(self, classify):
        spans = []
        for key, rows in groupby(self.intervals, lambda row: classify(row["state"])):
            rows = list(rows)
            if key is not None:
                spans.append(dict(key=key, start=rows[0]["start"], end=rows[-1]["end"],
                                  seconds=round(rows[-1]["end"] - rows[0]["start"], 9)))
        return spans

    def summary(self):
        phases = self.spans(lambda s: (s["phase"], s["current"]))
        totals = {d: sum(r["seconds"] for r in phases if r["key"] == ("green", d)) for d in Direction}
        clearance = {p: sum(r["seconds"] for r in phases if r["key"][0] == p) for p in ("yellow", "all_red")}
        empty = self.spans(lambda s: s["current"] if s["phase"] == "green" and s["current"] not in s["inbound"] else None)
        unserved = [r for d in Direction for r in self.spans(
            lambda s: d if d in s["queued"] and (s["phase"] != "green" or s["current"] != d) else None)
                    if r["seconds"] >= 30]
        return dict(green_s=totals, clearance_s=clearance, phases=phases, empty_green=empty,
                    queued_without_green_30s=unserved,
                    transitions=sum(e["kind"] == "transition" for e in self.events),
                    demand_to_empty=[e["time_s"] for e in self.events if e["kind"] == "request"
                                     and e["current"] in e["inbound"] and e["target"] not in e["inbound"]],
                    queued_to_zero_queue=[e["time_s"] for e in self.events if e["kind"] == "request"
                                          and e["queues"][e["current"]] and not e["queues"][e["target"]]])
