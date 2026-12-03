# printer-beacon
#
# Targets:
#
#   make test    run the unit tests, check the monitor script's syntax, and
#                check that the version numbers agree
#
# There is nothing to compile. During a package build, debhelper runs
# `make test` before installing the files listed in
# debian/printer-beacon.install.

# The version lives in the top entry of debian/changelog. `make test` checks
# that the VERSION constant in sbin/printer-beacon, the manual page and the
# package file names in the documentation carry the changelog version. The
# unit tests check the version in the service file in tests/.
VERSION := $(shell head -1 debian/changelog | grep -o '[0-9][0-9.]*' | head -1)

.PHONY: all test

all:

test:
	bash -n tools/discovery-monitor
	python3 -B -m unittest discover -s tests
	grep -qx 'VERSION = "$(VERSION)"' sbin/printer-beacon || \
	  { echo "sbin/printer-beacon VERSION does not match debian/changelog ($(VERSION))"; exit 1; }
	grep -q '"printer-beacon $(VERSION)"' man/printer-beacon.8 || \
	  { echo "man/printer-beacon.8 does not match debian/changelog ($(VERSION))"; exit 1; }
	@for name in $$(grep -ohE 'printer-beacon_[0-9][0-9.]*_all\.deb' README.md docs/*.md | sort -u); do \
	  [ "$$name" = "printer-beacon_$(VERSION)_all.deb" ] || \
	    { echo "$$name in the documentation does not match debian/changelog ($(VERSION))"; exit 1; }; \
	done
