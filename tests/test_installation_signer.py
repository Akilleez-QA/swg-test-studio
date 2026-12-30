"""Only temporary synthetic storage, no operator home or service."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from swg_test_studio import installation_signer as keys, shared_character


@unittest.skipUnless(sys.platform == 'darwin', 'Mac operator')
class Installation(unittest.TestCase):
    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(keys, '_home', return_value=Path(tmp).resolve()):
            deployment = 'a'*64
            pin = subprocess.check_output([sys.executable, '-B', '-c', """
from pathlib import Path
import sys
from swg_test_studio import installation_signer as keys
keys._home = lambda: Path(sys.argv[1]).resolve()
print(keys.create(sys.argv[2]).pin)
""", tmp, deployment], text=True).strip()
            signer = keys.open_existing(deployment, pin)
            shared_character.render(signer.public_der, deployment, '/example')
            payload = ':'.join(['sc1', deployment] + ['example']*25 + ['f'*64]).encode()
            signature = signer.sign(payload)
            pub = Path(tmp)/'public.pem'
            pub.write_bytes(keys._run('/usr/bin/openssl', 'rsa', '-pubin', '-inform', 'DER',
                                      '-pubout', data=signer.public_der))
            sig = Path(tmp)/'signature'
            sig.write_bytes(signature)
            keys._run('/usr/bin/openssl', 'dgst', '-sha256', '-verify', str(pub),
                      '-signature', str(sig), data=payload)
            with self.assertRaises(ValueError):
                keys.open_existing(deployment, '0'*64)
            with self.assertRaises(FileExistsError):
                keys.create(deployment)
            with self.assertRaises(ValueError):
                signer.sign(payload.replace(deployment.encode(), b'b'*64))
            key = next((Path(tmp)/'.studio-sc1').glob('*.pem'))
            key.chmod(0o644)
            with self.assertRaises(ValueError):
                keys.open_existing(deployment, pin)
            key.unlink()
            with self.assertRaises(FileNotFoundError):
                keys.open_existing(deployment, pin)
            self.assertFalse(key.exists())
