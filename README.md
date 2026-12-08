# IPA Sideload

Choose a local IPA in Terminal, sign it with your Apple Account, and install it on an iPhone over USB or Wi-Fi.

## Install on macOS

Install Homebrew first if `uv` or `ideviceinstaller` is missing. Homebrew support varies by Mac model and macOS version. [Homebrew installation and requirements](https://docs.brew.sh/Installation)

```sh
curl -fsSL https://github.com/rahilsama/ipa-sideload/releases/latest/download/install.sh | /bin/sh
export PATH="$HOME/.local/bin:$PATH"
ipa-sideload login
```

The installer adds the command under `~/.local/bin`. Add the `export PATH` line to your shell startup file to use the command in new Terminal windows. Run the same curl command to update.

`ipa-sideload login` prompts for your Apple Account email, password, and any two-factor verification code. It sets the account used to sign apps and saves the sign-in session in your Mac’s Keychain. Run `ipa-sideload login` again to switch accounts. [Signing tool documentation](https://github.com/darkamenosa/sideload/tree/f014cf0254dc7b61133c5a676577f15b1cd42038#security-model)

If macOS reports `AOSKit -45070` or missing `X-Apple-MD`, use the remote sign-in option.

```sh
ipa-sideload login --remote
ipa-sideload
```

Remote mode contacts `mac-ani.jkcoxson.com`, a public provider listed by SideStore. The provider sees a generated device identifier and device provisioning data. Account authentication, including two-factor verification, goes directly to Apple. After a successful login, signing and background refresh use the saved mode. Run `ipa-sideload login --local` to change back. Add `--check` to either login command to test the provider without entering Apple Account credentials or changing the saved mode. [SideStore’s provider list](https://github.com/SideStore/anisette-servers/blob/main/servers.json)

You can also sign with an Apple Development certificate and a matching provisioning profile that includes the iPhone. [Apple’s provisioning profile instructions](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile)

```sh
ipa-sideload ~/Downloads/'My App.ipa' --p12 developer.p12 --profile app.mobileprovision
```

Certificate signing prompts for the `.p12` passphrase. It uses an existing profile, which you renew separately. IPAs with extensions require a profile that covers those extensions.

You can also download the ZIP from Releases, extract it, then run `./setup` and `./ipa-sideload login` from that folder. Setup installs missing tools, creates a local Python 3.12 environment, and adds the Apple WWDR G3 intermediate certificate to your login Keychain if needed. [GitHub Releases](https://github.com/rahilsama/ipa-sideload/releases/latest) · [Apple’s signing certificate documentation](https://developer.apple.com/help/account/certificates/wwdr-intermediate-certificates)

## Use

Connect and unlock your iPhone. Tap **Trust** if prompted. On iOS 16 and later, enable **Developer Mode** under **Settings → Privacy & Security**, restart, and confirm on the phone. [Apple’s Developer Mode instructions](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)

```sh
ipa-sideload
```

Enter a number to select an IPA from `~/Downloads`. If you skipped login or your session has expired, the installer prompts for sign-in when you select an IPA.

If macOS prompts for Keychain access during signing, approve `codesign` to use your Apple Development key.

```sh
ipa-sideload ~/Downloads/'My App.ipa'
ipa-sideload --directory ~/Downloads/Builds
ipa-sideload --devices
ipa-sideload --pair
ipa-sideload --udid YOUR_DEVICE_UDID ~/Downloads/'My App.ipa'
```

The script keeps the original IPA and removes the temporary signed copy after the install attempt. For a free Apple Personal Team, the provisioning profile expires after seven days. Run the script again with the same IPA and Apple Account to re-sign and reinstall the app. [Apple’s Personal Team limits](https://developer.apple.com/help/account/basics/about-your-developer-account/#enable-a-personal-team-in-xcode)

## Use Wi-Fi

Pair the iPhone with the Mac over USB first. In Finder, select the iPhone, open **General**, enable **Show this iPhone when on Wi-Fi**, and click **Apply**. Then you can unplug the cable. Keep both devices on the same Wi-Fi network. [Apple’s Wi-Fi setup instructions](https://support.apple.com/en-us/102471)

```sh
ipa-sideload --devices --wifi
ipa-sideload --wifi
ipa-sideload --wifi ~/Downloads/'My App.ipa'
```

## Automatic refresh

After signing in and installing an IPA with this tool, enable background refresh:

```sh
ipa-sideload daemon start
ipa-sideload daemon status
```

The macOS LaunchAgent checks at Mac login and every 15 minutes while your Mac is awake and logged in. It starts trying to renew each app two days before its signing profile expires. It uses USB when available, or Wi-Fi when the paired iPhone is reachable. If the iPhone is away or the Mac is asleep, the next available check picks up apps that are still due, including expired ones. [Apple’s LaunchAgent documentation](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html)

The agent keeps private copies of the source IPAs under `~/Library/Application Support/sideload/refresh-sources`. When you first enable it, keep the original IPAs available so it can save copies for your existing installs. Reinstall from the source IPA if a tracked app has no copy. A tracked app can refresh when you’re signed in with the Apple Account used to install it. If Apple asks you to sign in again, run `ipa-sideload login` to resume pending checks.

```sh
ipa-sideload daemon run   # Check now for apps that are due
ipa-sideload daemon stop  # Stop the background checks
```

`daemon status` shows the refresh log path and tells you if Apple sign-in is needed. If macOS requests signing-key access during a refresh, approve `/usr/bin/codesign` in the Keychain prompt.

## Signing backend

The setup script installs `darkamenosa/sideload` at a pinned commit and applies `sideload.patch` for Apple sign-in, entitlement handling, Wi-Fi, and automatic refresh. Its MIT license is included in `LICENSE.sideload`. [Upstream source](https://github.com/darkamenosa/sideload)
