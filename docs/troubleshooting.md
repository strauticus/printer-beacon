# Troubleshooting

printer-beacon works in two stages. During setup, printer-beacon captures a
copy of the printer's own Bonjour advertisement. After you turn off the
printer's Bonjour, printer-beacon installs the copy in Avahi's
configuration, in `/etc/avahi/services` and `/etc/avahi/hosts`, and Avahi
publishes the copy on the printer's behalf.

The commands on this page run on the beacon host, and
`printer-beacon setup` must run as root.

When the setup fails, the setup shows the error. To see which printer's
advertisement Avahi publishes, and at which address, run:

```sh
printer-beacon status
```

## The setup does not list the printer

The setup lists every printer whose own advertisement reaches the beacon
host. If the setup shows "This host cannot see any printer advertisement",
or the list of printers does not include your printer, check the following,
in order:

1. The printer is switched on.
2. Bonjour is turned on in the printer's web interface.
3. The printer's advertisement can reach the beacon host. On the printer's
   own network segment, the advertisement always reaches the beacon host.
   On another segment, the advertisement arrives only if the network's mDNS
   reflector carries the printer's network to that segment.
4. The printer's advertisement is working. If Bonjour is on and the beacon
   host is on the printer's segment, but the setup still does not list the
   printer, the printer's Bonjour has stopped, which is the problem that
   printer-beacon works around. Power-cycle the printer to restart the
   printer's Bonjour.

Then have the setup look for printers again.

## The setup could not resolve one of the printer's services

The setup shows an error that names one or more services that the beacon
host could not resolve, such as `_ipps._tcp`. The beacon host saw that the
printer advertises the service, but received no details of the service.
printer-beacon installs nothing, because the copy would be incomplete.

Run the setup again:

```sh
printer-beacon setup
```

If the same service fails every time, power-cycle the printer, and then run
the setup again.

## The setup stopped before the printer was discoverable

If the setup stops after capturing the printer's advertisement, for example
because the printer's own advertisement was still on the network after 15
minutes, or because you pressed Ctrl-C, the setup installs nothing in
Avahi's configuration. Make sure that turning off Bonjour in the printer's
web interface takes effect, and then run the setup again:

```sh
printer-beacon setup
```

## The printer is visible on the beacon host but not on other subnets

`avahi-browse -rt _ipp._tcp` on the beacon host lists the printer, but
clients on other subnets do not see the printer. The network's mDNS
reflector or gateway proxy carries discovery traffic between subnets.
Confirm the following:

- The reflector or proxy configuration includes the printer's network.
- The reflector or proxy configuration includes the client network.
- Any per-service filter allows the printer's services, at least
  `_ipp._tcp`, `_ipps._tcp` and `_uscan._tcp`.

To confirm that the reflector is at fault, check whether clients can see any
other mDNS service on the printer's network. If clients cannot see that
other service either, the problem lies in the reflector.

## Clients find the printer, but print jobs fail

Discovery is working. The failure is in the direct connection from the
client to the printer, and the beacon takes no part in that connection.
Check the following:

1. The printer is switched on.
2. IPP is still turned on in the printer's web interface. A printer may
   turn off IPP when Bonjour is turned off. If turning off Bonjour turned
   off IPP on your printer, printer-beacon cannot help with that printer.
3. Client networks can reach the printer on the ports that the printer
   advertises, such as TCP port 631 for printing. The service files in
   `/etc/avahi/services/printer-beacon-*.service` list the ports.

## The printer's address changed

Run the setup again, and choose the printer at the printer's new address,
as described in [Running the setup again](../README.md#running-the-setup-again).

## The printer was replaced

The copy in Avahi's configuration describes the old printer. Capture the new
printer's advertisement, as described in
[Running the setup again](../README.md#running-the-setup-again).
