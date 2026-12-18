import pytest

from job_radar_phone.infrastructure.application_sending_agents.application_sending_agents_file import (  # noqa: E501
    application_sending_agents_from_toml,
    read_application_sending_agents,
)

TWO_AGENTS_SETTINGS = """
round_timeout_in_minutes = 30

[[agents]]
name = "second-choice"
command = ["second-choice", "--print"]

[[agents]]
name = "third-choice"
command = ["third-choice"]
"""


def test_agents_keep_the_order_of_the_file() -> None:
    agents = application_sending_agents_from_toml(TWO_AGENTS_SETTINGS, "instructions")

    assert [agent.agent_name for agent in agents] == ["second-choice", "third-choice"]


def test_settings_without_agents_are_refused() -> None:
    with pytest.raises(ValueError):
        application_sending_agents_from_toml(
            "round_timeout_in_minutes = 30\nagents = []\n", "instructions"
        )


def test_settings_without_a_timeout_are_refused() -> None:
    with pytest.raises(KeyError):
        application_sending_agents_from_toml(
            '[[agents]]\nname = "only"\ncommand = ["only"]\n', "instructions"
        )


def test_settings_file_in_the_repository_lists_claude_first() -> None:
    agents = read_application_sending_agents("instructions")

    assert agents[0].agent_name == "claude"
