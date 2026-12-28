"""Independent GPU task protocol with bounded, idempotent restart recovery."""
import json
import re
import asyncio
import hashlib
from pathlib import Path
import tempfile
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Callable
from runtime.tls import client_tls_context as gpu_tls_context
from urllib.parse import urlsplit
from aiohttp import ClientSession, ClientTimeout, ClientError, ClientSSLError, ClientConnectorError, TCPConnector
from runtime import contact_context
from runtime.cloud_service import endpoint, CloudError
from runtime.official_endpoints import canonical_api_origin
from runtime import ui_language


def connection_error(exc):
    if isinstance(exc, ClientSSLError): return CloudError('GPU_TLS_FAILED')
    if isinstance(exc, TimeoutError): return CloudError('GPU_CONNECTION_TIMEOUT')
    if isinstance(exc, ClientConnectorError): return CloudError('GPU_CONNECT_FAILED')
    return CloudError('GPU_CONNECTION_FAILED')


NIGHT_POLL_SECONDS = 30  # a task held for the night batch is checked every half minute
OUTAGE_POLL_SECONDS = 60  # a long wait that lost the service looks again every minute, for as long as it waits


# A busy answer (429) to a status read is the service being loaded, not the task failing: a task that is running and
# already ordered is read again with backoff for up to half an hour of such answers.
STATUS_BUSY_SECONDS = 1800


@dataclass(frozen=True)
class LaneWait:
    """How long a background order waits for the account's lane; ``cancelled()`` is checked before each retry."""
    seconds: float = 1200
    cancelled: Callable[[], bool] = lambda: False


# The media service runs one task per lane per account and answers a second one 429. A background order (a cover made
# in chat) sets a LaneWait and retries its submission until the lane frees. Orders that set nothing fail at once, as
# before.
LANE_WAIT: ContextVar = ContextVar('remote_generation_lane_wait', default=None)


def _transient(exc) -> bool:
    """The service could not be reached or answered with a passing server error; the order itself is unknown."""
    return (exc.code in ('GPU_CONNECT_FAILED', 'GPU_CONNECTION_TIMEOUT', 'GPU_CONNECTION_FAILED')
            or exc.code == 'GPU_REQUEST_FAILED' and exc.status in (502, 503, 504))


