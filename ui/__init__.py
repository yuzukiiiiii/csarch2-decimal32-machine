"""Entry point for the Decimal32 machine UI.

Run from the project folder (the one that contains encoder.py, decoder.py, ...):

    python -m streamlit run ui/__init__.py
"""
try:                                   # imported as a package: `import ui`
    from .components import main
except ImportError:                    # run as a script by Streamlit
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from components import main

__all__ = ["main"]

if __name__ == "__main__":
    main()