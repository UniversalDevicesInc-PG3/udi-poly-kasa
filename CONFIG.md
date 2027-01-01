

## Kasa Node Server Configuration

### Short Poll

The short poll time.  Not used for this node server.

### Long Poll

Long poll does the following
- Sends heartbeat DON/DOF to Controller node
- For devices that have poll enabled, updates device status
- If auto_discover is on, runs a discover looking for new devices

### Query

**Query** in the Admin Console returns as soon as the refresh is queued. **State** updates when the device answers. A repeated authentication failure is logged and posted as a Polyglot notice once per device until login succeeds or **user** / **password** changes. **Auth Fail Count** still increments on each failure.

### Custom Params

#### `user`

Your Kasa User Name

#### `password`

Your Kasa User Password

#### `change_node_names`

If set to true, IoX node names are changed to match the Kasa device alias when the node is first added and after each successful device update. HS300 outlet names sync from each child device's alias when the parent strip updates or reconnects.

#### `auto_discover`

If set to `true`, runs Discover looking for **new** devices on each long poll. Discover also matches a known device by MAC address when DHCP gives it a new IP, then saves that IP and reconnects.
Hub-deferred cameras that already exist but still lack a LAN IP are hunted on
**hub short poll** even when this is `false` (see **Offline solar / battery
cameras** below and README **Hub-deferred cameras**). While
**`ignore_battery_cameras`** is `true`, that hunt skips battery and
unclassified cameras.

#### `ignore_battery_cameras`

Default **`true`**. When `true`, the plugin still discovers battery/solar
cameras and cameras whose model is not yet known, adds or restores their IoX
nodes, and lists them on **Known Kasa Devices**. It does **not** log in, poll,
Query, or send camera commands to those cameras, whether they are standalone
on the LAN or paired to a hub. Classification uses the camera's reported power
when UDP discovery or the hub child list provides it (`BATTERY` / `SOLAR` /
`battery_percent`). A model list is the fallback when only the cloud roster or
a saved model is available. Wired cameras, hubs, plugs, switches, and bulbs
keep working and are still polled. If a battery camera is awake and answers
UDP broadcast, the plugin still saves a changed IP from that reply so DHCP
address changes are tracked. That reply does not authenticate or poll the
camera.

Set **`ignore_battery_cameras`** to **`false`** to poll battery cameras again.
Hub short poll and deferred LAN rediscover still contact hub-child cameras
while this parameter is `false`, even when **Set Poll Device** is off on that
camera node.

#### `discover_timeout`

The number of seconds to wait for a device to respond to discover packets.  Default is 10.
If some supported devices are not being discovered, you can try to increase this value.

#### `dev_python_kasa`

When `true`, the Node Server uses a nested `python-kasa` git clone (and `kasa` symlink) instead of only the pip package. **Default is `true` as of 3.3.31** so TPAP devices (for example **KP125M**) work via branch `tpap-gmpy2-mpz-fix`. `install.sh` clones that tree on install/upgrade.

Changing this parameter, the repo URL, or the branch triggers an automatic Node Server restart. On each restart while enabled, the plugin checks out the configured branch and runs `git pull --ff-only` before importing kasa. If that update cannot fast-forward, or checkout is blocked by local edits in the nested clone, the plugin deletes that clone and checks the branch out again. A network or authentication failure leaves the existing checkout in place.

Requires `git` on the PG3 host (typically `/usr/local/bin/git` on FreeBSD) and write access to the plugin directory. The Node Server process often has a minimal `PATH`; the plugin resolves common git locations automatically.

**FreeBSD / eISY TPAP dependencies:** nested python-kasa needs `ecdsa` and `passlib`. Prefer:

```bash
pkg install py311-ecdsa py311-passlib
```

if `pip3 install -r requirements.txt` fails to install those packages. Then reinstall or restart the Node Server.

#### `dev_python_kasa_repo`

Git URL for the nested `python-kasa` clone when `dev_python_kasa` is `true`. Default is `https://github.com/jimboca/python-kasa.git`. Leave blank to use that default.

#### `dev_python_kasa_branch`

Git branch to check out when `dev_python_kasa` is `true`. Leave blank to use the
default. **Changing the branch is handled automatically:** the Node Server
fetches that branch (including from a TPAP single-branch clone), checks it out,
and **restarts itself** so the process loads the new library. You do not need a
manual restart after saving the parameter. A sticky notice confirms the switch;
if checkout fails, the notice shows the error and the next start retries.

| Branch | Use when |
|--------|----------|
| **`tpap-gmpy2-mpz-fix`** (default) | You have **TPAP** devices such as **KP125M** (or other plugs that report `encrypt_type=TPAP`). This is the install/`install.sh` pin as of 3.3.31+. |
| **`H500Hub`** | You need **Tapo H500 hub / camera** library fixes from the jimboca fork that are not yet on the TPAP branch (hub child-list handling, camera/hub work still landing upstream). Set `dev_python_kasa_branch` to `H500Hub` only for that case. |
| **`master`** | Rare; upstream/jimboca default without the TPAP pin. Existing installs still on `master` are migrated to `tpap-gmpy2-mpz-fix` on startup unless you set another branch. |

