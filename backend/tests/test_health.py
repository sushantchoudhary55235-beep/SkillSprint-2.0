import pytest
from httpx import AsyncClient

from app.core import config as config_module
from app import main as main_module


class HealthyProvider:
    async def health_check(self):
        return True


class UnhealthyProvider:
    async def health_check(self):
        return False


@pytest.mark.asyncio
async def test_health_is_lightweight_liveness(client: AsyncClient):
    response = await client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'


@pytest.mark.asyncio
async def test_ready_when_database_and_provider_are_available(
    client: AsyncClient, test_engine, monkeypatch
):
    monkeypatch.setattr(config_module.settings, 'APP_ENV', 'test')
    monkeypatch.setattr(
        main_module,
        'get_coding_practice_service',
        lambda: type('Service', (), {'execution_provider': HealthyProvider()})(),
    )

    response = await client.get('/ready')
    assert response.status_code == 200
    assert response.json() == {
        'status': 'ready',
        'checks': {'database': 'available', 'execution_provider': 'available'},
    }


@pytest.mark.asyncio
async def test_ready_reports_unavailable_execution_provider(client: AsyncClient, test_engine, monkeypatch):
    monkeypatch.setattr(config_module.settings, 'APP_ENV', 'test')
    monkeypatch.setattr(
        main_module,
        'get_coding_practice_service',
        lambda: type('Service', (), {'execution_provider': UnhealthyProvider()})(),
    )

    response = await client.get('/ready')
    assert response.status_code == 503
    assert response.json()['checks'] == {
        'database': 'available',
        'execution_provider': 'unavailable',
    }


@pytest.mark.asyncio
async def test_ready_reports_unavailable_database(client: AsyncClient, monkeypatch):
    class UnavailableDatabase:
        @property
        def engine(self):
            raise RuntimeError('connection details must not be returned')

    monkeypatch.setattr(config_module.settings, 'APP_ENV', 'test')
    monkeypatch.setattr(main_module, 'database', UnavailableDatabase())
    monkeypatch.setattr(
        main_module,
        'get_coding_practice_service',
        lambda: type('Service', (), {'execution_provider': HealthyProvider()})(),
    )

    response = await client.get('/ready')
    assert response.status_code == 503
    assert response.json()['checks'] == {
        'database': 'unavailable',
        'execution_provider': 'available',
    }
    assert 'connection details' not in response.text


@pytest.mark.asyncio
async def test_production_readiness_does_not_claim_unverified_provider(
    client: AsyncClient, test_engine, monkeypatch
):
    class ProviderMustNotBeChecked:
        async def health_check(self):
            raise AssertionError('unverified production provider must not be probed')

    monkeypatch.setattr(config_module.settings, 'APP_ENV', 'production')
    monkeypatch.setattr(
        main_module,
        'get_coding_practice_service',
        lambda: type('Service', (), {'execution_provider': ProviderMustNotBeChecked()})(),
    )

    response = await client.get('/ready')
    assert response.status_code == 503
    assert response.json()['checks'] == {
        'database': 'available',
        'execution_provider': 'unavailable',
    }
