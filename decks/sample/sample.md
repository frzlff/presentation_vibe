---
title: presentation_vibe
subtitle: A tour of the deck language, written in it
author: Your Name
date: 2026
---

<!-- This deck explains every concept of presentation_vibe on its own slides.
     Read it side by side with the rendered result: `presentation_vibe build sample`. -->

# The deck language {bg=images/waves.svg opacity=0.12}
Markdown in, manim slides out.

## Structure

### Headings are the structure {layout=bullets}
- The **deepest** heading level in a file is the slide level
- Every shallower heading becomes a **divider** slide
- Dividers carry one subtitle, and may have a background picture
. . .
- Every slide names its layout at the end of its heading {anim=rise}

> Note: This deck uses three levels: # parts, ## chapters, ### slides. The divider before this slide is a level-2 heading, the one before it a level-1 heading with a background picture at 12 % opacity.

### Clicks and entrances {layout=bullets}
Elements without an animation fade in together, as one group.
. . .
- A line with only `. . .` waits for a click {anim=rise}
- `{anim=write}` at the end of an element gives it its own entrance {anim=write}
- Entrances: none, fade, rise, write, draw, grow {anim=fade}

> Note: Point out that the first paragraph appeared on its own, then each bullet played its own entrance.

### One idea per slide {layout=title}
Little text, lots of space, one signal.

## Layouts

### Two columns {layout=two-column}
Everything before the column break goes left, everything after it goes right.
1. paragraphs and lists
2. formulas
3. one figure per column
|||
![Standing waves](images/standing-waves.svg){anim=draw width=0.55}

### Text and a figure {layout=image-right}
- Text stacks on the left
- One figure on the right: a picture, a widget or a described animation
- SVG pictures can be drawn stroke by stroke {anim=rise}
![A pendulum](images/pendulum.svg){anim=draw}

# Mathematics
Formulas are first-class.

## Formulas

### The wave equation {layout=formula-focus}
$$ \frac{\partial^2 u}{\partial t^2} = c^2 \, \frac{\partial^2 u}{\partial x^2} $$ {anim=write}
Inline math such as $c = \lambda f$ sits on the text baseline.

### A derivation, one step per click {layout=formula-focus}
```math
u(x,t) = f(x - ct) + g(x + ct)
u_{tt} = c^2 f''(x - ct) + c^2 g''(x + ct)
u_{xx} = f''(x - ct) + g''(x + ct)
u_{tt} = c^2 \, u_{xx}
```
d'Alembert: every solution is a sum of two travelling waves.

> Note: Each click morphs the formula into the next line; matching symbols travel.

# Animation
Widgets for recurring concepts, descriptions for everything else.

## Widgets and data

### A widget: plot {layout=full-figure}
```plot
functions: ["sin(2*pi*x)", "exp(-1.5*x) * sin(2*pi*3*x)"]
x_range: [0, 2]
x_label: time
labels: [pure tone, damped]
```
A widget is a reusable animation with parameters. Each curve is one click.

### Data from a recipe {layout=full-figure}
```plot
data: [derived/chirp.npy]
x_label: time in s
labels: [linear chirp]
```
derived/chirp.npy is made by a recipe listed in derived/manifest.yml, usually from data/.

### A widget: convolution {layout=full-figure}
```convolution
signal: "rect(x/2)"
kernel: "exp(-2*x) * step(x)"
```
The kernel is not symmetric, so the widget first mirrors it, then slides it.

> Note: A box through a leaky integrator: the output charges while the box is on and decays after. Same widget, two lists of numbers, and it becomes discrete.

### The same widget, discrete {layout=full-figure}
```convolution
signal: [1, 3, 3, 1]
kernel: [1, 0, -1]
```
One click per output sample: shift, multiply, add.

### A widget: wavelet {layout=full-figure}
```wavelet
data: derived/chirp.npy
freqs: [0.75, 10]
x_label: time in s
f_label: frequency in Hz
```
The chirp rises from 1 to 6 Hz: the bright ridge climbs with it.

> Note: Short wavelet first: it only rings where the chirp is fast. Stretched: it rings at the start. Then the whole scalogram.

### A widget: nn {layout=full-figure}
```nn
layers: [3, 5, 4, 2]
input: [0.9, 0.2, 0.6]
labels: [features, hidden, hidden, class]
outputs: [speech, music]
seed: 3
```
One click per layer of the forward pass; the brightness of a neuron is its activation.

## Described animations

### Sound in a room {layout=full-figure}
```animate {id=conv-room}
Show the equation x(t) * r(t) = s(t) near the top.
1. Circle x(t) in the accent colour with the caption "dry voice". Below the equation, draw the
   waveform of derived/voice.npy and play derived/voice.wav.
2. Circle r(t) with the caption "room impulse response". Replace the voice by
   derived/rir.npy drawn as stems: the direct sound, then the reflections.
3. Circle s(t) with the caption "what we hear". Replace the stems by the waveform of
   derived/wet.npy and play derived/wet.wav.
```
Generated from the description above and cached in animations/conv-room/.

> Note: The build never reads the prose. Claude's /animate skill turned it into animations/conv-room/scene.py; changing the text makes the animation stale until it is regenerated.

### Two boxes make a triangle {layout=full-figure}
```animate {id=conv-rect}
Show (f * g)(t) = ∫ f(τ) g(t − τ) dτ near the top, f in the accent colour and g in the second accent. Below it a
τ axis with the rectangle f(τ) = rect(τ), and under that an empty axis for (f * g)(t).
1. Circle g(t − τ) with the caption "flipped and shifted". A second rectangle of the
   same width appears as g(t − τ) at the far left, t = −2.
2. Slide g to the right until it covers f (t = 0). The overlap f(τ) g(t − τ) is shaded;
   its area is traced as the output below, which rises linearly to 1.
3. Keep sliding until g has left f (t = 2): the output falls back to zero.
4. Write rect * rect = Λ next to the result: two boxes make a triangle twice as wide.
```
The shaded area at every shift t is one point of the output.

> Note: Pause at t = 0: full overlap, area 1. The triangle is twice as wide as each box because the overlap starts at t = −1 and ends at t = 1.
