"""Widgets: parameterised, reusable animations of concepts, played beat by beat.

A widget is written in a deck as a fenced block whose name is the widget name and whose
body is YAML validated by the widget's ``Params`` model::

    ```plot
    functions: ["sin(2*pi*x)"]
    x_range: [0, 2]
    ```

Each beat is one click. See :mod:`presentation_vibe.widgets.base` for the interface.
"""
