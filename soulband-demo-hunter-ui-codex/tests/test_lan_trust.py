"""Invitation validation and TLS behavior with independently generated room CAs."""
import base64
import json
from pathlib import Path
import ssl
import time
import sys
import unittest
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import lan_trust
import prepare_tls


class LanTrustTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=Path(__file__).parent/'.data'/('lan-trust-'+uuid.uuid4().hex)
        prepare_tls.prepare(cls.folder/'room')
        cls.pem=(cls.folder/'room/soulband-ca.crt').read_text(encoding='ascii')

    def test_invitation_transfers_only_public_ca_and_address(self):
        link=lan_trust.invitation('https://192.168.1.20:8766',self.pem)
        value=lan_trust.parse(link)
        self.assertEqual(value['address'],'https://192.168.1.20:8766')
        self.assertEqual(value['ca'],self.pem)
        payload=json.loads(base64.urlsafe_b64decode(link[len(lan_trust.PREFIX):]))
        self.assertEqual(set(payload),{'version','address','ca'})
        self.assertNotIn('PRIVATE KEY',json.dumps(payload))

    def test_invitation_rejects_wrong_address_and_non_ca(self):
        for base in ('http://192.168.1.20:8766','https://u:p@host:8766','https://host:90000','https://host/?token=abc','https://host/redirect'):
            with self.subTest(base=base),self.assertRaises(ValueError):lan_trust.invitation(base,self.pem)
        leaf=(self.folder/'room/server.crt').read_text(encoding='ascii')
        with self.assertRaises(ValueError):lan_trust.invitation('https://localhost:8766',leaf)
        key=(self.folder/'room/ca.key').read_text(encoding='ascii')
        with self.assertRaises(ValueError):lan_trust.invitation('https://localhost:8766',self.pem+key)

    def test_invalid_invitation_never_becomes_trusted(self):
        for value in ('soulband://join/@@@@','soulband://join/'+'a'*21000,
                      lan_trust.PREFIX+base64.urlsafe_b64encode(b'{"version":2}').decode()):
            with self.subTest(value=value[:35]),self.assertRaises(ValueError):lan_trust.parse(value)

    def test_confirmed_context_still_requires_hostname_and_chain(self):
        context=lan_trust.context(self.pem)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
        self.assertEqual(len(context.get_ca_certs()),1)

    def test_join_invitation_supplies_one_use_code_and_candidate_addresses(self):
        addresses=['https://192.168.1.20:8766','https://10.0.0.20:8766']
        link=lan_trust.join_invitation(addresses,self.pem,'0123456789',time.time()+300)
        value=lan_trust.parse(link)
        self.assertEqual(value['addresses'],addresses)
        self.assertEqual(value['code'],'0123456789')
        self.assertEqual(value['ca'],self.pem)

    def test_expired_join_invitation_rejected_before_connecting(self):
        link=lan_trust.join_invitation(['https://localhost:8766'],self.pem,'0123456789',time.time()-1)
        with self.assertRaisesRegex(ValueError,'已过期'):lan_trust.parse(link)
        link=lan_trust.join_invitation(['https://localhost:8766'],self.pem,'0123456789',float('nan'))
        with self.assertRaises(ValueError):lan_trust.parse(link)


if __name__=='__main__':unittest.main()
