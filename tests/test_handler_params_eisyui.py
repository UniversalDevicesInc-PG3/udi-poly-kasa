"""eisy-ui does not echo customparams; seed every missing default in one pass."""

from __future__ import annotations

from unittest.mock import MagicMock

from conftest import make_controller_stub
from dev_python_kasa_bootstrap import default_branch, default_repo_url
from nodes.Controller import Controller


class _MemParams(dict):
    def load(self, data):
        self.clear()
        if data:
            self.update(data)

    def delete(self, key):
        self.pop(key, None)


class _Notices(dict):
    def delete(self, key):
        self.pop(key, None)


def _ready_controller(is_eisyui, stored=None):
    ctrl = make_controller_stub()
    ctrl.Parameters = _MemParams(stored or {})
    ctrl.handler_params_st = None
    ctrl.handler_data_st = True
    ctrl.credential_error = False
    ctrl.poly.pg3init = {'isEisyui': is_eisyui}
    ctrl.poly.Notices = _Notices()
    ctrl._purge_ignored_battery_cameras = MagicMock()
    ctrl._remember_cloud_credentials = MagicMock()
    ctrl._sync_dev_python_kasa = MagicMock()
    ctrl.save_cfg = MagicMock()
    ctrl.cfg_to_dict = MagicMock(side_effect=lambda data: data)
    return ctrl


def test_eisyui_seeds_all_missing_params_and_finishes():
    ctrl = _ready_controller(True, stored=None)
    Controller.handler_params(ctrl, None)
    defaults = Controller._param_defaults(ctrl)
    for key, default in defaults.items():
        assert ctrl.Parameters[key] == default
    assert ctrl.handler_params_st is True
    assert ctrl.change_node_names is False
    assert ctrl.auto_discover is True
    assert ctrl.Parameters['dev_python_kasa_repo'] == default_repo_url(None)
    assert ctrl.Parameters['dev_python_kasa_branch'] == default_branch(None)


def test_eisyui_partial_store_seeds_remaining_defaults():
    stored = {'change_node_names': 'false'}
    ctrl = _ready_controller(True, stored=stored)
    Controller.handler_params(ctrl, dict(stored))
    assert ctrl.Parameters['auto_discover'] == 'true'
    assert ctrl.Parameters['user'] == ''
    assert ctrl.handler_params_st is True


def test_pg3_seeds_one_missing_param_and_waits_for_echo():
    ctrl = _ready_controller(False, stored=None)
    Controller.handler_params(ctrl, None)
    assert ctrl.Parameters == {'change_node_names': 'false'}
    assert ctrl.handler_params_st is None
    assert not hasattr(ctrl, 'change_node_names')


def test_eisyui_migrates_master_branch_without_waiting_for_echo():
    stored = Controller._param_defaults(Controller.__new__(Controller))
    stored['dev_python_kasa_branch'] = 'master'
    ctrl = _ready_controller(True, stored=stored)
    Controller.handler_params(ctrl, dict(stored))
    assert ctrl.Parameters['dev_python_kasa_branch'] == default_branch(None)
    assert ctrl.handler_params_st is True
