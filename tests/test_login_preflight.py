import argparse
from contextlib import redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from sideload import cli, config, errors
from sideload.apple.anisette import AnisetteProvider


class LoginPreflightTests(unittest.TestCase):
    def setUp(self):
        state = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", {"SIDELOAD_HOME": state}))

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

    def test_remote_check_leaves_login_mode_unset(self):
        args = cli.build_parser().parse_args(["auth", "login", "--remote", "--check"])
        paths = config.get_paths()
        with (
            patch.object(cli.anisette_mod, "provider_for") as provider_for,
            patch.object(cli.getpass, "getpass") as password_prompt,
            redirect_stdout(StringIO()) as output,
        ):
            self.assertEqual(cli.cmd_auth_login(args), 0)

        provider_for.assert_called_once_with(paths, True)
        provider_for.return_value.get_anisette.assert_called_once()
        password_prompt.assert_not_called()
        self.assertIn("remote provider generated", output.getvalue())
        self.assertFalse(config.config_path(paths).exists())

    def test_login_remembers_a_mode_after_successful_authentication(self):
        paths = config.get_paths()
        for flag, remote in (("--remote", True), ("--local", False)):
            args = cli.build_parser().parse_args([
                "auth", "login", flag, "--email", "test@example.invalid",
            ])
            with (
                patch.object(cli.anisette_mod, "provider_for") as provider_for,
                patch.object(cli.keychain_mod, "KeychainStore"),
                patch.object(cli.auth_mod, "GrandSlamClient") as client,
                patch.object(cli.getpass, "getpass", return_value="fixture"),
                patch.object(cli.developer_mod, "DeveloperServiceClient") as developer,
                patch.object(cli, "_format_datetime", return_value="scheduled"),
                redirect_stdout(StringIO()),
            ):
                client.return_value.authenticate.side_effect = errors.AuthError("sign-in failed")
                with self.assertRaises(errors.AuthError):
                    cli.cmd_auth_login(args)
                self.assertIs(config.load_config(paths).remote_anisette, not remote)
                client.return_value.authenticate.side_effect = None
                developer.return_value.fetch_teams.return_value = []
                self.assertEqual(cli.cmd_auth_login(args), 0)
                self.assertIs(config.load_config(paths).remote_anisette, remote)
                provider_for.assert_called_with(paths, remote)
