"""Helpers for Tapo smartcam (Camera/Hub) device support."""

from __future__ import annotations

import base64
import json

from strip_models import normalize_model

HUB_CHILD_CAMERA_TYPES = frozenset({'SmartCamera', 'DeviceType.Camera'})
TAPO_CLOUD_CAMERA_TYPE = 'SMART.IPCAMERA'

# Fallback when discovery/hub power fields are missing (cloud roster, saved cfg).
SOLAR_BATTERY_CAMERA_MODELS = frozenset({
    'C400',
    'C401',
    'C402',
    'C403',
    'C410',
    'C420',
    'C425',
    'C460',
    'C465',
    'C475',
    'C500',
    'C510',
    'C520',
    'C660',
    'C675',
    'C675D',
})
_BATTERY_POWER_VALUES = frozenset({'BATTERY', 'SOLAR'})


def module_of_type(dev, module_cls):
    """Return the first loaded smartcam module instance of module_cls."""
    modules = getattr(dev, 'modules', None)
    if not modules:
        return None
    try:
        values = modules.values()
    except Exception:
        return None
    for mod in values:
        if isinstance(mod, module_cls):
            return mod
    return None


def camera_model_has_battery(model):
    """True for known solar/battery Tapo models before update() completes."""
    return normalize_model(model) in SOLAR_BATTERY_CAMERA_MODELS


def _power_payload_dicts(payload):
    """Yield dicts that may carry Tapo power / battery fields."""
    if not isinstance(payload, dict):
        return
    yield payload
    for key in ('result', 'basic_info', 'device_info', 'getDeviceInfo'):
        nested = payload.get(key)
        if isinstance(nested, dict):
            yield nested
            inner = nested.get('basic_info') or nested.get('device_info')
            if isinstance(inner, dict):
                yield inner
            decrypted = nested.get('decrypted_data')
            if isinstance(decrypted, dict):
                yield decrypted
    decrypted = payload.get('decrypted_data')
    if isinstance(decrypted, dict):
        yield decrypted


def _battery_field_present(value):
    """True when a battery_* field is present and not an explicit empty/zero."""
    if value in (None, '', False):
        return False
    if value in (0, '0'):
        return False
    return True


def camera_power_source_from_payload(payload):
    """Return SOLAR, BATTERY, or None from discovery / hub / sys_info fields."""
    solar = False
    battery = False
    for data in _power_payload_dicts(payload):
        for key in ('power', 'power_mode'):
            value = str(data.get(key) or '').strip().upper()
            if value == 'SOLAR':
                solar = True
            elif value == 'BATTERY':
                battery = True
        if data.get('battery_percent') is not None:
            battery = True
        if _battery_field_present(data.get('battery_installed')):
            battery = True
    if solar:
        return 'SOLAR'
    if battery:
        return 'BATTERY'
    return None


def camera_payload_has_battery(payload):
    """True when a Tapo payload reports battery or solar power."""
    return camera_power_source_from_payload(payload) in _BATTERY_POWER_VALUES


def _dev_payloads_without_update(dev):
    """Discovery / cached payloads that do not require await update()."""
    payloads = []
    if dev is None:
        return payloads
    for attr in ('_discovery_info', '_child_info_from_parent'):
        value = getattr(dev, attr, None)
        if isinstance(value, dict):
            payloads.append(value)
    last = getattr(dev, '_last_update', None)
    if isinstance(last, dict) and last:
        payloads.append(last)
        try:
            sys_info = getattr(dev, 'sys_info', None)
        except Exception:
            sys_info = None
        if isinstance(sys_info, dict):
            payloads.append(sys_info)
    return payloads


def camera_power_source_from_dev(dev):
    """Power source from already-available device payloads; never polls."""
    solar = False
    battery = False
    for payload in _dev_payloads_without_update(dev):
        source = camera_power_source_from_payload(payload)
        if source == 'SOLAR':
            solar = True
        elif source == 'BATTERY':
            battery = True
    if solar:
        return 'SOLAR'
    if battery:
        return 'BATTERY'
    return None


