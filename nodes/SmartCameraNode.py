#
# TP Link Kasa / Tapo Smart Camera Node
#
from udi_interface import LOGGER
from camera_helpers import (
    battery_percent,
    camera_continuous_recording_enabled,
    camera_lan_host,
    camera_nodedef_id,
    camera_notifications_enabled,
    fetch_camera_record_plan_channel,
    hub_child_control_fallback_eligible,
    is_hub_child_camera_cfg,
    is_hub_deferred_camera_cfg,
    motion_detection_enabled,
    set_camera_continuous_recording_enabled,
    set_camera_notifications_enabled,
)
from device_errors import ERR_NOT_READY, ERR_OK
from kasa_compat import DeviceError
from nodes import SmartDeviceNode


class SmartCameraNode(SmartDeviceNode):

    def __init__(self, controller, primary, address, name, dev=None, cfg=None):
        self.debug_level = 0
        self.name = name
        self.hub_child = bool(
            is_hub_child_camera_cfg(cfg)
            or (dev is not None and getattr(dev, 'parent', None) is not None)
        )
        self.hub_deferred = bool(is_hub_deferred_camera_cfg(cfg))
        self.primary_node = controller.poly.getNode(primary) if self.hub_child else None
        if self.hub_child and self.primary_node is not None:
            self.pfx = f"{self.primary_node.name}:{self.name}:"
        else:
            self.pfx = f"{self.name}:"
        self.poll = not self.hub_child
        self.drivers = [
            {'driver': 'ST', 'value': 0, 'uom': 78, 'name': 'Camera State'},
            {'driver': 'GV0', 'value': 0, 'uom': 2, 'name': 'Connected'},
            {'driver': 'GV2', 'value': 0, 'uom': 2, 'name': 'Motion Detection'},
            {'driver': 'GV4', 'value': 0, 'uom': 2, 'name': 'Notifications'},
            {'driver': 'GV5', 'value': 0, 'uom': 2, 'name': '24/7 Capture'},
            {'driver': 'GV6', 'value': 1, 'uom': 2, 'name': 'Poll Device'},
        ]
        if dev is not None:
            self.id = camera_nodedef_id(dev=dev)
            if cfg is not None:
                cfg['battery'] = self.id.endswith('_B')
        elif cfg is not None:
            self.id = camera_nodedef_id(cfg=cfg, has_battery=cfg.get('battery'))
        else:
            self.id = 'SmartCamera_N'
        if self.id == 'SmartCamera_B':
            self.drivers.insert(3, {
                'driver': 'GV3',
                'value': 0,
                'uom': 51,
                'name': 'Battery Level',
            })
        super().__init__(controller, primary, address, name, dev, cfg)

    def _quick_probe_port(self):
        return 443

    def _ignored_battery_camera(self):
        checker = getattr(self.controller, 'should_ignore_camera', None)
        return bool(checker and checker(node=self, cfg=self.cfg, dev=self.dev))

    def handler_poll(self, polltype):
        if self._ignored_battery_camera():
            return
        super().handler_poll(polltype)

    async def connect_a(self):
        if self._ignored_battery_camera():
            return False
        if self.hub_child:
            if not self.hub_deferred:
                await self._resolve_hub_child_dev()
            return True
        return await super().connect_a()

    async def update_a(self):
        if self._ignored_battery_camera():
            return False
        if self.hub_child and self.hub_deferred:
            return await self._update_hub_deferred_a()
        if self.hub_child:
            await self._resolve_hub_child_dev()
        return await super().update_a()

    def _camera_err_host(self):
        """LAN IP used for per-camera ERR (not the hub host)."""
        hub_host = getattr(self.primary_node, 'host', None)
        return (
            camera_lan_host(cfg=self.cfg, dev=self.dev, hub_host=hub_host)
            or self.host
        )

    def _mark_hub_deferred_offline(self, reason):
        """Connected=False with Error=Not ready (expected for sleeping cams)."""
        LOGGER.debug('%s %s', self.pfx, reason)
        self.set_connected(False)
        host = self._camera_err_host()
        if host:
            self.controller._set_host_device_err(host, ERR_NOT_READY)

    async def _update_hub_deferred_a(self):
        hub_node = self.primary_node
        hub_host = getattr(hub_node, 'host', None) if hub_node else None
        if hub_node is not None:
            if self.controller.host_should_skip(hub_host):
                self._mark_hub_deferred_offline('hub host circuit-broken')
                return False
            if await self.controller.hub_node_update_a(hub_node):
                hub_dev = getattr(hub_node, 'dev', None)
                if hub_dev is not None and getattr(hub_dev, 'children', None):
                    child = await self._resolve_hub_child_dev()
                    if (
                        child is not None
                        and getattr(child, 'parent', None) is not None
                    ):
                        ret = await self.controller.update_dev(child)
                        if ret:
                            self.set_connected(True)
                            err_host = self._camera_err_host()
                            if err_host:
                                self.controller._set_host_device_err(
                                    err_host, ERR_OK
                                )
                        else:
                            # update_dev already set ERR; avoid connect-msg overwrite.
                            self.set_connected(False)
                        return ret
        if hub_host and self.controller.host_hub_protocol_degraded(hub_host):
            LOGGER.debug(
                '%s hub protocol degraded; skipping direct LAN fallback',
                self.pfx,
            )
            self._mark_hub_deferred_offline(
                'hub protocol degraded; no LAN fallback'
            )
            return False
        lan_host = self.controller.lan_host_for_hub_camera(
            mac=(self.cfg or {}).get('mac'),
            cfg=self.cfg,
            hub_host=hub_host,
            node_host=self.host,
        )
        if not lan_host:
            LOGGER.warning(
                '%s hub-deferred update has no camera LAN IP '
                '(hub lists no child; camera may still be awake on LAN)',
                self.pfx,
            )
            self._mark_hub_deferred_offline(
                'no camera LAN host for hub-deferred update'
            )
            return False
        # Persist IP learned from discover buffer / node host so later polls work.
        if is_hub_deferred_camera_cfg(self.cfg):
            self.controller._refresh_hub_deferred_camera_lan_host(
                self, lan_host
            )
        if self.dev is None or getattr(self.dev, 'host', None) != lan_host:
            self.dev = await self.controller.discover_single(host=lan_host)
        if self.dev is None:
            self._mark_hub_deferred_offline(
                f'camera not reachable at {lan_host}'
            )
            return False
        ret = await self.controller.update_dev(self.dev)
        hub_node = self.primary_node
        if hub_node is not None:
            self.controller._refresh_hub_camera_naming(hub_node)
        if ret:
            self.set_connected(True)
            self.controller._set_host_device_err(lan_host, ERR_OK)
        else:
            # update_dev already set ERR; avoid connect-msg overwrite.
            self.set_connected(False)
        return ret

    async def _resolve_hub_child_dev(self):
        """Return the live hub-child device, looking it up even when self.dev is None."""
        if not self.hub_child:
            return self.dev
        hub_node = self.primary_node
        if hub_node is None:
            return self.dev
        if not await self.controller.hub_node_update_a(hub_node):
            return self.dev
        hub_dev = getattr(hub_node, 'dev', None)
        if hub_dev is None:
            return self.dev
        target_id = (self.cfg or {}).get('device_id')
        target_mac = (self.cfg or {}).get('mac')
        smac = self.controller.smac
        for child in getattr(hub_dev, 'children', None) or []:
            child_id = getattr(child, 'device_id', None)
            child_mac = getattr(child, 'mac', None)
            if target_id and child_id == target_id:
                self.dev = child
                return child
            if target_mac and child_mac and smac(child_mac) == smac(target_mac):
                self.dev = child
                return child
        return self.dev

    async def _discover_camera_lan_dev(self, *, reason, cause=None):
        """Direct-LAN discover for hub-child control when hub path is unavailable."""
        hub_host = getattr(self.primary_node, 'host', None)
        lan_host = self.controller.lan_host_for_hub_camera(
            mac=(self.cfg or {}).get('mac'),
            cfg=self.cfg,
            hub_host=hub_host,
            node_host=self.host,
        )
        if not lan_host or lan_host == hub_host:
            if cause is not None:
                raise cause
            raise DeviceError(f'{self.pfx} no camera LAN host for {reason}')
        LOGGER.warning(
            '%s %s; trying direct LAN at %s',
            self.pfx,
            reason,
            lan_host,
        )
        if is_hub_deferred_camera_cfg(self.cfg):
            self.controller._refresh_hub_deferred_camera_lan_host(self, lan_host)
        lan_dev = await self.controller.discover_single(host=lan_host)
        if lan_dev is None:
            raise DeviceError(
                f'Camera not reachable at {lan_host} for {reason}'
            ) from cause
        await self.controller.update_dev(lan_dev)
        return lan_dev

    async def _set_camera_state_a(self, on):
        """Write camera privacy state. Raises on failure; never silently no-ops."""
        dev = self.dev
        if self.hub_child:
            dev = await self._resolve_hub_child_dev()
        if dev is None and self.hub_child:
            lan_dev = await self._discover_camera_lan_dev(
                reason='hub child not bound for privacy control',
            )
            await lan_dev.set_state(on)
            return
        if dev is None:
            raise DeviceError(f'{self.pfx} device not connected for privacy control')

        try:
            await dev.set_state(on)
            return
        except DeviceError as ex:
            if not self.hub_child or not hub_child_control_fallback_eligible(ex):
                raise
            lan_dev = await self._discover_camera_lan_dev(
                reason=f'hub child set_state failed ({ex})',
                cause=ex,
            )
            await lan_dev.set_state(on)

    async def _set_notifications_a(self, enable):
        """Toggle Tapo push notifications (recording/detection unchanged)."""
        dev = self.dev
        if self.hub_child:
            dev = await self._resolve_hub_child_dev()
        if dev is None and self.hub_child:
            lan_dev = await self._discover_camera_lan_dev(
                reason='hub child not bound for notifications',
            )
            await set_camera_notifications_enabled(lan_dev, enable)
            return
        if dev is None:
            raise DeviceError(f'{self.pfx} device not connected for notifications')

        try:
            await set_camera_notifications_enabled(dev, enable)
            return
        except DeviceError as ex:
            if not self.hub_child or not hub_child_control_fallback_eligible(ex):
                raise
            lan_dev = await self._discover_camera_lan_dev(
                reason=f'hub child set notifications failed ({ex})',
                cause=ex,
            )
            await set_camera_notifications_enabled(lan_dev, enable)

    async def _set_continuous_recording_a(self, enable):
        """Toggle continuous 24/7 SD capture (off switches to motion 24/7)."""
        dev = self.dev
        if self.hub_child:
            dev = await self._resolve_hub_child_dev()
        if dev is None and self.hub_child:
            lan_dev = await self._discover_camera_lan_dev(
                reason='hub child not bound for 24/7 capture',
            )
            await set_camera_continuous_recording_enabled(lan_dev, enable)
            return
        if dev is None:
            raise DeviceError(f'{self.pfx} device not connected for 24/7 capture')

        try:
            await set_camera_continuous_recording_enabled(dev, enable)
            return
        except DeviceError as ex:
            if not self.hub_child or not hub_child_control_fallback_eligible(ex):
                raise
            lan_dev = await self._discover_camera_lan_dev(
                reason=f'hub child set 24/7 capture failed ({ex})',
                cause=ex,
            )
            await set_camera_continuous_recording_enabled(lan_dev, enable)

    async def set_notifications_a(self, enable):
        LOGGER.debug('%s enter enable=%s', self.pfx, enable)
        if self.dev is None and not self.hub_child:
            raise DeviceError(f'{self.pfx} device not connected for notifications')
        await self._set_notifications_a(bool(enable))
        # Only update IoX after the device write succeeds.
        self.setDriver('GV4', 1 if enable else 0)
        await self.set_state_a(set_energy=False)
        LOGGER.debug('%s exit', self.pfx)

    def set_notifications(self, enable):
        self._run_coro(self.set_notifications_a(bool(enable)), 'set_notifications_a')

    def _continuous_recording_notice_key(self):
        return f'cont_rec_{self.address}'

    def _clear_continuous_recording_notice(self):
        key = self._continuous_recording_notice_key()
        try:
            self.poly.Notices.delete(key)
        except Exception:
            pass

    def _set_continuous_recording_notice(self, message):
        key = self._continuous_recording_notice_key()
        try:
            self.poly.Notices[key] = message
        except Exception:
            LOGGER.warning('%s could not set notice: %s', self.pfx, message)

    async def set_continuous_recording_a(self, enable):
        LOGGER.debug('%s enter enable=%s', self.pfx, enable)
        if self.dev is None and not self.hub_child:
            raise DeviceError(f'{self.pfx} device not connected for 24/7 capture')
        try:
            await self._set_continuous_recording_a(bool(enable))
        except DeviceError as ex:
            msg = str(ex)
            if 'no camera LAN host' in msg:
                self._set_continuous_recording_notice(
                    f'{self.name}: cannot set 24/7 Capture — camera has no '
                    f'known LAN IP (hub lists no child). The node server '
                    f'hunts for it on short poll while awake; or add its IP '
                    f'under Kasa devices / run Discover, then retry.'
                )
            else:
                self._set_continuous_recording_notice(
                    f'{self.name}: 24/7 Capture failed: {ex}'
                )
            raise
        self._clear_continuous_recording_notice()
        self.setDriver('GV5', 1 if enable else 0)
        await self.set_state_a(set_energy=False)
        LOGGER.debug('%s exit', self.pfx)

    def set_continuous_recording(self, enable):
        self._run_coro(
            self.set_continuous_recording_a(bool(enable)),
            'set_continuous_recording_a',
        )

    async def set_on_a(self):
        LOGGER.debug(f'{self.pfx} enter')
        if self.dev is None and not self.hub_child:
            raise DeviceError(f'{self.pfx} device not connected for privacy control')
        await self._set_camera_state_a(True)
        # Only update IoX after the device write succeeds.
        self.setDriver('ST', 100)
        await self.set_state_a(set_energy=False)
        LOGGER.debug(f'{self.pfx} exit')

    async def set_off_a(self):
        LOGGER.debug(f'{self.pfx} enter')
        if self.dev is None and not self.hub_child:
            raise DeviceError(f'{self.pfx} device not connected for privacy control')
        await self._set_camera_state_a(False)
        # Only update IoX after the device write succeeds.
        self.setDriver('ST', 0)
        await self.set_state_a(set_energy=False)
        LOGGER.debug(f'{self.pfx} exit')

    async def set_state_a(self, set_energy=True):
        if self._ignored_battery_camera():
            return
        try:
            ocon = self.connected
            if self.hub_child:
                if self.hub_deferred:
                    if not await self.update_a():
                        return
                elif self.primary_node is None or not await self.controller.hub_node_update_a(self.primary_node):
                    return
                else:
                    await self._resolve_hub_child_dev()
            elif not await self.update_a():
                return
            try:
                is_on = self.dev.is_on
            except Exception:
                return
            if is_on:
                self.setDriver('ST', 100)
            else:
                self.setDriver('ST', 0)
            motion = motion_detection_enabled(self.dev)
            if motion is not None:
                self.setDriver('GV2', 1 if motion else 0)
            notifications = camera_notifications_enabled(self.dev)
            if notifications is not None:
                self.setDriver('GV4', 1 if notifications else 0)
            # Record plan is a separate query (not in modular update). Skip when
            # hub-deferred cams are offline / have no LAN host to avoid hanging
            # the shared asyncio loop during short poll.
            if self.dev is not None and (
                not self.hub_deferred or self.connected
            ):
                channel = await fetch_camera_record_plan_channel(self.dev)
                continuous = camera_continuous_recording_enabled(
                    self.dev, channel=channel
                )
                if continuous is not None:
                    self.setDriver('GV5', 1 if continuous else 0)
            if self.id == 'SmartCamera_B':
                level = battery_percent(self.dev)
                if level is not None:
                    self.setDriver('GV3', level)
            if not ocon and self.connected:
                self.reconnected()
        except Exception as ex:
            LOGGER.error(f'{self.pfx} set_state_a failed: {ex}', exc_info=True)

    def query(self):
        """Force LAN rediscover for hub-deferred cams missing camera_host, then refresh."""
        if self._ignored_battery_camera():
            LOGGER.info(
                '%s Query skipped; battery camera polling is disabled',
                self.pfx,
            )
            self.reportDrivers()
            return
        LOGGER.info(f'{self.pfx} enter')
        LOGGER.info(f'{self.pfx} waiting for query results...')
        res = self._run_coro(self._query_a(), 'query/_query_a')
        LOGGER.info(f'{self.pfx} res={res}')
        LOGGER.info(f'{self.pfx} exit')

    async def _query_a(self):
        if self.hub_deferred:
            # Immediate hunt (bypass short-poll rate limit) so Query can catch
            # a brief wake window even when auto_discover is off.
            await self.controller.rediscover_hub_deferred_missing_lan_a(
                force=True
            )
        await self.set_state_a(set_energy=True)
        self.reportDrivers()

    def cmd_set_on(self, command):
        if self._ignored_battery_camera():
            LOGGER.info('%s On ignored; battery camera polling is disabled', self.pfx)
            return
        super().cmd_set_on(command)

    def cmd_set_off(self, command):
        if self._ignored_battery_camera():
            LOGGER.info('%s Off ignored; battery camera polling is disabled', self.pfx)
            return
        super().cmd_set_off(command)

    def cmd_set_mon(self, command):
        super().cmd_set_mon(command)

    def cmd_set_notifications(self, command):
        if self._ignored_battery_camera():
            LOGGER.info(
                '%s Set Notifications ignored; battery camera polling is disabled',
                self.pfx,
            )
            return
        val = int(command.get('value'))
        LOGGER.debug('%s SET_NOTIFICATIONS val=%s', self.pfx, val)
        self.set_notifications(bool(val))

    def cmd_set_continuous_recording(self, command):
        if self._ignored_battery_camera():
            LOGGER.info(
                '%s Set 24/7 Capture ignored; battery camera polling is disabled',
                self.pfx,
            )
            return
        val = int(command.get('value'))
        LOGGER.debug('%s SET_CONTINUOUS_RECORDING val=%s', self.pfx, val)
        self.set_continuous_recording(bool(val))

    commands = {
        'DON': cmd_set_on,
        'DOF': cmd_set_off,
        'SET_MON': cmd_set_mon,
        'SET_NOTIFICATIONS': cmd_set_notifications,
        'SET_CONTINUOUS_RECORDING': cmd_set_continuous_recording,
    }
