"""Tests for sbin/printer-beacon.

The tests exercise the functions that read avahi-browse's output and that
write Avahi's configuration. The tests never run avahi-browse, whiptail or
systemctl, and write only to a temporary folder.

tests/printer-beacon-epson-et-8550-series.service is the service file that
printer-beacon wrote for an Epson ET-8550, with the addresses and
identifiers anonymized. tests/avahi-browse-all.txt holds output of
"avahi-browse --all --resolve" in parsable form. The output was rebuilt from
that service file, with a second IPP printer and a television added.
"""

import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(REPO, "tests", "printer-beacon-epson-et-8550-series.service")
PRINTER = "EPSON ET-8550 Series"
ADDRESS = "192.0.2.50"

# sbin/printer-beacon has no .py suffix, so name the loader explicitly.
sys.dont_write_bytecode = True
_loader = importlib.machinery.SourceFileLoader(
    "printer_beacon", os.path.join(REPO, "sbin", "printer-beacon"))
_spec = importlib.util.spec_from_loader("printer_beacon", _loader)
pb = importlib.util.module_from_spec(_spec)
sys.modules["printer_beacon"] = pb
_loader.exec_module(pb)


def fixture_lines():
    with open(os.path.join(REPO, "tests", "avahi-browse-all.txt"), encoding="utf-8") as fh:
        return fh.read().splitlines()


def fake_browse(all_lines):
    """Return a stand-in for browse() that answers from canned output."""
    def browse(*args, timeout=60):
        if "--all" in args:
            return all_lines
        if args == ("--resolve", "_ipp._tcp"):
            return [line for line in all_lines if ";_ipp._tcp;" in line]
        if args[0] in ("_universal._sub._ipp._tcp", "_universal._sub._ipps._tcp"):
            return [r"+;eth0;IPv4;EPSON\032ET-8550\032Series;" + args[0] + ";local"]
        return []
    return browse


