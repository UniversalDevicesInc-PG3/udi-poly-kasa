"""Pytest configuration: plugin root on sys.path and kasa stubs."""

from __future__ import annotations

import logging
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# Host Python may lack a working udi_interface (wrong interpreter / missing
# paho). Unit tests only need Node, LOGGER, Custom, and LOG_HANDLER.
try:
    from udi_interface import Node as _Node  # noqa: F401
except Exception:
    _udi = types.ModuleType('udi_interface')

    class Node:
        def __init__(self, *args, **kwargs):
            pass

    class Custom(dict):
        def __init__(self, *args, **kwargs):
            super().__init__()

    _udi.Node = Node
    _udi.Custom = Custom
    _udi.LOGGER = logging.getLogger('udi_interface')
    _udi.LOG_HANDLER = logging.NullHandler()
    sys.modules['udi_interface'] = _udi

try:
    import markdown2  # noqa: F401
except Exception:
    sys.modules['markdown2'] = MagicMock()

# Stub kasa exception types with real Exception subclasses (MagicMock breaks except).
_kasa_exc = types.ModuleType('kasa.exceptions')
for _name in ('AuthenticationError', 'KasaException', 'DeviceError'):
    setattr(_kasa_exc, _name, type(_name, (Exception,), {}))
_kasa_exc.SmartDeviceException = _kasa_exc.DeviceError
sys.modules['kasa.exceptions'] = _kasa_exc

if 'kasa' not in sys.modules:
    _kasa = MagicMock()
    _kasa.exceptions = _kasa_exc
    sys.modules['kasa'] = _kasa


def make_controller_stub(**overrides):
    """Minimal Controller instance without running __init__."""
    from nodes.Controller import Controller

    ctrl = object.__new__(Controller)
    ctrl.n_queue = []
    ctrl.add_node_timeout = 1.0
    ctrl._host_state = {}
    ctrl._host_breaker_threshold = 3
    ctrl.hub_update_coalesce_secs = 25.0
    ctrl._hub_update_locks = {}
    ctrl._hub_update_cache = {}
    ctrl.host_quick_probe_interval = 30.0
    ctrl.hub_deferred_lan_rediscover_interval = 30.0
    ctrl.hub_deferred_lan_rediscover_timeout = 5
    ctrl._hub_deferred_lan_rediscover_next = 0.0
    ctrl._hub_deferred_lan_rediscover_inflight = False
    ctrl._hub_deferred_lan_rediscover_touched = 0
    ctrl._deferred_hub_cameras = []
    ctrl._pending_device_adds = []
    ctrl.manual_networks = []
    ctrl.manual_devices = []
    ctrl.poly = MagicMock()
    ctrl.poly.network_interface = {'broadcast': '192.168.1.255'}
    ctrl.poly.getNodes.return_value = []
    ctrl.poly.getNode.return_value = None
    ctrl.nodes_by_mac = {}
    ctrl._hub_child_identities = set()
    ctrl.Data = {}
    # Existing camera tests cover the keep-cameras path unless they opt in.
    ctrl.ignore_battery_cameras = False
    ctrl._camera_discovery_power = {}
    ctrl._auth_fail_count = {}
    ctrl.set_device_notice = MagicMock()
    ctrl.clear_device_notice = MagicMock()
    for key, value in overrides.items():
        setattr(ctrl, key, value)
    return ctrl
