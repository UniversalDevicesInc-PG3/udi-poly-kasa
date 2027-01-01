"""Tests for ignore_battery_cameras: keep nodes, skip polling."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from camera_helpers import camera_classified_wired
from conftest import make_controller_stub
from nodes.Controller import Controller


def _bind(ctrl, *names):
    for name in names:
        setattr(ctrl, name, getattr(Controller, name).__get__(ctrl, Controller))


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _controller(**overrides):
    ctrl = make_controller_stub(**overrides)
    ctrl.ignore_battery_cameras = overrides.get(
        'ignore_battery_cameras', True
    )
    _bind(
        ctrl,
        'battery_cameras_ignored',
        '_is_camera_dev',
        '_is_camera_cfg',
        '_is_camera_node',
        'should_ignore_camera',
        '_log_ignored_camera',
        '_purge_ignored_battery_cameras',
        '_cfg_iox_address',
        'get_device_cfg',
        'cfg_to_dict',
        'smac',
        '_buffer_camera_snapshots_for_adoption',
        '_cloud_roster_camera_ignored',
        '_remember_cloud_camera_aliases',
        '_apply_cloud_camera_roster',
        '_remember_camera_alias',
        '_norm_camera_mac',
        '_norm_camera_device_id',
        'hub_deferred_cameras_missing_lan_host',
        'lan_host_for_hub_camera',
        '_tapo_hub_known',
        '_has_saved_hub_cfg',
        '_has_hub_node',
        '_is_hub_cfg',
        '_known_camera_for_dev',
        '_note_camera_udp_host',
        '_existing_node_for_dev',
        '_cfg_for_dev',
        '_node_identity_key',
        '_refresh_hub_deferred_camera_lan_host',
        '_adopt_discovered_host',
    )
    ctrl._deferred_hub_cameras = []
    ctrl._camera_alias_cache = {}
    return ctrl


class _Cam:
    def __init__(self, model=None, host='192.168.1.118'):
        self.device_type = 'DeviceType.Camera'
        self.mac = '78205129ef61'
        self.host = host
        self.model = model
        self.alias = 'Cam'
        self.device_id = None
        self.parent = None
        self.modules = {}


class _Plug:
    device_type = 'DeviceType.Plug'
    mac = 'aabbccddeeff'
    host = '192.168.1.50'
    model = 'HS103'
    alias = 'Lamp'


def test_ignore_defaults_true_when_flag_unset():
    ctrl = object.__new__(Controller)
    assert Controller.battery_cameras_ignored(ctrl) is True


def test_camera_classified_wired_c260_not_c675d_or_unknown():
    assert camera_classified_wired(dev=_Cam('C260')) is True
    assert camera_classified_wired(dev=_Cam('C675D')) is False
    assert camera_classified_wired(dev=_Cam(None)) is False
    assert camera_classified_wired(cfg={'model': 'C200'}) is True


def test_battery_and_unknown_cameras_skipped_when_ignore_on():
    ctrl = _controller(ignore_battery_cameras=True)
    assert ctrl.should_ignore_camera(dev=_Cam('C675D')) is True
    assert ctrl.should_ignore_camera(dev=_Cam(None)) is True
    assert ctrl.should_ignore_camera(
        cfg={'type': 'DeviceType.Camera', 'model': 'C675D', 'battery': True}
    ) is True
    assert ctrl.should_ignore_camera(
        node=SimpleNamespace(
            id='SmartCamera_B',
            cfg={'type': 'DeviceType.Camera', 'model': 'C675D'},
            dev=None,
        )
    ) is True


def test_c402_skipped_from_model_fallback_and_discovery_power():
    ctrl = _controller(ignore_battery_cameras=True)
    assert ctrl.should_ignore_camera(dev=_Cam('C402')) is True
    assert ctrl.should_ignore_camera(
        cfg={'type': 'DeviceType.Camera', 'model': 'C402'}
    ) is True
    future = _Cam('FUTURECAM', host='192.168.1.141')
    future.mac = '58d812348b7d'
    ctrl._on_discovered_raw({
        'meta': {'ip': future.host, 'port': 20004},
        'discovery_response': {
            'result': {
                'device_model': 'FUTURECAM',
                'mac': future.mac,
                'ip': future.host,
                'power': 'BATTERY',
                'battery_percent': 64,
            }
        },
    })
    assert ctrl.should_ignore_camera(dev=future) is True
    assert ctrl.should_ignore_camera(dev=_Cam('C211')) is False
    assert ctrl.should_ignore_camera(dev=_Cam('C560WS')) is False


def test_wired_camera_and_plug_kept_when_ignore_on():
    ctrl = _controller(ignore_battery_cameras=True)
    assert ctrl.should_ignore_camera(dev=_Cam('C260')) is False
    assert ctrl.should_ignore_camera(dev=_Cam('C200')) is False
    assert ctrl.should_ignore_camera(dev=_Plug()) is False
    assert ctrl.should_ignore_camera(
        cfg={'type': 'DeviceType.Plug', 'model': 'HS103'}
    ) is False
    assert ctrl.should_ignore_camera(
        cfg={'type': 'DeviceType.Camera', 'model': 'C260'}
    ) is False


def test_known_wired_camera_kept_when_discovery_model_missing():
    ctrl = _controller(ignore_battery_cameras=True)
    node = SimpleNamespace(
        id='SmartCamera_N',
        address='78205129ef61',
        host='192.168.1.118',
        cfg={'type': 'DeviceType.Camera', 'model': 'C260', 'mac': '78205129ef61'},
        dev=None,
    )
    ctrl.nodes_by_mac = {'78205129ef61': node}
    ctrl.poly.getNode.return_value = node
    assert ctrl.should_ignore_camera(dev=_Cam(None)) is False


def test_udp_reply_updates_known_camera_ip_without_polling():
    ctrl = _controller(ignore_battery_cameras=True)
    node = SimpleNamespace(
        id='SmartCamera_N',
        name='Front Cam',
        address='78205129ef61',
        host='192.168.1.118',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C260',
            'mac': '78205129ef61',
            'host': '192.168.1.118',
            'address': '78205129ef61',
        },
        dev=None,
        primary_node=None,
        set_connected=MagicMock(),
        child_nodes=[],
    )
    ctrl.nodes_by_mac = {'78205129ef61': node}
    ctrl.poly.getNode.return_value = node
    ctrl.save_cfg = MagicMock()
    ctrl._close_device_quietly = AsyncMock()
    ctrl._follow_parent_host_change = MagicMock()
    dev = _Cam('C260', host='192.168.1.200')
    dev.update = AsyncMock()
    assert _run(ctrl._note_camera_udp_host(dev)) is True
    assert node.host == '192.168.1.200'
    assert node.cfg['host'] == '192.168.1.200'
    ctrl.save_cfg.assert_called()
    dev.update.assert_not_called()


def test_udp_reply_updates_saved_camera_cfg_host():
    ctrl = _controller(ignore_battery_cameras=True)
    cfg = {
        'type': 'DeviceType.Camera',
        'model': 'C675D',
        'battery': True,
        'mac': 'ACA7F1DAD82B',
        'host': '192.168.1.103',
        'camera_host': '192.168.1.103',
        'address': 'aca7f1dad82b',
    }
    ctrl.Data = {'aca7f1dad82b': json.dumps(cfg)}
    ctrl.save_cfg = MagicMock()
    ctrl.poly.getNode.return_value = None
    dev = _Cam('C675D', host='192.168.1.144')
    dev.mac = 'ACA7F1DAD82B'
    dev.update = AsyncMock()
    assert _run(ctrl._note_camera_udp_host(dev)) is True
    saved = ctrl.save_cfg.call_args[0][0]
    assert saved['host'] == '192.168.1.144'
    assert saved['camera_host'] == '192.168.1.144'
    dev.update.assert_not_called()


def test_discover_add_device_notes_ip_then_skips_ignored_camera():
    ctrl = _controller(ignore_battery_cameras=True)
    _bind(ctrl, 'discover_add_device', 'is_unsupported_discovered_type')
    ctrl._discover_batch = []
    ctrl._close_device_quietly = AsyncMock()
    ctrl.is_unsupported_discovered_type = MagicMock(return_value=False)
    ctrl._note_camera_udp_host = AsyncMock(return_value=True)
    dev = _Cam('C675D', host='192.168.1.144')
    ctrl._keep_unpolled_camera = MagicMock(return_value=True)
    assert _run(ctrl.discover_add_device(dev)) is True
    ctrl._note_camera_udp_host.assert_awaited_once_with(dev)
    ctrl._keep_unpolled_camera.assert_called_once_with(dev)
    ctrl._close_device_quietly.assert_awaited_once_with(dev)
    assert ctrl._discover_batch == []


def test_flag_false_allows_battery_cameras():
    ctrl = _controller(ignore_battery_cameras=False)
    assert ctrl.should_ignore_camera(dev=_Cam('C675D')) is False
    assert ctrl.should_ignore_camera(dev=_Cam(None)) is False


def test_update_dev_skips_ignored_camera_without_polling():
    ctrl = _controller(ignore_battery_cameras=True)
    _bind(ctrl, 'update_dev')
    dev = _Cam('C675D')
    dev.update = AsyncMock()
    assert _run(ctrl.update_dev(dev)) is False
    dev.update.assert_not_called()


def test_update_dev_polls_wired_camera_when_ignore_on():
    ctrl = _controller(ignore_battery_cameras=True)
    _bind(
        ctrl,
        'update_dev',
        'host_should_skip',
        'host_record_success',
        'host_record_failure',
    )
    ctrl.host_should_skip = MagicMock(return_value=False)
    ctrl.host_record_success = MagicMock()
    ctrl.change_node_names = False
    ctrl._set_host_auth_fail_count = MagicMock()
    ctrl._set_host_device_err = MagicMock()
    ctrl.clear_device_notice = MagicMock()
    dev = _Cam('C260')
    dev.update = AsyncMock()
    assert _run(ctrl.update_dev(dev)) is True
    dev.update.assert_awaited_once()


def test_discover_add_device_keeps_battery_camera_without_polling():
    ctrl = _controller(ignore_battery_cameras=True)
    _bind(ctrl, 'discover_add_device', 'is_unsupported_discovered_type')
    ctrl._discover_batch = []
    ctrl._close_device_quietly = AsyncMock()
    ctrl.is_unsupported_discovered_type = MagicMock(return_value=False)
    ctrl._keep_unpolled_camera = MagicMock(return_value=True)
    ctrl._note_camera_udp_host = AsyncMock(return_value=True)
    dev = _Cam('C675D')
    assert _run(ctrl.discover_add_device(dev)) is True
    ctrl._keep_unpolled_camera.assert_called_once_with(dev)
    ctrl._close_device_quietly.assert_awaited_once_with(dev)
    assert ctrl._discover_batch == []


def test_discover_add_device_keeps_wired_camera():
    ctrl = _controller(ignore_battery_cameras=True)
    _bind(ctrl, 'discover_add_device', 'is_unsupported_discovered_type')
    ctrl._discover_batch = []
    ctrl._close_device_quietly = AsyncMock()
    ctrl.is_unsupported_discovered_type = MagicMock(return_value=False)
    dev = _Cam('C260')
    assert _run(ctrl.discover_add_device(dev)) is True
    ctrl._close_device_quietly.assert_not_called()
    assert ctrl._discover_batch == [dev]


@patch('nodes.Controller.SmartCameraNode')
def test_add_device_node_adds_battery_camera_without_live_dev(MockCameraNode):
    ctrl = _controller(ignore_battery_cameras=True)
    ctrl.address = 'kasacontroller'
    ctrl.add_node = MagicMock()
    ctrl.save_cfg = MagicMock()
    _bind(
        ctrl,
        'add_device_node',
        '_normalize_dev_type',
        '_dev_default_name',
        '_session_has_device',
        '_node_identity_key',
        '_dev_attr',
        '_dev_model',
        '_dev_is_strip_parent',
        '_is_strip_parent_cfg',
        'smac',
    )
    ctrl.add_device_node(dev=_Cam('C675D'))
    MockCameraNode.assert_called_once()
    assert MockCameraNode.call_args[1]['dev'] is None
    ctrl.add_node.assert_called_once()


@patch('nodes.Controller.SmartPlugNode')
def test_add_device_node_still_adds_plug(MockPlugNode):
    ctrl = _controller(ignore_battery_cameras=True)
    ctrl.address = 'kasacontroller'
    ctrl.add_node = MagicMock()
    ctrl.poly.getNode.return_value = MagicMock(name='added_node')
    _bind(
        ctrl,
        'add_device_node',
        '_normalize_dev_type',
        '_dev_default_name',
        '_session_has_device',
        '_remember_session_node',
        '_node_identity_key',
        '_cfg_storage_key',
        '_dev_attr',
        '_dev_model',
        '_dev_is_strip_parent',
        '_is_strip_parent_cfg',
        'smac',
    )
    ctrl.add_device_node(dev=_Plug())
    MockPlugNode.assert_called_once()
    ctrl.add_node.assert_called_once()


def test_cloud_roster_skips_battery_keeps_wired():
    ctrl = _controller(ignore_battery_cameras=True)
    ctrl._tapo_hub_known = MagicMock(return_value=True)
    ctrl._apply_cloud_camera_roster([
        {
            'alias': 'SolarCam',
            'device_model': 'C675D',
            'device_type': 'SMART.IPCAMERA',
            'device_id': 'cam-batt',
            'mac': 'ACA7F1DAD82B',
        },
        {
            'alias': 'WiredCam',
            'device_model': 'C260',
            'device_type': 'SMART.IPCAMERA',
            'device_id': 'cam-wired',
            'mac': '78205129EF61',
        },
        {
            'alias': 'UnknownCam',
            'device_model': '',
            'device_type': 'SMART.IPCAMERA',
            'device_id': 'cam-unk',
            'mac': '112233445566',
        },
        {
            'alias': 'Pump 2',
            'device_model': 'C402',
            'device_type': 'SMART.IPCAMERA',
            'device_id': 'cam-c402',
            'mac': '58D812348B7D',
        },
    ])
    models = [snap.get('model') for snap in ctrl._deferred_hub_cameras]
    assert models == ['C675D', 'C260', None, 'C402']


def test_hub_missing_lan_host_includes_unpolled_battery_camera():
    ctrl = _controller(ignore_battery_cameras=True)
    battery = SimpleNamespace(
        id='SmartCamera_B',
        address='aca7f1dad82b',
        host='192.168.1.150',
        primary_node=SimpleNamespace(host='192.168.1.150'),
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C675D',
            'battery': True,
            'hub_deferred': True,
            'hub_parent': 'ccbabd1606d8',
            'mac': 'ACA7F1DAD82B',
        },
        dev=None,
    )
    wired = SimpleNamespace(
        id='SmartCamera_N',
        address='78205129ef61',
        host='192.168.1.150',
        primary_node=SimpleNamespace(host='192.168.1.150'),
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C260',
            'hub_deferred': True,
            'hub_parent': 'ccbabd1606d8',
            'mac': '78205129EF61',
        },
        dev=None,
    )
    nodes = {
        battery.address: battery,
        wired.address: wired,
    }
    ctrl.poly.getNodes.return_value = list(nodes)
    ctrl.poly.getNode.side_effect = lambda addr: nodes.get(addr)
    missing = ctrl.hub_deferred_cameras_missing_lan_host()
    assert [node.address for node in missing] == [
        battery.address,
        wired.address,
    ]


def test_purge_keeps_battery_camera_nodes_and_cfg():
    ctrl = _controller(ignore_battery_cameras=True)
    battery = SimpleNamespace(
        id='SmartCamera_B',
        name='Solar',
        address='aca7f1dad82b',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C675D',
            'battery': True,
            'address': 'aca7f1dad82b',
        },
        dev=None,
    )
    unknown = SimpleNamespace(
        id='SmartCamera_N',
        name='UnknownCam',
        address='112233445566',
        cfg={
            'type': 'DeviceType.Camera',
            'address': '112233445566',
        },
        dev=None,
    )
    wired = SimpleNamespace(
        id='SmartCamera_N',
        name='Wired',
        address='78205129ef61',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C260',
            'address': '78205129ef61',
        },
        dev=None,
    )
    plug = SimpleNamespace(
        id='SmartPlug_N',
        name='Lamp',
        address='aabbccddeeff',
        cfg={
            'type': 'DeviceType.Plug',
            'model': 'HS103',
            'address': 'aabbccddeeff',
        },
        dev=None,
    )
    nodes = {
        battery.address: battery,
        unknown.address: unknown,
        wired.address: wired,
        plug.address: plug,
    }
    ctrl.poly.getNodes.return_value = list(nodes)
    ctrl.poly.getNode.side_effect = lambda addr: nodes.get(str(addr).lower())
    ctrl.remove_device_node = MagicMock(return_value=True)
    ctrl.delete_cfg = MagicMock()
    ctrl.Data = {
        'aca7f1dad82b': json.dumps(battery.cfg),
        '112233445566': json.dumps(unknown.cfg),
        '78205129ef61': json.dumps(wired.cfg),
        'aabbccddeeff': json.dumps(plug.cfg),
        'saved-batt': json.dumps({
            'type': 'DeviceType.Camera',
            'model': 'C420',
            'battery': True,
            'address': 'ccddeeff0011',
        }),
    }
    ctrl._purge_ignored_battery_cameras()
    ctrl.remove_device_node.assert_not_called()
    ctrl.delete_cfg.assert_not_called()