def camera_power_source(dev=None, cfg=None, node=None, snapshot=None, discovery=None):
    """Best-effort SOLAR / BATTERY from discovery, cfg, snapshot, or device."""
    for payload in (discovery, snapshot, cfg):
        source = camera_power_source_from_payload(payload)
        if source:
            return source
        if isinstance(payload, dict):
            saved = str(payload.get('power') or '').strip().upper()
            if saved in _BATTERY_POWER_VALUES:
                return saved
    if node is not None:
        node_cfg = getattr(node, 'cfg', None) or {}
        source = camera_power_source_from_payload(node_cfg)
        if source:
            return source
        saved = str(node_cfg.get('power') or '').strip().upper()
        if saved in _BATTERY_POWER_VALUES:
            return saved
        if dev is None:
            dev = getattr(node, 'dev', None)
    return camera_power_source_from_dev(dev)


def camera_power_label(
    *,
    model=None,
    cfg=None,
    node=None,
    snapshot=None,
    discovery=None,
    is_camera=True,
):
    """Config-table Power column: Hardwired, Battery, Solar, or Unknown."""
    if not is_camera:
        return 'Hardwired'
    source = camera_power_source(
        cfg=cfg, node=node, snapshot=snapshot, discovery=discovery
    )
    if source == 'SOLAR':
        return 'Solar'
    if source == 'BATTERY':
        return 'Battery'
    if isinstance(cfg, dict) and cfg.get('battery'):
        return 'Battery'
    if isinstance(snapshot, dict) and snapshot.get('battery'):
        return 'Battery'
    if node is not None and str(getattr(node, 'id', '') or '').endswith('_B'):
        return 'Battery'
    if camera_model_has_battery(model):
        return 'Battery'
    if model:
        return 'Hardwired'
    return 'Unknown'


def dev_has_battery(dev):
    """True when the device reports battery/solar power or a Battery module."""
    if dev is None:
        return False
    if camera_power_source_from_dev(dev):
        return True
    try:
        from kasa.smartcam.modules import Battery
    except ImportError:
        return camera_model_has_battery(getattr(dev, 'model', None))
    if module_of_type(dev, Battery) is not None:
        return True
    return camera_model_has_battery(getattr(dev, 'model', None))


def motion_detection_enabled(dev):
    """Return motion-detection armed state, or None if unavailable."""
    if dev is None:
        return None
    try:
        from kasa.smartcam.modules import MotionDetection
    except ImportError:
        return None
    mod = module_of_type(dev, MotionDetection)
    if mod is None:
        return None
    try:
        return bool(mod.enabled)
    except Exception:
        return None


def _msg_push_info_from_last_update(dev):
    """Return chn1_msg_push_info from the last device update, if present."""
    last = getattr(dev, '_last_update', None) or {}
    cfg = last.get('getMsgPushConfig') or {}
    if not isinstance(cfg, dict):
        return None
    msg_push = cfg.get('msg_push') or cfg
    info = msg_push.get('chn1_msg_push_info')
    return info if isinstance(info, dict) else None


def camera_notifications_enabled(dev):
    """Return Tapo push-notification enabled state, or None if unavailable.

    This is msg_push.notification_enabled — app alerts only. Motion detection
    and recording continue when notifications are off.
    """
    if dev is None:
        return None
    try:
        from kasa.smartcam.modules import MsgPush
    except ImportError:
        MsgPush = None  # type: ignore[misc, assignment]
    if MsgPush is not None:
        mod = module_of_type(dev, MsgPush)
        if mod is not None:
            try:
                return bool(mod.enabled)
            except Exception:
                pass
    info = _msg_push_info_from_last_update(dev)
    if not info:
        return None
    return str(info.get('notification_enabled', 'off')).lower() == 'on'


async def set_camera_notifications_enabled(dev, enable):
    """Enable or disable Tapo push notifications on a camera device."""
    if dev is None:
        raise ValueError('device is required')
    try:
        from kasa.smartcam.modules import MsgPush
    except ImportError:
        MsgPush = None  # type: ignore[misc, assignment]
    if MsgPush is not None:
        mod = module_of_type(dev, MsgPush)
        if mod is not None:
            return await mod.set_enabled(bool(enable))
    params = {'notification_enabled': 'on' if enable else 'off'}
    helper = getattr(dev, '_query_setter_helper', None)
    if callable(helper):
        return await helper(
            'setMsgPushConfig',
            'msg_push',
            'chn1_msg_push_info',
            params,
        )
    protocol = getattr(dev, 'protocol', None)
    if protocol is None:
        raise RuntimeError('device does not support msg_push notification control')
    return await protocol.query({
        'setMsgPushConfig': {
            'msg_push': {'chn1_msg_push_info': params},
        }
    })


