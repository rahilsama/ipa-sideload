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

## Signing backend

The setup script installs `darkamenosa/sideload` at a pinned commit and applies `sideload.patch` for Apple sign-in, entitlement handling, and Wi-Fi. Its MIT license is included in `LICENSE.sideload`. [Upstream source](https://github.com/darkamenosa/sideload)
