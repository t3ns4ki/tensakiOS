# Logo (Builtin): adds tensakiOS

**Draft targeting `dev`.** Insert the verified Logo Request number and actual screenshots after the project meets the eligibility requirements. Recheck the current source tree and rerun the tests before submitting.

## Summary

Add the monochrome tensakiOS symbol to the built-in logo registry. The existing ID lookup can match `ID=tensakios` before considering `ID_LIKE=arch`. Version changes require no new aliases.

## Related issue

Closes #[pending Logo Request number]

## Changes

- Add a 28 × 16 ASCII rendering of the standalone symbol.
- Register a single case-insensitive name, `tensakiOS`, and use the terminal foreground for the `$1` slot.
- Add a changelog entry.

## Screenshots

These captures use the patched binary in a headless labwc session with a clean home directory and both the local XDG configuration and the logo directory hidden. Attach the images to the PR when the stable release is ready.

![Automatic detection on a dark background](../../docs/screenshots/fastfetch-patched-dark.png)

![Explicit logo selection on a light background](../../docs/screenshots/fastfetch-patched-light.png)

## Checklist

- [ ] Confirm a successful local test of the final rebased patch, including `ctest --output-on-failure` and `fastfetch --list-logos`.

## Local patch verification

On the pinned development revision `dbd4b3d`, the patched binary listed tensakiOS, displayed it with `-l tensakios` and selected it automatically with the local XDG logo absent. A second fixture retained `ID=tensakios` and `ID_LIKE=arch` while changing both name fields. It selected the same symbol. All 22 upstream CTest cases passed.
