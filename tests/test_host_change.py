"""A known device found at a new IP must drop the old session and save the IP."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from nodes.Controller import Controller


def test_adopt_discovered_host_saves_ip_and_drops_old_session():
    ctrl = object.__new__(Controller)
    ctrl.save_cfg = MagicMock()
    ctrl._close_device_quietly = AsyncMock()
    ctrl.poly = MagicMock()
    ctrl.poly.getNodes.return_value = []

    dev = MagicMock()
    dev.parent = None
    dev.host = '192.168.1.40'
    node = MagicMock()
    node.name = 'Lamp'
    node.address = 'aabbccddeeff'
    node.id = 'SmartPlug'
    node.host = '192.168.1.40'
    node.cfg = {'host': '192.168.1.40', 'mac': 'AABBCCDDEEFF', 'type': 'SmartPlug'}
    node.dev = dev
    node.child_nodes = []
    node.set_connected = MagicMock()

    changed = asyncio.run(ctrl._adopt_discovered_host(node, '192.168.1.77'))

    assert changed is True
    assert node.host == '192.168.1.77'
    assert node.cfg['host'] == '192.168.1.77'
    assert node.dev is None
    ctrl.save_cfg.assert_called_once_with(node.cfg)
    ctrl._close_device_quietly.assert_awaited_once_with(dev)
    node.set_connected.assert_called_once_with(False)


def test_adopt_discovered_host_moves_strip_outlet_with_parent():
    ctrl = object.__new__(Controller)
    ctrl.save_cfg = MagicMock()
    ctrl._close_device_quietly = AsyncMock()
    ctrl.poly = MagicMock()
    ctrl.poly.getNodes.return_value = ['aabbccddeeff01']
    ctrl._node_is_strip_parent = MagicMock(return_value=True)
    ctrl.hub_child_camera_nodes = MagicMock(return_value=[])

    parent_dev = MagicMock()
    parent_dev.parent = None
    parent = MagicMock()
    parent.name = 'Strip'
    parent.address = 'aabbccddeeff'
    parent.id = 'SmartStrip_N'
    parent.host = '192.168.1.40'
    parent.cfg = {'host': '192.168.1.40'}
    parent.dev = parent_dev
    parent.set_connected = MagicMock()
    parent.child_nodes = []

    child = MagicMock()
    child.name = 'Outlet1'
    child.address = 'aabbccddeeff01'
    child.host = '192.168.1.40'
    child.cfg = {'host': '192.168.1.40'}
    child.dev = MagicMock()
    child.dev.parent = parent_dev
    child.hub_deferred = False
    child.set_connected = MagicMock()
    ctrl.poly.getNode.return_value = child

    changed = asyncio.run(ctrl._adopt_discovered_host(parent, '192.168.1.77'))

    assert changed is True
    assert child.host == '192.168.1.77'
    assert child.cfg['host'] == '192.168.1.77'
    assert child.dev is None
    child.set_connected.assert_called_once_with(False)
    ctrl.save_cfg.assert_any_call(child.cfg)


def test_adopt_discovered_host_ignores_same_ip():
    ctrl = object.__new__(Controller)
    ctrl.save_cfg = MagicMock()
    node = MagicMock()
    node.host = '192.168.1.40'
    node.cfg = {'host': '192.168.1.40'}
    node.dev = MagicMock()

    changed = asyncio.run(ctrl._adopt_discovered_host(node, '192.168.1.40'))

    assert changed is False
    ctrl.save_cfg.assert_not_called()
    assert node.dev is not None
