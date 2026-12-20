"""Strip outlet On must not command the parent strip device."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from nodes.SmartStripPlugNode import SmartStripPlugNode


def _make_outlet():
    node = object.__new__(SmartStripPlugNode)
    node.dev = MagicMock()
    node.pfx = 'Strip:Outlet1:'
    node.primary_node = MagicMock()
    node.primary_node.set_on_a = AsyncMock()
    node.primary_node.set_st_from_children = MagicMock()
    node._schedule = MagicMock()
    return node


def test_outlet_on_does_not_turn_on_parent_strip():
    node = _make_outlet()
    node.cmd_set_on({})
    node._schedule.assert_called_once()
    node.primary_node.set_on_a.assert_not_called()
    node.primary_node._schedule.assert_not_called()


def test_outlet_on_updates_parent_state_after_outlet_is_on():
    node = _make_outlet()
    node.set_state_a = AsyncMock()
    node._set_st_on_off = MagicMock()
    node.dev.turn_on = AsyncMock()

    asyncio.run(node.set_on_a())

    node.dev.turn_on.assert_awaited_once()
    node.primary_node.set_st_from_children.assert_called_once_with()
    node.primary_node.set_on_a.assert_not_called()


def test_outlet_off_updates_parent_state_without_parent_off():
    node = _make_outlet()
    node.set_state_a = AsyncMock()
    node._set_st_on_off = MagicMock()
    node.dev.turn_off = AsyncMock()

    asyncio.run(node.set_off_a())

    node.dev.turn_off.assert_awaited_once()
    node.primary_node.set_st_from_children.assert_called_once_with()
    node.primary_node.set_off_a.assert_not_called()
