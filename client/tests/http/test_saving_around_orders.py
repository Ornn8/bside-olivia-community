"""A disk that refuses to save, on either side of an order.

Before an order (photo, song, voice, piano, recording, video) a failed save takes the change back: failure is reported and
nothing is ordered, now or later. After it, a failed save changes nothing for the user: the result still arrives and is
saved when there is room."""
import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from local_server import StoreStateUnavailable
from runtime import image_reply, native_piano, remote_generation
from runtime.personal_chat import backend, cover_delivery
from runtime.personal_chat.events import PersonalMessage
from runtime.personal_chat.service import PersonalChatService
from tests.http.test_image_reply_recovery import setup as photo_setup
from tests.http.test_native_piano import adapter, uploaded  # noqa: F401 - adapter is a fixture
from tests.http.test_piano_qq import CAPS, META
from tests.http.test_qq_cover_delivery import asked_row, world  # noqa: F401 - world is a fixture
from tests.http.test_store_rows import chats, read, send_letter, server, upkeep  # noqa: F401 - server is a fixture


class Disk:
    """``save`` stands for the store's save: refuses while ``full``, or from the save on that ``fills`` names."""

    def __init__(self, full=False, fills=None):
        self.full, self.fills, self.saves = full, fills, 0

    def save(self):
        if self.full or self.fills is not None and self.fills():
            raise StoreStateUnavailable(StoreStateUnavailable.code)
        self.saves += 1


class Send:
    """One QQ chat: what she wrote and what she sent."""

    def __init__(self):
        self.texts, self.files, self.images, self.voices = [], [], [], []

    async def __call__(self, text):
        self.texts.append(text)
        return 'text-ack'

    async def file(self, path, name):
        self.files.append(name)
        return 'file-ack'

    async def image(self, path):
        self.images.append(str(path))
        return 'image-ack'

    async def audio(self, path):
        self.voices.append(str(path))
        return 'voice-ack'


BINDING = PersonalMessage('qq', 'b', 'u', '', '').binding_id


def chat(rows, disk, **workers):
    async def unused(*args):
        pass
    return PersonalChatService(rows, disk.save, unused, unused, {'qq': ('b', 'u')}, **workers)


async def connect(service, send):
    """What a new QQ connection does with every row, until its work is done."""
    service.resume_speech('qq', send)
    service.resume_media('qq', send)
    await asyncio.gather(*service.speech_tasks.values(), *service.photo_tasks.values())


# --- the recording button -----------------------------------------------------------------------------------------

def submits(api):
    return [data for action, data in api.calls if action == 'submit']


def test_a_recording_that_cannot_be_saved_is_not_ordered_and_leaves_the_list(adapter):
    server, api = adapter
    disk = Disk(full=True)
    server._persist_store_state = disk.save

    async def scenario():
        token = await uploaded(server)
        with pytest.raises(StoreStateUnavailable):
            await native_piano.route(server, '/toy/midi/generate', {'midiUrl': token}, {})
        assert server.store.midi_jobs == [] and submits(api) == []
        for full in (True, False):                                      # the panel asks every few seconds
            disk.full = full
            listed = await native_piano.route(server, '/toy/midi/listJobs', {}, {})
            assert listed['data']['list'] == [] and submits(api) == []
        again = await uploaded(server)                                  # the file is chosen once more
        assert (await native_piano.route(server, '/toy/midi/generate', {'midiUrl': again}, {}))['code'] == 0
        await native_piano.route(server, '/toy/midi/listJobs', {}, {})
        assert len(submits(api)) == 1 and len(server.store.midi_jobs) == 1
    asyncio.run(scenario())


def test_the_recording_button_says_it_failed_and_the_panel_orders_nothing(server, adapter, monkeypatch):
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    api = adapter[1]
    monkeypatch.setattr(server, '_local_data_root', lambda *args: adapter[0]._local_data_root())

    def full_disk(path, data):
        raise StoreStateUnavailable(StoreStateUnavailable.code)

    async def scenario():
        token = await uploaded(server)
        app = web.Application()
        app.router.add_route('*', '/{tail:.*}', server.handler)
        original = server._atomic_write_store_file
        async with TestClient(TestServer(app, access_log=None)) as client:
            monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
            answer = await client.post('/toy/midi/generate', json={'midiUrl': token})
            assert answer.status == 503 and (await answer.json())['message'] == 'STORE_STATE_UNAVAILABLE'
            monkeypatch.setattr(server, '_atomic_write_store_file', original)
            listed = await client.get('/toy/midi/listJobs')
            assert (await listed.json())['data']['list'] == []
    asyncio.run(scenario())
    assert server.store.midi_jobs == [] and submits(api) == []


def test_a_recording_already_ordered_is_shown_and_finished_while_nothing_can_be_saved(adapter, monkeypatch):
    server, api = adapter
    disk, watched = Disk(), []
    disk.fills = lambda: bool(submits(api))                              # the disk fills right after the order
    server._persist_store_state = disk.save
    monkeypatch.setattr(native_piano, 'monitor', lambda server, job: watched.append(job['job_id']))

    async def scenario():
        token = await uploaded(server)
        started = await native_piano.route(server, '/toy/midi/generate', {'midiUrl': token}, {})
        assert started['code'] == 0 and watched == [started['data']['jobId']]
        api.state = 'succeeded'
        query = {'jobId': started['data']['jobId']}
        done = await native_piano.route(server, '/toy/midi/getGenerateResult', {}, query)
        assert done['data']['state'] == 3 and done['data']['info']['audioUrl']
        [job] = server.store.midi_jobs
        assert job['task_id'] == 'remote_one' and job['piano_completed_at'] and job['remembered'] is True
        assert len(submits(api)) == 1
    asyncio.run(scenario())