# Tapo local SD record plan (getRecordPlan / setRecordPlan).
# Slot suffix :1 = continuous, :2 = on detection/motion.
_RECORD_PLAN_DAYS = (
    'sunday',
    'monday',
    'tuesday',
    'wednesday',
    'thursday',
    'friday',
    'saturday',
)
_RECORD_SLOT_CONTINUOUS_24_7 = '0000-2400:1'
_RECORD_SLOT_MOTION_24_7 = '0000-2400:2'


def _parse_record_day_slots(day_val):
    """Return list of schedule slot strings for one weekday."""
    if day_val is None:
        return []
    if isinstance(day_val, list):
        return [str(s) for s in day_val]
    if isinstance(day_val, str):
        text = day_val.strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
        except Exception:
            return [text]
        if isinstance(parsed, list):
            return [str(s) for s in parsed]
        return [str(parsed)]
    return [str(day_val)]


def _day_is_continuous_24_7(day_val):
    """True when the day schedule is continuous recording for the full day."""
    slots = _parse_record_day_slots(day_val)
    return _RECORD_SLOT_CONTINUOUS_24_7 in slots


def _record_plan_channel_from_payload(payload):
    """Extract chn1_channel dict from a getRecordPlan-style payload."""
    if not isinstance(payload, dict):
        return None
    plan = payload.get('record_plan') or payload
    if not isinstance(plan, dict):
        return None
    channel = plan.get('chn1_channel')
    return channel if isinstance(channel, dict) else None


def _record_plan_channel_from_last_update(dev):
    """Return chn1_channel from the last device update, if present."""
    last = getattr(dev, '_last_update', None) or {}
    return _record_plan_channel_from_payload(last.get('getRecordPlan'))


def camera_supports_record_plan(dev):
    """True when the device advertises the local ``record`` component."""
    if dev is None:
        return False
    components = getattr(dev, '_components', None) or {}
    if isinstance(components, dict):
        if 'record' in components:
            return True
        # Negotiated component list without record → unsupported.
        if components:
            return False
    # Components not loaded yet; allow a probe when a protocol is present.
    return getattr(dev, 'protocol', None) is not None


def camera_continuous_recording_enabled(dev, channel=None):
    """Return whether local SD recording is continuous 24/7, or None.

    True when ``enabled`` is on and every weekday is ``0000-2400:1``
    (Tapo continuous capture). False when recording is off or scheduled as
    detection/motion (``:2``) / other plans. None when the plan is unknown.
    """
    if channel is None:
        if dev is None:
            return None
        channel = _record_plan_channel_from_last_update(dev)
    if not channel:
        return None
    if str(channel.get('enabled', 'off')).lower() != 'on':
        return False
    return all(_day_is_continuous_24_7(channel.get(day)) for day in _RECORD_PLAN_DAYS)


async def fetch_camera_record_plan_channel(dev):
    """Query getRecordPlan and cache it on ``dev._last_update``; return channel."""
    if dev is None:
        return None
    cached = _record_plan_channel_from_last_update(dev)
    if cached is not None:
        return cached
    if not camera_supports_record_plan(dev):
        return None
    params = {'record_plan': {'name': ['chn1_channel']}}
    helper = getattr(dev, '_query_helper', None)
    try:
        if callable(helper):
            resp = await helper('getRecordPlan', params)
        else:
            protocol = getattr(dev, 'protocol', None)
            if protocol is None:
                return None
            resp = await protocol.query({'getRecordPlan': params})
    except Exception:
        return None
    if not isinstance(resp, dict):
        return None
    # SmartDevice._query_helper wraps as {method: ...}; protocol.query may too.
    payload = resp.get('getRecordPlan', resp)
    channel = _record_plan_channel_from_payload(payload)
    if channel is None and 'chn1_channel' in resp:
        channel = resp.get('chn1_channel') if isinstance(resp.get('chn1_channel'), dict) else None
    if channel is None:
        return None
    last = getattr(dev, '_last_update', None)
    if not isinstance(last, dict):
        last = {}
        try:
            dev._last_update = last
        except Exception:
            pass
    last['getRecordPlan'] = {'record_plan': {'chn1_channel': channel}}
    return channel


