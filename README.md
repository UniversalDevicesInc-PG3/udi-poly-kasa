
[![Build Status](https://travis-ci.org/jimboca/udi-poly-kasa.svg?branch=master)](https://travis-ci.org/jimboca/udi-kasa)

# UDI Polyglot V3 Kasa Nodeserver

This is the [TP Link Kasa](https://www.kasasmart.com/us) Poly for the [Universal Devices Polisy](https://www.universal-devices.com) with [Polyglot Version 3 (PG3)](https://github.com/UniversalDevicesInc/pg3)

(c) JimBoCA aka Jim Searle
MIT license.

This node server is intended to support all devices supported by the [Python Kasa Library](https://github.com/python-kasa/python-kasa)

This nodeserver relies on a mostly undocumented and unofficially supported local API which of course TP-Link could break at any time, and has in the past, but luckily others figure it out.

## Help

If you have any issues are questions you can ask on [PG3 Kasa SubForum](https://forum.universal-devices.com/forum/313-kasa-tp-link/) or report an issue at [PG3 Kasa Github issues](https://github.com/UniversalDevicesInc-PG3/udi-poly-kasa/issues).

## Moving from PG2

There are a few ways to move.

### Backup and Restore

The best way to move from PG2 to PG3 is to backup on PG2 and restore on PG3, but the only option is to do all your nodeservers at once.  I don't have much information on this method, if you have questions please ask on the PG3 forum.

### Delete and add

If you can't or don't want backup/restore then you can delete the NS on PG2 and install on the same slot on PG2.  All node addresses will stay the same so all your programs should work after doing an update and save on each one, or rebooting the ISY, especially any using the Controller node since it's ST value has changed.

### Add then delete

Another option is to install in a new slot then go edit all your programs and scenes that reference the nodes and switch to the new slots. 


## Installation

This nodeserver will only work on a machine running on your local network, it will not work with Polyglot Cloud until TP-Link releases a public API for their cloud interface.

1. Backup Your ISY in case of problems!
   * Really, do the backup, please
2. Go to the Polyglot Store in the UI and install.
3. Open the admin console (close and re-open if you had it open) and you should see a new node 'Kasa Controller'
4. The auto-discover should automatically run and find your devices and add them.  Verify by checking the nodeserver log
   * While this is running you can view the nodeserver log in the Polyglot UI to see what it's doing

## Usage

This node server makes every attempt to handle devices which are not responding for any reason, like they are unplugged or powered off.  When a device is Discovered it is remembered, so if it doesn't respond on the next discovery it will still be an active device and when powered up it will be seen as connected.

The node server does not require reserved IP addresses. Each device is remembered by MAC address. When Discover finds that MAC at a new IP, the plugin saves the new address and reconnects. Long-poll Discover does this when **`auto_discover`** is on. You can also run **Discover** yourself. A device that is only reached through a **Kasa devices** row is updated when that row's name matches the device and the old IP is no longer the live address. If a known camera answers UDP broadcast, the plugin saves a changed camera IP from that reply even while **`ignore_battery_cameras`** is true.

### Configuration Parameters

#### change_node_names

This defaults to false. When set to true, IoX node names are changed to match the Kasa app alias on first add and after each successful device update (short poll, long poll, and reconnect). HS300 outlet names sync when the parent strip updates.
Note: there is currently a bug in PG3 so renames during long poll may not persist until the node server is restarted.

#### ignore_battery_cameras

This defaults to **true**. While it is on, the plugin still discovers battery/solar cameras and cameras whose model is not yet known, keeps their IoX nodes, and lists them on **Known Kasa Devices**. It does not log in or poll those cameras. Classification uses the camera's reported power when discovery or the hub provides it, with a model list as fallback. Wired cameras, hubs, plugs, switches, and bulbs keep working. Set **`ignore_battery_cameras`** to **false** to poll battery cameras again. See **CONFIG.md**.

#### TPAP / nested python-kasa (3.3.31+)

As of **3.3.31**, install clones nested [python-kasa](https://github.com/jimboca/python-kasa) branch **`tpap-gmpy2-mpz-fix`** (TPAP transport for devices such as **KP125M**, plus a FreeBSD `gmpy2.mpz` fix) and enables it by default. Requires **git** on the PG3 host.

**FreeBSD / eISY:** if pip cannot install TPAP deps, install once then restart the Node Server:

```bash
pkg install py311-ecdsa py311-passlib
```

Advanced override parameters (usually leave defaults):

- **`dev_python_kasa`** — `true` / `false` (default `true` in 3.3.31+).
- **`dev_python_kasa_repo`** — git URL (default `https://github.com/jimboca/python-kasa.git`).
- **`dev_python_kasa_branch`** — git branch (default `tpap-gmpy2-mpz-fix` for TPAP plugs such as KP125M). Use **`H500Hub`** only when you need Tapo H500 hub/camera library fixes that are not on the TPAP branch yet; see **CONFIG.md**.

Changing these restarts the Node Server automatically (including when you change **`dev_python_kasa_branch`**); while enabled, each start checks out the branch and runs `git pull --ff-only` before kasa loads. A diverged checkout, or one whose local edits block checkout, is deleted and cloned again. See **CONFIG.md**.

## Kasa Devices

### Known working

The known list of supported devices models are:
  - HS100 (US)
  - HS110 (US)
  - HS220 (US)
  - HS300 (US) SmartStrip
  - KL110 (US)
  - KL120 (US)
  - KL130 (US)
  - KL430 (US) LightStrip
  - C200, C260 (Tapo cameras)
  - H500 (Tapo hub with child cameras)

If you have another device not listed and it is working properly please let me know.

### Tapo cameras and hubs

Tapo cameras appear as IoX nodes with **Camera State** (privacy lens on/off), **Connected**, **Motion Detection** (whether motion alerts are armed in the Tapo app — not live motion events), **Notifications** (Tapo/Kasa app push alerts), and **24/7 Capture** (continuous SD recording vs detection recording). Use **Set Notifications** to mute app alerts while the camera keeps recording and detecting. Use **Set 24/7 Capture** to switch between continuous all-day recording and detection recording. Battery-powered models also expose **Battery Level**. IoX shows them with the **MotionSensor** icon (profile 2.1.0.17+).

- **Standalone cameras** on your LAN are added as top-level nodes.
- **Hub-paired cameras** (e.g. on an H500) are added as children under the hub node (each camera keeps its own MAC as the IoX address). If the same camera is visible both ways, the plugin keeps the hub-child node and removes the duplicate standalone node.
- **Wired cameras** such as C200, C211, C260, and C560WS stay in the plugin while **`ignore_battery_cameras`** is true (the default).
- **Solar / battery cameras** are not polled by default so polling does not drain them. The plugin still discovers them, keeps their IoX nodes, and lists them on **Known Kasa Devices**. It treats a camera as battery/solar when discovery or the hub reports battery power, or when the model is a known battery camera such as C402 or C425. Set **`ignore_battery_cameras`** to **false** to poll them. Sleeping cameras may show disconnected while offline.
- The configuration page **Known Kasa Devices** table lists each device **Model** and **Power** (`Hardwired`, `Battery`, or `Solar`), including battery cameras that are not being polled. A strip outlet **Model** is `Socket <n> for <parent>` instead of `Socket for HS300(US)`.

IoX cannot display video streams. To view RTSP locally, use the Tapo app's **Camera Account** credentials (Advanced Settings) with an external player (VLC, Frigate, etc.). The plugin uses your TP-Link cloud **user** / **password** for device control.

#### Hub-deferred cameras

On Tapo H500 (and similar hubs), the local hub API often reports paired cameras (`child_num > 0`) but returns an **empty** `getChildDeviceList`. The plugin still creates hub-child camera nodes from the **Tapo cloud roster** and/or LAN Discover, but marks them **hub-deferred**: control and status go over the camera’s own Wi‑Fi IP (`camera_host`), not through hub `controlChild`. The cloud roster is loaded at startup and when you run **Discover**. It reuses one TP-Link login (the node server id) so long-poll Discover does not send a new-login or authorization notification to the Tapo/Kasa app.

**How to tell a camera is hub-deferred**

| Signal | Meaning |
|--------|---------|
| Nested under the hub in IoX | Hub-paired (may or may not be deferred) |
| **Connected** = false and **Error** = **Not ready** | Typical sleeping / not-yet-reachable hub-deferred cam (not “hub-deferred” by itself) |
| **Connected** = true | Camera answered on LAN (or as a live hub child); deferred flag may still be set in saved config |
| Polyglot notice about no known LAN IP / 24/7 Capture | Hub-deferred cam with no `camera_host` yet |
| Plugin logs `hub-deferred` / `hub lists no child` | Confirms deferred update path |

**Connected does not mean “hub-deferred.”** **Connected** only means the node communicated successfully on the last update. Hub-deferred is an internal/saved config flag (`hub_deferred`), not a separate IoX status. Use nesting under the hub plus **Error** = **Not ready** (while asleep) as the practical operator clues.

**How the plugin finds a sleeping camera’s IP**

1. Saved `camera_host` / host (from a previous wake or **Kasa devices** row).
2. Hub short-poll **targeted LAN rediscover** (~every 30s) when any hub-deferred cam still has no LAN IP — runs even if **`auto_discover` is off**.
3. **Query** on the hub or on a hub-deferred camera — same LAN rediscover, forced immediately (bypasses the short-poll rate limit).
4. Long-poll Discover when **`auto_discover` is on**, or a manual **Discover**.
5. Manual IP under **Kasa devices**.

When Discover sees a known hub camera awake, the plugin saves `camera_host`, sets **Connected**, and clears **Not ready**.

**How to fix a stuck hub-deferred camera**

1. Wake the camera in the Tapo app (live view) so it joins Wi‑Fi.
2. Prefer: press **Query** on that camera (or the hub), or wait one short-poll cycle / run **Discover**, and confirm **Connected** becomes true.
3. If solar models never show up on Discover (common for C675D): set **`ignore_battery_cameras`** to **false**, add the camera’s IP under **Kasa devices** while awake, then restart or **Discover**.
4. Confirm **user** / **password** are the TP-Link cloud account (same as the Tapo app), not a Camera Account / RTSP login. Saving a corrected password retries cloud login and device authentication immediately.
5. Do not expect hub LAN `controlChild` to wake or control these models on current H500 firmware — the plugin uses direct LAN once the IP is known.

**Commands (privacy, notifications, 24/7 Capture)** need a reachable camera (live hub child or known LAN IP). Sleeping hub-deferred cams with no `camera_host` cannot change those settings until an IP is learned.

### Unknown devices

All other simple plug and bulb devices should work, the nodeserver attempts to figure out the capabilities of the device instead of hardcoding based on the model.  But if you have an issue please add to [UDI Poly Kasa Issues](https://github.com/jimboca/udi-poly-kasa/issues) Feel free to Fork this repo and add support as you like and send me a pull request.

Non-dimmable plugs and strip outlets report **State** as On/Off (not a percentage). Bulbs and wall dimmers still use percent brightness on **State** where that applies.

**On** and **Off** on a strip outlet (KP400, HS300, and similar) control only that outlet. **On** and **Off** on the parent strip node apply to every outlet.

Discover can report an HS300 as a plug. The plugin converts that device to a strip parent on the same connection Discover already opened, then updates it before reading outlet data, so the strip can connect on startup. A restart also clears a leftover **Configuration handlers did not finish loading** notice once configuration has loaded and Discover has run. On eisy-ui, a first install now finishes custom-parameter defaults on the first start so Discover can run.

## Kasa Controller

This is the main node created by this nodeserver and manages the devices.

### Node Drivers
The settings for this node are

#### Node Server Connected
   * Status of nodeserver process, this should be monitored by a program if you want to know the status
#### TODO: Devices
   * The number of devices currently managed

### Node Commands

The commands for this node

#### Query
   * Poll's all devices and sets all status in the ISY
#### Discover
   * Runs discovery to find Kasa/Tapo devices on configured networks
#### Install Profile
   * This uploads the current profile into the ISY.
   * Typically this is not necessary, but sometimes the ISY needs the profile uploaded twice.

## Kasa Devices

The supported Kasa devices can have different status and commands, but these are the common ones.

### Node Drivers
The settings for this node are

#### Status (ST)
  * Status of device, on, off, or brightness.
#### Connected (GV0)
  * True if device is communicating. Does **not** indicate hub-deferred mode
    (see **Hub-deferred cameras** above).
#### Poll Device
  * If the device is going to be unplugged for a while, set this to False so node server will stop attempting to poll.
#### Many others
  * Depending on the type of device there will be many other drivers, which should be self explanitary.

#### Error (ERR)

Each Kasa device node exposes an **Error** status (profile name from `ST-ERR-NAME`). The value is an **index** (UOM 25): IoX shows a text label for each number, not the raw integer. This is the same pattern used by other PG3 plugins (for example HomeKit Hub **Error** on its controller). Maintainer notes on authoring index drivers live in the PG3 workspace rule `pg3-isy-index-drivers.mdc`.

The plugin sets **Error** from the device IP/host. All IoX nodes that share that host (for example HS300 parent and outlets) receive the same index. It clears to **OK** on the next successful device update.

| Index | IoX label | Meaning | When set |
|------:|-----------|---------|----------|
| 0 | OK | No fault | Successful `update()` / authentication |
| 1 | Authentication failed | Kasa rejected username/password | `AuthenticationError` while credentials are configured (including hub-deferred cameras that reject the LAN handshake) |
| 2 | Credentials not configured | No Kasa username/password in plugin config | `AuthenticationError` when username or password is missing |
| 3 | Host unreachable | TCP/connectivity failure | `KasaException` whose message indicates host down or connection refused |
| 4 | Communication error | Timeout or other Kasa protocol error | Other `KasaException` (including timed out) |
| 5 | Discovery failed | Could not resolve device on connect | Connect path message contains “unable to discover” |
| 6 | Host paused (circuit breaker) | Probes temporarily stopped after repeated failures | Per-host failure count reaches circuit-breaker threshold |
| 7 | Unknown error | Unexpected failure | Any other exception during `update()` |
| 8 | Not ready | Host reached but device info empty | Sleeping / hub-paired cameras returning `getDeviceInfo not found` |

**Related signals**

- **Auth Fail Count** (GV1): consecutive authentication failures for this host; resets to 0 when auth succeeds. Use for trending; **Error** is the categorical fault state.
- **Polyglot Notices**: human-readable text for the same events. An authentication failure is posted once per device until login succeeds or the TP-Link account changes. **Auth Fail Count** keeps incrementing. Notices clear on success; **Error** returns to OK at the same time.
- **Connected** (GV0): whether the node is considered online in IoX; can be false while **Error** is OK (for example user disabled polling). Sleeping hub-deferred / battery cameras should show **Error** = **Not ready**, not **OK**.

**ISY programs** — compare the **Error** status numeric value (0 = healthy). Example condition: Error is not 0, or Error is 1 for auth problems only. Indices are stable; see `device_errors.py` and `tests/test_device_errors.py` in the plugin repo.

Requires profile **2.1.0.16** or newer (run **Install Profile** on the Kasa Controller if **Error** or **Auth Fail Count** do not appear on existing nodes, or after adding the **Not ready** index).

#### Auth Fail Count (GV1)

Read-only counter of consecutive authentication failures for the device host. Resets to 0 after a successful update. Pair with **Error** index 1 or 2 for auth troubleshooting.

### Node Commands

The commands for these nodes

#### Query
  * Refresh this device’s status. IoX gets the Query result immediately; **State**
    updates when the device responds. On a **hub-deferred** camera (or the **hub**),
    also forces a LAN rediscover for deferred cams missing a LAN IP — useful
    right after waking the camera in the Tapo app (see **Hub-deferred cameras**).
#### On, Off
  * Turn device on or off
  * On a dimmable bulb or wall dimmer, **On** also accepts an optional percent
    from 0 to 100 (same scale as **State**). That is what Alexa sends for
    “set the light to 50%”. **On** with no percent still turns the device on.
    **Set Brightness** remains 1–254 for programs and REST.

# Issues

If you have an issue where the nodes are not showing up properly, open the Polyglot UI and go to Kasa -> Details -> Log, and click 'Download Log Package' and send that to JimBo.Automates@gmail.com as an email attachment, or send it in a PM [Universal Devices Forum](https://forum.universal-devices.com/messenger)

# Upgrading

Restart the Kasa nodeserver by selecting it in the Polyglot dashboard and select Control -> Restart, then watch the log to make sure everything goes well.

# Changelog

See [CHANGELOG.md](CHANGELOG.md) for release notes.
