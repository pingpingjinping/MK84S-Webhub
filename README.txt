MK84S Web v1.3 / Windows / Python 3 (standard library only)

1. Exit the previous MK84S tray program (including hidden notification icons)
   and close the stock app. Back up %LOCALAPPDATA%\MK84S-Web\state.json.
2. Extract this ZIP into a new folder and run START.cmd. The browser opens
   http://127.0.0.1:8765. If needed, reload with Ctrl+F5. START_CONSOLE.cmd is
   the fallback. Exit via the tray menu or Ctrl+C after a write finishes.
3. USB WIN mode. Layer 0 = ordinary keymap; Layer 1 = Fn keymap. Select a
   physical key above and its assignment below. Fn can be a source or target.
   Ctrl/Shift/Alt/Win combinations use a normal key as their target; Fn,
   standalone modifiers and media actions do not accept modifier flags.
4. Eight hardware-confirmed media actions can be assigned in either layer:
   display brightness +/-; previous, play/pause, next; mute, volume +/-.
   Auto apply is available for these actions. The test dashboard is removed.
5. Layer 1's 17 documented positions for nonworking/unconfirmed stock actions
   are locked conservatively: F3-F6, 1-4, Backspace, four arrows, Insert, End,
   Win and W. Their stock functions remain displayed; the underlying slots
   use the stock default, not a custom remap. Layer 0 remains fully editable.
   Work view/task manager are not offered as separate assignment buttons.
   Not all 17 source locks were individually hardware-tested; they reflect
   the reported behavior and conservative policy. WIN-mode manual labels are
   documentation, not hardware readback. Other stock Fn defaults unspecified.
6. Right-click a changed editable key to restore its stock function. Reset
   current layer leaves the other alone; reset both clears both. Confirm the
   baseline and explicitly Apply. Both full blocks are always sent with
   separate checksums using the existing 34-request HID sequence. Auto apply
   is optional; 450ms debounce, no startup write or auto retry. Keep another
   keyboard available especially when moving Fn or modifiers.
7. Existing profiles use schema v5; v1-4 imports remain supported. During
   upgrade, legacy unsupported assignments and edits to locked Layer 1 slots
   are removed from local drafts/profiles; the exact original state is backed
   up as state-pre-v1.3-*.json. If last transmission contains invalid entries,
   its record is cleared rather than pretending that the cleaned map is on
   the device. Auto is disabled when cleanup occurs. No device write during
   migration. A notice is shown. External JSON with disallowed assignments
   is rejected, not silently edited. Restore the backup before downgrading.
8. Loading a profile changes only the draft and disarms auto. Connection is
   checked every 2.5s while idle; disconnect disarms. Failed/interrupted writes
   lock further writes until stock defaults are restored and recovery confirmed.
   Never unplug or close during transfer; do not use the stock app concurrently.

NOT hardware readback or backup. Existing unknown settings or macros may be
   overwritten. If locked, first establish known defaults. No firmware flash.
LT, MT, arbitrary additional layers, macros, mouse keys and unsupported stock
   internal actions are not implemented.
Local state: %LOCALAPPDATA%\MK84S-Web\state.json
Log: %LOCALAPPDATA%\MK84S-Web\remap_log.txt
Startup errors: %LOCALAPPDATA%\MK84S-Web\startup_error.txt
Local HTTP only; Host/origin/token checks, no external runtime dependencies.
