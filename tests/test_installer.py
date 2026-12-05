#!/usr/bin/env python3
"""Exercise disk setup failure paths without accessing any block devices."""
from pathlib import Path
import subprocess
import os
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

class DownloadTests(unittest.TestCase):
    def run_oras(self, failures, command):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            fake=tmp/'oras'
            fake.write_text("""#!/bin/bash
count=$(cat \"$COUNT_FILE\" 2>/dev/null || echo 0)
count=$((count + 1))
echo \"$count\" > \"$COUNT_FILE\"
printf '%s' \"${GODEBUG:-}\" > \"$DEBUG_FILE\"
[ \"$count\" -gt \"$FAILURES\" ] || exit 23
""")
            fake.chmod(0o755)
            env=dict(os.environ, ARTEMEVOS_ORAS_BINARY=str(fake), ARTEMEVOS_DOWNLOAD_RETRY_DELAY='0', COUNT_FILE=str(tmp/'count'), DEBUG_FILE=str(tmp/'debug'), FAILURES=str(failures), GODEBUG='cgocheck=1')
            wrapper=ROOT/'artemevos/airootfs/usr/lib/artemevos-installer/oras'
            result=subprocess.run(['bash',str(wrapper),command,'example/image:stable'],env=env,capture_output=True,text=True)
            return result,int((tmp/'count').read_text()),(tmp/'debug').read_text()

    def test_pull_retries_then_succeeds(self):
        result,count,debug=self.run_oras(2,'pull')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(count,3)
        self.assertEqual(debug,'cgocheck=1,http2client=0')

    def test_pull_stops_after_three_failures(self):
        result,count,_=self.run_oras(10,'pull')
        self.assertEqual(result.returncode,23)
        self.assertEqual(count,3)

    def test_manifest_errors_are_not_retried(self):
        result,count,debug=self.run_oras(10,'manifest')
        self.assertEqual(result.returncode,23)
        self.assertEqual(count,1)
        self.assertEqual(debug,'cgocheck=1')

if __name__=='__main__': unittest.main()
