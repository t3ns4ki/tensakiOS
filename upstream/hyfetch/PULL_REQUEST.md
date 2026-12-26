# Add tensakiOS to the Neowofetch logo collection

## Description

Match the tensakiOS display name, versioned pretty names and lowercase ID in `get_distro_ascii`. Use `set_colors fg` to honor the terminal foreground. HyFetch can apply its own palette to the single `${c1}` slot.

## Relevant Links

[Pending related content request, public tensakiOS source repository, original artwork and downloadable image]

## Screenshots

[Attach before and after screenshots of the same terminal with the Neofetch backend.]

## Additional context

Verify the patched file with `shellcheck neofetch` and `bash neofetch --config none --ascii_distro tensakios --stdout=off --logo`. For the Rust client, use the updated script as `neowofetch` on PATH and run `hyfetch --backend neofetch --test-print`. Verify automatic selection on a system with the distribution's os-release data.