async def set_camera_continuous_recording_enabled(dev, enable):
    """Enable continuous 24/7 SD capture, or switch to motion 24/7 when off.

    On: all days ``0000-2400:1`` with plan enabled.
    Off: all days ``0000-2400:2`` (detection recording) with plan enabled.
    """
    if dev is None:
        raise ValueError('device is required')
    slot = (
        _RECORD_SLOT_CONTINUOUS_24_7 if enable else _RECORD_SLOT_MOTION_24_7
    )
    day_json = json.dumps([slot])
    params = {'enabled': 'on'}
    for day in _RECORD_PLAN_DAYS:
        params[day] = day_json
    helper = getattr(dev, '_query_setter_helper', None)
    if callable(helper):
        result = await helper(
            'setRecordPlan',
            'record_plan',
            'chn1_channel',
            params,
        )
    else:
        protocol = getattr(dev, 'protocol', None)
        if protocol is None:
            raise RuntimeError('device does not support record plan control')
        result = await protocol.query({
            'setRecordPlan': {
                'record_plan': {'chn1_channel': params},
            }
        })
    # Keep status cache in sync with the write we just sent.
    last = getattr(dev, '_last_update', None)
    if not isinstance(last, dict):
        last = {}
        try:
            dev._last_update = last
        except Exception:
            pass
    last['getRecordPlan'] = {'record_plan': {'chn1_channel': dict(params)}}
    return result


def battery_percent(dev):
    """Return battery percentage, or None if unavailable."""
    if dev is None:
        return None
    try:
        from kasa.smartcam.modules import Battery
    except ImportError:
        return None
    mod = module_of_type(dev, Battery)
    if mod is None:
        return None
    try:
        return int(mod.battery_percent)
    except Exception:
        return None


def is_hub_child_dev(dev):
    """True when python-kasa marks this device as a hub child."""
    if dev is None:
        return False
    if getattr(dev, '_is_hub_child', False):
        return True
    parent = getattr(dev, 'parent', None)
    return parent is not None


def is_hub_child_camera_cfg(cfg):
    """True when saved cfg represents a camera nested under a hub."""
    if not cfg:
        return False
    if cfg.get('type') not in HUB_CHILD_CAMERA_TYPES:
        return False
    return bool(cfg.get('hub_parent'))


def is_hub_deferred_camera_cfg(cfg):
    """True when a hub-child camera is adopted from LAN discover, not hub API."""
    return bool(cfg and cfg.get('hub_deferred'))


def camera_lan_host(cfg=None, dev=None, hub_host=None):
    """Return the camera's LAN IP when known (hub-child privacy control fallback)."""
    cfg = cfg or {}
    host = str(cfg.get('camera_host') or '').strip()
    if host:
        return host
    if is_hub_deferred_camera_cfg(cfg):
        saved = str(cfg.get('host') or '').strip()
        hub = str(hub_host or '').strip()
        if saved and saved != hub:
            return saved
    if dev is not None:
        info = getattr(dev, '_child_info_from_parent', None)
        if isinstance(info, dict):
            ipaddr = str(info.get('ipaddr') or '').strip()
            if ipaddr:
                return ipaddr
    return None


def hub_child_control_fallback_eligible(ex):
    """True when a hub-child write may succeed via direct LAN instead."""
    code = getattr(ex, 'error_code', None)
    if code is not None:
        name = getattr(code, 'name', None) or str(code)
        if name == 'PROTOCOL_FORMAT_ERROR':
            return True
    text = str(ex).upper()
    return 'PROTOCOL_FORMAT_ERROR' in text or '-40210' in text