class PatchedModule(unittest.TestCase):
    """Point printer-beacon at a temporary copy of Avahi's configuration."""

    def setUp(self):
        self.saved = {name: getattr(pb, name) for name in
                      ("SERVICES_DIR", "HOSTS_FILE", "browse", "reload_avahi",
                       "avahi_is_running")}
        self.tmp = tempfile.TemporaryDirectory()
        pb.SERVICES_DIR = os.path.join(self.tmp.name, "services")
        pb.HOSTS_FILE = os.path.join(self.tmp.name, "hosts")
        self.reloads = 0
        pb.reload_avahi = self.count_reload
        pb.avahi_is_running = lambda: True
        pb.browse = fake_browse(fixture_lines())

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(pb, name, value)
        self.tmp.cleanup()

    def count_reload(self):
        self.reloads += 1

    def write_hosts(self, text):
        with open(pb.HOSTS_FILE, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read_hosts(self):
        with open(pb.HOSTS_FILE, encoding="utf-8") as fh:
            return fh.read()


class Decoding(unittest.TestCase):
    def test_decimal_escape_is_one_byte(self):
        self.assertEqual(pb.decode_escapes(r"EPSON\032ET-8550"), b"EPSON ET-8550")

    def test_backslash_makes_the_next_character_literal(self):
        self.assertEqual(pb.decode_escapes(r"a\.b\\c\"d"), b'a.b\\c"d')

    def test_escaped_bytes_form_utf8(self):
        self.assertEqual(pb.unescape_label(r"Caf\195\169"), "Café")

    def test_txt_strings_are_returned_in_the_order_sent(self):
        self.assertEqual(pb.parse_txt('"rp=ipp/print" "txtvers=1"'),
                         [b"txtvers=1", b"rp=ipp/print"])

    def test_txt_string_keeps_quotes_spaces_and_semicolons(self):
        self.assertEqual(pb.parse_txt(r'"note=the \"big\" one; upstairs" "a=1"'),
                         [b"a=1", b'note=the "big" one; upstairs'])

    def test_empty_txt_field(self):
        self.assertEqual(pb.parse_txt(""), [])


class Capture(PatchedModule):
    def test_capture_reproduces_the_et_8550_service_file(self):
        services = pb.capture(ADDRESS)
        self.assertEqual(list(services), [PRINTER])
        with open(EXAMPLE, encoding="utf-8") as fh:
            self.assertEqual(pb.render_group(PRINTER, services[PRINTER], ADDRESS), fh.read())

    def test_service_resolved_to_an_ipv6_address_is_kept(self):
        services, unresolved = pb.read_capture(fixture_lines(), ADDRESS)
        self.assertIn("_uscan._tcp", services[PRINTER])
        self.assertEqual(unresolved, [])

    def test_other_hosts_are_left_out(self):
        services, _ = pb.read_capture(fixture_lines(), ADDRESS)
        self.assertEqual(list(services), [PRINTER])
        self.assertNotIn("_airplay._tcp", services[PRINTER])

    def test_unresolved_service_is_reported(self):
        lines = [line for line in fixture_lines()
                 if not (line.startswith("=") and ";_ipps._tcp;" in line)]
        _, unresolved = pb.read_capture(lines, ADDRESS)
        self.assertEqual(unresolved, [f"_ipps._tcp of '{PRINTER}'"])

    def test_capture_stops_when_a_service_stays_unresolved(self):
        lines = [line for line in fixture_lines()
                 if not (line.startswith("=") and ";_ipps._tcp;" in line)]
        pb.browse = fake_browse(lines)
        with self.assertRaisesRegex(pb.Error, "_ipps._tcp"):
            pb.capture(ADDRESS)

    def test_capture_reads_the_network_again_after_an_unresolved_service(self):
        complete = fixture_lines()
        partial = [line for line in complete
                   if not (line.startswith("=") and ";_ipps._tcp;" in line)]
        answers = [partial, complete]
        real = fake_browse(complete)
        pb.browse = lambda *args, timeout=60: (
            answers.pop(0) if "--all" in args else real(*args))
        self.assertIn("_ipps._tcp", pb.capture(ADDRESS)[PRINTER])

    def test_capture_stops_when_the_printer_is_not_visible(self):
        with self.assertRaisesRegex(pb.Error, "no advertisement from 192.0.2.99"):
            pb.capture("192.0.2.99")

    def test_visible_printers_lists_ipv4_addresses_only(self):
        self.assertEqual(pb.visible_printers(),
                         {ADDRESS: PRINTER, "192.0.2.61": "Office Laser"})
        lines = [line.replace(";192.0.2.61;", ";2001:db8::61;") for line in fixture_lines()]
        pb.browse = fake_browse(lines)
        self.assertEqual(pb.visible_printers(), {ADDRESS: PRINTER})

    def test_printer_advertises(self):
        self.assertTrue(pb.printer_advertises([PRINTER]))
        self.assertFalse(pb.printer_advertises(["Some Other Printer"]))

    def test_listed_but_unresolved_printer_does_not_advertise(self):
        pb.browse = fake_browse([line for line in fixture_lines() if line.startswith("+")])
        self.assertFalse(pb.printer_advertises([PRINTER]))


class Rendering(unittest.TestCase):
    def test_text_is_escaped_for_xml(self):
        self.assertEqual(pb.render_txt(b"note=R&D <lab>"),
                         "<txt-record>note=R&amp;D &lt;lab&gt;</txt-record>")

    def test_value_that_is_not_text_is_written_in_hexadecimal(self):
        self.assertEqual(pb.render_txt(b"id=\x00\xff\x10"),
                         '<txt-record value-format="binary-hex">id=00ff10</txt-record>')

    def test_key_that_is_not_text_is_refused(self):
        with self.assertRaises(pb.Error):
            pb.render_txt(b"\x01\x02")

    def test_describe(self):
        self.assertEqual(
            pb.describe("P", {"_ipp._tcp": ["_universal._sub._ipp._tcp"], "_http._tcp": []}),
            "'P' [_http._tcp, _ipp._tcp +_universal]")

    def test_file_slug(self):
        self.assertEqual(pb.file_slug("EPSON ET-8550 Series"), "epson-et-8550-series")
        self.assertEqual(pb.file_slug("---"), "printer")


class HostsFile(PatchedModule):
    BLOCK = "# BEGIN printer-beacon\n192.0.2.50 EPSON000000.local\n# END printer-beacon\n"

    def test_block_is_appended_and_other_lines_are_kept(self):
        self.write_hosts("# my hosts\n192.0.2.1 router.local")
        pb.write_hosts_block(self.BLOCK)
        self.assertEqual(self.read_hosts(),
                         "# my hosts\n192.0.2.1 router.local\n" + self.BLOCK)
        self.assertEqual(pb.installed_address(), ADDRESS)

    def test_block_is_replaced_in_place_of_the_old_block(self):
        self.write_hosts("192.0.2.1 router.local\n" + self.BLOCK.replace(".50", ".49"))
        pb.write_hosts_block(self.BLOCK)
        self.assertEqual(self.read_hosts(), "192.0.2.1 router.local\n" + self.BLOCK)

    def test_block_without_final_newline_is_recognized(self):
        self.write_hosts("192.0.2.1 router.local\n" + self.BLOCK.rstrip("\n"))
        self.assertEqual(pb.installed_address(), ADDRESS)
        pb.write_hosts_block(self.BLOCK)
        self.assertEqual(self.read_hosts().count("# BEGIN printer-beacon"), 1)

    def test_empty_block_removes_the_block(self):
        self.write_hosts("192.0.2.1 router.local\n" + self.BLOCK)
        pb.write_hosts_block("")
        self.assertEqual(self.read_hosts(), "192.0.2.1 router.local\n")

    def test_file_mode_is_kept(self):
        self.write_hosts("192.0.2.1 router.local\n")
        os.chmod(pb.HOSTS_FILE, 0o640)
        pb.write_hosts_block(self.BLOCK)
        self.assertEqual(os.stat(pb.HOSTS_FILE).st_mode & 0o777, 0o640)

    def test_missing_hosts_file_is_created(self):
        pb.write_hosts_block(self.BLOCK)
        self.assertEqual(self.read_hosts(), self.BLOCK)


class InstallAndRemove(PatchedModule):
    def test_install_writes_the_copy_and_reloads_avahi(self):
        pb.install(ADDRESS, pb.capture(ADDRESS))
        target = os.path.join(pb.SERVICES_DIR, "printer-beacon-epson-et-8550-series.service")
        self.assertEqual(pb.installed_files(), [target])
        with open(EXAMPLE, encoding="utf-8") as fh, open(target, encoding="utf-8") as got:
            self.assertEqual(got.read(), fh.read())
        self.assertEqual(self.read_hosts(), HostsFile.BLOCK)
        self.assertEqual(self.reloads, 1)
        self.assertEqual(os.listdir(pb.SERVICES_DIR), [os.path.basename(target)])

    def test_install_replaces_an_earlier_copy_and_keeps_other_files(self):
        os.makedirs(pb.SERVICES_DIR)
        for name in ("printer-beacon-old-printer.service", "ssh.service"):
            with open(os.path.join(pb.SERVICES_DIR, name), "w", encoding="utf-8") as fh:
                fh.write("<service-group/>\n")
        pb.install(ADDRESS, pb.capture(ADDRESS))
        self.assertEqual(sorted(os.listdir(pb.SERVICES_DIR)),
                         ["printer-beacon-epson-et-8550-series.service", "ssh.service"])

    def test_describe_file_reads_an_installed_copy(self):
        pb.install(ADDRESS, pb.capture(ADDRESS))
        self.assertEqual(
            pb.describe_file(pb.installed_files()[0]),
            "'EPSON ET-8550 Series' [_http._tcp, _ipp._tcp +_universal, "
            "_ipps._tcp +_universal, _pdl-datastream._tcp, _printer._tcp, "
            "_scanner._tcp, _smb._tcp, _uscan._tcp, _uscans._tcp]")

    def test_describe_file_unescapes_the_name(self):
        group = {"_ipp._tcp": pb.Service("p.local", 631, [])}
        os.makedirs(pb.SERVICES_DIR)
        path = os.path.join(pb.SERVICES_DIR, "printer-beacon-r-d.service")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(pb.render_group("R&D", group, ADDRESS))
        self.assertEqual(pb.describe_file(path), "'R&D' [_ipp._tcp]")

    def test_remove_deletes_the_copy_and_keeps_other_lines(self):
        self.write_hosts("192.0.2.1 router.local\n")
        pb.install(ADDRESS, pb.capture(ADDRESS))
        self.assertTrue(pb.remove())
        self.assertEqual(pb.installed_files(), [])
        self.assertEqual(self.read_hosts(), "192.0.2.1 router.local\n")
        self.assertEqual(self.reloads, 2)

    def test_remove_without_a_copy_changes_nothing(self):
        self.assertFalse(pb.remove())
        self.assertEqual(self.reloads, 0)


if __name__ == "__main__":
    unittest.main()
