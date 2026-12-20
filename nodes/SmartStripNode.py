
from udi_interface import Node,LOGGER
import asyncio
from kasa import SmartStrip
from kasa_compat import SmartDeviceException
from nodes import SmartDeviceNode

class SmartStripNode(SmartDeviceNode):

    def __init__(self, controller, address, name, dev=None, cfg=None):
        self.ready = False
        self.name = name
        self._invalid_strip_dev_logged = False
        self.drivers = [
            # UOM 78 = On/Off (0/100); matches profile editor onoff (not percent).
            {'driver': 'ST', 'value': 0, 'uom': 78, 'name': 'State'},
            {'driver': 'GV0', 'value': 0, 'uom': 2, 'name': 'Connected'},
            {'driver': 'GV6', 'value': 1, 'uom': 2, 'name': 'Poll Device'},
        ]
        self.address = address
        self.connected = None
        if dev is not None:
            self.host = dev.host
            cfg['emeter'] = dev.has_emeter
        else:
            self.host = cfg['host']
        self.id = 'SmartStrip_'
        if cfg['emeter']:
            self.id += 'E'
        else:
            self.id += 'N'
        self.debug_level = 0
        self.st = None
        self.pfx = f"{self.name}:"
        self.child_nodes = []
        LOGGER.debug(f'{self.pfx} controller={controller} address={address} name={name} host={self.host}')
        controller.poly.subscribe(controller.poly.ADDNODEDONE,       self.add_node_done)
        # The strip is it's own parent since the plugs are it's children so
        # pass my adress as parent
        super().__init__(controller, address, address, name, dev, cfg)
        controller.poly.subscribe(controller.poly.START,  self.handler_start, address) 

    def handler_start(self):
        LOGGER.debug(f'{self.pfx} enter:')
        super(SmartStripNode, self).handler_start()
        self.ready = True
        LOGGER.debug(f'{self.pfx} exit')

    def add_node_done(self, data):
        if (data['address'] != self.address):
            return
        LOGGER.debug(f'{self.pfx} enter: data={data} address={self.address}')
        if self.controller.startup_in_progress:
            LOGGER.debug(f'{self.pfx} add_node_done deferred during startup')
            return
        if self.is_connected():
            self.update()
            self.add_children()

    def _needs_strip_replace(self):
        """True when Discover handed this strip node a non-strip parent."""
        if self.dev is None:
            return False
        # IotStrip sets DeviceType.Strip in __init__, before update(). Check
        # that first so a freshly constructed SmartStrip is not asked for
        # model/children, which raises "You need to await update()".
        if self._is_parent_strip_device():
            return False
        if not self.controller._dev_is_strip_parent(self.dev):
            self._log_invalid_strip_dev_once()
            return False
        return True

    def _strip_from_existing_dev(self, old):
        """Build a strip that keeps the Discover TCP session when possible.

        HS300 allows one XOR connection on port 9999. Replacing the updated
        Plug with ``SmartStrip(host)`` opens a second session and the strip
        refuses it with connection refused.
        """
        protocol = getattr(old, 'protocol', None)
        if protocol is not None:
            try:
                return SmartStrip(self.host, protocol=protocol), True
            except TypeError:
                LOGGER.debug(
                    '%s SmartStrip() rejected protocol reuse for %s',
                    self.pfx,
                    self.host,
                )
        return self.newdev(), False

    @staticmethod
    def _detach_dev_protocol(dev):
        """Stop the abandoned Discover device from closing a reused session."""
        async def _noop_disconnect():
            return None

        try:
            dev.disconnect = _noop_disconnect
        except Exception:
            pass

    def _normalize_strip_dev(self):
        """Ensure the live python-kasa object is a strip parent device."""
        if not self._needs_strip_replace():
            return
        LOGGER.debug(
            '%s replacing %s with SmartStrip for %s',
            self.pfx,
            getattr(self.dev, 'device_type', None),
            self.host,
        )
        replacement, reused = self._strip_from_existing_dev(self.dev)
        if reused:
            self._detach_dev_protocol(self.dev)
        self.dev = replacement

    async def _normalize_strip_dev_a(self):
        """Replace a Discover Plug with a strip, keeping the live session."""
        if not self._needs_strip_replace():
            return
        old = self.dev
        LOGGER.debug(
            '%s replacing %s with SmartStrip for %s',
            self.pfx,
            getattr(old, 'device_type', None),
            self.host,
        )
        replacement, reused = self._strip_from_existing_dev(old)
        if reused:
            LOGGER.debug(
                '%s reusing Discover session for SmartStrip %s',
                self.pfx,
                self.host,
            )
            self._detach_dev_protocol(old)
        else:
            await self.controller._close_device_quietly(old)
        self.dev = replacement

    async def connect_a(self):
        await self._normalize_strip_dev_a()
        return await super().connect_a()

    async def update_a(self):
        await self._normalize_strip_dev_a()
        return await super().update_a()

    def query(self):
        super().query()

    def _is_parent_strip_device(self):
        return str(getattr(self.dev, 'device_type', None)) == 'DeviceType.Strip'

    def _log_invalid_strip_dev_once(self):
        if self._invalid_strip_dev_logged:
            return
        self._invalid_strip_dev_logged = True
        LOGGER.warning(
            '%s expected strip parent device, got %s; treating this node as a leaf device',
            self.pfx,
            getattr(self.dev, 'device_type', None),
        )

    def _is_strip_plug_child(self, node):
        return (
            node is not self
            and getattr(node, 'id', '').startswith('SmartStripPlug_')
        )

    async def set_drivers_a(self,set_energy=True):
        if self.dev.is_on is True:
            self.set_on()
        else:
            self.set_off()
        if set_energy:
            await self._set_energy_a()

    async def set_state_a(self,set_energy=True):
        LOGGER.debug(f'{self.pfx} enter: dev={self._dev_desc(self.dev)}')
        if await self.update_a():
            if not self._is_parent_strip_device():
                self._log_invalid_strip_dev_once()
                await self.set_drivers_a(set_energy=set_energy)
                LOGGER.debug(f'{self.pfx} exit:  dev={self._dev_desc(self.dev)}')
                return
            if set_energy:
                await self._set_energy_a()
            # We dont update children since that forces an update on myself each time
            self.controller.sync_strip_child_names(self)
            await self.set_children_drivers_a(set_energy=set_energy)
            self.set_st_from_children()
        LOGGER.debug(f'{self.pfx} exit:  dev={self._dev_desc(self.dev)}')

    async def _set_energy_a(self):
        LOGGER.debug(f'{self.pfx} enter: dev={self._dev_desc(self.dev)}')
        await super()._set_energy_a()
        for node in self.child_nodes:
            if not self._is_strip_plug_child(node):
                continue
            await node._set_energy_a()
        LOGGER.debug(f'{self.pfx} exit:  dev={self._dev_desc(self.dev)}')

    # Called when connected is changed from False to True
    # On initial startup or a reconnect later
    def reconnected(self):
        LOGGER.debug(f'{self.pfx} enter: dev={self._dev_desc(self.dev)}')
        #try:
        #    self.set_all_drivers()
        #except Exception as ex:
        #    LOGGER.error(f'{self.pfx} set_all_drivers failed: {ex}',exc_info=True)
        if not self._is_parent_strip_device():
            self._log_invalid_strip_dev_once()
            self.child_nodes = []
            LOGGER.debug(f'{self.pfx} exit: dev={self._dev_desc(self.dev)}')
            return
        self.add_children()
        self.controller.sync_strip_child_names(self)
        LOGGER.debug(f'{self.pfx} exit: dev={self._dev_desc(self.dev)}')

    def add_children(self):
        if not self._is_parent_strip_device():
            self._log_invalid_strip_dev_once()
            self.child_nodes = []
            return
        LOGGER.info(f'{self.pfx} {self.dev.alias} has {len(self.dev.children)} child plugs')
        child_nodes = []
        for pnum in range(len(self.dev.children)):
            naddress = "{}{:02d}".format(self.address,pnum+1)
            nname    = self.dev.children[pnum].alias
            LOGGER.info(f"{self.pfx} adding plug num={pnum} address={naddress} name={nname}")
            node = self.controller.add_device_node(
                parent=self, address_suffix_num=pnum + 1, dev=self.dev.children[pnum],
            )
            if node in (False, None):
                LOGGER.error(
                    f'{self.pfx} Failed to add node num={pnum} '
                    f'address={naddress} name={nname}',
                )
            elif node is self or not self._is_strip_plug_child(node):
                LOGGER.error(
                    "%s Ignoring unexpected child node for %s: address=%s "
                    "type=%s id=%s",
                    self.pfx,
                    nname,
                    getattr(node, 'address', None),
                    type(node).__name__,
                    getattr(node, 'id', None),
                )
                if self.controller.remove_device_node(naddress, wait_for_pg3=True):
                    node = self.controller.add_device_node(
                        parent=self,
                        address_suffix_num=pnum + 1,
                        dev=self.dev.children[pnum],
                    )
            if node not in (False, None, self) and self._is_strip_plug_child(node):
                child_nodes.append(node)
        self.child_nodes = child_nodes

    async def set_children_drivers_a(self,set_energy=True):
        LOGGER.debug(f'{self.pfx} enter: {self._dev_desc(self.dev)}')
        for node in self.child_nodes:
            if not self._is_strip_plug_child(node):
                LOGGER.error(
                    "%s skipping invalid child node address=%s type=%s id=%s",
                    self.pfx,
                    getattr(node, 'address', None),
                    type(node).__name__,
                    getattr(node, 'id', None),
                )
                continue
            await node.set_drivers_a(set_energy=set_energy)
        LOGGER.debug(f'{self.pfx} exit: {self._dev_desc(self.dev)}')

    # Set my ST based on the children's current ST
    # This is called by the child when their ST changes
    # and by set_state_a above
    def set_st_from_children(self):
        LOGGER.debug(f'{self.pfx} enter: {self._dev_desc(self.dev)}')
        # Check if any node is on, update their status
        for node in self.child_nodes:
            if node.getDriver('ST') is None:
                LOGGER.warning(f'{self.pfx} node ST is None {node.name}')
            elif int(node.getDriver('ST')) > 0:
                LOGGER.debug(f'{self.pfx} node is on {node.name}')
                self.set_on()
                return
        self.set_off()
        LOGGER.debug(f'{self.pfx} exit: {self._dev_desc(self.dev)}')

    def newdev(self):
        return SmartStrip(self.host)

    def set_on(self):
        LOGGER.debug(f'enter: {self._dev_desc(self.dev)}')
        LOGGER.debug(f'{self.pfx} setDriver(ST,100)')
        self.setDriver('ST', 100, uom=78)
        self.st = True
        LOGGER.debug(f'exit: {self._dev_desc(self.dev)}')

    def set_off(self):
        LOGGER.debug(f'enter: {self._dev_desc(self.dev)}')
        LOGGER.debug(f'{self.pfx} setDriver(ST,0)')
        self.setDriver('ST', 0, uom=78)
        self.st = False
        LOGGER.debug(f'exit: {self._dev_desc(self.dev)}')

    def set_st(self,st):
        if st != self.st:
            if st:
                self.set_on()
            else:
                self.set_off()

    def cmd_set_on(self,command):
        for node in self.child_nodes:
            if not node.is_on():
                node.q_set_on()
        self._schedule(self.set_on_a())

    def cmd_set_off(self,command):
        for node in self.child_nodes:
            if node.is_on():
                node.q_set_off()
        self._schedule(self.set_off_a())

    # TODO: Querying the child nodes calls update on myself each time, really don't need that.
    def cmd_query_all(self,command):
        LOGGER.debug(f'{self.pfx} enter')
        self.query()
        for node in self.child_nodes:
            node.query()
        LOGGER.debug(f'{self.pfx} exit')

    def cmd_set_mon(self,command):
        super().cmd_set_mon(command)

    commands = {
        'DON': cmd_set_on,
        'DOF': cmd_set_off,
        'QUERY': query,
        'QUERY_ALL': cmd_query_all,
        'SET_MON': cmd_set_mon,
    }
