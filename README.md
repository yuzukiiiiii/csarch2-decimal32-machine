# Decimal32 Floating-Point Machine

A Streamlit learning tool for IEEE 754 decimal32 conversion, rounding, subtraction,
and division.

## Live website deployment link

https://csarch2-decimal32-machine.streamlit.app/

## Demo Video

https://youtu.be/I4t3Czv-csc

## Run the application

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens with three workbenches: conversion, rounding, and arithmetic.
Arithmetic accepts decimal or IEEE hexadecimal operands and displays the selected
rounding mode's result and calculation steps.

## Run the tests

Install the test dependency and run the complete suite from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

The test files also include `unittest` cases, but `pytest` is the recommended
runner because the arithmetic test suites use pytest parametrization.