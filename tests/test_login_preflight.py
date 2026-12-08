import argparse
from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from sideload import cli, errors
from sideload.apple.anisette import AnisetteProvider


class LoginPreflightTests(unittest.TestCase):
    def test_missing_otp_stops_login_before_credentials(self):
        for response in (None, {}, {"X-Apple-MD-M": "fixture"}):
            with self.subTest(response=response):
                utilities = Mock()
                utilities.retrieveOTPHeadersForDSID_.return_value = response
                with (
                    patch.object(AnisetteProvider, "_load_frameworks"),
                    patch.object(AnisetteProvider, "_lookup_class", return_value=utilities),
                    patch.object(cli, "_prompt") as account_prompt,
                    patch.object(cli.getpass, "getpass") as password_prompt,
                    patch.object(cli.auth_mod, "GrandSlamClient") as apple_client,
                ):
                    with self.assertRaisesRegex(errors.AnisetteError, "missing X-Apple-MD") as failure:
                        cli.cmd_auth_login(argparse.Namespace(email=None, check=False))

                self.assertIn("ipa-sideload login --check", failure.exception.hint)
                account_prompt.assert_not_called()
                password_prompt.assert_not_called()
                apple_client.assert_not_called()

    def test_successful_check_does_not_sign_in(self):
        with (
            patch.object(AnisetteProvider, "get_anisette") as headers,
            patch.object(cli, "_prompt") as account_prompt,
            patch.object(cli.keychain_mod, "KeychainStore") as keychain,
            redirect_stdout(StringIO()) as output,
        ):
            result = cli.cmd_auth_login(argparse.Namespace(email=None, check=True))

        self.assertEqual(result, 0)
        self.assertIn("can generate local Apple Account sign-in data", output.getvalue())
        headers.assert_called_once()
        account_prompt.assert_not_called()
        keychain.assert_not_called()
