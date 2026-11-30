"""Master of the default theme: the neutral master with a stack of frames as its motif."""

from manim import RIGHT, UP, RoundedRectangle, VGroup

from presentation_vibe.master import SlideMaster


class Master(SlideMaster):
    def motif(self, title):
        """Three slides in a stack, the front one brightest; drawn back to front."""
        th = self.theme
        frames = VGroup()
        for k, opacity in enumerate((0.3, 0.6, 1.0)):
            frame = RoundedRectangle(width=0.96, height=0.6, corner_radius=0.08, color=th.accent,
                                     stroke_width=th.stroke_width, stroke_opacity=opacity)
            frames.add(frame.shift((2 - k) * 0.16 * (RIGHT + UP)))
        return frames
