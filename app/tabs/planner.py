"""The Planner tab: a page for each day, kept as a note."""
from planner.panel import Planner

from tabs import common


class PlannerTab:
    def planner_tab(self):
        view = Planner(lambda: common.ROOT, lambda question, answers: self.choose(question, answers), self.film)
        view.changed.connect(self.saved.start)
        view.edit.connect(self.edit)
        return view
