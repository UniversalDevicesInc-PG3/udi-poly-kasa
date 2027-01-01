"""Tests for solar/battery camera model detection."""
from __future__ import annotations

from camera_helpers import (
    camera_classified_wired,
    camera_model_has_battery,
    camera_nodedef_id,
    camera_payload_has_battery,
    camera_power_label,
    camera_power_source_from_payload,
    dev_has_battery,
)


class _ShellCamera:
    model = 'C675D'
    modules = {}


def test_camera_model_has_battery_c675d():
    assert camera_model_has_battery('C675D') is True
    assert camera_model_has_battery('c675d') is True
    assert camera_model_has_battery('C260') is False


def test_camera_model_has_battery_c402_fallback():
    assert camera_model_has_battery('C402') is True
    assert camera_model_has_battery('C401') is True
    assert camera_model_has_battery('C403') is True
    assert camera_model_has_battery('C410') is True
    assert camera_model_has_battery('C211') is False
    assert camera_model_has_battery('C560WS') is False


def test_dev_has_battery_from_model_when_modules_missing():
    assert dev_has_battery(_ShellCamera()) is True


def test_camera_nodedef_id_uses_model_from_cfg():
    assert (
        camera_nodedef_id(cfg={'model': 'C675D'})
        == 'SmartCamera_B'
    )
    assert camera_nodedef_id(cfg={'model': 'C402'}) == 'SmartCamera_B'


def test_discovery_power_battery_even_if_model_unlisted():
    payload = {
        'result': {
            'device_model': 'FUTURECAM',
            'power': 'BATTERY',
            'battery_percent': 87,
        }
    }
    assert camera_payload_has_battery(payload) is True
    assert camera_power_source_from_payload(payload) == 'BATTERY'
    assert camera_classified_wired(
        snapshot={'model': 'FUTURECAM'},
        discovery=payload,
    ) is False


def test_solar_power_mode_is_battery_signal():
    payload = {'device_model': 'C420', 'power': 'SOLAR', 'battery_percent': 5}
    assert camera_power_source_from_payload(payload) == 'SOLAR'
    assert camera_power_label(
        model='C420', snapshot=payload, is_camera=True
    ) == 'Solar'


def test_wired_camera_payload_without_power_stays_wired():
    c211 = {
        'result': {
            'device_model': 'C211',
            'device_type': 'SMART.IPCAMERA',
        }
    }
    c560 = {'device_model': 'C560WS'}
    assert camera_payload_has_battery(c211) is False
    assert camera_classified_wired(snapshot={'model': 'C211'}, discovery=c211) is True
    assert camera_classified_wired(cfg={'model': 'C560WS'}, discovery=c560) is True
    assert camera_power_label(model='C211', is_camera=True) == 'Hardwired'
    assert camera_power_label(model='HS103', is_camera=False) == 'Hardwired'