**Do not expect one branch to cover both needs yet.** `tpap-gmpy2-mpz-fix` is for TPAP
plugs; `H500Hub` is for hub/camera library work. If you need both TPAP plugs and
H500-specific library fixes on the same host, prefer the default TPAP branch for
plugs and report any hub/camera gaps — switching to `H500Hub` can leave TPAP
devices unsupported until those trees are merged.

Installs still on branch `master` are migrated to `tpap-gmpy2-mpz-fix` on startup.
To stay on `H500Hub`, set `dev_python_kasa_branch` to `H500Hub` explicitly (after
migration, or before the first start on a new install).

### Custom Typed Configuration Parameters

#### Kasa devices

Manually add a device host name or IP address for devices that need direct lookup (for example on another VLAN). This list is **user-managed only** — the plugin does not add discovered devices here.

- **Device host or IP** — required; the address used for direct discovery.
- **Device name** — optional; filled automatically after the device at that IP is found. If the device moves to a new IP, the plugin updates this row when the old IP is no longer the live address and the same device name is found on the network.

All discovered and saved devices appear in the **Known Kasa Devices** table at the bottom of this configuration page (read-only): name, IoX ID, IoX type, Kasa type (e.g. `DeviceType.Plug`), model, power (`Hardwired`, `Battery`, or `Solar`), and IP address. Battery cameras stay on this table while **`ignore_battery_cameras`** is true. A strip outlet **Model** is `Socket <n> for <parent>` instead of `Socket for HS300(US)`. For example, **Bersaglio eisy** at `6c5ab06d8c1602` shows **Model** `Socket 2 for 6c5ab06d8c16`.

#### Extra Discovery Networks

By default the node server runs a discover on the default network of the machine running PG3.
If devices are on another VLAN or subnet, add that network's **broadcast** address here.

Use the broadcast address ending in `.255`, for example:

- `192.168.222.255` — correct (broadcast)
- `192.168.222.1` — incorrect (gateway); the plugin will rewrite this to `.255` and log a warning

You can also list individual device IPs under **Kasa devices** for hosts that do not answer broadcast discovery.

The plugin also auto-derives broadcast targets from configured manual device IPs and previously saved device hosts, so devices on other subnets are more likely to be found even if Extra Discovery Networks is incomplete.

### Plugs and strips

Non-dimmable plugs, strip parents, and strip outlets report **State** as **On** / **Off** (not `0%` / `100%`). Wall dimmers and bulbs that use brightness on **State** still show a percentage.

**On** and **Off** on a strip outlet node control only that outlet. **On** and **Off** on the parent strip node apply to every outlet.

On those dimmable bulbs and wall dimmers, **On** accepts an optional percent (0–100), the same scale as **State**. Alexa “set to 50%” uses that **On** level. **Set Brightness** is still 1–254. **On** with no percent turns the device on without a new level.

### Tapo cameras and hubs

Tapo cameras (`DeviceType.Camera`) and hubs (`DeviceType.Hub`, e.g. H500) are discovered like other Kasa/Tapo devices. Use the same **user** and **password** (TP-Link cloud account) as for plugs and bulbs.

Wired cameras such as **C200** and **C260** are still discovered, added, and
polled. Battery/solar cameras appear only when **`ignore_battery_cameras`** is
**`false`**.

**Camera nodes** expose:

| IoX status | Meaning |
|------------|---------|
| Camera State | On when the privacy lens mask is off (streaming enabled) |
| Connected | Device responded to the last poll |
| Motion Detection | Motion alerts armed in Tapo (config), not a live motion alarm |
| Notifications | Tapo/Kasa app push notifications enabled |
| 24/7 Capture | Continuous SD recording all day (`0000-2400`); off means detection recording |
| Battery Level | Present on battery models (`SmartCamera_B`) |
| Error | Same labeled error indices as other Kasa device nodes |

**Camera commands:** **On** / **Off** toggle the privacy lens (Camera State). **Set Notifications** enables or disables Tapo app push alerts only — recording and motion detection continue when notifications are off. **Set 24/7 Capture** turns continuous all-day SD recording on, or switches the schedule to detection recording when off (requires a camera that supports local `record` / SD plan).

**Hub nodes** manage child cameras paired to the hub. Cameras appear nested under the hub in IoX (each child uses its own camera MAC as the node address; the hub remains the parent node).

If hub-paired **Camera State** (privacy lens), **Set Notifications**, or **Set 24/7 Capture** commands fail with a protocol error, or the camera is not yet bound as a live hub child (common for sleeping solar cameras), the plugin may retry the same command directly on the camera's LAN IP when that address is known (`camera_host` or a saved host different from the hub).

