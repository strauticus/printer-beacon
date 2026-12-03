# Development tools

The tools in this folder help investigate printer discovery problems. The
tools are not part of the printer-beacon package.

## discovery-monitor

`discovery-monitor` is a script that checks, once a minute, whether a
printer's printing and scanning services (`_ipp._tcp`, `_ipps._tcp` and
`_uscan._tcp`) can be discovered over mDNS. At the same time, the script
measures the printer's health directly by IP address: web interface response
time, IPP state and up-time. The resulting log shows when discovery failed
and whether the printer was healthy at that moment. The script only reads,
and changes nothing on the host or on the printer.

### Requirements

The script runs on Linux and needs the following commands:

- `avahi-browse`, from the Debian package `avahi-utils`
- `ipptool`, from the Debian package `cups-ipp-utils`
- `curl`

### Where to run the script

Run the script on a host on a client network, such as a desktop on the same
network as the phones that print. From a client network, the script sees
exactly what clients see, including the effect of any mDNS reflector between
networks.

Do not run the script on a beacon host. Avahi on a beacon host always sees
the advertisements that Avahi itself publishes, whether or not those
advertisements reach clients.

### Usage

```sh
tools/discovery-monitor --printer 192.0.2.50
```

In this example, `192.0.2.50` stands for the printer's IPv4 address.

| Option | Meaning |
| --- | --- |
| `--printer ADDRESS` | The printer's IPv4 address (required) |
| `--interval SECONDS` | Seconds between samples (default: 60) |
| `--log-dir DIR` | Folder for the logs (default: `logs` in the current folder) |

The script runs until you stop the script with Ctrl-C. To keep the script
running after you log out, start the script with `nohup`, or run the script
in a `tmux` or `screen` session.

### Output

The script writes two files to the log folder:

- **`monitor-YYYY-MM.csv`** has one row per sample. Each row records whether
  each service was visible, the advertised names and host names, the web
  interface's HTTP status and response time, whether the printer answered
  over IPP, and the printer's state, state reasons and up-time.
- **`transitions.log`** has one line for each change in the
  advertisement's state. The state is `OK` when all three services are
  visible, `PARTIAL` when only some of the services are visible, and `GONE`
  when none of the services are visible. This file is the quickest summary.

### Interpreting the results

**Before you deploy a beacon**, the log shows when the printer's own
advertisement fails. Compare the failure times with the access points' event
logs (channel changes, radar detections and client disconnections) to find
the events that trigger the failures. The fault lies in the printer's
Bonjour, rather than in the network, if all of the following held during a
failure:

- The printer stayed reachable by IP address and reported no errors.
- The printer's up-time shows no restart.
- Other mDNS services on the printer's network stayed visible to clients,
  which rules out the mDNS reflector.

On the author's network, fixed access point channels outside the DFS range,
and locking the printer to one access point, made the failures less
frequent but did not prevent the failures.

**After you deploy a beacon**, the log confirms that the beacon's
advertisement reaches clients.
