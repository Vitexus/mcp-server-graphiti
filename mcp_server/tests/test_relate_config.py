import pytest
from config.schema import DatabaseConfig, DatabaseProvidersConfig, RelateProviderConfig
from services.factories import DatabaseDriverFactory


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv('RELATE_PATH', raising=False)
    monkeypatch.delenv('RELATE_NAMESPACE', raising=False)


def _config(provider='relate', **relate_kwargs):
    relate = RelateProviderConfig(**relate_kwargs) if relate_kwargs else None
    return DatabaseConfig(provider=provider, providers=DatabaseProvidersConfig(relate=relate))


def test_relate_defaults_when_provider_section_missing():
    assert DatabaseDriverFactory.create_config(_config()) == {
        'path': '/var/lib/mcp-server-graphiti/graph.rl',
        'namespace': 'neo4j',
    }


def test_relate_explicit_config():
    config = _config(path='/custom/path.rl', namespace='custom')

    assert DatabaseDriverFactory.create_config(config) == {
        'path': '/custom/path.rl',
        'namespace': 'custom',
    }


def test_relate_env_overrides(monkeypatch):
    monkeypatch.setenv('RELATE_PATH', '/env/graph.rl')
    monkeypatch.setenv('RELATE_NAMESPACE', 'env_ns')

    config = _config(path='/custom/path.rl', namespace='custom')

    assert DatabaseDriverFactory.create_config(config) == {
        'path': '/env/graph.rl',
        'namespace': 'env_ns',
    }


def test_relate_provider_name_is_case_insensitive():
    assert DatabaseDriverFactory.create_config(_config('RELATE'))['namespace'] == 'neo4j'


def test_unsupported_provider_still_rejected():
    with pytest.raises(ValueError, match='Unsupported Database provider'):
        DatabaseDriverFactory.create_config(_config('nonexistent'))
