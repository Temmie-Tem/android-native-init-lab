"""No device, network, station file, SSH connection or reusable key."""
from contextlib import nullcontext, redirect_stdout
import hmac
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

BASE=Path(__file__).resolve().parents[1]/'workspace/public/src/platform/base_v2'
with patch.object(sys,'path',[str(BASE/'diskroot'),str(BASE/'resident_ram'),*sys.path]):
    import server5_keys as keys
    import slot_pc as client
    import slot_read


class Server6(unittest.TestCase):
    def test_profiles(self):
        for name,spec in client.SERVERS.items():
            self.assertEqual(slot_read.LIMITS[name],(spec.job,spec.blocks,spec.seconds*1000))
            self.assertEqual(slot_read.LIMITS[name],slot_read.LIMITS[spec.slot])

    def test_current_boot(self):
        pub=b'fixture'
        boot='current'
        packet=b'RAMSSH01'+boot.encode()+b'\n'+pub
        body=packet+hmac.digest(bytes(32),packet,'sha256')
        self.assertEqual(client.verified_host(body,boot,bytes(32),pub),pub)
        for changed in ('other',boot):
            with self.assertRaisesRegex(ValueError,'boot_host_key'):
                client.verified_host(body,changed,bytes(32),pub if changed!=boot else b'other')

    def test_dispatch(self):
        for name,spec in client.SERVERS.items():
            for link in ('wifi','usb'):
                for args in ('','slots','ram','apt status','show','watch','export','resume',
                             'publish nginx 80','publish lighttpd 81','unpublish','ports'):
                    with self.subTest(profile=name,link=link,cmd=args):
                        srv=MagicMock()
                        session=(srv,['ssh'],None,spec.seconds,None,None,None,None,None)
                        with patch.object(client,'session',return_value=nullcontext(session)) as connect, \
                             patch.object(client,'relay',return_value=nullcontext()), \
                             patch.object(client.sp,'call',return_value=0) as cmd, \
                             patch.object(client.sys.stdout,'isatty',return_value=False):
                            client.main(['--profile',name,link,*args.split()])
                            connect.assert_called_once_with(name,link)
                            if args in ('export','watch'):
                                srv.watch.assert_called_once_with(['ssh'],None,spec.seconds,args=='export',None)
                            elif args=='apt status':self.assertIn('slot-enter apt-status',cmd.call_args.args[0][-1])
                            else:cmd.assert_called_once()

    def test_grammar_before_session(self):
        with patch.object(client,'session') as connect:
            for args in ('--profile fake','usb wifi','publish nginx 2222','slots extra',
                         'web *.example','apt install','publish lighttpd 80;echo'):
                with self.assertRaises(ValueError):client.main(args.split())
            connect.assert_not_called()

    def test_operator_wire(self):
        nonce=bytes(range(32))
        secret=hmac.digest(bytes(32),keys.TAG,'sha256')
        public=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.OpenSSH,PublicFormat.OpenSSH)
        key=keys.parse(public+b' fixture\n')
        self.assertEqual(key,public+b'\n')
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'enroll').write_bytes(secret)
            def local(path):
                return folder/Path(path).name
            for op,replay,ack in [('add',False,b'K'),('remove',False,b'K'),
                                  ('add',True,b'K'),('remove',False,b'')]:
                with self.subTest(op=op,replay=replay,ack=ack):
                    (folder/'operators').write_bytes(b'' if op=='add' else key)
                    message=keys.enroll(secret,bytes(32) if replay else nonce,op,key)
                    owner=MagicMock()
                    wanted=b'K'+(key if op=='add' else b'')
                    owner.send.return_value=len(wanted)
                    owner.recv.return_value=ack
                    out=io.StringIO()
                    with patch.object(keys,'Path',side_effect=local), \
                         patch.object(keys,'STORE',folder/'operators'), \
                         patch.object(keys.os,'urandom',return_value=nonce), \
                         patch.object(keys.sys,'stdin',SimpleNamespace(buffer=io.BytesIO(message))), \
                         patch.object(keys,'open',side_effect=lambda f,m:open(local(f),m),create=True), \
                         patch.object(keys.socket,'socket') as sock,redirect_stdout(out):
                        sock.return_value.__enter__.return_value=owner
                        if replay or not ack:
                            with self.assertRaises(ValueError):keys.serve()
                        else:keys.serve()
                        if replay:sock.assert_not_called()
                        else:
                            owner.connect.assert_called_once_with('/slot/enroll')
                            owner.send.assert_called_once_with(wanted)
                        self.assertEqual('updated' in out.getvalue(),bool(ack and not replay))