def test_a_refused_recording_keeps_its_own_reason_on_a_full_disk(adapter, monkeypatch):
    from runtime.cloud_service import CloudError
    server, api = adapter
    disk, original = Disk(), api.request
    server._persist_store_state = disk.save

    async def refuse(action, data):
        if action != 'submit':
            return await original(action, data)
        disk.full = True
        raise CloudError('GPU_QUEUE_REJECTED', 409)
    monkeypatch.setattr(api, 'request', refuse)

    async def scenario():
        answer = await native_piano.route(server, '/toy/midi/generate', {'midiUrl': await uploaded(server)}, {})
        assert answer['message'] == 'GPU_QUEUE_REJECTED' and server.store.midi_jobs[0]['state'] == 5
    asyncio.run(scenario())


def test_deleting_a_recording_is_taken_back_and_cancelling_one_is_not(adapter):
    server, api = adapter
    disk = Disk()
    server._persist_store_state = disk.save

    async def scenario():
        jobs = []
        for _ in range(2):
            answer = await native_piano.route(server, '/toy/midi/generate', {'midiUrl': await uploaded(server)}, {})
            jobs.append(answer['data']['jobId'])
        disk.full = True
        with pytest.raises(StoreStateUnavailable):
            await native_piano.route(server, '/toy/midi/deleteJob', {'jobId': jobs[0]}, {})
        assert not any(job.get('hidden') for job in server.store.midi_jobs)
        api.state = 'queued'
        answer = await native_piano.route(server, '/toy/midi/cancelGenerate', {'jobId': jobs[1]}, {})
        assert answer['code'] == 0 and answer['data']['state'] == 4      # it is cancelled there, saved or not
    asyncio.run(scenario())


# --- asked for in a QQ chat ---------------------------------------------------------------------------------------

def piano_chat(tmp_path, monkeypatch, disk, orders):
    async def caps(environment):
        return CAPS

    class API:
        def __init__(self, *args):
            pass

        async def generate(self, kind, data, output, *, receipt_path, validate=None, **kwargs):
            receipt_path.write_text('{}', encoding='utf-8')
            orders.append(kind)
            output.write_bytes(b'mp3')
            return {'task_id': 'task-1', 'piano_meta': META, 'speech': None}
    async def acknowledged(*args):
        pass
    monkeypatch.setattr('runtime.piano.capabilities', caps)
    monkeypatch.setattr('runtime.remote_generation.RemoteGeneration', API)
    monkeypatch.setattr('runtime.gpu_cleanup.acknowledge_result', acknowledged)
    monkeypatch.setattr('runtime.media.music_reply._media_duration_seconds', lambda *a, **k: 30)
    row = dict(letter_id='turn', channel='qq', binding_id=BINDING, delivery_status='DELIVERED', reply_text='好呀')
    rows = [row]
    server = SimpleNamespace(_state_root=lambda: tmp_path, _persist_store_state=disk.save,
                             store=SimpleNamespace(personal_chats=rows))
    return server, rows, row


def recording(tmp_path, monkeypatch, disk, orders):
    server, rows, row = piano_chat(tmp_path, monkeypatch, disk, orders)
    row['piano_input'] = {'source': 'original', 'title': '夜曲', 'mood': '平静', 'seconds': 30}
    return row, chat(rows, disk, piano=lambda r, send: backend.deliver_piano(server, r, send))


def speech(tmp_path, monkeypatch, disk, orders):
    server, rows, row = piano_chat(tmp_path, monkeypatch, disk, orders)
    row.update(speech_script=dict(title='小灯', spoken_text='她慢慢地说。' * 20, continuation_summary=''),
               speech_intent=dict(mode='story', target_seconds=180, continuation=False), speech_delivery_status='PENDING')
    return row, chat(rows, disk, speech=lambda r, send: backend.deliver_speech(server, r, send))


@pytest.mark.parametrize('kind,status', [(recording, 'piano'), (speech, 'speech')])
def test_audio_for_a_chat_that_cannot_be_saved_is_told_once_and_never_ordered(tmp_path, monkeypatch, kind, status):
    async def scenario():
        disk, orders, send = Disk(full=True), [], Send()
        row, service = kind(tmp_path, monkeypatch, disk, orders)
        await connect(service, send)
        assert orders == [] and send.files == [] and row[status + '_status'] == 'FAILED'
        assert len(send.texts) == 1                                     # he hears that it did not work
        disk.full = False
        await connect(service, send)                                    # and a later connection does not order it after all
        assert orders == [] and send.files == [] and len(send.texts) == 1
    asyncio.run(scenario())


@pytest.mark.parametrize('kind,status', [(recording, 'piano'), (speech, 'speech')])
def test_audio_that_is_made_reaches_the_chat_while_nothing_can_be_saved(tmp_path, monkeypatch, kind, status):
    async def scenario():
        orders, send = [], Send()
        row, service = kind(tmp_path, monkeypatch, Disk(fills=lambda: bool(orders)), orders)
        await connect(service, send)
        await connect(service, send)
        assert len(orders) == 1 and len(send.files) == 1
        assert row[status + '_delivery_status'] == 'DELIVERED' and row[status + '_status'] == 'READY'
        assert not any('没能' in text for text in send.texts)
    asyncio.run(scenario())


