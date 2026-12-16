"""Frozen controller panel for the case-14 transfer experiment."""

from grid2op.Agent import DoNothingAgent, PowerLineSwitch, TopologyGreedy

from .protocol import violations


class ConstraintGreedy(TopologyGreedy):
    """Use one-step forecasts to intervene only when operating margins are low."""

    def act(self, observation, reward, done=False):
        actions = self._get_tested_action(observation)
        best = actions[0]
        best_score = None
        for index, action in enumerate(actions):
            predicted, _, failed, info = observation.simulate(action, time_step=1)
            if failed or info["is_illegal"] or info["is_ambiguous"]:
                continue
            capacity, ramp = violations(predicted.gen_p, observation.gen_p)
            trips = int((info["disc_lines"] >= 0).sum())
            peak = float(max(predicted.rho))
            score = (trips, len(capacity) + len(ramp), max(0, peak - 0.95), index != 0, peak)
            if index == 0 and score[:3] == (0, 0, 0):
                return best
            if best_score is None or score < best_score:
                best, best_score = action, score
        return best


PANEL = (DoNothingAgent, TopologyGreedy, PowerLineSwitch, ConstraintGreedy)
