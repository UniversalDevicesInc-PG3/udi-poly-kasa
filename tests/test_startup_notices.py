"""Startup must clear and drop notices on poly.Notices, not a second Custom."""

from __future__ import annotations

from nodes.Controller import Controller


class _NoticesDict(dict):
    def delete(self, key):
        self.pop(key, None)

    def clear(self):
        super().clear()


def _controller():
    ctrl = object.__new__(Controller)
    ctrl.poly = type('Poly', (), {})()
    ctrl.poly.Notices = _NoticesDict({
        'startup': (
            'Configuration handlers did not finish loading in time; '
            'discover was skipped. Restart the node server or check PG3 logs.'
        ),
        'dev_192_168_1_119': 'old hs300 notice',
    })
    return ctrl


def test_clear_session_notices_wipes_poly_notices():
    ctrl = _controller()
    Controller._clear_session_notices(ctrl)
    assert ctrl.poly.Notices == {}


def test_drop_startup_notice_leaves_device_notices():
    ctrl = _controller()
    Controller._drop_startup_notice(ctrl)
    assert 'startup' not in ctrl.poly.Notices
    assert ctrl.poly.Notices['dev_192_168_1_119'] == 'old hs300 notice'


def test_controller_has_no_second_notices_object():
    assert 'Notices' not in Controller.__init__.__code__.co_names
