# MK84S-Webhub

Unofficial Monstargear MK84S keymap editor for stock firmware.

## WebHID 2.0 preview

Open the [web configurator](https://pingpingjinping.github.io/MK84S-Webhub/) once GitHub Pages is enabled for main /docs. Use an HTTPS Chromium browser with WebHID and Web Locks (e.g. Chrome, Edge or Whale), USB wired WIN mode. Close the official app and any local bridge. Click 키보드 연결 and select USB DEVICE. No Python, installer or firmware flash is required. The user verified direct feature report read/write and Caps Lock → F8 via browser console on the wired device. The integrated 2.0 UI still needs physical testing.

Both base and Fn layers are written in full; hardware readback is not implemented. Confirm a known baseline or that the draft matches the device, keep a spare keyboard, and don't disconnect or close the browser during transfer. A failed transfer is locked until stock defaults are restored. Auto apply is never armed on page load. Starting with v2.0.2, clicking Connect explicitly enables full-overwrite consent and auto apply for a successful connection; it does not send any keymap until a subsequent edit. Both controls can be turned off manually. A previous uncertain transfer still blocks writes. Profiles are stored in the current browser origin; export JSON for backups or migration from 1.3. Locked stock Fn functions remain at their original slots.

## Legacy 1.3 local bridge

The root Python, HTML and JS files remain unchanged. Run START.cmd on Windows with Python 3 to use the original local-only version. Back up %LOCALAPPDATA%/MK84S-Web/state.json. No firmware flashing is used by either version.

## Limits

USB wired 05AC:024F only; 2.4 GHz and Bluetooth configuration, onboard readback, macros and firmware-fixed actions are not supported. The keyboard's 64-byte Feature Report (report ID 0) is exposed by the tested browser even though the general keyboard input reports are protected. Vendor-defined collection provides input only.

Unofficial project; not affiliated with the manufacturer.