def cover_service(world, disk):
    world.server._persist_store_state = disk.save
    return chat(world.rows, disk, cover=lambda r, send: cover_delivery.deliver(world.server, r, send))


def test_a_song_for_a_chat_that_cannot_be_saved_is_told_once_and_never_ordered(world):
    row, send, disk = asked_row(world), Send(), Disk(full=True)

    async def scenario():
        service = cover_service(world, disk)
        await connect(service, send)
        disk.full = False
        await connect(service, send)
    asyncio.run(scenario())
    assert world.orders == [] and send.files == [] and len(send.texts) == 1 and row['cover_status'] == 'FAILED'


def test_a_song_that_is_made_reaches_the_chat_while_nothing_can_be_saved(world):
    row, send = asked_row(world), Send()

    async def scenario():
        service = cover_service(world, Disk(fills=lambda: bool(world.orders)))
        await connect(service, send)
        await connect(service, send)
    asyncio.run(scenario())
    assert len(world.orders) == 1 and send.files == ['晴天（翻唱）.mp3']
    assert row['cover_status'] == 'DELIVERED' and row['cover_finished'] is True and len(world.library) == 1


@pytest.mark.parametrize('before_the_order', [True, False])
def test_a_photo_for_a_chat_on_a_full_disk(tmp_path, monkeypatch, before_the_order):
    async def scenario():
        server, row, calls = photo_setup(tmp_path, monkeypatch, failure='none')
        disk = Disk(full=before_the_order, fills=lambda: bool(calls['submits']))
        server._persist_store_state = disk.save

        async def memory(*args):
            pass
        monkeypatch.setattr('runtime.image_understanding.commit_image_memory', memory)
        row.update(channel='qq', binding_id=BINDING, content='看看你', reply_text='给你看', delivery_status='DELIVERED')
        send = Send()
        service = chat([row], disk, photo=lambda r, sender: backend.deliver_photo(server, r, sender))
        service._schedule_photo(row, send)
        await asyncio.gather(*service.photo_tasks.values())
        if before_the_order:
            assert calls['submits'] == [] and send.images == [] and row.get('image_status') != 'COMPLETED'
        else:
            assert len(calls['submits']) == 1 and len(send.images) == 1
            assert row['image_delivery_status'] == 'DELIVERED' and row['image_status'] == 'COMPLETED'
    asyncio.run(scenario())


def test_a_photo_made_before_the_connection_broke_is_sent_after_it_on_a_full_disk(tmp_path, monkeypatch):
    async def nothing(*args, **kwargs):
        pass
    monkeypatch.setattr('runtime.image_understanding.commit_image_memory', nothing)
    monkeypatch.setattr('runtime.image_reply.is_companion_image', lambda row: True)
    row = dict(letter_id='turn', channel='qq', binding_id=BINDING, content='看看你', reply_text='给你看', reply_mode='future_im',
               delivery_status='MEDIA_PENDING', image_status='COMPLETED', prepared_image='made.png')
    disk, send = Disk(full=True), Send()
    server = SimpleNamespace(_persist_store_state=disk.save, _state_root=lambda: tmp_path,
                             video_reply_settings_store=SimpleNamespace(image_snapshot=lambda: {'enabled': True}))
    monkeypatch.setattr('runtime.image_reply.secondary_photo_allowed', lambda row: True)
    asyncio.run(connect(chat([row], disk, photo=lambda r, sender: backend.deliver_photo(server, r, sender)), send))
    assert send.images == ['made.png'] and send.texts == [] and row['image_delivery_status'] == 'DELIVERED'


@pytest.mark.parametrize('server_planned', [False, True])
def test_a_photo_already_ordered_is_fetched_again_on_a_full_disk(tmp_path, monkeypatch, server_planned):
    async def scenario():
        server, row, calls = photo_setup(tmp_path, monkeypatch, failure='download')      # the first download breaks off
        base = remote_generation.RemoteGeneration

        class Cloud(base):
            async def request(self, action, data):
                answer = await super().request(action, data)
                if action == 'capabilities':
                    return {**answer, 'server_media_planning': server_planned}
                plan = dict(photo_type='snapshot', room='none', time_of_day='night')
                return {**answer, 'media_plan': plan} if server_planned else answer
        monkeypatch.setattr(remote_generation, 'RemoteGeneration', Cloud)
        disk = Disk()
        server._persist_store_state = disk.save
        await image_reply._prepare_once(server, row, 'photo', 'Okay', channel='qq')
        assert row['image_status'] == 'RETRY_PENDING' and len(calls['submits']) == 1
        disk.full, row['image_retry_at'] = True, 0
        await image_reply._prepare_once(server, row, 'photo', 'Okay', channel='qq')
        assert row['image_status'] == 'COMPLETED' and len(calls['submits']) == 1
    asyncio.run(scenario())


def test_her_voice_after_a_text_is_sent_once_it_is_made(tmp_path, monkeypatch):
    rendered = []

    async def render(server, text, path, **kwargs):
        rendered.append(text)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'RIFF')
        return {'duration_seconds': 3}
    monkeypatch.setattr(backend, 'prepare_chat_audio', render)

    def voice(disk):
        row = dict(letter_id='turn', channel='qq', binding_id=BINDING, delivery_status='DELIVERED', reply_text='晚安',
                   default_voice_status='PENDING', delivery_receipt=dict(
                       confirmed=True, text_sha256=hashlib.sha256('晚安'.encode()).hexdigest()))
        server = SimpleNamespace(_state_root=lambda: tmp_path, _persist_store_state=disk.save)
        send, service = Send(), chat([row], disk, default_voice=lambda r, s: backend.deliver_default_voice(server, r, s))
        asyncio.run(connect(service, send))
        return row, send
    row, send = voice(Disk(full=True))
    assert rendered == [] and send.voices == []
    row, send = voice(Disk(fills=lambda: bool(rendered)))
    assert rendered == ['晚安'] and len(send.voices) == 1 and row['default_voice_status'] == 'DELIVERED'


