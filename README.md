# MK84S-Webhub

Unofficial, locally hosted web keymap editor for the Monstargear MK84S. Uses the stock firmware; no firmware flashing required.

## Version 1.3

- Windows with Python 3 (standard library only)
- Layer 0 and Fn layer editing, modifier combinations, Fn relocation
- Eight tested media actions, profiles, JSON import/export, optional auto apply
- Fixed stock Fn actions remain at their original positions

## Usage

Close the official software and any previous MK84S tray instance. Connect the keyboard in wired WIN mode. Once the application source is uploaded, run `START.cmd` and open `http://127.0.0.1:8765`.

The software writes both complete keymap blocks. Hardware keymap readback is not implemented. Establish a known baseline before applying; unknown settings and macros may be overwritten. Back up `%LOCALAPPDATA%\MK84S-Web\state.json` and keep a spare keyboard available. Do not disconnect during a write.

## WebHID limitation

The observed 05AC:024F device exposes a 64-byte feature report under the protected keyboard collection (usage page 0x0001, usage 0x0006). Its observed vendor-defined collection (0xFFFF:0x0001) advertises only a three-byte input report. A local HID bridge is currently required; direct browser configuration is not implemented.

## Status

This repository is initialized for the v1.3 source. Application files are not included in this initial documentation commit. Unofficial project, not affiliated with the manufacturer.
