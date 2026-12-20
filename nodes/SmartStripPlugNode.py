#
# TP Link Kasa Smart StripPlug Node
#
# This code is used for StripPlugs
#
from udi_interface import Node,LOGGER
import asyncio
from kasa import SmartStrip
from kasa_compat import SmartDeviceException
from nodes import SmartDeviceNode
from strip_models import strip_plug_nodedef_id

class SmartStripPlugNode(SmartDeviceNode):

    def __init__(self, controller, primary, address, name, dev=None, cfg=None):
        # All StripPlugs have these.
        self.debug_level = 0
        self.name = name
        self.primary_node = controller.poly.getNode(primary)
        self.pfx = f"{self.primary_node.name}:{self.name}:"
        # We let our parent handle the polling
        self.poll = False
        # All devices have these.
        self.drivers = [
            # UOM 78 = On/Off (0/100); matches profile editor onoff (not percent).
            {'driver': 'ST', 'value': 0, 'uom': 78, 'name': 'State'},
            {'driver': 'GV0', 'value': 0, 'uom': 2, 'name': 'Connected'},
        ]
        if cfg is None:
            cfg = {}
        if dev is not None:
            # Figure out the id based in the device info
            has_emeter = SmartDeviceNode._dev_has_emeter(dev)
            self.id = strip_plug_nodedef_id(has_emeter=has_emeter)
            cfg['emeter'] = has_emeter
        else:
            # Cfg-only restore (startup / rediscover) must still set nodeDefId;
            # empty id is rejected by PG3 ("No valid API calls provided").
            self.id = strip_plug_nodedef_id(cfg=cfg)
            cfg.setdefault('emeter', self.id.endswith('_E'))
        super().__init__(controller, primary, address, name, dev, cfg)

    def start(self):
        LOGGER.debug(f'enter: {self.dev}')
        super().start()
        LOGGER.debug(f'exit: {self.dev}')

    def query(self):
        LOGGER.debug(f'{self.pfx} enter')
        super().query()
        LOGGER.debug(f'{self.pfx} exit')

    async def connect_a(self):
        # TODO: Confirm parent is connected?
        pass

    async def set_state_a(self,set_energy=True):
        LOGGER.debug(f'enter: dev={self.dev}')
        # This doesn't call set_energy, since that is only called on long_poll's
        # We don't use self.connected here because dev might be good, but device is unplugged
        # So then when it's plugged back in the same dev will still work
        primary = self.primary_node
        if primary is None or not hasattr(primary, 'update_a'):
            LOGGER.debug(f'{self.pfx} set_state_a skipped: strip parent not ready')
            return
        if await primary.update_a():
            LOGGER.debug(f'after parent update: dev={self.dev}')
            await self.set_drivers_a(set_energy=set_energy)
        LOGGER.debug(f'exit:  dev={self.dev}')

    async def set_drivers_a(self,set_energy=True):
        if self.dev is None:
            LOGGER.debug(f'{self.pfx} set_drivers_a skipped: no live child device yet')
            return
        if self.dev.is_on is True:
            self.brightness = 100
            LOGGER.debug(f'{self.pfx} setDriver(ST,100)')
            self.setDriver('ST', 100, uom=78)
        else:
            self.brightness = 0
            LOGGER.debug(f'{self.pfx} setDriver(ST,0)')
            self.setDriver('ST', 0, uom=78)
        if set_energy:
            await self._set_energy_a()

    def _sync_parent_st(self):
        """Parent State follows the outlets. Do not command the parent device.

        python-kasa strip `turn_on()` turns every outlet on. A child On used
        to schedule the parent's `set_on_a()`, so one outlet On switched the
        sibling on as well. Off only refreshed parent State, which is why
        Off stayed per-outlet.
        """
        primary = self.primary_node
        if primary is None or not hasattr(primary, 'set_st_from_children'):
            return
        primary.set_st_from_children()

    async def set_on_a(self):
        await super().set_on_a()
        self._sync_parent_st()

    async def set_off_a(self):
        await super().set_off_a()
        self._sync_parent_st()

    # The q versions are called by the parent
    def q_set_on(self):
        LOGGER.debug(f'enter: {self.dev}')
        super().cmd_set_on(False)
        LOGGER.debug(f'exit: {self.dev}')

    def q_set_off(self):
        LOGGER.debug(f'enter: {self.dev}')
        super().cmd_set_off(False)
        LOGGER.debug(f'exit: {self.dev}')

    def cmd_set_on(self,command):
        LOGGER.debug(f'enter: {self.dev}')
        super().cmd_set_on(command)
        LOGGER.debug(f'exit: {self.dev}')

    def cmd_set_off(self,command):
        LOGGER.debug(f'enter: {self.dev}')
        super().cmd_set_off(command)
        LOGGER.debug(f'exit: {self.dev}')

    def is_connected(self):
        primary = self.primary_node
        if primary is None or not hasattr(primary, 'is_connected'):
            return False
        return primary.is_connected()

    commands = {
        'DON': cmd_set_on,
        'DOF': cmd_set_off,
        'QUERY': query,
    }
