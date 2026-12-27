// SPDX-License-Identifier: GPL-3.0-or-later
// Never interpolate unvalidated dconf values into Shell CSS.
function channels(value) {
    return value.slice(1).match(/../g).map(x => parseInt(x, 16));
}
function mix(a, b, amount) {
    const base = channels(a);
    return '#' + channels(b).map((v, i) =>
        Math.round(base[i] * (1 - amount) + v * amount).toString(16).padStart(2, '0')).join('');
}
export function luminance(color) {
    return channels(color).reduce((sum, v, i) => {
        const c = v / 255;
        return sum + [0.2126, 0.7152, 0.0722][i] *
            (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    }, 0);
}
export function palette(seeds, dark, glass) {
    const base = dark ? '#14131b' : '#e4e2eb';
    const ink = dark ? '#faf5ff' : '#191720';
    const [p, s, a] = seeds.map(c => /^#[0-9a-f]{6}$/i.test(c) ? c : '#7554bf');
    function role(seed) {
        for (let i = 0; i <= 10; i++) {
            const c = mix(seed, ink, i / 10);
            if (dark ? luminance(c) >= 0.52 : luminance(c) <= 0.12) return c;
        }
        return ink;
    }
    const surface = mix(base, p, 0.08);
    return {base, ink, surface, sky: mix('#202134', p, dark ? 0.12 : 0.24), dusk: mix('#111622', s, 0.15), primary: role(p), secondary: role(s), accent: role(a),
        card: mix(base, s, 0.18), highlight: mix(base, a, 0.18), edge: mix(surface, ink, 0.24),
        panel: glass ? 'rgba(' + channels(surface).join(',') + ',0.91)' : surface};
}
