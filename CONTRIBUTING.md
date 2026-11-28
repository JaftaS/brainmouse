# Contributing to BrainMouse

Contributions are welcome through GitHub issues and pull requests.

For device reports, include the phone model and OS version, computer OS, Bluetooth adapter if known, connection mode, app version, steps to reproduce, and observed behavior. Distinguish a successful compile from successful pairing and cursor control on physical hardware.

Run the Python and JavaScript checks described in the README. For native changes, also run the Android build/lint or iOS build/tests as appropriate. Include the results and any checks you could not perform.

Keep camera processing local. Preserve packet validation, single-controller ownership, button release on disconnect, and the current foreground-only native app lifecycle. Add a focused regression check when changing protocol or control behavior.

Never commit `.runtime/`, private keys, signing certificates, debug/release keystores, provisioning profiles, tokens, personal device logs, or machine-specific SDK paths. Compiled downloads belong in releases.

Contributions to the original project code are submitted under the repository's MIT license. Retain third-party license notices when adding dependencies.