def is_auto_generated_camera_name(name, model=None):
    """True for plugin fallbacks like ``Kasa C200`` or ``Camera 1``."""
    name = str(name or '').strip()
    if not name:
        return True
    if model and normalize_model(name) == normalize_model(model):
        return True
    lower = name.lower()
    if lower.startswith('camera '):
        return True
    if not lower.startswith('kasa '):
        return False
    if not model:
        return True
    tail = name.split(None, 1)[1] if len(name.split(None, 1)) > 1 else ''
    return normalize_model(tail) == normalize_model(model)


def camera_snapshot_alias(dev):
    """Return a user alias from a discover snapshot, not the model fallback."""
    alias = str(getattr(dev, 'alias', None) or '').strip()
    model = str(getattr(dev, 'model', None) or '').strip()
    if alias and not is_auto_generated_camera_name(alias, model):
        return alias
    return None


def normalize_mac_for_match(mac):
    """Normalize MAC/device id strings for identity comparisons."""
    if mac is None:
        return None
    text = str(mac).strip().lower()
    if not text:
        return None
    return text.replace(':', '').replace('-', '')


def decode_tapo_nickname(nickname):
    """Decode a base64 Tapo nickname from hub child list payloads."""
    if not nickname:
        return None
    try:
        decoded = base64.b64decode(nickname).decode()
    except Exception:
        return None
    decoded = str(decoded or '').strip()
    return decoded or None


def cloud_device_to_snapshot(entry):
    """Build a hub-deferred adoption snapshot from a normalized cloud row."""
    if not isinstance(entry, dict):
        return None
    model = str(entry.get('device_model') or '').strip() or None
    alias = str(entry.get('alias') or '').strip() or None
    if alias and is_auto_generated_camera_name(alias, model):
        alias = None
    mac = entry.get('mac')
    device_id = entry.get('device_id')
    if not mac and not device_id:
        return None
    return {
        'mac': mac,
        'host': None,
        'model': model,
        'alias': alias,
        'device_id': device_id,
        'battery': camera_model_has_battery(model) or camera_payload_has_battery(entry),
        'power': camera_power_source_from_payload(entry),
        'cloud': True,
    }


def cloud_devices_to_snapshots(devices):
    """Convert normalized Tapo cloud camera rows to adoption snapshots."""
    snapshots = []
    for entry in devices or []:
        if str(entry.get('device_type') or '') != TAPO_CLOUD_CAMERA_TYPE:
            continue
        snap = cloud_device_to_snapshot(entry)
        if snap:
            snapshots.append(snap)
    return snapshots


def merge_camera_snapshots(existing, new):
    """Merge discovery/cloud snapshots, keeping LAN host when known."""
    merged = dict(existing or {})
    for key, value in (new or {}).items():
        if value in (None, ''):
            continue
        if key == 'host' and merged.get('host'):
            continue
        if key == 'battery' and merged.get('battery') and not value:
            continue
        if key == 'power' and merged.get('power') == 'SOLAR' and value != 'SOLAR':
            continue
        merged[key] = value
    if merged.get('power') in _BATTERY_POWER_VALUES:
        merged['battery'] = True
    return merged


def hub_child_list_alias(child_list, mac=None, device_id=None, model=None):
    """Return a Tapo alias from hub ``child_device_list`` entries."""
    mac_key = normalize_mac_for_match(mac)
    did_key = str(device_id or '').strip().lower() or None
    for info in child_list or []:
        if not isinstance(info, dict):
            continue
        entry_mac = normalize_mac_for_match(info.get('mac') or info.get('hw_id'))
        entry_did = str(info.get('device_id') or '').strip().lower()
        if mac_key and entry_mac and entry_mac == mac_key:
            pass
        elif did_key and entry_did and entry_did == did_key:
            pass
        else:
            continue
        alias = decode_tapo_nickname(info.get('nickname'))
        entry_model = info.get('model') or info.get('device_model') or model
        if alias and not is_auto_generated_camera_name(alias, entry_model):
            return alias
    return None


