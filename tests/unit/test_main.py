import pytest

from energia_ar import main


@pytest.mark.unit
def test_main_prints_platform_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    main()

    captured = capsys.readouterr()

    assert captured.out == ("EnergiaAR - Argentine Energy Intelligence Platform\n")
