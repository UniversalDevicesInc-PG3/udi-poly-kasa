"""HS300 Discover can hand a Plug; replacing it must not read model before update()."""

from __future__ import annotations

from unittest.mock import MagicMock

from kasa_compat import KasaException
from nodes.SmartStripNode import SmartStripNode
from strip_models import dev_is_strip_parent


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


def _strip_node(dev):
    node = object.__new__(SmartStripNode)
    node.dev = dev
    node.host = '192.168.1.119'
    node.pfx = 'SmartStrip HS300:'
    node._invalid_strip_dev_logged = False
    node.controller = MagicMock()
    node.controller._dev_is_strip_parent = dev_is_strip_parent
    return node


def test_unupdated_smartstrip_normalize_does_not_read_model():
    strip = _UnupdatedStrip()
    node = _strip_node(strip)
    node.newdev = MagicMock()

    node._normalize_strip_dev()

    assert node.dev is strip
    node.newdev.assert_not_called()
    assert node._invalid_strip_dev_logged is False


def test_updated_hs300_plug_is_replaced_with_smartstrip():
    node = _strip_node(_UpdatedHs300Plug())
    replacement = _UnupdatedStrip()
    node.newdev = MagicMock(return_value=replacement)

    node._normalize_strip_dev()
    node._normalize_strip_dev()

    assert node.dev is replacement
    node.newdev.assert_called_once_with()


def test_unupdated_model_is_not_a_strip_parent():
    assert not dev_is_strip_parent(_UnupdatedStrip())
