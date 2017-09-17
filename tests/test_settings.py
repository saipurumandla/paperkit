import pytest

from paperkit import settings


def test_number_from_environment(monkeypatch):
    assert settings.number('PAPERKIT_TEST', 5) == 5
    monkeypatch.setenv('PAPERKIT_TEST', '20')
    assert settings.number('PAPERKIT_TEST', 5) == 20


@pytest.mark.parametrize('value', ['many', '0', ''])
def test_wrong_number_stops_the_start(monkeypatch, value):
    monkeypatch.setenv('PAPERKIT_TEST', value)
    with pytest.raises(SystemExit):
        settings.number('PAPERKIT_TEST', 5)
