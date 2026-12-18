from pathlib import Path

from job_radar_phone.infrastructure.application_base_text_file import (
    UNFILLED_SECTION_MARKER,
    ApplicationBaseTextFile,
)


def test_text_written_by_the_owner_is_read(tmp_path: Path) -> None:
    base_text_path = tmp_path / "application_base_text.md"
    base_text_path.write_text("Olá, sou desenvolvedor back-end.", encoding="utf-8")

    assert ApplicationBaseTextFile(base_text_path).read_application_base_text() == (
        "Olá, sou desenvolvedor back-end."
    )


def test_missing_file_means_not_set_up(tmp_path: Path) -> None:
    missing_path = tmp_path / "application_base_text.md"

    assert ApplicationBaseTextFile(missing_path).read_application_base_text() is None


def test_template_with_an_unfilled_section_means_not_set_up(tmp_path: Path) -> None:
    base_text_path = tmp_path / "application_base_text.md"
    base_text_path.write_text(
        f"## Pretensão salarial\n\n<!-- {UNFILLED_SECTION_MARKER} -->\n", encoding="utf-8"
    )

    assert ApplicationBaseTextFile(base_text_path).read_application_base_text() is None
