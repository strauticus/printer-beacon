# Running the beacon in a Proxmox LXC container

This guide sets up the kind of beacon host that printer-beacon was
developed on: a dedicated, unprivileged Debian 13 container on the printer's
network. The guide covers only the steps that are specific to Proxmox, which
are creating the container and copying the printer-beacon package into the
container. The [README](../README.md#installation) covers the rest of the
installation.

Every Proxmox step can be done in the Proxmox web interface, so SSH access
to the Proxmox host is not required.

## Prerequisite: access to the printer's network

The Proxmox host must be able to reach the printer's network. If the Proxmox
host is itself on the printer's network, nothing more is needed. If the
printer's network is a VLAN that reaches the Proxmox host tagged, the host's
bridge must be VLAN-aware (the **VLAN aware** checkbox on the bridge, under
the node's **System > Network**), and the switch port that the host is
connected to must carry the printer's VLAN tagged.

## Step 1: Create the container

1. Download the container template. Select the storage (usually `local`),
   open **CT Templates**, click **Templates**, and download
   `debian-13-standard`.
2. Click **Create CT**, and fill in the wizard as follows:

   | Tab | Setting |
   | --- | --- |
   | General | the CT ID that the wizard suggests, hostname `printer-beacon`, **Unprivileged** and **Nesting** checked, a root password |
   | Template | `debian-13-standard` |
   | Disks | 2 GiB |
   | CPU | 1 core |
   | Memory | 256 MiB, swap 0 |
   | Network | `eth0`, the bridge that reaches the printer's network (`vmbr0` on a default installation), IPv4 DHCP, IPv6 static with no address. If the printer's network is a tagged VLAN, enter the VLAN's number as VLAN tag. Otherwise, leave VLAN tag empty |
   | DNS | Use host settings |
   | Confirm | **Start after created** checked |

3. After Proxmox creates the container, select the container, open
   **Options**, and turn on **Start at boot**. The wizard leaves
   **Start at boot** off. Without that option, the container stays off after
   the Proxmox host restarts, and nothing advertises the printer.

### Why these settings

- **A single network interface, on the printer's network.** printer-beacon
  captures the printer's advertisement directly from the printer's network
  segment, and the beacon answers mDNS queries on that segment. The
  network's existing mDNS reflector carries the beacon's answers to other
  subnets, in the same way that the reflector would carry the printer's own
  advertisement.
- **Nesting.** Nesting is the Proxmox default for unprivileged containers,
  and the systemd release in Debian 13 needs nesting to run properly.
- **DHCP.** A DHCP address is fine for the container, because no client
  connects to the container by address.

## Step 2: Copy the package into the container

The **CT Templates** upload in the Proxmox web interface accepts archive
files, so first wrap the package in a tar archive. On the computer that
holds `printer-beacon_1.0.0_all.deb`, run:

```sh
tar -czf printer-beacon.tar.gz printer-beacon_1.0.0_all.deb
```

Then copy the archive into the container:

1. Select the `local` storage, open **CT Templates**, click **Upload**, and
   choose `printer-beacon.tar.gz`. The archive is not a container template,
   but the template store is the simplest place where the web interface
   accepts a file.
2. Select the node (not the container), and open **Shell**. The prompt
   shows the node's name, not `printer-beacon`.
3. Push the archive into the container, unpack the archive in the
   container, and delete the uploaded archive from the Proxmox host. In the
   following commands, replace `CTID` with the container's ID, which the
   web interface shows in front of the container's name:

   ```sh
   pct push CTID /var/lib/vz/template/cache/printer-beacon.tar.gz /root/printer-beacon.tar.gz &&
   pct exec CTID -- tar -xzf /root/printer-beacon.tar.gz -C /root &&
   rm /var/lib/vz/template/cache/printer-beacon.tar.gz
   ```

## Step 3: Install and set up printer-beacon

The container must be able to reach the Debian mirrors during this step.

1. Select the container, open **Console**, and log in as root.
2. Install the package:

   ```sh
   cd /root
   apt update
   apt install ./printer-beacon_1.0.0_all.deb
   ```

3. Run the setup, as described in step 2 of
   [Installation](../README.md#installation) in the README:

   ```sh
   printer-beacon setup
   ```