**Deduplication:** A powered camera that answers discovery on the LAN *and* is listed under a hub is represented once — as a hub child. When an H500 hub is configured, the plugin skips LAN camera discovery, purges stale standalone camera nodes on restart, and removes duplicate standalone nodes when the hub connects.

**RTSP / external viewing:** IoX does not show video. For VLC or NVR software, configure a **Camera Account** in the Tapo app (per camera → Advanced Settings → Camera Account). python-kasa can build an RTSP URL when those credentials are available; the plugin does not store RTSP URLs in IoX drivers in this release.

**Offline solar / battery cameras:** These notes apply only when
**`ignore_battery_cameras`** is **`false`**. Hub-child cameras that sleep may show **Connected** = false and **Error** = **Not ready** until they wake. That includes empty `getDeviceInfo` on LAN and hub-deferred update paths that cannot reach the camera yet (not **Host unreachable**, and not **Error** = **OK**). **Connected** is only “communicating,” not a hub-deferred indicator — see README **Hub-deferred cameras**.

When a hub-deferred camera has no known LAN IP (`camera_host`), hub **short poll** runs a **targeted LAN rediscover** about every 30 seconds (independent of **`auto_discover`**) and saves the IP when the camera answers. **Query** on the hub or on that camera forces the same rediscover immediately. Long-poll Discover (when `auto_discover` is on) and manual **Discover** still help. **Set 24/7 Capture** needs a reachable camera (live hub child or known LAN IP). If rediscover never sees the camera (common for some solar models), add its IP under **Kasa devices** while awake.

**Solar cameras (e.g. C675D) and Discover:** Set **`ignore_battery_cameras`**
to **`false`** first. Battery/solar models often **do not answer UDP broadcast discovery** even when awake. They may still work by **IP**. Add each camera under **Kasa devices** (host `192.168.x.x`) while the camera is awake in the Tapo app, then restart the node server or run **Discover**. The plugin connects by IP and nests the camera under your H500 hub. Set the **Device name** column (or use `192.168.x.x - TapoName` in the host field) so IoX does not keep a generic `Kasa C675D` label when the first connect happens before Tapo returns the alias.

**Troubleshooting camera auth / SSL failures**

| Symptom | Likely cause | What to try |
|--------|----------------|-------------|
| C200 auth error `-40211` | Wrong account type or Tapo third-party API disabled | Use your **TP-Link cloud email** (same as Tapo/Kasa app login), not a per-camera RTSP account. In Tapo app: Me → Tapo Lab → **Third-Party Compatibility** → On. Power-cycle the camera after firmware updates. |
| C260 SSL handshake failure on direct IP | Camera is hub-paired; direct LAN SSL is not used | Pair cameras to the **H500 hub**; they appear as hub children. The plugin discovers the hub first and skips duplicate standalone nodes. |
| Hub found but no child cameras | H500 FW 1.3.x often returns empty LAN `getChildDeviceList` even when cameras are paired | The plugin also queries **TP-Link cloud** `getDeviceList` (same account as **user**/**password**) to learn camera names and MACs, then adds hub-child nodes (offline placeholders when a camera is asleep). It logs in once for the running Node Server, using the node server id, and reuses that token. Long-poll Discover does not log in again. Restart or run **Discover** after pairing changes. On TLS errors set custom parameter `tapo_cloud_insecure_tls` to `true`. |
| Tapo/Kasa app repeats a new-login or authorization notification | Each cloud roster refresh was a new TP-Link login | Update to this version. The first successful login after the update may notify once, because the client id is now the node server id. Later roster refreshes reuse the token. A wrong password is tried once, then the plugin waits at least an hour and posts one notice instead of logging in on every poll. Saving a corrected **user** or **password** retries the cloud login and device authentication immediately. |

Hub-paired cameras should **not** be added twice (standalone + hub child). If you previously had standalone camera nodes, delete them in IoX and run Discover after the hub is online.

**Troubleshooting startup and strip notices**

| Symptom | Likely cause | What to try |
|--------|----------------|-------------|
| Notice **Configuration handlers did not finish loading in time; discover was skipped** after a restart where Discover ran | An earlier timeout notice was stored, and a later notice write put it back | Update to this version and restart the Node Server. The notice is posted only when configuration handlers actually time out. |
| On eisy-ui, the same timeout notice, then **Kasa devices** add fails with missing `change_node_names`, or long poll fails with missing `auto_discover` | eisy-ui does not echo custom parameters, so a first install never finished seeding defaults | Update to this version and restart the Node Server. Configuration now finishes on the first start. |
| HS300 notice **You need to await update() to access the data** and the strip stays disconnected | Discover reported the HS300 as a plug; the plugin then queried the replacement strip before updating it | Update to this version and restart the Node Server. The strip is updated before model and outlet data are read. |
| HS300 stays disconnected after Discover, with **Unable to connect** on port 9999 | Discover already opened the HS300 session; converting the plug to a strip opened a second connection and the strip refused it | Update to this version and restart the Node Server. The strip reuses the Discover connection. |

