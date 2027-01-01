"""Tests for Known Kasa Devices config-table model and power columns."""
from __future__ import annotations

from types import SimpleNamespace

from conftest import make_controller_stub
from nodes.Controller import Controller


def _controller():
    ctrl = make_controller_stub()
    ctrl._camera_discovery_power = {}
    return ctrl


def test_known_device_records_include_model_and_power():
    ctrl = _controller()
    wired = SimpleNamespace(
        id='SmartCamera_N',
        name='Bay 1',
        address='8c902d23e79d',
        host='10.19.52.42',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C211',
            'mac': '8c902d23e79d',
            'host': '10.19.52.42',
            'address': '8c902d23e79d',
        },
        dev=None,
    )
    solar = SimpleNamespace(
        id='SmartCamera_B',
        name='Garden',
        address='aca7f1dad82b',
        host='10.19.52.40',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C420',
            'battery': True,
            'power': 'SOLAR',
            'mac': 'aca7f1dad82b',
            'host': '10.19.52.40',
            'address': 'aca7f1dad82b',
        },
        dev=None,
    )
    plug = SimpleNamespace(
        id='SmartPlug_N',
        name='Lamp',
        address='aabbccddeeff',
        host='10.19.52.50',
        cfg={
            'type': 'DeviceType.Plug',
            'model': 'HS103',
            'mac': 'aabbccddeeff',
            'host': '10.19.52.50',
            'address': 'aabbccddeeff',
        },
        dev=None,
    )
    nodes = {
        wired.address: wired,
        solar.address: solar,
        plug.address: plug,
    }
    ctrl.nodes_by_mac = nodes
    ctrl.poly.getNodes.return_value = list(nodes)
    ctrl.poly.getNode.side_effect = lambda addr: nodes.get(str(addr).lower())
    records = {
        rec['id']: rec for rec in Controller._collect_known_device_records(ctrl)
    }
    assert records[wired.address]['model'] == 'C211'
    assert records[wired.address]['power'] == 'Hardwired'
    assert records[solar.address]['model'] == 'C420'
    assert records[solar.address]['power'] == 'Solar'
    assert records[plug.address]['model'] == 'HS103'
    assert records[plug.address]['power'] == 'Hardwired'


def test_unpolled_battery_camera_stays_on_known_devices_table():
    ctrl = _controller()
    ctrl.ignore_battery_cameras = True
    battery = SimpleNamespace(
        id='SmartCamera_B',
        name='Pump 2',
        address='58d812348b7d',
        host='10.19.52.41',
        cfg={
            'type': 'DeviceType.Camera',
            'model': 'C402',
            'battery': True,
            'power': 'SOLAR',
            'mac': '58d812348b7d',
            'host': '10.19.52.41',
            'address': '58d812348b7d',
        },
        dev=None,
    )
    ctrl.nodes_by_mac = {battery.address: battery}
    records = {
        rec['id']: rec for rec in Controller._collect_known_device_records(ctrl)
    }
    assert records[battery.address]['model'] == 'C402'
    assert records[battery.address]['power'] == 'Solar'


def test_strip_socket_model_uses_socket_number_and_address():
    ctrl = _controller()
    parent = SimpleNamespace(
        id='SmartStrip_E',
        name='SmartStrip HS300',
        address='6c5ab06d8c16',
        host='192.168.1.119',
        cfg={
            'type': 'DeviceType.Strip',
            'model': 'HS300',
            'name': 'SmartStrip HS300',
            'mac': '6c5ab06d8c16',
            'address': '6c5ab06d8c16',
        },
        dev=None,
    )
    socket = SimpleNamespace(
        id='SmartStripPlug_E',
        name='Bersaglio eisy',
        address='6c5ab06d8c1602',
        host='192.168.1.119',
        cfg={
            'type': 'DeviceType.StripSocket',
            'model': 'Socket for HS300(US)',
            'name': 'Bersaglio eisy',
            'mac': '6c5ab06d8c16',
            'address': '6c5ab06d8c1602',
        },
        dev=None,
    )
    nodes = {
        parent.address: parent,
        socket.address: socket,
    }
    ctrl.nodes_by_mac = nodes
    records = {
        rec['id']: rec for rec in Controller._collect_known_device_records(ctrl)
    }
    assert records[socket.address]['name'] == 'Bersaglio eisy'
    assert records[socket.address]['model'] == 'Socket 2 for 6c5ab06d8c16'
    assert records[parent.address]['model'] == 'HS300'
