#!/usr/bin/env python3
"""Exercise disk setup failure paths without accessing any block devices."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "artemevos/airootfs/root/install.sh"

class DiskFailureTests(unittest.TestCase):
    def run_bootstrap(self, failure):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp)/"installer.conf"
            conf.write_text('OS_NAME=test\nIMAGE_REPO=test/test\nDEFAULT_CHANNEL=stable\nUSERNAME=test\n')
            script = r'''
export ARTEMEVOS_INSTALLER_CONFIG=$1
source "$2"
# Every potentially destructive program is a shell stub.
cmd() { echo "$*"; [ "$1" != "$failure" ]; }
wipefs() { cmd wipefs; }
parted() { cmd parted; }
partprobe() { cmd partprobe; }
udevadm() { cmd udevadm; }
sleep() { :; }
part_of() { echo /dev/null; }
mkfs.btrfs() { cmd mkfs.btrfs; }
mkfs.vfat() { cmd mkfs.vfat; }
mount() { cmd mount; }
btrfs() { cmd btrfs; }
bootctl() { cmd bootctl; }
MOUNT_PATH=$3/root
failure=$4
if bootstrap_disk /dev/never-a-real-disk test; then exit 90; fi
'''
            return subprocess.run(['bash','-c',script,'test',str(conf),str(INSTALLER),tmp,failure],text=True,capture_output=True)

    def test_wipe_failure_stops_before_partitioning(self):
        result=self.run_bootstrap('wipefs')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.strip(),'wipefs')

    def test_partitioning_failure_stops_before_formatting(self):
        result=self.run_bootstrap('parted')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.splitlines(),['wipefs','parted'])

    def test_no_device_access_when_only_loading_functions(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf=Path(tmp)/'installer.conf';conf.write_text('')
            result=subprocess.run(['bash','-c','export ARTEMEVOS_INSTALLER_CONFIG=$1; source "$2"','test',str(conf),str(INSTALLER)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'')

if __name__=='__main__': unittest.main()
