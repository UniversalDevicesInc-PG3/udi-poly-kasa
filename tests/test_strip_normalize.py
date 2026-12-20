"""HS300 Discover can hand a Plug; replacing it must keep the live session."""

from __future__ import annotations

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock

from kasa_compat import KasaException
from nodes.SmartStripNode import SmartStripNode
from strip_models import dev_is_strip_parent


def _run(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError('closed')
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


class _UnupdatedStrip:
    device_type = 'DeviceType.Strip'
    host = '192.168.1.119'

    @property
    def model(self):
        raise KasaException('You need to await update() to access the data')

    @property
    def children(self):
        raise KasaException('You need to await update() to access the data')


class _UpdatedHs300Plug:
    device_type = 'DeviceType.Plug'
    host = '192.168.1.119'
    model = 'HS300'
    children = [object(), object(), object()]

    def __init__(self, protocol=None):
        self.protocol = protocol
        self.disconnect = AsyncMock()


def _strip_node(dev):
    node = object.__new__(SmartStripNode)
    node.dev = dev
    node.host = '192.168.1.119'
    node.pfx = 'SmartStrip HS300:'
    node._invalid_strip_dev_logged = False
    node.controller = MagicMock()
    node.controller._dev_is_strip_parent = dev_is_strip_parent
    node.controller._close_device_quietly = AsyncMock()
    return node


def test_unupdated_smartstrip_normalize_does_not_read_model():
    strip = _UnupdatedStrip()
    node = _strip_node(strip)
    node.newdev = MagicMock()

    _run(node._normalize_strip_dev_a())

    assert node.dev is strip
    node.newdev.assert_not_called()
    node.controller._close_device_quietly.assert_not_called()
    assert node._invalid_strip_dev_logged is False


def test_updated_hs300_plug_reuses_discover_protocol():
    protocol = object()
    plug = _UpdatedHs300Plug(protocol=protocol)
    original_disconnect = plug.disconnect
    node = _strip_node(plug)
    replacement = _UnupdatedStrip()
    node._strip_from_existing_dev = MagicMock(return_value=(replacement, True))
    node.newdev = MagicMock()

    _run(node._normalize_strip_dev_a())
    _run(node._normalize_strip_dev_a())

    assert node.dev is replacement
    node._strip_from_existing_dev.assert_called_once_with(plug)
    node.newdev.assert_not_called()
    node.controller._close_device_quietly.assert_not_called()
    original_disconnect.assert_not_awaited()
    _run(plug.disconnect())


def test_updated_hs300_plug_without_protocol_closes_then_replaces():
    plug = _UpdatedHs300Plug(protocol=None)
    node = _strip_node(plug)
    replacement = _UnupdatedStrip()
    node.newdev = MagicMock(return_value=replacement)

    _run(node._normalize_strip_dev_a())

    assert node.dev is replacement
    node.newdev.assert_called_once_with()
    node.controller._close_device_quietly.assert_awaited_once_with(plug)


def test_strip_from_existing_dev_passes_protocol(monkeypatch):
    created = {}

    def fake_strip(host, protocol=None):
        created['host'] = host
        created['protocol'] = protocol
        return _UnupdatedStrip()

    monkeypatch.setattr(sys.modules['nodes.SmartStripNode'], 'SmartStrip', fake_strip)
    plug = _UpdatedHs300Plug(protocol=object())
    node = _strip_node(plug)

    replacement, reused = node._strip_from_existing_dev(plug)

    assert reused is True
    assert created['host'] == '192.168.1.119'
    assert created['protocol'] is plug.protocol
    assert isinstance(replacement, _UnupdatedStrip)


def test_unupdated_model_is_not_a_strip_parent():
    assert not dev_is_strip_parent(_UnupdatedStrip())
