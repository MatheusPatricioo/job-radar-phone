"""Reads which agents to try, and in which order, from
config/application_sending_agents.toml."""

import tomllib
from pathlib import Path
from typing import Any

from job_radar_phone.infrastructure.application_sending_agents.command_line_application_sending_agent import (  # noqa: E501
    CommandLineApplicationSendingAgent,
)

DEFAULT_AGENTS_SETTINGS_PATH = (
    Path(__file__).resolve().parents[4] / "config" / "application_sending_agents.toml"
)


def application_sending_agents_from_toml(
    settings_text: str, round_instructions: str
) -> list[CommandLineApplicationSendingAgent]:
    """In the file's order, which is the order they are tried in. Raises KeyError or
    ValueError on a missing or malformed entry, so a broken config fails at startup."""
    settings: dict[str, Any] = tomllib.loads(settings_text)
    timeout_seconds = float(settings["round_timeout_in_minutes"]) * 60
    agents = [
        CommandLineApplicationSendingAgent(
            agent_name=str(agent_settings["name"]),
            command=[str(command_part) for command_part in agent_settings["command"]],
            round_instructions=round_instructions,
            timeout_seconds=timeout_seconds,
        )
        for agent_settings in settings["agents"]
    ]
    if not agents:
        raise ValueError("config lists no application sending agents")
    return agents


def read_application_sending_agents(
    round_instructions: str, settings_path: Path = DEFAULT_AGENTS_SETTINGS_PATH
) -> list[CommandLineApplicationSendingAgent]:
    return application_sending_agents_from_toml(
        settings_path.read_text(encoding="utf-8"), round_instructions
    )