class RemoteGeneration:
    def __init__(self, url='', token=''):
        self.url = canonical_api_origin(endpoint(url)) if url else ''
        self.token = token

    async def request(self, action, data):
        if not self.url or not self.token:
            raise CloudError('GPU_NOT_CONFIGURED', 503)
        headers = {'Authorization': 'Bearer ' + self.token, 'Accept': 'application/json'}
        # Old installations require exactly four photo-plan fields. Negotiate
        # wardrobe metadata on every read/replay, including existing orders.
        headers['X-Olivia-Wardrobe-Protocol'] = 'daily-v2'
        from .wardrobe import CLOUD_CATALOG_PROTOCOL
        # Keep v2 metadata working against servers that predate this catalog.
        headers['X-Olivia-Wardrobe-Catalog'] = CLOUD_CATALOG_PROTOCOL
        # Clients up to 2.2.13 fail a whole QQ turn when her current moment is offered as a
        # video, so the service announces moment videos only to clients that say they can take one.
        headers['X-Olivia-Daily-Video-Moment'] = '1'
        headers['X-Olivia-Piano'] = '1'
        # Her doodles come back as a photo of type 'doodle', which releases before 2.5.0 refuse (2026-10-24).
        headers['X-Olivia-Doodle'] = '1'
        headers.update(ui_language.headers())
        headers.update(contact_context.headers())
        payload = None
        if action == 'submit':
            if set(data) != {'request_id', 'kind', 'input'} or data['kind'] not in ('tts', 'cover', 'image', 'video', 'original', 'lipsync', 'separate', 'cover_video', 'original_video', 'daily_video', 'piano') or not isinstance(data['input'], dict):
                raise CloudError('GPU_REQUEST_INVALID', 400)
            if data['kind'] == 'piano':
                from runtime.piano import validate_input
                try:
                    validate_input(data['input'])
                except ValueError:
                    raise CloudError('GPU_REQUEST_INVALID', 400) from None
            if data['kind'] == 'daily_video':
                from runtime.personal_chat.daily_video import validate_input
                try:
                    validate_input(data['input'])
                except ValueError:
                    raise CloudError('GPU_REQUEST_INVALID', 400) from None
            if not isinstance(data['request_id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,80}', data['request_id']):
                raise CloudError('GPU_REQUEST_INVALID', 400)
            options = data['input'].get('cover_options')
            yue2 = data['kind'] in ('cover', 'cover_video') and isinstance(options, dict) and options.get('engine') == 'yue2'
            if yue2 and not await self._sings_covers():
                # A service that predates YuE2 covers rejects the new options; it makes the voice-swap cover.
                from runtime.media.cover_options import without_engine
                data = {**data, 'input': {**data['input'], 'cover_options': without_engine(options)}}
                yue2 = False
            payload = data
            headers['Idempotency-Key'] = data['request_id']
            headers['X-Olivia-Max-Charge-Cents'] = str(121 if data['kind'] == 'image' else 500 if data['kind'] in ('video', 'lipsync', 'cover_video', 'original_video', 'daily_video') else 300 if data['kind'] == 'original' or yue2 and data['kind'] == 'cover' else 100)
            if data['kind'] == 'piano':
                from runtime.piano import capability
                caps = capability(await self.request('capabilities', {}))
                if (not caps or data['input']['seconds'] > caps['max_seconds']
                        or data['input']['source'] == 'original' and not caps['original']):
                    raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
                headers['X-Olivia-Max-Charge-Cents'] = str(max(span[1] for span in caps['price_ranges_cents'].values()))
            path, method = '/v1/tasks', 'POST'
        elif action == 'capabilities' and data == {}:
            path, method = '/v1/capabilities', 'GET'
        elif action == 'wardrobe_get' and data == {}:
            path, method = '/v1/wardrobe', 'GET'
        elif action == 'wardrobe_set':
            from runtime.wardrobe import valid_style_id
            if (not isinstance(data,dict) or set(data)!={'request_id','style_id'}
                    or not isinstance(data['request_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,255}',data['request_id'])
                    or not valid_style_id(data['style_id'])):
                raise CloudError('GPU_REQUEST_INVALID',400)
            payload=data
            path, method = '/v1/wardrobe', 'POST'
        elif action == 'wardrobe_buy':
            from runtime.wardrobe import valid_look_id
            if (not isinstance(data,dict) or set(data)!={'request_id','look_id','max_charge_cents'}
                    or not isinstance(data['request_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,255}',data['request_id'])
                    or not valid_look_id(data['look_id'])
                    or type(data['max_charge_cents']) is not int or data['max_charge_cents'] not in (0,500)):
                raise CloudError('GPU_REQUEST_INVALID',400)
            payload=data
            path, method = '/v1/wardrobe', 'POST'
        elif action == 'wardrobe_pin':
            # He picks the exact look she wears; it must be one he owns.
            from runtime.wardrobe import valid_look_id
            if (not isinstance(data,dict) or set(data)!={'request_id','look_id'}
                    or not isinstance(data['request_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,255}',data['request_id'])
                    or not valid_look_id(data['look_id'])):
                raise CloudError('GPU_REQUEST_INVALID',400)
            payload=data
            path, method = '/v1/wardrobe', 'POST'
        elif action == 'gifts_get' and data == {}:
            path, method = '/v1/gifts', 'GET'
        elif action == 'gifts_buy':
            if not isinstance(data, dict) or set(data) != {'item'} or not isinstance(data['item'], str) \
                    or not re.fullmatch(r'[a-z0-9-]{3,40}', data['item']):
                raise CloudError('GPU_REQUEST_INVALID', 400)
            payload = data
            path, method = '/v1/gifts', 'POST'
        elif action == 'pets_get' and data == {}:
            path, method = '/v1/pets', 'GET'
        elif action == 'pets_post':
            from runtime.pets import validate_request
            try:
                payload = validate_request(data)
            except ValueError:
                raise CloudError('GPU_REQUEST_INVALID', 400) from None
            path, method = '/v1/pets', 'POST'
        elif action in ('billing_prices', 'billing_account', 'billing_statement') and data == {}:
            path, method = '/v1/billing/' + action.removeprefix('billing_'), 'GET'
        elif action in ('status', 'cancel', 'ack'):
            if set(data) != {'task_id'} or not isinstance(data['task_id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', data['task_id']):
                raise CloudError('GPU_REQUEST_INVALID', 400)
            path = '/v1/tasks/' + data['task_id'] + ('/' + action if action in ('cancel', 'ack') else '')
            method = 'POST' if action in ('cancel', 'ack') else 'GET'
            if action in ('cancel', 'ack'): payload = {}
        else:
            raise CloudError('GPU_REQUEST_INVALID', 400)
        try:
            encoded = json.dumps(payload, allow_nan=False, ensure_ascii=not bool(
                payload.get('input',{}).get('speech_mode'))).encode() if payload is not None else None
        except (ValueError, TypeError):
            raise CloudError('GPU_REQUEST_INVALID', 400) from None
        if encoded is not None and len(encoded) > 32768:
            raise CloudError('GPU_REQUEST_TOO_LARGE', 413)
        headers['Content-Type'] = 'application/json'
        try:
            planning = action == 'submit' and 'media_request' in data['input']
            result = await self._request_json(action, method, path, encoded, headers, planning)
            if action in ('gifts_get', 'gifts_buy'):
                from runtime.gifts import validate_gifts
                return validate_gifts(result)
            if action in ('pets_get', 'pets_post'):
                from runtime.pets import validate_pets
                return validate_pets(result)
            if action in ('wardrobe_get','wardrobe_set','wardrobe_buy','wardrobe_pin'):
                from runtime.wardrobe import validate_cloud_state
                return validate_cloud_state(result)
            if action in ('billing_prices', 'billing_account'):
                if not isinstance(result, dict): raise ValueError()
                def money(value):
                    return type(value) is int and abs(value) <= 9007199254740991
                if action == 'billing_prices':
                    if type(result.get('billing_enabled')) is not bool or 'pricing' not in result: raise ValueError()
                    tariff = result['pricing']
                    if tariff is not None:
                        if (not isinstance(tariff, dict) or tariff.get('mode') != ('money' if result['billing_enabled'] else 'simulation')
                                or tariff.get('currency') != 'CNY' or not isinstance(tariff.get('version'), str)
                                or not money(tariff.get('base_micros_per_hour')) or tariff['base_micros_per_hour'] < 0
                                or not isinstance(tariff.get('utilization'), str)
                                or not re.fullmatch(r'0\.[0-9]*[1-9][0-9]*|1(?:\.0+)?', tariff['utilization'])
                                or not isinstance(tariff.get('multipliers'), dict)): raise ValueError()
                        for value in tariff['multipliers'].values():
                            if not isinstance(value, str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value): raise ValueError()
                else:
                    if (result.get('mode') not in ('simulation', 'money') or result.get('currency') != 'CNY'
                            or not all(money(result.get(k)) for k in ('opening_cents', 'balance_cents', 'spent_cents'))
                            or not isinstance(result.get('charges'), list)): raise ValueError()
                    for charge in result['charges']:
                        if (not isinstance(charge, dict) or not isinstance(charge.get('task_id'), str)
                                or not isinstance(charge.get('pricing_version'), str)
                                or not money(charge.get('amount_cents')) or charge['amount_cents'] < 0
                                or not money(charge.get('refunded_cents', 0))
                                or not 0 <= charge.get('refunded_cents', 0) <= charge['amount_cents']): raise ValueError()
                return result
            if action == 'billing_statement':
                if not isinstance(result, dict) or result.get('currency') != 'CNY' or not isinstance(result.get('items'), list): raise ValueError()
                for key in ('allocated_yuan', 'used_yuan', 'reserved_yuan', 'remaining_yuan'):
                    if not isinstance(result.get(key), str) or not re.fullmatch(r'-?\d+(?:\.\d+)?', result[key]): raise ValueError()
                for item in result['items']:
                    if not isinstance(item, dict) or item.get('source') not in ('relay','gpu') or not isinstance(item.get('label'),str): raise ValueError()
                    for key in ('charged_yuan','reserved_yuan','released_yuan'):
                        if not isinstance(item.get(key), str) or not re.fullmatch(r'\d+(?:\.\d+)?', item[key]): raise ValueError()
                return result
            if action == 'capabilities':
                if not isinstance(result, dict) or not isinstance(result.get('kinds'), list) or not isinstance(result.get('shared_assets'), list): raise ValueError()
                for item in result['shared_assets']:
                    if not isinstance(item, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', item.get('asset_id', '')) or not re.fullmatch(r'[a-f0-9]{64}', item.get('sha256', '')): raise ValueError()
                return result
            if not isinstance(result, dict) or not isinstance(result.get('task_id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', result['task_id']):
                raise ValueError()
            if action != 'submit' and result['task_id'] != data['task_id']: raise ValueError()
            if action == 'ack':
                if result.get('status') != 'acknowledged': raise ValueError()
                return result
            if result.get('status') not in ('queued', 'running', 'succeeded', 'failed', 'cancelled'): raise ValueError()
            outputs = result.get('outputs', [])
            if not isinstance(outputs, list) or len(outputs) > 8: raise ValueError()
            cleaned = []
            for item in outputs:
                if not isinstance(item, dict) or not isinstance(item.get('url'), str): raise ValueError()
                url = urlsplit(item['url'])
                loopback_result = (self.url.startswith('http://') and url.scheme == 'http'
                                   and url.netloc == urlsplit(self.url).netloc)
                if (url.scheme != 'https' and not loopback_result) or not url.hostname or url.username or url.password: raise ValueError()
                cleaned.append({'url': item['url']})
            plan=result.get('media_plan')
            if plan is not None:
                required={'prompt','photo_type','room','time_of_day'}
                if (not isinstance(plan,dict) or not required<=set(plan) or set(plan)-required-{'daily_outfit'}
                        or any(not isinstance(plan[k],str) or len(plan[k])>4000 for k in required)):
                    raise ValueError()
                if 'daily_outfit' in plan:
                    from runtime.wardrobe import validate_daily_outfit
                    validate_daily_outfit(plan['daily_outfit'])
                    if plan['photo_type']=='snapshot' and plan['daily_outfit'] is not None:
                        raise ValueError()
            shared=result.get('share_video')
            if shared is not None and (not isinstance(shared,str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}',shared)):
                raise ValueError()
            speech=result.get('speech')
            if speech is not None:
                if (not isinstance(speech,dict) or speech.get('format')!='mp3' or speech.get('channels')!=2
                        or speech.get('sample_rate')!=48000 or type(speech.get('duration_seconds')) not in (float,int)
                        or not 10<speech['duration_seconds']<=900):
                    raise ValueError()
            piano_meta = result.get('piano_meta')
            if piano_meta is not None:
                from runtime.piano import validate_meta
                # Status reads have no input; enforce the source bound at the owning task.
                piano_meta = validate_meta(piano_meta, source=None)
            # A failed task's own code, so the order can say why it failed; anything else from the service is dropped.
            error_code = result.get('error_code')
            error_code = (error_code if result['status'] == 'failed' and isinstance(error_code, str)
                          and re.fullmatch(r'[A-Z][A-Z0-9_]{2,63}', error_code) else None)
            # What this order cost (1130 photo notices): only the settled amount or "not charged" from the service's billing view,
            # so a failed photo can tell her whether anything was taken.
            billing = result.get('billing')
            charge = None
            if isinstance(billing, dict) and billing.get('price_status') in ('not_charged', 'released'):      # released: the held funds went back
                charge = {'price_status': 'not_charged'}
            elif (isinstance(billing, dict) and billing.get('price_status') == 'settled' and type(billing.get('amount_cents')) is int
                  and 0 < billing['amount_cents'] <= 100000):
                charge = {'price_status': 'settled', 'amount_cents': billing['amount_cents']}
            return {'task_id': result['task_id'], 'status': result['status'], 'outputs': cleaned,
                    **({'error_code': error_code} if error_code else {}),
                    **({'charge': charge} if charge else {}),
                    **({'piano_meta': piano_meta} if piano_meta is not None else {}),
                    'stage': result.get('stage', ''), **({'media_plan':plan} if plan is not None else {}),
                    **({'speech':speech} if speech is not None else {}),
                    **({'share_video':shared} if shared is not None else {})}
        except (ClientError, TimeoutError) as exc:
            raise connection_error(exc) from None
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError):
            raise CloudError('GPU_RESPONSE_INVALID', 502) from None

    async def _request_json(self, action, method, path, encoded, headers, planning):
        retry = action in ('capabilities', 'submit')
        deadline = time.monotonic() + 60
        delay = 1
        first = True
        while True:
            # Preserve slow first-submit planning; restart retries share one deadline.
            timeout = 240 if planning and first else 20
            if retry and not first:
                timeout = min(timeout, max(.001, deadline - time.monotonic()))
            first = False
            try:
                async with ClientSession(timeout=ClientTimeout(total=timeout), trust_env=False,
                        connector=TCPConnector(ssl=gpu_tls_context())) as session:
                    # Encoding and idempotency key are frozen before this loop.
                    async with session.request(method, self.url + path, data=encoded,
                            headers=headers, allow_redirects=False) as response:
                        if response.status in (401, 403): raise CloudError('GPU_AUTH_FAILED', 502)
                        if response.status == 402: raise CloudError('GPU_INSUFFICIENT_BALANCE', 402)
                        if response.status == 428: raise CloudError('GPU_BILLING_CONSENT_REQUIRED', 428)
                        if response.status == 429: raise CloudError('GPU_QUEUE_FULL', 429)
                        if response.status not in (200, 201, 202):
                            if retry and response.status in (502, 503, 504):
                                raw = bytearray()
                                async for chunk in response.content.iter_chunked(4096):
                                    raw.extend(chunk)
                                    if len(raw) > 4096: break
                                try:
                                    error = json.loads(raw) if len(raw) <= 4096 else {}
                                    code = error.get('error', error.get('detail', error.get('code')))
                                    if isinstance(code, dict): code = code.get('code')
                                    if (isinstance(code, str) and re.fullmatch(r'GPU_[A-Z_]{1,76}', code)
                                            and code != 'GPU_REQUEST_FAILED'):
                                        raise CloudError(code, response.status)
                                except (ValueError, AttributeError):
                                    pass
                            raise CloudError('GPU_REQUEST_FAILED', response.status)
                        raw = bytearray()
                        async for chunk in response.content.iter_chunked(16384):
                            raw.extend(chunk)
                            if len(raw) > (2097152 if action.startswith('wardrobe_') else 262144):
                                raise CloudError('GPU_RESPONSE_INVALID', 502)
                        return json.loads(raw)
            except (ClientError, TimeoutError, CloudError) as exc:
                error = connection_error(exc) if not isinstance(exc, CloudError) else exc
                transient = error.code in ('GPU_CONNECT_FAILED', 'GPU_CONNECTION_TIMEOUT', 'GPU_CONNECTION_FAILED')
                transient |= error.code == 'GPU_REQUEST_FAILED' and error.status in (502, 503, 504)
                remaining = deadline - time.monotonic()
                if not retry or not transient or remaining <= 0:
                    raise error from None
                await asyncio.sleep(min(delay, remaining))
                if time.monotonic() >= deadline:
                    raise error from None
                delay = min(delay * 2, 8)

    async def _sings_covers(self):
        """True when the service prices YuE2 covers, i.e. it accepts cover_options.engine."""
        try:
            prices = await self.request('billing_prices', {})
        except CloudError:
            return False
        tariff = prices.get('pricing') if isinstance(prices, dict) else None
        return isinstance(tariff, dict) and 'cover_yue2' in (tariff.get('multipliers') or {})

    async def wardrobe_image(self, look_id):
        from runtime.wardrobe import valid_look_id
        if not valid_look_id(look_id):
            raise CloudError('WARDROBE_IMAGE_INVALID',400)
        if not self.url or not self.token:
            raise CloudError('GPU_NOT_CONFIGURED',503)
        try:
            async with ClientSession(timeout=ClientTimeout(total=30),trust_env=False,connector=TCPConnector(ssl=gpu_tls_context())) as session:
                async with session.get(self.url+'/v1/wardrobe/images/'+look_id,
                        headers={'Authorization':'Bearer '+self.token, 'X-Olivia-Wardrobe-Protocol':'daily-v2', **ui_language.headers()},allow_redirects=False) as response:
                    if response.status!=200:
                        raise CloudError('WARDROBE_IMAGE_UNAVAILABLE',502)
                    raw=bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        raw.extend(chunk)
                        if len(raw)>15*1024*1024:
                            raise CloudError('WARDROBE_IMAGE_INVALID',502)
                    if not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw[:4]==b'RIFF' and raw[8:12]==b'WEBP'):
                        raise CloudError('WARDROBE_IMAGE_INVALID',502)
                    return bytes(raw)
        except (ClientError,TimeoutError) as exc:
            raise connection_error(exc) from None

    async def upload(self, path):
        path = Path(path)
        if path.suffix.lower() not in ('.wav', '.mp3', '.flac', '.mp4', '.png', '.jpg', '.mid', '.midi') or not 0 < path.stat().st_size <= 268435456:
            raise CloudError('GPU_ASSET_INVALID', 400)
        if path.suffix.lower() in {'.mid', '.midi'}:
            from runtime.piano import capability, validate_midi
            caps = capability(await self.request('capabilities', {}))
            if not caps:
                raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
            if path.stat().st_size > caps['max_midi_bytes']:
                raise CloudError('GPU_ASSET_INVALID', 400)
            try:
                validate_midi(path.name, path.read_bytes(), caps['max_midi_bytes'])
            except ValueError:
                raise CloudError('GPU_ASSET_INVALID', 400) from None
        if not self.url or not self.token: raise CloudError('GPU_NOT_CONFIGURED', 503)
        try:
            async with ClientSession(timeout=ClientTimeout(total=600), trust_env=False, connector=TCPConnector(ssl=gpu_tls_context())) as session:
                with path.open('rb') as source:
                    async with session.post(self.url + '/v1/assets', data=source,
                        headers={'Authorization': 'Bearer ' + self.token, 'X-Asset-Suffix': path.suffix.lower(),
                                 **ui_language.headers(), **contact_context.headers()},
                        allow_redirects=False) as response:
                        if response.status != 201: raise CloudError('GPU_UPLOAD_FAILED', 502)
                        raw = await response.content.read(4097)
                        if len(raw) > 4096: raise ValueError()
                        value = json.loads(raw)['asset_id']
                        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value): raise ValueError()
                        return value
        except (ClientError, TimeoutError) as exc: raise connection_error(exc) from None
        except (ValueError, KeyError, TypeError): raise CloudError('GPU_RESPONSE_INVALID', 502) from None

    async def generate(self, kind, data, output, *, assets=None, timeout=3600, validate=None, receipt_path=None,
                       capabilities=None):
        # A caller that has just read the capabilities passes them: one round trip less on a chat voice.
        caps = capabilities if isinstance(capabilities, dict) else await self.request('capabilities', {})
        if kind != 'piano' and kind not in caps['kinds']: raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
        if kind == 'piano':
            from runtime.piano import capability
            piano = capability(caps)
            if not piano or data.get('seconds', 121) > piano['max_seconds']:
                raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
            if data.get('source') == 'original' and not piano['original']:
                raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
        if kind == 'daily_video' and caps.get('daily_video_enabled') is not True:
            raise CloudError('GPU_CAPABILITY_UNAVAILABLE', 503)
        data = dict(data)
        receipt = Path(receipt_path) if receipt_path else None
        saved = {}
        fingerprint = None
        if receipt:
            hashes = {}
            for field, path in (assets or {}).items():
                with Path(path).open('rb') as source:
                    hashes[field] = hashlib.file_digest(source, 'sha256').hexdigest()
            fingerprint = hashlib.sha256(json.dumps([self.url, hashlib.sha256(self.token.encode()).hexdigest(),
                kind, data, hashes], sort_keys=True).encode()).hexdigest()
            video_receipt = kind in {'video', 'lipsync', 'cover_video', 'original_video', 'daily_video', 'piano'}
            try:
                saved = json.loads(receipt.read_text(encoding='utf-8'))
                if not isinstance(saved, dict) or saved.get('fingerprint') != fingerprint:
                    if video_receipt:
                        raise CloudError('GPU_RECOVERY_REQUIRED', 409)
                    saved = {}
                if video_receipt:
                    submission = saved.get('submission')
                    if (not isinstance(submission, dict)
                            or set(submission) != {'request_id', 'kind', 'input'}
                            or submission.get('kind') != kind
                            or not isinstance(submission.get('input'), dict)
                            or not isinstance(submission.get('request_id'), str)
                            or not re.fullmatch(r'[A-Za-z0-9_-]{8,80}', submission['request_id'])
                            or 'task_id' in saved and (not isinstance(saved['task_id'], str)
                                or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', saved['task_id']))):
                        raise CloudError('GPU_RECOVERY_REQUIRED', 409)
            except FileNotFoundError:
                pass  # No receipt yet: this is the first submission.
            except (OSError, ValueError):
                if video_receipt:
                    # An existing order may already be paid. Keep its evidence
                    # and never replace it with a fresh idempotency key.
                    raise CloudError('GPU_RECOVERY_REQUIRED', 409) from None
                pass
        for field in ('scene_asset', 'spoken_scene_asset'):
            if field in data and data[field] not in {a['asset_id'] for a in caps['shared_assets']}:
                raise CloudError('GPU_SHARED_SCENE_MISSING', 503)
        for field, path in (() if saved else (assets or {}).items()):
            with Path(path).open('rb') as source: digest = hashlib.file_digest(source, 'sha256').hexdigest()
            shared = next((a['asset_id'] for a in caps['shared_assets'] if a['sha256'] == digest), None)
            # Shared scenes must be deployed once; never silently re-upload large reference videos.
            if field in ('scene_asset', 'spoken_scene_asset') and shared is None: raise CloudError('GPU_SHARED_SCENE_MISSING', 503)
            data[field] = shared or await self.upload(path)
        submission = saved.get('submission') or {'request_id': contact_context.request_prefix() + uuid.uuid4().hex, 'kind': kind, 'input': data}
        if receipt and not saved:
            receipt.parent.mkdir(parents=True, exist_ok=True)
            temporary_receipt = receipt.with_suffix('.tmp')
            temporary_receipt.write_text(json.dumps({'fingerprint': fingerprint, 'submission': submission}), encoding='utf-8')
            temporary_receipt.replace(receipt)
        progress = getattr(self, 'progress', lambda phase, task: None)
        progress('submission', {})
        # Poll known orders; retain the original submission for ambiguous failures
        # and recovery of the same CPU export under its original idempotency key.
        task_id = saved.get('task_id')
        task = (await self._status(task_id) if task_id is not None
                else await self._submit(submission))
        if (task_id is not None and kind == 'tts' and data.get('speech_mode')
                and task.get('status') == 'failed' and task.get('stage') == 'speech_postprocess_failed'):
            # Resume the original CPU export, never a second GPU generation/order.
            recovered = await self.request('submit', submission)
            if recovered.get('task_id') != task_id:
                raise CloudError('GPU_TASK_INVALID', 502)
            task = recovered
        if receipt:
            temporary_receipt = receipt.with_suffix('.tmp')
            try:
                temporary_receipt.write_text(json.dumps({'fingerprint': fingerprint,
                    'submission': submission, 'task_id': task['task_id']}), encoding='utf-8')
                temporary_receipt.replace(receipt)
            except OSError:
                # The order is placed. The receipt written before it holds its request number, which gives this same
                # order again, so the wait for the result goes on.
                pass
        progress('generation', task)
        if task.get('stage') == 'skipped':
            return task
        # Kinds the service runs only in its night batch wait for it (2026-10-22: a cover asked for by day was
        # cancelled after an hour and reported as failed, although the night batch would have made it).
        night = set((caps.get('night_batch') or {}).get('kinds') or ())
        deadline = (None if kind in {'video', 'lipsync', 'original_video', 'cover_video', 'daily_video'} or kind in night
                    else time.monotonic() + timeout)
        while task['status'] in ('queued', 'running') or task.get('stage') == 'uploading':
            if deadline is not None and time.monotonic() >= deadline:
                await self.request('cancel', {'task_id': task['task_id']})
                raise CloudError('GPU_TASK_TIMEOUT', 504)
            # A chat voice takes seconds and its reply waits for it, so it is looked at more often.
            await asyncio.sleep(NIGHT_POLL_SECONDS if task.get('night_hold') else .4 if kind == 'tts' else 1)
            try:
                task = await self._status(task['task_id'])
            except CloudError as exc:
                # A wait without a limit (the night batch, videos) outlives a network outage or a sleeping PC: the
                # order goes on at the service and is paid when it is made, so giving it up here left a letter saying
                # it failed while the video was made and charged that night (2026-10-25).
                if deadline is not None or not _transient(exc):
                    raise
                await asyncio.sleep(OUTAGE_POLL_SECONDS)
                continue
            progress('generation', task)
        if receipt and task['status'] in ('failed', 'cancelled') and kind not in ('daily_video', 'piano') and not data.get('speech_mode'):
            receipt.unlink(missing_ok=True)
        if task['status'] == 'succeeded':
            if kind == 'piano':
                from runtime.piano import validate_meta
                task['piano_meta'] = validate_meta(task.get('piano_meta'), source=data['source'],
                    original_max_seconds=piano['original_max_seconds'])
            progress('download', task)
        result = await self._download(task, output, validate=validate)
        if (caps.get('result_acknowledgement') is True and kind not in ('cover_video', 'original_video', 'daily_video', 'piano')
                and not data.get('speech_mode')):
            from runtime.gpu_cleanup import acknowledge_result, acknowledge_later
            if kind == 'tts':
                acknowledge_later(self, task['task_id'], output)
            else:
                await acknowledge_result(self, task['task_id'], output)
        return result

    async def _submit(self, submission):
        """The order sent. Under a LaneWait a 429 (the account's lane, or the whole service, is full) is waited out:
        the very same submission, same idempotency key, is sent again with backoff until it is taken, the order is
        cancelled (GPU_ORDER_CANCELLED) or the wait is over (GPU_LANE_BUSY). Without one a 429 fails at once."""
        wait = LANE_WAIT.get()
        if wait is None:
            return await self.request('submit', submission)
        deadline = time.monotonic() + wait.seconds
        delay = 2
        while True:
            try:
                task = await self.request('submit', submission)
            except CloudError as exc:
                if exc.code != 'GPU_QUEUE_FULL':
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise CloudError('GPU_LANE_BUSY', 429) from None
                await asyncio.sleep(min(delay, remaining))
                delay = min(delay * 2, 30)
                if wait.cancelled():
                    raise CloudError('GPU_ORDER_CANCELLED', 409) from None
                continue
            if wait.cancelled():
                # Taken back while it was being sent: the task just accepted is cancelled before it starts.
                try:
                    await self.request('cancel', {'task_id': task['task_id']})
                except CloudError:
                    pass
                raise CloudError('GPU_ORDER_CANCELLED', 409)
            return task

    async def _status(self, task_id):
        # Ten minutes of bounded backoff lets the API survive a service switch.
        # Only reads are retried; authentication/contract errors fail immediately.
        # A 429 never abandons the task (it is running, and paid for): it is read again after 2, 4, 8 ... 30 s, for up
        # to STATUS_BUSY_SECONDS of 429s, without using up the attempts kept for a service switch.
        attempt, busy, busy_since = 0, 0, None
        while True:
            try:
                return await self.request('status', {'task_id': task_id})
            except CloudError as exc:
                if exc.status == 429:
                    busy_since = time.monotonic() if busy_since is None else busy_since
                    if time.monotonic() - busy_since >= STATUS_BUSY_SECONDS:
                        raise
                    await asyncio.sleep(min(2 ** (busy + 1), 30))
                    busy += 1
                    continue
                if not _transient(exc) or attempt == 23:
                    raise
                await asyncio.sleep(min(2 ** (attempt + 1), 30))
                attempt += 1

    async def download_task(self, task_id, output, *, validate=None):
        """Recover an existing result without submitting or charging another job."""
        task = await self._status(task_id)
        return await self._download(task, output, validate=validate)

    async def _download(self, task, output, *, validate=None, attempts=3):
        """A stalled transfer of a finished, already paid result is fetched again."""
        for attempt in range(attempts):
            try:
                return await self._download_once(task, output, validate=validate)
            except CloudError as exc:
                if exc.code not in ('GPU_CONNECTION_TIMEOUT', 'GPU_CONNECT_FAILED', 'GPU_CONNECTION_FAILED') or attempt == attempts - 1:
                    raise
                await asyncio.sleep(5 * (attempt + 1))
                try:
                    task = await self._status(task['task_id'])  # Signed links can expire.
                except CloudError:
                    pass

    async def _download_once(self, task, output, *, validate=None):
        if task['status'] != 'succeeded' or len(task['outputs']) != 1:
            error = CloudError('GPU_TASK_FAILED', 502)
            error.detail = task.get('error_code')   # the most specific code, for whoever tells the user
            raise error
        output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
        # Atomic replacement preserves an existing valid output if transport fails.
        temporary = None
        try:
            async with ClientSession(timeout=ClientTimeout(total=1800, sock_connect=30, sock_read=60), trust_env=False, connector=TCPConnector(ssl=gpu_tls_context())) as session:
                async with session.get(task['outputs'][0]['url'], allow_redirects=False) as response:
                    if response.status != 200: raise CloudError('GPU_DOWNLOAD_FAILED', 502)
                    size = 0
                    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=output.suffix, delete=False) as target:
                        temporary = Path(target.name)
                        async for chunk in response.content.iter_chunked(65536):
                            size += len(chunk)
                            if size > 2147483648: raise CloudError('GPU_OUTPUT_TOO_LARGE', 502)
                            target.write(chunk)
                    if size == 0: raise CloudError('GPU_OUTPUT_EMPTY', 502)
            speech=task.get('speech') or {}
            if speech.get('sha256') and (temporary.stat().st_size != speech.get('bytes')
                    or hashlib.sha256(temporary.read_bytes()).hexdigest()!=speech['sha256']):
                raise CloudError('GPU_OUTPUT_INVALID',502)
            if validate is not None: validate(temporary)
            temporary.replace(output)
        except (ClientError, TimeoutError) as exc: raise connection_error(exc) from None
        finally:
            if temporary is not None: temporary.unlink(missing_ok=True)
        return task
