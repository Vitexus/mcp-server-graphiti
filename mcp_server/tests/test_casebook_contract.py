"""Behaviour the casebook projector relies on."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from graphiti_core.errors import NodeNotFoundError
from graphiti_core.nodes import EpisodeType

from services.queue_service import QueueService


def _run_episode(get_by_uuid):
    async def main():
        client = MagicMock()
        client.add_episode = AsyncMock()
        service = QueueService()
        await service.initialize(client)
        with (
            patch('services.queue_service.EpisodicNode.get_by_uuid', get_by_uuid),
            patch('services.queue_service.EpisodicNode.save', AsyncMock()) as save,
        ):
            await service.add_episode(
                'g',
                'n',
                'body',
                'src',
                EpisodeType.json,
                None,
                'ep-1',
                reference_time=datetime.now(UTC),
            )
            await service._episode_queues['g'].join()
        return client, save

    return asyncio.run(main())


def test_new_caller_uuid_is_stored_before_processing():
    client, save = _run_episode(AsyncMock(side_effect=NodeNotFoundError('ep-1')))
    save.assert_awaited_once()
    assert client.add_episode.await_args.kwargs['uuid'] == 'ep-1'


def test_existing_episode_is_reprocessed_not_recreated():
    client, save = _run_episode(AsyncMock(return_value=MagicMock(group_id='g')))
    save.assert_not_awaited()
    client.add_episode.assert_awaited_once()


def test_episode_is_stored_before_its_turn_in_the_queue():
    """A delete arriving while the episode still waits must find something to delete."""

    async def main():
        client = MagicMock()
        release = asyncio.Event()

        async def slow(**_):
            await release.wait()

        client.add_episode = AsyncMock(side_effect=slow)
        service = QueueService()
        await service.initialize(client)
        with (
            patch(
                'services.queue_service.EpisodicNode.get_by_uuid',
                AsyncMock(side_effect=NodeNotFoundError('x')),
            ),
            patch('services.queue_service.EpisodicNode.save', AsyncMock()) as save,
        ):
            for uuid in ('ep-1', 'ep-2'):
                await service.add_episode('g', uuid, 'body', 'src', EpisodeType.json, None, uuid)
            stored = save.await_count
            release.set()
            await service._episode_queues['g'].join()
        return stored

    assert asyncio.run(main()) == 2


def test_uuid_owned_by_another_group_is_not_overwritten():
    async def main():
        client = MagicMock()
        client.add_episode = AsyncMock()
        service = QueueService()
        await service.initialize(client)
        lookup = AsyncMock(return_value=MagicMock(group_id='other'))
        with (
            patch('services.queue_service.EpisodicNode.get_by_uuid', lookup),
            patch('services.queue_service.EpisodicNode.save', AsyncMock()) as save,
            pytest.raises(NodeNotFoundError),
        ):
            await service.add_episode('g', 'n', 'body', 'src', EpisodeType.json, None, 'ep-1')
        assert 'group_id' not in lookup.await_args.kwargs
        save.assert_not_awaited()
        client.add_episode.assert_not_awaited()

    asyncio.run(main())
