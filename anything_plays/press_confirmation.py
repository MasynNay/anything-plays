"""Bounded press confirmation, without delaying held-button releases."""


def confirmed_frame_count(value):
    """One frame preserves immediate legacy input; reject malformed values."""
    return value if type(value) is int and 1 <= value <= 5 else 1


class PressConfirmation:
    """Require consecutive observations per port/button, never retain absent keys.

    Store only bounded button counts, not contours, images or object identity.
    Input context changes invalidate pending observations.
    """
    def __init__(self):
        self.context = None
        self.counts = {}

    def update(self, buttons, frames, context):
        frames = confirmed_frame_count(frames)
        if frames == 1:
            self.context = None
            self.counts = {}
            return {0: set(buttons[0]), 1: set(buttons[1])}
        if self.context != context:
            self.counts = {}
            self.context = context
        current = {(port, button) for port in (0, 1)
                   for button in sorted(buttons[port])[:32]}
        self.counts = {
            key: min(frames, self.counts.get(key, 0) + 1)
            for key in current
        }
        return {port: {button for (p, button), count in self.counts.items()
                       if p == port and count >= frames}
                for port in (0, 1)}