def hub_child_alias_from_hub_dev(hub_dev, mac=None, device_id=None, model=None):
    """Find a child camera alias from a hub device object."""
    if hub_dev is None:
        return None
    mac_key = normalize_mac_for_match(mac)
    did_key = str(device_id or '').strip().lower() or None
    for child in getattr(hub_dev, 'children', None) or []:
        child_mac = normalize_mac_for_match(getattr(child, 'mac', None))
        child_did = str(getattr(child, 'device_id', '') or '').strip().lower()
        if mac_key and child_mac == mac_key:
            pass
        elif did_key and child_did and child_did == did_key:
            pass
        else:
            continue
        alias = camera_snapshot_alias(child) or getattr(child, 'alias', None)
        if alias and not is_auto_generated_camera_name(alias, model):
            return str(alias).strip()
    last_update = getattr(hub_dev, '_last_update', None) or {}
    try_get = getattr(hub_dev, '_try_get_response', None)
    if not callable(try_get):
        return None
    for method in ('getChildDeviceList', 'get_child_device_list'):
        child_info = try_get(last_update, method, {}) or {}
        if not isinstance(child_info, dict):
            continue
        alias = hub_child_list_alias(
            child_info.get('child_device_list'),
            mac=mac,
            device_id=device_id,
            model=model,
        )
        if alias:
            return alias
    return None


def _safe_camera_model(value):
    text = str(value or '').strip()
    return text or None


def camera_model_from(dev=None, cfg=None, node=None, snapshot=None):
    """Best-effort camera model from snapshot, cfg, node, or device."""
    for src in (snapshot, cfg):
        if isinstance(src, dict):
            model = _safe_camera_model(src.get('model'))
            if model:
                return model
    if node is not None:
        node_cfg = getattr(node, 'cfg', None) or {}
        model = _safe_camera_model(node_cfg.get('model'))
        if model:
            return model
        if dev is None:
            dev = getattr(node, 'dev', None)
    if dev is not None:
        try:
            model = _safe_camera_model(getattr(dev, 'model', None))
        except Exception:
            model = None
        if model:
            return model
    return None


def camera_has_battery_signal(
    dev=None, cfg=None, node=None, snapshot=None, discovery=None
):
    """True when model, cfg, node type, discovery, or Battery module says battery/solar."""
    if camera_power_source(
        dev=dev, cfg=cfg, node=node, snapshot=snapshot, discovery=discovery
    ):
        return True
    if camera_payload_has_battery(discovery):
        return True
    if isinstance(snapshot, dict) and (
        snapshot.get('battery')
        or camera_payload_has_battery(snapshot)
        or camera_model_has_battery(snapshot.get('model'))
    ):
        return True
    if isinstance(cfg, dict) and (
        cfg.get('battery')
        or camera_payload_has_battery(cfg)
        or camera_model_has_battery(cfg.get('model'))
    ):
        return True
    if node is not None:
        if str(getattr(node, 'id', '') or '').endswith('_B'):
            return True
        node_cfg = getattr(node, 'cfg', None) or {}
        if (
            node_cfg.get('battery')
            or camera_payload_has_battery(node_cfg)
            or camera_model_has_battery(node_cfg.get('model'))
        ):
            return True
        if dev is None:
            dev = getattr(node, 'dev', None)
    if isinstance(snapshot, dict) and camera_model_has_battery(snapshot.get('model')):
        return True
    model = camera_model_from(dev=dev, cfg=cfg, node=node, snapshot=snapshot)
    if camera_model_has_battery(model):
        return True
    if dev is not None and dev_has_battery(dev):
        return True
    return False


def camera_classified_wired(
    dev=None, cfg=None, node=None, snapshot=None, discovery=None
):
    """True only when the camera has a known non-battery model."""
    if camera_has_battery_signal(
        dev=dev, cfg=cfg, node=node, snapshot=snapshot, discovery=discovery
    ):
        return False
    return bool(camera_model_from(dev=dev, cfg=cfg, node=node, snapshot=snapshot))


def camera_nodedef_id(dev=None, cfg=None, has_battery=None):
    """Select SmartCamera_N vs SmartCamera_B nodedef id."""
    if has_battery is None:
        has_battery = camera_has_battery_signal(dev=dev, cfg=cfg)
    return 'SmartCamera_B' if has_battery else 'SmartCamera_N'
