#!/usr/bin/env python3
"""Exercise disk setup failure paths without accessing any block devices."""
from pathlib import Path
import subprocess
import os
import hashlib
import http.server
import json
import threading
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
    def run_download(self, *, disconnect=False, corrupt=False, filename='artemevos-test.img.tar.xz', command=None):
        payload=b'artemevos-image-test' * 4096
        requests=[]
        tokens=[]
        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version='HTTP/1.1'
            def log_message(self, *args): pass
            def do_GET(self):
                if self.path.startswith('/token'):
                    tokens.append(self.path)
                    body=b'{"token":"public-test-token"}'
                    self.send_response(200)
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers(); self.wfile.write(body); return
                requests.append(self.headers.get('Range',''))
                start=int(self.headers.get('Range','bytes=0-').split('=')[1].split('-')[0])
                data=(b'!' * len(payload) if corrupt else payload)[start:]
                self.send_response(206 if start else 200)
                self.send_header('Content-Length',str(len(data)))
                self.send_header('Accept-Ranges','bytes')
                if start: self.send_header('Content-Range',f'bytes {start}-{len(payload)-1}/{len(payload)}')
                self.end_headers()
                if disconnect and len(requests)==1:
                    self.wfile.write(data[:16384]); self.wfile.flush()
                    self.close_connection=True
                else: self.wfile.write(data)
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
        server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp)
                manifest=tmp/'manifest.json'
                manifest.write_text(json.dumps({'layers':[{'digest':'sha256:'+hashlib.sha256(payload).hexdigest(),'size':len(payload),'annotations':{'org.opencontainers.image.title':filename}}]}))
                fake=tmp/'oras'
                fake.write_text('#!/bin/bash\nif [ "$1" = manifest ]; then cat "$ORAS_MANIFEST"; else exit 23; fi\n')
                fake.chmod(0o755)
                env=dict(os.environ, ARTEMEVOS_ORAS_BINARY=str(fake), ARTEMEVOS_REGISTRY_API=f'http://127.0.0.1:{server.server_port}', ARTEMEVOS_DOWNLOAD_RETRY_DELAY='0', ORAS_MANIFEST=str(manifest))
                wrapper=ROOT/'artemevos/airootfs/usr/lib/artemevos-installer/oras'
                args=command or ['pull','--output',str(tmp/'output'),'ghcr.io/test/image:stable']
                result=subprocess.run(['bash',str(wrapper),*args],env=env,capture_output=True,text=True,timeout=20)
                output=tmp/'output'/'artemevos-test.img.tar.xz'
                data=output.read_bytes() if output.exists() else None
                return result,requests,tokens,data,payload
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_interrupted_blob_resumes_with_a_fresh_token(self):
        result,requests,tokens,data,payload=self.run_download(disconnect=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(requests,['','bytes=16384-'])
        self.assertEqual(len(tokens),2)
        self.assertEqual(data,payload)

    def test_corrupted_blob_is_rejected(self):
        result,_,_,_,_=self.run_download(corrupt=True)
        self.assertNotEqual(result.returncode,0)

    def test_non_pull_commands_are_forwarded(self):
        result,requests,_,_,_=self.run_download(command=['manifest','fetch','--help'])
        self.assertEqual(result.returncode,0)
        self.assertEqual(requests,[])

    def test_filename_traversal_is_rejected_before_download(self):
        result,requests,_,_,_=self.run_download(filename='../outside.img.tar.xz')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(requests,[])

if __name__=='__main__': unittest.main()
