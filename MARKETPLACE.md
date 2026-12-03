# Marketplace submission preparation

This repository targets Home Assistant's built-in Marketplace (2026.11+),
not a separate HACS installation. The current Marketplace reads the shared
HACS manifest and catalog. Consult the
[publication guide](https://contributors.home-assistant.io/marketplace/guides/integrations/),
[validation requirements](https://contributors.home-assistant.io/marketplace/reference/validation/),
and [catalog submission guide](https://contributors.home-assistant.io/marketplace/guides/catalog/).

## Suggested GitHub repository metadata

- Description: Sensirion GATT — Home Assistant connected controls and
  deduplicated logger history for Sensirion gadgets (MyCO2 / SCD4x tested).
- Topics: `home-assistant`, `home-assistant-marketplace`, `home-assistant-custom-component`,
  `sensirion`, `scd4x`, `bluetooth-le`, `co2`, `air-quality`.
- Issues: enabled; repository: public, not archived.

## Candidate release notes — 0.4.0

- **Breaking:** domain renamed `sensirion_gadget` → `sensirion_gatt`, display
  name "Sensirion GATT", to pair with the built-in `sensirion_ble`. Existing
  installs need their config entry migrated (or removed and re-added).
- SHT4x and SHT31 Smart Gadgets can be added manually (untested); features
  appear only when the gadget exposes the matching characteristic.
- Firmware, hardware revision and model are written to the device registry
  after each settings read (previously never stored).

## Release notes — 0.3.1

- Native Marketplace setup links, manifest categories and brand sizes.
- Remove a redundant pin to the Bluetooth connector already supplied by HA.
- Add repeatable protocol, sample deduplication, and release-contract tests.
- Document logger exports, partial download behavior, Recorder statistics,
  HomeKit light entity, and irreversible logging/calibration settings.
- Forced recalibration requires an explicitly supplied manufacturer
  authorization value and confirmation; no private verification material is
  included in this candidate.

## Publication checklist

- [x] One integration under `custom_components/sensirion_gatt` (domain renamed
  from `sensirion_gadget` in 0.4.0, before catalog submission).
- [x] Manifest with version, categories, documentation, issue tracker,
  codeowners and English translation.
- [x] Root `hacs.json` and Marketplace-focused README.
- [x] Correctly sized custom brand images.
- [x] Local pure unit tests and isolated HA 2026.11.3 import check.
- [x] HACS validation, hassfest and unit-test workflow files prepared.
- [ ] Review sanitized source and ensure previously published private
  verification material is no longer distributed. The candidate does not
  alter the existing public history or installed integration.
- [ ] Apply repository description/topics to the reviewed public source.
- [ ] Run HACS validation with no ignored checks and hassfest on the public
  release candidate, and verify both pass.
- [ ] Publish full GitHub release matching the manifest version.
- [ ] Use the owner's account to submit the catalog PR, alphabetically
  adding `chkuendig/hass-sensirion-gadget` to the `integration` list in
  `hacs/default`. Follow the current template and include links to the
  release and actual successful HACS/hassfest runs. Do not claim checks pass
  before they have run.
