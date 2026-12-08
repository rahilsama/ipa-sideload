import json
import plistlib
from stat import S_IMODE
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from sideload import config, errors
from sideload.apple import remote_anisette


class RemoteAnisetteTests(unittest.TestCase):
    def setUp(self):
        state = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", {"SIDELOAD_HOME": state}))
        self.provider = remote_anisette.RemoteAnisetteProvider(config.get_paths())

    def test_provisions_once_and_reuses_device_for_fresh_headers(self):
        responses = [
            {"client_info": "<MacBookPro13,3> <Mac OS X;10.12.6;16G29>", "user_agent": "akd/1.0"},
            {"urls": {
                "midStartProvisioning": "https://gsa.apple.com/start",
                "midFinishProvisioning": "https://gsa.apple.com/finish",
            }},
            {"Response": {"spim": "start-blob"}},
            {"Response": {"ptm": "finish-blob", "tk": "token-blob"}},
            {"X-Apple-I-MD": "first", "X-Apple-I-MD-M": "machine", "X-Apple-I-MD-RINFO": "1"},
            {"X-Apple-I-MD": "second", "X-Apple-I-MD-M": "machine", "X-Apple-I-MD-RINFO": "1"},
        ]
        with (
            patch("requests.Session.request") as request,
            patch.object(remote_anisette, "connect") as connect,
        ):
            request.side_effect = [
                Mock(status_code=200, content=plistlib.dumps(value), **{"json.return_value": value})
                for value in responses
            ]
            socket = connect.return_value.__enter__.return_value
            socket.recv.side_effect = [json.dumps(value) for value in [
                {"result": "GiveIdentifier"},
                {"result": "GiveStartProvisioningData"},
                {"result": "GiveEndProvisioningData", "cpim": "challenge-blob"},
                {"result": "ProvisioningSuccess", "adi_pb": "Y2FjaGU="},
            ]]
            first = self.provider.get_anisette()
            second = self.provider.get_anisette()

        self.assertEqual(first.device_unique_id, second.device_unique_id)
        self.assertEqual((first.one_time_password, second.one_time_password), ("first", "second"))
        self.assertEqual(S_IMODE(self.provider.state.stat().st_mode), 0o600)
        connect.assert_called_once()
        self.assertEqual([call.args[1] for call in request.call_args_list], [
            f"https://{remote_anisette.HOST}/v3/client_info", remote_anisette.APPLE_LOOKUP,
            "https://gsa.apple.com/start", "https://gsa.apple.com/finish",
            f"https://{remote_anisette.HOST}/v3/get_headers", f"https://{remote_anisette.HOST}/v3/get_headers",
        ])
        self.assertTrue(all(call.kwargs["allow_redirects"] is False for call in request.call_args_list))
        identifier = json.loads(socket.send.call_args_list[0].args[0])["identifier"]
        self.assertEqual(json.loads(socket.send.call_args_list[1].args[0]), {"spim": "start-blob"})
        self.assertEqual(json.loads(socket.send.call_args_list[2].args[0]), {"ptm": "finish-blob", "tk": "token-blob"})
        self.assertEqual(request.call_args.kwargs["json"], {"identifier": identifier, "adi_pb": "Y2FjaGU="})

    def test_rejects_provisioning_urls_outside_apple(self):
        for url in ("https://gsa.apple.com.example.invalid/start", "http://gsa.apple.com/start"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                remote_anisette._apple_url(url)
