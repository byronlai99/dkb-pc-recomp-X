#include <assert.h>
#include <stdio.h>

#include "recomp_host_menu_shortcut.h"

static RecompHostMenuShortcut shortcut;

static void sample(uint64_t device, int down, int enabled, int suppressed, int expected) {
    int actual = recomp_host_menu_shortcut_poll(&shortcut, device, down, enabled, suppressed);
    assert(actual == expected);
}

int main(void) {
    // Initial connection and idle state establish a baseline.
    recomp_host_menu_shortcut_reset(&shortcut);
    sample(0, 0, 1, 0, 0);
    sample(10, 0, 1, 0, 0);

    // A press fires once, a hold never repeats, and a release rearms the next press.
    sample(10, 1, 1, 0, 1);
    sample(10, 1, 1, 0, 0);
    sample(10, 1, 1, 0, 0);
    sample(10, 0, 1, 0, 0);
    sample(10, 1, 1, 0, 1);
    sample(10, 0, 1, 0, 0);

    // Disabling shortcuts while Guide is held must not create a delayed press when re-enabled.
    sample(10, 1, 0, 0, 0);
    sample(10, 1, 1, 0, 0);
    sample(10, 0, 1, 0, 0);
    sample(10, 1, 1, 0, 1);
    sample(10, 0, 1, 0, 0);

    // Background suppression tracks the raw level but never fires on return while still held.
    sample(10, 1, 1, 1, 0);
    sample(10, 1, 1, 0, 0);
    sample(10, 0, 1, 0, 0);
    sample(10, 1, 1, 0, 1);
    sample(10, 0, 1, 0, 0);

    // A newly selected controller that is already holding Guide is seeded, not treated as a new press.
    sample(20, 1, 1, 0, 0);
    sample(20, 1, 1, 0, 0);
    sample(20, 0, 1, 0, 0);
    sample(20, 1, 1, 0, 1);
    sample(20, 0, 1, 0, 0);

    // Disconnect and reconnect use a fresh identity; reconnecting while held still requires a release.
    sample(0, 0, 1, 0, 0);
    sample(30, 1, 1, 0, 0);
    sample(30, 1, 1, 0, 0);
    sample(30, 0, 1, 0, 0);
    sample(30, 1, 1, 0, 1);
    sample(30, 0, 1, 0, 0);

    // A disconnected device cannot report a button-down state.
    sample(0, 1, 1, 0, 0);
    sample(30, 0, 1, 0, 0);
    sample(30, 1, 1, 0, 1);

    // Null state is safe for optional integrations.
    assert(!recomp_host_menu_shortcut_poll(NULL, 10, 1, 1, 0));

    puts("Recomp Host Menu Shortcut: edge, hold, release, disable, suppress, device switch and reconnect passed");
    return 0;
}
