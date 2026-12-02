"""Opt-in adapter to run reviewed teammates' Python prediction functions locally.

Never load peer notebooks or pickle files automatically. Their code should be
reviewed, installed locally as a Python module and then run explicitly.
"""
from __future__ import annotations
from importlib import import_module
from .agents import Decision
from .constants import CHOICES
from .scenarios import Scenario


class TeamPythonAgent:
    """Wrap `package.module:function(profile, scenario_dict) -> dict | str`.

    The function receives only a model-facing survey profile (without labels),
    and a dict describing the requested scenario. It must return a choice and
    optionally a reason. Code is executed with full local user permissions:
    DO NOT load unfamiliar/untrusted modules without inspecting them first.
    """
    def __init__(self, dotted_path: str, name: str = "Team Python model"):
        if ":" not in dotted_path:
            raise ValueError("Use the format package.module:function_name")
        module_name, func_name = dotted_path.rsplit(":", 1)
        if not module_name or not func_name or func_name.startswith("_"):
            raise ValueError("Specify an importable module and public function")
        module = import_module(module_name)
        self.predictor = getattr(module, func_name)
        if not callable(self.predictor):
            raise TypeError("Team predictor must be callable")
        self.name = name

    def predict(self, profile: dict, scenario: Scenario) -> Decision:
        from .personas import FORBIDDEN_KEYS, SAFE_PROFILE_KEYS
        if any(key in profile for key in FORBIDDEN_KEYS):
            raise ValueError("Holdout labels supplied to team prediction adapter")
        limited = {k: profile.get(k) for k in SAFE_PROFILE_KEYS}
        result = self.predictor(limited, scenario.as_dict())
        if isinstance(result, str):
            result = {"choice": result}
        if not isinstance(result, dict):
            raise ValueError("Team predictor must return dict or string")
        from .peer_models import normalize_choice
        choice = normalize_choice(result.get("choice"))
        if choice not in CHOICES:
            raise ValueError("Unsupported choice")
        return Decision(str(profile.get("agent_id", "unknown")), choice,
                        str(result.get("reason", "Team model output"))[:500], True,
                        False, self.name)
