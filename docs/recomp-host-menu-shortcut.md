# Recomp Host Menu Shortcut

A platform-neutral, input-backend-independent rising-edge detector for a host-owned controller shortcut such as the
Xbox Guide or PlayStation Home button. It deliberately does not depend on SDL, XInput, Win32, a game input layout or a
particular Recomp menu implementation.

## API

Include `runtime/recomp_host_menu_shortcut.h`, keep one `RecompHostMenuShortcut` state for the active menu shortcut,
and call `recomp_host_menu_shortcut_poll()` once per input poll:

```c
int toggle = recomp_host_menu_shortcut_poll(
    &host_menu_shortcut,
    active_device_id,       // stable nonzero identity; 0 when disconnected
    guide_button_down,      // raw physical state, not filtered by enabled/suppressed
    shortcuts_enabled,
    input_suppressed        // e.g. controller input is gated while the window is unfocused
);
```

The function returns 1 once on the down edge. It returns 0 while held, after release, when disabled/suppressed, or on
the first poll after a device change. A new device whose Home/Guide button is already held must be released before it
can fire. The raw button level must still be passed on every poll when disabled or suppressed; that is what prevents a
held button from becoming a delayed synthetic press after a setting change or focus return.

Use a device identity that is stable for the lifetime of a connection and unique among active devices. SDL 3's
`SDL_JoystickID` is suitable; XInput can use a nonzero value derived from the selected user index plus a connection
generation. Reserve zero for no selected/connected device. Call `recomp_host_menu_shortcut_reset()` when intentionally
starting a new shortcut lifecycle.

Each state object is caller-owned and is not internally synchronized. Serialize polls for a given instance (for example,
under the Recomp project's input lock); separate menus or independently polled devices should use separate state objects.

## SDL3 adapter example

```c
SDL_UpdateGamepads();
SDL_JoystickID id = pad && SDL_GamepadConnected(pad) ? SDL_GetGamepadID(pad) : 0;
int guide_down = id && SDL_GetGamepadButton(pad, SDL_GAMEPAD_BUTTON_GUIDE);
int toggle = recomp_host_menu_shortcut_poll(
    &host_menu_shortcut, (uint64_t)(uint32_t)id, guide_down,
    shortcuts_enabled, input_suppressed);

// Finish the input poll and release its lock before touching the menu.
if (toggle) menu_toggle();
```

SDL maps controller-specific Guide/Home controls to `SDL_GAMEPAD_BUTTON_GUIDE`; applications should not hard-code
Xbox or PlayStation button indices. The operating system, Steam Input, a streaming client or controller firmware can
still intercept the system button. If SDL does not report it, this module cannot recover it.

Keep Guide/Home outside the game's emulated button mapping. This module only decides when to toggle the host menu; the
host must separately block game input while the menu is open and continue polling input for the menu itself.