# --- letters ------------------------------------------------------------------------------------------------------

def managed(mode, contexts):
    from letter_triage import TriageResult
    return TriageResult('normal', mode, 'asked_for', 'completed', True, music_contexts=contexts)


@pytest.mark.parametrize('kind', ['photo', 'voice', 'song', 'cover', 'voice and song', 'video', 'song video'])
def test_a_letter_that_cannot_be_saved_leaves_no_order_behind(server, monkeypatch, tmp_path, kind):
    every = ('voice_reply', 'singing_video', 'voice_song_video')
    video = kind in {'video', 'song video'}
    monkeypatch.setattr(server, 'video_reply_settings_store', SimpleNamespace(
        routes_snapshot=lambda: dict.fromkeys(every, True), videos_snapshot=lambda: dict.fromkeys(every, video),
        routes_configured=lambda: kind != 'photo', saved_tier=lambda: None,
        image_snapshot=lambda: {'enabled': kind == 'photo', 'resolution': '1K'}))
    monkeypatch.setattr(server, '_route_readiness', lambda *args, **kwargs: dict.fromkeys(every, True))
    monkeypatch.setattr(server, '_local_data_root', lambda *args: tmp_path)
    monkeypatch.setenv('OLIVIA_GPU_ROUTE', 'remote')
    mode, contexts = {'voice': ('voice_reply', ('explicit_voice_reply_request',)),
                      'voice and song': ('voice_song_video', ('explicit_voice_and_song_request',)),
                      'video': ('voice_reply', ('explicit_video_reply_request',))}.get(kind, ('text_letter', ()))

    async def classify(content, routes):
        return managed(mode, contexts)
    monkeypatch.setattr(server, '_classify_managed_route', classify)
    material = {'song': {'original_output': 'audio'}, 'song video': {'original_output': 'video'}}.get(kind, {})
    if kind == 'cover':
        import wave
        source = tmp_path / 'cover-inputs' / ('a' * 32) / 'source.wav'
        source.parent.mkdir(parents=True)
        with wave.open(str(source), 'wb') as audio:
            audio.setnchannels(1), audio.setsampwidth(2), audio.setframerate(8000), audio.writeframes(b'\0' * 1600)
        material = {'cover_source_id': 'a' * 32}
    jobs = []
    monkeypatch.setattr(server, '_schedule_reply_job', lambda letter_id, *args, **kwargs: jobs.append(letter_id))
    body = {'content': '给我一个' + kind, 'material': material, 'request_id': 'once'}
    original = server._atomic_write_store_file

    def full_disk(path, data):
        raise StoreStateUnavailable(StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    status, answer = send_letter(server, body)
    assert status == 503 and answer['data']['error_code'] == 'STORE_STATE_UNAVAILABLE'
    assert server.store.letters == [] and server.store.request_keys == {} and jobs == []
    monkeypatch.setattr(server, '_atomic_write_store_file', original)
    upkeep(server)
    assert jobs == [] and read(tmp_path / 'state.json')['letters'] == []
    status, answer = send_letter(server, body)                            # he sends it again: one order
    assert answer['code'] == 0 and len(jobs) == 1 and len(server.store.letters) == 1


@pytest.fixture
def media(server, monkeypatch, tmp_path):
    """A finished letter whose voice, song or video is still to be made by a synthetic cloud."""
    rendered = []

    def render(name):
        def run(*args, **kwargs):
            output = next(value for value in args if isinstance(value, Path))
            output.write_bytes(b'made')
            rendered.append(name)
            return {'duration_seconds': 12.0}
        return run
    monkeypatch.setenv('OLIVIA_GPU_ROUTE', 'remote')
    monkeypatch.setenv('OLIVIA_GPU_API_URL', 'http://127.0.0.1:9')
    monkeypatch.setenv('OLIVIA_GPU_API_KEY', 'synthetic-only')
    monkeypatch.setattr(server, '_local_data_root', lambda *args: tmp_path)
    monkeypatch.setattr(server, 'daily_life_runtime', None)
    monkeypatch.setattr(server, '_media_waits_for_save', False, raising=False)
    monkeypatch.setattr(server, 'render_reply_audio', render('voice'))
    monkeypatch.setattr(server, 'render_reply_video', render('video'))
    monkeypatch.setattr(server, 'render_musical_reply', render('song'))
    for name in ('media_semaphore', 'video_media_semaphore'):
        monkeypatch.setattr(server, name, asyncio.Semaphore(1))
    server.media_jobs.clear()
    return rendered


def finished_letter(mode, video):
    text = '好，我慢慢念给你听。'
    return {'letter_id': 'finished', 'content': '念给我听', 'reply_text': text, 'reply_mode': mode,
            'private_world_reply_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'reply_video_enabled': video, 'video_reply_enabled': True, 'letter_status': 'COMPLETED',
            'media_status': 'PENDING', 'reply_not_before': 0.0, 'created_at': 1, 'reply_revision': 1,
            'private_world_delivery_id': 'finished:1'}


KINDS = [('voice_reply', False, ['voice']), ('singing_video', False, ['song']), ('singing_video', True, ['song']),
         ('voice_song_video', False, ['voice', 'song']), ('voice_reply', True, ['video'])]


@pytest.mark.parametrize('mode,video,made', KINDS)
def test_media_of_a_letter_is_ordered_only_once_its_start_is_saved(server, media, monkeypatch, mode, video, made):
    letter = finished_letter(mode, video)
    server.store.letters[:] = [letter]
    original, full = server._atomic_write_store_file, [True]

    def disk(path, data):
        if full[0]:
            raise StoreStateUnavailable(StoreStateUnavailable.code)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', disk)
    asyncio.run(server._render_media_job('finished', letter['content'], letter['reply_text'], mode))
    assert media == [] and letter['media_status'] == 'PENDING'            # nothing ordered, and it still waits
    full[0] = False
    upkeep(server, 1)
    assert media == made and letter['media_status'] == 'COMPLETED'        # room again: made once, without a restart


@pytest.mark.parametrize('mode,video,made', KINDS)
def test_media_that_is_made_is_shown_while_nothing_can_be_saved(server, media, monkeypatch, tmp_path, mode, video, made):
    letter = finished_letter(mode, video)
    server.store.letters[:] = [letter]
    original, room, told = server._atomic_write_store_file, [False], []
    monkeypatch.setattr(server, '_sync_media_delivery_world', lambda letter: told.append(room[0]))

    def disk(path, data):
        if media and not room[0]:
            raise StoreStateUnavailable(StoreStateUnavailable.code)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', disk)
    asyncio.run(server._render_media_job('finished', letter['content'], letter['reply_text'], mode))
    assert media == made and letter['media_status'] == 'COMPLETED' and letter['media_error_code'] is None
    assert letter.get('reply_video_url' if video else 'reply_song_url' if mode == 'voice_song_video' else 'reply_audio_url')
    room[0] = True
    upkeep(server, .5)
    [saved] = read(tmp_path / 'state.json')['letters']
    assert saved['media_status'] == 'COMPLETED' and media == made         # saved later, not made again
    assert told and all(told)                                             # her world hears of it once it is saved


def test_a_photo_of_a_letter_that_could_not_be_started_is_started_once_there_is_room(server, monkeypatch):
    """Only the first save of the photo itself fails."""
    letter = {**finished_letter('text_letter', False), 'media_status': 'NOT_REQUESTED',
              'image_reply_settings': {'enabled': True, 'resolution': '1K'}}
    server.store.letters[:] = [letter]
    original, full, photos = server._atomic_write_store_file, [True], []

    def disk(path, data):
        if full[0]:
            raise StoreStateUnavailable(StoreStateUnavailable.code)
        original(path, data)

    async def order(server, row, content, text, **kwargs):
        row['image_status'] = 'PLANNING'
        await image_reply._save_started(server, row)
        photos.append(row['letter_id'])
        row['image_status'] = 'COMPLETED'
    monkeypatch.setattr(server, '_media_waits_for_save', False)
    monkeypatch.setattr(server, '_atomic_write_store_file', disk)
    monkeypatch.setattr(image_reply, 'secondary_photo_allowed', lambda row: True)
    monkeypatch.setattr(image_reply, '_prepare_once', order)

    async def scenario():
        image_reply.schedule(server, letter)
        await asyncio.sleep(.1)
        assert photos == []
        full[0] = False
        task = asyncio.create_task(server._store_upkeep_loop(.05))
        await asyncio.sleep(.5)
        task.cancel()
    asyncio.run(scenario())
    assert photos == ['finished']


def test_a_letter_written_while_the_disk_filled_gets_its_voice_and_photo_once_there_is_room(server, media, monkeypatch):
    from reply_pipeline import PipelineResult, ReplyState
    letter = {**finished_letter('voice_reply', False), 'letter_status': 'PENDING', 'reply_text': '',
              'image_reply_settings': {'enabled': True, 'resolution': '1K'}, 'reply_routes': {'voice_reply': True},
              'route_preflight': managed('voice_reply', ('explicit_voice_reply_request',)).to_dict()}
    server.store.letters[:] = [letter]
    original, full, photos = server._atomic_write_store_file, [False], []

    def disk(path, data):
        if full[0]:
            raise StoreStateUnavailable(StoreStateUnavailable.code)
        original(path, data)

    async def write(*args, **kwargs):
        full[0] = True                                                    # while she writes
        return PipelineResult('finished', ReplyState.COMPLETED, text='好，我慢慢念给你听。')

    async def order(server, row, content, text, **kwargs):                # the first save of a photo, then its order
        row['image_status'] = 'PLANNING'
        await image_reply._save_started(server, row)
        photos.append(row['letter_id'])
        row['image_status'] = 'COMPLETED'
    monkeypatch.setattr(server, '_atomic_write_store_file', disk)
    monkeypatch.setattr(server, '_run_reply_pipeline_for_letter', write)
    monkeypatch.setattr(image_reply, 'secondary_photo_allowed', lambda row: True)
    monkeypatch.setattr(image_reply, '_prepare_once', order)

    async def scenario():
        assert await server.generate_reply('finished', letter['content']) is True
        await asyncio.sleep(.2)
        assert letter['letter_status'] == 'COMPLETED' and letter['reply_text'] and media == photos == []
        full[0] = False
        task = asyncio.create_task(server._store_upkeep_loop(.05))
        await asyncio.sleep(1)
        task.cancel()
    asyncio.run(scenario())
    assert media == ['voice'] and photos == ['finished']                  # each made once, without a restart
    assert letter['media_status'] == letter['image_status'] == 'COMPLETED'


@pytest.mark.parametrize('before_the_order', [True, False])
def test_the_photo_of_a_letter_on_a_full_disk(tmp_path, monkeypatch, before_the_order):
    async def scenario():
        server, row, calls = photo_setup(tmp_path, monkeypatch, failure='none')
        disk = Disk(fills=lambda: bool(calls['plans'] if before_the_order else calls['submits']))
        server._persist_store_state = disk.save
        await image_reply.prepare(server, row, 'photo', 'Okay')
        assert row['image_status'] == ('FAILED' if before_the_order else 'COMPLETED')
        assert len(calls['submits']) == (0 if before_the_order else 1)
        disk.fills = None
        await image_reply.prepare(server, row, 'photo', 'Okay')
        assert len(calls['submits']) == (0 if before_the_order else 1)
    asyncio.run(scenario())


def test_an_order_whose_receipt_cannot_be_renewed_is_waited_for(tmp_path, monkeypatch):
    """The receipt written before the order already names it."""
    original, seen = Path.write_text, []

    def write_text(self, text, *args, **kwargs):
        if '"task_id"' in text:
            raise OSError(28, 'No space left on device')
        return original(self, text, *args, **kwargs)
    monkeypatch.setattr(Path, 'write_text', write_text)

    class Cloud(remote_generation.RemoteGeneration):
        async def request(self, action, data):
            if action == 'capabilities':
                return {'kinds': ['cover'], 'shared_assets': []}
            assert action == 'submit'
            seen.append(data['request_id'])
            return {'task_id': 'task-1', 'status': 'succeeded'}

        async def _download(self, task, output, *, validate=None):
            output.write_bytes(b'made')
            return task

    async def scenario():
        cloud = Cloud('http://127.0.0.1:9', 'synthetic-only')
        for _ in range(2):                                                # the second time as after a restart
            task = await cloud.generate('cover', {'a': 1}, tmp_path / 'song.wav', receipt_path=tmp_path / 'receipt.json')
            assert task['task_id'] == 'task-1'
    asyncio.run(scenario())
    assert len(seen) == 2 and len(set(seen)) == 1                         # the same order, asked for by its number


# --- routes that order nothing ------------------------------------------------------------------------------------

def test_a_letter_sent_again_is_answered_as_sent(server, monkeypatch, tmp_path):
    monkeypatch.setattr(server, '_schedule_reply_job', lambda *args, **kwargs: None)
    failed = {'letter_id': 'old', 'content': '写给你', 'letter_status': 'FAILED', 'reply_mode': 'text_letter',
              'created_at': 1, 'error_code': 'LLM_INTERRUPTED'}
    server.store.letters[:] = [failed]
    original, writes = server._atomic_write_store_file, []

    def fills_after_the_new_letter(path, data):
        if path.name == 'state.json':
            writes.append(1)
            if len(writes) > 1:
                raise StoreStateUnavailable(StoreStateUnavailable.code)
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', fills_after_the_new_letter)
    status, answer = send_letter(server, {'letter_id': 'old'}, '/toy/letter/resend')
    assert status == 200 and answer['code'] == 0
    assert failed['superseded_by'] == answer['data']['letter_id'] == server.store.letters[0]['letter_id']


def test_a_photo_not_noted_as_seen_is_unchanged(server, monkeypatch, tmp_path):
    name = 'photo-' + 'a' * 32 + '.png'
    letter = {'letter_id': 'with-photo', 'content': '', 'reply_text': '给你', 'letter_status': 'COMPLETED',
              'image_status': 'COMPLETED', 'reply_image_url': 'http://127.0.0.1/toy/media/' + name,
              'image_world_status': 'WAITING'}
    server.store.letters[:] = [letter]
    monkeypatch.setattr('original_client_letter_contract._published', lambda row, now: True)

    def full_disk(path, data):
        raise StoreStateUnavailable(StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    before = dict(letter)
    with pytest.raises(StoreStateUnavailable):
        asyncio.run(server.route('POST', '/toy/image/ack', {'filename': name}, {}, companion_confirmed=True))
    assert letter == before


def test_a_relationship_route_changed_in_its_ledger_is_answered_as_changed(server, monkeypatch):
    changed = []
    monkeypatch.setattr('runtime.relationship_lite.ledger', lambda module: None)
    monkeypatch.setattr('runtime.relationship_lite.change_route', lambda target, route, version: changed.append(route))
    monkeypatch.setattr('runtime.relationship_lite.details', lambda module: {'route': changed[-1]})

    def full_disk(path, data):
        raise StoreStateUnavailable(StoreStateUnavailable.code)
    monkeypatch.setattr(server, '_atomic_write_store_file', full_disk)
    server.store.settings['kept'] = 1
    answer = asyncio.run(server.route('POST', '/toy/relationship/route', {'route': 'friend', 'version': 1}, {},
                                      companion_confirmed=True))
    assert answer['code'] == 0 and answer['data'] == {'route': 'friend'}


def test_an_outfit_the_cloud_already_changed_is_answered_as_changed(server, monkeypatch):
    class Cloud:
        def __init__(self, *args):
            pass

        async def request(self, action, body):
            return {'wardrobe_styles': [], 'action': action}

    def full_disk(*args):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr('runtime.remote_generation.RemoteGeneration', Cloud)
    monkeypatch.setattr('runtime.image_assets.save_wardrobe_catalog', full_disk)
    monkeypatch.setattr(server, 'diary_store', None)
    answer = asyncio.run(server.route('POST', '/toy/world/wardrobe', {'request_id': 'r', 'look_id': 'l'}, {},
                                      companion_confirmed=True))
    assert answer['code'] == 0 and answer['data']['action'] == 'wardrobe_pin'


def test_a_missed_call_is_missed_and_a_finished_one_is_reported_again():
    from runtime.call.store import record_call, record_missed
    disk = Disk(full=True)
    server = SimpleNamespace(store=SimpleNamespace(calls=[]), _persist_store_state=disk.save)
    assert record_missed(server, 'bathing')['missed'] is True and len(server.store.calls) == 1
    report = {'call_id': 'call-1234', 'seconds': 60, 'transcript': [{'role': 'user', 'text': '喂'}]}
    with pytest.raises(StoreStateUnavailable):
        record_call(server, report)
    assert record_call(server, report)['call_id'] == 'call-1234'          # the page's second report: the same row
    assert len(server.store.calls) == 2


# --- messages that come while nothing can be saved ----------------------------------------------------------------

@pytest.fixture
def qq(tmp_path, monkeypatch):
    """A real QQ connection and a synthetic writer. ``say`` sends messages, ``run`` plays a scenario against it."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer
    from tests.http.test_qq_durable_intake import TOKEN, acknowledge, event, login
    import local_server
    chat = SimpleNamespace(disk=Disk(), asked=[], replies=[], logs=[], connections=[], pauses=[.05] * 1000, wrote=None)
    chat.server = SimpleNamespace(
        store=local_server.Store(), _state_root=lambda: tmp_path, _require_store_state_available=lambda: None,
        _persist_store_state=lambda: chat.disk.save(), _safe_log=lambda name, **fields: chat.logs.append(name))
    chat.rows = chat.server.store.personal_chats

    async def generate(server, message, row):
        from runtime.personal_chat.service import TURN_IS_CURRENT
        if not TURN_IS_CURRENT.get()():
            return None                                                   # as the pipeline does, before any model call
        chat.asked.append(message.text)
        if chat.wrote:
            chat.wrote()
        return '都看到啦'

    async def commit(server, row):
        pass
    monkeypatch.setattr(backend, 'generate', generate)
    monkeypatch.setattr(backend, 'commit', commit)
    monkeypatch.setattr(backend, 'selected_channels', lambda server: {'qq'})
    monkeypatch.setattr(backend, '_unsaved_pauses', lambda: iter(chat.pauses), raising=False)
    monkeypatch.setenv('OLIVIA_PERSONAL_QQ_TOKEN', TOKEN)

    def run(scenario):
        async def play():
            finished = asyncio.get_running_loop().create_future()

            async def socket(request):
                ws = web.WebSocketResponse()
                await ws.prepare(request)
                chat.connections.append(1)
                await login(ws)

                async def say(number, text, sent_at=None):
                    await ws.send_json({**event(number, text), **({'time': sent_at} if sent_at else {})})

                async def answered():
                    chat.replies.append(await acknowledge(ws))
                try:
                    if len(chat.connections) == 1:
                        await scenario(say, answered)
                        finished.set_result(None)
                    async for _ in ws:
                        pass
                except BaseException as exc:
                    if not finished.done():
                        finished.set_exception(exc)
                    raise
                return ws
            onebot = web.Application()
            onebot.router.add_get('/', socket)
            async with TestServer(onebot) as transport:
                config = tmp_path / 'channels.json'
                url = str(transport.make_url('/')).replace('http', 'ws', 1).replace('localhost', '127.0.0.1')
                config.write_text(json.dumps({'qq': {'url': url, 'account': '100', 'owner': '200'}}))
                monkeypatch.setenv('OLIVIA_PERSONAL_CHAT_CONFIG', str(config))
                app = web.Application()
                backend.install_personal_chat(app, chat.server)
                runner = web.AppRunner(app)
                await runner.setup()
                try:
                    await asyncio.wait_for(asyncio.shield(finished), 30)
                    await asyncio.sleep(.2)                               # nothing more may be written or sent
                finally:
                    await runner.cleanup()
        asyncio.run(play())
    chat.run = run
    return chat


@pytest.mark.parametrize('seconds_apart', [None, 5, 14])
def test_messages_that_come_on_a_full_disk_are_all_answered_when_there_is_room(qq, seconds_apart):
    import time
    qq.disk.full = True
    start = int(time.time()) - 60

    async def scenario(say, answered):
        for number in (1, 2, 3):
            await say(number, f'第{number}句', start + number * seconds_apart if seconds_apart else None)
            await asyncio.sleep(.05)
        await asyncio.sleep(3)                                            # past the window in which messages are merged
        assert qq.asked == []
        qq.disk.full = False
        await answered()
    qq.run(scenario)
    assert len(qq.connections) == 1 and len(qq.replies) == 1
    assert qq.asked == ['第1句\n第2句\n第3句']                            # one answer to all of them, written once
    assert [key for row in qq.rows for key in row['source_messages']][:3] == ['1', '2', '3']
    assert not any(row.get('skip_reason') == 'STALE_REPLY' for row in qq.rows)
    assert 'personal_chat_intake_unsaved' in qq.logs


def test_a_waiting_message_is_answered_as_soon_as_a_new_one_can_be_saved(qq):
    qq.disk.full, qq.pauses = True, [3600]

    async def scenario(say, answered):
        await say(1, '在吗')
        await asyncio.sleep(3)
        qq.disk.full = False
        await say(2, '硬盘清好了')
        await answered()
    qq.run(scenario)
    assert qq.asked == ['在吗\n硬盘清好了'] and len(qq.replies) == 1


def test_a_full_disk_is_asked_less_and_less_often():
    from itertools import islice
    assert list(islice(backend._unsaved_pauses(), 8)) == [10, 20, 40, 80, 160, 300, 300, 300]


def test_a_message_whose_answer_could_not_be_started_is_answered_later(qq):
    """The message was saved, the start of the answer was not."""
    qq.disk.fills = lambda: any(row['delivery_status'] == 'GENERATING' for row in qq.rows)

    async def scenario(say, answered):
        await say(1, '在吗')
        await asyncio.sleep(3)
        assert qq.asked == [] and qq.rows[0]['delivery_status'] == 'RECEIVED'
        qq.disk.fills = None
        await answered()
    qq.run(scenario)
    assert qq.asked == ['在吗'] and len(qq.replies) == 1 and qq.rows[0]['generation_attempts'] == 1


@pytest.mark.parametrize('from_status', ['GENERATED', 'SENDING', 'DELIVERED'])
def test_an_answer_that_is_written_is_sent_once_on_a_full_disk(qq, from_status):
    """Whichever of the saves after the writing is the first to fail."""
    later = ['GENERATED', 'SENDING', 'DELIVERED']
    qq.disk.fills = lambda: bool(qq.asked) and qq.rows[0]['delivery_status'] in later[later.index(from_status):]

    async def scenario(say, answered):
        await say(1, '在吗')
        await answered()
    qq.run(scenario)
    assert qq.asked == ['在吗'] and len(qq.replies) == 1 and qq.rows[0]['delivery_status'] == 'DELIVERED'


# --- what a killed program leaves behind --------------------------------------------------------------------------

def aged(path, seconds):
    import os
    import time
    path.write_bytes(b'half a store')
    os.utime(path, (time.time() - seconds, time.time() - seconds))
    return path


def test_half_written_copies_of_the_store_are_removed_at_the_start(server, tmp_path):
    gone = [aged(tmp_path / name, 60) for name in ('.state.json.a1b2c3d4.tmp', '.state.json.bak.abcdef_9.tmp')]
    fresh = aged(tmp_path / '.state.json.zzzzzzzz.tmp', 0)                 # somebody is writing this one
    others = [aged(tmp_path / name, 60) for name in (
        'state.json', 'state.json.bak', '.state.json.tmp', '.state.json.notes-by-me.tmp', '.state.json.a1b2c3d4.tmp.txt',
        '.personal-chat-status.json.a1b2c3d4.tmp', 'mine.tmp', '.other.json.a1b2c3d4.tmp')]
    (tmp_path / '.state.json.folder__.tmp').mkdir()
    server._clear_store_leftovers(tmp_path)
    assert not any(path.exists() for path in gone)
    assert fresh.is_file() and all(path.is_file() for path in others) and (tmp_path / '.state.json.folder__.tmp').is_dir()
    server._clear_store_leftovers(None)
    server._clear_store_leftovers(tmp_path / 'not there')


def test_a_copy_that_is_open_or_left_a_moment_ago_goes_a_minute_after_the_start(server, tmp_path):
    import os
    import sys
    server.store.settings['kept'] = 1
    server._persist_store_state()
    left = aged(tmp_path / '.state.json.a1b2c3d4.tmp', 0)
    server._load_store_state()
    assert left.is_file()
    os.utime(left, (1, 1))
    if sys.platform == 'win32':
        with left.open('rb+'):
            server._clear_store_leftovers(tmp_path)
            assert left.is_file()                                         # in use: left alone, and no error
    upkeep(server)
    assert not left.exists() and read(tmp_path / 'state.json')['settings'] == {'kept': 1}


@pytest.mark.parametrize('backup', [None, b'{broken'])
def test_a_left_copy_stays_while_the_store_itself_cannot_be_read(server, tmp_path, monkeypatch, backup):
    """It may be the only whole copy there is."""
    (tmp_path / 'state.json').write_bytes(b'{broken')
    if backup:
        (tmp_path / 'state.json.bak').write_bytes(backup)
    left = aged(tmp_path / '.state.json.a1b2c3d4.tmp', 60)
    monkeypatch.setattr(server, '_store_file_read', False, raising=False)
    server._load_store_state()
    upkeep(server)
    assert left.read_bytes() == b'half a store'


def test_a_left_copy_stays_when_the_older_backup_was_read(server, tmp_path):
    server.store.settings['kept'] = 1
    server._persist_store_state()
    (tmp_path / 'state.json').write_bytes(b'{broken')
    left = aged(tmp_path / '.state.json.a1b2c3d4.tmp', 60)
    server._load_store_state()
    assert server.store.settings == {'kept': 1} and left.is_file()


def test_a_left_copy_goes_before_the_first_save_once_the_store_is_read(server, tmp_path, monkeypatch):
    server.store.settings['kept'] = 1
    server.store.letters[:] = [{'letter_id': 'cut-off', 'content': '写给你', 'letter_status': 'PROCESSING'}]
    server._persist_store_state()
    left, original, seen = aged(tmp_path / '.state.json.a1b2c3d4.tmp', 60), server._atomic_write_store_file, []

    def write(path, data):
        seen.append(left.exists())
        original(path, data)
    monkeypatch.setattr(server, '_atomic_write_store_file', write)
    server._load_store_state()                                            # it saves the letter as interrupted
    assert seen and not any(seen) and server.store.settings == {'kept': 1}
