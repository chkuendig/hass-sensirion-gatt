# Contributing

Report issues with your Home Assistant version, gadget firmware, Bluetooth
adapter or proxy, and reproducible steps. Remove addresses, tokens, private
authorization values and household measurements from shared diagnostics.

Fork the repository, create a branch from `main`, add tests for changes, and
open a pull request. The test suite is independent of a live gadget.

```sh
python -m pip install -r requirements_test.txt
python -m pytest -q
```

Run the Marketplace validation and hassfest workflows; neither skips checks.
Device-changing hardware tests must be explicitly requested and must not
reset/recalibrate a sensor or erase its history without confirmation.

Contributions are licensed under the repository's [Apache 2.0 license](LICENSE).
