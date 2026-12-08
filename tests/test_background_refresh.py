import argparse
from datetime import UTC, datetime, timedelta
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from sideload import cache, cli, config, daemon, errors
from sideload.models import InstallRecord


class BackgroundRefreshTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, SIDELOAD_HOME=temp))
        self.paths = config.get_paths()
        config.ensure_dirs(self.paths)
        self.cache = cache.ResourceCache(self.paths)
        self.args = argparse.Namespace(all=True, udid=None, due=True)
        self.now = datetime.now(UTC)
        self.session = SimpleNamespace(
            dsid="account",
            account=SimpleNamespace(first_name="Test", last_name="Account"),
            token_expiry=self.now + timedelta(days=1),
        )
        self.load_session = self.enterContext(patch.object(cli, "_load_session"))
        self.load_session.return_value = (self.paths, config.SideloadConfig(), None, self.session)
        self.usb = Mock()
        self.wifi = Mock()
        for transport in (self.usb, self.wifi):
            transport.list_devices.return_value = []
            transport.is_paired.return_value = True
            transport.developer_mode_enabled.return_value = True
        self.enterContext(patch.object(
            cli.usbmux_mod, "LibimobiledeviceTransport",
            side_effect=lambda *, network: self.wifi if network else self.usb,
        ))
        self.device = SimpleNamespace(udid="recorded-device")

    def remember(self, bundle_id, expiry, *, snapshot=True):
        original = self.paths.root / (bundle_id + ".ipa")
        original.write_bytes(b"source fixture")
        record = InstallRecord(
            original_bundle_id=bundle_id,
            resigned_bundle_id=bundle_id + ".signed",
            app_id_identifier="app-id",
            profile_uuid="old-profile",
            dsid=self.session.dsid,
            udid=self.device.udid,
            installed_at=self.now - timedelta(days=6),
            ipa_path=str(original),
            profile_expires_at=expiry,
        )
        if snapshot:
            record = cli._stage_refresh_record(self.paths, record)
        self.cache.record_install(record)
        return record

    def test_expired_record_waits_for_wifi_and_refreshes_once(self):
        expired = self.remember("com.example.expired", self.now - timedelta(hours=1))
        self.remember("com.example.valid", self.now + timedelta(days=6))
        saved_ipa = Path(expired.refresh_ipa_path)
        Path(expired.ipa_path).unlink()

        self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_OK)
        self.load_session.assert_not_called()
        self.assertEqual(saved_ipa.read_bytes(), b"source fixture")

        self.wifi.list_devices.return_value = [self.device]
        new_expiry = self.now + timedelta(days=7)
        outcome = SimpleNamespace(
            profile=SimpleNamespace(uuid="new-profile"),
            profile_expires_at=new_expiry,
            resigned_bundle_id=expired.resigned_bundle_id,
            output_ipa="/tmp/fixture-signed.ipa",
        )
        with (
            patch.object(cli, "_sign_pipeline", return_value=outcome) as sign,
            patch.object(cli.profile_mod, "assert_profile_usable"),
            patch.object(cli.installer_mod, "DeviceAppClient") as installer,
        ):
            self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_OK)
            self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_OK)

        signed = sign.call_args.args[0]
        self.assertEqual(Path(signed.ipa), saved_ipa)
        self.assertEqual(signed.bundle_id, expired.resigned_bundle_id)
        self.assertGreater(signed.renew_before, self.now + timedelta(days=1))
        sign.assert_called_once()
        installer.assert_called_once_with(self.wifi)
        installer.return_value.install.assert_called_once()
        refreshed, *_ = self.cache.load_install_records(expired.udid)
        self.assertEqual(refreshed.profile_expires_at, new_expiry)

    def test_rejected_session_waits_for_login_and_prefers_usb(self):
        record = self.remember("com.example.due", self.now + timedelta(hours=12))
        self.usb.list_devices.return_value = self.wifi.list_devices.return_value = [self.device]
        self.load_session.side_effect = errors.SessionExpiredError("test session rejected")
        self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_REAUTH)
        self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_REAUTH)
        self.load_session.assert_called_once()
        self.assertTrue(daemon.needs_login_path(self.paths).is_file())

        with (
            patch.object(cli.anisette_mod.AnisetteProvider, "get_anisette"),
            patch.object(cli.getpass, "getpass", return_value="test-password"),
            patch.object(cli.auth_mod, "GrandSlamClient") as auth,
            patch.object(cli.keychain_mod, "KeychainStore"),
            patch.object(cli.developer_mod, "DeveloperServiceClient") as developer,
        ):
            auth.return_value.authenticate.return_value = self.session
            developer.return_value.fetch_teams.return_value = []
            self.assertEqual(cli.cmd_auth_login(argparse.Namespace(email="test@example.invalid")), 0)
        self.assertFalse(daemon.needs_login_path(self.paths).exists())

        self.load_session.side_effect = None
        refreshed = Mock(return_value=daemon.RefreshAppOutcome(
            record.resigned_bundle_id, daemon.RefreshStatus.REFRESHED, "fixture"
        ))
        with patch.object(cli, "_refresh_one_app", refreshed):
            self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_OK)
        self.assertIs(refreshed.call_args.args[2], self.usb)

    def test_missing_snapshot_is_retained_for_retry(self):
        record = self.remember("com.example.pending", self.now, snapshot=False)
        self.wifi.list_devices.return_value = [self.device]
        with patch.object(cli, "_sign_pipeline") as sign:
            self.assertEqual(cli.cmd_refresh(self.args), errors.EXIT_ERROR)
        sign.assert_not_called()
        self.assertEqual(self.cache.load_install_records(record.udid), [record])

    def test_no_reinstall_with_a_profile_apple_has_not_renewed(self):
        old_profile = SimpleNamespace(
            uuid="old-profile", team_identifier="team", device_ids=[self.device.udid],
            developer_certificates=[b"certificate"],
            expiration_date=self.now + timedelta(hours=12),
        )
        developer = Mock()
        developer.fetch_provisioning_profile.return_value = old_profile
        store = Mock()
        store.find_profile_for_bundle.return_value = old_profile
        with patch.object(cli.profile_mod, "assert_profile_usable"):
            with self.assertRaisesRegex(errors.ProfileError, "has not issued a longer-lived profile"):
                cli._profile_for_bundle(
                    developer, SimpleNamespace(identifier="team"), store, "account", Mock(),
                    "com.example.test", self.device.udid, b"certificate",
                    renew_before=self.now + daemon.RENEWAL_WINDOW,
                    renew_after=old_profile.expiration_date,
                )
        developer.fetch_provisioning_profile.assert_called_once()
