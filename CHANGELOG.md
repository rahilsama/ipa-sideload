# Changelog

## v0.4.0

- Add `ipa-sideload login --remote` for Macs that cannot generate local Apple Account sign-in data.
- Reuse the selected provider for signing, later logins, and background refresh. Use `login --local` to switch back and `--check` to test either provider without an account.

## v0.3.0

- Check local Apple sign-in data before asking for credentials, and expose the check as `ipa-sideload login --check`.
- Support installing with an Apple-issued certificate and provisioning profile when local Apple Account sign-in is unavailable.

## v0.2.0

- Add an opt-in macOS LaunchAgent that renews and reinstalls tracked apps over USB or Wi-Fi within two days of expiration.
- Retry due apps when the phone is reachable again, including after expiration, and resume after Apple Account sign-in.
- Keep private IPA copies for background signing and expose `daemon start`, `status`, `run`, and `stop`.

## v0.1.0

- Install the CLI from GitHub Releases using curl.
- Run `ipa-sideload login` to set the Apple Account before selecting an IPA.
- Choose an IPA in Terminal and install it on a paired iPhone over USB or Wi-Fi.
