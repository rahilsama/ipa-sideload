#!/bin/sh

set -eu

die() {
    printf '%s\n' "$*" >&2
    exit 1
}

download() {
    /usr/bin/curl --proto '=https' --proto-redir '=https' -fsSL --max-time 60 \
        --output "$2" "$1"
}

main() {
    [ "$(uname -s)" = Darwin ] || die 'IPA Sideload requires macOS.'

    repository=https://github.com/rahilsama/ipa-sideload
    release_url="$repository/releases/latest/download"
    archive=ipa-sideload-macos.zip
    install_root="$HOME/.local/share/ipa-sideload"
    bin_dir="$HOME/.local/bin"
    launcher="$bin_dir/ipa-sideload"

    /bin/mkdir -p "$install_root/versions" "$bin_dir"
    scratch=$(/usr/bin/mktemp -d "$install_root/.install.XXXXXXXX")
    trap '/bin/rm -rf -- "$scratch"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM

    download "$release_url/$archive.sha256" "$scratch/checksum"
    read -r checksum rest < "$scratch/checksum" || die 'The release checksum is missing.'
    case "$checksum" in
        *[!0-9a-f]*) die 'The release checksum is invalid.' ;;
    esac
    [ "${#checksum}" -eq 64 ] || die 'The release checksum is invalid.'

    version_dir="$install_root/versions/$checksum"
    if [ -d "$version_dir" ]; then
        "$version_dir/setup"
    else
        download "$release_url/$archive" "$scratch/$archive"
        archive_digest=$(/usr/bin/shasum -a 256 "$scratch/$archive")
        [ "${archive_digest%% *}" = "$checksum" ] || die 'The release archive failed its checksum check. Run the installer again.'
        /usr/bin/unzip -q "$scratch/$archive" -d "$scratch"
        project="$scratch/ipa-sideload"
        "$project/setup"
        "$project/.venv/bin/python" -c 'import os, sys; os.rename(sys.argv[1], sys.argv[2])' "$project" "$version_dir"
    fi

    target="$version_dir/ipa-sideload"
    if [ -e "$launcher" ] || [ -L "$launcher" ]; then
        previous_target=$(/usr/bin/readlink "$launcher" || true)
        case "$previous_target" in
            "$install_root"/versions/*/ipa-sideload)
                /bin/ln -s "$target" "$scratch/launcher"
                /bin/mv -fh -- "$scratch/launcher" "$launcher"
                ;;
            *)
                printf '\n%s\n' "Installed at $target" \
                    "An existing command is using $launcher. To use this release, run:" \
                    "  \"$target\" login"
                return
                ;;
        esac
    else
        /bin/ln -s "$target" "$launcher"
    fi

    printf '\n%s\n' "Installed at $launcher"
    case ":$PATH:" in
        *":$bin_dir:"*) ;;
        *) printf '%s\n' 'Run this to add it to your current shell:' '  export PATH="$HOME/.local/bin:$PATH"' ;;
    esac
    printf '%s\n' 'Set your Apple Account with ipa-sideload login, then run ipa-sideload.'
}

main "$@"
