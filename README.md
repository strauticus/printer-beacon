# printer-beacon

printer-beacon is a Debian package that keeps a network printer and the
printer's scanner discoverable over Bonjour after the printer stops
advertising itself. Devices and apps that find printers through Bonjour,
for example to print over AirPrint, can then still find the printer and the
scanner.

printer-beacon is installed on a small Linux host on the printer's network
segment. During setup, printer-beacon captures a copy of the printer's own
Bonjour advertisement. You then turn off the printer's Bonjour, and Avahi,
the standard mDNS service on Linux, publishes the copy on the printer's
behalf.

## Symptoms

A printer with this problem works for a while and then disappears from
phones, tablets and computers, although the printer is switched on and
connected to the network:

- An iPhone or iPad shows **No AirPrint Printers Found** in the print
  dialog, or lists other printers but not this printer.
- A Mac that found the printer through Bonjour shows the printer as
  offline.
- Scanning apps no longer list the printer's scanner.
- The printer's web interface still opens at the printer's IP address, and
  anything that was set up with that address still prints.
- Restarting the printer brings the printer back for a while, and then the
  printer disappears again.

These devices find the printer through Bonjour, which is Apple's name for
zero-configuration networking (Zeroconf): the printer announces its
services on the local network with the mDNS and DNS-SD protocols. The
symptoms appear when that announcement stops. The symptoms can also have
other causes, such as a network that does not carry Bonjour traffic between
subnets. [The problem](#the-problem) describes the cause that printer-beacon
works around, and how to check whether a printer has that cause.

## The problem

Some network printers stop advertising themselves after a brief Wi-Fi
interruption, such as an access point changing channels. When an affected
printer loses its Wi-Fi connection, the printer withdraws its Bonjour
(mDNS) advertisement and does not publish the advertisement again when the
connection returns. The author's Epson ET-8550, running firmware
05.55.OP09QA, behaved this way on the author's network.

From then on, no device can find the printer through Bonjour. iPhones and
iPads find printers through Bonjour, so iPhones and iPads can no longer
print to the printer. Computers and apps that found the printer or the
printer's scanner through Bonjour lose the printer and the scanner. Anything
that was set up with the printer's IP address keeps working, because the
printer stays healthy and keeps answering requests sent to the printer's
address. On the author's ET-8550, a power cycle, or switching AirPrint off
and on in the printer's web interface, restored discovery until the next
Wi-Fi interruption.

To check whether a printer has this problem, use the
[discovery monitor](tools/README.md), a script that logs when a printer's
advertisement disappears and whether the printer was still reachable at
that moment.

## How printer-beacon works

This documentation uses two terms:

- The **beacon host** is the Linux host where printer-beacon is installed,
  such as a small Proxmox LXC container.
- The **beacon** is printer-beacon and Avahi working together on the beacon
  host.

During setup, printer-beacon copies the printer's own advertisement from the
network: every service, host name, port and TXT record that the printer
publishes. After setup, the beacon answers discovery requests on the
printer's behalf with that copy. The copy points clients directly at the
printer's address, so clients still print and scan straight to the printer.
The beacon takes part only in discovery and never handles a print job.

In the following diagram and in the examples in this documentation,
`192.0.2.50` stands for the printer's IP address. The address comes from a
range reserved for documentation (RFC 5737) and never belongs to a real
device. Substitute your printer's address wherever `192.0.2.50` appears.

```
   iPhone / iPad / Mac                    Printer network
  ─────────────────────               ───────────────────────────────
                                        ┌──────────────────────────┐
   1. "Who offers _ipp._tcp?" ──mDNS──▶ │ beacon host              │
                                        │ (printer-beacon, Avahi)  │
   2. "EPSON ET-8550 Series   ◀──mDNS── │ answers for the printer  │
       at 192.0.2.50:631"               └──────────────────────────┘
                                        ┌──────────────────────────┐
   3. Print job ───────────IPP/631────▶ │ printer                  │
                                        └──────────────────────────┘
```

When clients are on other subnets, the network's existing mDNS reflector or
gateway proxy, such as the mDNS feature of a UniFi gateway, carries
discovery traffic between the subnets. Print and scan traffic is ordinary
unicast traffic to the printer, and mDNS does not affect that traffic.

## Supported printers

printer-beacon was developed with an Epson EcoTank ET-8550 running firmware
05.55.OP09QA. No other printer has been tested.

printer-beacon contains no model-specific code and copies whatever the
printer advertises, so printer-beacon should work with any printer that
meets two conditions:

- The printer's Bonjour works at least once, during setup.
- The printer keeps IPP printing on when the printer's Bonjour is turned
  off. On the author's ET-8550, turning off Bonjour did not affect IPP
  printing. Other printers and firmware versions may behave differently.

The following table lists the printers that printer-beacon has been tried
with:

| Printer | Firmware | Result |
| --- | --- | --- |
| Epson EcoTank ET-8550 | 05.55.OP09QA | Works |

If you try printer-beacon with another printer, please
[report the result](../../issues/new?template=printer-report.yml), whether
or not printer-beacon worked. Reported printers are added to the table.

The examples in this documentation use the ET-8550's default name,
`EPSON ET-8550 Series`.

## Requirements

- **A working printer advertisement, once.** printer-beacon copies the
  printer's own advertisement during setup, so the printer's Bonjour must be
  on and working at that moment.
- **A fixed printer address.** The beacon publishes the printer's host name
  with the printer's IPv4 address, so the printer needs a DHCP reservation
  or a static address.
- **A Debian 13 beacon host** with a single network interface on the
  printer's network segment. On that segment, the beacon host receives the
  printer's advertisement during setup, and the network's existing mDNS
  reflector carries the copy to other subnets, exactly as the reflector
  carried the printer's own advertisement. printer-beacon was developed on
  Debian 13, and other Debian releases and derivatives have not been tested.
  The beacon needs very few resources, and a small unprivileged LXC
  container is enough (see [Running the beacon in a Proxmox LXC
  container](docs/deployment-proxmox.md)). Do not give the beacon host
  interfaces on other networks: Avahi would advertise the printer on every
  interface and could interfere with the network's mDNS reflector.
- **Access to the Debian mirrors during installation**, because apt installs
  the packages that printer-beacon depends on.
- **For clients on other subnets:** an mDNS reflector or gateway proxy that
  already carries AirPrint traffic between the subnets, and firewall rules
  that let clients reach the printer directly.

## Installation

Download `printer-beacon_1.0.0_all.deb` from the [Releases](../../releases)
page, or build the package yourself, as described in
[Building the package](#building-the-package).

The `apt` and `printer-beacon setup` commands in this documentation must run
as root. If you log in to the beacon host as an ordinary user, put `sudo` in
front of those commands.

To create the beacon host as a Proxmox container, follow
[Running the beacon in a Proxmox LXC container](docs/deployment-proxmox.md)
in place of step 1. The guide creates the container and installs the
package, and then continues with step 2 below.

1. Copy `printer-beacon_1.0.0_all.deb` to the beacon host, and install the
   package with apt:

   ```sh
   apt install ./printer-beacon_1.0.0_all.deb
   ```

2. Run the setup:

   ```sh
   printer-beacon setup
   ```

   The setup guides you through the rest of the installation, one screen at
   a time:

   1. The setup asks you to make sure that Bonjour is on in the printer's
      web interface.
   2. The setup lists the printers that the beacon host can see, and you
      choose your printer. If your printer is missing from the list, the
      printer's Bonjour is off or has stopped. Turn on Bonjour or
      power-cycle the printer, and choose **Look again**.
   3. The setup captures the printer's advertisement.
   4. The setup asks you to turn off Bonjour in the printer's web
      interface, leaving IPP on, and waits until the printer's own
      advertisement disappears from the network.
   5. The setup has Avahi publish the copy on the printer's behalf.

3. Check discovery, as described in [Verifying discovery](#verifying-discovery).

If the setup stops with an error, see [Troubleshooting](docs/troubleshooting.md).

### What the package installs

The package installs one command, `printer-beacon`. Most people need only
`printer-beacon setup`. `man printer-beacon` describes the other
subcommands.

printer-beacon installs the copy in Avahi's configuration: the printer's
services in `/etc/avahi/services`, and the printer's host name and address
in `/etc/avahi/hosts`. From then on, Avahi publishes the copy, including at
every boot. printer-beacon runs no background process.

## Verifying discovery

On a device in a client network, open the list where the device lets you
choose or add a printer. On an iPhone or iPad, the list is in the print
dialog, under **Printer**. The printer should appear in the list under the
printer's own name. Then print a page.

The check above is enough. For more detail, a Linux or Mac client can show
the advertisement that reaches the client network:

- On a Linux client, run `avahi-browse -rt _ipp._tcp`. The output lists the
  printer's name, host name, address and port.
- On a Mac, run `dns-sd -L "EPSON ET-8550 Series" _ipp._tcp`, using your
  printer's name. The output shows the printer's host name and port. Press
  Ctrl-C to stop the command.

The host name, address and port in the output should be the printer's own.

## Running the setup again

Run the setup again after you replace the printer, rename the printer,
change the printer's address, or install a firmware update that adds
features:

```sh
printer-beacon setup
```

## Removal

To remove printer-beacon, together with the copy in Avahi's configuration,
run:

```sh
apt remove printer-beacon
```

After removal, nothing advertises the printer. Turn the printer's Bonjour
back on so that clients can find the printer again.

## Limitations

- **The beacon advertises the printer even when the printer is off.** If the
  printer is switched off, clients still list the printer, and print jobs
  wait or fail, as print jobs do with a manually configured printer.
- **The copy does not follow changes made on the printer.** After you rename
  the printer or change the printer's features, run the setup again.
- **One printer per beacon host.** To advertise a second printer, set up a
  second beacon host.
- **IPv4 only.** printer-beacon captures only the printer's IPv4 records,
  so Avahi publishes no IPv6 address for the printer.

## Building the package

On Debian 13, install the build dependencies as root:

```sh
apt install debhelper dpkg-dev python3
```

Then build the package from the repository, as an ordinary user:

```sh
make test
dpkg-buildpackage -us -uc -b
```

`make test` runs the unit tests and checks that the version numbers agree.
`dpkg-buildpackage` writes `printer-beacon_1.0.0_all.deb` to the
parent folder. The GitHub Actions workflow in `.github/workflows/ci.yml`
builds the package and checks the package with `lintian --pedantic` on every
push to `main` and on every pull request.

## License

printer-beacon is released under the MIT License. See [LICENSE](LICENSE).

## Trademarks

Epson and EcoTank are trademarks of Seiko Epson Corporation. AirPrint and
Bonjour are trademarks of Apple Inc. printer-beacon is not affiliated with
or endorsed by either company.
